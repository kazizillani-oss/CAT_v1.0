import os
import pathlib
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRATCH = ROOT / "scratch"
BASE = "https://catx.vercel.app"


def check_http():
    for path, must in [
        ("/arcade", "CAT ARCADE"),
        ("/arcade/", "CAT ARCADE"),
        ("/", "CAT CLI v1.0.0"),
        ("/robots.txt", "Sitemap: https://catx.vercel.app/sitemap.xml"),
        ("/sitemap.xml", "https://catx.vercel.app/arcade/"),
    ]:
        req = urllib.request.Request(BASE + path, headers={"User-Agent": "CAT-Audit/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            status = resp.status
            body = resp.read().decode("utf-8", errors="replace")
            assert status == 200, f"Expected 200 for {path}, got {status}"
            assert must in body, f"Expected {must!r} in {path}"
            print(f"HTTP {status} OK: {BASE + path}")


def main():
    check_http()

    errors = []
    console_errors = []

    with sync_playwright() as p:
        pw_chrome = (
            pathlib.Path(os.environ.get("LOCALAPPDATA", ""))
            / "ms-playwright"
            / "chromium-1234"
            / "chrome-win64"
            / "chrome.exe"
        )
        if pw_chrome.exists():
            browser = p.chromium.launch(executable_path=str(pw_chrome), headless=True)
        else:
            browser = p.chromium.launch(headless=True)

        ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"live-pageerror: {e}"))
        page.on(
            "console",
            lambda m: console_errors.append(f"live-console[{m.type}]@{page.url}: {m.text}")
            if m.type == "error"
            else None,
        )

        # 1. Live /arcade/#runner
        page.goto(f"{BASE}/arcade/#runner", wait_until="networkidle")
        assert page.locator("h1").inner_text().strip() == "⬡ CAT ARCADE"
        assert "← CAT Docs" in page.locator("header").inner_text()
        assert not page.locator("#runner").is_hidden()
        page.click("#r-start")
        time.sleep(0.25)
        assert page.locator("#r-over").is_hidden()
        page.keyboard.press("ArrowLeft")
        time.sleep(0.2)
        page.keyboard.press("ArrowRight")
        time.sleep(0.2)
        assert not page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        page.screenshot(path=str(SCRATCH / "live_arcade_runner.png"))

        # 2. Live /arcade/#stack
        page.click('button[data-game="stack"]')
        time.sleep(0.2)
        assert not page.locator("#stack").is_hidden()
        page.click("#s-start")
        time.sleep(1.0)
        page.keyboard.press("Space")
        time.sleep(0.2)
        stack_score = page.locator("#s-score").inner_text()
        print("LIVE Box Stack score after Space:", stack_score)
        assert int(stack_score) >= 1, f"Expected Box Stack score >=1, got {stack_score}"
        page.screenshot(path=str(SCRATCH / "live_arcade_stack.png"))

        # 3. Live /arcade/#match
        page.click('button[data-game="match"]')
        time.sleep(0.2)
        assert not page.locator("#match").is_hidden()
        cards = page.locator("#m-grid .card")
        assert cards.count() == 16
        cards.nth(0).click()
        cards.nth(1).click()
        time.sleep(0.2)
        assert int(page.locator("#m-score").inner_text()) == 1
        page.screenshot(path=str(SCRATCH / "live_arcade_match.png"))

        # 4. Live Mobile 375x812
        mctx = browser.new_context(viewport={"width": 375, "height": 812})
        mpage = mctx.new_page()
        mpage.on("pageerror", lambda e: errors.append(f"live-mobile-pageerror: {e}"))
        mpage.on(
            "console",
            lambda m: console_errors.append(f"live-mobile-console[{m.type}]: {m.text}")
            if m.type == "error"
            else None,
        )
        mpage.goto(f"{BASE}/arcade/", wait_until="networkidle")
        assert not mpage.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        mpage.screenshot(path=str(SCRATCH / "live_arcade_mobile.png"))

        # 5. Live / inline arcade vault & minigame + link back to /arcade/
        page.goto(f"{BASE}/", wait_until="networkidle")
        page.click("#menu")
        time.sleep(0.2)
        page.click("#btn-shake-sim")
        time.sleep(0.25)
        assert page.locator("#arc.unlocked").count() == 1
        assert page.locator('#arc a[href="/arcade/"]').count() == 1
        page.click('#arc button[data-act="snake"]')
        time.sleep(0.2)
        assert page.locator("#w-snake").count() == 1

        browser.close()

    print("LIVE_PAGE_ERRORS:", errors)
    print("LIVE_CONSOLE_ERRORS:", console_errors)
    if errors or console_errors:
        sys.exit(1)
    print("ALL LIVE ARCADE CHECKS PASSED!")


if __name__ == "__main__":
    main()
