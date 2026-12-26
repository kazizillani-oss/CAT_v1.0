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
import sys
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Dict, List, Optional

from .agent_pool import AgentResearchPool, AgentWorkflowMonitor
from .history_store import BrowserHistoryStore
from .platform_shell import (
    BasePlatformShell,
    configure_native_runtime_env,
    create_platform_shell,
    default_user_data_dir,
    get_parent_hwnd_kind,
)
from .security_guard import (
    FomojiVaultStore,
    LOCKDOWN_INIT_SCRIPT,
    ProcessFailedGuard,
    ProcessFailedKind,
    fomoji_enclave_headers,
    format_display_url,
    is_fomoji_url,
    is_url_allowed,
    mask_fomoji_text,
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
        self.tabs: List[TabRecord] = []
        self.active_tab_id: str = ""
        # Dehydrated-first: at most MAX_LIVE_CONTENT_VIEWS (1 active, max 2 toggling) live WebViews.
        self._live_views: Dict[str, object] = {}
        self._live_order: List[str] = []
        self._pending_reveal: Dict[str, float] = {}
        self._last_shell_size: Optional[tuple[int, int]] = None
        self._last_content_bounds: Optional[tuple[int, int, int, int]] = None
        self._last_state_sig: str = ""
        self._resize_pending: bool = False
        self._last_resize_ts: float = 0.0
        self._closing = False

        self._shell_view = None
        self._create_shell_view()

        self.shell.on_resize = self._on_resize
        self.shell.on_close = self._on_close
        self.shell.on_tick_200ms = self._on_tick_200ms

        initial = normalize_user_input_to_url(start_url) or NEWTAB_URL
        self.new_tab(initial, switch=True)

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
            initialization_script=LOCKDOWN_INIT_SCRIPT,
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
        if event == self._wryview.PageLoadEvent.Finished:
            self._push_shell_state()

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
        self._live_views[rec.id] = wv
        self._touch_live_order(rec.id)
        # 250 ms reveal safety fallback prevents staying hidden on unusual responses.
        self._pending_reveal[rec.id] = time.monotonic() + 0.250
        return wv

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
        if rec is not None and url and is_url_allowed(url):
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
        if wv is not None and self.adaptive_dark:
            try:
                wv.eval_js(self._adaptive_dark_js(True))
            except Exception:
                pass
        if rec is not None:
            self.crash_guard.reset_tab(tab_id, rec.url)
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
        url = normalize_user_input_to_url(raw_clean)
        if not url:
            logger.warning("Rejected blocked URL input: %s", raw_url)
            return
        if raw_clean and url.startswith("https://duckduckgo.com/?q="):
            try:
                self.history.record_search(raw_clean)
            except Exception:
                pass
        elif url != NEWTAB_URL:
            try:
                self.history.record_url(url, "")
            except Exception:
                pass
        rec = self.active_tab()
        if rec is None:
            self.new_tab(url, switch=True)
            return
        rec.url = url
        rec.title = "New Tab" if url == NEWTAB_URL else ("FOMOJI" if is_fomoji_url(url) else url.split("://", 1)[-1][:48])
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
            self._push_shell_state()
            self.monitor.maybe_flush(force=True)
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
            self._resize_active_views()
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
            "tabs": tabs_safe,
        }
        sig = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        if not force and sig == self._last_state_sig:
            return
        self._last_state_sig = sig
        try:
            self._shell_view.eval_js(f"window.__catApplyState && window.__catApplyState({sig});")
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


def install_browser_as_app() -> tuple[bool, str]:
    """Create real CAT Browser desktop and Start Menu app shortcuts using the official logo."""
    try:
        import subprocess
        from ..terminal_identity import get_browser_icon_path

        ico = get_browser_icon_path() or ""
        local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
        bin_dir = os.path.join(local_app, "Programs", "CAT", "bin")
        lib_dir = os.path.join(local_app, "Programs", "CAT", "lib")
        os.makedirs(bin_dir, exist_ok=True)
        launcher = os.path.join(bin_dir, "cat-browser.cmd")

        py_exe = sys.executable or "python"
        pyw_candidate = os.path.join(os.path.dirname(py_exe), "pythonw.exe")
        runner = pyw_candidate if os.path.isfile(pyw_candidate) else py_exe
        if not os.path.isfile(launcher):
            with open(launcher, "w", encoding="utf-8") as f:
                f.write("@echo off\r\n")
                f.write(f'set "PYTHONPATH={lib_dir};%PYTHONPATH%"\r\n')
                f.write(f'start "" "{runner}" -m calc_terminal.browser_gui %*\r\n')

        if sys.platform != "win32":
            return True, f"Launcher ready at {launcher}"

        ps_script = (
            "$ws = New-Object -ComObject WScript.Shell; "
            "$desk = [Environment]::GetFolderPath('Desktop'); "
            "$sm = [Environment]::GetFolderPath('Programs'); "
            "foreach ($dir in @($desk, $sm)) { "
            "  if ($dir -and (Test-Path $dir)) { "
            "    $lnk = $ws.CreateShortcut((Join-Path $dir 'CAT Browser.lnk')); "
            f"    $lnk.TargetPath = '{launcher.replace(chr(39), chr(39)*2)}'; "
            "    $lnk.WorkingDirectory = $env:USERPROFILE; "
            "    $lnk.WindowStyle = 7; "
            "    $lnk.Description = 'CAT Browser — Lightweight Agent-Ready Browser'; "
            + (f"    $lnk.IconLocation = '{ico.replace(chr(39), chr(39)*2)},0'; " if ico and os.path.isfile(ico) else "")
            + "    $lnk.Save(); "
            "  } "
            "}"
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
        return True, "✓ CAT Browser installed to Desktop & Start Menu!"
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
