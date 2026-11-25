"""
CAT Kitty Swarm — Coordinated 6-Kitty Multi-Agent Engineering Engine.

Coordinates CAT's six specialist Kitties:
  - Nova  (nova / agent):    Coordinator, final verification & synthesis
  - Mira  (mira / plan):     Read-only architecture & decomposition planner
  - Aria  (aria / build):    Implementation & code authoring engineer
  - Dex   (dex / debugger):  Diagnostics, test execution & bug isolation
  - Sage  (sage / research): Evidence-based lookup & synthesis
  - Qala  (qala / notebook): Quantitative/math/scientific validation

Trivial and simple requests NEVER spawn unnecessary Kitty swarms.
Complex tasks run parallel dependency waves with FileLockManager / optional
Git Worktree isolation and structured handoffs.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Dict, List, Optional

from .agent_model import AgentResult, AgentSpec
from .orchestration import AgentOrchestrationEngine, OrchestrationStep


@dataclass
class SwarmRun:
    swarm_id: str
    objective: str
    strategy: str  # "single_kitty" | "coordinated_swarm"
    kitties: List[str]
    status: str = "running"  # "running" | "completed" | "failed" | "cancelled"
    started_at: float = field(default_factory=time.time)
    finished_at: Optional[float] = None
    files_changed: List[str] = field(default_factory=list)
    decisions: List[str] = field(default_factory=list)
    step_results: Dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    worktrees: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def assess_swarm_need(objective: str, force_swarm: bool = False) -> Dict[str, Any]:
    """Gate swarm spawning so trivial/simple prompts stay fast on a single Kitty."""
    from .. import model_router

    text = (objective or "").strip()
    types = model_router.classify(text)
    score = model_router.complexity_score(types, text)
    c_class = model_router.complexity_class(types, text)

    explicit_multi = bool("multi_agent" in types or any(
        kw in text.lower() for kw in ("swarm", "parallel team", "end-to-end", "full architecture", "refactor entire")
    ))
    trivial_or_simple = c_class in (model_router.CLASS_TRIVIAL, model_router.CLASS_SIMPLE) or len(text.split()) <= 6

    spawn = bool(force_swarm or (not trivial_or_simple and (score >= 0.45 or explicit_multi)))
    kitties = ["mira"]
    if "research" in types:
        kitties.append("sage")
    if "mathematics" in types:
        kitties.append("qala")
    if "coding" in types or "agentic_execution" in types or "planning" in types or not types:
        kitties.append("aria")
    if "debugging" in types or "coding" in types or "agentic_execution" in types:
        kitties.append("dex")
    kitties.append("nova")

    deduped: List[str] = []
    for k in kitties:
        if k not in deduped:
            deduped.append(k)

    return {
        "should_spawn_swarm": spawn,
        "strategy": "coordinated_swarm" if spawn else "single_kitty",
        "complexity_class": c_class,
        "complexity_score": round(score, 3),
        "task_types": sorted(types),
        "kitties": deduped if spawn else [deduped[0] if len(deduped) == 1 else "nova"],
    }


class KittySwarmCoordinator:
    """Thread-safe coordinator managing active and historical Kitty Swarm executions."""

    def __init__(self):
        self._lock = threading.RLock()
        self._runs: Dict[str, SwarmRun] = {}
        self._engines: Dict[str, AgentOrchestrationEngine] = {}

    def build_steps(self, objective: str, kitties: Optional[List[str]] = None) -> List[OrchestrationStep]:
        chosen = list(kitties or ["mira", "sage", "aria", "dex", "nova"])
        steps: List[OrchestrationStep] = []

        has_mira = "mira" in chosen
        if has_mira:
            steps.append(OrchestrationStep(
                id="plan_mira",
                agent_id="mira",
                objective=f"Inspect architecture and create step-by-step plan for: {objective}",
                depends_on=[],
                writes_files=False,
            ))
        plan_dep = ["plan_mira"] if has_mira else []

        pre_build_deps: List[str] = list(plan_dep)
        if "sage" in chosen:
            steps.append(OrchestrationStep(
                id="research_sage",
                agent_id="sage",
                objective=f"Gather documentation/evidence and constraints for: {objective}",
                depends_on=list(plan_dep),
                writes_files=False,
            ))
            pre_build_deps.append("research_sage")

        if "qala" in chosen:
            steps.append(OrchestrationStep(
                id="science_qala",
                agent_id="qala",
                objective=f"Validate quantitative, algorithmic, or mathematical logic for: {objective}",
                depends_on=list(plan_dep),
                writes_files=False,
            ))
            pre_build_deps.append("science_qala")

        build_dep = list(pre_build_deps)
        if "aria" in chosen:
            steps.append(OrchestrationStep(
                id="build_aria",
                agent_id="aria",
                objective=f"Implement clean, modular solution following Mira's plan for: {objective}",
                depends_on=list(pre_build_deps),
                writes_files=True,
            ))
            build_dep = ["build_aria"]

        verify_dep = list(build_dep)
        if "dex" in chosen:
            steps.append(OrchestrationStep(
                id="verify_dex",
                agent_id="dex",
                objective=f"Verify tests, diagnose errors, and audit changes for: {objective}",
                depends_on=list(build_dep),
                writes_files=True,
            ))
            verify_dep = ["verify_dex"]

        if "nova" in chosen:
            steps.append(OrchestrationStep(
                id="synth_nova",
                agent_id="nova",
                objective=f"Synthesize final verified outcome and user report for: {objective}",
                depends_on=list(verify_dep),
                writes_files=False,
            ))

        if not steps:
            steps.append(OrchestrationStep(
                id="direct_nova",
                agent_id="nova",
                objective=objective,
                depends_on=[],
                writes_files=True,
            ))
        return steps

    def run_swarm(
        self,
        objective: str,
        kitties: Optional[List[str]] = None,
        force_swarm: bool = False,
        use_worktrees: bool = False,
        workspace_root: Optional[str] = None,
        executor_fn: Optional[Callable[[AgentSpec, str], AgentResult]] = None,
        on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
        max_workers: int = 3,
    ) -> SwarmRun:
        assessment = assess_swarm_need(objective, force_swarm=force_swarm or bool(kitties))
        swarm_id = f"swarm-{uuid.uuid4().hex[:8]}"

        if not assessment["should_spawn_swarm"]:
            chosen = kitties or ["nova"]
            steps = [OrchestrationStep(id="single_step", agent_id=chosen[0], objective=objective, depends_on=[], writes_files=False)]
            strategy = "single_kitty"
        else:
            chosen = kitties or assessment["kitties"]
            steps = self.build_steps(objective, chosen)
            strategy = "coordinated_swarm"

        run = SwarmRun(swarm_id=swarm_id, objective=objective, strategy=strategy, kitties=chosen)
        engine = AgentOrchestrationEngine(mission_id=swarm_id)

        if use_worktrees and workspace_root and strategy == "coordinated_swarm":
            try:
                from ..worktrees import get_worktree_manager
                wm = get_worktree_manager()
                for st in steps:
                    if st.writes_files:
                        wt = wm.create_worktree(workspace_root, kitty_id=st.agent_id, branch_name=f"cat-swarm-{swarm_id}-{st.agent_id}")
                        if wt and wt.get("path"):
                            run.worktrees[st.agent_id] = wt["path"]
            except Exception:
                pass

        with self._lock:
            self._runs[swarm_id] = run
            self._engines[swarm_id] = engine

        try:
            from ..event_stream import stream
            stream.emit("swarm_started", source="swarm", swarm_id=swarm_id, strategy=strategy, kitties=chosen)
        except Exception:
            pass

        dag_out = engine.run_dag_team(
            steps=steps,
            objective=objective,
            max_workers=max_workers,
            on_step_event=on_event,
            executor_fn=executor_fn,
        )

        with self._lock:
            run.finished_at = time.time()
            run.step_results = dag_out.get("results", {})
            run.files_changed = dag_out.get("files_changed", [])
            handoff = dag_out.get("handoff", {}) or {}
            run.decisions = list(handoff.get("decisions", []) or [])
            if dag_out.get("cancelled"):
                run.status = "cancelled"
                run.summary = "Swarm cancelled by user."
            elif dag_out.get("success"):
                run.status = "completed"
                last_summaries = [v.get("summary", "") for v in run.step_results.values() if isinstance(v, dict) and v.get("summary")]
                run.summary = last_summaries[-1] if last_summaries else "Swarm completed."
            else:
                run.status = "failed"
                errs = ["; ".join(v.get("errors", [])) for v in run.step_results.values() if isinstance(v, dict) and v.get("errors")]
                run.summary = errs[0] if errs else "One or more swarm steps failed."

        try:
            from ..event_stream import stream
            stream.emit("swarm_finished", source="swarm", swarm_id=swarm_id, status=run.status)
        except Exception:
            pass
        return run

    def cancel_swarm(self, swarm_id: str) -> bool:
        with self._lock:
            eng = self._engines.get(swarm_id)
            run = self._runs.get(swarm_id)
            if eng:
                eng.cancel()
            if run and run.status == "running":
                run.status = "cancelled"
                return True
            return bool(eng)

    def get_swarm(self, swarm_id: str) -> Optional[SwarmRun]:
        with self._lock:
            return self._runs.get(swarm_id)

    def list_swarms(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            ordered = sorted(self._runs.values(), key=lambda r: r.started_at, reverse=True)
            return [r.to_dict() for r in ordered[:limit]]


_swarm_coordinator = KittySwarmCoordinator()


def get_swarm_coordinator() -> KittySwarmCoordinator:
    return _swarm_coordinator
