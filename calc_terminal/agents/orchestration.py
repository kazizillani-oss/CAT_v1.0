"""
CAT Agents — Multi-Agent Workflow & Orchestration Engine.

Orchestrates sequential and parallel DAG execution across specialist agents
(Nova, Mira, Aria, Dex, Sage, Qala, plus custom agents), using CAT's real
agent runtime, file-locking/worktree safety, structured handoffs, timeout,
cancellation, and activity tracking.
"""

from __future__ import annotations

import concurrent.futures
import dataclasses
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

from .agent_model import (
    AgentSpec,
    AgentResult,
    AGENT_STATUS_IDLE,
    AGENT_STATUS_RUNNING,
    AGENT_STATUS_COMPLETED,
    AGENT_STATUS_FAILED,
)
from .registry import get_agent_registry
from .handoff import AgentHandoffPipeline
from .. import activity as act_mod

logger = logging.getLogger("cat.agents.orchestration")


@dataclass
class OrchestrationStep:
    id: str
    agent_id: str
    objective: str
    depends_on: List[str] = field(default_factory=list)
    writes_files: bool = False
    target_paths: List[str] = field(default_factory=list)
    timeout_seconds: float = 120.0
    retries: int = 0
    use_tools: bool = True


def _publish_activity(
    *,
    act_type: str,
    action: str,
    status: str,
    title: str,
    details: str = "",
    duration_ms: Optional[int] = None,
    act_id: Optional[str] = None,
) -> Optional[str]:
    try:
        mgr = act_mod.manager
        if act_id:
            mgr.update(act_id, status=status, result=details[:160], duration_ms=duration_ms or 0)
            return act_id
        obj = mgr.create(
            type=act_type,
            action=action,
            status=status,
            title=title[:120],
            details=details[:200],
        )
        return getattr(obj, "id", None)
    except Exception:
        return act_id


