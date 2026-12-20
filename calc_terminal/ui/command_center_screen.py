"""
CAT UI — CommandCenterScreen: Live Unified Mission, Swarm, Process & Checkpoint Control.
"""

from __future__ import annotations

import time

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

    class CommandCenterScreen(Screen):
        """Real-time operational overview for CAT agents, swarms, processes, checkpoints & costs."""

        CSS = """
        CommandCenterScreen { align: center middle; background: rgba(0, 0, 0, 0.72); }
        #cc-box {
            width: 92%; max-width: 120; height: 88%; background: $surface;
            border: tall $border; padding: 0; layout: vertical;
        }
        #cc-titlebar {
            height: 3; padding: 0 2; background: $panel;
            border-bottom: solid $border; layout: horizontal; align-vertical: middle;
        }
        #cc-title { width: 1fr; text-style: bold; color: #e0af68; }
        #cc-body { height: 1fr; padding: 1 2; }
        .cc-section {
            background: $panel; border: solid $border; padding: 1 2; margin-bottom: 1; height: auto;
        }
        .cc-h { text-style: bold; color: #89b4fa; margin-bottom: 1; }
        #cc-actions {
            height: 4; padding: 0 2; border-top: solid $border; background: $panel;
            layout: horizontal; align: right middle;
        }
        #cc-actions Button { margin-left: 1; height: 3; }
        """

        BINDINGS = [Binding("escape", "dismiss_screen", "Close")]

        def __init__(self, workspace_root: str | None = None):
            super().__init__()
            self._workspace_root = workspace_root
            self._timer = None

        def compose(self):
            with Vertical(id="cc-box"):
                with Horizontal(id="cc-titlebar"):
                    yield Static("🎛  CAT Live Command Center", id="cc-title")
                    yield Button("✕", id="cc-close-top", classes="cct-modal-close-btn")
                with VerticalScroll(id="cc-body"):
                    yield Static("", id="cc-agents", classes="cc-section")
                    yield Static("", id="cc-swarms", classes="cc-section")
                    yield Static("", id="cc-processes", classes="cc-section")
                    yield Static("", id="cc-checkpoints", classes="cc-section")
                    yield Static("", id="cc-costs", classes="cc-section")
                with Horizontal(id="cc-actions"):
                    yield Button("⟳ Refresh", id="cc-refresh")
                    yield Button("⏹ Stop Active Procs", id="cc-stop-procs", variant="warning")
                    yield Button("↩ Undo Last", id="cc-undo")
                    yield Button("Close", id="cc-close", variant="primary")

        def on_mount(self):
            self._refresh_data()
            self._timer = self.set_interval(1.5, self._refresh_data)

        def on_unmount(self):
            if self._timer is not None:
                try:
                    self._timer.stop()
                except Exception:
                    pass
                self._timer = None

        def _refresh_data(self):
            if getattr(self, "_loading", False):
                return
            self._loading = True

            def _worker():
                try:
                    from ..command_center import get_command_center_snapshot
                    snap = get_command_center_snapshot(self._workspace_root)
                except Exception as exc:
                    err_msg = str(exc)
                    def _err(msg=err_msg):
                        self._loading = False
                        try:
                            self.query_one("#cc-agents", Static).update(f"Error loading snapshot: {msg}")
                        except Exception:
                            pass
                    try:
                        self.app.call_from_thread(_err)
                    except Exception:
                        pass
                    return

                def _apply():
                    self._loading = False
                    try:
                        self._render_snapshot(snap)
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

        def _render_snapshot(self, snap):

            # 1. Kitties / Agents
            ag_lines = ["[b #89b4fa]Kitties & Agent Roster[/b #89b4fa]"]
            for a in snap.get("agents", [])[:8]:
                st = a.get("status", "Idle")
                state_badge = "[green]ENABLED[/green]" if a.get("enabled") else "[dim]DISABLED[/dim]"
                ag_lines.append(f"  {a.get('icon', '🤖')} [b]{a.get('name')}[/b] ({a.get('mode')}) — {st} · {state_badge}")
            self.query_one("#cc-agents", Static).update("\n".join(ag_lines))

            # 2. Swarms & Workflows
            sw_lines = ["[b #89b4fa]Coordinated Kitty Swarms & Workflows[/b #89b4fa]"]
            swarms = snap.get("swarms", [])
            if not swarms:
                sw_lines.append("  [dim]No recent Kitty swarm runs.[/dim]")
            else:
                for sw in swarms[:4]:
                    sw_lines.append(
                        f"  • {sw.get('swarm_id')} [{sw.get('status')}] ({sw.get('strategy')}): {str(sw.get('objective', ''))[:60]}"
                    )
            wf_hist = snap.get("workflow_history", [])
            if wf_hist:
                sw_lines.append("  [b]Recent Workflow Runs:[/b]")
                for wr in wf_hist[:3]:
                    ok_s = "OK" if wr.get("success") else "FAILED"
                    sw_lines.append(f"    - {wr.get('name', wr.get('workflow_id'))}: {ok_s} ({wr.get('total_duration_ms', 0)}ms)")
            self.query_one("#cc-swarms", Static).update("\n".join(sw_lines))

            # 3. Managed Processes
            pr_lines = ["[b #89b4fa]Managed Processes & Background Workers[/b #89b4fa]"]
            procs = snap.get("processes", [])
            if not procs:
                pr_lines.append("  [dim]No managed subprocesses active.[/dim]")
            else:
                for p in procs[:6]:
                    pr_lines.append(
                        f"  • [{p.get('status')}] {p.get('id')} (PID {p.get('pid')}) — {str(p.get('command', ''))[:55]} ({p.get('duration_seconds', 0)}s)"
                    )
            self.query_one("#cc-processes", Static).update("\n".join(pr_lines))

            # 4. Checkpoints & Stale Files
            ch_lines = ["[b #89b4fa]Checkpoints, Worktrees & File Watcher[/b #89b4fa]"]
            rec = snap.get("recovery_status", {})
            ch_lines.append(
                f"  Checkpoints: {rec.get('total_checkpoints', 0)} · "
                f"Undo: {'Yes' if rec.get('undo_available') else 'No'} · "
                f"Audit events: {rec.get('recent_audit_events', 0)}"
            )
            stale = snap.get("stale_files", [])
            if stale:
                ch_lines.append(f"  [yellow]External stale alerts: {len(stale)} file(s)[/yellow]")
            wt = snap.get("worktrees", [])
            if wt:
                ch_lines.append(f"  Active Git Worktrees: {len(wt)}")
            self.query_one("#cc-checkpoints", Static).update("\n".join(ch_lines))

            # 5. Cost & Remote
            cost = snap.get("cost", {})
            sess = cost.get("session", {})
            co_lines = ["[b #89b4fa]Tokens, Cost & CAT Remote[/b #89b4fa]"]
            known_tag = "" if cost.get("all_pricing_known", True) else f" ({cost.get('unpriced_calls', 0)} call(s) with unverified model pricing)"
            co_lines.append(
                f"  Session: {sess.get('total_tokens', 0)} tokens (${sess.get('known_cost_usd', 0.0):.4f}) · "
                f"Cached: {sess.get('cached_tokens', 0)}{known_tag}"
            )
            co_lines.append(
                f"  Total Recorded: {cost.get('total_tokens', 0)} tokens (${cost.get('total_cost_usd', 0.0):.4f} / ${cost.get('budget_limit_usd', 10.0):.2f} budget)"
            )
            rem = snap.get("remote_devices", [])
            co_lines.append(f"  CAT Remote paired devices: {len(rem)}")
            self.query_one("#cc-costs", Static).update("\n".join(co_lines))

        def on_button_pressed(self, event):
            bid = event.button.id or ""
            if bid in ("cc-close", "cc-close-top"):
                self.dismiss(None)
            elif bid == "cc-refresh":
                self._refresh_data()
            elif bid == "cc-stop-procs":
                def _kill_worker():
                    try:
                        from ..terminal_processes import get_process_manager
                        killed = get_process_manager().stop_all()
                    except Exception:
                        killed = 0
                    def _done():
                        self._refresh_data()
                        try:
                            self.app._system_note(f"Stopped {killed} active process(es).")
                        except Exception:
                            pass
                    try:
                        self.app.call_from_thread(_done)
                    except Exception:
                        pass
                try:
                    self.run_worker(_kill_worker, thread=True)
                except Exception:
                    import threading
                    threading.Thread(target=_kill_worker, daemon=True).start()
            elif bid == "cc-undo":
                try:
                    from ..core.recovery_engine import recovery_engine
                    ok, msg = recovery_engine.undo(force=False)
                    self._refresh_data()
                    try:
                        self.app._system_note(msg)
                    except Exception:
                        pass
                except Exception:
                    pass

        def action_dismiss_screen(self):
            self.dismiss(None)
