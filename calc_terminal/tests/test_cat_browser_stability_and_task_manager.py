"""Regression tests for CAT Browser stability, auth safety, anti-flicker,
high-rate cursor throttling, and built-in Task Manager."""

from __future__ import annotations

import os
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from calc_terminal.host.launcher import get_optimal_chromium_flags
from calc_terminal.browser.browser_state import BrowserState
from calc_terminal.browser_gui import task_manager


@pytest.fixture(autouse=True)
def _isolate_browser_state(tmp_path, monkeypatch):
    tabs_file = tmp_path / "tabs.json"
    hist_file = tmp_path / "history.json"
    monkeypatch.setattr(BrowserState, "TABS_FILE", tabs_file)
    monkeypatch.setattr(BrowserState, "TABS_PATH", tabs_file)
    monkeypatch.setenv("CAT_BROWSER_TABS_FILE", str(tabs_file))
    monkeypatch.setenv("CAT_BROWSER_HISTORY_FILE", str(hist_file))
    yield


def test_chromium_flags_keep_network_service_in_process_enabled():
    import sys

    flags = get_optimal_chromium_flags()
    assert "NetworkServiceInProcess2" not in flags
    assert "--disable-features=" in flags
    assert "--disable-gpu-vsync" not in flags
    if sys.platform == "win32":
        assert "--use-gl=angle" in flags
        assert "--use-angle=d3d11" in flags
        assert "--use-angle=d3d11on12" not in flags


def test_loopback_and_cert_host_checks_reject_spoofed_urls():
    pytest.importorskip("PySide6")
    from calc_terminal.browser_gui.qt_browser import (
        _is_loopback_host,
        _is_trusted_local_cert_host,
    )

    assert _is_loopback_host("http://localhost:3000/home.html") is True
    assert _is_loopback_host("http://127.0.0.1:8765/") is True
    assert _is_loopback_host("https://evil.example/?redirect=http://localhost:3000") is False
    assert _is_loopback_host("https://fomoji.evil.example/home.html") is False
    assert _is_loopback_host("https://example.com/3000") is False

    assert _is_trusted_local_cert_host("https://localhost:3000/passkey") is True
    assert _is_trusted_local_cert_host("https://192.168.1.5:8443") is True
    assert _is_trusted_local_cert_host("https://evil.example/localhost") is False
    assert _is_trusted_local_cert_host("https://127.0.0.1.evil.example/") is False


def test_scrollbar_script_avoids_forced_smooth_scroll_and_subframes():
    pytest.importorskip("PySide6")
    from calc_terminal.browser_gui.qt_browser import _build_scrollbar_script

    script = _build_scrollbar_script()
    assert script is not None
    assert script.runsOnSubFrames() is False
    assert "scroll-behavior" not in script.sourceCode()


def test_windows_are_opaque_and_single_renderer_recovery_handler():
    pytest.importorskip("PySide6")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from calc_terminal.browser_gui.qt_browser import CATBrowserWindow, SecureWebEngineView
    from calc_terminal.host.desktop import CATDesktopWindow, SecureWebEngineView as DesktopView

    app = QApplication.instance() or QApplication([])
    assert not hasattr(SecureWebEngineView, "_on_render_process_terminated")
    assert not hasattr(DesktopView, "_on_render_process_terminated")

    win = CATBrowserWindow("about:home")
    assert not win.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    win.close()

    desk = CATDesktopWindow()
    assert not desk.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    desk.close()
    app.processEvents()


