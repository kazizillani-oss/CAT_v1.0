"""Retro pixelated BIOS error pages with fake RAM crash dumps and playable mini-games.

Three distinct CAT Browser error screens (zero external network dependencies, ultra-low RAM):
- `offline.html`:       Black & white monochrome 50s/60s/90s CRT BIOS + fake RAM crash + B&W CAT CRT Runner.
- `error_network.html`: Colorful retro pixelated BIOS + fake RAM crash + Colorful Packet Dodger.
- `error_invalid.html`: Colorful retro pixelated BIOS + fake RAM crash + Colorful Pixel Cat Catch.

All pages communicate strictly via `window.ipc.postMessage(...)` (no HTTP port, no unsafe HTML sinks).
"""

from __future__ import annotations

import html
import json
import urllib.parse

_SHARED_BASE = r"""
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 100%; height: 100%; overflow: hidden;
  font-family: "Courier New", Consolas, "Liberation Mono", ui-monospace, monospace;
  image-rendering: pixelated;
  display: flex; align-items: center; justify-content: center;
}
.scanlines {
  position: fixed; inset: 0; pointer-events: none; z-index: 40;
  background: repeating-linear-gradient(
    to bottom,
    rgba(0, 0, 0, 0) 0px,
    rgba(0, 0, 0, 0) 2px,
    rgba(0, 0, 0, 0.22) 3px,
    rgba(0, 0, 0, 0.22) 4px
  );
}
.crt-frame {
  width: min(920px, 94vw);
  max-height: 92vh;
  overflow-y: auto;
  padding: 18px 20px;
  border: 4px solid var(--fg);
  box-shadow: 0 0 0 4px var(--bg), 0 0 0 8px var(--accent), 8px 8px 0 8px rgba(0,0,0,0.48);
  position: relative;
  z-index: 10;
}
.bios-top {
  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px;
  border-bottom: 2px dashed var(--accent);
  padding-bottom: 8px; margin-bottom: 12px;
  font-size: 12px; letter-spacing: 0.06em; text-transform: uppercase;
}
.badge {
  display: inline-block; padding: 2px 8px;
  background: var(--accent); color: var(--bg);
  font-weight: 900; letter-spacing: 0.08em;
}
.grid {
  display: grid; grid-template-columns: 1.05fr 1fr; gap: 14px; align-items: start;
}
@media (max-width: 720px) {
  .grid { grid-template-columns: 1fr; }
}
h1 {
  font-size: clamp(18px, 2.6vw, 24px);
  letter-spacing: 0.04em;
  margin-bottom: 6px;
  text-transform: uppercase;
}
.sub {
  font-size: 12px; line-height: 1.5; opacity: 0.9; margin-bottom: 10px;
  word-break: break-all;
}
.url-box {
  padding: 6px 8px; margin-bottom: 10px;
  border: 2px solid var(--accent);
  background: var(--panel);
  font-size: 11px; word-break: break-all;
}
.ram-box {
  border: 2px solid var(--fg);
  background: var(--panel);
  padding: 8px 10px;
  font-size: 10.5px; line-height: 1.45;
  white-space: pre; overflow-x: auto;
  margin-bottom: 10px;
}
.ram-label {
  font-size: 10px; opacity: 0.78; margin-bottom: 4px; text-transform: uppercase;
  letter-spacing: 0.08em;
}
.actions {
  display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px;
}
button {
  font-family: inherit; font-weight: 900; font-size: 12px;
  padding: 7px 14px; cursor: pointer; text-transform: uppercase; letter-spacing: 0.06em;
  color: var(--bg); background: var(--accent);
  border: 2px solid var(--fg);
  box-shadow: 3px 3px 0 var(--fg);
  transition: transform 80ms ease;
}
button:hover { transform: translate(-1px, -1px); }
button:active { transform: translate(2px, 2px); box-shadow: 1px 1px 0 var(--fg); }
button.alt { background: var(--bg); color: var(--fg); border-color: var(--accent); box-shadow: 3px 3px 0 var(--accent); }
.game-panel {
  border: 3px solid var(--fg);
  background: var(--panel);
  padding: 8px;
  text-align: center;
}
.game-hud {
  display: flex; justify-content: space-between; font-size: 11px; font-weight: 900;
  margin-bottom: 6px; text-transform: uppercase; letter-spacing: 0.05em;
}
canvas {
  display: block; width: 100%; height: auto;
  border: 2px solid var(--accent);
  background: var(--bg);
  touch-action: none;
  cursor: pointer;
}
.game-hint {
  font-size: 10.5px; opacity: 0.85; margin-top: 6px; letter-spacing: 0.03em;
}
.bios-foot {
  margin-top: 10px; padding-top: 6px;
  border-top: 2px dashed var(--accent);
  display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px;
  font-size: 10px; opacity: 0.78;
}
"""

