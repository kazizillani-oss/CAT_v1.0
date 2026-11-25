"""
CAT Session Analytics Aggregator.

Computes genuine per-session developer & agent telemetry strictly from real
observed stores: AICostManager, metrics, test_runner, RecoveryEngine, and ActivityManager.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List


def collect_session_analytics() -> Dict[str, Any]:
    cost_summary: Dict[str, Any] = {}
    try:
        from .ai_cost_manager import get_ai_cost_manager
        cost_summary = get_ai_cost_manager().get_summary()
    except Exception:
        pass

    perf_totals: Dict[str, Any] = {}
    try:
        from . import metrics
        perf_totals = metrics.session_totals()
    except Exception:
        pass

    usage: Dict[str, Any] = {}
    try:
        from . import aicore
        usage = aicore.get_session_usage()
    except Exception:
        pass

    test_history: List[Dict[str, Any]] = []
    try:
        from .test_runner import get_test_history
        test_history = get_test_history(limit=20)
    except Exception:
        pass

    tests_passed = sum(t.get("passed", 0) for t in test_history)
    tests_failed = sum(t.get("failed", 0) for t in test_history)
    total_tests = tests_passed + tests_failed

    audit_count = 0
    files_modified = 0
    try:
        from .core.recovery_engine import recovery_engine
        audit_count = len(recovery_engine.audit_log)
        files_modified = len({
            r.target for r in recovery_engine.audit_log
            if getattr(r, "operation_type", "") in ("modify", "create", "delete", "agent_patch", "write_file", "edit_file")
        })
    except Exception:
        pass

    activities_total = 0
    tool_counts: Dict[str, int] = {}
    try:
        from . import activity as act_mod
        acts = act_mod.manager.get_all(limit=200)
        activities_total = len(acts)
        for a in acts:
            tool_name = getattr(a, "tool", "") or getattr(a, "action", "") or "other"
            tool_counts[tool_name] = tool_counts.get(tool_name, 0) + 1
    except Exception:
        pass

    return {
        "generated_at": time.time(),
        "tokens": {
            "session_usage": usage,
            "cost_summary": cost_summary,
        },
        "performance": perf_totals,
        "tests": {
            "runs": len(test_history),
            "passed": tests_passed,
            "failed": tests_failed,
            "pass_rate_percent": round((tests_passed / total_tests) * 100.0, 1) if total_tests > 0 else None,
            "recent": test_history[-5:],
        },
        "workspace_changes": {
            "audit_events": audit_count,
            "unique_files_modified": files_modified,
        },
        "activity": {
            "total_events": activities_total,
            "by_tool": dict(sorted(tool_counts.items(), key=lambda kv: kv[1], reverse=True)[:12]),
        },
    }
