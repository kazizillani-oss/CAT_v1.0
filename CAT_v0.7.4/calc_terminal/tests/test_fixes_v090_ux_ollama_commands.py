"""Regression & integration tests covering user-reported UX, Ollama, Workflows, and / command fixes."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


class _FakeResponse:
    def __init__(self, lines):
        self.status_code = 200
        self._lines = list(lines)
        self.headers = {}
        self.text = ""

    def iter_lines(self, decode_unicode=True):
        for ln in self._lines:
            yield ln

    def close(self):
        pass


class TestOllamaAndAgentFixes(unittest.TestCase):
    def test_profile_detects_deepseek_r1_tool_and_reasoning_capabilities(self):
        from calc_terminal.models.profiles import detect_capabilities

        caps = detect_capabilities("ollama", "deepseek-r1:latest")
        self.assertTrue(caps.reasoning)
        self.assertTrue(caps.tool_calling)
        self.assertTrue(caps.instruction_following)
        self.assertGreaterEqual(caps.context_length, 8192)

        qwen_caps = detect_capabilities("ollama", "qwen3:8b")
        self.assertTrue(qwen_caps.reasoning)
        self.assertTrue(qwen_caps.tool_calling)

    def test_ollama_recovers_json_when_exhausted_inside_thinking_and_scales_budget(self):
        from calc_terminal.providers.ollama_adapter import OllamaProvider

        prov = OllamaProvider()
        captured_payloads = []
        stream_lines = [
            json.dumps({"message": {"role": "assistant", "content": '<think>Need to read file. {"action": "tool", "tool": "read_file", "args": {"path": "app.py"}}'}, "done": False}),
            json.dumps({"message": {"role": "assistant", "content": ""}, "done": True}),
        ]

        def _fake_post(url, json=None, timeout=None, stream=True):
            captured_payloads.append(json)
            return _FakeResponse(stream_lines)

        with patch("requests.post", side_effect=_fake_post):
            out = "".join(prov.stream_chat(
                model="deepseek-r1:latest",
                messages=[{"role": "system", "content": "ACTIVE WORKSPACE\nAVAILABLE TOOLS"}, {"role": "user", "content": "Inspect app.py"}],
            ))

        self.assertEqual(len(captured_payloads), 1)
        opts = captured_payloads[0]["options"]
        self.assertGreaterEqual(opts["num_ctx"], 8192)
        self.assertGreaterEqual(opts["num_predict"], 4096)
        self.assertIn('"read_file"', out)

    def test_ollama_native_tool_calls_chunk_converted(self):
        from calc_terminal.providers.ollama_adapter import OllamaProvider

        prov = OllamaProvider()
        lines = [
            json.dumps({"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "list_directory", "arguments": {"path": "."}}}]}, "done": True})
        ]
        with patch("requests.post", return_value=_FakeResponse(lines)):
            out = "".join(prov.stream_chat(model="qwen2.5:7b", messages=[{"role": "user", "content": "ls"}]))
        parsed = json.loads(out)
        self.assertEqual(parsed["action"], "tool")
        self.assertEqual(parsed["tool"], "list_directory")

    def test_agent_normalizes_openai_hermes_and_aliases(self):
        from calc_terminal.agent import _normalize_action

        act = _normalize_action({"name": "run_command", "arguments": {"command": "echo hi"}})
        self.assertIsNotNone(act)
        self.assertEqual(act["action"], "tool")
        self.assertEqual(act["tool"], "run_terminal")
        self.assertEqual(act["args"]["command"], "echo hi")

    def test_workflow_builder_passes_upstream_outputs_and_reports_agent_errors(self):
        from calc_terminal.workflow_builder import WorkflowBuilder

        with tempfile.TemporaryDirectory() as tmp:
            wb = WorkflowBuilder(storage_dir=tmp)
            wf = wb.create_workflow(
                name="Chain Test",
                description="Test upstream forwarding",
                nodes=[
                    {"id": "step_cmd", "name": "Cmd", "node_type": "command", "payload": "echo HELLO_WORKFLOW"},
                    {"id": "step_agent", "name": "Agent", "node_type": "agent", "payload": "Summarize", "depends_on": ["step_cmd"]},
                ],
                wf_id="wf_chain_test",
            )
            seen_prompts = []

            def _fake_agent(prompt, max_steps=8, verbose=False):
                seen_prompts.append(prompt)
                return "Could not reach your local Ollama server.", [], {}

            with patch("calc_terminal.agent.run_agent", side_effect=_fake_agent), \
                 patch("calc_terminal.permissions.manager.allowed", return_value=True), \
                 patch.object(__import__("calc_terminal.permissions", fromlist=["manager"]).manager, "mode", "auto"):
                res = wb.run_workflow(wf.id, workspace_root=tmp)

            self.assertEqual(len(seen_prompts), 1)
            self.assertIn("HELLO_WORKFLOW", seen_prompts[0])
            self.assertFalse(res["success"])
            self.assertEqual(res["steps"]["step_agent"]["status"], "failed")

    def test_aicore_preserves_full_system_prompt_for_local_reasoning_models(self):
        from calc_terminal import aicore

        big_sys = ("A" * 1200) + "\n## ACTIVE WORKSPACE\nRoot: /repo\n" + '{"action": "tool"}'
        captured = {}

        def _fake_ollama_stream(self, model, messages, **kwargs):
            captured["sys"] = messages[0]["content"]
            yield '{"action": "final", "text": "ok"}'

        with patch("calc_terminal.ollama_download.ensure_ollama_running", return_value=(True, "ok")), \
             patch("calc_terminal.providers.ollama_adapter.OllamaProvider.stream_chat", _fake_ollama_stream):
            cfg = {"provider": "OLLAMA", "model": "deepseek-r1:latest", "base_url": "http://localhost:11434"}
            res = "".join(aicore.stream_ai("hi", system_prompt=big_sys, config=cfg))

        self.assertEqual(res, '{"action": "final", "text": "ok"}')
        self.assertIn("ACTIVE WORKSPACE", captured["sys"])
        self.assertIn('{"action": "tool"}', captured["sys"])


class TestDynamicSlashCommands(unittest.TestCase):
    def test_palette_recommends_enabled_custom_commands_and_skills(self):
        from calc_terminal.commands_registry import CommandSpec, CustomCommandRegistry
        from calc_terminal.ui.palette import SuggestionEngine

        with tempfile.TemporaryDirectory() as tmp:
            reg = CustomCommandRegistry(Path(tmp) / "reg.json")
            ok, err = reg.register(
                CommandSpec(id="ext_hello", name="helloext", description="Greeting from custom extension", extension_id="my_ext", enabled=True),
                persist=False,
            )
            self.assertTrue(ok, err)
            fake_exts = [
                {"id": "catx8085", "name": "CATx8085", "description": "8085 simulator", "type": "skill", "installed": True, "enabled": True, "icon": "🧮"},
                {"id": "disabled_ext", "name": "Disabled", "description": "Should not show", "type": "skill", "installed": False, "enabled": False},
            ]
            with patch("calc_terminal.commands_registry.get_command_registry", return_value=reg), \
                 patch("calc_terminal.extensions.list_enabled", return_value=[fake_exts[0]]), \
                 patch("calc_terminal.extensions.get_metadata", side_effect=lambda eid: fake_exts[0] if eid == "catx8085" else None):
                top_items = [c for c, _ in SuggestionEngine.match("/", limit=30)]
                self.assertIn("/helloext", top_items)
                self.assertIn("/gnu8085", top_items)
                self.assertIn("/catx8085", top_items)
                self.assertNotIn("/disabled_ext", top_items)

                gnu_hits = [c for c, _ in SuggestionEngine.match("/gnu", limit=10)]
                self.assertIn("/gnu8085", gnu_hits)


@pytest.mark.anyio
async def test_user_workflows_modal_close_buttons_dropzone_click_and_chat_cmd():
    from calc_terminal.commands_registry import CommandSpec, CustomCommandRegistry
    from calc_terminal.ui.app import CCTApp
    from calc_terminal.ui.extensions_panel import _CreateExtensionModal, _DetailsPanel, _InstallGitHubModal
    from calc_terminal.ui.workflow_studio_screen import WorkflowStudioScreen

    app = CCTApp(MagicMock(), [], MagicMock())
    app._workspace_root = tempfile.gettempdir()
    async with app.run_test(size=(110, 34)) as pilot:
        await pilot.pause(0.1)

        # 1. Workflows button inside UserPanel is cleanly visible (unclipped), no raw hex leakage, and Provider is not unknown
        with patch.object(app, "_model_label", return_value="OLLAMA deepseek-r1:latest"), \
             patch.object(app, "_chat_provider_model", return_value=("ollama", "deepseek-r1:latest")):
            app._handle_command("/users")
            await pilot.pause(0.08)
        u_close = app.screen.query_one("#user-close-btn")
        assert u_close.region.width <= 4 and u_close.region.height == 1
        u_prov = str(app.screen.query_one("#user-provider").render())
        assert "unknown" not in u_prov.lower() and "OLLAMA" in u_prov
        u_kitty = str(app.screen.query_one("#user-modecolors-preview").render())
        assert "#" not in u_kitty and "Active Kitty:" in u_kitty
        wf_btn = app.screen.query_one("#user-workflows")
        cc_btn = app.screen.query_one("#user-command-center")
        pg_btn = app.screen.query_one("#user-project-graph")
        wf_box = wf_btn.parent.parent
        assert wf_btn.region.width >= 14, f"Workflows button too narrow: {wf_btn.region}"
        assert wf_btn.region.right <= wf_box.region.right, f"Workflows clipped: {wf_btn.region} vs {wf_box.region}"
        assert cc_btn.region.y == pg_btn.region.y and wf_btn.region.y > cc_btn.region.y
        wf_btn.scroll_visible(animate=False)
        await pilot.pause(0.05)
        await pilot.click("#user-workflows")
        await pilot.pause(0.08)
        assert isinstance(app.screen, WorkflowStudioScreen)
        wf_close = app.screen.query_one("#wf-close-top")
        wf_box = app.screen.query_one("#wf-box")
        assert wf_close.region.width <= 4
        assert wf_close.region.height == 1
        assert wf_close.region.right < wf_box.region.right
        await pilot.press("escape")
        await pilot.pause(0.05)
        while len(app.screen_stack) > 1:
            await pilot.press("escape")
            await pilot.pause(0.05)

        # 1a. Version 1.0.0 & repo CAT_v1.0 check + in-place ProviderScreen navigation (no row rebuild)
        from calc_terminal import identity, __version__, cli
        from calc_terminal.model import ProviderScreen
        assert identity.APP_VERSION == "1.0.0"
        assert __version__ == "1.0.0"
        assert cli.CAT_GITHUB_REPO == "kazizillani-oss/CAT_v1.0"
        app.push_screen(ProviderScreen(embedded=True))
        await pilot.pause(0.08)
        first_row = app.screen._row_widgets[0]
        await pilot.press("down")
        await pilot.pause(0.03)
        assert app.screen._selected_index == 1
        assert app.screen._row_widgets[0] is first_row  # updated in-place, not recreated
        await pilot.press("escape")
        await pilot.pause(0.05)

        # 1b. Collapsed Explorer defers DirectoryTree mount until expanded, then mounts _CATDirectoryTree
        from calc_terminal.ui.sidebar import _CATDirectoryTree
        exp = app._workspace_shell.explorer
        exp.set_width(0)
        with tempfile.TemporaryDirectory() as ws_tmp:
            exp.open_folder(ws_tmp)
            await pilot.pause(0.05)
            assert not exp._tree_mounted
            assert exp._pending_tree_path == os.path.abspath(ws_tmp)
            exp.set_width(26)
            await pilot.pause(0.05)
            assert exp._tree_mounted
            assert len(exp.query(_CATDirectoryTree)) == 1

        # 2. Close button bounds across GitHub, Details, and Create Extension modals
        for cls, cid, bid in [
            (_InstallGitHubModal, "#gh-close", "#gh-box"),
            (_DetailsPanel, "#det-close", "#det-box"),
            (_CreateExtensionModal, "#create-close", "#create-ext-box"),
        ]:
            app.push_screen(cls("gestures") if cls is _DetailsPanel else cls())
            await pilot.pause(0.08)
            c = app.screen.query_one(cid)
            b = app.screen.query_one(bid)
            assert c.region.width <= 4, f"{cls.__name__} close too wide: {c.region}"
            assert c.region.height == 1, f"{cls.__name__} close wrong height: {c.region}"
            assert c.region.right < b.region.right, f"{cls.__name__} overflows box border"

            if cls is _CreateExtensionModal:
                actions = app.screen.query_one("#create-ext-actions")
                assert actions.region.bottom <= 34, f"Actions clipped off screen: {actions.region}"
                opened = []
                app.screen._open_file_dialog_fn = lambda: (opened.append(True) or "")
                await pilot.click("#create-dropzone-title")
                await pilot.pause(0.04)
                await pilot.click("#create-dropzone-sub")
                await pilot.pause(0.04)
                assert len(opened) == 2

            await pilot.press("escape")
            await pilot.pause(0.05)

        # 3. Added extension slash command executes directly in chat without Unknown command
        tmp = tempfile.mkdtemp()
        reg = CustomCommandRegistry(Path(tmp) / "reg.json")
        reg.register(
            CommandSpec(
                id="cmd_ping",
                name="pingext",
                description="Ping custom extension",
                extension_id="custom_ping",
                handler=lambda argv: print(f"PONG:{','.join(argv)}") or 0,
                enabled=True,
            ),
            persist=False,
        )
        notes = []
        orig_note = app._system_note
        app._system_note = lambda msg, **kw: (notes.append(msg), orig_note(msg, **kw))
        with patch("calc_terminal.commands_registry.get_command_registry", return_value=reg):
            app._handle_command("/pingext alpha beta")
            await pilot.pause(0.05)
        assert any("PONG:alpha,beta" in n for n in notes)


if __name__ == "__main__":
    unittest.main()
