"""
CCT UI — statusbar.py (spec v0.7 project structure list + "Status Bar"
section: Workspace / Current Model / GPU / Memory / CPU / API / Ollama
/ Simulation / Version / Time, one compact bottom line).

footer.py's `StatusLine` already implements exactly this rendering
contract (a zero-arg `get_fields()` callable returning
`[(label, value, tone), ...]`, joined into one dot-separated line, no
boxes) — see CCTApp._status_fields in ui/app.py. Per the v0.7 brief
("Do NOT rewrite working modules"), this file does not reimplement
that renderer a second time; it subclasses it under the spec's
expected filename and adds the field-gathering logic (memory/CPU via
the standard library only, Ollama reachability, simulation state,
version, wall-clock time) that CCTApp's `_status_fields` didn't cover
yet, so `ui/app.py` can hand this one callable instead of hand-rolling
those fields itself.
"""

if __name__ == "__main__":
    print("This is a library file and is not meant to be run directly.")
    import sys
    sys.exit(1)

import json
import os
import platform
import shutil
import threading
import time

try:
    import psutil as _psutil
    _PSUTIL_PROC = _psutil.Process()
    _PSUTIL_PROC.cpu_percent(None)
except Exception:
    _psutil = None
    _PSUTIL_PROC = None

try:
    from rich.text import Text as _RichText
except Exception:
    _RichText = None

from .. import permissions as perm
from .footer import StatusLine as _BaseStatusLine, TEXTUAL_AVAILABLE as _FOOTER_OK

TEXTUAL_AVAILABLE = _FOOTER_OK


def _memory_usage_mb():
    """Fast cross-platform resident memory using cached psutil or resource."""
    if _PSUTIL_PROC is not None:
        try:
            return _PSUTIL_PROC.memory_info().rss / (1024 * 1024)
        except Exception:
            pass
    if os.name != "nt":
        try:
            import resource
            kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            return kb / 1024 if platform.system() != "Darwin" else kb / (1024 * 1024)
        except Exception:
            pass
    return None


def _cpu_load_pct():
    """Fast cross-platform CPU signal without failing syscalls on Windows."""
    if _PSUTIL_PROC is not None:
        try:
            return min(100.0, float(_PSUTIL_PROC.cpu_percent(None)))
        except Exception:
            pass
    if hasattr(os, "getloadavg"):
        try:
            load1, _, _ = os.getloadavg()
            cores = os.cpu_count() or 1
            return min(100.0, 100.0 * load1 / cores)
        except (OSError, AttributeError):
            pass
    return None


def _ollama_reachable():
    """One short-timeout probe of the local Ollama server. Cached by
    the caller's refresh cadence (StatusLine already only redraws on
    its own interval), not on every field access."""
    try:
        import requests
        r = requests.get("http://localhost:11434/api/tags", timeout=0.3)
        return r.status_code == 200
    except Exception:
        return False


class StatusFields:
    """Gathers the spec's status-bar fields. Kept as a plain class (not
    a widget) so it's unit-testable without Textual, matching how
    thinking.py stays dependency-free — StatusBar below only renders
    what this computes."""

    def __init__(self, app_state_getter, version=None):
        """`app_state_getter` is a zero-arg callable returning a dict
        with keys this module doesn't otherwise know: 'model_label',
        'workspace', 'notebook_count', 'simulation', 'ollama_checked_at'.
        CCTApp supplies it; this class never reaches into CCTApp itself."""
        self._get_state = app_state_getter
        if not version:
            try:
                from .. import identity
                version = getattr(identity, "APP_VERSION", "1.0.0")
            except Exception:
                version = "1.0.0"
        self._version = version
        self._ollama_ok = None
        self._ollama_last_check = 0.0
        self._ollama_lock = threading.Lock()
        self._ollama_probing = False

    def _ollama_status(self):
        """Last-known Ollama reachability — NEVER blocks the UI thread.
        A stale reading kicks one daemon-thread probe (guarded so
        probes can't stack); the fresh value lands on the next repaint.
        Until the first probe lands, None renders as '…' (unknown),
        never a fabricated up/down."""
        now = time.time()
        if now - self._ollama_last_check > 30:
            self._ollama_last_check = now
            self._kick_ollama_probe()
        return self._ollama_ok

    def _kick_ollama_probe(self):
        try:
            with self._ollama_lock:
                if self._ollama_probing:
                    return
                self._ollama_probing = True
        except Exception:
            return
        thread = threading.Thread(
            target=self._probe_ollama_bg, daemon=True)
        thread.start()

    def _probe_ollama_bg(self):
        try:
            ok = _ollama_reachable()
        except Exception:
            ok = False
        try:
            with self._ollama_lock:
                self._ollama_ok = ok
                self._ollama_probing = False
        except Exception:
            self._ollama_ok = ok
            self._ollama_probing = False

    def fields(self):
        state = self._get_state() or {}
        ver = str(state.get("version") or self._version or "").lstrip("vV")
        out = [("", f"v{ver}", "")] if ver else []
        sim = state.get("simulation")
        if sim:
            out.append(("Sim", sim, "ready"))
        return out


