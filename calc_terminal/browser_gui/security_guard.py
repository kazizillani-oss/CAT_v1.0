"""Security lockdown, URL filtering, ProcessFailed recovery, and cookie vault for CAT Browser."""

from __future__ import annotations

import html
import json
import logging
import os
import re
import secrets
import stat
import time
import urllib.parse
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("cat_browser.security")

ALLOWED_SCHEMES = frozenset({"http", "https", "cat"})
BLOCKED_SCHEMES = frozenset({
    "devtools",
    "view-source",
    "chrome",
    "chrome-extension",
    "edge",
    "file",
    "javascript",
    "data",
    "ftp",
    "about",
})
BLOCKED_DEBUG_PORTS = frozenset({9222})
BLOCKED_INTERNAL_PREFIXES = (
    "/internal/debug",
    "/internal/raw-tokens",
)
_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")

# Injected before any page script via wryview initialization_script.
# Strictly contains NO secrets, API keys, or auth tokens.
LOCKDOWN_INIT_SCRIPT = r"""
(function () {
  if (window.__catLockdownInstalled) return;
  window.__catLockdownInstalled = true;

  // 1. Disable default context menu & DevTools / View-Source shortcuts.
  window.addEventListener("contextmenu", function (e) {
    if (!e.target || e.target.tagName === undefined) return;
    e.preventDefault();
  }, { capture: true });

  window.addEventListener("keydown", function (e) {
    var k = (e.key || "").toUpperCase();
    var mod = e.ctrlKey || e.metaKey;
    var block =
      k === "F12" ||
      (mod && e.shiftKey && (k === "I" || k === "J" || k === "C" || k === "K" || k === "S")) ||
      (mod && e.altKey && k === "I") ||
      (mod && !e.shiftKey && !e.altKey && (k === "U" || k === "S" || k === "P"));
    if (block) {
      e.preventDefault();
      e.stopImmediatePropagation();
      return false;
    }
  }, { capture: true });

  // 2. Pause offscreen rAF loops and CSS animations when hidden (cuts idle CPU/RAM
  //    on heavy interactive pages such as catx.vercel.app 3D ASCII Lab & tickers).
  var origRAF = window.requestAnimationFrame ? window.requestAnimationFrame.bind(window) : null;
  var catPaused = Boolean(document.hidden);
  var pendingRAF = [];

  function flushPendingRAF() {
    if (catPaused || !origRAF) return;
    var batch = pendingRAF.splice(0, pendingRAF.length);
    for (var i = 0; i < batch.length; i++) {
      try { origRAF(batch[i]); } catch (_) {}
    }
  }

  function applyPauseState(paused) {
    catPaused = Boolean(paused);
    var styleId = "__cat_anim_pause__";
    var existing = document.getElementById(styleId);
    if (catPaused) {
      if (!existing && document.head) {
        var st = document.createElement("style");
        st.id = styleId;
        st.textContent = "*,*::before,*::after{animation-play-state:paused!important;transition-duration:0s!important;}";
        document.head.appendChild(st);
      }
    } else {
      if (existing) existing.remove();
      flushPendingRAF();
    }
  }

  if (origRAF) {
    window.requestAnimationFrame = function (cb) {
      if (catPaused || document.hidden) {
        pendingRAF.push(cb);
        return pendingRAF.length;
      }
      return origRAF(cb);
    };
  }

  window.__catPauseAnimations = applyPauseState;
  document.addEventListener("visibilitychange", function () {
    applyPauseState(document.hidden);
  }, { passive: true });
})();
"""


