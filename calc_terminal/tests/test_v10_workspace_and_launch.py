"""
CAT CLI v1.0.0 — End-to-end workspace detection, launch, mode execution,
and GitHub configuration regression tests.
"""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from calc_terminal import agent as cct_agent
from calc_terminal import aicore
from calc_terminal import cli
from calc_terminal import projects
from calc_terminal import workspace as ws_paths


REPO_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / ".git").exists() or (p / "install.ps1").exists()),
    Path(__file__).resolve().parents[2],
)


class TestV10WorkspaceAndLaunch(unittest.TestCase):
    def setUp(self):
        self._orig_cwd = os.getcwd()
        self._orig_active = ws_paths.active_project()
        self._orig_data_dir = os.environ.get("CCT_DATA_DIR")
        self._orig_no_auth = os.environ.get("CAT_ALLOW_NO_AUTH")
        self._orig_store = projects.STORE_PATH
        self._tmp = tempfile.mkdtemp(prefix="cat_v10_test_")
        os.environ["CCT_DATA_DIR"] = os.path.join(self._tmp, "appdata_cct")
        os.environ["CAT_ALLOW_NO_AUTH"] = "1"
        projects.STORE_PATH = os.path.join(self._tmp, ".cct_recent_projects.json")
        ws_paths.set_active_project(None)

    def tearDown(self):
        try:
            os.chdir(self._orig_cwd)
        except Exception:
            pass
        ws_paths.set_active_project(self._orig_active)
        projects.STORE_PATH = self._orig_store
        if self._orig_data_dir is None:
            os.environ.pop("CCT_DATA_DIR", None)
        else:
            os.environ["CCT_DATA_DIR"] = self._orig_data_dir
        if self._orig_no_auth is None:
            os.environ.pop("CAT_ALLOW_NO_AUTH", None)
        else:
            os.environ["CAT_ALLOW_NO_AUTH"] = self._orig_no_auth
        shutil.rmtree(self._tmp, ignore_errors=True)

    # ------------------------------------------------------------------
    # 1 & 2. Source repo & launcher dir discrimination
    # ------------------------------------------------------------------
    def test_source_repository_and_subdirs_redirect_to_home(self):
        home = os.path.normcase(os.path.abspath(os.path.expanduser("~")))
        for target in (
            str(REPO_ROOT),
            str(REPO_ROOT / "CAT_v0.7.4"),
            str(REPO_ROOT / "calc_terminal"),
        ):
            self.assertTrue(ws_paths.path_is_cat_source_dir(target), f"Expected CAT source dir: {target}")
            self.assertEqual(
                os.path.normcase(ws_paths.detect_workspace(target)),
                home,
                f"Expected redirect to ~ for {target}",
            )

        fake_cat_v1 = os.path.join(self._tmp, "CAT_v1.0")
        os.makedirs(os.path.join(fake_cat_v1, "calc_terminal"), exist_ok=True)
        with open(os.path.join(fake_cat_v1, "calc_terminal", "cat.py"), "w", encoding="utf-8") as f:
            f.write("# mock\n")
        self.assertTrue(ws_paths.path_is_cat_source_dir(fake_cat_v1))
        self.assertEqual(
            os.path.normcase(ws_paths.detect_workspace(fake_cat_v1)),
            home,
        )
        # User repo containing cat.py must NOT be rejected by _is_launcher_dir
        with open(os.path.join(fake_cat_v1, "cat.py"), "w", encoding="utf-8") as f:
            f.write("print('user cat script')\n")
        self.assertFalse(ws_paths._is_launcher_dir(fake_cat_v1))
        self.assertEqual(
            os.path.normcase(ws_paths.detect_workspace(fake_cat_v1)),
            home,
        )
        # set_active_project must redirect CAT source dirs to ~
        ws_paths.set_active_project(fake_cat_v1)
        self.assertEqual(os.path.normcase(ws_paths.active_project()), home)

    def test_installed_app_tree_and_scripts_dir_are_rejected(self):
        scripts_dir = os.path.join(self._tmp, "Python312", "Scripts")
        os.makedirs(scripts_dir, exist_ok=True)
        with open(os.path.join(scripts_dir, "cat.exe"), "wb") as f:
            f.write(b"")
        self.assertTrue(ws_paths._is_launcher_dir(scripts_dir))
        self.assertNotEqual(
            os.path.normcase(ws_paths.detect_workspace(scripts_dir) or ""),
            os.path.normcase(scripts_dir),
        )

        prog_dir = os.path.join(self._tmp, "AppData", "Local", "Programs", "CAT", "lib", "calc_terminal")
        os.makedirs(prog_dir, exist_ok=True)
        self.assertTrue(ws_paths.path_is_app_tree(prog_dir))
        self.assertNotEqual(
            os.path.normcase(ws_paths.detect_workspace(prog_dir) or ""),
            os.path.normcase(prog_dir),
        )

    # ------------------------------------------------------------------
    # 3. Unrelated directories, parent git repos, spaces & special chars
    # ------------------------------------------------------------------
    def test_unrelated_nested_project_with_spaces_and_special_chars_wins_over_parent_git(self):
        parent_git = os.path.join(self._tmp, "ParentGitRepo")
        nested = os.path.join(parent_git, "My Project {v1.0} (alpha)")
        os.makedirs(nested, exist_ok=True)
        subprocess.run(["git", "init"], cwd=parent_git, capture_output=True, check=True)

        detected = ws_paths.detect_workspace(nested)
        self.assertEqual(
            os.path.normcase(detected),
            os.path.normcase(os.path.abspath(nested)),
        )

    # ------------------------------------------------------------------
    # 4. Real shell launches: Fresh Git clone, PowerShell & CMD
    # ------------------------------------------------------------------
    def test_fresh_git_clone_first_launch_and_shell_invocations(self):
        clone_dir = os.path.join(self._tmp, "CAT_v1.0")
        clone_res = subprocess.run(
            ["git", "clone", "--depth", "1", REPO_ROOT.as_uri(), clone_dir],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if clone_res.returncode != 0:
            # Windows AppContainer sandboxes block MSYS sh.exe (0xC0000022) during git clone;
            # fall back to a repo checkout copy only when that OS sandbox error occurs.
            err_txt = clone_res.stderr or ""
            msys_blocked = ("0xC0000022" in err_txt) or ("NtCreateDirectoryObject" in err_txt)
            self.assertTrue(msys_blocked, f"git clone failed: {err_txt}")
            if os.path.exists(clone_dir):
                shutil.rmtree(clone_dir, ignore_errors=True)
            os.makedirs(clone_dir, exist_ok=True)
            shutil.copytree(
                str(REPO_ROOT / "calc_terminal"),
                os.path.join(clone_dir, "calc_terminal"),
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.sqlite*"),
            )
            for fname in ("pyproject.toml", "setup.py", "app.py", "README.md"):
                src_f = REPO_ROOT / fname
                if src_f.is_file():
                    shutil.copy2(str(src_f), os.path.join(clone_dir, fname))
            subprocess.run(["git", "init"], cwd=clone_dir, capture_output=True, check=True)
        else:
            # When running pre-commit on dirty working tree, overlay uncommitted calc_terminal edits.
            st = subprocess.run(
                ["git", "status", "--porcelain", "calc_terminal"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            if st.stdout.strip():
                shutil.copytree(
                    str(REPO_ROOT / "calc_terminal"),
                    os.path.join(clone_dir, "calc_terminal"),
                    dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.sqlite*"),
                )

        proj_dir = os.path.join(self._tmp, "Proj {With Spaces & Special}")
        os.makedirs(proj_dir, exist_ok=True)
        with open(os.path.join(proj_dir, "hello.txt"), "w", encoding="utf-8") as f:
            f.write("workspace-ok")

        env = os.environ.copy()
        env["PYTHONPATH"] = clone_dir
        env["CCT_DATA_DIR"] = os.path.join(self._tmp, "fresh_cct_data")
        env["CAT_ALLOW_NO_AUTH"] = "1"

        probe_script = os.path.join(self._tmp, "probe_first_run.py")
        with open(probe_script, "w", encoding="utf-8") as f:
            f.write(
                "import os\n"
                "from calc_terminal import first_run, workspace\n"
                "assert first_run.ensure_first_run() == 0\n"
                "print('CWD=' + os.getcwd())\n"
                "print('DET=' + str(workspace.detect_workspace()))\n"
            )
        cli_cwd_script = os.path.join(self._tmp, "probe_cli_cwd.py")
        with open(cli_cwd_script, "w", encoding="utf-8") as f:
            f.write(
                "from unittest.mock import patch\n"
                "from calc_terminal import cli, fomoji_auth, fomoji_manager, workspace\n"
                "workspace.set_active_project(None)\n"
                "with patch.object(fomoji_manager, 'initialize_fomoji_subsystem', return_value=(False, 'offline')), \\\n"
                "     patch.object(fomoji_auth, '_request', side_effect=fomoji_auth.FomojiAuthError('offline')), \\\n"
                "     patch.object(cli, '_launch_cat_terminal', return_value=0):\n"
                "    cli.main([])\n"
                "print('CLI_ACTIVE=' + str(workspace.active_project()))\n"
            )
        cli_arg_probe = (
            "import sys; from unittest.mock import patch; "
            "from calc_terminal import cli, fomoji_auth, fomoji_manager, workspace; "
            "workspace.set_active_project(None); "
            "patch.object(fomoji_manager, 'initialize_fomoji_subsystem', return_value=(False, 'offline')).start(); "
            "patch.object(fomoji_auth, '_request', side_effect=fomoji_auth.FomojiAuthError('offline')).start(); "
            "patch.object(cli, '_launch_cat_terminal', return_value=0).start(); "
            "cli.main([sys.argv[1]]); "
            "print('CLI_ARG_ACTIVE=' + str(workspace.active_project()))"
        )

        # Launch inside cloned CAT_v1.0 directory via cmd.exe — MUST redirect to ~
        home_abs = os.path.abspath(os.path.expanduser("~"))
        if os.name == "nt":
            cmd_res = subprocess.run(
                f'cmd.exe /c ""{sys.executable}" "{probe_script}""',
                cwd=clone_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(cmd_res.returncode, 0, cmd_res.stderr)
            self.assertIn(f"DET={home_abs}", cmd_res.stdout)

            cmd_cli_res = subprocess.run(
                f'cmd.exe /c ""{sys.executable}" "{cli_cwd_script}""',
                cwd=clone_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(cmd_cli_res.returncode, 0, cmd_cli_res.stderr)
            self.assertIn(f"CLI_ACTIVE={home_abs}", cmd_cli_res.stdout)

            # Launch inside unrelated project dir with spaces & braces via PowerShell (-NoProfile)
            ps_cmd = f'& "{sys.executable}" "{probe_script}"'
            ps_res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", ps_cmd],
                cwd=proj_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(ps_res.returncode, 0, ps_res.stderr)
            self.assertIn(f"CWD={os.path.abspath(proj_dir)}", ps_res.stdout)
            self.assertIn(f"DET={os.path.abspath(proj_dir)}", ps_res.stdout)

            ps_cli_cmd = f'& "{sys.executable}" "{cli_cwd_script}"'
            ps_cli_res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", ps_cli_cmd],
                cwd=proj_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(ps_cli_res.returncode, 0, ps_cli_res.stderr)
            self.assertIn(f"CLI_ACTIVE={os.path.abspath(proj_dir)}", ps_cli_res.stdout)

            # Launch CLI with positional workspace path argument from clone_dir
            arg_res = subprocess.run(
                [sys.executable, "-c", cli_arg_probe, proj_dir],
                cwd=clone_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(arg_res.returncode, 0, arg_res.stderr)
            self.assertIn(f"CLI_ARG_ACTIVE={os.path.abspath(proj_dir)}", arg_res.stdout)

            # Verify `python -m calc_terminal.cli --version` exits 0 with current APP_VERSION
            from calc_terminal.identity import APP_VERSION
            ver_res = subprocess.run(
                [sys.executable, "-m", "calc_terminal.cli", "--version"],
                cwd=proj_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(ver_res.returncode, 0, ver_res.stderr)
            self.assertIn(APP_VERSION, ver_res.stdout)

    # ------------------------------------------------------------------
    # 5 & 7. TUI launch from source repo + chat access + switching dirs
    # ------------------------------------------------------------------
    def test_tui_launch_from_source_repo_allows_chat_and_switches_workspaces(self):
        from calc_terminal.app import App
        from calc_terminal.ui.app import CCTApp
        from calc_terminal.ui.sidebar import OpenWorkspaceScreen, RecentWorkspacesScreen
        from calc_terminal.ui.welcome_modal import WelcomeModal

        ws_a = os.path.join(self._tmp, "Workspace A {One}")
        ws_b = os.path.join(self._tmp, "Workspace B {Two}")
        os.makedirs(ws_a, exist_ok=True)
        os.makedirs(ws_b, exist_ok=True)
        with open(os.path.join(ws_a, "a.py"), "w", encoding="utf-8") as f:
            f.write("A_VAR = 1\n")
        with open(os.path.join(ws_b, "b.py"), "w", encoding="utf-8") as f:
            f.write("B_VAR = 2\n")

        os.chdir(str(REPO_ROOT))
        home_abs = os.path.abspath(os.path.expanduser("~"))
        ws_paths.set_active_project(str(REPO_ROOT))
        repl = App()
        app = CCTApp(repl, repl.history, {"solved": 0, "provider": "none", "model": "none"})
        app._suppress_welcome_modal = False

        async def _run():
            with patch.object(aicore, "load_config", return_value={"provider": "openai", "model": "gpt-test"}):
                async with app.run_test(size=(110, 38), headless=True) as pilot:
                    await pilot.pause(0.25)
                    # Should NEVER force OpenWorkspaceScreen or RecentWorkspacesScreen
                    for sc in app.screen_stack:
                        self.assertNotIsInstance(sc, (OpenWorkspaceScreen, RecentWorkspacesScreen))
                    if any(isinstance(s, WelcomeModal) for s in app.screen_stack):
                        await pilot.press("escape")
                        await pilot.pause(0.15)
                    self.assertFalse(app.composer.disabled)
                    self.assertEqual(
                        os.path.normcase(ws_paths.active_project()),
                        os.path.normcase(home_abs),
                    )
                    self.assertNotEqual(app.brand_header._workspace_path, "No workspace open")

                    # Chat is immediately usable without forced folder selection
                    from calc_terminal.ui.events import MessageSubmitted
                    app.on_message_submitted(MessageSubmitted("who made you", []))
                    await pilot.pause(0.1)
                    self.assertTrue(
                        any(t.role == "assistant" for t in app.session.turns),
                        "Expected direct assistant reply in chat without folder blocker",
                    )

                    # Switch to Workspace A then Workspace B
                    await app._open_folder(ws_a)
                    self.assertEqual(os.path.normcase(ws_paths.root_dir()), os.path.normcase(ws_a))
                    await app._open_folder(ws_b)
                    self.assertEqual(os.path.normcase(ws_paths.root_dir()), os.path.normcase(ws_b))
                    self.assertEqual(os.path.normcase(app._workspace_root), os.path.normcase(ws_b))

        asyncio.run(_run())

    # ------------------------------------------------------------------
    # 6. File reading, editing, searching, modes target active workspace
    # ------------------------------------------------------------------
    def test_modes_and_file_tools_operate_in_active_workspace_only(self):
        ws_other = os.path.join(self._tmp, "Cwd Dir")
        ws_target = os.path.join(self._tmp, "Active Project {Target}")
        os.makedirs(ws_other, exist_ok=True)
        os.makedirs(ws_target, exist_ok=True)
        os.chdir(ws_other)
        ws_paths.set_active_project(ws_target)

        # Write, read, edit, list, search must all hit ws_target (even when os.getcwd() is ws_other)
        w_res = cct_agent._tool_write_file({"path": "sub/demo.py", "content": "VALUE = 10\n", "overwrite": True})
        self.assertIn("Wrote", w_res)
        self.assertTrue(os.path.isfile(os.path.join(ws_target, "sub", "demo.py")))
        self.assertFalse(os.path.exists(os.path.join(ws_other, "sub", "demo.py")))

        e_res = cct_agent._tool_edit_file({"path": "sub/demo.py", "old_text": "VALUE = 10", "new_text": "VALUE = 99"})
        self.assertIn("Edited", e_res)
        r_res = cct_agent._tool_read_file({"path": "sub/demo.py"})
        self.assertIn("VALUE = 99", r_res)

        s_res = cct_agent._tool_search_workspace({"query": "VALUE = 99"})
        self.assertIn("demo.py", s_res)
        self.assertNotIn("No matches", s_res)

        l_res = cct_agent._tool_list_directory({"path": "."})
        self.assertIn(os.path.basename(ws_target), l_res)

        # Verify Build, Agent, Debugger, Plan, Research modes all use active workspace root
        seen_sys = {}

        def fake_stream(prompt, system_prompt="", history=None, config=None, **kw):
            seen_sys[kw.get("_capture_key", len(seen_sys))] = system_prompt
            yield json.dumps({"action": "final", "text": "ok"})

        for mode in ("build", "agent", "debugger", "plan", "research"):
            seen_sys.clear()
            with patch.object(aicore, "_stream_ai_once", side_effect=fake_stream), \
                 patch.object(aicore, "load_config", return_value={"provider": "openai", "model": "gpt-test"}):
                text, _steps, meta = cct_agent.run_agent(
                    "inspect workspace", mode=mode, max_steps=1, fast=True
                )
            self.assertEqual(text.strip(), "ok", f"Unexpected output in mode {mode}: {text}")
            self.assertTrue(
                any(ws_target in sp for sp in seen_sys.values()),
                f"Active workspace missing in {mode} system prompt",
            )

        # Web server StateManager must not hardcode Downloads\compressed
        from calc_terminal.web.server import state_manager
        ws_server = state_manager.get_workspace_root("current")
        self.assertEqual(os.path.normcase(ws_server), os.path.normcase(ws_target))

    # ------------------------------------------------------------------
    # 8. GitHub remote and repo references
    # ------------------------------------------------------------------
    def test_github_remote_and_package_references(self):
        res = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        origin_url = res.stdout.strip().removesuffix(".git")
        self.assertEqual(origin_url, "https://github.com/kazizillani-oss/CAT_v1.0")
        self.assertEqual(cli.CAT_GITHUB_REPO, "kazizillani-oss/CAT_v1.0")
        for rel in ("install.ps1", "install.sh", "README.md", os.path.join("docs", "PYPI_PUBLISHING.md"),
                    os.path.join("installer", "windows", "setup.cs")):
            content = (REPO_ROOT / rel).read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn("kazizillani-oss/CAT_v0.7.9", content, f"Stale repo URL in {rel}")
            self.assertIn("kazizillani-oss/CAT_v1.0", content, f"Missing CAT_v1.0 URL in {rel}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
