"""
CAT Intelligence Fabric — Shared Coordination & Integration Bus.

Connects existing CAT CLI subsystems without duplicating them:
- Unified event publishing & subscription (bridging event_stream.py + eventbus.py)
- Unified FabricTask schema shared across Genesis, Hive, workflows, and UI
- Unified capability registry discovering live registered agents, tools, skills, and providers
- Unified policy gate delegating directly to permissions.manager and core.security_layer
- Real-time health snapshot aggregating only measured runtime state (zero fabricated metrics)
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple


@dataclass
class FabricTask:
    task_id: str
    objective: str
    description: str = ""
    parent_task_id: Optional[str] = None
    dependencies: List[str] = field(default_factory=list)
    assigned_agents: List[str] = field(default_factory=list)
    required_capabilities: List[str] = field(default_factory=list)
    permission_level: str = "ask"
    token_budget: Optional[int] = None
    timeout_s: float = 120.0
    status: str = "queued"  # queued | active | blocked | completed | failed | cancelled
    verification_criteria: List[str] = field(default_factory=list)
    result_refs: List[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class IntelligenceFabric:
    """Thread-safe central coordination hub for CAT CLI subsystems."""

    INTERFACE_VERSION = "1.0"

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._tasks: Dict[str, FabricTask] = {}
        self._subscribers: Dict[str, List[Callable[[str, Dict[str, Any]], None]]] = {}
        self._active_hive: Any = None
        self._last_error: str = ""

    # ------------------------------------------------------------ events --
    def subscribe(self, event_type: str, callback: Callable[[str, Dict[str, Any]], None]) -> None:
        with self._lock:
            self._subscribers.setdefault(event_type, []).append(callback)

    def publish(self, event_type: str, **payload: Any) -> Dict[str, Any]:
        record = {
            "event_id": uuid.uuid4().hex[:12],
            "event_type": event_type,
            "timestamp": time.time(),
            "payload": dict(payload),
        }
        try:
            from .event_stream import stream as _es
            _es.emit(event_type, source="fabric", **payload)
        except Exception:
            pass
        with self._lock:
            targets = list(self._subscribers.get(event_type, [])) + list(self._subscribers.get("*", []))
        for cb in targets:
            try:
                cb(event_type, record)
            except Exception as exc:
                self._last_error = f"{type(exc).__name__}: {exc}"
        return record

    # ------------------------------------------------------------- tasks --
    def submit_task(
        self,
        objective: str,
        *,
        description: str = "",
        parent_task_id: Optional[str] = None,
        dependencies: Optional[List[str]] = None,
        assigned_agents: Optional[List[str]] = None,
        required_capabilities: Optional[List[str]] = None,
        permission_level: str = "ask",
        token_budget: Optional[int] = None,
        timeout_s: float = 120.0,
    ) -> FabricTask:
        tid = f"task_{uuid.uuid4().hex[:10]}"
        task = FabricTask(
            task_id=tid,
            objective=objective.strip(),
            description=description.strip(),
            parent_task_id=parent_task_id,
            dependencies=list(dependencies or []),
            assigned_agents=list(assigned_agents or []),
            required_capabilities=list(required_capabilities or []),
            permission_level=permission_level,
            token_budget=token_budget,
            timeout_s=float(timeout_s),
        )
        with self._lock:
            self._tasks[tid] = task
        self.publish("task_submitted", task_id=tid, objective=task.objective[:120])
        return task

    def update_task_status(self, task_id: str, status: str, result_ref: str = "") -> Optional[FabricTask]:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                return None
            task.status = status
            task.updated_at = time.time()
            if result_ref:
                task.result_refs.append(result_ref)
        self.publish("task_status_changed", task_id=task_id, status=status)
        return task

    def list_tasks(self, status: Optional[str] = None) -> List[FabricTask]:
        with self._lock:
            tasks = list(self._tasks.values())
        if status:
            tasks = [t for t in tasks if t.status == status]
        return tasks

    # ------------------------------------------------------------ policy --
    def authorize_action(self, action_key: str, command_text: str = "") -> Tuple[bool, str]:
        """Unified security & permission check wrapping CAT's real guards."""
        if command_text:
            try:
                from .core.security_layer import security_layer
                res = security_layer.evaluate_command(command_text)
                if not getattr(res, "allowed", True):
                    reason = getattr(res, "reason", "Blocked by CAT security policy")
                    self.publish("security_alert", action=action_key, reason=reason)
                    return False, reason
            except Exception:
                pass
        try:
            from . import permissions as perm
            if perm.manager.needs_prompt(action_key):
                return False, f"Approval required for '{action_key}' (mode: {perm.manager.mode})."
            if not perm.manager.allowed(action_key):
                return False, f"Permission '{action_key}' is denied."
        except Exception:
            pass
        return True, "allowed"

    # ------------------------------------------------------ capabilities --
    def discover_capabilities(self) -> Dict[str, Any]:
        """Live capability inventory discovered from real CAT registries."""
        caps: Dict[str, Any] = {
            "agents": [],
            "providers_total": 0,
            "skills_count": 0,
            "organizations": [],
        }
        try:
            from .agents.registry import get_agent_registry
            caps["agents"] = [a.id for a in get_agent_registry().list()]
        except Exception:
            pass
        try:
            from .models.manager import load_providers
            caps["providers_total"] = len(load_providers())
        except Exception:
            pass
        try:
            from .skills.engine import get_skills_engine
            caps["skills_count"] = len(get_skills_engine().list_skills())
        except Exception:
            pass
        try:
            from . import genesis
            caps["organizations"] = genesis.list_organizations()
        except Exception:
            pass
        return caps

    # -------------------------------------------------------------- hive --
    def attach_hive(self, runtime: Any) -> None:
        with self._lock:
            self._active_hive = runtime

    def get_active_hive(self) -> Any:
        with self._lock:
            return self._active_hive

    # ------------------------------------------------------------ health --
    def health_snapshot(self) -> Dict[str, Any]:
        """Honest real-time health summary across connected CAT subsystems."""
        with self._lock:
            task_counts: Dict[str, int] = {}
            for t in self._tasks.values():
                task_counts[t.status] = task_counts.get(t.status, 0) + 1
            hive_ref = self._active_hive
        caps = self.discover_capabilities()
        return {
            "interface_version": self.INTERFACE_VERSION,
            "registered_agents": len(caps["agents"]),
            "providers_total": caps["providers_total"],
            "skills_count": caps["skills_count"],
            "saved_organizations": len(caps["organizations"]),
            "tasks": task_counts,
            "active_hive": hive_ref.get_status() if hive_ref is not None else None,
            "last_error": self._last_error or None,
        }


_FABRIC_SINGLETON: Optional[IntelligenceFabric] = None
_FABRIC_LOCK = threading.Lock()


def get_fabric() -> IntelligenceFabric:
    global _FABRIC_SINGLETON
    if _FABRIC_SINGLETON is None:
        with _FABRIC_LOCK:
            if _FABRIC_SINGLETON is None:
                _FABRIC_SINGLETON = IntelligenceFabric()
    return _FABRIC_SINGLETON
