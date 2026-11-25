"""
CAT Unified Agent Runtime per §5, §10, §61:
Implements the canonical loop:
OBSERVE -> UNDERSTAND -> PLAN -> ACT -> OBSERVE RESULT -> VERIFY -> CONTINUE / RETRY / ASK
Features:
- Sub-agent worker coordinator (Research, Coding, Testing, Browser, Security, Review)
- Model handoff across specialized models
- Reality Engine integration: no false completion
- Provenance and telemetry logging
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from ..capabilities import capability_bus, ExecutionResult
from .verification import reality_engine, RealityStatus
from .task_graph import TaskGraph, TaskNode, TaskStatus, task_manager

_LOG = logging.getLogger("cct.runtime")


class WorkerType(str, Enum):
    COORDINATOR = "coordinator"
    RESEARCH = "research_worker"
    CODING = "coding_worker"
    TESTING = "testing_worker"
    BROWSER = "browser_worker"
    SECURITY = "security_worker"
    REVIEW = "review_worker"


@dataclass
class RuntimeStep:
    phase: str  # OBSERVE, UNDERSTAND, PLAN, ACT, VERIFY
    worker: WorkerType
    action: str
    observation: str
    verified: bool = False
    duration_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "phase": self.phase,
            "worker": self.worker.value,
            "action": self.action,
            "observation": self.observation[:200],
            "verified": self.verified,
            "duration_ms": self.duration_ms,
            "timestamp": self.timestamp,
        }


@dataclass
class AgentExecutionContext:
    trace_id: str
    user_prompt: str
    mode: str = "agent"
    workspace: Optional[str] = None
    graph: Optional[TaskGraph] = None
    steps: List[RuntimeStep] = field(default_factory=list)
    state: Dict[str, Any] = field(default_factory=dict)
    active_worker: WorkerType = WorkerType.COORDINATOR
    cancelled: bool = False
    max_steps: int = 25
    retries: int = 0


class UnifiedAgentRuntime:
    """The central unified runtime executing all CAT agent operations."""

    def __init__(self):
        self.reality = reality_engine
        self.bus = capability_bus

    def create_context(self, user_prompt: str, mode: str = "agent", workspace: Optional[str] = None) -> AgentExecutionContext:
        graph = task_manager.create_graph(user_prompt)
        return AgentExecutionContext(
            trace_id=graph.trace_id,
            user_prompt=user_prompt,
            mode=mode,
            workspace=workspace,
            graph=graph,
        )

    def execute_tool(
        self,
        capability_name: str,
        args: Dict[str, Any],
        ctx: AgentExecutionContext,
        worker: WorkerType = WorkerType.CODING,
        permission_callback: Optional[Callable[[str, str, str, str], str]] = None,
    ) -> ExecutionResult:
        """Execute capability through Capability Bus with provenance & verification."""
        t0 = time.perf_counter()
        res = self.bus.execute(
            name=capability_name,
            args=args,
            context={"turn_id": ctx.trace_id, "workspace": ctx.workspace},
            task_id=ctx.trace_id,
            mode=ctx.mode,
            permission_callback=permission_callback,
        )
        duration = round((time.perf_counter() - t0) * 1000.0, 2)

        step = RuntimeStep(
            phase="ACT",
            worker=worker,
            action=f"{capability_name}({json.dumps(args, default=str)})",
            observation=str(res.output if res.success else res.error),
            verified=res.success,
            duration_ms=duration,
        )
        ctx.steps.append(step)
        return res

    def verify_action(
        self,
        claim: str,
        ctx: AgentExecutionContext,
        verification_fn: Callable[[], Any],
    ) -> bool:
        """Run Reality Engine verification step."""
        t0 = time.perf_counter()
        try:
            ev = verification_fn()
            passed = ev.passed if hasattr(ev, "passed") else bool(ev)
            details = ev.details if hasattr(ev, "details") else str(ev)
        except Exception as e:
            passed = False
            details = str(e)

        duration = round((time.perf_counter() - t0) * 1000.0, 2)
        step = RuntimeStep(
            phase="VERIFY",
            worker=WorkerType.REVIEW,
            action=f"Verify: {claim}",
            observation=details,
            verified=passed,
            duration_ms=duration,
        )
        ctx.steps.append(step)
        return passed

    def run_subagent_task(
        self,
        worker_type: WorkerType,
        subtask_prompt: str,
        ctx: AgentExecutionContext,
        tools_allowed: Optional[List[str]] = None,
        timeout_seconds: float = 120.0,
        should_cancel: Optional[Any] = None,
        permission_callback: Optional[Any] = None,
        executor_fn: Optional[Any] = None,
        max_steps: int = 8,
    ) -> Dict[str, Any]:
        """Delegate subtask to a real specialized worker agent with timeout and cancellation."""
        old_worker = ctx.active_worker
        ctx.active_worker = worker_type

        t0 = time.perf_counter()
        step_start = RuntimeStep(
            phase="PLAN",
            worker=worker_type,
            action=f"Spawn worker {worker_type.value}",
            observation=f"Task: {subtask_prompt[:200]}",
            duration_ms=0.0,
        )
        ctx.steps.append(step_start)

        if should_cancel and callable(should_cancel) and should_cancel():
            ctx.active_worker = old_worker
            return {
                "worker": worker_type.value,
                "task": subtask_prompt,
                "status": "cancelled",
                "output": "",
                "steps": [],
                "files_changed": [],
                "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }

        worker_to_kitty = {
            WorkerType.COORDINATOR: ("nova", "agent"),
            WorkerType.RESEARCH: ("sage", "research"),
            WorkerType.CODING: ("aria", "build"),
            WorkerType.TESTING: ("dex", "debugger"),
            WorkerType.BROWSER: ("aria", "build"),
            WorkerType.SECURITY: ("dex", "debugger"),
            WorkerType.REVIEW: ("mira", "plan"),
        }
        kitty_id, primary_mode = worker_to_kitty.get(worker_type, ("nova", "agent"))

        def _run_worker() -> Dict[str, Any]:
            if executor_fn is not None:
                res = executor_fn(worker_type, subtask_prompt, tools_allowed)
                if isinstance(res, dict):
                    return res
                return {"output": str(res), "steps": [], "files_changed": [], "status": "completed"}

            from ..agents.registry import get_agent_registry
            from .. import agent as _agent_mod
            import dataclasses

            reg = get_agent_registry()
            spec = reg.get(kitty_id)
            if spec and tools_allowed is not None:
                spec = dataclasses.replace(spec, tools=list(tools_allowed))

            final_text, exec_steps, meta = _agent_mod.run_agent(
                user_text=subtask_prompt,
                max_steps=max_steps,
                verbose=False,
                mode=primary_mode,
                permission_callback=permission_callback,
                should_cancel=should_cancel,
                agent_spec=spec,
            )
            files_changed = list(meta.get("files_changed", []) or []) if isinstance(meta, dict) else []
            for st in exec_steps or []:
                if isinstance(st, (list, tuple)) and len(st) >= 2 and isinstance(st[1], dict):
                    p = st[1].get("path")
                    if p and st[0] in ("write_file", "edit_file", "delete_file", "create_folder") and p not in files_changed:
                        files_changed.append(str(p))
            return {
                "output": final_text,
                "steps": exec_steps,
                "files_changed": files_changed,
                "meta": meta,
                "status": "cancelled" if (should_cancel and callable(should_cancel) and should_cancel()) else "completed",
            }

        import concurrent.futures
        status = "completed"
        output = ""
        exec_steps: List[Any] = []
        files_changed: List[str] = []
        error_msg: Optional[str] = None

        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"cat-sub-{kitty_id}") as pool:
                fut = pool.submit(_run_worker)
                raw_res = fut.result(timeout=max(0.1, float(timeout_seconds)))
                output = str(raw_res.get("output", ""))
                exec_steps = list(raw_res.get("steps", []) or [])
                files_changed = list(raw_res.get("files_changed", []) or [])
                status = str(raw_res.get("status", "completed"))
                error_msg = raw_res.get("error")
        except concurrent.futures.TimeoutError:
            status = "timed_out"
            error_msg = f"Subagent '{worker_type.value}' timed out after {timeout_seconds}s"
            output = error_msg
        except Exception as exc:
            status = "failed"
            error_msg = f"{type(exc).__name__}: {exc}"
            output = error_msg

        dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        ctx.steps.append(RuntimeStep(
            phase="VERIFY" if status == "completed" else "EXEC",
            worker=worker_type,
            action=f"Finish worker {worker_type.value} ({status})",
            observation=output[:300],
            duration_ms=dur_ms,
        ))
        ctx.active_worker = old_worker
        result = {
            "worker": worker_type.value,
            "kitty": kitty_id,
            "task": subtask_prompt,
            "status": status,
            "output": output,
            "steps": exec_steps,
            "files_changed": files_changed,
            "duration_ms": dur_ms,
        }
        if error_msg:
            result["error"] = error_msg
        return result


unified_runtime = UnifiedAgentRuntime()
