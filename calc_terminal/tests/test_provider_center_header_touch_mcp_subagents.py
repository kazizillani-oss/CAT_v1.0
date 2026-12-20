"""Regression tests for Portrait Header, Touch, Provider Center, Dec 2026 Models,
HF Open-Weight Hub, AI Benchmarks, MCP/Extensions Sync, and Unlimited Sub-Agents."""

from __future__ import annotations

import inspect
import json
import os
import pathlib
import tempfile
import unittest.mock as mock

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_providers_and_metadata_dec_2026_catalog():
    pdata = json.loads((ROOT / "providers" / "providers.json").read_text(encoding="utf-8"))
    providers = pdata["providers"]
    assert pdata["total_providers"] == len(providers)
    assert len(providers) >= 210
    by_id = {p["id"]: p for p in providers}

    # Google Gemini 4 elemental lineup
    for m in ("gemini-4-argon", "gemini-4-carbon", "gemini-4-neon", "gemini-4-hydrogen", "gemini-4-helium"):
        assert m in by_id["gemini"]["fallback_models"]

    # OpenAI GPT-6.x
    for m in ("gpt-6.1-sol", "gpt-6.2-astra", "gpt-6.3-astra"):
        assert m in by_id["openai"]["fallback_models"]

    # Anthropic Claude 5
    for m in ("claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-3", "claude-mythos-5-3"):
        assert m in by_id["anthropic"]["fallback_models"]

    # TypeSafe AI Jev System One (explicitly non-chat)
    ts = by_id["typesafe"]
    assert ts["api_style"] == "typesafe_systemone"
    assert ts["openai_compatible"] is False
    assert ts["api_endpoint"] == "https://api.typesafe.ai"
    for m in ("jev-1.16.0", "jev-1.14.0", "jev-1.13.0", "jev-latest"):
        assert m in ts["fallback_models"]

    # Amazon Ergo open weights + AWS Bedrock
    assert by_id["amazon-ergo"]["open_weight"] is True
    for m in ("global.amazon.ergo-1.0", "us.amazon.ergo-1.0"):
        assert m in by_id["aws-bedrock"]["fallback_models"]
        assert m in by_id["amazon-ergo"]["fallback_models"]
    for repo in ("Amazon-FMR/Ergo", "Amazon-FMR/Ergo-mxfp8", "Amazon-FMR/Ergo-bf16"):
        assert repo in by_id["huggingface"]["fallback_models"]
    assert by_id["huggingface"]["api_endpoint"] == "https://router.huggingface.co/v1"

    # Freebuff & OpenCode CLI harnesses
    assert "freebuff" in by_id and by_id["freebuff"]["free_models_available"] is True
    assert "opencode" in by_id and by_id["opencode"]["open_weight"] is True

    # model_metadata.json valid & populated
    mdata = json.loads((ROOT / "models" / "model_metadata.json").read_text(encoding="utf-8"))
    meta_ids = {m["id"] for m in mdata["models"]}
    for expected in (
        "gemini-4-argon", "gemini-4-helium",
        "gpt-6.1-sol", "gpt-6.3-astra",
        "claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-3", "claude-mythos-5-3",
        "jev-1.16.0", "global.amazon.ergo-1.0", "Amazon-FMR/Ergo",
    ):
        assert expected in meta_ids


def test_typesafe_systemone_honest_guard():
    from calc_terminal import aicore

    chunks = list(aicore.stream_ai(
        "Hello",
        config={
            "provider": "typesafe",
            "model": "jev-1.16.0",
            "api_key": "dummy-test-key",
            "api_style": "typesafe_systemone",
            "base_url": "https://api.typesafe.ai",
        },
    ))
    joined = "".join(chunks)
    assert "System One" in joined
    assert "/v1/systemone" in joined


def test_provider_manager_negative_cache_and_backup_mtime_cache():
    from calc_terminal.providers import provider_manager as pm

    pm.invalidate_model_cache("__nonexistent_test_provider__")
    calls = 0

    def _fake_disk(_pid):
        nonlocal calls
        calls += 1
        return None

    with mock.patch.object(pm, "_from_models_manager", side_effect=_fake_disk):
        assert pm.get_cached_models("__nonexistent_test_provider__") is None
        assert pm.get_cached_models("__nonexistent_test_provider__") is None
        assert calls == 1

    with tempfile.TemporaryDirectory() as td:
        tmp_backup = os.path.join(td, "backups.json")
        with mock.patch.object(pm, "BACKUP_PROVIDERS_FILE", tmp_backup):
            pm._backup_cache_sig = None
            pm._backup_cache_data = None
            sample = [
                {"provider": "gemini", "model": "gemini-4-argon", "enabled": True, "api_key": "k1", "api_style": "gemini"},
                {"provider": "gemini", "model": "gemini-4-helium", "enabled": True, "api_key": "k1", "api_style": "gemini"},
            ]
            assert pm.save_backup_providers(sample) is True
            loaded = pm.load_backup_providers()
            assert [e["model"] for e in loaded] == ["gemini-4-argon", "gemini-4-helium"]
            assert loaded[0]["api_key"] == "k1"


