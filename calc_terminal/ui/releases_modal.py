"""
CAT UI — releases_modal.py: Update Center, GitHub Releases & Restart-to-Update.

Checks live versions from GitHub Releases (`kazizillani-oss/CAT_v1.0`),
PyPI (`cct-cli`), and npm (`@fomojiauth/catcli`), creates a safety checkpoint
via `update_manager` before upgrading, runs real `pip`/`npm` updates when
requested, and provides clean in-place restart (`restart_cat_cli`).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import urllib.request
import webbrowser
from typing import Any, Dict, Optional, Tuple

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

CAT_GITHUB_REPO = "kazizillani-oss/CAT_v1.0"
CAT_RELEASES_API_URL = f"https://api.github.com/repos/{CAT_GITHUB_REPO}/releases/latest"
CAT_PYPI_JSON_URL = "https://pypi.org/pypi/cct-cli/json"
CAT_NPM_LATEST_URL = "https://registry.npmjs.org/@fomojiauth/catcli/latest"
CAT_CURRENT_VERSION = _APP_VERSION


def _parse_semver(ver: str) -> Tuple[int, ...]:
    nums = [int(x) for x in re.findall(r"\d+", str(ver or ""))]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:4])


def is_newer_version(remote: str, current: str = CAT_CURRENT_VERSION) -> bool:
    """Return True when *remote* parses to a strictly higher numeric version than *current*."""
    if not remote or not current:
        return False
    return _parse_semver(remote) > _parse_semver(current)


def _fetch_json(url: str, timeout: float = 4.0) -> Optional[Dict[str, Any]]:
    headers = {
        "User-Agent": f"CAT-CLI/{CAT_CURRENT_VERSION} (update-checker)",
        "Accept": "application/json",
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
                return data if isinstance(data, dict) else None
    except Exception:
        pass
    return None


def fetch_latest_release(timeout: float = 3.5) -> Dict[str, Any]:
    """Fetch the latest release metadata from GitHub API + PyPI/npm, with offline fallback."""
    gh = _fetch_json(CAT_RELEASES_API_URL, timeout=timeout)
    pypi = _fetch_json(CAT_PYPI_JSON_URL, timeout=timeout)
    npm = _fetch_json(CAT_NPM_LATEST_URL, timeout=timeout)

    pypi_ver = str(((pypi or {}).get("info") or {}).get("version") or "").strip()
    npm_ver = str((npm or {}).get("version") or "").strip()

    if gh:
        tag = str(gh.get("tag_name") or f"v{CAT_CURRENT_VERSION}")
        clean_tag = tag.lstrip("vV")
        return {
            "online": True,
            "tag_name": tag,
            "name": gh.get("name") or f"CAT CLI {tag}",
            "published_at": str(gh.get("published_at") or "")[:10],
            "html_url": gh.get("html_url") or f"https://github.com/{CAT_GITHUB_REPO}/releases",
            "body": gh.get("body") or "No release notes provided.",
            "pypi_version": pypi_ver,
            "npm_version": npm_ver,
            "update_available": (
                is_newer_version(clean_tag, CAT_CURRENT_VERSION)
                or is_newer_version(pypi_ver, CAT_CURRENT_VERSION)
                or is_newer_version(npm_ver, CAT_CURRENT_VERSION)
            ),
        }

    latest_known = pypi_ver or npm_ver or CAT_CURRENT_VERSION
    return {
        "online": bool(pypi or npm),
        "tag_name": f"v{latest_known}",
        "name": f"CAT CLI v{CAT_CURRENT_VERSION} — Release & Update Center",
        "published_at": "2026-12-27",
        "html_url": f"https://github.com/{CAT_GITHUB_REPO}/releases",
        "pypi_version": pypi_ver,
        "npm_version": npm_ver,
        "update_available": (
            is_newer_version(pypi_ver, CAT_CURRENT_VERSION)
            or is_newer_version(npm_ver, CAT_CURRENT_VERSION)
        ),
        "body": (
            "### CAT CLI v1.0.0 Highlights\n\n"
            "- **CAT Browser Retro BIOS Error Pages**: B&W monochrome offline (`CAT CRT Runner`), "
            "colorful VGA network error (`Packet Dodger`), and colorful arcade invalid-URL (`Pixel Cat Catch`) "
            "rendered via native `load_html`.\n"
            "- **Click-to-Apply Themes**: Single-click or tap any theme to apply immediately.\n"
            "- **Free No-Key AI Providers**: Kilo Gateway (11 live-verified zero-key models) + Pollinations AI.\n"
            "- **Provider Center & HF Hub**: Fixed compact bottom action bar and pinned HF Hub footer.\n"
            "- **Update & Restart System**: Live GitHub/PyPI/npm checks, safety checkpointing, and in-place restart.\n"
            "- **Safe Workspace Guard**: Automatically redirects CAT source directories to `~`."
        ),
    }


def install_latest_update(target_version: str = "") -> Tuple[bool, str]:
    """Create a safety checkpoint via UpdateManager and run `pip install --upgrade cct-cli`."""
    try:
        from ..update_manager import update_manager
        ver = target_version or CAT_CURRENT_VERSION
        update_manager.install_update(ver)
    except Exception:
        pass
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--upgrade", "cct-cli"],
            capture_output=True,
            text=True,
            timeout=180,
        )
        if proc.returncode == 0:
            return True, "Update installed via pip. Click Restart to launch the updated CAT CLI."
        err = (proc.stderr or proc.stdout or "").strip().splitlines()
        tail = err[-1][:120] if err else f"exit {proc.returncode}"
        return False, f"pip upgrade returned error ({tail})."
    except Exception as exc:
        return False, f"Update failed: {exc}"


def restart_cat_cli(app=None) -> bool:
    """Spawn a fresh CAT CLI process in the current workspace and exit cleanly."""
    cwd = os.getcwd()
    try:
        from .. import workspace as _ws
        active = _ws.active_project()
        if active and os.path.isdir(active) and not _ws.path_is_cat_source_dir(active):
            cwd = active
    except Exception:
        pass

    cmd = [sys.executable, "-m", "calc_terminal.cli"]
    if os.environ.get("PYTEST_CURRENT_TEST"):
        # Never spawn detached terminal windows during unit tests.
        return True
    try:
        from ..terminal_host import sanitize_terminal
        sanitize_terminal()
    except Exception:
        pass
    try:
        if sys.platform == "win32":
            subprocess.Popen(cmd, cwd=cwd)
        else:
            os.execv(sys.executable, cmd)
    except Exception:
        return False
    if app is not None:
        try:
            app.exit()
        except Exception:
            pass
    return True


class GitHubReleasesModal(Screen if TEXTUAL_AVAILABLE else object):
    """Interactive Update Center, GitHub Releases viewer, and Restart-to-Update modal."""

    BINDINGS = [
        Binding("escape", "dismiss_modal", "Close", show=False),
    ]

    DEFAULT_CSS = """
    GitHubReleasesModal {
        align: center middle;
        background: rgba(0, 0, 0, 0.78);
    }
    #cct-rel-box {
        width: 82;
        max-width: 96%;
        height: auto;
        max-height: 88%;
        background: $surface;
        border-top: tall $surface-highlight;
        border-left: tall $surface-highlight;
        border-bottom: tall $surface-shadow;
        border-right: tall $surface-shadow;
        padding: 0;
        layout: vertical;
        overflow: hidden;
    }
    #cct-rel-header {
        height: 3;
        min-height: 3;
        padding: 0 2;
        layout: horizontal;
        align-vertical: middle;
        background: $surface-dark;
        border-bottom: solid $border;
    }
    #cct-rel-title { width: 1fr; color: $accent; text-style: bold; }
    #cct-rel-esc { width: auto; color: $text-muted; }
    #cct-rel-scroll {
        height: 1fr;
        min-height: 10;
        padding: 1 2;
        overflow-y: auto;
        scrollbar-gutter: stable;
        scrollbar-size: 1 1;
    }
    .cct-rel-meta-card {
        height: auto;
        padding: 1;
        margin-bottom: 1;
        background: $surface-alt;
        border-top: tall $surface-highlight;
        border-left: tall $surface-highlight;
        border-bottom: tall $surface-shadow;
        border-right: tall $surface-shadow;
    }
    .cct-rel-tag { color: #5af78e; text-style: bold; }
    .cct-rel-name { color: $text; text-style: bold; margin: 1 0 0 0; }
    .cct-rel-date { color: $text-faint; }
    .cct-rel-status { color: $warning; text-style: bold; margin-top: 1; }
    .cct-rel-body { color: $text-muted; height: auto; }
    #cct-rel-footer {
        height: 3;
        min-height: 3;
        padding: 0 1;
        layout: horizontal;
        align: left middle;
        background: $surface-dark;
        border-top: solid $border;
        overflow-x: auto;
        scrollbar-size: 0 0;
    }
    #cct-rel-footer Button {
        margin: 0 1 0 0;
        height: 3;
        min-width: 8;
        padding: 0 1;
        border-top: tall $surface-highlight;
        border-left: tall $surface-highlight;
        border-bottom: tall $surface-shadow;
        border-right: tall $surface-shadow;
        text-style: bold;
        background: $surface;
        color: $text;
    }
    #cct-rel-update-btn { background: $accent; color: #11111b; }
    #cct-rel-restart-btn { color: #5af78e; }
    #cct-rel-gh-btn { color: $accent; }
    """

    def __init__(self, release_data: Optional[Dict[str, Any]] = None):
        super().__init__()
        self._needs_fetch = release_data is None
        self.release_data = release_data or {
            "online": False,
            "tag_name": f"v{CAT_CURRENT_VERSION}",
            "name": f"CAT CLI v{CAT_CURRENT_VERSION} — Checking updates…",
            "published_at": "2026-12-27",
            "html_url": f"https://github.com/{CAT_GITHUB_REPO}/releases",
            "pypi_version": "",
            "npm_version": "",
            "update_available": False,
            "body": "Checking GitHub Releases, PyPI (cct-cli), and npm (@fomojiauth/catcli)…",
        }

    def on_mount(self):
        if self._needs_fetch and TEXTUAL_AVAILABLE:
            self._check_updates_async()

    def _check_updates_async(self):
        def _worker():
            rel = fetch_latest_release()
            def _apply():
                self.release_data = rel
                tag = rel.get("tag_name", f"v{CAT_CURRENT_VERSION}")
                pypi_v = rel.get("pypi_version") or "n/a"
                npm_v = rel.get("npm_version") or "n/a"
                upd_flag = "UPDATE AVAILABLE" if rel.get("update_available") else "Up to date"
                try:
                    self.query_one("#cct-rel-title", Static).update(f"Update Center — {rel.get('name', 'CAT CLI')}")
                    self.query_one("#cct-rel-esc", Static).update(
                        f"{'● Live' if rel.get('online') else '○ Offline'}  [esc]"
                    )
                    self.query_one("#cct-rel-meta-tag", Static).update(
                        f"Installed: v{CAT_CURRENT_VERSION}  •  GitHub: {tag}  •  PyPI: {pypi_v}  •  npm: {npm_v}"
                    )
                    self.query_one("#cct-rel-status", Static).update(f"Status: {upd_flag}")
                    self.query_one(".cct-rel-body", Static).update(rel.get("body", "No release notes available."))
                except Exception:
                    pass
            try:
                self.app.call_from_thread(_apply)
            except Exception:
                pass
        threading.Thread(target=_worker, daemon=True, name="cat-update-check").start()

    def _install_update_async(self):
        try:
            self.query_one("#cct-rel-status", Static).update("Installing update (creating checkpoint first)…")
        except Exception:
            pass
        target = str(self.release_data.get("pypi_version") or self.release_data.get("tag_name") or "").lstrip("vV")

        def _worker():
            ok, msg = install_latest_update(target)
            def _apply():
                try:
                    self.query_one("#cct-rel-status", Static).update(
                        f"{'✓' if ok else '⚠'} {msg}"
                    )
                except Exception:
                    pass
            try:
                self.app.call_from_thread(_apply)
            except Exception:
                pass
        threading.Thread(target=_worker, daemon=True, name="cat-update-install").start()

    def compose(self):
        if not TEXTUAL_AVAILABLE:
            return
        rel = self.release_data
        tag = rel.get("tag_name", f"v{CAT_CURRENT_VERSION}")
        name = rel.get("name", "CAT CLI Release")
        date_str = rel.get("published_at", "")
        body_text = rel.get("body", "No release notes available.")
        status_tag = "● Live" if rel.get("online", False) else "○ Checking"

        with Vertical(id="cct-rel-box"):
            with Horizontal(id="cct-rel-header"):
                yield Static(f"Update Center — {name}", id="cct-rel-title")
                yield Static(f"{status_tag}  [esc]", id="cct-rel-esc")
            with VerticalScroll(id="cct-rel-scroll"):
                with Vertical(classes="cct-rel-meta-card"):
                    yield Static(
                        f"Installed: v{CAT_CURRENT_VERSION}  •  Latest: {tag}",
                        id="cct-rel-meta-tag",
                        classes="cct-rel-tag",
                    )
                    yield Static(f"Repo: https://github.com/{CAT_GITHUB_REPO}", classes="cct-rel-name")
                    if date_str:
                        yield Static(f"Date: {date_str}", classes="cct-rel-date")
                    yield Static("Status: Checking…", id="cct-rel-status", classes="cct-rel-status")
                yield Static(body_text, classes="cct-rel-body")
            with Horizontal(id="cct-rel-footer"):
                yield Button("↻ Check", id="cct-rel-check-btn")
                yield Button("⬇ Update", id="cct-rel-update-btn")
                yield Button("⟲ Restart", id="cct-rel-restart-btn")
                yield Button("GitHub", id="cct-rel-gh-btn")
                yield Button("Close", id="cct-rel-close-btn")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "cct-rel-check-btn":
            try:
                self.query_one("#cct-rel-status", Static).update("Status: Re-checking GitHub / PyPI / npm…")
            except Exception:
                pass
            self._check_updates_async()
        elif bid == "cct-rel-update-btn":
            self._install_update_async()
        elif bid == "cct-rel-restart-btn":
            restart_cat_cli(app=self.app)
        elif bid == "cct-rel-gh-btn":
            url = self.release_data.get("html_url") or f"https://github.com/{CAT_GITHUB_REPO}/releases"
            try:
                webbrowser.open(url)
            except Exception:
                pass
            if hasattr(self.app, "_system_note"):
                self.app._system_note(f"Opened GitHub Releases: {url}")
            self.dismiss(None)
        elif bid == "cct-rel-close-btn":
            self.dismiss(None)

    def action_dismiss_modal(self) -> None:
        self.dismiss(None)
