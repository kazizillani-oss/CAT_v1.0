"""
CCT UI — diff_panel.py: Live Diff Viewer (Inline & Side-by-Side, Accept / Reject / Restore).

Supports single-file or multi-file session diff review, inline unified and side-by-side
comparison, clipboard copy, revert with external-conflict awareness, and checkpoint restore.
"""

from __future__ import annotations

import difflib
import os

if __name__ == "__main__":
    print("This is a library file and is not meant to be run directly.")
    import sys
    sys.exit(1)

TEXTUAL_AVAILABLE = True
try:
    from textual.containers import Vertical, Horizontal, VerticalScroll
    from textual.screen import Screen
    from textual.widgets import Static, Button
except Exception:
    TEXTUAL_AVAILABLE = False


def _format_diff_lines(diff_lines):
    """Format diff lines safely as Rich Text (zero MarkupError on code containing '[' or '[/]')."""
    from rich.text import Text
    t = Text(no_wrap=True)
    for line in diff_lines:
        if line.startswith('+++') or line.startswith('---'):
            t.append(line + "\n", style="bold")
        elif line.startswith('@@'):
            t.append(line + "\n", style="bold cyan")
        elif line.startswith('+'):
            t.append(line + "\n", style="#4ade80")
        elif line.startswith('-'):
            t.append(line + "\n", style="#f87171")
        else:
            t.append(line + "\n")
    return t


def format_side_by_side(original: str, current: str, width: int = 44) -> str:
    """Render deterministic side-by-side comparison columns for TUI display."""
    left_lines = (original or "").splitlines()
    right_lines = (current or "").splitlines()
    n = max(len(left_lines), len(right_lines))
    out = [f"[b]{'BEFORE':<{width}} | AFTER[/b]", "-" * (width * 2 + 3)]
    for i in range(min(n, 200)):
        l_txt = left_lines[i] if i < len(left_lines) else ""
        r_txt = right_lines[i] if i < len(right_lines) else ""
        l_pad = f"{l_txt[:width]:<{width}}"
        r_pad = r_txt[:width]
        if l_txt != r_txt:
            out.append(f"[red]{l_pad}[/red] | [green]{r_pad}[/green]")
        else:
            out.append(f"{l_pad} | {r_pad}")
    return "\n".join(out)


def collect_workspace_diffs(root_dir: str = "", open_originals: dict | None = None,
                            open_currents: dict | None = None) -> list[dict]:
    """Collect real unified diffs for ALL changed files across the workspace:
    git modified/staged/untracked files + any unsaved/open editor buffer diffs."""
    import subprocess
    root = os.path.abspath(root_dir or os.getcwd())
    items: list[dict] = []
    seen_paths: set[str] = set()

    if isinstance(open_originals, dict) and isinstance(open_currents, dict):
        for p, orig in open_originals.items():
            if p not in open_currents:
                continue
            cur = open_currents[p]
            if orig != cur:
                ap = os.path.abspath(p)
                seen_paths.add(os.path.normcase(ap))
                dl = list(difflib.unified_diff(
                    (orig or "").splitlines(),
                    (cur or "").splitlines(),
                    fromfile=f"a/{os.path.basename(ap)}",
                    tofile=f"b/{os.path.basename(ap)}",
                    lineterm="",
                    n=2,
                ))
                items.append({
                    "path": ap,
                    "label": os.path.basename(ap),
                    "checkpoint_id": "",
                    "diff_lines": dl,
                    "original": orig or "",
                    "current": cur or "",
                    "source": "buffer",
                })

    try:
        st = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=root, capture_output=True, text=True, timeout=3.0,
        )
        if st.returncode == 0 and st.stdout.strip():
            for raw_ln in st.stdout.splitlines():
                if len(raw_ln) < 4:
                    continue
                code = raw_ln[:2]
                rel = raw_ln[3:].strip().strip('"')
                if " -> " in rel:
                    rel = rel.split(" -> ", 1)[1].strip()
                ap = os.path.abspath(os.path.join(root, rel))
                if os.path.normcase(ap) in seen_paths:
                    continue
                seen_paths.add(os.path.normcase(ap))
                if code == "??" and os.path.isfile(ap):
                    try:
                        with open(ap, "r", encoding="utf-8", errors="replace") as f:
                            body = f.read()
                        lines = body.splitlines()[:250]
                        dl = ["--- /dev/null", f"+++ b/{rel}", f"@@ -0,0 +1,{len(lines)} @@"]
                        dl.extend(f"+{ln}" for ln in lines)
                        items.append({
                            "path": ap, "label": rel, "checkpoint_id": "",
                            "diff_lines": dl, "original": "", "current": body,
                            "source": "git-new",
                        })
                    except Exception:
                        pass
                else:
                    try:
                        gd = subprocess.run(
                            ["git", "diff", "HEAD", "--", rel],
                            cwd=root, capture_output=True, text=True, timeout=3.0,
                        )
                        orig_p = subprocess.run(
                            ["git", "show", f"HEAD:{rel}"],
                            cwd=root, capture_output=True, text=True, timeout=3.0,
                        )
                        cur_txt = ""
                        if os.path.isfile(ap):
                            with open(ap, "r", encoding="utf-8", errors="replace") as f:
                                cur_txt = f.read()
                        dl = gd.stdout.splitlines() if gd.stdout else []
                        if dl:
                            items.append({
                                "path": ap, "label": rel, "checkpoint_id": "",
                                "diff_lines": dl,
                                "original": orig_p.stdout if orig_p.returncode == 0 else "",
                                "current": cur_txt,
                                "source": "git",
                            })
                    except Exception:
                        pass
    except Exception:
        pass
    return items


