"""
CAT UI — whats_new_modal.py: What's New & Update Highlights Modal.

Shows verified highlights for the current CAT CLI version, tracks seen
version under `~/.cat_updates/last_seen_version.txt`, and links straight
into the Update & Restart Center (`GitHubReleasesModal`).
"""

from __future__ import annotations

import os

TEXTUAL_AVAILABLE = True
try:
    from textual.binding import Binding
    from textual.containers import Horizontal, Vertical, VerticalScroll
    from textual.screen import Screen
    from textual.widgets import Button, Static
except Exception:
    TEXTUAL_AVAILABLE = False

try:
    from ..identity import APP_VERSION as _APP_VERSION
except Exception:
    _APP_VERSION = "1.0.0"

_SEEN_PATH = os.path.join(os.path.expanduser("~"), ".cat_updates", "last_seen_version.txt")

WHATS_NEW_ITEMS = (
    (
        "CAT Browser Retro BIOS Error Pages",
        "Offline errors show a monochrome B&W CRT BIOS with CAT CRT Runner; network traffic "
        "and invalid URL/DNS errors show colorful pixelated BIOS pages with Packet Dodger "
        "and Pixel Cat Catch. Loaded natively via load_html so Edge's error page never overrides them.",
    ),
    (
        "Free No-Key AI Providers",
        "Added Kilo Gateway (Free No-Key) with 11 live-verified zero-key models alongside "
        "Pollinations AI so chat works immediately without configuring paid API keys.",
    ),
    (
        "Click-to-Apply Themes & Compact Provider Center",
        "Themes now apply immediately on single click or tap (redundant bottom buttons removed). "
        "Provider Center and Hugging Face Hub now keep crisp, non-clipping bottom action bars.",
    ),
    (
        "Update Center & Restart-to-Update",
        "Check live versions across GitHub Releases, PyPI (cct-cli), and npm (@fomojiauth/catcli), "
        "create a safety checkpoint before upgrading, and restart CAT CLI in place via /update or /restart.",
    ),
    (
        "Native CAT Browser & Workspace Guard",
        "Native CATBrowser.exe app/taskbar identity, taskbar-aware maximize/restore bounds, "
        "and automatic redirection of CAT's own source directories (CAT_v0.7.9 / CAT_v1.0) to ~.",
    ),
)


def should_show_whats_new(version: str = _APP_VERSION) -> bool:
    """True when the user has not yet seen What's New for *version*."""
    try:
        if os.path.isfile(_SEEN_PATH):
            seen = open(_SEEN_PATH, "r", encoding="utf-8").read().strip()
            return seen != str(version).strip()
    except OSError:
        pass
    return False


def mark_whats_new_seen(version: str = _APP_VERSION) -> None:
    try:
        os.makedirs(os.path.dirname(_SEEN_PATH), exist_ok=True)
        with open(_SEEN_PATH, "w", encoding="utf-8") as f:
            f.write(str(version).strip())
    except OSError:
        pass


class WhatsNewModal(Screen if TEXTUAL_AVAILABLE else object):
    """What's New release highlight modal linked to Update & Restart Center."""

    BINDINGS = [
        Binding("escape", "dismiss_modal", "Close", show=False),
        Binding("enter", "dismiss_modal", "Close", show=False),
    ]

    DEFAULT_CSS = """
    WhatsNewModal {
        align: center middle;
        background: rgba(0, 0, 0, 0.75);
    }
    #cct-wn-box {
        width: 76;
        max-width: 96%;
        height: auto;
        max-height: 86%;
        background: #181926;
        border-top: tall #89b4fa;
        border-left: tall #7aa2f7;
        border-bottom: tall #11111b;
        border-right: tall #181926;
        padding: 0;
        layout: vertical;
        overflow: hidden;
    }
    #cct-wn-header {
        height: 3;
        min-height: 3;
        padding: 0 2;
        layout: horizontal;
        align-vertical: middle;
        background: #1e1e2e;
        border-bottom: solid #313244;
    }
    #cct-wn-title { width: 1fr; color: #cdd6f4; text-style: bold; }
    #cct-wn-esc { width: auto; color: #6c7086; text-style: italic; }
    #cct-wn-scroll {
        height: 1fr;
        min-height: 10;
        padding: 1 2;
        overflow-y: auto;
        scrollbar-gutter: stable;
        scrollbar-size: 1 1;
        scrollbar-color: #89b4fa #181926;
    }
    .cct-wn-card {
        height: auto;
        margin-bottom: 1;
        padding: 1;
        background: #1e2030;
        border-top: tall #45475a;
        border-left: tall #45475a;
        border-bottom: tall #11111b;
        border-right: tall #181926;
    }
    .cct-wn-card-title { color: #89b4fa; text-style: bold; margin-bottom: 0; }
    .cct-wn-card-desc { color: #a6adc8; }
    #cct-wn-footer {
        height: 4;
        min-height: 4;
        padding: 0 1;
        layout: horizontal;
        align-vertical: middle;
        background: #1e1e2e;
        border-top: solid #313244;
    }
    #cct-wn-scroll-hint { width: 1fr; color: #6c7086; text-style: italic; }
    #cct-wn-updates-btn {
        width: auto;
        min-width: 12;
        height: 3;
        min-height: 3;
        margin-right: 1;
        padding: 0 1;
        background: #313244;
        color: #f9e2af;
        border-top: tall #585b70;
        border-left: tall #585b70;
        border-bottom: tall #11111b;
        border-right: tall #11111b;
        text-style: bold;
        content-align: center middle;
    }
    #cct-wn-ok-btn {
        width: 9;
        min-width: 9;
        height: 3;
        min-height: 3;
        background: #89b4fa;
        color: #11111b;
        border-top: tall #cdd6f4;
        border-left: tall #cdd6f4;
        border-bottom: tall #1e66f5;
        border-right: tall #1e66f5;
        text-style: bold;
        content-align: center middle;
    }
    #cct-wn-ok-btn:hover { background: #b4befe; color: #11111b; }
    """

    def on_mount(self):
        mark_whats_new_seen(_APP_VERSION)

    def compose(self):
        if not TEXTUAL_AVAILABLE:
            return
        with Vertical(id="cct-wn-box"):
            with Horizontal(id="cct-wn-header"):
                yield Static(f"What's new in {_APP_VERSION}", id="cct-wn-title")
                yield Static("[#6c7086]esc[/]", id="cct-wn-esc")
            with VerticalScroll(id="cct-wn-scroll"):
                for title, desc in WHATS_NEW_ITEMS:
                    with Vertical(classes="cct-wn-card"):
                        yield Static(title, classes="cct-wn-card-title")
                        yield Static(desc, classes="cct-wn-card-desc")
            with Horizontal(id="cct-wn-footer"):
                yield Static("scroll ↑/↓", id="cct-wn-scroll-hint")
                yield Button("↻ Updates", id="cct-wn-updates-btn")
                yield Button("ok", id="cct-wn-ok-btn")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cct-wn-updates-btn":
            try:
                from .releases_modal import GitHubReleasesModal
                self.app.push_screen(GitHubReleasesModal())
            except Exception:
                self.dismiss(None)
        elif event.button.id == "cct-wn-ok-btn":
            self.dismiss(None)

    def action_dismiss_modal(self) -> None:
        self.dismiss(None)
