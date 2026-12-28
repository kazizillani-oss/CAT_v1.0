"""
calc_terminal/terminal_identity.py
==================================
Centralized Terminal & Tab Identity management for CAT CLI.

Guarantees that the active terminal tab and window title display:
    🐱 CAT CLI  (or CAT CLI)
across Windows Terminal, Command Prompt (cmd.exe), PowerShell, and POSIX
terminals, preventing generic host shell names ('Command Prompt',
'PowerShell', 'cmd.exe', 'pwsh') from leaking or polluting the tab/window.

Features:
  - Emits UTF-8 OSC 0 and OSC 2 escape sequences safely without Windows cp1252 crashes.
  - Calls Win32 kernel32.SetConsoleTitleW for conhost / ConPTY consistency.
  - Loads and sets the official CAT logo (.ico) via WM_SETICON on the console HWND.
  - Detects and registers the CAT CLI profile in Windows Terminal settings.json.
  - Runs a lightweight TitleGuard daemon thread to recover if external processes
    (e.g. child cmd.exe / npm / git) overwrite the console title.
"""

import atexit
import base64
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from typing import Any, Dict, Optional, Tuple

BRAND_NAME = "CAT CLI"
BRAND_EMOJI = "🐱"
DEFAULT_TITLE = f"{BRAND_EMOJI} {BRAND_NAME}"
PLAIN_TITLE = BRAND_NAME
WT_CAT_GUID = "{a3f2b4c1-d8e7-4f9a-8b1c-3d5e7f9a2b4c}"

_current_active_title: str = DEFAULT_TITLE
_current_active_cwd: str = ""
_is_working: bool = False
_last_wt_hook_key: str = ""
_last_status_sig: Optional[Tuple[Any, ...]] = None
_title_guard_thread: Optional[threading.Thread] = None
_title_guard_stop_event = threading.Event()
_title_guard_lock = threading.Lock()
_title_saved: bool = False


def _get_local_appdata_dir() -> str:
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        base = os.path.join(local_app, "CCT")
    else:
        base = os.path.expanduser("~/.cct")
    try:
        os.makedirs(base, exist_ok=True)
    except Exception:
        pass
    return base


def get_icon_path() -> Optional[str]:
    """Return the absolute path to the multi-resolution CAT .ico file (main CAT CLI logo),
    refreshing the stable Windows Terminal copy from the installed package."""
    local_dir = _get_local_appdata_dir()
    local_ico = os.path.join(local_dir, "cat.ico")
    pkg_dir = os.path.dirname(os.path.abspath(__file__))
    local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
    candidates = [
        os.path.join(pkg_dir, "cat.ico"),
        os.path.join(pkg_dir, "web", "static", "icons", "cat.ico"),
        os.path.join(local_app, "Programs", "CAT", "lib", "calc_terminal", "cat.ico"),
    ]
    for c in candidates:
        if os.path.isfile(c) and os.path.getsize(c) > 0:
            # Keep Windows Terminal's stable profile path synchronized after upgrades.
            try:
                import shutil
                os.makedirs(local_dir, exist_ok=True)
                if os.path.abspath(c) != os.path.abspath(local_ico):
                    shutil.copy2(c, local_ico)
                if os.path.isfile(local_ico) and os.path.getsize(local_ico) > 0:
                    return os.path.abspath(local_ico)
            except Exception:
                pass
            return os.path.abspath(c)

    # A previously copied icon remains usable if this is a partial install.
    if os.path.isfile(local_ico) and os.path.getsize(local_ico) > 0:
        return os.path.abspath(local_ico)

    # Last-resort generation for partial installs that only contain the PNG.
    png_source = os.path.join(pkg_dir, "cat.png")
    if not os.path.isfile(png_source):
        png_source = os.path.join(pkg_dir, "web", "static", "icons", "icon-512.png")
    if os.path.isfile(png_source):
        try:
            from PIL import Image
            img = Image.open(png_source)
            sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
            img.save(local_ico, sizes=sizes)
            return os.path.abspath(local_ico)
        except Exception:
            pass

    return None