_COMMON_JS_HELPERS = r"""
function sendIpc(payload) {
  try {
    if (window.ipc && typeof window.ipc.postMessage === "function") {
      window.ipc.postMessage(JSON.stringify(payload));
      return true;
    }
  } catch (_) {}
  return false;
}
function getParam(name, fallback) {
  try {
    if (window.__CAT_ERR_CTX && typeof window.__CAT_ERR_CTX[name] === "string" && window.__CAT_ERR_CTX[name].trim()) {
      return window.__CAT_ERR_CTX[name].trim();
    }
    var v = new URLSearchParams(window.location.search).get(name);
    return (v && v.trim()) ? v.trim() : fallback;
  } catch (_) {
    return fallback;
  }
}
function makeFakeRamDump(seedText, faultTag) {
  var h = 2166136261 >>> 0;
  var s = String(seedText || "cat://bios");
  for (var i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }
  function hex(n, len) {
    return (n >>> 0).toString(16).toUpperCase().padStart(len, "0");
  }
  var lines = [
    "CAT-BIOS v1.0.95  [" + faultTag + "]",
    "REG AX=" + hex(h, 4) + " BX=" + hex(h ^ 0xCAFE, 4) + " IP=" + hex((h >>> 8) & 0xFFFF, 4) + " SP=0x7FF0"
  ];
  for (var r = 0; r < 5; r++) {
    var addr = 0xC000 + r * 16;
    var row = hex(addr, 4) + ": ";
    var asc = "";
    for (var c = 0; c < 8; c++) {
      h = (Math.imul(h, 1103515245) + 12345) >>> 0;
      var b = (h >>> 16) & 0xFF;
      row += hex(b, 2) + " ";
      asc += (b >= 33 && b <= 126) ? String.fromCharCode(b) : ".";
    }
    lines.push(row + " |" + asc + "|");
  }
  lines.push("STATUS: FAKE DIAGNOSTIC DUMP — NO DATA LOST");
  return lines.join("\n");
}
"""

