"""Start FastAPI server in-process and run Playwright visual & functional audit
across Desktop (1440x900), Tablet (900x1024), and Mobile (390x844).
"""
from __future__ import annotations

import json
import sys
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
SCRATCH = REPO_ROOT / "scratch"
SCRATCH.mkdir(exist_ok=True)


def start_server(port: int) -> uvicorn.Server:
    from calc_terminal.web.server import app

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    deadline = time.time() + 15.0
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1.0) as r:
                if r.status == 200:
                    return server
        except Exception:
            time.sleep(0.15)
    raise RuntimeError("Server failed to start in time")


def check_routes(base: str) -> dict[str, int]:
    paths = [
        "/", "/docs", "/starter", "/intro", "/installation", "/install",
        "/commands", "/features", "/articles", "/about", "/acknowledgements",
        "/security", "/license", "/robots.txt", "/sitemap.xml", "/manifest.json",
        "/sw.js", "/icons/icon-192.png", "/health", "/api/permissions",
    ]
    out = {}
    for p in paths:
        with urllib.request.urlopen(base + p, timeout=3.0) as r:
            out[p] = r.status
            if p.endswith(("/", "/docs", "/starter", "/articles")):
                body = r.read().decode("utf-8", errors="ignore")
                assert "CAT CLI v1.0.0" in body, f"Missing CAT CLI v1.0.0 on {p}"
                assert "Fatty CAT" not in body, f"Legacy Fatty CAT found on {p}"
    return out


def main() -> int:
    port = 18765
    base = f"http://127.0.0.1:{port}"
    server = start_server(port)
    results: dict[str, object] = {}
    try:
        results["routes"] = check_routes(base)
        console_errors: list[str] = []
        page_errors: list[str] = []

        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(channel="msedge", headless=True)
            except Exception:
                browser = pw.chromium.launch(headless=True)

            # 1. Desktop (1440x900)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark")
            page = ctx.new_page()
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(base + "/", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(1000)
            page.evaluate("() => { const b = document.getElementById('boot'); if (b) b.click(); }")
            page.wait_for_timeout(400)

            results["title"] = page.title()
            results["desktop_overflow"] = page.evaluate(
                "() => document.documentElement.scrollWidth - window.innerWidth"
            )
            page.screenshot(path=str(SCRATCH / "shot_desktop.png"))

            # Click into Docs section & switch to Six Kitties chapter
            page.click('button[data-doc-tab="kitties"]')
            page.wait_for_timeout(300)
            kitties_active = page.is_visible('article[data-doc-pane="kitties"].on')
            results["kitties_tab_ok"] = kitties_active
            page.locator("#docs").scroll_into_view_if_needed()
            page.wait_for_timeout(350)
            page.screenshot(path=str(SCRATCH / "shot_docs_section.png"))

            # Pop open interactive Docs Modal (`docsWin`)
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(200)
            page.click('header button[data-act="docs"]')
            page.wait_for_timeout(350)
            results["docs_modal_ok"] = page.is_visible("#w-docs")
            page.screenshot(path=str(SCRATCH / "shot_docs_modal.png"))
            ctx.close()

            # 2. Tablet (900x1024)
            ctx_tab = browser.new_context(viewport={"width": 900, "height": 1024}, color_scheme="dark")
            p_tab = ctx_tab.new_page()
            p_tab.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            p_tab.on("pageerror", lambda err: page_errors.append(str(err)))
            p_tab.goto(base + "/", wait_until="networkidle", timeout=30000)
            p_tab.wait_for_timeout(900)
            results["tablet_overflow"] = p_tab.evaluate(
                "() => document.documentElement.scrollWidth - window.innerWidth"
            )
            p_tab.screenshot(path=str(SCRATCH / "shot_tablet.png"))
            ctx_tab.close()

            # 3. Mobile (390x844)
            ctx_mob = browser.new_context(viewport={"width": 390, "height": 844}, color_scheme="dark", is_mobile=True)
            p_mob = ctx_mob.new_page()
            p_mob.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            p_mob.on("pageerror", lambda err: page_errors.append(str(err)))
            p_mob.goto(base + "/", wait_until="networkidle", timeout=30000)
            p_mob.wait_for_timeout(900)
            results["mobile_overflow"] = p_mob.evaluate(
                "() => document.documentElement.scrollWidth - window.innerWidth"
            )
            results["mobile_scrail_hidden"] = p_mob.evaluate(
                "() => getComputedStyle(document.getElementById('sc-rail')).display === 'none'"
            )
            p_mob.screenshot(path=str(SCRATCH / "shot_mobile.png"))
            ctx_mob.close()
            browser.close()

        results["console_errors"] = console_errors
        results["page_errors"] = page_errors
        print(json.dumps(results, indent=2))
        if console_errors or page_errors:
            return 1
        if results["desktop_overflow"] > 2 or results["tablet_overflow"] > 2 or results["mobile_overflow"] > 2:
            return 2
        if not results["kitties_tab_ok"] or not results["docs_modal_ok"]:
            return 3
    finally:
        server.should_exit = True
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
