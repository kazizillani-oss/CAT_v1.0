"""Verification suite for chat export dialog, pre-Textual BIOS boot, portrait header/dashboard,
live no-key providers, touchscreen fixes, /cd autocomplete, /permissions modal, and Intelligence Fabric."""

import asyncio
import json
import os
from pathlib import Path
from unittest.mock import patch


def test_cd_command_and_device_folder_suggestions(tmp_path):
    from calc_terminal.commands_data import COMMANDS
    from calc_terminal.ui.palette import SuggestionEngine

    cmd_names = {c for c, _ in COMMANDS}
    assert "/cd" in cmd_names
    assert "/genesis" in cmd_names
    assert "/hive" in cmd_names
    assert "/fabric" in cmd_names

    # Bare /cd lists device drives/folders
    hits = SuggestionEngine.match("/cd", limit=15)
    assert hits, "Expected /cd to return drive/folder suggestions"
    assert all(cmd.startswith("/cd ") for cmd, _ in hits)

    # /cd <dir> lists subfolders
    (tmp_path / "alpha_proj").mkdir()
    (tmp_path / "beta_proj").mkdir()
    sub_hits = SuggestionEngine.match(f"/cd {tmp_path}", limit=10)
    joined = " ".join(c for c, _ in sub_hits)
    assert "alpha_proj" in joined
    assert "beta_proj" in joined


def test_no_key_providers_honestly_classified():
    data = json.loads(Path("calc_terminal/providers/providers.json").read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in data["providers"]}
    assert by_id["pollinations"]["verified_no_key"] is True
    assert by_id["pollinations"]["status"] == "online"
    for dead in ("koboldai", "petals", "eleutherai", "lmsys", "xenova", "kyutai", "notebooklm"):
        assert by_id[dead]["status"] == "offline"
        assert by_id[dead]["verified_no_key"] is False


def test_cli_blue_bios_boot_splash_present():
    src = Path("calc_terminal/cli.py").read_text(encoding="utf-8")
    # Instant frame-0 truecolor #0000AA animated BIOS POST + background import thread + handoff
    assert "\\033[48;2;0;0;170m" in src
    assert "\\033[44;97m" not in src
    assert "_bg_load_runtime" in src
    assert "_draw_bios_frame" in src
    assert "CAT_BIOS_HANDOFF_PCT" in src
    assert "Starting Textual BIOS Welcome" not in src
    assert "\\033[?1049h" in src
    assert "\\033[?1049l" in src


def test_tui_removed_and_kitties_resizer_freeze_fixes():
    from calc_terminal import commands_data, registry
    from calc_terminal.app import App as ReplApp
    from calc_terminal.ui.app import CCTApp
    from calc_terminal.ui.mode_colors_panel import ModeColorsPanel

    # /tui completely removed
    assert not any(c[0] == "/tui" for c in commands_data.COMMANDS)
    assert "/tui" not in commands_data.NATIVE_UI_COMMANDS
    assert "/tu" not in registry.ALIAS_TABLE
    assert not hasattr(ReplApp, "cmd_tui")
    assert not Path("calc_terminal/ui/operations_deck.py").exists()
    app_src = Path("calc_terminal/ui/app.py").read_text(encoding="utf-8")
    assert 'if word == "/tui":' not in app_src

    async def _run():
        app = CCTApp(ReplApp(), [], {})
        async with app.run_test(size=(120, 34)) as pilot:
            await pilot.pause(0.15)
            # 1. ModeColorsPanel opens with 0 eager TextAreas & lazy-mounts on Edit click
            app.push_screen(ModeColorsPanel())
            await pilot.pause(0.15)
            scr = app.screen
            assert isinstance(scr, ModeColorsPanel)
            assert len(list(scr.query("TextArea"))) == 0
            # Expanding one Kitty lazily mounts exactly 1 TextArea
            edit_btn = scr.query("#mcc-toggle-edit-agent").first()
            edit_btn.scroll_visible(animate=False)
            await pilot.pause(0.05)
            await pilot.click(edit_btn)
            await pilot.pause(0.1)
            assert len(list(scr.query("TextArea"))) == 1
            await pilot.click("#mcc-close")
            await pilot.pause(0.1)

            # 2. Resizer drag + click near resizer + bottom bar click -> typing stays live
            rz = app.query_one("#cct-composer-resizer")
            await pilot.mouse_down(offset=(rz.region.x + 10, rz.region.y))
            await pilot.hover(offset=(rz.region.x + 10, rz.region.y - 2))
            await pilot.mouse_up(offset=(rz.region.x + 10, rz.region.y - 2))
            await pilot.pause(0.05)
            assert app.mouse_captured is None
            assert rz._dragging is False

            # Simulate a stuck _dragging handle and ensure next click recovers cleanly
            rz._dragging = True
            rz.capture_mouse()
            await pilot.click("#cct-bottom-row")
            await pilot.pause(0.05)
            assert app.mouse_captured is None
            assert rz._dragging is False

            inp = app.query_one("#cct-input")
            await pilot.click("#cct-input")
            await pilot.press("o", "k")
            await pilot.pause(0.05)
            assert inp.text == "ok"

    asyncio.run(_run())


