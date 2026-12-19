import os
import pathlib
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

BASE = "http://127.0.0.1:18766"


def run_server():
    uvicorn.run(app, host="127.0.0.1", port=18766, log_level="warning")


def main():
    t = threading.Thread(target=run_server, daemon=True)
    t.start()
    time.sleep(1.2)

    errors = []
    console_errs = []
    bad_http = []

    with sync_playwright() as p:
        pw_chrome = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright" / "chromium-1234" / "chrome-win64" / "chrome.exe"
        browser = p.chromium.launch(executable_path=str(pw_chrome), headless=True) if pw_chrome.exists() else p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"{page.url}: {e}"))
        page.on("console", lambda m: console_errs.append(f"{page.url}: {m.text}") if m.type == "error" and "/nonexistent-" not in page.url else None)
        page.on("response", lambda r: bad_http.append(f"{r.status} {r.url}") if r.status >= 400 and "/nonexistent-" not in r.url else None)

        # 1. Crawl all sitemap routes + verify loads & zero overflow
        with urllib.request.urlopen(f"{BASE}/sitemap.xml", timeout=10) as r:
            sm = r.read().decode("utf-8")
        import re
        loc_paths = [u.replace("https://catx.vercel.app", "") for u in re.findall(r"<loc>([^<]+)</loc>", sm)]
        print(f"Checking {len(loc_paths)} sitemap URLs...")
        internal_links = set()
        for path in loc_paths:
            resp = page.goto(BASE + path, wait_until="networkidle")
            assert resp.status == 200, f"Sitemap route {path} -> {resp.status}"
            ov = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            assert not ov, f"Desktop horizontal overflow on {path}"
            hrefs = page.evaluate("[...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href'))")
            for h in hrefs:
                if h and h.startswith("/") and not h.startswith("//"):
                    internal_links.add(h.split("#")[0])

        print(f"Crawling {len(internal_links)} unique internal href targets...")
        for h in sorted(internal_links):
            with urllib.request.urlopen(BASE + h, timeout=10) as r:
                assert r.status == 200, f"Broken internal link {h}"

        # 2. Check 404 route
        r404 = page.goto(BASE + "/nonexistent-route-check-404", wait_until="load")
        assert r404.status == 404
        assert "404" in page.content()

        # 3. Interactive Simulated Terminal on /
        page.goto(BASE + "/", wait_until="networkidle")
        page.screenshot(path=str(SCRATCH / "qa_home_dark.png"))
        term_inp = page.locator("[data-cat-term] input").first
        term_inp.fill("cat --doctor")
        term_inp.press("Enter")
        time.sleep(0.1)
        out_txt = page.locator("[data-cat-term] .cx-term-out").first.inner_text()
        assert "207 provider configs" in out_txt
        assert "SIMULATED" in page.locator("[data-cat-term]").first.inner_text().upper()
        term_inp.press("ArrowUp")
        assert term_inp.input_value() == "cat --doctor"

        # 4. Light & Dark Theme Switching
        page.click("#tb-light-toggle")
        time.sleep(0.15)
        assert page.evaluate("document.documentElement.dataset.theme") == "day"
        page.screenshot(path=str(SCRATCH / "qa_home_light.png"))
        page.click("#tb-light-toggle")
        assert page.evaluate("document.documentElement.dataset.theme") == "tokyo"

        # 5. Universal Search (Ctrl+K)
        page.keyboard.press("Control+k")
        time.sleep(0.25)
        assert page.locator("#catx-search-modal.open").count() == 1
        sr_in = page.locator("#cx-sr-in")
        sr_in.fill("mcp")
        time.sleep(0.2)
        assert page.locator("#cx-sr-res .cx-sr-item").count() >= 1
        assert page.locator("#cx-sr-res mark").count() >= 1
        sr_in.fill("zzz_no_match_zzz_999")
        time.sleep(0.15)
        assert "No matching entries found" in page.locator("#cx-sr-res").inner_text()
        page.keyboard.press("Escape")
        assert page.locator("#catx-search-modal.open").count() == 0

        # 6. Architecture Explorer on /docs/architecture/
        page.goto(BASE + "/docs/architecture/", wait_until="networkidle")
        for layer in ("core", "agents", "providers", "safety", "science", "tools", "ext", "dist"):
            page.click(f'.cx-arch-node[data-layer="{layer}"]')
            time.sleep(0.08)
            assert len(page.locator(".cx-arch-detail").inner_text()) > 30
        page.screenshot(path=str(SCRATCH / "qa_docs.png"))

        # 7. Article Reader features on /articles/from-scientific-calculator-to-coding-agent/
        page.goto(BASE + "/articles/from-scientific-calculator-to-coding-agent/", wait_until="networkidle")
        assert page.locator("#cx-toc-links a").count() >= 2
        assert page.locator(".cx-copy-btn").count() >= 1
        page.screenshot(path=str(SCRATCH / "qa_article.png"))

        # 8. Files Library & Smart File Preview (/files/)
        page.goto(BASE + "/files/", wait_until="networkidle")
        page.wait_for_selector("[data-file-idx]")
        total_files = page.locator("[data-file-idx]").count()
        print(f"Files Library rendered {total_files} verified files")
        assert total_files >= 30
        # Test PNG preview
        page.fill("#cx-files-q", "bloch_sphere.png")
        time.sleep(0.15)
        page.click("[data-pv]")
        time.sleep(0.25)
        assert page.locator("#cx-pv-stage img").count() == 1
        page.click("#cx-pv-close")
        # Test Markdown preview
        page.fill("#cx-files-q", "ARCHITECTURE_REVIEW_v0.7.4.md")
        time.sleep(0.15)
        page.click("[data-pv]")
        time.sleep(0.3)
        assert "CCT Architecture Review" in page.locator("#cx-pv-stage").inner_text()
        page.click("#cx-pv-close")
        # Test Binary fallback preview
        page.fill("#cx-files-q", "CAT-Setup.exe")
        time.sleep(0.15)
        page.click("[data-pv]")
        time.sleep(0.2)
        assert "Get-FileHash CAT-Setup.exe" in page.locator("#cx-pv-stage").inner_text()
        page.click("#cx-pv-close")
        page.fill("#cx-files-q", "")
        time.sleep(0.15)
        page.screenshot(path=str(SCRATCH / "qa_files.png"))

        # 9. Museum + Releases + About
        page.goto(BASE + "/museum/", wait_until="networkidle")
        page.screenshot(path=str(SCRATCH / "qa_museum.png"))
        page.goto(BASE + "/releases/", wait_until="networkidle")
        assert "FINAL RELEASE" in page.locator("main").inner_text()
        page.goto(BASE + "/about/", wait_until="networkidle")
        assert "Kazi Zillani" in page.locator("main").inner_text()

        # 10. Dedicated Arcade (/arcade/) all 4 tabs
        page.goto(BASE + "/arcade/#runner", wait_until="networkidle")
        page.click("#r-start")
        time.sleep(0.15)
        page.keyboard.press("ArrowLeft")
        page.click('button[data-game="stack"]')
        page.click("#s-start")
        time.sleep(0.95)
        page.keyboard.press("Space")
        time.sleep(0.15)
        assert int(page.locator("#s-score").inner_text()) >= 1
        page.click('button[data-game="match"]')
        page.locator("#m-grid .card").nth(0).click()
        page.locator("#m-grid .card").nth(1).click()
        assert int(page.locator("#m-score").inner_text()) == 1
        page.click('button[data-game="vault"]')
        page.click("#v-unlock-btn")
        assert int(page.locator("#egg-cnt").inner_text()) >= 8
        page.click('[data-vgame="bohr"]')
        time.sleep(0.2)
        page.screenshot(path=str(SCRATCH / "qa_arcade_vault.png"))

        # 11. Tablet (820x1180) & Mobile (375x812) responsive checks + Mobile Drawer
        for vw, vh, label in [(820, 1180, "tablet"), (375, 812, "mobile")]:
            mctx = browser.new_context(viewport={"width": vw, "height": vh})
            mp = mctx.new_page()
            mp.on("pageerror", lambda e: errors.append(f"{label}-pageerror: {e}"))
            for route in ("/", "/docs/", "/docs/installation/", "/articles/", "/files/", "/releases/", "/museum/", "/about/", "/arcade/"):
                mp.goto(BASE + route, wait_until="networkidle")
                ov = mp.evaluate("document.documentElement.scrollWidth > window.innerWidth")
                assert not ov, f"{label} overflow on {route}"
            if label == "mobile":
                mp.goto(BASE + "/", wait_until="networkidle")
                mp.click("#cx-mob-nav-btn")
                assert mp.locator("#cx-main-nav.open").count() == 1
                mp.screenshot(path=str(SCRATCH / "qa_mobile.png"))
            mctx.close()

        browser.close()

    print("PAGE_ERRORS:", errors)
    print("CONSOLE_ERRORS:", console_errs)
    print("BAD_HTTP:", bad_http)
    if errors or console_errs or bad_http:
        sys.exit(1)
    print("ALL FULL CATX QA CHECKS PASSED!")


if __name__ == "__main__":
    main()
