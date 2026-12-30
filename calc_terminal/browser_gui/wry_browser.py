"""Main wryview-powered CAT Browser entrypoint (OS-native runtimes only, zero QtWebEngine).

Key guarantees:
- Single shared `wryview.WebContext` / user-data directory across tabs.
- Zero browser extension APIs, loaders, or folders (`AreBrowserExtensionsEnabled` disabled).
- Keeps 1 active live content `WebView` (max 2 when actively toggling between two tabs);
  dehydrates inactive tabs immediately to `{id, title, url, scroll_y}` dicts.
- Hidden-until-ready tab mounting (`visible=False`, opaque `#0b0e14` background
  `(11, 14, 20, 255)`, flips `set_visible(True)` on first navigation commit or `250 ms` fallback).
- Hardware GPU acceleration, hardware video decode, MSE/EME codecs, and WebGL stay ON
  for visible user tabs (ZERO resource blocking on user tabs, ZERO transparent overlays over video).
- Strict privacy lockdown (`devtools=False`, `default_context_menus=False`, startup JS blocker,
  `is_url_allowed()` on every navigation and popup).
- Dedicated background `AgentResearchPool` + `AgentWorkflowMonitor` flushing compact JSON
  every `200 ms` to the slide-over `Agent` drawer.
- Guarded `ProcessFailedGuard` preventing crash-and-reopen loops.
"""

from __future__ import annotations

import json
import logging
import os
import socket
import sys
import threading
import time
import urllib.parse
import uuid
from dataclasses import dataclass
from typing import Dict, List, Optional

from .agent_pool import AgentResearchPool, AgentWorkflowMonitor
from .auth_bridge import AuthBridgeGuard, HOST_AUTH_BRIDGE_JS, HostOAuthController
from .error_pages import ERROR_PAGE_MAP, build_error_page_url, render_error_page
from .history_store import BrowserHistoryStore
from .platform_shell import (
    BasePlatformShell,
    configure_native_runtime_env,
    create_platform_shell,
    default_user_data_dir,
    get_parent_hwnd_kind,
)
from .security_guard import (
    DEFAULT_SEARCH_ENGINE,
    FomojiVaultStore,
    LOCKDOWN_INIT_SCRIPT,
    ProcessFailedGuard,
    ProcessFailedKind,
    fomoji_enclave_headers,
    format_display_url,
    is_fomoji_url,
    is_search_result_url,
    is_url_allowed,
    mask_fomoji_text,
    normalize_search_engine,
    normalize_user_input_to_url,
    render_recovery_card_html,
)
from .shell_ui import (
    AGENT_DRAWER_WIDTH,
    COMPACT_BOTTOM_HEIGHT,
    LEFT_RAIL_WIDTH,
    POPOVER_DOCK_WIDTH,
    TASK_MANAGER_WIDTH,
    TITLE_BAR_HEIGHT,
    TOP_STRIP_HEIGHT,
    make_cat_protocol_handler,
)
from .task_manager import WryTaskMonitor, terminate_owned_child_process

logger = logging.getLogger("cat_browser.wry")

# Injected into EVERY webpage loaded in CAT Browser (document_start + SPA guard).
# Renders CAT's animated Liquid Glass scrollbar on every site without altering page layout.
CUSTOM_SCROLLBAR_INIT_SCRIPT = r"""
(function () {
  if (window.__catScrollbarInstalled) return;
  window.__catScrollbarInstalled = true;
  var STYLE_ID = "cat-browser-custom-scrollbar";
  var CSS = [
    "@keyframes catSbFlow {",
    "  0%   { background-position: 0% 0%; }",
    "  50%  { background-position: 0% 100%; }",
    "  100% { background-position: 0% 0%; }",
    "}",
    "@keyframes catSbFlowH {",
    "  0%   { background-position: 0% 0%; }",
    "  50%  { background-position: 100% 0%; }",
    "  100% { background-position: 0% 0%; }",
    "}",
    ":root { --cat-sb-pos: 0%; }",
    ":root, html, body, * {",
    "  scrollbar-width: thin !important;",
    "  scrollbar-color: rgba(110, 168, 254, 0.50) transparent !important;",
    "}",
    "@media (prefers-color-scheme: light) {",
    "  :root, html, body, * {",
    "    scrollbar-color: rgba(37, 99, 235, 0.42) transparent !important;",
    "  }",
    "}",
    "html[data-theme='light'], html[data-theme='light'] * {",
    "  scrollbar-color: rgba(37, 99, 235, 0.42) transparent !important;",
    "}",
    "::-webkit-scrollbar { width: 11px !important; height: 11px !important; background: transparent !important; }",
    "::-webkit-scrollbar-track { background: transparent !important; border-radius: 999px !important; margin: 3px !important; }",
    "::-webkit-scrollbar-thumb {",
    "  border-radius: 999px !important;",
    "  border: 3px solid transparent !important;",
    "  background-clip: padding-box !important;",
    "  background-image: linear-gradient(180deg, rgba(96, 165, 250, 0.58) 0%, rgba(129, 140, 248, 0.52) 32%, rgba(192, 132, 252, 0.48) 62%, rgba(251, 191, 36, 0.52) 100%) !important;",
    "  background-size: 100% 280% !important;",
    "  background-position: 0% var(--cat-sb-pos, 0%) !important;",
    "  background-color: rgba(110, 168, 254, 0.22) !important;",
    "  min-height: 36px !important;",
    "  min-width: 36px !important;",
    "  transition: border-width 180ms cubic-bezier(.2,.8,.2,1), background-color 220ms ease, box-shadow 220ms ease !important;",
    "}",
    "::-webkit-scrollbar-thumb:horizontal {",
    "  background-image: linear-gradient(90deg, rgba(96, 165, 250, 0.58) 0%, rgba(192, 132, 252, 0.48) 50%, rgba(251, 191, 36, 0.52) 100%) !important;",
    "  background-size: 280% 100% !important;",
    "  background-position: var(--cat-sb-pos, 0%) 0% !important;",
    "}",
    "@media (prefers-color-scheme: light) {",
    "  ::-webkit-scrollbar-thumb {",
    "    background-image: linear-gradient(180deg, rgba(37, 99, 235, 0.48) 0%, rgba(99, 102, 241, 0.44) 45%, rgba(14, 165, 233, 0.46) 100%) !important;",
    "    background-color: rgba(15, 23, 42, 0.14) !important;",
    "  }",
    "  ::-webkit-scrollbar-thumb:horizontal {",
    "    background-image: linear-gradient(90deg, rgba(37, 99, 235, 0.48) 0%, rgba(99, 102, 241, 0.44) 50%, rgba(14, 165, 233, 0.46) 100%) !important;",
    "  }",
    "}",
    "html[data-theme='light'] ::-webkit-scrollbar-thumb {",
    "  background-image: linear-gradient(180deg, rgba(37, 99, 235, 0.48) 0%, rgba(99, 102, 241, 0.44) 45%, rgba(14, 165, 233, 0.46) 100%) !important;",
    "  background-color: rgba(15, 23, 42, 0.14) !important;",
    "}",
    "html.cat-is-scrolling ::-webkit-scrollbar-thumb {",
    "  border-width: 1px !important;",
    "  background-image: linear-gradient(180deg, #60a5fa 0%, #818cf8 32%, #c084fc 60%, #fbbf24 85%, #34d399 100%) !important;",
    "  box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.68), inset 0 -1px 1px rgba(15, 23, 42, 0.28) !important;",
    "  animation: catSbFlow 2.6s ease-in-out infinite !important;",
    "}",
    "html.cat-is-scrolling ::-webkit-scrollbar-thumb:horizontal {",
    "  background-image: linear-gradient(90deg, #60a5fa 0%, #c084fc 50%, #fbbf24 100%) !important;",
    "  animation: catSbFlowH 2.6s ease-in-out infinite !important;",
    "}",
    "::-webkit-scrollbar-thumb:hover {",
    "  border-width: 1px !important;",
    "  background-image: linear-gradient(180deg, #60a5fa 0%, #a78bfa 48%, #fbbf24 100%) !important;",
    "  box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.72), inset 0 -1px 1px rgba(15, 23, 42, 0.30) !important;",
    "  animation: catSbFlow 2.2s ease-in-out infinite !important;",
    "}",
    "::-webkit-scrollbar-thumb:active {",
    "  border-width: 0px !important;",
    "  background-image: linear-gradient(180deg, #3b82f6 0%, #a855f7 50%, #f59e0b 100%) !important;",
    "  box-shadow: inset 0 1px 2px rgba(255, 255, 255, 0.80) !important;",
    "}",
    "::-webkit-scrollbar-corner { background: transparent !important; }",
  ].join("\n");

  function ensureStyle() {
    try {
      var host = document.head || document.documentElement;
      if (!host) return;
      var el = document.getElementById(STYLE_ID);
      if (!el) {
        el = document.createElement("style");
        el.id = STYLE_ID;
        el.type = "text/css";
        el.textContent = CSS;
        host.appendChild(el);
      } else if (el.textContent !== CSS) {
        el.textContent = CSS;
      }
    } catch (_) {}
  }

  ensureStyle();
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", ensureStyle, { once: true });
  }
  window.addEventListener("load", ensureStyle, { once: true });

  var scrollTimer = null;
  var rafPending = false;
  window.addEventListener("scroll", function (ev) {
    try {
      var root = document.documentElement;
      if (!root) return;
      if (!rafPending) {
        rafPending = true;
        requestAnimationFrame(function () {
          rafPending = false;
          try {
            var target = (ev && ev.target && ev.target !== document && ev.target.scrollHeight) ? ev.target : root;
            var maxScroll = Math.max(1, (target.scrollHeight || 0) - (target.clientHeight || window.innerHeight || 0));
            var curScroll = target === root ? (window.scrollY || root.scrollTop || 0) : (target.scrollTop || 0);
            var pct = Math.max(0, Math.min(100, Math.round((curScroll / maxScroll) * 100)));
            root.style.setProperty("--cat-sb-pos", pct + "%");
          } catch (_) {}
        });
      }
      root.classList.add("cat-is-scrolling");
      if (scrollTimer) clearTimeout(scrollTimer);
      scrollTimer = setTimeout(function () {
        try { root.classList.remove("cat-is-scrolling"); } catch (_) {}
      }, 720);
    } catch (_) {}
  }, { passive: true, capture: true });

  try {
    var obs = new MutationObserver(function () {
      if (!document.getElementById(STYLE_ID)) ensureStyle();
    });
    if (document.documentElement) {
      obs.observe(document.documentElement, { childList: true });
    }
  } catch (_) {}
})();
"""

