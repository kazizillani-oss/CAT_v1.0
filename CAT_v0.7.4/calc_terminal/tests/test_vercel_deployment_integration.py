"""
Tests for CAT CLI Vercel Deployment Integration & Knowledge Hub ASGI routes.
Verifies api/index.py, vercel.json configuration, requirements.txt,
all 32+ static pages, feeds, search index, files manifest, and 404 fallback.
"""
import hashlib
import json
import sys
from pathlib import Path
from fastapi.testclient import TestClient


def test_vercel_config_files_exist():
    """Verify deployment manifests and rewrites exist in repository root."""
    root = Path(__file__).resolve().parents[2]
    vercel_json = root / "vercel.json"
    api_index = root / "api" / "index.py"
    req_txt = root / "requirements.txt"
    vercel_ignore = root / ".vercelignore"

    assert vercel_json.is_file()
    assert api_index.is_file()
    assert req_txt.is_file()
    assert vercel_ignore.is_file()

    config = json.loads(vercel_json.read_text(encoding="utf-8"))
    assert config.get("version") == 2
    rewrites = config.get("rewrites", [])
    assert any(r.get("source") == "/docs" and r.get("destination") == "/docs/index.html" for r in rewrites)
    assert any(r.get("source") == "/arcade" and r.get("destination") == "/arcade/index.html" for r in rewrites)
    assert any(r.get("source") == "/files" and r.get("destination") == "/files/index.html" for r in rewrites)
    assert any(r.get("source") == "/releases" and r.get("destination") == "/releases/index.html" for r in rewrites)
    assert any(r.get("source") == "/museum" and r.get("destination") == "/museum/index.html" for r in rewrites)


def test_vercel_api_entrypoint_and_routes():
    """Verify api/index.py serves every knowledge hub route, feed, manifest, and API cleanly."""
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from api.index import app

    client = TestClient(app)

    for route in (
        "/",
        "/docs",
        "/docs/",
        "/docs/getting-started/",
        "/docs/installation/",
        "/docs/first-launch/",
        "/docs/cli-commands/",
        "/docs/configuration/",
        "/docs/providers/",
        "/docs/agent-modes/",
        "/docs/kitties/",
        "/docs/mcp/",
        "/docs/extensions/",
        "/docs/architecture/",
        "/docs/security/",
        "/docs/troubleshooting/",
        "/docs/faq/",
        "/starter",
        "/installation",
        "/commands",
        "/articles",
        "/articles/",
        "/articles/how-i-built-cat-solo-developer/",
        "/articles/from-scientific-calculator-to-coding-agent/",
        "/articles/why-cat-v1-became-the-final-release/",
        "/files",
        "/files/",
        "/releases",
        "/releases/",
        "/museum",
        "/museum/",
        "/about",
        "/about/",
    ):
        res = client.get(route)
        assert res.status_code == 200, f"Route {route} returned {res.status_code}"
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
    assert client.get("/sitemap.xml").status_code == 404
    assert client.get("/manifest.json").status_code == 200
    assert client.get("/feed.xml").status_code == 404
    assert client.get("/atom.xml").status_code == 404
    assert client.get("/sw.js").status_code == 200
    assert client.get("/hub/catx.css").status_code == 200
    assert client.get("/hub/catx-sprites.css").status_code == 200
    assert client.get("/hub/catx-cursors.css").status_code == 200
    assert client.get("/hub/catx.js").status_code == 200
    assert client.get("/hub/catx-os.js").status_code == 200
    assert len(client.get("/hub/search-index.json").json()) >= 40
    files_manifest = client.get("/hub/files-manifest.json").json()
    assert len(files_manifest) == 3
    assert {r["name"] for r in files_manifest} == {"CAT-Setup.exe", "install.ps1", "install.sh"}
    media_files = {p.name for p in (root / "calc_terminal" / "web" / "static" / "hub" / "media").rglob("*") if p.is_file()}
    assert media_files == {"install.ps1", "install.sh"}
    for row in files_manifest:
        assert len(row["sha256"]) == 64
        p = root / row["repoPath"]
        assert p.is_file(), f"Published file missing on disk: {row['repoPath']}"
        assert hashlib.sha256(p.read_bytes()).hexdigest() == row["sha256"]

    res_404 = client.get("/definitely-missing-page-123")
    assert res_404.status_code == 404
    assert "404" in res_404.text

    assert client.get("/api/permissions").status_code == 200
    assert client.get("/api/missions").status_code == 200
