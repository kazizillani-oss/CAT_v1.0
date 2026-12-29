"""
CAT Browser Launcher - creates CAT's own browser window.

Entry point for CAT's embedded browser subsystem.
Creates a QWebEngineView-based browser window (same process).

Usage:
  from calc_terminal.host.launcher import launch_cat_host, can_launch_host
"""

from __future__ import annotations

import os
import sys
import pathlib
from .diagnostics import install_diagnostics, install_qt_message_handler, log_exception

install_diagnostics()

def _has_module(name: str) -> bool:
    try:
        __import__(name)
        return True
    except ImportError:
        return False


def can_launch_host() -> bool:
    return _has_module("wryview") or _has_module("PySide6") or _has_module("PyQt6") or _has_module("playwright")


def get_host_status() -> dict:
    engines = []
    if _has_module("wryview"):
        engines.append("wryview (OS-native WebView2 / WKWebView / WebKitGTK)")
    if _has_module("PySide6"):
        engines.append("PySide6 (legacy fallback)")
    if _has_module("PyQt6"):
        engines.append("PyQt6 (legacy fallback)")
    if _has_module("playwright"):
        engines.append("Playwright (optional fallback)")
    return {
        "available": bool(engines),
        "engines": engines,
        "preferred": engines[0] if engines else None,
        "reason": "ready" if engines else "no browser engine - install: pip install wryview httpx h2",
        "webview2_runtime": _webview2_runtime_version(),
    }


def _webview2_runtime_version() -> str:
    if sys.platform != "win32":
        return ""
    try:
        import winreg
        for path in [
            r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
            r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
        ]:
            try:
                k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path)
                pv, _ = winreg.QueryValueEx(k, "pv")
                winreg.CloseKey(k)
                return str(pv)
            except FileNotFoundError:
                continue
    except Exception:
        pass
    return ""


_PENDING_VERIFICATION_PATH = pathlib.Path.home() / ".cat_pending_verification.json"
_AUTH_BROWSER_PID_PATH = pathlib.Path.home() / ".cat_auth_browser.pid"


def record_auth_browser_pid(pid: int) -> None:
    """Persist the CAT Browser PID launched/reused for connector authentication."""
    try:
        pid_i = int(pid or 0)
        if pid_i > 0 and pid_i != os.getpid():
            _AUTH_BROWSER_PID_PATH.write_text(str(pid_i), encoding="utf-8")
    except Exception:
        pass


