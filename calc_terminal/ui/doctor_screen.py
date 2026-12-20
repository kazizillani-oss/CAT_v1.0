"""
CAT UI — DoctorScreen: Unified Diagnostics Dashboard.
"""

from __future__ import annotations

if __name__ == "__main__":
    print("Library module.")
    import sys
    sys.exit(1)

TEXTUAL_AVAILABLE = True
try:
    from textual.containers import Vertical, Horizontal, VerticalScroll
    from textual.screen import Screen
    from textual.widgets import Static, Button
    from textual.binding import Binding
except Exception:
    TEXTUAL_AVAILABLE = False


if TEXTUAL_AVAILABLE:

    class DoctorScreen(Screen):
        """Interactive TUI Diagnostics screen powered by unified DoctorEngine."""

        CSS = """
        DoctorScreen { align: center middle; background: rgba(0, 0, 0, 0.72); }
        #doc-box {
            width: 88%; max-width: 112; height: 85%; background: $surface;
            border: tall $border; layout: vertical;
        }
        #doc-titlebar {
            height: 3; padding: 0 2; background: $panel;
            border-bottom: solid $border; layout: horizontal; align-vertical: middle;
        }
        #doc-title { width: 1fr; text-style: bold; color: #e0af68; }
        #doc-summary { padding: 1 2; height: 3; color: $text; }
        #doc-list { height: 1fr; padding: 0 2 1 2; }
        .doc-row { background: $panel; border: solid $border; padding: 1; margin-bottom: 1; height: auto; }
        #doc-actions {
            height: 4; padding: 0 2; border-top: solid $border; background: $panel;
            layout: horizontal; align: right middle;
        }
        #doc-actions Button { margin-left: 1; height: 3; }
        """

        BINDINGS = [Binding("escape", "dismiss_screen", "Close")]

        def compose(self):
            with Vertical(id="doc-box"):
                with Horizontal(id="doc-titlebar"):
                    yield Static("🩺  CAT System Diagnostics (Doctor)", id="doc-title")
                    yield Button("✕", id="doc-close-top", classes="cct-modal-close-btn")
                yield Static("", id="doc-summary")
                yield VerticalScroll(id="doc-list")
                with Horizontal(id="doc-actions"):
                    yield Button("⟳ Re-Scan", id="doc-refresh")
                    yield Button("Close", id="doc-close", variant="primary")

        def on_mount(self):
            self._run_scan()

        def _run_scan(self):
            if getattr(self, "_scanning", False):
                return
            self._scanning = True
            try:
                self.query_one("#doc-summary", Static).update("Running diagnostics…")
            except Exception:
                pass

            def _worker():
                try:
                    from ..diagnostics.doctor_engine import doctor_engine
                    rep = doctor_engine.run_diagnostics()
                except Exception as exc:
                    err_msg = str(exc)
                    def _err(msg=err_msg):
                        self._scanning = False
                        try:
                            self.query_one("#doc-summary", Static).update(f"[red]Diagnostics failed: {msg}[/red]")
                        except Exception:
                            pass
                    try:
                        self.app.call_from_thread(_err)
                    except Exception:
                        pass
                    return

                def _apply():
                    self._scanning = False
                    try:
                        self.query_one("#doc-summary", Static).update(
                            f"Overall Health: [b]{rep.overall_status}[/b] · Checks Run: {len(rep.dimensions)}"
                        )
                        lst = self.query_one("#doc-list", VerticalScroll)
                        for c in list(lst.children):
                            c.remove()
                        color_map = {
                            "HEALTHY": "green",
                            "DEGRADED": "yellow",
                            "NOT_CONFIGURED": "cyan",
                            "UNAVAILABLE": "red",
                        }
                        for dim in rep.dimensions:
                            col = color_map.get(dim.status, "white")
                            rec = f"\n  [yellow]Fix:[/yellow] {dim.recommendation}" if dim.recommendation else ""
                            lst.mount(Static(f"[{col}][{dim.status}][/{col}] [b]{dim.name}[/b]: {dim.summary}{rec}", classes="doc-row"))
                    except Exception:
                        pass
                try:
                    self.app.call_from_thread(_apply)
                except Exception:
                    pass

            try:
                self.run_worker(_worker, thread=True, exclusive=True)
            except Exception:
                import threading
                threading.Thread(target=_worker, daemon=True).start()

        def on_button_pressed(self, event):
            bid = event.button.id or ""
            if bid in ("doc-close", "doc-close-top"):
                self.dismiss(None)
            elif bid == "doc-refresh":
                self._run_scan()

        def action_dismiss_screen(self):
            self.dismiss(None)