def is_url_allowed(raw_url: str) -> bool:
    """Strictly allow only http, https, and cat URLs while blocking inspection/debug targets.

    WebView2 internally rewrites custom scheme `cat://localhost/...` to
    `http://cat.localhost/...`, which is permitted under `http`/`https`.
    """
    if not isinstance(raw_url, str):
        return False
    url = raw_url.strip()
    if not url or _CONTROL_RE.search(url):
        return False
    if "\\" in url.split("?", 1)[0].split("#", 1)[0]:
        return False

    lower = url.lower()
    if lower.startswith("about:debugging"):
        return False

    parts = urllib.parse.urlsplit(url)
    scheme = (parts.scheme or "").lower()
    if not scheme or scheme in BLOCKED_SCHEMES or scheme not in ALLOWED_SCHEMES:
        return False

    if scheme == "cat":
        host = (parts.hostname or "").lower()
        if host not in ("", "localhost"):
            return False
    else:
        host = (parts.hostname or "").lower()
        if not host:
            return False

    try:
        port = parts.port
    except ValueError:
        return False
    if port in BLOCKED_DEBUG_PORTS and host in _LOOPBACK_HOSTS:
        return False

    norm_path = urllib.parse.unquote(parts.path or "").lower()
    while "//" in norm_path:
        norm_path = norm_path.replace("//", "/")
    for prefix in BLOCKED_INTERNAL_PREFIXES:
        if norm_path == prefix or norm_path.startswith(prefix + "/"):
            return False

    return True


def get_fomoji_origin() -> str:
    """Return the normalized origin (scheme://host[:port]) for the local Fomoji server."""
    raw = os.environ.get("FOMOJI_URL", "http://localhost:3000").strip().rstrip("/")
    parts = urllib.parse.urlsplit(raw if "://" in raw else "http://" + raw)
    scheme = (parts.scheme or "http").lower()
    netloc = parts.netloc or "localhost:3000"
    return f"{scheme}://{netloc}"


def is_fomoji_url(raw_url: str) -> bool:
    """Return True if *raw_url* targets the CAT-exclusive Fomoji enclave."""
    if not isinstance(raw_url, str):
        return False
    s = raw_url.strip()
    if not s:
        return False
    low = s.lower()
    if low == "fomoji" or low.startswith("fomoji://") or low.startswith("fomoji/"):
        return True
    try:
        parts = urllib.parse.urlsplit(s)
        f_parts = urllib.parse.urlsplit(get_fomoji_origin())
        host = (parts.hostname or "").lower()
        port = parts.port or (443 if parts.scheme.lower() == "https" else 80)
        f_host = (f_parts.hostname or "localhost").lower()
        f_port = f_parts.port or (443 if f_parts.scheme.lower() == "https" else 80)
    except ValueError:
        return False
    if port == f_port and (host == f_host or (host in _LOOPBACK_HOSTS and f_host in _LOOPBACK_HOSTS)):
        return True
    return False


def format_display_url(raw_url: str) -> str:
    """Mask Fomoji localhost URLs strictly as `FOMOJI` in address bar & UI."""
    s = (raw_url or "").strip()
    if not s or s.lower() == "cat://localhost/newtab.html":
        return ""
    if is_fomoji_url(s):
        return "FOMOJI"
    return s


def mask_fomoji_text(text: str) -> str:
    """Replace any leaked localhost Fomoji URL/host in titles or labels with `FOMOJI`."""
    s = str(text or "")
    if not s:
        return s
    f_parts = urllib.parse.urlsplit(get_fomoji_origin())
    f_port = f_parts.port or 3000
    pattern = re.compile(
        rf"https?://(?:localhost|127\.0\.0\.1|\[::1\]):{f_port}(?:/[^\s\"'<>]*)?",
        re.IGNORECASE,
    )
    out = pattern.sub("FOMOJI", s)
    host_pat = re.compile(rf"\b(?:localhost|127\.0\.0\.1):{f_port}\b", re.IGNORECASE)
    return host_pat.sub("FOMOJI", out)


def _enclave_secret_path() -> Path:
    data_dir = os.environ.get("FOMOJI_DATA_DIR", "").strip()
    base = Path(data_dir) if data_dir else (Path.home() / ".fomoji" / "data")
    return base / "enclave.secret"


