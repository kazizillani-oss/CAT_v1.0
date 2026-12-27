"""
CAT UI — releases_modal.py: Update Center, GitHub Push Watcher & Restart-to-Update.

Features:
- Checks live updates from:
  * GitHub repo commits (`kazizillani-oss/CAT_v1.0/commits?per_page=1`)
  * GitHub latest release (`kazizillani-oss/CAT_v1.0/releases/latest`)
  * PyPI (`cct-cli`) & npm (`@fomojiauth/catcli`)
- Detects newly pushed commits and surfaces `UpdateAvailableModal` popup in CAT CLI.
- `/check`: checks immediately and shows status + opens popup if an update arrived.
- `/update`: creates a safety checkpoint, updates BOTH CAT CLI (pip + synced runtime)
  and CAT Browser (`install_browser_as_app()` rebuilding `CATBrowser.exe`).
- `/restart`: cleanly restarts BOTH CAT CLI and any running CAT Browser process.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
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
CAT_COMMITS_API_URL = f"https://api.github.com/repos/{CAT_GITHUB_REPO}/commits?per_page=1"
CAT_PYPI_JSON_URL = "https://pypi.org/pypi/cct-cli/json"
CAT_NPM_LATEST_URL = "https://registry.npmjs.org/@fomojiauth/catcli/latest"
CAT_CURRENT_VERSION = _APP_VERSION

_STATE_DIR = os.path.join(os.path.expanduser("~"), ".cat_updates")
_SEEN_COMMIT_PATH = os.path.join(_STATE_DIR, "last_seen_commit.txt")
_DISMISSED_COMMIT_PATH = os.path.join(_STATE_DIR, "dismissed_commit.txt")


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


def _read_text(path: str) -> str:
    try:
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                return f.read().strip()
    except OSError:
        pass
    return ""


def _write_text(path: str, text: str) -> None:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(str(text or "").strip())
    except OSError:
        pass


def get_last_seen_commit() -> str:
    return _read_text(_SEEN_COMMIT_PATH)


def set_last_seen_commit(sha: str) -> None:
    if sha:
        _write_text(_SEEN_COMMIT_PATH, sha.strip())


def get_dismissed_commit() -> str:
    return _read_text(_DISMISSED_COMMIT_PATH)


def set_dismissed_commit(sha: str) -> None:
    if sha:
        _write_text(_DISMISSED_COMMIT_PATH, sha.strip())


def _fetch_json(url: str, timeout: float = 4.0) -> Any:
    headers = {
        "User-Agent": f"CAT-CLI/{CAT_CURRENT_VERSION} (update-checker)",
        "Accept": "application/vnd.github+json",
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        pass
    return None


def fetch_latest_repo_commit(timeout: float = 4.0) -> Optional[Dict[str, str]]:
    """Fetch the latest commit pushed to `kazizillani-oss/CAT_v1.0`."""
    data = _fetch_json(CAT_COMMITS_API_URL, timeout=timeout)
    if not isinstance(data, list) or not data:
        return None
    item = data[0] if isinstance(data[0], dict) else None
    if not item or not item.get("sha"):
        return None
    commit = item.get("commit") or {}
    author = commit.get("author") or {}
    msg = str(commit.get("message") or "").strip().splitlines()
    sha = str(item["sha"]).strip()
    return {
        "sha": sha,
        "short_sha": sha[:10],
        "message": msg[0][:120] if msg else "New commit pushed",
        "author": str(author.get("name") or "maintainer"),
        "date": str(author.get("date") or "")[:19].replace("T", " "),
        "html_url": str(item.get("html_url") or f"https://github.com/{CAT_GITHUB_REPO}/commits"),
    }


def fetch_latest_release(timeout: float = 3.5) -> Dict[str, Any]:
    """Fetch latest GitHub release + latest pushed commit + PyPI/npm versions."""
    gh = _fetch_json(CAT_RELEASES_API_URL, timeout=timeout)
    if not isinstance(gh, dict):
        gh = None
    commit = fetch_latest_repo_commit(timeout=timeout)
    pypi = _fetch_json(CAT_PYPI_JSON_URL, timeout=timeout)
    if not isinstance(pypi, dict):
        pypi = None
    npm = _fetch_json(CAT_NPM_LATEST_URL, timeout=timeout)
    if not isinstance(npm, dict):
        npm = None

    pypi_ver = str(((pypi or {}).get("info") or {}).get("version") or "").strip()
    npm_ver = str((npm or {}).get("version") or "").strip()

    seen_sha = get_last_seen_commit()
    latest_sha = str((commit or {}).get("sha") or "")
    commit_update = bool(latest_sha and latest_sha != seen_sha)
    # Seed baseline on very first offline-to-online run? No — treat a brand new
    # pushed commit as available only when seen_sha is set and differs, OR expose
    # latest_commit clearly in /check! Wait: if seen_sha is empty, record first
    # seen commit ONLY during silent background boot? Better: expose `is_new_push`.
    is_new_push = bool(latest_sha and seen_sha and latest_sha != seen_sha)

    tag = str((gh or {}).get("tag_name") or f"v{pypi_ver or npm_ver or CAT_CURRENT_VERSION}")
    clean_tag = tag.lstrip("vV")
    ver_update = (
        is_newer_version(clean_tag, CAT_CURRENT_VERSION)
        or is_newer_version(pypi_ver, CAT_CURRENT_VERSION)
        or is_newer_version(npm_ver, CAT_CURRENT_VERSION)
    )
    online = bool(gh or commit or pypi or npm)
    update_available = bool(ver_update or is_new_push)

    body_lines = []
    if commit:
        body_lines.append(
            f"**Latest repo push (`{commit['short_sha']}`)**: {commit['message']}  \n"
            f"*by {commit['author']} on {commit['date']} UTC*"
        )
    if gh and gh.get("body"):
        body_lines.append(str(gh["body"]))
    elif not body_lines:
        body_lines.append(
            "### CAT CLI v1.0.0 Highlights\n\n"
            "- **CAT Browser Retro BIOS Error Pages**: B&W monochrome offline (`CAT CRT Runner`), "
            "colorful VGA network (`Packet Dodger`), and colorful arcade invalid-URL (`Pixel Cat Catch`).\n"
            "- **Click-to-Apply Themes**: Single-click or tap any theme immediately.\n"
            "- **Free No-Key AI Providers**: Kilo Gateway (11 verified free models) + Pollinations AI.\n"
            "- **Update & Restart System**: Live GitHub push popup, `/check`, `/update` (CLI + Browser), `/restart` (CLI + Browser)."
        )

    return {
        "online": online,
        "tag_name": tag,
        "name": (gh or {}).get("name") or f"CAT CLI v{CAT_CURRENT_VERSION} — Update Center",
        "published_at": str((gh or {}).get("published_at") or (commit or {}).get("date") or "2026-12-27")[:10],
        "html_url": (gh or {}).get("html_url") or (commit or {}).get("html_url") or f"https://github.com/{CAT_GITHUB_REPO}/releases",
        "pypi_version": pypi_ver,
        "npm_version": npm_ver,
        "latest_commit": commit,
        "commit_update": commit_update,
        "is_new_push": is_new_push,
        "version_update": ver_update,
        "update_available": update_available,
        "body": "\n\n".join(body_lines),
    }


def _sync_dir_python_files(src_pkg: Path, dst_pkg: Path) -> int:
    """Mirror `calc_terminal` runtime files from *src_pkg* to *dst_pkg* cleanly."""
    if not src_pkg.is_dir():
        return 0
    copied = 0
    skip_parts = {"__pycache__", ".pytest_cache", ".git"}
    for root, dirs, files in os.walk(src_pkg):
        dirs[:] = [d for d in dirs if d not in skip_parts]
        rel = Path(root).relative_to(src_pkg)
        target_dir = dst_pkg / rel
        target_dir.mkdir(parents=True, exist_ok=True)
        for fn in files:
            if fn.endswith((".pyc", ".pyo", ".sqlite-shm", ".sqlite-wal")):
                continue
            s = Path(root) / fn
            d = target_dir / fn
            try:
                if (not d.exists()) or (s.stat().st_size != d.stat().st_size) or (s.stat().st_mtime > d.stat().st_mtime + 0.5):
                    shutil.copy2(s, d)
                    copied += 1
            except OSError:
                continue
    return copied


def install_latest_update(target_version: str = "", *, include_browser: bool = True, latest_sha: str = "") -> Tuple[bool, str]:
    """Safely update BOTH CAT CLI (pip + synced runtime) and CAT Browser (`CATBrowser.exe`)."""
    try:
        from ..update_manager import update_manager
        update_manager.install_update(target_version or CAT_CURRENT_VERSION)
    except Exception:
        pass

    notes = []
    cli_ok = False
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--upgrade", "cct-cli"],
            capture_output=True,
            text=True,
            timeout=180,
        )
        if proc.returncode == 0:
            cli_ok = True
            notes.append("CAT CLI updated via pip")
        else:
            err = (proc.stderr or proc.stdout or "").strip().splitlines()
            tail = err[-1][:100] if err else f"exit {proc.returncode}"
            notes.append(f"pip error: {tail}")
    except Exception as exc:
        notes.append(f"pip error: {exc}")

    # Mirror updated calc_terminal into %LOCALAPPDATA%\Programs\CAT\lib\calc_terminal on Windows
    try:
        import calc_terminal as _ct
        src_pkg = Path(_ct.__file__).resolve().parent
        if sys.platform == "win32":
            local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
            synced_pkg = Path(local_app) / "Programs" / "CAT" / "lib" / "calc_terminal"
            if synced_pkg.parent.exists() and synced_pkg.resolve() != src_pkg.resolve():
                n = _sync_dir_python_files(src_pkg, synced_pkg)
                if n:
                    notes.append(f"synced {n} runtime file(s)")
    except Exception:
        pass

    browser_ok = True
    if include_browser:
        try:
            from ..browser_gui.wry_browser import install_browser_as_app
            ok_b, msg_b = install_browser_as_app()
            browser_ok = bool(ok_b)
            notes.append("CAT Browser updated" if ok_b else f"browser: {msg_b[:80]}")
        except Exception as exc:
            browser_ok = False
            notes.append(f"browser update skipped: {exc}")

    if latest_sha and (cli_ok or browser_ok):
        set_last_seen_commit(latest_sha)

    return bool(cli_ok or browser_ok), " · ".join(notes) or "Update completed."


def _is_cat_browser_running() -> bool:
    try:
        if sys.platform == "win32":
            r = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq CATBrowser.exe", "/NH"],
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return "catbrowser.exe" in (r.stdout or "").lower()
        r = subprocess.run(["pgrep", "-f", "calc_terminal.browser_gui"], capture_output=True, timeout=5)
        return r.returncode == 0
    except Exception:
        return False


_RESTART_REQUEST: Optional[Dict[str, Any]] = None


def consume_restart_request() -> Optional[Dict[str, Any]]:
    """Pop the pending restart request (handled cleanly after Textual exits)."""
    global _RESTART_REQUEST
    req = _RESTART_REQUEST
    _RESTART_REQUEST = None
    return req


def _restart_cat_browser_if_running() -> bool:
    """Gracefully close and relaunch CAT Browser if it is currently running."""
    if not _is_cat_browser_running():
        return False
    try:
        if sys.platform == "win32":
            # Graceful close first so WebView2 releases profile locks cleanly.
            subprocess.run(
                ["taskkill", "/IM", "CATBrowser.exe", "/T"],
                capture_output=True,
                timeout=6,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            for _ in range(10):
                if not _is_cat_browser_running():
                    break
                time.sleep(0.12)
            if _is_cat_browser_running():
                subprocess.run(
                    ["taskkill", "/IM", "CATBrowser.exe", "/T", "/F"],
                    capture_output=True,
                    timeout=6,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                time.sleep(0.25)
            exe = os.path.join(
                os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local"),
                "Programs",
                "CAT",
                "CATBrowser.exe",
            )
            if os.path.isfile(exe):
                flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                subprocess.Popen(
                    [exe],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=flags,
                    close_fds=True,
                )
                return True
        else:
            subprocess.run(["pkill", "-TERM", "-f", "calc_terminal.browser_gui"], capture_output=True, timeout=5)
            time.sleep(0.4)
            subprocess.Popen(
                [sys.executable, "-m", "calc_terminal.browser_gui"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return True
    except Exception:
        pass
    return False


def restart_cat_cli(app=None, *, restart_browser: bool = True) -> bool:
    """Schedule a clean in-place restart of CAT CLI (and CAT Browser if running).

    Instead of spawning a competing process while Textual still owns CONIN$/CONOUT$,
    records the restart target and asks `app.exit()` to tear down cleanly first.
    `cli._launch_cat_terminal()` then performs the actual browser restart and
    synchronous CLI relaunch in the exact same terminal tab.
    """
    global _RESTART_REQUEST
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return True

    cwd = os.path.abspath(os.path.expanduser("~"))
    try:
        from .. import workspace as _ws
        active = _ws.active_project()
        if active and os.path.isdir(active) and not _ws.path_is_cat_source_dir(active):
            cwd = active
    except Exception:
        pass

    if app is not None:
        _RESTART_REQUEST = {"cwd": cwd, "restart_browser": bool(restart_browser)}
        try:
            app.exit()
        except Exception:
            pass
        return True

    # Direct invocation outside a running Textual App
    if restart_browser:
        _restart_cat_browser_if_running()
    cmd = [sys.executable, "-m", "calc_terminal.cli"]
    env = os.environ.copy()
    if sys.platform == "win32":
        lib_dir = os.path.join(
            os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local"),
            "Programs",
            "CAT",
            "lib",
        )
        if os.path.isdir(os.path.join(lib_dir, "calc_terminal")):
            env["PYTHONPATH"] = lib_dir + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    try:
        from ..terminal_host import sanitize_terminal
        sanitize_terminal()
    except Exception:
        pass
    try:
        if sys.platform == "win32":
            return subprocess.call(cmd, cwd=cwd, env=env) == 0
        os.execve(sys.executable, cmd, env)
    except Exception:
        return False
    return True


class UpdateAvailableModal(Screen if TEXTUAL_AVAILABLE else object):
    """Popup notification when a new commit is pushed to CAT's GitHub repo or a newer release arrives."""

    BINDINGS = [
        Binding("escape", "dismiss_later", "Later", show=False),
    ]

    DEFAULT_CSS = """
    UpdateAvailableModal {
        align: center middle;
        background: rgba(0, 0, 0, 0.78);
    }
    #cct-upd-box {
        width: 72;
        max-width: 96%;
        height: auto;
        max-height: 82%;
        background: $surface;
        border-top: tall $accent;
        border-left: tall $accent;
        border-bottom: tall $surface-shadow;
        border-right: tall $surface-shadow;
        padding: 1 2;
        layout: vertical;
    }
    #cct-upd-title { color: $accent; text-style: bold; margin-bottom: 1; }
    #cct-upd-detail { color: $text; margin-bottom: 1; }
    #cct-upd-status { color: $warning; text-style: bold; margin-bottom: 1; }
    #cct-upd-actions {
        height: 3;
        min-height: 3;
        layout: horizontal;
        align: left middle;
        overflow-x: auto;
        scrollbar-size: 0 0;
    }
    #cct-upd-actions Button {
        width: auto;
        margin: 0 1 0 0;
        height: 3;
        min-height: 3;
        min-width: 10;
        padding: 0 1;
        border-top: tall $surface-highlight;
        border-left: tall $surface-highlight;
        border-bottom: tall $surface-shadow;
        border-right: tall $surface-shadow;
        text-style: bold;
        content-align: center middle;
    }
    #cct-upd-install-btn { background: $accent; color: #11111b; }
    #cct-upd-restart-btn { color: #5af78e; }
    """

    def __init__(self, status: Optional[Dict[str, Any]] = None):
        super().__init__()
        self.status = status or {}

    def compose(self):
        if not TEXTUAL_AVAILABLE:
            return
        cm = self.status.get("latest_commit") or {}
        pypi_v = self.status.get("pypi_version") or "n/a"
        npm_v = self.status.get("npm_version") or "n/a"
        detail_lines = [
            f"Installed: v{CAT_CURRENT_VERSION}  •  PyPI: {pypi_v}  •  npm: {npm_v}",
        ]
        if cm:
            detail_lines.append(
                f"Latest Push ({cm.get('short_sha', '')}): {cm.get('message', '')}\n"
                f"Author: {cm.get('author', '')}  •  Date: {cm.get('date', '')}"
            )
        with Vertical(id="cct-upd-box"):
            yield Static("New CAT CLI / Browser Update Available", id="cct-upd-title")
            yield Static("\n".join(detail_lines), id="cct-upd-detail")
            yield Static("Choose Update to upgrade both CAT CLI & CAT Browser.", id="cct-upd-status")
            with Horizontal(id="cct-upd-actions"):
                yield Button("⬇ Update Now", id="cct-upd-install-btn")
                yield Button("⟲ Update & Restart", id="cct-upd-restart-btn")
                yield Button("Later", id="cct-upd-later-btn")

    def _run_install(self, *, restart_after: bool):
        try:
            self.query_one("#cct-upd-status", Static).update("Updating CAT CLI & CAT Browser…")
        except Exception:
            pass
        cm = self.status.get("latest_commit") or {}
        sha = str(cm.get("sha") or "")
        ver = str(self.status.get("pypi_version") or self.status.get("tag_name") or "").lstrip("vV")

        def _worker():
            ok, msg = install_latest_update(ver, include_browser=True, latest_sha=sha)
            def _apply():
                try:
                    self.query_one("#cct-upd-status", Static).update(f"{'✓' if ok else '⚠'} {msg}")
                except Exception:
                    pass
                if ok and restart_after:
                    restart_cat_cli(app=self.app, restart_browser=True)
            try:
                self.app.call_from_thread(_apply)
            except Exception:
                pass
        threading.Thread(target=_worker, daemon=True, name="cat-popup-update").start()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "cct-upd-install-btn":
            self._run_install(restart_after=False)
        elif bid == "cct-upd-restart-btn":
            self._run_install(restart_after=True)
        elif bid == "cct-upd-later-btn":
            self.action_dismiss_later()

    def action_dismiss_later(self) -> None:
        cm = self.status.get("latest_commit") or {}
        if cm.get("sha"):
            set_dismissed_commit(str(cm["sha"]))
        self.dismiss(None)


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
        height: 4;
        min-height: 4;
        padding: 0 1;
        layout: horizontal;
        align: left middle;
        background: $surface-dark;
        border-top: solid $border;
        overflow-x: auto;
        scrollbar-size: 0 0;
    }
    #cct-rel-footer Button {
        width: auto;
        margin: 0 1 0 0;
        height: 3;
        min-height: 3;
        min-width: 9;
        padding: 0 1;
        border-top: tall $surface-highlight;
        border-left: tall $surface-highlight;
        border-bottom: tall $surface-shadow;
        border-right: tall $surface-shadow;
        text-style: bold;
        background: $surface;
        color: $text;
        content-align: center middle;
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
            "body": "Checking GitHub commits/releases, PyPI (cct-cli), and npm (@fomojiauth/catcli)…",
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
                cm = rel.get("latest_commit") or {}
                sha_s = f" • Push: {cm['short_sha']}" if cm.get("short_sha") else ""
                upd_flag = "UPDATE AVAILABLE" if rel.get("update_available") else "Up to date"
                try:
                    self.query_one("#cct-rel-title", Static).update(f"Update Center — {rel.get('name', 'CAT CLI')}")
                    self.query_one("#cct-rel-esc", Static).update(
                        f"{'● Live' if rel.get('online') else '○ Offline'}  [esc]"
                    )
                    self.query_one("#cct-rel-meta-tag", Static).update(
                        f"Installed: v{CAT_CURRENT_VERSION}  •  GitHub: {tag}{sha_s}  •  PyPI: {pypi_v}  •  npm: {npm_v}"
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
            self.query_one("#cct-rel-status", Static).update("Updating CAT CLI & CAT Browser (creating checkpoint)…")
        except Exception:
            pass
        cm = self.release_data.get("latest_commit") or {}
        sha = str(cm.get("sha") or "")
        target = str(self.release_data.get("pypi_version") or self.release_data.get("tag_name") or "").lstrip("vV")

        def _worker():
            ok, msg = install_latest_update(target, include_browser=True, latest_sha=sha)
            def _apply():
                try:
                    self.query_one("#cct-rel-status", Static).update(f"{'✓' if ok else '⚠'} {msg}")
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
            restart_cat_cli(app=self.app, restart_browser=True)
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
