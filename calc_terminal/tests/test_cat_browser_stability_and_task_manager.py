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
    flags = get_optimal_chromium_flags()
    assert "NetworkServiceInProcess2" not in flags
    assert "--disable-features=" in flags
    assert "--disable-gpu-vsync" not in flags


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
