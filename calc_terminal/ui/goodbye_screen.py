"""Goodbye screen with ASCII art — shown on sign-out."""

if __name__ == "__main__":
    import sys
    sys.exit(1)

TEXTUAL_AVAILABLE = True
try:
    from textual.screen import Screen
    from textual.containers import Vertical
    from textual.widgets import Static, Button
    from textual.binding import Binding
except Exception:
    TEXTUAL_AVAILABLE = False

_GOODBYE_CAT = [
    "  /\\_/\\  ",
    " ( o.o ) ",
    "  > ^ <  ",
]

_GOODBYE_CAT_MINI = [
    " /\\_/\\ ",
    " (o.o) ",
]

_GOODBYE_BLOCK = [
    "░██████╗░░█████╗░░█████╗░██████╗░  ██████╗░██╗░░░██╗███████╗",
    "██╔════╝░██╔══██╗██╔══██╗██╔══██╗  ██╔══██╗╚██╗░██╔╝██╔════╝",
    "██║░░██╗░██║░░██║██║░░██║██║░░██║  ██████╦╝░╚████╔╝░█████╗░░",
    "██║░░╚██╗██║░░██║██║░░██║██║░░██║  ██╔══██╗░░╚██╔╝░░██╔══╝░░",
    "╚██████╔╝╚█████╔╝╚█████╔╝██████╔╝  ██████╦╝░░░██║░░░███████╗",
    "░╚═════╝░░╚════╝░░╚════╝░╚═════╝░  ╚═════╝░░░░╚═╝░░░╚══════╝",
]

_GOODBYE_BLOCK_MED = [
    "█▀▀ █▀█ █▀█ █▀▄  █▀▄ █ █ █▀▀",
    "█▄█ █▄█ █▄█ █▄▀  █▄▀  █  █▀▀",
    "▀▀▀ ▀▀▀ ▀▀▀ ▀▀   ▀▀   ▀  ▀▀▀",
]

_GOODBYE_BLOCK_SMALL = [
    "┌──────────────┐",
    "│  GOOD  BYE   │",
    "└──────────────┘",
]

