import os
import pathlib
import re
import sys
import threading
import time
import urllib.request
import uvicorn
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRATCH = ROOT / "scratch"
sys.path.insert(0, str(ROOT))

from api.index import app  # noqa: E402

BASE = "http://127.0.0.1:18769"


def run_server():
    uvicorn.run(app, host="127.0.0.1", port=18769, log_level="warning")


def main():
    t = threading.Thread(target=run_server, daemon=True)
    t.start()
    time.sleep(1.2)

    errors, console_errs, bad_http = [], [], []
    with sync_playwright() as p:
        pw_chrome = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright" / "chromium-1234" / "chrome-win64" / "chrome.exe"
        browser = p.chromium.launch(executable_path=str(pw_chrome), headless=True) if pw_chrome.exists() else p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"{page.url}: {e}"))
        page.on("console", lambda m: console_errs.append(f"{page.url}: {m.text}") if m.type == "error" and "/nonexistent-" not in page.url else None)
        page.on("response", lambda r: bad_http.append(f"{r.status} {r.url}") if r.status >= 400 and "/nonexistent-" not in r.url else None)

        # 1. Sitemap routes + zero desktop overflow
        sm = urllib.request.urlopen(f"{BASE}/sitemap.xml", timeout=10).read().decode("utf-8")
        loc_paths = [u.replace("https://catx.vercel.app", "") for u in re.findall(r"<loc>([^<]+)</loc>", sm)]
        print(f"Checking {len(loc_paths)} sitemap routes...")
        for path in loc_paths:
            resp = page.goto(BASE + path, wait_until="networkidle")
            assert resp.status == 200, f"{path} -> {resp.status}"
            assert not page.evaluate("document.documentElement.scrollWidth > window.innerWidth"), f"Desktop overflow on {path}"

        # 2. Home: Cursor, Scrollbar, Mascot tracking, 3D ASCII, Floating Windows, Easter Eggs
        page.goto(BASE + "/", wait_until="networkidle")
        time.sleep(0.35)
        assert page.locator("#sc-rail").count() == 1
        assert page.locator("#cat-cursor-fx").count() == 1
        assert page.locator("#cx-os-dock").count() == 1
        cur_auto = page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--cur-auto').trim()")
        assert cur_auto.startswith("url("), "Custom cursor --cur-auto missing!"
        ascii_txt = page.locator("#hero-ascii-pre").inner_text()
        assert len(ascii_txt.strip()) > 100, "Hero 3D ASCII failed to render!"
        page.click('[data-hero-shape="torus"]')
        time.sleep(0.15)
        assert page.locator("#hero-ascii-pre").inner_text() != ""
        page.screenshot(path=str(SCRATCH / "qa_v2_home_dark.png"))

        # Mascot cursor tracking across octants
        page.mouse.move(120, 120)
        time.sleep(0.08)
        g1 = page.locator("#hero-gaze-lbl").inner_text()
        page.mouse.move(1350, 750)
        time.sleep(0.08)
        g2 = page.locator("#hero-gaze-lbl").inner_text()
        assert g1 != g2, f"Mascot gaze didn't track pointer ({g1} vs {g2})"

        # Pet mascot 3x unlocks Easter Egg
        for _ in range(3):
            page.click("#mascot-hero")
            time.sleep(0.06)
        assert int(page.locator("#cx-eggs-cnt").inner_text().split("/")[0]) >= 1

        # Open floating windows: Shell + 3D ASCII + Codex
        page.click('[data-open-fw="fw-term"]')
        page.fill("#fw-term-in", "cat curl cat.cli/feed.xml")
        page.press("#fw-term-in", "Enter")
        time.sleep(0.1)
        assert "https://catx.vercel.app/feed.xml" in page.locator("#fw-term-out").inner_text()
        page.click('[data-open-fw="fw-ascii"]')
        time.sleep(0.2)
        page.screenshot(path=str(SCRATCH / "qa_v2_windows.png"))
        page.click('#fw-ascii [data-fw-act="min"]')
        assert page.locator("#fw-ascii.minimized").count() == 1
        page.click('#fw-term [data-fw-act="max"]')
        assert page.locator("#fw-term.maximized").count() == 1
        page.click('#fw-term [data-fw-act="close"]')

        # Light theme + Ctrl+K Search Modal tabs unclipped check!
        page.click("#tb-light-toggle")
        assert page.evaluate("document.documentElement.dataset.theme") == "day"
        page.keyboard.press("Control+k")
        time.sleep(0.25)
        tabs = page.locator("#cx-sr-tabs .cx-modal-tab")
        assert tabs.count() == 7
        for i in range(tabs.count()):
            bb = tabs.nth(i).bounding_box()
            assert bb and bb["height"] >= 24, f"Search modal tab {i} clipped! bbox={bb}"
        page.screenshot(path=str(SCRATCH / "qa_v2_home_light_search.png"))
        page.keyboard.press("Escape")
        page.click("#tb-light-toggle")

        # 3. Files strictly 3 installers only!
        page.goto(BASE + "/files/", wait_until="networkidle")
        page.wait_for_selector("[data-file-idx]")
        cnt = page.locator("[data-file-idx]").count()
        names = set(page.locator("[data-file-idx] h3").all_inner_texts())
        print(f"Files rendered ({cnt}): {sorted(names)}")
        assert cnt == 3 and names == {"CAT-Setup.exe", "install.ps1", "install.sh"}
        page.screenshot(path=str(SCRATCH / "qa_v2_files.png"))

        # 4. BIOS Museum check
        page.goto(BASE + "/museum/", wait_until="networkidle")
        page.click("#bios-skip-post") if page.locator("#bios-skip-post").is_visible() else None
        assert page.locator(".bios-shell").count() == 1
        page.click('[data-bios-tab="history"]')
        time.sleep(0.15)
        page.click('[data-bios-tab="shots"]')
        time.sleep(0.2)
        assert page.locator("#bios-inspector img").count() == 1
        page.screenshot(path=str(SCRATCH / "qa_v2_bios.png"))

        # 5. Arcade check
        page.goto(BASE + "/arcade/", wait_until="networkidle")
        assert page.locator("#sc-rail").count() == 1
        assert page.locator("#cx-os-dock").count() == 1

        # 6. Tablet & Mobile responsive checks
        for vw, vh, lbl in [(820, 1180, "tablet"), (375, 812, "mobile")]:
            mctx = browser.new_context(viewport={"width": vw, "height": vh})
            mp = mctx.new_page()
            for r in ("/", "/docs/", "/articles/", "/files/", "/releases/", "/museum/", "/about/", "/arcade/"):
                mp.goto(BASE + r, wait_until="networkidle")
                assert not mp.evaluate("document.documentElement.scrollWidth > window.innerWidth"), f"{lbl} overflow on {r}"
            if lbl == "mobile":
                mp.goto(BASE + "/", wait_until="networkidle")
                time.sleep(0.25)
                mp.screenshot(path=str(SCRATCH / "qa_v2_mobile.png"))
            mctx.close()

        browser.close()

    print("PAGE_ERRORS:", errors)
    print("CONSOLE_ERRORS:", console_errs)
    print("BAD_HTTP:", bad_http)
    if errors or console_errs or bad_http:
        sys.exit(1)
    print("ALL CATX V2 QA CHECKS PASSED!")


if __name__ == "__main__":
    main()