def test_high_rate_cursor_move_throttling_and_tab_bar_cursor_cache():
    pytest.importorskip("PySide6")
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    from calc_terminal.browser_gui.qt_browser import CATBrowserWindow
    from calc_terminal.browser_gui.tab_bar import CATBrowserTabs

    app = QApplication.instance() or QApplication([])
    win = CATBrowserWindow("about:home")
    win.resize(1100, 700)
    win.show()
    app.processEvents()

    with patch.object(win, "setCursor", wraps=win.setCursor) as mock_set_cursor:
        for i in range(60):
            ev = QMouseEvent(
                QMouseEvent.Type.MouseMove,
                QPointF(200 + i, 200),
                QPointF(200 + i, 200),
                Qt.MouseButton.NoButton,
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
            )
            win.mouseMoveEvent(ev)
        # Edge never changed inside the interior, so cursor should not be reset per pixel.
        assert mock_set_cursor.call_count <= 1
    win.close()

    tabs = CATBrowserTabs()
    tabs.set_position("left")
    tabs.resize(240, 500)
    with patch.object(tabs, "setCursor", wraps=tabs.setCursor) as mock_tab_cursor:
        for i in range(40):
            ev = QMouseEvent(
                QMouseEvent.Type.MouseMove,
                QPointF(80 + i, 120),
                QPointF(80 + i, 120),
                Qt.MouseButton.NoButton,
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
            )
            tabs.mouseMoveEvent(ev)
        assert mock_tab_cursor.call_count == 1
    tabs.close()
    app.processEvents()


def test_history_save_uses_atomic_compact_json_and_skips_rapid_noop_writes(tmp_path):
    hist_path = tmp_path / "history.json"
    tabs_path = tmp_path / "tabs.json"
    state = BrowserState(tabs_file=tabs_path, history_file=hist_path)

    state.add_visit("https://github.com/kazizillani-oss/CAT_v1.0", title="CAT")
    assert hist_path.exists()
    raw = hist_path.read_text(encoding="utf-8")
    assert "\n  " not in raw  # compact JSON

    with patch.object(state, "_save_history", wraps=state._save_history) as mock_save:
        state.add_visit("https://github.com/kazizillani-oss/CAT_v1.0", title="CAT")
        assert mock_save.call_count == 0
        state.add_visit("https://github.com/kazizillani-oss/CAT_v1.0", title="CAT Updated")
        assert mock_save.call_count == 1


def test_task_manager_snapshot_dialog_timer_and_child_pid_guard():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from calc_terminal.browser_gui.qt_browser import CATBrowserWindow
    from calc_terminal.browser_gui.task_manager import (
        BrowserTaskManagerDialog,
        terminate_owned_child_process,
    )

    app = QApplication.instance() or QApplication([])
    win = CATBrowserWindow("about:home")
    win.new_tab("https://github.com/kazizillani-oss/CAT_v1.0", switch=False)
    app.processEvents()

    snap = win.agent_task_summary()
    assert snap["host_pid"] == os.getpid()
    assert snap["tab_count"] == 2
    assert snap["process_count"] >= 1
    assert snap["tabs"][1]["host"] == "github.com"

    # Host PID and unrelated PIDs must never be terminated.
    ok_host, msg_host = terminate_owned_child_process(os.getpid())
    assert ok_host is False
    assert "host" in msg_host.lower()

    ok_unrelated, _ = terminate_owned_child_process(4)
    assert ok_unrelated is False

    dlg = BrowserTaskManagerDialog(win)
    dlg.show()
    app.processEvents()
    assert dlg._refresh_timer.isActive()
    assert dlg.tab_table.rowCount() == 2
    dlg.close()
    assert not dlg._refresh_timer.isActive()

    win.close()
    app.processEvents()


def test_popup_close_is_deferred_and_close_event_cleans_up(tmp_path):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication, QWidget
    from calc_terminal.browser_gui.qt_browser import CATBrowserWindow

    app = QApplication.instance() or QApplication([])
    win = CATBrowserWindow("about:home")
    win.new_tab("about:home")
    popup = QWidget()
    setattr(popup, "_is_script_popup", True)
    win._views.append(popup)
    win._rebuild_view_index()
    win.tab_bar.addTab("○  OAuth Popup")
    count_before = win.tab_bar.count()

    # Must not tear down synchronously inside the callback frame.
    win._on_window_close_requested(popup)
    assert win.tab_bar.count() == count_before

    # Once Qt processes the queued singleShot, the popup tab closes cleanly.
    app.processEvents()
    assert win.tab_bar.count() == count_before - 1

    win.close()
    assert not win._timer.isActive()
    assert not win._pending_ipc_timer.isActive()
    assert not win._sidebar_save_timer.isActive()
    assert len(win._views) == 0
    app.processEvents()