def set_process_app_user_model_id(app_id: str = "kazizillani.cat.cli.v08") -> bool:
    """Explicitly set Windows AppUserModelID so the Windows taskbar displays our custom icon
    rather than Python's default interpreter icon."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(str(app_id))
        return True
    except Exception:
        return False


def get_browser_icon_path() -> Optional[str]:
    """Return the absolute path to the current multi-resolution CAT Browser icon."""
    local_dir = _get_local_appdata_dir()
    local_ico = os.path.join(local_dir, "cat_browser.ico")
    pkg_dir = os.path.dirname(os.path.abspath(__file__))
    local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
    candidates = [
        os.path.join(pkg_dir, "cat_browser.ico"),
        os.path.join(pkg_dir, "web", "static", "icons", "cat_browser.ico"),
        os.path.join(local_app, "Programs", "CAT", "cat_browser.ico"),
    ]
    for c in candidates:
        if os.path.isfile(c) and os.path.getsize(c) > 0:
            try:
                import shutil
                os.makedirs(local_dir, exist_ok=True)
                if os.path.abspath(c) != os.path.abspath(local_ico):
                    shutil.copy2(c, local_ico)
                if os.path.isfile(local_ico) and os.path.getsize(local_ico) > 0:
                    return os.path.abspath(local_ico)
            except Exception:
                pass
            return os.path.abspath(c)
    if os.path.isfile(local_ico) and os.path.getsize(local_ico) > 0:
        return os.path.abspath(local_ico)
    return None


def apply_console_icon(ico_path: Optional[str] = None) -> bool:
    """Set the Windows console window and taskbar icon via Win32 WM_SETICON and AppUserModelID."""
    if sys.platform != "win32":
        return False
    set_process_app_user_model_id("kazizillani.cat.cli.v08")
    try:
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        user32 = ctypes.WinDLL("user32", use_last_error=True)

        kernel32.GetConsoleWindow.restype = wintypes.HWND
        user32.LoadImageW.argtypes = (
            wintypes.HANDLE, wintypes.LPCWSTR, wintypes.UINT,
            ctypes.c_int, ctypes.c_int, wintypes.UINT,
        )
        user32.LoadImageW.restype = wintypes.HANDLE
        user32.SendMessageW.argtypes = (
            wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t,
        )
        user32.SendMessageW.restype = ctypes.c_ssize_t

        hwnd = kernel32.GetConsoleWindow()
        if not hwnd:
            return False

        if not ico_path:
            ico_path = get_icon_path()
        if not ico_path or not os.path.isfile(ico_path):
            return False

        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x00000010
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1

        # The multi-size ICO supplies crisp 16px and 32px console/window icons;
        # Shell and Windows Terminal can select larger embedded sizes as needed.
        hicon_small = user32.LoadImageW(None, ico_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        hicon_big = user32.LoadImageW(None, ico_path, IMAGE_ICON, 32, 32, LR_LOADFROMFILE)

        success = False
        if hicon_small:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon_small)
            success = True
        if hicon_big:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, hicon_big)
            success = True
        return success
    except Exception:
        return False


def apply_browser_taskbar_icon(hwnd: int, ico_path: Optional[str] = None) -> bool:
    """Set the Windows taskbar and window icon for CAT Browser via Win32 WM_SETICON,
    class icons, and SetCurrentProcessExplicitAppUserModelID."""
    if sys.platform != "win32" or hwnd <= 0:
        return False
    set_process_app_user_model_id("CAT.Browser.App.v1")
    if not ico_path:
        ico_path = get_browser_icon_path()
    if not ico_path or not os.path.isfile(ico_path):
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.LoadImageW.argtypes = (
            wintypes.HANDLE, wintypes.LPCWSTR, wintypes.UINT,
            ctypes.c_int, ctypes.c_int, wintypes.UINT,
        )
        user32.LoadImageW.restype = wintypes.HANDLE
        user32.SendMessageW.argtypes = (
            wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t,
        )
        user32.SendMessageW.restype = ctypes.c_ssize_t

        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x00000010
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1

        sm_cx_sm = user32.GetSystemMetrics(49) or 16
        sm_cy_sm = user32.GetSystemMetrics(50) or 16
        sm_cx_lg = user32.GetSystemMetrics(11) or 32
        sm_cy_lg = user32.GetSystemMetrics(12) or 32

        hicon_small = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, sm_cx_sm, sm_cy_sm, LR_LOADFROMFILE)
        hicon_big = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, sm_cx_lg, sm_cy_lg, LR_LOADFROMFILE)
        hicon_256 = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 256, 256, LR_LOADFROMFILE)

        success = False
        if hicon_small:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon_small)
            success = True
        target_big = hicon_big or hicon_256
        if target_big:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, target_big)
            success = True

        GCLP_HICON = -14
        GCLP_HICONSM = -34
        set_class = getattr(user32, "SetClassLongPtrW", getattr(user32, "SetClassLongW", None))
        if set_class:
            set_class.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t)
            set_class.restype = ctypes.c_ssize_t
            if target_big:
                try:
                    set_class(hwnd, GCLP_HICON, target_big)
                except Exception:
                    pass
            if hicon_small:
                try:
                    set_class(hwnd, GCLP_HICONSM, hicon_small)
                except Exception:
                    pass
        return success
    except Exception:
        return False


def _active_tty_stream():
    """Prefer sys.stdout when it is a TTY (keeps unit-test mocks working),
    falling back to sys.__stdout__ when Textual owns stdout."""
    for cand in (sys.stdout, sys.__stdout__):
        try:
            if cand is not None and bool(getattr(cand, "isatty", lambda: False)()):
                return cand
        except Exception:
            continue
    return None


def _safe_write_osc(text: str) -> bool:
    """Write OSC title escape sequences using raw UTF-8 bytes to prevent
    Windows default cp1252 UnicodeEncodeError crashes."""
    try:
        if os.environ.get("TERM", "") == "dumb":
            return False

        stream = _active_tty_stream()
        if stream is None:
            return False

        # Clean control characters
        clean = "".join(ch for ch in str(text) if ch.isprintable() and ch not in "\x07\x1b")[:100]

        # Push title once on xterm if supported
        global _title_saved
        push_seq = b"\x1b[22t" if not _title_saved else b""
        if not _title_saved:
            _title_saved = True

        # OSC 0 (window & icon) and OSC 2 (window title)
        osc_seq = f"\x1b]0;{clean}\x07\x1b]2;{clean}\x07".encode("utf-8")

        payload = push_seq + osc_seq
        # Prefer writing directly to buffer for UTF-8 reliability
        buf = getattr(stream, "buffer", None)
        if buf is not None:
            buf.write(payload)
            buf.flush()
        else:
            try:
                stream.write(f"\x1b]0;{clean}\x07")
                stream.flush()
            except UnicodeEncodeError:
                fallback = clean.encode("ascii", errors="ignore").decode("ascii").strip()
                stream.write(f"\x1b]0;{fallback}\x07")
                stream.flush()
        return True
    except Exception:
        return False


def _write_raw_seq(seq_bytes: bytes) -> bool:
    try:
        if os.environ.get("TERM", "") == "dumb":
            return False
        stream = _active_tty_stream()
        if stream is None:
            return False
        buf = getattr(stream, "buffer", None)
        if buf is not None:
            buf.write(seq_bytes)
            buf.flush()
        else:
            stream.write(seq_bytes.decode("utf-8", errors="ignore"))
            stream.flush()
        return True
    except Exception:
        return False


def _b64_utf8_capped(text: str, max_decoded_bytes: int) -> str:
    clean = "".join(ch for ch in str(text or "") if ch.isprintable() and ch not in "\x07\x1b").strip()
    if not clean:
        return ""
    raw = clean.encode("utf-8")
    if len(raw) > max_decoded_bytes:
        raw = raw[:max_decoded_bytes]
        while raw:
            try:
                raw.decode("utf-8")
                break
            except UnicodeDecodeError:
                raw = raw[:-1]
    return base64.b64encode(raw).decode("ascii")


def emit_osc_7501(
    state: str,
    *,
    app: str = "cat-cli",
    progress: Optional[int] = None,
    kind: str = "",
    title: str = "",
    msg: str = "",
) -> bool:
    """Emit standard OSC 7501 Program Status Protocol sequence.

    Supported natively by Microsoft Intelligent Terminal (>= v0.3.3213.0,
    renders spinning arc + green Working / grey Idle / amber Blocked / red Error
    cards with zero subprocess overhead), Ghostty, Contour, and tmux.
    """
    st = str(state or "").strip().lower()
    if st not in ("idle", "working", "blocked", "done", "error", "clear"):
        return False
    safe_app = "".join(ch for ch in str(app or "cat-cli").lower() if ch.isalnum() or ch in "-_.")[:32] or "cat-cli"
    fields = [f"state={st}", f"app={safe_app}"]
    if progress is not None and st in ("working", "blocked"):
        try:
            pct = max(0, min(100, int(progress)))
            fields.append(f"progress={pct}")
        except (TypeError, ValueError):
            pass
    if st == "blocked" and kind in ("permission", "question", "auth"):
        fields.append(f"kind={kind}")
    t_b64 = _b64_utf8_capped(title, 192)
    if t_b64:
        fields.append(f"title={t_b64}")
    m_b64 = _b64_utf8_capped(msg, 2048)
    if m_b64:
        fields.append(f"msg={m_b64}")
    seq = f"\x1b]7501;{':'.join(fields)}\x1b\\".encode("ascii")
    if len(seq) > 4096:
        # Drop msg first, then title, to stay strictly inside spec's 4096B ceiling
        fields = [f for f in fields if not f.startswith("msg=")]
        seq = f"\x1b]7501;{':'.join(fields)}\x1b\\".encode("ascii")
        if len(seq) > 4096:
            fields = [f for f in fields if not f.startswith("title=")]
            seq = f"\x1b]7501;{':'.join(fields)}\x1b\\".encode("ascii")
    return _write_raw_seq(seq)


def _find_wtcli_exe() -> Optional[str]:
    """Locate Microsoft Intelligent Terminal's wtcli.exe bridge safely."""
    env_p = os.environ.get("WTCLI_PATH", "").strip()
    if env_p and os.path.isfile(env_p):
        return env_p
    on_path = shutil.which("wtcli.exe")
    if on_path:
        return on_path
    local_app = os.environ.get("LOCALAPPDATA", "")
    alias = os.path.join(local_app, "Microsoft", "WindowsApps", "wtcli.exe")
    if local_app and os.path.isfile(alias):
        return alias
    winapps = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "WindowsApps")
    try:
        if os.path.isdir(winapps):
            for name in sorted(os.listdir(winapps), reverse=True):
                if name.startswith("Microsoft.IntelligentTerminal_"):
                    cand = os.path.join(winapps, name, "wtcli.exe")
                    if os.path.isfile(cand):
                        return cand
    except Exception:
        pass
    return None


