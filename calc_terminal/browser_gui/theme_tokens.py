"""Safari 27.3 Liquid Glass theme tokens for CAT Browser (Light, Dark, System)."""

from __future__ import annotations

import sys
from typing import Dict


DARK_TOKENS: Dict[str, object] = {
    "mode": "dark",
    "is_light": False,
    "glass_rgb": (18, 22, 32),
    "solid_fallback": "#141821",
    "bg": "#11151d",
    "surface": "#181d28",
    "surface_hover": "#222938",
    "surface_active": "#2b3345",
    "accent": "#6ea8fe",
    "text": "#f3f5f9",
    "text_muted": "rgba(243, 245, 249, 0.62)",
    "text_muted_hex": "#9aa3b2",
    "border": "rgba(255, 255, 255, 0.14)",
    "border_light": "rgba(255, 255, 255, 0.24)",
    "capsule_bg": "rgba(255, 255, 255, 0.08)",
    "capsule_bg_hover": "rgba(255, 255, 255, 0.12)",
    "capsule_border": "rgba(255, 255, 255, 0.14)",
    "capsule_specular": "rgba(255, 255, 255, 0.18)",
    "squircle_outline": (255, 255, 255, 61),       # rgba(255,255,255,0.24)
    "squircle_inner": (0, 0, 0, 82),               # rgba(0,0,0,0.32)
    "inactive_fill": "#4d515c",
    "inactive_outline": (255, 255, 255, 36),       # rgba(255,255,255,0.14)
    "touch_pill_bg": (22, 26, 36, 235),            # rgba(22,26,36,0.92)
    "touch_pill_border": (255, 255, 255, 36),      # rgba(255,255,255,0.14)
    "touch_pill_shadow": (0, 0, 0, 115),           # rgba(0,0,0,0.45)
    "popover_bg": "rgba(22, 26, 36, 0.94)",
    "popover_border": "rgba(255, 255, 255, 0.15)",
    "btn_bg": "rgba(255, 255, 255, 0.07)",
    "btn_hover": "rgba(255, 255, 255, 0.14)",
    "btn_active": "rgba(110, 168, 254, 0.28)",
    "focus_ring": (255, 255, 255, 200),
    "success": "#28c840",
    "warning": "#febc2e",
    "error": "#ff5f57",
}

LIGHT_TOKENS: Dict[str, object] = {
    "mode": "light",
    "is_light": True,
    "glass_rgb": (246, 248, 252),
    "solid_fallback": "#f4f6fa",
    "bg": "#f4f6fa",
    "surface": "#ffffff",
    "surface_hover": "#e8edf5",
    "surface_active": "#dde4f0",
    "accent": "#2563eb",
    "text": "#141821",
    "text_muted": "rgba(20, 24, 33, 0.58)",
    "text_muted_hex": "#5f6878",
    "border": "rgba(15, 23, 42, 0.12)",
    "border_light": "rgba(15, 23, 42, 0.22)",
    "capsule_bg": "rgba(255, 255, 255, 0.66)",
    "capsule_bg_hover": "rgba(255, 255, 255, 0.86)",
    "capsule_border": "rgba(15, 23, 42, 0.12)",
    "capsule_specular": "rgba(255, 255, 255, 0.90)",
    "squircle_outline": (15, 23, 42, 56),          # rgba(15,23,42,0.22)
    "squircle_inner": (255, 255, 255, 115),        # rgba(255,255,255,0.45)
    "inactive_fill": "#c6cad2",
    "inactive_outline": (15, 23, 42, 36),          # rgba(15,23,42,0.14)
    "touch_pill_bg": (248, 250, 253, 235),         # rgba(248,250,253,0.92)
    "touch_pill_border": (15, 23, 42, 31),         # rgba(15,23,42,0.12)
    "touch_pill_shadow": (15, 23, 42, 41),         # rgba(15,23,42,0.16)
    "popover_bg": "rgba(248, 250, 253, 0.96)",
    "popover_border": "rgba(15, 23, 42, 0.14)",
    "btn_bg": "rgba(15, 23, 42, 0.05)",
    "btn_hover": "rgba(15, 23, 42, 0.10)",
    "btn_active": "rgba(37, 99, 235, 0.18)",
    "focus_ring": (37, 99, 235, 210),
    "success": "#28c840",
    "warning": "#febc2e",
    "error": "#ff5f57",
}


def detect_system_theme() -> str:
    """Detect OS light/dark preference cleanly (Qt ColorScheme, then Windows registry)."""
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QGuiApplication
        app = QGuiApplication.instance()
        if app is not None and hasattr(app, "styleHints"):
            hints = app.styleHints()
            if hasattr(hints, "colorScheme"):
                cs = hints.colorScheme()
                if cs == Qt.ColorScheme.Light:
                    return "light"
                if cs == Qt.ColorScheme.Dark:
                    return "dark"
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            ) as key:
                val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                return "light" if int(val) == 1 else "dark"
        except Exception:
            pass
    return "dark"


def resolve_theme_mode(theme_mode: str) -> str:
    mode = (theme_mode or "system").strip().lower()
    if mode in ("light", "dark"):
        return mode
    return detect_system_theme()


def get_browser_tokens(theme_mode: str = "system") -> Dict[str, object]:
    resolved = resolve_theme_mode(theme_mode)
    return dict(LIGHT_TOKENS if resolved == "light" else DARK_TOKENS)


def glass_rgba(tokens: Dict[str, object], glass_tint: int, *, minimum: float = 0.08, maximum: float = 0.96) -> str:
    """Continuous Liquid Glass toolbar color driven by --glass-tint (0..100%)."""
    r, g, b = tokens.get("glass_rgb", (18, 22, 32))  # type: ignore[misc]
    t = max(0, min(100, int(glass_tint))) / 100.0
    alpha = minimum + (maximum - minimum) * t
    return f"rgba({r}, {g}, {b}, {alpha:.3f})"


def edge_fade_rgba(tokens: Dict[str, object], glass_tint: int) -> tuple[str, str]:
    """Soft top/bottom scroll-under edge fade; softer when glass tint <= 25%."""
    r, g, b = tokens.get("glass_rgb", (18, 22, 32))  # type: ignore[misc]
    t = max(0, min(100, int(glass_tint)))
    strength = 0.28 + 0.52 * (t / 100.0) if t > 25 else 0.14 + 0.56 * (t / 100.0)
    return f"rgba({r}, {g}, {b}, {strength:.3f})", f"rgba({r}, {g}, {b}, 0.0)"
