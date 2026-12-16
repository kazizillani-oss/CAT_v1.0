"""Build the updated CAT CLI v1.0.0 Official Documentation Site (`calc_terminal/web/static/index.html`)
directly from the user's attached base HTML template, preserving all themes, spritesheets,
26 palm-aligned paw cursors, interactive CLI preview, 10 arcade minigames, Bohr simulator,
22+ workbench widgets, scrollbar physics, and parallax horizon while:
- Removing all Fatty CAT Web IDE references, CSS, and scripts
- Updating every version/repo/provider fact to v1.0.0 / CAT_v1.0 / 206+ providers / PyPI Live
- Adding an Anthropic Claude Docs + OpenCode.ai inspired interactive Documentation Hub (#docs + docsWin)
- Adding Articles (#articles), About & Acknowledgements, CWD-first Quickstart, and full SEO metadata.
"""
from __future__ import annotations

from pathlib import Path
import sys

SRC_HTML = Path(
    r"C:/Users/ADMIN/.gemini/antigravity/brain/da724060-c177-4399-90bc-08b8ed9e35cb/.user_uploaded/media_1797408550481_a1d09503.html"
)
REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_HTML = REPO_ROOT / "calc_terminal" / "web" / "static" / "index.html"


def must_replace(text: str, old: str, new: str, label: str) -> str:
    if old not in text:
        raise RuntimeError(f"Pattern not found for [{label}]: {old[:120]!r}")
    return text.replace(old, new, 1)


