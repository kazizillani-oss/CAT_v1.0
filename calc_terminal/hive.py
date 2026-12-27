"""
CAT Hive — Bounded Multi-Agent Runtime, Scaling, Messaging & Subagent Kernel.

Coordinates organizations created by CAT Genesis without spawning unbounded
threads or allowing recursive subagent/message loops:
- Explicit agent process states: defined, queued, active, suspended, completed, failed, terminated.
- Strict concurrency cap (max_concurrent) and dynamic activation/suspension.
- Parent-child permission ceiling inheritance on dynamic subagent spawning.
- Structured HiveMessage mailbox with loop-guard TTL and deduplication.
- Real metrics only (counts derived directly from live runtime state dicts).
"""

from __future__ import annotations

import collections
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple

from .genesis import AgentNode, OrganizationSpec, _inherit_permissions


STATE_DEFINED = "defined"
STATE_QUEUED = "queued"
STATE_ACTIVE = "active"
STATE_SUSPENDED = "suspended"
STATE_COMPLETED = "completed"
STATE_FAILED = "failed"
STATE_TERMINATED = "terminated"


@dataclass
class HiveMessage:
    message_id: str
    sender: str
    recipient: str
    task_id: str
    msg_type: str  # direct | delegation | report | escalation | broadcast
    priority: int
    payload: Dict[str, Any]
    timestamp: float = field(default_factory=time.time)
    status: str = "queued"
    hops: int = 0
    max_hops: int = 6

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AgentRuntimeEntry:
    node: AgentNode
    state: str = STATE_SUSPENDED
    assigned_task: str = ""
    last_error: str = ""
    updated_at: float = field(default_factory=time.time)


