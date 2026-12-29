"""
CCT UI — nav_screens.py: the destination screens NavPanel's non-file
items open (spec v0.7.4 PRIMARY GOALS #2's list, minus Dashboard/Open
Folder/Recent Workspaces, which already have real homes elsewhere:
WelcomeDashboard, the system folder picker via _PathPrompt, and
sidebar.RecentWorkspacesScreen respectively).

Same real-Screen-push-as-modal pattern every other overlay in this
package uses (PermissionModeMenu, NavPanel, _AttachPrompt) — centered,
dismissible with Escape or a click outside the box, never a floating
popup window.

Honest scope: MCP Servers, Personalize, Diff Viewer, and Extensions
have no backing engine in this codebase yet (no MCP client, no per-
project AI-instruction store, no diff engine, no plugin loader) — they
render as clearly-labeled placeholders rather than fabricated content,
matching this project's existing "honest gaps" documentation style
(see CHANGELOG_v0.7.0_permissions.md / ui/workspace.py's docstring).
Settings, Themes, and Keyboard Shortcuts DO have real state to show and
are fully wired.
"""

if __name__ == "__main__":
    print("This is a library file and is not meant to be run directly.")
    import sys
    sys.exit(1)

TEXTUAL_AVAILABLE = True
try:
    from textual.containers import Vertical, Horizontal, ScrollableContainer
    from textual.message import Message
    from textual.screen import Screen
    from textual.widgets import Static, Button, Input, Switch
    from textual.binding import Binding
except Exception:
    TEXTUAL_AVAILABLE = False


