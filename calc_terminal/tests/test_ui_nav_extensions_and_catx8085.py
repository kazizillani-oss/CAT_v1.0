"""
Comprehensive tests for:
1. Explorer right-side nav bar buttons (icons + borderless height-1 Explorer theme)
2. Clean Main Menu vs Users panel Developer Environment & Diagnostics placement
3. Extensions/skills NOT pre-installed or pre-enabled without user request
4. Drag-and-drop / .zip / .md Custom Extension & Skill importer (backend, Textual UI, Web API)
5. Bundled catx8085 (GNUSim8085 by Kazi Zillani) skill offline package, attribution & engine routing
"""

import base64
import io
import json
import os
import shutil
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import pytest
from textual.app import App
from textual.widgets import Button, Input, Static, Switch

from calc_terminal import extensions as ext_mgr
from calc_terminal.skills.engine import SkillsEngine, get_skills_engine
from calc_terminal.ui.app import CCTApp
from calc_terminal.ui.extensions_panel import _CreateExtensionModal, ExtensionsPanel
from calc_terminal.ui.header import _NAV_ITEMS_BASE, get_nav_items
from calc_terminal.ui.nav_screens import UserPanel
from calc_terminal.ui.session_tabs import ChatSessionTabBar
from calc_terminal.ui.workspace import WorkspaceShell


class _TestEnvIsolationMixin:
    def _isolate_ext_env(self, tmp_dir: Path):
        self._orig_reg = ext_mgr.REGISTRY_FILE
        self._orig_custom = ext_mgr.CUSTOM_EXTENSIONS_DIR
        self._orig_home = os.environ.get("HOME")
        self._orig_up = os.environ.get("USERPROFILE")
        os.environ["HOME"] = str(tmp_dir)
        os.environ["USERPROFILE"] = str(tmp_dir)
        ext_mgr.REGISTRY_FILE = tmp_dir / ".cct_extensions_registry.json"
        ext_mgr.CUSTOM_EXTENSIONS_DIR = tmp_dir / ".cct_extensions"
        ext_mgr.CUSTOM_EXTENSIONS_DIR.mkdir(parents=True, exist_ok=True)
        ext_mgr._cached_state = None
        ext_mgr._cached_mtime = 0

    def _restore_ext_env(self):
        ext_mgr.REGISTRY_FILE = self._orig_reg
        ext_mgr.CUSTOM_EXTENSIONS_DIR = self._orig_custom
        if self._orig_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self._orig_home
        if self._orig_up is None:
            os.environ.pop("USERPROFILE", None)
        else:
            os.environ["USERPROFILE"] = self._orig_up
        ext_mgr._cached_state = None
        ext_mgr._cached_mtime = 0


class TestExplorerRightSideButtonsAndTheme(unittest.IsolatedAsyncioTestCase):
    async def test_explorer_right_buttons_have_icons_and_height_1_theme(self):
        app = CCTApp(mock.MagicMock(), [], mock.MagicMock())
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(0.1)
            shell = app.query_one(WorkspaceShell)
            # Collapse Explorer so #cct-chat-nav is displayed (showing ▶ Explorer + right-side session buttons)
            if shell.explorer.display:
                shell.toggle_sidebar()
                await pilot.pause(0.15)
            nav = app.query_one("#cct-chat-nav")
            explorer_btn = app.query_one("#cct-chat-sidebar-toggle", Button)
            tab_bar = app.query_one("#cct-session-tab-bar", ChatSessionTabBar)

            tab_btn = tab_bar.query_one(".cct-session-tab", Button)
            close_btn = tab_bar.query_one(".cct-session-close-btn", Button)
            new_btn = tab_bar.query_one(".cct-session-new-btn", Button)

            # Height-1 borderless theme matching Explorer button
            assert nav.display is True
            assert nav.region.height == 1
            assert explorer_btn.region.height == 1
            for btn in (tab_btn, close_btn, new_btn):
                assert btn.region.height == 1, f"{btn.id} height={btn.region.height}, expected 1"
                assert btn.region.y == explorer_btn.region.y, f"{btn.id} y={btn.region.y} != Explorer y={explorer_btn.region.y}"
                assert btn.region.width >= 3, f"{btn.id} width too small: {btn.region.width}"
                assert str(btn.styles.border_top[0]) in ("", "none"), f"{btn.id} should have border: none, got {btn.styles.border_top}"

            # Icons + legible labels must be present
            tab_label = str(tab_btn.label)
            close_label = str(close_btn.label)
            new_label = str(new_btn.label)
            assert any(t in tab_label for t in ("Greeting", "New Chat")) and len(tab_label.strip()) > 8
            assert close_label.strip() in ("✕", "x")
            assert "New session" in new_label and len(new_label.strip()) > len("New session")