OFFLINE_ERROR_HTML = (
    """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CAT-BIOS // OFFLINE</title>
<style>
:root { --bg: #000000; --fg: #f5f5f5; --accent: #ffffff; --panel: #0e0e0e; }
"""
    + _SHARED_BASE
    + r"""
body { background: radial-gradient(circle at 50% 45%, #161616 0%, #000000 72%); color: var(--fg); }
.crt-frame { box-shadow: 0 0 0 3px #000, 0 0 0 6px #fff, 0 0 32px rgba(255,255,255,0.14); }
.blink { animation: catBlink 1.1s steps(2, start) infinite; }
@keyframes catBlink { to { visibility: hidden; } }
</style>
</head>
<body>
<div class="scanlines"></div>
<main class="crt-frame" role="main">
  <div class="bios-top">
    <span><span class="badge">CAT-BIOS MONO-58</span> &nbsp;1958/1969/1992 CRT TERMINAL MODE</span>
    <span id="err-code">ERR_INTERNET_DISCONNECTED</span>
  </div>
  <div class="grid">
    <section>
      <h1>NO SIGNAL // OFFLINE <span class="blink">_</span></h1>
      <p class="sub">Network carrier lost. Switch to CRT arcade standby until your uplink returns.</p>
      <div class="url-box" id="target-url">TARGET: (offline)</div>
      <div class="ram-label">Simulated BIOS RAM Crash Dump (Monochrome)</div>
      <pre class="ram-box" id="ram-dump"></pre>
      <div class="actions">
        <button type="button" id="btn-retry">↻ Retry Link</button>
        <button type="button" class="alt" id="btn-home">⌂ New Tab</button>
      </div>
    </section>
    <section class="game-panel">
      <div class="game-hud">
        <span>CAT CRT RUNNER [B&amp;W]</span>
        <span>HI <b id="hi">0</b> · SC <b id="sc">0</b></span>
      </div>
      <canvas id="game" width="380" height="210" aria-label="Black and white CAT CRT Runner mini-game"></canvas>
      <div class="game-hint">SPACE / ↑ / TAP TO JUMP · DODGE NO-NET BLOCKS</div>
    </section>
  </div>
  <div class="bios-foot">
    <span>MEM TEST: 640K OK · CRT SYNC: 60HZ MONOCHROME</span>
    <span>ZERO-TRACKING OFFLINE FALLBACK</span>
  </div>
</main>
<script>
(function () {
"""
    + _COMMON_JS_HELPERS
    + r"""
  var targetUrl = getParam("url", "");
  var errCode = getParam("code", "ERR_INTERNET_DISCONNECTED");
  document.getElementById("err-code").textContent = errCode;
  document.getElementById("target-url").textContent = "TARGET: " + (targetUrl || "(no address)");
  document.getElementById("ram-dump").textContent = makeFakeRamDump(targetUrl || errCode, errCode);

  document.getElementById("btn-retry").onclick = function () {
    if (targetUrl) {
      if (!sendIpc({cmd: "navigate", url: targetUrl})) window.location.href = targetUrl;
    } else {
      sendIpc({cmd: "reload"});
    }
  };
  document.getElementById("btn-home").onclick = function () {
    if (!sendIpc({cmd: "navigate", url: "cat://localhost/newtab.html"})) window.location.href = "cat://localhost/newtab.html";
  };

  // B&W Pixel CAT CRT Runner
  var cv = document.getElementById("game"), ctx = cv.getContext("2d");
  var GROUND = 176, catY = GROUND, vy = 0, speed = 3.2, score = 0, hi = 0;
  var obstacles = [], stars = [], dead = false, tick = 0, paused = false;
  try { hi = parseInt(localStorage.getItem("cat_off_hi") || "0", 10) || 0; } catch (_) {}
  document.getElementById("hi").textContent = String(hi);
  for (var i = 0; i < 20; i++) stars.push({x: (i * 29) % 380, y: 18 + (i * 17) % 100});

  function resetGame() {
    catY = GROUND; vy = 0; speed = 3.2; score = 0; obstacles = []; dead = false; tick = 0;
    document.getElementById("sc").textContent = "0";
  }
  function jump() {
    if (dead) { resetGame(); return; }
    if (catY >= GROUND - 1) vy = -10.8;
  }
  window.addEventListener("keydown", function (e) {
    if (e.code === "Space" || e.code === "ArrowUp" || e.code === "KeyW") { e.preventDefault(); jump(); }
  });
  cv.addEventListener("pointerdown", jump);

  function drawPixelCat(x, y, leg) {
    ctx.fillStyle = "#ffffff";
    // Ears
    ctx.fillRect(x + 2, y - 30, 4, 5);
    ctx.fillRect(x + 14, y - 30, 4, 5);
    // Head + body
    ctx.fillRect(x + 2, y - 25, 16, 12);
    ctx.fillRect(x, y - 14, 22, 10);
    // Tail
    ctx.fillRect(x - 6, y - 18 - (leg ? 2 : 0), 6, 4);
    // Eyes
    ctx.fillStyle = "#000000";
    ctx.fillRect(x + 6, y - 21, 3, 3);
    ctx.fillRect(x + 13, y - 21, 3, 3);
    // Legs
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(x + 2, y - 4, 4, leg ? 4 : 2);
    ctx.fillRect(x + 14, y - 4, 4, leg ? 2 : 4);
  }

  function frame() {
    if (!paused) {
      tick++;
      ctx.fillStyle = "#000000";
      ctx.fillRect(0, 0, cv.width, cv.height);
      // Stars
      ctx.fillStyle = "#7a7a7a";
      for (var i = 0; i < stars.length; i++) {
        stars[i].x -= speed * 0.25;
        if (stars[i].x < 0) stars[i].x = cv.width;
        ctx.fillRect(Math.floor(stars[i].x), stars[i].y, 2, 2);
      }
      // Dashed ground
      ctx.fillStyle = "#ffffff";
      for (var gx = -(tick * Math.floor(speed)) % 24; gx < cv.width; gx += 24) {
        ctx.fillRect(gx, GROUND, 14, 3);
      }
      if (!dead) {
        vy += 0.62; catY += vy;
        if (catY > GROUND) { catY = GROUND; vy = 0; }
        if (tick % 65 === 0 || (obstacles.length === 0 && tick > 25)) {
          var tall = (tick % 130 === 0);
          obstacles.push({x: cv.width + 10, w: tall ? 18 : 14, h: tall ? 30 : 20, label: tall ? "EOF" : "OFF"});
        }
        speed = Math.min(7.2, 3.2 + score * 0.015);
        for (var j = obstacles.length - 1; j >= 0; j--) {
          var o = obstacles[j];
          o.x -= speed;
          ctx.fillStyle = "#ffffff";
          ctx.fillRect(o.x, GROUND - o.h, o.w, o.h);
          ctx.fillStyle = "#000000";
          ctx.font = "bold 8px monospace";
          ctx.fillText("!", o.x + 6, GROUND - o.h + 11);
          if (o.x < 68 && o.x + o.w > 48 && catY > GROUND - o.h + 4) {
            dead = true;
            if (score > hi) { hi = score; try { localStorage.setItem("cat_off_hi", String(hi)); } catch (_) {} }
            document.getElementById("hi").textContent = String(hi);
          }
          if (o.x + o.w < 0) obstacles.splice(j, 1);
        }
        if (tick % 5 === 0) {
          score++;
          document.getElementById("sc").textContent = String(score);
        }
      } else {
        for (var k = 0; k < obstacles.length; k++) {
          var ob = obstacles[k];
          ctx.fillStyle = "#cfcfcf";
          ctx.fillRect(ob.x, GROUND - ob.h, ob.w, ob.h);
        }
        ctx.fillStyle = "#ffffff";
        ctx.font = "bold 16px monospace";
        ctx.fillText("SIGNAL LOST — TAP / SPACE", 68, 92);
      }
      drawPixelCat(48, Math.floor(catY), Math.floor(tick / 6) % 2 === 0);
    }
    requestAnimationFrame(frame);
  }
  document.addEventListener("visibilitychange", function () { paused = document.hidden; });
  requestAnimationFrame(frame);
})();
</script>
</body>
</html>
"""
)

