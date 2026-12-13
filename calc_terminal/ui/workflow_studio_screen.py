"""
CAT UI — WorkflowStudioScreen: Persistent DAG Workflow Studio.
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
    from textual import work
except Exception:
    TEXTUAL_AVAILABLE = False


if TEXTUAL_AVAILABLE:

    class WorkflowStudioScreen(Screen):
        """Interactive Workflow Studio backed by persistent WorkflowBuilder."""

        CSS = """
        WorkflowStudioScreen { align: center middle; background: rgba(0, 0, 0, 0.72); }
        #wf-box {
            width: 88%; max-width: 112; height: 85%; background: $surface;
            border: tall $border; layout: vertical; overflow: hidden;
        }
        #wf-titlebar {
            height: 3; min-height: 3; max-height: 3; padding: 0 1; background: $panel;
            border-bottom: solid $border; layout: horizontal; align-vertical: middle; overflow: hidden;
        }
        #wf-title { width: 1fr; text-style: bold; color: #e0af68; }
        Button.cct-modal-close-btn, Button.cct-modal-close-btn:ansi.-style-default, Button.cct-modal-close-btn:ansi.-style-flat {
            width: 4; min-width: 4; max-width: 4; height: 1; min-height: 1; max-height: 1;
            padding: 0; margin: 0; border: none; offset: 0 0;
        }
        #wf-body { height: 1fr; padding: 1 2; }
        .wf-card { background: $panel; border: solid $border; padding: 1 2; margin-bottom: 1; height: auto; }
        .wf-card-actions { height: 3; margin-top: 1; layout: horizontal; }
        .wf-card-actions Button { margin-right: 1; height: 3; }
        #wf-status { padding: 0 2; height: 2; color: $text-muted; }
        #wf-actions {
            height: 4; padding: 0 2; border-top: solid $border; background: $panel;
            layout: horizontal; align: right middle;
        }
        #wf-actions Button { margin-left: 1; height: 3; }
        """

        BINDINGS = [Binding("escape", "dismiss_screen", "Close")]

        def __init__(self, workspace_root: str | None = None):
            super().__init__()
            self._workspace_root = workspace_root

        def compose(self):
            with Vertical(id="wf-box"):
                with Horizontal(id="wf-titlebar"):
                    yield Static("⚙  CAT Workflow Studio", id="wf-title")
                    yield Button("✕", id="wf-close-top", classes="cct-modal-close-btn")
                with VerticalScroll(id="wf-body"):
                    pass
                yield Static("Select a workflow to execute or view run history.", id="wf-status")
                with Horizontal(id="wf-actions"):
                    yield Button("⟳ Refresh", id="wf-refresh")
                    yield Button("Close", id="wf-close", variant="primary")

        def on_mount(self):
            self._render_workflows()

        def _render_workflows(self):
            from ..workflow_builder import get_workflow_builder
            wb = get_workflow_builder()
            body = self.query_one("#wf-body", VerticalScroll)
            for child in list(body.children):
                child.remove()

            for wf in wb.list_workflows():
                nodes_txt = " -> ".join(f"{n['name']} ({n['node_type']})" for n in wf.get("nodes", []))
                card = Vertical(
                    Static(f"[b]{wf['name']}[/b]  [dim]({wf['id']})[/dim]\n{wf.get('description', '')}\nSteps: {nodes_txt}"),
                    Horizontal(
                        Button("▶ Run", id=f"wf-run-{wf['id']}", variant="primary"),
                        classes="wf-card-actions",
                    ),
                    classes="wf-card",
                )
                body.mount(card)

            hist = wb.get_run_history(limit=5)
            if hist:
                hist_lines = ["[b]Recent Execution History[/b]"]
                for r in hist:
                    ok = "SUCCESS" if r.get("success") else ("CANCELLED" if r.get("cancelled") else "FAILED")
                    hist_lines.append(f"  • {r.get('name', r.get('workflow_id'))} [{ok}] — {r.get('total_duration_ms', 0)}ms")
                body.mount(Static("\n".join(hist_lines), classes="wf-card"))

        @work(thread=True)
        def _run_wf_worker(self, wf_id: str):
            from ..workflow_builder import get_workflow_builder
            wb = get_workflow_builder()
            res = wb.run_workflow(wf_id, workspace_root=self._workspace_root)
            msg = f"Workflow {wf_id}: {'SUCCESS' if res.get('success') else res.get('error', 'FAILED')} ({res.get('total_duration_ms', 0)}ms)"
            self.app.call_from_thread(self._on_run_done, msg)

        def _on_run_done(self, msg: str):
            try:
                self.query_one("#wf-status", Static).update(msg)
                self._render_workflows()
            except Exception:
                pass

        def on_button_pressed(self, event):
            bid = event.button.id or ""
            if bid in ("wf-close", "wf-close-top"):
                self.dismiss(None)
            elif bid == "wf-refresh":
                self._render_workflows()
            elif bid.startswith("wf-run-"):
                wf_id = bid[len("wf-run-"):]
                self.query_one("#wf-status", Static).update(f"Running workflow '{wf_id}'...")
                self._run_wf_worker(wf_id)

        def action_dismiss_screen(self):
            self.dismiss(None)