def close_auth_browser(timeout: float = 2.5) -> bool:
    """Gracefully close the CAT Browser window used for connector verification.

    Strictly targets ONLY the tracked auth browser PID (never unrelated apps).
    Sends WM_CLOSE / SIGTERM first so session/cookies flush, then falls back to
    terminating the tracked process tree if it has not exited within `timeout`.
    """
    import json
    import subprocess
    import time

    pid = 0
    try:
        if _AUTH_BROWSER_PID_PATH.exists():
            raw = _AUTH_BROWSER_PID_PATH.read_text(encoding="utf-8", errors="ignore").strip()
            if raw.isdigit():
                pid = int(raw)
    except Exception:
        pid = 0

    hb_path = pathlib.Path.home() / ".cat_browser_heartbeat"
    hb_pid = 0
    if hb_path.exists():
        try:
            raw_hb = hb_path.read_text(encoding="utf-8", errors="ignore").strip()
            if raw_hb.startswith("{"):
                data = json.loads(raw_hb)
                if (time.time() - float(data.get("ts", 0))) < 10.0:
                    hb_pid = int(data.get("pid", 0))
        except Exception:
            hb_pid = 0

    if pid <= 0:
        pid = hb_pid

    # Clean stale verification markers regardless of PID state
    for p in (
        _AUTH_BROWSER_PID_PATH,
        _PENDING_VERIFICATION_PATH,
        pathlib.Path.home() / ".cat_pending_verification.tmp",
    ):
        try:
            p.unlink(missing_ok=True)
        except Exception:
            pass

    if pid <= 0 or pid == os.getpid() or not _is_pid_alive(pid):
        return False

    closed = False
    if sys.platform == "win32":
        # 1. Polite WM_CLOSE to all windows owned by the auth browser PID
        try:
            import ctypes
            user32 = ctypes.windll.user32
            WM_CLOSE = 0x0010

            def _close_cb(hwnd, extra):
                lp = ctypes.c_ulong()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(lp))
                if lp.value == pid:
                    user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                    extra.append(hwnd)
                return True

            WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.py_object)
            user32.EnumWindows.argtypes = [WNDENUMPROC, ctypes.py_object]
            user32.EnumWindows.restype = ctypes.c_bool
            matched: list = []
            user32.EnumWindows(WNDENUMPROC(_close_cb), matched)
        except Exception:
            pass

        deadline = time.monotonic() + max(0.2, float(timeout))
        while time.monotonic() < deadline:
            if not _is_pid_alive(pid):
                closed = True
                break
            time.sleep(0.15)

        if not closed and _is_pid_alive(pid):
            try:
                subprocess.run(
                    ["taskkill", "/T", "/F", "/PID", str(pid)],
                    timeout=5,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                closed = True
            except Exception:
                pass
    else:
        import signal
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            closed = True
        deadline = time.monotonic() + max(0.2, float(timeout))
        while not closed and time.monotonic() < deadline:
            if not _is_pid_alive(pid):
                closed = True
                break
            time.sleep(0.15)
        if not closed and _is_pid_alive(pid):
            try:
                os.kill(pid, signal.SIGKILL)
                closed = True
            except OSError:
                closed = True

    if hb_pid == pid or not _is_pid_alive(hb_pid):
        try:
            hb_path.unlink(missing_ok=True)
        except Exception:
            pass
    return closed

def _store_pending_verification(url: str):
    try:
        import json, time
        payload = json.dumps({"url": url, "ts": time.time()})
        tmp_p = pathlib.Path.home() / ".cat_pending_verification.tmp"
        tmp_p.write_text(payload, encoding="utf-8")
        tmp_p.replace(_PENDING_VERIFICATION_PATH)
    except Exception:
        try:
            _PENDING_VERIFICATION_PATH.write_text(
                json.dumps({"url": url, "ts": time.time()}), encoding="utf-8"
            )
        except Exception:
            pass


def _has_intel_hybrid_d3d11_driver() -> bool:
    """Detect Intel Xe/UHD driver (igd10um64xe.DLL) on Windows without spawning subprocesses."""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as key:
            for i in range(16):
                try:
                    sub_name = winreg.EnumKey(key, i)
                    with winreg.OpenKey(key, sub_name) as sub:
                        desc, _ = winreg.QueryValueEx(sub, "DriverDesc")
                        if "intel" in str(desc).lower():
                            return True
                except OSError:
                    continue
    except Exception:
        pass
    return False


def get_optimal_chromium_flags() -> str:
    """Helium-inspired fast, telemetry-free Chromium flags hardened against Intel D3D11 crashes."""
    flags = [
        "--no-default-browser-check",
        "--disable-dev-shm-usage",
        # Keep NetworkServiceInProcess2 enabled (QtWebEngine 6.11 requires it).
        # Disable Vulkan & WebGPU to avoid 'Failed to create WebGPU Context Provider'
        # and hybrid-GPU swap-chain faults on Intel/NVIDIA Windows laptops.
        "--disable-features=CalculateNativeWinOcclusion,Translate,OptimizationHints,Vulkan,WebGPU",
        "--disable-unsafe-webgpu",
        "--disable-logging",
        "--disable-blink-features=AutomationControlled",
        # Helium / ungoogled-chromium inspired zero-bloat & fast networking flags
        "--disable-background-networking",
        "--disable-component-update",
        "--disable-sync",
        "--disable-domain-reliability",
        "--disable-client-side-phishing-detection",
        "--disable-default-apps",
        "--no-pings",
        "--enable-quic",
        "--enable-tcp-fast-open",
    ]
    # Do not pass --no-sandbox on Windows to avoid triggering Cloudflare/Google anti-bot CAPTCHAs.
    # Only root on Linux strictly requires --no-sandbox to start Chromium.
    if getattr(os, "geteuid", None) is not None and os.geteuid() == 0:
        flags.append("--no-sandbox")

    # Use Windows' standard default Direct3D 11 ANGLE path (same backend Chrome,
    # Brave, Edge, Helium, and Firefox use). Disable Skia GPU rasterization and
    # cap tile pool memory: benchmarked on Intel UHD D3D11, this slashed scroll
    # RAM spikes on heavy docs pages from +840 MB to +260 MB while keeping
    # hardware D3D11 compositing and WebGL 2.0 active.
    if sys.platform == "win32":
        flags.append("--use-gl=angle")
        flags.append("--use-angle=d3d11")
        flags.append("--disable-gpu-rasterization")
        flags.append("--force-gpu-mem-available-mb=128")

    # Adapt V8 heap limit dynamically to system hardware specifications
    v8_mb = 1024
    prof = None
    try:
        from ..hardware_analyzer import HardwareAnalyzer
        prof = HardwareAnalyzer.analyze()
        if prof is not None:
            ram = getattr(prof, "ram_total_gb", 8.0) or 8.0
            if ram >= 16.0:
                v8_mb = 2048
            elif ram < 4.0:
                v8_mb = 512
    except Exception:
        pass
    flags.append(f"--js-flags=--max-old-space-size={v8_mb}")
    if os.environ.get("CAT_BROWSER_GPU_COMPOSITING", "").lower() == "compat":
        # Used only after the supervised GPU-composited browser process faults.
        # Chromium keeps other GPU APIs available while using software compositing.
        flags.append("--disable-gpu-compositing")

    is_low_end = False
    if os.environ.get("CAT_ECO_MODE") == "1":
        is_low_end = True
    elif prof is not None:
        is_low_end = (
            not getattr(prof, "has_gpu", True)
            or (getattr(prof, "ram_total_gb", 8.0) is not None and getattr(prof, "ram_total_gb", 8.0) < 4.0)
            or (getattr(prof, "cpu_threads", 4) is not None and getattr(prof, "cpu_threads", 4) <= 2)
            or getattr(prof, "ai_capability", "") == "LIMITED"
            or getattr(getattr(prof, "local_ai_tier", None), "value", str(getattr(prof, "local_ai_tier", ""))) == "LIMITED"
        )
    elif (os.cpu_count() or 4) <= 2:
        is_low_end = True

    if is_low_end:
        flags.append("--enable-low-end-device-mode")
        flags.append("--renderer-process-limit=1")
        flags.append("--num-raster-threads=1")
    else:
        flags.append("--renderer-process-limit=4")
        flags.append("--num-raster-threads=2")

    return " ".join(flags)


def _ensure_qt_app():
    """Create or get existing QApplication. Returns (app, created_new)."""
    # Fix Qt WebEngine cache permission errors
    import tempfile
    _cache_path = os.path.join(tempfile.gettempdir(), "cat_qt_cache")
    os.makedirs(_cache_path, exist_ok=True)
    os.environ["QTWEBENGINE_CACHE_PATH"] = _cache_path
    
    # Standard default graphics backend on Windows (D3D11) — matches Chrome, Brave, Edge, Helium.
    if sys.platform == "win32":
        os.environ.setdefault("QSG_RHI_BACKEND", "d3d11")
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = get_optimal_chromium_flags()
    if sys.platform.startswith("linux") and hasattr(os, "geteuid") and os.geteuid() == 0:
        os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

    try:
        from PySide6.QtCore import QCoreApplication, Qt
        from PySide6.QtWidgets import QApplication
    except ImportError:
        from PyQt6.QtCore import QCoreApplication, Qt  # type: ignore
        from PyQt6.QtWidgets import QApplication  # type: ignore

    # AA_ShareOpenGLContexts prevents surface tearing and flicker
    try:
        if hasattr(Qt.ApplicationAttribute, "AA_ShareOpenGLContexts"):
            QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
        # On Windows, Direct3D 11 via ANGLE is rock-solid and eliminates OpenGL ICD driver flickering.
        # Only use desktop OpenGL if on Linux or explicitly requested.
        if sys.platform != "win32" and hasattr(Qt.ApplicationAttribute, "AA_UseDesktopOpenGL"):
            QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_UseDesktopOpenGL, True)
    except Exception:
        pass

    # On Windows, register explicit AppUserModelID BEFORE any window / QApplication is created
    # so Windows Shell groups and shows CAT Browser with its own identity instead of Python.exe
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("kazizillani.cat.browser.v08")
        except Exception:
            pass

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
        # Apply official CAT Browser icon to application instance early
        try:
            from ..terminal_identity import get_browser_icon_path
            ico = get_browser_icon_path()
            if ico and os.path.isfile(ico):
                try:
                    from PySide6.QtGui import QIcon
                except ImportError:
                    from PyQt6.QtGui import QIcon  # type: ignore
                app.setWindowIcon(QIcon(ico))
        except Exception:
            pass
        install_qt_message_handler()
        return app, True
    install_qt_message_handler()
    return app, False


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        try:
            import ctypes, ctypes.wintypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if h:
                code = ctypes.wintypes.DWORD()
                ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
                ctypes.windll.kernel32.CloseHandle(h)
                return code.value == 259
            return False
        except Exception:
            return False
    else:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False