NETWORK_ERROR_HTML = (
    """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CAT-BIOS // NETWORK TRAFFIC ERROR</title>
<style>
:root { --bg: #080b18; --fg: #f8fafc; --accent: #22d3ee; --panel: #10172b; }
"""
    + _SHARED_BASE
    + r"""
body {
  background:
    radial-gradient(circle at 18% 20%, rgba(236,72,153,0.22), transparent 40%),
    radial-gradient(circle at 82% 80%, rgba(34,211,238,0.24), transparent 42%),
    #080b18;
  color: var(--fg);
}
.crt-frame { border-color: #f472b6; box-shadow: 0 0 0 4px #080b18, 0 0 0 8px #22d3ee, 0 0 36px rgba(34,211,238,0.22); }
.badge { background: linear-gradient(90deg, #f472b6, #facc15); color: #080b18; }
h1 { color: #facc15; text-shadow: 2px 2px 0 #ec4899; }
.ram-box { border-color: #34d399; color: #a7f3d0; }
</style>
</head>
<body>
<div class="scanlines"></div>
<main class="crt-frame" role="main">
  <div class="bios-top">
    <span><span class="badge">CAT-BIOS VGA-COLOR</span> &nbsp;PACKET TRAFFIC FAULT MONITOR</span>
    <span id="err-code" style="color:#f472b6;font-weight:900;">ERR_CONNECTION_TIMED_OUT</span>
  </div>
  <div class="grid">
    <section>
      <h1>TRAFFIC JAM // PACKET FAULT</h1>
      <p class="sub">The remote host timed out, reset, or dropped traffic. Dodge congestion packets while retrying.</p>
      <div class="url-box" id="target-url">TARGET: (network error)</div>
      <div class="ram-label" style="color:#facc15;">Simulated BIOS RAM Crash Dump (Color VGA)</div>
      <pre class="ram-box" id="ram-dump"></pre>
      <div class="actions">
        <button type="button" id="btn-retry">↻ Retry Route</button>
        <button type="button" class="alt" id="btn-home">⌂ New Tab</button>
      </div>
    </section>
    <section class="game-panel" style="border-color:#facc15;">
      <div class="game-hud" style="color:#22d3ee;">
        <span>PACKET DODGER [COLOR]</span>
        <span>HI <b id="hi">0</b> · SC <b id="sc">0</b></span>
      </div>
      <canvas id="game" width="380" height="210" aria-label="Colorful Packet Dodger mini-game"></canvas>
      <div class="game-hint">←/→ · A/D · DRAG TO STEER · COLLECT CYAN ACKS</div>
    </section>
  </div>
  <div class="bios-foot" style="color:#93c5fd;">
    <span>BIOS NET-STACK: 256-COLOR PIXEL MODE</span>
    <span>RETRY SAFE · LOW-RAM CANVAS ENGINE</span>
  </div>
</main>
<script>
(function () {
"""
    + _COMMON_JS_HELPERS
    + r"""
  var targetUrl = getParam("url", "");
  var errCode = getParam("code", "ERR_CONNECTION_TIMED_OUT");
  document.getElementById("err-code").textContent = errCode;
  document.getElementById("target-url").textContent = "TARGET: " + (targetUrl || "(no address)");
  document.getElementById("ram-dump").textContent = makeFakeRamDump(targetUrl || errCode, errCode);

  document.getElementById("btn-retry").onclick = function () {
    if (targetUrl) {
      if (!sendIpc({cmd: "navigate", url: targetUrl})) window.location.href = targetUrl;
    } else {
      sendIpc({cmd: "reload"});
    }
  };
  document.getElementById("btn-home").onclick = function () {
    if (!sendIpc({cmd: "navigate", url: "cat://localhost/newtab.html"})) window.location.href = "cat://localhost/newtab.html";
  };

  // Colorful Packet Dodger
  var cv = document.getElementById("game"), ctx = cv.getContext("2d");
  var px = 190, py = 180, keys = {}, drops = [], score = 0, hi = 0, dead = false, tick = 0, paused = false;
  try { hi = parseInt(localStorage.getItem("cat_net_hi") || "0", 10) || 0; } catch (_) {}
  document.getElementById("hi").textContent = String(hi);

  function reset() { px = 190; drops = []; score = 0; dead = false; tick = 0; document.getElementById("sc").textContent = "0"; }
  window.addEventListener("keydown", function (e) {
    keys[e.code] = true;
    if (dead && (e.code === "Space" || e.code === "Enter")) reset();
  });
  window.addEventListener("keyup", function (e) { keys[e.code] = false; });
  cv.addEventListener("pointermove", function (e) {
    var r = cv.getBoundingClientRect();
    px = Math.max(16, Math.min(cv.width - 16, ((e.clientX - r.left) / r.width) * cv.width));
  });
  cv.addEventListener("pointerdown", function () { if (dead) reset(); });

  function frame() {
    if (!paused) {
      tick++;
      ctx.fillStyle = "#080b18";
      ctx.fillRect(0, 0, cv.width, cv.height);
      // Retro neon grid
      ctx.strokeStyle = "rgba(34,211,238,0.14)";
      for (var gy = (tick * 2) % 24; gy < cv.height; gy += 24) {
        ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(cv.width, gy); ctx.stroke();
      }
      if (!dead) {
        if (keys.ArrowLeft || keys.KeyA) px -= 5.2;
        if (keys.ArrowRight || keys.KeyD) px += 5.2;
        px = Math.max(14, Math.min(cv.width - 14, px));
        if (tick % 19 === 0) {
          var good = (tick % 76 === 0);
          drops.push({x: 16 + Math.random() * (cv.width - 32), y: -12, sp: 2.3 + Math.min(4.2, score * 0.03), good: good});
        }
        for (var i = drops.length - 1; i >= 0; i--) {
          var d = drops[i];
          d.y += d.sp;
          ctx.fillStyle = d.good ? "#22d3ee" : (i % 2 ? "#fb7185" : "#f97316");
          ctx.fillRect(d.x - 8, d.y - 8, 16, 16);
          ctx.fillStyle = "#080b18";
          ctx.font = "bold 9px monospace";
          ctx.fillText(d.good ? "+" : "X", d.x - 3, d.y + 3);
          if (Math.abs(d.x - px) < 18 && Math.abs(d.y - py) < 16) {
            if (d.good) { score += 5; drops.splice(i, 1); document.getElementById("sc").textContent = String(score); }
            else {
              dead = true;
              if (score > hi) { hi = score; try { localStorage.setItem("cat_net_hi", String(hi)); } catch (_) {} }
              document.getElementById("hi").textContent = String(hi);
            }
          } else if (d.y > cv.height + 16) {
            if (!d.good) { score++; document.getElementById("sc").textContent = String(score); }
            drops.splice(i, 1);
          }
        }
      } else {
        ctx.fillStyle = "#facc15";
        ctx.font = "bold 16px monospace";
        ctx.fillText("PACKET DROP! CLICK / SPACE", 58, 102);
      }
      // Player pixel ship/cat
      ctx.fillStyle = "#34d399";
      ctx.fillRect(px - 10, py - 6, 20, 12);
      ctx.fillStyle = "#facc15";
      ctx.fillRect(px - 4, py - 12, 8, 6);
      ctx.fillStyle = "#080b18";
      ctx.fillRect(px - 6, py - 2, 4, 4);
      ctx.fillRect(px + 2, py - 2, 4, 4);
    }
    requestAnimationFrame(frame);
  }
  document.addEventListener("visibilitychange", function () { paused = document.hidden; });
  requestAnimationFrame(frame);
})();
</script>
</body>
</html>
"""
)

