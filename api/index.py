"""
Vercel Serverless Function entry point for CAT CLI Official Documentation & API.
Designed for 100% uptime, graceful fallback on minimal runtimes, and native ASGI.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

# 1. Serverless environment configuration (always use writable temp paths)
_tmp = tempfile.gettempdir()
_cat_home = os.path.join(_tmp, "cat_home")
_cat_ws = os.path.join(_tmp, "cat_workspace")
for _p in (_cat_home, _cat_ws, os.path.join(_cat_home, ".config", "cct")):
    try:
        os.makedirs(_p, exist_ok=True)
    except Exception:
        pass

os.environ.setdefault("VERCEL", "1")
os.environ.setdefault("CAT_ENV", "production")
os.environ.setdefault("PYTHONUNBUFFERED", "1")
os.environ.setdefault("CCT_DATA_DIR", os.path.join(_cat_home, ".config", "cct"))
os.environ.setdefault("XDG_CONFIG_HOME", os.path.join(_cat_home, ".config"))

# 2. Resolve repository paths so calc_terminal is importable
_current_dir = Path(__file__).resolve().parent
_repo_root = _current_dir.parent
_cat_dir = _repo_root / "CAT_v0.7.4"

for p in (str(_repo_root), str(_cat_dir)):
    if os.path.isdir(p) and p not in sys.path:
        sys.path.insert(0, p)

# 3. Read cached index HTML for instant static fallback
_index_candidates = [
    _repo_root / "public" / "index.html",
    _repo_root / "calc_terminal" / "web" / "static" / "index.html",
    _current_dir / "static" / "index.html",
    _current_dir / "index.html",
]
_cached_html = ""
for _ic in _index_candidates:
    if _ic.exists():
        try:
            _cached_html = _ic.read_text(encoding="utf-8")
            if _cached_html:
                break
        except Exception:
            pass

if not _cached_html:
    _cached_html = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>CAT CLI v1.0.0 — Official Documentation</title>"
        "<meta name='viewport' content='width=device-width, initial-scale=1.0'>"
        "<style>body{margin:0;padding:24px;background:#1f2335;color:#c0caf5;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;}"
        ".box{max-width:700px;margin:40px auto;background:#24283b;padding:32px;border-radius:16px;border:1px solid #3b4261;text-align:center;}"
        "h1{color:#ffb067;margin-bottom:8px;}</style></head><body>"
        "<div class='box'><h1>CAT CLI v1.0.0</h1><p>Official Documentation &amp; API ready on Vercel Serverless.</p></div></body></html>"
    )

# 4. Export a static top-level FastAPI `app` so Vercel's Python/FastAPI builder
# always detects it via AST analysis, then swap in the full CAT server when available.
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

app = FastAPI(
    title="CAT CLI Documentation & API",
    description="Official Documentation and API for CAT — Coding Agent Terminal",
    version="1.0.0",
)

_backend_app = None
_backend_import_error: str | None = None
try:
    from calc_terminal.web.server import app as _backend_app
except Exception as _exc:
    _backend_import_error = f"{type(_exc).__name__}: {_exc}"

if _backend_app is not None:
    app = _backend_app
else:
    @app.get("/", response_class=HTMLResponse)
    async def serve_root():
        return HTMLResponse(content=_cached_html, status_code=200)

    @app.get("/health")
    async def health_check():
        return JSONResponse({
            "status": "degraded" if _backend_import_error else "healthy",
            "service": "CAT CLI Documentation",
            "version": "1.0.0",
            "platform": "vercel-serverless",
            "backend_loaded": False,
        })

    @app.get("/api/status")
    async def api_status():
        return {
            "status": "online",
            "version": "1.0.0",
            "authenticated": True,
            "cloud_mode": True,
            "backend_loaded": False,
        }


def _register_diag_routes(target_app: FastAPI) -> None:
    existing_paths = {getattr(r, "path", None) for r in target_app.routes}
    if "/api/diag" not in existing_paths:
        @target_app.get("/api/diag")
        async def serverless_diagnostics():
            import platform
            return {
                "status": "healthy" if _backend_import_error is None else "degraded",
                "service": "CAT CLI Documentation",
                "version": "1.0.0",
                "python": sys.version,
                "platform": platform.platform(),
                "serverless": True,
                "backend_loaded": _backend_app is not None,
                "backend_error": _backend_import_error,
                "writable_workspace": _cat_ws,
            }


_register_diag_routes(app)
