"""
CAT UI — Startup Progress Loading Animation Overlay (Retro Blue BIOS Edition).
Displays a crisp blue-background, white-text, 3D tall-bevel BIOS boot card
integrated seamlessly with WelcomeModal during CAT CLI startup.
"""

from __future__ import annotations

import os
from textual.app import ComposeResult
from textual.containers import Container, Vertical
from textual.widgets import Static
from textual import events

_SPINNER_FRAMES = ["|", "/", "-", "\\"]


def _app_version() -> str:
    try:
        from .. import identity
        v = getattr(identity, "APP_VERSION", None)
        if v:
            return str(v)
    except Exception:
        pass
    try:
        from .. import app as _backend_app
        v = getattr(_backend_app, "VERSION", None)
        if v:
            return str(v)
    except Exception:
        pass
    return "1.0.0"


def _header_art() -> str:
    ver = _app_version()
    return (
        f"[bold #ffffff]  /\\_/\\  [/bold #ffffff] [bold #ffff55]CAT BIOS[/bold #ffff55] [bold #dbe7ff]v{ver}[/bold #dbe7ff]\n"
        "[bold #ffffff] ( o.o ) [/bold #ffffff] [bold #ffffff]CODING AGENT TERMINAL POST[/bold #ffffff]\n"
        "[bold #ffffff]  > ^ <  [/bold #ffffff] [#dbe7ff]Initializing local runtime...[/#dbe7ff]"
    )


class StartupLoadingOverlay(Container):
    """Full-screen retro blue BIOS loading overlay with 3D tall bevel borders."""

    DEFAULT_CSS = """
    StartupLoadingOverlay {
        dock: top;
        width: 100%;
        height: 100%;
        align: center middle;
        content-align: center middle;
        background: #0000aa;
        color: #ffffff;
    }

    #cct-startup-card {
        width: 62;
        max-width: 94%;
        height: auto;
        min-height: 13;
        background: #0000aa;
        color: #ffffff;
        border: tall #000055;
        border-top: tall #dbe7ff;
        border-left: tall #dbe7ff;
        border-bottom: tall #000044;
        border-right: tall #000044;
        padding: 1 2;
        align: center middle;
        content-align: center middle;
    }

    #cct-startup-header {
        width: 100%;
        content-align: center middle;
        text-align: center;
        color: #ffffff;
        margin-bottom: 1;
    }

    #cct-startup-bar {
        width: 100%;
        content-align: center middle;
        text-align: center;
        margin-bottom: 1;
        color: #ffffff;
        text-style: bold;
    }

    #cct-startup-status {
        width: 100%;
        content-align: center middle;
        text-align: center;
        margin-bottom: 1;
        color: #ffffff;
    }

    #cct-startup-tip {
        width: 100%;
        content-align: center middle;
        text-align: center;
        color: #dbe7ff;
    }
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._frame_idx = 0
        self._progress = 0.12
        self._target_progress = 0.90
        self._is_finishing = False
        self._timer = None

    def compose(self) -> ComposeResult:
        with Vertical(id="cct-startup-card"):
            yield Static(_header_art(), id="cct-startup-header")
            yield Static(self._render_bar(0.12), id="cct-startup-bar")
            yield Static(f"[bold #ffff55]\\[{_SPINNER_FRAMES[0]}][/] Starting CAT BIOS core...", id="cct-startup-status")
            yield Static("[#dbe7ff]Press any key or tap to skip POST[/]", id="cct-startup-tip")

    def on_mount(self) -> None:
        if (
            os.environ.get("PYTEST_CURRENT_TEST")
            or getattr(self.app, "is_headless", False)
            or getattr(self.app, "_suppress_startup_loader", False)
        ):
            self.remove()
            return
        self._timer = self.set_interval(0.10, self._tick_loader)

    def _render_fomoji_badge(self) -> str:
        try:
            from ..fomoji_manager import get_fomoji_runtime_state
            st = get_fomoji_runtime_state() or {}
            status = str(st.get("status") or "").lower()
            port = st.get("port") or 3000
            if st.get("ready") or status == "ready":
                return f"[bold #55ff55]● Fomoji Server Online[/] [dim](:{port})[/]"
            step = str(st.get("step") or status or "initializing")
            return f"[#ffff55]◐ Fomoji Server:[/] {step}"
        except Exception:
            return "[#dbe7ff]○ Fomoji Server: local mode[/]"

    def _render_bar(self, fraction: float) -> str:
        fraction = max(0.0, min(1.0, fraction))
        total_width = 30
        filled = int(round(fraction * total_width))
        empty = total_width - filled
        pct = int(round(fraction * 100))
        return f"[bold #ffffff]{'█' * filled}[/][#3355cc]{'░' * empty}[/] [bold #ffff55]{pct:3d}%[/]"

    def _get_status_for_progress(self, p: float) -> str:
        if self._is_finishing or p >= 0.98:
            return "[bold #ffffff]✓ POST OK — Launching workspace...[/]"
        elif p < 0.30:
            return "Mounting workspace & environment..."
        elif p < 0.60:
            return "Loading AI Kitties & skills..."
        else:
            return "Finalizing CAT CLI interactive shell..."

    def _tick_loader(self) -> None:
        if self._is_finishing:
            return
        self._frame_idx += 1
        ch = _SPINNER_FRAMES[self._frame_idx % len(_SPINNER_FRAMES)]
        remaining = self._target_progress - self._progress
        if remaining > 0:
            self._progress += max(0.05, remaining * 0.25)
        self._progress = min(0.92, self._progress)
        try:
            self.query_one("#cct-startup-bar", Static).update(self._render_bar(self._progress))
            self.query_one("#cct-startup-status", Static).update(
                f"[bold #ffff55]\\[{ch}][/] {self._get_status_for_progress(self._progress)}"
            )
        except Exception:
            pass

    def complete_and_dismiss(self) -> None:
        if self._is_finishing:
            return
        self._is_finishing = True
        if self._timer is not None:
            try:
                self._timer.stop()
            except Exception:
                pass
        try:
            self.query_one("#cct-startup-bar", Static).update(self._render_bar(1.0))
            self.query_one("#cct-startup-status", Static).update("[bold #ffffff]✓ CAT BIOS ready![/]")
        except Exception:
            pass
        try:
            app = self.app
            if app is not None and getattr(app, "_running", False):
                self.set_timer(0.14, self._remove_overlay)
                return
        except Exception:
            pass
        self._remove_overlay()

    def _remove_overlay(self) -> None:
        try:
            self.remove()
        except Exception:
            pass

    def on_key(self, event: events.Key) -> None:
        self._remove_overlay()

    def on_click(self, event: events.Click) -> None:
        self._remove_overlay()