def launch_cat_host(
    start_browser_url: str | None = None,
    start_mode: str = "terminal",
    repl=None,
    block: bool = True,
    track_for_auth: bool = False,
) -> int:
    """Launch CAT's own browser window.

    block=True:  creates app + window + runs event loop (BLOCKS until closed).
    block=False: navigates existing window to URL (no new app, returns fast).
    """
    if start_browser_url in ("workspace", "--workspace", "cat workspace", "fatty", "--fatty", "cat web"):
        start_browser_url = "about:home"
        start_mode = "browser"
    elif start_browser_url in ("agent-browser", "--agent-browser", "agent", "vercel", "about:agent-browser"):
        start_browser_url = "about:agent-browser"
        start_mode = "browser"
    elif start_browser_url in ("obscura", "--obscura", "stealth", "privacy", "about:obscura"):
        start_browser_url = "about:obscura"
        start_mode = "browser"
    elif start_browser_url in ("terminal", "--terminal", "cli", "--cli", "console", "cat terminal", "about:cat-cli"):
        start_browser_url = "about:home"
        start_mode = "browser"
    elif start_browser_url in ("viewer", "--viewer", "about:viewer"):
        start_browser_url = "about:home"
        start_mode = "browser"
    elif start_browser_url in ("fomoji", "--fomoji", "login", "auth"):
        start_browser_url = "http://localhost:3000/home.html"
        start_mode = "browser"

    if start_browser_url:
        try:
            p = pathlib.Path(start_browser_url).expanduser()
            if p.exists() and p.is_file():
                start_browser_url = p.resolve().as_uri()
                start_mode = "browser"
        except Exception:
            pass

    if start_browser_url and "8765" in start_browser_url:
        try:
            import threading
            from ..web.server import ensure_fatty_server, is_server_running
            if not is_server_running(timeout=0.2):
                threading.Thread(target=lambda: ensure_fatty_server(timeout=3.0, auto_start=True), daemon=True).start()
        except Exception:
            pass

    if start_browser_url and ("3000" in start_browser_url or "fomoji" in start_browser_url):
        try:
            from ..fomoji_manager import check_server_reachable, initialize_fomoji_subsystem
            if not check_server_reachable(timeout=0.8):
                initialize_fomoji_subsystem(interactive=False)
        except Exception:
            pass

    url = start_browser_url or "about:home"
    if start_browser_url or start_mode == "browser" or not block:
        _store_pending_verification(url)
        # 1. Check if running in current process
        try:
            try:
                from PySide6.QtWidgets import QApplication as _QApp
            except ImportError:
                from PyQt6.QtWidgets import QApplication as _QApp  # type: ignore
            app = _QApp.instance()
            if app is not None:
                for w in app.topLevelWidgets():
                    try:
                        if hasattr(w, "navigate"):
                            w.navigate(url)
                            if hasattr(w, "_bring_to_front"):
                                w._bring_to_front()
                            else:
                                w.show()
                                w.raise_()
                                w.activateWindow()
                            return 0
                    except Exception:
                        continue
        except Exception:
            pass

        # 2. Check if an external CAT Browser process is actively running (heartbeat within 3.5s)
        try:
            import time, json
            hb_path = pathlib.Path.home() / ".cat_browser_heartbeat"
            if hb_path.exists():
                is_running = False
                hwnd = 0
                try:
                    raw = hb_path.read_text(encoding="utf-8").strip()
                    if raw:
                        if raw.startswith("{"):
                            data = json.loads(raw)
                            hb_ts = float(data.get("ts", 0))
                            pid = int(data.get("pid", 0))
                            hwnd = int(data.get("hwnd", 0))
                        else:
                            hb_ts = float(raw)
                            pid = 0
                        if (time.time() - hb_ts) < 3.5:
                            if pid > 0:
                                is_running = _is_pid_alive(pid)
                            else:
                                is_running = False
                except Exception:
                    is_running = False

                if is_running:
                    # Active window will pick up _store_pending_verification within 250ms
                    # On Windows, strictly verify that a visible window exists before returning 0!
                    if sys.platform == "win32":
                        try:
                            import ctypes
                            user32 = ctypes.windll.user32
                            if hwnd > 0 and (not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd)):
                                hwnd = 0
                            if hwnd <= 0 and pid > 0:
                                def _enum_cb(h, extra):
                                    lp = ctypes.c_ulong()
                                    user32.GetWindowThreadProcessId(h, ctypes.byref(lp))
                                    if lp.value == pid and user32.IsWindowVisible(h):
                                        extra.append(h)
                                        return False
                                    return True
                                WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.py_object)
                                found = []
                                user32.EnumWindows.argtypes = [WNDENUMPROC, ctypes.py_object]
                                user32.EnumWindows.restype = ctypes.c_bool
                                user32.EnumWindows(WNDENUMPROC(_enum_cb), found)
                                if found:
                                    hwnd = found[0]

                            if hwnd > 0 and user32.IsWindow(hwnd) and user32.IsWindowVisible(hwnd):
                                if track_for_auth and pid > 0:
                                    record_auth_browser_pid(pid)
                                kernel32 = ctypes.windll.kernel32
                                if user32.IsIconic(hwnd):
                                    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                                fg_hwnd = user32.GetForegroundWindow()
                                if fg_hwnd != hwnd:
                                    fg_thread = user32.GetWindowThreadProcessId(fg_hwnd, None) if fg_hwnd else 0
                                    cur_thread = kernel32.GetCurrentThreadId()
                                    attached = False
                                    if fg_thread and fg_thread != cur_thread:
                                        attached = bool(user32.AttachThreadInput(cur_thread, fg_thread, True))
                                    if hasattr(user32, "SwitchToThisWindow"):
                                        user32.SwitchToThisWindow(hwnd, True)
                                    user32.BringWindowToTop(hwnd)
                                    user32.SetForegroundWindow(hwnd)
                                    if attached:
                                        user32.AttachThreadInput(cur_thread, fg_thread, False)
                                return 0
                            else:
                                # No visible window found — dead/ghost background process, spawn fresh window!
                                is_running = False
                                hb_path.unlink(missing_ok=True)
                        except Exception:
                            is_running = False
                            hb_path.unlink(missing_ok=True)
                    else:
                        if track_for_auth and pid > 0:
                            record_auth_browser_pid(pid)
                        return 0
                else:
                    # Stale heartbeat file from dead/crashed process -> clean it up
                    hb_path.unlink(missing_ok=True)
        except Exception:
            pass

    if not block:
        # 3. No active CAT Browser window found -> spawn in background
        has_qt = _has_module("PySide6") or _has_module("PyQt6")
        if has_qt:
            import subprocess
            exe = sys.executable
            if sys.platform == "win32":
                pw = exe.replace("python.exe", "pythonw.exe")
                if os.path.exists(pw):
                    exe = pw
            # Source-checkout support only: a pip-installed CAT already has
            # `calc_terminal` importable, so never force PYTHONPATH/cwd to a
            # repo path that does not exist on the user's machine.
            candidate_root = pathlib.Path(__file__).resolve().parent.parent.parent
            is_source_checkout = (candidate_root / "calc_terminal").is_dir() and (
                candidate_root / "main.py"
            ).exists()
            env = os.environ.copy()
            popen_kwargs: dict = {}
            if is_source_checkout:
                ws_root = str(candidate_root)
                ppath = env.get("PYTHONPATH", "")
                env["PYTHONPATH"] = ws_root + (os.pathsep + ppath if ppath else "")
                popen_kwargs["cwd"] = ws_root
            mod = "calc_terminal.browser_gui.wry_browser" if _has_module("wryview") else "calc_terminal.host.supervisor"
            cmd = [exe, "-m", mod, "--url", url]
            creationflags = 0
            if sys.platform == "win32":
                creationflags = subprocess.CREATE_NEW_PROCESS_GROUP
            try:
                proc = subprocess.Popen(
                    cmd,
                    env=env,
                    creationflags=creationflags,
                    close_fds=(sys.platform != "win32"),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    **popen_kwargs,
                )
                if track_for_auth and getattr(proc, "pid", None):
                    record_auth_browser_pid(proc.pid)
                return 0
            except Exception as e:
                print(f"[CAT Browser] failed to spawn background browser: {e}", file=sys.stderr)
        return 0

    backend_pref = os.environ.get("CAT_BROWSER_BACKEND", "").lower().strip()
    if backend_pref == "playwright" and _has_module("playwright"):
        try:
            from ..browser_gui.playwright_browser import launch_playwright_browser
            return launch_playwright_browser(url)
        except Exception:
            pass

    # Primary engine: wryview (OS-native WebView2 / WKWebView / WebKitGTK, zero QtWebEngine,
    # zero bundled browser, zero extensions).
    if backend_pref != "qt" and _has_module("wryview"):
        from ..browser_gui.wry_browser import launch_wry_browser
        return launch_wry_browser(url)

    # Legacy fallback only when explicitly requested or wryview is unavailable.
    has_qt = _has_module("PySide6") or _has_module("PyQt6")
    if has_qt and backend_pref == "qt":
        return _launch_with_qt(start_browser_url, start_mode, repl)

    if _has_module("playwright"):
        from ..browser_gui.playwright_browser import launch_playwright_browser
        return launch_playwright_browser(url)

    print("\n[CAT Browser] No browser engine found.", file=sys.stderr)
    print("Install wryview for OS-native WebView rendering:", file=sys.stderr)
    print("  pip install wryview httpx h2", file=sys.stderr)
    return 2


