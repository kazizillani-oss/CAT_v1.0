#!/usr/bin/env python3
"""The big 3D MIT licence badge (animated WebP).

    pip install playwright pillow && playwright install chromium
    python assets/readme/build_mit.py
"""
import io
import math
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
FRAMES, FRAME_MS, W, H = 56, 90, 1100, 440

RIGHTS = ["Use", "Copy", "Modify", "Merge", "Publish", "Distribute", "Sublicense", "Sell"]
PAGE = """<!doctype html><meta charset="utf-8"><style>
html,body{margin:0;background:transparent;font-family:'JetBrains Mono','DejaVu Sans Mono',monospace;font-weight:800}
.stage{width:1100px;height:440px;position:relative;perspective:1500px}
.coin{position:absolute;left:45px;top:65px;width:300px;height:300px;transform-style:preserve-3d}
.coin div{position:absolute;inset:0;border-radius:50%}
.coin .face{display:flex;flex-direction:column;align-items:center;justify-content:center;backface-visibility:hidden;
  background:radial-gradient(circle at 32% 26%,#ffe3ae,#e69646 58%,#a8641f);box-shadow:inset 0 0 0 10px #f7c179,inset 0 0 0 18px #8c551c;color:#1b1208}
.face b{font-size:92px;line-height:1;text-shadow:0 2px 0 #ffe3ae,0 5px 0 rgba(92,56,18,.45)}
.face small{font-size:21px;letter-spacing:5px;margin-top:10px}
.plate{position:absolute;left:400px;top:50px;width:640px;height:330px;transform-style:preserve-3d}
.plate>div{position:absolute;inset:0;border-radius:18px}
.front{background:#252839;border:3px solid;border-color:#c6cdf0 #8c551c #8c551c #c6cdf0;box-sizing:border-box;padding:26px 30px;color:#e8e9f5;overflow:hidden}
h1{margin:0;font-size:46px;color:#e0af68;text-shadow:0 3px 0 #8c551c,0 6px 0 #5c3812}
p{margin:14px 0 0;font-size:17px;color:#8a8fb5}
.chips{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:20px}
.chips span{font-size:16px;text-align:center;padding:10px 0;background:#1e1e24;border:2px solid #4a4b5a;box-shadow:4px 5px 0 #101017}
.chips span.on{background:#8be08b;border-color:#c9f5c9;color:#1b1208}
.note{margin-top:24px;font-size:15px;color:#e8e9f5}
.shine{position:absolute;top:-40px;width:110px;height:420px;transform:skewX(-22deg);background:linear-gradient(90deg,transparent,rgba(255,235,200,.14),transparent)}
.spark{position:absolute;width:10px;height:10px;background:#f7c179}
</style><div class="stage"><div class="coin" id="coin"></div>
<div class="plate" id="plate"><div class="front"><h1>MIT LICENSE</h1><p>Free and open source. You may:</p>
<div class="chips">CHIPS</div><div class="note">Keep the copyright and permission notice.<br>Provided "as is", without warranty.</div>
<div class="shine" id="shine"></div></div></div><div id="sparks"></div></div>
<script>
const coin = document.getElementById('coin'), plate = document.getElementById('plate');
for (let z = -18; z <= 18; z += 2) {
  const d = document.createElement('div');
  d.style.cssText = `transform:translateZ(${z}px);background:${z % 4 ? '#8c551c' : '#c07a30'}`; coin.appendChild(d);
}
for (const [z, r] of [[20, 0], [-20, 180]]) {
  const f = document.createElement('div'); f.className = 'face';
  f.style.transform = `translateZ(${z}px) rotateY(${r}deg)`;
  f.innerHTML = '<b>MIT</b><small>LICENSED</small>'; coin.appendChild(f);
}
for (let i = 14; i > 0; i--) {
  const d = document.createElement('div');
  d.style.cssText = `transform:translateZ(${-i * 2}px);background:${i > 11 ? '#e69646' : i > 8 ? '#8c551c' : '#141520'}`;
  plate.insertBefore(d, plate.firstChild);
}
for (let i = 0; i < 10; i++) { const s = document.createElement('div'); s.className = 'spark'; document.getElementById('sparks').appendChild(s); }
window.frame = k => {
  const t = 2 * Math.PI * k;
  coin.style.transform = `translateY(${10 * Math.sin(2 * t)}px) rotateX(${8 * Math.cos(t)}deg) rotateY(${360 * k}deg)`;
  plate.style.transform = `translateY(${-6 * Math.sin(t)}px) rotateY(${-9 + 6 * Math.sin(t)}deg) rotateX(${3 * Math.cos(t)}deg)`;
  document.getElementById('shine').style.left = (-200 + k * 1100) + 'px';
  document.querySelectorAll('.chips span').forEach((c, i) => c.classList.toggle('on', Math.floor(k * 8) === i));
  document.querySelectorAll('.spark').forEach((s, i) => {
    const a = t + i * 0.628, x = 195 + 182 * Math.cos(a), y = 215 + 182 * Math.sin(a);
    s.style.left = x + 'px'; s.style.top = y + 'px';
    s.style.opacity = 0.25 + 0.75 * Math.abs(Math.sin(t * 3 + i));
    s.style.transform = `rotate(45deg) scale(${0.5 + (i % 3) * 0.3})`;
  });
};
</script>""".replace("CHIPS", "".join(f"<span>{r}</span>" for r in RIGHTS))


def main():
    frames = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H})
        page.set_content(PAGE)
        for i in range(FRAMES):
            page.evaluate("k => window.frame(k)", i / FRAMES)
            frames.append(Image.open(io.BytesIO(page.screenshot(omit_background=True))).convert("RGBA"))
        browser.close()
    out = HERE / "mit-3d.webp"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=FRAME_MS, loop=0, quality=80, method=4)
    print(out.name, f"{out.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