INVALID_URL_ERROR_HTML = (
    """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CAT-BIOS // INVALID URL</title>
<style>
:root { --bg: #110824; --fg: #fdf4ff; --accent: #facc15; --panel: #1b0f38; }
"""
    + _SHARED_BASE
    + r"""
body {
  background:
    radial-gradient(circle at 20% 25%, rgba(168,85,247,0.28), transparent 45%),
    radial-gradient(circle at 80% 70%, rgba(52,211,153,0.22), transparent 42%),
    #110824;
  color: var(--fg);
}
.crt-frame { border-color: #34d399; box-shadow: 0 0 0 4px #110824, 0 0 0 8px #a855f7, 0 0 38px rgba(168,85,247,0.28); }
.badge { background: linear-gradient(90deg, #34d399, #22d3ee); color: #110824; }
h1 { color: #34d399; text-shadow: 2px 2px 0 #7e22ce; }
.ram-box { border-color: #f472b6; color: #fde68a; }
</style>
</head>
<body>
<div class="scanlines"></div>
<main class="crt-frame" role="main">
  <div class="bios-top">
    <span><span class="badge">CAT-BIOS ARCADE-DNS</span> &nbsp;ADDRESS RESOLVER DIAGNOSTIC</span>
    <span id="err-code" style="color:#facc15;font-weight:900;">ERR_NAME_NOT_RESOLVED</span>
  </div>
  <div class="grid">
    <section>
      <h1>URL NOT FOUND // 404 BIOS</h1>
      <p class="sub">That address looks invalid or its server IP could not be resolved. Check the spelling or search instead.</p>
      <div class="url-box" id="target-url">TARGET: (invalid link)</div>
      <div class="ram-label" style="color:#34d399;">Simulated BIOS RAM Crash Dump (Color Pixel)</div>
      <pre class="ram-box" id="ram-dump"></pre>
      <div class="actions">
        <button type="button" id="btn-retry">↻ Retry URL</button>
        <button type="button" class="alt" id="btn-search">⌕ Search Web</button>
        <button type="button" class="alt" id="btn-home">⌂ New Tab</button>
      </div>
    </section>
    <section class="game-panel" style="border-color:#a855f7;">
      <div class="game-hud" style="color:#facc15;">
        <span>PIXEL CAT CATCH [COLOR]</span>
        <span>HI <b id="hi">0</b> · SC <b id="sc">0</b></span>
      </div>
      <canvas id="game" width="380" height="210" aria-label="Colorful Pixel Cat Catch mini-game"></canvas>
      <div class="game-hint">←/→ · A/D · DRAG · CATCH ★ STARS, AVOID 404</div>
    </section>
  </div>
  <div class="bios-foot" style="color:#d8b4fe;">
    <span>DNS-CHECK: FAILED · ARCADE STANDBY: ONLINE</span>
    <span>CAT BROWSER SAFE URL SHIELD</span>
  </div>
</main>
<script>
(function () {
"""
    + _COMMON_JS_HELPERS
    + r"""
  var targetUrl = getParam("url", "");
  var errCode = getParam("code", "ERR_NAME_NOT_RESOLVED");
  var engine = getParam("engine", "duckduckgo");
  document.getElementById("err-code").textContent = errCode;
  document.getElementById("target-url").textContent = "TARGET: " + (targetUrl || "(invalid link)");
  document.getElementById("ram-dump").textContent = makeFakeRamDump(targetUrl || errCode, errCode);

  document.getElementById("btn-retry").onclick = function () {
    if (targetUrl) {
      if (!sendIpc({cmd: "navigate", url: targetUrl})) window.location.href = targetUrl;
    } else {
      sendIpc({cmd: "navigate", url: "cat://localhost/newtab.html"});
    }
  };
  document.getElementById("btn-search").onclick = function () {
    var q = (targetUrl || "").replace(/^https?:\/\//i, "");
    var base = (engine === "google") ? "https://www.google.com/search?q=" : "https://duckduckgo.com/?q=";
    var dest = q ? (base + encodeURIComponent(q)) : "cat://localhost/newtab.html";
    if (!sendIpc({cmd: "navigate", url: dest})) window.location.href = dest;
  };
  document.getElementById("btn-home").onclick = function () {
    if (!sendIpc({cmd: "navigate", url: "cat://localhost/newtab.html"})) window.location.href = "cat://localhost/newtab.html";
  };

  // Colorful Pixel Cat Catch
  var cv = document.getElementById("game"), ctx = cv.getContext("2d");
  var px = 190, items = [], score = 0, hi = 0, dead = false, tick = 0, keys = {}, paused = false;
  try { hi = parseInt(localStorage.getItem("cat_inv_hi") || "0", 10) || 0; } catch (_) {}
  document.getElementById("hi").textContent = String(hi);

  function reset() { px = 190; items = []; score = 0; dead = false; tick = 0; document.getElementById("sc").textContent = "0"; }
  window.addEventListener("keydown", function (e) {
    keys[e.code] = true;
    if (dead && (e.code === "Space" || e.code === "Enter")) reset();
  });
  window.addEventListener("keyup", function (e) { keys[e.code] = false; });
  cv.addEventListener("pointermove", function (e) {
    var r = cv.getBoundingClientRect();
    px = Math.max(20, Math.min(cv.width - 20, ((e.clientX - r.left) / r.width) * cv.width));
  });
  cv.addEventListener("pointerdown", function () { if (dead) reset(); });

  function frame() {
    if (!paused) {
      tick++;
      ctx.fillStyle = "#110824";
      ctx.fillRect(0, 0, cv.width, cv.height);
      // Twinkling pixel sky
      for (var s = 0; s < 14; s++) {
        ctx.fillStyle = (s + Math.floor(tick / 15)) % 3 === 0 ? "#facc15" : "#a855f7";
        ctx.fillRect((s * 31) % cv.width, 10 + (s * 19) % 110, 3, 3);
      }
      if (!dead) {
        if (keys.ArrowLeft || keys.KeyA) px -= 5.2;
        if (keys.ArrowRight || keys.KeyD) px += 5.2;
        px = Math.max(20, Math.min(cv.width - 20, px));
        if (tick % 28 === 0) {
          var isBomb = (tick % 84 === 0);
          items.push({x: 20 + Math.random() * (cv.width - 40), y: -12, sp: 2.2 + Math.min(3.5, score * 0.04), bomb: isBomb});
        }
        for (var i = items.length - 1; i >= 0; i--) {
          var it = items[i];
          it.y += it.sp;
          if (it.bomb) {
            ctx.fillStyle = "#fb7185";
            ctx.fillRect(it.x - 10, it.y - 8, 20, 16);
            ctx.fillStyle = "#110824";
            ctx.font = "bold 8px monospace";
            ctx.fillText("404", it.x - 8, it.y + 3);
          } else {
            ctx.fillStyle = "#facc15";
            ctx.fillRect(it.x - 6, it.y - 6, 12, 12);
            ctx.fillStyle = "#34d399";
            ctx.fillRect(it.x - 2, it.y - 10, 4, 20);
          }
          if (Math.abs(it.x - px) < 24 && Math.abs(it.y - 178) < 16) {
            if (it.bomb) {
              dead = true;
              if (score > hi) { hi = score; try { localStorage.setItem("cat_inv_hi", String(hi)); } catch (_) {} }
              document.getElementById("hi").textContent = String(hi);
            } else {
              score += 10;
              document.getElementById("sc").textContent = String(score);
              items.splice(i, 1);
            }
          } else if (it.y > cv.height + 16) {
            items.splice(i, 1);
          }
        }
      } else {
        ctx.fillStyle = "#34d399";
        ctx.font = "bold 16px monospace";
        ctx.fillText("HIT 404! CLICK / SPACE", 82, 102);
      }
      // Pixel cat catcher
      ctx.fillStyle = "#22d3ee";
      ctx.fillRect(px - 18, 174, 36, 12);
      ctx.fillStyle = "#f472b6";
      ctx.fillRect(px - 14, 166, 8, 8);
      ctx.fillRect(px + 6, 166, 8, 8);
      ctx.fillStyle = "#fdf4ff";
      ctx.fillRect(px - 6, 177, 4, 4);
      ctx.fillRect(px + 2, 177, 4, 4);
    }
    requestAnimationFrame(frame);
  }
  document.addEventListener("visibilitychange", function () { paused = document.hidden; });
  requestAnimationFrame(frame);
})();
</script>
</body>
</html>
"""
)