def _launch_with_qt(start_browser_url, start_mode, repl) -> int:
    """Create the browser window AND run the event loop. BLOCKS until closed."""
    try:
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = get_optimal_chromium_flags()
        app, created = _ensure_qt_app()

        initial_url = start_browser_url if (start_mode == "browser" or start_browser_url) else None
        if start_mode == "browser":
            # Dedicated Arc/Zen-style in-built personal browser
            from ..browser_gui.qt_browser import CATBrowserWindow
            w = CATBrowserWindow(start_url=initial_url)
        else:
            try:
                from .desktop import CATDesktopWindow
                w = CATDesktopWindow(repl=repl, start_browser_url=initial_url)
            except Exception:
                log_exception("desktop_window_creation_failed", fallback="standalone_qt_browser")
                # Fallback to standalone Qt browser window if Desktop wrapper has an issue
                from ..browser_gui.qt_browser import CATBrowserWindow
                w = CATBrowserWindow(start_url=initial_url)

        w.show()
        try:
            if hasattr(w, "_bring_to_front"):
                w._bring_to_front()
            else:
                w.raise_()
                w.activateWindow()
        except Exception:
            pass

        if created:
            return app.exec()  # type: ignore
        return 0
    except Exception as e:
        log_exception("browser_launch_failed")
        import traceback
        print(f"[CAT Browser] launch failed: {e}", file=sys.stderr)
        traceback.print_exc()
        return 1