class AgentOrchestrationEngine:
    """Coordinates collaboration between multiple agents sequentially or in parallel DAGs."""

    def __init__(self, mission_id: Optional[str] = None):
        self.mission_id = mission_id or f"orch-{int(time.time())}"
        self.registry = get_agent_registry()
        self.pipeline = AgentHandoffPipeline(self.mission_id)
        self.is_paused = False
        self.is_cancelled = False

    def pause(self) -> None:
        self.is_paused = True

    def resume(self) -> None:
        self.is_paused = False

    def cancel(self) -> None:
        self.is_cancelled = True

    def run_team(
        self,
        team_agent_ids: List[str],
        objective: str,
        on_step_event: Optional[Callable[[Dict[str, Any]], None]] = None,
        executor_fn: Optional[Callable[[AgentSpec, str], AgentResult]] = None,
        timeout_seconds: float = 120.0,
        use_tools: bool = True,
    ) -> List[AgentResult]:
        """Run an ordered sequence of agents against an objective with structured handoffs."""
        results: List[AgentResult] = []
        if not team_agent_ids:
            team_agent_ids = ["mira", "aria", "dex"]

        orch_act_id = _publish_activity(
            act_type="system",
            action="orchestration",
            status=act_mod.STATUS_RUNNING,
            title=f"Starting Multi-Agent Workflow ({len(team_agent_ids)} agents)",
            details=f"Objective: {objective[:100]}",
        )

        last_agent = ""
        for i, agent_id in enumerate(team_agent_ids):
            if self.is_cancelled:
                _publish_activity(
                    act_type="system",
                    action="orchestration",
                    status=act_mod.STATUS_CANCELLED,
                    title="Multi-Agent Workflow Cancelled",
                    details=f"Cancelled at step {i+1} ({agent_id})",
                    act_id=orch_act_id,
                )
                break

            while self.is_paused and not self.is_cancelled:
                time.sleep(0.1)

            agent = self.registry.get(agent_id)
            if not agent or not agent.enabled:
                logger.warning("Agent '%s' is unavailable or disabled; skipping.", agent_id)
                continue

            last_agent = agent_id
            self.registry.set_execution_status(agent_id, AGENT_STATUS_RUNNING)
            step_prompt = self.pipeline.format_handoff_prompt(agent_id, objective)

            step_act_id = _publish_activity(
                act_type="agent",
                action="step",
                status=act_mod.STATUS_RUNNING,
                title=f"{agent.name} Step ({i+1}/{len(team_agent_ids)})",
                details=f"Mode: {agent.primary_mode} | Scope: {agent.memory_scope}",
            )

            if on_step_event:
                on_step_event({
                    "stage": "agent_start",
                    "agent_id": agent.id,
                    "agent_name": agent.name,
                    "step_index": i + 1,
                    "total_steps": len(team_agent_ids),
                })

            start_t = time.time()
            step_result = self._execute_agent_step(
                agent,
                step_prompt,
                executor_fn=executor_fn,
                timeout_seconds=timeout_seconds,
                use_tools=use_tools,
            )
            duration = int((time.time() - start_t) * 1000)

            self.pipeline.submit_result(step_result)
            results.append(step_result)

            self.registry.set_execution_status(
                agent_id,
                AGENT_STATUS_COMPLETED if step_result.status == "success" else AGENT_STATUS_FAILED,
            )

            _publish_activity(
                act_type="agent",
                action="step",
                status=act_mod.STATUS_COMPLETED if step_result.status == "success" else act_mod.STATUS_FAILED,
                title=f"{agent.name} Completed",
                details=step_result.summary,
                duration_ms=duration,
                act_id=step_act_id,
            )

            if on_step_event:
                on_step_event({
                    "stage": "agent_finish",
                    "agent_id": agent.id,
                    "agent_name": agent.name,
                    "result": step_result.to_dict(),
                })

            if step_result.status == "failure" and agent_id in ("cat-planner", "mira"):
                logger.error("Planning step failed; halting workflow.")
                break

        if last_agent:
            self.registry.set_execution_status(last_agent, AGENT_STATUS_IDLE)
        _publish_activity(
            act_type="system",
            action="orchestration",
            status=act_mod.STATUS_COMPLETED if not self.is_cancelled else act_mod.STATUS_CANCELLED,
            title=f"Multi-Agent Workflow Finished ({len(results)} step(s))",
            details=f"Objective: {objective[:100]}",
            act_id=orch_act_id,
        )
        return results

    def run_dag_team(
        self,
        steps: Sequence[OrchestrationStep],
        objective: str,
        max_workers: int = 8,
        on_step_event: Optional[Callable[[Dict[str, Any]], None]] = None,
        executor_fn: Optional[Callable[[AgentSpec, str], AgentResult]] = None,
    ) -> Dict[str, Any]:
        """Execute multi-agent steps in dependency waves with file-lock conflict safety."""
        from ..collaboration import FileLockManager

        remaining = {s.id: s for s in steps}
        completed: Dict[str, AgentResult] = {}
        failed_ids: set[str] = set()
        lock_mgr = FileLockManager()
        t_all = time.time()

        while remaining and not self.is_cancelled:
            while self.is_paused and not self.is_cancelled:
                time.sleep(0.1)

            ready: List[OrchestrationStep] = []
            blocked_by_failure: List[OrchestrationStep] = []
            for s in remaining.values():
                if any(dep in failed_ids for dep in s.depends_on):
                    blocked_by_failure.append(s)
                elif all(dep in completed for dep in s.depends_on):
                    ready.append(s)

            for bs in blocked_by_failure:
                res = AgentResult(
                    agent_id=bs.agent_id,
                    status="failure",
                    summary=f"Skipped '{bs.id}': dependency failed.",
                    errors=[f"Blocked by failed dependency: {', '.join(d for d in bs.depends_on if d in failed_ids)}"],
                )
                completed[bs.id] = res
                failed_ids.add(bs.id)
                remaining.pop(bs.id, None)

            if not ready:
                if remaining:
                    for sid, rs in list(remaining.items()):
                        completed[sid] = AgentResult(
                            agent_id=rs.agent_id,
                            status="failure",
                            summary=f"Unresolvable dependencies: {rs.depends_on}",
                            errors=["Cycle or missing dependency in orchestration DAG."],
                        )
                        failed_ids.add(sid)
                break

            def _run_one(step: OrchestrationStep) -> AgentResult:
                agent = self.registry.get(step.agent_id)
                if not agent or not agent.enabled:
                    return AgentResult(
                        agent_id=step.agent_id,
                        status="failure",
                        summary=f"Agent '{step.agent_id}' unavailable or disabled.",
                        errors=[f"Agent '{step.agent_id}' missing/disabled"],
                    )
                acquired: List[str] = []
                for tp in step.target_paths:
                    ok_lock = lock_mgr.acquire(tp, agent.id, timeout=max(2.0, min(15.0, step.timeout_seconds / 2)))
                    if ok_lock:
                        acquired.append(tp)
                    else:
                        for al in acquired:
                            lock_mgr.release(al, agent.id)
                        return AgentResult(
                            agent_id=agent.id,
                            status="failure",
                            summary=f"File lock conflict on {tp}",
                            errors=[f"File '{tp}' is locked by another agent"],
                        )
                try:
                    self.registry.set_execution_status(agent.id, AGENT_STATUS_RUNNING)
                    prompt = self.pipeline.format_handoff_prompt(agent.id, f"{objective}\n\nAssigned Sub-Objective ({step.id}): {step.objective}")
                    if on_step_event:
                        on_step_event({"stage": "agent_start", "step_id": step.id, "agent_id": agent.id, "agent_name": agent.name})
                    attempts = 1 + max(0, int(step.retries))
                    last_res: Optional[AgentResult] = None
                    for _ in range(attempts):
                        if self.is_cancelled:
                            break
                        last_res = self._execute_agent_step(
                            agent,
                            prompt,
                            executor_fn=executor_fn,
                            timeout_seconds=step.timeout_seconds,
                            use_tools=step.use_tools,
                        )
                        if last_res.status == "success":
                            break
                    res = last_res or AgentResult(agent_id=agent.id, status="failure", summary="Cancelled")
                    self.pipeline.submit_result(res)
                    self.registry.set_execution_status(
                        agent.id, AGENT_STATUS_COMPLETED if res.status == "success" else AGENT_STATUS_FAILED
                    )
                    if on_step_event:
                        on_step_event({"stage": "agent_finish", "step_id": step.id, "agent_id": agent.id, "result": res.to_dict()})
                    return res
                finally:
                    for al in acquired:
                        lock_mgr.release(al, agent.id)

            wave_workers = max(1, min(max_workers, len(ready)))
            with concurrent.futures.ThreadPoolExecutor(max_workers=wave_workers, thread_name_prefix="cat-dag") as pool:
                fut_map = {pool.submit(_run_one, st): st for st in ready}
                for fut, st in fut_map.items():
                    try:
                        res = fut.result(timeout=max(1.0, st.timeout_seconds + 5.0))
                    except concurrent.futures.TimeoutError:
                        res = AgentResult(
                            agent_id=st.agent_id,
                            status="failure",
                            summary=f"Step '{st.id}' timed out after {st.timeout_seconds}s",
                            errors=["timeout"],
                        )
                    except Exception as exc:
                        res = AgentResult(
                            agent_id=st.agent_id,
                            status="failure",
                            summary=f"Step '{st.id}' crashed: {exc}",
                            errors=[str(exc)],
                        )
                    completed[st.id] = res
                    if res.status != "success":
                        failed_ids.add(st.id)
                    remaining.pop(st.id, None)

        return {
            "mission_id": self.mission_id,
            "success": not failed_ids and not self.is_cancelled,
            "cancelled": self.is_cancelled,
            "duration_ms": round((time.time() - t_all) * 1000.0, 2),
            "results": {k: v.to_dict() for k, v in completed.items()},
            "files_changed": sorted({fp for r in completed.values() for fp in r.files_changed}),
            "handoff": self.pipeline.build_handoff_context("nova", objective),
        }

    def _execute_agent_step(
        self,
        agent: AgentSpec,
        prompt: str,
        executor_fn: Optional[Callable[[AgentSpec, str], AgentResult]] = None,
        timeout_seconds: float = 120.0,
        use_tools: bool = True,
    ) -> AgentResult:
        """Execute a single agent step using injected executor, run_agent, or query_ai."""
        if executor_fn is not None:
            try:
                res = executor_fn(agent, prompt)
                if isinstance(res, AgentResult):
                    return res
                return AgentResult(agent_id=agent.id, status="success", summary=str(res)[:200], artifacts={"response": str(res)})
            except Exception as exc:
                return AgentResult(agent_id=agent.id, status="failure", summary=f"Executor error: {exc}", errors=[str(exc)])

        from .. import aicore

        def _invoke() -> AgentResult:
            system_prompt = agent.system_instructions or f"You are {agent.name}."
            if agent.personality:
                system_prompt += f"\nPersonality: {agent.personality}"

            if use_tools and getattr(agent, "tools", None):
                from .. import agent as _agent_mod
                _sub_steps = max(1, min(100, int(getattr(agent, "max_steps", 16) or 16)))
                text_resp, exec_steps, meta = _agent_mod.run_agent(
                    user_text=prompt,
                    max_steps=_sub_steps,
                    verbose=False,
                    mode=agent.primary_mode or "agent",
                    should_cancel=lambda: self.is_cancelled,
                    agent_spec=agent,
                )
                actions = [
                    {
                        "tool": st[0] if isinstance(st, (list, tuple)) and len(st) > 0 else "tool",
                        "args": st[1] if isinstance(st, (list, tuple)) and len(st) > 1 else {},
                    }
                    for st in (exec_steps or [])
                ]
                files_changed = list((meta or {}).get("files_changed", []) or [])
                for st in exec_steps or []:
                    if isinstance(st, (list, tuple)) and len(st) >= 2 and isinstance(st[1], dict):
                        p = st[1].get("path")
                        if p and st[0] in ("write_file", "edit_file", "delete_file", "create_folder") and p not in files_changed:
                            files_changed.append(str(p))
                if aicore.is_error_response(text_resp):
                    return AgentResult(
                        agent_id=agent.id,
                        status="failure",
                        summary=f"Provider error: {text_resp[:160]}",
                        files_changed=files_changed,
                        actions=actions,
                        errors=[text_resp],
                    )
                return AgentResult(
                    agent_id=agent.id,
                    status="success",
                    summary=(text_resp or f"Agent {agent.name} completed.")[:200].replace("\n", " "),
                    files_changed=files_changed,
                    actions=actions,
                    artifacts={"response": text_resp, "steps_count": len(exec_steps or [])},
                )

            cfg = None
            if (getattr(agent, "provider", "") not in ("", "default")) or getattr(agent, "model", ""):
                cfg = aicore.load_config()
                if getattr(agent, "provider", "") not in ("", "default"):
                    cfg["provider"] = agent.provider
                if getattr(agent, "model", ""):
                    cfg["model"] = agent.model

            res = aicore.query_ai(prompt=prompt, system_prompt=system_prompt, config=cfg)
            text_response = res.get("text", "") if isinstance(res, dict) else str(res or "")
            err_msg = res.get("error") if isinstance(res, dict) else (text_response if aicore.is_error_response(text_response) else None)
            if err_msg:
                return AgentResult(
                    agent_id=agent.id,
                    status="failure",
                    summary=f"Provider error: {str(err_msg)[:160]}",
                    errors=[str(err_msg)],
                )
            return AgentResult(
                agent_id=agent.id,
                status="success",
                summary=(text_response or f"Agent {agent.name} completed.")[:200].replace("\n", " "),
                artifacts={"response": text_response},
            )

        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"cat-step-{agent.id}") as pool:
                fut = pool.submit(_invoke)
                return fut.result(timeout=max(1.0, float(timeout_seconds)))
        except concurrent.futures.TimeoutError:
            return AgentResult(
                agent_id=agent.id,
                status="failure",
                summary=f"Agent {agent.name} timed out after {timeout_seconds}s",
                errors=[f"timeout after {timeout_seconds}s"],
            )
        except Exception as e:
            logger.exception("Error during agent step %s: %s", agent.id, e)
            return AgentResult(
                agent_id=agent.id,
                status="failure",
                summary=f"Exception in {agent.name}: {e}",
                errors=[str(e)],
            )