NEWTAB_URL = "cat://localhost/newtab.html"
SHELL_URL = "cat://localhost/shell.html"
OPAQUE_BG_RGBA = (11, 14, 20, 255)  # #0b0e14 opaque (A=255, R=11, G=14, B=20)
MAX_LIVE_CONTENT_VIEWS = 2
_ERROR_PAGE_NAMES = frozenset(ERROR_PAGE_MAP.keys())


def is_error_page_url(url: str) -> bool:
    """True when *url* points to one of CAT Browser's built-in retro error pages."""
    if not url:
        return False
    low = str(url).strip().lower()
    if not low.startswith("cat://localhost/"):
        return False
    path = urllib.parse.urlsplit(low).path.lstrip("/")
    return path in _ERROR_PAGE_NAMES


def _has_internet_access(timeout: float = 1.0) -> bool:
    """Lightweight connectivity probe (no HTTP bloat, no DNS dependency)."""
    for host, port in (("1.1.1.1", 53), ("8.8.8.8", 53)):
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            continue
    return False


def classify_navigation_error(url: str, *, connect_timeout: float = 2.6) -> Optional[tuple[str, str]]:
    """Classify connectivity/DNS/URL failures for *url* as `(kind, code)` or `None` if reachable."""
    try:
        parts = urllib.parse.urlsplit(str(url or "").strip())
    except ValueError:
        return ("invalid", "INVALID_URL")
    scheme = (parts.scheme or "").lower()
    if scheme not in ("http", "https"):
        return None
    host = (parts.hostname or "").strip()
    if not host:
        return ("invalid", "INVALID_URL")
    try:
        port = parts.port or (443 if scheme == "https" else 80)
    except ValueError:
        return ("invalid", "INVALID_URL")
    # Basic host sanity (catches typos like "https://bad host" or trailing/double dots)
    if any(ch.isspace() for ch in host) or host.startswith(".") or host.endswith(".") or ".." in host:
        return ("invalid", "INVALID_URL")
    if host.lower() in ("localhost", "127.0.0.1", "::1"):
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return None
        except ConnectionRefusedError:
            return ("network", "ERR_CONNECTION_REFUSED")
        except OSError:
            return ("network", "ERR_CONNECTION_TIMED_OUT")
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        if not _has_internet_access():
            return ("offline", "ERR_INTERNET_DISCONNECTED")
        return ("invalid", "ERR_NAME_NOT_RESOLVED")
    except OSError:
        if not _has_internet_access():
            return ("offline", "ERR_INTERNET_DISCONNECTED")
        return ("network", "ERR_NETWORK_FAILED")

    if not infos:
        return ("invalid", "ERR_NAME_NOT_RESOLVED")

    last_exc: Optional[BaseException] = None
    for family, socktype, proto, _canon, sockaddr in infos[:2]:
        sock = None
        try:
            sock = socket.socket(family, socktype, proto)
            sock.settimeout(connect_timeout)
            sock.connect(sockaddr)
            return None
        except BaseException as exc:
            last_exc = exc
        finally:
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
    if isinstance(last_exc, (socket.timeout, TimeoutError)):
        return ("offline", "ERR_INTERNET_DISCONNECTED") if not _has_internet_access() else ("network", "ERR_CONNECTION_TIMED_OUT")
    if isinstance(last_exc, ConnectionRefusedError):
        return ("network", "ERR_CONNECTION_REFUSED")
    if isinstance(last_exc, ConnectionResetError):
        return ("network", "ERR_CONNECTION_RESET")
    if not _has_internet_access():
        return ("offline", "ERR_INTERNET_DISCONNECTED")
    return ("network", "ERR_CONNECTION_FAILED")


@dataclass
class TabRecord:
    id: str
    title: str = "New Tab"
    url: str = NEWTAB_URL
    scroll_y: int = 0
    nav_started: bool = False

    def dehydrated(self) -> Dict[str, object]:
        return {
            "id": self.id,
            "title": self.title,
            "url": self.url,
            "scroll_y": self.scroll_y,
        }


