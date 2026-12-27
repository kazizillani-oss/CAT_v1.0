"""Regression tests for instant multi-skill bundle installation (fixing the
3-tuple unpacking crash in `_tool_install_skill` and `/skill install`) and
Windows Terminal OSC 9;4 live working/progress tab indicators.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from unittest.mock import patch

from calc_terminal import agent, extensions as ext_mgr, skill_commands, terminal_identity
from calc_terminal.skills.engine import SkillsEngine


def _make_bundle_zip(path: Path) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(
            "bundle-main/skills/alpha-motion/SKILL.md",
            "---\nname: alpha-motion\ndescription: Alpha motion skill.\n---\nALPHA BODY\n",
        )
        zf.writestr(
            "bundle-main/skills/beta-effects/SKILL.md",
            "---\nname: beta-effects\ndescription: Beta effects skill.\n---\nBETA BODY\n",
        )
        zf.writestr("bundle-main/skills/beta-effects/references/effects.md", "# Effects\n")
        # Unrelated folders & Zip-Slip entry MUST be ignored
        zf.writestr("bundle-main/prompts/ignore.txt", "nope")
        zf.writestr("bundle-main/downloads/ignore.bin", "nope")
        zf.writestr("bundle-main/skills/beta-effects/../../evil.txt", "blocked")
    return path


def test_install_skills_bundle_multi_zip_fast_and_safe(tmp_path, monkeypatch):
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: fake_home)
    monkeypatch.setattr(ext_mgr, "REGISTRY_FILE", fake_home / ".cct_extensions_registry.json")
    ext_mgr._cached_state = None
    ext_mgr._cached_reg_path = None

    zpath = _make_bundle_zip(tmp_path / "motion-bundle.zip")
    ok, msg, items = ext_mgr.install_skills_bundle(str(zpath), scope="global")
    assert ok is True
    assert len(items) == 2
    assert {i["id"] for i in items} == {"alpha-motion", "beta-effects"}
    assert "references/effects.md" in next(i for i in items if i["id"] == "beta-effects")["support_files"]
    assert (fake_home / ".cat" / "skills" / "alpha-motion" / "SKILL.md").is_file()
    assert (fake_home / ".cat" / "skills" / "beta-effects" / "references" / "effects.md").is_file()
    assert not (fake_home / ".cat" / "skills" / "evil.txt").exists()
    assert not (fake_home / ".cat" / "evil.txt").exists()
    assert "Installed **2** skill(s)" in msg

    # Extensions registry updated atomically with both skills enabled
    reg = ext_mgr._load_registry()
    assert reg["alpha-motion"]["installed"] is True and reg["alpha-motion"]["enabled"] is True
    assert reg["beta-effects"]["installed"] is True and reg["beta-effects"]["enabled"] is True

    # SkillsEngine sees both immediately
    eng = SkillsEngine(
        extra_search_dirs=[(fake_home / ".cat" / "skills", "Personal (.cat)", "global_cat")],
        auto_discover_personal=False,
        assignments_path=tmp_path / "assign.json",
    )
    assert eng.get_skill("alpha-motion") is not None
    assert "BETA BODY" in eng.load_skill_instructions("beta-effects")


def test_tool_install_skill_and_fast_path_zero_llm(tmp_path, monkeypatch):
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: fake_home)
    monkeypatch.setattr(ext_mgr, "REGISTRY_FILE", fake_home / ".cct_extensions_registry.json")
    ext_mgr._cached_state = None
    ext_mgr._cached_reg_path = None

    zpath = _make_bundle_zip(tmp_path / "cli-bundle.zip")

    # _tool_install_skill no longer crashes with ValueError unpacking 3-tuple
    out = agent._tool_install_skill({"target": str(zpath)})
    assert "Installed **2** skill(s)" in out

    # `/skill install` also succeeds cleanly
    cmd_out = skill_commands.cmd_skill(f"install {zpath}")
    assert "Installed **2** skill(s)" in cmd_out

    # Fast-path handles glued Windows prefix (`cat cliC:\...`) with ZERO LLM calls
    assert agent._try_fast_local_skill_install(f"install the given skill in cat cli{zpath}") == (str(zpath), "global")
    assert agent._try_fast_local_skill_install(f"how to install skill {zpath}?") is None

    # Exact 6m05s regression: short prompt with attached .zip + long _augment_prompt suffix
    class _FakeAtt:
        def __init__(self, path):
            self.path = str(path)
            self.id = "att-1"
            self.name = Path(path).name
            self.kind = "archive"

    long_augmented = (
        "install the given skill in cat cli\n\n[Attached archive contents]\n" + ("file.txt\n" * 120)
    )
    assert len(long_augmented) > 600
    assert agent._try_fast_local_skill_install_targets(
        long_augmented, attachments=[_FakeAtt(zpath)]
    ) == ([str(zpath)], "global")

    progress_events = []
    ok_p, _msg_p, items_p = ext_mgr.install_skills_bundle(
        str(zpath),
        scope="global",
        on_progress=lambda cur, tot, slug: progress_events.append((cur, tot, slug)),
    )
    assert ok_p is True and len(items_p) == 2
    assert progress_events[0][0] == 1 and progress_events[0][1] == 2
    assert progress_events[-1] == (2, 2, "done")

    with patch("calc_terminal.aicore.query_ai", side_effect=AssertionError("LLM must not be called!")):
        text, steps, _meta = agent.run_agent(f"install the given skill in cat cli{zpath}", verbose=False)
    assert "Installed **2** skill(s)" in text
    assert steps and steps[0][0] == "install_skill"

    # Attachment fast-path through run_agent() with zero LLM calls
    agent.set_attachments([_FakeAtt(zpath)])
    try:
        with patch("calc_terminal.aicore.query_ai", side_effect=AssertionError("LLM must not be called!")):
            text2, steps2, _meta2 = agent.run_agent(
                long_augmented, raw_user_text="install the given skill in cat cli", verbose=False
            )
        assert "Installed **2** skill(s)" in text2
        assert steps2 and steps2[0][0] == "install_skill"
    finally:
        agent.clear_attachments()


def test_osc_9_4_progress_and_working_tab_status(monkeypatch):
    captured = []

    class _FakeTTY(io.StringIO):
        def isatty(self):
            return True

        def write(self, s):
            captured.append(s)
            return len(s)

    fake_tty = _FakeTTY()
    monkeypatch.delenv("TERM", raising=False)
    monkeypatch.setattr("sys.stdout", fake_tty)
    monkeypatch.setattr(terminal_identity, "_title_saved", False)
    monkeypatch.setattr(terminal_identity, "apply_console_icon", lambda *a, **k: False)

    assert terminal_identity.set_working_status("Fun demo website", active=True, step_label="Working") is True
    joined = "".join(captured)
    assert "\x1b]9;4;3;0\x07" in joined
    assert "Working · Fun demo website" in joined

    captured.clear()
    assert terminal_identity.set_working_status("Fun demo website", active=False, error=False) is True
    joined_done = "".join(captured)
    assert "\x1b]9;4;0;0\x07" in joined_done
    assert "CAT CLI" in joined_done

    captured.clear()
    assert terminal_identity.set_working_status("Broken task", active=False, error=True) is True
    joined_err = "".join(captured)
    assert "\x1b]9;4;2;100\x07" in joined_err
    assert "Error · Broken task" in joined_err

    # OSC 9;9 CWD tracking + folder-aware idle title + amber permission state
    captured.clear()
    sample_dir = r"C:\Projects\My Cool App"
    assert terminal_identity.set_terminal_cwd(sample_dir, update_title=True) is True
    joined_cwd = "".join(captured)
    assert f"\x1b]9;9;{sample_dir}\x07" in joined_cwd
    assert "CAT CLI · My Cool App" in joined_cwd

    captured.clear()
    assert terminal_identity.set_working_status(
        "", active=True, step_label="Approve?", cwd=sample_dir, progress_state=4
    ) is True
    joined_wait = "".join(captured)
    assert "\x1b]9;4;4;0\x07" in joined_wait
    assert f"\x1b]9;9;{sample_dir}\x07" in joined_wait
    assert "Approve? · My Cool App" in joined_wait

    captured.clear()
    assert terminal_identity.set_working_status("", active=False, error=False) is True
    joined_restore = "".join(captured)
    assert "\x1b]9;4;0;0\x07" in joined_restore
    assert "CAT CLI · My Cool App" in joined_restore

    # OSC 7501 Program Status Protocol (Microsoft Intelligent Terminal 3-line status card)
    import base64
    captured.clear()
    monkeypatch.delenv("WT_COM_CLSID", raising=False)
    monkeypatch.delenv("WT_SESSION", raising=False)
    assert terminal_identity.emit_wt_agent_hook("agent.prompt.submit", {"title": "x"}) is False
    assert terminal_identity.set_working_status(
        "Fun demo website", active=True, step_label="Installing", cwd=sample_dir, progress_state=1, progress_percent=60
    ) is True
    joined_7501 = "".join(captured)
    assert "\x1b]9;4;1;60\x07" in joined_7501
    assert "\x1b]7501;" in joined_7501
    seg = joined_7501.split("\x1b]7501;", 1)[1].split("\x1b\\", 1)[0]
    kv = dict(part.split("=", 1) for part in seg.split(":"))
    assert kv["state"] == "working"
    assert kv["app"] == "cat-cli"
    assert kv["progress"] == "60"
    assert base64.b64decode(kv["title"]).decode("utf-8") == "CAT | Fun demo website"
    assert base64.b64decode(kv["msg"]).decode("utf-8") == "Installing · Fun demo website"
    assert len(f"\x1b]7501;{seg}\x1b\\".encode("ascii")) <= 4096

    # Ensure active `Working` does not double-prefix "Working · Working ·"
    captured.clear()
    assert terminal_identity.set_working_status(
        "Fun demo website", active=True, step_label="Working", cwd=sample_dir
    ) is True
    seg_w = "".join(captured).split("\x1b]7501;", 1)[1].split("\x1b\\", 1)[0]
    kv_w = dict(part.split("=", 1) for part in seg_w.split(":"))
    assert base64.b64decode(kv_w["msg"]).decode("utf-8") == "Fun demo website"

    captured.clear()
    assert terminal_identity.set_working_status(
        "", active=True, step_label="Approve?", cwd=sample_dir, progress_state=4
    ) is True
    seg_blk = "".join(captured).split("\x1b]7501;", 1)[1].split("\x1b\\", 1)[0]
    assert "state=blocked:app=cat-cli:kind=permission:" in seg_blk

    captured.clear()
    assert terminal_identity.notify_session_ready(sample_dir) is True
    joined_ready = "".join(captured)
    assert f"\x1b]9;9;{sample_dir}\x07" in joined_ready
    assert "\x1b]9;4;0;0\x07" in joined_ready
    idle_seg = joined_ready.split("\x1b]7501;", 1)[1].split("\x1b\\", 1)[0]
    assert idle_seg == "state=idle:app=cat-cli"
    assert "msg=" not in idle_seg and "title=" not in idle_seg
    assert "CAT CLI · My Cool App" in joined_ready

    # Reset global state so neighboring tests stay isolated
    terminal_identity._current_active_cwd = ""
    terminal_identity._last_status_sig = None

    # ChatSessionTabBar working indicator
    from calc_terminal.ui.session_tabs import ChatSessionTabBar
    lbl = ChatSessionTabBar._format_tab_label({"id": "g", "title": "Build", "working": True})
    assert "Build" in lbl and lbl[0] in ("◐", "~")


def test_extensions_shows_installed_skills_and_backup_unlimited(tmp_path, monkeypatch):
    # 1) Installed skills appear in Extensions with source_scope & ExtensionsPanel defaults to Installed
    fake_home = tmp_path / "home2"
    fake_home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: fake_home)
    monkeypatch.setattr(ext_mgr, "REGISTRY_FILE", fake_home / ".cct_extensions_registry.json")
    ext_mgr._cached_state = None
    ext_mgr._cached_reg_path = None
    ext_mgr._cached_mtime = 0

    zpath = _make_bundle_zip(tmp_path / "ext-check.zip")
    ok, _msg, items = ext_mgr.install_skills_bundle(str(zpath), scope="global")
    assert ok is True and len(items) == 2

    all_exts = {e["id"]: e for e in ext_mgr.list_extensions()}
    for sid in ("alpha-motion", "beta-effects"):
        assert sid in all_exts
        assert all_exts[sid]["installed"] is True
        assert all_exts[sid]["enabled"] is True
        assert all_exts[sid]["type"] == "skill"
        assert all_exts[sid]["source_scope"] == "global_cat"

    from calc_terminal.ui.extensions_panel import ExtensionsPanel
    panel = ExtensionsPanel()
    assert panel._active_tab == "installed"

    # 2) Dead primary model (HTTP 404 MODEL_UNAVAILABLE) trips breaker immediately with long cooldown
    from calc_terminal.resilience.circuit_breaker import CircuitBreaker
    from calc_terminal.resilience.health_monitor import HealthMonitor
    from calc_terminal import aicore

    cb = CircuitBreaker(failure_threshold=3, default_cooldown=30.0)
    hm = HealthMonitor()
    hm._breaker = cb
    hm.record_failure(
        "nvidia", "dead-model-404", error_message="HTTP 404: Not found",
        cooldown_seconds=600.0, force_open=True,
    )
    assert cb.is_in_cooldown("nvidia", "dead-model-404") is True
    assert hm.get_health("nvidia", "dead-model-404").circuit_open is True

    aicore._PROVIDER_LAST_FAILURE.clear()
    aicore._mark_provider_failed({"provider": "nvidia", "model": "dead-model-404"}, cooldown_seconds=600.0)
    assert aicore._provider_in_cooldown({"provider": "nvidia", "model": "dead-model-404"}) is True

    # 3) Backup pool supports unlimited providers/models (25+) and Add Ollama button is replaced
    from calc_terminal.providers import provider_manager as pm
    bp_file = tmp_path / ".cct_backup_providers.json"
    monkeypatch.setattr(pm, "BACKUP_PROVIDERS_FILE", str(bp_file))
    pm._backup_cache_sig = None
    pm._backup_cache_data = None
    entries = [
        {"provider": f"prov-{i}", "model": f"model-{i}", "enabled": True, "api_style": "openai"}
        for i in range(25)
    ]
    assert pm.save_backup_providers(entries) is True
    assert len(pm.load_backup_providers()) == 25

    bp_src = Path("calc_terminal/ui/backup_panel.py").read_text(encoding="utf-8")
    assert "Add Ollama" not in bp_src
    assert "bpp-add-provider" in bp_src
    assert "ProviderScreen(embedded=True, backup_mode=True)" in bp_src


def test_browser_vertical_rail_scrollbar_and_cli_touch_themes():
    # 1) CAT Browser universal custom scrollbar + vertical rail WebView2 bounds shift
    from calc_terminal.browser_gui import wry_browser
    assert "cat-browser-custom-scrollbar" in wry_browser.CUSTOM_SCROLLBAR_INIT_SCRIPT
    assert "::-webkit-scrollbar-thumb" in wry_browser.CUSTOM_SCROLLBAR_INIT_SCRIPT
    assert "cat-is-scrolling" in wry_browser.CUSTOM_SCROLLBAR_INIT_SCRIPT
    assert "catSbFlow" in wry_browser.CUSTOM_SCROLLBAR_INIT_SCRIPT
    assert "--cat-sb-pos" in wry_browser.CUSTOM_SCROLLBAR_INIT_SCRIPT

    wry_src = Path("calc_terminal/browser_gui/wry_browser.py").read_text(encoding="utf-8")
    assert "initialization_script=LOCKDOWN_INIT_SCRIPT + \"\\n\" + CUSTOM_SCROLLBAR_INIT_SCRIPT" in wry_src
    assert "rail_expanded" in wry_src and "rail_pinned" in wry_src

    shell_src = Path("calc_terminal/browser_gui/shell_ui.py").read_text(encoding="utf-8")
    assert "rail-pin" in shell_src
    assert "display: none;" in shell_src
    assert "rail_expanded: railExp" in shell_src
    assert "catChromeSbFlow" in shell_src
    assert "catRailReveal" in shell_src
    assert 'id="tasks-btn"' not in shell_src
    assert "tm-install-app" in shell_src
    assert "cat-ctx-menu" in shell_src
    assert "install_app" in wry_src

    # 2) CAT CLI finger drag-to-scroll threshold & universal screen support
    from calc_terminal.input import touch
    assert touch.SCROLL_DRAG_THRESHOLD == 2.0
    app_src = Path("calc_terminal/ui/app.py").read_text(encoding="utf-8")
    assert "_suppress_click_until" in app_src

    # 3) ThemesPanel emoji spacing & touch controls
    from calc_terminal.ui.nav_screens import _ThemeRow, ThemesPanel
    row = _ThemeRow("nord", "❄️ Nord", "nord")
    rendered = str(row.render())
    assert "Nord" in rendered and "\ufe0f" not in rendered and "  Nord" in rendered
    nav_src = Path("calc_terminal/ui/nav_screens.py").read_text(encoding="utf-8")
    for ctrl in ("themes-close", "themes-up", "themes-down", "themes-apply", "themes-cancel"):
        assert ctrl in nav_src
    assert hasattr(ThemesPanel, "on_button_pressed")
