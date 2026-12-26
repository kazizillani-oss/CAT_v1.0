"""Tests for Phase 0 live bug fixes (freebuff/pollinations, unified BIOS boot, PermissionCard)
and Phase 1 CAT Genesis + CAT Hive core infrastructure."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


def test_providers_json_pollinations_and_freebuff_truthful():
    data = json.loads(Path("calc_terminal/providers/providers.json").read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in data["providers"]}
    assert "pollinations" in by_id
    pol = by_id["pollinations"]
    assert pol["needs_key"] is False
    assert pol["api_endpoint"] == "https://text.pollinations.ai/openai"
    assert pol["default_model"] == "openai-fast"

    fb = by_id["freebuff"]
    assert "freebuff-auto" not in fb.get("fallback_models", [])
    assert "cli" in fb["description"].lower()


def test_aicore_freebuff_and_html_404_messages():
    from calc_terminal import aicore

    chunks = list(aicore.stream_ai(
        "hi",
        config={
            "provider": "freebuff",
            "api_style": "openai",
            "base_url": "https://freebuff.com/v1",
            "model": "deepseek-v4.1-flash",
            "api_key": "",
        },
    ))
    msg = "".join(chunks)
    assert "not found on freebuff" not in msg.lower()
    assert "cli" in msg.lower()
    assert "pollinations" in msg.lower()

    fake_resp = SimpleNamespace(
        status_code=404,
        headers={"Content-Type": "text/html; charset=utf-8"},
        text="<!DOCTYPE html><html><body>404</body></html>",
        reason="Not Found",
    )
    with pytest.raises(RuntimeError, match="ENDPOINT_HTML_404"):
        aicore._raise_for_status(fake_resp)


def test_cli_no_separate_plaintext_boot_animation():
    src = Path("calc_terminal/cli.py").read_text(encoding="utf-8")
    assert "def _animate_boot" not in src
    assert "Starting workspace and AI runtime" not in src


def test_permission_card_replaces_badge_and_collapses_on_allow():
    from textual.app import App
    from textual.widgets import Static, Button
    from calc_terminal.ui.permission_panel import PermissionCard

    async def _run():
        class _PApp(App):
            def compose(self):
                yield PermissionCard("req-1", "shell_commands", "echo hi", "Run command", path="demo.py")

        app = _PApp()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.1)
            card = app.query_one(PermissionCard)
            badge = card.query_one(".cct-permcard-badge", Static)
            assert "PERMISSION REQUIRED" in str(badge.content)
            await pilot.click("#allow-once")
            await pilot.pause(0.1)
            assert "PERMISSION REQUIRED" not in str(badge.content)
            assert "ALLOWED" in str(badge.content)
            assert card.query_one(".cct-permcard-buttons").display is False
            assert card.query_one(".cct-permcard-action").display is False

    asyncio.run(_run())


def test_genesis_single_agent_and_1000_agent_org(tmp_path):
    from calc_terminal import genesis

    single = genesis.create_agent_from_prompt(
        "Create an agent specialized in quantum neural networks with Qiskit and permission to create specialized subagents.",
        department="scientific",
        permission_ceiling={"level": "restricted", "read_files": True, "write_files": False, "shell_commands": False, "spawn_subagents": True},
    )
    assert single.can_spawn_subagents is True
    assert single.permissions["write_files"] is False  # inherited ceiling enforced
    assert single.permissions["shell_commands"] is False
    assert "qala_solve_math" in single.tools

    org = genesis.design_organization(
        "Create 1,000 AI agents distributed across 10 departments to research quantum computing frameworks.",
        max_concurrent=50,
    )
    assert org.total_agents == 1000
    assert len(org.agents) == 1000
    assert len(org.departments) == 10
    assert len(set(org.agents.keys())) == 1000
    assert len({a.specialty for a in org.agents.values()}) == 1000
    assert len({a.name for a in org.agents.values()}) == 1000

    est = genesis.estimate_organization_resources(org)
    assert est["is_estimate"] is True
    assert est["defined_agents"] == 1000
    assert est["max_concurrent_active"] == 50
    assert est["suspended_by_default"] == 950

    saved = genesis.save_organization(org, base_dir=tmp_path)
    assert saved.is_file()
    reloaded = genesis.load_organization(org.org_id, base_dir=tmp_path)
    assert reloaded is not None and reloaded.total_agents == 1000
    assert len(genesis.list_organizations(base_dir=tmp_path)) == 1


def test_hive_scaling_subagents_and_messaging_loop_guard():
    from calc_terminal import genesis, hive

    org = genesis.design_organization(
        "Create 120 AI agents distributed across 5 departments for engineering.",
        max_concurrent=10,
        max_depth=3,
    )
    rt = hive.HiveRuntime(org, max_concurrent=10)
    ids = list(org.agents.keys())
    for aid in ids[:25]:
        rt.activate(aid, task=f"task for {aid}")

    st = rt.get_status()
    assert st["created_agents"] == 120
    assert st["active_agents"] == 10
    assert st["queued_agents"] == 15
    assert st["suspended_agents"] == 95

    promoted = rt.complete(ids[0])
    assert len(promoted) == 1
    assert rt.get_status()["active_agents"] == 10
    assert rt.get_status()["completed_agents"] == 1

    # Subagent spawn respects permission ceiling and disallowed specialists
    coord_id = next(a.id for a in org.agents.values() if a.tier == "coordinator")
    spec_id = next(a.id for a in org.agents.values() if a.tier == "specialist")
    ok, _msg, child = rt.spawn_subagent(
        coord_id,
        "Quantum Helper",
        "Verify unitary matrices",
        requested_permissions={"level": "full", "shell_commands": True, "spawn_subagents": False},
    )
    assert ok and child is not None
    # Parent ceiling was restricted / shell_commands=False — escalation blocked!
    assert child.permissions["level"] != "full"
    assert child.permissions["shell_commands"] is False

    ok_bad, _msg_bad, _ = rt.spawn_subagent(spec_id, "Illegal Child", "Should fail")
    assert ok_bad is False

    # Structured messaging + duplicate suppression + hop limit
    sent_ok, mid = rt.send_message(coord_id, spec_id, "t-1", "delegation", {"goal": "verify"})
    assert sent_ok and mid
    dup_ok, dup_msg = rt.send_message(coord_id, spec_id, "t-1", "delegation", {"goal": "verify"})
    assert dup_ok is False and "duplicate" in dup_msg.lower()
    hop_ok, hop_msg = rt.send_message(coord_id, spec_id, "t-2", "direct", {"x": 1}, hops=6, max_hops=6)
    assert hop_ok is False and "hop" in hop_msg.lower()

    inbox = rt.receive_messages(spec_id)
    assert len(inbox) == 1 and inbox[0].payload == {"goal": "verify"}

    # Cascading termination
    mgr_id = next(a.id for a in org.agents.values() if a.tier == "manager")
    killed = rt.terminate(mgr_id, cascade=True)
    assert mgr_id in killed and len(killed) > 1