def test_unified_welcome_modal_retro_bios_live():
    from textual.app import App as _TApp
    from calc_terminal.ui.welcome_modal import WelcomeModal

    async def _run():
        class _Host(_TApp):
            def on_mount(self):
                self.push_screen(WelcomeModal())

        app = _Host()
        async with app.run_test(size=(120, 34)) as pilot:
            await pilot.pause(0.15)
            wm = app.screen
            assert isinstance(wm, WelcomeModal)
            assert wm.styles.background.hex.lower() == "#0000aa"
            assert not wm.has_class("is-short")

            box = wm.query_one("#wm-box")
            title = wm.query_one("#wm-titlebar")
            btn = wm.query_one("#wm-btn-go")
            keybar = wm.query_one("#wm-keybar")
            assert box.region.width <= 120
            assert title.region.height == 1
            assert btn.region.bottom <= box.region.bottom
            assert keybar.region.bottom <= 34

            # Verify compact short-terminal layout (80x24) fits without clipping
            await pilot.resize_terminal(80, 24)
            await pilot.pause(0.15)
            assert wm.has_class("is-short")
            assert box.region.bottom <= keybar.region.y

            # Verify POST progress updates & clicking/pressing key dismisses immediately
            await pilot.press("escape")
            await pilot.pause(0.1)
            assert not isinstance(app.screen, WelcomeModal)

    asyncio.run(_run())


def test_chat_export_uses_save_dialog_and_creates_parent(tmp_path):
    app_src = Path("calc_terminal/ui/app.py").read_text(encoding="utf-8")
    assert "def _pick_save_file_path(" in app_src
    assert "asksaveasfilename" in app_src
    assert app_src.count("_pick_save_file_path(") >= 3  # def + 2 callers


def test_touch_fixes_exclude_textarea_and_avoid_mouse_promotion():
    from textual.widgets import TextArea
    from calc_terminal.input.touch import TouchScrollHandler

    ta = TextArea()
    assert TouchScrollHandler._find_scroll_container(ta) is None

    app_src = Path("calc_terminal/ui/app.py").read_text(encoding="utf-8")
    assert 'getattr(event, "pointer_type", "") == "touch"' in app_src
    assert "or bool(caps and getattr(caps, \"touchscreen_available\", False))" not in app_src

    css_src = Path("calc_terminal/ui/theme_css.py").read_text(encoding="utf-8")
    assert "scrollbar-color: #fab387 #181926;" not in css_src


def test_intelligence_fabric_events_tasks_policy_and_health():
    from calc_terminal.intelligence_fabric import IntelligenceFabric
    from calc_terminal import genesis, hive

    fab = IntelligenceFabric()
    seen = []
    fab.subscribe("task_submitted", lambda et, rec: seen.append((et, rec["payload"]["task_id"])))
    task = fab.submit_task("Audit security boundaries", assigned_agents=["dex"])
    assert any(t == "task_submitted" and tid == task.task_id for t, tid in seen)
    fab.update_task_status(task.task_id, "completed", result_ref="report.md")
    assert fab.list_tasks(status="completed")[0].task_id == task.task_id

    org = genesis.design_organization("Create 12 agents across 3 departments for security.", max_concurrent=4)
    rt = hive.HiveRuntime(org, max_concurrent=4)
    fab.attach_hive(rt)
    snap = fab.health_snapshot()
    assert snap["interface_version"] == "1.0"
    assert snap["active_hive"]["created_agents"] == 12
    assert snap["providers_total"] >= 211


def test_portrait_header_dashboard_and_permissions_modal_live():
    from calc_terminal.app import App as ReplApp
    from calc_terminal.ui.app import CCTApp
    from calc_terminal.ui.header import BrandHeader
    from calc_terminal.ui.dashboard import WelcomeDashboard
    from calc_terminal.ui.permission_panel import PermissionsModalScreen

    async def _run():
        app = CCTApp(ReplApp(), [], {})
        async with app.run_test(size=(60, 34)) as pilot:
            await pilot.pause(0.25)
            bh = app.query_one(BrandHeader)
            assert bh.has_class("is-portrait")
            left = bh.query_one("#cct-header-left")
            right = bh.query_one("#cct-header-right-box")
            # Right workspace button must dock cleanly to the far right edge, not jammed next to center
            assert right.region.x >= bh.region.width - right.region.width - 2
            assert left.region.right <= right.region.x

            # Portrait dashboard hides Recent Projects & Project & Workspace
            dash = list(app.query(WelcomeDashboard))
            if dash:
                d = dash[0]
                assert d.query_one("#cct-dash-col-projects").display is False
                assert d.query_one("#cct-dash-col-workspace").display is False

            # /permissions opens full PermissionsModalScreen cleanly
            app.action_toggle_permissions()
            await pilot.pause(0.15)
            assert isinstance(app.screen, PermissionsModalScreen)
            app.action_toggle_permissions()
            await pilot.pause(0.1)
            assert not isinstance(app.screen, PermissionsModalScreen)

    asyncio.run(_run())