def load_fomoji_enclave_secret(*, create: bool = True) -> str:
    """Load (or create 0600) the 256-bit CAT Browser <-> Fomoji enclave secret.

    Kept strictly in Python memory; never embedded in frontend HTML/JS or URLs.
    """
    env_sec = os.environ.get("CAT_ENCLAVE_SECRET", "").strip()
    if len(env_sec) >= 32:
        return env_sec
    path = _enclave_secret_path()
    try:
        if path.is_file():
            val = path.read_text(encoding="utf-8").strip()
            if len(val) >= 32:
                return val
    except OSError:
        pass
    if not create:
        return ""
    val = secrets.token_hex(32)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(val, encoding="utf-8")
        try:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
    except OSError:
        pass
    return val


def fomoji_enclave_headers() -> Dict[str, str]:
    """Return per-install cryptographic proof headers sent strictly to Fomoji."""
    sec = load_fomoji_enclave_secret(create=True)
    if not sec:
        return {}
    return {"X-CAT-Enclave-Secret": sec}


SEARCH_ENGINES: Dict[str, str] = {
    "duckduckgo": "https://duckduckgo.com/?q=",
    "google": "https://www.google.com/search?q=",
}
DEFAULT_SEARCH_ENGINE = "duckduckgo"


def normalize_search_engine(engine: str) -> str:
    """Validate search engine key against supported engines (`duckduckgo` | `google`)."""
    low = (engine or "").strip().lower()
    return low if low in SEARCH_ENGINES else DEFAULT_SEARCH_ENGINE


def is_search_result_url(url: str) -> bool:
    """Return True if *url* is a DuckDuckGo or Google search results URL."""
    low = (url or "").strip().lower()
    return any(low.startswith(prefix) for prefix in SEARCH_ENGINES.values())


def normalize_user_input_to_url(raw: str, search_engine: str = DEFAULT_SEARCH_ENGINE) -> str:
    """Convert omnibox input into a validated URL or search URL (DuckDuckGo or Google)."""
    s = (raw or "").strip()
    if not s:
        return "cat://localhost/newtab.html"
    lower = s.lower()
    if lower in ("about:home", "about:blank", "newtab", "home"):
        return "cat://localhost/newtab.html"
    if lower == "fomoji":
        return f"{get_fomoji_origin()}/home.html"
    if lower.startswith("fomoji://"):
        sub = s[len("fomoji://"):].lstrip("/")
        if not sub:
            sub = "home.html"
        cand = f"{get_fomoji_origin()}/{sub}"
        return cand if is_url_allowed(cand) else ""
    if lower.startswith("fomoji/"):
        sub = s[len("fomoji/"):].lstrip("/") or "home.html"
        cand = f"{get_fomoji_origin()}/{sub}"
        return cand if is_url_allowed(cand) else ""
    if lower.startswith("cat://localhost/"):
        return s
    # Explicit search bangs
    bangs = {
        "!g ": "https://www.google.com/search?q=",
        "!gh ": "https://github.com/search?q=",
        "!yt ": "https://www.youtube.com/results?search_query=",
        "!ddg ": "https://duckduckgo.com/?q=",
        "!mdn ": "https://developer.mozilla.org/en-US/search?q=",
        "!py ": "https://docs.python.org/3/search.html?q=",
    }
    for prefix, base in bangs.items():
        if lower.startswith(prefix):
            return base + urllib.parse.quote_plus(s[len(prefix):].strip())

    # Reject disallowed explicit schemes instead of converting them to search.
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", s):
        if is_url_allowed(s):
            return s
        return ""

    # Host / localhost shorthand
    if " " not in s and (
        lower.startswith("localhost")
        or lower.startswith("127.0.0.1")
        or ("." in s and not s.startswith(".") and not s.endswith("."))
    ):
        scheme = "http://" if lower.startswith(("localhost", "127.0.0.1")) else "https://"
        candidate = scheme + s
        return candidate if is_url_allowed(candidate) else ""

    eng = normalize_search_engine(search_engine)
    return SEARCH_ENGINES[eng] + urllib.parse.quote_plus(s)