class TestMainMenuAndUsersPlacement(unittest.IsolatedAsyncioTestCase):
    def test_dev_tools_removed_from_main_menu(self):
        moved_actions = {
            "command_center",
            "project_graph",
            "workflows",
            "diffs",
            "processes",
            "cost_manager",
            "doctor",
        }
        base_actions = {a for a, _, _ in _NAV_ITEMS_BASE}
        assert base_actions.isdisjoint(moved_actions), f"Unexpected dev tools still in _NAV_ITEMS_BASE: {base_actions & moved_actions}"

        nav_actions = {a for a, _, _ in get_nav_items()}
        assert nav_actions.isdisjoint(moved_actions), f"Unexpected dev tools still in get_nav_items(): {nav_actions & moved_actions}"

    async def test_user_panel_contains_and_dispatches_dev_tools(self):
        app = CCTApp(mock.MagicMock(), [], mock.MagicMock())
        async with app.run_test(size=(120, 40)) as pilot:
            user_panel = UserPanel(lambda: {})
            await app.push_screen(user_panel)
            await pilot.pause(0.1)

            expected_buttons = [
                "#user-command-center",
                "#user-project-graph",
                "#user-workflows",
                "#user-diffs",
                "#user-processes",
                "#user-cost-manager",
                "#user-doctor",
            ]
            for bid in expected_buttons:
                btn = user_panel.query_one(bid, Button)
                assert btn is not None

            user_panel.dismiss(None)
            await pilot.pause()

            with mock.patch.object(app, "push_screen") as mocked_push:
                for act in ("command_center", "project_graph", "workflows", "diffs", "processes", "cost_manager", "doctor"):
                    assert app._open_dev_or_tool_action(act) is True
                assert mocked_push.call_count == 7