def test_helium_tracker_blocker_ua_and_bangs():
    pytest.importorskip("PySide6")
    from calc_terminal.browser_gui.qt_browser import (
        _clean_chromium_user_agent,
        _is_tracker_host,
        _resolve_navigation_url,
    )

    assert _is_tracker_host("googleads.g.doubleclick.net") is True
    assert _is_tracker_host("pagead2.googlesyndication.com") is True
    assert _is_tracker_host("www.googletagmanager.com") is True
    assert _is_tracker_host("localhost") is False
    assert _is_tracker_host("accounts.google.com") is False
    assert _is_tracker_host("github.com") is False

    ua = _clean_chromium_user_agent(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) QtWebEngine/6.11.2 Chrome/140.0.0.0 Safari/537.36"
    )
    assert "QtWebEngine" not in ua
    assert "Chrome/140.0.0.0" in ua

    assert _resolve_navigation_url("!gh imputnet/helium") == "https://github.com/search?q=imputnet%2Fhelium"
    assert _resolve_navigation_url("!py asyncio") == "https://docs.python.org/3/search.html?q=asyncio"
    assert _resolve_navigation_url("!mdn fetch") == "https://developer.mozilla.org/en-US/search?q=fetch"

    flags = get_optimal_chromium_flags()
    assert "--disable-background-networking" in flags
    assert "--disable-unsafe-webgpu" in flags
    assert "WebGPU" in flags


def test_supervisor_handles_late_access_violation_once(tmp_path, monkeypatch):
    from calc_terminal.host import supervisor

    # Supervisor must NEVER blindly reopen after a long session (>3.0s).
    monkeypatch.setenv("CAT_BROWSER_BACKEND", "qt")
    state_path = tmp_path / "fallback.json"
    log_path = tmp_path / "recovery.log"
    monkeypatch.setattr(supervisor, "_state_paths", lambda: (state_path, log_path))
    clock = {"now": 100.0}
    monkeypatch.setattr(supervisor.time, "time", lambda: clock["now"])
    calls = []
    outcomes = iter((0xC0000005, 0))

    def fake_run(_url, compatibility_compositing):
        calls.append(compatibility_compositing)
        clock["now"] += 45.0
        return next(outcomes)

    monkeypatch.setattr(supervisor, "_run_child", fake_run)
    assert supervisor.run_supervisor("about:home") == 0xC0000005
    assert calls == [False]


