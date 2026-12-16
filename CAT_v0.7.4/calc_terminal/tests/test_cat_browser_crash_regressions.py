from pathlib import Path
import re


ROOT = Path(__file__).parents[1]


def test_browser_switch_does_not_apply_graphics_effect_to_webengine():
    source = (ROOT / "browser_gui" / "qt_browser.py").read_text(encoding="utf-8")
    switch = source.split("def _switch_viewport_animated", 1)[1].split("def _activate_view", 1)[0]
    assert "setGraphicsEffect" not in switch
    assert "setCurrentIndex(target_idx)" in switch


def test_background_tabs_are_deferred_and_activated_on_selection():
    source = (ROOT / "browser_gui" / "qt_browser.py").read_text(encoding="utf-8")
    create_tab = source.split("def _new_tab(", 1)[1].split("def _handle_newtab_navigate_for_view", 1)[0]
    activate = source.split("def _activate_view", 1)[1].split("def _on_current_changed", 1)[0]
    assert "view._pending_url = url" in create_tab
    assert "_pending_url" in activate
    assert "_is_suspended" in activate
    assert "_load_in_view(view, url)" in activate


def test_default_chromium_watchdogs_remain_enabled_and_limits_are_bounded():
    from calc_terminal.host.launcher import get_optimal_chromium_flags

    flags = get_optimal_chromium_flags()
    for unsafe_override in (
        "--disable-gpu-watchdog", "--disable-gpu-process-crash-limit",
        "--disable-breakpad", "--disable-hang-monitor", "--ignore-gpu-blocklist",
        "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
    ):
        assert unsafe_override not in flags
    match = re.search(r"--renderer-process-limit=(\d+)", flags)
    assert match and int(match.group(1)) <= 4