def render_recovery_card_html(url: str, reason: str = "Renderer exited unexpectedly") -> str:
    """Lightweight static recovery card rendered after repeated tab crashes."""
    safe_url = html.escape(url or "cat://localhost/newtab.html", quote=True)
    safe_reason = html.escape(reason, quote=True)
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<title>Tab Recovery — CAT Browser</title>"
        "<style>"
        "html,body{margin:0;height:100%;background:#0b0e14;color:#f3f5f9;"
        "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;"
        "display:flex;align-items:center;justify-content:center;}"
        ".card{max-width:460px;width:90%;background:rgba(24,29,40,0.92);"
        "border:1px solid rgba(255,255,255,0.14);border-radius:14px;padding:28px;"
        "box-shadow:0 18px 48px rgba(0,0,0,0.5);text-align:center;}"
        "h1{font-size:18px;margin:0 0 8px;color:#f3f5f9;}"
        "p{font-size:13px;color:rgba(243,245,249,0.68);line-height:1.5;margin:0 0 18px;word-break:break-all;}"
        ".row{display:flex;gap:10px;justify-content:center;}"
        "button{border:1px solid rgba(255,255,255,0.18);border-radius:8px;padding:8px 16px;"
        "font-size:12px;font-weight:600;cursor:pointer;color:#f3f5f9;background:#222938;}"
        "button.primary{background:#2563eb;border-color:#60a5fa;}"
        "</style></head><body><div class='card'>"
        "<h1>This tab stopped responding</h1>"
        f"<p>{safe_reason}<br><code>{safe_url}</code></p>"
        "<div class='row'>"
        f"<button class='primary' onclick=\"window.ipc&&window.ipc.postMessage(JSON.stringify({{cmd:'navigate',url:'{safe_url}'}}))\">Try Again</button>"
        "<button onclick=\"window.ipc&&window.ipc.postMessage(JSON.stringify({cmd:'navigate',url:'cat://localhost/newtab.html'}))\">New Tab</button>"
        "</div></div></body></html>"
    )


class ProcessFailedKind(str, Enum):
    """Cross-platform WebView2 / native process failure categories."""

    BrowserProcessExited = "BrowserProcessExited"
    RenderProcessExited = "RenderProcessExited"
    FrameRenderProcessExited = "FrameRenderProcessExited"
    GpuProcessExited = "GpuProcessExited"
    UtilityProcessExited = "UtilityProcessExited"
    SandboxHelperProcessExited = "SandboxHelperProcessExited"


_NON_FATAL_KINDS = frozenset({
    ProcessFailedKind.FrameRenderProcessExited,
    ProcessFailedKind.GpuProcessExited,
    ProcessFailedKind.UtilityProcessExited,
    ProcessFailedKind.SandboxHelperProcessExited,
})


@dataclass
class ProcessFailedDecision:
    action: str  # "log_only" | "restart_browser" | "reload_tab" | "show_recovery_card" | "suppress"
    reason: str
    saved_state: Optional[Dict[str, Any]] = None


