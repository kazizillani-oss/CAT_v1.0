"""Lightweight built-in Task Manager for CAT Browser.

Provides live tab and Chromium child-process visibility with low overhead:
- Pure-Python snapshot helper (`collect_task_snapshot`) usable by both the UI
  dialog and CAT AI agents.
- Process actions are strictly scoped to descendant PIDs of the current browser
  process so unrelated system processes can never be touched.
- Polling timer runs only while the Task Manager dialog is open and visible.
"""

from __future__ import annotations

import gc
import os
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

from .security_guard import format_display_url, is_fomoji_url, mask_fomoji_text

try:
    import psutil  # type: ignore
except ImportError:
    psutil = None  # type: ignore

_QT_BINDING = None
try:
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import (
        QDialog,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QMessageBox,
        QPushButton,
        QTabWidget,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )
    _QT_BINDING = "PySide6"
except ImportError:
    try:
        from PyQt6.QtCore import Qt, QTimer  # type: ignore
        from PyQt6.QtWidgets import (  # type: ignore
            QDialog,
            QHBoxLayout,
            QHeaderView,
            QLabel,
            QMessageBox,
            QPushButton,
            QTabWidget,
            QTableWidget,
            QTableWidgetItem,
            QVBoxLayout,
            QWidget,
        )
        _QT_BINDING = "PyQt6"
    except ImportError:
        _QT_BINDING = None


def _short_host(url: str) -> str:
    raw = (url or "").strip()
    if not raw or raw in ("about:home", "about:blank"):
        return raw or "about:home"
    if is_fomoji_url(raw):
        return "FOMOJI"
    if raw.startswith("cat://"):
        return "CAT Browser"
    if raw.startswith("about:"):
        return raw
    try:
        parts = urlsplit(raw)
        if parts.scheme == "file":
            return "local file"
        host = parts.hostname or raw[:48]
        if parts.port:
            host = f"{host}:{parts.port}"
        return host
    except Exception:
        return raw[:48]


def _classify_process(proc_name: str, cmdline: List[str], is_host: bool) -> str:
    if is_host:
        return "Browser Host"
    joined = " ".join(cmdline or []).lower()
    low = (proc_name or "").lower()
    if "fomoji" in joined or ("node" in low and "server.js" in joined):
        return "FOMOJI Enclave"
    if "--type=renderer" in joined:
        return "WebView2 Renderer" if "webview2" in low else "Renderer"
    if "--type=gpu-process" in joined:
        return "WebView2 GPU" if "webview2" in low else "GPU Process"
    if "--type=utility" in joined:
        prefix = "WebView2 " if "webview2" in low else ""
        if "network" in joined:
            return f"{prefix}Network"
        if "audio" in joined:
            return f"{prefix}Audio"
        if "storage" in joined:
            return f"{prefix}Storage"
        return f"{prefix}Utility"
    if "--type=crashpad-handler" in joined:
        return "Crashpad"
    if "--type=" in joined:
        return "WebView2 Worker" if "webview2" in low else "Browser Worker"
    if "webview2" in low:
        return "WebView2 Browser"
    if "webengine" in low:
        return "Qt WebEngine"
    return "Child Process"