if TEXTUAL_AVAILABLE:

    class DiffViewerPanel(Screen):
        """Live Diff Viewer supporting Inline, Side-by-Side, Accept, Reject, and Restore."""

        CSS = """
        DiffViewerPanel { align: center middle; background: rgba(0, 0, 0, 0.72); }
        #cct-diff-box {
            width: 90%; height: 85%; background: $surface;
            border: round $border; padding: 1 2; layout: vertical;
        }
        #cct-diff-header { height: 3; padding: 0 0 1 0; align-vertical: middle; }
        #cct-diff-title { width: 1fr; color: #e0af68; }
        #cct-diff-file { width: 1fr; }
        #cct-diff-stats { height: 2; padding: 0 0 1 0; }
        #cct-diff-content { height: 1fr; }
        #cct-diff-content Static { width: 100%; }
        #cct-diff-actions { height: 4; padding-top: 1; layout: horizontal; }
        #cct-diff-actions Button { margin-right: 1; height: 3; }
        """

        def __init__(self, path="", diff_lines=None, original="", current="", checkpoint_id=""):
            super().__init__()
            self._path = path
            self._diff_lines = list(diff_lines or [])
            self._original = original
            self._current = current
            self._checkpoint_id = checkpoint_id
            self._view_mode = "inline"  # "inline" | "side_by_side"
            self._items = []
            self._idx = 0

            if not self._path and not self._diff_lines:
                self._load_recent_checkpoint_diffs()
            elif not self._diff_lines and (self._original or self._current):
                self._diff_lines = list(difflib.unified_diff(
                    self._original.splitlines(),
                    self._current.splitlines(),
                    fromfile="before",
                    tofile="after",
                    lineterm="",
                ))

        def _load_recent_checkpoint_diffs(self):
            try:
                from ..core.recovery_engine import recovery_engine
                chks = recovery_engine.checkpoint_mgr.list_checkpoints()
                for chk in chks:
                    diffs = recovery_engine.checkpoint_mgr.get_diff(chk.id)
                    for fpath, diff_text in diffs.items():
                        snap = chk.snapshots.get(fpath)
                        cur = open(fpath, "r", encoding="utf-8", errors="ignore").read() if os.path.isfile(fpath) else ""
                        self._items.append({
                            "path": fpath,
                            "checkpoint_id": chk.id,
                            "diff_lines": diff_text.splitlines(),
                            "original": snap.content if snap else "",
                            "current": cur,
                        })
                if self._items:
                    self._apply_item(0)
            except Exception:
                pass
            if not self._items:
                try:
                    self._items = collect_workspace_diffs()
                    if self._items:
                        self._apply_item(0)
                except Exception:
                    pass

        def _apply_item(self, idx: int):
            if not self._items:
                return
            self._idx = idx % len(self._items)
            it = self._items[self._idx]
            self._path = it["path"]
            self._checkpoint_id = it["checkpoint_id"]
            self._diff_lines = it["diff_lines"]
            self._original = it["original"]
            self._current = it["current"]

        def compose(self):
            with Vertical(id="cct-diff-box"):
                with Horizontal(id="cct-diff-header"):
                    yield Static("[b]Live Diff Viewer[/b]", id="cct-diff-title")
                    yield Button("Close", id="cct-diff-close")
                yield Static(f"File: {self._path or '(no modified files)'}", id="cct-diff-file")
                with Horizontal(id="cct-diff-stats"):
                    yield Static(self._compute_stats(), id="cct-diff-stats-text")
                yield VerticalScroll(
                    Static(self._format_content(), id="cct-diff-text"),
                    id="cct-diff-content",
                )
                with Horizontal(id="cct-diff-actions"):
                    yield Button("View: Side-by-Side", id="cct-diff-mode-toggle")
                    yield Button("Next File", id="cct-diff-next")
                    yield Button("Copy Diff", id="cct-diff-copy")
                    yield Button("Accept", id="cct-diff-accept", variant="success")
                    yield Button("Revert Changes", id="cct-diff-revert", variant="warning")

        def _compute_stats(self):
            additions = sum(1 for line in self._diff_lines if line.startswith('+') and not line.startswith('+++'))
            deletions = sum(1 for line in self._diff_lines if line.startswith('-') and not line.startswith('---'))
            return f"[green]+{additions}[/green] [red]-{deletions}[/red] lines changed · Mode: {self._view_mode}"

        def _format_content(self):
            if self._view_mode == "side_by_side":
                return format_side_by_side(self._original, self._current)
            if not self._diff_lines:
                return "[italic]No changes detected[/italic]"
            return _format_diff_lines(self._diff_lines)

        def _refresh_view(self):
            try:
                self.query_one("#cct-diff-file", Static).update(f"File: {self._path or '(none)'}")
                self.query_one("#cct-diff-stats-text", Static).update(self._compute_stats())
                self.query_one("#cct-diff-text", Static).update(self._format_content())
            except Exception:
                pass

        def on_button_pressed(self, event):
            bid = event.button.id
            if bid == "cct-diff-close":
                self.dismiss(None)
            elif bid == "cct-diff-copy":
                self._copy_diff()
            elif bid == "cct-diff-accept":
                self.dismiss("accepted")
            elif bid == "cct-diff-revert":
                self._revert_changes()
            elif bid == "cct-diff-mode-toggle":
                self._show_before_after()
            elif bid == "cct-diff-next" and self._items:
                self._apply_item(self._idx + 1)
                self._refresh_view()

        def _copy_diff(self):
            try:
                import pyperclip
                pyperclip.copy("\n".join(self._diff_lines))
            except Exception:
                pass

        def _revert_changes(self):
            if self._checkpoint_id and self._path:
                try:
                    from ..core.recovery_engine import recovery_engine
                    ok, msg = recovery_engine.restore_file(self._checkpoint_id, self._path, force=False)
                    if ok:
                        self.dismiss("reverted")
                        return
                    self.query_one("#cct-diff-stats-text", Static).update(f"[red]{msg}[/red]")
                    return
                except Exception:
                    pass
            if self._path and self._original:
                try:
                    with open(self._path, "w", encoding="utf-8") as f:
                        f.write(self._original)
                    self.dismiss("reverted")
                except Exception:
                    pass

        def on_key(self, event):
            if event.key == "escape":
                self.dismiss(None)

        def on_click(self, event):
            import time as _t
            try:
                now = _t.time()
                last = getattr(self, "_last_diff_click", 0)
                if now - last < 0.35:
                    self._last_diff_click = 0
                    self._show_before_after()
                    event.stop()
                else:
                    self._last_diff_click = now
            except Exception:
                pass

        def _show_before_after(self):
            self._view_mode = "side_by_side" if self._view_mode == "inline" else "inline"
            try:
                btn = self.query_one("#cct-diff-mode-toggle", Button)
                btn.label = "View: Inline" if self._view_mode == "side_by_side" else "View: Side-by-Side"
            except Exception:
                pass
            self._refresh_view()


    class InlineDiffViewer(Vertical):
        """Inline diff viewer widget for showing changes in the editor."""

        CSS = """
        InlineDiffViewer { height: auto; max-height: 50%; }
        .cct-inline-diff-line { height: 1; width: 100%; }
        .cct-inline-diff-add { background: $success 20%; }
        .cct-inline-diff-del { background: $error 20%; }
        .cct-inline-diff-hunk { background: $accent 20%; }
        """

        def __init__(self, diff_lines=None, **kwargs):
            super().__init__(**kwargs)
            self._diff_lines = diff_lines or []

        def show_diff(self, diff_lines):
            self._diff_lines = diff_lines
            self._render()

        def _render(self):
            for child in list(self.children):
                child.remove()
            for line in self._diff_lines[:50]:
                css_class = ""
                if line.startswith('+'):
                    css_class = "cct-inline-diff-add"
                elif line.startswith('-'):
                    css_class = "cct-inline-diff-del"
                elif line.startswith('@@'):
                    css_class = "cct-inline-diff-hunk"
                self.mount(Static(line, classes=f"cct-inline-diff-line {css_class}"))

else:
    DiffViewerPanel = None
    InlineDiffViewer = None