class TestExtensionsDefaultStateAndDropImporter(unittest.IsolatedAsyncioTestCase, _TestEnvIsolationMixin):
    def setUp(self):
        import tempfile
        self._tmp = Path(tempfile.mkdtemp(prefix="cat_ext_fix_"))
        self._isolate_ext_env(self._tmp)

    def tearDown(self):
        self._restore_ext_env()
        shutil.rmtree(self._tmp, ignore_errors=True)

    def test_nothing_preinstalled_or_preenabled_without_request(self):
        all_items = ext_mgr.list_extensions()
        assert len(all_items) >= 40
        assert ext_mgr.list_installed() == []
        assert ext_mgr.list_enabled() == []

        for item in all_items:
            assert item["installed"] is False, f"{item['id']} was pre-installed without user request"
            assert item["enabled"] is False, f"{item['id']} was pre-enabled without user request"
            assert item["state"] == "NOT_INSTALLED"

        # Enable on uninstalled must fail
        ok, _ = ext_mgr.enable("gestures")
        assert ok is False

        # Explicit install -> INSTALLED_ENABLED -> disable -> enable -> uninstall
        ok, _ = ext_mgr.install("gestures")
        assert ok is True
        assert ext_mgr.is_installed("gestures") is True
        assert ext_mgr.is_enabled("gestures") is True

        ok, _ = ext_mgr.disable("gestures")
        assert ok is True
        assert ext_mgr.is_installed("gestures") is True
        assert ext_mgr.is_enabled("gestures") is False

        ok, _ = ext_mgr.enable("gestures")
        assert ok is True
        assert ext_mgr.is_enabled("gestures") is True

    def test_import_markdown_and_zip_and_reject_traversal(self):
        # 1. Markdown (.md) import staged as uninstalled first, then install & enable
        md_file = self._tmp / "circuit-solver.md"
        md_file.write_text(
            "---\n"
            "name: Circuit Solver Skill\n"
            "description: Analyze nodal voltages and KVL equations\n"
            "category: Engineering\n"
            "version: 1.2.0\n"
            "---\n\n"
            "# Circuit Solver\nUse nodal analysis.\n",
            encoding="utf-8",
        )
        ok, msg, meta = ext_mgr.import_custom_extension_package(
            source_path=f'"{md_file}"',
            auto_install=False,
            auto_enable=False,
        )
        assert ok is True, msg
        sid = meta["id"]
        assert sid == "circuit_solver_skill"
        assert ext_mgr.is_installed(sid) is False
        assert ext_mgr.is_enabled(sid) is False

        # Now user clicks Install -> becomes installed & enabled and usable by SkillsEngine
        inst_ok, _ = ext_mgr.install(sid)
        assert inst_ok is True
        assert ext_mgr.is_installed(sid) is True
        assert ext_mgr.is_enabled(sid) is True
        assert sid in {s.skill_id for s in get_skills_engine().list_skills()}

        # 2. Valid .zip package import
        zip_path = self._tmp / "zip-pack.zip"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("my-pack/SKILL.md", "---\nname: ZIP Helper Skill\ndescription: Helps from zip\n---\nInstructions body.\n")
            zf.writestr("my-pack/scripts/helper.py", "def run():\n    return 'ok'\n")
        zip_path.write_bytes(buf.getvalue())

        ok_z, msg_z, meta_z = ext_mgr.import_custom_extension_package(
            source_path=str(zip_path),
            auto_install=True,
            auto_enable=True,
        )
        assert ok_z is True, msg_z
        assert meta_z["installed"] is True
        assert meta_z["enabled"] is True
        assert (ext_mgr.CUSTOM_EXTENSIONS_DIR / meta_z["id"] / "scripts" / "helper.py").is_file()

        # 3. Malicious path-traversal ZIP rejection
        evil_buf = io.BytesIO()
        with zipfile.ZipFile(evil_buf, "w") as zf:
            zf.writestr("SKILL.md", "---\nname: Bad\n---\n")
            zf.writestr("../../outside.py", "print('pwn')")
        bad_info = ext_mgr.inspect_local_skill_package(raw_bytes=evil_buf.getvalue(), filename="evil.zip")
        assert bad_info["valid"] is False
        assert "SECURITY REJECTION" in bad_info["error"]

    async def test_create_extension_modal_drag_drop_markdown_ui(self):
        md_file = self._tmp / "dropped_helper.md"
        md_file.write_text(
            "---\n"
            "name: Dropped Skill Helper\n"
            "description: Imported cleanly via dropbox\n"
            "icon: 🧩\n"
            "category: Imported Skills\n"
            "---\n\nFollow the dropped instructions.\n",
            encoding="utf-8",
        )

        class _HostApp(App):
            def compose(self):
                yield Button("Host", id="host-btn")

        app = _HostApp()
        async with app.run_test(size=(100, 38)) as pilot:
            modal = _CreateExtensionModal()
            app.push_screen(modal)
            await pilot.pause(0.1)

            drop_inp = modal.query_one("#input-ext-drop-path", Input)
            drop_inp.value = str(md_file)
            modal.query_one("#btn-ext-inspect-drop", Button).press()
            await pilot.pause(0.1)

            assert modal.query_one("#input-ext-name", Input).value == "Dropped Skill Helper"
            assert modal.query_one("#input-ext-id", Input).value == "dropped_skill_helper"
            assert modal.query_one("#input-ext-type", Input).value == "skill"
            assert "Ready [MARKDOWN]" in str(modal.query_one("#create-drop-preview", Static).render())

            modal.query_one("#create-submit", Button).press()
            await pilot.pause(0.1)

            assert ext_mgr.is_installed("dropped_skill_helper") is True
            assert ext_mgr.is_enabled("dropped_skill_helper") is True

    async def test_web_api_import_endpoint(self):
        from calc_terminal.web.server import import_extension_package, ExtensionImportRequest
        md_bytes = "---\nname: Web Dropped Skill\ndescription: Uploaded over web dropzone\n---\nBody\n".encode("utf-8")
        b64 = base64.b64encode(md_bytes).decode("ascii")

        insp_req = ExtensionImportRequest(filename="web_dropped.md", content_base64=b64, inspect_only=True)
        insp_res = await import_extension_package(insp_req)
        assert insp_res["success"] is True
        assert insp_res["name"] == "Web Dropped Skill"

        imp_req = ExtensionImportRequest(
            filename="web_dropped.md",
            content_base64=b64,
            auto_install=False,
            auto_enable=False,
        )
        imp_res = await import_extension_package(imp_req)
        assert imp_res["success"] is True
        assert imp_res["extension"]["installed"] is False
        ok_inst, _ = ext_mgr.install("web_dropped_skill")
        assert ok_inst is True
        assert ext_mgr.is_enabled("web_dropped_skill") is True