@dataclass
class ProcessFailedGuard:
    """Single guarded ProcessFailed handler preventing infinite crash/reopen loops."""

    browser_restart_cooldown_s: float = 30.0
    _last_browser_restart_ts: float = -1e9
    _tab_url_crashes: Dict[tuple[str, str], int] = field(default_factory=dict)
    _events: List[tuple[float, str, str]] = field(default_factory=list)

    def handle(
        self,
        kind: ProcessFailedKind | str,
        *,
        tab_id: str = "",
        url: str = "",
        nav_started: bool = True,
        tab_state: Optional[Dict[str, Any]] = None,
        now: Optional[float] = None,
    ) -> ProcessFailedDecision:
        ts = time.monotonic() if now is None else float(now)
        try:
            k = kind if isinstance(kind, ProcessFailedKind) else ProcessFailedKind(str(kind))
        except ValueError:
            k = ProcessFailedKind.UtilityProcessExited

        self._events.append((ts, k.value, url))
        if len(self._events) > 80:
            self._events = self._events[-80:]

        if k in _NON_FATAL_KINDS:
            logger.warning("Non-fatal webview process exit (%s) for %s — log only", k.value, url)
            return ProcessFailedDecision(action="log_only", reason=f"{k.value}: logged without teardown")

        if k == ProcessFailedKind.BrowserProcessExited:
            elapsed = ts - self._last_browser_restart_ts
            if elapsed < self.browser_restart_cooldown_s:
                remaining = round(self.browser_restart_cooldown_s - elapsed, 1)
                logger.error("Suppressed BrowserProcessExited restart (%ss remaining in cooldown)", remaining)
                return ProcessFailedDecision(
                    action="suppress",
                    reason=f"Rate-limited ({remaining}s remaining before next restart allowed)",
                )
            self._last_browser_restart_ts = ts
            saved = dict(tab_state or {"id": tab_id, "title": "Recovered Tab", "url": url, "scroll_y": 0})
            logger.warning("BrowserProcessExited: scheduling single guarded restart for %s", saved.get("url"))
            return ProcessFailedDecision(
                action="restart_browser",
                reason="Single guarded restart within 30s rate limit",
                saved_state=saved,
            )

        # RenderProcessExited
        if not nav_started:
            return ProcessFailedDecision(
                action="show_recovery_card",
                reason="Renderer exited before navigation started",
            )
        key = (tab_id or "active", url or "")
        count = self._tab_url_crashes.get(key, 0) + 1
        self._tab_url_crashes[key] = count
        if count == 1:
            logger.warning("RenderProcessExited once on %s — reloading tab once", url)
            return ProcessFailedDecision(action="reload_tab", reason="First renderer exit after navigation started")
        logger.error("RenderProcessExited %d times on %s — rendering recovery card", count, url)
        return ProcessFailedDecision(
            action="show_recovery_card",
            reason=f"Page crashed {count} times on this URL",
        )

    def reset_tab(self, tab_id: str, url: str) -> None:
        self._tab_url_crashes.pop((tab_id or "active", url or ""), None)


class FomojiVaultStore:
    """In-memory loader for domain-matched auth cookies from local vault files.

    Never exposes raw tokens to frontend HTML/JS bundles.
    """

    def __init__(self, vault_dir: Optional[Path] = None):
        self._vault_dir = vault_dir or (Path.home() / ".fomoji" / "connectors")
        self._session_cookies: Dict[str, List[Dict[str, str]]] = {}

    def set_session_cookies(self, domain: str, cookies: List[Dict[str, str]]) -> None:
        host = (domain or "").lower().lstrip(".")
        if host:
            self._session_cookies[host] = [dict(c) for c in cookies]

    def cookies_for_url(self, url: str) -> List[Dict[str, str]]:
        if not is_url_allowed(url):
            return []
        host = (urllib.parse.urlsplit(url).hostname or "").lower()
        out: List[Dict[str, str]] = []
        for dom, items in self._session_cookies.items():
            if host == dom or host.endswith("." + dom):
                out.extend(dict(c) for c in items)
        # Optional local connector JSON for localhost Fomoji Portal (stays in Python memory).
        if host in _LOOPBACK_HOSTS:
            cat_json = self._vault_dir / "cat.json"
            if cat_json.is_file():
                try:
                    data = json.loads(cat_json.read_text(encoding="utf-8"))
                    tok = data.get("token") or data.get("session_token")
                    if tok:
                        out.append({"name": "cat_vault_session", "value": str(tok), "domain": host, "path": "/"})
                except Exception:
                    pass
        return out

    def cookie_header_for_url(self, url: str) -> Optional[str]:
        cookies = self.cookies_for_url(url)
        if not cookies:
            return None
        return "; ".join(f"{c['name']}={c['value']}" for c in cookies if c.get("name") and c.get("value"))