def test_traffic_lights_visual_contract_and_two_tap_touch(monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication, QWidget
    from calc_terminal.browser_gui.traffic_lights import TrafficLightClusterWidget

    app = QApplication.instance() or QApplication([])
    bar = QWidget()
    bar.resize(600, 40)
    calls = []
    cluster = TrafficLightClusterWidget(
        on_close=lambda: calls.append("close"),
        on_minimize=lambda: calls.append("minimize"),
        on_zoom=lambda: calls.append("zoom"),
        parent=bar,
    )
    bar.show()
    app.processEvents()

    assert cluster.accessibleName() == "Window controls"
    assert cluster.close_btn.accessibleName() == "Close window"
    assert cluster.min_btn.accessibleName() == "Minimize window"
    assert cluster.max_btn.accessibleName() == "Zoom window"
    assert cluster.REST_SIZE == 14
    assert cluster.REST_GAP == 8
    assert cluster.HOVER_SCALE == 1.15
    assert cluster.HOVER_GAP == 10
    assert cluster.TOUCH_SCALE == 1.35
    assert cluster.TOUCH_GAP == 12
    assert cluster.TOUCH_COLLAPSE_MS == 3500

    # Desktop click runs immediately
    press = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(6, 6), QPointF(6, 6), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    rel = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, QPointF(6, 6), QPointF(6, 6), Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
    cluster.max_btn.mousePressEvent(press)
    cluster.max_btn.mouseReleaseEvent(rel)
    assert calls == ["zoom"]

    # Touch two-tap: first tap expands only; second tap runs action and collapses
    calls.clear()
    monkeypatch.setenv("CAT_BROWSER_TOUCH_MODE", "1")
    cluster.close_btn.mousePressEvent(press)
    assert cluster.is_touch_expanded is True
    assert cluster._collapse_timer.isActive()
    assert calls == []

    cluster.min_btn.mousePressEvent(press)
    assert cluster.is_touch_expanded is False
    assert calls == ["minimize"]

    # Inactive macOS key-window state dims squircles; hover wakes colors back up
    cluster.set_window_active(False)
    assert cluster.is_window_active is False
    assert cluster.effective_colored is False
    cluster._on_pointer_enter()
    assert cluster.effective_colored is True
    cluster._hover_active = False
    assert cluster.effective_colored is False

    bar.close()
    app.processEvents()


def test_safari27_theme_popover_rail_lazy_profile_and_lightweight_init(tmp_path):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from calc_terminal.browser_gui.appearance_popover import BrowserAppearancePopover
    from calc_terminal.browser_gui.qt_browser import CATBrowserWindow
    from calc_terminal.browser_gui.tab_bar import CATBrowserTabs
    from calc_terminal.browser_gui.theme_tokens import get_browser_tokens, glass_rgba

    # Lightweight launcher flags include scroll-spike fix
    import sys
    flags = get_optimal_chromium_flags()
    if sys.platform == "win32":
        assert "--disable-gpu-rasterization" in flags
        assert "--force-gpu-mem-available-mb=128" in flags
    assert "--num-raster-threads=2" in flags

    # Continuous glass tint token calculation
    dk = get_browser_tokens("dark")
    lt = get_browser_tokens("light")
    assert dk["solid_fallback"] == "#141821"
    assert lt["solid_fallback"] == "#f4f6fa"
    assert dk["inactive_fill"] == "#4d515c"
    assert lt["inactive_fill"] == "#c6cad2"
    assert glass_rgba(dk, 0) != glass_rgba(dk, 100)

    # Lazy QWebEngineProfile: blank New Tab does not spawn Chromium profile
    app = QApplication.instance() or QApplication([])
    win = CATBrowserWindow("about:home")
    assert win._profile is None
    win.set_theme_mode("light")
    assert win.property("data-theme") == "light"
    win.set_glass_tint(60)
    assert win.glass_tint == 60
    win.set_tab_layout("compact", "bottom")
    assert win.property("data-tab-style") == "compact"
    assert win.property("data-tab-position") == "bottom"
    win.set_adaptive_dark(True)
    assert win.adaptive_dark is True
    assert win._profile is None  # Still lazy after theme/layout changes!

    # Persistence check across BrowserState reload (isolated file)
    st = BrowserState(tabs_file=tmp_path / "tabs2.json", history_file=tmp_path / "hist2.json")
    assert st.theme_mode == "system"
    assert st.glass_tint == 22
    st.theme_mode = "light"
    st.glass_tint = 45
    st.tab_style = "compact"
    st.tab_position = "bottom"
    st.adaptive_dark = True
    st._save_tabs()
    st2 = BrowserState(tabs_file=tmp_path / "tabs2.json", history_file=tmp_path / "hist2.json")
    assert st2.theme_mode == "light"
    assert st2.glass_tint == 45
    assert st2.tab_style == "compact"
    assert st2.tab_position == "bottom"
    assert st2.adaptive_dark is True

    # Popover switches orientation -> automatically flips Edge top <-> left
    seen = []
    pop = BrowserAppearancePopover(tokens=dk)
    pop.tabLayoutChanged.connect(lambda s, p: seen.append((s, p)))
    pop.orient_seg._select("vertical")
    assert seen[-1] == ("vertical", "left")
    pop.orient_seg._select("horizontal")
    assert seen[-1] == ("separate", "top")
    pop.close()

    # Safari 27.3 vertical rail: 48px collapsed -> expands on hover -> collapses on leave
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QEnterEvent
    tabs = CATBrowserTabs(colors=dk)
    tabs.set_position("left")
    tabs.set_rail_mode(True)
    tabs.addTab("⚡  CAT Docs")
    assert tabs.minimumWidth() == 48
    assert tabs.maximumWidth() == 48
    tabs.enterEvent(QEnterEvent(QPointF(10, 10), QPointF(10, 10), QPointF(10, 10)))
    assert tabs.minimumWidth() >= 180
    tabs.leaveEvent(QEvent(QEvent.Type.Leave))
    assert tabs.minimumWidth() == 48
    tabs.close()

    win.close()
    app.processEvents()