def test_hf_hub_offline_curated_fallback():
    from calc_terminal.providers import hf_hub

    with mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
        res = hf_hub.search_hf_models("Ergo")
    assert res["source"] == "curated"
    ids = [m["id"] for m in res["models"]]
    assert "Amazon-FMR/Ergo" in ids
    cfg = hf_hub.build_hf_inference_config("Amazon-FMR/Ergo")
    assert cfg["base_url"] == "https://router.huggingface.co/v1"
    assert cfg["open_weight"] is True


def test_ai_bench_real_scoring_and_metrics():
    from calc_terminal.compute import ai_bench

    def _dummy_runner(prompt: str) -> str:
        if "17 * 23" in prompt:
            return "391"
        if "derivative" in prompt:
            return "3x^2"
        if "valid JSON" in prompt:
            return '{"ok": true}'
        if "Fibonacci" in prompt:
            return "21"
        return ""

    report = ai_bench.run_benchmark("mock-prov", "mock-model", runner=_dummy_runner)
    assert report.total_cases == 4
    assert report.passed_cases == 4
    assert report.accuracy == 1.0
    assert report.mean_latency_ms > 0
    md = report.format_markdown()
    assert "4/4" in md
    assert "mock-model" in md


def test_tools_registry_mcp_sync_handles_str_and_dict():
    from calc_terminal import mcp as mcp_mod
    from calc_terminal import tools_registry as treg

    fake_servers = [
        {"id": "srv1", "name": "Demo", "enabled": True, "tools": ["ping_tool", {"name": "echo_tool", "description": "Echo"}]}
    ]
    with mock.patch.object(mcp_mod, "load_servers", return_value=fake_servers):
        treg.sync_mcp_tools()
        assert "mcp_srv1_ping_tool" in treg.TOOLS
        assert "mcp_srv1_echo_tool" in treg.TOOLS

    with mock.patch.object(mcp_mod, "load_servers", return_value=[]):
        treg.sync_mcp_tools()
        assert "mcp_srv1_ping_tool" not in treg.TOOLS
        assert "mcp_srv1_echo_tool" not in treg.TOOLS


def test_skills_engine_load_instructions_uses_resolve_id():
    from calc_terminal.skills import engine as sk_eng

    src = inspect.getsource(sk_eng.SkillsEngine.load_skill_instructions)
    assert "self._resolve_id(skill_id)" in src


def test_aria_tools_and_unlimited_subagents():
    from calc_terminal.agents.builtin_agents import ARIA
    from calc_terminal.agents.orchestration import AgentOrchestrationEngine
    from calc_terminal.agents.swarm import KittySwarmCoordinator

    for required in ("run_terminal", "install_packages", "web_search", "fetch_web_page", "cat_browser", "delegate_task_to_kitty"):
        assert required in ARIA.tools

    agent_src = (ROOT / "agent.py").read_text(encoding="utf-8")
    assert "if depth >= 2:" not in agent_src
    assert "batch = tool_calls[:10]" not in agent_src
    assert "CAT_MAX_SUBAGENT_DEPTH" in agent_src
    assert "Responsive Website Craft & Inspection" in agent_src

    assert inspect.signature(AgentOrchestrationEngine.run_dag_team).parameters["max_workers"].default == 8
    assert inspect.signature(KittySwarmCoordinator.run_swarm).parameters["max_workers"].default == 8


def test_portrait_header_and_touch_fixes():
    from calc_terminal.input import touch

    assert touch.SCROLL_DRAG_THRESHOLD > touch.TAP_MAX_DISTANCE

    app_src = (ROOT / "ui" / "app.py").read_text(encoding="utf-8")
    theme_src = (ROOT / "ui" / "theme_css.py").read_text(encoding="utf-8")
    header_src = (ROOT / "ui" / "header.py").read_text(encoding="utf-8")
    focus_src = (ROOT / "input" / "focus.py").read_text(encoding="utf-8")

    # Compact portrait header consistency
    assert "height: 2;" in app_src
    assert "height: 2;" in theme_src
    assert "self.styles.height = 2" in header_src

    # Touch mode toggle not shadowed by closed tab stack
    t_fn = app_src.split("def action_toggle_touch_mode", 1)[1].split("def ", 1)[0]
    assert "_closed_stack" not in t_fn

    # No double-fire click dispatch inside CCTApp
    assert "activate the target EXACTLY ONCE" in app_src

    # Slash commands wired
    for cmd in ('"/mcp"', '"/extensions"', '"/bench"'):
        assert cmd in app_src

    # Focus manager avoids stealing focus from clickable non-Button widgets
    assert "is_interactive" in focus_src
    assert 'getattr(cur, "_on_click", None)' in focus_src


def test_model_center_enter_guard_and_open_weight():
    model_src = (ROOT / "model.py").read_text(encoding="utf-8")
    assert '"OPEN-WEIGHT"' in model_src
    assert 'id="tab-failover"' in model_src
    assert 'id="btn-hf-hub"' in model_src
    assert "isinstance(focused, (Button, Input))" in model_src
    assert "class HuggingFaceHubScreen" in model_src
