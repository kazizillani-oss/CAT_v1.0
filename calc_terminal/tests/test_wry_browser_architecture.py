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


def test_retro_error_pages_protocol_routing_and_window_work_area(monkeypatch):
    import socket
    import xml.etree.ElementTree as ET
    from types import SimpleNamespace
    from unittest.mock import MagicMock
    from calc_terminal.browser_gui import error_pages as ep
    from calc_terminal.browser_gui import wry_browser as wb

    # 1. All 3 custom protocol error pages serve 200 HTML with distinct retro BIOS/mini-game markers
    handler = make_cat_protocol_handler()
    for path, required in (
        ("offline.html", ("MONO-58", "NO SIGNAL // OFFLINE", "CAT CRT RUNNER", "#000000", "makeFakeRamDump")),
        ("error_network.html", ("VGA-COLOR", "TRAFFIC JAM // PACKET FAULT", "PACKET DODGER", "#22d3ee", "makeFakeRamDump")),
        ("error_invalid.html", ("ARCADE-DNS", "URL NOT FOUND // 404 BIOS", "PIXEL CAT CATCH", "#a855f7", "makeFakeRamDump")),
    ):
        responses = []
        handler("GET", f"cat://localhost/{path}", [], b"", lambda s, h, b: responses.append((s, h, b)))
        status, hdrs, body = responses[-1]
        assert status == 200
        assert dict(hdrs).get("Content-Type", "").startswith("text/html")
        text = body.decode("utf-8")
        for tok in required:
            assert tok in text, f"Missing token {tok!r} in {path}"

    # 2. classify_navigation_error distinguishes offline vs DNS invalid vs network timeout/refused
    monkeypatch.setattr(wb, "_has_internet_access", lambda timeout=1.0: False)
    with monkeypatch.context() as m:
        m.setattr(socket, "getaddrinfo", lambda *a, **kw: (_ for _ in ()).throw(socket.gaierror(11001, "fail")))
        assert wb.classify_navigation_error("https://gls.moodle.in/") == ("offline", "ERR_INTERNET_DISCONNECTED")

    monkeypatch.setattr(wb, "_has_internet_access", lambda timeout=1.0: True)
    with monkeypatch.context() as m:
        m.setattr(socket, "getaddrinfo", lambda *a, **kw: (_ for _ in ()).throw(socket.gaierror(11001, "fail")))
        assert wb.classify_navigation_error("https://gls.moodle.in/") == ("invalid", "ERR_NAME_NOT_RESOLVED")

    assert wb.classify_navigation_error("https://bad host/") == ("invalid", "INVALID_URL")
    assert wb.is_error_page_url(ep.build_error_page_url("invalid", "https://gls.moodle.in/", "ERR_NAME_NOT_RESOLVED")) is True
    assert wb.is_error_page_url("https://catx.vercel.app/") is False

    # 3. navigate_active routes blocked/malformed URLs to colorful invalid error page via native load_html
    b = wb.CATWryBrowser.__new__(wb.CATWryBrowser)
    b._shell_view = MagicMock()
    b._closing = False
    b._shell_ready = True
    b._last_state_sig = ""
    b.layout = "left"
    b.agent_open = False
    b.tm_open = False
    b.search_engine = "duckduckgo"
    b.tabs = [wb.TabRecord(id="t1", title="New Tab", url=wb.NEWTAB_URL)]
    b.active_tab_id = "t1"
    fake_wv = MagicMock()
    b._live_views = {"t1": fake_wv}
    b._pending_reveal = {}
    b._tab_error_state = {}
    b._pending_err_reapply = {}
    b._nav_seq = {}
    b.history = MagicMock()
    b._content_bounds = lambda: (48.0, 44.0, 1000.0, 700.0)
    b._mount_content_view = MagicMock()
    b.navigate_active("view-source:https://example.com")
    assert b._tab_error_state["t1"]["kind"] == "invalid"
    assert b.tabs[0].url == "view-source:https://example.com"
    assert fake_wv.load_html.call_count == 1
    injected_html = fake_wv.load_html.call_args[0][0]
    assert "URL NOT FOUND // 404 BIOS" in injected_html
    assert "window.__CAT_ERR_CTX" in injected_html
    assert b.history.record_url.call_count == 0
    # load_html triggers on_navigation with data:text/html and about:blank — must be allowed ONLY for active error tab
    assert b._on_content_nav("t1", "data:text/html;charset=utf-8;base64,PGh0bWw+") is True
    assert b._on_content_nav("t1", "about:blank") is True
    assert b._on_content_nav("other_tab", "data:text/html;charset=utf-8;base64,PGh0bWw+") is False
    assert is_url_allowed("data:text/html,evil") is False

    # 4. Native Win32 work-area maximize bounds hooks present in platform_shell.py
    ps_src = Path("calc_terminal/browser_gui/platform_shell.py").read_text(encoding="utf-8")
    for tok in ("_MONITORINFO", "GetMonitorInfoW", "MonitorFromWindow", "ptMaxPosition", "ptMaxSize", "_CS_DBLCLKS"):
        assert tok in ps_src, f"Missing native window behavior token: {tok}"

    # 5. SEO sitemap.xml, robots.txt, and JSON-LD cross-links valid
    sm_path = Path("calc_terminal/web/static/sitemap.xml")
    root = ET.fromstring(sm_path.read_text(encoding="utf-8"))
    locs = [el.text for el in root.iter() if el.tag.endswith("loc") and el.text]
    assert "https://catx.vercel.app/" in locs
    assert "Sitemap: https://catx.vercel.app/sitemap.xml" in Path("calc_terminal/web/static/robots.txt").read_text(encoding="utf-8")
    idx = Path("calc_terminal/web/static/index.html").read_text(encoding="utf-8")
    for seo_url in (
        "https://pypi.org/project/cct-cli/",
        "https://www.npmjs.com/package/@fomojiauth/catcli",
        "https://marketplace.visualstudio.com/items?itemName=KaziZillani.cat-cli",
        "https://github.com/kazizillani-oss/CAT_v1.0",
    ):
        assert seo_url in idx, f"Missing SEO link in index.html: {seo_url}"

    # 6. Cross-platform packaging scripts exist
    assert Path("scripts/build_macos_dmg.sh").is_file()
    assert Path("scripts/build_linux_app.sh").is_file()


