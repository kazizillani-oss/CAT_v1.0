"""
CAT Unified Multi-Process & Terminal Manager.

Tracks concurrent background processes, dev servers, builds, and test runs
with real OS PIDs, ring-buffered stdout/stderr logs, restart/stop/kill, and
live runtime status for Command Center & UI panels.
"""

from __future__ import annotations

import collections
import os
import signal
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional


@dataclass
class ManagedProcess:
    id: str
    label: str
    command: str
    cwd: str
    pid: Optional[int] = None
    status: str = "starting"  # "starting" | "running" | "exited" | "killed" | "failed"
    exit_code: Optional[int] = None
    started_at: float = field(default_factory=time.time)
    ended_at: Optional[float] = None
    logs: Deque[str] = field(default_factory=lambda: collections.deque(maxlen=400))
    _proc: Optional[subprocess.Popen] = field(default=None, repr=False)

    def duration_seconds(self) -> float:
        end = self.ended_at if self.ended_at is not None else time.time()
        return max(0.0, round(end - self.started_at, 2))

    def to_dict(self, include_logs: bool = False) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "id": self.id,
            "label": self.label,
            "command": self.command,
            "cwd": self.cwd,
            "pid": self.pid,
            "status": self.status,
            "exit_code": self.exit_code,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "duration_seconds": self.duration_seconds(),
            "log_lines": len(self.logs),
        }
        if include_logs:
            d["logs"] = list(self.logs)
        return d


class ProcessManager:
    """Thread-safe manager for concurrent subprocesses and terminal streams."""

    def __init__(self):
        self._lock = threading.RLock()
        self._processes: Dict[str, ManagedProcess] = {}

    def spawn(
        self,
        command: str,
        cwd: Optional[str] = None,
        label: Optional[str] = None,
        env: Optional[Dict[str, str]] = None,
    ) -> ManagedProcess:
        pid_key = f"proc-{uuid.uuid4().hex[:8]}"
        work_dir = os.path.abspath(cwd or os.getcwd())
        merged_env = dict(os.environ)
        if env:
            merged_env.update(env)

        popen_kwargs: Dict[str, Any] = {
            "shell": True,
            "cwd": work_dir if os.path.isdir(work_dir) else None,
            "env": merged_env,
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "bufsize": 1,
        }
        if sys.platform == "win32":
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            popen_kwargs["start_new_session"] = True

        proc = subprocess.Popen(command, **popen_kwargs)
        mp = ManagedProcess(
            id=pid_key,
            label=label or command[:48],
            command=command,
            cwd=work_dir,
            pid=proc.pid,
            status="running",
            _proc=proc,
        )
        with self._lock:
            self._processes[pid_key] = mp

        def _reader() -> None:
            try:
                if proc.stdout is not None:
                    for line in iter(proc.stdout.readline, ""):
                        clean = line.rstrip("\r\n")
                        with self._lock:
                            mp.logs.append(clean)
                rc = proc.wait()
            except Exception as exc:
                with self._lock:
                    mp.logs.append(f"[process reader error] {exc}")
                rc = proc.poll()
            finally:
                with self._lock:
                    mp.exit_code = rc
                    mp.ended_at = time.time()
                    if mp.status != "killed":
                        mp.status = "exited" if rc == 0 else "failed"

        t = threading.Thread(target=_reader, name=f"cat-proc-{pid_key}", daemon=True)
        t.start()
        return mp

    def send_input(self, proc_id: str, text: str) -> bool:
        with self._lock:
            mp = self._processes.get(proc_id)
        if not mp or not mp._proc or mp._proc.poll() is not None or not mp._proc.stdin:
            return False
        try:
            mp._proc.stdin.write(text)
            if not text.endswith("\n"):
                mp._proc.stdin.write("\n")
            mp._proc.stdin.flush()
            return True
        except Exception:
            return False

    def stop(self, proc_id: str, timeout: float = 3.0) -> bool:
        with self._lock:
            mp = self._processes.get(proc_id)
        if not mp or not mp._proc:
            return False
        proc = mp._proc
        if proc.poll() is not None:
            return True
        with self._lock:
            mp.status = "killed"
        try:
            if sys.platform == "win32":
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    capture_output=True,
                    timeout=5,
                )
            else:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                try:
                    proc.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            with self._lock:
                mp.ended_at = mp.ended_at or time.time()
                mp.exit_code = proc.poll()
            return True
        except Exception:
            try:
                proc.kill()
                with self._lock:
                    mp.ended_at = mp.ended_at or time.time()
                    mp.exit_code = proc.poll()
                return True
            except Exception:
                return False

    def wait(self, proc_id: str, timeout: Optional[float] = None) -> Optional[int]:
        with self._lock:
            mp = self._processes.get(proc_id)
        if not mp or not mp._proc:
            return None
        try:
            rc = mp._proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None
        deadline = time.time() + 1.0
        while mp.ended_at is None and time.time() < deadline:
            time.sleep(0.02)
        return rc

    def restart(self, proc_id: str) -> Optional[ManagedProcess]:
        with self._lock:
            mp = self._processes.get(proc_id)
        if not mp:
            return None
        self.stop(proc_id)
        return self.spawn(mp.command, cwd=mp.cwd, label=mp.label)

    def get(self, proc_id: str) -> Optional[ManagedProcess]:
        with self._lock:
            return self._processes.get(proc_id)

    def get_logs(self, proc_id: str, tail: int = 100) -> List[str]:
        with self._lock:
            mp = self._processes.get(proc_id)
            if not mp:
                return []
            lines = list(mp.logs)
            return lines[-tail:] if tail > 0 else lines

    def list_processes(self, active_only: bool = False) -> List[Dict[str, Any]]:
        with self._lock:
            items = list(self._processes.values())
        if active_only:
            items = [p for p in items if p.status in ("starting", "running")]
        items.sort(key=lambda p: p.started_at, reverse=True)
        return [p.to_dict() for p in items]

    def stop_all(self) -> int:
        count = 0
        for p in self.list_processes(active_only=True):
            if self.stop(p["id"]):
                count += 1
        return count


_process_manager = ProcessManager()


def get_process_manager() -> ProcessManager:
    return _process_manager
