"""
CAT UI — ProcessManagerScreen: Concurrent Subprocess Monitor, Logs & Controls.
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

    class ProcessManagerScreen(Screen):
        """Monitor and control concurrent CAT subprocesses with live output tail."""

        CSS = """
        ProcessManagerScreen { align: center middle; background: rgba(0, 0, 0, 0.72); }
        #pm-box {
            width: 88%; max-width: 112; height: 84%; background: $surface;
            border: tall $border; layout: vertical;
        }
        #pm-titlebar {
            height: 3; padding: 0 2; background: $panel;
            border-bottom: solid $border; layout: horizontal; align-vertical: middle;
        }
        #pm-title { width: 1fr; text-style: bold; color: #e0af68; }
        #pm-list { height: 1fr; padding: 1 2; }
        .pm-card { background: $panel; border: solid $border; padding: 1 2; margin-bottom: 1; height: auto; }
        .pm-card-actions { height: 3; margin-top: 1; layout: horizontal; }
        .pm-card-actions Button { margin-right: 1; height: 3; }
        #pm-actions {
            height: 4; padding: 0 2; border-top: solid $border; background: $panel;
            layout: horizontal; align: right middle;
        }
        #pm-actions Button { margin-left: 1; height: 3; }
        """

        BINDINGS = [Binding("escape", "dismiss_screen", "Close")]

        def __init__(self):
            super().__init__()
            self._timer = None

        def compose(self):
            with Vertical(id="pm-box"):
                with Horizontal(id="pm-titlebar"):
                    yield Static("⚡  CAT Process Manager", id="pm-title")
                    yield Button("✕", id="pm-close-top", classes="cct-modal-close-btn")
                yield VerticalScroll(id="pm-list")
                with Horizontal(id="pm-actions"):
                    yield Button("⟳ Refresh", id="pm-refresh")
                    yield Button("⏹ Stop All", id="pm-stop-all", variant="warning")
                    yield Button("Close", id="pm-close", variant="primary")

        def on_mount(self):
            self._render_list()
            self._timer = self.set_interval(1.5, self._render_list)

        def on_unmount(self):
            if self._timer is not None:
                try:
                    self._timer.stop()
                except Exception:
                    pass
                self._timer = None

        def _render_list(self):
            from ..terminal_processes import get_process_manager
            pm = get_process_manager()
            lst = self.query_one("#pm-list", VerticalScroll)
            for c in list(lst.children):
                c.remove()
            procs = pm.list_processes()
            if not procs:
                lst.mount(Static("No managed subprocesses recorded yet.", classes="pm-card"))
                return
            for p in procs[:15]:
                logs = "\n".join(pm.get_logs(p["id"], tail=4))
                card = Vertical(classes="pm-card")
                lst.mount(card)
                card.mount(Static(
                    f"[b]{p['label']}[/b] ({p['id']}) · PID {p['pid']} · [{p['status'].upper()}] · {p['duration_seconds']}s\n"
                    f"Command: {p['command']}\n"
                    + (f"[dim]{logs}[/dim]" if logs else "[dim](no output)[/dim]")
                ))
                if p["status"] in ("running", "starting"):
                    row = Horizontal(classes="pm-card-actions")
                    card.mount(row)
                    row.mount(Button("Stop", id=f"pm-stop-{p['id']}", variant="error"))
                    row.mount(Button("Restart", id=f"pm-restart-{p['id']}"))

        def on_button_pressed(self, event):
            bid = event.button.id or ""
            from ..terminal_processes import get_process_manager
            pm = get_process_manager()
            if bid in ("pm-close", "pm-close-top"):
                self.dismiss(None)
            elif bid == "pm-refresh":
                self._render_list()
            elif bid == "pm-stop-all":
                pm.stop_all()
                self._render_list()
            elif bid.startswith("pm-stop-"):
                pm.stop(bid[len("pm-stop-"):])
                self._render_list()
            elif bid.startswith("pm-restart-"):
                pm.restart(bid[len("pm-restart-"):])
                self._render_list()

        def action_dismiss_screen(self):
            self.dismiss(None)