def test_themes_click_to_apply_hf_hub_free_provider_and_updates():
    import asyncio
    from calc_terminal.app import App
    from calc_terminal.ui.app import CCTApp
    from calc_terminal.ui.nav_screens import ThemesPanel, _ThemeRow
    from calc_terminal.ui.releases_modal import GitHubReleasesModal, is_newer_version, restart_cat_cli
    from calc_terminal.ui.whats_new_modal import WhatsNewModal
    from calc_terminal.model import HuggingFaceHubScreen, ProviderScreen
    from calc_terminal import theme

    # 1. Free no-key Kilo Gateway registered with all 8 live-verified working models
    pj = json.loads(Path("calc_terminal/providers/providers.json").read_text(encoding="utf-8"))
    kilo = next((p for p in pj["providers"] if p.get("id") == "kilo-free"), None)
    assert kilo is not None
    assert kilo["needs_key"] is False
    assert kilo["verified_no_key"] is True
    assert "kilo-auto/free" in kilo["fallback_models"]
    assert len(kilo["fallback_models"]) == 8

    # 2. Semver & safe restart check
    assert is_newer_version("1.0.1", "1.0.0") is True
    assert is_newer_version("v2.0.0", "1.0.0") is True
    assert is_newer_version("1.0.0", "1.0.0") is False
    assert restart_cat_cli() is True

    # 3. Pilot checks: Themes click-to-apply (no bottom action buttons), HF Hub footer, Update & What's New modals
    async def _run():
        repl = App()
        app = CCTApp(repl, repl.history, {"solved": 0, "provider": "none", "model": "none"})
        app._suppress_welcome_modal = True
        chosen = []
        async with app.run_test(size=(110, 36), headless=True) as pilot:
            # ThemesPanel: no bottom action buttons; clicking row applies & dismisses
            app.push_screen(ThemesPanel(theme.get_theme()), chosen.append)
            await pilot.pause(0.15)
            assert not app.screen.query("#themes-actions")
            assert not app.screen.query("#themes-apply")
            assert not app.screen.query("#themes-cancel")
            first_row = app.screen.query(_ThemeRow).first()
            assert first_row is not None
            first_row.on_click(None)
            await pilot.pause(0.15)
            assert chosen and chosen[0] == first_row.theme_name

            # ProviderScreen bottom bar includes HF Hub; HuggingFaceHubScreen has pinned #hf-actions
            app.push_screen(ProviderScreen(embedded=True))
            await pilot.pause(0.15)
            assert app.screen.query("#btn-hf-hub")
            app.pop_screen()

            app.push_screen(HuggingFaceHubScreen(embedded=True))
            await pilot.pause(0.15)
            assert app.screen.query("#hf-actions")
            assert app.screen.query("#btn-hf-close")
            await pilot.click("#btn-hf-close")
            await pilot.pause(0.1)

            # WhatsNewModal & GitHubReleasesModal
            app.push_screen(WhatsNewModal())
            await pilot.pause(0.1)
            assert app.screen.query("#cct-wn-updates-btn")
            await pilot.click("#cct-wn-ok-btn")
            await pilot.pause(0.1)

            app.push_screen(GitHubReleasesModal({"online": False, "tag_name": "v1.0.0", "name": "Test", "body": "ok"}))
            await pilot.pause(0.1)
            assert app.screen.query("#cct-rel-update-btn")
            assert app.screen.query("#cct-rel-restart-btn")
            await pilot.click("#cct-rel-close-btn")
            await pilot.pause(0.1)

            from calc_terminal.ui.releases_modal import UpdateAvailableModal
            app.push_screen(UpdateAvailableModal({
                "pypi_version": "1.0.2",
                "npm_version": "1.0.2-a",
                "latest_commit": {"sha": "abc123", "short_sha": "abc123", "message": "Test push", "author": "dev", "date": "2026-12-27"},
            }))
            await pilot.pause(0.1)
            assert app.screen.query("#cct-upd-install-btn")
            assert app.screen.query("#cct-upd-restart-btn")
            assert app.screen.query("#cct-upd-later-btn")
            await pilot.click("#cct-upd-later-btn")
            await pilot.pause(0.1)

    asyncio.run(_run())
    assert "Programs" in Path("packages/cat-cli/bin/cat.js").read_text(encoding="utf-8")


