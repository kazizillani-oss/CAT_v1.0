/* ============================================================================
 * FATTY CAT OS Runtime Controller (cat-os.js)
 * - Draggable + 8-way Resizeable OS Windows with macOS Traffic Lights
 * - Custom Fluffy Paw Cursor State Engine + Click Ripples
 * - Multi-Era Theme Vibes + Apple Liquid Glass Mesh Parallax
 * - Interactive catsh Terminal Shell + Playable Snake / Breakout / Matrix
 * - Fake Retro BIOS CMOS Utility + Gestures + Global Shortcuts
 * ============================================================================ */
(function () {
  'use strict';

  const VIBE_ORDER = [
    { id: 'cat-terminal', label: 'CAT Terminal' },
    { id: 'liquid-glass', label: 'Liquid Glass' },
    { id: 'retro-terminal', label: 'Retro CRT' },
    { id: 'editorial-brutal', label: 'Brutalist' },
    { id: 'retro-90s', label: '90s OS' },
    { id: 'retro-80s', label: '80s Neon' },
    { id: 'retro-70s', label: '70s Amber' },
    { id: 'retro-2000s', label: '2000s Aqua' },
  ];

  const FORTUNES = [
    'Meow #01: Clean diffs compile faster than clever hacks.',
    'Meow #02: Your CWD is sacred. CAT CLI never hijacks it.',
    'Meow #03: Press Alt+T anytime to pop open catsh with retro mini-games.',
    'Meow #04: Try `play snake` or `play matrix` inside catsh.',
    'Meow #05: 8085 Assembly meets 200+ LLMs inside one tiny terminal.',
    'Meow #06: Paws on keyboard — press Alt+L to travel from 1970s to Liquid Glass.',
  ];

  let topZ = 140;
  const termHistory = [];
  let termHistIdx = -1;
  let activeGameLoop = null;
  let activeGameStop = null;
  let audioCtx = null;

  function beep(freq = 660, dur = 0.05, type = 'square') {
    if (!CAT_OS.sfxEnabled) return;
    try {
      audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = type;
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.035, audioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + dur);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start();
      osc.stop(audioCtx.currentTime + dur);
    } catch (_) {}
  }

  const CAT_OS = {
    vibe: localStorage.getItem('cat-os-vibe') || 'cat-terminal',
    pawEnabled: localStorage.getItem('cat-os-paw') !== 'false',
    scanlines: localStorage.getItem('cat-os-scanlines') !== 'false',
    meshEnabled: localStorage.getItem('cat-os-mesh') !== 'false',
    sfxEnabled: localStorage.getItem('cat-os-sfx') === 'true',
    savedBounds: {},

    init() {
      this.applyVibe(this.vibe, false);
      this.applyCursorMode(this.pawEnabled, false);
      this.applyScanlines(this.scanlines, false);
      this.applyMesh(this.meshEnabled, false);
      this.bindWindows();
      this.bindCursorsAndParallax();
      this.bindShortcuts();
      this.bindGestures();
      this.syncBiosReadout();
      document.addEventListener('click', (e) => {
        const menu = document.getElementById('cat-cli-menu-dropdown');
        if (menu && menu.classList.contains('open') &&
            !e.target.closest('#cat-cli-menu-dropdown') &&
            !e.target.closest('#cat-hamburger-btn')) {
          this.closeCliMenu();
        }
      });
    },

    toggleCliMenu() {
      const menu = document.getElementById('cat-cli-menu-dropdown');
      const btn = document.getElementById('cat-hamburger-btn');
      if (!menu) return;
      const opening = !menu.classList.contains('open');
      menu.classList.toggle('open', opening);
      if (btn) {
        btn.setAttribute('aria-expanded', String(opening));
        btn.textContent = opening ? '✕' : '≡';
      }
      beep(540, 0.03, 'triangle');
    },

    closeCliMenu() {
      const menu = document.getElementById('cat-cli-menu-dropdown');
      const btn = document.getElementById('cat-hamburger-btn');
      if (menu) menu.classList.remove('open');
      if (btn) {
        btn.setAttribute('aria-expanded', 'false');
        btn.textContent = '≡';
      }
    },

    toggleDockTray() {
      document.body.classList.toggle('cat-show-dock');
    },

    toggleStatsOverview() {
      const conv = document.getElementById('cct-conversation');
      if (conv) conv.classList.toggle('show-overview');
    },

    // ─── THEME & VISUAL ENGINE ───────────────────────────────────────────────
    applyVibe(vibeId, save = true) {
      const match = VIBE_ORDER.find(v => v.id === vibeId) || VIBE_ORDER[0];
      this.vibe = match.id;
      document.documentElement.dataset.catVibe = match.id;
      const isLightVibe = match.id === 'editorial-brutal' || match.id === 'retro-2000s' || match.id === 'retro-90s';
      document.documentElement.classList.toggle('cct-light-theme', isLightVibe);
      if (save) localStorage.setItem('cat-os-vibe', match.id);
      const badge = document.getElementById('cat-vibe-label');
      if (badge) badge.textContent = match.label;
      this.syncBiosReadout();
      beep(520, 0.04, 'triangle');
    },

    cycleVibe() {
      const idx = VIBE_ORDER.findIndex(v => v.id === this.vibe);
      const next = VIBE_ORDER[(idx + 1) % VIBE_ORDER.length];
      this.applyVibe(next.id);
      window.FATTY?.showToast?.(`Theme: ${next.label}`, 'info');
    },

    applyCursorMode(enabled, save = true) {
      this.pawEnabled = Boolean(enabled);
      document.documentElement.classList.toggle('cat-paw-cursor', this.pawEnabled);
      if (save) localStorage.setItem('cat-os-paw', String(this.pawEnabled));
      const btn = document.getElementById('cat-paw-toggle-btn');
      if (btn) btn.textContent = this.pawEnabled ? '🐾 Paws' : '↖ Std';
      this.syncBiosReadout();
    },

    togglePawCursor() {
      this.applyCursorMode(!this.pawEnabled);
    },

    applyScanlines(enabled, save = true) {
      this.scanlines = Boolean(enabled);
      document.documentElement.classList.toggle('cat-no-scanlines', !this.scanlines);
      if (save) localStorage.setItem('cat-os-scanlines', String(this.scanlines));
      this.syncBiosReadout();
    },

    applyMesh(enabled, save = true) {
      this.meshEnabled = Boolean(enabled);
      const mesh = document.getElementById('cat-liquid-mesh');
      if (mesh) mesh.style.display = this.meshEnabled ? '' : 'none';
      if (save) localStorage.setItem('cat-os-mesh', String(this.meshEnabled));
      this.syncBiosReadout();
    },

    toggleSfx() {
      this.sfxEnabled = !this.sfxEnabled;
      localStorage.setItem('cat-os-sfx', String(this.sfxEnabled));
      if (this.sfxEnabled) beep(784, 0.08, 'sine');
      this.syncBiosReadout();
    },

    // ─── OS WINDOW MANAGER (DRAG + 8-WAY RESIZE + TRAFFIC LIGHTS) ───────────
    bindWindows() {
      document.querySelectorAll('.cat-os-window').forEach(win => {
        win.addEventListener('mousedown', () => this.focusWindow(win.id));

        const titlebar = win.querySelector('.cat-os-titlebar');
        if (titlebar) {
          titlebar.addEventListener('dblclick', (e) => {
            if (e.target.closest('button')) return;
            this.maximizeWindow(win.id);
          });
          titlebar.addEventListener('mousedown', (e) => {
            if (e.button !== 0 || e.target.closest('button')) return;
            if (win.classList.contains('maximized')) return;
            e.preventDefault();
            this.focusWindow(win.id);
            document.documentElement.classList.add('cat-window-dragging');
            const rect = win.getBoundingClientRect();
            const startX = e.clientX;
            const startY = e.clientY;
            const origL = rect.left;
            const origT = rect.top;

            const onMove = (ev) => {
              const nl = Math.max(0, Math.min(window.innerWidth - 120, origL + (ev.clientX - startX)));
              const nt = Math.max(42, Math.min(window.innerHeight - 80, origT + (ev.clientY - startY)));
              win.style.left = `${nl}px`;
              win.style.top = `${nt}px`;
            };
            const onUp = () => {
              document.documentElement.classList.remove('cat-window-dragging');
              window.removeEventListener('mousemove', onMove);
              window.removeEventListener('mouseup', onUp);
            };
            window.addEventListener('mousemove', onMove);
            window.addEventListener('mouseup', onUp);
          });
        }

        // 8-way edge/corner resizing
        win.querySelectorAll('.cat-rz').forEach(handle => {
          handle.addEventListener('mousedown', (e) => {
            if (e.button !== 0 || win.classList.contains('maximized')) return;
            e.preventDefault();
            e.stopPropagation();
            this.focusWindow(win.id);
            const dir = handle.dataset.dir || '';
            const rect = win.getBoundingClientRect();
            const startX = e.clientX;
            const startY = e.clientY;
            const minW = 320;
            const minH = 220;

            const onMove = (ev) => {
              const dx = ev.clientX - startX;
              const dy = ev.clientY - startY;
              let l = rect.left;
              let t = rect.top;
              let w = rect.width;
              let h = rect.height;

              if (dir.includes('e')) w = Math.max(minW, Math.min(window.innerWidth - l - 6, rect.width + dx));
              if (dir.includes('s')) h = Math.max(minH, Math.min(window.innerHeight - t - 6, rect.height + dy));
              if (dir.includes('w')) {
                let nw = Math.max(minW, rect.width - dx);
                l = rect.left + (rect.width - nw);
                if (l < 4) { nw -= (4 - l); l = 4; }
                w = nw;
              }
              if (dir.includes('n')) {
                const nh = Math.max(minH, rect.height - dy);
                t = Math.max(42, rect.top + (rect.height - nh));
                h = rect.bottom - t;
              }
              win.style.left = `${l}px`;
              win.style.top = `${t}px`;
              win.style.width = `${w}px`;
              win.style.height = `${h}px`;
            };
            const onUp = () => {
              window.removeEventListener('mousemove', onMove);
              window.removeEventListener('mouseup', onUp);
            };
            window.addEventListener('mousemove', onMove);
            window.addEventListener('mouseup', onUp);
          });
        });
      });
    },

    focusWindow(winId) {
      const win = document.getElementById(winId);
      if (!win) return;
      topZ += 1;
      win.style.zIndex = String(topZ);
    },

    openWindow(winId, portalPage) {
      const win = document.getElementById(winId);
      if (!win) return;
      win.classList.add('open');
      win.classList.remove('minimized');
      this.focusWindow(winId);
      this.updateDockIndicators();
      beep(620, 0.04, 'sine');

      if (winId === 'cat-win-portal') {
        this.navigatePortal(portalPage || 'intro');
      } else if (winId === 'cat-win-terminal') {
        setTimeout(() => document.getElementById('catsh-input')?.focus(), 40);
      } else if (winId === 'cat-win-arcade') {
        const frame = document.getElementById('cat-arcade-iframe');
        if (frame && !frame.getAttribute('src')) {
          frame.setAttribute('src', '/arcade/index.html');
        }
      }
    },

    closeWindow(winId) {
      const win = document.getElementById(winId);
      if (!win) return;
      win.classList.remove('open', 'minimized', 'maximized');
      if (winId === 'cat-win-terminal') this.stopGame();
      this.updateDockIndicators();
      beep(340, 0.04, 'triangle');
    },

    minimizeWindow(winId) {
      const win = document.getElementById(winId);
      if (!win) return;
      win.classList.add('minimized');
      this.updateDockIndicators();
      beep(420, 0.04, 'sine');
    },

    maximizeWindow(winId) {
      const win = document.getElementById(winId);
      if (!win) return;
      const isMax = win.classList.toggle('maximized');
      if (!isMax && this.savedBounds[winId]) {
        Object.assign(win.style, this.savedBounds[winId]);
      } else if (isMax) {
        this.savedBounds[winId] = {
          left: win.style.left,
          top: win.style.top,
          width: win.style.width,
          height: win.style.height,
        };
      }
      this.focusWindow(winId);
      beep(740, 0.04, 'triangle');
    },

    toggleWindow(winId) {
      const win = document.getElementById(winId);
      if (!win) return;
      if (!win.classList.contains('open') || win.classList.contains('minimized')) {
        this.openWindow(winId);
      } else {
        this.minimizeWindow(winId);
      }
    },

    updateDockIndicators() {
      document.querySelectorAll('[data-win-target]').forEach(el => {
        const win = document.getElementById(el.dataset.winTarget);
        const running = win && win.classList.contains('open');
        el.classList.toggle('is-running', Boolean(running));
      });
    },

    navigatePortal(section = 'intro') {
      const frame = document.getElementById('cat-portal-iframe');
      if (!frame) return;
      const targetUrl = `/site.html?embed=1#${encodeURIComponent(section)}`;
      if (frame.getAttribute('data-current') !== targetUrl) {
        frame.setAttribute('data-current', targetUrl);
        frame.setAttribute('src', targetUrl);
      }
      document.querySelectorAll('.cat-portal-embed-nav button[data-portal-sec]').forEach(b => {
        b.classList.toggle('active', b.dataset.portalSec === section);
      });
    },

    // ─── CATSH TERMINAL SHELL & EASTER EGG GAMES ─────────────────────────────
    termPrint(line = '') {
      const out = document.getElementById('catsh-output');
      if (!out) return;
      out.textContent += (out.textContent ? '\n' : '') + line;
      out.scrollTop = out.scrollHeight;
    },

    async submitTerm(rawCmd) {
      const inp = document.getElementById('catsh-input');
      const cmd = (rawCmd !== undefined ? rawCmd : (inp ? inp.value : '')).trim();
      if (!cmd) return;
      if (inp && rawCmd === undefined) inp.value = '';
      termHistory.unshift(cmd);
      termHistIdx = -1;
      this.termPrint(`cat@os:~$ ${cmd}`);

      const lower = cmd.toLowerCase();
      const parts = cmd.split(/\s+/);
      const head = parts[0].toLowerCase();

      if (head === 'clear' || head === 'cls') {
        const out = document.getElementById('catsh-output');
        if (out) out.textContent = '';
        return;
      }
      if (head === 'exit' || head === 'quit') {
        this.closeWindow('cat-win-terminal');
        return;
      }
      if (head === 'help' || cmd === '?' || lower === 'man cat') {
        this.termPrint([
          'catsh v1.0.0 — Built-in OS & CLI Commands:',
          '  cat --version | cat agent list | cat lab  (live backend CAT CLI)',
          '  play snake     — Play retro Fatty CAT Snake inside terminal',
          '  play breakout  — Play retro Paw Breakout mini-game',
          '  play matrix    — Matrix digital phosphor rain screensaver',
          '  neofetch       — Display CAT OS system specs & artwork',
          '  theme <name>   — liquid-glass | retro-terminal | editorial-brutal | 90s | 80s | 70s | 2000s',
          '  open <page>    — intro | starter | docs | install | articles | about | credits | arcade',
          '  bios           — Launch Retro CMOS BIOS Utility',
          '  cursor on|off  — Toggle custom fluffy Fatty Cat paw cursors',
          '  fortune | sudo meow | clear | exit',
        ].join('\n'));
        return;
      }
      if (head === 'neofetch' || head === 'sysinfo') {
        this.termPrint([
          `   /\\_/\\    cat@fatty-os`,
          `  ( o.o )   --------------`,
          `   > ^ <    OS: CAT OS v1.0.0 (Liquid + CRT Hybrid)`,
          `            Theme: ${this.vibe}`,
          `            Cursors: ${this.pawEnabled ? '26 Fluffy Paw Sprites (Active)' : 'System Default'}`,
          `            Screen: ${window.innerWidth}x${window.innerHeight}px`,
          `            IDE Mode: ${document.getElementById('cct-header-ws-name')?.textContent || 'Cloud'}`,
        ].join('\n'));
        return;
      }
      if (head === 'fortune') {
        this.termPrint(FORTUNES[Math.floor(Math.random() * FORTUNES.length)]);
        return;
      }
      if (lower === 'sudo meow' || head === 'meow') {
        beep(880, 0.08, 'sine');
        setTimeout(() => beep(660, 0.1, 'sine'), 90);
        this.termPrint('  /\\_/\\\n ( ^.^ )  >> [ROOT GRANTED] *purrs at 4.8 GHz* <<');
        return;
      }
      if (head === 'bios') {
        this.openBios();
        return;
      }
      if (head === 'cursor' && parts[1]) {
        this.applyCursorMode(parts[1].toLowerCase() !== 'off');
        this.termPrint(`Custom paw cursors: ${this.pawEnabled ? 'ENABLED' : 'DISABLED'}`);
        return;
      }
      if (head === 'theme' && parts[1]) {
        const arg = parts[1].toLowerCase();
        const found = VIBE_ORDER.find(v => v.id.includes(arg) || v.label.toLowerCase().includes(arg));
        if (found) {
          this.applyVibe(found.id);
          this.termPrint(`Switched OS theme to ${found.label} (${found.id})`);
        } else {
          this.termPrint('Available themes: ' + VIBE_ORDER.map(v => v.id).join(', '));
        }
        return;
      }
      if (head === 'open' && parts[1]) {
        const pg = parts[1].toLowerCase();
        if (pg === 'arcade') { this.openWindow('cat-win-arcade'); return; }
        if (pg === 'docs') { this.openWindow('cat-win-portal', 'documentation'); return; }
        if (pg === 'install') { this.openWindow('cat-win-portal', 'installation'); return; }
        this.openWindow('cat-win-portal', pg);
        return;
      }
      if (head === 'play' || head === 'game') {
        const g = (parts[1] || 'snake').toLowerCase();
        this.startMiniGame(g);
        return;
      }
      if (head === 'stop' && activeGameStop) {
        this.stopGame();
        this.termPrint('Mini-game stopped.');
        return;
      }

      // Live backend execution (/api/cli/exec or /api/command)
      try {
        document.documentElement.classList.add('cat-busy');
        const isCatCmd = /^(cat|catx|cct)\b/i.test(cmd);
        const endpoint = isCatCmd ? '/api/cli/exec' : '/api/command';
        const payload = isCatCmd ? { command: cmd } : { cmd };
        const res = await fetch(endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        const txt = data.output || data.stdout || data.stderr || data.detail || '(done)';
        this.termPrint(txt);
      } catch (err) {
        this.termPrint(`Error: ${err.message}`);
      } finally {
        document.documentElement.classList.remove('cat-busy');
      }
    },

    handleTermKey(e) {
      if (e.key === 'Enter') {
        e.preventDefault();
        this.submitTerm();
      } else if (e.key === 'ArrowUp' && termHistory.length) {
        e.preventDefault();
        termHistIdx = Math.min(termHistory.length - 1, termHistIdx + 1);
        e.target.value = termHistory[termHistIdx];
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        termHistIdx = Math.max(-1, termHistIdx - 1);
        e.target.value = termHistIdx >= 0 ? termHistory[termHistIdx] : '';
      }
    },

    stopGame() {
      if (activeGameLoop) {
        clearInterval(activeGameLoop);
        cancelAnimationFrame(activeGameLoop);
        activeGameLoop = null;
      }
      if (activeGameStop) {
        activeGameStop();
        activeGameStop = null;
      }
      document.getElementById('catsh-game-stage')?.classList.remove('active');
    },

    startMiniGame(kind = 'snake') {
      this.stopGame();
      const stage = document.getElementById('catsh-game-stage');
      const canvas = document.getElementById('catsh-game-canvas');
      const scoreEl = document.getElementById('catsh-game-score');
      if (!stage || !canvas) return;
      stage.classList.add('active');
      const ctx = canvas.getContext('2d');
      canvas.width = 360;
      canvas.height = 220;

      if (kind === 'matrix') {
        const cols = 30;
        const drops = Array(cols).fill(1);
        if (scoreEl) scoreEl.textContent = 'MATRIX RAIN · Type "stop" or click ✕';
        activeGameLoop = setInterval(() => {
          ctx.fillStyle = 'rgba(7, 9, 15, 0.14)';
          ctx.fillRect(0, 0, canvas.width, canvas.height);
          ctx.fillStyle = '#9ece6a';
          ctx.font = '12px monospace';
          drops.forEach((y, i) => {
            const ch = 'CAT01アイウエオﾊﾐﾋｰｳｼﾅﾓﾆ'[Math.floor(Math.random() * 20)];
            ctx.fillText(ch, i * 12, y * 12);
            if (y * 12 > canvas.height && Math.random() > 0.96) drops[i] = 0;
            drops[i] += 1;
          });
        }, 55);
        this.termPrint('Matrix rain started! Click Stop to end.');
        return;
      }

      if (kind === 'breakout' || kind === 'bricks') {
        let px = 140;
        let bx = 180, by = 140, dx = 2.6, dy = -2.6;
        let score = 0;
        const bricks = [];
        for (let r = 0; r < 4; r++) {
          for (let c = 0; c < 8; c++) {
            bricks.push({ x: 14 + c * 42, y: 18 + r * 18, alive: true, color: ['#ff6b6b', '#ffd166', '#9ece6a', '#7dcfff'][r] });
          }
        }
        const onMove = (ev) => {
          const rect = canvas.getBoundingClientRect();
          px = Math.max(0, Math.min(canvas.width - 76, ev.clientX - rect.left - 38));
        };
        canvas.addEventListener('mousemove', onMove);
        activeGameStop = () => canvas.removeEventListener('mousemove', onMove);
        activeGameLoop = setInterval(() => {
          ctx.fillStyle = '#090c14';
          ctx.fillRect(0, 0, canvas.width, canvas.height);
          bx += dx; by += dy;
          if (bx < 6 || bx > canvas.width - 6) dx = -dx;
          if (by < 6) dy = -dy;
          if (by > canvas.height - 18 && bx >= px && bx <= px + 76) {
            dy = -Math.abs(dy);
            beep(580, 0.03);
          }
          if (by > canvas.height + 10) { bx = 180; by = 130; dy = -2.6; score = Math.max(0, score - 5); }
          bricks.forEach(b => {
            if (!b.alive) return;
            ctx.fillStyle = b.color;
            ctx.fillRect(b.x, b.y, 38, 12);
            if (bx > b.x && bx < b.x + 38 && by > b.y && by < b.y + 12) {
              b.alive = false; dy = -dy; score += 10; beep(780, 0.04);
            }
          });
          ctx.fillStyle = '#e0af68';
          ctx.fillRect(px, canvas.height - 14, 76, 8);
          ctx.fillStyle = '#ffffff';
          ctx.beginPath(); ctx.arc(bx, by, 5, 0, Math.PI * 2); ctx.fill();
          if (scoreEl) scoreEl.textContent = `PAW BREAKOUT · Score: ${score} · Move pointer to steer`;
        }, 20);
        this.termPrint('Paw Breakout started! Move mouse inside game canvas.');
        return;
      }

      // Default: Fatty CAT Snake
      const grid = 15;
      const cols = Math.floor(canvas.width / grid);
      const rows = Math.floor(canvas.height / grid);
      let snake = [{ x: 8, y: 7 }, { x: 7, y: 7 }, { x: 6, y: 7 }];
      let dir = { x: 1, y: 0 };
      let food = { x: 14, y: 7 };
      let score = 0;

      const onKey = (ev) => {
        const k = ev.key.toLowerCase();
        if ((k === 'arrowup' || k === 'w') && dir.y === 0) { dir = { x: 0, y: -1 }; ev.preventDefault(); }
        else if ((k === 'arrowdown' || k === 's') && dir.y === 0) { dir = { x: 0, y: 1 }; ev.preventDefault(); }
        else if ((k === 'arrowleft' || k === 'a') && dir.x === 0) { dir = { x: -1, y: 0 }; ev.preventDefault(); }
        else if ((k === 'arrowright' || k === 'd') && dir.x === 0) { dir = { x: 1, y: 0 }; ev.preventDefault(); }
      };
      window.addEventListener('keydown', onKey);
      this.snakeTurn = (dx, dy) => {
        if (dx !== 0 && dir.x === 0) dir = { x: dx, y: 0 };
        if (dy !== 0 && dir.y === 0) dir = { x: 0, y: dy };
      };
      activeGameStop = () => window.removeEventListener('keydown', onKey);

      activeGameLoop = setInterval(() => {
        const head = {
          x: (snake[0].x + dir.x + cols) % cols,
          y: (snake[0].y + dir.y + rows) % rows,
        };
        if (snake.some(s => s.x === head.x && s.y === head.y)) {
          snake = [{ x: 8, y: 7 }, { x: 7, y: 7 }, { x: 6, y: 7 }];
          dir = { x: 1, y: 0 };
          score = 0;
          beep(220, 0.12, 'sawtooth');
        } else {
          snake.unshift(head);
          if (head.x === food.x && head.y === food.y) {
            score += 10;
            beep(880, 0.05, 'triangle');
            food = { x: Math.floor(Math.random() * cols), y: Math.floor(Math.random() * rows) };
          } else {
            snake.pop();
          }
        }
        ctx.fillStyle = '#090c14';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.fillStyle = '#ffb86c';
        ctx.fillRect(food.x * grid + 2, food.y * grid + 2, grid - 4, grid - 4);
        snake.forEach((seg, i) => {
          ctx.fillStyle = i === 0 ? '#7dcfff' : '#9ece6a';
          ctx.fillRect(seg.x * grid + 1, seg.y * grid + 1, grid - 2, grid - 2);
        });
        if (scoreEl) scoreEl.textContent = `CAT SNAKE · Score: ${score} · Arrows/WASD`;
      }, 115);
      this.termPrint('Fatty CAT Snake started! Use Arrow keys or WASD.');
    },

    // ─── FAKE RETRO BIOS SETUP UTILITY ───────────────────────────────────────
    openBios() {
      const el = document.getElementById('cat-bios-overlay');
      if (!el) return;
      this.syncBiosReadout();
      el.classList.add('open');
      beep(920, 0.08, 'square');
    },

    closeBios() {
      document.getElementById('cat-bios-overlay')?.classList.remove('open');
      beep(460, 0.05, 'triangle');
    },

    syncBiosReadout() {
      const vEl = document.getElementById('bios-val-vibe');
      const pEl = document.getElementById('bios-val-paw');
      const sEl = document.getElementById('bios-val-scan');
      const mEl = document.getElementById('bios-val-mesh');
      const aEl = document.getElementById('bios-val-sfx');
      if (vEl) vEl.textContent = `[${this.vibe}]`;
      if (pEl) pEl.textContent = this.pawEnabled ? '[26 Paw Sprites]' : '[System]';
      if (sEl) sEl.textContent = this.scanlines ? '[ON]' : '[OFF]';
      if (mEl) mEl.textContent = this.meshEnabled ? '[Animated]' : '[Off]';
      if (aEl) aEl.textContent = this.sfxEnabled ? '[Enabled]' : '[Muted]';
    },

    // ─── CURSORS, PARALLAX, SHORTCUTS & GESTURES ─────────────────────────────
    bindCursorsAndParallax() {
      window.addEventListener('mousedown', (e) => {
        document.documentElement.classList.add('cat-mouse-down');
        if (this.pawEnabled && e.target) {
          const r = document.createElement('span');
          r.className = 'cat-paw-ripple';
          r.style.left = `${e.clientX}px`;
          r.style.top = `${e.clientY}px`;
          document.body.appendChild(r);
          setTimeout(() => r.remove(), 380);
        }
      }, { passive: true });
      window.addEventListener('mouseup', () => {
        document.documentElement.classList.remove('cat-mouse-down');
      }, { passive: true });
      window.addEventListener('dblclick', () => {
        document.documentElement.classList.add('cat-dbl-click');
        setTimeout(() => document.documentElement.classList.remove('cat-dbl-click'), 320);
      }, { passive: true });

      window.addEventListener('pointermove', (e) => {
        const px = ((e.clientX / Math.max(window.innerWidth, 1)) - 0.5) * 30;
        const py = ((e.clientY / Math.max(window.innerHeight, 1)) - 0.5) * 30;
        document.documentElement.style.setProperty('--parallax-x', `${px.toFixed(1)}px`);
        document.documentElement.style.setProperty('--parallax-y', `${py.toFixed(1)}px`);
      }, { passive: true });
    },

    bindShortcuts() {
      window.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
          if (document.getElementById('cat-bios-overlay')?.classList.contains('open')) {
            this.closeBios();
            return;
          }
          if (document.getElementById('cat-win-shortcuts')?.classList.contains('open')) {
            this.closeWindow('cat-win-shortcuts');
            return;
          }
        }
        if (e.altKey && !e.ctrlKey) {
          const k = e.key.toLowerCase();
          if (k === 't') { e.preventDefault(); this.toggleWindow('cat-win-terminal'); }
          else if (k === 'p') { e.preventDefault(); this.toggleWindow('cat-win-portal'); }
          else if (k === 'g') { e.preventDefault(); this.toggleWindow('cat-win-arcade'); }
          else if (k === 'b') { e.preventDefault(); this.openBios(); }
          else if (k === 'l') { e.preventDefault(); this.cycleVibe(); }
          else if (k === 'h') { e.preventDefault(); this.toggleWindow('cat-win-shortcuts'); }
        }
        if ((e.ctrlKey || e.metaKey) && e.key === '/') {
          e.preventDefault();
          this.toggleWindow('cat-win-shortcuts');
        }
      });
    },

    bindGestures() {
      let sx = 0, sy = 0;
      document.addEventListener('touchstart', (e) => {
        if (e.touches && e.touches[0]) {
          sx = e.touches[0].clientX;
          sy = e.touches[0].clientY;
        }
      }, { passive: true });
      document.addEventListener('touchend', (e) => {
        if (!e.changedTouches || !e.changedTouches[0]) return;
        const dx = e.changedTouches[0].clientX - sx;
        const dy = e.changedTouches[0].clientY - sy;
        if (sy > window.innerHeight - 90 && dy < -60 && Math.abs(dx) < 55) {
          this.openWindow('cat-win-terminal');
        }
      }, { passive: true });
    },
  };

  window.CAT_OS = CAT_OS;
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => CAT_OS.init());
  } else {
    CAT_OS.init();
  }
})();
