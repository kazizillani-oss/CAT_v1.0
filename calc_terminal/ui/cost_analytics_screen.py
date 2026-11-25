"""
CAT UI — AICostAnalyticsScreen: Honest Token Cost, Cache Savings & Session Analytics.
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
    from textual.widgets import Static, Input, Button
    from textual.binding import Binding
except Exception:
    TEXTUAL_AVAILABLE = False


if TEXTUAL_AVAILABLE:

    class AICostAnalyticsScreen(Screen):
        """Displays honest token spend, verified pricing breakdowns, and session analytics."""

        CSS = """
        AICostAnalyticsScreen { align: center middle; background: rgba(0, 0, 0, 0.72); }
        #cost-box {
            width: 86%; max-width: 108; height: 84%; background: $surface;
            border: tall $border; layout: vertical;
        }
        #cost-titlebar {
            height: 3; padding: 0 2; background: $panel;
            border-bottom: solid $border; layout: horizontal; align-vertical: middle;
        }
        #cost-title { width: 1fr; text-style: bold; color: #e0af68; }
        #cost-body { height: 1fr; padding: 1 2; }
        .cost-card { background: $panel; border: solid $border; padding: 1 2; margin-bottom: 1; height: auto; }
        #cost-actions {
            height: 4; padding: 0 2; border-top: solid $border; background: $panel;
            layout: horizontal; align: right middle;
        }
        #cost-actions Input { width: 18; margin-right: 1; }
        #cost-actions Button { margin-left: 1; height: 3; }
        """

        BINDINGS = [Binding("escape", "dismiss_screen", "Close")]

        def compose(self):
            with Vertical(id="cost-box"):
                with Horizontal(id="cost-titlebar"):
                    yield Static("💰  CAT AI Cost & Session Analytics", id="cost-title")
                    yield Button("✕", id="cost-close-top", classes="cct-modal-close-btn")
                with VerticalScroll(id="cost-body"):
                    yield Static("", id="cost-session", classes="cost-card")
                    yield Static("", id="cost-models", classes="cost-card")
                    yield Static("", id="cost-analytics", classes="cost-card")
                with Horizontal(id="cost-actions"):
                    yield Input(placeholder="Budget USD", id="cost-budget-input")
                    yield Button("Set Budget", id="cost-set-budget")
                    yield Button("⟳ Refresh", id="cost-refresh")
                    yield Button("Close", id="cost-close", variant="primary")

        def on_mount(self):
            self._refresh()

        def _refresh(self):
            from ..ai_cost_manager import get_ai_cost_manager
            from ..session_analytics import collect_session_analytics
            cost = get_ai_cost_manager().get_summary()
            analytics = collect_session_analytics()
            sess = cost.get("session", {})

            unpriced = cost.get("unpriced_calls", 0)
            honesty = f"\n  [yellow]Note: {unpriced} call(s) used models without verified pricing (no cost invented).[/yellow]" if unpriced else ""
            self.query_one("#cost-session", Static).update(
                f"[b]Active Session ({cost.get('session_id')})[/b]\n"
                f"  Calls: {sess.get('total_calls', 0)} · Tokens: {sess.get('total_tokens', 0)} "
                f"(Prompt {sess.get('prompt_tokens', 0)} / Comp {sess.get('completion_tokens', 0)} / Cached {sess.get('cached_tokens', 0)})\n"
                f"  Known Session Cost: ${sess.get('known_cost_usd', 0.0):.4f}\n\n"
                f"[b]All Recorded Usage[/b]\n"
                f"  Total Tokens: {cost.get('total_tokens', 0)} · Known Cost: ${cost.get('total_cost_usd', 0.0):.4f} / ${cost.get('budget_limit_usd', 10.0):.2f} budget ({cost.get('budget_used_percent', 0)}%)"
                + honesty
            )

            m_lines = ["[b]Per-Model Breakdown[/b]"]
            by_m = cost.get("by_model", {})
            if not by_m:
                m_lines.append("  [dim]No model calls recorded yet.[/dim]")
            else:
                for model_name, info in by_m.items():
                    cost_txt = f"${info['cost_usd']:.4f}" if info.get("pricing_known", True) else "pricing unknown"
                    m_lines.append(
                        f"  • [b]{model_name}[/b]: {info['calls']} calls, {info['tokens']} tokens, cached={info.get('cached_tokens', 0)} ({cost_txt})"
                    )
            self.query_one("#cost-models", Static).update("\n".join(m_lines))

            tests = analytics.get("tests", {})
            wsc = analytics.get("workspace_changes", {})
            perf = analytics.get("performance", {})
            pass_rate = tests.get("pass_rate_percent")
            rate_str = f"{pass_rate}%" if pass_rate is not None else "n/a"
            self.query_one("#cost-analytics", Static).update(
                "[b]Developer Session Analytics[/b]\n"
                f"  Requests: {perf.get('requests', 0)} · Tool calls: {perf.get('tool_calls', 0)}\n"
                f"  Tests: {tests.get('passed', 0)} passed / {tests.get('failed', 0)} failed (Pass rate: {rate_str})\n"
                f"  Files modified (audit): {wsc.get('unique_files_modified', 0)} · Events: {analytics.get('activity', {}).get('total_events', 0)}"
            )

        def on_button_pressed(self, event):
            bid = event.button.id or ""
            if bid in ("cost-close", "cost-close-top"):
                self.dismiss(None)
            elif bid == "cost-refresh":
                self._refresh()
            elif bid == "cost-set-budget":
                raw = self.query_one("#cost-budget-input", Input).value.strip()
                try:
                    val = float(raw)
                    from ..ai_cost_manager import get_ai_cost_manager
                    get_ai_cost_manager().set_budget(val)
                    self._refresh()
                except Exception:
                    pass

        def action_dismiss_screen(self):
            self.dismiss(None)