def emit_wt_agent_hook(event: str, payload: Optional[Dict[str, Any]] = None, *, dedup_key: str = "") -> bool:
    """Non-blocking bridge to Microsoft Intelligent Terminal's `wtcli agent-hook`.

    No-op unless launched inside Intelligent Terminal (`WT_COM_CLSID` and
    `WT_SESSION` set on Windows). Defaults `--cli-source` to Intelligent
    Terminal's built-in `custom` agent enum (never spoofs another vendor).
    """
    global _last_wt_hook_key
    try:
        if sys.platform != "win32":
            return False
        if not (os.environ.get("WT_COM_CLSID") and os.environ.get("WT_SESSION")):
            return False
        if dedup_key and dedup_key == _last_wt_hook_key:
            return False
        exe = _find_wtcli_exe()
        if not exe:
            return False
        if dedup_key:
            _last_wt_hook_key = dedup_key
        cli_source = os.environ.get("CAT_WT_CLI_SOURCE") or "custom"
        body: Dict[str, Any] = {
            "session_id": os.environ.get("WT_SESSION", "cat-cli"),
            "agent_name": BRAND_NAME,
            "app": "cat-cli",
        }
        if _current_active_cwd:
            body["cwd"] = _current_active_cwd
        if payload:
            body.update(payload)
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        def _send():
            try:
                proc = subprocess.Popen(
                    [exe, "agent-hook", "--cli-source", cli_source, "--event", event],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=creationflags,
                )
                if proc.stdin is not None:
                    try:
                        proc.stdin.write(encoded)
                    finally:
                        proc.stdin.close()
            except Exception:
                pass

        threading.Thread(target=_send, name="cat-wt-hook", daemon=True).start()
        return True
    except Exception:
        return False