if TEXTUAL_AVAILABLE:
    class GoodbyeScreen(Screen):
        CSS = """
        GoodbyeScreen {
            align: center middle;
            background: $app-background;
            overflow: hidden hidden;
        }
        #goodbye-box {
            width: 76;
            max-width: 96%;
            min-width: 24;
            height: auto;
            max-height: 94%;
            background: $surface;
            border: round $accent;
            tint: $surface-highlight 4%;
            padding: 1 2;
            align: center middle;
            overflow-y: auto;
            overflow-x: hidden;
        }
        #goodbye-box.is-compact {
            padding: 0 1;
        }
        #goodbye-box.is-tiny {
            padding: 0 1;
            border: solid $accent;
        }
        #goodbye-cat {
            width: 100%;
            color: $accent;
            height: auto;
            text-align: center;
            content-align: center middle;
        }
        #goodbye-block {
            width: 100%;
            color: $text;
            height: auto;
            text-align: center;
            content-align: center middle;
            text-style: bold;
            overflow: hidden;
        }
        #goodbye-title {
            width: 100%;
            color: $accent;
            height: auto;
            text-align: center;
            content-align: center middle;
            padding-top: 1;
            text-style: bold;
        }
        #goodbye-box.is-compact #goodbye-title,
        #goodbye-box.is-tiny #goodbye-title {
            padding-top: 0;
        }
        #goodbye-msg {
            width: 100%;
            max-width: 68;
            color: $text;
            height: auto;
            text-align: center;
            content-align: center middle;
            padding: 1 1;
            margin: 1 0;
            background: $surface-alt;
            border: round $border;
            text-style: bold;
        }
        #goodbye-box.is-compact #goodbye-msg,
        #goodbye-box.is-tiny #goodbye-msg {
            padding: 0 1;
            margin: 0 0;
            border: none;
            background: transparent;
        }
        #goodbye-exit-btn {
            width: 24;
            max-width: 90%;
            min-width: 14;
            height: 3;
            min-height: 3;
            max-height: 3;
            margin: 1 0 0 0;
            background: $surface-alt;
            color: $text;
            text-style: bold;
            content-align: center middle;
            border: round $accent;
            tint: $surface-highlight 6%;
        }
        #goodbye-box.is-tiny #goodbye-exit-btn {
            height: 1;
            min-height: 1;
            max-height: 1;
            border: none;
            margin: 0;
            background: $accent;
            color: $app-background;
        }
        #goodbye-exit-btn:hover {
            background: $accent 28%;
            color: #ffffff;
            text-style: bold;
            border: round #ffffff;
        }
        #goodbye-exit-btn:focus {
            background: $accent 22%;
            color: #ffffff;
            text-style: bold;
            border: round $accent-highlight;
        }
        #goodbye-exit-btn.-active {
            background: $accent 42%;
            color: #ffffff;
            text-style: bold;
            border: round $surface-highlight;
        }
        #goodbye-hint {
            width: 100%;
            color: $text-faint;
            height: auto;
            text-align: center;
            content-align: center middle;
            margin-top: 1;
        }
        #goodbye-box.is-tiny #goodbye-hint {
            margin-top: 0;
        }
        """
        BINDINGS = [Binding("escape", "close", "Close"), Binding("enter", "close", "Close"), Binding("q", "close", "Close")]

        def __init__(self, farewell="Session saved. See you soon! \U0001F43E"):
            super().__init__()
            self._farewell = farewell

        def compose(self):
            with Vertical(id="goodbye-box"):
                yield Static("\n".join(_GOODBYE_CAT), id="goodbye-cat")
                yield Static("\n".join(_GOODBYE_BLOCK), id="goodbye-block")
                yield Static("G O O D   B Y E", id="goodbye-title")
                yield Static(self._farewell, id="goodbye-msg")
                yield Button("\U0001f43e Exit CAT", id="goodbye-exit-btn", classes="cct-dash-action")
                yield Static("Enter / Esc / Q to exit  \u00b7  Auto-close in 3s", id="goodbye-hint")

        def _apply_responsive_layout(self):
            try:
                sz = getattr(self, "size", None) or getattr(self.app, "size", None)
                w = int(getattr(sz, "width", 80) or 80)
                h = int(getattr(sz, "height", 24) or 24)
            except Exception:
                w, h = 80, 24
            try:
                box = self.query_one("#goodbye-box", Vertical)
                cat_w = self.query_one("#goodbye-cat", Static)
                blk = self.query_one("#goodbye-block", Static)
                title = self.query_one("#goodbye-title", Static)
                hint = self.query_one("#goodbye-hint", Static)
                is_tiny = (h < 16 or w < 38)
                is_compact = (not is_tiny) and (h < 22 or w < 68)
                box.set_class(is_compact, "is-compact")
                box.set_class(is_tiny, "is-tiny")
                if w >= 68 and h >= 22:
                    box.styles.width = 76
                    cat_w.update("\n".join(_GOODBYE_CAT))
                    blk.update("\n".join(_GOODBYE_BLOCK))
                    blk.display = True
                    title.update("G O O D   B Y E")
                    hint.update("Enter / Esc / Q to exit  \u00b7  Auto-close in 3s")
                elif w >= 38 and h >= 14:
                    box.styles.width = max(32, min(60, w - 4))
                    cat_w.update("\n".join(_GOODBYE_CAT))
                    blk.update("\n".join(_GOODBYE_BLOCK_MED))
                    blk.display = True
                    title.update("SEE YOU SOON")
                    hint.update("Enter/Esc/Q · 3s auto-exit")
                else:
                    box.styles.width = max(24, w - 2)
                    cat_w.update("\n".join(_GOODBYE_CAT_MINI))
                    blk.update("\n".join(_GOODBYE_BLOCK_SMALL) if h >= 11 else "")
                    blk.display = h >= 11
                    title.update("GOOD BYE")
                    hint.update("Enter/Esc · 3s")
            except Exception:
                pass

        def on_resize(self, _event=None):
            self._apply_responsive_layout()

        def on_mount(self):
            self._apply_responsive_layout()
            self._exit_timer = self.set_timer(3.0, self._auto_close)

        def on_unmount(self):
            t = getattr(self, "_exit_timer", None)
            if t is not None:
                try:
                    t.stop()
                except Exception:
                    pass
                self._exit_timer = None

        def _finish_and_exit(self):
            t = getattr(self, "_exit_timer", None)
            if t is not None:
                try:
                    t.stop()
                except Exception:
                    pass
                self._exit_timer = None
            try:
                self.dismiss(None)
            except Exception:
                pass
            try:
                self.app._goodbye_shown = True
                self.app.exit()
            except Exception:
                pass

        def _auto_close(self):
            self._finish_and_exit()

        def on_key(self, event):
            if event.key in ("escape", "enter", "q"):
                self._finish_and_exit()

        def action_close(self):
            self._finish_and_exit()

        def on_button_pressed(self, event):
            self._finish_and_exit()
else:
    GoodbyeScreen = None
