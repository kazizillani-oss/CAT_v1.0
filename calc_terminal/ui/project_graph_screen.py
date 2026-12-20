"""
CAT UI — ProjectGraphScreen: Interactive TUI Project Intelligence Tree & HTML Export.
"""

from __future__ import annotations

import os

if __name__ == "__main__":
    print("Library module.")
    import sys
    sys.exit(1)

TEXTUAL_AVAILABLE = True
try:
    from textual.containers import Vertical, Horizontal, VerticalScroll
    from textual.screen import Screen
    from textual.widgets import Static, Input, Button
    from textual.binding import Binding
except Exception:
    TEXTUAL_AVAILABLE = False


if TEXTUAL_AVAILABLE:

    class ProjectGraphScreen(Screen):
        """Navigable TUI code graph + standalone HTML graph exporter."""

        CSS = """
        ProjectGraphScreen { align: center middle; background: rgba(0, 0, 0, 0.72); }
        #pg-box {
            width: 90%; max-width: 118; height: 86%; background: $surface;
            border: tall $border; layout: vertical;
        }
        #pg-titlebar {
            height: 3; padding: 0 2; background: $panel;
            border-bottom: solid $border; layout: horizontal; align-vertical: middle;
        }
        #pg-title { width: 1fr; text-style: bold; color: #e0af68; }
        #pg-search { margin: 1 2 0 2; }
        #pg-stats { padding: 0 2; height: 2; color: $text-muted; }
        #pg-list { height: 1fr; padding: 1 2; }
        .pg-row { padding: 0 1; margin-bottom: 1; background: $panel; border: solid $border; height: auto; }
        #pg-actions {
            height: 4; padding: 0 2; border-top: solid $border; background: $panel;
            layout: horizontal; align: right middle;
        }
        #pg-actions Button { margin-left: 1; height: 3; }
        """

        BINDINGS = [Binding("escape", "dismiss_screen", "Close")]

        def __init__(self, workspace_root: str | None = None):
            super().__init__()
            self._workspace_root = workspace_root or os.getcwd()
            self._query = ""

        def compose(self):
            with Vertical(id="pg-box"):
                with Horizontal(id="pg-titlebar"):
                    yield Static("🕸  CAT Project Intelligence Graph", id="pg-title")
                    yield Button("✕", id="pg-close-top", classes="cct-modal-close-btn")
                yield Input(placeholder="Filter files, symbols, or tests...", id="pg-search")
                yield Static("", id="pg-stats")
                yield VerticalScroll(id="pg-list")
                with Horizontal(id="pg-actions"):
                    yield Button("⟳ Re-Index", id="pg-reindex")
                    yield Button("🌐 Export HTML Graph", id="pg-export-html", variant="primary")
                    yield Button("Close", id="pg-close")

        def on_mount(self):
            self._reindex()

        def _reindex(self):
            if getattr(self, "_indexing", False):
                return
            self._indexing = True
            try:
                self.query_one("#pg-stats", Static).update("Indexing workspace files…")
            except Exception:
                pass

            def _worker():
                try:
                    from ..core.project_graph import project_graph
                    stats = project_graph.scan_directory(self._workspace_root)
                except Exception as exc:
                    err_msg = str(exc)
                    def _err(msg=err_msg):
                        self._indexing = False
                        try:
                            self.query_one("#pg-stats", Static).update(f"[red]Index error: {msg}[/red]")
                        except Exception:
                            pass
                    try:
                        self.app.call_from_thread(_err)
                    except Exception:
                        pass
                    return

                def _apply():
                    self._indexing = False
                    try:
                        langs = ", ".join(f"{k}:{v}" for k, v in (stats.get("languages") or {}).items())
                        self.query_one("#pg-stats", Static).update(
                            f"Files: {stats.get('total_files_indexed', 0)} · Symbols: {stats.get('total_symbols', 0)} · "
                            f"Tests: {stats.get('test_files_count', 0)} · Edges: {stats.get('edge_count', 0)} ({langs or 'empty'})"
                        )
                        self._render_rows()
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

        def _render_rows(self):
            from ..core.project_graph import project_graph
            lst = self.query_one("#pg-list", VerticalScroll)
            for c in list(lst.children):
                c.remove()
            rows = project_graph.tree_summary(filter_query=self._query)
            if not rows:
                lst.mount(Static("No matching files or symbols indexed.", classes="pg-row"))
                return
            for r in rows[:60]:
                tag = "[green][TEST][/green]" if r["is_test"] else f"[cyan][{r['language'].upper()}][/cyan]"
                syms = ", ".join(r["symbols"][:6]) or "(no symbols)"
                deps = f" · Imported by: {len(r['imported_by'])}" if r["imported_by"] else ""
                lst.mount(Static(f"{tag} [b]{r['relative_path']}[/b]{deps}\n  Symbols: {syms}", classes="pg-row"))

        def on_input_changed(self, event):
            if event.input.id == "pg-search":
                self._query = event.value
                self._render_rows()

        def on_button_pressed(self, event):
            bid = event.button.id or ""
            if bid in ("pg-close", "pg-close-top"):
                self.dismiss(None)
            elif bid == "pg-reindex":
                self._reindex()
            elif bid == "pg-export-html":
                from ..core.project_graph import project_graph
                out = os.path.join(self._workspace_root, "cat_project_graph.html")
                project_graph.export_interactive_html(out)
                self.query_one("#pg-stats", Static).update(f"✓ Exported interactive HTML graph to: {out}")

        def action_dismiss_screen(self):
            self.dismiss(None)
