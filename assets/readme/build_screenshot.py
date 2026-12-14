#!/usr/bin/env python3
"""Turn screenshot.png into the floating 3D macOS-window animation.

    pip install playwright pillow && playwright install chromium
    python assets/readme/build_screenshot.py
"""
import base64
import io
import math
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
FRAMES, FRAME_MS = 60, 90
WIDTH, HEIGHT = 1200, 800

shot = base64.b64encode((HERE / "screenshot.png").read_bytes()).decode()

PAGE = f"""<!doctype html><meta charset="utf-8"><style>
html,body{{margin:0;background:transparent}}
.stage{{width:{WIDTH}px;height:{HEIGHT}px;perspective:2000px;display:flex;align-items:center;justify-content:center}}
.win{{width:1030px;position:relative;transform-style:preserve-3d}}
.slab{{position:absolute;inset:0;border-radius:16px}}
.face{{position:relative;border-radius:16px;overflow:hidden;background:#1e1e24;border:1px solid #5a5e80}}
.bar{{height:42px;background:linear-gradient(#33364d,#252839);display:flex;align-items:center;padding:0 18px;gap:10px;
      border-bottom:1px solid #12121a;font:600 14px 'JetBrains Mono','DejaVu Sans Mono',monospace;color:#8a8fb5}}
.dot{{width:14px;height:14px;border-radius:50%}}
.title{{position:absolute;left:0;right:0;text-align:center}}
img{{display:block;width:100%}}
.shine{{position:absolute;top:-20%;height:140%;width:180px;transform:skewX(-20deg);
        background:linear-gradient(90deg,transparent,rgba(255,235,200,.13),transparent)}}
.shadow{{position:absolute;left:8%;right:8%;bottom:-48px;height:34px;border-radius:50%;background:rgba(10,8,6,.45);filter:blur(18px)}}
</style><div class="stage"><div class="win" id="win">
<div class="shadow" id="shadow"></div><div id="slabs"></div>
<div class="face"><div class="bar"><span class="dot" style="background:#ff5f57"></span><span class="dot" style="background:#febc2e"></span>
<span class="dot" style="background:#28c840"></span><span class="title">&#128008; cat — CAT v1.0.0</span></div>
<img id="shot" src="data:image/png;base64,{shot}"><div class="shine" id="shine"></div></div></div></div>
<script>
for (let i = 14; i > 0; i--) {{
  const d = document.createElement('div'); d.className = 'slab';
  d.style.transform = `translateZ(${{-i * 2}}px)`;
  d.style.background = i === 14 ? '#e69646' : i > 10 ? '#8c551c' : '#171821';
  document.getElementById('slabs').appendChild(d);
}}
</script>"""


def main():
    frames = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.set_content(PAGE)
        page.wait_for_function("document.getElementById('shot').complete")
        for i in range(FRAMES):
            t = 2 * math.pi * i / FRAMES
            ry, rx, ty = 13 * math.sin(t), 6 + 2.5 * math.cos(t), 9 * math.sin(t)
            shine = -300 + (i / FRAMES) * 1900
            page.evaluate(
                "([ry,rx,ty,s])=>{document.getElementById('win').style.transform="
                "`translateY(${ty}px) rotateX(${rx}deg) rotateY(${ry}deg)`;"
                "document.getElementById('shine').style.left=s+'px'}",
                [ry, rx, ty, shine])
            png = page.screenshot(omit_background=True)
            frames.append(Image.open(io.BytesIO(png)).convert("RGBA"))
        browser.close()
    out = HERE / "screenshot-3d.webp"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=FRAME_MS, loop=0,
                   quality=80, method=4)
    print(out.name, f"{out.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
