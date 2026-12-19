/* CATX v1.0.0 — Global Retro-OS Runtime
   Restores & upgrades: 27-state custom cursor FX, dynamic animated Cat emoji
   scrollbar (#sc-rail), 8-octant triple mascot cursor tracking, floating
   multitasking OS windows (.fw) with traffic lights + 8-side resize + dock,
   interactive 3D ASCII Art engine, ALL Easter eggs & gestures, Neo-Brutalist
   right-click menu, sliding nav pill, scroll reveals, kinetic text scramble,
   multi-plane spring parallax, Matrix rain, Cat & Mouse chase & BIOS controller. */
(function () {
  "use strict";
  var D = document, R = D.documentElement;
  var RM = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var EGGS_KEY = "catx-eggs-v2";
  var unlocked = {};
  try { unlocked = JSON.parse(localStorage.getItem(EGGS_KEY) || "{}") || {}; } catch (e) { unlocked = {}; }

  var EGG_LIST = [
    ["konami", "Konami Code Master (↑↑↓↓←→←→BA)", "Press the classic Konami sequence"],
    ["pet-3x", "Petted CAT Mascot 3×", "Click any CAT mascot 3 times"],
    ["logo-3x", "Triple-Tapped Brand Logo", "Click the CATX logo 3 times"],
    ["logo-5x", "5× Logo Overload", "Click the CATX logo 5 times"],
    ["hold-logo", "Long-Press Supercharge", "Hold the CATX logo for 650ms"],
    ["nav-purr", "Double-Click Sonic Purr", "Double-click the navbar mascot"],
    ["shake", "Pointer Shake Dizzy Cat", "Shake pointer rapidly side to side"],
    ["shift-paw", "Shift+Move Paw Trail", "Hold Shift while moving cursor"],
    ["mobile-shake", "Mobile Accelerometer Shake", "Shake a mobile device"],
    ["two-finger", "Two-Finger Theme Tap", "Tap with two fingers on touch"],
    ["swipe", "Sonic Horizontal Swipe", "Fast swipe left/right on touch"],
    ["task-corner-snap", "Corner Window Snap", "Drag a floating window to top-left"],
    ["task-win-min", "Minimized Floating Window", "Click yellow traffic light (─)"],
    ["task-win-max", "Maximized Floating Window", "Click green traffic light (+)"],
    ["task-win-close", "Closed Floating Window", "Click red traffic light (×)"],
    ["matrix", "Matrix Code Rain", "Type 'matrix' or launch in Shell/Codex"],
    ["4d", "4D Hypercube Mode", "Type '4d' or toggle in Codex"],
    ["crt", "Retro CRT Curvature", "Type 'crt' or toggle in Codex"],
    ["vhs", "VHS Chromatic Aberration", "Type 'vhs' or toggle in Codex"],
    ["disco", "Disco Party Mode", "Type 'disco' or toggle in Codex"],
    ["glitch", "Cyber Glitch", "Type 'glitch' or toggle in Codex"],
    ["flip", "Upside-Down Flip", "Type 'flip' or toggle in Codex"],
    ["zerog", "Zero-Gravity Float", "Type 'zerog' or toggle in Codex"],
    ["feat-xray", "CAD Blueprint X-Ray Mode", "Toggle X-Ray in Codex or Shell"],
    ["feat-magnet", "Gravity Magnet Cursor", "Type 'magnet' or toggle in Codex"],
    ["chase", "Cat & Mouse Chase Sprint", "Type 'chase' or launch in Codex"],
    ["fish", "Kawaii Mascot Cascade", "Type 'fish' or launch in Codex"],
    ["nyan", "Rainbow Warp Burst", "Type 'nyan' or launch in Codex"],
    ["yarn", "Bouncing Yarn Orb", "Type 'yarn' or launch in Codex"],
    ["laser", "Laser Pointer Mode", "Type 'laser' or toggle in Codex"],
    ["sudo", "Sudo Attempt", "Run 'sudo' inside floating Shell"],
    ["bohr", "3D Quantum Bohr Orbital", "Launch Bohr Atom in Arcade window"],
    ["snake", "Retro Snake Pilot", "Launch Snake in Arcade window"],
    ["feat-ascii", "3D ASCII Art Lab", "Open the 3D ASCII floating window"],
    ["feat-codex", "Opened Secret Task Codex", "Open the Codex from dock or badge"],
    ["feat-sanitizer", ".env Secret Hygiene Scanner", "Run 'env' in Shell or Codex"],
    ["feat-sha256", "SHA-256 Verifier", "Run 'sha256' in Shell or Codex"],
    ["feat-molar", "Molar Mass Calculator", "Run 'molar' in Shell or Codex"],
    ["feat-tokens", "AI Token Estimator", "Run 'tokens' in Shell or Codex"],
    ["feat-radio", "Lo-Fi Chiptune Synth", "Trigger SFX or sound test"],
    ["bios", "BIOS Museum Booted", "Visit /museum/ or type 'bios'"],
    ["meow", "Meow Trigger", "Type 'meow' anywhere on the page"],
    ["kazi", "Creator Tribute (Kazi)", "Type 'kazi' or 'zillani'"],
    ["kitty", "Six Kitties Salute", "Type 'kitty' or 'qala'"],
    ["unlock", "Vault Master Unlock", "Type '/unlock' in Shell or page"]
  ];

  var toastTimer = null;
  function toast(msg, icon) {
    var t = D.getElementById("cx-toast");
    if (!t) return;
    t.innerHTML = '<span>' + (icon || "✨") + '</span><span>' + esc(msg) + '</span>';
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove("show"); }, 2600);
  }

  function esc(s) {
    return String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function updateEggBadge() {
    var cnt = Object.keys(unlocked).length;
    var b = D.getElementById("cx-eggs-cnt");
    if (b) b.textContent = cnt + "/" + EGG_LIST.length;
    var ch = D.getElementById("cx-codex-head");
    if (ch) ch.textContent = "SECRETS UNLOCKED: " + cnt + " / " + EGG_LIST.length;
  }

  var audioCtx = null;
  function playChime(freq, dur, type) {
    if (localStorage.getItem("cat-sfx") === "0") return;
    try {
      audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
      var o = audioCtx.createOscillator(), g = audioCtx.createGain();
      o.type = type || "triangle";
      o.frequency.setValueAtTime(freq || 523.25, audioCtx.currentTime);
      o.frequency.exponentialRampToValueAtTime((freq || 523.25) * 1.45, audioCtx.currentTime + (dur || 0.14));
      g.gain.setValueAtTime(0.08, audioCtx.currentTime);
      g.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + (dur || 0.16));
      o.connect(g); g.connect(audioCtx.destination);
      o.start(); o.stop(audioCtx.currentTime + (dur || 0.17));
    } catch (e) {}
  }

  function unlockEgg(id, label) {
    if (!id) return;
    var isNew = !unlocked[id];
    unlocked[id] = { label: label || id, ts: Date.now() };
    try { localStorage.setItem(EGGS_KEY, JSON.stringify(unlocked)); } catch (e) {}
    updateEggBadge();
    if (isNew) {
      toast("Secret Unlocked: " + (label || id), "🥚");
      playChime(587.33, 0.18, "square");
      if (D.getElementById("fw-codex") && D.getElementById("fw-codex").classList.contains("open")) renderCodex();
    }
  }
  window.CATX_UNLOCK = unlockEgg;

  function burst(x, y, chars) {
    if (RM) return;
    var list = chars || ["✦", "🐾", "✨", "⚡", "⬡"];
    for (var i = 0; i < 7; i++) {
      var el = D.createElement("span");
      el.className = "cx-burst-dot";
      el.textContent = list[i % list.length];
      var ang = (Math.PI * 2 * i) / 7 + Math.random() * 0.4;
      var dist = 34 + Math.random() * 44;
      el.style.left = x + "px";
      el.style.top = y + "px";
      el.style.setProperty("--bx", Math.cos(ang) * dist + "px");
      el.style.setProperty("--by", Math.sin(ang) * dist + "px");
      el.style.setProperty("--br", (Math.random() * 90 - 45).toFixed(0) + "deg");
      D.body.appendChild(el);
      (function (n) { setTimeout(function () { if (n.parentNode) n.parentNode.removeChild(n); }, 760); })(el);
    }
  }

  /* Restore persisted visual toggles */
  try {
    if (localStorage.getItem("cat-native-cursor") === "1") R.dataset.nativeCursor = "1";
    if (localStorage.getItem("cat-crt") === "1") R.classList.add("fx-crt");
  } catch (e) {}

  /* Inject global OS shell DOM once */
  function injectShell() {
    if (!D.querySelector(".cx-bg-layer")) {
      var bg = D.createElement("div");
      bg.className = "cx-bg-layer";
      bg.setAttribute("aria-hidden", "true");
      bg.innerHTML = '<div class="cx-bg-aurora"></div><div class="cx-bg-grid"></div>';
      D.body.insertBefore(bg, D.body.firstChild);
    }
    if (!D.querySelector(".cx-cubes")) {
      var cb = D.createElement("div");
      cb.className = "cx-cubes";
      cb.setAttribute("aria-hidden", "true");
      cb.innerHTML =
        '<div class="cx-cube" style="left:3%;top:18%"><i>$</i><i>&gt;</i><i>#</i><i>~</i><i>{}</i><i>/</i></div>' +
        '<div class="cx-cube" style="right:5%;top:42%;animation-duration:18s"><i>C</i><i>A</i><i>T</i><i>⬡</i><i>v1</i><i>λ</i></div>';
      D.body.insertBefore(cb, D.body.firstChild);
    }
    if (!D.getElementById("sc-rail")) {
      var rail = D.createElement("aside");
      rail.id = "sc-rail";
      rail.setAttribute("aria-label", "Animated CAT scrollbar");
      rail.innerHTML =
        '<button type="button" class="sc-cap" id="sc-up" title="Jump to top">▲</button>' +
        '<div id="sc-track">' +
          '<div id="sc-fill"></div>' +
          '<div id="sc-cat" title="Drag to scroll">' +
            '<span id="sc-cat-sp"></span>' +
            '<div id="sc-tip">TOP · 0%</div>' +
          '</div>' +
        '</div>' +
        '<button type="button" class="sc-cap" id="sc-dn" title="Jump to bottom">▼</button>';
      D.body.appendChild(rail);
    }
    if (!D.getElementById("cx-toast")) {
      var ts = D.createElement("div");
      ts.id = "cx-toast";
      ts.setAttribute("role", "status");
      ts.setAttribute("aria-live", "polite");
      D.body.appendChild(ts);
    }
    if (!D.getElementById("cx-chase-lane")) {
      var cl = D.createElement("div");
      cl.id = "cx-chase-lane";
      cl.setAttribute("aria-hidden", "true");
      D.body.appendChild(cl);
    }
    if (!D.getElementById("cx-matrix-canvas")) {
      var mc = D.createElement("canvas");
      mc.id = "cx-matrix-canvas";
      mc.setAttribute("aria-hidden", "true");
      D.body.appendChild(mc);
    }
    if (!D.getElementById("ctx-menu")) {
      var cm = D.createElement("div");
      cm.id = "ctx-menu";
      cm.setAttribute("role", "menu");
      cm.innerHTML =
        '<div class="ctx-bios-hdr"><span>CAT-BIOS MENU</span><span>ESC</span></div>' +
        '<button type="button" class="cx-ctx-btn" data-act="go-docs"><span>► Documentation (14)</span><span>/docs</span></button>' +
        '<button type="button" class="cx-ctx-btn" data-act="go-articles"><span>► Engineering Journal</span><span>/blog</span></button>' +
        '<button type="button" class="cx-ctx-btn" data-act="go-files"><span>► Files &amp; Checksums</span><span>SHA</span></button>' +
        '<button type="button" class="cx-ctx-btn" data-act="go-arcade"><span>► CAT Arcade</span><span>PLAY</span></button>' +
        '<button type="button" class="cx-ctx-btn" data-act="bios"><span>► BIOS Museum</span><span>BIOS</span></button>' +
        '<div class="cx-ctx-sep"></div>' +
        '<button type="button" class="cx-ctx-btn" data-act="copy-curl"><span>► Copy: cat curl cat.cli</span><span>CLIP</span></button>' +
        '<button type="button" class="cx-ctx-btn" data-act="fw-term"><span>► Floating Terminal</span><span>OS</span></button>' +
        '<button type="button" class="cx-ctx-btn" data-act="search"><span>► Universal Search</span><span>^K</span></button>' +
        '<button type="button" class="cx-ctx-btn" data-act="toggle-dock"><span>► Secret OS Dock</span><span>^⇧O</span></button>' +
        '<div class="cx-ctx-sep"></div>' +
        '<div class="ctx-ar-row" aria-label="Aspect Ratio Switcher">' +
          '<button type="button" class="ctx-ar-chip" data-ar="auto">Auto</button>' +
          '<button type="button" class="ctx-ar-chip" data-ar="16:9">16:9</button>' +
          '<button type="button" class="ctx-ar-chip" data-ar="16:10">16:10</button>' +
          '<button type="button" class="ctx-ar-chip" data-ar="4:3">4:3</button>' +
          '<button type="button" class="ctx-ar-chip" data-ar="21:9">21:9</button>' +
          '<button type="button" class="ctx-ar-chip" data-ar="1:1">1:1</button>' +
          '<button type="button" class="ctx-ar-chip" data-ar="9:16">9:16</button>' +
          '<button type="button" class="ctx-ar-chip" data-ar="tablet">Tab-R</button>' +
          '<button type="button" class="ctx-ar-chip" data-ar="fold">Fold-L</button>' +
        '</div>';
      D.body.appendChild(cm);
    }
    if (!D.getElementById("cx-os-dock")) {
      var dk = D.createElement("nav");
      dk.id = "cx-os-dock";
      dk.className = "cx-os-dock";
      dk.setAttribute("aria-label", "CAT OS Multitasking Dock (Secret Key Ctrl+Shift+O)");
      try { if (localStorage.getItem("cat-dock-open") === "1") dk.classList.add("unlocked"); } catch (e) {}
      dk.innerHTML =
        '<button type="button" class="cx-dock-btn" data-open-fw="fw-term" title="Floating CAT Shell"><span>⌘</span><span class="dk-lbl">Shell</span></button>' +
        '<button type="button" class="cx-dock-btn" data-open-fw="fw-ascii" title="3D ASCII Art Lab"><span>◇</span><span class="dk-lbl">ASCII 3D</span></button>' +
        '<button type="button" class="cx-dock-btn" data-open-fw="fw-game" title="Retro Arcade Window"><span>🎮</span><span class="dk-lbl">Arcade</span></button>' +
        '<button type="button" class="cx-dock-btn" data-open-fw="fw-codex" title="Easter Egg Codex"><span>🥚</span><span class="dk-lbl">Secrets</span></button>' +
        '<button type="button" class="cx-dock-btn" data-open-fw="fw-sys" title="System Specs & FX"><span>📊</span><span class="dk-lbl">Sys</span></button>' +
        '<a class="cx-dock-btn" href="/museum/" title="BIOS Museum"><span>🖥</span><span class="dk-lbl">BIOS</span></a>';
      D.body.appendChild(dk);
    }
    injectFloatingWindows();
  }

  function makeWindow(id, title, w, h, left, top, bodyHtml) {
    if (D.getElementById(id)) return;
    var win = D.createElement("section");
    win.className = "fw";
    win.id = id;
    win.setAttribute("role", "dialog");
    win.setAttribute("aria-label", title);
    win.style.width = w + "px";
    win.style.height = h + "px";
    win.style.left = left + "px";
    win.style.top = top + "px";
    win.innerHTML =
      '<div class="fw-head">' +
        '<div class="fw-lights" role="group" aria-label="Window controls">' +
          '<button type="button" class="cx-fw-btn close" data-fw-act="close" title="Close" aria-label="Close window">×</button>' +
          '<button type="button" class="cx-fw-btn min" data-fw-act="min" title="Minimize" aria-label="Minimize window">−</button>' +
          '<button type="button" class="cx-fw-btn max" data-fw-act="max" title="Zoom" aria-label="Zoom window" aria-pressed="false">↗</button>' +
        '</div>' +
        '<div class="fw-title">⬡ ' + esc(title) + '</div>' +
        '<button type="button" class="fw-paw-btn" data-fw-act="paw" title="Paw Bounce!" aria-label="Paw Bounce">' +
          '<svg class="cx-ic-sm" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="7" cy="9.5" r="2.1"/><circle cx="12" cy="6.8" r="2.2"/><circle cx="17" cy="9.5" r="2.1"/><path d="M12 11.8c-3.1 0-5.4 2.1-5.4 4.5 0 1.8 1.4 3 3.2 3 1 0 1.6-.4 2.2-.4s1.2.4 2.2.4c1.8 0 3.2-1.2 3.2-3 0-2.4-2.3-4.5-5.4-4.5z"/></svg>' +
        '</button>' +
      '</div>' +
      '<div class="fw-body">' + bodyHtml + '</div>' +
      '<div class="fw-rz fw-rz-n" data-rz="n"></div><div class="fw-rz fw-rz-s" data-rz="s"></div>' +
      '<div class="fw-rz fw-rz-e" data-rz="e"></div><div class="fw-rz fw-rz-w" data-rz="w"></div>' +
      '<div class="fw-rz fw-rz-ne" data-rz="ne"></div><div class="fw-rz fw-rz-nw" data-rz="nw"></div>' +
      '<div class="fw-rz fw-rz-se" data-rz="se"></div><div class="fw-rz fw-rz-sw" data-rz="sw"></div>';
    D.body.appendChild(win);
  }

  function injectFloatingWindows() {
    var vw = Math.max(360, window.innerWidth);
    makeWindow("fw-term", "CAT — TERMINAL", 520, 350, Math.max(20, (vw - 520) / 2), 110,
      '<div style="display:flex;flex-direction:column;height:100%;gap:8px">' +
        '<div class="mono" style="font-size:11px;color:var(--fw-muted)">CAT v1.0.0 · 206+ AI Providers · type help or unlock</div>' +
        '<pre id="fw-term-out" class="cx-term-out" style="margin:0;flex:1;min-height:130px;max-height:none;background:var(--fw-term-bg);color:var(--fw-term-ink);padding:10px;border-radius:8px;border:1.5px solid var(--fw-edge-soft)">CAT v1.0.0 · Final Completed Release · Simulated Browser Shell\nTry: help · cat curl cat.cli · snake · pong · bohr · dock\n</pre>' +
        '<div style="display:flex;align-items:center;gap:6px;border:1.5px solid var(--fw-edge);border-radius:8px;padding:6px 10px;background:var(--fw-input-bg)">' +
          '<span style="color:var(--fw-title);font-weight:800">&gt;</span>' +
          '<input id="fw-term-in" class="fw-term-in" type="text" placeholder="unlock · help · --doctor · snake · pong · bohr" style="flex:1;background:transparent;border:0;color:var(--fw-ink);font:600 12px var(--mo);outline:none">' +
        '</div>' +
        '<div class="fw-hint-row"><b>&gt;</b><span>unlock · help · --doctor · snake · pong · bohr · dock</span></div>' +
      '</div>'
    );
    makeWindow("fw-ascii", "◇ 3D ASCII Art Lab (Drag to Orbit)", 460, 380, Math.min(vw - 480, 90), 130,
      '<div style="display:flex;flex-direction:column;gap:8px;height:100%">' +
        '<div style="display:flex;gap:6px;flex-wrap:wrap">' +
          '<button type="button" class="ascii-btn on" data-fw-shape="torus">Torus</button>' +
          '<button type="button" class="ascii-btn" data-fw-shape="cube">CAT Cube</button>' +
          '<button type="button" class="ascii-btn" data-fw-shape="sphere">Bloch Sphere</button>' +
          '<button type="button" class="ascii-btn" data-fw-shape="octa">Octahedron</button>' +
          '<button type="button" class="ascii-btn" id="fw-ascii-copy">Copy Frame</button>' +
        '</div>' +
        '<pre id="fw-ascii-pre" class="cx-ascii-stage" style="flex:1;border:1px solid var(--border);border-radius:6px;background:#05080f"></pre>' +
      '</div>'
    );
    makeWindow("fw-game", "🎮 Retro Arcade Cabinet", 440, 410, Math.max(20, vw - 490), 120,
      '<div style="display:flex;flex-direction:column;gap:8px;height:100%">' +
        '<div style="display:flex;gap:5px;flex-wrap:wrap;align-items:center">' +
          '<button type="button" class="ascii-btn on" data-osgame="snake">Snake</button>' +
          '<button type="button" class="ascii-btn" data-osgame="pong">Pong</button>' +
          '<button type="button" class="ascii-btn" data-osgame="bohr">Bohr 3D</button>' +
          '<span id="fw-game-score" class="mono" style="margin-left:auto;color:var(--accent);font-weight:700">SCORE: 0</span>' +
        '</div>' +
        '<canvas id="fw-game-cv" width="400" height="290" style="width:100%;flex:1;min-height:220px;border:1px solid var(--border-hi);border-radius:6px;background:#070a14"></canvas>' +
        '<div style="font-size:11px;color:var(--muted);display:flex;justify-content:space-between"><span>Arrows / WASD · Tap to play</span><a href="/arcade/">Open Full Arcade →</a></div>' +
      '</div>'
    );
    makeWindow("fw-codex", "🥚 Easter Egg Codex & FX Vault", 540, 430, Math.max(20, (vw - 540) / 2), 96,
      '<div style="display:flex;flex-direction:column;gap:10px;height:100%">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">' +
          '<strong id="cx-codex-head" style="color:var(--accent)">SECRETS UNLOCKED: 0 / ' + EGG_LIST.length + '</strong>' +
          '<div style="display:flex;gap:6px;flex-wrap:wrap">' +
            '<button type="button" class="ascii-btn" data-fx="matrix">Matrix</button>' +
            '<button type="button" class="ascii-btn" data-fx="crt">CRT</button>' +
            '<button type="button" class="ascii-btn" data-fx="4d">4D</button>' +
            '<button type="button" class="ascii-btn" data-fx="disco">Disco</button>' +
            '<button type="button" class="ascii-btn" data-fx="vhs">VHS</button>' +
            '<button type="button" class="ascii-btn" data-fx="zerog">Zero-G</button>' +
            '<button type="button" class="ascii-btn" data-fx="xray">X-Ray</button>' +
            '<button type="button" class="ascii-btn" data-fx="chase">Chase</button>' +
            '<button type="button" class="ascii-btn" data-fx="fish">Cascade</button>' +
            '<button type="button" class="ascii-btn" data-fx="flip">Flip</button>' +
          '</div>' +
        '</div>' +
        '<div id="cx-codex-list" class="codex-list"></div>' +
      '</div>'
    );
    makeWindow("fw-sys", "📊 CAT v1.0.0 System Specs & Controls", 380, 340, Math.max(20, vw - 430), 140,
      '<div style="display:flex;flex-direction:column;gap:10px">' +
        '<div class="bios-kv"><span>Release</span><b>v1.0.0 Final (Dec 2026)</b></div>' +
        '<div class="bios-kv"><span>AI Providers</span><b>207 aicore / 206 catalog</b></div>' +
        '<div class="bios-kv"><span>Kitties / Agents</span><b>6 Kitties · 22 AgentSpecs</b></div>' +
        '<div class="bios-kv"><span>Bundled Skills</span><b>40 Verified SKILL.md</b></div>' +
        '<div class="bios-kv"><span>Formulas / Elements</span><b>40 Formulas · 36 Elements</b></div>' +
        '<div class="bios-kv"><span>Live FPS</span><b id="fw-fps">60 fps</b></div>' +
        '<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:4px">' +
          '<button type="button" class="ascii-btn" id="fw-tog-cursor">Toggle Custom Cursor</button>' +
          '<button type="button" class="ascii-btn" id="fw-tog-sfx">Toggle Chiptune SFX</button>' +
          '<button type="button" class="ascii-btn" id="fw-tog-magnet">Gravity Magnet</button>' +
        '</div>' +
        '<div style="display:flex;gap:5px;flex-wrap:wrap">' +
          '<button type="button" class="ascii-btn" data-set-theme="tokyo">Tokyo</button>' +
          '<button type="button" class="ascii-btn" data-set-theme="day">Light</button>' +
          '<button type="button" class="ascii-btn" data-set-theme="amber">Amber</button>' +
          '<button type="button" class="ascii-btn" data-set-theme="green">CRT</button>' +
          '<button type="button" class="ascii-btn" data-set-theme="synth">Synth</button>' +
        '</div>' +
      '</div>'
    );
  }

  var topZ = 430;
  function openFW(id) {
    var win = D.getElementById(id);
    if (!win) return;
    win.classList.add("open");
    win.classList.remove("minimized");
    win.style.zIndex = ++topZ;
    syncDockDots();
    if (id === "fw-codex") { renderCodex(); unlockEgg("feat-codex", "Opened Secret Task Codex"); }
    if (id === "fw-ascii") { startAsciiEngine("fw-ascii-pre"); unlockEgg("feat-ascii", "3D ASCII Art Lab"); }
    if (id === "fw-game") { startOsGame(curOsGame); }
    if (id === "fw-term") { var ti = D.getElementById("fw-term-in"); if (ti) setTimeout(function () { ti.focus(); }, 30); }
  }
  window.CATX_OPEN_FW = openFW;

  function syncDockDots() {
    D.querySelectorAll("[data-open-fw]").forEach(function (b) {
      var w = D.getElementById(b.dataset.openFw);
      b.classList.toggle("open", !!(w && w.classList.contains("open")));
    });
  }

  function renderCodex() {
    var host = D.getElementById("cx-codex-list");
    if (!host) return;
    host.innerHTML = EGG_LIST.map(function (it) {
      var got = !!unlocked[it[0]];
      return '<div class="codex-item' + (got ? " got" : "") + '">' +
        '<strong style="color:' + (got ? "var(--green)" : "var(--ink)") + '">' + (got ? "✓ " : "○ ") + esc(it[1]) + '</strong>' +
        '<span style="color:var(--dim);font-size:10.5px">' + esc(it[2]) + '</span></div>';
    }).join("");
    updateEggBadge();
  }

  /* Effects */
  var matrixTimer = null;
  function toggleFx(name) {
    if (name === "matrix") {
      var cv = D.getElementById("cx-matrix-canvas");
      if (!cv) return;
      var on = cv.classList.toggle("on");
      if (on) {
        unlockEgg("matrix", "Matrix Code Rain");
        cv.width = window.innerWidth; cv.height = window.innerHeight;
        var ctx = cv.getContext("2d"), cols = Math.floor(cv.width / 16), drops = new Array(cols).fill(1);
        clearInterval(matrixTimer);
        matrixTimer = setInterval(function () {
          ctx.fillStyle = "rgba(5, 10, 8, 0.08)";
          ctx.fillRect(0, 0, cv.width, cv.height);
          ctx.fillStyle = "#52ff8b";
          ctx.font = "14px monospace";
          for (var i = 0; i < drops.length; i++) {
            var ch = String.fromCharCode(0x30A0 + Math.floor(Math.random() * 96));
            ctx.fillText(ch, i * 16, drops[i] * 16);
            if (drops[i] * 16 > cv.height && Math.random() > 0.975) drops[i] = 0;
            drops[i]++;
          }
        }, 42);
      } else { clearInterval(matrixTimer); }
      return;
    }
    if (name === "chase") {
      var lane = D.getElementById("cx-chase-lane");
      if (!lane) return;
      lane.innerHTML = '<span class="chase-runner" style="animation-delay:0s">🐭</span><span class="chase-runner" style="animation-delay:.35s">🐈</span>';
      lane.classList.add("on");
      unlockEgg("chase", "Cat & Mouse Chase Sprint");
      setTimeout(function () { lane.classList.remove("on"); }, 3800);
      return;
    }
    if (name === "fish" || name === "nyan" || name === "yarn") {
      var glyphs = name === "fish" ? ["🐟", "🐾", "😺", "✨"] : name === "nyan" ? ["🌈", "🐱", "⭐", "💖"] : ["🧶", "🐾", "😹"];
      for (var k = 0; k < 4; k++) burst(window.innerWidth * (0.2 + 0.2 * k), window.innerHeight * 0.45, glyphs);
      unlockEgg(name, name === "fish" ? "Kawaii Mascot Cascade" : name === "nyan" ? "Rainbow Warp Burst" : "Bouncing Yarn Orb");
      return;
    }
    var map = { crt: "fx-crt", "4d": "fx-4d", disco: "fx-disco", vhs: "fx-vhs", zerog: "fx-zerog", xray: "fx-xray", flip: "fx-flip", glitch: "fx-glitch" };
    if (map[name]) {
      var active = R.classList.toggle(map[name]);
      if (name === "crt") try { localStorage.setItem("cat-crt", active ? "1" : "0"); } catch (e) {}
      if (active) unlockEgg(name === "xray" ? "feat-xray" : name, name.toUpperCase() + " Mode");
    }
  }
  window.CATX_TOGGLE_FX = toggleFx;

  /* Floating window manager: NO auto-fullscreen hover, iPadOS 27 two-tap traffic-light pill,
     98vw Zoom toggle, body-collapse Minimize, Close/Restore, and Float mode on shots & terminals */
  function initWindowManager() {
    var coarsePtr = window.matchMedia && window.matchMedia("(pointer: coarse)");
    var snapshots = new WeakMap();
    var pillTimers = new WeakMap();
    var restorePlaceholders = new WeakMap();
    var portalOrigins = new WeakMap();
    var drag = null;

    function portalToBody(win) {
      if (win.parentNode === D.body || portalOrigins.has(win)) return;
      var marker = D.createComment("catx-portal");
      win.parentNode.insertBefore(marker, win);
      portalOrigins.set(win, marker);
      D.body.appendChild(win);
    }

    function unportalFromBody(win) {
      var marker = portalOrigins.get(win);
      if (!marker || !marker.parentNode) return;
      marker.parentNode.insertBefore(win, marker);
      marker.parentNode.removeChild(marker);
      portalOrigins.delete(win);
    }

    function getSafeInsets() {
      var probe = D.getElementById("cx-safe-probe");
      if (!probe) return { t: 0, r: 0, b: 0, l: 0 };
      var cs = getComputedStyle(probe);
      return {
        t: parseFloat(cs.paddingTop) || 0,
        r: parseFloat(cs.paddingRight) || 0,
        b: parseFloat(cs.paddingBottom) || 0,
        l: parseFloat(cs.paddingLeft) || 0
      };
    }

    function isTouchMode() {
      return !!(coarsePtr && coarsePtr.matches);
    }

    function collapsePill(pill) {
      if (!pill) return;
      pill.classList.remove("tl-expanded");
      clearTimeout(pillTimers.get(pill));
    }

    function collapseAllPills(except) {
      D.querySelectorAll(".fw-lights.tl-expanded").forEach(function (p) {
        if (p !== except) collapsePill(p);
      });
    }

    function resetPillTimer(pill) {
      clearTimeout(pillTimers.get(pill));
      pillTimers.set(pill, setTimeout(function () { collapsePill(pill); }, 3500));
    }

    function syncZoomBtn(win, isZoomed) {
      var btn = win.querySelector(".cx-fw-btn.max");
      if (!btn) return;
      btn.setAttribute("aria-pressed", isZoomed ? "true" : "false");
      btn.setAttribute("aria-label", "Zoom window");
      btn.setAttribute("title", isZoomed ? "Restore size" : "Zoom");
    }

    function saveSnapshot(win) {
      var cs = getComputedStyle(win);
      snapshots.set(win, {
        left: win.style.left || cs.left,
        top: win.style.top || cs.top,
        width: win.style.width || cs.width,
        height: win.style.height || cs.height,
        tx: win.style.getPropertyValue("--fw-tx") || "",
        ty: win.style.getPropertyValue("--fw-ty") || "",
        rot: win.style.getPropertyValue("--fw-rot") || "",
        sx: win.style.getPropertyValue("--fw-sx") || "",
        sy: win.style.getPropertyValue("--fw-sy") || ""
      });
    }

    function toggleZoom(win) {
      if (!win) return;
      if (win.dataset.zoomed === "1") {
        var snap = snapshots.get(win);
        win.classList.add("fw-zoom-anim");
        win.classList.remove("zoomed");
        delete win.dataset.zoomed;
        if (win.classList.contains("fw") && snap) {
          win.style.left = snap.left;
          win.style.top = snap.top;
          win.style.width = snap.width;
          win.style.height = snap.height;
          if (snap.tx) win.style.setProperty("--fw-tx", snap.tx); else win.style.removeProperty("--fw-tx");
          if (snap.ty) win.style.setProperty("--fw-ty", snap.ty); else win.style.removeProperty("--fw-ty");
          if (snap.rot) win.style.setProperty("--fw-rot", snap.rot); else win.style.removeProperty("--fw-rot");
          if (snap.sx) win.style.setProperty("--fw-sx", snap.sx); else win.style.removeProperty("--fw-sx");
          if (snap.sy) win.style.setProperty("--fw-sy", snap.sy); else win.style.removeProperty("--fw-sy");
        } else {
          win.style.left = "";
          win.style.top = "";
          win.style.width = "";
          win.style.height = "";
          if (!win.classList.contains("cx-floated")) unportalFromBody(win);
        }
        syncZoomBtn(win, false);
        return;
      }
      win.classList.remove("collapsed", "minimized");
      if (win.classList.contains("fw")) saveSnapshot(win);
      else portalToBody(win);
      var ins = getSafeInsets();
      var vw = window.innerWidth;
      var vh = window.innerHeight;
      var w = Math.max(280, Math.round(vw * 0.98) - ins.l - ins.r);
      var h = Math.max(220, vh - 24 - ins.t - ins.b);
      var l = Math.max(4, Math.round((vw - w) / 2));
      var t = Math.max(12 + ins.t, Math.round((vh - h) / 2));
      win.classList.add("fw-zoom-anim");
      win.style.setProperty("--fw-tx", "0px");
      win.style.setProperty("--fw-ty", "0px");
      win.style.setProperty("--fw-rot", "0deg");
      win.style.setProperty("--fw-sx", "1");
      win.style.setProperty("--fw-sy", "1");
      win.style.left = l + "px";
      win.style.top = t + "px";
      win.style.width = w + "px";
      win.style.height = h + "px";
      win.dataset.zoomed = "1";
      win.classList.add("zoomed");
      win.style.zIndex = ++topZ;
      syncZoomBtn(win, true);
      unlockEgg("task-win-max", "Maximized Floating Window");
    }

    function toggleCollapse(win) {
      if (!win) return;
      if (win.dataset.zoomed === "1") toggleZoom(win);
      var isCol = win.classList.toggle("collapsed");
      win.classList.remove("minimized");
      if (isCol) unlockEgg("task-win-min", "Minimized Floating Window");
    }

    function closeCardWithRestore(card) {
      if (!card) return;
      if (card.dataset.zoomed === "1") toggleZoom(card);
      card.classList.remove("cx-floated");
      card.style.left = ""; card.style.top = ""; card.style.width = ""; card.style.height = "";
      unportalFromBody(card);
      card.hidden = true;
      var existing = restorePlaceholders.get(card);
      if (existing) { existing.hidden = false; return; }
      var titleEl = card.querySelector(".cx-shot-title, .cx-term-title");
      var lbl = (titleEl ? titleEl.textContent.replace("⬡", "").trim() : "Panel");
      var btn = D.createElement("button");
      btn.type = "button";
      btn.className = "cx-restore-chip";
      btn.textContent = "↺ Restore " + lbl;
      btn.addEventListener("click", function () {
        card.hidden = false;
        btn.hidden = true;
      });
      if (card.parentNode) card.parentNode.insertBefore(btn, card);
      restorePlaceholders.set(card, btn);
    }

    function toggleFloatCard(card) {
      if (!card) return;
      var on = card.classList.toggle("cx-floated");
      if (on) {
        card.classList.remove("collapsed");
        portalToBody(card);
        var vw = window.innerWidth;
        var w = Math.min(640, vw - 24);
        card.style.width = w + "px";
        card.style.left = Math.max(12, Math.round((vw - w) / 2)) + "px";
        card.style.top = "86px";
        card.style.zIndex = ++topZ;
      } else {
        if (card.dataset.zoomed === "1") toggleZoom(card);
        card.style.left = ""; card.style.top = ""; card.style.width = ""; card.style.height = "";
        card.style.zIndex = "";
        unportalFromBody(card);
      }
    }

    /* Stop pointerdown propagation on traffic-light pill so tapping controls never drags */
    D.addEventListener("pointerdown", function (e) {
      var pill = e.target.closest(".fw-lights");
      if (pill) {
        e.stopPropagation();
        return;
      }
      collapseAllPills(null);

      var win = e.target.closest(".fw, .cx-floated");
      if (win) win.style.zIndex = ++topZ;
      var rz = e.target.closest(".fw-rz");
      if (rz && win && win.dataset.zoomed !== "1") {
        e.preventDefault();
        win.classList.remove("fw-zoom-anim");
        var rect = win.getBoundingClientRect();
        drag = { mode: "rz", dir: rz.dataset.rz, fw: win, sx: e.clientX, sy: e.clientY, l: rect.left, t: rect.top, w: rect.width, h: rect.height };
        win.classList.add("is-dragging");
        return;
      }
      var hd = e.target.closest(".fw-head, .cx-floated > .cx-shot-bar, .cx-floated > .cx-term-bar");
      if (hd && !e.target.closest("button") && win && win.dataset.zoomed !== "1") {
        e.preventDefault();
        win.classList.remove("fw-zoom-anim");
        var r2 = win.getBoundingClientRect();
        drag = { mode: "move", fw: win, sx: e.clientX, sy: e.clientY, l: r2.left, t: r2.top };
        win.classList.add("is-dragging");
      }
    }, true);

    D.addEventListener("click", function (e) {
      /* iPadOS 27 two-tap expansion for coarse pointers inside .fw-lights */
      var pill = e.target.closest(".fw-lights");
      if (pill && e.detail !== 0 && isTouchMode()) {
        if (!pill.classList.contains("tl-expanded")) {
          e.preventDefault();
          e.stopPropagation();
          collapseAllPills(pill);
          pill.classList.add("tl-expanded");
          resetPillTimer(pill);
          return;
        }
        /* Already expanded: let the tapped button execute, then collapse */
        var btnInPill = e.target.closest("button");
        if (!btnInPill) {
          e.preventDefault();
          e.stopPropagation();
          resetPillTimer(pill);
          return;
        }
        setTimeout(function () { collapsePill(pill); }, 30);
      }

      var op = e.target.closest("[data-open-fw]");
      if (op) {
        var w = D.getElementById(op.dataset.openFw);
        if (w && w.classList.contains("open") && !w.classList.contains("minimized") && Number(w.style.zIndex) === topZ) {
          w.classList.toggle("collapsed"); syncDockDots();
        } else {
          if (w) w.classList.remove("collapsed");
          openFW(op.dataset.openFw);
        }
        return;
      }

      var act = e.target.closest("[data-fw-act]");
      if (act) {
        var fw = act.closest(".fw");
        var opName = act.dataset.fwAct;
        if (opName === "close") {
          if (fw.dataset.zoomed === "1") toggleZoom(fw);
          fw.classList.remove("open", "minimized", "collapsed", "zoomed");
          unlockEgg("task-win-close", "Closed Floating Window");
        } else if (opName === "min") {
          toggleCollapse(fw);
        } else if (opName === "max") {
          toggleZoom(fw);
        } else if (opName === "paw") {
          act.classList.remove("jelly"); void act.offsetWidth; act.classList.add("jelly");
          var rPaw = act.getBoundingClientRect();
          burst(rPaw.left + rPaw.width / 2, rPaw.top + rPaw.height / 2, ["✦", "⬡", "★"]);
          playChime(659.25, 0.14, "triangle");
          petCount++;
          if (petCount >= 3) unlockEgg("pet-3x", "Petted CAT Mascot 3×");
        }
        syncDockDots();
        return;
      }

      var wact = e.target.closest("[data-win-act]");
      if (wact) {
        var card = wact.closest(".cx-shot, .bios-shot, .cx-term");
        var wop = wact.dataset.winAct;
        if (!card) return;
        if (wop === "close") closeCardWithRestore(card);
        else if (wop === "min") toggleCollapse(card);
        else if (wop === "max") toggleZoom(card);
        else if (wop === "float") toggleFloatCard(card);
      }
    });

    D.addEventListener("dblclick", function (e) {
      var hd = e.target.closest(".fw-head, .cx-shot-bar, .cx-term-bar");
      if (hd && !e.target.closest("button")) {
        toggleZoom(hd.closest(".fw, .cx-shot, .bios-shot, .cx-term"));
      }
    });

    window.addEventListener("pointermove", function (e) {
      if (!drag) return;
      var dx = e.clientX - drag.sx, dy = e.clientY - drag.sy, fw = drag.fw;
      if (drag.mode === "move") {
        var nl = Math.max(4, Math.min(window.innerWidth - 80, drag.l + dx));
        var nt = Math.max(12, Math.min(window.innerHeight - 60, drag.t + dy));
        var tilt = Math.max(-4.5, Math.min(4.5, (e.movementX || 0) * 0.25));
        fw.style.left = nl + "px"; fw.style.top = nt + "px";
        fw.style.setProperty("--fw-rot", tilt.toFixed(2) + "deg");
        fw.style.setProperty("--fw-sx", "1.01"); fw.style.setProperty("--fw-sy", "0.99");
        if (nl < 18 && nt < 82) unlockEgg("task-corner-snap", "Corner Window Snap");
      } else {
        var d = drag.dir, nw = drag.w, nh = drag.h, nL = drag.l, nT = drag.t;
        if (d.indexOf("e") > -1) nw = Math.max(280, drag.w + dx);
        if (d.indexOf("s") > -1) nh = Math.max(200, drag.h + dy);
        if (d.indexOf("w") > -1) { nw = Math.max(280, drag.w - dx); nL = drag.l + (drag.w - nw); }
        if (d.indexOf("n") > -1) { nh = Math.max(200, drag.h - dy); nT = drag.t + (drag.h - nh); }
        fw.style.width = nw + "px"; fw.style.height = nh + "px";
        fw.style.left = nL + "px"; fw.style.top = nT + "px";
      }
    });
    window.addEventListener("pointerup", function () {
      if (drag) {
        drag.fw.classList.remove("is-dragging");
        drag.fw.style.setProperty("--fw-rot", "0deg");
        drag.fw.style.setProperty("--fw-sx", "1");
        drag.fw.style.setProperty("--fw-sy", "1");
        drag = null;
      }
    });
  }

  /* Interactive Floating Shell Commands */
  function initFloatingShell() {
    var inp = D.getElementById("fw-term-in");
    var out = D.getElementById("fw-term-out");
    if (!inp || !out) return;
    function say(t) { out.textContent += t + "\n"; out.scrollTop = out.scrollHeight; }
    inp.addEventListener("keydown", function (e) {
      if (e.key !== "Enter") return;
      var raw = (inp.value || "").trim(); inp.value = "";
      if (!raw) return;
      var cmd = raw.toLowerCase();
      say("❯ " + raw);
      if (cmd === "clear") { out.textContent = ""; return; }
      if (cmd === "help") {
        say("Commands: cat --version | cat --doctor | cat curl cat.cli | dock | snake | pong | bohr | ascii | bios | codex | env | sha256 | molar | tokens | matrix | 4d | crt | vhs | disco | glitch | zerog | xray | flip | chase | fish | nyan | yarn | magnet | sudo | /unlock");
      } else if (cmd === "dock" || cmd === "osbar") {
        toggleSecretDock(); say("Toggled Secret OS Dock (Ctrl+Shift+O).");
      } else if (cmd === "cat --version") {
        say("CAT v1.0.0 (Final Completed Release · PyPI cct-cli)");
      } else if (cmd === "cat --doctor") {
        say("[OK] 207 provider configs · 6 Kitties · 40 skills · 61 themes · CWD preserved.");
      } else if (cmd.indexOf("cat curl") === 0) {
        var u = raw.slice(8).trim() || "cat.cli";
        var resolved = u.replace(/^(https?:\/\/)?cat\.cli(?=\/|\?|#|$)/i, "https://catx.vercel.app");
        say("[SIMULATED] Alias resolved: " + u + " -> " + resolved + "\nHTTP/1.1 200 OK · TLS Verified");
      } else if (cmd === "/unlock" || cmd === "unlock") {
        unlockEgg("unlock", "Vault Master Unlock"); openFW("fw-codex"); say("Vault Codex opened!");
      } else if (cmd === "ascii") { openFW("fw-ascii"); say("Opened 3D ASCII Art Lab."); }
      else if (cmd === "codex") { openFW("fw-codex"); say("Opened Secret Codex."); }
      else if (cmd === "bios") { unlockEgg("bios", "BIOS Museum Booted"); location.href = "/museum/"; }
      else if (cmd === "snake" || cmd === "pong" || cmd === "bohr") {
        curOsGame = cmd; openFW("fw-game"); startOsGame(cmd); unlockEgg(cmd === "bohr" ? "bohr" : "snake", cmd.toUpperCase() + " Mode");
      } else if (cmd === "sudo") { unlockEgg("sudo", "Sudo Attempt"); say("cat sudo: Nice try! Check `cat sudo --status` in CLI."); }
      else if (cmd === "env") { unlockEgg("feat-sanitizer", ".env Secret Hygiene Scanner"); say("[.env Scanner] Checking local patterns: SK-, OPENAI_API_KEY, GH_TOKEN -> 0 leaks on page."); }
      else if (cmd === "sha256") { unlockEgg("feat-sha256", "SHA-256 Verifier"); say("Verify CAT-Setup.exe: Get-FileHash CAT-Setup.exe -Algorithm SHA256\nExpected: 315c484f4e86e1a59c735b374cb87224627ecb82d0db8376a0a47a192aed2f55"); }
      else if (cmd === "molar") { unlockEgg("feat-molar", "Molar Mass Calculator"); say("H2O = 18.015 g/mol · CO2 = 44.009 g/mol · C4H4O (Furan) = 68.074 g/mol"); }
      else if (cmd === "tokens") { unlockEgg("feat-tokens", "AI Token Estimator"); say("Estimator: ~4 chars/token English · ~3.2 chars/token code."); }
      else if (cmd === "magnet") { magnetOn = !magnetOn; unlockEgg("feat-magnet", "Gravity Magnet Cursor"); say("Gravity Magnet: " + (magnetOn ? "ON" : "OFF")); }
      else if (/^(matrix|4d|crt|vhs|disco|glitch|zerog|xray|flip|chase|fish|nyan|yarn)$/.test(cmd)) {
        toggleFx(cmd); say("Toggled FX: " + cmd);
      } else {
        say("Unmapped simulated command: `" + raw + "`. Type `help`.");
      }
    });
  }

  /* Interactive 3D ASCII Art Engine (Home widget + Floating Window) */
  var asciiEngines = {};
  function startAsciiEngine(preId, shapeInit) {
    var pre = D.getElementById(preId);
    if (!pre) return;
    if (asciiEngines[preId]) return;
    var st = { shape: shapeInit || "torus", A: 0.35, B: 0.25, dragging: false, lx: 0, ly: 0 };
    asciiEngines[preId] = st;
    pre.addEventListener("pointerdown", function (e) { st.dragging = true; st.lx = e.clientX; st.ly = e.clientY; });
    window.addEventListener("pointermove", function (e) {
      if (!st.dragging) return;
      st.B += (e.clientX - st.lx) * 0.015;
      st.A += (e.clientY - st.ly) * 0.015;
      st.lx = e.clientX; st.ly = e.clientY;
    });
    window.addEventListener("pointerup", function () { st.dragging = false; });

    function frame() {
      var W = 54, H = 22, ramp = " .,-~:;=!*#$@";
      var out = new Array(W * H).fill(" "), zbuf = new Array(W * H).fill(-1e9);
      var cA = Math.cos(st.A), sA = Math.sin(st.A), cB = Math.cos(st.B), sB = Math.sin(st.B);

      function plot(x, y, z, lum) {
        var rx = x * cB + z * sB;
        var rz = -x * sB + z * cB;
        var ry = y * cA - rz * sA;
        var zf = y * sA + rz * cA + 4.4;
        if (zf <= 0.1) return;
        var inv = 1 / zf;
        var xp = Math.floor(W / 2 + 24 * inv * rx);
        var yp = Math.floor(H / 2 - 11.5 * inv * ry);
        if (xp >= 0 && xp < W && yp >= 0 && yp < H) {
          var idx = xp + W * yp;
          if (inv > zbuf[idx]) {
            zbuf[idx] = inv;
            var ci = Math.max(0, Math.min(ramp.length - 1, Math.floor(lum * ramp.length)));
            out[idx] = ramp[ci];
          }
        }
      }

      if (st.shape === "torus") {
        for (var th = 0; th < 6.283; th += 0.12) {
          var ct = Math.cos(th), stt = Math.sin(th);
          for (var ph = 0; ph < 6.283; ph += 0.07) {
            var cp = Math.cos(ph), sp = Math.sin(ph);
            var R1 = 1.45 + 0.62 * ct;
            plot(R1 * cp, 0.62 * stt, R1 * sp, (ct * 0.55 + sp * 0.35 + 0.65) * 0.68);
          }
        }
      } else if (st.shape === "cube") {
        for (var u = -1; u <= 1; u += 0.12) {
          for (var v = -1; v <= 1; v += 0.12) {
            var edge = Math.abs(Math.abs(u) - 1) < 0.13 || Math.abs(Math.abs(v) - 1) < 0.13;
            var lum = edge ? 0.95 : 0.36;
            plot(u, v, 1, lum); plot(u, v, -1, lum * 0.72);
            plot(1, u, v, lum * 0.85); plot(-1, u, v, lum * 0.6);
            plot(u, 1, v, lum * 0.9); plot(u, -1, v, lum * 0.5);
          }
        }
      } else if (st.shape === "sphere") {
        for (var lat = -1.45; lat <= 1.45; lat += 0.16) {
          var cl = Math.cos(lat), sl = Math.sin(lat);
          for (var lon = 0; lon < 6.283; lon += 0.14) {
            var ring = Math.abs(lat) < 0.16 || Math.abs(lon % 1.57) < 0.15;
            plot(1.35 * cl * Math.cos(lon), 1.35 * sl, 1.35 * cl * Math.sin(lon), ring ? 0.95 : (sl * 0.3 + 0.45));
          }
        }
      } else {
        var verts = [[0,1.6,0],[0,-1.6,0],[1.4,0,0],[-1.4,0,0],[0,0,1.4],[0,0,-1.4]];
        var edges = [[0,2],[0,3],[0,4],[0,5],[1,2],[1,3],[1,4],[1,5],[2,4],[4,3],[3,5],[5,2]];
        edges.forEach(function (ed) {
          var a = verts[ed[0]], b = verts[ed[1]];
          for (var t = 0; t <= 1; t += 0.04) {
            plot(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, a[2]+(b[2]-a[2])*t, 0.92);
          }
        });
      }

      var rows = [];
      for (var y = 0; y < H; y++) rows.push(out.slice(y * W, (y + 1) * W).join(""));
      pre.textContent = rows.join("\n");
    }

    frame();
    setInterval(function () {
      if (RM || D.hidden) return;
      var rect = pre.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) return;
      if (!st.dragging) { st.A += 0.035; st.B += 0.055; }
      frame();
    }, 65);
  }
  window.CATX_SET_ASCII = function (preId, shape) {
    if (asciiEngines[preId]) asciiEngines[preId].shape = shape;
  };

  /* Mini Retro Games inside Floating Arcade Window */
  var curOsGame = "snake", osGameTimer = null;
  function startOsGame(kind) {
    curOsGame = kind;
    var cv = D.getElementById("fw-game-cv");
    var sc = D.getElementById("fw-game-score");
    if (!cv) return;
    var ctx = cv.getContext("2d");
    clearInterval(osGameTimer);
    D.querySelectorAll("[data-osgame]").forEach(function (b) { b.classList.toggle("on", b.dataset.osgame === kind); });

    if (kind === "snake") {
      var snake = [{x:8,y:7},{x:7,y:7},{x:6,y:7}], dir = {x:1,y:0}, food = {x:14,y:7}, score = 0;
      sc.textContent = "SCORE: 0";
      cv.onkeydown = null;
      window._osSnakeDir = function (dx, dy) { if (dx !== -dir.x || dy !== -dir.y) dir = {x:dx,y:dy}; };
      osGameTimer = setInterval(function () {
        if (!D.getElementById("fw-game").classList.contains("open")) return;
        var head = {x: (snake[0].x + dir.x + 20) % 20, y: (snake[0].y + dir.y + 14) % 14};
        snake.unshift(head);
        if (head.x === food.x && head.y === food.y) {
          score++; sc.textContent = "SCORE: " + score;
          food = {x: Math.floor(Math.random()*20), y: Math.floor(Math.random()*14)};
        } else snake.pop();
        ctx.fillStyle = "#070a14"; ctx.fillRect(0, 0, cv.width, cv.height);
        ctx.fillStyle = "#ffb067"; ctx.fillRect(food.x*20+2, food.y*20+2, 16, 16);
        snake.forEach(function (s, i) { ctx.fillStyle = i ? "#9ece6a" : "#7aa2f7"; ctx.fillRect(s.x*20+1, s.y*20+1, 18, 18); });
      }, 130);
    } else if (kind === "pong") {
      var bx=200, by=145, vx=3.2, vy=2.5, py=115, scoreP=0;
      sc.textContent = "BOUNCES: 0";
      cv.onpointermove = function (e) { var r = cv.getBoundingClientRect(); py = (e.clientY - r.top) * (cv.height / r.height) - 32; };
      osGameTimer = setInterval(function () {
        if (!D.getElementById("fw-game").classList.contains("open")) return;
        bx += vx; by += vy;
        if (by < 8 || by > cv.height - 8) vy = -vy;
        if (bx > cv.width - 14) vx = -Math.abs(vx);
        if (bx < 22 && by > py && by < py + 64) { vx = Math.abs(vx); scoreP++; sc.textContent = "BOUNCES: " + scoreP; }
        if (bx < 0) { bx = 200; by = 145; }
        ctx.fillStyle = "#070a14"; ctx.fillRect(0, 0, cv.width, cv.height);
        ctx.fillStyle = "#ffb067"; ctx.fillRect(10, py, 10, 64);
        ctx.fillStyle = "#7dcfff"; ctx.beginPath(); ctx.arc(bx, by, 7, 0, Math.PI*2); ctx.fill();
      }, 16);
    } else {
      var t = 0; sc.textContent = "ORBITAL LIVE";
      osGameTimer = setInterval(function () {
        if (!D.getElementById("fw-game").classList.contains("open")) return;
        t += 0.04;
        ctx.fillStyle = "#070a14"; ctx.fillRect(0, 0, cv.width, cv.height);
        ctx.fillStyle = "#ffb067"; ctx.beginPath(); ctx.arc(200, 145, 16, 0, 6.283); ctx.fill();
        for (var r = 1; r <= 3; r++) {
          ctx.strokeStyle = "rgba(122,162,247,0.45)";
          ctx.beginPath(); ctx.ellipse(200, 145, 42*r, 22*r, r*0.65, 0, 6.283); ctx.stroke();
          var ex = 200 + Math.cos(t*(2.2-r*0.4))*42*r;
          var ey = 145 + Math.sin(t*(2.2-r*0.4))*22*r;
          ctx.fillStyle = "#9ece6a"; ctx.beginPath(); ctx.arc(ex, ey, 5.5, 0, 6.283); ctx.fill();
        }
      }, 24);
    }
  }

  /* 8-Octant Triple Mascot Cursor Tracking + 9-Expression Picker */
  var EXPR_NAMES = ["HAPPY", "LOVE", "SPARKLE", "OOH!", "STAR", "CUTE", "ZZZ", "DIZZY", "JOY"];
  var curExpr = 0, petCount = 0;
  function calcCell(dx, dy, dead) {
    if (Math.hypot(dx, dy) < (dead || 34)) return [1, 1];
    var deg = Math.atan2(dy, dx) * 180 / Math.PI;
    if (deg >= -22.5 && deg < 22.5) return [2, 1];
    if (deg >= 22.5 && deg < 67.5) return [2, 2];
    if (deg >= 67.5 && deg < 112.5) return [1, 2];
    if (deg >= 112.5 && deg < 157.5) return [0, 2];
    if (deg >= -67.5 && deg < -22.5) return [2, 0];
    if (deg >= -112.5 && deg < -67.5) return [1, 0];
    if (deg >= -157.5 && deg < -112.5) return [0, 0];
    return [0, 1];
  }
  function setPose(el, col, row) {
    if (!el) return;
    el.style.backgroundPosition = (col * 50) + "% " + (row * 50) + "%";
  }

  var magnetOn = false;
  var mx = window.innerWidth / 2, my = window.innerHeight / 2;

  function initMascotsAndCursor() {
    var lastX = mx, shakeScore = 0, shakeT = 0;
    var exprTimer = null, exprActive = false;

    function updateGaze() {
      if (exprActive) return;
      [
        [D.getElementById("mascot-hero"), D.getElementById("mascot-hero-sp")],
        [D.getElementById("mascot"), D.getElementById("mascot-sp")],
        [D.getElementById("nav-cat"), D.getElementById("nav-cat-face")],
        [D.getElementById("cx-brand-cat"), D.getElementById("cx-brand-cat-sp")]
      ].forEach(function (pair) {
        if (!pair[0] || !pair[1]) return;
        var rect = pair[0].getBoundingClientRect();
        if (!rect.width) return;
        var c = calcCell(mx - (rect.left + rect.width / 2), my - (rect.top + rect.height / 2), 28);
        setPose(pair[1], c[0], c[1]);
        var lbl = D.getElementById("hero-gaze-lbl");
        if (pair[0].id === "mascot-hero" && lbl) {
          var names = {"0,0":"↖ UP-LEFT","1,0":"↑ UP","2,0":"↗ UP-RIGHT","0,1":"← LEFT","1,1":"● CENTER","2,1":"→ RIGHT","0,2":"↙ DOWN-LEFT","1,2":"↓ DOWN","2,2":"↘ DOWN-RIGHT"};
          lbl.textContent = "GAZE: " + (names[c[0]+","+c[1]] || "CENTER");
        }
      });
    }

    function applyExpr(idx, ev) {
      curExpr = ((idx % 9) + 9) % 9;
      exprActive = true;
      var col = curExpr % 3, row = Math.floor(curExpr / 3);
      [D.getElementById("mascot-hero-sp"), D.getElementById("mascot-sp"), D.getElementById("nav-cat-face"), D.getElementById("cx-brand-cat-sp")].forEach(function (sp) {
        if (!sp) return;
        sp.style.backgroundImage = "var(--sp-expr)";
        setPose(sp, col, row);
      });
      var nm = D.getElementById("nav-cat-mood");
      if (nm) nm.textContent = EXPR_NAMES[curExpr];
      var spch = D.getElementById("hero-speech");
      if (spch) { spch.textContent = "MOOD: " + EXPR_NAMES[curExpr] + " (" + petCount + "/3 PETS)"; spch.classList.add("show"); }
      if (ev && ev.clientX) burst(ev.clientX, ev.clientY, ["🐾", "💖", "✨"]);
      playChime(520 + curExpr * 36, 0.12, "triangle");
      clearTimeout(exprTimer);
      exprTimer = setTimeout(function () {
        exprActive = false;
        [D.getElementById("mascot-hero-sp"), D.getElementById("mascot-sp"), D.getElementById("nav-cat-face"), D.getElementById("cx-brand-cat-sp")].forEach(function (sp) {
          if (sp) sp.style.backgroundImage = "var(--sp-pose)";
        });
        if (nm) nm.textContent = "READY";
        updateGaze();
      }, 2800);
    }

    function onPet(ev) {
      petCount++;
      applyExpr(curExpr + 1, ev);
      if (petCount >= 3) unlockEgg("pet-3x", "Petted CAT Mascot 3×");
    }

    ["mascot-hero", "mascot", "nav-cat", "cx-brand-cat"].forEach(function (id) {
      var el = D.getElementById(id);
      if (el) el.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); onPet(e); });
    });
    var navCat = D.getElementById("nav-cat") || D.getElementById("cx-brand-cat");
    if (navCat) navCat.addEventListener("dblclick", function () { unlockEgg("nav-purr", "Double-Click Sonic Purr"); toast("PURRRR! Sonic Purr unlocked 🐾", "😺"); });
    D.addEventListener("click", function (e) {
      var eb = e.target.closest("#expr-pill [data-e]");
      if (!eb) return;
      petCount++;
      applyExpr(Number(eb.dataset.e), e);
      D.querySelectorAll("#expr-pill .eb").forEach(function (x) { x.classList.toggle("on", x === eb); });
      if (petCount >= 3) unlockEgg("pet-3x", "Petted CAT Mascot 3×");
    });

    /* Brand logo triple / 5x / long-press Easter eggs */
    var brand = D.querySelector(".cx-brand");
    if (brand) {
      var bClicks = 0, bT = null, holdT = null;
      brand.addEventListener("click", function () {
        bClicks++; clearTimeout(bT);
        bT = setTimeout(function () { bClicks = 0; }, 900);
        if (bClicks === 3) unlockEgg("logo-3x", "Triple-Tapped Brand Logo");
        if (bClicks >= 5) unlockEgg("logo-5x", "5× Logo Overload");
      });
      brand.addEventListener("pointerdown", function () {
        holdT = setTimeout(function () { unlockEgg("hold-logo", "Long-Press Supercharge"); burst(80, 36, ["⚡", "🔥", "✨"]); }, 650);
      });
      ["pointerup", "pointerleave"].forEach(function (evName) {
        brand.addEventListener(evName, function () { clearTimeout(holdT); });
      });
    }

    /* Pointer tracking + burst cursor + shake detection + Shift paw trail */
    var pawCd = 0;
    window.addEventListener("pointermove", function (e) {
      mx = e.clientX; my = e.clientY;
      R.style.setProperty("--mx", ((mx / Math.max(1, window.innerWidth)) * 2 - 1).toFixed(3));
      R.style.setProperty("--my", ((my / Math.max(1, window.innerHeight)) * 2 - 1).toFixed(3));
      updateGaze();
      if (e.shiftKey && Date.now() - pawCd > 120) {
        pawCd = Date.now();
        unlockEgg("shift-paw", "Shift+Move Paw Trail");
        burst(mx, my, ["🐾"]);
      }
      var dx = Math.abs(mx - lastX); lastX = mx;
      if (dx > 55) { shakeScore++; clearTimeout(shakeT); shakeT = setTimeout(function () { shakeScore = 0; }, 450); }
      if (shakeScore > 9) { shakeScore = 0; unlockEgg("shake", "Pointer Shake Dizzy Cat"); applyExpr(7, e); }
      if (magnetOn) {
        D.querySelectorAll(".cx-btn, .cx-dock-btn").forEach(function (el) {
          var r = el.getBoundingClientRect();
          var cx = r.left + r.width / 2, cy = r.top + r.height / 2;
          var dist = Math.hypot(mx - cx, my - cy);
          if (dist < 140) el.style.transform = "translate(" + ((mx - cx) * 0.14).toFixed(1) + "px," + ((my - cy) * 0.14).toFixed(1) + "px)";
          else el.style.transform = "";
        });
      }
    }, { passive: true });

    window.addEventListener("pointerdown", function () {
      R.dataset.curBurst = "click";
      setTimeout(function () { if (R.dataset.curBurst === "click") delete R.dataset.curBurst; }, 140);
    });
    window.addEventListener("dblclick", function () {
      R.dataset.curBurst = "dblclick";
      setTimeout(function () { if (R.dataset.curBurst === "dblclick") delete R.dataset.curBurst; }, 220);
    });
  }

  /* Dynamic Animated CAT Emoji Scrollbar (#sc-rail) + Spring Velocity Parallax */
  function initScrollRail() {
    var rail = D.getElementById("sc-rail");
    var track = D.getElementById("sc-track");
    var fill = D.getElementById("sc-fill");
    var cat = D.getElementById("sc-cat");
    var sp = D.getElementById("sc-cat-sp");
    var tip = D.getElementById("sc-tip");
    if (!rail || !track || !cat) return;

    var lastY = window.scrollY, curP = 0, tgtP = 0, vel = 0, scT = null, dragging = false;

    function applyPos() {
      var pct = Math.max(0, Math.min(1, curP)) * 100;
      cat.style.top = pct.toFixed(2) + "%";
      fill.style.height = pct.toFixed(2) + "%";
      if (tip) tip.textContent = (pct < 4 ? "TOP" : pct > 96 ? "END" : "READ") + " · " + Math.round(pct) + "%";
      if (sp) {
        var pos = "0% 0%";
        if (dragging) pos = "50% 50%";
        else if (tgtP > 0.95) pos = "50% 0%";
        else if (Math.abs(vel) > 18) pos = "50% 100%";
        else if (vel > 2) pos = "100% 100%";
        else if (vel < -2) pos = "100% 0%";
        sp.style.backgroundPosition = pos;
      }
    }

    function onScroll() {
      var max = Math.max(1, D.documentElement.scrollHeight - window.innerHeight);
      tgtP = Math.max(0, Math.min(1, window.scrollY / max));
      vel = window.scrollY - lastY;
      lastY = window.scrollY;
      R.style.setProperty("--sv-lift", Math.max(-24, Math.min(24, vel * 0.5)).toFixed(1) + "px");
      rail.classList.add("scrolling");
      clearTimeout(scT);
      scT = setTimeout(function () { rail.classList.remove("scrolling"); vel = 0; R.style.setProperty("--sv-lift", "0px"); }, 180);
    }

    function tickRail() {
      curP += (tgtP - curP) * 0.24;
      applyPos();
      requestAnimationFrame(tickRail);
    }
    requestAnimationFrame(tickRail);
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();

    function jumpClientY(cy) {
      var r = track.getBoundingClientRect();
      var ratio = Math.max(0, Math.min(1, (cy - r.top) / Math.max(1, r.height)));
      var max = Math.max(0, D.documentElement.scrollHeight - window.innerHeight);
      window.scrollTo({ top: ratio * max, behavior: "auto" });
    }
    track.addEventListener("pointerdown", function (e) {
      dragging = true; rail.classList.add("dragging"); jumpClientY(e.clientY);
    });
    window.addEventListener("pointermove", function (e) { if (dragging) jumpClientY(e.clientY); });
    window.addEventListener("pointerup", function () { dragging = false; rail.classList.remove("dragging"); });
    D.getElementById("sc-up").addEventListener("click", function () { window.scrollTo({ top: 0, behavior: "smooth" }); });
    D.getElementById("sc-dn").addEventListener("click", function () { window.scrollTo({ top: D.documentElement.scrollHeight, behavior: "smooth" }); });
  }

  /* Sliding Navigation Active Pill */
  function initSlidingNav() {
    var nav = D.getElementById("cx-main-nav");
    if (!nav) return;
    var pill = D.createElement("span");
    pill.className = "cx-nav-pill";
    nav.insertBefore(pill, nav.firstChild);
    var active = nav.querySelector('a[aria-current="page"]');
    function moveTo(el) {
      if (!el) { pill.style.opacity = "0"; return; }
      pill.style.opacity = "1";
      pill.style.width = el.offsetWidth + "px";
      pill.style.transform = "translateX(" + (el.offsetLeft - 3) + "px)";
    }
    setTimeout(function () { moveTo(active); }, 40);
    window.addEventListener("resize", function () { moveTo(active); });
    nav.querySelectorAll("a").forEach(function (a) {
      a.addEventListener("mouseenter", function () { moveTo(a); });
    });
    nav.addEventListener("mouseleave", function () { moveTo(active); });
  }

  /* Scroll Reveals & Kinetic Text Scramble */
  function initAnimations() {
    var targets = D.querySelectorAll(".cx-content, .cx-card");
    if (RM || !("IntersectionObserver" in window)) return;
    targets.forEach(function (el) { if (el.getBoundingClientRect().top > window.innerHeight * 0.92) el.classList.add("cx-reveal"); });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); }
      });
    }, { rootMargin: "0px 0px -6% 0px", threshold: 0.05 });
    D.querySelectorAll(".cx-reveal").forEach(function (el) { io.observe(el); });

    /* Kinetic wave characters on kicker (word-safe) */
    var kick = D.querySelector(".cx-hero-kicker");
    if (kick && !kick.dataset.waved) {
      kick.dataset.waved = "1";
      var words = (kick.textContent || "").trim().split(/\s+/);
      var ci = 0;
      kick.innerHTML = words.map(function (w) {
        var spans = w.split("").map(function (ch) {
          return '<span class="cw-ch" style="--ci:' + (ci++) + '">' + esc(ch) + "</span>";
        }).join("");
        ci++;
        return '<span style="white-space:nowrap">' + spans + "</span>";
      }).join(" ");
    }

    /* 0 -> N KPI count-up */
    var counters = D.querySelectorAll("[data-count]");
    if (counters.length) {
      var cio = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) {
          if (!en.isIntersecting) return;
          var el = en.target; cio.unobserve(el);
          var end = parseInt(el.dataset.count, 10) || 0;
          var suf = el.dataset.suffix || "";
          var start = performance.now(), dur = 950;
          function stepCnt(now) {
            var p = Math.min(1, (now - start) / dur);
            var eased = 1 - Math.pow(1 - p, 3);
            el.textContent = Math.round(end * eased) + suf;
            if (p < 1) requestAnimationFrame(stepCnt);
          }
          requestAnimationFrame(stepCnt);
        });
      }, { threshold: 0.25 });
      counters.forEach(function (c) { cio.observe(c); });
    }

    /* Subtle 3D tilt hover on .tilt cards */
    D.querySelectorAll(".tilt").forEach(function (card) {
      card.addEventListener("pointermove", function (e) {
        if (RM) return;
        var r = card.getBoundingClientRect();
        var px = (e.clientX - r.left) / Math.max(1, r.width) - 0.5;
        var py = (e.clientY - r.top) / Math.max(1, r.height) - 0.5;
        card.style.transform = "perspective(700px) rotateX(" + (-py * 7).toFixed(2) + "deg) rotateY(" + (px * 7).toFixed(2) + "deg) translateY(-3px)";
      });
      card.addEventListener("pointerleave", function () { card.style.transform = ""; });
    });

    /* Subtle kinetic decoder scramble on hero/main display heading */
    var hero = D.querySelector(".cx-hero-title");
    if (hero && !hero.dataset.scrambled) {
      hero.dataset.scrambled = "1";
      var orig = hero.childNodes[0] && hero.childNodes[0].nodeType === 3 ? hero.childNodes[0].nodeValue : "";
      if (orig && orig.trim().length > 4) {
        var chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#<>", step = 0, len = orig.length;
        var iv = setInterval(function () {
          step += 2;
          hero.childNodes[0].nodeValue = orig.split("").map(function (c, i) {
            return (i < step || c === " " || c === "—" || c === "-") ? c : chars[Math.floor(Math.random() * chars.length)];
          }).join("");
          if (step >= len) { hero.childNodes[0].nodeValue = orig; clearInterval(iv); }
        }, 28);
      }
    }
  }

  function toggleSecretDock() {
    var dk = D.getElementById("cx-os-dock");
    if (!dk) return;
    var open = dk.classList.toggle("unlocked");
    try { localStorage.setItem("cat-dock-open", open ? "1" : "0"); } catch (e) {}
    toast(open ? "Secret OS Dock unlocked! (Ctrl+Shift+O to hide)" : "Secret OS Dock hidden.", open ? "🔓" : "🔒");
    playChime(open ? 659.25 : 392.0, 0.14, "square");
  }
  window.CATX_TOGGLE_DOCK = toggleSecretDock;

  function applyThemeWithWipe(theme, ev) {
    var apply = function () {
      R.dataset.theme = theme;
      try { localStorage.setItem("cat-theme", theme); } catch (e) {}
      var sel = D.getElementById("cx-theme-sel");
      if (sel) sel.value = theme;
      D.querySelectorAll(".cx-tdot").forEach(function (d) { d.classList.toggle("on", d.dataset.td === theme); });
    };
    if (RM || !D.startViewTransition || !ev) { apply(); return; }
    var tr = D.startViewTransition(apply);
    tr.ready.then(function () {
      var x = ev.clientX || window.innerWidth / 2;
      var y = ev.clientY || 32;
      var rad = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
      D.documentElement.animate(
        { clipPath: ["circle(0px at " + x + "px " + y + "px)", "circle(" + rad + "px at " + x + "px " + y + "px)"] },
        { duration: 420, easing: "cubic-bezier(.22,1,.36,1)", pseudoElement: "::view-transition-new(root)" }
      );
    }).catch(function () {});
  }

  function setAspectRatio(ar) {
    var val = (ar || "auto").toLowerCase();
    if (val === "auto") delete R.dataset.aspect;
    else R.dataset.aspect = val;
    try { localStorage.setItem("cat-aspect", val); } catch (e) {}
    D.querySelectorAll("[data-ar]").forEach(function (b) { b.classList.toggle("on", b.dataset.ar === val); });
    toast("Aspect Ratio Preview: " + val.toUpperCase(), "📐");
  }
  window.CATX_SET_ASPECT = setAspectRatio;

  /* Konami Code, Secret Dock Key, Inspection Deterrence, Touch Gestures, BIOS Right-Click Menu */
  function initSecretsAndMenu() {
    try {
      var savedAr = localStorage.getItem("cat-aspect");
      if (savedAr && savedAr !== "auto") R.dataset.aspect = savedAr;
    } catch (e) {}
    D.querySelectorAll("[data-ar]").forEach(function (b) {
      b.classList.toggle("on", (R.dataset.aspect || "auto") === b.dataset.ar);
    });
    D.querySelectorAll(".cx-tdot").forEach(function (d) {
      d.classList.toggle("on", (R.dataset.theme || "tokyo") === d.dataset.td);
    });

    var konami = ["arrowup","arrowup","arrowdown","arrowdown","arrowleft","arrowright","arrowleft","arrowright","b","a"];
    var kIdx = 0, buf = "";
    D.addEventListener("keydown", function (e) {
      var lk = (e.key || "").toLowerCase();
      var inField = /INPUT|TEXTAREA|SELECT/.test((D.activeElement || {}).tagName || "");

      /* Best-effort inspection/source shortcut deterrence (keeps normal typing intact) */
      var isInspectCombo =
        e.key === "F12" ||
        (e.ctrlKey && e.shiftKey && (lk === "i" || lk === "j" || lk === "c")) ||
        (e.metaKey && e.altKey && (lk === "i" || lk === "j" || lk === "c" || lk === "u")) ||
        ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && lk === "u");
      if (isInspectCombo) {
        e.preventDefault();
        toast("CAT-BIOS: View/Inspect shortcut intercepted.", "▣");
        return;
      }

      /* Secret OS Dock Toggle: Ctrl+Shift+O or Alt+O */
      if ((e.ctrlKey && e.shiftKey && lk === "o") || (e.altKey && !e.ctrlKey && lk === "o")) {
        e.preventDefault();
        toggleSecretDock();
        return;
      }

      if (e.key === "Escape") {
        var ctxEsc = D.getElementById("ctx-menu");
        if (ctxEsc) ctxEsc.classList.remove("open");
      }

      if (window._osSnakeDir && D.getElementById("fw-game").classList.contains("open") && curOsGame === "snake") {
        if (e.key === "ArrowUp" || e.key === "w") window._osSnakeDir(0, -1);
        if (e.key === "ArrowDown" || e.key === "s") window._osSnakeDir(0, 1);
        if (e.key === "ArrowLeft" || e.key === "a") window._osSnakeDir(-1, 0);
        if (e.key === "ArrowRight" || e.key === "d") window._osSnakeDir(1, 0);
      }
      if (inField) return;
      if (lk === konami[kIdx]) {
        kIdx++;
        if (kIdx === konami.length) {
          kIdx = 0; unlockEgg("konami", "Konami Code Master"); toggleFx("disco"); openFW("fw-codex");
        }
      } else { kIdx = 0; }
      if (lk.length === 1 && /[a-z0-9]/.test(lk)) {
        buf = (buf + lk).slice(-14);
        var hits = [
          ["dock", toggleSecretDock],
          ["osbar", toggleSecretDock],
          ["matrix", function () { toggleFx("matrix"); }],
          ["chase", function () { toggleFx("chase"); }],
          ["disco", function () { toggleFx("disco"); }],
          ["crt", function () { toggleFx("crt"); }],
          ["vhs", function () { toggleFx("vhs"); }],
          ["glitch", function () { toggleFx("glitch"); }],
          ["flip", function () { toggleFx("flip"); }],
          ["zerog", function () { toggleFx("zerog"); }],
          ["fish", function () { toggleFx("fish"); }],
          ["nyan", function () { toggleFx("nyan"); }],
          ["yarn", function () { toggleFx("yarn"); }],
          ["4d", function () { toggleFx("4d"); }],
          ["meow", function () { unlockEgg("meow", "Meow Trigger"); burst(mx, my, ["🐾", "😺"]); }],
          ["kazi", function () { unlockEgg("kazi", "Creator Tribute (Kazi)"); toast("Built solo by Kazi Zillani!", "👨‍💻"); }],
          ["zillani", function () { unlockEgg("kazi", "Creator Tribute (Kazi)"); toast("Built solo by Kazi Zillani!", "👨‍💻"); }],
          ["kitty", function () { unlockEgg("kitty", "Six Kitties Salute"); toast("Qala · Sage · Mira · Aria · Dex · Nova!", "🐱"); }],
          ["qala", function () { unlockEgg("kitty", "Six Kitties Salute"); toast("Qala Notebook Mode salutes you!", "🔬"); }],
          ["bohr", function () { curOsGame = "bohr"; openFW("fw-game"); unlockEgg("bohr", "3D Quantum Bohr Orbital"); }],
          ["snake", function () { curOsGame = "snake"; openFW("fw-game"); unlockEgg("snake", "Retro Snake Pilot"); }],
          ["bios", function () { unlockEgg("bios", "BIOS Museum Booted"); location.href = "/museum/"; }],
          ["unlock", function () { unlockEgg("unlock", "Vault Master Unlock"); openFW("fw-codex"); toggleSecretDock(); }],
          ["magnet", function () { magnetOn = !magnetOn; unlockEgg("feat-magnet", "Gravity Magnet Cursor"); toast("Gravity Magnet: " + (magnetOn ? "ON" : "OFF"), "🧲"); }]
        ];
        hits.forEach(function (h) { if (buf.endsWith(h[0])) { buf = ""; h[1](); } });
      }
    });

    /* Touch swipe & 2-finger tap */
    var tx0 = 0;
    D.addEventListener("touchstart", function (e) {
      if (e.touches.length === 2) { unlockEgg("two-finger", "Two-Finger Theme Tap"); toast("Two-finger secret gesture!", "✌️"); }
      if (e.touches.length === 1) tx0 = e.touches[0].clientX;
    }, { passive: true });
    D.addEventListener("touchend", function (e) {
      if (e.changedTouches.length === 1 && Math.abs(e.changedTouches[0].clientX - tx0) > 120) {
        unlockEgg("swipe", "Sonic Horizontal Swipe");
      }
    }, { passive: true });

    /* Mobile accelerometer shake */
    var lastAcc = 0;
    window.addEventListener("devicemotion", function (e) {
      var a = e.accelerationIncludingGravity;
      if (!a) return;
      var mag = Math.abs(a.x || 0) + Math.abs(a.y || 0) + Math.abs(a.z || 0);
      if (mag > 32 && Date.now() - lastAcc > 1800) {
        lastAcc = Date.now();
        unlockEgg("mobile-shake", "Mobile Accelerometer Shake");
        toggleFx("chase");
      }
    }, { passive: true });

    /* Custom Animated Monochrome BIOS Right-Click Menu (viewport clamped) */
    var menu = D.getElementById("ctx-menu");
    D.addEventListener("contextmenu", function (e) {
      e.preventDefault();
      if (!menu) return;
      menu.style.left = "0px";
      menu.style.top = "0px";
      menu.classList.add("open");
      var mw = menu.offsetWidth || 275;
      var mh = menu.offsetHeight || 330;
      var left = Math.max(8, Math.min(window.innerWidth - mw - 8, e.clientX));
      var top = Math.max(8, Math.min(window.innerHeight - mh - 8, e.clientY));
      menu.style.left = left + "px";
      menu.style.top = top + "px";
    });
    window.addEventListener("scroll", function () { if (menu) menu.classList.remove("open"); }, { passive: true });
    D.addEventListener("click", function (e) {
      var arChip = e.target.closest("[data-ar]");
      if (arChip) {
        setAspectRatio(arChip.dataset.ar);
        if (menu && arChip.closest("#ctx-menu")) menu.classList.remove("open");
        return;
      }
      var td = e.target.closest("[data-td]");
      if (td) { applyThemeWithWipe(td.dataset.td, e); return; }
      var btn = e.target.closest("#ctx-menu [data-act]");
      if (!btn) { if (menu && !e.target.closest("#ctx-menu")) menu.classList.remove("open"); return; }
      menu.classList.remove("open");
      var a = btn.dataset.act;
      if (a === "go-docs") location.href = "/docs/";
      else if (a === "go-articles") location.href = "/articles/";
      else if (a === "go-files") location.href = "/files/";
      else if (a === "go-arcade") location.href = "/arcade/";
      else if (a === "bios") location.href = "/museum/";
      else if (a === "copy-curl") {
        if (navigator.clipboard) navigator.clipboard.writeText("cat curl cat.cli");
        toast("Copied: cat curl cat.cli", "📋");
      }
      else if (a === "toggle-dock") toggleSecretDock();
      else if (a.indexOf("fw-") === 0) openFW(a);
      else if (a === "search" && window.CATX_OPEN_SEARCH) window.CATX_OPEN_SEARCH();
    });

    /* Footer Monument, Monoliths & Warp to Top */
    D.addEventListener("click", function (e) {
      if (e.target.closest("#bot-warp-top")) {
        window.scrollTo({ top: 0, behavior: "smooth" });
        return;
      }
      if (e.target.closest("#footer-cat-monument")) {
        playChime(523.25, 0.2, "square");
        unlockEgg("feat-radio", "Lo-Fi Chiptune Synth");
        burst(e.clientX || window.innerWidth / 2, e.clientY || window.innerHeight - 140, ["🎵", "⬡", "✨"]);
        toast("CAT v1.0.0 Chiptune Monument chime!", "📻");
        return;
      }
      var ft = e.target.closest("[data-feat]");
      if (ft) {
        var f = ft.dataset.feat;
        if (f === "bohr") { curOsGame = "bohr"; openFW("fw-game"); startOsGame("bohr"); unlockEgg("bohr", "3D Quantum Bohr Orbital"); }
        else if (f === "radio") { playChime(440, 0.22, "sawtooth"); unlockEgg("feat-radio", "Lo-Fi Chiptune Synth"); toast("Chiptune Synth Ping!", "📻"); }
        else if (f === "sha256" || f === "molar" || f === "tokens" || f === "fps") { openFW("fw-sys"); }
        else if (f === "vault-shake") { unlockEgg("mobile-shake", "Mobile Accelerometer Shake"); toggleFx("chase"); }
        else if (f === "vault-unlock") { unlockEgg("unlock", "Vault Master Unlock"); openFW("fw-codex"); toggleSecretDock(); }
      }
    });

    /* System controls + FX buttons */
    D.addEventListener("click", function (e) {
      var fb = e.target.closest("[data-fx]");
      if (fb) { toggleFx(fb.dataset.fx); return; }
      var sh = e.target.closest("[data-fw-shape]");
      if (sh) {
        window.CATX_SET_ASCII("fw-ascii-pre", sh.dataset.fwShape);
        D.querySelectorAll("[data-fw-shape]").forEach(function (x) { x.classList.toggle("on", x === sh); });
        return;
      }
      var hs = e.target.closest("[data-hero-shape]");
      if (hs) {
        window.CATX_SET_ASCII("hero-ascii-pre", hs.dataset.heroShape);
        D.querySelectorAll("[data-hero-shape]").forEach(function (x) { x.classList.toggle("on", x === hs); });
        return;
      }
      var og = e.target.closest("[data-osgame]");
      if (og) { startOsGame(og.dataset.osgame); return; }
      var th = e.target.closest("[data-set-theme]");
      if (th) {
        R.dataset.theme = th.dataset.setTheme;
        try { localStorage.setItem("cat-theme", th.dataset.setTheme); } catch (er) {}
        return;
      }
      if (e.target.id === "fw-tog-cursor") toggleNativeCursor();
      if (e.target.id === "fw-tog-sfx") {
        var off = localStorage.getItem("cat-sfx") === "0";
        localStorage.setItem("cat-sfx", off ? "1" : "0");
        unlockEgg("feat-radio", "Lo-Fi Chiptune Synth");
        toast("Chiptune SFX: " + (off ? "ON" : "OFF"), "🎹");
      }
      if (e.target.id === "fw-tog-magnet") {
        magnetOn = !magnetOn; unlockEgg("feat-magnet", "Gravity Magnet Cursor");
        toast("Gravity Magnet: " + (magnetOn ? "ON" : "OFF"), "🧲");
      }
      if (e.target.id === "fw-ascii-copy" || e.target.id === "hero-ascii-copy") {
        var targetPre = D.getElementById(e.target.id === "fw-ascii-copy" ? "fw-ascii-pre" : "hero-ascii-pre");
        if (targetPre && navigator.clipboard) navigator.clipboard.writeText(targetPre.textContent);
        toast("Copied 3D ASCII frame!", "📋");
      }
    });
  }

  function toggleNativeCursor() {
    var cur = R.dataset.nativeCursor === "1";
    if (cur) delete R.dataset.nativeCursor; else R.dataset.nativeCursor = "1";
    try { localStorage.setItem("cat-native-cursor", cur ? "0" : "1"); } catch (e) {}
    toast("Custom Kawaii Cursor: " + (cur ? "ON" : "OFF"), "🐾");
  }

  /* Retro BIOS Setup Utility Controller (/museum/) */
  function initBiosMuseum() {
    var root = D.querySelector("[data-bios-root]");
    if (!root) return;
    unlockEgg("bios", "BIOS Museum Booted");
    var tabs = [].slice.call(root.querySelectorAll(".bios-tab"));
    var panes = [].slice.call(root.querySelectorAll("[data-bios-pane]"));
    var post = root.querySelector("#bios-post");
    var tIdx = 0;

    function selectTab(i) {
      tIdx = ((i % tabs.length) + tabs.length) % tabs.length;
      var key = tabs[tIdx].dataset.biosTab;
      if (key === "exit") { location.href = "/"; return; }
      tabs.forEach(function (t, j) { t.classList.toggle("on", j === tIdx); });
      panes.forEach(function (p) { p.hidden = p.dataset.biosPane !== key; });
      var firstItem = root.querySelector('[data-bios-pane="' + key + '"] .bios-item');
      if (firstItem) selectItem(firstItem);
    }

    function selectItem(btn) {
      var pane = btn.closest("[data-bios-pane]");
      if (!pane) return;
      pane.querySelectorAll(".bios-item").forEach(function (x) { x.classList.toggle("on", x === btn); });
      var help = root.querySelector("#bios-inspector");
      if (!help) return;
      var img = btn.dataset.img
        ? '<figure class="bios-shot" data-shot-title="' + esc(btn.dataset.title || "Screenshot") + '">' +
            '<div class="cx-shot-bar">' +
              '<div class="fw-lights" role="group" aria-label="Window controls">' +
                '<button type="button" class="cx-fw-btn close" data-win-act="close" aria-label="Close window" title="Close">×</button>' +
                '<button type="button" class="cx-fw-btn min" data-win-act="min" aria-label="Minimize window" title="Minimize">−</button>' +
                '<button type="button" class="cx-fw-btn max" data-win-act="max" aria-label="Zoom window" aria-pressed="false" title="Zoom">↗</button>' +
              '</div>' +
              '<span class="cx-shot-title">⬡ ' + esc(btn.dataset.title || "Screenshot") + '</span>' +
              '<button type="button" class="fw-paw-btn cx-term-paw" data-win-act="float" aria-label="Float window" title="Float / Dock window">' +
                '<svg class="cx-ic-sm" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="7" cy="9.5" r="2.1"/><circle cx="12" cy="6.8" r="2.2"/><circle cx="17" cy="9.5" r="2.1"/><path d="M12 11.8c-3.1 0-5.4 2.1-5.4 4.5 0 1.8 1.4 3 3.2 3 1 0 1.6-.4 2.2-.4s1.2.4 2.2.4c1.8 0 3.2-1.2 3.2-3 0-2.4-2.3-4.5-5.4-4.5z"/></svg>' +
              '</button>' +
            '</div>' +
            '<div class="cx-shot-media"><img src="' + esc(btn.dataset.img) + '" alt="' + esc(btn.dataset.title || "") + '"></div>' +
          '</figure>'
        : "";
      help.innerHTML =
        '<div style="color:#ffff55;font-weight:800;margin-bottom:6px">▸ ' + esc(btn.dataset.title || "") + '</div>' +
        '<div style="color:#55ffff;font-size:11.5px;margin-bottom:10px">' + esc(btn.dataset.meta || "") + '</div>' +
        '<p style="margin:0 0 10px;line-height:1.6;color:#f5f7ff">' + esc(btn.dataset.desc || "") + '</p>' +
        (btn.dataset.artifact ? '<div style="color:#9ece6a;font-size:11.5px;border-top:1px dotted #4a5cb8;padding-top:8px">' + esc(btn.dataset.artifact) + '</div>' : "") +
        img;
    }

    tabs.forEach(function (t, i) { t.addEventListener("click", function () { selectTab(i); }); });
    root.addEventListener("click", function (e) {
      var it = e.target.closest(".bios-item");
      if (it) selectItem(it);
      if (e.target.id === "bios-replay-post" && post) {
        post.hidden = false;
        setTimeout(function () { post.hidden = true; }, 2200);
      }
      if (e.target.id === "bios-skip-post" && post) post.hidden = true;
    });
    D.addEventListener("keydown", function (e) {
      if (/INPUT|TEXTAREA|SELECT/.test((D.activeElement || {}).tagName || "")) return;
      if (e.key === "ArrowRight") selectTab(tIdx + 1);
      else if (e.key === "ArrowLeft") selectTab(tIdx - 1);
      else if (e.key === "F2" && post) { e.preventDefault(); post.hidden = false; setTimeout(function () { post.hidden = true; }, 2200); }
      else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        var visPane = root.querySelector("[data-bios-pane]:not([hidden])");
        if (!visPane) return;
        var items = [].slice.call(visPane.querySelectorAll(".bios-item"));
        if (!items.length) return;
        var cur = items.findIndex(function (x) { return x.classList.contains("on"); });
        var next = e.key === "ArrowDown" ? (cur + 1) % items.length : (cur - 1 + items.length) % items.length;
        selectItem(items[next]);
      }
    });
    selectTab(0);
    if (post && !RM) setTimeout(function () { post.hidden = true; }, 1600);
  }

  /* Live FPS meter for System Monitor */
  function initFpsMeter() {
    var f = 0, last = performance.now();
    function loop(now) {
      f++;
      if (now - last >= 1000) {
        var el = D.getElementById("fw-fps");
        if (el) el.textContent = f + " fps";
        f = 0; last = now;
      }
      requestAnimationFrame(loop);
    }
    requestAnimationFrame(loop);
  }

  /* OFFLINE-ONLY Monochrome Black & White Retro BIOS Theme (never selectable online) */
  function initOfflineBiosTheme() {
    var banner = D.getElementById("cx-offline-banner");
    if (!banner) {
      banner = D.createElement("div");
      banner.id = "cx-offline-banner";
      banner.setAttribute("role", "status");
      banner.setAttribute("aria-live", "polite");
      banner.textContent = "CAT-BIOS v1.0.0 // OFFLINE MONOCHROME MODE — NETWORK DISCONNECTED";
      D.body.insertBefore(banner, D.body.firstChild);
    }
    function syncOnline() {
      var off = navigator.onLine === false;
      R.classList.toggle("is-offline", off);
      if (off) R.dataset.offline = "1";
      else delete R.dataset.offline;
      var mt = D.getElementById("cx-meta-theme");
      if (mt) {
        var mc = { tokyo: "#0c0e16", day: "#f4f3ee", amber: "#120d06", green: "#06110a", synth: "#140826" };
        mt.content = off ? "#000000" : (mc[R.dataset.theme || "tokyo"] || "#0c0e16");
      }
    }
    window.addEventListener("offline", syncOnline);
    window.addEventListener("online", syncOnline);
    syncOnline();
  }

  /* Custom Dynamic Parallax Boot Loader & Top/Bottom Pull-to-Refresh */
  function initBootAndPullRefresh() {
    var bl = D.getElementById("cx-boot-loader");
    var fill = D.getElementById("cx-bl-fill");
    var lbl = D.getElementById("cx-bl-lbl");
    var pctEl = D.getElementById("cx-bl-pct");
    function setPct(n) {
      var v = Math.max(0, Math.min(100, Math.round(n)));
      if (fill) fill.style.width = v + "%";
      if (pctEl) pctEl.textContent = v + "%";
    }
    function hideLoader() {
      if (!bl || bl.classList.contains("done")) return;
      setPct(100);
      if (lbl) lbl.textContent = navigator.onLine === false ? "CAT-BIOS READY · OFFLINE" : "READY";
      setTimeout(function () { bl.classList.add("done"); }, RM ? 10 : 180);
    }
    if (bl) {
      var phases = ["BOOTING KERNEL · v1.0.0", "LOADING MODULES", "SYNCING PARALLAX UI", "READY"];
      var pIdx = 0;
      setPct(18);
      var pTimer = setInterval(function () {
        pIdx++;
        setPct(Math.min(94, 18 + pIdx * 26));
        if (lbl && phases[pIdx]) lbl.textContent = phases[pIdx];
        if (pIdx >= 3) clearInterval(pTimer);
      }, RM ? 10 : 140);
      window.addEventListener("pointermove", function (e) {
        if (bl.classList.contains("done")) return;
        bl.style.setProperty("--lx", ((e.clientX / Math.max(1, window.innerWidth)) * 2 - 1).toFixed(3));
        bl.style.setProperty("--ly", ((e.clientY / Math.max(1, window.innerHeight)) * 2 - 1).toFixed(3));
      }, { passive: true });
      if (D.readyState === "complete") hideLoader();
      else {
        window.addEventListener("load", hideLoader, { once: true });
        setTimeout(hideLoader, 900);
      }
    }

    var ptrTop = D.getElementById("cx-ptr-top");
    var ptrBot = D.getElementById("cx-ptr-bot");
    if (!ptrTop || !ptrBot) return;

    var THRESH = 78, MAX_PULL = 136;
    var active = null, startY = 0, startX = 0, pullDist = 0, reloading = false;
    var ringLen = 88;

    function updatePtr(el, dist, isTop) {
      var ratio = Math.max(0, Math.min(1, dist / THRESH));
      el.style.setProperty("--pull", dist.toFixed(1) + "px");
      el.style.setProperty("--prog", ratio.toFixed(3));
      el.style.height = dist.toFixed(1) + "px";
      el.classList.toggle("active", dist > 6);
      el.classList.toggle("armed", ratio >= 1);
      var fg = el.querySelector(".cx-ptr-ring .fg");
      if (fg) fg.style.strokeDashoffset = String(ringLen * (1 - ratio));
      var l = el.querySelector(".cx-ptr-lbl");
      if (l) {
        if (reloading) l.textContent = "RELOADING CATX...";
        else if (ratio >= 1) l.textContent = "RELEASE TO RELOAD";
        else l.textContent = isTop ? "PULL TO REFRESH" : "PULL UP TO REFRESH";
      }
    }

    function resetPtr() {
      active = null; pullDist = 0;
      [ptrTop, ptrBot].forEach(function (el) {
        el.classList.remove("active", "armed");
        el.style.height = "0px";
        el.style.setProperty("--pull", "0px");
        el.style.setProperty("--prog", "0");
      });
    }

    function triggerReload() {
      if (reloading) return;
      reloading = true;
      if (bl) {
        bl.classList.remove("done");
        if (fill) fill.style.width = "62%";
        if (lbl) lbl.textContent = "RELOADING CATX...";
      }
      setTimeout(function () { location.reload(); }, RM ? 40 : 280);
    }

    D.addEventListener("touchstart", function (e) {
      if (reloading || e.touches.length !== 1) return;
      if (D.querySelector(".fw.is-dragging, .cx-floated.is-dragging")) return;
      startY = e.touches[0].clientY;
      startX = e.touches[0].clientX;
      pullDist = 0;
      active = null;
    }, { passive: true });

    D.addEventListener("touchmove", function (e) {
      if (reloading || e.touches.length !== 1) return;
      var dy = e.touches[0].clientY - startY;
      var dx = Math.abs(e.touches[0].clientX - startX);
      if (dx > Math.abs(dy) + 12 && !active) return;
      var maxScroll = Math.max(0, D.documentElement.scrollHeight - window.innerHeight);
      if (!active) {
        if (window.scrollY <= 1 && dy > 10) active = "top";
        else if (window.scrollY >= maxScroll - 2 && dy < -10) active = "bot";
      }
      if (!active) return;
      var raw = active === "top" ? Math.max(0, dy) : Math.max(0, -dy);
      pullDist = Math.min(MAX_PULL, raw * 0.58);
      if (active === "top") updatePtr(ptrTop, pullDist, true);
      else updatePtr(ptrBot, pullDist, false);
    }, { passive: true });

    D.addEventListener("touchend", function () {
      if (!active) return;
      if (pullDist >= THRESH) {
        updatePtr(active === "top" ? ptrTop : ptrBot, THRESH + 14, active === "top");
        triggerReload();
      } else {
        resetPtr();
      }
    }, { passive: true });

    /* Also expose subtle desktop wheel-overscroll trigger at exact top/bottom edges */
    var wheelAcc = 0, wheelT = null;
    window.addEventListener("wheel", function (e) {
      if (reloading || D.querySelector(".cx-modal-back.open")) return;
      var maxScroll = Math.max(0, D.documentElement.scrollHeight - window.innerHeight);
      var atTop = window.scrollY <= 0 && e.deltaY < 0;
      var atBot = window.scrollY >= maxScroll - 1 && e.deltaY > 0;
      if (!atTop && !atBot) { wheelAcc = 0; return; }
      wheelAcc = Math.min(MAX_PULL, wheelAcc + Math.min(34, Math.abs(e.deltaY) * 0.35));
      if (atTop) updatePtr(ptrTop, wheelAcc, true);
      else updatePtr(ptrBot, wheelAcc, false);
      clearTimeout(wheelT);
      wheelT = setTimeout(function () {
        if (wheelAcc >= THRESH) triggerReload();
        else { wheelAcc = 0; resetPtr(); }
      }, 220);
    }, { passive: true });
  }

  /* Custom Animated Text Selection Highlight Pill */
  function initSelectionPill() {
    if (D.getElementById("cx-sel-pill")) return;
    var pill = D.createElement("button");
    pill.type = "button";
    pill.id = "cx-sel-pill";
    pill.setAttribute("aria-label", "Copy selected text");
    pill.innerHTML = '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg><span>COPY</span>';
    D.body.appendChild(pill);

    function hide() { pill.classList.remove("show"); }
    function check() {
      var sel = window.getSelection ? window.getSelection() : null;
      var txt = sel ? sel.toString().trim() : "";
      if (!txt || txt.length < 2 || /INPUT|TEXTAREA/.test((D.activeElement || {}).tagName || "")) {
        hide();
        return;
      }
      try {
        var r = sel.getRangeAt(0).getBoundingClientRect();
        if (!r || (!r.width && !r.height)) { hide(); return; }
        var left = Math.max(12, Math.min(window.innerWidth - 94, r.left + r.width / 2 - 42));
        var top = Math.max(10, r.top - 40);
        pill.style.left = left + "px";
        pill.style.top = top + "px";
        pill.dataset.txt = txt;
        pill.classList.add("show");
      } catch (e) { hide(); }
    }
    pill.addEventListener("pointerdown", function (e) { e.preventDefault(); });
    pill.addEventListener("click", function () {
      var txt = pill.dataset.txt || "";
      if (txt && navigator.clipboard) navigator.clipboard.writeText(txt).catch(function () {});
      toast("Copied selection!", "📋");
      hide();
    });
    D.addEventListener("selectionchange", function () { clearTimeout(pill._t); pill._t = setTimeout(check, 90); });
    window.addEventListener("scroll", hide, { passive: true });
    D.addEventListener("keydown", function (e) { if (e.key === "Escape") hide(); });
  }

  D.addEventListener("DOMContentLoaded", function () {
    initOfflineBiosTheme();
    initBootAndPullRefresh();
    initSelectionPill();
    injectShell();
    initWindowManager();
    initFloatingShell();
    initMascotsAndCursor();
    initScrollRail();
    initSlidingNav();
    initAnimations();
    initSecretsAndMenu();
    initBiosMuseum();
    initFpsMeter();
    updateEggBadge();
    if (D.getElementById("hero-ascii-pre")) startAsciiEngine("hero-ascii-pre", "cube");
  });
})();
