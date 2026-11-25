"""
CAT Agent Loop, Thrash & Spend Detector.

Detects stuck loops in real time:
  - repeated failing tool calls with same fingerprint
  - A -> B -> A -> B cycling across tools or bouncing edits on the same file
  - consecutive read-only no-progress turns
  - excessive tool step / token spend warnings
"""

from __future__ import annotations

import hashlib
import json
from collections import deque
from dataclasses import dataclass, asdict
from typing import Any, Deque, Dict, List, Optional


@dataclass
class LoopAlert:
    detected: bool
    kind: str = ""  # "repeat_failure" | "state_oscillation" | "no_progress" | "excessive_steps"
    severity: str = "none"  # "none" | "warning" | "critical"
    recommendation: str = ""
    abort_recommended: bool = False
    details: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AgentLoopDetector:
    """Sliding-window loop/thrash detector for autonomous tool loops."""

    def __init__(
        self,
        window_size: int = 16,
        max_consecutive_same_failure: int = 2,
        max_no_progress_steps: int = 6,
        max_steps_soft: int = 18,
    ):
        self.window: Deque[Dict[str, Any]] = deque(maxlen=window_size)
        self.max_consecutive_same_failure = max_consecutive_same_failure
        self.max_no_progress_steps = max_no_progress_steps
        self.max_steps_soft = max_steps_soft
        self.total_steps = 0

    @staticmethod
    def _fingerprint(tool: str, args: Dict[str, Any]) -> str:
        raw = json.dumps({"tool": tool, "args": args}, sort_keys=True, default=str)
        return hashlib.sha1(raw.encode("utf-8", errors="ignore")).hexdigest()[:16]

    @staticmethod
    def _obs_hash(obs: str) -> str:
        return hashlib.sha1((obs or "")[:500].encode("utf-8", errors="ignore")).hexdigest()[:12]

    def record(
        self,
        tool: str,
        args: Optional[Dict[str, Any]],
        observation: str = "",
        success: bool = True,
        made_change: bool = False,
    ) -> LoopAlert:
        self.total_steps += 1
        a = args or {}
        entry = {
            "tool": tool,
            "fp": self._fingerprint(tool, a),
            "target": str(a.get("path") or a.get("command") or ""),
            "obs_hash": self._obs_hash(observation),
            "success": bool(success),
            "made_change": bool(made_change),
        }
        self.window.append(entry)
        return self.inspect()

    def inspect(self) -> LoopAlert:
        items = list(self.window)
        if not items:
            return LoopAlert(detected=False)

        # 1. Consecutive identical tool calls failing or producing identical observations
        if len(items) >= self.max_consecutive_same_failure:
            tail = items[-self.max_consecutive_same_failure:]
            if len({t["fp"] for t in tail}) == 1 and (not tail[-1]["success"] or len({t["obs_hash"] for t in tail}) == 1):
                return LoopAlert(
                    detected=True,
                    kind="repeat_failure",
                    severity="critical",
                    recommendation="Stop repeating the exact same tool call. Analyze the error output and try a different approach or conclude cleanly.",
                    abort_recommended=True,
                    details=f"Tool '{tail[-1]['tool']}' repeated {len(tail)}x with identical arguments/result.",
                )

        # 2. A -> B -> A -> B oscillation across last 4 calls
        if len(items) >= 4:
            a1, b1, a2, b2 = items[-4:]
            if a1["fp"] == a2["fp"] and b1["fp"] == b2["fp"] and a1["fp"] != b1["fp"]:
                return LoopAlert(
                    detected=True,
                    kind="state_oscillation",
                    severity="critical",
                    recommendation="Cyclic A->B->A->B tool loop detected. Pause edits, re-read target state carefully, or hand off/ask user.",
                    abort_recommended=True,
                    details=f"Alternating cycle between '{a1['tool']}' and '{b1['tool']}'.",
                )

        # 3. Same target file mutated >= 4 times inside recent window without progressing
        writes = [x for x in items[-6:] if x["tool"] in ("write_file", "edit_file") and x["target"]]
        if len(writes) >= 5 and len({w["target"] for w in writes}) == 1:
            return LoopAlert(
                detected=True,
                kind="state_oscillation",
                severity="warning",
                recommendation=f"File '{writes[-1]['target']}' edited 5+ times in quick succession. Inspect test errors instead of thrashing edits.",
                abort_recommended=False,
                details=f"Repeated edits to {writes[-1]['target']}.",
            )

        # 4. Consecutive non-progressing failed or read-only spins
        if len(items) >= self.max_no_progress_steps:
            tail_np = items[-self.max_no_progress_steps:]
            if all((not x["success"]) or (not x["made_change"] and x["tool"] in ("read_file", "list_directory", "search_workspace")) for x in tail_np):
                if all(not x["success"] for x in tail_np[-3:]):
                    return LoopAlert(
                        detected=True,
                        kind="no_progress",
                        severity="warning",
                        recommendation="Multiple consecutive failures with no progress. Summarize root cause and ask or finish cleanly.",
                        abort_recommended=True,
                        details=f"{len(tail_np)} steps without forward progress.",
                    )

        # 5. Excessive step count warning
        if self.total_steps >= self.max_steps_soft:
            return LoopAlert(
                detected=True,
                kind="excessive_steps",
                severity="warning",
                recommendation="High step count reached. Consolidate findings and wrap up.",
                abort_recommended=False,
                details=f"{self.total_steps} steps executed in this turn.",
            )

        return LoopAlert(detected=False)