def test_theme_friendly_minigames_and_clean_restart_handoff(monkeypatch):
    from unittest.mock import MagicMock
    from calc_terminal.browser_gui import error_pages as ep
    from calc_terminal.browser_gui import wry_browser as wb
    from calc_terminal.ui import releases_modal as rm

    # 1. All 3 error pages adapt cleanly to Light and Dark themes
    for kind in ("offline", "network", "invalid"):
        light_html = ep.render_error_page(kind, "https://example.com/", "TEST", theme="light")
        dark_html = ep.render_error_page(kind, "https://example.com/", "TEST", theme="dark")
        assert 'data-theme="light"' in light_html
        assert 'data-theme="dark"' in dark_html
        assert 'html[data-theme="light"]' in light_html
        assert 'window.__catSetTheme' in light_html
        assert 'window.__catRefreshTheme' in light_html

    # 2. theme_sync IPC updates browser theme_mode and re-themes live error-page WebViews
    b = wb.CATWryBrowser.__new__(wb.CATWryBrowser)
    b._closing = False
    b.theme_mode = "dark"
    fake_wv = MagicMock()
    b._live_views = {"err1": fake_wv}
    b._tab_error_state = {"err1": {"url": "https://gls.moodle.in/", "kind": "invalid", "code": "ERR_NAME_NOT_RESOLVED", "reapplied": 0}}
    b._dispatch_ipc("theme_sync", {"theme": "light"})
    assert b.theme_mode == "light"
    assert any('__catSetTheme("light")' in str(c[0][0]) for c in fake_wv.eval_js.call_args_list)

    # 3. restart_cat_cli(app=...) queues a clean handoff + calls app.exit() instead of spawning a competing TUI
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    fake_app = MagicMock()
    assert rm.restart_cat_cli(app=fake_app, restart_browser=True) is True
    assert fake_app.exit.call_count == 1
    req = rm.consume_restart_request()
    assert req is not None and req["restart_browser"] is True
    assert rm.consume_restart_request() is None