def main() -> int:
    html = SRC_HTML.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # 1. Head SEO, Canonical, Manifest, OpenGraph, Schema.org JSON-LD
    # ------------------------------------------------------------------
    old_title = """<title>CAT — Coding Agent Terminal</title>"""
    new_title = """<title>CAT CLI v1.0.0 — Official Documentation | Coding Agent Terminal (cct-cli)</title>
<meta name="description" content="Official CAT CLI v1.0.0 (cct-cli / CAT_v1.0) documentation by Kazi Zillani. Autonomous AI coding agent terminal with Six Specialized Kitties, 206+ verified AI providers, native curl/brew/sudo tools, 39+ SymPy formulas, and CWD-first launch across Windows, macOS &amp; Linux.">
<meta name="keywords" content="CAT CLI, cat, catx, cct-cli, cct, CAT_v1.0, Kazi Zillani, kazizillani-oss, cat coding agent terminal, opencode alternative, claude code documentation, tokyo night terminal, python ai cli, cat curl, cat brew, cat sudo, kitties ai agents, ollama local ai">
<meta name="author" content="Kazi Zillani">
<meta name="robots" content="index, follow">
<meta name="theme-color" content="#1f2335">
<link rel="canonical" href="https://cat-v0-7-9.vercel.app/">
<link rel="manifest" href="/manifest.json">
<link rel="icon" type="image/png" href="/icons/icon-192.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="CAT CLI v1.0.0 Documentation">
<meta property="og:title" content="CAT CLI v1.0.0 — Coding Agent Terminal Documentation">
<meta property="og:description" content="Anthropic Claude Docs &amp; OpenCode inspired documentation for CAT CLI v1.0.0: Quickstart, CWD launch, Six Kitties, 206+ AI providers, built-in curl/brew/sudo, and SymPy science engine.">
<meta property="og:url" content="https://cat-v0-7-9.vercel.app/">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="CAT CLI v1.0.0 — Official Documentation">
<meta name="twitter:description" content="Run `cat` in any project directory. Six Specialized Kitties, 206+ AI providers, native curl/brew/sudo, MIT open source.">
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  "name": "CAT CLI (Coding Agent Terminal)",
  "alternateName": ["cct-cli", "catx", "cct", "CAT_v1.0"],
  "applicationCategory": "DeveloperApplication",
  "operatingSystem": "Windows, macOS, Linux",
  "softwareVersion": "1.0.0",
  "license": "https://opensource.org/licenses/MIT",
  "url": "https://cat-v0-7-9.vercel.app/",
  "downloadUrl": "https://pypi.org/project/cct-cli/",
  "codeRepository": "https://github.com/kazizillani-oss/CAT_v1.0",
  "author": {
    "@type": "Person",
    "name": "Kazi Zillani",
    "url": "https://github.com/kazizillani-oss"
  },
  "description": "Autonomous AI developer terminal and chemical computation environment featuring Six Specialized Kitties (Aria, Dex, Mira, Sage, Nova, Qala), 206+ AI providers, native curl/brew/sudo commands, and CWD-first project launch."
}
</script>"""
    html = must_replace(html, old_title, new_title, "seo-head")

    # ------------------------------------------------------------------
    # 2. Replace Fatty CAT IDE comment/class + add Claude/OpenCode Docs CSS
    # ------------------------------------------------------------------
    old_fc_css = """/* Fatty CAT Code (Web Version of CAT CLI) IDE Window */
.fc-ide{display:flex;flex-direction:column;gap:8px;font:11.5px/1.5 var(--mo)}
.fc-top{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;padding:6px 8px;background:var(--bg3);border:1.5px solid var(--ln);border-radius:6px}
.fc-files{display:flex;gap:4px;flex-wrap:wrap}
.fc-tab{padding:4px 8px;border:1.5px solid var(--ln);border-radius:5px;background:var(--bg2);color:var(--mu);font:700 10.5px var(--mo)}
.fc-tab.on{background:var(--a);color:#14141c;border-color:var(--edge)}
.fc-ed{
  width:100%;min-height:135px;padding:8px 10px;border:1.5px solid var(--ln);border-radius:6px;
  background:#131520;color:#9ece6a;font:11.5px/1.55 var(--mo);resize:vertical;outline:none;
}
.fc-out{
  padding:8px 10px;border:1.5px solid var(--ln);border-radius:6px;
  background:#0f111a;color:#7aa2f7;font:11px/1.5 var(--mo);max-height:100px;overflow:auto;white-space:pre-wrap;
}"""
    new_docs_css = """/* Claude Docs & OpenCode-Inspired Editorial Documentation Layout */
.doc-top{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;padding:6px 8px;background:var(--bg3);border:1.5px solid var(--ln);border-radius:6px}
.doc-files{display:flex;gap:4px;flex-wrap:wrap}
.doc-tab{padding:4px 8px;border:1.5px solid var(--ln);border-radius:5px;background:var(--bg2);color:var(--mu);font:700 10.5px var(--mo)}
.doc-tab.on{background:var(--a);color:#14141c;border-color:var(--edge)}
.doc-ed{
  width:100%;min-height:135px;padding:8px 10px;border:1.5px solid var(--ln);border-radius:6px;
  background:#131520;color:#9ece6a;font:11.5px/1.55 var(--mo);resize:vertical;outline:none;
}
.doc-out{
  padding:8px 10px;border:1.5px solid var(--ln);border-radius:6px;
  background:#0f111a;color:#7aa2f7;font:11px/1.5 var(--mo);max-height:140px;overflow:auto;white-space:pre-wrap;
}
.docs-layout{
  display:grid;grid-template-columns:250px minmax(0,1fr);gap:18px;align-items:start;
}
.docs-sidebar{
  position:sticky;top:86px;padding:12px;border:2px solid var(--ln);border-radius:10px;
  background:var(--bg3);box-shadow:4px 4px 0 var(--sh),inset 0 1px 0 rgba(255,255,255,.08);
  display:flex;flex-direction:column;gap:4px;
}
.docs-grp{
  font:400 8.5px/1.3 var(--px);color:var(--mu);letter-spacing:.08em;
  margin:10px 4px 4px;text-transform:uppercase;
}
.docs-grp:first-child{margin-top:2px}
.docs-nav-btn{
  width:100%;text-align:left;padding:7px 10px;border:1.5px solid transparent;border-radius:7px;
  background:transparent;color:var(--fg);font:600 11.5px/1.35 var(--mo);
  display:flex;align-items:center;justify-content:space-between;gap:6px;
  transition:all .14s var(--sp);
}
.docs-nav-btn:hover{
  background:color-mix(in srgb,var(--a) 14%,var(--bg2));border-color:var(--ln);color:var(--a);transform:translateX(2px);
}
.docs-nav-btn.on{
  background:linear-gradient(90deg,color-mix(in srgb,var(--a) 22%,var(--bg2)),var(--bg2));
  border-color:var(--a);color:var(--a);font-weight:800;box-shadow:2.5px 2.5px 0 var(--sh);
}
.docs-main{
  min-width:0;padding:18px;border:2px solid var(--ln);border-radius:10px;
  background:linear-gradient(165deg,color-mix(in srgb,var(--hi) 18%,var(--bg2)),var(--bg2));
  box-shadow:inset 2px 2px 6px var(--lo);
}
.docs-ch{display:none;animation:pop .18s var(--sp)}
.docs-ch.on{display:block}
.docs-ch-head{
  display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap;
  padding-bottom:12px;margin-bottom:14px;border-bottom:1.5px solid var(--ln);
}
.docs-breadcrumb{font:700 10.5px var(--mo);color:var(--b);text-transform:uppercase;letter-spacing:.06em;margin-bottom:4px}
.docs-ch-head h3{margin:0;font:700 clamp(16px,2.4vw,21px)/1.3 var(--mo);color:var(--a)}
.docs-lead{font-size:13.5px;line-height:1.65;color:var(--fg);margin:0 0 14px}
.docs-callout{
  margin:12px 0;padding:11px 14px;border-radius:8px;border:1.5px solid var(--b);
  border-left:4px solid var(--b);background:color-mix(in srgb,var(--b) 10%,var(--bg3));
  font-size:12.5px;line-height:1.6;color:var(--fg);
}
.docs-callout.tip{border-color:var(--g);border-left-color:var(--g);background:color-mix(in srgb,var(--g) 10%,var(--bg3))}
.docs-callout.warn{border-color:var(--a);border-left-color:var(--a);background:color-mix(in srgb,var(--a) 11%,var(--bg3))}
.docs-callout b{color:var(--a)}
.docs-callout.tip b{color:var(--g)}
.kitty-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:10px;margin:12px 0}
.kitty-card{
  padding:11px 12px;border:1.5px solid var(--ln);border-radius:8px;background:var(--bg3);
  transition:border-color .15s,transform .15s var(--sp);
}
.kitty-card:hover{border-color:var(--a);transform:translateY(-2px)}
.kitty-card h4{margin:0 0 4px;font:700 13px var(--mo);color:var(--a);display:flex;align-items:center;justify-content:space-between}
.kitty-card .k-role{font:700 10px var(--mo);color:var(--g);padding:1px 6px;border:1px solid var(--g);border-radius:4px}
.kitty-card p{margin:0;font-size:12px;line-height:1.5;color:var(--mu)}
.docs-modal-body{display:grid;grid-template-columns:175px minmax(0,1fr);gap:10px;min-height:260px}
.docs-modal-nav{display:flex;flex-direction:column;gap:4px;border-right:1.5px solid var(--ln);padding-right:8px}
.docs-modal-pane{min-width:0;max-height:52vh;overflow:auto;padding-right:4px;font:12px/1.6 var(--mo)}
.docs-modal-pane h4{margin:0 0 6px;color:var(--a);font-size:13.5px}
.docs-modal-pane p{margin:0 0 8px;color:var(--fg)}
@media (max-width:860px){
  .docs-layout{grid-template-columns:1fr}
  .docs-sidebar{position:static;flex-direction:row;flex-wrap:wrap;gap:6px}
  .docs-grp{flex:1 1 100%;margin:4px 2px 2px}
  .docs-nav-btn{width:auto;flex:1 1 calc(50% - 6px);font-size:11px}
  .docs-modal-body{grid-template-columns:1fr}
  .docs-modal-nav{flex-direction:row;flex-wrap:wrap;border-right:0;border-bottom:1.5px solid var(--ln);padding-right:0;padding-bottom:8px}
}"""
    html = must_replace(html, old_fc_css, new_docs_css, "docs-css")

    # Cursor selector list had `.fc-tab` -> replace cleanly with `.doc-tab,.docs-nav-btn`
    html = must_replace(
        html,
        ".ctx-item,.ctx-item *,.fc-tab,summary{",
        ".ctx-item,.ctx-item *,.doc-tab,.docs-nav-btn,.kitty-card,summary{",
        "cursor-hover-selector",
    )

    # ------------------------------------------------------------------
    # 3. Context Menu, Command Palette Placeholder, Top Navbar & Scroll Rail
    # ------------------------------------------------------------------
    old_sc_rail = """  <button class="sc-node on" data-idx="0" data-go="#top" data-lbl="00 · Hero" title="00 · Top / Hero" aria-label="Jump to Hero"></button>
  <button class="sc-node" data-idx="1" data-go="#install" data-lbl="01 · Install" title="01 · Install" aria-label="Jump to Install"></button>
  <button class="sc-node" data-idx="2" data-go="#commands" data-lbl="02 · Commands" title="02 · Commands" aria-label="Jump to Commands"></button>
  <button class="sc-node" data-idx="3" data-go="#features" data-lbl="03 · Features" title="03 · Features" aria-label="Jump to Features"></button>
  <button class="sc-node" data-idx="4" data-go="#distribution" data-lbl="04 · Dist" title="04 · Distribution" aria-label="Jump to Distribution"></button>
  <button class="sc-node" data-idx="5" data-go="#security" data-lbl="05 · Security" title="05 · Security" aria-label="Jump to Security"></button>
  <button class="sc-node" data-idx="6" data-go="#license" data-lbl="06 · License" title="06 · License" aria-label="Jump to License"></button>"""
    new_sc_rail = """  <button class="sc-node on" data-idx="0" data-go="#top" data-lbl="00 · Hero" title="00 · Top / Hero" aria-label="Jump to Hero"></button>
  <button class="sc-node" data-idx="1" data-go="#docs" data-lbl="01 · Docs" title="01 · Documentation Hub" aria-label="Jump to Docs"></button>
  <button class="sc-node" data-idx="2" data-go="#install" data-lbl="02 · Install" title="02 · Install" aria-label="Jump to Install"></button>
  <button class="sc-node" data-idx="3" data-go="#commands" data-lbl="03 · Commands" title="03 · Commands" aria-label="Jump to Commands"></button>
  <button class="sc-node" data-idx="4" data-go="#features" data-lbl="04 · Features" title="04 · Features" aria-label="Jump to Features"></button>
  <button class="sc-node" data-idx="5" data-go="#articles" data-lbl="05 · Articles" title="05 · Articles &amp; Guides" aria-label="Jump to Articles"></button>
  <button class="sc-node" data-idx="6" data-go="#distribution" data-lbl="06 · Dist" title="06 · Distribution" aria-label="Jump to Distribution"></button>
  <button class="sc-node" data-idx="7" data-go="#security" data-lbl="07 · Security" title="07 · Security" aria-label="Jump to Security"></button>
  <button class="sc-node" data-idx="8" data-go="#license" data-lbl="08 · License" title="08 · About &amp; License" aria-label="Jump to License"></button>"""
    html = must_replace(html, old_sc_rail, new_sc_rail, "sc-rail-nodes")

    old_ctx = """  <button type="button" class="ctx-item" data-ctx="fatty" role="menuitem">
    <span class="ctx-item-l"><span class="ctx-item-ic">🌐</span><span>Fatty CAT Code (Web CLI)</span></span>
    <span class="ctx-item-k">cct-cli[web]</span>
  </button>
  <a class="ctx-item" href="https://github.com/kazizillani-oss/CAT_v0.7.9" target="_blank" rel="noopener" role="menuitem">
    <span class="ctx-item-l">
      <span class="ctx-item-ic">
        <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="currentColor" class="bi bi-github" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8"/></svg>
      </span>
      <span>GitHub Repo (CAT_v0.7.9)</span>
    </span>
    <span class="ctx-item-k">↗ Open</span>
  </a>
  <a class="ctx-item" href="https://marketplace.visualstudio.com/items?itemName=KaziZillani.cat-cli" target="_blank" rel="noopener" role="menuitem">
    <span class="ctx-item-l"><span class="ctx-item-ic">🧩</span><span>CAT-CLI VS Code Marketplace</span></span>
    <span class="ctx-item-k">v0.8.6</span>
  </a>"""
    new_ctx = """  <button type="button" class="ctx-item" data-ctx="docs" role="menuitem">
    <span class="ctx-item-l"><span class="ctx-item-ic">📘</span><span>Open CAT Docs Hub</span></span>
    <span class="ctx-item-k">Quickstart</span>
  </button>
  <a class="ctx-item" href="https://github.com/kazizillani-oss/CAT_v1.0" target="_blank" rel="noopener" role="menuitem">
    <span class="ctx-item-l">
      <span class="ctx-item-ic">
        <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="currentColor" class="bi bi-github" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8"/></svg>
      </span>
      <span>GitHub Repo (CAT_v1.0)</span>
    </span>
    <span class="ctx-item-k">↗ Open</span>
  </a>
  <a class="ctx-item" href="https://marketplace.visualstudio.com/items?itemName=KaziZillani.cat-cli" target="_blank" rel="noopener" role="menuitem">
    <span class="ctx-item-l"><span class="ctx-item-ic">🧩</span><span>CAT-CLI VS Code Marketplace</span></span>
    <span class="ctx-item-k">v1.0.0</span>
  </a>"""
    html = must_replace(html, old_ctx, new_ctx, "ctx-menu")

    html = must_replace(
        html,
        'placeholder="Search commands, formulas, 160+ AI providers, themes, or minigames…"',
        'placeholder="Search docs, CLI commands, Kitties, 206+ AI providers, themes, or minigames…"',
        "cmdk-placeholder",
    )

    old_nav = """    <nav class="tabs" aria-label="Sections">
      <a href="#install">install</a>
      <a href="#commands">commands</a>
      <a href="#features">features</a>
      <a href="#distribution">dist</a>
      <a href="#security">security</a>
      <a href="#license">license</a>
    </nav>
    <span class="sp"></span>
    <div class="nav-Right">
      <span class="dots" id="dots" role="group" aria-label="Retro themes"></span>
      <button class="nav-ic" id="cmdk-btn" title="Command Palette (Ctrl+K)" aria-label="Command Palette">🔍</button>
      <button class="nav-ic" id="sfx-btn" title="Toggle Retro Synth Audio" aria-label="Toggle Sound">🔊</button>
      <button class="nav-ic" id="tb" title="Cycle Retro Theme (5 Themes)" aria-label="Next theme">◐</button>
      <button class="nav-ic" data-act="term" title="Launch Interactive Terminal" aria-label="Open Terminal">&gt;_</button>
      <button class="nav-ic locked" id="menu" title="Easter Egg Vault (Click to view quests or open Arcade!)" aria-label="Open arcade menu" aria-expanded="false">🕹️</button>
      <button class="nav-ic" data-act="fatty" title="Fatty CAT Code (Web Version of CAT CLI)" aria-label="Fatty CAT Code Web">🌐</button>
      <a class="nav-ic" href="https://github.com/kazizillani-oss/CAT_v0.7.9" target="_blank" rel="noopener" title="Official GitHub Repository" aria-label="GitHub">"""

    new_nav = """    <nav class="tabs" aria-label="Sections">
      <a href="#docs">docs</a>
      <a href="#install">install</a>
      <a href="#commands">commands</a>
      <a href="#features">features</a>
      <a href="#articles">articles</a>
      <a href="#license">license</a>
    </nav>
    <span class="sp"></span>
    <div class="nav-Right">
      <span class="dots" id="dots" role="group" aria-label="Retro themes"></span>
      <button class="nav-ic" id="cmdk-btn" title="Command Palette (Ctrl+K)" aria-label="Command Palette">🔍</button>
      <button class="nav-ic" id="sfx-btn" title="Toggle Retro Synth Audio" aria-label="Toggle Sound">🔊</button>
      <button class="nav-ic" id="tb" title="Cycle Retro Theme (5 Themes)" aria-label="Next theme">◐</button>
      <button class="nav-ic" data-act="term" title="Launch Interactive Terminal" aria-label="Open Terminal">&gt;_</button>
      <button class="nav-ic locked" id="menu" title="Easter Egg Vault (Click to view quests or open Arcade!)" aria-label="Open arcade menu" aria-expanded="false">🕹️</button>
      <button class="nav-ic" data-act="docs" title="Interactive CAT CLI v1.0.0 Documentation Hub" aria-label="Open Documentation Hub">📘</button>
      <a class="nav-ic" href="https://github.com/kazizillani-oss/CAT_v1.0" target="_blank" rel="noopener" title="Official GitHub Repository (CAT_v1.0)" aria-label="GitHub">"""
    html = must_replace(html, old_nav, new_nav, "navbar")

    # ------------------------------------------------------------------
    # 4. Hero KPIs, Buttons, Chips & Interactive CLI Emulator
    # ------------------------------------------------------------------
    old_kpis = """        <button class="kpi-card tilt" data-kpi="providers" type="button">
          <span class="kpi-num" data-count="160" data-suffix="+">0+</span>
          <span class="kpi-lbl">AI PROVIDERS</span>
          <span class="kpi-sub">160+ AI providers &amp; models across 6 families</span>
        </button>
        <button class="kpi-card tilt" data-kpi="channels" type="button">
          <span class="kpi-num" data-count="4" data-suffix="">0</span>
          <span class="kpi-lbl">INSTALL CHANNELS</span>
          <span class="kpi-sub">PyPI · Windows Setup · Git Source · VS Code</span>
        </button>"""
    new_kpis = """        <button class="kpi-card tilt" data-kpi="providers" type="button">
          <span class="kpi-num" data-count="206" data-suffix="+">0+</span>
          <span class="kpi-lbl">AI PROVIDERS</span>
          <span class="kpi-sub">206+ verified providers &amp; 142+ curated models</span>
        </button>
        <button class="kpi-card tilt" data-kpi="channels" type="button">
          <span class="kpi-num" data-count="7" data-suffix="">0</span>
          <span class="kpi-lbl">INSTALL CHANNELS</span>
          <span class="kpi-sub">PyPI · Windows · curl · brew · sudo · Git · VSIX</span>
        </button>"""
    html = must_replace(html, old_kpis, new_kpis, "hero-kpis")

    old_hero_btns = """      <div class="btns">
        <a class="key p" href="#install">↓ Install</a>
        <button class="key" data-act="fatty">Fatty CAT Web</button>
        <button class="key" data-act="term">&gt;_ Open terminal</button>
        <button class="key" data-act="meow"><span class="cat-mini-sp expr" style="width:16px;height:16px;background-position:100% 100%"></span> Mascot Chase</button>
        <a class="key" href="https://marketplace.visualstudio.com/items?itemName=KaziZillani.cat-cli" target="_blank" rel="noopener">VS Code Ext</a>
        <a class="key" href="https://github.com/kazizillani-oss/CAT_v0.7.9" target="_blank" rel="noopener">"""
    new_hero_btns = """      <div class="btns">
        <a class="key p" href="#docs">📘 Read Docs</a>
        <a class="key" href="#install">↓ Install</a>
        <button class="key" data-act="term">&gt;_ Try CLI</button>
        <button class="key" data-act="docs">⚡ Quick Reference</button>
        <a class="key" href="https://pypi.org/project/cct-cli/" target="_blank" rel="noopener">PyPI (cct-cli)</a>
        <a class="key" href="https://github.com/kazizillani-oss/CAT_v1.0" target="_blank" rel="noopener">"""
    html = must_replace(html, old_hero_btns, new_hero_btns, "hero-buttons")

    old_chips = """      <!-- Glitch-Free Status Chips (`.chips > span` direct child styling) -->
      <div class="chips">
        <span>v<b class="g">0.<span data-count="8">8</span>.0b<span data-count="1">1</span></b> [beta]</span>
        <span>VS Code ext <b class="g">v0.<span data-count="8">8</span>.<span data-count="6">6</span></b></span>
        <span><b class="g" data-count="160" data-suffix="+">160+</b> AI Providers</span>
        <span>MIT</span>
        <span>Windows · macOS · Linux</span>
        <span id="live"><b class="led"></b><span id="lt">LIVE</span></span>
      </div>"""
    new_chips = """      <!-- Glitch-Free Status Chips (`.chips > span` direct child styling) -->
      <div class="chips">
        <span>v<b class="g"><span data-count="1">1</span>.0.0</b> [final]</span>
        <span>VS Code ext <b class="g">v<span data-count="1">1</span>.0.0</b></span>
        <span><b class="g" data-count="206" data-suffix="+">206+</b> AI Providers</span>
        <span>PyPI Live: <b class="g">cct-cli</b></span>
        <span>Windows · macOS · Linux</span>
        <span id="live"><b class="led"></b><span id="lt">LIVE</span></span>
      </div>"""
    html = must_replace(html, old_chips, new_chips, "hero-chips")

    html = must_replace(
        html,
        '<div class="v">CAT v0.8.0b1</div>',
        '<div class="v">CAT v1.0.0</div>',
        "cli-version",
    )
    html = must_replace(
        html,
        '<div><span class="dot-g">●</span> AI STATUS (<span class="hl" data-count="160" data-suffix="+">160+</span> Providers) — <span class="hl" id="cli-ai-model">nvidia nvidia/nemotron-3-ultra-550b-a55b</span> · Ready</div>',
        '<div><span class="dot-g">●</span> AI STATUS (<span class="hl" data-count="206" data-suffix="+">206+</span> Providers) — <span class="hl" id="cli-ai-model">nvidia nvidia/nemotron-3-ultra-550b-a55b</span> · Ready</div>',
        "cli-ai-status",
    )
    old_cli_proj = """                  <li class="on" data-p="Scripts" data-sz="12.4 MB" data-f="121 files" data-l="Python (2)">📁 Scripts</li>
                  <li data-p="ADMIN" data-sz="8.1 MB" data-f="84 files" data-l="TypeScript">📁 ADMIN</li>
                  <li data-p="compressed" data-sz="42.0 MB" data-f="310 files" data-l="Rust · Python">📁 compressed</li>
                  <li data-p="CAT_v0.7.9" data-sz="19.8 MB" data-f="205 files" data-l="Python 3.12">📁 CAT_v0.7.9</li>
                  <li data-p="quantum-sim" data-sz="6.7 MB" data-f="63 files" data-l="Python · SymPy">📁 quantum-sim</li>"""
    new_cli_proj = """                  <li class="on" data-p="PythonProject" data-sz="12.4 MB" data-f="121 files" data-l="Python (3.12)">📁 PythonProject</li>
                  <li data-p="CAT_v1.0" data-sz="21.4 MB" data-f="218 files" data-l="Python · Textual">📁 CAT_v1.0</li>
                  <li data-p="api-service" data-sz="8.1 MB" data-f="84 files" data-l="FastAPI · TS">📁 api-service</li>
                  <li data-p="quantum-sim" data-sz="6.7 MB" data-f="63 files" data-l="Python · SymPy">📁 quantum-sim</li>
                  <li data-p="docs-site" data-sz="4.2 MB" data-f="42 files" data-l="HTML · CSS · JS">📁 docs-site</li>"""
    html = must_replace(html, old_cli_proj, new_cli_proj, "cli-proj")
    html = must_replace(
        html,
        '<div>📁 <b style="color:#e0e6ff" id="ws-name">Scripts</b> <span style="color:#7f87a8" id="ws-path">(C:/... /Scripts)</span></div>',
        '<div>📁 <b style="color:#e0e6ff" id="ws-name">PythonProject</b> <span style="color:#7f87a8" id="ws-path">(D:/MyProjects/PythonProject)</span></div>',
        "cli-ws-name",
    )
    html = must_replace(
        html,
        '<button class="cli-scripts-btn" id="cli-scripts-btn">📁 Scripts</button>',
        '<button class="cli-scripts-btn" id="cli-scripts-btn">📁 CWD: PythonProject</button>',
        "cli-scripts-btn",
    )
    html = must_replace(
        html,
        '<button type="button" class="key p" id="cli-reopen-btn">🔌 Reboot CAT CLI v0.8.0b1</button>',
        '<button type="button" class="key p" id="cli-reopen-btn">🔌 Reboot CAT CLI v1.0.0</button>',
        "cli-reopen",
    )

    # ------------------------------------------------------------------
    # 5. Marquee + Full Documentation Hub (#docs) + Updated Sections
    # ------------------------------------------------------------------
    html = must_replace(
        html,
        '<span>TOKYO NIGHT ✦ 24-BIT ANSI ✦ SPLIT-PANE ✦ 160+ AI PROVIDERS ✦ FAILOVER ✦ TOOL EXECUTION ✦</span>',
        '<span>TOKYO NIGHT ✦ CWD-FIRST WORKSPACE ✦ 6 AI KITTIES ✦ 206+ PROVIDERS ✦ BUILT-IN CURL BREW SUDO ✦ MIT OPEN SOURCE ✦</span>',
        "marquee-2",
    )

    docs_and_sections_start = html.index('<!-- 01. INSTALL -->')
    docs_and_sections_end = html.index('</main>')

    new_main_sections = r"""<!-- 01. DOCUMENTATION HUB (Claude Docs & OpenCode.ai Style) -->
<section class="box rv" id="docs">
  <div class="bt"><h2 data-s>Documentation</h2><button class="egg" title="Trigger Kawaii Cat Mascot Easter Egg!" aria-label="Kawaii Cat Easter egg"><span class="cat-mini-sp" style="background-position:50% 0%"></span></button></div>
  <div class="bb">
    <div class="docs-layout" id="docs-reader">
      <aside class="docs-sidebar" aria-label="Documentation chapters">
        <div class="docs-grp">Getting Started</div>
        <button type="button" class="docs-nav-btn on" data-doc-tab="intro"><span>01 · Introduction</span><span>→</span></button>
        <button type="button" class="docs-nav-btn" data-doc-tab="starter"><span>02 · Quickstart &amp; CWD</span><span>→</span></button>
        <button type="button" class="docs-nav-btn" data-doc-tab="workspaces"><span>03 · Workspaces &amp; First Run</span><span>→</span></button>
        <div class="docs-grp">Core Concepts</div>
        <button type="button" class="docs-nav-btn" data-doc-tab="kitties"><span>04 · Six AI Kitties</span><span>→</span></button>
        <button type="button" class="docs-nav-btn" data-doc-tab="tools"><span>05 · curl, brew &amp; sudo</span><span>→</span></button>
        <button type="button" class="docs-nav-btn" data-doc-tab="providers"><span>06 · 206+ AI Providers</span><span>→</span></button>
        <button type="button" class="docs-nav-btn" data-doc-tab="rules"><span>07 · Rules, Git &amp; Hooks</span><span>→</span></button>
        <div class="docs-grp">Architecture &amp; Project</div>
        <button type="button" class="docs-nav-btn" data-doc-tab="safety"><span>08 · Safety Contract</span><span>→</span></button>
        <button type="button" class="docs-nav-btn" data-doc-tab="about"><span>09 · About &amp; Credits</span><span>→</span></button>
      </aside>

      <div class="docs-main">
        <!-- Chapter 1: Introduction -->
        <article class="docs-ch on" data-doc-pane="intro">
          <div class="docs-ch-head">
            <div>
              <div class="docs-breadcrumb">CAT CLI v1.0.0 Docs · Getting Started</div>
              <h3>Introduction to CAT (Coding Agent Terminal)</h3>
            </div>
            <button type="button" class="key p" data-act="docs" style="min-height:30px;padding:4px 10px;font-size:10.5px">⤢ Pop Out Docs</button>
          </div>
          <p class="docs-lead"><b>CAT</b> (distributed on PyPI as <code>cct-cli</code>, source repository <code>kazizillani-oss/CAT_v1.0</code>) is a terminal-first autonomous AI coding agent and scientific computation environment built in Python with Textual &amp; Rich in the Tokyo Night palette — inspired by <b>OpenCode</b>, <b>Claude Code</b>, and <b>Warp</b>.</p>
          <div class="docs-callout tip"><b>Final v1.0.0 Release Guarantee:</b> Run <code>cat</code> inside any folder on Windows PowerShell, CMD, bash, or zsh and CAT immediately binds to your real working directory — zero forced workspace prompts, zero lock-in to the install directory.</div>
          <div class="g2">
            <div class="card tilt">
              <h3>Terminal-Native UX</h3>
              <p>Split-pane Textual UI, 24-bit ANSI syntax highlighting, workspace-scoped <code>.cat</code> chat history, and instant slash commands.</p>
            </div>
            <div class="card tilt">
              <h3>All-in-One Toolchain</h3>
              <p>Ships with native cross-platform <code>cat curl</code>, <code>cat brew</code>, and <code>cat sudo</code> plus 206+ AI providers and 39+ SymPy formulas.</p>
            </div>
          </div>
        </article>

        <!-- Chapter 2: Starter / Quickstart & CWD Launch -->
        <article class="docs-ch" data-doc-pane="starter">
          <div class="docs-ch-head">
            <div>
              <div class="docs-breadcrumb">CAT CLI v1.0.0 Docs · Quickstart</div>
              <h3>Launch CAT From Any Project Directory</h3>
            </div>
          </div>
          <p class="docs-lead">Install <code>cct-cli</code> once, then navigate to any project via File Explorer or your terminal and run <code>cat</code> (or <code>catx</code> / <code>cat.exe</code> in PowerShell). CAT preserves your original working directory (CWD) across Build, Plan, Research, Debug, and Agent modes.</p>
          <div class="cmd">cd D:\MyProjects\PythonProject
cat<button>Copy</button></div>
          <div class="docs-callout"><b>PowerShell &amp; Unix Alias Note:</b> On Windows PowerShell, bare <code>cat</code> is a built-in shell alias for <code>Get-Content</code> unless our installer updates your profile. You can always run <code>cat.exe</code>, <code>catx</code>, or <code>cct</code> cleanly. On macOS/Linux, <code>catx</code> avoids colliding with GNU <code>/bin/cat</code>.</div>
          <div class="cmd">pip install cct-cli
cat --version
cat --doctor
cat .<button>Copy</button></div>
        </article>

        <!-- Chapter 3: First-Run & Workspaces -->
        <article class="docs-ch" data-doc-pane="workspaces">
          <div class="docs-ch-head">
            <div>
              <div class="docs-breadcrumb">CAT CLI v1.0.0 Docs · Architecture</div>
              <h3>Workspace Detection &amp; Clean Device Isolation</h3>
            </div>
          </div>
          <p class="docs-lead">CAT cleanly separates its own package installation directory from the project directory you opened in your shell. Even when launching directly from a fresh <code>git clone https://github.com/kazizillani-oss/CAT_v1.0.git</code> checkout, chat and workspace tools open immediately without forcing you to pick another folder.</p>
          <ul class="ar">
            <li><b>Isolated User Data Directories</b>Every machine initializes clean local state on first launch: <code>%LOCALAPPDATA%\CCT</code> (Windows), <code>$XDG_CONFIG_HOME/cct</code> (Linux), and <code>~/Library/Application Support/CCT</code> (macOS).</li>
            <li><b>Per-Workspace Session Stores</b>Chats, checkpoints, and project context stay scoped to each project directory rather than leaking between repos or clones.</li>
            <li><b>Zero Data Leakage Guarantee</b>Source clones and PyPI releases contain code only — never developer caches, sqlite history, logs, or API keys.</li>
          </ul>
        </article>

        <!-- Chapter 4: Six Primary Kitties -->
        <article class="docs-ch" data-doc-pane="kitties">
          <div class="docs-ch-head">
            <div>
              <div class="docs-breadcrumb">CAT CLI v1.0.0 Docs · AI Agents</div>
              <h3>Six Specialized Kitties (Multi-Agent Modes)</h3>
            </div>
          </div>
          <p class="docs-lead">Switch modes directly from the prompt composer or slash commands (<code>/agents</code>). Every Kitty operates inside your active project directory with explicit access guardrails.</p>
          <div class="kitty-grid">
            <div class="kitty-card"><h4>Aria <span class="k-role">BUILD</span></h4><p>Writes production code, refactors modules, implements features, and edits workspace files cleanly.</p></div>
            <div class="kitty-card"><h4>Dex <span class="k-role">DEBUG</span></h4><p>Investigates stack traces, diagnoses subtle race conditions, and validates minimal surgical fixes.</p></div>
            <div class="kitty-card"><h4>Mira <span class="k-role">PLAN</span></h4><p>Breaks ambiguous specs into ordered implementation checklists and dependency graphs.</p></div>
            <div class="kitty-card"><h4>Sage <span class="k-role">RESEARCH</span></h4><p>Reads files read-only, gathers codebase evidence, compares APIs, and synthesizes architecture notes.</p></div>
            <div class="kitty-card"><h4>Nova <span class="k-role">AGENT</span></h4><p>Coordinates multi-step autonomous execution across tools, verification tests, and sub-tasks.</p></div>
            <div class="kitty-card"><h4>Qala <span class="k-role">SCIENCE</span></h4><p>Runs SymPy symbolic equations, chemistry calculations, unit conversions, and orbital simulations.</p></div>
          </div>
        </article>

        <!-- Chapter 5: Built-in Developer Tools -->
        <article class="docs-ch" data-doc-pane="tools">
          <div class="docs-ch-head">
            <div>
              <div class="docs-breadcrumb">CAT CLI v1.0.0 Docs · Native Tools</div>
              <h3>Built-in Developer Utilities: <code>curl</code>, <code>brew</code> &amp; <code>sudo</code></h3>
            </div>
          </div>
          <p class="docs-lead">Invoke native cross-platform utilities via <code>cat &lt;tool&gt;</code>, standalone entry points (<code>cat-curl</code>, <code>cat-brew</code>, <code>cat-sudo</code>), or slash commands (<code>/curl</code>, <code>/brew</code>, <code>/sudo</code>) inside interactive sessions.</p>
          <div class="cmd">cat curl -X POST https://httpbin.org/post --json '{"project": "CAT", "version": "1.0.0"}'
cat brew doctor
cat brew install ripgrep ffmpeg
cat sudo --status<button>Copy</button></div>
          <div class="docs-callout"><b>Windows Package Bridge:</b> On Windows, <code>cat brew install</code> translates Homebrew formula names directly into native <code>winget</code>, <code>choco</code>, <code>scoop</code>, <code>pip</code>, or <code>npm</code> commands and tracks them in <code>~/.cat/brew/cellar.json</code>.</div>
        </article>

        <!-- Chapter 6: 206+ Providers & Local Ollama -->
        <article class="docs-ch" data-doc-pane="providers">
          <div class="docs-ch-head">
            <div>
              <div class="docs-breadcrumb">CAT CLI v1.0.0 Docs · Model Center</div>
              <h3>206+ Verified AI Providers &amp; Offline Ollama Mode</h3>
            </div>
          </div>
          <p class="docs-lead">CAT ships with <code>providers.json</code> indexing <b>206 verified providers</b> and <code>model_metadata.json</code> covering <b>142+ curated models</b> (plus 42 aliases) across OpenAI, Anthropic, Google Gemini, Groq, OpenRouter, NVIDIA, DeepSeek, Qwen, Moonshot, and local Ollama.</p>
          <div class="cmd">cat providers list
cat models --provider nvidia
cat offline
cat --doctor<button>Copy</button></div>
          <div class="docs-callout tip"><b>Zero-Cloud Mode:</b> Run <code>cat offline</code> to pin execution exclusively to local Ollama checkpoints with zero external network egress.</div>
        </article>

        <!-- Chapter 7: Rules, Git & Hooks -->
        <article class="docs-ch" data-doc-pane="rules">
          <div class="docs-ch-head">
            <div>
              <div class="docs-breadcrumb">CAT CLI v1.0.0 Docs · Engineering Workflows</div>
              <h3>Hierarchical Rules, Git Worktrees &amp; Lifecycle Hooks</h3>
            </div>
          </div>
          <p class="docs-lead">Inspect project instructions (<code>AGENTS.md</code>, <code>CAT.md</code>, <code>.cat/rules</code>), isolate parallel branches with worktrees, visualize project dependency impact, or publish verified commits straight to <code>kazizillani-oss/CAT_v1.0</code>.</p>
          <div class="cmd">cat rules --json
cat worktrees list
cat graph impact calc_terminal/cli.py
cat command-center --json<button>Copy</button></div>
        </article>

        <!-- Chapter 8: Safety Contract -->
        <article class="docs-ch" data-doc-pane="safety">
          <div class="docs-ch-head">
            <div>
              <div class="docs-breadcrumb">CAT CLI v1.0.0 Docs · CI/CD Guarantees</div>
              <h3>Automation Safety Contract</h3>
            </div>
          </div>
          <p class="docs-lead">Every CAT command explicitly declares its automation safety contract so CI/CD scripts and coding agents never accidentally trigger destructive state changes.</p>
          <ul class="ar">
            <li><b>Read-Only Safe Commands</b><code>--version</code>, <code>--debug</code>, <code>update --check</code>, <code>cat brew doctor</code>, and <code>cat sudo --status</code> perform zero filesystem or config mutations.</li>
            <li><b>Explicit State-Changing Guards</b><code>update</code>, <code>rollback</code>, and <code>repair</code> are disabled in public unattended runs and prompt for interactive confirmation or diagnostic alternatives like <code>cat --doctor</code>.</li>
          </ul>
        </article>

        <!-- Chapter 9: About & Acknowledgements -->
        <article class="docs-ch" id="about" data-doc-pane="about">
          <div class="docs-ch-head">
            <div>
              <div class="docs-breadcrumb">CAT CLI v1.0.0 Docs · Credits &amp; About</div>
              <h3>About CAT v1.0.0 &amp; Open-Source Acknowledgements</h3>
            </div>
          </div>
          <p class="docs-lead">Created by <b>Kazi Zillani</b> (<a href="https://github.com/kazizillani-oss" target="_blank" rel="noopener" style="color:var(--a)">@kazizillani-oss</a>) as an independent, open-source MIT coding agent terminal combining terminal ergonomics, multi-provider AI intelligence, and symbolic chemistry.</p>
          <ul class="ar">
            <li><b>Design &amp; Workflow Inspirations</b>Styled after <b>OpenCode</b>, <b>Anthropic Claude Code</b> docs clarity, <b>Warp</b> modern command blocks, and the <b>Tokyo Night</b> color system.</li>
            <li><b>Open-Source Ecosystem Acknowledgements</b>Powered by Python 3.10–3.13, <b>Textual</b> (tree-sitter syntax), <b>Rich</b>, <b>SymPy</b>, <b>FastAPI</b>, <b>Uvicorn</b>, <b>Requests</b>, and local inference via <b>Ollama</b>.</li>
            <li><b>Official Distribution Channels</b>PyPI (<a href="https://pypi.org/project/cct-cli/" target="_blank" rel="noopener" style="color:var(--b)">cct-cli</a>), GitHub (<a href="https://github.com/kazizillani-oss/CAT_v1.0" target="_blank" rel="noopener" style="color:var(--b)">kazizillani-oss/CAT_v1.0</a>), and VS Code Marketplace (<a href="https://marketplace.visualstudio.com/items?itemName=KaziZillani.cat-cli" target="_blank" rel="noopener" style="color:var(--b)">KaziZillani.cat-cli</a>).</li>
          </ul>
        </article>
      </div>
    </div>
  </div>
</section>

<!-- 02. INSTALL -->
<section class="box rv" id="install">
  <div class="bt"><h2 data-s>Install</h2><button class="egg" title="Trigger Kawaii Cat Mascot Easter Egg!" aria-label="Kawaii Cat Easter egg"><span class="cat-mini-sp" style="background-position:0% 0%"></span></button></div>
  <div class="bb">
    <div class="filter-bar" role="group" aria-label="Filter install channels">
      <button class="f-pill on" data-os="all">All Channels (<span data-count="7">7</span>)</button>
      <button class="f-pill" data-os="pypi">01 · PyPI</button>
      <button class="f-pill" data-os="win">02 · Windows irm</button>
      <button class="f-pill" data-os="curl">03 · POSIX curl</button>
      <button class="f-pill" data-os="brew">04 · Homebrew</button>
      <button class="f-pill" data-os="sudo">05 · Linux sudo</button>
      <button class="f-pill" data-os="dev">06 · Git Source</button>
      <button class="f-pill" data-os="vsc">07 · VS Code Ext</button>
    </div>

    <div class="g2" id="install-grid">
      <div class="card tilt" data-channel="pypi">
        <span class="flag">Live on PyPI · v1.0.0 Recommended</span>
        <h3>1. PyPI (pip install cct-cli)</h3>
        <p>The <code>cct-cli</code> v1.0.0 package is officially published on <a href="https://pypi.org/project/cct-cli/" target="_blank" rel="noopener" style="color:var(--b)">pypi.org/project/cct-cli</a>. Installs <code>cat</code>, <code>catx</code>, <code>cct</code>, <code>cat-curl</code>, <code>cat-brew</code>, and <code>cat-sudo</code> (Python 3.10–3.13).</p>
        <div class="cmd">pip install cct-cli
cat --version
cat<button>Copy</button></div>
        <p>Extras: <code>pip install "cct-cli[science]"</code> (SymPy/graphing), <code>pip install "cct-cli[web]"</code> (local docs server), <code>pip install "cct-cli[browser]"</code> (Qt/Playwright host), or <code>pip install "cct-cli[all]"</code>. Never install <code>cot-ai-ide</code> (typo).</p>
        <div class="cmd">python -m pip install --upgrade pip --trusted-host pypi.org --trusted-host files.pythonhosted.org<button>Copy</button></div>
      </div>

      <div class="col">
        <div class="card tilt" data-channel="win">
          <h3>2. Windows Installer &amp; One-Liner (irm)</h3>
          <p>Run <code>CAT-Setup.exe</code> from <a href="https://github.com/kazizillani-oss/CAT_v1.0/releases/latest" target="_blank" rel="noopener" style="color:var(--b)">Latest Releases</a> or install from PowerShell (no admin required).</p>
          <div class="cmd">irm https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main/install.ps1 | iex<button>Copy</button></div>
        </div>

        <div class="card tilt" data-channel="curl">
          <h3>3. macOS &amp; Linux (curl | bash)</h3>
          <p>Auto-detects Python 3.10+ and installs collision-safe binaries into <code>~/.local/bin</code>.</p>
          <div class="cmd">curl -fsSL https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main/install.sh | bash<button>Copy</button></div>
        </div>

        <div class="card tilt" data-channel="brew">
          <h3>4. Homebrew (macOS &amp; Linux)</h3>
          <p>Install via official tap and verify local compilers &amp; PATH with <code>cat brew doctor</code>.</p>
          <div class="cmd">brew install kazizillani-oss/cat/cat-cli
cat brew doctor<button>Copy</button></div>
        </div>

        <div class="card tilt" data-channel="sudo">
          <h3>5. System-wide Linux (sudo)</h3>
          <p>Multi-user server installation into <code>/usr/local/bin</code> (supports PEP 668).</p>
          <div class="cmd">curl -fsSL https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main/install.sh | sudo bash<button>Copy</button></div>
        </div>

        <div class="card tilt" data-channel="dev">
          <h3>6. Local Source Clone (CAT_v1.0)</h3>
          <p>Clean editable install from GitHub with full test &amp; wheel tooling.</p>
          <div class="cmd">git clone https://github.com/kazizillani-oss/CAT_v1.0.git
cd CAT_v1.0
python -m pip install -e ".[all]"
cat<button>Copy</button></div>
        </div>

        <div class="card tilt" data-channel="vsc">
          <h3>7. VS Code Extension v1.0.0</h3>
          <p>Search <code>CAT CLI</code> in Extensions (<code>Ctrl+Shift+X</code>) or install via Marketplace.</p>
          <div class="lk"><a class="key p" href="https://marketplace.visualstudio.com/items?itemName=KaziZillani.cat-cli" target="_blank" rel="noopener">VS Code Marketplace ↗</a></div>
        </div>
      </div>
    </div>
  </div>
</section>

<!-- 03. COMMANDS -->
<section class="box rv" id="commands">
  <div class="bt"><h2 data-s>Commands</h2><button class="egg" title="Trigger Kawaii Cat Mascot Easter Egg!" aria-label="Kawaii Cat Easter egg"><span class="cat-mini-sp expr" style="background-position:50% 0%"></span></button></div>
  <div class="bb">
    <div class="cmd-search-bar">
      <span style="color:var(--a);font-weight:700">❯</span>
      <input id="cmd-filter-in" type="text" placeholder="Filter CLI commands by name, purpose, or safety level (e.g. curl, brew, read-only, doctor)…" aria-label="Filter CLI commands">
      <span style="font-size:11px;color:var(--mu)" id="cmd-count-lbl"><span data-count="15">15</span> commands</span>
    </div>
    <div class="tbl">
      <table id="cmd-table">
        <thead><tr><th>Command</th><th>Purpose</th><th>Automation safety</th></tr></thead>
        <tbody>
          <tr><td>cat · catx · cct [path]</td><td>Launch interactive CAT terminal bound to current working directory (or path).</td><td>Interactive</td></tr>
          <tr><td>cat --version</td><td>Display the current installed CAT version (v1.0.0).</td><td class="ro">Read-only</td></tr>
          <tr><td>cat --debug</td><td>Show environment, CWD, workspace roots, platform and runtime debugging info.</td><td class="ro">Read-only</td></tr>
          <tr><td>cat --eco / --low-end</td><td>Run Eco Mode with reduced GPU redraws for recording or low-end hardware.</td><td>Interactive</td></tr>
          <tr><td>cat curl [options] &lt;url&gt;</td><td>Native HTTP/REST client with JSON highlighting (GET read-only; POST/PUT mutating).</td><td class="ro">Read-only (GET)</td></tr>
          <tr><td>cat brew &lt;subcmd&gt;</td><td>Cross-platform package bridge (doctor/list/search vs winget/choco/brew install).</td><td class="ro">Read-only (audit)</td></tr>
          <tr><td>cat sudo &lt;cmd&gt;</td><td>Elevated execution via Win11 sudo / UAC / POSIX sudo (--status / -v read-only).</td><td class="sc">State-changing</td></tr>
          <tr><td>cat --doctor</td><td>Health checks across Python, PATH, terminal capabilities and 206+ AI providers.</td><td>Diagnostic</td></tr>
          <tr><td>cat models / providers</td><td>List curated models, manage 206+ AI providers, and verify latency/failover.</td><td class="ro">Read-only (list)</td></tr>
          <tr><td>cat offline</td><td>Activate Emergency Local Mode (zero cloud traffic, local Ollama only).</td><td>Interactive</td></tr>
          <tr><td>cat agents / worktrees</td><td>Manage Six Kitties, custom agents, hierarchical rules, and Git worktrees.</td><td>Interactive</td></tr>
          <tr><td>cat update --check</td><td>Check GitHub Releases (CAT_v1.0) for a newer version without installing.</td><td class="ro">Read-only</td></tr>
          <tr><td>cat update</td><td>Update binaries. Disabled in unattended public builds; prompts update --check.</td><td class="sc">State-changing</td></tr>
          <tr><td>cat rollback</td><td>Roll back to the previous version snapshot in ~/.cat/versions/.</td><td class="sc">State-changing</td></tr>
          <tr><td>cat repair</td><td>Self-heal install state. Disabled unattended; suggests cat --doctor.</td><td class="sc">State-changing</td></tr>
        </tbody>
      </table>
    </div>
    <p class="ct"><b>Automation Safety Contract.</b> Read-only commands (<code>--version</code>, <code>--debug</code>, <code>update --check</code>, <code>cat brew doctor</code>, <code>cat sudo --status</code>) guarantee zero filesystem or state mutations and are safe for CI/CD. State-changing commands require explicit approval. Every flag works identically with <code>catx</code> and <code>cct</code>.</p>
  </div>
</section>

<!-- 04. FEATURES + INTERACTIVE SYMBOLIC FORMULA & 206+ AI PROVIDER WORKBENCH -->
<section class="box rv" id="features">
  <div class="bt"><h2 data-s>Features</h2><button class="egg" title="Trigger Kawaii Cat Mascot Easter Egg!" aria-label="Kawaii Cat Easter egg"><span class="cat-mini-sp" style="background-position:100% 0%"></span></button></div>
  <div class="bb">
    <div class="g2">
      <div class="card tilt"><h3>Tokyo Night terminal UI</h3><p>Rich ASCII styling, <span data-count="24">24</span>-bit ANSI colors, split-pane Textual layout, tree-sitter syntax highlighting and retro sound effects.</p></div>
      <div class="card tilt"><h3>Autonomous CWD workspace engine</h3><p>Preserves caller CWD in PowerShell, CMD &amp; POSIX, detects git roots &amp; VS Code workspaces, and indexes files cleanly.</p></div>
      <div class="card tilt"><h3>Formula and science calculator</h3><p><span data-count="39" data-suffix="+">39+</span> symbolic SymPy formulas, 2D/3D animated graphs, periodic inspector, and live Bohr quantum orbital simulations.</p></div>
      <div class="card tilt"><h3>Multi-provider orchestrator (<span data-count="206" data-suffix="+">206+</span>)</h3><p><span data-count="206" data-suffix="+">206+</span> verified AI providers and <span data-count="142" data-suffix="+">142+</span> curated models across OpenAI, Anthropic, Gemini, Groq, NVIDIA, OpenRouter and Ollama with failover.</p></div>
      <div class="card tilt"><h3>Extensible .cat architecture</h3><p>Workspace-scoped <code>.cat</code> chat history store, hierarchical <code>AGENTS.md</code> rules, MCP tooling and <code>.catxt</code> registry.</p></div>
      <div class="card tilt"><h3>Native curl, brew &amp; sudo tools</h3><p>Zero-dependency HTTP/REST debugging, cross-platform formula bridging, and optional Fomoji identity sync.</p></div>
    </div>

    <!-- Interactive Symbolic Chemistry & 206+ AI Provider Workbench -->
    <div class="sci-workbench" aria-label="Interactive SymPy & 206+ AI Provider Workbench">
      <div class="sci-top">
        <span class="sci-title">⚗️ INTERACTIVE SYMBOLIC CHEMISTRY &amp; 206+ AI PROVIDER WORKBENCH</span>
        <div class="filter-bar" style="margin:0">
          <button class="f-pill on" data-fm="ideal" type="button">PV = nRT</button>
          <button class="f-pill" data-fm="bohr" type="button">Eₙ = -13.6/n²</button>
          <button class="f-pill" data-fm="nernst" type="button">Nernst E°</button>
          <button class="f-pill" data-fm="arrhenius" type="button">k = Ae^(-Ea/RT)</button>
          <button class="f-pill" data-fm="schrodinger" type="button">ψ₂ₚ Orbital</button>
          <button class="f-pill" data-act="bohr" type="button">⚛️ Launch 3D Atom</button>
        </div>
      </div>
      <div class="sci-out" id="sci-out">
        <span id="sci-eq"><b>Ideal Gas Law:</b> P·V = n·R·T → Solved for P (n=2.0 mol, T=298.15 K, V=24.45 L) = <b>2.026 bar</b></span>
        <span style="color:var(--a);font-size:11.5px">SymPy Engine · 206+ AI Providers Ready</span>
      </div>
    </div>
  </div>
</section>

<!-- 05. ARTICLES & ENGINEERING GUIDES -->
<section class="box rv" id="articles">
  <div class="bt"><h2 data-s>Articles</h2><button class="egg" title="Trigger Kawaii Cat Mascot Easter Egg!" aria-label="Kawaii Cat Easter egg"><span class="cat-mini-sp expr" style="background-position:100% 0%"></span></button></div>
  <div class="bb">
    <p class="docs-lead" style="margin-bottom:14px">Engineering deep-dives explaining how CAT CLI v1.0.0 handles terminal launching, workspace isolation, safety guardrails, and multi-provider routing.</p>
    <div class="g2">
      <div class="card tilt">
        <span class="flag">Article 01 · Architecture</span>
        <h3>CWD-First Workspace Resolution</h3>
        <p>Why <code>cat</code> distinguishes its installation directory from your working directory so <code>cd D:\MyProjects\PythonProject && cat</code> opens directly in chat without folder nag dialogs.</p>
        <button type="button" class="key" data-open-doc="workspaces" style="min-height:30px;padding:4px 10px;font-size:11px">Read Guide →</button>
      </div>
      <div class="card tilt">
        <span class="flag">Article 02 · Reliability</span>
        <h3>206+ Providers &amp; Emergency Offline</h3>
        <p>How CAT routes prompts across OpenAI, Anthropic, Gemini, NVIDIA Nemotron, Groq, OpenRouter, and zero-cloud Ollama checkpoints with latency auditing.</p>
        <button type="button" class="key" data-open-doc="providers" style="min-height:30px;padding:4px 10px;font-size:11px">Read Guide →</button>
      </div>
      <div class="card tilt">
        <span class="flag">Article 03 · Safety</span>
        <h3>Command Safety &amp; CI Contracts</h3>
        <p>How read-only introspection flags stay side-effect-free for automation pipelines while state-mutating commands remain strictly human-gated.</p>
        <button type="button" class="key" data-open-doc="safety" style="min-height:30px;padding:4px 10px;font-size:11px">Read Guide →</button>
      </div>
    </div>
  </div>
</section>

<!-- 06. DISTRIBUTION -->
<section class="box rv" id="distribution">
  <div class="bt"><h2 data-s>Distribution</h2><button class="egg" title="Trigger Kawaii Cat Mascot Easter Egg!" aria-label="Kawaii Cat Easter egg"><span class="cat-mini-sp expr" style="background-position:0% 50%"></span></button></div>
  <div class="bb">
    <p>CAT decouples lightweight public launchers from core runtime assets across every package manager.</p>
    <ul class="ar">
      <li><b>Zero source leakage</b>npm and PyPI packages hold ~<span data-count="4">4</span> kB launchers that pull platform-native binaries, verified by SHA<span data-count="256">256</span> checksums from release/manifest/releases.json.</li>
      <li><b>Atomic updates and rollbacks</b>Artifacts are validated against signed manifests before replacing running binaries, with snapshots saved to ~/.cat/versions/.</li>
      <li><b>Command collision prevention</b>cat and catx both ship, avoiding GNU coreutils collisions on Unix, and PowerShell's Get-Content alias is handled cleanly.</li>
    </ul>
    <div class="lk">
      <a class="key" href="https://github.com/kazizillani-oss/CAT_v1.0/releases/latest" target="_blank" rel="noopener">GitHub Releases (v1.0.0)</a>
      <a class="key" href="https://pypi.org/project/cct-cli/" target="_blank" rel="noopener">PyPI (cct-cli)</a>
    </div>
    <h3 style="color:var(--a)">Release verification commands</h3>
    <div class="cmd">python scripts/verify_release.py
python scripts/test_distribution.py
python scripts/build_runtime.py --dry-run<button>Copy</button></div>
  </div>
</section>

<!-- 07. SECURITY -->
<section class="box rv" id="security">
  <div class="bt"><h2 data-s>Security</h2><button class="egg" title="Trigger Kawaii Cat Mascot Easter Egg!" aria-label="Kawaii Cat Easter egg"><span class="cat-mini-sp" style="background-position:100% 50%"></span></button></div>
  <div class="bb">
    <p>Before deploying CAT or its Fomoji identity services, enforce strict secret hygiene.</p>
    <div class="g2">
      <div class="card tilt"><h3>Zero secrets in source</h3><p>Keep API keys, tokens, session secrets and connection strings in environment variables. Copy .env.example to .env (Git-ignored).</p></div>
      <div class="card tilt"><h3>Supabase keys</h3><p>SUPABASE_ANON_KEY is client-safe only with Row Level Security on every table. SUPABASE_SERVICE_ROLE_KEY never goes in client code.</p></div>
      <div class="card tilt"><h3>Stripe keys</h3><p>Only STRIPE_PUBLISHABLE_KEY is client-side. STRIPE_SECRET_KEY and restricted keys (rk_*) stay server-side.</p></div>
      <div class="card tilt"><h3>Database URIs and frontend exposure</h3><p>Never commit DATABASE_URL, MONGODB_URI, MySQL or Redis URIs with credentials. Variables prefixed NEXT_PUBLIC_ or REACT_APP_ reach the browser bundle.</p></div>
    </div>
    <div class="wn"><h3>⚠ Git history secret warning</h3><p>A secret committed in any earlier checkpoint is still in git history. Rotate and invalidate exposed credentials (Google, GitHub, Apple, OpenAI, Stripe, AWS, SendGrid, Twilio) before deploying to production.</p></div>
  </div>
</section>

<!-- 08. LICENSE & ACKNOWLEDGEMENTS SECTION -->
<section class="box in" id="license">
  <div class="bt"><h2 data-s>License &amp; Acknowledgements</h2><button class="egg" title="Trigger Kawaii Cat Mascot Easter Egg!" aria-label="Kawaii Cat Easter egg"><span class="cat-mini-sp expr" style="background-position:50% 100%"></span></button></div>
  <div class="bb">
    <div class="g2">
      <div class="card tilt">
        <span class="flag">SPDX: MIT License · Open Source</span>
        <h3>CAT CLI v<span data-count="1">1</span>.0.0 — Final Release</h3>
        <p>CAT (Coding Agent Terminal) v1.0.0 and VS Code extension v1.0.0 are licensed under the permissive <b>MIT License</b>. Special thanks to OpenCode, Claude Code documentation patterns, Warp, Textual, Rich, SymPy, and Tokyo Night.</p>
        <div class="lic-badges" aria-label="MIT License Permissions">
          <span class="lic-pill">✓ Commercial Use</span>
          <span class="lic-pill">✓ Modification</span>
          <span class="lic-pill">✓ Distribution</span>
          <span class="lic-pill">✓ Private Use</span>
        </div>
        <div class="lk">
          <a class="key p" href="https://github.com/kazizillani-oss/CAT_v1.0" target="_blank" rel="noopener">GitHub (CAT_v1.0)</a>
          <a class="key" href="https://github.com/kazizillani-oss" target="_blank" rel="noopener">Author: Kazi Zillani</a>
        </div>
      </div>
      <div class="card tilt">
        <h3>Copyright &amp; Full License Text</h3>
        <div class="cmd">MIT License · Copyright (c) 2025–2026 Kazi Zillani (kazizillani-oss)<button>Copy</button></div>
        <pre class="lic-pre">Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, subject to the above copyright notice.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED.</pre>
      </div>
    </div>
  </div>
</section>
</div>
"""

    html = html[:docs_and_sections_start] + new_main_sections + html[docs_and_sections_end:]

    # ------------------------------------------------------------------
    # 6. Footer & Parallax Monoliths
    # ------------------------------------------------------------------
    old_footer = """    <button type="button" class="bot-monolith m2" data-feat="tokens" title="Click to open 160+ AI Provider Token Calculator!">160+ AI PROVIDERS · LIVE</button>
    <button type="button" class="bot-monolith m3" data-feat="sha256" title="Click to open SHA-256 Checksum Verifier!">SHA-256 · ~4 kB LAUNCHER</button>
    <button type="button" class="bot-monolith m4" data-feat="molar" title="Click to open Symbolic Molar Mass Calculator!">39+ SYMBOLIC FORMULAS</button>
    <div class="bot-center-wrap">
      <button type="button" class="ft-monument" id="footer-cat-monument" title="Click to launch Lo-Fi Chiptune Synth Radio! 📻">CAT ⬡ v0.8.0b1</button>
      <div class="bot-telemetry">
        <button type="button" class="bot-pill" data-feat="bohr">3D Quantum Orbital</button>
        <button type="button" class="bot-pill" data-feat="radio">Chiptune Synth</button>
        <button type="button" class="bot-pill" data-feat="pomodoro">Focus Timer</button>
        <button type="button" class="bot-pill" id="bot-warp-top">Warp to Top ↑</button>
      </div>
    </div>
  </div>
  <div class="wrap">
    <p style="margin:6px 0 0">CODING AGENT TERMINAL · v0.8.0b1 [beta] · VS Code ext v0.8.6 · 160+ AI Providers<br>MIT © <a href="https://github.com/kazizillani-oss" target="_blank" rel="noopener">Kazi Zillani</a> <button class="egg" title="Trigger Kawaii Cat Mascot Easter Egg!" aria-label="Kawaii Cat Easter egg"><span class="cat-mini-sp" style="background-position:100% 100%"></span></button></p>"""

    new_footer = """    <button type="button" class="bot-monolith m2" data-feat="tokens" title="Click to open 206+ AI Provider Token Calculator!">206+ AI PROVIDERS · LIVE</button>
    <button type="button" class="bot-monolith m3" data-feat="sha256" title="Click to open SHA-256 Checksum Verifier!">SHA-256 · ~4 kB LAUNCHER</button>
    <button type="button" class="bot-monolith m4" data-feat="molar" title="Click to open Symbolic Molar Mass Calculator!">39+ SYMBOLIC FORMULAS</button>
    <div class="bot-center-wrap">
      <button type="button" class="ft-monument" id="footer-cat-monument" title="Click to launch Lo-Fi Chiptune Synth Radio! 📻">CAT ⬡ v1.0.0</button>
      <div class="bot-telemetry">
        <button type="button" class="bot-pill" data-feat="docs">📘 Docs Hub</button>
        <button type="button" class="bot-pill" data-feat="bohr">3D Quantum Orbital</button>
        <button type="button" class="bot-pill" data-feat="radio">Chiptune Synth</button>
        <button type="button" class="bot-pill" id="bot-warp-top">Warp to Top ↑</button>
      </div>
    </div>
  </div>
  <div class="wrap">
    <p style="margin:6px 0 0">CODING AGENT TERMINAL · v1.0.0 [final] · PyPI cct-cli · VS Code ext v1.0.0 · 206+ AI Providers<br>MIT © <a href="https://github.com/kazizillani-oss" target="_blank" rel="noopener">Kazi Zillani</a> · <a href="https://github.com/kazizillani-oss/CAT_v1.0" target="_blank" rel="noopener">kazizillani-oss/CAT_v1.0</a> <button class="egg" title="Trigger Kawaii Cat Mascot Easter Egg!" aria-label="Kawaii Cat Easter egg"><span class="cat-mini-sp" style="background-position:100% 100%"></span></button></p>"""
    html = must_replace(html, old_footer, new_footer, "footer")

    # ------------------------------------------------------------------
    # 7. JavaScript Updates: Boot, CLI Simulator, Docs Hub, Scroll Rail
    # ------------------------------------------------------------------
    html = must_replace(
        html,
        "var bt=$('#boot'),L=['CAT BIOS v0.8.0b1 [TURBO]','160+ ai providers ...... ok','theme: tokyo night ..... ok','easter egg vault ....... locked 🔒','> launching UI'],bi=0;",
        "var bt=$('#boot'),L=['CAT BIOS v1.0.0 [FINAL]','206+ ai providers ...... ok','docs: claude+opencode .. ok','easter egg vault ....... locked 🔒','> launching UI'],bi=0;",
        "boot-seq",
    )

    html = must_replace(
        html,
        "INTERACTIVE CAT CLI v0.8.0b1 CONTROLS & WORKSPACE SIMULATOR",
        "INTERACTIVE CAT CLI v1.0.0 CONTROLS & WORKSPACE SIMULATOR",
        "cli-sim-comment",
    )
    html = must_replace(
        html,
        "$('#cli-scripts-btn').textContent='📁 '+p;",
        "$('#cli-scripts-btn').textContent='📁 CWD: '+p;",
        "cli-cwd-btn",
    )
    html = must_replace(
        html,
        "if(a=='chat'){ctxCount=0;cliCtx.textContent='Context 0K';cliLog1.textContent='[1] > New .cat session started.';cliLog2.textContent='> 🐾 Connected to 160+ AI providers!'}",
        "if(a=='chat'){ctxCount=0;cliCtx.textContent='Context 0K';cliLog1.textContent='[1] > New .cat session started.';cliLog2.textContent='> 🐾 Connected to 206+ verified AI providers!'}",
        "cli-chat-log",
    )
    html = must_replace(
        html,
        "if(a=='docs'){D.getElementById('commands').scrollIntoView({behavior:'smooth'})}",
        "if(a=='docs'){docsWin('intro')}",
        "cli-docs-btn",
    )
    html = must_replace(
        html,
        "cliLog2.textContent='> 🐾 CAT Agent: Routing \"'+v.slice(0,26)+'\" across 160+ AI providers…';",
        "cliLog2.textContent='> 🐾 CAT Agent: Routing \"'+v.slice(0,26)+'\" across 206+ AI providers…';",
        "cli-route-msg",
    )

    old_cmdk = """var CMDK_ITEMS=[
  {label:'🔓 Unlock Easter Egg Vault & 10 Retro Minigames',tag:'Quest',run:function(){unlockVault('Command Palette ⌘K',true)}},
  {label:'📦 Jump to Install Channels (PyPI, Windows, Source, VS Code)',tag:'Section',run:function(){location.hash='#install'}},
  {label:'⌘ Jump to CLI Commands & Automation Safety Contract',tag:'Section',run:function(){location.hash='#commands'}},
  {label:'⚗️ Jump to Features, 39+ Symbolic Formulas & 160+ AI Providers',tag:'Section',run:function(){location.hash='#features'}},
  {label:'🚀 Jump to Distribution (~4 kB SHA256 Verified Launcher)',tag:'Section',run:function(){location.hash='#distribution'}},
  {label:'🔐 Jump to Security & Secret Hygiene',tag:'Section',run:function(){location.hash='#security'}},
  {label:'📜 Jump to MIT License & Copyright Notice',tag:'Section',run:function(){location.hash='#license'}},"""

    new_cmdk = """var CMDK_ITEMS=[
  {label:'📘 Open Interactive CAT Documentation Reader (Claude & OpenCode Style)',tag:'Docs',run:function(){docsWin('intro')}},
  {label:'⚡ Quickstart: Launch `cat` from any CWD (PowerShell / CMD / Bash)',tag:'Docs',run:function(){openDocChapter('starter')}},
  {label:'🐱 Six Specialized Kitties (Aria, Dex, Mira, Sage, Nova, Qala)',tag:'Docs',run:function(){openDocChapter('kitties')}},
  {label:'🔓 Unlock Easter Egg Vault & 10 Retro Minigames',tag:'Quest',run:function(){unlockVault('Command Palette ⌘K',true)}},
  {label:'📦 Jump to Install Channels (PyPI cct-cli, Windows, curl, brew, sudo)',tag:'Section',run:function(){location.hash='#install'}},
  {label:'⌘ Jump to CLI Commands & Automation Safety Contract',tag:'Section',run:function(){location.hash='#commands'}},
  {label:'⚗️ Jump to Features, 39+ Symbolic Formulas & 206+ AI Providers',tag:'Section',run:function(){location.hash='#features'}},
  {label:'📰 Jump to Engineering Articles & Guides',tag:'Section',run:function(){location.hash='#articles'}},
  {label:'🚀 Jump to Distribution (~4 kB SHA256 Verified Launcher)',tag:'Section',run:function(){location.hash='#distribution'}},
  {label:'🔐 Jump to Security & Secret Hygiene',tag:'Section',run:function(){location.hash='#security'}},
  {label:'📜 Jump to Acknowledgements & MIT License',tag:'Section',run:function(){location.hash='#license'}},"""
    html = must_replace(html, old_cmdk, new_cmdk, "cmdk-items")

    old_term_info = """  p.innerHTML='<pre class="tl">CAT v0.8.0b1 · 160+ AI Providers · type help or unlock\\n</pre><label class="ti">❯<input aria-label="Terminal command" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="unlock · help · --doctor · snake · pong · bohr"></label>';
  var o=$('pre',p),n=$('input',p);
  var e=win('term','⬡ cat — terminal',p,40+(CN++%3)*26,110);if(!e)return;
  function say(t){o.textContent+=t+'\\n';o.scrollTop=o.scrollHeight}
  var C={
    help:function(){say('Commands: unlock, --version, --doctor, --debug, update --check, themes, snake, pong, breakout, invaders, flappy, whack, memory, dodge, mines, speed, bohr, 4d, crt, vhs, disco, zerog, matrix, glitch, yarn, laser, fish, nyan, meow, clear')},
    unlock:function(){unlockVault('Terminal unlock command 💻',false);say('🔓 Easter Egg Vault & 10 Retro Minigames Unlocked!')},
    '--version':function(){say('CAT 0.8.0b1 [beta] · VS Code ext v0.8.6')},
    '--doctor':function(){say('✓ Python 3.12  ✓ 24-bit ANSI  ✓ 160+ AI Providers (6 families)  ✓ Kawaii Mascot')},
    '--debug':function(){say('arch: x64 · theme: '+R.dataset.theme+' · vault: '+(vaultUnlocked?'unlocked':'locked')+' · eggs: '+Object.keys(foundEggs).length+'/38')},
    'update --check':function(){say('read-only check: v0.8.0b1 is latest beta.')},"""

    new_term_info = """  p.innerHTML='<pre class="tl">CAT v1.0.0 · 206+ AI Providers · type docs, help or unlock\\n</pre><label class="ti">❯<input aria-label="Terminal command" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="docs · unlock · help · --doctor · snake · bohr"></label>';
  var o=$('pre',p),n=$('input',p);
  var e=win('term','⬡ cat — terminal',p,40+(CN++%3)*26,110);if(!e)return;
  function say(t){o.textContent+=t+'\\n';o.scrollTop=o.scrollHeight}
  var C={
    help:function(){say('Commands: docs, unlock, --version, --doctor, --debug, update --check, themes, snake, pong, breakout, invaders, flappy, whack, memory, dodge, mines, speed, bohr, 4d, crt, vhs, disco, zerog, matrix, glitch, yarn, laser, fish, nyan, meow, clear')},
    unlock:function(){unlockVault('Terminal unlock command 💻',false);say('🔓 Easter Egg Vault & 10 Retro Minigames Unlocked!')},
    '--version':function(){say('CAT 1.0.0 [final] · PyPI cct-cli · VS Code ext v1.0.0')},
    '--doctor':function(){say('✓ Python 3.12  ✓ CWD Workspace Engine  ✓ 206+ AI Providers  ✓ Built-in curl/brew/sudo')},
    '--debug':function(){say('arch: x64 · theme: '+R.dataset.theme+' · repo: kazizillani-oss/CAT_v1.0 · eggs: '+Object.keys(foundEggs).length+'/60')},
    'update --check':function(){say('read-only check: v1.0.0 is the final stable release.')},"""
    html = must_replace(html, old_term_info, new_term_info, "term-win")

    # Replace Fatty CAT Web IDE block with Interactive Documentation Hub (`docsWin`)
    fc_start = html.index("/* Fatty CAT Code (Web Version of CAT CLI — `cct-cli[web]`) Interactive Web IDE Window */")
    fc_end = html.index("function fishRain(){")

    new_docs_js = r"""/* Interactive Documentation Hub (`docsWin` — Anthropic Claude Docs & OpenCode Style) */
var DOC_CHAPTERS={
  intro:{
    title:'01 · Introduction & v1.0.0 Overview',
    html:'<h4>CAT CLI v1.0.0 (Coding Agent Terminal)</h4>'+
      '<p>Distributed on PyPI as <b>cct-cli</b> and hosted at <b>kazizillani-oss/CAT_v1.0</b>. Designed like OpenCode, Claude Code, and Warp in the Tokyo Night theme.</p>'+
      '<div class="cmd">pip install cct-cli\ncat --version   # CAT 1.0.0<button>Copy</button></div>'+
      '<p>Features <b>206+ verified providers</b>, <b>142+ models</b>, <b>39+ SymPy formulas</b>, native <code>curl</code>/<code>brew</code>/<code>sudo</code>, and CWD-first workspace execution.</p>'
  },
  starter:{
    title:'02 · Quickstart & CWD Launch',
    html:'<h4>Launch CAT in Any Project Folder</h4>'+
      '<p>Navigate into any project directory and invoke <code>cat</code>, <code>catx</code>, or <code>cat.exe</code>. CAT automatically binds that working directory without asking you to pick another folder.</p>'+
      '<div class="cmd">cd D:\\MyProjects\\PythonProject\ncat<button>Copy</button></div>'+
      '<div class="cmd"># Read-only diagnostics (CI/CD safe)\ncat --doctor\ncat --debug<button>Copy</button></div>'
  },
  workspaces:{
    title:'03 · Workspaces & Device Isolation',
    html:'<h4>Zero Data Leakage &amp; OS App-Data Separation</h4>'+
      '<p>Your active project directory holds your code while CAT stores machine-local caches and credentials strictly inside OS app-data:</p>'+
      '<div class="cmd">Windows: %LOCALAPPDATA%\\CCT\nLinux:   $XDG_CONFIG_HOME/cct (~/.config/cct)\nmacOS:   ~/Library/Application Support/CCT<button>Copy</button></div>'+
      '<p>Build, Debug, Plan, Research, Agent, and Notebook modes always read and edit inside your launched CWD.</p>'
  },
  kitties:{
    title:'04 · Six Specialized Kitties',
    html:'<h4>AI Agent Roster</h4>'+
      '<p>• <b>Aria (Build)</b> — Implement features &amp; refactor files.<br>'+
      '• <b>Dex (Debug)</b> — Root-cause exceptions &amp; surgical fixes.<br>'+
      '• <b>Mira (Plan)</b> — Step-by-step execution plans &amp; dependency tracking.<br>'+
      '• <b>Sage (Research)</b> — Read-only evidence gathering &amp; comparison.<br>'+
      '• <b>Nova (Agent)</b> — Multi-tool autonomous orchestration.<br>'+
      '• <b>Qala (Science)</b> — SymPy math, chemistry &amp; quantum orbitals.</p>'+
      '<div class="cmd">cat agents list<button>Copy</button></div>'
  },
  tools:{
    title:'05 · Built-in curl, brew & sudo',
    html:'<h4>Zero-Dependency Cross-Platform CLI Utilities</h4>'+
      '<div class="cmd">cat curl https://api.github.com/zen\ncat brew doctor\ncat brew install ripgrep\ncat sudo --status<button>Copy</button></div>'+
      '<p>Use standalone scripts (<code>cat-curl</code>, <code>cat-brew</code>, <code>cat-sudo</code>) or slash commands inside interactive chat (<code>/curl</code>, <code>/brew</code>, <code>/sudo</code>).</p>'
  },
  providers:{
    title:'06 · 206+ AI Providers & Ollama',
    html:'<h4>Multi-Provider Router + Local Offline Mode</h4>'+
      '<p>Supports OpenAI, Anthropic Claude, Google Gemini, Groq, OpenRouter, NVIDIA, DeepSeek, Qwen, Moonshot, and local Ollama models with failover.</p>'+
      '<div class="cmd">cat providers list\ncat models --provider ollama\ncat offline<button>Copy</button></div>'
  },
  rules:{
    title:'07 · Hierarchical Rules & Worktrees',
    html:'<h4>AGENTS.md, CAT.md &amp; Git Workflows</h4>'+
      '<div class="cmd">cat rules --json\ncat worktrees list\ncat graph impact calc_terminal/cli.py<button>Copy</button></div>'
  },
  safety:{
    title:'08 · Automation Safety Contract',
    html:'<h4>CI/CD &amp; Unattended Safety Guarantees</h4>'+
      '<p><b>Read-Only:</b> <code>--version</code>, <code>--debug</code>, <code>update --check</code>, <code>cat brew doctor</code>, <code>cat sudo --status</code> make zero disk mutations.<br>'+
      '<b>State-Changing:</b> <code>update</code>, <code>rollback</code>, and <code>repair</code> are disabled unattended in public builds.</p>'
  },
  about:{
    title:'09 · About & Acknowledgements',
    html:'<h4>Kazi Zillani · MIT License</h4>'+
      '<p>Created by <b>Kazi Zillani (@kazizillani-oss)</b>. Inspired by OpenCode, Anthropic Claude Docs, Warp, Textual, Rich, SymPy, and Tokyo Night.</p>'+
      '<div class="cmd">https://github.com/kazizillani-oss/CAT_v1.0\nhttps://pypi.org/project/cct-cli/<button>Copy</button></div>'
  }
};
function openDocChapter(chKey){
  var key=(DOC_CHAPTERS[chKey]?chKey:'intro');
  $$('#docs-reader .docs-nav-btn').forEach(function(b){b.classList.toggle('on',b.dataset.docTab===key)});
  $$('#docs-reader .docs-ch').forEach(function(p){p.classList.toggle('on',p.dataset.docPane===key)});
  var sec=D.getElementById('docs');
  if(sec)sec.scrollIntoView({behavior:'smooth'});
  setTimeout(updateRailMetrics,120);
}
function docsWin(initialKey){
  unlockEgg('feat-docs','Documentation Hub Opened');
  var box=D.createElement('div');
  box.className='docs-modal-body';
  var keys=Object.keys(DOC_CHAPTERS);
  var navHtml=keys.map(function(k){
    return '<button type="button" class="docs-nav-btn'+(k===(initialKey||'intro')?' on':'')+'" data-md="'+k+'">'+DOC_CHAPTERS[k].title+'</button>';
  }).join('');
  box.innerHTML='<div class="docs-modal-nav">'+navHtml+'</div><div class="docs-modal-pane" id="dm-pane"></div>';
  var w=win('docs','📘 CAT CLI v1.0.0 — DOCS READER',box,Math.max(12,innerWidth/2-260),88);
  if(!w)return;
  w.style.width='min(620px,calc(100vw - 16px))';
  var pane=$('#dm-pane',box);
  function showCh(k){
    var ch=DOC_CHAPTERS[k]||DOC_CHAPTERS.intro;
    pane.innerHTML=ch.html;
    $$('.docs-modal-nav .docs-nav-btn',box).forEach(function(b){b.classList.toggle('on',b.dataset.md===k)});
    beep(680,.04,'sine',.03);
  }
  showCh(DOC_CHAPTERS[initialKey]?initialKey:'intro');
  $$('.docs-modal-nav .docs-nav-btn',box).forEach(function(btn){
    btn.onclick=function(){showCh(btn.dataset.md)};
  });
}
"""
    html = html[:fc_start] + new_docs_js + html[fc_end:]

    # Bind inline #docs sidebar & #articles cards + pathname routing
    html = must_replace(
        html,
        "term:termWin,cmdk:openCmdk,fatty:fattyCatWin,snake:function(){game('snake')},pong:function(){game('pong')},",
        "term:termWin,cmdk:openCmdk,docs:docsWin,snake:function(){game('snake')},pong:function(){game('pong')},",
        "act-map",
    )
    html = must_replace(
        html,
        "if(actName==='term'||actName==='cmdk'||actName==='fatty'||actName==='meow'){ACT[actName]();return}",
        "if(actName==='term'||actName==='cmdk'||actName==='docs'||actName==='meow'){ACT[actName]();return}",
        "runEasterEgg-public",
    )
    html = must_replace(
        html,
        "if(actName==='term'||actName==='cmdk'||actName==='fatty'||actName==='meow'){",
        "if(actName==='term'||actName==='cmdk'||actName==='docs'||actName==='meow'){",
        "click-public",
    )
    html = must_replace(
        html,
        "showToast('🔄 UI & TELEMETRY REFRESHED','All counters, animations & 160+ AI providers synced!','✨');",
        "showToast('🔄 UI & TELEMETRY REFRESHED','All counters, animations & 206+ AI providers synced!','✨');",
        "refresh-toast",
    )
    html = must_replace(
        html,
        "else if(act==='fatty')fattyCatWin();",
        "else if(act==='docs')docsWin('intro');",
        "ctx-docs-action",
    )

    old_sec_ids = """var SEC_IDS=['#top','#install','#commands','#features','#distribution','#security','#license'];
var SEC_NAMES=['00 · HERO','01 · INSTALL','02 · COMMANDS','03 · FEATURES','04 · DIST','05 · SECURITY','06 · LICENSE'];
var secOffsets=[0,300,600,900,1200,1500,1800],maxScrollCache=1,railInsetPx=20,railTravelPx=260;"""
    new_sec_ids = """var SEC_IDS=['#top','#docs','#install','#commands','#features','#articles','#distribution','#security','#license'];
var SEC_NAMES=['00 · HERO','01 · DOCS','02 · INSTALL','03 · COMMANDS','04 · FEATURES','05 · ARTICLES','06 · DIST','07 · SECURITY','08 · LICENSE'];
var secOffsets=[0,260,520,780,1040,1300,1560,1820,2080],maxScrollCache=1,railInsetPx=20,railTravelPx=260;"""
    html = must_replace(html, old_sec_ids, new_sec_ids, "sec-ids")

    html = must_replace(
        html,
        "a.classList.toggle('on',a.getAttribute('href')===(activeIdx===0?'#install':activeHref));",
        "var targetHref=activeHref;(activeHref==='#distribution'||activeHref==='#security')&&(targetHref='#license');a.classList.toggle('on',a.getAttribute('href')===(activeIdx===0?'#docs':targetHref));",
        "tabs-sync",
    )

    # SECRET_CODEX & feature card / widget string updates
    html = must_replace(
        html,
        "{id:'feat-tokens',name:'🧮 160+ AI Token & Cost Estimator',task:'Click the AI STATUS (160+ Providers) line in CAT CLI',act:'tokens'},",
        "{id:'feat-tokens',name:'🧮 206+ AI Token & Cost Estimator',task:'Click the AI STATUS (206+ Providers) line in CAT CLI',act:'tokens'},",
        "codex-tokens",
    )
    html = must_replace(
        html,
        "{id:'fatty-web',name:'🌐 Fatty CAT Code Web IDE',task:'Click 🌐 in navbar or \"🌐 Fatty CAT Code\" button',act:'fatty'},",
        "{id:'feat-docs',name:'📘 Interactive CAT CLI Docs Hub',task:'Click 📘 in navbar or \"📘 Read Docs\" in Hero',act:'docs'},",
        "codex-docs",
    )
    html = must_replace(
        html,
        "/* 7. 🧮 160+ AI Token & Cost Estimator */",
        "/* 7. 🧮 206+ AI Token & Cost Estimator */",
        "tokens-comment",
    )
    html = must_replace(
        html,
        "unlockEgg('feat-tokens','Feature Unlocked: 160+ AI Token & Cost Estimator 🧮');",
        "unlockEgg('feat-tokens','Feature Unlocked: 206+ AI Token & Cost Estimator 🧮');",
        "tokens-unlock",
    )
    html = must_replace(
        html,
        'box.innerHTML=\'<textarea class="fc-ed" id="tk-in" style="min-height:74px" placeholder="Paste prompt to estimate tokens across 160+ AI providers...">',
        'box.innerHTML=\'<textarea class="doc-ed" id="tk-in" style="min-height:74px" placeholder="Paste prompt to estimate tokens across 206+ AI providers...">',
        "tokens-ta",
    )
    html = must_replace(
        html,
        "var w=win('tokens','🧮 160+ AI TOKEN & COST LAB',box,100,115);if(!w)return;",
        "var w=win('tokens','🧮 206+ AI TOKEN & COST LAB',box,100,115);if(!w)return;",
        "tokens-win",
    )
    html = html.replace('class="fc-ed"', 'class="doc-ed"').replace('class="fc-out"', 'class="doc-out"')
    html = must_replace(
        html,
        "value=\"cct-cli==0.8.0b1\"",
        "value=\"cct-cli==1.0.0\"",
        "sha-default",
    )
    html = must_replace(
        html,
        "localStorage.getItem('cat-scratchpad')||'# CAT v0.8.0b1 Session Notes\\n- [x] Verify 160+ AI providers\\n- [x] Test 39+ symbolic formulas\\n- [ ] Publish cct-cli to PyPI'",
        "localStorage.getItem('cat-scratchpad')||'# CAT v1.0.0 Session Notes\\n- [x] Verify 206+ AI providers\\n- [x] Test 39+ symbolic formulas\\n- [x] Publish cct-cli v1.0.0 to PyPI'",
        "scratchpad-default",
    )
    html = must_replace(
        html,
        "value=\"add 160+ AI provider failover\"",
        "value=\"add 206+ AI provider failover\"",
        "gitgen-default",
    )
    html = must_replace(
        html,
        "\"feat(cli): add 160+ AI provider failover\"",
        "\"feat(cli): add 206+ AI provider failover\"",
        "gitgen-out",
    )
    html = must_replace(
        html,
        "var modes=['Build Mode','Hello Mode','Telemetry Mode','Quantum Mode','160+ AI Mode'];",
        "var modes=['Build Mode','Hello Mode','Telemetry Mode','Quantum Mode','206+ AI Mode'];",
        "cli-modes",
    )

    old_tips = """  'CAT orchestrates 160+ AI providers & models across 6 provider families.',
  'Press Ctrl+K (or ⌘K) anytime to open the instant developer Command Palette.',
  'cat --doctor checks Python, terminal capabilities and 160+ AI providers.',"""
    new_tips = """  'Run `cat` in any folder (PowerShell, CMD, bash) — CAT binds to your active CWD automatically!',
  'CAT orchestrates 206+ verified AI providers & 142+ curated models across 6 specialized Kitties.',
  'Press Ctrl+K (or ⌘K) anytime to search docs, commands, Kitties, and arcade tools.',
  'cat --doctor checks Python, CWD workspace health, and 206+ AI providers.',"""
    html = must_replace(html, old_tips, new_tips, "tips")

    # Bind inline Docs sidebar tabs, article links, and pathname routing right before closing IIFE
    doc_wiring_js = """
/* Docs Sidebar Chapter Switcher + Article Deep Links + Clean URL Routing */
$$('#docs-reader .docs-nav-btn').forEach(function(btn){
  btn.onclick=function(){
    var key=btn.dataset.docTab;
    $$('#docs-reader .docs-nav-btn').forEach(function(b){b.classList.toggle('on',b===btn)});
    $$('#docs-reader .docs-ch').forEach(function(p){p.classList.toggle('on',p.dataset.docPane===key)});
    beep(660,.04,'sine',.03);
    setTimeout(updateRailMetrics,80);
  };
});
$$('[data-open-doc]').forEach(function(btn){
  btn.onclick=function(){docsWin(btn.dataset.openDoc)};
});
(function routePathToSection(){
  var p=(location.pathname||'/').toLowerCase().replace(/\\/+$/,'');
  var routeMap={
    '/intro':['docs','intro'],'/intro.html':['docs','intro'],
    '/starter':['docs','starter'],'/starter.html':['docs','starter'],
    '/docs':['docs','intro'],'/docs.html':['docs','intro'],'/documentation':['docs','intro'],
    '/about':['docs','about'],'/about.html':['docs','about'],
    '/acknowledgements':['docs','about'],'/acknowledgements.html':['docs','about'],
    '/install':['install',null],'/installation':['install',null],'/installation.html':['install',null],
    '/commands':['commands',null],'/features':['features',null],
    '/articles':['articles',null],'/articles.html':['articles',null],
    '/distribution':['distribution',null],'/security':['security',null],'/license':['license',null]
  };
  var target=routeMap[p];
  if(target){
    setTimeout(function(){
      if(target[1])openDocChapter(target[1]);
      else{var el=D.getElementById(target[0]);if(el)el.scrollIntoView({behavior:'smooth'})}
    },180);
  }else if(p==='/arcade'){
    setTimeout(function(){arc.classList.add('on');mb.setAttribute('aria-expanded','true')},200);
  }
})();
})();"""
    html = must_replace(html, "\n})();\n</script>", "\n" + doc_wiring_js + "\n</script>", "doc-wiring")

    # Clean any remaining HTML/CSS comments mentioning old versions or 160+
    html = (
        html.replace("v0.8.0b1", "v1.0.0")
        .replace("0.8.0b1", "1.0.0")
        .replace("v0.8.6", "v1.0.0")
        .replace("CAT_v0.7.9", "CAT_v1.0")
        .replace("160+", "206+")
    )

    # Sanity check: ensure zero lingering Fatty CAT strings remain in final HTML
    lower = html.lower()
    for forbidden in ("fattycat", "fatty cat", "v0.8.0b1", "0.8.0b1", "cat_v0.7.9", "not yet published"):
        if forbidden in lower:
            raise RuntimeError(f"Forbidden legacy string still present in generated HTML: {forbidden!r}")

    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT_HTML} ({len(html):,} bytes, {len(html.splitlines()):,} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