def build_error_page_url(kind: str, url: str = "", code: str = "", search_engine: str = "duckduckgo") -> str:
    """Return the `cat://localhost/...` route for `offline` | `network` | `invalid`."""
    page = {
        "offline": "offline.html",
        "network": "error_network.html",
        "invalid": "error_invalid.html",
    }.get((kind or "").lower(), "error_network.html")
    params = {}
    if url:
        params["url"] = url
    if code:
        params["code"] = code
    if page == "error_invalid.html" and search_engine:
        params["engine"] = search_engine
    qs = urllib.parse.urlencode(params)
    return f"cat://localhost/{page}" + (f"?{qs}" if qs else "")


def render_error_page(kind: str, url: str = "", code: str = "", search_engine: str = "duckduckgo") -> str:
    """Return full HTML for a given error page kind with embedded JSON context for `load_html`."""
    low = (kind or "").lower()
    if low == "offline":
        base = OFFLINE_ERROR_HTML
        default_code = "ERR_INTERNET_DISCONNECTED"
    elif low == "invalid":
        base = INVALID_URL_ERROR_HTML
        default_code = "ERR_NAME_NOT_RESOLVED"
    else:
        base = NETWORK_ERROR_HTML
        default_code = "ERR_CONNECTION_TIMED_OUT"
    ctx_json = json.dumps(
        {"url": url or "", "code": code or default_code, "engine": search_engine or "duckduckgo"},
        ensure_ascii=False,
    ).replace("</", "<\\/")
    ctx_script = f"<script>window.__CAT_ERR_CTX = {ctx_json};</script>\n</head>"
    if "</head>" in base:
        base = base.replace("</head>", ctx_script, 1)
    if url or code:
        safe_u = html.escape(url or "", quote=True)
        safe_c = html.escape(code or default_code, quote=True)
        base = base.replace(
            'id="err-code">',
            f'id="err-code" data-initial-url="{safe_u}" data-initial-code="{safe_c}">',
            1,
        )
    return base


ERROR_PAGE_MAP = {
    "offline.html": OFFLINE_ERROR_HTML,
    "error_network.html": NETWORK_ERROR_HTML,
    "error_invalid.html": INVALID_URL_ERROR_HTML,
}
