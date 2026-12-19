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


def fetch_status(url: str) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "CATX-Live-QA/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read().decode("utf-8", errors="ignore")
            return r.status, body
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="ignore")


def main():
    # Wait up to 120s for Vercel rollout of updated .vercelignore (/docs/ & /hub/media/)
    deadline = time.time() + 120
    while time.time() < deadline:
        c_manifest, body = fetch_status(f"{BASE}/hub/files-manifest.json")
        c_docs, _ = fetch_status(f"{BASE}/docs/architecture/")
        c_media, _ = fetch_status(f"{BASE}/hub/media/assets/readme/hero.svg")
        if c_manifest == 200 and '"CAT-Setup.exe"' in body and c_docs == 200 and c_media == 200:
            print("Live Vercel build reflects full CATX v1.0.0 hub (/docs/ + /hub/media/)!")
            break
        print(f"Waiting for Vercel rollout (docs={c_docs}, media={c_media})...")
        time.sleep(6)
    else:
        print("Timed out waiting for live Vercel build to serve /docs/ and /hub/media/")
        sys.exit(2)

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

        # 1. Check feeds, robots, sitemap & every sitemap URL live
        for meta_path in ("/robots.txt", "/sitemap.xml", "/feed.xml", "/atom.xml", "/hub/search-index.json", "/hub/files-manifest.json"):
            c, _ = fetch_status(BASE + meta_path)
            assert c == 200, f"Meta route {meta_path} -> {c}"

        _, sm = fetch_status(f"{BASE}/sitemap.xml")
        loc_paths = [u.replace(BASE, "") for u in re.findall(r"<loc>([^<]+)</loc>", sm)]
        print(f"Checking {len(loc_paths)} live sitemap URLs...")
        import json
        _, mf_txt = fetch_status(f"{BASE}/hub/files-manifest.json")
        mf = json.loads(mf_txt)
        hub_paths = [f["previewUrl"] for f in mf if (f.get("previewUrl") or "").startswith("/")]
        print(f"Checking {len(hub_paths)} live hosted previewUrl assets from files-manifest...")
        for hp in hub_paths:
            hc, _ = fetch_status(BASE + hp)
            assert hc == 200, f"Hosted file {hp} -> {hc}"
        dl_urls = [f["downloadUrl"] for f in mf if f.get("downloadUrl")]
        print(f"Checking {len(dl_urls)} external downloadUrl targets...", flush=True)
        import subprocess
        for du in dl_urls:
            res = subprocess.run(
                ["curl.exe", "-4", "-sIL", "--retry", "2", "--retry-delay", "1", "-o", os.devnull, "-w", "%{http_code}", "--max-time", "20", du],
                capture_output=True, text=True
            )
            code_str = (res.stdout or "").strip()
            assert code_str.isdigit() and 200 <= int(code_str) < 400, f"Download URL {du} -> {code_str} (rc={res.returncode})"
        internal_links = set()
        for path in loc_paths:
            resp = page.goto(BASE + path, wait_until="networkidle")
            assert resp.status == 200, f"Live sitemap route {path} -> {resp.status}"
            ov = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            assert not ov, f"Live desktop horizontal overflow on {path}"
            hrefs = page.evaluate("[...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href'))")
            for h in hrefs:
                if h and h.startswith("/") and not h.startswith("//"):
                    internal_links.add(h.split("#")[0])

        print(f"Verifying {len(internal_links)} live internal links...")
        for h in sorted(internal_links):
            c, _ = fetch_status(BASE + h)
            assert c == 200, f"Broken live link {h} -> {c}"

        # 2. Check live 404
        r404 = page.goto(BASE + "/nonexistent-route-check-404", wait_until="load")
        assert r404.status == 404, f"Expected 404, got {r404.status}"

        # 3. Live Hero, Terminal & Light/Dark Toggle on /
        page.goto(BASE + "/", wait_until="networkidle")
        page.screenshot(path=str(SCRATCH / "live_qa_home.png"))
        term_inp = page.locator("[data-cat-term] input").first
        term_inp.fill("cat --doctor")
        term_inp.press("Enter")
        time.sleep(0.1)
        assert "207 provider configs" in page.locator("[data-cat-term] .cx-term-out").first.inner_text()
        page.click("#tb-light-toggle")
        assert page.evaluate("document.documentElement.dataset.theme") == "day"
        page.click("#tb-light-toggle")

        # 4. Live Ctrl+K Search
        page.keyboard.press("Control+k")
        time.sleep(0.2)
        page.fill("#cx-sr-in", "mcp")
        time.sleep(0.2)
        assert page.locator("#cx-sr-res .cx-sr-item").count() >= 1
        page.keyboard.press("Escape")

        # 5. Live Architecture Explorer & Files Smart Preview
        page.goto(BASE + "/docs/architecture/", wait_until="networkidle")
        page.click('.cx-arch-node[data-layer="agents"]')
        assert "Six Specialized Kitties" in page.locator(".cx-arch-detail").inner_text()

        page.goto(BASE + "/files/", wait_until="networkidle")
        page.wait_for_selector("[data-file-idx]")
        assert page.locator("[data-file-idx]").count() >= 30
        page.screenshot(path=str(SCRATCH / "live_qa_files.png"))
        page.fill("#cx-files-q", "bloch_sphere.png")
        time.sleep(0.15)
        page.click("[data-pv]")
        time.sleep(0.3)
        assert page.locator("#cx-pv-stage img").count() == 1
        page.click("#cx-pv-close")

        # 6. Live Dedicated Arcade (/arcade/)
        page.goto(BASE + "/arcade/#runner", wait_until="networkidle")
        page.click("#r-start")
        page.click('button[data-game="vault"]')
        page.click("#v-unlock-btn")
        assert int(page.locator("#egg-cnt").inner_text()) >= 8
        page.screenshot(path=str(SCRATCH / "live_qa_arcade.png"))

        # 7. Live Mobile 375x812 check across primary hubs & /files/
        mctx = browser.new_context(viewport={"width": 375, "height": 812})
        mp = mctx.new_page()
        mp.on("pageerror", lambda e: errors.append(f"live-mobile-pageerror: {e}"))
        for route in ("/", "/docs/", "/docs/installation/", "/articles/", "/files/", "/releases/", "/museum/", "/about/", "/arcade/"):
            mp.goto(BASE + route, wait_until="networkidle")
            ov = mp.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            assert not ov, f"Live mobile overflow on {route}"
            if route == "/files/":
                mp.screenshot(path=str(SCRATCH / "live_qa_mobile.png"))
        mctx.close()

        browser.close()

    print("LIVE_PAGE_ERRORS:", errors)
    print("LIVE_CONSOLE_ERRORS:", console_errs)
    print("LIVE_BAD_HTTP:", bad_http)
    if errors or console_errs or bad_http:
        sys.exit(1)
    print("ALL LIVE VERCEL CATX QA CHECKS PASSED!")


if __name__ == "__main__":
    main()
