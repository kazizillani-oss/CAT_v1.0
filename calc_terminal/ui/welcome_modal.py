"""
CAT UI — WelcomeModal (Unified Retro Blue BIOS Boot Animation & Welcome Screen).

Single unified screen combining the retro BIOS POST boot animation and the
CAT CLI Welcome Screen (no separate plain-text boot screen):
  * Authentic deep cobalt BIOS blue (#0000aa), crisp white (#ffffff),
    bright yellow highlights (#ffff55), and 3D tall-bevel raised outer frame
    with a sunken (#000080) POST diagnostics bay;
  * Live progressive POST checks (System, Workspace, AI Model, Kitties,
    Hardware probe, background Fomoji status) synced to the boot bar;
  * Responsive layout: full 6-line CAT block logo on taller screens and
    compact 3-line cat badge on short terminals (< 28 rows);
  * Instant dismiss on any key, click, tap, or the Enter Workspace button;
    otherwise auto-transitions smoothly right after POST completes.
"""

if __name__ == "__main__":
    print("This is a library file and is not meant to be run directly.")
    import sys
    sys.exit(1)

import os
import threading

TEXTUAL_AVAILABLE = True
try:
    from textual.containers import Vertical, Horizontal
    from textual.screen import Screen
    from textual.widgets import Static, Button
    from textual.binding import Binding
except Exception:
    TEXTUAL_AVAILABLE = False

_MARKER = os.path.join(os.path.expanduser("~"), ".cct_welcome_seen")


def _version():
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


_VERSION = _version()

_HIGHLIGHTS = (
    "Unified Retro Blue BIOS Boot & Welcome Screen",
    "Universal Agent Skills (.agents/skills & .cat/skills) + Vercel Skills CLI bridge",
    "CAT Genesis, Hive & Intelligence Fabric multi-agent orchestration",
    "Truth Engine 2.0 evidence-based tool verification",
)


def _safe_int(s):
    try:
        return int(s)
    except (ValueError, TypeError):
        return 0


_VERSION_TUPLE = tuple(_safe_int(p) for p in _VERSION.split("."))


