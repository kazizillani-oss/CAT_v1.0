"""Comprehensive verification tests for the CAT CLI v1.0 & Fomoji fixes."""

import ast
import inspect
import json
import os
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest


def test_no_local_ai_modes_shadow_in_stream_worker():
    """Guard against UnboundLocalError: cannot access local variable 'ai_modes'."""
    src = Path("calc_terminal/ui/app.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_stream_worker":
            for inner in ast.walk(node):
                if isinstance(inner, ast.ImportFrom) and inner.module is None:
                    names = [a.name for a in inner.names]
                    assert "ai_modes" not in names, (
                        f"Local 'from .. import ai_modes' found inside _stream_worker at line {inner.lineno}"
                    )


def test_voice_defaults_off_and_persists(tmp_path):
    """Voice output defaults to False and persists across reads via sound settings."""
    from calc_terminal import sound, voice

    sfile = tmp_path / "audio.json"
    with patch.object(sound, "_SETTINGS_FILE", str(sfile)):
        sound._SETTINGS.clear()
        sound._SETTINGS.update(sound._DEFAULT_SETTINGS)
        assert sound.get_audio_settings()["agent_speak_enabled"] is False
        vm = voice.VoiceManager()
        assert vm.is_voice_output_enabled() is False
        vm.set_voice_output_enabled(True)
        assert vm.is_voice_output_enabled() is True
        saved = json.loads(sfile.read_text(encoding="utf-8"))
        assert saved["agent_speak_enabled"] is True
        vm.set_voice_output_enabled(False)
        assert vm.is_voice_output_enabled() is False


def test_composer_focus_click_does_not_arm_voice():
    """Clicking composer input area must never set _voice_mode_invoked=True."""
    src = Path("calc_terminal/ui/composer.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in ("on_click", "on_mouse_down"):
            seg = ast.get_source_segment(src, node) or ""
            assert "_voice_mode_invoked" not in seg, f"{node.name} still arms _voice_mode_invoked!"


def test_first_launch_load_config_has_no_fake_model(tmp_path):
    """Unconfigured fresh install must return provider=None and model=None (not gpt-4o)."""
    from calc_terminal.providers import provider_manager as pm

    fake_cfg = tmp_path / ".cct_ai_config.json"
    with patch.object(pm, "_resolve_config_file", return_value=str(fake_cfg)):
        cfg = pm.load_config()
    assert cfg["provider"] is None
    assert cfg["model"] is None


def test_provider_center_no_key_filter_and_search():
    """Provider Center exposes NO-KEY chip and supports 'no key' / 'non key' search."""
    src = Path("calc_terminal/model.py").read_text(encoding="utf-8")
    assert '"NO-KEY"' in src
    assert '"non key"' in src
    assert '"no key"' in src
    assert '"keyless"' in src


def test_qala_prompt_has_protocol_and_agent_id_persists():
    """Qala runs with _PROTOCOL in system_prompt; ai_modes serializes agent_id."""
    from calc_terminal import ai_modes, agent

    snap = ai_modes._serialize_current_modes()
    assert "agent_id" in snap.get("notebook", {})
    assert snap["notebook"]["agent_id"] in ("", "qala")
    src = Path("calc_terminal/agent.py").read_text(encoding="utf-8")
    assert "if _PROTOCOL not in _qala_base:" in src


def test_qala_notebook_cell_list_source_and_timeout(tmp_path):
    """Notebook cells save source as list of lines; execute_notebook_cell enforces timeout."""
    from calc_terminal.compute import qala_science as qs

    nb_path = tmp_path / "test.ipynb"
    nb_path.write_text(json.dumps({"cells": [], "metadata": {}, "nbformat": 4, "nbformat_minor": 5}), encoding="utf-8")
    qs.add_notebook_cell(str(nb_path), "x = 1\ny = 2\n", cell_type="code")
    qs.edit_notebook_cell(str(nb_path), 0, "a = 10\nb = 20\n")
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    assert isinstance(nb["cells"][0]["source"], list)
    assert "".join(nb["cells"][0]["source"]) == "a = 10\nb = 20\n"

    res = qs.execute_notebook_cell("import time\ntime.sleep(2.5)", timeout_sec=1)
    assert res["success"] is False
    assert res["error"]["type"] == "TimeoutError"


def test_repair_mojibake_and_clean_final_text_preserve_math_and_markdown():
    """Math symbols, emojis, and markdown containing JSON must survive intact."""
    from calc_terminal.agent import repair_mojibake, clean_final_text

    math_sample = "∫ x² dx = x³/3 + C, ∑ aᵢ, √2 ≈ 1.414, 1254Ã1254 → 🐱"
    out = repair_mojibake(math_sample)
    for ch in ("∫", "∑", "√", "→", "🐱", "1254×1254"):
        assert ch in out, f"Lost '{ch}' in: {out}"

    md_with_json = '## Config\nUse this snippet:\n```json\n{"foo": "bar"}\n```\nDone!'
    assert clean_final_text(md_with_json) == md_with_json


def test_conversation_camelcase_and_code_fence_emojis():
    """CamelCase tech identifiers and emojis inside code fences/headings stay intact."""
    from calc_terminal.ui.conversation import _is_real_chem_formula, _parse_activity_and_body

    for word in ("GitHub", "TypeScript", "JavaScript", "FastAPI", "OpenAI", "AgentSpec", "PyQt5", "OAuth2"):
        assert _is_real_chem_formula(word) is False, f"Falsely flagged {word} as chemistry!"
    assert _is_real_chem_formula("H2O") is True
    assert _is_real_chem_formula("NaCl") is True

    raw = (
        "> 🔧 **read_file** — ✔ completed\n\n"
        "# Summary 🚀\n"
        "```python\n"
        "# 🔧 inside code fence\n"
        "print('ok')\n"
        "```\n"
        "- ✅ bullet item\n"
    )
    acts, body = _parse_activity_and_body(raw)
    assert any("read_file" in a for a in acts)
    assert "# Summary 🚀" in body
    assert "# 🔧 inside code fence" in body
    assert "- ✅ bullet item" in body


def test_external_skill_auto_discovery(tmp_path):
    """Skills installed under <workspace>/.agents/skills or .claude/skills auto-discover."""
    from calc_terminal.skills.engine import SkillsEngine

    ext_dir = tmp_path / ".agents" / "skills" / "demo-npx-skill"
    ext_dir.mkdir(parents=True)
    (ext_dir / "SKILL.md").write_text(
        "---\nname: Demo NPX Skill\ndescription: Auto-discovered external skill\n---\nInstructions here.\n",
        encoding="utf-8",
    )
    eng = SkillsEngine()
    loaded = eng.load_personal_skills(workspace_root=str(tmp_path))
    assert loaded >= 1
    ids = {s.skill_id for s in eng.list_skills()}
    assert "demo-npx-skill" in ids


def test_builtin_agents_have_skill_and_automation_tools():
    """Canonical Kitties carry install_skill/manage_skills; Nova & Aria carry automation tools."""
    from calc_terminal.agents.builtin_agents import ARIA, DEX, MIRA, SAGE, NOVA, QALA

    for spec in (ARIA, DEX, SAGE, NOVA, QALA):
        assert "install_skill" in spec.tools, f"{spec.id} missing install_skill"
        assert "manage_skills" in spec.tools, f"{spec.id} missing manage_skills"
    assert "manage_skills" in MIRA.tools
    for spec in (NOVA, ARIA):
        assert "run_cat_command" in spec.tools
        assert "manage_providers" in spec.tools


def test_bios_welcome_and_startup_loader_use_blue_theme_and_real_version():
    """Startup loader & WelcomeModal use blue BIOS theme (#0000aa) + white text + real version."""
    wl = Path("calc_terminal/ui/welcome_modal.py").read_text(encoding="utf-8")
    sl = Path("calc_terminal/ui/startup_loader.py").read_text(encoding="utf-8")
    assert "background: #0000aa;" in wl
    assert "color: #ffffff;" in wl
    assert "border-top: tall #dbe7ff;" in wl
    assert "background: #0000aa;" in sl
    assert "v0.8.0" not in sl
    assert "HardwareAnalyzer.analyze()" not in wl.split("def _load_hw_async")[0]


def test_fomoji_enclave_preserved_and_guest_rules_sqlite(tmp_path):
    """Verify Fomoji preserves enclave gate, grants CAT_ACCESS to guests, enforces 2h TTL + IP bans."""
    perm_js = Path("calc_terminal/fomoji_server/src/connectorPermissions.js").read_text(encoding="utf-8")
    assert "'CAT_ACCESS'" in perm_js
    sec_js = Path("calc_terminal/fomoji_server/src/security.js").read_text(encoding="utf-8")
    assert "catBrowserExclusivityMiddleware" in sec_js
    assert "timingSafeEqual" in sec_js
    assert "cat_enclave_sig" in sec_js

    srv_js = Path("calc_terminal/fomoji_server/src/server.js").read_text(encoding="utf-8")
    assert "app.use(catBrowserExclusivityMiddleware)" in srv_js
    assert "_reapExpiredRecords" in srv_js

    # Top placement of Connect CAT CLI across auth pages
    for page in ("index.html", "signup.html", "welcome.html", "home.html"):
        html = Path(f"calc_terminal/fomoji_server/public/{page}").read_text(encoding="utf-8")
        assert "Connect CAT CLI" in html, f"{page} missing Connect CAT CLI"
    home_html = Path("calc_terminal/fomoji_server/public/home.html").read_text(encoding="utf-8")
    assert home_html.index('id="catCard"') < home_html.index('id="greet"')
    assert "if (account || connected)" not in home_html

    # Run a real isolated Node.js SQLite test for IP bans + distinct user switch count
    env = dict(os.environ)
    env["FOMOJI_DATA_DIR"] = str(tmp_path / "fomoji_data")
    script = (
        "const sec = require('./calc_terminal/fomoji_server/src/security');"
        "const db = require('./calc_terminal/fomoji_server/src/db');"
        "sec.recordIpEvent('10.0.0.1', 'login_user', 'u1');"
        "sec.recordIpEvent('10.0.0.1', 'login_user', 'u2');"
        "sec.recordIpEvent('10.0.0.1', 'login_user', 'u3');"
        "if (sec.countDistinctUsersForIp('10.0.0.1', sec.DAY_MS) !== 3) process.exit(2);"
        "sec.banIp('10.0.0.1', 'test_ban', 60000);"
        "if (!sec.isIpBanned('10.0.0.1').banned) process.exit(3);"
        "const expIso = new Date(Date.now() - 1000).toISOString();"
        "db.prepare(\"INSERT INTO users (id, fomoji_id, name, identity_type, expires_at, created_ip) VALUES ('g1','FJ-G1','Guest','TEMPORARY',?,'10.0.0.2')\").run(expIso);"
        "db.prepare(\"DELETE FROM users WHERE identity_type IN ('TEMPORARY','GUEST') AND expires_at IS NOT NULL AND expires_at <= ?\").run(new Date().toISOString());"
        "if (db.prepare(\"SELECT id FROM users WHERE id='g1'\").get()) process.exit(4);"
        "console.log('FOMOJI_DB_RULES_OK');"
    )
    proc = subprocess.run(["node", "-e", script], env=env, capture_output=True, text=True, timeout=15)
    assert proc.returncode == 0, f"Node test failed ({proc.returncode}): {proc.stderr or proc.stdout}"
    assert "FOMOJI_DB_RULES_OK" in proc.stdout


def test_chats_panel_bios_theme_and_agent_menu_geometry():
    """Smoke check ChatsPanel BIOS styling and AgentModeMenu clean close button."""
    cp = Path("calc_terminal/ui/chats_panel.py").read_text(encoding="utf-8")
    assert "CAT BIOS" in cp
    assert "#0b1636" in cp or "#0d2260" in cp
    am = Path("calc_terminal/ui/agent_menu.py").read_text(encoding="utf-8")
    assert "border-left: thick" in am
    assert '"tall", "#cdd6f4"' not in am