class CATWryBrowser:
    """Single-context, extensionless, ultra-lean CAT Browser driven by wryview."""

    def __init__(self, start_url: str = NEWTAB_URL, *, width: int = 1280, height: int = 820):
        configure_native_runtime_env()
        import wryview

        self._wryview = wryview
        self.shell: BasePlatformShell = create_platform_shell("CAT Browser", width=width, height=height)
        self._data_dir = default_user_data_dir()
        self._web_context = wryview.WebContext(data_directory=self._data_dir)
        self._proto_handler = make_cat_protocol_handler()
        self._hwnd_kind = get_parent_hwnd_kind()

        self.vault = FomojiVaultStore()
        self.host_auth = HostOAuthController()
        self.auth_bridge = AuthBridgeGuard(
            on_start=lambda prov: self.host_auth.start_system_browser_login(prov),
            on_get_summary=self.host_auth.get_session_summary,
            on_logout=self.host_auth.logout,
        )
        self.crash_guard = ProcessFailedGuard(browser_restart_cooldown_s=30.0)
        self.task_monitor = WryTaskMonitor()
        self.history = BrowserHistoryStore(self._data_dir)
        self.monitor = AgentWorkflowMonitor(flush_callback=self._on_agent_snapshot, min_interval_ms=200)
        try:
            from .agent_pool import set_global_monitor
            set_global_monitor(self.monitor)
        except Exception:
            pass
        self.agent_pool = AgentResearchPool(monitor=self.monitor, vault=self.vault, max_tier2_concurrency=2)

        self.layout: str = "drawer" if self.shell.is_drawer_mode else "left"  # legacy alias
        self.tab_style: str = "vertical"  # "separate" | "compact" | "vertical"
        self.tab_position: str = "left"   # "top" | "bottom" | "left" | "right"
        self.rail_w: int = 220
        self.rail_expanded: bool = False
        self.rail_pinned: bool = False
        self.popover_open: bool = False
        self.agent_open: bool = False
        self.tm_open: bool = False
        self.tm_paused: bool = False
        self.suggest_open: bool = False
        self._tm_tick_counter: int = 0
        self.adaptive_dark: bool = False
        self.theme_mode: str = "dark"
        self.search_engine: str = self._load_saved_search_engine()
        self.tabs: List[TabRecord] = []
        self.active_tab_id: str = ""
        # Dehydrated-first: at most MAX_LIVE_CONTENT_VIEWS (1 active, max 2 toggling) live WebViews.
        self._live_views: Dict[str, object] = {}
        self._live_order: List[str] = []
        self._pending_reveal: Dict[str, float] = {}
        self._nav_seq: Dict[str, int] = {}
        self._tab_error_state: Dict[str, dict] = {}
        self._pending_err_reapply: Dict[str, float] = {}
        self._last_shell_size: Optional[tuple[int, int]] = None
        self._last_content_bounds: Optional[tuple[int, int, int, int]] = None
        self._last_state_sig: str = ""
        self._shell_ready: bool = False
        self._resize_pending: bool = False
        self._last_resize_ts: float = 0.0
        self._closing = False

        self._shell_view = None
        self._create_shell_view()

        self.shell.on_resize = self._on_resize
        self.shell.on_close = self._on_close
        self.shell.on_tick_200ms = self._on_tick_200ms

        initial = normalize_user_input_to_url(start_url, search_engine=self.search_engine) or NEWTAB_URL
        self.new_tab(initial, switch=True)

    def _prefs_path(self) -> str:
        return os.path.join(self._data_dir, "browser_prefs.json")

    def _load_saved_search_engine(self) -> str:
        try:
            p = self._prefs_path()
            if os.path.isfile(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return normalize_search_engine(str(data.get("search_engine") or DEFAULT_SEARCH_ENGINE))
        except Exception:
            pass
        return DEFAULT_SEARCH_ENGINE

    def _save_search_engine(self, engine: str) -> str:
        clean = normalize_search_engine(engine)
        self.search_engine = clean
        try:
            os.makedirs(self._data_dir, exist_ok=True)
            p = self._prefs_path()
            tmp = p + ".tmp"
            data = {}
            if os.path.isfile(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        loaded = json.load(f)
                    if isinstance(loaded, dict):
                        data = loaded
                except Exception:
                    data = {}
            data["search_engine"] = clean
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp, p)
        except Exception:
            pass
        return clean

    # ── View creation & bounds ────────────────────────────────────────────

    def _create_shell_view(self) -> None:
        if self.shell.is_drawer_mode:
            # Optional Android pywebview v6 path
            if hasattr(self.shell, "open_url"):
                self.shell.open_url(SHELL_URL)
            return
        w, h = self.shell.client_size()
        wv = self._wryview.WebView(
            self.shell.handle,
            width=w,
            height=h,
            url=SHELL_URL,
            background_color=OPAQUE_BG_RGBA,
            visible=False,
            devtools=False,
            default_context_menus=False,
            autoplay=True,
            javascript_enabled=True,
            hotkeys_zoom=True,
            initialization_script=LOCKDOWN_INIT_SCRIPT + "\n" + HOST_AUTH_BRIDGE_JS,
            custom_protocols={"cat": self._proto_handler},
            web_context=self._web_context,
            ipc_handler=self._handle_ipc,
            on_navigation=is_url_allowed,
            on_new_window=self._on_shell_new_window,
            on_page_load=self._on_shell_page_load,
            as_child=True,
            parent_hwnd_kind=self._hwnd_kind,
        )
        wv.set_bounds(0, 0, w, h)
        wv.set_visible(True)
        self._shell_view = wv

    def _content_bounds(self) -> tuple[float, float, float, float]:
        w, h = self.shell.client_size()
        x = 0.0
        y = float(TITLE_BAR_HEIGHT)
        right_inset = 0.0
        bottom_inset = 0.0

        if not self.shell.is_drawer_mode:
            active_rail_w = float(self.rail_w if (self.rail_expanded or self.rail_pinned) else LEFT_RAIL_WIDTH)
            if self.tab_position == "left":
                x = active_rail_w
            elif self.tab_position == "right":
                right_inset = active_rail_w
            elif self.tab_position == "top" and self.tab_style == "separate":
                y = float(TITLE_BAR_HEIGHT + TOP_STRIP_HEIGHT)
            elif self.tab_position == "bottom":
                bottom_inset = float(COMPACT_BOTTOM_HEIGHT if self.tab_style == "compact" else TOP_STRIP_HEIGHT)

        if self.agent_open:
            right_inset = max(right_inset, float(AGENT_DRAWER_WIDTH))
        if self.popover_open:
            right_inset = max(right_inset, float(POPOVER_DOCK_WIDTH))
        if self.tm_open:
            right_inset = max(right_inset, float(TASK_MANAGER_WIDTH))
        if self.suggest_open and not self.shell.is_drawer_mode:
            rec = self.active_tab()
            if rec is not None and rec.url != NEWTAB_URL:
                y = max(y, float(TITLE_BAR_HEIGHT + 44))

        cw = max(1.0, float(w) - x - right_inset)
        ch = max(1.0, float(h) - y - bottom_inset)
        return x, y, cw, ch

    def _adaptive_dark_js(self, enable: bool) -> str:
        if enable:
            css = (
                "html{filter:invert(0.92) hue-rotate(180deg)!important;background:#11151d!important;}"
                "img,video,picture,svg,canvas,iframe,[style*='background-image']{filter:invert(1) hue-rotate(180deg)!important;}"
            )
            return (
                "(function(){try{var cs=getComputedStyle(document.documentElement||document.body).backgroundColor;"
                "var m=cs&&cs.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/);"
                "if(m){var l=0.299*+m[1]+0.587*+m[2]+0.114*+m[3];if(l>0&&l<95)return;}"
                "var s=document.getElementById('cat-adaptive-dark');"
                "if(!s){s=document.createElement('style');s.id='cat-adaptive-dark';"
                f"s.textContent={json.dumps(css)};"
                "(document.head||document.documentElement).appendChild(s);}}catch(e){}})();"
            )
        return "(function(){try{var s=document.getElementById('cat-adaptive-dark');if(s)s.remove();}catch(e){}})();"

    def _on_shell_page_load(self, event, _url: str) -> None:
        if event == self._wryview.PageLoadEvent.Started:
            def _reset() -> None:
                self._shell_ready = False
                self._last_state_sig = ""
            self.shell.post_to_main(_reset)
        elif event == self._wryview.PageLoadEvent.Finished:
            self.shell.post_to_main(lambda: self._push_shell_state(force=True))

    def _on_shell_new_window(self, url: str):
        if is_url_allowed(url):
            self.shell.post_to_main(lambda u=url: self.new_tab(u, switch=True))
        return self._wryview.NewWindowResponse.Deny

    # ── Tab lifecycle (1 active live WebView, max 2 toggling) ─────────────

    def _get_tab(self, tab_id: str) -> Optional[TabRecord]:
        for t in self.tabs:
            if t.id == tab_id:
                return t
        return None

    def active_tab(self) -> Optional[TabRecord]:
        return self._get_tab(self.active_tab_id)

    def new_tab(self, url: str = NEWTAB_URL, switch: bool = True) -> str:
        safe_url = url if is_url_allowed(url) else NEWTAB_URL
        tid = uuid.uuid4().hex[:8]
        title = "New Tab" if safe_url == NEWTAB_URL else ("FOMOJI" if is_fomoji_url(safe_url) else safe_url.split("://", 1)[-1][:48])
        rec = TabRecord(id=tid, title=title, url=safe_url)
        self.tabs.append(rec)
        if switch or not self.active_tab_id:
            self.switch_tab(tid)
        else:
            self._push_shell_state()
        return tid

    def switch_tab(self, tab_id: str) -> None:
        target = self._get_tab(tab_id)
        if target is None:
            return
        prev_id = self.active_tab_id
        if prev_id and prev_id != tab_id:
            self._pause_and_hide_view(prev_id)
        self.active_tab_id = tab_id

        if target.url == NEWTAB_URL:
            # New Tab is rendered natively by the gold-wave shell view — zero extra WebView!
            self._evict_excess_views(keep_active="")
            self._push_shell_state()
            return

        wv = self._live_views.get(tab_id)
        if wv is None:
            wv = self._mount_content_view(target)
        else:
            self._touch_live_order(tab_id)
            x, y, cw, ch = self._content_bounds()
            wv.set_bounds(x, y, cw, ch)
            wv.set_visible(True)
            try:
                wv.eval_js("window.__catPauseAnimations && window.__catPauseAnimations(false);")
            except Exception:
                pass
        self._evict_excess_views(keep_active=tab_id)
        self._push_shell_state()

    def close_tab(self, tab_id: str) -> None:
        idx = next((i for i, t in enumerate(self.tabs) if t.id == tab_id), -1)
        if idx < 0:
            return
        self._destroy_live_view(tab_id)
        self.tabs.pop(idx)
        if not self.tabs:
            self.active_tab_id = ""
            self.new_tab(NEWTAB_URL, switch=True)
            return
        if self.active_tab_id == tab_id:
            nxt = self.tabs[min(idx, len(self.tabs) - 1)]
            self.switch_tab(nxt.id)
        else:
            self._push_shell_state()

    def _mount_content_view(self, rec: TabRecord):
        x, y, cw, ch = self._content_bounds()
        fomoji_nav = is_fomoji_url(rec.url)
        # Hidden until first navigation commit / DOMContentLoaded (250 ms fallback).
        # For FOMOJI, defer initial load until we attach the per-install cryptographic
        # enclave header (never passed to external websites).
        wv = self._wryview.WebView(
            self.shell.handle,
            width=int(cw),
            height=int(ch),
            url=None if fomoji_nav else rec.url,
            background_color=OPAQUE_BG_RGBA,
            visible=False,
            devtools=False,
            default_context_menus=False,
            autoplay=True,
            javascript_enabled=True,
            hotkeys_zoom=True,
            initialization_script=LOCKDOWN_INIT_SCRIPT + "\n" + CUSTOM_SCROLLBAR_INIT_SCRIPT,
            custom_protocols={"cat": self._proto_handler},
            web_context=self._web_context,
            ipc_handler=self._handle_ipc,
            on_navigation=lambda u, tid=rec.id: self._on_content_nav(tid, u),
            on_page_load=lambda ev, u, tid=rec.id: self._on_content_load(tid, ev, u),
            on_title_changed=lambda title, tid=rec.id: self._on_content_title(tid, title),
            on_new_window=self._on_shell_new_window,
            as_child=True,
            parent_hwnd_kind=self._hwnd_kind,
        )
        wv.set_bounds(x, y, cw, ch)
        # Apply domain-matched vault cookies strictly from Python memory.
        for cookie in self.vault.cookies_for_url(rec.url):
            try:
                wv.set_cookie(cookie["name"], cookie["value"], cookie.get("domain"), cookie.get("path", "/"))
            except Exception:
                pass
        if fomoji_nav:
            hdrs = fomoji_enclave_headers()
            try:
                wv.load_url_with_headers(rec.url, hdrs)
            except Exception:
                wv.load_url(rec.url)
        elif not is_error_page_url(rec.url) and rec.url.lower().startswith(("http://", "https://")):
            self._schedule_error_probe(rec.id, rec.url)
        self._live_views[rec.id] = wv
        self._touch_live_order(rec.id)
        # 250 ms reveal safety fallback prevents staying hidden on unusual responses.
        self._pending_reveal[rec.id] = time.monotonic() + 0.250
        return wv

    def _schedule_error_probe(self, tab_id: str, url: str) -> None:
        """Probe DNS/connectivity off the main thread and swap in CAT's retro error pages."""
        if not url or not url.lower().startswith(("http://", "https://")) or is_error_page_url(url):
            return
        seq = self._nav_seq.get(tab_id, 0) + 1
        self._nav_seq[tab_id] = seq

        def _worker() -> None:
            res = classify_navigation_error(url)
            if res is None or self._closing:
                return
            kind, code = res
            self.shell.post_to_main(lambda: self._apply_error_page(tab_id, seq, url, kind, code))

        threading.Thread(target=_worker, name=f"cat-netprobe-{tab_id}", daemon=True).start()

    def _inject_error_html(self, tab_id: str, target_url: str, kind: str, code: str) -> None:
        wv = self._live_views.get(tab_id)
        if wv is None:
            return
        # Note: wryview's load_html() triggers on_navigation with data:text/html;
        # make sure _tab_error_state is set before invoking load_html() (always true via _apply_error_page).
        html_doc = render_error_page(
            kind,
            url=target_url,
            code=code,
            search_engine=getattr(self, "search_engine", DEFAULT_SEARCH_ENGINE),
            theme=getattr(self, "theme_mode", ""),
        )
        try:
            wv.load_html(html_doc)
        except Exception:
            try:
                err_url = build_error_page_url(
                    kind,
                    url=target_url,
                    code=code,
                    search_engine=getattr(self, "search_engine", DEFAULT_SEARCH_ENGINE),
                )
                wv.load_url(err_url)
            except Exception:
                pass
        self._reveal_if_active(tab_id)

    def _apply_error_page(self, tab_id: str, seq: Optional[int], target_url: str, kind: str, code: str) -> None:
        if self._closing:
            return
        if seq is not None and self._nav_seq.get(tab_id) != seq:
            return
        rec = self._get_tab(tab_id)
        if rec is None:
            return
        clean_target = target_url or rec.url
        self._tab_error_state[tab_id] = {
            "url": clean_target,
            "kind": kind,
            "code": code,
            "reapplied": 0,
        }
        # Keep the address bar showing the clean target URL rather than a long cat:// query string.
        rec.url = clean_target
        rec.title = {
            "offline": "Offline — CAT-BIOS",
            "network": "Network Error — CAT-BIOS",
            "invalid": "Invalid URL — CAT-BIOS",
        }.get(kind, "Error — CAT-BIOS")
        self._inject_error_html(tab_id, clean_target, kind, code)
        # Safety reapply catches Edge WebView2's async chrome-error:// overwriting our first load_html.
        self._pending_err_reapply[tab_id] = time.monotonic() + 0.18
        self._push_shell_state(force=True)

    def _reveal_if_active(self, tab_id: str) -> None:
        self._pending_reveal.pop(tab_id, None)
        if tab_id != self.active_tab_id:
            return
        wv = self._live_views.get(tab_id)
        if wv is None:
            return
        x, y, cw, ch = self._content_bounds()
        try:
            wv.set_bounds(x, y, cw, ch)
            wv.set_visible(True)
        except Exception:
            pass

    def _pause_and_hide_view(self, tab_id: str) -> None:
        wv = self._live_views.get(tab_id)
        if wv is None:
            return
        rec = self._get_tab(tab_id)
        if rec is not None:
            try:
                wv.eval_js_with_callback(
                    "String(Math.round(window.scrollY||0))",
                    lambda s, r=rec: setattr(r, "scroll_y", int(s)) if (s or "").isdigit() else None,
                )
            except Exception:
                pass
        try:
            wv.eval_js("window.__catPauseAnimations && window.__catPauseAnimations(true);")
            wv.set_visible(False)
        except Exception:
            pass

    def _touch_live_order(self, tab_id: str) -> None:
        if tab_id in self._live_order:
            self._live_order.remove(tab_id)
        self._live_order.append(tab_id)

    def _evict_excess_views(self, *, keep_active: str) -> None:
        """Keep at most MAX_LIVE_CONTENT_VIEWS (1 active, max 2 when toggling)."""
        limit = MAX_LIVE_CONTENT_VIEWS if keep_active else 1
        while len(self._live_order) > limit:
            victim = self._live_order[0]
            if victim == keep_active and len(self._live_order) > 1:
                victim = self._live_order[1]
            if victim == keep_active:
                break
            self._destroy_live_view(victim)

    def _destroy_live_view(self, tab_id: str) -> None:
        self._pending_reveal.pop(tab_id, None)
        self._pending_err_reapply.pop(tab_id, None)
        self._tab_error_state.pop(tab_id, None)
        if tab_id in self._live_order:
            self._live_order.remove(tab_id)
        wv = self._live_views.pop(tab_id, None)
        if wv is not None:
            try:
                wv.clear_ipc_handler()
            except Exception:
                pass
            try:
                wv.close()
            except Exception:
                pass

    # ── Content callbacks & guarded ProcessFailed ─────────────────────────

    def _on_content_nav(self, tab_id: str, url: str) -> bool:
        low = str(url or "").strip().lower()
        # Allow wryview's internal load_html() navigation ONLY while this tab is
        # displaying one of CAT Browser's own trusted retro error pages.
        if tab_id in getattr(self, "_tab_error_state", {}) and (
            low == "about:blank" or low.startswith("data:text/html")
        ):
            return True
        if not is_url_allowed(url):
            logger.warning("Blocked disallowed navigation in tab %s: %s", tab_id, url)
            return False
        rec = self._get_tab(tab_id)
        if rec is not None:
            rec.url = url
            rec.nav_started = True
        return True

    def _on_content_load(self, tab_id: str, event, url: str) -> None:
        rec = self._get_tab(tab_id)
        if rec is not None and url and is_url_allowed(url) and tab_id not in getattr(self, "_tab_error_state", {}):
            rec.url = url
            rec.nav_started = True
        if event == self._wryview.PageLoadEvent.Started:
            self.shell.post_to_main(lambda tid=tab_id: self._reveal_if_active(tid))
        elif event == self._wryview.PageLoadEvent.Finished:
            self.shell.post_to_main(lambda tid=tab_id: self._finish_load_ui(tid))

    def _finish_load_ui(self, tab_id: str) -> None:
        self._reveal_if_active(tab_id)
        rec = self._get_tab(tab_id)
        wv = self._live_views.get(tab_id)
        err_st = self._tab_error_state.get(tab_id)
        if err_st is not None and wv is not None:
            # Guard against Edge WebView2's late chrome-error:// commit overriding load_html.
            if err_st.get("reapplied", 0) < 2:
                err_st["reapplied"] = err_st.get("reapplied", 0) + 1
                self._inject_error_html(tab_id, err_st["url"], err_st["kind"], err_st["code"])
            self._push_shell_state()
            return
        if rec is not None and wv is not None and rec.scroll_y > 0:
            try:
                wv.eval_js(f"window.scrollTo(0, {int(rec.scroll_y)});")
            except Exception:
                pass
        if wv is not None:
            try:
                wv.eval_js(CUSTOM_SCROLLBAR_INIT_SCRIPT)
            except Exception:
                pass
        if wv is not None and self.adaptive_dark and not is_error_page_url(rec.url if rec else ""):
            try:
                wv.eval_js(self._adaptive_dark_js(True))
            except Exception:
                pass
        if rec is not None and wv is not None and not is_error_page_url(rec.url) and rec.url.lower().startswith(("http://", "https://")):
            tid_esc = json.dumps(tab_id)
            url_esc = json.dumps(rec.url)
            try:
                wv.eval_js(
                    "(function(){try{"
                    "var href=String(location.href||'');"
                    "var isErr=href.indexOf('chrome-error://')===0||href.indexOf('edge-error://')===0||!!document.querySelector('#main-frame-error,.neterror');"
                    "var txt=(document.body&&document.body.innerText||'').slice(0,900).toUpperCase();"
                    "var code='';"
                    "['ERR_INTERNET_DISCONNECTED','ERR_NAME_NOT_RESOLVED','ERR_CONNECTION_TIMED_OUT','ERR_CONNECTION_REFUSED','ERR_CONNECTION_RESET','ERR_NETWORK_CHANGED','HTTP ERROR 502','HTTP ERROR 503','HTTP ERROR 504','HTTP ERROR 429'].forEach(function(c){if(!code&&txt.indexOf(c)>=0)code=c;});"
                    "if(isErr||code){window.ipc&&window.ipc.postMessage(JSON.stringify({cmd:'page_load_error',tab_id:"
                    + tid_esc + ",url:" + url_esc + ",code:code||'ERR_CONNECTION_FAILED'}));}"
                    "}catch(_){}})();"
                )
            except Exception:
                pass
        if rec is not None:
            self.crash_guard.reset_tab(tab_id, rec.url)
            if not is_error_page_url(rec.url):
                try:
                    self.history.record_url(rec.url, rec.title)
                except Exception:
                    pass
        self._push_shell_state()

    def _on_content_title(self, tab_id: str, title: str) -> None:
        rec = self._get_tab(tab_id)
        if rec is not None and title:
            clean = mask_fomoji_text(title)
            if is_fomoji_url(rec.url) and ("localhost" in clean.lower() or "127.0.0.1" in clean):
                clean = "FOMOJI"
            rec.title = clean[:60]
            if not is_error_page_url(rec.url):
                try:
                    self.history.record_url(rec.url, rec.title)
                except Exception:
                    pass
            self.shell.post_to_main(self._push_shell_state)

    def handle_process_failed(self, kind: ProcessFailedKind | str, *, tab_id: str = "") -> None:
        """Single guarded ProcessFailed handler branching by ProcessFailedKind."""
        tid = tab_id or self.active_tab_id
        rec = self._get_tab(tid)
        decision = self.crash_guard.handle(
            kind,
            tab_id=tid,
            url=rec.url if rec else "",
            nav_started=bool(rec and rec.nav_started),
            tab_state=rec.dehydrated() if rec else None,
        )
        if decision.action == "reload_tab" and tid in self._live_views:
            try:
                self._live_views[tid].reload()
            except Exception:
                pass
        elif decision.action == "show_recovery_card" and tid in self._live_views:
            html_card = render_recovery_card_html(rec.url if rec else "", decision.reason)
            try:
                self._live_views[tid].load_html(html_card)
            except Exception:
                pass
        elif decision.action == "restart_browser" and decision.saved_state:
            # Recover strictly once inside 30s rate limit with saved tab state.
            self._destroy_live_view(tid)
            if rec is not None:
                rec.url = str(decision.saved_state.get("url") or NEWTAB_URL)
                rec.scroll_y = int(decision.saved_state.get("scroll_y") or 0)
                self.switch_tab(rec.id)

    # ── Navigation & layout ───────────────────────────────────────────────

    def navigate_active(self, raw_url: str) -> None:
        raw_clean = (raw_url or "").strip()
        url = normalize_user_input_to_url(raw_clean, search_engine=getattr(self, "search_engine", DEFAULT_SEARCH_ENGINE))
        rec = self.active_tab()
        if rec is not None:
            self._tab_error_state.pop(rec.id, None)
            self._pending_err_reapply.pop(rec.id, None)
        if not url:
            logger.warning("Rejected blocked/invalid URL input: %s", raw_url)
            if rec is None:
                self.new_tab(NEWTAB_URL, switch=True)
                rec = self.active_tab()
            if rec is not None:
                if rec.id not in self._live_views:
                    rec.url = build_error_page_url(
                        "invalid",
                        url=raw_clean,
                        code="INVALID_URL",
                        search_engine=getattr(self, "search_engine", DEFAULT_SEARCH_ENGINE),
                    )
                    self._mount_content_view(rec)
                self._apply_error_page(rec.id, None, raw_clean or "invalid-url", "invalid", "INVALID_URL")
            return
        if raw_clean and is_search_result_url(url):
            try:
                self.history.record_search(raw_clean)
            except Exception:
                pass
        elif url != NEWTAB_URL and not is_error_page_url(url):
            try:
                self.history.record_url(url, "")
            except Exception:
                pass
        rec = self.active_tab()
        if rec is None:
            self.new_tab(url, switch=True)
            return
        rec.url = url
        rec.title = (
            "New Tab" if url == NEWTAB_URL
            else ("FOMOJI" if is_fomoji_url(url)
                  else ("CAT-BIOS Error" if is_error_page_url(url)
                        else url.split("://", 1)[-1][:48]))
        )
        rec.scroll_y = 0
        if url == NEWTAB_URL:
            self._destroy_live_view(rec.id)
            self._push_shell_state()
            return
        wv = self._live_views.get(rec.id)
        if wv is None:
            self._mount_content_view(rec)
        else:
            x, y, cw, ch = self._content_bounds()
            wv.set_bounds(x, y, cw, ch)
            wv.set_visible(False)
            self._pending_reveal[rec.id] = time.monotonic() + 0.250
            if is_fomoji_url(url):
                try:
                    wv.load_url_with_headers(url, fomoji_enclave_headers())
                except Exception:
                    wv.load_url(url)
            else:
                wv.load_url(url)
                if not is_error_page_url(url) and url.lower().startswith(("http://", "https://")):
                    self._schedule_error_probe(rec.id, url)
        self._push_shell_state()

    def toggle_tabs_layout(self) -> None:
        if self.shell.is_drawer_mode:
            self.shell.post_to_main(lambda: self._shell_view and self._shell_view.eval_js("document.documentElement.classList.toggle('drawer-open');"))
            return
        if self.tab_position in ("left", "right"):
            self.tab_position = "top"
            self.tab_style = "separate"
            self.layout = "top"
        else:
            self.tab_position = "left"
            self.tab_style = "vertical"
            self.layout = "left"
        self._resize_active_views()
        self._push_shell_state()

    def _handle_ipc(self, message: str) -> None:
        try:
            data = json.loads(message)
        except Exception:
            return
        cmd = str(data.get("cmd") or "")
        self.shell.post_to_main(lambda d=data, c=cmd: self._dispatch_ipc(c, d))

    def _dispatch_ipc(self, cmd: str, data: dict) -> None:
        if cmd == "shell_ready":
            self._shell_ready = True
            self._push_shell_state(force=True)
            self.monitor.maybe_flush(force=True)
        elif cmd == "auth_bridge":
            result = self.auth_bridge.dispatch(
                data,
                caller_origin=str(data.get("origin") or ""),
                is_top_frame=data.get("isTopFrame") is True,
            )
            payload = json.dumps(result.to_dict(), separators=(",", ":"))
            if self._shell_view is not None and not self._closing:
                try:
                    self._shell_view.eval_js(f"window.__catAuthBridgeResult && window.__catAuthBridgeResult({payload});")
                except Exception:
                    pass
        elif cmd == "window_close":
            self.shell.close()
        elif cmd == "window_minimize":
            self.shell.minimize()
        elif cmd == "window_zoom":
            self.shell.toggle_maximize()
        elif cmd == "window_drag":
            self.shell.start_drag()
        elif cmd == "navigate":
            self.navigate_active(str(data.get("url") or ""))
        elif cmd == "page_load_error":
            err_tid = str(data.get("tab_id") or self.active_tab_id)
            err_url = str(data.get("url") or "")
            err_code = str(data.get("code") or "ERR_CONNECTION_FAILED").upper()
            if "DISCONNECTED" in err_code:
                err_kind = "offline"
            elif "NAME_NOT_RESOLVED" in err_code or "INVALID" in err_code:
                err_kind = "invalid"
            else:
                err_kind = "network"
            self._apply_error_page(err_tid, None, err_url, err_kind, err_code)
        elif cmd == "history_suggest":
            q = str(data.get("q") or "")
            target_id = str(data.get("target") or "addr")
            items = self.history.suggest(q, limit=7)
            payload = json.dumps({"target": target_id, "query": q, "items": items}, separators=(",", ":"))
            if self._shell_view is not None and not self._closing:
                try:
                    self._shell_view.eval_js(f"window.__catApplySuggest && window.__catApplySuggest({payload});")
                except Exception:
                    pass
        elif cmd == "history_delete":
            key = str(data.get("key") or "")
            target_id = str(data.get("target") or "addr")
            q = str(data.get("q") or "")
            if key:
                self.history.remove(key)
            items = self.history.suggest(q, limit=7)
            payload = json.dumps({"target": target_id, "query": q, "items": items}, separators=(",", ":"))
            if self._shell_view is not None and not self._closing:
                try:
                    self._shell_view.eval_js(f"window.__catApplySuggest && window.__catApplySuggest({payload});")
                except Exception:
                    pass
        elif cmd == "history_clear":
            target_id = str(data.get("target") or "addr")
            self.history.clear()
            items = self.history.suggest("", limit=7)
            payload = json.dumps({"target": target_id, "query": "", "items": items}, separators=(",", ":"))
            if self._shell_view is not None and not self._closing:
                try:
                    self._shell_view.eval_js(f"window.__catApplySuggest && window.__catApplySuggest({payload});")
                except Exception:
                    pass
        elif cmd == "suggest_state":
            nxt = bool(data.get("open", False))
            if nxt != self.suggest_open:
                self.suggest_open = nxt
                self._resize_active_views()
        elif cmd == "new_tab":
            self.new_tab(NEWTAB_URL, switch=True)
        elif cmd == "switch_tab":
            self.switch_tab(str(data.get("id") or ""))
        elif cmd == "close_tab":
            self.close_tab(str(data.get("id") or ""))
        elif cmd == "layout_sync":
            ts = str(data.get("tab_style") or self.tab_style)
            tp = str(data.get("tab_position") or self.tab_position)
            if ts in ("separate", "compact", "vertical"):
                self.tab_style = ts
            if tp in ("top", "bottom", "left", "right"):
                self.tab_position = tp
                if not self.shell.is_drawer_mode:
                    self.layout = tp
            if "rail_w" in data:
                try:
                    self.rail_w = max(48, min(280, int(data["rail_w"])))
                except Exception:
                    pass
            if "rail_expanded" in data:
                self.rail_expanded = bool(data["rail_expanded"])
            if "rail_pinned" in data:
                self.rail_pinned = bool(data["rail_pinned"])
            if "popover_open" in data:
                self.popover_open = bool(data["popover_open"])
            if "agent_open" in data:
                self.agent_open = bool(data["agent_open"])
            if "tm_open" in data:
                self.tm_open = bool(data["tm_open"])
                if self.tm_open:
                    self._tm_tick_counter = 0
                    self._push_task_snapshot()
            if "adaptive_dark" in data:
                self.adaptive_dark = bool(data["adaptive_dark"])
            if "search_engine" in data:
                self._save_search_engine(str(data["search_engine"] or DEFAULT_SEARCH_ENGINE))
            self._resize_active_views()
        elif cmd == "set_search_engine":
            eng = self._save_search_engine(str(data.get("engine") or DEFAULT_SEARCH_ENGINE))
            self._push_shell_state(force=True)
            label = "Google" if eng == "google" else "DuckDuckGo"
            if self._shell_view is not None and not self._closing:
                try:
                    self._shell_view.eval_js(f"window.__catToast && window.__catToast({json.dumps('Search engine: ' + label)});")
                except Exception:
                    pass
        elif cmd == "show_ctx_menu":
            cx = int(round(float(data.get("x") or 0)))
            cy = int(round(float(data.get("y") or 0)))
            tab_id = str(data.get("tab_id") or "")
            self._show_native_context_menu(cx, cy, tab_id=tab_id)
        elif cmd == "tm_refresh":
            self._push_task_snapshot()
        elif cmd == "install_app":
            ok, msg = install_browser_as_app()
            payload = json.dumps(msg, ensure_ascii=False)
            if self._shell_view is not None and not self._closing:
                try:
                    self._shell_view.eval_js(f"window.__catToast && window.__catToast({payload});")
                except Exception:
                    pass
            if self.tm_open:
                self._push_task_snapshot(toast=msg)
        elif cmd == "tm_pause":
            self.tm_paused = bool(data.get("paused", not self.tm_paused))
            self._push_task_snapshot()
        elif cmd == "tm_free_idle":
            res = WryTaskMonitor.free_idle_memory(self)
            self._push_shell_state()
            self._push_task_snapshot(toast=f"Evicted {res['destroyed']} idle view(s) · {res['after_live']} live")
        elif cmd == "tm_end_process":
            try:
                pid = int(data.get("pid") or 0)
            except (TypeError, ValueError):
                pid = 0
            ok, msg = terminate_owned_child_process(pid) if pid > 0 else (False, "Invalid PID")
            self._push_task_snapshot(toast=msg if ok else f"Blocked: {msg}")
        elif cmd == "tm_dehydrate_tab":
            tid = str(data.get("id") or "")
            if tid and tid in self._live_views:
                if tid == self.active_tab_id:
                    other = next((t.id for t in self.tabs if t.id != tid), None)
                    self._destroy_live_view(tid)
                    if other:
                        self.switch_tab(other)
                    else:
                        self.new_tab(NEWTAB_URL, switch=True)
                else:
                    self._destroy_live_view(tid)
                self._push_shell_state()
                self._push_task_snapshot(toast=f"Dehydrated tab {tid}")
        elif cmd == "tm_cancel_agent":
            aid = str(data.get("id") or "")
            if aid:
                self.monitor.remove(aid)
                self.monitor.maybe_flush(force=True)
                self._push_task_snapshot(toast=f"Removed agent {aid}")
        elif cmd == "set_adaptive_dark":
            self.adaptive_dark = bool(data.get("enabled", False))
            js = self._adaptive_dark_js(self.adaptive_dark)
            for v in self._live_views.values():
                try:
                    v.eval_js(js)
                except Exception:
                    pass
        elif cmd == "theme_sync":
            t = str(data.get("theme") or "").strip().lower()
            if t in ("light", "dark"):
                self.theme_mode = t
                for tid in list(getattr(self, "_tab_error_state", {}).keys()):
                    wv = self._live_views.get(tid)
                    if wv is not None:
                        try:
                            wv.eval_js(f"window.__catSetTheme && window.__catSetTheme({json.dumps(t)});")
                        except Exception:
                            pass
        elif cmd == "toggle_tabs_layout":
            self.toggle_tabs_layout()
        elif cmd == "toggle_agent_drawer":
            self.agent_open = not self.agent_open
            self._resize_active_views()
            self._push_shell_state()
            self.monitor.maybe_flush(force=True)
        elif cmd == "back":
            wv = self._live_views.get(self.active_tab_id)
            if wv is not None:
                wv.eval_js("history.back();")
        elif cmd == "forward":
            wv = self._live_views.get(self.active_tab_id)
            if wv is not None:
                wv.eval_js("history.forward();")
        elif cmd == "reload":
            rec = self.active_tab()
            if rec is not None and rec.id in self._tab_error_state:
                target = str(self._tab_error_state[rec.id].get("url") or rec.url)
                self.navigate_active(target)
                return
            wv = self._live_views.get(self.active_tab_id)
            if wv is not None:
                wv.reload()
        elif cmd == "agent_submit":
            target = str(data.get("url") or "").strip()
            if target:
                self.agent_pool.submit_research(target)
        elif cmd == "agent_handoff":
            target = str(data.get("url") or "").strip()
            if is_url_allowed(target):
                self.agent_open = False
                self._resize_active_views()
                self.new_tab(target, switch=True)

    # ── Periodic sync & teardown ──────────────────────────────────────────

    def _on_agent_snapshot(self, payload_json: str) -> None:
        if self._shell_view is None or self._closing:
            return
        safe_json = mask_fomoji_text(payload_json)
        self.shell.post_to_main(
            lambda js=f"window.__catApplyAgents && window.__catApplyAgents({safe_json});": (
                self._shell_view.eval_js(js) if self._shell_view and not self._closing else None
            )
        )

    def _push_task_snapshot(self, toast: str = "") -> None:
        if self._shell_view is None or self._closing:
            return
        snap = self.task_monitor.collect(self)
        if toast:
            snap["toast"] = toast
        payload = json.dumps(snap, separators=(",", ":"))
        try:
            self._shell_view.eval_js(f"window.__catApplyTasks && window.__catApplyTasks({payload});")
        except Exception:
            pass

    def _on_tick_200ms(self) -> None:
        if self._closing:
            return
        now = time.monotonic()
        for tid, deadline in list(self._pending_reveal.items()):
            if now >= deadline:
                self._reveal_if_active(tid)
        for tid, deadline in list(getattr(self, "_pending_err_reapply", {}).items()):
            if now >= deadline:
                self._pending_err_reapply.pop(tid, None)
                err_st = getattr(self, "_tab_error_state", {}).get(tid)
                if err_st is not None and err_st.get("reapplied", 0) < 2:
                    err_st["reapplied"] = err_st.get("reapplied", 0) + 1
                    self._inject_error_html(tid, err_st["url"], err_st["kind"], err_st["code"])
        if self._resize_pending:
            self._resize_pending = False
            self._resize_active_views(force=True)
        try:
            self.history.flush()
        except Exception:
            pass
        self.monitor.maybe_flush()
        if self.tm_open and not self.tm_paused:
            self._tm_tick_counter += 1
            if self._tm_tick_counter >= 5:
                self._tm_tick_counter = 0
                self._push_task_snapshot()

    def _push_shell_state(self, *, force: bool = False) -> None:
        if self._shell_view is None or self._closing:
            return
        rec = self.active_tab()
        show_ntp = (rec is None or rec.url == NEWTAB_URL)
        active_is_fomoji = bool(rec and is_fomoji_url(rec.url))
        tabs_safe = []
        for t in self.tabs:
            d = t.dehydrated()
            d["title"] = mask_fomoji_text(str(d.get("title") or "New Tab"))
            d["display_url"] = format_display_url(str(d.get("url") or ""))
            d["url"] = d["display_url"] or NEWTAB_URL
            tabs_safe.append(d)
        payload = {
            "layout": self.layout,
            "active_id": self.active_tab_id,
            "active_url_display": "" if show_ntp else format_display_url(rec.url if rec else ""),
            "is_fomoji": active_is_fomoji,
            "show_ntp": show_ntp,
            "agent_open": self.agent_open,
            "tm_open": self.tm_open,
            "search_engine": getattr(self, "search_engine", DEFAULT_SEARCH_ENGINE),
            "native_ctx_menu": (sys.platform == "win32"),
            "tabs": tabs_safe,
        }
        sig = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        shell_ready = bool(getattr(self, "_shell_ready", True))
        if not force and not shell_ready:
            return
        if not force and sig == self._last_state_sig:
            return
        try:
            self._shell_view.eval_js(f"window.__catApplyState && window.__catApplyState({sig});")
            self._last_state_sig = sig
        except Exception:
            pass

    def _resize_active_views(self, *, force: bool = False) -> None:
        w, h = self.shell.client_size()
        shell_sz = (int(w), int(h))
        if self._shell_view is not None and (force or shell_sz != self._last_shell_size):
            self._last_shell_size = shell_sz
            try:
                self._shell_view.set_bounds(0, 0, w, h)
            except Exception:
                pass
        wv = self._live_views.get(self.active_tab_id)
        if wv is not None:
            x, y, cw, ch = self._content_bounds()
            bkey = (int(round(x)), int(round(y)), int(round(cw)), int(round(ch)))
            if force or bkey != self._last_content_bounds:
                self._last_content_bounds = bkey
                try:
                    wv.set_bounds(x, y, cw, ch)
                except Exception:
                    pass

    def _on_resize(self, _w: int, _h: int) -> None:
        now = time.monotonic()
        if (now - self._last_resize_ts) < 0.016:
            self._resize_pending = True
            return
        self._last_resize_ts = now
        self._resize_pending = False
        self._resize_active_views()

    def _show_native_context_menu(self, x: int, y: int, tab_id: str = "") -> None:
        """Display a native Win32 popup menu above all child WebView2 HWNDs.

        Prevents HTML dropdown clipping/slicing behind live tab WebView2 HWNDs
        while keeping identical actions across homepage, vertical rail, horizontal
        strip, and toolbar New Tab / Tabs buttons.
        """
        if sys.platform != "win32":
            return
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            hwnd = wintypes.HWND(int(self.shell.handle))
            dpi = float(getattr(self.shell, "dpi_scale", 1.0) or 1.0)
            pt = wintypes.POINT(int(round(x * dpi)), int(round(y * dpi)))
            user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
            user32.ClientToScreen(hwnd, ctypes.byref(pt))

            user32.CreatePopupMenu.restype = wintypes.HMENU
            user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
            user32.TrackPopupMenuEx.argtypes = [
                wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.HWND, ctypes.c_void_p,
            ]
            user32.TrackPopupMenuEx.restype = ctypes.c_int
            user32.DestroyMenu.argtypes = [wintypes.HMENU]
            user32.SetForegroundWindow.argtypes = [wintypes.HWND]

            MF_STRING = 0x0000
            MF_SEPARATOR = 0x0800
            TPM_RETURNCMD = 0x0100
            TPM_RIGHTBUTTON = 0x0002
            TPM_NONOTIFY = 0x0080

            ID_INSTALL = 101
            ID_ADD_HOME = 102
            ID_NEW_TAB = 103
            ID_CLOSE_TAB = 104
            ID_TASK_MGR = 105

            hmenu = user32.CreatePopupMenu()
            if not hmenu:
                return
            try:
                user32.AppendMenuW(hmenu, MF_STRING, ID_INSTALL, "Install CAT Browser as App")
                user32.AppendMenuW(hmenu, MF_STRING, ID_ADD_HOME, "Add to Home Screen")
                user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
                user32.AppendMenuW(hmenu, MF_STRING, ID_NEW_TAB, "New Tab\tCtrl+T")
                if tab_id:
                    user32.AppendMenuW(hmenu, MF_STRING, ID_CLOSE_TAB, "Close Tab")
                user32.AppendMenuW(hmenu, MF_STRING, ID_TASK_MGR, "Task Manager\tShift+Esc")
                user32.SetForegroundWindow(hwnd)
                chosen = int(user32.TrackPopupMenuEx(hmenu, TPM_RETURNCMD | TPM_RIGHTBUTTON | TPM_NONOTIFY, pt.x, pt.y, hwnd, None) or 0)
            finally:
                user32.DestroyMenu(hmenu)

            if chosen in (ID_INSTALL, ID_ADD_HOME):
                self._dispatch_ipc("install_app", {})
            elif chosen == ID_NEW_TAB:
                self.new_tab(NEWTAB_URL, switch=True)
            elif chosen == ID_CLOSE_TAB and tab_id:
                self.close_tab(tab_id)
            elif chosen == ID_TASK_MGR:
                self.tm_open = not self.tm_open
                self._resize_active_views()
                self._push_shell_state()
                if self.tm_open:
                    self._tm_tick_counter = 0
                    self._push_task_snapshot()
        except Exception:
            logger.exception("Native context menu failed")

    def _on_close(self) -> None:
        if self._closing:
            return
        self._closing = True
        try:
            self.history.flush(force=True)
        except Exception:
            pass
        self.agent_pool.stop()
        for tid in list(self._live_views.keys()):
            self._destroy_live_view(tid)
        if self._shell_view is not None:
            try:
                self._shell_view.clear_ipc_handler()
            except Exception:
                pass
            try:
                self._shell_view.close()
            except Exception:
                pass
            self._shell_view = None

    def run(self) -> int:
        return self.shell.run()


def _find_unpackaged_python312_home() -> str:
    """Locate a non-WindowsApps Python 3.12 runtime directory containing python312.dll."""
    local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
    candidates: List[str] = []
    env_h = os.environ.get("CAT_PYTHON_HOME", "").strip()
    if env_h:
        candidates.append(env_h)
    candidates.append(sys.base_prefix or "")
    candidates.extend([
        os.path.join(local_app, "Programs", "CAT", "python"),
        os.path.join(local_app, "Programs", "Python", "Python312"),
        r"C:\Python312",
        r"C:\Program Files\Python312",
    ])
    for d in candidates:
        if (
            d
            and "windowsapps" not in d.lower()
            and os.path.isfile(os.path.join(d, "python312.dll"))
        ):
            return os.path.abspath(d)
    return ""


def _stamp_shortcut_app_id(lnk_path: str, app_id: str = "CAT.Browser.App.v1") -> bool:
    """Write System.AppUserModel.ID onto a Windows .lnk shortcut via IPropertyStore."""
    if sys.platform != "win32" or not os.path.isfile(lnk_path):
        return False
    try:
        import ctypes
        from ctypes import wintypes

        ole32 = ctypes.windll.ole32
        shell32 = ctypes.windll.shell32
        ole32.CoInitialize(None)

        class _GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        class _PROPERTYKEY(ctypes.Structure):
            _fields_ = [("fmtid", _GUID), ("pid", wintypes.DWORD)]

        class _PROPVARIANT(ctypes.Structure):
            _fields_ = [
                ("vt", wintypes.WORD),
                ("wReserved1", wintypes.WORD),
                ("wReserved2", wintypes.WORD),
                ("wReserved3", wintypes.WORD),
                ("ptr", ctypes.c_void_p),
                ("pad", ctypes.c_uint64),
            ]

        def _guid(s: str) -> _GUID:
            g = _GUID()
            ole32.CLSIDFromString.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(_GUID)]
            ole32.CLSIDFromString.restype = ctypes.c_long
            ole32.CLSIDFromString(s, ctypes.byref(g))
            return g

        iid_ps = _guid("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")
        fmtid_aumid = _guid("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}")
        store_ptr = ctypes.c_void_p()
        shell32.SHGetPropertyStoreFromParsingName.argtypes = [
            wintypes.LPCWSTR, ctypes.c_void_p, wintypes.DWORD,
            ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p),
        ]
        shell32.SHGetPropertyStoreFromParsingName.restype = ctypes.c_long
        # GPS_READWRITE = 0x2
        hr = shell32.SHGetPropertyStoreFromParsingName(
            os.path.abspath(lnk_path), None, 2, ctypes.byref(iid_ps), ctypes.byref(store_ptr)
        )
        if hr != 0 or not store_ptr.value:
            return False

        vtbl = ctypes.cast(store_ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        _SetValue = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(_PROPERTYKEY), ctypes.POINTER(_PROPVARIANT)
        )(vtbl[6])
        _Commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtbl[7])
        _Release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])

        buf = ctypes.create_unicode_buffer(app_id)
        pv = _PROPVARIANT()
        pv.vt = 31  # VT_LPWSTR
        pv.ptr = ctypes.cast(buf, ctypes.c_void_p)
        pk = _PROPERTYKEY(fmtid_aumid, 5)
        hr_set = _SetValue(store_ptr, ctypes.byref(pk), ctypes.byref(pv))
        hr_com = _Commit(store_ptr) if hr_set >= 0 else hr_set
        _Release(store_ptr)
        return hr_com >= 0
    except Exception:
        return False


