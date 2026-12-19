import os, pathlib, sys, threading, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import uvicorn
from api.index import app
from playwright.sync_api import sync_playwright

threading.Thread(target=lambda: uvicorn.run(app, host="127.0.0.1", port=18771, log_level="error"), daemon=True).start()
time.sleep(1.1)
pw_chrome = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright" / "chromium-1234" / "chrome-win64" / "chrome.exe"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=str(pw_chrome), headless=True)
    pg = b.new_page(viewport={"width": 375, "height": 812})
    pg.goto("http://127.0.0.1:18771/", wait_until="networkidle")
    res = pg.evaluate("""() => ({
      sw: document.documentElement.scrollWidth,
      iw: window.innerWidth,
      bad: [...document.querySelectorAll('*')].filter(e => {
        const r = e.getBoundingClientRect();
        return r.width > 0 && r.right > 376 && !e.closest('.cx-ticker-track') && !e.closest('#cx-chase-lane');
      }).slice(0, 20).map(e => ({tag: e.tagName, id: e.id, cls: String(e.className).slice(0, 40), right: Math.round(e.getBoundingClientRect().right), w: Math.round(e.getBoundingClientRect().width)}))
    })""")
    print(res)
    b.close()