def set_terminal_progress(state: int = 0, percent: int = 0) -> bool:
    """Emit Windows Terminal / ConEmu OSC 9;4 tab progress indicator.

    States:
      0 = hidden / clear
      1 = determinate progress (0-100)
      2 = error state
      3 = indeterminate spinning ring (matches OpenCode's running tab indicator)
      4 = paused / warning
    """
    st = max(0, min(4, int(state)))
    pct = max(0, min(100, int(percent)))
    return _write_raw_seq(f"\x1b]9;4;{st};{pct}\x07".encode("ascii"))


def _default_branded_title(with_icon: bool = True) -> str:
    base = DEFAULT_TITLE if with_icon else PLAIN_TITLE
    if _current_active_cwd:
        folder = os.path.basename(_current_active_cwd.rstrip("\\/")) or _current_active_cwd
        if folder:
            return f"{base} · {folder}"
    return base


def _short_card_title(context: str = "") -> str:
    if context:
        return f"CAT | {context}"
    if _current_active_cwd:
        folder = os.path.basename(_current_active_cwd.rstrip("\\/")) or _current_active_cwd
        if folder:
            return f"{PLAIN_TITLE} · {folder}"
    return PLAIN_TITLE


def set_terminal_cwd(path: Optional[str], update_title: bool = True) -> bool:
    """Update Windows Terminal's live tab path using OSC 9;9 and optionally
    include the folder name in the tab title (for horizontal & vertical tabs)."""
    global _current_active_cwd
    try:
        if not path:
            _current_active_cwd = ""
            if update_title and not _is_working:
                return set_terminal_title()
            return False
        raw = os.path.abspath(os.path.expanduser(str(path)))
        clean = "".join(ch for ch in raw if ch.isprintable() and ch not in "\x07\x1b")[:260]
        if not clean:
            return False
        changed = (clean != _current_active_cwd)
        _current_active_cwd = clean
        osc_ok = _write_raw_seq(f"\x1b]9;9;{clean}\x07".encode("utf-8"))
        if changed:
            emit_wt_agent_hook("agent.cwd.changed", {"cwd": clean}, dedup_key=f"cwd:{clean}")
        if update_title and not _is_working:
            emit_osc_7501("idle", app="cat-cli", title=_short_card_title())
            return set_terminal_title() or osc_ok
        return osc_ok
    except Exception:
        return False