def _register_windows_browser_app(exe_path: str, ico_path: str, app_root: str, uninstall_cmd: str) -> None:
    """Register CAT Browser in HKCU as a real Windows app and web browser (zero UAC)."""
    if sys.platform != "win32":
        return
    import winreg

    icon_ref = f"{exe_path},0" if os.path.isfile(exe_path) else f"{ico_path},0"
    open_cmd = f'"{exe_path}" "%1"'

    def _set(root, subkey: str, name: str, value, kind=winreg.REG_SZ) -> None:
        with winreg.CreateKeyEx(root, subkey, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, kind, value)

    # 1. Installed Apps (Settings -> Apps -> Installed apps)
    uninst_key = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\CATBrowser"
    _set(winreg.HKEY_CURRENT_USER, uninst_key, "DisplayName", "CAT Browser")
    _set(winreg.HKEY_CURRENT_USER, uninst_key, "DisplayIcon", icon_ref)
    _set(winreg.HKEY_CURRENT_USER, uninst_key, "DisplayVersion", "1.0.0")
    _set(winreg.HKEY_CURRENT_USER, uninst_key, "Publisher", "CAT")
    _set(winreg.HKEY_CURRENT_USER, uninst_key, "InstallLocation", app_root)
    _set(winreg.HKEY_CURRENT_USER, uninst_key, "URLInfoAbout", "https://catx.vercel.app")
    _set(winreg.HKEY_CURRENT_USER, uninst_key, "NoModify", 1, winreg.REG_DWORD)
    _set(winreg.HKEY_CURRENT_USER, uninst_key, "NoRepair", 1, winreg.REG_DWORD)
    _set(winreg.HKEY_CURRENT_USER, uninst_key, "UninstallString", f'"{uninstall_cmd}"')

    # 2. ProgId for URLs and HTML files
    prog_id = r"Software\Classes\CATBrowserHTML"
    _set(winreg.HKEY_CURRENT_USER, prog_id, "", "CAT Browser HTML Document")
    _set(winreg.HKEY_CURRENT_USER, prog_id, "FriendlyTypeName", "CAT Browser HTML Document")
    _set(winreg.HKEY_CURRENT_USER, prog_id, "URL Protocol", "")
    _set(winreg.HKEY_CURRENT_USER, prog_id + r"\Application", "ApplicationName", "CAT Browser")
    _set(winreg.HKEY_CURRENT_USER, prog_id + r"\Application", "ApplicationDescription", "Lightweight Agent-Ready Web Browser")
    _set(winreg.HKEY_CURRENT_USER, prog_id + r"\Application", "ApplicationIcon", icon_ref)
    _set(winreg.HKEY_CURRENT_USER, prog_id + r"\DefaultIcon", "", icon_ref)
    _set(winreg.HKEY_CURRENT_USER, prog_id + r"\shell\open\command", "", open_cmd)

    # 3. Applications\CATBrowser.exe (Open With & Taskbar identity)
    app_key = r"Software\Classes\Applications\CATBrowser.exe"
    _set(winreg.HKEY_CURRENT_USER, app_key, "FriendlyAppName", "CAT Browser")
    _set(winreg.HKEY_CURRENT_USER, app_key + r"\DefaultIcon", "", icon_ref)
    _set(winreg.HKEY_CURRENT_USER, app_key + r"\SupportedTypes", ".htm", "")
    _set(winreg.HKEY_CURRENT_USER, app_key + r"\SupportedTypes", ".html", "")
    _set(winreg.HKEY_CURRENT_USER, app_key + r"\shell\open\command", "", open_cmd)

    # 4. StartMenuInternet & RegisteredApplications (Settings -> Apps -> Default apps)
    smi_key = r"Software\Clients\StartMenuInternet\CATBrowser"
    _set(winreg.HKEY_CURRENT_USER, smi_key, "", "CAT Browser")
    _set(winreg.HKEY_CURRENT_USER, smi_key + r"\DefaultIcon", "", icon_ref)
    _set(winreg.HKEY_CURRENT_USER, smi_key + r"\shell\open\command", "", f'"{exe_path}"')
    cap_key = smi_key + r"\Capabilities"
    _set(winreg.HKEY_CURRENT_USER, cap_key, "ApplicationName", "CAT Browser")
    _set(winreg.HKEY_CURRENT_USER, cap_key, "ApplicationDescription", "CAT Browser — Lightweight Agent-Ready Web Browser")
    _set(winreg.HKEY_CURRENT_USER, cap_key, "ApplicationIcon", icon_ref)
    _set(winreg.HKEY_CURRENT_USER, cap_key + r"\Startmenu", "StartMenuInternet", "CATBrowser")
    _set(winreg.HKEY_CURRENT_USER, cap_key + r"\URLAssociations", "http", "CATBrowserHTML")
    _set(winreg.HKEY_CURRENT_USER, cap_key + r"\URLAssociations", "https", "CATBrowserHTML")
    _set(winreg.HKEY_CURRENT_USER, cap_key + r"\FileAssociations", ".htm", "CATBrowserHTML")
    _set(winreg.HKEY_CURRENT_USER, cap_key + r"\FileAssociations", ".html", "CATBrowserHTML")
    _set(winreg.HKEY_CURRENT_USER, r"Software\RegisteredApplications", "CATBrowser", cap_key)


