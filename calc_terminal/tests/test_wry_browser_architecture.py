"""Tests for the wryview-based CAT Browser architecture (zero QtWebEngine, zero extensions)."""

from __future__ import annotations

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from calc_terminal.browser_gui.agent_pool import (
    BLOCKED_AGENT_RESOURCE_TYPES,
    AgentResearchPool,
    AgentWorkflowMonitor,
)
from calc_terminal.browser_gui.platform_shell import (
    WEBVIEW2_SAFE_ARGS,
    AndroidPyWebViewShell,
    default_user_data_dir,
)
from calc_terminal.browser_gui.security_guard import (
    LOCKDOWN_INIT_SCRIPT,
    FomojiVaultStore,
    ProcessFailedGuard,
    ProcessFailedKind,
    is_url_allowed,
    normalize_user_input_to_url,
    render_recovery_card_html,
)
from calc_terminal.browser_gui.shell_ui import (
    LEFT_RAIL_WIDTH,
    TOP_STRIP_HEIGHT,
    make_cat_protocol_handler,
)


def test_url_allowlist_and_denylist():
    assert is_url_allowed("https://catx.vercel.app/") is True
    assert is_url_allowed("http://localhost:3000/home.html?cat=1") is True
    assert is_url_allowed("cat://localhost/shell.html") is True
    assert is_url_allowed("http://cat.localhost/newtab.html") is True

    blocked = [
        "devtools://devtools/bundled/inspector.html",
        "view-source:https://example.com",
        "chrome://settings",
        "chrome-extension://abcdef/popup.html",
        "edge://flags",
        "file:///C:/Windows/System32/drivers/etc/hosts",
        "about:debugging#/runtime/this-firefox",
        "http://localhost:9222/json/list",
        "http://127.0.0.1:9222/",
        "https://catx.vercel.app/internal/debug",
        "https://catx.vercel.app/internal/raw-tokens",
        "https://catx.vercel.app/internal/raw-tokens/abc",
        "javascript:alert(1)",
        "data:text/html,hi",
        "https://example.com/\x00evil",
        "https://example.com\\@evil.com",
    ]
    for bad in blocked:
        assert is_url_allowed(bad) is False, f"Should be blocked: {bad}"

    assert normalize_user_input_to_url("view-source:https://example.com") == ""
    assert normalize_user_input_to_url("about:home") == "cat://localhost/newtab.html"


def test_process_failed_guard_prevents_reopen_loops():
    guard = ProcessFailedGuard(browser_restart_cooldown_s=30.0)

    # Non-fatal kinds: log only, never restart or reload
    for nf in (
        ProcessFailedKind.FrameRenderProcessExited,
        ProcessFailedKind.GpuProcessExited,
        ProcessFailedKind.UtilityProcessExited,
        ProcessFailedKind.SandboxHelperProcessExited,
    ):
        dec = guard.handle(nf, tab_id="t1", url="https://catx.vercel.app/")
        assert dec.action == "log_only"

    # BrowserProcessExited: 1 restart per 30s rate limit
    d1 = guard.handle(
        ProcessFailedKind.BrowserProcessExited,
        tab_id="t1",
        url="https://catx.vercel.app/",
        tab_state={"id": "t1", "title": "CAT", "url": "https://catx.vercel.app/", "scroll_y": 420},
        now=100.0,
    )
    assert d1.action == "restart_browser"
    assert d1.saved_state["scroll_y"] == 420

    d2 = guard.handle(ProcessFailedKind.BrowserProcessExited, tab_id="t1", url="https://catx.vercel.app/", now=110.0)
    assert d2.action == "suppress"

    d3 = guard.handle(ProcessFailedKind.BrowserProcessExited, tab_id="t1", url="https://catx.vercel.app/", now=135.0)
    assert d3.action == "restart_browser"

    # RenderProcessExited: reload once, then static recovery card
    r0 = guard.handle(ProcessFailedKind.RenderProcessExited, tab_id="t2", url="https://catx.vercel.app/", nav_started=False)
    assert r0.action == "show_recovery_card"

    r1 = guard.handle(ProcessFailedKind.RenderProcessExited, tab_id="t2", url="https://catx.vercel.app/", nav_started=True)
    assert r1.action == "reload_tab"

    r2 = guard.handle(ProcessFailedKind.RenderProcessExited, tab_id="t2", url="https://catx.vercel.app/", nav_started=True)
    assert r2.action == "show_recovery_card"
    assert "This tab stopped responding" in render_recovery_card_html("https://catx.vercel.app/", r2.reason)


