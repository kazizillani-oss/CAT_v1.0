"""CAT CLI — Opt-In Kawaii Cat OS Mouse Cursor (Windows Foreground-Scoped).

Important honest architecture note:
Windows Terminal / ConPTY / PowerShell own the native window mouse pointer
(``WM_SETCURSOR``), so no TUI can attach a PNG/CUR bitmap cursor solely to one
terminal tab via VT escape codes.

When the user explicitly runs ``/mousecursor on``, this module:
1. Extracts the user's own Kawaii Cat PNG cursors from
   ``calc_terminal/web/static/hub/catx-cursors.css`` (``--cur-auto``,
   ``--cur-ptr``, ``--cur-text``) and builds genuine 32-bit BGRA ``.cur`` files
   under ``%LOCALAPPDATA%\\CAT\\cursors\\``.
2. Applies them with Win32 ``SetSystemCursor`` **only while CAT's terminal
   window is the active foreground window**.
3. Immediately restores standard Windows cursors (``SPI_SETCURSORS``) when
   Alt+Tabbing away, when turning ``/mousecursor off``, and on exit (``atexit``).

Default is **OFF** so CAT CLI never silently mutates the user's OS cursor.
"""

from __future__ import annotations

import atexit
import base64
import io
import os
import re
import struct
import sys
import threading
import time
from pathlib import Path
from typing import Dict, Optional, Tuple

_CSS_PATH = Path(__file__).resolve().parent.parent / "web" / "static" / "hub" / "catx-cursors.css"
_CUR_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "CAT" / "cursors"

_ROLE_VARS: Tuple[Tuple[str, str, int], ...] = (
    # (css var, output filename, Win32 OCR_* cursor ID)
    ("--cur-auto", "cat_arrow.cur", 32512),  # OCR_NORMAL
    ("--cur-ptr", "cat_hand.cur", 32649),    # OCR_HAND
    ("--cur-text", "cat_beam.cur", 32513),   # OCR_IBEAM
)

_SPI_SETCURSORS = 0x0057
_IMAGE_CURSOR = 2
_LR_LOADFROMFILE = 0x0010

_STATE_LOCK = threading.Lock()
_ENABLED = False
_ACTIVE_APPLIED = False
_WATCH_THREAD: Optional[threading.Thread] = None
_STOP_EVENT = threading.Event()
_HOST_HWND: Optional[int] = None
_EXIT_REGISTERED = False