def _install_macos_app(app_root: str, lib_dir: str, py_exe: str, pkg_png: str) -> tuple[bool, str]:
    """Create ~/Applications/CAT Browser.app bundle with Info.plist, launcher, and icon."""
    import shutil
    import stat

    apps_dir = os.path.join(os.path.expanduser("~"), "Applications")
    bundle = os.path.join(apps_dir, "CAT Browser.app")
    contents = os.path.join(bundle, "Contents")
    macos_dir = os.path.join(contents, "MacOS")
    res_dir = os.path.join(contents, "Resources")
    os.makedirs(macos_dir, exist_ok=True)
    os.makedirs(res_dir, exist_ok=True)

    icon_file = "cat_browser.png"
    if pkg_png and os.path.isfile(pkg_png):
        icns_dst = os.path.join(res_dir, "cat_browser.icns")
        try:
            from PIL import Image
            Image.open(pkg_png).convert("RGBA").save(icns_dst, format="ICNS")
            icon_file = "cat_browser.icns"
        except Exception:
            shutil.copy2(pkg_png, os.path.join(res_dir, "cat_browser.png"))

    plist = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>CAT Browser</string>
  <key>CFBundleDisplayName</key><string>CAT Browser</string>
  <key>CFBundleIdentifier</key><string>com.cat.browser</string>
  <key>CFBundleVersion</key><string>1.0.0</string>
  <key>CFBundleShortVersionString</key><string>1.0.0</string>
  <key>CFBundleExecutable</key><string>CAT Browser</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleIconFile</key><string>{icon_file}</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>CFBundleURLTypes</key>
  <array>
    <dict>
      <key>CFBundleURLName</key><string>Web URL</string>
      <key>CFBundleURLSchemes</key>
      <array><string>http</string><string>https</string></array>
    </dict>
  </array>
  <key>CFBundleDocumentTypes</key>
  <array>
    <dict>
      <key>CFBundleTypeName</key><string>HTML Document</string>
      <key>CFBundleTypeRole</key><string>Viewer</string>
      <key>CFBundleTypeExtensions</key>
      <array><string>html</string><string>htm</string></array>
    </dict>
  </array>