def create_browser_window(start_browser_url=None, start_mode="browser", repl=None):
    """Create the browser window WITHOUT starting the event loop.

    Returns (app, window, created_new).
    Caller MUST call app.exec() after setting up other Qt objects.
    """
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = get_optimal_chromium_flags()
    app, created = _ensure_qt_app()

    from .desktop import CATDesktopWindow
    initial_url = start_browser_url if (start_mode == "browser" or start_browser_url) else None
    w = CATDesktopWindow(repl=repl, start_browser_url=initial_url)
    w.show()
    try:
        w.raise_()
        w.activateWindow()
    except Exception:
        pass
    return app, w, created


def main():
    import argparse
    p = argparse.ArgumentParser(description="CAT Browser - embedded Chromium")
    p.add_argument("url_pos", nargs="?", default=None, help="URL or file to open (positional)")
    p.add_argument("--url", default=None, help="URL or file to open")
    p.add_argument("--mode", choices=["terminal", "browser"], default="browser")
    p.add_argument("--no-block", action="store_true")
    p.add_argument("--status", action="store_true")
    p.add_argument("--workspace", action="store_true", help="Open CAT Workspace interface")
    p.add_argument("--fatty", action="store_true", help="Open CAT Workspace interface (alias)")
    p.add_argument("--backend", choices=["auto", "wryview", "qt", "playwright"], default="auto", help="Browser engine backend")
    p.add_argument("--terminal", action="store_true", help="Open CAT CLI Web Terminal")
    p.add_argument("--fomoji", action="store_true", help="Open Fomoji Portal")
    p.add_argument("--viewer", action="store_true", help="Open Document & Media Viewer")
    args, unknown = p.parse_known_args()

    if args.backend and args.backend != "auto":
        os.environ["CAT_BROWSER_BACKEND"] = args.backend

    if args.status:
        import json
        print(json.dumps(get_host_status(), indent=2))
        return 0

    start_url = args.url or args.url_pos
    if args.terminal:
        start_url = "about:home"
        args.mode = "browser"
    elif args.fomoji:
        start_url = "http://localhost:3000/home.html"
        args.mode = "browser"
    elif args.viewer:
        start_url = "http://localhost:8765/viewer.html"
        args.mode = "browser"
    elif args.workspace or args.fatty:
        start_url = "http://localhost:8765/"
        args.mode = "browser"
    elif start_url and "localhost" in start_url and args.mode == "terminal":
        args.mode = "browser"

    sys.exit(launch_cat_host(
        start_browser_url=start_url,
        start_mode=args.mode,
        block=not args.no_block,
    ))


if __name__ == "__main__":
    main()
