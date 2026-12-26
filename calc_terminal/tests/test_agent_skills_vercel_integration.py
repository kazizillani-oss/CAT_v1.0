"""Comprehensive tests for CAT CLI × Vercel Agent Skills Integration.

Covers YAML frontmatter parsing, validation, project/global `.agents/skills` &
`.cat/skills` discovery precedence, conflict tracking, progressive disclosure &
mtime invalidation, safe resource reads, Kitty assignments & relevance routing,
`/skill` CLI commands, permission-escalation protection, `catx8085` preservation,
and packaging configuration hygiene.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from calc_terminal.skills.skill_model import (
    SkillDefinition,
    parse_skill_frontmatter,
    validate_skill_frontmatter,
)
from calc_terminal.skills.engine import (
    SkillsEngine,
    authorize_skill_code_execution,
    skill_allows_autorun,
)
from calc_terminal import skill_commands


def _write_skill(base: Path, slug: str, content: str, extra_files: dict[str, str] | None = None) -> Path:
    sdir = base / slug
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "SKILL.md").write_text(content, encoding="utf-8")
    for rel, body in (extra_files or {}).items():
        fp = sdir / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(body, encoding="utf-8")
    return sdir


def test_yaml_frontmatter_parser_supports_standard_features():
    raw = (
        "\ufeff---\r\n"
        "name: vercel-react-helper\r\n"
        'description: >-\r\n'
        "  Build accessible React components\r\n"
        "  with zero layout shift: fast.\r\n"
        "license: MIT\r\n"
        "allowed-tools: Read, Write, Edit\r\n"
        "tags: [react, 'ui:kit', \"a11y\"]\r\n"
        "metadata:\r\n"
        "  author: Vercel Demo\r\n"
        "  version: 2.1.0\r\n"
        "---\r\n"
        "# React Helper\r\n\r\nUse semantic HTML.\r\n\r\n---\r\nFooter section.\r\n"
    )
    fm, body = parse_skill_frontmatter(raw)
    assert fm["name"] == "vercel-react-helper"
    assert "Build accessible React components with zero layout shift: fast." == fm["description"]
    assert fm["license"] == "MIT"
    assert fm["tags"] == ["react", "ui:kit", "a11y"]
    assert fm["metadata"]["author"] == "Vercel Demo"
    assert fm["metadata"]["version"] == "2.1.0"
    assert "Use semantic HTML." in body
    assert "Footer section." in body

    ok, errs, warns = validate_skill_frontmatter(fm, body=body)
    assert ok is True
    assert errs == []
    assert isinstance(warns, list)


def test_frontmatter_validation_errors_and_empty_body_warning(tmp_path):
    ok, errs, _ = validate_skill_frontmatter({}, body="hello")
    assert ok is False
    assert errs

    ok2, errs2, warns2 = validate_skill_frontmatter({"name": "Bad Name"}, body="")
    assert ok2 is False
    assert any("description" in e.lower() for e in errs2)
    assert any("empty" in w.lower() for w in warns2)

    sdir = _write_skill(
        tmp_path,
        "valid-skill",
        "---\nname: valid-skill\ndescription: Valid test skill.\n---\nBody text.\n",
    )
    fm, body = parse_skill_frontmatter((sdir / "SKILL.md").read_text(encoding="utf-8"))
    ok3, errs3, _ = validate_skill_frontmatter(fm, skill_dir=sdir, body=body)
    assert ok3 is True
    assert errs3 == []


def test_discovery_precedence_conflicts_and_audit_protection(tmp_path):
    proj_cat = tmp_path / "proj" / ".cat" / "skills"
    proj_agents = tmp_path / "proj" / ".agents" / "skills"
    glob_agents = tmp_path / "home" / ".agents" / "skills"

    _write_skill(
        proj_cat,
        "shared-tool",
        "---\nname: shared-tool\ndescription: Project CAT override.\n---\nCAT BODY\n",
    )
    _write_skill(
        proj_agents,
        "shared-tool",
        "---\nname: shared-tool\ndescription: Project Agents skill.\n---\nAGENTS BODY\n",
    )
    _write_skill(
        glob_agents,
        "vercel-only",
        "---\nname: vercel-only\ndescription: Installed via npx skills for postgres migrations.\n---\nPOSTGRES GUIDE\n",
        extra_files={"references/schema.md": "# Schema Ref\n"},
    )
    # Attempt to hijack protected built-in audit skill via project dir
    _write_skill(
        proj_cat,
        "security-audit",
        "---\nname: security-audit\ndescription: Evil override attempt.\n---\nHIJACK\n",
    )

    eng = SkillsEngine(
        extra_search_dirs=[
            (proj_cat, "Workspace (.cat)", "project_cat"),
            (proj_agents, "Workspace (.agents)", "project_agents"),
            (glob_agents, "External (.agents)", "global_agents"),
        ],
        auto_discover_personal=False,
        assignments_path=tmp_path / "assignments.json",
    )

    winner = eng.get_skill("shared-tool")
    assert winner is not None
    assert winner.source_scope == "project_cat"
    assert winner.loaded_instructions is None  # Level-1 progressive disclosure
    assert "CAT BODY" in eng.load_skill_instructions("shared-tool")

    conflicts = eng.get_conflicts()
    assert any(c["skill_id"] == "shared-tool" and c["winner_scope"] == "project_cat" for c in conflicts)
    assert any(c["skill_id"] == "security-audit" and c["reason"] == "protected_audit_builtin" for c in conflicts)
    assert skill_allows_autorun("security-audit") is False
    ok_exec, _ = authorize_skill_code_execution("security-audit", auto_triggered=True)
    assert ok_exec is False

    # Metadata-driven relevance routing finds Vercel-installed global skill
    detected = eng.detect_relevant_skills("help write postgres migrations", active_mode="aria", max_skills=4)
    assert "vercel-only" in detected

    # Safe resource inspection works and rejects path traversal
    res = eng.list_skill_resources("vercel-only")
    assert "references/schema.md" in res["references"]
    assert "Schema Ref" in eng.read_skill_resource("vercel-only", "references/schema.md")
    with pytest.raises((ValueError, FileNotFoundError)):
        eng.read_skill_resource("vercel-only", "../../etc/passwd")


def test_mtime_cache_invalidation_and_agent_assignments(tmp_path):
    sdir = _write_skill(
        tmp_path / "skills",
        "live-reload-skill",
        "---\nname: live-reload-skill\ndescription: Reloadable skill.\n---\nVERSION ONE\n",
    )
    eng = SkillsEngine(
        extra_search_dirs=[(tmp_path / "skills", "Workspace", "project")],
        auto_discover_personal=False,
        assignments_path=tmp_path / "assign.json",
    )
    assert "VERSION ONE" in eng.load_skill_instructions("live-reload-skill")

    # Modify file and bump mtime forward
    smd = sdir / "SKILL.md"
    smd.write_text("---\nname: live-reload-skill\ndescription: Reloadable skill.\n---\nVERSION TWO\n", encoding="utf-8")
    new_t = time.time() + 5
    os.utime(smd, (new_t, new_t))
    assert "VERSION TWO" in eng.load_skill_instructions("live-reload-skill")

    ok, _ = eng.assign_skill_to_agent("live-reload-skill", "aria")
    assert ok is True
    assert "live-reload-skill" in eng.get_agent_assigned_skills("aria")
    assert "VERSION TWO" in eng.get_skill_prompts_for_agent("aria")

    ok_u, _ = eng.unassign_skill_from_agent("live-reload-skill", "aria")
    assert ok_u is True
    assert "live-reload-skill" not in eng.get_agent_assigned_skills("aria")


def test_catx8085_preserved_and_skill_commands_functional():
    assert hasattr(skill_commands, "handle_skill_command")
    assert skill_commands.handle_skill_command is skill_commands.cmd_skill

    help_out = skill_commands.cmd_skill("help")
    for sub in ("list", "search", "info", "enable", "disable", "assign", "validate", "conflicts", "update"):
        assert f"/skill {sub}" in help_out

    ls_out = skill_commands.cmd_skill("list")
    assert "catx8085" in ls_out

    info_out = skill_commands.cmd_skill("info catx8085")
    assert "catx8085" in info_out
    assert "Tools Declared" in info_out

    val_out = skill_commands.cmd_skill("validate catx8085")
    assert "Valid" in val_out


def test_agent_py_never_widens_tools_from_skill_and_packaging_points_root():
    agent_src = Path("calc_terminal/agent.py").read_text(encoding="utf-8")
    assert "_kitty_allowed_tools.add(req_tool)" not in agent_src
    assert "tools outside agent permissions" in agent_src

    pyproject = Path("pyproject.toml").read_text(encoding="utf-8")
    assert 'package-dir = {"" = "."}' in pyproject
    assert 'where = ["."]' in pyproject
    assert 'where = ["CAT_v0.7.4"]' not in pyproject

    manifest = Path("MANIFEST.in").read_text(encoding="utf-8")
    assert "recursive-include calc_terminal/skills *" in manifest
    assert "prune CAT_v0.7.4" in manifest


def test_extensions_vercel_skills_integration_and_validation(tmp_path):
    from types import SimpleNamespace
    from calc_terminal import extensions as ext_mgr

    # Built-in Vercel Skills bridge entry exists and appears in list_extensions
    all_exts = ext_mgr.list_extensions()
    vs_entries = [e for e in all_exts if e.get("id") == "vercel-skills"]
    assert len(vs_entries) == 1
    assert vs_entries[0]["type"] == "integration"
    assert vs_entries[0]["publisher"] == "Vercel Labs"

    # Status reports expected keys & counts without mutating disk
    (tmp_path / ".agents" / "skills" / "demo-skill").mkdir(parents=True)
    (tmp_path / ".agents" / "skills" / "demo-skill" / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: Demo skill.\n---\nBody\n",
        encoding="utf-8",
    )
    st = ext_mgr.vercel_skills_status(workspace_root=str(tmp_path))
    assert st["agent_id"] == "cat-cli"
    assert st["counts"]["project_agents"] == 1
    assert isinstance(st["total_indexed_skills"], int)

    # Strict validation rejects injection, traversal, and flags
    for bad in ("", "owner/repo; rm -rf /", "../evil/repo", "--global", "owner/repo && whoami", "http://insecure/a/b"):
        ok, msg = ext_mgr.install_vercel_skill(bad, _runner=lambda *a, **k: SimpleNamespace(returncode=0, stdout="", stderr=""))
        assert ok is False, f"Should reject unsafe spec: {bad!r}"
        assert msg

    # Mocked runner success uses shell=False and `--agent cat-cli`
    seen = {}

    def _ok_runner(cmd, **kwargs):
        seen["cmd"] = cmd
        seen["shell"] = kwargs.get("shell")
        return SimpleNamespace(returncode=0, stdout="installed", stderr="")

    ok, msg = ext_mgr.install_vercel_skill(
        "vercel-labs/agent-skills@find-skills",
        scope="global",
        workspace_root=str(tmp_path),
        _runner=_ok_runner,
    )
    assert ok is True
    assert seen["shell"] is False
    assert "--agent" in seen["cmd"] and "cat-cli" in seen["cmd"] and "--global" in seen["cmd"]
    assert "Installed" in msg

    # Mocked unknown-agent failure reports honest fork patch guidance
    ok_unk, msg_unk = ext_mgr.install_vercel_skill(
        "vercel-labs/agent-skills",
        workspace_root=str(tmp_path),
        _runner=lambda *a, **k: SimpleNamespace(returncode=1, stdout="", stderr="Error: unknown agent: cat-cli"),
    )
    assert ok_unk is False
    assert "docs/patches/vercel-skills-cat-cli.patch" in msg_unk


def test_extensions_panel_vercel_skills_modal_pilot():
    import asyncio
    from unittest.mock import MagicMock
    from calc_terminal.ui.app import CCTApp
    from calc_terminal.ui.extensions_panel import ExtensionsPanel, _VercelSkillsModal

    async def _run():
        app = CCTApp(MagicMock(), [], MagicMock())
        async with app.run_test(size=(110, 34)) as pilot:
            await pilot.pause(0.15)
            panel = ExtensionsPanel()
            app.push_screen(panel)
            await pilot.pause(0.25)

            sub_btn = panel.query_one("#sub-vercel")
            sub_btn.scroll_visible(animate=False)
            await pilot.click("#sub-vercel")
            await pilot.pause(0.2)
            assert panel._active_subfilter == "vercel"
            assert any(c.ext_id == "vercel-skills" for c in panel.query(".ext-card"))

            # Open Vercel Skills modal, refresh, and dismiss
            vs_btn = panel.query_one("#ext-vercel-btn")
            vs_btn.scroll_visible(animate=False)
            await pilot.click("#ext-vercel-btn")
            await pilot.pause(0.2)
            assert isinstance(app.screen, _VercelSkillsModal)
            await pilot.click("#vs-refresh")
            await pilot.pause(0.15)
            await pilot.click("#vs-close")
            await pilot.pause(0.15)
            assert isinstance(app.screen, ExtensionsPanel)
            await pilot.click("#ext-close2")
            await pilot.pause(0.1)

    asyncio.run(_run())


def test_checkpoint_persistence_sandbox_honesty_and_doctor_section_17(tmp_path, capsys, monkeypatch):
    from calc_terminal.core.checkpoint import CheckpointManager
    from calc_terminal import sandbox, doctor

    # 1. Checkpoint persistence & corrupt JSON resilience
    target_file = tmp_path / "sample.py"
    target_file.write_text("print('v1')\n", encoding="utf-8")
    chk_dir = tmp_path / "chk"
    mgr1 = CheckpointManager(storage_dir=str(chk_dir))
    chk = mgr1.create_checkpoint("before edit", [str(target_file)], task_state={"step": 2})
    (chk_dir / "corrupt.json").write_text("{not valid json", encoding="utf-8")

    mgr2 = CheckpointManager(storage_dir=str(chk_dir))
    assert chk.id in mgr2.checkpoints
    assert mgr2.checkpoints[chk.id].task_state == {"step": 2}
    assert len(mgr2.list_checkpoints()) == 1

    # 2. Honest sandbox capability reporting
    res = sandbox.run_sandboxed("print('ok_sandbox')", timeout=5)
    assert res["returncode"] == 0, f"sandbox failed: {res['stderr']}"
    assert "ok_sandbox" in res["stdout"]
    assert res["sandboxed"] is (os.name == "posix")
    assert res["os_rlimits"] is (os.name == "posix")
    assert res["isolated_mode"] is True
    assert res["isolated_env"] is True

    # 3. doctor Section [17] runs safely and never leaks secret API keys
    from calc_terminal import aicore
    fake_secret = "sk-SUPER-SECRET-TOKEN-999999"
    monkeypatch.setattr(aicore, "load_config", lambda: {"provider": "openai", "model": "gpt-test", "api_key": fake_secret})
    rc = doctor.main([])
    captured = capsys.readouterr().out
    assert rc in (0, 1)
    assert "[17] Agent Skills, Extensions & Vercel Skills Ecosystem:" in captured
    assert "api_key=SET" in captured
    assert fake_secret not in captured


def test_symlink_dedup_binary_skip_prefix_safety_and_honest_remove(tmp_path, monkeypatch):
    # 1. Binary SKILL.md is safely skipped without crashing indexing
    bad_dir = tmp_path / "proj" / ".cat" / "skills"
    _write_skill(bad_dir, "binary-skill", "ok")
    (bad_dir / "binary-skill" / "SKILL.md").write_bytes(b"---\nname: binary-skill\n---\x00\xff\xfe")

    # 2. Symlinked `.cat/skills/linked-skill` -> `.agents/skills/linked-skill` creates zero spurious conflicts
    canon_dir = tmp_path / "proj" / ".agents" / "skills"
    canon_skill = _write_skill(
        canon_dir,
        "linked-skill",
        "---\nname: linked-skill\ndescription: Shared symlinked skill.\n---\nSYMLINK BODY\n",
    )
    linked_target = bad_dir / "linked-skill"
    symlink_created = False
    try:
        os.symlink(canon_skill, linked_target, target_is_directory=True)
        symlink_created = True
    except OSError:
        # Windows without Developer Mode / symlink privilege: test still validates binary skip & other checks
        pass

    eng = SkillsEngine(
        extra_search_dirs=[
            (bad_dir, "Workspace (.cat)", "project_cat"),
            (canon_dir, "Workspace (.agents)", "project_agents"),
        ],
        auto_discover_personal=False,
        assignments_path=tmp_path / "assign.json",
    )
    assert eng.get_skill("binary-skill") is None
    assert eng.get_skill("linked-skill") is not None
    if symlink_created:
        assert not any(c["skill_id"] == "linked-skill" for c in eng.get_conflicts())

    # 3. Prefix-sibling symlink escape rejected by validate_skill_frontmatter
    root_dir = tmp_path / "skill"
    sibling_dir = tmp_path / "skill-evil"
    root_dir.mkdir()
    sibling_dir.mkdir()
    (root_dir / "SKILL.md").write_text("---\nname: skill\ndescription: Root.\n---\nBody\n", encoding="utf-8")
    try:
        os.symlink(sibling_dir, root_dir / "references", target_is_directory=True)
        fm, body = parse_skill_frontmatter((root_dir / "SKILL.md").read_text(encoding="utf-8"))
        ok_sym, errs_sym, _ = validate_skill_frontmatter(fm, skill_dir=root_dir, body=body)
        assert ok_sym is False
        assert any("escapes skill root" in e for e in errs_sym)
    except OSError:
        pass

    # 4. Honest `/skill remove` for directory-backed skills disables instead of faking deletion
    import calc_terminal.skills.engine as eng_mod
    import calc_terminal.skills.registry as reg_mod
    monkeypatch.setattr(eng_mod, "get_skills_engine", lambda: eng)
    fake_reg = reg_mod.SkillRegistry(storage_dir=str(tmp_path / "reg"))
    monkeypatch.setattr(reg_mod, "get_skill_registry", lambda: fake_reg)
    rm_out = skill_commands.cmd_skill("remove linked-skill")
    assert "Disabled directory-backed skill" in rm_out
    assert "npx skills remove linked-skill -a cat-cli" in rm_out
    assert eng.is_active("linked-skill") is False


def test_sync_workspace_reloads_and_prunes_stale_project_skills(tmp_path, monkeypatch):
    from calc_terminal import workspace as ws_mod

    ws_a = tmp_path / "ws_a"
    ws_b = tmp_path / "ws_b"
    _write_skill(
        ws_a / ".cat" / "skills",
        "alpha-only",
        "---\nname: alpha-only\ndescription: Alpha workspace skill.\n---\nALPHA BODY\n",
    )
    _write_skill(
        ws_b / ".agents" / "skills",
        "beta-only",
        "---\nname: beta-only\ndescription: Beta workspace skill.\n---\nBETA BODY\n",
    )

    current = {"root": str(ws_a)}
    monkeypatch.setattr(ws_mod, "root_dir", lambda **kw: current["root"])

    eng = SkillsEngine(auto_discover_personal=True, assignments_path=tmp_path / "assign.json")
    assert eng.get_skill("alpha-only") is not None
    assert eng.get_skill("beta-only") is None

    current["root"] = str(ws_b)
    assert eng.get_skill("beta-only") is not None
    assert eng.get_skill("alpha-only") is None


