import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRATCH = ROOT / "scratch"
BASE = "https://catx.vercel.app"


def fetch(url: str) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "CATX-Live-V2-QA/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read().decode("utf-8", errors="ignore")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="ignore")


def main():
    deadline = time.time() + 150
    while time.time() < deadline:
        c_os, _ = fetch(f"{BASE}/hub/catx-os.js")
        c_mf, body = fetch(f"{BASE}/hub/files-manifest.json")
        c_img, _ = fetch(f"{BASE}/hub/img/simulations/bloch_sphere.png")
        try:
            mf = json.loads(body) if c_mf == 200 else []
        except Exception:
            mf = []
        if c_os == 200 and c_img == 200 and isinstance(mf, list) and len(mf) == 3:
            print("Live Vercel build reflects CATX v1.0.0 V2 Retro-OS hub!")
            break
        print(f"Waiting for Vercel rollout (catx-os={c_os}, img={c_img}, files={len(mf)})...")
        time.sleep(6)
    else:
        print("Timed out waiting for Vercel rollout")
        sys.exit(2)

    errors, console_errs, bad_http = [], [], []
    with sync_playwright() as p:
        pw_chrome = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright" / "chromium-1234" / "chrome-win64" / "chrome.exe"
        browser = p.chromium.launch(executable_path=str(pw_chrome), headless=True) if pw_chrome.exists() else p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"{page.url}: {e}"))
        page.on("console", lambda m: console_errs.append(f"{page.url}: {m.text}") if m.type == "error" and "/nonexistent-" not in page.url else None)
        page.on("response", lambda r: bad_http.append(f"{r.status} {r.url}") if r.status >= 400 and "/nonexistent-" not in r.url else None)

        # Verify all 32 sitemap URLs
        _, sm = fetch(f"{BASE}/sitemap.xml")
        loc_paths = [u.replace(BASE, "") for u in re.findall(r"<loc>([^<]+)</loc>", sm)]
        print(f"Checking {len(loc_paths)} live sitemap URLs...")
        for path in loc_paths:
            resp = page.goto(BASE + path, wait_until="networkidle")
            assert resp.status == 200, f"{path} -> {resp.status}"
            assert not page.evaluate("document.documentElement.scrollWidth > window.innerWidth"), f"Desktop overflow on {path}"

        # Home features
        page.goto(BASE + "/", wait_until="networkidle")
        assert page.locator("#sc-rail").count() == 1
        assert page.locator("#cat-cursor-fx").count() == 1
        assert page.locator("#cx-os-dock").count() == 1
        assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--cur-auto').trim()").startswith("url(")
        assert len(page.locator("#hero-ascii-pre").inner_text().strip()) > 100
        page.screenshot(path=str(SCRATCH / "live_v2_home.png"))

        # Search modal tabs unclipped live
        page.keyboard.press("Control+k")
        time.sleep(0.2)
        tabs = page.locator("#cx-sr-tabs .cx-modal-tab")
        assert tabs.count() == 7
        for i in range(tabs.count()):
            bb = tabs.nth(i).bounding_box()
            assert bb and bb["height"] >= 24, f"Live search tab {i} clipped: {bb}"
        page.keyboard.press("Escape")

        # Floating OS shell cat.cli check
        page.click('[data-open-fw="fw-term"]')
        page.fill("#fw-term-in", "cat curl cat.cli/feed.xml")
        page.press("#fw-term-in", "Enter")
        assert "https://catx.vercel.app/feed.xml" in page.locator("#fw-term-out").inner_text()
        page.click('#fw-term [data-fw-act="close"]')

        # Files strictly 3 installers
        page.goto(BASE + "/files/", wait_until="networkidle")
        page.wait_for_selector("[data-file-idx]")
        names = set(page.locator("[data-file-idx] h3").all_inner_texts())
        assert names == {"CAT-Setup.exe", "install.ps1", "install.sh"}, f"Unexpected live files: {names}"
        for rel in ("install.ps1", "install.sh"):
            c, _ = fetch(f"{BASE}/hub/media/{rel}")
            assert c == 200, f"/hub/media/{rel} -> {c}"

        # BIOS Museum live
        page.goto(BASE + "/museum/", wait_until="networkidle")
        if page.locator("#bios-skip-post").is_visible():
            page.click("#bios-skip-post")
        assert page.locator(".bios-shell").count() == 1
        page.click('[data-bios-tab="shots"]')
        time.sleep(0.2)
        assert page.locator("#bios-inspector img").count() == 1
        page.screenshot(path=str(SCRATCH / "live_v2_bios.png"))

        # Mobile 375px check
        mctx = browser.new_context(viewport={"width": 375, "height": 812})
        mp = mctx.new_page()
        for r in ("/", "/docs/", "/articles/", "/files/", "/releases/", "/museum/", "/about/", "/arcade/"):
            mp.goto(BASE + r, wait_until="networkidle")
            assert not mp.evaluate("document.documentElement.scrollWidth > window.innerWidth"), f"Live mobile overflow on {r}"
        mctx.close()
        browser.close()

    print("LIVE_PAGE_ERRORS:", errors)
    print("LIVE_CONSOLE_ERRORS:", console_errs)
    print("LIVE_BAD_HTTP:", bad_http)
    if errors or console_errs or bad_http:
        sys.exit(1)
    print("ALL LIVE V2 VERCEL CATX QA CHECKS PASSED!")


if __name__ == "__main__":
    main()