def notify_session_ready(cwd: Optional[str] = None) -> bool:
    """Report initial Idle state + workspace path so Intelligent Terminal
    immediately renders `CAT CLI · <folder>` / `Idle` / `<cwd>` on launch."""
    global _is_working, _last_status_sig
    _is_working = False
    if cwd:
        set_terminal_cwd(cwd, update_title=False)
    set_terminal_progress(0, 0)
    card_title = _short_card_title()
    _last_status_sig = (False, False, "", card_title, 0, 0)
    # Omit msg and title on idle: Intelligent Terminal already renders `state=idle`
    # as "Idle" and shows the OSC 0 tab title on line 1 (passing title duplicated
    # it as "Idle · CAT CLI · ADMIN").
    emit_osc_7501("idle", app="cat-cli")
    emit_wt_agent_hook(
        "agent.session.start",
        {"cwd": _current_active_cwd, "title": card_title, "running": False},
        dedup_key=f"start:{_current_active_cwd}",
    )
    return set_terminal_title()


def set_working_status(
    task: str = "",
    active: bool = True,
    error: bool = False,
    step_label: str = "",
    cwd: Optional[str] = None,
    progress_state: Optional[int] = None,
    progress_percent: int = 0,
) -> bool:
    """Update the terminal tab title, OSC 9;4 progress ring, OSC 7501 agent
    status card, OSC 9;9 path, and Intelligent Terminal `wtcli` hook.

    Active example: ``CAT | install skill`` + green ``Working · install skill`` + spinning arc.
    Finished: clears OSC 9;4 progress, reports ``Idle`` once, and restores ``🐱 CAT CLI · <folder>``.
    """
    global _is_working, _last_status_sig
    try:
        if cwd:
            set_terminal_cwd(cwd, update_title=False)
        elif _current_active_cwd:
            set_terminal_cwd(_current_active_cwd, update_title=False)

        short = " ".join(str(task or "").split())
        if len(short) > 42:
            short = short[:39].rstrip() + "…"
        context = short or (
            os.path.basename(_current_active_cwd.rstrip("\\/")) if _current_active_cwd else ""
        )
        card_title = _short_card_title(context) if (active or error) else _short_card_title()
        if active:
            label = (step_label or "Working").strip()
            st = 3 if progress_state is None else max(0, min(4, int(progress_state)))
            pct = max(0, min(100, int(progress_percent)))
            sig = (True, False, label, context, st, pct, _current_active_cwd)
            if sig == _last_status_sig:
                return True
            was_working = _is_working
            _is_working = True
            _last_status_sig = sig
            title = f"{DEFAULT_TITLE} | {label} · {context}" if context else f"{DEFAULT_TITLE} | {label}"
            # Avoid duplicating "Working · Working · ..."; let Intelligent Terminal prefix "Working"
            msg = context if (label.lower() == "working" and context) else (f"{label} · {context}" if context else label)
            set_terminal_progress(st, pct)
            if st == 4:
                emit_osc_7501("blocked", app="cat-cli", kind="permission", title=card_title, msg=msg)
                emit_wt_agent_hook("agent.notification", {"message": msg}, dedup_key=f"blocked:{msg}")
            else:
                emit_osc_7501(
                    "working",
                    app="cat-cli",
                    progress=(pct if st == 1 else None),
                    title=card_title,
                    msg=msg,
                )
                hook_evt = "agent.tool.starting" if label.lower() == "running" else "agent.prompt.submit"
                if not was_working or label.lower() == "running":
                    emit_wt_agent_hook(hook_evt, {"title": card_title, "tool_name": label}, dedup_key=f"work:{hook_evt}:{label}:{context}")
            return set_terminal_title(title)
        sig = (False, bool(error), "", card_title, 2 if error else 0, 100 if error else 0, _current_active_cwd)
        if sig == _last_status_sig and not _is_working:
            return True
        was_working = _is_working
        _is_working = False
        _last_status_sig = sig
        if error:
            title = f"{DEFAULT_TITLE} | Error · {context}" if context else f"{DEFAULT_TITLE} | Error"
            msg = context if context else "Error"
            set_terminal_progress(2, 100)
            emit_osc_7501("error", app="cat-cli", title=card_title, msg=msg)
            emit_wt_agent_hook("agent.error", {"error": msg}, dedup_key=f"err:{msg}")
            return set_terminal_title(title)
        set_terminal_progress(0, 0)
        # Omit msg and title on idle so Intelligent Terminal renders "Idle" cleanly once.
        emit_osc_7501("idle", app="cat-cli")
        if was_working:
            emit_wt_agent_hook("agent.tool.finished", {"title": card_title}, dedup_key=f"done:{card_title}")
        emit_wt_agent_hook("agent.stop", {"cwd": _current_active_cwd}, dedup_key=f"idle:{card_title}")
        return set_terminal_title()
    except Exception:
        return False


