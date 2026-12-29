"""CAT CLI — Custom Themed Terminal Cursor Engine.

Terminals do not allow arbitrary OS image mouse cursors, so this module provides
CAT's native custom text cursor using standard VT escape sequences supported by
Windows Terminal, VS Code Terminal, Kitty, Alacritty, WezTerm, iTerm2, and
GNOME Terminal:

- DECSCUSR (``CSI Ps SP q``) for cursor shape & blink style
- OSC 12 (``OSC 12 ; #RRGGBB BEL``) for live theme-synced cursor color
- Matching composer prompt caret glyph for ``PromptIndicator``

Automatically skips raw escapes in pytest/headless runs and restores the user's
default terminal cursor cleanly on exit.
"""

from __future__ import annotations

import atexit
import json
import os
import sys
from typing import Any, Dict, Optional

CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".cct_config.json")

CURSOR_STYLES: Dict[str, Dict[str, str]] = {
    "paw-bar": {
        "label": "Paw Bar (blinking sleek bar)",
        "decscusr": "\x1b[5 q",
        "glyph": "\u276f",
        "streaming_glyph": "\u2026",
        "color": "",  # dynamically tracks theme accent
    },
    "neon-block": {
        "label": "Neon Block (blinking block)",
        "decscusr": "\x1b[1 q",
        "glyph": "\u25ae",
        "streaming_glyph": "\u25ab",
        "color": "",
    },
    "laser-under": {
        "label": "Laser Underline (blinking underline)",
        "decscusr": "\x1b[3 q",
        "glyph": "\u2581",
        "streaming_glyph": "\u2026",
        "color": "",
    },
    "steady-bar": {
        "label": "Steady Bar (calm vertical bar)",
        "decscusr": "\x1b[6 q",
        "glyph": "\u276f",
        "streaming_glyph": "\u2026",
        "color": "",
    },
    "retro-cat": {
        "label": "Retro CAT (gold blinking block)",
        "decscusr": "\x1b[1 q",
        "glyph": "\u25b8",
        "streaming_glyph": "\u25b9",
        "color": "#f5c542",
    },
    "off": {
        "label": "Terminal Default",
        "decscusr": "\x1b[0 q",
        "glyph": "\u276f",
        "streaming_glyph": "\u2026",
        "color": "",
    },
}

DEFAULT_CURSOR_STYLE = "steady-bar"
_RESTORE_REGISTERED = False


def _is_headless(app: Any = None) -> bool:
    return bool(
        os.environ.get("PYTEST_CURRENT_TEST")
        or (app is not None and getattr(app, "is_headless", False))
    )


def get_cursor_style() -> str:
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            st = str(data.get("cursor_style", DEFAULT_CURSOR_STYLE)).strip().lower()
            if st in CURSOR_STYLES:
                return st
    except Exception:
        pass
    return DEFAULT_CURSOR_STYLE


def set_cursor_style(style: str) -> str:
    st = str(style or "").strip().lower()
    if st not in CURSOR_STYLES:
        raise ValueError(f"Unknown cursor style '{style}'. Choose: {', '.join(CURSOR_STYLES)}")
    data: Dict[str, Any] = {}
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                data = loaded
    except Exception:
        data = {}
    data["cursor_style"] = st
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass
    return st


def _theme_accent_hex() -> str:
    # Always track the ACTIVE AGENT's accent color first so cursor color updates
    # immediately whenever the user switches agents/modes!
    try:
        from .. import ai_modes
        acc = ai_modes.accent_hex()
        if isinstance(acc, str) and acc.startswith("#") and len(acc) == 7:
            return acc
    except Exception:
        pass
    try:
        from .. import theme
        rgb = getattr(theme, "OC_PRIMARY", None) or getattr(theme, "PURPLE", None) or (122, 162, 247)
        if isinstance(rgb, (tuple, list)) and len(rgb) >= 3:
            return f"#{int(rgb[0]):02x}{int(rgb[1]):02x}{int(rgb[2]):02x}"
    except Exception:
        pass
    return "#7aa2f7"


def prompt_glyph(style: Optional[str] = None, streaming: bool = False) -> str:
    st = (style or get_cursor_style()).strip().lower()
    spec = CURSOR_STYLES.get(st, CURSOR_STYLES[DEFAULT_CURSOR_STYLE])
    return spec["streaming_glyph"] if streaming else spec["glyph"]


def build_escape_sequence(style: Optional[str] = None) -> str:
    st = (style or get_cursor_style()).strip().lower()
    spec = CURSOR_STYLES.get(st, CURSOR_STYLES[DEFAULT_CURSOR_STYLE])
    if st == "off":
        return "\x1b[0 q\x1b]112\x07"
    color = spec["color"] or _theme_accent_hex()
    return f"{spec['decscusr']}\x1b]12;{color}\x07"


def _write_escape(seq: str, app: Any = None) -> bool:
    if not seq or _is_headless(app):
        return False
    drv = getattr(app, "_driver", None) if app is not None else None
    try:
        if drv is not None and hasattr(drv, "write"):
            drv.write(seq)
            if hasattr(drv, "flush"):
                drv.flush()
            return True
    except Exception:
        pass
    try:
        if sys.stdout and hasattr(sys.stdout, "isatty") and sys.stdout.isatty():
            sys.stdout.write(seq)
            sys.stdout.flush()
            return True
    except Exception:
        pass
    return False


def restore_default_cursor(app: Any = None) -> bool:
    """Restore the terminal's original cursor shape & color on exit."""
    return _write_escape("\x1b[0 q\x1b]112\x07", app=app)


def apply_cat_cursor(style: Optional[str] = None, app: Any = None) -> str:
    """Apply CAT's custom cursor shape, theme color, and exit restoration hook."""
    global _RESTORE_REGISTERED
    st = (style or get_cursor_style()).strip().lower()
    if st not in CURSOR_STYLES:
        st = DEFAULT_CURSOR_STYLE
    if not _RESTORE_REGISTERED and not _is_headless(app):
        _RESTORE_REGISTERED = True
        try:
            atexit.register(restore_default_cursor)
        except Exception:
            pass
    _write_escape(build_escape_sequence(st), app=app)
    return st