class HiveRuntime:
    """Thread-safe CAT OS/Hive execution coordinator for an OrganizationSpec."""

    def __init__(self, org: OrganizationSpec, max_concurrent: Optional[int] = None):
        self._lock = threading.RLock()
        self.org = org
        self.max_concurrent = max(1, int(max_concurrent if max_concurrent is not None else org.max_concurrent))
        self.max_depth = max(1, int(org.max_depth))
        self.entries: Dict[str, AgentRuntimeEntry] = {
            aid: AgentRuntimeEntry(node=node, state=STATE_SUSPENDED)
            for aid, node in org.agents.items()
        }
        self._queue: Deque[str] = collections.deque()
        self._mailboxes: Dict[str, Deque[HiveMessage]] = collections.defaultdict(lambda: collections.deque(maxlen=200))
        self._seen_msg_keys: Deque[str] = collections.deque(maxlen=1000)

    def _active_count(self) -> int:
        return sum(1 for e in self.entries.values() if e.state == STATE_ACTIVE)

    def _emit(self, event_type: str, **data: Any) -> None:
        try:
            from .event_stream import stream as _es
            _es.emit(event_type, source="hive", org_id=self.org.org_id, **data)
        except Exception:
            pass

    def activate(self, agent_id: str, task: str = "") -> str:
        """Activate an agent if under concurrency limit; otherwise enqueue it."""
        with self._lock:
            entry = self.entries.get(agent_id)
            if entry is None:
                raise KeyError(f"Unknown agent '{agent_id}'")
            if entry.state == STATE_TERMINATED:
                raise ValueError(f"Agent '{agent_id}' is terminated and cannot be activated.")
            entry.assigned_task = task
            entry.updated_at = time.time()
            if entry.state == STATE_ACTIVE:
                return STATE_ACTIVE
            if self._active_count() < self.max_concurrent:
                entry.state = STATE_ACTIVE
                if agent_id in self._queue:
                    self._queue.remove(agent_id)
                self._emit("hive_agent_active", agent_id=agent_id, task=task[:120])
                return STATE_ACTIVE
            entry.state = STATE_QUEUED
            if agent_id not in self._queue:
                self._queue.append(agent_id)
            return STATE_QUEUED

    def _drain_queue(self) -> List[str]:
        promoted: List[str] = []
        while self._queue and self._active_count() < self.max_concurrent:
            next_id = self._queue.popleft()
            entry = self.entries.get(next_id)
            if entry and entry.state == STATE_QUEUED:
                entry.state = STATE_ACTIVE
                entry.updated_at = time.time()
                promoted.append(next_id)
                self._emit("hive_agent_active", agent_id=next_id, task=entry.assigned_task[:120])
        return promoted

    def suspend(self, agent_id: str) -> None:
        with self._lock:
            entry = self.entries.get(agent_id)
            if not entry or entry.state == STATE_TERMINATED:
                return
            entry.state = STATE_SUSPENDED
            entry.updated_at = time.time()
            if agent_id in self._queue:
                self._queue.remove(agent_id)
            self._drain_queue()

    def complete(self, agent_id: str, error: str = "") -> List[str]:
        with self._lock:
            entry = self.entries.get(agent_id)
            if not entry:
                return []
            entry.state = STATE_FAILED if error else STATE_COMPLETED
            entry.last_error = error
            entry.updated_at = time.time()
            return self._drain_queue()

    def terminate(self, agent_id: str, cascade: bool = True) -> List[str]:
        """Terminate an agent and optionally its descendants."""
        terminated: List[str] = []
        with self._lock:
            stack = [agent_id]
            while stack:
                aid = stack.pop()
                entry = self.entries.get(aid)
                if not entry or entry.state == STATE_TERMINATED:
                    continue
                entry.state = STATE_TERMINATED
                entry.updated_at = time.time()
                if aid in self._queue:
                    self._queue.remove(aid)
                terminated.append(aid)
                if cascade:
                    stack.extend(entry.node.children)
            self._drain_queue()
        return terminated

    def spawn_subagent(
        self,
        parent_id: str,
        name: str,
        specialty: str,
        *,
        tools: Optional[List[str]] = None,
        requested_permissions: Optional[Dict[str, Any]] = None,
    ) -> Tuple[bool, str, Optional[AgentNode]]:
        """Dynamically spawn a child subagent with strict depth, count, and permission ceilings."""
        with self._lock:
            parent_entry = self.entries.get(parent_id)
            if not parent_entry:
                return False, f"Parent agent '{parent_id}' not found.", None
            parent = parent_entry.node
            if parent_entry.state == STATE_TERMINATED:
                return False, f"Parent agent '{parent_id}' is terminated.", None
            if not parent.can_spawn_subagents:
                return False, f"Agent '{parent_id}' is not permitted to spawn subagents.", None
            if parent.depth + 1 > self.max_depth:
                return False, f"Max hierarchy depth ({self.max_depth}) reached.", None
            if parent.max_subagents and len(parent.children) >= parent.max_subagents:
                return False, f"Parent '{parent_id}' reached its max_subagents limit ({parent.max_subagents}).", None

            cid = f"{parent_id}_sub_{uuid.uuid4().hex[:6]}"
            child_perms = _inherit_permissions(
                requested_permissions or dict(parent.permissions),
                parent.permissions,
            )
            allowed_tools = [t for t in (tools or parent.tools) if t in parent.tools]
            child = AgentNode(
                id=cid,
                name=name.strip() or f"{parent.name} Subagent",
                role=f"Subagent of {parent.name}",
                department=parent.department,
                specialty=specialty.strip() or parent.specialty,
                tier="specialist",
                parent_id=parent_id,
                depth=parent.depth + 1,
                system_instructions=(
                    f"You are {name}, a subordinate agent created by {parent.name} ({parent_id}). "
                    f"Specialty: {specialty}. Report concise structured results back to your parent."
                ),
                tools=allowed_tools,
                permissions=child_perms,
                memory_scope="personal",
                can_spawn_subagents=bool(child_perms.get("spawn_subagents") and (parent.depth + 1 < self.max_depth)),
                max_subagents=max(0, parent.max_subagents // 2) if parent.depth + 1 < self.max_depth else 0,
            )
            parent.children.append(cid)
            self.org.agents[cid] = child
            self.org.total_agents = len(self.org.agents)
            self.entries[cid] = AgentRuntimeEntry(node=child, state=STATE_SUSPENDED)
            self._emit("hive_subagent_spawned", parent_id=parent_id, child_id=cid)
            return True, f"Spawned subagent '{cid}' under '{parent_id}'.", child

    def send_message(
        self,
        sender: str,
        recipient: str,
        task_id: str,
        msg_type: str,
        payload: Dict[str, Any],
        *,
        priority: int = 5,
        hops: int = 0,
        max_hops: int = 6,
    ) -> Tuple[bool, str]:
        """Deliver a structured message with hop-limit and duplicate-loop suppression."""
        with self._lock:
            if sender not in self.entries:
                return False, f"Unknown sender '{sender}'."
            if recipient not in self.entries:
                return False, f"Unknown recipient '{recipient}'."
            if hops >= max_hops:
                return False, f"Message dropped: hop limit ({max_hops}) exceeded (loop guard)."
            dedup_key = f"{sender}|{recipient}|{task_id}|{msg_type}|{sorted(payload.items()) if isinstance(payload, dict) else str(payload)}"
            if dedup_key in self._seen_msg_keys:
                return False, "Duplicate message suppressed by loop guard."
            self._seen_msg_keys.append(dedup_key)
            msg = HiveMessage(
                message_id=uuid.uuid4().hex[:10],
                sender=sender,
                recipient=recipient,
                task_id=task_id,
                msg_type=msg_type,
                priority=int(priority),
                payload=dict(payload or {}),
                status="delivered",
                hops=hops + 1,
                max_hops=max_hops,
            )
            self._mailboxes[recipient].append(msg)
            return True, msg.message_id

    def receive_messages(self, agent_id: str) -> List[HiveMessage]:
        with self._lock:
            box = self._mailboxes.get(agent_id)
            if not box:
                return []
            msgs = list(box)
            box.clear()
            return msgs

    def get_status(self) -> Dict[str, Any]:
        """Return exact, real-time counts from runtime entries (zero fake metrics)."""
        with self._lock:
            counts: Dict[str, int] = {
                STATE_ACTIVE: 0,
                STATE_QUEUED: 0,
                STATE_SUSPENDED: 0,
                STATE_COMPLETED: 0,
                STATE_FAILED: 0,
                STATE_TERMINATED: 0,
            }
            for e in self.entries.values():
                counts[e.state] = counts.get(e.state, 0) + 1
            return {
                "org_id": self.org.org_id,
                "name": self.org.name,
                "created_agents": len(self.entries),
                "active_agents": counts[STATE_ACTIVE],
                "queued_agents": counts[STATE_QUEUED],
                "suspended_agents": counts[STATE_SUSPENDED],
                "completed_agents": counts[STATE_COMPLETED],
                "failed_agents": counts[STATE_FAILED],
                "terminated_agents": counts[STATE_TERMINATED],
                "max_concurrent": self.max_concurrent,
                "resource_management": "ACTIVE",
            }
