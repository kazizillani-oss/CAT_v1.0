import os, pathlib, sys, time
from playwright.sync_api import sync_playwright

BASE = "https://catx.vercel.app"
ROUTES = ["/", "/docs", "/starter", "/installation", "/commands", "/features", "/articles", "/about", "/acknowledgements", "/distribution", "/security", "/license", "/arcade/"]

with sync_playwright() as p:
    pw_chrome = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright" / "chromium-1234" / "chrome-win64" / "chrome.exe"
    browser = p.chromium.launch(executable_path=str(pw_chrome), headless=True) if pw_chrome.exists() else p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    errs = []
    console_errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.on("console", lambda m: console_errs.append(m.text) if m.type == "error" else None)

    for r in ROUTES:
        t0 = time.perf_counter()
        resp = page.goto(BASE + r, wait_until="load")
        dt = (time.perf_counter() - t0) * 1000
        dom_count = page.evaluate("document.querySelectorAll('*').length")
        overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        title = page.title()
        h1 = page.locator("h1").first.inner_text() if page.locator("h1").count() else ""
        print(f"{r:20s} | {resp.status} | {dt:6.0f}ms | DOM:{dom_count:4d} | overflow:{overflow} | {title[:45]} | h1:{h1[:25]}")

    # Check mobile 375x812 on /
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(BASE + "/", wait_until="load")
    mob_ov = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
    print(f"Mobile 375x812 overflow: {mob_ov}")
    print("Console errors:", console_errs)
    print("Page errors:", errs)
    browser.close()
