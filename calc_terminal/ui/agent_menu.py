"""
CAT UI — AgentModeMenu: Fast 1-click AI Agent & Mode Switcher Popup.

Anchors above the composer's `#badge-notebook` mode button. Displays all
standard and custom AI agent personas (Qala, Sage, Mira, Aria, Dex, Nova,
Automator, plus any user-created Kitties) with their live icons, names, and specialties.
Clicking any agent or pressing Enter instantly switches persona, theme accent,
and system prompt with zero latency.
"""

from textual.screen import Screen
from textual.containers import Vertical, Horizontal, VerticalScroll
from textual.widgets import Static, Button
from textual.binding import Binding

from .. import ai_modes
from . import theme_css


class _AgentMenuRow(Static):
    """One row in the agent mode switcher popup: icon + label + purpose."""

    def __init__(self, mode_key, meta, is_active, index):
        active_cls = " cct-agentmenu-row-active" if is_active else ""
        super().__init__("", classes=f"cct-agentmenu-row cct-agentmenu-row-{mode_key}{active_cls}")
        self.mode_key = mode_key
        self.meta = meta
        self.is_active = is_active
        self.index = index

    def on_mount(self):
        self.redraw()

    def redraw(self):
        accent = ai_modes.accent_hex(self.mode_key) if hasattr(ai_modes, "accent_hex") else "#7aa2f7"
        faint = theme_css.current_hex("text-faint") if theme_css else "#565f89"
        icon = self.meta.get("icon", "🐱")
        label = self.meta.get("label", self.mode_key.title())
        role = self.meta.get("role", self.meta.get("full_label", label))
        purpose = self.meta.get("purpose", "")[:70]
        try:
            sw = getattr(self.app.size, "width", 80)
        except Exception:
            sw = 80

        if sw < 72:
            if self.is_active:
                btn_pill = f" [#12131d on {accent} b] ACTIVE \u2713 [/]"
            else:
                btn_pill = f" [{accent} on #1c2035 b] Switch \u21b5 [/]"
            purpose = purpose[:38]
            self.update(
                f"[{accent} b]{icon} {label}[/]{btn_pill}\n"
                f"  [{faint}]{purpose}[/]"
            )
        else:
            if self.is_active:
                btn_pill = f" [#12131d on {accent} b] ACTIVE \u2713 [/]"
            else:
                btn_pill = f" [{accent} on #1c2035 b] 1-Click Switch \u21b5 [/]"
            self.update(
                f"[{accent} b]{icon} {label}[/] [{faint}]· {role}[/]{btn_pill}\n"
                f"  [{faint}]{purpose}[/]"
            )

        if self.mode_key not in ("notebook", "research", "plan", "build", "debugger", "agent"):
            try:
                self.styles.border_top = ("none", "transparent")
                self.styles.border_bottom = ("none", "transparent")
                self.styles.border_right = ("none", "transparent")
                self.styles.border_left = ("thick", accent)
                self.styles.background = "#201a2e"
            except Exception:
                pass

    def on_mouse_down(self, event):
        self.add_class("-active")

    def on_mouse_up(self, event):
        self.remove_class("-active")

    def on_click(self, event):
        self.remove_class("-active")
        if self.app.screen is self.screen:
            self.screen.dismiss(self.mode_key)


class _AgentMenuCloseButton(Button):
    """3D Option A Tall Bevel close button for Kitties header."""

    def __init__(self):
        super().__init__("✕", id="cct-agentmenu-close", classes="cct-agentmenu-close-btn")


class _ManageAgentsRow(Static):
    """Bottom action row: open full AI Agents & Kitties Customizer."""

    def __init__(self):
        super().__init__(
            "[#facc15 b]⚙ Config Kitties[/]  [#94a3b8]· Prompts, Personas & Skills ↵[/]\n"
            "  [#7982a9]Manage custom Kitties, tools & system prompts[/]",
            classes="cct-agentmenu-row cct-agentmenu-manage",
        )

    def on_mouse_down(self, event):
        self.add_class("-active")

    def on_mouse_up(self, event):
        self.remove_class("-active")

    def on_click(self, event):
        self.remove_class("-active")
        if self.app.screen is self.screen:
            self.screen.dismiss("__manage__")


