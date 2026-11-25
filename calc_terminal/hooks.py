"""
CAT Lifecycle Hooks Engine.

Supports permission-gated hooks on key agent and developer lifecycle events:
  agent_start, agent_end, file_before_write, file_after_write,
  terminal_before_run, terminal_after_run, task_complete,
  git_before_op, git_after_op, test_after_run

Workspace hooks (.cat/hooks.json) NEVER execute shell commands silently: they
are gated through CAT's PermissionManager and explicit trust checks.
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


LIFECYCLE_EVENTS = (
    "agent_start",
    "agent_end",
    "file_before_write",
    "file_after_write",
    "terminal_before_run",
    "terminal_after_run",
    "task_complete",
    "git_before_op",
    "git_after_op",
    "test_after_run",
)


@dataclass
class HookDefinition:
    id: str
    event: str
    kind: str = "python"  # "python" | "shell"
    command: str = ""
    callback: Optional[Callable[[Dict[str, Any]], Any]] = field(default=None, repr=False)
    source: str = "programmatic"  # "programmatic" | "global" | "workspace"
    enabled: bool = True
    trusted: bool = False
    timeout_seconds: float = 15.0

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d.pop("callback", None)
        return d


@dataclass
class HookRunRecord:
    hook_id: str
    event: str
    status: str  # "ok" | "blocked" | "error" | "skipped"
    output: str = ""
    error: str = ""
    duration_ms: float = 0.0
    block_action: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class HooksManager:
    """Thread-safe registry & runner for permission-gated CAT lifecycle hooks."""

    def __init__(self):
        self._lock = threading.RLock()
        self._hooks: Dict[str, HookDefinition] = {}
        self._history: List[HookRunRecord] = []
        self._trusted_workspace_hooks: set[str] = set()

    def register_hook(self, hook: HookDefinition) -> HookDefinition:
        if hook.event not in LIFECYCLE_EVENTS:
            raise ValueError(f"Unsupported hook event: {hook.event}")
        with self._lock:
            self._hooks[hook.id] = hook
        return hook

    def unregister_hook(self, hook_id: str) -> bool:
        with self._lock:
            return self._hooks.pop(hook_id, None) is not None

    def set_enabled(self, hook_id: str, enabled: bool) -> bool:
        with self._lock:
            h = self._hooks.get(hook_id)
            if not h:
                return False
            h.enabled = bool(enabled)
            return True

    def trust_hook(self, hook_id: str) -> bool:
        with self._lock:
            self._trusted_workspace_hooks.add(hook_id)
            h = self._hooks.get(hook_id)
            if h:
                h.trusted = True
                return True
            return False

    def load_config_hooks(self, workspace_root: Optional[str] = None, global_dir: Optional[str] = None) -> int:
        """Load hook definitions from ~/.cat/hooks.json and <ws>/.cat/hooks.json."""
        loaded = 0
        paths: List[tuple[Path, str]] = []
        gdir = Path(global_dir) if global_dir else (Path.home() / ".cat")
        paths.append((gdir / "hooks.json", "global"))
        if workspace_root:
            paths.append((Path(workspace_root) / ".cat" / "hooks.json", "workspace"))

        for cfg_path, src in paths:
            if not cfg_path.is_file():
                continue
            try:
                raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            except Exception:
                continue
            items = raw.get("hooks", raw) if isinstance(raw, dict) else raw
            if not isinstance(items, list):
                continue
            for idx, entry in enumerate(items):
                if not isinstance(entry, dict):
                    continue
                event = str(entry.get("event", "")).strip()
                if event not in LIFECYCLE_EVENTS:
                    continue
                hid = str(entry.get("id") or f"{src}_{event}_{idx}")
                cmd = str(entry.get("command") or "").strip()
                if not cmd:
                    continue
                is_trusted = (src == "global" and bool(entry.get("trusted", True))) or (hid in self._trusted_workspace_hooks)
                self.register_hook(HookDefinition(
                    id=hid,
                    event=event,
                    kind="shell",
                    command=cmd,
                    source=src,
                    enabled=bool(entry.get("enabled", True)),
                    trusted=is_trusted,
                    timeout_seconds=float(entry.get("timeout_seconds", 15.0)),
                ))
                loaded += 1
        return loaded

    def list_hooks(self, event: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock:
            hooks = [h.to_dict() for h in self._hooks.values() if event is None or h.event == event]
        return hooks

    def _shell_permission_ok(
        self,
        hook: HookDefinition,
        context: Dict[str, Any],
        approve_fn: Optional[Callable[[HookDefinition, Dict[str, Any]], bool]],
    ) -> tuple[bool, str]:
        if hook.source == "workspace" and not hook.trusted:
            if approve_fn is not None:
                try:
                    if approve_fn(hook, context):
                        self.trust_hook(hook.id)
                        return True, "approved"
                    return False, "Workspace hook denied by approval callback"
                except Exception as exc:
                    return False, f"Approval check failed: {exc}"
            return False, "Untrusted workspace shell hook requires explicit user approval/trust"

        try:
            from . import permissions as perm
            if not perm.manager.allowed("shell_commands"):
                return False, "Blocked: shell_commands permission is disabled"
            if perm.manager.mode == "restricted":
                if approve_fn is not None and approve_fn(hook, context):
                    return True, "approved"
                return False, "Blocked in restricted permission mode before running shell hook"
            if perm.manager.needs_prompt("shell_commands"):
                if approve_fn is not None and approve_fn(hook, context):
                    return True, "approved"
                return False, "Permission prompt required for shell_commands before running shell hook"
        except Exception:
            pass
        return True, "ok"

    def trigger(
        self,
        event: str,
        context: Optional[Dict[str, Any]] = None,
        approve_fn: Optional[Callable[[HookDefinition, Dict[str, Any]], bool]] = None,
    ) -> Dict[str, Any]:
        if event not in LIFECYCLE_EVENTS:
            return {"event": event, "blocked": False, "records": [], "error": f"Unknown event: {event}"}

        ctx = dict(context or {})
        ctx.setdefault("event", event)
        ctx.setdefault("timestamp", time.time())

        with self._lock:
            matching = [h for h in self._hooks.values() if h.event == event and h.enabled]

        records: List[HookRunRecord] = []
        blocked = False

        for hook in matching:
            t0 = time.perf_counter()
            if hook.kind == "python" and hook.callback is not None:
                try:
                    res = hook.callback(ctx)
                    should_block = isinstance(res, dict) and bool(res.get("block", False))
                    out = res.get("message", "") if isinstance(res, dict) else (str(res) if res is not None else "")
                    rec = HookRunRecord(
                        hook_id=hook.id,
                        event=event,
                        status="blocked" if should_block else "ok",
                        output=str(out),
                        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                        block_action=should_block,
                    )
                    if should_block:
                        blocked = True
                except Exception as exc:
                    rec = HookRunRecord(
                        hook_id=hook.id,
                        event=event,
                        status="error",
                        error=str(exc),
                        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    )
                records.append(rec)
                continue

            if hook.kind == "shell":
                allowed, reason = self._shell_permission_ok(hook, ctx, approve_fn)
                if not allowed:
                    rec = HookRunRecord(
                        hook_id=hook.id,
                        event=event,
                        status="blocked",
                        error=reason,
                        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    )
                    records.append(rec)
                    continue

                env = dict(os.environ)
                env["CAT_HOOK_EVENT"] = event
                env["CAT_HOOK_CONTEXT"] = json.dumps(ctx, default=str)[:4000]
                cwd = str(ctx.get("workspace_root") or os.getcwd())
                try:
                    proc = subprocess.run(
                        hook.command,
                        shell=True,
                        cwd=cwd if os.path.isdir(cwd) else None,
                        env=env,
                        capture_output=True,
                        text=True,
                        timeout=max(1.0, hook.timeout_seconds),
                    )
                    block_action = proc.returncode == 2
                    if block_action:
                        blocked = True
                    rec = HookRunRecord(
                        hook_id=hook.id,
                        event=event,
                        status="ok" if proc.returncode == 0 else ("blocked" if block_action else "error"),
                        output=(proc.stdout or "")[:2000],
                        error=(proc.stderr or "")[:2000] if proc.returncode != 0 else "",
                        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                        block_action=block_action,
                    )
                except Exception as exc:
                    rec = HookRunRecord(
                        hook_id=hook.id,
                        event=event,
                        status="error",
                        error=str(exc),
                        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    )
                records.append(rec)

        with self._lock:
            self._history.extend(records)
            if len(self._history) > 300:
                self._history = self._history[-300:]

        return {
            "event": event,
            "blocked": blocked,
            "records": [r.to_dict() for r in records],
        }

    def get_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            return [r.to_dict() for r in self._history[-limit:]]


_hooks_manager = HooksManager()


def get_hooks_manager() -> HooksManager:
    return _hooks_manager
