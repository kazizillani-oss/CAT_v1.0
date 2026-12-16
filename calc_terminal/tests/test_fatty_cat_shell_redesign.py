"""
Tests for the unified CAT CLI v1.0.0 Documentation Site (`web/static/index.html`)
and Web Agent Registry API routes.
"""
import asyncio
from pathlib import Path
import re


WEB = Path(__file__).parent.parent / "web" / "static"


def test_web_ide_and_redundant_sites_are_removed():
    assert not (WEB / "css").exists()
    assert not (WEB / "js").exists()
    assert not (WEB / "site.html").exists()
    assert not (WEB / "viewer.html").exists()
    assert (WEB / "arcade" / "index.html").is_file()
    assert not (WEB / "Mascot.tsx").exists()


def test_documentation_site_contains_v10_sections_and_unique_ids():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    ids = re.findall(r'\bid="([^"]+)"', html)
    assert len(ids) == len(set(ids))
    assert "CAT CLI v1.0.0" in html
    assert "kazizillani-oss/CAT_v1.0" in html
    assert "Fatty CAT" not in html
    assert "0.8.0b1" not in html
    for section_id in ("docs", "install", "commands", "features", "articles", "distribution", "security", "license"):
        assert f'id="{section_id}"' in html
    for kitty in ("Aria", "Dex", "Mira", "Sage", "Nova", "Qala"):
        assert kitty in html


def test_responsive_breakpoints_and_reduced_motion_rules_exist():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert "@media (max-width:767px)" in html
    assert "@media (min-width:768px) and (max-width:1080px)" in html
    assert "prefers-reduced-motion:reduce" in html
    assert "env(safe-area-inset-top" in html


def test_web_agent_registry_create_update_delete_and_builtin_protection(tmp_path, monkeypatch):
    from fastapi import HTTPException
    from calc_terminal.agents.registry import AgentRegistry
    from calc_terminal.web import server

    registry = AgentRegistry(str(tmp_path / "agents"))
    monkeypatch.setattr(server, "get_agent_registry", lambda: registry)

    async def exercise_routes():
        result = await server.create_agent_definition(server.AgentDefinitionRequest(
            id="ui-reviewer", name="UI Reviewer", primary_mode="research",
            system_instructions="Inspect UI changes.",
        ))
        assert result["agent"]["id"] == "ui-reviewer"
        updated = await server.update_agent_definition(
            "ui-reviewer", server.AgentDefinitionPatch(description="Review visual changes")
        )
        assert updated["agent"]["description"] == "Review visual changes"
        await server.delete_agent_definition("ui-reviewer")
        assert registry.get("ui-reviewer") is None
        try:
            await server.delete_agent_definition("cat-coder")
        except HTTPException as error:
            assert error.status_code == 403
        else:
            raise AssertionError("Built-in agents must not be deleted from the web registry")

    asyncio.run(exercise_routes())
