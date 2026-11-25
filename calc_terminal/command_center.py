"""
CAT Live Command Center Aggregator.

Provides a unified, real-time operational snapshot across:
  - Active AI Agents & Kitty Swarm runs
  - Background TaskGraph & Workflow Studio runs
  - Concurrent Processes (ProcessManager)
  - File Changes & Checkpoints (RecoveryEngine)
  - Hooks, Watcher staleness, & AI Cost/Budget status
All metrics come from live subsystems — zero fabricated mock state.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List


def get_command_center_snapshot(workspace_root: str | None = None) -> Dict[str, Any]:
    agents: List[Dict[str, Any]] = []
    try:
        from .agents.registry import get_agent_registry
        reg = get_agent_registry()
        for a in reg.list():
            agents.append({
                "id": a.id,
                "name": a.name,
                "icon": a.icon,
                "mode": a.primary_mode,
                "enabled": a.enabled,
                "status": reg.get_execution_status(a.id),
            })
    except Exception:
        pass

    swarms: List[Dict[str, Any]] = []
    try:
        from .agents.swarm import get_swarm_coordinator
        swarms = get_swarm_coordinator().list_swarms(limit=10)
    except Exception:
        pass

    processes: List[Dict[str, Any]] = []
    try:
        from .terminal_processes import get_process_manager
        processes = get_process_manager().list_processes()[:15]
    except Exception:
        pass

    checkpoints: List[Dict[str, Any]] = []
    recovery_status: Dict[str, Any] = {}
    audit_events: List[Dict[str, Any]] = []
    try:
        from .core.recovery_engine import recovery_engine
        recovery_status = recovery_engine.get_status()
        checkpoints = recovery_engine.get_history(limit=10)
        audit_events = [
            {
                "timestamp": r.timestamp,
                "operation": r.operation_type,
                "target": r.target,
                "details": r.details,
            }
            for r in recovery_engine.audit_log[-15:]
        ]
    except Exception:
        pass

    cost_summary: Dict[str, Any] = {}
    try:
        from .ai_cost_manager import get_ai_cost_manager
        cost_summary = get_ai_cost_manager().get_summary()
    except Exception:
        pass

    hooks_list: List[Dict[str, Any]] = []
    hook_history: List[Dict[str, Any]] = []
    try:
        from .hooks import get_hooks_manager
        hm = get_hooks_manager()
        hooks_list = hm.list_hooks()
        hook_history = hm.get_history(limit=10)
    except Exception:
        pass

    workflows: List[Dict[str, Any]] = []
    wf_history: List[Dict[str, Any]] = []
    try:
        from .workflow_builder import get_workflow_builder
        wb = get_workflow_builder()
        workflows = wb.list_workflows()
        wf_history = wb.get_run_history(limit=10)
    except Exception:
        pass

    worktrees: List[Dict[str, Any]] = []
    if workspace_root:
        try:
            from .worktrees import get_worktree_manager
            wm = get_worktree_manager()
            if wm.is_git_repo(workspace_root):
                worktrees = wm.list_worktrees(workspace_root)
        except Exception:
            pass

    stale_files: List[Dict[str, Any]] = []
    try:
        from .fs_watcher import get_stale_files_snapshot
        stale_files = get_stale_files_snapshot()
    except Exception:
        pass

    activities: List[Dict[str, Any]] = []
    try:
        from . import activity as act_mod
        activities = [a.to_dict() for a in act_mod.manager.get_recent(limit=15)]
    except Exception:
        pass

    remote_devices: List[Dict[str, Any]] = []
    try:
        from .remote import get_remote_manager
        remote_devices = get_remote_manager().list_devices()
    except Exception:
        pass

    return {
        "timestamp": time.time(),
        "workspace_root": workspace_root or "",
        "agents": agents,
        "swarms": swarms,
        "processes": processes,
        "checkpoints": checkpoints,
        "recovery_status": recovery_status,
        "audit_events": audit_events,
        "cost": cost_summary,
        "hooks": hooks_list,
        "hook_history": hook_history,
        "workflows": workflows,
        "workflow_history": wf_history,
        "worktrees": worktrees,
        "stale_files": stale_files,
        "activities": activities,
        "remote_devices": remote_devices,
    }