class AgentModeMenu(Screen):
    """Tactile 3D dropdown popup to quickly switch AI agents and modes."""

    BINDINGS = [
        Binding("escape", "dismiss_menu", "Close", show=False),
        Binding("up", "select_prev", "Previous", show=False),
        Binding("down", "select_next", "Next", show=False),
        Binding("enter", "confirm_selection", "Select", show=False),
    ]

    DEFAULT_CSS = """
    AgentModeMenu {
        align: left top;
        background: rgba(0, 0, 0, 0.58);
    }
    #cct-agentmenu-box {
        width: 72;
        max-width: 96%;
        height: auto;
        max-height: 92%;
        background: #131726;
        border: tall;
        border-top: tall #c9d4ff;
        border-left: tall #9aaeff;
        border-bottom: tall #060812;
        border-right: tall #060812;
        padding: 0;
        layout: vertical;
        overflow: hidden;
    }
    AgentModeMenu.is-portrait #cct-agentmenu-box,
    .is-portrait #cct-agentmenu-box {
        width: 96%;
        max-width: 98%;
        max-height: 94%;
    }
    #cct-agentmenu-titlebar {
        height: 2;
        min-height: 2;
        max-height: 2;
        padding: 0 1 0 2;
        layout: horizontal;
        align-vertical: middle;
        background: #1a2038;
        color: #facc15;
        border-bottom: solid #45527a;
    }
    #cct-agentmenu-title {
        text-style: bold;
        width: 1fr;
        height: 1;
        color: #facc15;
    }
    Button#cct-agentmenu-close, Button.cct-agentmenu-close-btn, #cct-agentmenu-close, .cct-agentmenu-close-btn {
        width: 3;
        min-width: 3;
        max-width: 3;
        height: 1;
        min-height: 1;
        max-height: 1;
        padding: 0;
        margin: 0;
        background: #991b1b;
        color: #ffffff;
        border: none;
        content-align: center middle;
        text-style: bold;
    }
    Button#cct-agentmenu-close:hover, Button.cct-agentmenu-close-btn:hover, #cct-agentmenu-close:hover, .cct-agentmenu-close-btn:hover {
        background: #ef4444;
        color: #ffffff;
        border: none;
    }
    #cct-agentmenu-list {
        height: auto;
        min-height: 6;
        max-height: 22;
        padding: 0 1;
        margin: 0;
        overflow-y: auto;
        scrollbar-gutter: stable;
        scrollbar-size-vertical: 1;
        scrollbar-color: #7aa2f7 #131726;
        scrollbar-color-hover: #facc15 #1a2038;
    }
    .cct-agentmenu-row {
        height: auto;
        min-height: 2;
        padding: 0 1;
        margin: 1 0 0 0;
        background: #1a1f33;
        border: none;
        border-left: thick #7aa2f7;
        overflow: hidden;
    }
    .cct-agentmenu-row:hover, .cct-agentmenu-row-focused {
        background: #27304f;
        border-left: thick #facc15;
    }
    .cct-agentmenu-row.-active {
        background: #0f1322;
    }
    .cct-agentmenu-row-active {
        background: #1f2b4d;
        border-left: thick #38bdf8;
    }
    .cct-agentmenu-row-notebook { border-left: thick #7aa2f7; background: #141e38; }
    .cct-agentmenu-row-notebook:hover, .cct-agentmenu-row-notebook.cct-agentmenu-row-focused { background: #1e2d54; }
    .cct-agentmenu-row-research { border-left: thick #f38ba8; background: #261425; }
    .cct-agentmenu-row-research:hover, .cct-agentmenu-row-research.cct-agentmenu-row-focused { background: #3b1e38; }
    .cct-agentmenu-row-plan { border-left: thick #a6e3a1; background: #14261c; }
    .cct-agentmenu-row-plan:hover, .cct-agentmenu-row-plan.cct-agentmenu-row-focused { background: #1e3a2b; }
    .cct-agentmenu-row-build { border-left: thick #fab387; background: #281c12; }
    .cct-agentmenu-row-build:hover, .cct-agentmenu-row-build.cct-agentmenu-row-focused { background: #3d2a1b; }
    .cct-agentmenu-row-debugger { border-left: thick #f87171; background: #29131a; }
    .cct-agentmenu-row-debugger:hover, .cct-agentmenu-row-debugger.cct-agentmenu-row-focused { background: #3e1d27; }
    .cct-agentmenu-row-agent { border-left: thick #cba6f7; background: #211433; }
    .cct-agentmenu-row-agent:hover, .cct-agentmenu-row-agent.cct-agentmenu-row-focused { background: #331f4f; }

    #cct-agentmenu-footer {
        height: auto;
        min-height: 3;
        padding: 1 1 1 1;
        margin: 1 0 0 0;
        border-top: solid #45527a;
        background: #171d30;
        layout: vertical;
    }
    .cct-agentmenu-manage {
        height: auto;
        min-height: 2;
        margin: 0;
        background: #1e253d;
        border: none;
        border-left: thick #facc15;
        padding: 0 1;
    }
    .cct-agentmenu-manage:hover, .cct-agentmenu-manage.cct-agentmenu-manage-focused {
        background: #2b3454;
        border-left: thick #ffffff;
    }
    """
    CSS = DEFAULT_CSS

    def __init__(self, anchor=None):
        super().__init__()
        self._anchor = anchor
        current = ai_modes.current_mode() or "agent"
        modes = list(ai_modes.MODE_ORDER)
        for k in ai_modes.MODE_META:
            if k not in modes:
                modes.append(k)
        self._modes = modes
        self._selected = self._modes.index(current) if current in self._modes else 0

    def compose(self):
        with Vertical(id="cct-agentmenu-box"):
            with Horizontal(id="cct-agentmenu-titlebar"):
                yield Static("🐱 Kitties (1-Click Switch)", id="cct-agentmenu-title", classes="cct-agentmenu-title")
                yield _AgentMenuCloseButton()
            with VerticalScroll(id="cct-agentmenu-list"):
                current = ai_modes.current_mode() or "agent"
                for i, mode_key in enumerate(self._modes):
                    meta = ai_modes.MODE_META.get(mode_key, {})
                    is_active = (mode_key == current)
                    yield _AgentMenuRow(mode_key, meta, is_active, i)
            with Vertical(id="cct-agentmenu-footer"):
                yield _ManageAgentsRow()

    def on_mount(self):
        self._sync_selected_class()
        self._reposition()
        self.call_after_refresh(self._reposition)

    def on_resize(self, event=None):
        self._reposition()

    def _sync_selected_class(self):
        rows = list(self.query(_AgentMenuRow))
        for i, row in enumerate(rows):
            if i == self._selected:
                if not row.has_class("cct-agentmenu-row-focused"):
                    row.add_class("cct-agentmenu-row-focused")
                try:
                    row.scroll_visible(top=False, animate=False)
                except Exception:
                    pass
            elif row.has_class("cct-agentmenu-row-focused"):
                row.remove_class("cct-agentmenu-row-focused")
        manage_rows = list(self.query(_ManageAgentsRow))
        if manage_rows:
            if self._selected == len(self._modes):
                if not manage_rows[0].has_class("cct-agentmenu-manage-focused"):
                    manage_rows[0].add_class("cct-agentmenu-manage-focused")
                try:
                    manage_rows[0].scroll_visible(top=False, animate=False)
                except Exception:
                    pass
            elif manage_rows[0].has_class("cct-agentmenu-manage-focused"):
                manage_rows[0].remove_class("cct-agentmenu-manage-focused")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id in ("cct-agentmenu-close",):
            self.dismiss(None)

    def action_select_prev(self):
        if self._modes:
            self._selected = (self._selected - 1) % len(self._modes)
            self._sync_selected_class()

    def action_select_next(self):
        if self._modes:
            self._selected = (self._selected + 1) % len(self._modes)
            self._sync_selected_class()

    def action_confirm_selection(self):
        if 0 <= self._selected < len(self._modes):
            self.dismiss(self._modes[self._selected])
        elif self._selected == len(self._modes):
            self.dismiss("__manage__")

    def action_dismiss_menu(self):
        self.dismiss(None)

    def _reposition(self):
        try:
            box = self.query_one("#cct-agentmenu-box")
            screen_w = getattr(self.app.size, "width", 80)
            screen_h = getattr(self.app.size, "height", 25)
            is_portrait = (screen_w < 55) or (screen_w < 75 and screen_w <= screen_h * 1.05)
            if is_portrait != self.has_class("is-portrait"):
                self.set_class(is_portrait, "is-portrait")

            box_w = min(box.size.width or 74, screen_w - 2)
            box_h = min(box.size.height or 24, screen_h - 2)

            if is_portrait:
                target_x = max(1, (screen_w - box_w) // 2)
                target_y = max(1, (screen_h - box_h) // 2)
                box.styles.offset = (target_x, target_y)
            elif self._anchor and hasattr(self._anchor, "region"):
                r = self._anchor.region
                target_x = max(1, min(r.x, screen_w - box_w - 1))
                # Position directly above anchor in the composer footer
                target_y = r.y - box_h
                if target_y < 1:
                    target_y = max(1, r.y + getattr(r, "height", 1))
                target_y = max(1, min(target_y, screen_h - box_h - 1))
                box.styles.offset = (target_x, target_y)
            else:
                box.styles.offset = (max(1, (screen_w - box_w) // 2), max(1, (screen_h - box_h) // 2))
        except Exception:
            pass

