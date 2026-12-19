/* CATX v1.0.0 Hub Runtime: Themes, Universal Search (Ctrl+K), Sim Terminal,
   Architecture Explorer, Smart File Preview, ToC Spy & Accessibility */
(function () {
  "use strict";
  var D = document, R = D.documentElement;
  var THEME_KEY = "cat-theme";
  var THEMES = ["tokyo", "day", "amber", "green", "synth"];

  function applyTheme(t) {
    if (THEMES.indexOf(t) < 0) t = "tokyo";
    R.dataset.theme = t;
    try { localStorage.setItem(THEME_KEY, t); } catch (e) {}
    var mt = D.getElementById("cx-meta-theme");
    if (mt) {
      var mc = { tokyo: "#0c0e16", day: "#f4f3ee", amber: "#120d06", green: "#06110a", synth: "#140826" };
      mt.content = navigator.onLine === false ? "#000000" : (mc[t] || "#0c0e16");
    }
    var sel = D.getElementById("cx-theme-sel");
    if (sel) sel.value = t;
    var tbtn = D.getElementById("tb-light-toggle");
    if (tbtn) {
      tbtn.innerHTML = t === "day"
        ? '<svg class="cx-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
        : '<svg class="cx-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>';
      tbtn.setAttribute("aria-pressed", String(t === "day"));
    }
  }

  try {
    var saved = localStorage.getItem(THEME_KEY);
    if (saved) applyTheme(saved);
    else if (window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches && !R.dataset.theme) {
      applyTheme("day");
    }
  } catch (e) {}

  D.addEventListener("DOMContentLoaded", function () {
    var sel = D.getElementById("cx-theme-sel");
    if (sel) {
      sel.value = R.dataset.theme || "tokyo";
      sel.addEventListener("change", function () { applyTheme(sel.value); });
    }
    var tbtn = D.getElementById("tb-light-toggle");
    if (tbtn) {
      tbtn.addEventListener("click", function () {
        applyTheme((R.dataset.theme || "tokyo") === "day" ? "tokyo" : "day");
      });
    }

    /* Mobile navigation & docs sidebar toggles */
    var mobBtn = D.getElementById("cx-mob-nav-btn");
    var mobNav = D.getElementById("cx-main-nav");
    if (mobBtn && mobNav) {
      mobBtn.addEventListener("click", function () {
        var on = mobNav.classList.toggle("open");
        mobBtn.setAttribute("aria-expanded", String(on));
      });
    }
    var sideBtn = D.getElementById("cx-side-toggle");
    var sideBar = D.getElementById("cx-sidebar");
    if (sideBtn && sideBar) {
      sideBtn.addEventListener("click", function () {
        var on = sideBar.classList.toggle("open");
        sideBtn.setAttribute("aria-expanded", String(on));
      });
    }

    initCopyButtons();
    initHeadingAnchors();
    initProgressAndToc();
    initUniversalSearch();
    initSimTerminals();
    initArchExplorer();
    initFilesLibrary();
    registerOfflineSW();
  });

  function registerOfflineSW() {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(function () {});
    }
  }

  function esc(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function copyText(text, btn) {
    if (!text) return;
    function done(ok) {
      if (!btn) return;
      var orig = btn.dataset.origLabel || btn.textContent;
      btn.dataset.origLabel = orig;
      btn.textContent = ok ? "Copied ✓" : "Copy failed";
      setTimeout(function () { btn.textContent = orig; }, 1400);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { fallbackCopy(text, done); });
    } else {
      fallbackCopy(text, done);
    }
  }

  function fallbackCopy(text, cb) {
    try {
      var ta = D.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      D.body.appendChild(ta);
      ta.select();
      cb(D.execCommand("copy"));
      D.body.removeChild(ta);
    } catch (e) { cb(false); }
  }

  function initCopyButtons() {
    D.addEventListener("click", function (e) {
      var btn = e.target.closest("[data-copy-target], .cx-copy-btn");
      if (!btn) return;
      var box = btn.closest(".cx-code");
      if (btn.dataset.copyText) {
        copyText(btn.dataset.copyText, btn);
      } else if (box) {
        var pre = box.querySelector("pre");
        if (pre) copyText(pre.textContent, btn);
      }
    });
  }

  function initHeadingAnchors() {
    D.querySelectorAll(".cx-content h2[id], .cx-content h3[id]").forEach(function (h) {
      if (h.querySelector(".h-anchor")) return;
      var a = D.createElement("a");
      a.className = "h-anchor";
      a.href = "#" + h.id;
      a.textContent = "#";
      a.setAttribute("aria-label", "Link to section " + h.textContent.trim());
      a.addEventListener("click", function () {
        copyText(location.origin + location.pathname + "#" + h.id);
      });
      h.appendChild(a);
    });
  }

  function initProgressAndToc() {
    var bar = D.getElementById("read-progress");
    var toc = D.getElementById("cx-toc-links");
    if (bar) {
      window.addEventListener("scroll", function () {
        var max = D.documentElement.scrollHeight - window.innerHeight;
        var pct = max > 0 ? Math.min(100, Math.max(0, (window.scrollY / max) * 100)) : 0;
        bar.style.width = pct.toFixed(1) + "%";
      }, { passive: true });
    }
    if (toc) {
      var heads = [].slice.call(D.querySelectorAll(".cx-content h2[id], .cx-content h3[id]"));
      heads.forEach(function (h) {
        var a = D.createElement("a");
        a.href = "#" + h.id;
        a.textContent = h.textContent.replace(/#$/, "").trim();
        if (h.tagName === "H3") a.style.paddingLeft = "16px";
        toc.appendChild(a);
      });
      if (heads.length && "IntersectionObserver" in window) {
        var links = [].slice.call(toc.querySelectorAll("a"));
        var io = new IntersectionObserver(function (entries) {
          entries.forEach(function (en) {
            if (en.isIntersecting) {
              var id = "#" + en.target.id;
              links.forEach(function (l) { l.classList.toggle("active", l.getAttribute("href") === id); });
            }
          });
        }, { rootMargin: "-20% 0px -65% 0px" });
        heads.forEach(function (h) { io.observe(h); });
      }
    }
  }

  /* Universal Search Modal (Ctrl+K / Cmd+K) */
  function initUniversalSearch() {
    var back = D.getElementById("catx-search-modal");
    if (!back) {
      back = D.createElement("div");
      back.id = "catx-search-modal";
      back.className = "cx-modal-back";
      back.setAttribute("role", "dialog");
      back.setAttribute("aria-modal", "true");
      back.setAttribute("aria-label", "Universal CATX Search");
      back.innerHTML =
        '<div class="cx-modal">' +
          '<div class="cx-modal-head">' +
            '<span class="mono" style="color:var(--accent);font-weight:700">⌘K</span>' +
            '<input id="cx-sr-in" type="search" placeholder="Search docs, articles, files, CLI commands, releases, FAQ..." autocomplete="off">' +
            '<button type="button" class="cx-copy-btn" id="cx-sr-close">ESC</button>' +
          '</div>' +
          '<div class="cx-modal-tabs" id="cx-sr-tabs">' +
            '<button type="button" class="cx-modal-tab on" data-cat="all">All</button>' +
            '<button type="button" class="cx-modal-tab" data-cat="doc">Docs</button>' +
            '<button type="button" class="cx-modal-tab" data-cat="article">Articles</button>' +
            '<button type="button" class="cx-modal-tab" data-cat="file">Files</button>' +
            '<button type="button" class="cx-modal-tab" data-cat="command">Commands</button>' +
            '<button type="button" class="cx-modal-tab" data-cat="release">Releases</button>' +
            '<button type="button" class="cx-modal-tab" data-cat="faq">FAQ</button>' +
          '</div>' +
          '<div class="cx-modal-body" id="cx-sr-res"></div>' +
        '</div>';
      D.body.appendChild(back);
    }

    var inp = D.getElementById("cx-sr-in");
    var res = D.getElementById("cx-sr-res");
    var tabs = D.getElementById("cx-sr-tabs");
    var catFilter = "all";
    var items = null;
    var activeIdx = 0;

    function loadIndex(cb) {
      if (items !== null) return cb(items);
      fetch("/hub/search-index.json")
        .then(function (r) { return r.json(); })
        .then(function (data) { items = Array.isArray(data) ? data : []; cb(items); })
        .catch(function () { items = []; cb(items); });
    }

    function highlight(txt, q) {
      var safe = esc(txt);
      if (!q) return safe;
      var parts = q.trim().split(/\s+/).filter(Boolean).slice(0, 4);
      parts.forEach(function (w) {
        var re = new RegExp("(" + w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "ig");
        safe = safe.replace(re, "<mark>$1</mark>");
      });
      return safe;
    }

    function render() {
      loadIndex(function (list) {
        var q = (inp.value || "").trim().toLowerCase();
        var filtered = list.filter(function (it) {
          if (catFilter !== "all" && it.cat !== catFilter) return false;
          if (!q) return true;
          var hay = (it.title + " " + (it.summary || "") + " " + (it.tags || "")).toLowerCase();
          return q.split(/\s+/).every(function (w) { return hay.indexOf(w) > -1; });
        }).slice(0, 32);

        if (!filtered.length) {
          res.innerHTML =
            '<div style="padding:28px;text-align:center;color:var(--muted)">' +
              '<div class="mono" style="font-size:14px;color:var(--ink);margin-bottom:6px">No matching entries found</div>' +
              '<div style="font-size:12.5px">Try searching <code>cwd</code>, <code>kitties</code>, <code>mcp</code>, <code>install</code>, <code>v1.0.0</code>, or switch category tabs above.</div>' +
            '</div>';
          return;
        }
        activeIdx = Math.min(activeIdx, filtered.length - 1);
        res.innerHTML = filtered.map(function (it, idx) {
          return '<a class="cx-sr-item' + (idx === activeIdx ? " active" : "") + '" href="' + esc(it.url) + '" data-idx="' + idx + '">' +
            '<div><div class="mono" style="font-weight:700;font-size:13px">' + highlight(it.title, q) + '</div>' +
            '<div style="font-size:12px;color:var(--muted)">' + highlight(it.summary || "", q) + '</div></div>' +
            '<span class="cx-pill">' + esc(it.cat.toUpperCase()) + '</span>' +
          '</a>';
        }).join("");
      });
    }

    function openSearch() {
      back.classList.add("open");
      activeIdx = 0;
      render();
      setTimeout(function () { inp.focus(); inp.select(); }, 20);
    }
    function closeSearch() { back.classList.remove("open"); }
    window.CATX_OPEN_SEARCH = openSearch;

    D.querySelectorAll("[data-open-search], #cx-search-btn, #cmdk-btn").forEach(function (el) {
      el.addEventListener("click", openSearch);
    });
    D.getElementById("cx-sr-close").addEventListener("click", closeSearch);
    back.addEventListener("click", function (e) { if (e.target === back) closeSearch(); });
    tabs.addEventListener("click", function (e) {
      var b = e.target.closest(".cx-modal-tab");
      if (!b) return;
      catFilter = b.dataset.cat;
      activeIdx = 0;
      tabs.querySelectorAll(".cx-modal-tab").forEach(function (x) { x.classList.toggle("on", x === b); });
      render();
    });
    inp.addEventListener("input", function () { activeIdx = 0; render(); });
    inp.addEventListener("keydown", function (e) {
      var rows = [].slice.call(res.querySelectorAll(".cx-sr-item"));
      if (e.key === "Escape") { closeSearch(); return; }
      if (!rows.length) return;
      if (e.key === "ArrowDown") { e.preventDefault(); activeIdx = (activeIdx + 1) % rows.length; }
      else if (e.key === "ArrowUp") { e.preventDefault(); activeIdx = (activeIdx - 1 + rows.length) % rows.length; }
      else if (e.key === "Enter") { e.preventDefault(); rows[activeIdx].click(); return; }
      rows.forEach(function (r, i) { r.classList.toggle("active", i === activeIdx); });
      rows[activeIdx].scrollIntoView({ block: "nearest" });
    });

    D.addEventListener("keydown", function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        openSearch();
      } else if (e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test((D.activeElement || {}).tagName || "")) {
        e.preventDefault();
        openSearch();
      }
    });
  }

  /* Safe Simulated CAT Terminal */
  function initSimTerminals() {
    var RESPONSES = {
      help: "Simulated CAT CLI v1.0.0 Commands (does not execute OS commands):\n  cat                   -> Launch CAT in the active directory (CWD-first)\n  cat --version         -> CAT v1.0.0 [final] (PyPI cct-cli)\n  cat --doctor          -> Environment, CWD, Python & 207-provider check\n  cat --debug           -> Read-only workspace and OS app-data diagnostics\n  cat update --check    -> Read-only GitHub Release tag v1.0 status check\n  /mode aria            -> Switch to Aria (Build Agent · /mode build)\n  /mode qala            -> Switch to Qala (Notebook · 40 formulas & SymPy)\n  /mode mira            -> Switch to Mira (Plan · read-only architecture)\n  /providers            -> Summarize 207 registered AI provider adapters\n  /skills               -> Summarize 40 bundled agent skills & 6 MCP presets\n  cat curl              -> Demo built-in REST client output\n  cat brew doctor       -> Demo cross-platform package bridge report\n  cat sudo --status     -> Demo privilege elevation read-only status\n  /cwd                  -> Explain CWD-first project isolation rules\n  clear                 -> Clear simulated terminal buffer",
      "cat --version": "CAT v1.0.0 (Final Release · Coding Agent Terminal · PyPI cct-cli)",
      "cat -v": "CAT v1.0.0 (Final Release · Coding Agent Terminal · PyPI cct-cli)",
      "cat": "⬡ CAT CLI v1.0.0 — Initializing workspace...\n  Active Working Directory : D:\\Projects\\my-python-app  (preserved!)\n  OS App-Data Directory    : %LOCALAPPDATA%\\CCT          (isolated)\n  Default Agent Kitty      : Aria (/mode build · Ask Every Time)\n  Loaded Project Rules     : ./AGENTS.md (sanitized · data-only)\n  Status                   : Ready. Type /help for slash commands.",
      "cat --doctor": "=== CAT v1.0.0 Read-Only Doctor (Simulated Preview) ===\n  [OK] Python runtime      3.12.x (>=3.10 supported)\n  [OK] CWD preservation    Detached from install dir; targets user folder\n  [OK] Provider registry   207 provider configs (206 in model catalog)\n  [OK] Bundled skills      40 verified skills + ATTRIBUTIONS notices\n  [OK] Themes              61 terminal palettes loaded\n  [OK] Release channel     v1.0.0 (Final Completed Release)\n  Changes state: False (read-only)",
      "cat --debug": "CAT DIAGNOSTIC ENVIRONMENT (SIMULATED)\n  Command           : cat --debug\n  Automation Safety : read-only (changes_state=False)\n  CAT Version       : 1.0.0\n  App-Data Root     : Windows:%LOCALAPPDATA%\\CCT | Linux:~/.config/cct | macOS:~/Library/Application Support/CCT\n  GitHub Repo       : https://github.com/kazizillani-oss/CAT_v1.0",
      "cat update --check": "Checking CAT Releases (Simulated Read-Only Check)...\n  Installed Version : 1.0.0\n  Latest Version    : 1.0.0 (tag: v1.0, published 2026-12-13)\n  Update Available  : NO (Final completed release — no further feature releases planned)",
      "/mode aria": "Switched active Kitty -> Aria (Build Mode · /mode build)\n  Permissions follow active safety mode (ask | restricted | full).",
      "/mode qala": "Switched active Kitty -> Qala (Notebook Mode · /mode notebook)\n  Loaded: 40 symbolic formulas (solver.py), Gaussian balancer (reactionsim.py), 36 elements (atomsim.py).",
      "/mode mira": "Switched active Kitty -> Mira (Plan Mode · /mode plan)\n  Read-only workspace inspection enabled — architecture & roadmap only.",
      "/providers": "Registered Providers: 207 in calc_terminal/aicore.py (206 in model.ALL_PROVIDERS)\n  Primary adapters : OpenAI, Anthropic, Gemini, Ollama (local/offline), Groq, OpenRouter\n  Resilience       : Backup chain cooldown (20s), (connect, idle) timeouts, live cancel support.",
      "/skills": "Bundled Skills: 40 built-in SKILL.md modules + 6 MCP presets\n  MCP Presets : mcp-sqlite, mcp-postgres, mcp-filesystem, mcp-git, mcp-brave, mcp-context-stream",
      "cat curl": "[SIMULATED] GET https://api.github.com/zen -> HTTP 200 OK (64ms)\n  \"Practicality beats purity.\"",
      "cat brew doctor": "[SIMULATED] CAT Universal Package Bridge\n  macOS/Linux -> native brew | Windows -> winget/scoop/choco/pip bridge\n  CAT Cellar  -> ~/.cat/brew/cellar.json · Toolchain Ready",
      "cat sudo --status": "[SIMULATED] Privilege status: standard user (non-elevated)\n  Safety contract: read-only status check; changes_state=False",
      "/cwd": "CWD-First Workspace Resolution:\n  1. Launching `cat` from any folder keeps that folder as the active workspace.\n  2. Source-repo self-launch no longer blocks access or forces folder changes.\n  3. User state/cache stays in OS app-data dir, never polluting project repos."
    };

    D.querySelectorAll("[data-cat-term]").forEach(function (root) {
      var out = root.querySelector(".cx-term-out");
      var inp = root.querySelector("input");
      var chips = root.querySelector(".cx-term-chips");
      var hist = [], hIdx = -1;
      function appendLine(txt) {
        out.textContent += txt + "\n";
        out.scrollTop = out.scrollHeight;
      }
      function exec(raw) {
        var cmd = (raw || "").trim();
        if (!cmd) return;
        hist.unshift(cmd); hIdx = -1;
        appendLine("❯ " + cmd);
        if (cmd === "clear") { out.textContent = "[SIMULATED BROWSER PREVIEW — does not execute shell commands]\n"; return; }
        var key = cmd.replace(/^cat\s+curl\s+.+$/i, "cat curl").toLowerCase();
        var rep = RESPONSES[key] || RESPONSES[cmd.toLowerCase()];
        if (rep) appendLine(rep);
        else appendLine("Simulated command not mapped: \"" + cmd + "\". Type `help` for supported demo commands.");
      }
      if (chips) {
        chips.addEventListener("click", function (e) {
          var b = e.target.closest("[data-cmd]");
          if (b) exec(b.dataset.cmd);
        });
      }
      if (inp) {
        inp.addEventListener("keydown", function (e) {
          if (e.key === "Enter") {
            var v = inp.value; inp.value = ""; exec(v);
          } else if (e.key === "ArrowUp" && hist.length) {
            e.preventDefault();
            hIdx = Math.min(hist.length - 1, hIdx + 1);
            inp.value = hist[hIdx];
          } else if (e.key === "ArrowDown") {
            e.preventDefault();
            hIdx = Math.max(-1, hIdx - 1);
            inp.value = hIdx >= 0 ? hist[hIdx] : "";
          }
        });
      }
    });
  }

  /* Interactive Architecture Explorer */
  function initArchExplorer() {
    var LAYERS = {
      core: {
        title: "01 · CLI Entry & CWD Workspace Engine",
        beginner: "When you run `cat` in any terminal folder, CAT binds straight to that folder while storing your private configs safely inside your OS user profile.",
        dev: "calc_terminal/cli.py -> first_run.data_dir() -> workspace.py. Isolates %LOCALAPPDATA%\\CCT, ~/.config/cct, ~/Library/Application Support/CCT. Enforces command safety contracts (read-only vs state-changing).",
        modules: ["calc_terminal/cli.py", "calc_terminal/first_run.py", "calc_terminal/workspace.py", "calc_terminal/identity.py"]
      },
      agents: {
        title: "02 · Agent Runtime & Six Specialized Kitties",
        beginner: "Switch between 6 purpose-built assistants: Qala (math/science), Sage (research), Mira (read-only planning), Aria (coding), Dex (debugging), and Nova (autonomous tools).",
        dev: "calc_terminal/ai_modes.py defines KITTIES_META & MODE_META; agents/catalog.py registers 22 AgentSpecs; session.py maintains immutable Turn.mode_snapshot and session forks (fork_upto); eventbus.py decouples turn events.",
        modules: ["calc_terminal/ai_modes.py", "calc_terminal/agent.py", "calc_terminal/agents/", "calc_terminal/session.py"]
      },
      providers: {
        title: "03 · Multi-Provider AI & Resilience Layer",
        beginner: "Connect OpenAI, Anthropic, Gemini, Groq, OpenRouter, or run offline with local Ollama models without restarting your session.",
        dev: "calc_terminal/aicore.py registers 207 providers (206 in model.ALL_PROVIDERS). Implements (connect, idle) timeout tuples, 20s provider cooldowns, exponential backoff, live HTTP socket cancellation, and backup failover hooks.",
        modules: ["calc_terminal/aicore.py", "calc_terminal/model.py", "calc_terminal/providers/", "calc_terminal/ollama_catalog.py"]
      },
      safety: {
        title: "04 · Permissions, Rules & AST Sandbox",
        beginner: "Mutating tools follow `Ask Every Time`, `Restricted` patch review, or `Full Access`. Project instructions cannot silently turn off security gates.",
        dev: "calc_terminal/permissions.py tracks MUTATING_KEYS; project_rules.py screens AGENTS.md/CAT.md against _OVERRIDE_PATTERNS; security_scanner.py runs Python AST checks; sandbox.py applies POSIX resource.setrlimit.",
        modules: ["calc_terminal/permissions.py", "calc_terminal/project_rules.py", "calc_terminal/security_scanner.py", "calc_terminal/sandbox.py"]
      },
      science: {
        title: "05 · Scientific & Calculation Engine",
        beginner: "CAT started as a chemistry and math workspace: balance reactions, inspect step-by-step rate equations, visualize Bloch spheres, and compute formulas.",
        dev: "calc_terminal/solver.py (40 FORMULA_LIBRARY items, 12 CONSTANTS), derivations.py (5 step-by-step derivations), reactionsim.py (Fraction null-space solver + RK4 ODEs), atomsim.py (36 elements), sim3d.py & scires.py.",
        modules: ["calc_terminal/solver.py", "calc_terminal/reactionsim.py", "calc_terminal/atomsim.py", "calc_terminal/scires.py"]
      },
      tools: {
        title: "06 · Native CLI Utilities & File Watcher",
        beginner: "Built-in cross-platform curl, brew, and sudo subcommands mean HTTP testing, package installs, and elevation work across Windows, macOS, and Linux.",
        dev: "Exposed both via `cat <tool>` and standalone scripts (`cat-curl`, `cat-brew`, `cat-sudo`), alongside watchdog filesystem monitoring (`fs_watcher.py`) and embedded live preview (`browser/preview.py`).",
        modules: ["calc_terminal/commands/", "calc_terminal/fs_watcher.py", "calc_terminal/browser/"]
      },
      ext: {
        title: "07 · MCP Client, 40 Skills & VS Code Bridge",
        beginner: "Extend CAT with 6 built-in Model Context Protocol presets, 40 curated skills, or launch CAT inside VS Code with one command.",
        dev: "calc_terminal/mcp.py implements JSON-RPC 2.0 local & remote transports + 6 presets; skills/builtin/ holds 40 SKILL.md packages (ATTRIBUTIONS.md); cat-cli/ ships the VS Code extension.",
        modules: ["calc_terminal/mcp.py", "calc_terminal/skills/builtin/", "calc_terminal/extensions.py", "cat-cli/package.json"]
      },
      dist: {
        title: "08 · Multi-Channel Distribution & Web Portal",
        beginner: "Install via PyPI (`cct-cli`), PowerShell (`irm`), POSIX `curl`, Homebrew, Windows Setup (`CAT-Setup.exe`), npm wrapper, or Arch `PKGBUILD`.",
        dev: "pyproject.toml (cct-cli 1.0.0), install.ps1, install.sh, packaging/paru/PKGBUILD, packages/cat-cli/, and Vercel FastAPI/static site (`api/index.py` + `public/`).",
        modules: ["pyproject.toml", "install.ps1", "install.sh", "vercel.json"]
      }
    };

    D.querySelectorAll("[data-arch-explorer]").forEach(function (root) {
      var detail = root.querySelector(".cx-arch-detail");
      function selectLayer(key) {
        var info = LAYERS[key];
        if (!info || !detail) return;
        root.querySelectorAll(".cx-arch-node").forEach(function (b) {
          b.setAttribute("aria-selected", String(b.dataset.layer === key));
        });
        function inlineHtml(s) {
          return esc(s).replace(/`([^`]+)`/g, "<code>$1</code>");
        }
        detail.innerHTML =
          '<h3 style="margin:0 0 8px;color:var(--accent)">' + esc(info.title) + '</h3>' +
          '<p style="margin:0 0 8px"><strong>Beginner View:</strong> ' + inlineHtml(info.beginner) + '</p>' +
          '<p style="margin:0 0 12px;color:var(--muted)"><strong>Developer Internals:</strong> ' + inlineHtml(info.dev) + '</p>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap">' +
          info.modules.map(function (m) { return '<code class="cx-pill">' + esc(m) + '</code>'; }).join("") +
          '</div>';
      }
      root.addEventListener("click", function (e) {
        var b = e.target.closest(".cx-arch-node");
        if (b) selectLayer(b.dataset.layer);
      });
      selectLayer("core");
    });
  }

  /* Files Library & Smart File Previewer */
  function initFilesLibrary() {
    var host = D.getElementById("cx-files-host");
    if (!host) return;
    var qIn = D.getElementById("cx-files-q");
    var catRow = D.getElementById("cx-files-cats");
    var catFilter = "all";
    var allFiles = [];

    var pBack = D.getElementById("catx-preview-modal");
    if (!pBack) {
      pBack = D.createElement("div");
      pBack.id = "catx-preview-modal";
      pBack.className = "cx-modal-back";
      pBack.setAttribute("role", "dialog");
      pBack.setAttribute("aria-modal", "true");
      pBack.setAttribute("aria-label", "Smart File Preview");
      pBack.innerHTML =
        '<div class="cx-modal">' +
          '<div class="cx-modal-head">' +
            '<strong id="cx-pv-title" class="mono" style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">File Preview</strong>' +
            '<a id="cx-pv-dl" class="cx-btn primary" href="#" download style="padding:5px 10px;font-size:11.5px">↓ Download</a>' +
            '<button type="button" class="cx-copy-btn" id="cx-pv-close">Close</button>' +
          '</div>' +
          '<div class="cx-preview-stage" id="cx-pv-stage"></div>' +
        '</div>';
      D.body.appendChild(pBack);
      D.getElementById("cx-pv-close").addEventListener("click", function () { pBack.classList.remove("open"); });
      pBack.addEventListener("click", function (e) { if (e.target === pBack) pBack.classList.remove("open"); });
    }

    function fmtSize(b) {
      if (b < 1024) return b + " B";
      if (b < 1048576) return (b / 1024).toFixed(1) + " KB";
      return (b / 1048576).toFixed(2) + " MB";
    }

    function simpleMdToHtml(md) {
      var lines = md.replace(/\r\n/g, "\n").split("\n");
      var out = [], inCode = false;
      lines.forEach(function (ln) {
        if (/^```/.test(ln)) {
          out.push(inCode ? "</code></pre>" : "<pre><code>");
          inCode = !inCode;
          return;
        }
        if (inCode) { out.push(esc(ln) + "\n"); return; }
        if (/^###\s+/.test(ln)) out.push("<h3>" + esc(ln.replace(/^###\s+/, "")) + "</h3>");
        else if (/^##\s+/.test(ln)) out.push("<h2>" + esc(ln.replace(/^##\s+/, "")) + "</h2>");
        else if (/^#\s+/.test(ln)) out.push("<h1>" + esc(ln.replace(/^#\s+/, "")) + "</h1>");
        else if (/^[-*]\s+/.test(ln)) out.push("<li>" + esc(ln.replace(/^[-*]\s+/, "")) + "</li>");
        else if (ln.trim()) out.push("<p>" + esc(ln) + "</p>");
      });
      if (inCode) out.push("</code></pre>");
      return out.join("\n");
    }

    function openPreview(f) {
      var stage = D.getElementById("cx-pv-stage");
      D.getElementById("cx-pv-title").textContent = f.name + " (" + f.format + " · " + fmtSize(f.size) + ")";
      var dl = D.getElementById("cx-pv-dl");
      dl.href = f.previewUrl || f.downloadUrl;
      dl.setAttribute("download", f.name);
      stage.innerHTML = '<p class="mono" style="color:var(--muted)">Loading preview…</p>';
      pBack.classList.add("open");

      var url = f.previewUrl || f.downloadUrl;
      var fmt = (f.format || "").toUpperCase();
      if (fmt === "PNG" || fmt === "WEBP" || fmt === "GIF" || fmt === "ICO") {
        stage.innerHTML = '<img src="' + esc(url) + '" alt="' + esc(f.name) + '">';
      } else if (fmt === "SVG") {
        stage.innerHTML = '<div style="margin-bottom:12px;background:#141826;padding:16px;border-radius:6px"><img src="' + esc(url) + '" alt="' + esc(f.name) + '"></div>';
      } else if (fmt === "PDF") {
        stage.innerHTML = '<object data="' + esc(url) + '" type="application/pdf" style="width:100%;height:56vh;border:1px solid var(--border)"><p>Inline PDF preview unavailable. <a href="' + esc(f.downloadUrl) + '">Download PDF</a></p></object>';
      } else if ((fmt === "MD" || fmt === "JSON" || fmt === "TXT") && f.previewUrl) {
        fetch(f.previewUrl).then(function (r) { return r.text(); }).then(function (txt) {
          if (fmt === "JSON") {
            try { txt = JSON.stringify(JSON.parse(txt), null, 2); } catch (e) {}
            stage.innerHTML = "<pre>" + esc(txt) + "</pre>";
          } else if (fmt === "MD") {
            stage.innerHTML = '<div style="max-width:74ch">' + simpleMdToHtml(txt.slice(0, 60000)) + "</div>";
          } else {
            stage.innerHTML = "<pre>" + esc(txt.slice(0, 60000)) + "</pre>";
          }
        }).catch(function () {
          stage.innerHTML = '<div class="cx-callout warn">Preview unavailable offline. Use Download above.</div>';
        });
      } else {
        stage.innerHTML =
          '<div class="cx-callout">' +
            '<h3 style="margin-top:0">Installer / Binary Verification Info</h3>' +
            '<p>Raw script/program source preview is disabled on-site for <strong>' + esc(fmt) + '</strong> files. Use Download above to fetch the official installer.</p>' +
            '<p class="mono" style="font-size:12px"><strong>SHA-256:</strong> ' + esc(f.sha256) + '</p>' +
            '<p class="mono" style="font-size:12px">Verify locally (PowerShell): <code>Get-FileHash ' + esc(f.name) + ' -Algorithm SHA256</code></p>' +
          '</div>';
      }
    }

    function renderFiles() {
      var q = ((qIn && qIn.value) || "").trim().toLowerCase();
      var rows = allFiles.filter(function (f) {
        if (catFilter !== "all" && f.category !== catFilter) return false;
        if (!q) return true;
        return (f.name + " " + f.description + " " + f.category + " " + f.format).toLowerCase().indexOf(q) > -1;
      });
      if (!rows.length) {
        host.innerHTML = '<div class="cx-callout">No verified files match that filter. Clear the query or choose <b>All</b>.</div>';
        return;
      }
      host.innerHTML = '<div class="cx-grid-2">' + rows.map(function (f, i) {
        return '<article class="cx-card" data-file-idx="' + f._idx + '">' +
          '<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px">' +
            '<h3>' + esc(f.name) + '</h3>' +
            '<span class="cx-pill">' + esc(f.format) + '</span>' +
          '</div>' +
          '<p>' + esc(f.description) + '</p>' +
          '<div class="cx-card-meta"><span>Size: ' + fmtSize(f.size) + '</span><span>Ver: ' + esc(f.version) + '</span><span>Cat: ' + esc(f.category) + '</span></div>' +
          '<div class="mono" style="font-size:11px;color:var(--dim);word-break:break-all">SHA-256: ' + esc(f.sha256.slice(0, 24)) + '…</div>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:auto;padding-top:6px">' +
            '<button type="button" class="cx-btn" data-pv="' + f._idx + '" style="padding:6px 10px;font-size:11.5px">Preview</button>' +
            '<button type="button" class="cx-copy-btn" data-copy-text="' + esc(f.sha256) + '">Copy SHA-256</button>' +
            '<a class="cx-btn primary" href="' + esc(f.previewUrl || f.downloadUrl) + '" download="' + esc(f.name) + '" style="padding:6px 10px;font-size:11.5px">↓ Download</a>' +
          '</div>' +
        '</article>';
      }).join("") + '</div>';
    }

    fetch("/hub/files-manifest.json")
      .then(function (r) { return r.json(); })
      .then(function (list) {
        allFiles = (list || []).map(function (f, i) { f._idx = i; return f; });
        renderFiles();
      })
      .catch(function () {
        host.innerHTML = '<div class="cx-callout warn">Unable to load files manifest.</div>';
      });

    if (qIn) qIn.addEventListener("input", renderFiles);
    if (catRow) {
      catRow.addEventListener("click", function (e) {
        var b = e.target.closest("[data-fcat]");
        if (!b) return;
        catFilter = b.dataset.fcat;
        catRow.querySelectorAll("[data-fcat]").forEach(function (x) { x.classList.toggle("on", x === b); });
        renderFiles();
      });
    }
    host.addEventListener("click", function (e) {
      var b = e.target.closest("[data-pv]");
      if (!b) return;
      var f = allFiles[Number(b.dataset.pv)];
      if (f) openPreview(f);
    });
  }
})();
