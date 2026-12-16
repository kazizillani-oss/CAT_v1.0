"""Verify live production deployment at https://cat-v0-7-9.vercel.app/ with HTTP + Playwright."""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "https://cat-v0-7-9.vercel.app"
OUT = Path(__file__).resolve().parent / "shot_live_vercel.png"
OUT_DOCS = Path(__file__).resolve().parent / "shot_live_docs.png"


def main() -> int:
    routes = {}
    for p in ("/", "/docs", "/starter", "/installation", "/commands", "/articles", "/robots.txt", "/sitemap.xml", "/manifest.json", "/health"):
        with urllib.request.urlopen(BASE + p, timeout=15.0) as r:
            body = r.read().decode("utf-8", errors="ignore")
            routes[p] = {"status": r.status, "has_v1": ("CAT CLI v1.0.0" in body if p in ("/", "/docs", "/starter") else True), "no_fatty": ("Fatty CAT" not in body)}

    console_errors = []
    page_errors = []
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel="msedge", headless=True)
        except Exception:
            browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark")
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        page.goto(BASE + "/", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(1200)
        page.evaluate("() => { const b = document.getElementById('boot'); if (b) b.click(); }")
        page.wait_for_timeout(400)
        title = page.title()
        overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        page.screenshot(path=str(OUT))

        page.click('header button[data-act="docs"]')
        page.wait_for_timeout(400)
        docs_visible = page.is_visible("#w-docs")
        page.screenshot(path=str(OUT_DOCS))
        browser.close()

    report = {
        "base": BASE,
        "title": title,
        "overflow": overflow,
        "docs_modal_visible": docs_visible,
        "routes": routes,
        "console_errors": console_errors,
        "page_errors": page_errors,
    }
    print(json.dumps(report, indent=2))
    return 0 if (not console_errors and not page_errors and overflow <= 2 and docs_visible) else 1


if __name__ == "__main__":
    raise SystemExit(main())