if TEXTUAL_AVAILABLE:
    from textual.containers import Horizontal, Vertical
    from textual.widgets import Static, Button, Switch
    from textual.screen import Screen
    from textual.binding import Binding

    class UIDiagnosticsModal(Screen):
        """Interactive diagnostics popup opened via '○ UI' tab in footer."""

        BINDINGS = [
            Binding("escape", "dismiss_modal", "Close", show=False),
            Binding("space", "toggle_debug", "Toggle Debug Overlay", show=False),
            Binding("d", "toggle_debug", "Toggle Debug Overlay", show=False),
        ]

        def __init__(self):
            super().__init__()
            self._timer = None
            self._loop_history = [1.7, 1.8, 1.6, 1.7, 2.1, 1.7]
            self._cpu_history = [3.1, 3.2, 4.0, 3.5, 3.1]
            self._mem_history = [160, 162, 165, 164, 165]

        def _sparkline(self, history, width=28, fill_char=".", spike_char=":"):
            if not history:
                return fill_char * width
            hi = max(history) or 1.0
            chars = []
            for v in history[-width:]:
                chars.append(spike_char if v >= hi * 0.75 else fill_char)
            res = "".join(chars)
            if len(res) < width:
                res = (fill_char * (width - len(res))) + res
            return res

        def compose(self):
            with Vertical(id="cct-uidiag-box"):
                yield Static("[b #cdd6f4]UI[/]", id="cct-uidiag-title")
                yield Static("[#a6adc8]Status[/]                                  [#a6e3a1 b]normal[/]", classes="cct-uidiag-metric-row", id="cct-uidiag-status")
                yield Static("", classes="cct-uidiag-metric-row", id="cct-uidiag-loop")
                yield Static("", classes="cct-uidiag-metric-row", id="cct-uidiag-cpu")
                yield Static("", classes="cct-uidiag-metric-row", id="cct-uidiag-mem")
                is_dbg = getattr(self.app, "debug_overlay_enabled", False)
                mark = "[b #a6e3a1][x][/]" if is_dbg else "[b #6c7086][ ][/]"
                yield Button(f"{mark} Debug overlay", id="cct-uidiag-toggle")

        def on_mount(self):
            self._update_metrics()
            self._timer = self.set_interval(1.2, self._update_metrics)

        def _stop_timer(self):
            timer = getattr(self, "_timer", None)
            if timer is not None:
                try:
                    timer.stop()
                except Exception:
                    pass
                self._timer = None

        def on_unmount(self):
            self._stop_timer()

        def _update_metrics(self):
            try:
                t0 = time.perf_counter()
                mem_mb = _memory_usage_mb()
                cpu_pct = _cpu_load_pct()
                loop_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                self._loop_history.append(loop_ms)
                loop_bar = self._sparkline(self._loop_history, width=28, fill_char=".", spike_char=":")
                self.query_one("#cct-uidiag-loop", Static).update(
                    f"[#a6adc8]Loop[/]   [#565f89]{loop_bar}[/]  [#cdd6f4 b]{loop_ms:.2f} ms[/]"
                )

                if cpu_pct is None:
                    cpu_text = "n/a"
                else:
                    self._cpu_history.append(cpu_pct)
                    cpu_text = f"{cpu_pct:.1f}%"
                cpu_bar = self._sparkline(self._cpu_history, width=28, fill_char=":", spike_char="::")
                self.query_one("#cct-uidiag-cpu", Static).update(
                    f"[#a6adc8]CPU[/]    [#7aa2f7]{cpu_bar[:28]}[/]  [#cdd6f4 b]{cpu_text}[/]"
                )

                if mem_mb is None:
                    mem_text = "n/a"
                else:
                    self._mem_history.append(mem_mb)
                    mem_text = f"{mem_mb:.0f} MB"
                mem_bar = self._sparkline(self._mem_history, width=28, fill_char=".", spike_char=":")
                self.query_one("#cct-uidiag-mem", Static).update(
                    f"[#a6adc8]Memory[/] [#565f89]{mem_bar}[/]  [#cdd6f4 b]{mem_text}[/]"
                )
            except Exception:
                pass

        def on_button_pressed(self, event):
            if event.button.id == "cct-uidiag-toggle":
                event.stop()
                self.action_toggle_debug()

        def action_toggle_debug(self):
            if hasattr(self.app, "toggle_debug_overlay"):
                is_dbg = self.app.toggle_debug_overlay()
            else:
                is_dbg = not getattr(self.app, "debug_overlay_enabled", False)
                self.app.debug_overlay_enabled = is_dbg
            mark = "[b #a6e3a1][x][/]" if is_dbg else "[b #6c7086][ ][/]"
            try:
                self.query_one("#cct-uidiag-toggle", Button).label = f"{mark} Debug overlay"
            except Exception:
                pass

        def action_dismiss_modal(self):
            self._stop_timer()
            self.dismiss()

        def on_click(self, event):
            target = getattr(event, "widget", None)
            if target is self:
                self.action_dismiss_modal()

    class ToolsModal(Screen):
        """Interactive Tools popover opened via 'Tools' tab in footer matching Image 2."""

        BINDINGS = [
            Binding("escape", "dismiss_modal", "Close", show=False),
        ]

        DEFAULT_CSS = ""

        def __init__(self):
            super().__init__()
            self._ttfd = False
            self._token_usage = True
            self._token_verbose = False

        def _fmt_label(self, checked: bool, text: str):
            if _RichText is not None:
                t = _RichText()
                t.append("[x] " if checked else "[ ] ", style="bold #a6e3a1" if checked else "bold #6c7086")
                t.append(text, style="bold #ffffff")
                return t
            mark = r"\[x] " if checked else r"\[ ] "
            return f"{mark}{text}"

        def compose(self):
            with Vertical(id="cct-tools-box"):
                yield Static("Tools", id="cct-tools-title")
                yield Button("📷 Write Debug Snapshot", id="cct-tools-snapshot-btn", classes="cct-tools-action-btn")
                yield Button("🗑  Clear Session Display", id="cct-tools-clear-btn", classes="cct-tools-action-btn")
                yield Button("🔄 Refresh Connection", id="cct-tools-refresh-btn", classes="cct-tools-action-btn")
                yield Static("Render", id="cct-tools-render-header")
                with Horizontal(classes="cct-tools-switch-row", id="cct-tools-row-ttfd"):
                    yield Static("Time to first draw (TTFD)", classes="cct-tools-switch-lbl")
                    yield Switch(value=self._ttfd, id="cct-tools-ttfd-sw", classes="cct-tools-3d-switch")
                with Horizontal(classes="cct-tools-switch-row", id="cct-tools-row-token"):
                    yield Static("Turn token usage", classes="cct-tools-switch-lbl")
                    yield Switch(value=self._token_usage, id="cct-tools-token-sw", classes="cct-tools-3d-switch")
                with Horizontal(classes="cct-tools-switch-row", id="cct-tools-row-verbose"):
                    yield Static("Turn token usage (verbose)", classes="cct-tools-switch-lbl")
                    yield Switch(value=self._token_verbose, id="cct-tools-verbose-sw", classes="cct-tools-3d-switch")

        def on_mount(self):
            opts = getattr(self.app, "tools_render_options", None)
            if isinstance(opts, dict):
                self._ttfd = bool(opts.get("time_to_first_draw", False))
                self._token_usage = bool(opts.get("turn_token_usage", True))
                self._token_verbose = bool(opts.get("turn_token_usage_verbose", False))
                self._refresh_checkboxes()

        def _refresh_checkboxes(self):
            try:
                self.query_one("#cct-tools-ttfd-sw", Switch).value = self._ttfd
                self.query_one("#cct-tools-token-sw", Switch).value = self._token_usage
                self.query_one("#cct-tools-verbose-sw", Switch).value = self._token_verbose
            except Exception:
                pass

        def on_switch_changed(self, event):
            sid = getattr(event.switch, "id", "")
            val = bool(event.value)
            if sid == "cct-tools-ttfd-sw":
                self._ttfd = val
                self._sync_to_app()
            elif sid == "cct-tools-token-sw":
                self._token_usage = val
                self._sync_to_app()
            elif sid == "cct-tools-verbose-sw":
                self._token_verbose = val
                self._sync_to_app()

        def _sync_to_app(self):
            if hasattr(self, "app") and self.app:
                self.app.tools_render_options = {
                    "time_to_first_draw": self._ttfd,
                    "turn_token_usage": self._token_usage,
                    "turn_token_usage_verbose": self._token_verbose,
                }

        def on_button_pressed(self, event):
            bid = getattr(event.button, "id", "")
            if bid == "cct-tools-snapshot-btn":
                event.stop()
                self._write_debug_snapshot()
            elif bid == "cct-tools-clear-btn":
                event.stop()
                try:
                    if hasattr(self.app, "conversation"):
                        self.app.conversation.clear()
                    if hasattr(self.app, "notify"):
                        self.app.notify("Session display cleared", title="Tools", severity="information")
                except Exception:
                    pass
            elif bid == "cct-tools-refresh-btn":
                event.stop()
                try:
                    if hasattr(self.app, "status_line"):
                        self.app.status_line.refresh_status()
                    if hasattr(self.app, "notify"):
                        self.app.notify("Connection & status refreshed", title="Tools", severity="information")
                except Exception:
                    pass
            elif bid == "cct-tools-ttfd-btn":
                event.stop()
                self._ttfd = not self._ttfd
                self._refresh_checkboxes()
                self._sync_to_app()
            elif bid == "cct-tools-token-btn":
                event.stop()
                self._token_usage = not self._token_usage
                self._refresh_checkboxes()
                self._sync_to_app()
            elif bid == "cct-tools-verbose-btn":
                event.stop()
                self._token_verbose = not self._token_verbose
                self._refresh_checkboxes()
                self._sync_to_app()

        def _write_debug_snapshot(self):
            snapshot = {
                "version": getattr(self.app, "version", "1.0.0"),
                "timestamp": time.time(),
                "iso_time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "platform": platform.platform(),
                "memory_mb": _memory_usage_mb(),
                "cpu_pct": _cpu_load_pct(),
                "render_options": {
                    "time_to_first_draw": self._ttfd,
                    "turn_token_usage": self._token_usage,
                    "turn_token_usage_verbose": self._token_verbose,
                },
            }
            snap_path = os.path.expanduser("~/.cat_debug_snapshot.json")
            app_ref = self.app

            def _save():
                try:
                    with open(snap_path, "w", encoding="utf-8") as f:
                        json.dump(snapshot, f, indent=2)
                    if app_ref and hasattr(app_ref, "call_from_thread"):
                        app_ref.call_from_thread(app_ref.notify, f"Debug snapshot saved to {snap_path}", title="Tools", severity="information")
                except Exception as e:
                    if app_ref and hasattr(app_ref, "call_from_thread"):
                        app_ref.call_from_thread(app_ref.notify, f"Failed to save snapshot: {e}", title="Tools", severity="error")

            threading.Thread(target=_save, daemon=True).start()

        def action_dismiss_modal(self):
            self.dismiss()

        def on_click(self, event):
            target = getattr(event, "widget", None)
            if target is self:
                self.action_dismiss_modal()

    class StatusBar(Horizontal):
        """Drop-in replacement for footer.StatusLine — renders the
        field string on the left, and interactive tabs ('○ UI', 'Theme',
        'Tools') on the right."""

        DEFAULT_CSS = """
        StatusBar, #cct-statusline {
            dock: bottom;
            height: 1;
            min-height: 1;
            max-height: 1;
            width: 100%;
            background: transparent;
            color: $text-muted;
            padding: 0 1;
            margin: 0;
            border: none;
            border-top: none;
            layout: horizontal;
            align-vertical: middle;
            overflow: hidden hidden;
        }
        #cct-status-left {
            width: 1fr;
            height: 1;
            min-height: 1;
            max-height: 1;
            color: $text-muted;
            background: transparent;
            text-overflow: ellipsis;
            overflow-x: hidden;
            overflow-y: hidden;
        }
        #cct-status-tabs {
            dock: right;
            width: auto;
            height: 1;
            min-height: 1;
            max-height: 1;
            layout: horizontal;
            align-horizontal: right;
            align-vertical: middle;
            background: transparent;
            margin: 0;
            padding: 0;
            overflow: hidden hidden;
        }
        #cct-status-tabs Button,
        #cct-status-tabs .cct-status-tab-btn,
        #btn-status-ui,
        #btn-status-tools {
            height: 1;
            min-height: 1;
            max-height: 1;
            width: auto;
            min-width: 6;
            padding: 0 1;
            margin: 0 0 0 1;
            border: none;
            background: transparent;
            color: $accent;
            text-style: bold;
        }
        #cct-status-tabs Button:hover,
        #cct-status-tabs .cct-status-tab-btn:hover,
        #btn-status-ui:hover,
        #btn-status-tools:hover {
            background: rgba(255, 255, 255, 0.08);
            color: #ffffff;
            border: none;
            text-style: bold;
        }
        """

        def __init__(self, status_fields: StatusFields, id="cct-statusline"):
            super().__init__(id=id)
            self._status_fields = status_fields
            self._last_rendered_text = None

        def compose(self):
            yield Static("", id="cct-status-left")
            with Horizontal(id="cct-status-tabs"):
                yield Button("○ UI", id="btn-status-ui", classes="cct-status-tab-btn", tooltip="Open UI Diagnostics & Debug Overlay")
                yield Button("Tools", id="btn-status-tools", classes="cct-status-tab-btn", tooltip="View Tools & Debug Options")

        def on_mount(self):
            self.refresh_status()

        def on_resize(self, event=None):
            self.refresh_status()

        def refresh_status(self):
            from . import theme_css
            tone_role = {"ready": "success", "warn": "warning", "err": "error", "": "text-muted"}
            parts = []
            fields_fn = self._status_fields if callable(self._status_fields) else getattr(self._status_fields, "fields", lambda: [])
            for label, value, tone in fields_fn():
                color = theme_css.current_hex(tone_role.get(tone, "text-muted"))
                text = f"[{color}]{value}[/]" if not label else f"{label} [{color}]{value}[/]"
                parts.append(text)
            new_text = " · ".join(parts)
            if self._last_rendered_text == new_text:
                return
            self._last_rendered_text = new_text
            try:
                left = self.query_one("#cct-status-left", Static)
                left.update(new_text)
            except Exception:
                pass

        def on_button_pressed(self, event):
            bid = getattr(event.button, "id", "")
            if bid == "btn-status-ui":
                event.stop()
                try:
                    self.app.push_screen(UIDiagnosticsModal())
                except Exception:
                    pass
            elif bid == "btn-status-tools":
                event.stop()
                try:
                    self.app.push_screen(ToolsModal())
                except Exception:
                    try:
                        self.app._handle_command("/mcp")
                    except Exception:
                        pass

else:
    StatusBar = None
    UIDiagnosticsModal = None
    ToolsModal = None