</dict>
</plist>
"""
    with open(os.path.join(contents, "Info.plist"), "w", encoding="utf-8") as f:
        f.write(plist)

    exec_path = os.path.join(macos_dir, "CAT Browser")
    runner = py_exe or "python3"
    with open(exec_path, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\n")
        f.write(f'export PYTHONPATH="{lib_dir}:${{PYTHONPATH:-}}"\n')
        f.write(f'exec "{runner}" -m calc_terminal.browser_gui "$@"\n')
    os.chmod(exec_path, os.stat(exec_path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return True, f"✓ CAT Browser installed at {bundle}"


def _install_linux_app(lib_dir: str, py_exe: str, pkg_png: str) -> tuple[bool, str]:
    """Create ~/.local/bin/cat-browser, icon, and freedesktop .desktop browser entry."""
    import shutil
    import stat

    home = os.path.expanduser("~")
    bin_dir = os.path.join(home, ".local", "bin")
    apps_dir = os.path.join(home, ".local", "share", "applications")
    icon_dir = os.path.join(home, ".local", "share", "icons", "hicolor", "256x256", "apps")
    for d in (bin_dir, apps_dir, icon_dir):
        os.makedirs(d, exist_ok=True)

    launcher = os.path.join(bin_dir, "cat-browser")
    runner = py_exe or "python3"
    with open(launcher, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\n")
        f.write(f'export PYTHONPATH="{lib_dir}:${{PYTHONPATH:-}}"\n')
        f.write(f'exec "{runner}" -m calc_terminal.browser_gui "$@"\n')
    os.chmod(launcher, os.stat(launcher).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    icon_name = "cat-browser"
    if pkg_png and os.path.isfile(pkg_png):
        dst_icon = os.path.join(icon_dir, "cat-browser.png")
        try:
            from PIL import Image
            Image.open(pkg_png).convert("RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(dst_icon)
        except Exception:
            shutil.copy2(pkg_png, dst_icon)
        icon_name = dst_icon

    desktop_path = os.path.join(apps_dir, "cat-browser.desktop")
    desktop_content = (
        "[Desktop Entry]\n"
        "Version=1.0\n"
        "Type=Application\n"
        "Name=CAT Browser\n"
        "Comment=Lightweight Agent-Ready Web Browser\n"
        f"Exec={launcher} %u\n"
        f"Icon={icon_name}\n"
        "Terminal=false\n"
        "Categories=Network;WebBrowser;\n"
        "MimeType=x-scheme-handler/http;x-scheme-handler/https;text/html;\n"
        "StartupWMClass=CATBrowser\n"
    )
    with open(desktop_path, "w", encoding="utf-8") as f:
        f.write(desktop_content)
    return True, f"✓ CAT Browser installed at {desktop_path}"


def install_browser_as_app() -> tuple[bool, str]:
    """Build/install CAT Browser as a real desktop app & web browser on Windows, macOS, and Linux."""
    try:
        import glob
        import shutil
        import subprocess
        from pathlib import Path
        from ..terminal_identity import get_browser_icon_path

        local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
        app_root = os.path.join(local_app, "Programs", "CAT")
        bin_dir = os.path.join(app_root, "bin")
        lib_dir = os.path.join(app_root, "lib")
        pkg_dir = Path(__file__).resolve().parent
        pkg_png = str(pkg_dir.parent / "cat_browser.png")
        py_exe = sys.executable or "python"

        if sys.platform == "darwin":
            return _install_macos_app(app_root, lib_dir, py_exe, pkg_png)
        if sys.platform != "win32":
            return _install_linux_app(lib_dir, py_exe, pkg_png)

        os.makedirs(bin_dir, exist_ok=True)
        launcher = os.path.join(bin_dir, "cat-browser.cmd")
        native_exe = os.path.join(app_root, "CATBrowser.exe")
        runtime_cfg = os.path.join(app_root, "browser_runtime.json")
        uninstall_cmd = os.path.join(app_root, "uninstall-cat-browser.cmd")

        # Keep a permanent copy of the verified multi-res ICO beside the app launcher.
        pkg_ico = pkg_dir.parent / "cat_browser.ico"
        src_ico = get_browser_icon_path() or (str(pkg_ico) if pkg_ico.is_file() else "")
        permanent_ico = os.path.join(app_root, "cat_browser.ico")
        if src_ico and os.path.isfile(src_ico) and os.path.getsize(src_ico) > 0:
            try:
                if os.path.abspath(src_ico) != os.path.abspath(permanent_ico):
                    shutil.copy2(src_ico, permanent_ico)
            except Exception:
                permanent_ico = src_ico
        ico = permanent_ico if (os.path.isfile(permanent_ico) and os.path.getsize(permanent_ico) > 0) else src_ico

        pyw_candidate = os.path.join(os.path.dirname(py_exe), "pythonw.exe")
        runner = pyw_candidate if os.path.isfile(pyw_candidate) else py_exe

        # Write runtime config so native CATBrowser.exe hosts Python 3.12 in-process.
        site_pkgs: List[str] = []
        for p in sys.path:
            if p and "site-packages" in p.lower() and os.path.isdir(p) and p not in site_pkgs:
                site_pkgs.append(p)
        py312_home = _find_unpackaged_python312_home()
        with open(runtime_cfg, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "python_home": py312_home,
                    "pythonw_exe": runner,
                    "site_packages": site_pkgs,
                },
                f,
                indent=2,
            )

        # Compile native CATBrowser.exe using built-in Windows .NET csc.exe (zero bloat).
        cs_src = pkg_dir / "native" / "CATBrowserLauncher.cs"
        csc_candidates = sorted(
            glob.glob(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Microsoft.NET", "Framework64", "v4.*", "csc.exe")),
            reverse=True,
        )
        built_exe = False
        if cs_src.is_file() and csc_candidates:
            need_build = (
                not os.path.isfile(native_exe)
                or os.path.getmtime(str(cs_src)) > os.path.getmtime(native_exe)
                or (ico and os.path.isfile(ico) and os.path.getmtime(ico) > os.path.getmtime(native_exe))
            )
            if need_build:
                cmd = [
                    csc_candidates[0],
                    "/nologo",
                    "/target:winexe",
                    "/platform:x64",
                    "/optimize+",
                    f"/out:{native_exe}",
                ]
                if ico and os.path.isfile(ico):
                    cmd.append(f"/win32icon:{ico}")
                cmd.append(str(cs_src))
                cres = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=30,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                if cres.returncode != 0 and not os.path.isfile(native_exe):
                    return False, f"Native host build failed: {(cres.stderr or cres.stdout).strip()[:160]}"
            built_exe = os.path.isfile(native_exe)

        target_path = native_exe if built_exe else launcher
        icon_target = native_exe if built_exe else ico

        # Update CLI shim cat-browser.cmd to launch CATBrowser.exe when built.
        with open(launcher, "w", encoding="utf-8") as f:
            f.write("@echo off\r\n")
            if built_exe:
                f.write(f'start "" "{native_exe}" %*\r\n')
            else:
                f.write(f'set "PYTHONPATH={lib_dir};%PYTHONPATH%"\r\n')
                f.write(f'start "" "{runner}" -m calc_terminal.browser_gui %*\r\n')

        # Safe uninstaller removing only shortcuts, HKCU registration, and launcher exe.
        with open(uninstall_cmd, "w", encoding="utf-8") as f:
            f.write("@echo off\r\n")
            f.write('reg delete "HKCU\\Software\\Clients\\StartMenuInternet\\CATBrowser" /f >nul 2>&1\r\n')
            f.write('reg delete "HKCU\\Software\\RegisteredApplications" /v "CATBrowser" /f >nul 2>&1\r\n')
            f.write('reg delete "HKCU\\Software\\Classes\\CATBrowserHTML" /f >nul 2>&1\r\n')
            f.write('reg delete "HKCU\\Software\\Classes\\Applications\\CATBrowser.exe" /f >nul 2>&1\r\n')
            f.write('reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\CATBrowser" /f >nul 2>&1\r\n')
            f.write('del "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\CAT Browser.lnk" >nul 2>&1\r\n')
            f.write('del "%USERPROFILE%\\OneDrive\\Desktop\\CAT Browser.lnk" >nul 2>&1\r\n')
            f.write('del "%USERPROFILE%\\Desktop\\CAT Browser.lnk" >nul 2>&1\r\n')
            f.write(f'del "{native_exe}" >nul 2>&1\r\n')
            f.write(f'del "{runtime_cfg}" >nul 2>&1\r\n')
            f.write("echo CAT Browser app registration removed.\r\n")

        # Register as a real Windows app & web browser in HKCU.
        if built_exe:
            _register_windows_browser_app(native_exe, ico, app_root, uninstall_cmd)

        ps_script = (
            "$ws = New-Object -ComObject WScript.Shell; "
            "$desk = [Environment]::GetFolderPath('Desktop'); "
            "$sm = [Environment]::GetFolderPath('Programs'); "
            "$paths = @(); "
            "foreach ($dir in @($desk, $sm)) { "
            "  if ($dir -and (Test-Path $dir)) { "
            "    $p = Join-Path $dir 'CAT Browser.lnk'; "
            "    $lnk = $ws.CreateShortcut($p); "
            f"    $lnk.TargetPath = '{target_path.replace(chr(39), chr(39)*2)}'; "
            "    $lnk.WorkingDirectory = $env:USERPROFILE; "
            "    $lnk.WindowStyle = 1; "
            "    $lnk.Description = 'CAT Browser — Lightweight Agent-Ready Web Browser'; "
            + (f"    $lnk.IconLocation = '{icon_target.replace(chr(39), chr(39)*2)},0'; " if icon_target and os.path.isfile(icon_target) else "")
            + "    $lnk.Save(); "
            "    $paths += $p; "
            "  } "
            "}; $paths -join '|'"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode != 0:
            return False, f"Shortcut error: {(res.stderr or res.stdout).strip()[:120]}"

        for lnk in (res.stdout or "").strip().split("|"):
            if lnk.strip():
                _stamp_shortcut_app_id(lnk.strip(), "CAT.Browser.App.v1")

        # Flush Windows Explorer's shortcut/icon & protocol cache.
        try:
            import ctypes
            ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
        except Exception:
            pass
        try:
            subprocess.Popen(
                ["ie4uinit.exe", "-show"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception:
            pass
        return True, "✓ CAT Browser installed as a native Windows app & browser!"
    except Exception as exc:
        return False, f"Install failed: {exc}"


def launch_wry_browser(start_url: str = NEWTAB_URL) -> int:
    browser = CATWryBrowser(start_url=start_url)
    return browser.run()


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    p = argparse.ArgumentParser(description="CAT Browser (wryview OS-native runtime)")
    p.add_argument("url_pos", nargs="?", default=None)
    p.add_argument("--url", default=None)
    args = p.parse_args(argv)
    start = args.url or args.url_pos or NEWTAB_URL
    return launch_wry_browser(start_url=start)


if __name__ == "__main__":
    raise SystemExit(main())