def set_terminal_title(title: Optional[str] = None, with_icon: bool = True) -> bool:
    """Set the terminal tab and window title to '🐱 CAT CLI' (or custom title).
    Centralized function that handles:
      1. OSC 0 and OSC 2 terminal sequences (UTF-8 safe)
      2. Win32 SetConsoleTitleW
      3. Win32 console WM_SETICON (on Windows)
    """
    global _current_active_title

    if title is None or not str(title).strip():
        chosen = _default_branded_title(with_icon=with_icon)
    else:
        t = str(title).strip()
        # If the user passed a sub-title like 'Starting' or 'Ready', brand it nicely
        if t.lower() in ("starting", "ready", "running", "exiting"):
            chosen = f"{DEFAULT_TITLE} — {t.capitalize()}"
        elif not (t.startswith(BRAND_EMOJI) or BRAND_NAME in t):
            chosen = f"{DEFAULT_TITLE} — {t}"
        else:
            chosen = t

    _current_active_title = chosen

    # 1. OSC sequences (for Windows Terminal, modern conhost, Mintty, VS Code, iTerm, etc.)
    osc_ok = _safe_write_osc(chosen)

    # 2. Win32 SetConsoleTitleW (for classic conhost, cmd.exe, PowerShell, and ConPTY)
    win32_ok = False
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(chosen)
            win32_ok = True
            apply_console_icon()
        except Exception:
            pass

    return osc_ok or win32_ok