if TEXTUAL_AVAILABLE:

    class _CenteredPanel(Screen):
        """Shared chrome for every screen in this file: a centered,
        rounded, animated-open box with a title and a body. Subclasses
        only provide `compose_body()`."""

        CSS = """
        _CenteredPanel, ThemesPanel, SettingsPanel, UserPanel, InfoPanel, .cct-centered-screen {
            align: center middle;
            background: $app-background 60%;
            width: 100%;
            height: 100%;
            min-width: 100%;
            min-height: 100%;
        }
        .cct-navpanel-box {
            width: 90%;
            max-width: 68;
            min-width: 28;
            height: auto;
            max-height: 88%;
            background: $surface;
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $border;
            border-right: tall $border;
            padding: 1 2;
            opacity: 1;
            offset-y: 0;
            layout: vertical;
            overflow: hidden hidden;
        }
        .cct-navpanel-box.open { opacity: 1; offset-y: 0; }
        .cct-navpanel-title { text-style: bold; padding-bottom: 1; }
        .cct-navpanel-body {
            height: 1fr; width: 100%; overflow-y: auto;
            scrollbar-gutter: stable;
            scrollbar-size: 1 1;
            scrollbar-color: $surface-highlight $surface;
            scrollbar-color-hover: $accent $surface;
            scrollbar-color-active: $accent $surface;
            scrollbar-background: $surface;
            padding-right: 1;
        }
        .cct-navpanel-row { height: 1; color: $text-muted; }
        .cct-navpanel-row:hover { color: $accent; }
        .cct-navpanel-hint { color: $text-faint; padding-top: 1; height: 1; }
        """

        title = "Panel"

        def __init__(self, *args, **kwargs):
            cls = kwargs.get("classes", "")
            kwargs["classes"] = f"cct-centered-screen {cls}".strip()
            super().__init__(*args, **kwargs)

        def compose(self):
            with Vertical(classes="cct-navpanel-box", id="cct-navpanel-box"):
                yield Static(self.title, classes="cct-navpanel-title")
                with ScrollableContainer(classes="cct-navpanel-body"):
                    yield from self.compose_body()
                yield Static("Esc to close", classes="cct-navpanel-hint")

        def compose_body(self):
            yield from ()

        def on_mount(self):
            try:
                screen_size = getattr(self.app, "size", None)
                if screen_size and (screen_size.width < 85 or (screen_size.width / max(1, screen_size.height)) < 2.0):
                    self.add_class("is-portrait")
            except Exception:
                pass
            self.call_after_refresh(
                lambda: self.query_one("#cct-navpanel-box").add_class("open"))

        def on_key(self, event):
            if event.key == "escape":
                self.dismiss(None)

        def on_click(self, event):
            if getattr(event, "widget", None) in (self, None):
                try:
                    if len(self.app.screen_stack) > 1:
                        self.dismiss(None)
                except Exception:
                    pass

    class InfoPanel(_CenteredPanel):
        """Read-only line-list panel — used for Help and Keyboard
        Shortcuts, and for the four honest-gap placeholders."""

        CSS = _CenteredPanel.CSS + """
        InfoPanel { align: center middle; background: $app-background 60%; width: 100%; height: 100%; }
        """

        def __init__(self, title, lines):
            self._lines = list(lines)
            super().__init__()
            self.title = title

        def compose_body(self):
            for line in self._lines:
                yield Static(line, classes="cct-navpanel-row")

    # ------------------------------------------- theme hover-preview --
    class ThemePreviewRequested(Message):
        """Mouse entered a theme row — CCTApp temporarily applies that
        theme (preview). Never persists anything."""

        def __init__(self, name):
            self.name = name
            super().__init__()

    class ThemePreviewEnded(Message):
        """Mouse left every theme row — restore the selected theme."""

        def __init__(self):
            super().__init__()

    class _ThemeRow(Static):
        """One selectable theme entry.

        v0.7.9.5: rows are generated from the central theme registry
        (theme.available_themes()) instead of two hardcoded entries.
        States are pure text-prefix swaps of IDENTICAL cell width, so a
        row's geometry can never shift when its state changes:

            ✓ Dracula     ← the permanently selected theme
            › Nord        ← hovered (live preview)
              Tokyo Night ← everything else

        Hovering posts ThemePreviewRequested (the app applies a
        temporary, non-persisted preview); leaving posts
        ThemePreviewEnded (the app restores the saved theme); clicking
        dismisses the panel with the chosen name (the app applies it
        permanently and saves it)."""

        MARK_W = 2  # every mark ("✓ ", "› ", "  ") is exactly 2 cells

        def __init__(self, name, label, current):
            super().__init__(classes="cct-navpanel-row cct-themerow")
            self.theme_name = name
            self.label = label
            self._current = (name == current)
            self._hovered = False
            self._render_mark()

        def _render_mark(self):
            if self._current:
                mark = "\u2713 "
            elif self._hovered:
                mark = "\u203a "
            else:
                mark = " " * self.MARK_W
            # Separate leading emoji/glyph cleanly from name so narrow-width
            # variation-selector emojis (e.g. Tokyo Night Storm, Nord, Monokai Dimmed)
            # never jam against the label in Windows Terminal / PowerShell.
            raw = str(self.label or "").strip()
            parts = raw.split(None, 1)
            if len(parts) == 2 and any(ord(ch) > 127 for ch in parts[0]):
                icon_clean = parts[0].replace("\ufe0f", "")
                display = f"{icon_clean}  {parts[1]}"
            else:
                display = raw
            self.update(f"{mark}{display}")

        def sync_current(self, current_name):
            """Called after a click/apply so the single ✓ always tracks
            the permanent selection without recomposing the panel."""
            self._current = (self.theme_name == current_name)
            self._render_mark()

        def on_enter(self, event):
            # Lightweight scoped live preview on the ThemesPanel card ONLY
            # (zero full-app CSS thrash, instant feel on hover!).
            self._hovered = True
            self._render_mark()
            scr = getattr(self, "screen", None)
            if scr is not None and hasattr(scr, "preview_theme"):
                scr.preview_theme(self.theme_name)

        def on_leave(self, event):
            self._hovered = False
            self._render_mark()

        def on_click(self, event):
            import time as _t
            if _t.monotonic() < getattr(self.app, "_suppress_click_until", 0.0):
                return
            self.screen.dismiss(self.theme_name)

    class ThemesPanel(_CenteredPanel):
        """NavPanel item "Themes" — the FULL theme catalog from the one
        authoritative registry (theme.available_themes()). Single-click or
        tap on any theme applies it immediately and closes the panel (no
        redundant bottom Apply/Cancel/Up/Down button bar)."""

        CSS = _CenteredPanel.CSS + """
        ThemesPanel { align: center middle; background: $app-background 60%; width: 100%; height: 100%; }
        #cct-navpanel-box {
            width: 92%; max-width: 60; max-height: 86%; overflow: hidden hidden;
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $border;
            border-right: tall $border;
            padding: 1 2;
        }
        #themes-header {
            height: 3; min-height: 3; width: 100%; layout: horizontal;
            align-vertical: middle; border-bottom: solid $border; margin-bottom: 1;
        }
        #themes-header-title { width: 1fr; text-style: bold; color: $accent; }
        #themes-close { min-width: 5; width: 5; height: 3; margin: 0; padding: 0; }
        #themes-list-scroll {
            height: 1fr; width: 100%; overflow-y: auto;
            scrollbar-gutter: stable;
            scrollbar-size: 2 1;
            scrollbar-color: $accent $surface;
            scrollbar-color-hover: $surface-highlight $surface;
            scrollbar-color-active: $accent $surface;
            scrollbar-background: $surface;
            padding-right: 1;
        }
        .cct-themerow { height: 2; padding: 0 1; content-align: left middle; }
        .cct-themerow:hover { background: $accent 24%; color: $text; text-style: bold; border-left: thick $accent; }
        #themes-preview-card {
            width: 100%; height: auto; min-height: 5;
            margin-bottom: 1; padding: 0 1;
            border: solid $accent; background: $surface;
        }
        #themes-preview-title { width: 100%; height: 1; text-style: bold; color: $accent; }
        #themes-preview-swatches { width: 100%; height: 1; }
        #themes-preview-sample { width: 100%; height: 2; }
        ThemesPanel.is-portrait #cct-navpanel-box,
        .is-portrait #cct-navpanel-box {
            width: 96%; max-width: 52; max-height: 92%; padding: 1 1;
        }
        """

        def __init__(self, current_theme):
            self._current = current_theme
            self._selected_theme = current_theme
            self._previewed_theme = current_theme
            super().__init__()
            self.title = "Themes"

        def compose(self):
            from .. import theme
            with Vertical(classes="cct-navpanel-box", id="cct-navpanel-box"):
                with Horizontal(id="themes-header"):
                    yield Static("Themes", id="themes-header-title")
                    yield Button("✕", id="themes-close", classes="cct-popup-close")
                yield Static("Hover to feel each theme live · Click or Enter to apply · Esc to close", classes="cct-navpanel-hint")
                with Vertical(id="themes-preview-card"):
                    yield Static("", id="themes-preview-title")
                    yield Static("", id="themes-preview-swatches")
                    yield Static("", id="themes-preview-sample")
                with ScrollableContainer(id="themes-list-scroll", classes="cct-navpanel-body"):
                    for name in theme.available_themes():
                        yield _ThemeRow(name, theme.theme_label(name), self._current)

        def on_mount(self):
            self.preview_theme(self._current)

        def preview_theme(self, theme_name):
            """Zero-lag scoped live preview: recolor the preview card, swatches,
            sample chat/code lines, and modal chrome without full-app CSS swaps."""
            try:
                from .. import theme
                from rich.text import Text
                t = theme._THEMES.get(theme_name)
                if t is None:
                    return
                self._previewed_theme = theme_name
                bg = t.hex("background")
                sf = t.hex("surface")
                bd = t.hex("border_active") if hasattr(t, "border_active") else t.hex("border")
                tx = t.hex("text")
                mu = t.hex("text_muted")
                ac = t.hex("accent")
                ac2 = t.hex("accent_secondary")
                ok = t.hex("success")
                wn = t.hex("warning")
                er = t.hex("error")
                mode_tag = "DARK" if t.dark else "LIGHT"
                lbl = theme.theme_label(theme_name)

                card = self.query_one("#themes-preview-card", Vertical)
                card.styles.background = bg
                card.styles.border = ("solid", bd)
                hdr = self.query_one("#themes-header-title", Static)
                hdr.styles.color = ac
                hdr.update(f"Themes  ·  Preview: {lbl}")
                box = self.query_one("#cct-navpanel-box", Vertical)
                box.styles.border = ("tall", ac)

                t_title = Text(no_wrap=True)
                t_title.append(f" {lbl} ", style=f"bold {bg} on {ac}")
                t_title.append(f"  {mode_tag}  ", style=f"bold {ac2} on {bg}")
                t_title.append("● live hover preview", style=f"{ok} on {bg}")
                self.query_one("#themes-preview-title", Static).update(t_title)

                sw = Text(no_wrap=True)
                for sw_lbl, sw_hex in (("BG", bg), ("SF", sf), ("AC", ac), ("A2", ac2), ("OK", ok), ("WN", wn), ("ER", er)):
                    sw.append("██", style=sw_hex)
                    sw.append(f"{sw_lbl} ", style=f"{mu} on {bg}")
                self.query_one("#themes-preview-swatches", Static).update(sw)

                smp = Text(no_wrap=True)
                smp.append("> ", style=f"bold {ac} on {sf}")
                smp.append("catx ", style=f"bold {tx} on {sf}")
                smp.append("--theme ", style=f"{ac2} on {sf}")
                smp.append(f"{theme_name}\n", style=f"{ok} on {sf}")
                smp.append("def ", style=f"bold {ac2} on {bg}")
                smp.append("kitty", style=f"bold {ac} on {bg}")
                smp.append("(): ", style=f"{tx} on {bg}")
                smp.append("return ", style=f"{wn} on {bg}")
                smp.append("'purr ✨'", style=f"{ok} on {bg}")
                self.query_one("#themes-preview-sample", Static).update(smp)
            except Exception:
                pass

        def sync_marks(self, current_name):
            self._selected_theme = current_name
            for row in self.query(_ThemeRow):
                row.sync_current(current_name)
            self.preview_theme(current_name)

        def on_button_pressed(self, event):
            if event.button.id == "themes-close":
                self.post_message(ThemePreviewEnded())
                self.dismiss(None)

        def on_key(self, event):
            if event.key == "escape":
                self.post_message(ThemePreviewEnded())
                self.dismiss(None)
                return
            rows = list(self.query(_ThemeRow))
            if not rows:
                return
            current_idx = -1
            for i, r in enumerate(rows):
                if r._hovered or (current_idx == -1 and r._current):
                    current_idx = i
            if event.key in ("down", "j"):
                event.prevent_default()
                next_idx = min(len(rows) - 1, current_idx + 1)
                for i, r in enumerate(rows):
                    r._hovered = (i == next_idx)
                    r._render_mark()
                self._selected_theme = rows[next_idx].theme_name
                self.preview_theme(self._selected_theme)
                rows[next_idx].scroll_visible(animate=False)
            elif event.key in ("up", "k"):
                event.prevent_default()
                prev_idx = max(0, current_idx - 1)
                for i, r in enumerate(rows):
                    r._hovered = (i == prev_idx)
                    r._render_mark()
                self._selected_theme = rows[prev_idx].theme_name
                self.preview_theme(self._selected_theme)
                rows[prev_idx].scroll_visible(animate=False)
            elif event.key in ("enter", "space"):
                event.prevent_default()
                if 0 <= current_idx < len(rows):
                    self.dismiss(rows[current_idx].theme_name)

    # ------------------------------------------------------- settings --
    class _SettingRow(Static):
        """One row of the merged Settings window. Three shapes, chosen
        by `kind`:

          - "choice":  `✓ Label` when `values[category] == value`,
                       `  Label` otherwise (Permission Mode / Theme /
                       AI Mode — same check-mark convention ThemesPanel
                       already uses)
          - "toggle":  `  Label  [ON]` / `[OFF]` (Auto-save, Sound,
                       Animated responses)
          - "speed"/"precision": `  Label  <current>` cycling through
                       a fixed step list on every click
          - "action":  `  Label: <current> ›` (Model / Workspace /
                       Clear history)

        Clicking always posts events.SettingChanged(category, value)
        (None for toggles/actions, whose current state the app flips).
        The row never applies anything itself and never reads app
        state directly — CCTApp hands the panel a fresh values dict via
        refresh_rows() after it applies each change."""

        def __init__(self, label, category, value=None, kind="choice"):
            super().__init__("", classes="cct-navpanel-row")
            self.label = label
            self.category = category
            self.value = value
            self.kind = kind
            self._hovered = False
            self._last_values = None

        def on_click(self, event):
            from .events import SettingChanged
            self.post_message(SettingChanged(self.category, self.value))

        # v0.7.9.5: theme rows live-preview on hover, same contract as
        # ThemesPanel rows (see _ThemeRow). Non-theme rows are untouched.
        def on_enter(self, event):
            if self.category != "theme" or self.kind != "choice":
                return
            self._hovered = True
            self.render_state(self._last_values or {})

        def on_leave(self, event):
            if self.category != "theme" or self.kind != "choice":
                return
            self._hovered = False
            self.render_state(self._last_values or {})

        def render_state(self, values):
            from . import theme_css
            self._last_values = dict(values) if isinstance(values, dict) else values
            if self.kind == "choice":
                selected = values.get(self.category) == self.value
                if selected:
                    mark = "\u2713 "
                elif self._hovered:
                    mark = "\u203a "
                else:
                    mark = "  "
                self.update(f"{mark}{self.label}")
                return
            if self.kind == "toggle":
                on = bool(values.get(self.category))
                color = theme_css.current_hex("success" if on else "error")
                state = f"[{color} b]ON[/]" if on else f"[{color} b]OFF[/]"
                self.update(f"  {self.label}  [{theme_css.current_hex('text-faint')}]\u00b7[/]  {state}")
                return
            if self.kind in ("speed", "precision"):
                from . import theme_css
                current = values.get(self.category)
                if self.kind == "speed":
                    shown = f"{current:.1f}x" if isinstance(current, float) else str(current)
                else:
                    shown = str(current)
                self.update(f"  {self.label}  [{theme_css.current_hex('text-faint')}]\u00b7[/]  "
                            f"{shown}  [{theme_css.current_hex('text-faint')}]\u21bb[/]")
                return
            # action row
            from . import theme_css
            current = values.get(self.category) or ""
            shown = f": {current} " if current else " "
            self.update(f"  {self.label}{shown}[{theme_css.current_hex('text-faint')}]\u203a[/]")

    class SettingsPanel(_CenteredPanel):
        """The merged Settings window (v0.7.6 Patch 1). Every setting
        this build actually exposes lives here in ONE window, in the
        same centered rounded-box chrome every other panel uses:

          - Permission Mode (Ask Every Time / Restricted / Full Access)
          - Theme (the full catalog — hover previews, click applies)
          - AI Mode (Notebook / Agent / Build / Plan)
          - Model (opens the provider setup screen)
          - Workspace (opens the folder picker)
          - Preferences (auto-save history, sound, animated responses,
            animation speed, decimal precision, clear history)

        `get_values` is a zero-arg callable returning a dict of current
        values keyed by category — supplied by CCTApp so this window
        never reads app state itself. Clicking a row posts
        SettingChanged; the app applies it and calls refresh_rows() to
        re-render the check marks/values in place."""

        # Slightly taller + scrollable box: 22 rows of settings must
        # never clip on a short terminal.
        CSS = _CenteredPanel.CSS + """
        SettingsPanel { align: center middle; background: $app-background 60%; width: 100%; height: 100%; }
        #cct-navpanel-box { max-height: 30; overflow: hidden hidden; }
        .cct-navpanel-section {
            color: $text-faint; height: auto;
            padding-top: 1; border-top: solid $border; margin-top: 1;
        }
        """

        def __init__(self, get_values):
            self._get_values = get_values
            super().__init__()
            self.title = "Settings"

        def compose_body(self):
            from .. import permissions as perm
            from .. import ai_modes
            from .. import theme

            yield Static("Permission Mode", classes="cct-navpanel-section")
            for mode in ("ask", "restricted", "full"):
                yield _SettingRow(perm.MODE_LABELS[mode], "perm_mode", mode)
            yield Static("Theme", classes="cct-navpanel-section")
            # v0.7.8 BUG 3: the single palette source (theme.py) drives
            # this list — no second hardcoded dark/light in the UI.
            for name in theme.theme_names():
                yield _SettingRow(theme.theme_label(name), "theme", name)
            yield Static("AI Mode", classes="cct-navpanel-section")
            for key in ai_modes.MODE_ORDER:
                m = ai_modes.meta(key)
                yield _SettingRow(f"{m['icon']}  {m['label']}", "ai_mode", key)
            yield Static("Personalization", classes="cct-navpanel-section")
            yield _SettingRow("AI Personalization \u2026", "open_personalization", kind="action")
            yield Static("Integrations", classes="cct-navpanel-section")
            yield _SettingRow("Backup Providers \u2026", "open_backup_providers", kind="action")
            yield _SettingRow("MCP Servers \u2026", "open_mcp_servers", kind="action")
            yield Static("Model", classes="cct-navpanel-section")
            yield _SettingRow("Model", "model", kind="action")
            yield Static("Workspace", classes="cct-navpanel-section")
            yield _SettingRow("Workspace", "workspace", kind="action")
            yield Static("Preferences", classes="cct-navpanel-section")
            yield _SettingRow("Auto-save history", "autosave", kind="toggle")
            yield _SettingRow("Sound effects", "sound", kind="toggle")
            yield _SettingRow("Animated responses", "animation", kind="toggle")
            yield _SettingRow("Animation speed", "anim_speed", kind="speed")
            yield _SettingRow("Decimal precision", "precision", kind="precision")
            yield _SettingRow("Clear notebook history", "clear_history", kind="action")

        def on_mount(self):
            super().on_mount()
            self.call_after_refresh(self.refresh_rows)

        def refresh_rows(self):
            """Repaints every row from a fresh get_values() snapshot —
            called once on mount and again by CCTApp after it applies
            a SettingChanged, so ✓ marks and value readouts always show
            the live state without recomposing the window."""
            try:
                values = self._get_values()
            except Exception:
                return
            for row in self.query(_SettingRow):
                row.render_state(values)

    class UserPanel(_CenteredPanel):
        """Users panel — v0.7.9 rename of Settings (spec section 22).

        Unified surface for: account / profile / AI configuration /
        providers / permissions / workspace / themes / shortcuts /
        gestures / automation preferences.  Keeps the original account
        + model + memory readouts, then adds live entry points for every
        former Settings item so nothing is lost after the rename."""

        CSS = _CenteredPanel.CSS + """
        UserPanel { align: center middle; background: $app-background 60%; width: 100%; height: 100%; }
        .cct-navpanel-box {
            width: 92%; max-width: 72; height: auto; max-height: 88%; overflow: hidden hidden;
            padding: 1 2;
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $border;
            border-right: tall $border;
        }
        .cct-user-titlebar { width: 100%; height: 1; margin-bottom: 1; }
        .cct-user-titlebar .cct-navpanel-title { width: 1fr; height: 1; padding-bottom: 0; }
        UserPanel.is-portrait .cct-navpanel-box,
        .is-portrait .cct-navpanel-box {
            width: 94%; max-width: 56; max-height: 88%; padding: 1 1;
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $border;
            border-right: tall $border;
        }
        UserPanel.is-portrait .user-prefs,
        UserPanel.is-portrait .user-quick,
        UserPanel.is-portrait .user-actions { layout: vertical; height: auto; }
        UserPanel.is-portrait .user-prefs Button,
        UserPanel.is-portrait .user-quick Button,
        UserPanel.is-portrait .user-actions Button {
            width: 100%; margin-right: 0; margin-top: 1; min-height: 3; height: auto;
        }
        UserPanel.is-portrait .user-detail { text-overflow: ellipsis; overflow-x: hidden; }
        .user-section { color: $text-faint; height: auto; padding-top: 1;
                        border-top: solid $border; margin-top: 1; }
        .user-detail { height: 1; width: 100%; color: $text-muted; padding: 0 1; }
        .user-toggle-row { height: 3; align-vertical: middle; padding: 0 1; margin-top: 1; }
        .user-toggle-label { width: 1fr; height: 1; color: $text; text-style: bold; }
        #user-wordwrap-switch {
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $surface-shadow;
            border-right: tall $surface-shadow;
            background: $surface-alt;
        }
        #user-wordwrap-switch.-on { border: tall #86efac $success; }
        .user-quick { width: 100%; height: auto; padding-top: 1; border-top: solid $border; }
        .user-quick Button {
            width: 1fr; min-width: 14;
            margin: 0 1 0 0; height: 3;
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $surface-shadow;
            border-right: tall $surface-shadow;
            background: $surface;
            color: $text;
            text-style: bold;
        }
        .user-quick Button:last-of-type { margin: 0; }
        .user-quick Button:hover {
            border-top: tall $accent-light;
            border-left: tall $accent-light;
            border-bottom: tall $accent;
            border-right: tall $accent;
            background: $surface-alt;
            color: #ffffff;
        }
        .user-actions { width: 100%; height: auto; padding-top: 1; margin-top: 1; border-top: solid $border; }
        .user-actions Button {
            width: 1fr; min-width: 14;
            margin: 0 1 0 0; height: 3;
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $surface-shadow;
            border-right: tall $surface-shadow;
            background: $surface;
            color: $text;
            text-style: bold;
        }
        .user-actions Button:last-of-type { margin: 0; }
        .user-actions Button:hover {
            border-top: tall $accent-light;
            border-left: tall $accent-light;
            border-bottom: tall $accent;
            border-right: tall $accent;
            background: $surface-alt;
            color: #ffffff;
        }
        .user-prefs { width: 100%; height: auto; padding-top: 1; }
        .user-prefs Button {
            width: 1fr; min-width: 14;
            margin: 0 1 0 0; height: 3;
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $surface-shadow;
            border-right: tall $surface-shadow;
            background: $surface;
            color: $text;
            text-style: bold;
        }
        .user-prefs Button:last-of-type { margin: 0; }
        .user-prefs Button:hover {
            border-top: tall $accent-light;
            border-left: tall $accent-light;
            border-bottom: tall $accent;
            border-right: tall $accent;
            background: $surface-alt;
            color: #ffffff;
        }
        #user-sky-banner {
            width: 100%;
            height: 8;
            min-height: 8;
            margin: 0 0 1 0;
            padding: 0;
            overflow: hidden;
        }
        """

        def __init__(self, get_values):
            self._get_values = get_values
            self._sky_tick = 0
            self._sky_timer = None
            super().__init__()
            self.title = "\u263a  Users"

        def compose(self):
            with Vertical(classes="cct-navpanel-box", id="cct-navpanel-box"):
                with Horizontal(classes="cct-user-titlebar"):
                    yield Static("\u263a  Users", classes="cct-navpanel-title")
                    yield Button("\u2715", id="user-close-btn", tooltip="Close (Esc)")
                with ScrollableContainer(classes="cct-navpanel-body"):
                    yield Static("", id="user-sky-banner")
                    yield Static("Account / Profile", classes="user-section")
                    yield Static("", id="user-name", classes="user-detail")
                    yield Static("", id="user-email", classes="user-detail")
                    yield Static("", id="user-status", classes="user-detail")
                    yield Static("AI Configuration", classes="user-section")
                    yield Static("", id="user-model", classes="user-detail")
                    yield Static("", id="user-provider", classes="user-detail")
                    with Horizontal(classes="user-prefs"):
                        yield Button("  Model / Provider  ", id="user-modelcfg", classes="cct-btn cct-btn-sm")
                        yield Button("  Permissions  ", id="user-perms", classes="cct-btn cct-btn-sm")
                    with Horizontal(classes="user-prefs"):
                        yield Button("  🔌 MCP Servers  ", id="user-mcp", classes="cct-btn cct-btn-sm")
                        yield Button("  📡 Backup Providers  ", id="user-backup", classes="cct-btn cct-btn-sm")
                    yield Static("🐱 Kitties", classes="user-section")
                    yield Static("", id="user-modecolors-preview", classes="user-detail")
                    with Horizontal(classes="user-prefs"):
                        yield Button("  🐱 Kitties  ", id="user-modecolors", classes="cct-btn cct-btn-sm")
                    yield Static("Workspace & Preferences", classes="user-section")
                    yield Static("", id="user-memory", classes="user-detail")
                    yield Static("", id="user-sessions", classes="user-detail")
                    with Horizontal(classes="user-prefs"):
                        yield Button("  Workspace  ", id="user-workspace", classes="cct-btn cct-btn-sm")
                        yield Button("  Themes  ", id="user-themes", classes="cct-btn cct-btn-sm")
                    with Horizontal(classes="user-prefs"):
                        yield Button("  Gestures  ", id="user-gestures", classes="cct-btn cct-btn-sm")
                    yield Static("Editor & Voice Preferences", classes="user-section")
                    with Horizontal(classes="user-toggle-row"):
                        yield Static("Word Wrap", classes="user-toggle-label")
                        yield Switch(value=True, id="user-wordwrap-switch")
                    with Horizontal(classes="user-toggle-row"):
                        yield Static("AI Agent Speak Mode", classes="user-toggle-label")
                        yield Switch(value=False, id="user-speak-switch")
                    yield Static("Developer Environment & Diagnostics", classes="user-section")
                    with Horizontal(classes="user-prefs"):
                        yield Button(" \U0001f3db Command Center ", id="user-command-center", classes="cct-btn cct-btn-sm")
                        yield Button(" \U0001f578 Project Graph ", id="user-project-graph", classes="cct-btn cct-btn-sm")
                    with Horizontal(classes="user-prefs"):
                        yield Button(" \U0001f500 Workflows ", id="user-workflows", classes="cct-btn cct-btn-sm")
                        yield Button(" \U0001f4dd Session Diffs ", id="user-diffs", classes="cct-btn cct-btn-sm")
                    with Horizontal(classes="user-prefs"):
                        yield Button(" \u2699 Processes ", id="user-processes", classes="cct-btn cct-btn-sm")
                        yield Button(" \U0001f4b0 Cost & Analytics ", id="user-cost-manager", classes="cct-btn cct-btn-sm")
                    with Horizontal(classes="user-prefs"):
                        yield Button(" \U0001fa7a Doctor Diagnostics ", id="user-doctor", classes="cct-btn cct-btn-sm")
                    yield Static("Automation & Shortcuts", classes="user-section")
                    with Horizontal(classes="user-prefs"):
                        yield Button("  \u2328 Shortcuts  ", id="user-shortcuts", classes="cct-btn cct-btn-sm")
                        yield Button("  Automation  ", id="user-automation", classes="cct-btn cct-btn-sm")
                    yield Static("Quick Links", classes="user-section")
                    with Horizontal(classes="user-quick"):
                        yield Button("  ? Help Center  ", id="user-help", classes="cct-btn cct-btn-sm")
                        yield Button("  Personalize  ", id="user-personalize", classes="cct-btn cct-btn-sm")
                    with Horizontal(classes="user-quick"):
                        yield Button("  ↻ Updates  ", id="user-updates", classes="cct-btn cct-btn-sm")
                        yield Button("  ★ What's New  ", id="user-whatsnew", classes="cct-btn cct-btn-sm")
                with Horizontal(classes="user-actions"):
                    yield Button("  Settings  ", id="user-settings", classes="cct-btn")
                    yield Button("  Sign Out  ", id="user-signout", variant="error", classes="cct-btn")
                yield Static("Esc to close", classes="cct-navpanel-hint")

        def _sync_portrait_class(self):
            try:
                screen_size = getattr(self.app, "size", None)
                is_port = bool(screen_size and (screen_size.width < 85 or (screen_size.width / max(1, screen_size.height)) < 2.0))
                if is_port != self.has_class("is-portrait"):
                    self.set_class(is_port, "is-portrait")
            except Exception:
                pass

        def _render_user_sky(self):
            try:
                from .dashboard import render_theme_sky_banner
                body = self.query_one(".cct-navpanel-body")
                cr = getattr(body, "content_region", None) or getattr(body, "size", None)
                bw = int(getattr(cr, "width", 0) or 0)
                if bw <= 0:
                    box = self.query_one("#cct-navpanel-box")
                    bw = int(getattr(box.size, "width", 60) or 60) - 4
                bw = max(28, bw)
                pose = "happy" if (self._sky_tick % 6 in (0, 1)) else "center"
                return render_theme_sky_banner(
                    bw,
                    rows=8,
                    tick=self._sky_tick,
                    mascot_pose=pose,
                    show_mascot=(bw >= 32),
                    show_grass=True,
                )
            except Exception:
                return ""

        def repaint_sky_theme(self):
            try:
                self.query_one("#user-sky-banner", Static).update(self._render_user_sky())
            except Exception:
                pass

        def _tick_sky(self):
            self._sky_tick += 1
            self.repaint_sky_theme()

        def on_mount(self):
            self._sync_portrait_class()
            super().on_mount()
            self.call_after_refresh(self._refresh)
            self.call_after_refresh(self.repaint_sky_theme)
            # Static sky banner on mount (repaints on resize/theme switch) — zero idle ConPTY lag!
            self._sky_timer = None

        def on_unmount(self):
            t = getattr(self, "_sky_timer", None)
            if t is not None:
                try:
                    t.stop()
                except Exception:
                    pass
                self._sky_timer = None
            gt = getattr(self, "_guest_timer", None)
            if gt is not None:
                try:
                    gt.stop()
                except Exception:
                    pass
                self._guest_timer = None

        def _update_guest_timer_line(self):
            try:
                from ..fomoji_auth import get_guest_remaining_seconds, format_guest_timer
                rem = get_guest_remaining_seconds()
            except Exception:
                rem = None
            if rem is None:
                return False
            hhmmss = format_guest_timer(rem)
            col = "#f87171" if rem <= 600 else "#f5b87a"
            try:
                self.query_one("#user-email", Static).update(
                    f"  Timer:  [b {col}]{hhmmss}[/]  [dim](auto-exit)[/dim]"
                )
            except Exception:
                pass
            if rem <= 0:
                try:
                    from ..fomoji_auth import _clear_local, stop_fomoji_server
                    _clear_local()
                    stop_fomoji_server()
                except Exception:
                    pass
                try:
                    self.app.exit(message="Guest session expired (3-hour limit reached).")
                except Exception:
                    import os as _os
                    _os._exit(0)
            return True

        def _tick_guest_timer(self):
            self._update_guest_timer_line()

        def on_resize(self, event=None):
            self._sync_portrait_class()
            self.repaint_sky_theme()

        def _refresh(self):
            try:
                v = self._get_values()
            except Exception:
                v = {}
            user = v.get("user", {})
            model = v.get("model", "none")
            provider = v.get("provider", "none")
            memory = v.get("memory", "0 turns")
            sessions = v.get("chat_sessions", "0 saved")
            authenticated = v.get("authenticated", False)
            name = user.get("name", "Anonymous")
            is_guest = bool(v.get("is_guest") or user.get("is_guest") or user.get("isGuest") or str(user.get("identityType") or "").upper() in ("TEMPORARY", "GUEST"))

            def _set(widget_id, text):
                try:
                    self.query_one(widget_id, Static).update(text)
                except Exception:
                    pass

            _set("#user-name", f"  Name:  [b]{name}[/b]")
            if is_guest:
                if not self._update_guest_timer_line():
                    _set("#user-email", "  Timer:  [b #f5b87a]03:00:00[/]  [dim](auto-exit)[/dim]")
                if getattr(self, "_guest_timer", None) is None:
                    try:
                        self._guest_timer = self.set_interval(1.0, self._tick_guest_timer)
                    except Exception:
                        self._guest_timer = None
                status_text = "[b #f5b87a]⏱ Guest (3h)[/]"
            else:
                gt = getattr(self, "_guest_timer", None)
                if gt is not None:
                    try:
                        gt.stop()
                    except Exception:
                        pass
                    self._guest_timer = None
                email = (user.get("email") or "").strip() if authenticated else ""
                email_display = f"[b]{email}[/b]" if email else ("[dim]Not configured[/dim]" if authenticated else "[dim]Not signed in[/dim]")
                _set("#user-email", f"  Email:  {email_display}")
                status_text = "[b]✓ Signed In[/b]" if authenticated else "[dim]Signed Out[/dim]"
            _set("#user-status", f"  Status:  {status_text}")
            _set("#user-model", f"  Active:  [b]{model}[/b]")
            _set("#user-provider", f"  Provider:  {provider}")
            # Mode colors preview: show active Kitty badge + palette dots cleanly (no raw hex text)
            try:
                from .. import ai_modes as _am
                cur = _am.current_mode()
                hexc = _am.accent_hex(cur)
                meta = _am.meta(cur) if hasattr(_am, "meta") else {}
                k_label = meta.get("label") or cur.title()
                k_icon = meta.get("icon") or "🐱"
                parts = []
                for k in _am.MODE_ORDER[:5]:
                    hk = _am.accent_hex(k)
                    parts.append(f"[{hk}]●[/]")
                dots = " ".join(parts)
                _set("#user-modecolors-preview", f"  Active Kitty: {k_icon} [{hexc} b]{k_label}[/]   {dots}")
            except Exception:
                _set("#user-modecolors-preview", "  Customize each AI mode's color")
            _set("#user-memory", f"  Conversation memory:  {memory}")
            _set("#user-sessions", f"  Saved chats:  {sessions}")
            # Update wordwrap switch state
            wrap_on = True
            try:
                app = self.app
                if hasattr(app, '_workspace_shell') and app._workspace_shell and app._workspace_shell.editor:
                    wrap_on = getattr(app._workspace_shell.editor, '_wrap_on', True)
            except Exception:
                wrap_on = True
            try:
                sw = self.query_one("#user-wordwrap-switch", Switch)
                sw.value = wrap_on
            except Exception:
                pass
            speak_on = False
            try:
                from ..voice import voice_manager
                speak_on = bool(voice_manager.is_voice_output_enabled())
            except Exception:
                speak_on = False
            try:
                sw_speak = self.query_one("#user-speak-switch", Switch)
                sw_speak.value = speak_on
            except Exception:
                pass

        def on_switch_changed(self, event: Switch.Changed):
            if event.switch.id == "user-speak-switch":
                try:
                    from ..voice import voice_manager
                    voice_manager.set_voice_output_enabled(bool(event.value))
                except Exception:
                    pass
                return
            if event.switch.id == "user-wordwrap-switch":
                wrap_on = event.value
                try:
                    app = self.app
                    if hasattr(app, '_workspace_shell') and app._workspace_shell and app._workspace_shell.editor:
                        editor = app._workspace_shell.editor
                        editor._wrap_on = wrap_on
                        area = editor.active_text_area()
                        if area:
                            if hasattr(area, 'show_line_numbers'):
                                area.wrap = wrap_on
                            elif hasattr(area, 'wrap'):
                                area.wrap = wrap_on
                except Exception:
                    pass

        def on_button_pressed(self, event):
            if event.button.id == "user-close-btn":
                self.dismiss(None)
                return
            if event.button.id == "user-signout":
                self.dismiss("signout")
            elif event.button.id == "user-wordwrap":
                # Legacy button fallback if present
                try:
                    app = self.app
                    if hasattr(app, '_workspace_shell') and app._workspace_shell and app._workspace_shell.editor:
                        editor = app._workspace_shell.editor
                        editor._wrap_on = not getattr(editor, '_wrap_on', True)
                        sw = self.query_one("#user-wordwrap-switch", Switch)
                        sw.value = editor._wrap_on
                except Exception:
                    pass
                self._refresh()
                return
            elif event.button.id == "user-personalize":
                self.dismiss("personalize")
            elif event.button.id == "user-updates":
                self.dismiss("updates")
            elif event.button.id == "user-whatsnew":
                self.dismiss("whats_new")
            elif event.button.id == "user-shortcuts":
                self.dismiss("shortcuts")
            elif event.button.id == "user-help":
                self.dismiss("help")
            elif event.button.id == "user-modelcfg":
                self.dismiss("model")
            elif event.button.id == "user-perms":
                self.dismiss("permissions")
            elif event.button.id == "user-mcp":
                self.dismiss("mcp_servers")
            elif event.button.id == "user-backup":
                self.dismiss("backup_providers")
            elif event.button.id == "user-workspace":
                self.dismiss("workspace")
            elif event.button.id == "user-themes":
                self.dismiss("themes")
            elif event.button.id == "user-modecolors":
                self.dismiss("mode_colors")
            elif event.button.id == "user-gestures":
                self.dismiss("gestures")
            elif event.button.id == "user-automation":
                self.dismiss("automation")
            elif event.button.id == "user-command-center":
                self.dismiss("command_center")
            elif event.button.id == "user-project-graph":
                self.dismiss("project_graph")
            elif event.button.id == "user-workflows":
                self.dismiss("workflows")
            elif event.button.id == "user-diffs":
                self.dismiss("diffs")
            elif event.button.id == "user-processes":
                self.dismiss("processes")
            elif event.button.id == "user-cost-manager":
                self.dismiss("cost_manager")
            elif event.button.id == "user-doctor":
                self.dismiss("doctor")
            elif event.button.id == "user-settings":
                self.dismiss("settings")

    from .chats_panel import ChatsPanel

    class RenameChatModal(Screen):
        """3D styled modal dialog for renaming a chat session."""
        CSS = """
        RenameChatModal { align: center middle; background: $app-background 60%; }
        #rename-box {
            width: 56; height: auto;
            background: $surface; border: tall $border-active $border;
            padding: 1 2;
        }
        #rename-title { text-style: bold; color: $accent; margin-bottom: 1; }
        #rename-input { margin-bottom: 1; }
        #rename-btns { height: 3; align: right middle; }
        #rename-btns Button { margin-left: 1; }
        """
        def __init__(self, current_name=""):
            super().__init__()
            self._initial = current_name

        def compose(self):
            with Vertical(id="rename-box"):
                yield Static("\U0001f4ac  Rename Chat Session", id="rename-title")
                yield Input(value=self._initial, placeholder="Enter chat title...", id="rename-input")
                with Horizontal(id="rename-btns"):
                    yield Button("Cancel", id="rename-cancel", classes="cct-btn")
                    yield Button("Save", id="rename-save", variant="primary", classes="cct-btn")

        def on_mount(self):
            try:
                inp = self.query_one("#rename-input", Input)
                inp.focus()
            except Exception:
                pass

        def on_button_pressed(self, event):
            if event.button.id == "rename-save":
                val = self.query_one("#rename-input", Input).value.strip()
                self.dismiss(val or None)
            else:
                self.dismiss(None)

        def on_key(self, event):
            if event.key == "escape":
                self.dismiss(None)
            elif event.key == "enter":
                val = self.query_one("#rename-input", Input).value.strip()
                self.dismiss(val or None)

    class ConfirmDeleteChatModal(Screen):
        """3D styled modal confirmation dialog for deleting a conversation."""
        CSS = """
        ConfirmDeleteChatModal { align: center middle; background: $app-background 60%; }
        #delete-box {
            width: 58; height: auto;
            background: $surface;
            border-top: tall $surface-highlight;
            border-bottom: tall $surface-dark;
            border-left: tall $surface-highlight;
            border-right: tall $surface-dark;
            padding: 1 2;
        }
        #delete-title { text-style: bold; color: $error; margin-bottom: 1; }
        #delete-msg { margin-bottom: 1; }
        #delete-note { color: $text-faint; text-style: italic; margin-bottom: 1; }
        #delete-btns { height: 3; align: right middle; }
        #delete-btns Button { margin-left: 1; min-height: 3; }
        """
        BINDINGS = [
            Binding("escape", "cancel", "Cancel"),
            Binding("enter", "confirm", "Delete"),
        ]

        def __init__(self, chat_name="Untitled"):
            super().__init__()
            self._chat_name = chat_name

        def compose(self):
            with Vertical(id="delete-box"):
                yield Static("\U0001f5d1  Delete Conversation", id="delete-title")
                yield Static(f"Are you sure you want to delete '{self._chat_name}'?", id="delete-msg")
                yield Static("(This removes the saved chat record only. No files in your workspace are deleted.)", id="delete-note")
                with Horizontal(id="delete-btns"):
                    yield Button("Cancel", id="delete-cancel", classes="cct-btn")
                    yield Button("Delete", id="delete-confirm", variant="error", classes="cct-btn cct-btn-danger")

        def on_mount(self):
            try:
                self.query_one("#delete-confirm", Button).focus()
            except Exception:
                pass

        def action_cancel(self):
            self.dismiss(False)

        def action_confirm(self):
            self.dismiss(True)

        def on_button_pressed(self, event):
            if event.button.id == "delete-confirm":
                self.dismiss(True)
            else:
                self.dismiss(False)

        def on_key(self, event):
            if event.key == "escape":
                self.dismiss(False)
            elif event.key == "enter":
                self.dismiss(True)

else:
    InfoPanel = None
    ThemesPanel = None
    SettingsPanel = None
    UserPanel = None
    ChatsPanel = None
    RenameChatModal = None
    ConfirmDeleteChatModal = None