def test_lockdown_script_and_no_extensions_or_qtwebengine():
    for token in ("contextmenu", "F12", "ctrlKey", "metaKey", "visibilitychange", "__catPauseAnimations"):
        assert token in LOCKDOWN_INIT_SCRIPT
    assert "--disable-extensions" in WEBVIEW2_SAFE_ARGS
    assert "--disable-component-extensions-with-background-pages" in WEBVIEW2_SAFE_ARGS
    assert BLOCKED_AGENT_RESOURCE_TYPES == frozenset({"image", "media", "font", "stylesheet"})

    import ast
    base = Path("calc_terminal/browser_gui")
    assert not (base / "cat_extension").exists()
    assert not (base / "chromium_engine.py").exists()
    for fname in ("wry_browser.py", "platform_shell.py", "security_guard.py", "agent_pool.py", "shell_ui.py"):
        tree = ast.parse((base / fname).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not any(bad in alias.name for bad in ("QtWebEngine", "QtWebKit", "QWebEngine"))
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not any(bad in node.module for bad in ("QtWebEngine", "QtWebKit", "QWebEngine"))

    assert default_user_data_dir()
    assert AndroidPyWebViewShell.is_drawer_mode is True


def test_cat_custom_protocol_preserves_ui_and_blocks_traversal():
    handler = make_cat_protocol_handler()
    assert LEFT_RAIL_WIDTH == 48
    assert TOP_STRIP_HEIGHT == 36

    responses = []
    handler("GET", "cat://localhost/shell.html", [], b"", lambda s, h, b: responses.append((s, h, b)))
    status, _hdrs, body = responses[-1]
    text = body.decode("utf-8")
    assert status == 200
    assert "#0b0e14" in text
    assert "-webkit-backdrop-filter" in text
    assert 'src="/logo.png"' in text
    assert 'url("/wallpaper.png")' in text
    assert 'cat://localhost/logo.png' not in text
    assert 'cat://localhost/wallpaper.png' not in text
    for label in ("CAT Docs", "Fomoji Portal", "CAT Manual", "Settings", "New Window", "Tabs", "Agent"):
        assert label in text
    assert "Media Viewer" not in text
    assert "viewer.html" not in text

    # Verify logo and wallpaper bytes serve cleanly via custom protocol handler
    for asset_uri, mime_prefix in (
        ("cat://localhost/logo.png", "image/png"),
        ("cat://localhost/wallpaper.png", "image/png"),
        ("cat://localhost/favicon.ico", "image/x-icon"),
    ):
        responses.clear()
        handler("GET", asset_uri, [], b"", lambda s, h, b: responses.append((s, h, b)))
        assert responses[-1][0] == 200
        assert dict(responses[-1][1]).get("Content-Type", "").startswith(mime_prefix)
        assert len(responses[-1][2]) > 1000

    # Verify Windows shell removes native caption via WM_NCCALCSIZE
    ps_src = Path("calc_terminal/browser_gui/platform_shell.py").read_text(encoding="utf-8")
    assert "_WM_NCCALCSIZE" in ps_src
    assert "_WM_NCHITTEST" in ps_src

    # Verify full Safari 27.3 Liquid Glass contract inside shell HTML/CSS/JS
    required_tokens = (
        'data-theme="dark"',
        'data-theme="light"',
        "--glass-rgb: 18, 22, 32",
        "--glass-rgb: 246, 248, 252",
        "--solid-fallback: #141821",
        "--solid-fallback: #f4f6fa",
        "--tl-inactive-fill: #4d515c",
        "--tl-inactive-fill: #c6cad2",
        "--glass-tint: 22%",
        "@supports (corner-shape: squircle)",
        "corner-shape: squircle",
        "@media (prefers-reduced-transparency: reduce)",
        "@media (pointer: coarse)",
        "@media (hover: hover) and (pointer: fine)",
        "touch-action: manipulation",
        "-webkit-app-region: no-drag",
        "-webkit-app-region: drag",
        "env(safe-area-inset-bottom",
        "activeWindowId",
        "is-inactive",
        "is-expanded",
        "3500",
        'role="group"',
        'aria-label="Window controls"',
        'aria-label="Close window"',
        'aria-label="Minimize window"',
        'aria-label="Zoom window"',
        "localStorage",
        "set_adaptive_dark",
    )
    for tok in required_tokens:
        assert tok in text, f"Missing Safari 27.3 token: {tok}"

    responses.clear()
    handler("GET", "cat://localhost/../../etc/passwd", [], b"", lambda s, h, b: responses.append((s, h, b)))
    assert responses[-1][0] in (403, 404)

    responses.clear()
    handler("GET", "cat://localhost/internal/debug", [], b"", lambda s, h, b: responses.append((s, h, b)))
    assert responses[-1][0] == 403


def test_agent_workflow_monitor_bounded_and_throttled():
    flushed = []
    mon = AgentWorkflowMonitor(flush_callback=flushed.append, min_interval_ms=200)
    aid = mon.create("https://example.com/docs", stage="tier1_http")
    for i in range(60):
        mon.update(aid, step=f"step-{i}")

    assert mon.maybe_flush() is True
    assert len(flushed) == 1
    snap = json.loads(flushed[0])
    rec = snap["agents"][0]
    assert rec["id"] == aid
    assert rec["auth_domain"] == "example.com"
    assert rec["stage"] == "tier1_http"
    assert isinstance(rec["elapsed_ms"], int)
    assert len(rec["steps"]) == 40
    assert rec["steps"][-1] == "step-59"

    # Throttled within 200ms
    mon.update(aid, step="step-throttled")
    assert mon.maybe_flush() is False


def test_agent_pool_tier1_httpx_and_vault_cookie_handoff(tmp_path):
    class _H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<html><head><title>Local Spec</title></head><body>Hello Tier 1</body></html>")

        def log_message(self, fmt, *args):
            return

    srv = HTTPServer(("127.0.0.1", 0), _H)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        vault = FomojiVaultStore(vault_dir=tmp_path)
        vault.set_session_cookies("127.0.0.1", [{"name": "sid", "value": "secret-in-memory", "domain": "127.0.0.1", "path": "/"}])
        assert vault.cookie_header_for_url(f"http://127.0.0.1:{port}/") == "sid=secret-in-memory"
        assert vault.cookie_header_for_url("http://127.0.0.1:9222/") is None

        mon = AgentWorkflowMonitor()
        pool = AgentResearchPool(monitor=mon, vault=vault)
        aid_bad = pool.submit_research("file:///etc/passwd")
        assert json.loads(mon.snapshot_json())["agents"][0]["stage"] == "blocked"
        assert aid_bad

        aid = pool.submit_research(f"http://127.0.0.1:{port}/")
        deadline = time.monotonic() + 5.0
        stage = ""
        while time.monotonic() < deadline:
            agents = json.loads(mon.snapshot_json())["agents"]
            match = [a for a in agents if a["id"] == aid]
            if match and match[0]["stage"] == "done":
                stage = match[0]["stage"]
                assert "Local Spec" in match[0]["summary"]
                break
            time.sleep(0.05)
        pool.stop()
        assert stage == "done"
    finally:
        srv.shutdown()
        srv.server_close()


def test_wryview_installed_and_exposes_single_context_api():
    import wryview
    assert hasattr(wryview, "WebContext")
    assert hasattr(wryview, "WebView")
    assert hasattr(wryview, "ensure_gtk_init")
    assert hasattr(wryview, "pump_events")
    assert hasattr(wryview.WindowHandleKind, "Gtk")
    assert sys.platform != "win32" or hasattr(wryview.WindowHandleKind, "Win32")


def test_fomoji_url_masking_and_enclave_lockdown():
    from calc_terminal.browser_gui.security_guard import (
        fomoji_enclave_headers,
        format_display_url,
        is_fomoji_url,
        mask_fomoji_text,
    )
    from calc_terminal.browser_gui.shell_ui import SHELL_HTML

    assert is_fomoji_url("http://localhost:3000/home.html?cat=1") is True
    assert is_fomoji_url("http://127.0.0.1:3000/settings.html") is True
    assert is_fomoji_url("FOMOJI") is True
    assert is_fomoji_url("fomoji://passkey.html") is True
    assert is_fomoji_url("https://catx.vercel.app/") is False

    assert format_display_url("http://localhost:3000/home.html?cat=1") == "FOMOJI"
    assert format_display_url("http://127.0.0.1:3000/passkey.html") == "FOMOJI"
    assert format_display_url("cat://localhost/newtab.html") == ""
    assert format_display_url("https://example.com/") == "https://example.com/"
    assert "localhost:3000" not in mask_fomoji_text("Auth at http://localhost:3000/home.html")
    assert normalize_user_input_to_url("FOMOJI") == "http://localhost:3000/home.html"
    assert normalize_user_input_to_url("fomoji://settings.html") == "http://localhost:3000/settings.html"

    hdrs = fomoji_enclave_headers()
    assert "X-CAT-Enclave-Secret" in hdrs and len(hdrs["X-CAT-Enclave-Secret"]) >= 32

    # Ensure raw localhost:3000 never appears in shell HTML and squircle/glass UI tokens are present
    assert "localhost:3000" not in SHELL_HTML
    for tok in (
        "grad-tl-close",
        "squircle-clip",
        "tlSheenSweep",
        "btnSheenSweep",
        "--glass-btn-shadow",
        "prefers-reduced-motion",
        "task-manager",
        "::selection",
        "::-webkit-scrollbar-thumb",
        "is-scrolling",
        "catRimSpin",
        "catAuroraDriftA",
        "catReloadSpin",
        "bg-aurora",
        "outline: none !important",
        "background: transparent;",
    ):
        assert tok in SHELL_HTML, f"Missing UI token: {tok}"

    # Verify Fomoji server removed all external-browser bypasses
    sec_js = Path("calc_terminal/fomoji_server/src/security.js").read_text(encoding="utf-8")
    for forbidden in ("isLoopback", "cat-browser-vault-authorized-token-v1", "cat_browser=1", "queryCat", "QtWebEngine", "HeadlessChrome"):
        assert forbidden not in sec_js, f"Insecure bypass still present in security.js: {forbidden}"
    for required in ("timingSafeEqual", "HttpOnly", "SameSite=Strict", "no-store", "cat_enclave_sig"):
        assert required in sec_js, f"Missing security hardening in security.js: {required}"

    srv_js = Path("calc_terminal/fomoji_server/src/server.js").read_text(encoding="utf-8")
    assert "cat_browser_only" in srv_js
    assert "spawn('cmd.exe'" not in srv_js


def test_realtime_wry_task_monitor_collects_accurate_metrics():
    from types import SimpleNamespace
    from calc_terminal.browser_gui.task_manager import WryTaskMonitor

    mon = WryTaskMonitor()
    fake_tabs = [
        SimpleNamespace(id="t1", title="Home · Fomoji", url="http://localhost:3000/home.html", scroll_y=0),
        SimpleNamespace(id="t2", title="CAT Docs", url="https://catx.vercel.app/", scroll_y=120),
    ]
    fake_browser = SimpleNamespace(tabs=fake_tabs, active_tab_id="t1", _live_views={"t1": object()}, monitor=None)
    snap = mon.collect(fake_browser)
    assert snap["host_pid"] > 0
    assert snap["host_rss_mb"] > 0
    assert snap["total_rss_mb"] >= snap["host_rss_mb"]
    assert snap["system_ram"]["total_gb"] > 0
    assert snap["live_view_count"] == 1
    assert snap["tabs"][0]["host"] == "FOMOJI"
    assert snap["tabs"][0]["display_url"] == "FOMOJI"
    assert snap["tabs"][1]["status"] == "Dehydrated"
    assert len(snap["history_ram"]) == 1


def test_history_store_masking_ranking_and_taskbar_icon(tmp_path):
    from calc_terminal.browser_gui.history_store import BrowserHistoryStore

    store = BrowserHistoryStore(tmp_path)
    store.record_url("http://localhost:3000/home.html?token=secret", "Home · Fomoji")
    store.record_url("https://docs.python.org/3/", "Python Docs")
    store.record_url("https://docs.python.org/3/", "Python Docs")
    store.record_search("sympy latex integration")
    store.record_url("javascript:alert(1)", "Evil")
    store.flush(force=True)

    # Re-load from disk to confirm atomic persistence & FOMOJI privacy masking
    reloaded = BrowserHistoryStore(tmp_path)
    all_s = reloaded.suggest("", limit=10)
    displays = [x["display"] for x in all_s]
    assert "FOMOJI" in displays
    assert all("localhost:3000" not in d and "secret" not in d for d in displays)
    assert all("javascript:" not in d for d in displays)

    py_s = reloaded.suggest("pyth", limit=5)
    assert py_s and "docs.python.org" in py_s[0]["display"]

    sr_s = reloaded.suggest("sympy", limit=5)
    assert sr_s and sr_s[0]["kind"] == "search"

    # Delete and clear
    reloaded.remove("search:sympy latex integration")
    assert all(x["display"] != "sympy latex integration" for x in reloaded.suggest("sympy", limit=5))

    # Verify Windows taskbar icon & resize/DPI stability hooks
    ps_src = Path("calc_terminal/browser_gui/platform_shell.py").read_text(encoding="utf-8")
    for tok in (
        "SetCurrentProcessExplicitAppUserModelID",
        "_WM_GETMINMAXINFO",
        "_WM_DPICHANGED",
        "_hicon_big",
        "_hicon_small",
        "--renderer-process-limit=3",
        "--js-flags=--max-old-space-size=384",
    ):
        assert tok in ps_src, f"Missing stability/taskbar token: {tok}"

    from calc_terminal.browser_gui.shell_ui import SHELL_HTML
    for tok in ("addr-suggest", "ntp-suggest", "__catApplySuggest", "suggest_state", "has-live-tab"):
        assert tok in SHELL_HTML, f"Missing history UI token: {tok}"


def test_shell_ready_force_pushes_tabs_after_early_init_state():
    from types import SimpleNamespace
    from unittest.mock import MagicMock
    from calc_terminal.browser_gui import wry_browser as wb
    from calc_terminal.browser_gui.shell_ui import SHELL_HTML

    posted = []
    b = wb.CATWryBrowser.__new__(wb.CATWryBrowser)
    b._shell_view = MagicMock()
    b._closing = False
    b._shell_ready = False
    b._last_state_sig = ""
    b._wryview = SimpleNamespace(PageLoadEvent=SimpleNamespace(Started="started", Finished="finished"))
    b.shell = SimpleNamespace(post_to_main=posted.append)
    b.monitor = MagicMock()
    b.layout = "left"
    b.active_tab_id = "t1"
    b.agent_open = False
    b.tm_open = False
    b.tabs = [wb.TabRecord(id="t1", title="New Tab", url=wb.NEWTAB_URL)]

    # 1. __init__ creates initial tab before shell.html parses -> must NOT poison _last_state_sig.
    b._push_shell_state()
    assert b._shell_view.eval_js.call_count == 0
    assert b._last_state_sig == ""

    # 2. shell.html finishes loading -> posts to main thread and force-pushes tab state.
    b._on_shell_page_load("finished", wb.SHELL_URL)
    assert len(posted) == 1
    posted.pop(0)()
    assert b._shell_view.eval_js.call_count == 1
    assert '"id":"t1"' in b._shell_view.eval_js.call_args[0][0]

    # 3. shell_ready marks shell ready and force-pushes tabs even if payload matches cached sig.
    b._dispatch_ipc("shell_ready", {})
    assert b._shell_ready is True
    assert b._shell_view.eval_js.call_count == 2
    assert '"tabs":[' in b._shell_view.eval_js.call_args[0][0]

    # 4. Subsequent identical push deduplicates cleanly; Started resets ready & cache.
    b._push_shell_state()
    assert b._shell_view.eval_js.call_count == 2
    b._on_shell_page_load("started", wb.SHELL_URL)
    posted.pop(0)()
    assert b._shell_ready is False
    assert b._last_state_sig == ""

    # 5. shell.html boots cleanly regardless of readyState and sanitizes invalid tab prefs.
    assert "document.readyState === \"loading\"" in SHELL_HTML
    assert "_validPos" in SHELL_HTML
    assert "_validStyles" in SHELL_HTML
    assert "if (resizer) rail.appendChild(resizer);" in SHELL_HTML


def test_search_engine_switcher_and_cross_platform_installers(tmp_path, monkeypatch):
    from calc_terminal.browser_gui.security_guard import (
        is_search_result_url,
        normalize_search_engine,
        normalize_user_input_to_url,
    )
    from calc_terminal.browser_gui import wry_browser as wb
    from calc_terminal.browser_gui.shell_ui import SHELL_HTML

    assert normalize_search_engine("google") == "google"
    assert normalize_search_engine("GOOGLE") == "google"
    assert normalize_search_engine("duckduckgo") == "duckduckgo"
    assert normalize_search_engine("invalid") == "duckduckgo"

    ddg = normalize_user_input_to_url("quantum circuits", search_engine="duckduckgo")
    ggl = normalize_user_input_to_url("quantum circuits", search_engine="google")
    assert ddg == "https://duckduckgo.com/?q=quantum+circuits"
    assert ggl == "https://www.google.com/search?q=quantum+circuits"
    assert is_search_result_url(ddg) is True
    assert is_search_result_url(ggl) is True
    assert is_search_result_url("https://catx.vercel.app/") is False

    # UI contains switcher controls & IPC command
    for tok in ("search-engine-seg", 'data-search-engine="duckduckgo"', 'data-search-engine="google"', "set_search_engine"):
        assert tok in SHELL_HTML, f"Missing search engine token: {tok}"

    # macOS .app bundle installer & Linux .desktop installer
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    png = str(Path("calc_terminal/cat_browser.png").resolve())

    ok_mac, msg_mac = wb._install_macos_app(str(tmp_path / "app"), str(tmp_path / "lib"), "/usr/bin/python3", png)
    assert ok_mac and "CAT Browser.app" in msg_mac
    plist = tmp_path / "Applications" / "CAT Browser.app" / "Contents" / "Info.plist"
    mac_exec = tmp_path / "Applications" / "CAT Browser.app" / "Contents" / "MacOS" / "CAT Browser"
    assert plist.is_file() and "com.cat.browser" in plist.read_text(encoding="utf-8")
    assert mac_exec.is_file() and "browser_gui" in mac_exec.read_text(encoding="utf-8")

    ok_lin, msg_lin = wb._install_linux_app(str(tmp_path / "lib"), "/usr/bin/python3", png)
    assert ok_lin and "cat-browser.desktop" in msg_lin
    desktop = tmp_path / ".local" / "share" / "applications" / "cat-browser.desktop"
    assert desktop.is_file()
    dt = desktop.read_text(encoding="utf-8")
    assert "Categories=Network;WebBrowser;" in dt
    assert "x-scheme-handler/https" in dt
    assert (tmp_path / ".local" / "bin" / "cat-browser").is_file()