def restore_terminal_title() -> bool:
    """Restore previous terminal title on exit (xterm title stack pop)."""
    global _title_saved
    if not _title_saved:
        return False
    try:
        buf = getattr(sys.stdout, "buffer", None)
        if buf is not None:
            buf.write(b"\x1b[23t")
            buf.flush()
        else:
            sys.stdout.write("\x1b[23t")
            sys.stdout.flush()
        _title_saved = False
        return True
    except Exception:
        _title_saved = False
        return False


def get_current_console_title() -> Optional[str]:
    """Retrieve the current console title via Win32 GetConsoleTitleW."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        length = ctypes.windll.kernel32.GetConsoleTitleW(buf, 1024)
        if length > 0:
            return buf.value
    except Exception:
        pass
    return None


def _is_polluted_title(current: Optional[str]) -> bool:
    """Check if the title currently contains a generic shell or subprocess name."""
    if not current:
        return True
    s = current.strip().lower()
    # If it contains CAT CLI, it's good
    if "cat cli" in s or "coding agent terminal" in s:
        return False
    # Polluted shell names
    polluters = [
        "command prompt",
        "powershell",
        "cmd.exe",
        "pwsh",
        "windows powershell",
        "npm",
        "node",
        "git",
        "python",
    ]
    return any(p in s for p in polluters)


def _title_guard_worker(interval: float = 1.0):
    """Background worker that continuously asserts the CAT CLI title
    if an external subprocess or shell clobbers it."""
    while not _title_guard_stop_event.is_set():
        try:
            if sys.platform == "win32":
                curr = get_current_console_title()
                if _is_polluted_title(curr):
                    set_terminal_title(_current_active_title)
        except Exception:
            pass
        _title_guard_stop_event.wait(interval)


def start_title_guard(interval: float = 1.0):
    """Start the background thread that guards against title pollution."""
    global _title_guard_thread
    with _title_guard_lock:
        if _title_guard_thread is not None and _title_guard_thread.is_alive():
            return
        _title_guard_stop_event.clear()
        _title_guard_thread = threading.Thread(
            target=_title_guard_worker,
            args=(interval,),
            name="CAT-TitleGuard",
            daemon=True,
        )
        _title_guard_thread.start()


def stop_title_guard():
    """Stop the title guard thread."""
    with _title_guard_lock:
        _title_guard_stop_event.set()


def _notify_session_end() -> None:
    try:
        emit_wt_agent_hook("agent.session.end", {"cwd": _current_active_cwd}, dedup_key="session_end")
    except Exception:
        pass


# Ensure title guard stops cleanly and Intelligent Terminal marks session ended on exit
atexit.register(stop_title_guard)
atexit.register(_notify_session_end)


def find_all_windows_terminal_settings() -> list:
    """Locate all installed Windows Terminal & Microsoft Intelligent Terminal settings.json files."""
    if sys.platform != "win32":
        return []

    local_app = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        # Microsoft Intelligent Terminal (agent-aware build)
        os.path.join(local_app, "Packages", "Microsoft.IntelligentTerminal_8wekyb3d8bbwe", "LocalState", "settings.json"),
        # Windows Terminal (Stable)
        os.path.join(local_app, "Packages", "Microsoft.WindowsTerminal_8wekyb3d8bbwe", "LocalState", "settings.json"),
        # Windows Terminal (Preview)
        os.path.join(local_app, "Packages", "Microsoft.WindowsTerminalPreview_8wekyb3d8bbwe", "LocalState", "settings.json"),
        # Unpackaged / Scoop / Winget portable
        os.path.join(local_app, "Microsoft", "Windows Terminal", "settings.json"),
    ]
    return [c for c in candidates if os.path.isfile(c)]


def find_windows_terminal_settings() -> Optional[str]:
    """Locate the primary Windows Terminal / Intelligent Terminal settings.json file."""
    found = find_all_windows_terminal_settings()
    return found[0] if found else None


def configure_windows_terminal_profile() -> Tuple[bool, str]:
    """Register or update the dedicated 'CAT CLI' profile in Windows Terminal
    AND Microsoft Intelligent Terminal settings.json files.

    Inside Microsoft Intelligent Terminal, sets `agentProfile.id = "custom"`
    (Intelligent Terminal's built-in custom AI agent profile key) and points
    `commandline` at the installed `cat.cmd` launcher when present so the
    profile launches directly and is recognized as an AI agent profile without
    spoofing any other vendor.
    """
    settings_files = find_all_windows_terminal_settings()
    if not settings_files:
        return False, "Windows Terminal settings.json not found."

    ico_path = get_icon_path()
    if not ico_path:
        return False, "CAT icon (.ico) not available."

    local_app = os.environ.get("LOCALAPPDATA", "")
    catx_cmd = os.path.join(local_app, "Programs", "CAT", "bin", "catx.cmd") if local_app else ""
    cat_cmd = os.path.join(local_app, "Programs", "CAT", "bin", "cat.cmd") if local_app else ""
    launch_cmd = (
        catx_cmd if (catx_cmd and os.path.isfile(catx_cmd))
        else (cat_cmd if (cat_cmd and os.path.isfile(cat_cmd)) else "catx")
    )

    updated_msgs = []
    errors = []
    for settings_file in settings_files:
        is_intelligent = "Microsoft.IntelligentTerminal" in settings_file
        try:
            with open(settings_file, "r", encoding="utf-8-sig") as f:
                raw_text = f.read()
            data = json.loads(raw_text)

            # One-time backup before modifying an Intelligent Terminal / WT settings file
            bak_file = settings_file + ".cat.bak"
            if not os.path.isfile(bak_file):
                try:
                    with open(bak_file, "w", encoding="utf-8") as bf:
                        bf.write(raw_text)
                except Exception:
                    pass

            # Globally disable large paste (>5 KiB) warning and multiline paste warning
            # so large sentences, long texts, and code snippets paste immediately without interruption.
            data["largePasteWarning"] = False
            data["multiLinePasteWarning"] = False

            profiles = data.setdefault("profiles", {})
            defaults = profiles.setdefault("defaults", {})
            defaults["largePasteWarning"] = False
            defaults["multiLinePasteWarning"] = False

            plist = profiles.setdefault("list", [])

            target_profile = None
            for p in plist:
                if p.get("guid") == WT_CAT_GUID or p.get("name") == BRAND_NAME:
                    target_profile = p
                    break

            if target_profile is None:
                target_profile = {
                    "guid": WT_CAT_GUID,
                    "name": BRAND_NAME,
                    "commandline": launch_cmd,
                    "icon": ico_path,
                    "tabTitle": BRAND_NAME,
                    "suppressApplicationTitle": False,
                    "largePasteWarning": False,
                    "multiLinePasteWarning": False,
                }
                if is_intelligent:
                    target_profile["agentProfile.id"] = "custom"
                plist.append(target_profile)
                action_desc = "Created 'CAT CLI'"
            else:
                target_profile["name"] = BRAND_NAME
                target_profile["icon"] = ico_path
                target_profile["tabTitle"] = BRAND_NAME
                target_profile["suppressApplicationTitle"] = False
                target_profile["largePasteWarning"] = False
                target_profile["multiLinePasteWarning"] = False
                if is_intelligent:
                    target_profile["commandline"] = launch_cmd
                    target_profile["agentProfile.id"] = "custom"
                    action_desc = "Updated 'CAT CLI' custom agent profile"
                else:
                    action_desc = "Updated 'CAT CLI'"

            # Atomic write back
            tmp_file = settings_file + ".tmp"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
            os.replace(tmp_file, settings_file)
            updated_msgs.append(f"{action_desc} ({settings_file})")
        except Exception as e:
            errors.append(f"{settings_file}: {e}")

    if updated_msgs:
        return True, "; ".join(updated_msgs)
    return False, f"Failed to configure Terminal profiles: {'; '.join(errors)}"


def init_terminal_identity():
    """High-level initialization called on CAT CLI startup."""
    # 1. Set the initial title immediately
    set_terminal_title()

    # 2. Configure Windows Terminal profile if running on Windows
    if sys.platform == "win32":
        try:
            configure_windows_terminal_profile()
        except Exception:
            pass

    # 3. Start title guard to protect against subprocess/shell pollution
    start_title_guard()
