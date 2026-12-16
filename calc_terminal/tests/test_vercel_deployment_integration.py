"""
Tests for CAT CLI Vercel Deployment Integration:
Verifies api/index.py entry point, vercel.json configuration, requirements.txt,
and ASGI routes for the unified CAT CLI v1.0.0 Documentation Site.
"""
import json
from pathlib import Path
from fastapi.testclient import TestClient


def test_vercel_config_files_exist():
    """Verify that all files necessary for Vercel deployment exist in the root."""
    root = Path(__file__).resolve().parents[2]
    vercel_json = root / "vercel.json"
    api_index = root / "api" / "index.py"
    req_txt = root / "requirements.txt"
    vercel_ignore = root / ".vercelignore"

    assert vercel_json.is_file(), "vercel.json missing in repository root"
    assert api_index.is_file(), "api/index.py missing in repository root"
    assert req_txt.is_file(), "requirements.txt missing in repository root"
    assert vercel_ignore.is_file(), ".vercelignore missing in repository root"

    with open(vercel_json, "r", encoding="utf-8") as f:
        config = json.load(f)
    assert config.get("version") == 2
    rewrites = config.get("rewrites", [])
    assert any(r.get("source") == "/docs" and r.get("destination") == "/index.html" for r in rewrites)
    assert any(r.get("source") == "/arcade" and r.get("destination") == "/arcade/index.html" for r in rewrites)


def test_vercel_api_entrypoint_and_routes():
    """Verify api/index.py imports app cleanly and responds with 200 on key documentation & API endpoints."""
    import sys
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from api.index import app

    client = TestClient(app)

    for route in ("/", "/docs", "/starter", "/installation", "/commands", "/articles"):
        res = client.get(route)
        assert res.status_code == 200
        assert "CAT CLI v1.0.0" in res.text
        assert "Fatty CAT" not in res.text

    for arc_route in ("/arcade", "/arcade/"):
        arc_res = client.get(arc_route)
        assert arc_res.status_code == 200
        assert "CAT ARCADE" in arc_res.text
        assert "PAW RUNNER" in arc_res.text
        assert "BOX STACK" in arc_res.text
        assert "Command Match" in arc_res.text

    assert client.get("/robots.txt").status_code == 200
    assert client.get("/sitemap.xml").status_code == 200
    assert client.get("/manifest.json").status_code == 200
    assert client.get("/api/permissions").status_code == 200
    assert client.get("/api/missions").status_code == 200