class WryTaskMonitor:
    """Accurate, real-time OS process/memory/CPU & tab/agent monitor for `CATWryBrowser`.

    Keeps persistent `psutil.Process` handles keyed by PID so `cpu_percent(interval=None)`
    computes genuine elapsed-interval CPU utilization normalized by logical CPU count
    (0-100%, matching Windows Task Manager).
    """

    def __init__(self) -> None:
        self._proc_cache: Dict[int, Any] = {}
        self._started_at = time.monotonic()
        self._cpu_count = max(1, (os.cpu_count() or 1))
        self._history_ram: List[float] = []
        self._history_cpu: List[float] = []
        self._max_history = 30
        self._cached_wv2_pids: List[int] = []
        self._last_wv2_scan: float = 0.0
        if psutil is not None:
            try:
                psutil.cpu_percent(interval=None)
            except Exception:
                pass

    def _get_or_prime_proc(self, pid: int) -> Any:
        proc = self._proc_cache.get(pid)
        if proc is None:
            proc = psutil.Process(pid)
            try:
                proc.cpu_percent(interval=None)
            except Exception:
                pass
            self._proc_cache[pid] = proc
        return proc

    def collect(self, browser: Any) -> Dict[str, Any]:
        host_pid = os.getpid()
        procs_out: List[Dict[str, Any]] = []
        seen_pids: set[int] = set()
        total_rss_mb = 0.0
        total_uss_mb = 0.0
        total_cpu = 0.0
        total_threads = 0
        sys_ram = {"total_gb": 0.0, "used_gb": 0.0, "avail_gb": 0.0, "percent": 0.0}
        sys_cpu = 0.0

        if psutil is not None:
            try:
                vm = psutil.virtual_memory()
                sys_ram = {
                    "total_gb": round(vm.total / (1024 ** 3), 2),
                    "used_gb": round(vm.used / (1024 ** 3), 2),
                    "avail_gb": round(vm.available / (1024 ** 3), 2),
                    "percent": round(float(vm.percent), 1),
                }
            except Exception:
                pass
            try:
                sys_cpu = round(float(psutil.cpu_percent(interval=None)), 1)
            except Exception:
                pass

            candidates: List[tuple[int, bool]] = [(host_pid, True)]
            try:
                host_proc = self._get_or_prime_proc(host_pid)
                for child in host_proc.children(recursive=True):
                    candidates.append((child.pid, False))
            except Exception:
                pass

            # On Windows, WebView2 shares or detaches its browser/renderer/GPU/utility
            # tree under our dedicated `data_directory` (e.g. CATBrowser\WebView2Profile).
            # Match strictly by browser executable name + exact profile path so Task Manager
            # reports genuine total RAM/CPU without ever including unrelated processes.
            data_dir = ""
            try:
                data_dir = str(getattr(browser, "_data_dir", "") or "").strip().lower()
                if not data_dir:
                    from .platform_shell import default_user_data_dir
                    data_dir = default_user_data_dir().strip().lower()
            except Exception:
                data_dir = ""
            if data_dir:
                now_mono = time.monotonic()
                if (now_mono - self._last_wv2_scan) >= 4.0 or not self._cached_wv2_pids:
                    found_pids: List[int] = []
                    try:
                        for p in psutil.process_iter(["pid", "name", "cmdline"]):
                            try:
                                pname = (p.info.get("name") or "").lower()
                                if pname not in ("msedgewebview2.exe", "msedgewebview2", "webkitwebprocess", "webkitnetworkprocess"):
                                    continue
                                cmd = " ".join(p.info.get("cmdline") or []).lower()
                                if data_dir in cmd:
                                    found_pids.append(int(p.info["pid"]))
                            except Exception:
                                continue
                    except Exception:
                        pass
                    self._cached_wv2_pids = found_pids
                    self._last_wv2_scan = now_mono
                for wpid in self._cached_wv2_pids:
                    candidates.append((wpid, False))

            for pid, is_host in candidates:
                if pid in seen_pids:
                    continue
                seen_pids.add(pid)
                try:
                    proc = self._get_or_prime_proc(pid)
                    if not proc.is_running():
                        continue
                    with proc.oneshot():
                        name = proc.name()
                        try:
                            mem_full = proc.memory_full_info()
                            rss_bytes = mem_full.rss
                            uss_bytes = getattr(mem_full, "uss", rss_bytes)
                        except Exception:
                            mi = proc.memory_info()
                            rss_bytes = mi.rss
                            uss_bytes = mi.rss
                        rss_mb = round(rss_bytes / (1024 * 1024), 1)
                        uss_mb = round(uss_bytes / (1024 * 1024), 1)
                        raw_cpu = float(proc.cpu_percent(interval=None))
                        cpu = round(min(100.0, raw_cpu / self._cpu_count), 1)
                        threads = int(proc.num_threads())
                        status = str(proc.status())
                        handles = 0
                        if hasattr(proc, "num_handles"):
                            try:
                                handles = int(proc.num_handles())
                            except Exception:
                                handles = 0
                        elif hasattr(proc, "num_fds"):
                            try:
                                handles = int(proc.num_fds())
                            except Exception:
                                handles = 0
                        try:
                            cmdline = proc.cmdline()
                        except Exception:
                            cmdline = []
                    total_rss_mb += rss_mb
                    total_uss_mb += uss_mb
                    total_cpu += cpu
                    total_threads += threads
                    procs_out.append(
                        {
                            "pid": pid,
                            "role": _classify_process(name, cmdline, is_host),
                            "name": name,
                            "rss_mb": rss_mb,
                            "uss_mb": uss_mb,
                            "cpu_percent": cpu,
                            "threads": threads,
                            "handles": handles,
                            "status": status,
                            "terminable": not is_host,
                        }
                    )
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    self._proc_cache.pop(pid, None)
                    continue

            # Drop exited PIDs from persistent cache so handles never leak.
            for dead in [p for p in list(self._proc_cache.keys()) if p not in seen_pids]:
                self._proc_cache.pop(dead, None)
        else:
            procs_out.append(
                {
                    "pid": host_pid,
                    "role": "Browser Host",
                    "name": "python",
                    "rss_mb": 0.0,
                    "uss_mb": 0.0,
                    "cpu_percent": 0.0,
                    "threads": 1,
                    "handles": 0,
                    "status": "running",
                    "terminable": False,
                }
            )

        procs_out.sort(key=lambda r: (0 if not r["terminable"] else 1, -r["rss_mb"]))
        total_rss_mb = round(total_rss_mb, 1)
        total_uss_mb = round(total_uss_mb, 1)
        total_cpu = round(min(100.0, total_cpu), 1)
        host_rss_mb = next((p["rss_mb"] for p in procs_out if p["pid"] == host_pid), 0.0)

        self._history_ram.append(total_rss_mb)
        self._history_cpu.append(total_cpu)
        if len(self._history_ram) > self._max_history:
            self._history_ram = self._history_ram[-self._max_history:]
        if len(self._history_cpu) > self._max_history:
            self._history_cpu = self._history_cpu[-self._max_history:]

        live_views = getattr(browser, "_live_views", {}) or {}
        active_id = str(getattr(browser, "active_tab_id", "") or "")
        tabs_out: List[Dict[str, Any]] = []
        for idx, t in enumerate(getattr(browser, "tabs", []) or []):
            is_active = t.id == active_id
            is_live = t.id in live_views
            is_ntp = (t.url or "").lower() == "cat://localhost/newtab.html"
            if is_active and is_ntp:
                t_status = "Active (Home)"
            elif is_active:
                t_status = "Active (Live)"
            elif is_live:
                t_status = "Warm (Hidden)"
            elif is_ntp:
                t_status = "Idle (Home)"
            else:
                t_status = "Dehydrated"
            tabs_out.append(
                {
                    "index": idx,
                    "id": t.id,
                    "title": mask_fomoji_text(t.title or "New Tab")[:56],
                    "host": "New Tab" if is_ntp else _short_host(t.url),
                    "display_url": format_display_url(t.url),
                    "status": t_status,
                    "active": is_active,
                    "live": is_live,
                    "scroll_y": int(getattr(t, "scroll_y", 0) or 0),
                }
            )

        agents_out: List[Dict[str, Any]] = []
        mon = getattr(browser, "monitor", None)
        if mon is not None:
            try:
                import json as _json
                raw_agents = _json.loads(mon.snapshot_json()).get("agents", [])
                for a in raw_agents:
                    agents_out.append(
                        {
                            "id": a.get("id", ""),
                            "stage": a.get("stage", ""),
                            "domain": "FOMOJI" if is_fomoji_url(str(a.get("url") or "")) else str(a.get("auth_domain") or ""),
                            "elapsed_ms": int(a.get("elapsed_ms", 0) or 0),
                        }
                    )
            except Exception:
                pass

        return {
            "ts": round(time.time(), 2),
            "host_pid": host_pid,
            "uptime_s": int(time.monotonic() - self._started_at),
            "host_rss_mb": host_rss_mb,
            "total_rss_mb": total_rss_mb,
            "total_uss_mb": total_uss_mb,
            "total_cpu_percent": total_cpu,
            "total_threads": total_threads,
            "process_count": len(procs_out),
            "live_view_count": len(live_views),
            "max_live_views": 2,
            "tab_count": len(tabs_out),
            "agent_count": len(agents_out),
            "system_ram": sys_ram,
            "system_cpu_percent": sys_cpu,
            "history_ram": list(self._history_ram),
            "history_cpu": list(self._history_cpu),
            "processes": procs_out,
            "tabs": tabs_out,
            "agents": agents_out,
            "psutil_available": psutil is not None,
        }

    @staticmethod
    def free_idle_memory(browser: Any) -> Dict[str, Any]:
        """Evict all non-active native WebViews and run Python garbage collection."""
        before_live = len(getattr(browser, "_live_views", {}) or {})
        active_id = str(getattr(browser, "active_tab_id", "") or "")
        destroyed = 0
        for tid in list((getattr(browser, "_live_views", {}) or {}).keys()):
            if tid != active_id:
                browser._destroy_live_view(tid)
                destroyed += 1
        gc.collect()
        # Gently trim idle working-set pages on Windows (non-destructive, OS pages back on demand).
        if os.name == "nt":
            try:
                import ctypes
                ctypes.windll.psapi.EmptyWorkingSet(ctypes.windll.kernel32.GetCurrentProcess())
            except Exception:
                pass
        after_live = len(getattr(browser, "_live_views", {}) or {})
        return {"destroyed": destroyed, "before_live": before_live, "after_live": after_live}


