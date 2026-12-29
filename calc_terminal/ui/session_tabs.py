"""
CAT UI — session_tabs.py: Chat Session Tab Bar.

Displays open chat sessions at the top of the chat area, with support for:
  - Tab switching and active session indicator (e.g. 'Greeting ✕')
  - '+ New session' quick action button
  - Unread session dot indicator (●)
  - Close tab (✕), 'Close tabs to the right'
  - Keyboard shortcuts:
      * Ctrl+Alt+W: always closes current session tab
      * Ctrl+Shift+T: reopens last closed session tab
      * Ctrl+W: closes active tab wherever focus is
"""

import time
from typing import List, Dict, Optional

TEXTUAL_AVAILABLE = True
try:
    from textual.containers import Horizontal
    from textual.widgets import Static, Button
    from textual.message import Message
except Exception:
    TEXTUAL_AVAILABLE = False


def _safe_glyph(glyph: str, fallback: str) -> str:
    try:
        import sys
        enc = getattr(sys.stdout, "encoding", None) or "utf-8"
        glyph.encode(enc)
        return glyph
    except Exception:
        return fallback


class ChatSessionTabBar(Horizontal if TEXTUAL_AVAILABLE else object):
    """Horizontal tab bar for chat sessions placed directly above the conversation."""

    DEFAULT_CSS = """
    ChatSessionTabBar {
        height: 1;
        min-height: 1;
        max-height: 1;
        width: 1fr;
        background: transparent;
        layout: horizontal;
        padding: 0;
        margin: 0;
        overflow: hidden;
    }
    ChatSessionTabBar Button.cct-session-tab {
        width: auto;
        min-width: 5;
        max-width: 18;
        height: 1;
        min-height: 1;
        max-height: 1;
        background: $surface;
        color: $text-muted;
        border: none;
        padding: 0 1;
        margin: 0 0 0 1;
        content-align: center middle;
        tint: transparent;
        offset: 0 0;
    }
    ChatSessionTabBar Button.cct-session-tab:hover {
        background: $accent 24%;
        color: $text;
        border: none;
    }
    ChatSessionTabBar Button.cct-session-tab-active {
        background: $accent 20%;
        color: $accent;
        border: none;
        text-style: bold;
    }
    ChatSessionTabBar Button.cct-session-tab-active:hover {
        background: $accent;
        color: #ffffff;
        border: none;
    }
    ChatSessionTabBar Button.cct-session-close-btn {
        width: 3;
        min-width: 3;
        max-width: 3;
        height: 1;
        min-height: 1;
        max-height: 1;
        background: $surface;
        color: $accent;
        border: none;
        padding: 0;
        margin: 0;
        text-style: bold;
        content-align: center middle;
        tint: transparent;
        offset: 0 0;
    }
    ChatSessionTabBar Button.cct-session-close-btn:hover {
        background: $accent;
        color: #ffffff;
        border: none;
        text-style: bold;
    }
    ChatSessionTabBar Button.cct-session-new-btn {
        width: 3;
        min-width: 3;
        max-width: 4;
        height: 1;
        min-height: 1;
        max-height: 1;
        background: $surface;
        color: $accent;
        border: none;
        padding: 0;
        margin: 0 0 0 1;
        text-style: bold;
        content-align: center middle;
        tint: transparent;
        offset: 0 0;
    }
    ChatSessionTabBar Button.cct-session-new-btn:hover {
        background: $accent;
        color: #ffffff;
        border: none;
    }
    """

    class SessionSwitched(Message):
        def __init__(self, session_id: str) -> None:
            super().__init__()
            self.session_id = session_id

    class SessionClosed(Message):
        def __init__(self, session_id: str) -> None:
            super().__init__()
            self.session_id = session_id

    class NewSessionRequested(Message):
        pass

    def __init__(self, *args, **kwargs):
        if not TEXTUAL_AVAILABLE:
            return
        super().__init__(*args, **kwargs)
        self.sessions: List[Dict] = [
            {"id": "greeting", "title": "Greeting", "unread": False}
        ]
        self.active_id: str = "greeting"
        self._closed_stack: List[Dict] = []

    def compose(self):
        if not TEXTUAL_AVAILABLE:
            return
        yield from self._render_tabs()

    @staticmethod
    def _format_tab_label(session: Dict) -> str:
        title = str(session.get("title", "Tab")).strip()
        if len(title) > 12:
            title = title[:11] + "…"
        if session.get("working"):
            icon = _safe_glyph("◐", "~")
        elif session.get("unread"):
            icon = _safe_glyph("●", "*")
        else:
            icon = _safe_glyph("○", "-")
        return f"{icon} {title}"

    def _render_tabs(self):
        close_icon = _safe_glyph("✕", "x")
        new_icon = _safe_glyph("✚", "+")
        for s in self.sessions:
            sid = s["id"]
            is_active = (sid == self.active_id)
            tab_label = self._format_tab_label(s)
            cls = "cct-session-tab cct-session-tab-active" if is_active else "cct-session-tab"
            tip = str(s.get("tooltip") or s.get("title") or "Session")
            yield Button(tab_label, id=f"cct-stab-{sid}", classes=cls, tooltip=tip)
            if is_active:
                yield Button(close_icon, id=f"cct-sclose-{sid}", classes="cct-session-close-btn", tooltip="Close Session (Ctrl+Alt+W)")
        yield Button(new_icon, id="cct-snew-btn", classes="cct-session-new-btn", tooltip="New Session (+)")

    def set_working(self, session_id: Optional[str] = None, working: bool = True, cwd: str = ""):
        target = session_id or self.active_id
        for s in self.sessions:
            if s["id"] == target:
                s["working"] = bool(working)
                if cwd:
                    state = "Working" if working else "Ready"
                    s["tooltip"] = f"{state} · {cwd}"
                break
        self.refresh_tabs()

    def set_active_title(self, title: str):
        for s in self.sessions:
            if s["id"] == self.active_id:
                s["title"] = title
                break
        self.refresh_tabs()

    def mark_unread(self, session_id: Optional[str] = None):
        target = session_id or self.active_id
        for s in self.sessions:
            if s["id"] == target:
                s["unread"] = True
                break
        self.refresh_tabs()

    def mark_read(self, session_id: Optional[str] = None):
        target = session_id or self.active_id
        for s in self.sessions:
            if s["id"] == target:
                s["unread"] = False
                break
        self.refresh_tabs()

    def refresh_tabs(self):
        if not getattr(self, "is_mounted", False):
            return
        try:
            # In-place update when tab structure matches (zero remount flicker).
            existing_tabs = {b.id: b for b in self.query(".cct-session-tab")}
            existing_close = [b.id for b in self.query(".cct-session-close-btn")]
            session_ids = [s["id"] for s in self.sessions]
            expected_tab_ids = [f"cct-stab-{sid}" for sid in session_ids]
            expected_close_ids = [f"cct-sclose-{self.active_id}"] if self.active_id in session_ids else []
            if list(existing_tabs.keys()) == expected_tab_ids and existing_close == expected_close_ids:
                for s in self.sessions:
                    sid = s["id"]
                    btn = existing_tabs[f"cct-stab-{sid}"]
                    btn.label = self._format_tab_label(s)
                    if s.get("tooltip"):
                        btn.tooltip = str(s["tooltip"])
                    btn.set_class(sid == self.active_id, "cct-session-tab-active")
                return
            # Structure changed: rebuild asynchronously so remove_children() finishes
            # before mount_all() inserts matching IDs (prevents DuplicateIds collision!).
            self.run_worker(self._async_rebuild_tabs(), exclusive=True)
        except Exception:
            pass

    async def _async_rebuild_tabs(self):
        try:
            await self.remove_children()
            await self.mount_all(list(self._render_tabs()))
        except Exception:
            pass

    def update_session_title(self, session_id: str, title: str):
        existing = next((s for s in self.sessions if s["id"] == session_id), None)
        if existing is not None and title and existing.get("title") != title:
            existing["title"] = title
            self.refresh_tabs()

    def add_session(self, session_id: str, title: str = "New Session"):
        existing = next((s for s in self.sessions if s["id"] == session_id), None)
        if existing is not None:
            if title:
                existing["title"] = title
            existing["unread"] = False
            self.active_id = session_id
            self.refresh_tabs()
            return
        self.sessions.append({"id": session_id, "title": title, "unread": False})
        self.active_id = session_id
        self.refresh_tabs()

    def close_active_session(self):
        self.close_session(self.active_id)

    def close_session(self, session_id: str):
        target = next((s for s in self.sessions if s["id"] == session_id), None)
        if target:
            self._closed_stack.append(target)
            self.sessions = [s for s in self.sessions if s["id"] != session_id]
            if not self.sessions:
                # Always keep at least 1 session tab
                self.sessions.append({"id": "session-1", "title": "Greeting", "unread": False})
                self.active_id = "session-1"
            elif self.active_id == session_id:
                self.active_id = self.sessions[-1]["id"]
            self.refresh_tabs()
            self.post_message(self.SessionClosed(session_id))
            self.post_message(self.SessionSwitched(self.active_id))

    def reopen_last_closed(self):
        if self._closed_stack:
            last = self._closed_stack.pop()
            self.sessions.append(last)
            self.active_id = last["id"]
            self.refresh_tabs()
            self.post_message(self.SessionSwitched(self.active_id))

    def close_tabs_to_right(self, session_id: Optional[str] = None):
        target_id = session_id or self.active_id
        idx = next((i for i, s in enumerate(self.sessions) if s["id"] == target_id), None)
        if idx is not None and idx < len(self.sessions) - 1:
            closed = self.sessions[idx + 1:]
            self._closed_stack.extend(closed)
            self.sessions = self.sessions[:idx + 1]
            if self.active_id not in [s["id"] for s in self.sessions]:
                self.active_id = target_id
            self.refresh_tabs()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn_id = event.button.id or ""
        if btn_id == "cct-snew-btn":
            self.post_message(self.NewSessionRequested())
        elif btn_id.startswith("cct-sclose-"):
            sid = btn_id[len("cct-sclose-"):]
            self.close_session(sid)
        elif btn_id.startswith("cct-stab-"):
            sid = btn_id[len("cct-stab-"):]
            self.active_id = sid
            self.mark_read(sid)
            self.refresh_tabs()
            self.post_message(self.SessionSwitched(sid))