def _marker_path() -> str:
    data_dir = os.environ.get("CCT_DATA_DIR", "").strip()
    if data_dir and (os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV")):
        return os.path.join(data_dir, ".cct_welcome_seen")
    return _MARKER


def has_seen_version() -> bool:
    try:
        mp = _marker_path()
        if os.path.exists(mp):
            with open(mp, "r", encoding="utf-8") as f:
                seen = f.read().strip()
            return tuple(_safe_int(p) for p in seen.split(".")) >= _VERSION_TUPLE
    except Exception:
        pass
    return False


def mark_seen():
    try:
        mp = _marker_path()
        os.makedirs(os.path.dirname(mp), exist_ok=True)
        with open(mp, "w", encoding="utf-8") as f:
            f.write(_VERSION)
    except Exception:
        pass


def _format_fomoji_status() -> str:
    """Render live background Fomoji status line (never blocks startup)."""
    try:
        from ..fomoji_manager import get_fomoji_runtime_state
        st = get_fomoji_runtime_state() or {}
        status = str(st.get("status") or "").lower()
        port = st.get("port") or 3000
        if st.get("ready") or status == "ready":
            return f"[#55ff55]●[/] Fomoji Server Online [dim](:{port})[/]"
        step = str(st.get("step") or status or "initializing in background")
        if status in ("starting", "installing", "booting"):
            return f"[#ffff55]◐[/] Fomoji Server: {step}"
        if status == "error":
            return "[#ff9955]![/] Fomoji Server: offline (local mode)"
        return "[#dbe7ff]○[/] Fomoji Server: background check ready"
    except Exception:
        return "[#dbe7ff]○[/] Fomoji Server: local mode"


def _read_model_summary() -> str:
    try:
        from .. import aicore
        cfg = aicore.load_config() or {}
        prov = str(cfg.get("provider") or "").strip()
        mdl = str(cfg.get("model") or "").strip()
        if not mdl or mdl.lower() in ("none", "no model"):
            return "[#ffdd77]No model configured[/] [dim](/model to select)[/]"
        return f"[#ffffff]{prov.upper() if prov else 'AI'} / {mdl[:28]}[/]"
    except Exception:
        return "[#ffdd77]No model configured[/]"


def _read_workspace_label(app_ref=None) -> str:
    ws = None
    if app_ref is not None:
        ws = getattr(app_ref, "_workspace_root", None)
    if not ws:
        try:
            ws = os.getcwd()
        except Exception:
            ws = "~"
    base = os.path.basename(os.path.normpath(str(ws))) or str(ws)
    return base[:34]


if TEXTUAL_AVAILABLE:
    def _logo_lines():
        try:
            from ..app import LOGO
            if LOGO:
                return list(LOGO)
        except Exception:
            pass
        return [
            " ██████╗ █████╗ ████████╗",
            "██╔════╝██╔══██╗╚══██╔══╝",
            "██║     ███████║   ██║   ",
            "██║     ██╔══██║   ██║   ",
            "╚██████╗██║  ██║   ██║   ",
            " ╚═════╝╚═╝  ╚═╝   ╚═╝   ",
        ]

    _COMPACT_LOGO = [
        "  /\\_/\\   CAT CLI — CODING AGENT TERMINAL",
        " ( o.o )  UNIFIED BIOS POST & WELCOME SCREEN",
        "  > ^ <   ----------------------------------",
    ]

    _SPINNER_FRAMES = ["|", "/", "-", "\\"]

    class WelcomeModal(Screen):
        """Single unified Retro Blue BIOS POST Boot Animation & Welcome Screen."""

        CSS = """
        WelcomeModal {
            align: center middle;
            background: #0000aa;
            color: #ffffff;
        }
        #wm-box {
            width: 78;
            max-width: 96%;
            height: auto;
            max-height: 98%;
            background: #0000aa;
            color: #ffffff;
            border: tall #000044;
            border-top: tall #dbe7ff;
            border-left: tall #dbe7ff;
            border-bottom: tall #000044;
            border-right: tall #000044;
            padding: 0 2 1 2;
        }
        #wm-titlebar {
            height: 1;
            width: 100%;
            background: #c8d2e8;
            color: #000080;
            text-style: bold;
            content-align: center middle;
            text-align: center;
            margin-bottom: 1;
        }
        #wm-logo {
            height: auto;
            width: 100%;
            content-align: center top;
            text-align: center;
            color: #ffffff;
            margin-bottom: 1;
        }
        #wm-post-box {
            height: auto;
            width: 100%;
            background: #000077;
            border: tall #dbe7ff;
            border-top: tall #000044;
            border-left: tall #000044;
            border-bottom: tall #dbe7ff;
            border-right: tall #dbe7ff;
            padding: 0 1;
            margin-bottom: 1;
        }
        .wm-post-line {
            height: 1;
            width: 100%;
            color: #dbe7ff;
            text-align: left;
        }
        #wm-status {
            height: 1;
            width: 100%;
            text-align: center;
            color: #ffffff;
        }
        #wm-boot {
            height: 1;
            width: 100%;
            text-align: center;
            color: #ffffff;
            text-style: bold;
            margin-bottom: 1;
        }
        #wm-actions {
            height: 3;
            width: 100%;
            align-horizontal: center;
            content-align: center middle;
        }
        #wm-btn-go {
            background: #0a2472;
            color: #ffffff;
            text-style: bold;
            min-width: 26;
            height: 3;
            border: tall #000044;
            border-top: tall #dbe7ff;
            border-left: tall #dbe7ff;
            border-bottom: tall #000044;
            border-right: tall #000044;
        }
        #wm-btn-go:hover {
            background: #dbe7ff;
            color: #000080;
            text-style: bold;
        }
        #wm-btn-go:focus {
            background: #ffff55;
            color: #000080;
            text-style: bold;
        }
        #wm-keybar {
            height: 1;
            width: 100%;
            dock: bottom;
            background: #000077;
            color: #dbe7ff;
            text-align: center;
            content-align: center middle;
        }
        WelcomeModal.is-short #wm-post-box {
            margin-bottom: 0;
        }
        WelcomeModal.is-short #wm-logo {
            margin-bottom: 0;
        }
        WelcomeModal.is-short #wm-boot {
            margin-bottom: 0;
        }
        """

        BINDINGS = [
            Binding("escape", "cancel", "Skip"),
            Binding("enter", "cancel", "Continue"),
            Binding("space", "cancel", "Continue"),
        ]

        _BOOT_STEPS = 16
        _BOOT_INTERVAL = 0.05   # ~0.8s crisp retro BIOS POST animation
        _PULSE_INTERVAL = 0.40
        _POST_HOLD_SECONDS = 0.55  # brief pause at 100% so user sees completed Welcome

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._logo_lines = _logo_lines()
            self._hw_text = "[#ffff55]Probing CPU / RAM / GPU in background...[/]"
            self._boot_step = 1
            self._pulse_step = 0
            self._is_boot_done = False
            self._dismissed = False
            self._boot_timer = None
            self._pulse_timer = None

        def _render_fomoji_line(self) -> str:
            return _format_fomoji_status()

        def compose(self):
            with Vertical(id="wm-box"):
                yield Static(
                    f" CAT-BIOS SETUP & POST UTILITY v{_VERSION}  ·  CODING AGENT TERMINAL ",
                    id="wm-titlebar",
                )
                yield Static("", id="wm-logo")
                with Vertical(id="wm-post-box"):
                    yield Static("", id="wm-row-sys", classes="wm-post-line")
                    yield Static("", id="wm-row-ws", classes="wm-post-line")
                    yield Static("", id="wm-row-ai", classes="wm-post-line")
                    yield Static("", id="wm-row-hw", classes="wm-post-line")
                    yield Static("", id="wm-row-fomoji", classes="wm-post-line")
                yield Static(
                    f"[bold #ffff55]\\[{_SPINNER_FRAMES[0]}][/] Initializing CAT BIOS POST...",
                    id="wm-status",
                )
                yield Static(self._render_bar(1.0 / self._BOOT_STEPS), id="wm-boot")
                with Horizontal(id="wm-actions"):
                    yield Button(" Enter Workspace  ↵ ", id="wm-btn-go")
            yield Static(
                " [bold #ffff55]Enter/Space[/] Continue   │   "
                "[bold #ffff55]Esc[/] Skip POST   │   "
                "[bold #ffff55]Any Key / Tap[/] Enter CAT CLI ",
                id="wm-keybar",
            )

        def _is_short_viewport(self) -> bool:
            try:
                sz = getattr(self.app, "size", None)
                return bool(sz and sz.height < 28)
            except Exception:
                return False

        def _draw_logo(self):
            step = getattr(self, "_pulse_step", 0)
            color = "#ffffff" if step % 2 == 0 else "#dbe7ff"
            lines = _COMPACT_LOGO if self._is_short_viewport() else self._logo_lines
            try:
                logo = "\n".join(f"[bold {color}]{line}[/]" for line in lines)
                if logo == getattr(self, "_last_drawn_logo", None):
                    return
                self._last_drawn_logo = logo
                self.query_one("#wm-logo", Static).update(logo)
            except Exception:
                pass

        def _render_bar(self, fraction: float) -> str:
            fraction = max(0.0, min(1.0, fraction))
            total_width = 34
            filled = int(round(fraction * total_width))
            empty = total_width - filled
            pct = int(round(fraction * 100))
            return f"[bold #ffffff]{'█' * filled}[/][#3355cc]{'░' * empty}[/] [bold #ffff55]{pct:3d}%[/]"

        def _get_status_text(self, step: int) -> str:
            fraction = step / float(self._BOOT_STEPS)
            if fraction >= 1.0 or getattr(self, "_is_boot_done", False):
                return "[bold #55ff55]✓ POST Complete — Welcome to CAT CLI! Ready.[/]"
            if fraction < 0.25:
                return "Initializing active workspace & runtime..."
            if fraction < 0.50:
                return "Checking hardware profile & memory..."
            if fraction < 0.80:
                return "Mounting AI Kitties, Skills & Fomoji status..."
            return "Ready — opening CAT CLI developer workspace..."

        def _badge(self, ready: bool) -> str:
            return "[bold #55ff55][OK][/]" if ready else "[bold #ffff55][..][/]"

        def _update_post_rows(self):
            step = getattr(self, "_boot_step", 0)
            frac = min(1.0, step / float(self._BOOT_STEPS))
            try:
                app_ref = self.app
            except Exception:
                app_ref = None
            ws_label = _read_workspace_label(app_ref)
            mdl_label = _read_model_summary()
            rows = {
                "#wm-row-sys": f"{self._badge(True)}  [bold #ffffff]SYSTEM   :[/] CAT CLI v{_VERSION}  ·  6 Kitties Ready",
                "#wm-row-ws": f"{self._badge(frac >= 0.20)}  [bold #ffffff]WORKSPACE:[/] {ws_label}",
                "#wm-row-ai": f"{self._badge(frac >= 0.50)}  [bold #ffffff]AI MODEL :[/] {mdl_label}",
                "#wm-row-hw": f"{self._badge(frac >= 0.65 and 'Probing' not in self._hw_text)}  [bold #ffffff]HARDWARE :[/] {self._hw_text}",
                "#wm-row-fomoji": f"{self._badge(frac >= 0.80)}  [bold #ffffff]FOMOJI   :[/] {self._render_fomoji_line()}",
            }
            for sel, text in rows.items():
                try:
                    self.query_one(sel, Static).update(text)
                except Exception:
                    pass

        def _update_boot_view(self):
            step = getattr(self, "_boot_step", 0)
            fraction = min(1.0, step / float(self._BOOT_STEPS))
            ch = _SPINNER_FRAMES[step % len(_SPINNER_FRAMES)]
            status_text = self._get_status_text(step)
            self._update_post_rows()
            try:
                self.query_one("#wm-boot", Static).update(self._render_bar(fraction))
            except Exception:
                pass
            try:
                if fraction >= 1.0:
                    self.query_one("#wm-status", Static).update(status_text)
                else:
                    self.query_one("#wm-status", Static).update(
                        f"[bold #ffff55]\\[{ch}][/] {status_text}"
                    )
            except Exception:
                pass

        def _load_hw_async(self):
            def _probe():
                try:
                    from ..hardware_analyzer import HardwareAnalyzer
                    prof = HardwareAnalyzer.analyze()
                    gpu_str = f"{prof.gpu_name[:16]} ({prof.vram_gb:.1f}GB)" if prof.has_gpu else "CPU Only"
                    line = (
                        f"[#ffffff]{prof.cpu_model[:18]}[/] · "
                        f"[#ffffff]{prof.ram_total_gb:.0f}GB RAM[/] · "
                        f"[#ffffff]{gpu_str}[/]"
                    )
                    app_ref = self.app
                    if app_ref and getattr(app_ref, "_running", False):
                        app_ref.call_from_thread(self._set_hw_line, line)
                except Exception:
                    pass

            threading.Thread(target=_probe, daemon=True, name="cat-bios-hw").start()

        def _set_hw_line(self, line: str):
            self._hw_text = line
            self._update_post_rows()

        def _tick_boot(self):
            if self._dismissed:
                return
            self._boot_step = getattr(self, "_boot_step", 0) + 1
            if self._boot_step >= self._BOOT_STEPS:
                self._boot_step = self._BOOT_STEPS
                self._is_boot_done = True
                if self._boot_timer is not None:
                    try:
                        self._boot_timer.stop()
                    except Exception:
                        pass
                self._update_boot_view()

                def _auto_dismiss():
                    if not self._dismissed:
                        self.dismiss("auto")

                try:
                    self.set_timer(self._POST_HOLD_SECONDS, _auto_dismiss)
                except Exception:
                    _auto_dismiss()
                return
            self._update_boot_view()

        def _tick_pulse(self):
            self._pulse_step = getattr(self, "_pulse_step", 0) + 1
            self._draw_logo()

        def _sync_layout_class(self):
            short = self._is_short_viewport()
            self.set_class(short, "is-short")
            self._last_drawn_logo = None
            self._draw_logo()

        def on_mount(self):
            self._pulse_step = 0
            # Continue seamlessly from the frame-0 BIOS POST handoff percentage
            # so boot animation and Welcome UI are literally one continuous progression.
            handoff = os.environ.pop("CAT_BIOS_HANDOFF_PCT", None)
            start_step = 1
            if handoff:
                try:
                    pct = max(0, min(92, int(handoff)))
                    start_step = max(1, min(self._BOOT_STEPS - 2, int(round((pct / 100.0) * self._BOOT_STEPS))))
                except Exception:
                    start_step = 1
            self._boot_step = start_step
            self._is_boot_done = False
            self._dismissed = False
            self._sync_layout_class()
            self._update_boot_view()
            self._boot_timer = self.set_interval(self._BOOT_INTERVAL, self._tick_boot)
            self._pulse_timer = self.set_interval(self._PULSE_INTERVAL, self._tick_pulse)
            self._load_hw_async()
            try:
                self.query_one("#wm-btn-go", Button).focus()
            except Exception:
                pass
            mark_seen()

        def on_unmount(self):
            for timer_name in ("_boot_timer", "_pulse_timer"):
                t = getattr(self, timer_name, None)
                if t is not None:
                    try:
                        t.stop()
                    except Exception:
                        pass

        def on_resize(self, event):
            self._sync_layout_class()
            try:
                self.refresh(layout=True)
            except Exception:
                pass

        def on_key(self, event):
            self.dismiss("key")

        def action_cancel(self):
            self.dismiss("cancel")

        def on_button_pressed(self, event):
            self.dismiss("button")

        def on_click(self, event):
            self.dismiss("click")

        def dismiss(self, result=None):
            if self._dismissed:
                return None
            self._dismissed = True
            mark_seen()
            try:
                super().dismiss(result)
            except Exception:
                pass
            return None

else:
    WelcomeModal = None