def _tab_status(owner: Any, index: int, view: Any, tab: Any) -> str:
    cur_idx = -1
    try:
        cur_idx = owner.tab_bar.currentIndex()
    except Exception:
        pass
    if getattr(view, "_cat_deferred_url", None):
        return "Deferred"
    if getattr(view, "_is_suspended", False) or getattr(view, "_suspended_url", None):
        return "Suspended"
    if getattr(view, "_is_script_popup", False):
        return "Auth Popup" if index == cur_idx else "Popup"
    if getattr(tab, "loading", False) or getattr(view, "_cat_is_loading", False):
        return "Loading"
    try:
        url = getattr(tab, "url", "") or ""
        if url in ("about:home", "about:blank", ""):
            return "Active (Home)" if index == cur_idx else "Idle (Home)"
    except Exception:
        pass
    try:
        if hasattr(view, "page") and view.page():
            ls = view.page().lifecycleState()
            ls_name = getattr(ls, "name", "")
            if ls_name == "Frozen":
                return "Frozen"
            if ls_name == "Discarded":
                return "Discarded"
    except Exception:
        pass
    return "Active" if index == cur_idx else "Background"


def _collect_processes() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if psutil is None:
        return [
            {
                "pid": os.getpid(),
                "role": "Browser Host",
                "name": "python",
                "rss_mb": 0.0,
                "cpu_percent": 0.0,
                "status": "running",
                "terminable": False,
            }
        ]
    try:
        host = psutil.Process(os.getpid())
        candidates = [(host, True)]
        try:
            for child in host.children(recursive=True):
                candidates.append((child, False))
        except Exception:
            pass
        for proc, is_host in candidates:
            try:
                if not proc.is_running():
                    continue
                with proc.oneshot():
                    pid = proc.pid
                    name = proc.name()
                    rss_mb = round(proc.memory_info().rss / (1024 * 1024), 1)
                    # Non-blocking CPU% sample; returns 0.0 on first tick per PID.
                    cpu = round(float(proc.cpu_percent(interval=None)), 1)
                    status = proc.status()
                    try:
                        cmdline = proc.cmdline()
                    except Exception:
                        cmdline = []
                rows.append(
                    {
                        "pid": pid,
                        "role": _classify_process(name, cmdline, is_host),
                        "name": name,
                        "rss_mb": rss_mb,
                        "cpu_percent": cpu,
                        "status": status,
                        "terminable": not is_host,
                    }
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
    except Exception:
        pass
    rows.sort(key=lambda r: (0 if not r["terminable"] else 1, -r["rss_mb"]))
    return rows


def collect_task_snapshot(owner: Any) -> Dict[str, Any]:
    """Collect a lightweight snapshot of browser tabs and owned child processes."""
    tabs_out: List[Dict[str, Any]] = []
    views = list(getattr(owner, "_views", []) or [])
    state = getattr(owner, "state", None)
    state_tabs = list(getattr(state, "tabs", []) or []) if state is not None else []
    cur_idx = -1
    try:
        cur_idx = owner.tab_bar.currentIndex()
    except Exception:
        pass

    count = max(len(views), len(state_tabs))
    for i in range(count):
        view = views[i] if i < len(views) else None
        tab = state_tabs[i] if i < len(state_tabs) else None
        title = getattr(tab, "title", "") if tab is not None else ""
        if not title and view is not None and hasattr(view, "title"):
            try:
                title = view.title() or ""
            except Exception:
                title = ""
        url = getattr(tab, "url", "") if tab is not None else ""
        if not url and view is not None:
            url = getattr(view, "_suspended_url", "") or getattr(view, "_cat_deferred_url", "") or ""
        tabs_out.append(
            {
                "index": i,
                "id": getattr(tab, "id", f"tab-{i}") if tab is not None else f"tab-{i}",
                "title": (title or "New Tab")[:64],
                "host": _short_host(url),
                "status": _tab_status(owner, i, view, tab),
                "active": i == cur_idx,
            }
        )

    procs = _collect_processes()
    total_rss = round(sum(float(p["rss_mb"]) for p in procs), 1)
    total_cpu = round(sum(float(p["cpu_percent"]) for p in procs), 1)
    return {
        "host_pid": os.getpid(),
        "total_rss_mb": total_rss,
        "total_cpu_percent": total_cpu,
        "tab_count": len(tabs_out),
        "process_count": len(procs),
        "suspended_count": sum(1 for t in tabs_out if t["status"] in ("Suspended", "Frozen", "Deferred", "Discarded")),
        "tabs": tabs_out,
        "processes": procs,
        "psutil_available": psutil is not None,
    }


def suspend_browser_tab(owner: Any, index: int) -> bool:
    """Safely freeze or suspend a background tab without losing its URL."""
    views = getattr(owner, "_views", []) or []
    if not (0 <= index < len(views)):
        return False
    view = views[index]
    if getattr(view, "_is_script_popup", False):
        return False
    url = ""
    state = getattr(owner, "state", None)
    if state is not None and 0 <= index < len(state.tabs):
        url = state.tabs[index].url or ""
    if not url and hasattr(view, "url"):
        try:
            url = view.url().toString()
        except Exception:
            url = ""
    if not url or url.startswith("about:"):
        return False
    if hasattr(view, "page") and view.page():
        try:
            page = view.page()
            ls_cls = getattr(page, "LifecycleState", None)
            if ls_cls is not None and hasattr(ls_cls, "Frozen"):
                page.setLifecycleState(ls_cls.Frozen)
                return True
        except Exception:
            pass
    try:
        from PySide6.QtCore import QUrl
    except ImportError:
        try:
            from PyQt6.QtCore import QUrl  # type: ignore
        except ImportError:
            return False
    try:
        view._suspended_url = url
        view._is_suspended = True
        view.load(QUrl("about:blank"))
        return True
    except Exception:
        return False


def terminate_owned_child_process(pid: int) -> tuple[bool, str]:
    """Terminate a child process only if it belongs to this CAT Browser process tree
    or is a `--type=...` WebView2 worker scoped to CAT Browser's exact profile directory."""
    if psutil is None:
        return False, "psutil is not installed."
    host_pid = os.getpid()
    if pid == host_pid:
        return False, "Refusing to terminate the browser host process."
    try:
        host = psutil.Process(host_pid)
        child_pids = {c.pid for c in host.children(recursive=True)}
        target = psutil.Process(pid)
        allowed = pid in child_pids
        if not allowed:
            try:
                from .platform_shell import default_user_data_dir
                data_dir = default_user_data_dir().strip().lower()
                pname = (target.name() or "").lower()
                cmd = " ".join(target.cmdline() or []).lower()
                if (
                    data_dir
                    and pname in ("msedgewebview2.exe", "msedgewebview2")
                    and data_dir in cmd
                    and "--type=" in cmd
                ):
                    allowed = True
            except Exception:
                allowed = False
        if not allowed:
            return False, f"PID {pid} is not a child of this browser instance."
        target.terminate()
        try:
            target.wait(timeout=1.5)
        except psutil.TimeoutExpired:
            target.kill()
        return True, f"Ended process {pid}."
    except psutil.NoSuchProcess:
        return True, f"Process {pid} already exited."
    except Exception as exc:
        return False, f"Could not end process {pid}: {exc}"


if _QT_BINDING is not None:

    class BrowserTaskManagerDialog(QDialog):
        """Compact, theme-matched Task Manager for CAT Browser (Shift+Esc)."""

        def __init__(self, owner: Any, colors: Optional[Dict[str, str]] = None, parent: Optional[QWidget] = None):
            super().__init__(parent or owner)
            self.owner = owner
            self._colors = dict(
                colors
                or {
                    "bg": "#0f111a",
                    "surface": "#161826",
                    "surface_hover": "#1f2235",
                    "text": "#e4e6f8",
                    "text_muted": "#8d92be",
                    "border": "#2a2d45",
                    "accent": "#7c6bff",
                    "danger": "#f06060",
                }
            )
            self.setWindowTitle("Task Manager — CAT Browser")
            self.resize(740, 480)
            self.setMinimumSize(600, 380)
            self._apply_styles()
            self._build_ui()

            self._refresh_timer = QTimer(self)
            self._refresh_timer.setInterval(1500)
            self._refresh_timer.timeout.connect(self.refresh)

        def _apply_styles(self):
            c = self._colors
            self.setStyleSheet(f"""
                QDialog {{ background: {c['bg']}; color: {c['text']}; }}
                QLabel {{ color: {c['text']}; }}
                QTabWidget::pane {{ border: 1px solid {c['border']}; border-radius: 6px; background: {c['surface']}; }}
                QTabBar::tab {{
                    background: {c['surface']}; color: {c['text_muted']};
                    border: 1px solid {c['border']}; border-bottom: none;
                    padding: 6px 14px; border-radius: 6px 6px 0 0; margin-right: 4px;
                }}
                QTabBar::tab:selected {{ background: {c['surface_hover']}; color: {c['text']}; font-weight: 600; }}
                QTableWidget {{
                    background: {c['surface']}; color: {c['text']};
                    gridline-color: {c['border']}; border: none; font-size: 12px;
                    selection-background-color: {c['accent']}; selection-color: #ffffff;
                }}
                QHeaderView::section {{
                    background: {c['bg']}; color: {c['text_muted']};
                    border: none; border-bottom: 1px solid {c['border']};
                    padding: 5px 8px; font-size: 11px; font-weight: 600;
                }}
                QPushButton {{
                    background: {c['surface_hover']}; color: {c['text']};
                    border: 1px solid {c['border']}; border-radius: 6px;
                    padding: 6px 12px; font-size: 12px;
                }}
                QPushButton:hover {{ border-color: {c['accent']}; }}
                QPushButton#dangerBtn {{ border-color: {c.get('danger', '#f06060')}; color: #ff8e8e; }}
                QPushButton#dangerBtn:hover {{ background: rgba(240, 96, 96, 0.22); }}
            """)

        def _build_ui(self):
            c = self._colors
            root = QVBoxLayout(self)
            root.setContentsMargins(12, 12, 12, 12)
            root.setSpacing(10)

            self.summary_label = QLabel("Sampling browser tasks…")
            self.summary_label.setStyleSheet(
                f"color: {c['text_muted']}; font-size: 12px; padding: 4px 2px;"
            )
            root.addWidget(self.summary_label)

            self.tabs_widget = QTabWidget(self)
            root.addWidget(self.tabs_widget, 1)

            # Tab 1: Open Tabs
            tab_page = QWidget()
            tp_lay = QVBoxLayout(tab_page)
            tp_lay.setContentsMargins(8, 8, 8, 8)
            self.tab_table = QTableWidget(0, 4)
            self.tab_table.setHorizontalHeaderLabels(["#", "Title", "Site", "Status"])
            self.tab_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            self.tab_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
            self.tab_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            self.tab_table.verticalHeader().setVisible(False)
            hdr = self.tab_table.horizontalHeader()
            hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            tp_lay.addWidget(self.tab_table, 1)

            tab_btns = QHBoxLayout()
            self.switch_btn = QPushButton("Switch To")
            self.switch_btn.clicked.connect(self._switch_selected_tab)
            self.reload_btn = QPushButton("Reload Tab")
            self.reload_btn.clicked.connect(self._reload_selected_tab)
            self.suspend_btn = QPushButton("Suspend Tab")
            self.suspend_btn.clicked.connect(self._suspend_selected_tab)
            self.close_tab_btn = QPushButton("Close Tab")
            self.close_tab_btn.setObjectName("dangerBtn")
            self.close_tab_btn.clicked.connect(self._close_selected_tab)
            tab_btns.addWidget(self.switch_btn)
            tab_btns.addWidget(self.reload_btn)
            tab_btns.addWidget(self.suspend_btn)
            tab_btns.addWidget(self.close_tab_btn)
            tab_btns.addStretch(1)
            tp_lay.addLayout(tab_btns)
            self.tabs_widget.addTab(tab_page, "Tabs")

            # Tab 2: Processes
            proc_page = QWidget()
            pp_lay = QVBoxLayout(proc_page)
            pp_lay.setContentsMargins(8, 8, 8, 8)
            self.proc_table = QTableWidget(0, 5)
            self.proc_table.setHorizontalHeaderLabels(["PID", "Role", "Memory (MB)", "CPU (%)", "Status"])
            self.proc_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            self.proc_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
            self.proc_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            self.proc_table.verticalHeader().setVisible(False)
            phdr = self.proc_table.horizontalHeader()
            phdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            phdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            phdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            phdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            phdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
            pp_lay.addWidget(self.proc_table, 1)

            proc_btns = QHBoxLayout()
            self.end_proc_btn = QPushButton("End Child Process")
            self.end_proc_btn.setObjectName("dangerBtn")
            self.end_proc_btn.clicked.connect(self._end_selected_process)
            proc_btns.addWidget(self.end_proc_btn)
            proc_btns.addStretch(1)
            pp_lay.addLayout(proc_btns)
            self.tabs_widget.addTab(proc_page, "Processes")

            # Bottom controls
            foot = QHBoxLayout()
            self.status_note = QLabel("Shift+Esc opens Task Manager. Polling pauses when closed.")
            self.status_note.setStyleSheet(f"color: {c['text_muted']}; font-size: 11px;")
            refresh_btn = QPushButton("Refresh")
            refresh_btn.clicked.connect(self.refresh)
            close_btn = QPushButton("Close")
            close_btn.clicked.connect(self.accept)
            foot.addWidget(self.status_note, 1)
            foot.addWidget(refresh_btn)
            foot.addWidget(close_btn)
            root.addLayout(foot)

        def showEvent(self, event):
            super().showEvent(event)
            self.refresh()
            if not self._refresh_timer.isActive():
                self._refresh_timer.start()

        def hideEvent(self, event):
            self._refresh_timer.stop()
            super().hideEvent(event)

        def closeEvent(self, event):
            self._refresh_timer.stop()
            super().closeEvent(event)

        def reject(self):
            self._refresh_timer.stop()
            super().reject()

        def accept(self):
            self._refresh_timer.stop()
            super().accept()

        def _selected_tab_index(self) -> int:
            row = self.tab_table.currentRow()
            if row < 0:
                return -1
            item = self.tab_table.item(row, 0)
            if item is None:
                return -1
            val = item.data(Qt.ItemDataRole.UserRole)
            return int(val) if val is not None else -1

        def _selected_process_pid(self) -> Optional[int]:
            row = self.proc_table.currentRow()
            if row < 0:
                return None
            item = self.proc_table.item(row, 0)
            if item is None:
                return None
            val = item.data(Qt.ItemDataRole.UserRole)
            return int(val) if val is not None else None

        def refresh(self):
            snap = collect_task_snapshot(self.owner)
            psutil_note = "" if snap["psutil_available"] else "  ·  install psutil for live RAM/CPU"
            self.summary_label.setText(
                f"Host PID {snap['host_pid']}  ·  "
                f"RAM {snap['total_rss_mb']:.1f} MB  ·  "
                f"CPU {snap['total_cpu_percent']:.1f}%  ·  "
                f"{snap['tab_count']} tab(s) ({snap['suspended_count']} paused)  ·  "
                f"{snap['process_count']} process(es){psutil_note}"
            )

            prev_tab = self._selected_tab_index()
            tabs = snap["tabs"]
            self.tab_table.setRowCount(len(tabs))
            for r, t in enumerate(tabs):
                idx_item = QTableWidgetItem(str(t["index"] + 1))
                idx_item.setData(Qt.ItemDataRole.UserRole, t["index"])
                title_item = QTableWidgetItem(t["title"])
                host_item = QTableWidgetItem(t["host"])
                status_item = QTableWidgetItem(t["status"])
                self.tab_table.setItem(r, 0, idx_item)
                self.tab_table.setItem(r, 1, title_item)
                self.tab_table.setItem(r, 2, host_item)
                self.tab_table.setItem(r, 3, status_item)
                if t["index"] == prev_tab:
                    self.tab_table.selectRow(r)

            prev_pid = self._selected_process_pid()
            procs = snap["processes"]
            self.proc_table.setRowCount(len(procs))
            for r, p in enumerate(procs):
                pid_item = QTableWidgetItem(str(p["pid"]))
                pid_item.setData(Qt.ItemDataRole.UserRole, p["pid"])
                role_item = QTableWidgetItem(p["role"])
                rss_item = QTableWidgetItem(f"{p['rss_mb']:.1f}")
                cpu_item = QTableWidgetItem(f"{p['cpu_percent']:.1f}")
                status_item = QTableWidgetItem(p["status"])
                self.proc_table.setItem(r, 0, pid_item)
                self.proc_table.setItem(r, 1, role_item)
                self.proc_table.setItem(r, 2, rss_item)
                self.proc_table.setItem(r, 3, cpu_item)
                self.proc_table.setItem(r, 4, status_item)
                if p["pid"] == prev_pid:
                    self.proc_table.selectRow(r)

        def _switch_selected_tab(self):
            idx = self._selected_tab_index()
            if idx >= 0 and hasattr(self.owner, "tab_bar"):
                self.owner.tab_bar.setCurrentIndex(idx)
                self.refresh()

        def _reload_selected_tab(self):
            idx = self._selected_tab_index()
            views = getattr(self.owner, "_views", []) or []
            if 0 <= idx < len(views):
                v = views[idx]
                if hasattr(v, "reload"):
                    try:
                        v.reload()
                        self.status_note.setText(f"Reloaded tab {idx + 1}.")
                    except Exception as exc:
                        self.status_note.setText(f"Reload failed: {exc}")
                self.refresh()

        def _suspend_selected_tab(self):
            idx = self._selected_tab_index()
            if idx >= 0:
                ok = suspend_browser_tab(self.owner, idx)
                self.status_note.setText(
                    f"Paused tab {idx + 1}." if ok else f"Tab {idx + 1} cannot be paused (auth popup, blank, or home)."
                )
                self.refresh()

        def _close_selected_tab(self):
            idx = self._selected_tab_index()
            if idx >= 0 and hasattr(self.owner, "_close_tab"):
                self.owner._close_tab(idx)
                self.status_note.setText(f"Closed tab {idx + 1}.")
                self.refresh()

        def _end_selected_process(self):
            pid = self._selected_process_pid()
            if pid is None:
                return
            if pid == os.getpid():
                self.status_note.setText("Cannot terminate the browser host process.")
                return
            reply = QMessageBox.question(
                self,
                "End Child Process",
                f"End Chromium child process PID {pid}? Affected tabs can be reloaded.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.Yes:
                ok, msg = terminate_owned_child_process(pid)
                self.status_note.setText(msg if ok else f"Error: {msg}")
                self.refresh()
else:
    class BrowserTaskManagerDialog:  # type: ignore
        def __init__(self, *args, **kwargs):
            raise ImportError("Qt binding required for BrowserTaskManagerDialog")