def _png_to_cur_bytes(png_bytes: bytes, hx: int, hy: int) -> bytes:
    """Convert PNG bytes into a classic 32-bit BGRA DIB Windows .cur binary."""
    from PIL import Image

    img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    w, h = img.size
    if w > 64 or h > 64:
        img = img.resize((32, 32), Image.Resampling.LANCZOS)
        w, h = img.size
        hx = min(w - 1, max(0, hx))
        hy = min(h - 1, max(0, hy))

    # Build bottom-up BGRA XOR bitmap
    raw_rgba = img.tobytes()
    xor_rows = bytearray()
    and_row_stride = ((w + 31) // 32) * 4
    and_rows = bytearray()
    for y in range(h - 1, -1, -1):
        row_start = y * w * 4
        and_row = bytearray(and_row_stride)
        for x in range(w):
            r, g, b, a = raw_rgba[row_start + x * 4: row_start + x * 4 + 4]
            xor_rows.extend((b, g, r, a))
            if a < 16:
                and_row[x >> 3] |= 0x80 >> (x & 7)
        and_rows.extend(and_row)

    # BITMAPINFOHEADER (height is doubled for XOR + AND masks)
    bih = struct.pack(
        "<IIIHHIIIIII",
        40, w, h * 2, 1, 32, 0,
        len(xor_rows) + len(and_rows),
        0, 0, 0, 0,
    )
    dib = bih + bytes(xor_rows) + bytes(and_rows)

    # ICONDIR + ICONDIRENTRY (type=2 cursor, hotspot stored in planes/bitcount fields)
    icondir = struct.pack("<HHH", 0, 2, 1)
    entry = struct.pack(
        "<BBBBHHII",
        w if w < 256 else 0,
        h if h < 256 else 0,
        0, 0,
        int(hx), int(hy),
        len(dib),
        6 + 16,
    )
    return icondir + entry + dib


def build_cat_cursors(output_dir: Optional[Path] = None) -> Dict[str, Path]:
    """Extract Kawaii Cat PNG cursors from catx-cursors.css and write .cur files."""
    out_dir = Path(output_dir or _CUR_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    if not _CSS_PATH.exists():
        raise FileNotFoundError(f"Cursor stylesheet missing: {_CSS_PATH}")
    css = _CSS_PATH.read_text(encoding="utf-8", errors="ignore")
    built: Dict[str, Path] = {}
    for var_name, filename, _ocr in _ROLE_VARS:
        pat = rf"{re.escape(var_name)}\s*:\s*url\(\"data:image/png;base64,([A-Za-z0-9+/=]+)\"\)\s*(\d+)\s+(\d+)"
        m = re.search(pat, css)
        if not m:
            continue
        png_bytes = base64.b64decode(m.group(1))
        hx, hy = int(m.group(2)), int(m.group(3))
        cur_bytes = _png_to_cur_bytes(png_bytes, hx, hy)
        dst = out_dir / filename
        dst.write_bytes(cur_bytes)
        built[var_name] = dst
    return built


def _restore_win32_cursors() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        ok = ctypes.windll.user32.SystemParametersInfoW(_SPI_SETCURSORS, 0, None, 0)
        return bool(ok)
    except Exception:
        return False


def _apply_win32_cursors(paths: Dict[str, Path]) -> bool:
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        user32 = ctypes.windll.user32
        user32.LoadImageW.restype = ctypes.c_void_p
        user32.LoadImageW.argtypes = [
            ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint,
            ctypes.c_int, ctypes.c_int, ctypes.c_uint,
        ]
        user32.SetSystemCursor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        applied = 0
        for var_name, _filename, ocr_id in _ROLE_VARS:
            p = paths.get(var_name)
            if not p or not p.exists():
                continue
            hcur = user32.LoadImageW(None, str(p), _IMAGE_CURSOR, 0, 0, _LR_LOADFROMFILE)
            if hcur and user32.SetSystemCursor(hcur, ocr_id):
                applied += 1
        return applied > 0
    except Exception:
        return False


def _foreground_watch_loop(paths: Dict[str, Path]) -> None:
    global _ACTIVE_APPLIED
    import ctypes
    user32 = ctypes.windll.user32
    while not _STOP_EVENT.is_set():
        try:
            fg = user32.GetForegroundWindow()
            should_apply = bool(_ENABLED and _HOST_HWND and fg == _HOST_HWND)
            with _STATE_LOCK:
                if should_apply and not _ACTIVE_APPLIED:
                    if _apply_win32_cursors(paths):
                        _ACTIVE_APPLIED = True
                elif not should_apply and _ACTIVE_APPLIED:
                    _restore_win32_cursors()
                    _ACTIVE_APPLIED = False
        except Exception:
            pass
        _STOP_EVENT.wait(0.18)


def enable_mouse_cursor() -> Tuple[bool, str]:
    """Opt-in enable: activates Kawaii Cat .cur pointer while this terminal is focused."""
    global _ENABLED, _ACTIVE_APPLIED, _HOST_HWND, _WATCH_THREAD, _EXIT_REGISTERED
    if sys.platform != "win32":
        return False, "Foreground Win32 .cur mouse cursor is Windows-only. CAT Browser / Web hub use catx-cursors.css natively."
    try:
        paths = build_cat_cursors()
    except Exception as exc:
        return False, f"Failed to build CAT .cur files: {exc}"
    if not paths:
        return False, "No PNG cursors found in catx-cursors.css."

    import ctypes
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    if not hwnd:
        return False, "Could not identify the active terminal window handle."

    if not _EXIT_REGISTERED:
        _EXIT_REGISTERED = True
        atexit.register(disable_mouse_cursor)

    with _STATE_LOCK:
        _HOST_HWND = hwnd
        _ENABLED = True
        _STOP_EVENT.clear()
        if _apply_win32_cursors(paths):
            _ACTIVE_APPLIED = True
        else:
            _ENABLED = False
            return False, "Windows rejected SetSystemCursor."

    if _WATCH_THREAD is None or not _WATCH_THREAD.is_alive():
        _WATCH_THREAD = threading.Thread(
            target=_foreground_watch_loop, args=(paths,), daemon=True, name="cat-mouse-cursor"
        )
        _WATCH_THREAD.start()

    return True, (
        f"✓ Kawaii Cat mouse cursor enabled while this terminal is focused "
        f"({len(paths)} .cur assets built in `{_CUR_DIR}`). "
        "Auto-restores on Alt+Tab or exit; run `/mousecursor off` anytime to reset."
    )


def disable_mouse_cursor() -> Tuple[bool, str]:
    """Disable custom mouse cursor and restore standard Windows cursors immediately."""
    global _ENABLED, _ACTIVE_APPLIED
    with _STATE_LOCK:
        _ENABLED = False
        _STOP_EVENT.set()
        _ACTIVE_APPLIED = False
    ok = _restore_win32_cursors() if sys.platform == "win32" else True
    return ok, "✓ Restored default Windows mouse cursors." if ok else "Could not restore Windows cursors."


def mouse_cursor_status() -> Dict[str, object]:
    return {
        "enabled": _ENABLED,
        "active": _ACTIVE_APPLIED,
        "cur_dir": str(_CUR_DIR),
        "css_exists": _CSS_PATH.exists(),
    }