def test_catx8085_skill_bundled_and_discoverable(tmp_path):
    builtin_dir = Path(__file__).parent.parent / "skills" / "builtin" / "catx8085"
    assert (builtin_dir / "SKILL.md").is_file()
    assert (builtin_dir / "catx8085-banner.svg").is_file()
    assert (builtin_dir / "references" / "opcode-vault.md").is_file()
    assert (builtin_dir / "scripts" / "sim8085_tui.py").is_file()
    assert (builtin_dir / "scripts" / "sim8085_mcp_agent.py").is_file()

    # Attribution in manifest.json
    manifest_data = json.loads((builtin_dir.parent / "manifest.json").read_text(encoding="utf-8"))
    by_id = {s["cat_skill_id"]: s for s in manifest_data["skills"]}
    assert "catx8085" in by_id
    assert by_id["catx8085"]["original_creator"] == "Kazi Zillani"
    assert "kazizillani-oss/catx8085-gnusim8085_by_Kazi-Zillani" in by_id["catx8085"]["repository"]

    # Fresh SkillsEngine loads catx8085 cleanly
    eng = SkillsEngine(builtin_dir=builtin_dir.parent)
    meta = eng.get_skill("catx8085")
    assert meta is not None
    assert meta.creator == "Kazi Zillani"
    instr = eng.load_skill_instructions("catx8085")
    assert "GNUSim8085" in instr
    assert "/gnu8085" in instr
    detected = eng.detect_relevant_skills("Please solve my /gnu8085 Intel 8085 assembly assignment")
    assert "catx8085" in detected

    # In ExtensionsManager on clean registry, catx8085 is listed NOT_INSTALLED until user installs it
    orig_reg = ext_mgr.REGISTRY_FILE
    orig_custom = ext_mgr.CUSTOM_EXTENSIONS_DIR
    ext_mgr.REGISTRY_FILE = tmp_path / ".cct_extensions_registry.json"
    ext_mgr.CUSTOM_EXTENSIONS_DIR = tmp_path / ".cct_extensions"
    ext_mgr.CUSTOM_EXTENSIONS_DIR.mkdir(parents=True, exist_ok=True)
    ext_mgr._cached_state = None
    ext_mgr._cached_mtime = 0
    try:
        m = ext_mgr.get_metadata("catx8085")
        assert m is not None
        assert m["installed"] is False
        assert m["enabled"] is False
        ok, _ = ext_mgr.install("catx8085")
        assert ok is True
        assert ext_mgr.is_enabled("catx8085") is True
    finally:
        ext_mgr.REGISTRY_FILE = orig_reg
        ext_mgr.CUSTOM_EXTENSIONS_DIR = orig_custom
        ext_mgr._cached_state = None
        ext_mgr._cached_mtime = 0
