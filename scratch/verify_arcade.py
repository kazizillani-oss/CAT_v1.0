import os
import sys
import time
import threading
import pathlib
import uvicorn
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRATCH = ROOT / "scratch"
sys.path.insert(0, str(ROOT))

from api.index import app  # noqa: E402


def run_server():
    uvicorn.run(app, host="127.0.0.1", port=18765, log_level="info")


def main():
    t = threading.Thread(target=run_server, daemon=True)
    t.start()
    time.sleep(1.2)

    errors = []
    console_errors = []

    with sync_playwright() as p:
        pw_chrome = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright" / "chromium-1234" / "chrome-win64" / "chrome.exe"
        if pw_chrome.exists():
            browser = p.chromium.launch(executable_path=str(pw_chrome), headless=True)
        else:
            browser = p.chromium.launch(headless=True)

        # 1. Desktop test of standalone /arcade/
        ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"desktop-pageerror: {e}"))
        page.on(
            "console",
            lambda m: console_errors.append(f"desktop-console[{m.type}]@{page.url}({m.location}): {m.text}")
            if m.type == "error"
            else None,
        )
        page.on(
            "response",
            lambda r: console_errors.append(f"http-{r.status}: {r.url}")
            if r.status >= 400
            else None,
        )

        # Test /arcade/#runner
        page.goto("http://127.0.0.1:18765/arcade/#runner", wait_until="networkidle")
        assert page.locator("h1").inner_text().strip() == "⬡ CAT ARCADE"
        assert not page.locator("#runner").is_hidden()
        page.click("#r-start")
        time.sleep(0.2)
        assert page.locator("#r-over").is_hidden()
        page.keyboard.press("ArrowLeft")
        time.sleep(0.2)
        page.keyboard.press("ArrowRight")
        time.sleep(0.3)
        page.screenshot(path=str(SCRATCH / "arcade_runner_desktop.png"))
        overflow_runner = page.evaluate(
            "document.documentElement.scrollWidth > window.innerWidth"
        )
        assert not overflow_runner, "Runner desktop overflow!"

        # Test /arcade/#stack (via clicking tab, then start, then Space key!)
        page.click('button[data-game="stack"]')
        time.sleep(0.2)
        assert not page.locator("#stack").is_hidden()
        page.click("#s-start")
        time.sleep(1.1)  # let block slide near center
        page.keyboard.press("Space")
        time.sleep(0.2)
        stack_score_after_space = page.locator("#s-score").inner_text()
        # Also test pointerdown drop
        box_canvas = page.locator("#s-canvas").bounding_box()
        page.mouse.click(box_canvas["x"] + box_canvas["width"] / 2, box_canvas["y"] + box_canvas["height"] / 2)
        time.sleep(0.2)
        page.screenshot(path=str(SCRATCH / "arcade_stack_desktop.png"))
        print(f"Box Stack score after Space: {stack_score_after_space}, after click: {page.locator('#s-score').inner_text()}")

        # Test /arcade/#match
        page.click('button[data-game="match"]')
        time.sleep(0.2)
        assert not page.locator("#match").is_hidden()
        cards = page.locator("#m-grid .card")
        assert cards.count() == 16
        cards.nth(0).click()
        cards.nth(1).click()
        time.sleep(0.2)
        moves_val = int(page.locator("#m-score").inner_text())
        assert moves_val == 1, f"Expected moves=1, got {moves_val}"
        page.screenshot(path=str(SCRATCH / "arcade_match_desktop.png"))

        # 2. Mobile 375x812 test of standalone /arcade/
        mctx = browser.new_context(viewport={"width": 375, "height": 812})
        mpage = mctx.new_page()
        mpage.on("pageerror", lambda e: errors.append(f"mobile-pageerror: {e}"))
        mpage.on(
            "console",
            lambda m: console_errors.append(f"mobile-console[{m.type}]: {m.text}")
            if m.type == "error"
            else None,
        )
        mpage.goto("http://127.0.0.1:18765/arcade/", wait_until="networkidle")
        overflow_mob = mpage.evaluate(
            "document.documentElement.scrollWidth > window.innerWidth"
        )
        assert not overflow_mob, "Arcade mobile overflow!"
        mpage.screenshot(path=str(SCRATCH / "arcade_runner_mobile.png"))

        # 3. Test inline #arc vault & retro minigames on /
        page.goto("http://127.0.0.1:18765/", wait_until="networkidle")
        page.click("#menu")
        time.sleep(0.25)
        assert page.locator("#arc.on").count() == 1, "Inline #arc drawer did not open!"
        page.click("#btn-shake-sim")
        time.sleep(0.3)
        assert page.locator("#arc.unlocked").count() == 1, "Inline #arc did not unlock!"
        for gname in ("snake", "pong", "breakout", "invaders", "flappy", "whack", "memory", "dodge", "mines", "speed"):
            if not page.locator("#arc.on").count():
                page.click("#menu")
                time.sleep(0.15)
            page.click(f'#arc button[data-act="{gname}"]')
            time.sleep(0.18)
            assert page.locator(f"#w-{gname}").count() == 1, f"Missing inline window #w-{gname}"
            # Close window after verifying so screen stays clean
            page.click(f'#w-{gname} .wbtn.x')
            time.sleep(0.1)
        if not page.locator("#arc.on").count():
            page.click("#menu")
            time.sleep(0.15)
        page.click('#arc button[data-act="snake"]')
        time.sleep(0.25)
        page.screenshot(path=str(SCRATCH / "inline_arcade_desktop.png"))

        browser.close()

    print("PAGE_ERRORS:", errors)
    print("CONSOLE_ERRORS:", console_errors)
    if errors or console_errors:
        sys.exit(1)
    print("ALL PLAYWRIGHT ARCADE CHECKS PASSED!")


if __name__ == "__main__":
    main()
