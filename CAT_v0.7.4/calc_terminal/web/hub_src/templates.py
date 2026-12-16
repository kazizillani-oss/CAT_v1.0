"""HTML page builders, syntax highlighter, SVG logo, and search/RSS generators for CATX v1.0.0."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from .articles_content import ARTICLES_DATA
from .data import (
    CLI_COMMANDS_DATA,
    FAQ_ITEMS,
    KITTIES_DATA,
    MUSEUM_EXHIBITS,
    PRIMARY_NAV,
    PYPI_URL,
    RELEASE_ARCHIVE,
    RELEASE_V10_DL,
    REPO_URL,
    SITE_BASE,
    VERIFIED_METRICS,
    VSCODE_URL,
)
from .docs_content import DOCS_GROUPS, DOCS_PAGES

DOCS_BY_SLUG = {d["slug"]: d for d in DOCS_PAGES}


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def inline_md(s: str) -> str:
    """Escape text and safely render inline **bold** and `code` spans."""
    e = esc(s)
    e = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", e)
    e = re.sub(r"`([^`]+)`", r"<code>\1</code>", e)
    return e


def inline_ticks_only(s: str) -> str:
    """Convert raw markdown backtick spans inside rich HTML paragraphs/bullets into <code> tags."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", s)


def syntax_highlight(lang: str, code: str) -> str:
    """Apply lightweight deterministic token spans inside <pre> blocks."""
    out_lines: List[str] = []
    for raw_line in code.splitlines():
        e = esc(raw_line)
        stripped = raw_line.lstrip()
        if stripped.startswith("#"):
            out_lines.append(f'<span class="tok-cmt">{e}</span>')
            continue
        # Highlight quoted strings first cleanly on un-spanned text
        e = re.sub(r"(&quot;[^&]*?&quot;|&#x27;[^&]*?&#x27;)", r'<span class="tok-str">\1</span>', e)
        e = re.sub(r"(?<!\w)(--?[a-zA-Z0-9][a-zA-Z0-9_-]*)", r'<span class="tok-flag">\1</span>', e)
        if lang in ("bash", "powershell"):
            e = re.sub(
                r"\b(catx?|cct|cat-curl|cat-brew|cat-sudo|python3?|pip|git|brew|curl|irm|iex|ollama|code)\b",
                r'<span class="tok-cmd">\1</span>',
                e,
            )
        elif lang == "python":
            e = re.sub(
                r"\b(def|class|import|from|return|if|elif|else|for|in|try|except|True|False|None)\b",
                r'<span class="tok-kw">\1</span>',
                e,
            )
        out_lines.append(e)
    return "\n".join(out_lines)


def render_code_block(lang: str, code: str) -> str:
    hi = syntax_highlight(lang.lower(), code)
    return (
        '<div class="cx-code">'
        '<div class="cx-code-head">'
        f'<span class="cx-code-lang">{esc(lang)}</span>'
        '<button type="button" class="cx-copy-btn">Copy</button>'
        "</div>"
        f"<pre><code>{hi}</code></pre>"
        "</div>"
    )


def calc_reading_time(article: dict) -> Tuple[int, int]:
    words = len((article["title"] + " " + article["summary"]).split())
    for sec in article.get("sections", []):
        words += len(sec.get("heading", "").split())
        for p in sec.get("paragraphs", []):
            words += len(re.sub(r"<[^>]+>", "", p).split())
        for b in sec.get("bullets", []):
            words += len(re.sub(r"<[^>]+>", "", b).split())
        if "code" in sec:
            words += len(sec["code"][1].split())
    return max(2, round(words / 160)), words


def render_terminal_widget(prompt_title: str = "cat — simulated browser preview") -> str:
    chips = [
        ("cat", "cat"),
        ("cat --version", "cat --version"),
        ("cat --doctor", "cat --doctor"),
        ("/mode aria", "/mode aria"),
        ("/mode qala", "/mode qala"),
        ("/providers", "/providers"),
        ("/skills", "/skills"),
        ("cat curl", "cat curl https://api.github.com/zen"),
        ("cat brew doctor", "cat brew doctor"),
        ("help", "help"),
    ]
    chip_html = "".join(
        f'<button type="button" class="cx-term-chip" data-cmd="{esc(cmd)}">{esc(lbl)}</button>'
        for lbl, cmd in chips
    )
    return (
        '<div class="cx-term" data-cat-term role="region" aria-label="Simulated CAT CLI Terminal">'
        '<div class="cx-term-bar">'
        '<div class="cx-term-dots">'
        '<i style="background:#f7768e"></i><i style="background:#e0af68"></i><i style="background:#9ece6a"></i>'
        f'<span style="margin-left:6px">{esc(prompt_title)}</span>'
        "</div>"
        '<span class="cx-term-sim-badge">SIMULATED PREVIEW · NO OS EXECUTION</span>'
        "</div>"
        f'<div class="cx-term-chips">{chip_html}</div>'
        '<pre class="cx-term-out">[SIMULATED BROWSER PREVIEW — safe demo; does not execute local shell commands]\n'
        "⬡ CAT CLI v1.0.0 · Coding Agent Terminal (Final Completed Release)\n"
        "Type `help`, `cat --doctor`, `/mode qala`, or click any command chip above.\n"
        "</pre>"
        '<label class="cx-term-in-row"><span>❯</span>'
        '<input type="text" aria-label="Simulated terminal command input" '
        'placeholder="Try: cat --doctor, /mode qala, /providers, help…" autocomplete="off" spellcheck="false">'
        "</label></div>"
    )


def render_arch_explorer() -> str:
    nodes = [
        ("core", "01 · CLI & CWD Engine", "cli.py · first_run.py"),
        ("agents", "02 · Six Kitties & Agents", "ai_modes.py · agents/"),
        ("providers", "03 · 206+ Providers", "aicore.py · providers/"),
        ("safety", "04 · Permissions & Sandbox", "permissions.py · sandbox.py"),
        ("science", "05 · Scientific Engine", "solver.py · reactionsim.py"),
        ("tools", "06 · curl / brew / sudo", "commands/ · fs_watcher.py"),
        ("ext", "07 · MCP & 40 Skills", "mcp.py · skills/builtin/"),
        ("dist", "08 · Install & Web Hub", "pyproject.toml · CAT-Setup"),
    ]
    btns = "".join(
        f'<button type="button" class="cx-arch-node" role="tab" aria-selected="{"true" if k == "core" else "false"}" '
        f'data-layer="{k}"><span>{esc(lbl)}</span><small>{esc(sub)}</small></button>'
        for k, lbl, sub in nodes
    )
    return (
        '<div class="cx-arch" data-arch-explorer>'
        '<div class="cx-arch-nodes" role="tablist" aria-label="CAT Architecture Layers">'
        f"{btns}</div>"
        '<div class="cx-arch-detail" role="tabpanel" aria-live="polite"></div>'
        "</div>"
    )


def render_head(
    title: str,
    description: str,
    canonical_path: str,
    og_type: str = "website",
    extra_css: str = "",
    json_ld: Optional[dict] = None,
) -> str:
    canon = SITE_BASE + canonical_path
    ld_html = ""
    if json_ld:
        ld_html = f'<script type="application/ld+json">{json.dumps(json_ld, ensure_ascii=False)}</script>'
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en" data-theme="tokyo">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
        f"<title>{esc(title)}</title>\n"
        f'<meta name="description" content="{esc(description)}">\n'
        '<meta name="author" content="Kazi Zillani">\n'
        '<meta name="robots" content="index, follow">\n'
        '<meta name="theme-color" content="#0f111a">\n'
        f'<link rel="canonical" href="{esc(canon)}">\n'
        '<link rel="manifest" href="/manifest.json">\n'
        '<link rel="icon" type="image/png" href="/icons/icon-192.png">\n'
        '<link rel="alternate" type="application/rss+xml" title="CATX Engineering Journal RSS" href="/feed.xml">\n'
        '<link rel="alternate" type="application/atom+xml" title="CATX Engineering Journal Atom" href="/atom.xml">\n'
        f'<meta property="og:type" content="{esc(og_type)}">\n'
        '<meta property="og:site_name" content="CATX · CAT CLI v1.0.0 Knowledge Hub">\n'
        f'<meta property="og:title" content="{esc(title)}">\n'
        f'<meta property="og:description" content="{esc(description)}">\n'
        f'<meta property="og:url" content="{esc(canon)}">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{esc(title)}">\n'
        f'<meta name="twitter:description" content="{esc(description)}">\n'
        f"{ld_html}\n"
        '<script>try{var t=localStorage.getItem("cat-theme");if(t)document.documentElement.dataset.theme=t;}catch(e){}</script>\n'
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700;800&family=Press+Start+2P&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">\n'
        '<link rel="stylesheet" href="/hub/catx.css">\n'
        f"{extra_css}"
        "</head>\n"
    )


def render_header(active_nav: str, has_sidebar: bool = False) -> str:
    nav_parts = []
    for lbl, href, key in PRIMARY_NAV:
        cur = ' aria-current="page"' if key == active_nav else ""
        nav_parts.append(f'<a href="{esc(href)}"{cur}>{esc(lbl)}</a>')
    nav_links = "".join(nav_parts)
    side_btn = (
        '<button type="button" class="cx-icon-btn cx-mob-toggle" id="cx-side-toggle" '
        'aria-label="Toggle chapter sidebar" aria-expanded="false">☰</button>'
        if has_sidebar
        else ""
    )
    return (
        '<a class="skip-link" href="#main-content">Skip to content</a>\n'
        '<div id="read-progress" aria-hidden="true"></div>\n'
        '<header class="cx-hdr">\n'
        '  <div class="cx-hdr-in">\n'
        f"    {side_btn}\n"
        '    <a class="cx-brand" href="/">\n'
        '      <span class="cx-brand-dot" aria-hidden="true"></span>\n'
        '      <span>CATX</span>\n'
        '      <span class="cx-badge-v1">v1.0.0 FINAL</span>\n'
        "    </a>\n"
        f'    <nav class="cx-nav" id="cx-main-nav" aria-label="Primary">{nav_links}</nav>\n'
        '    <div class="cx-hdr-actions">\n'
        '      <button type="button" class="cx-btn-search" id="cx-search-btn" data-open-search aria-label="Universal Search (Ctrl+K)">\n'
        '        <span>🔍</span><span class="cx-search-lbl">Search</span><kbd>Ctrl+K</kbd>\n'
        "      </button>\n"
        '      <button type="button" class="cx-icon-btn" id="tb-light-toggle" title="Toggle Dark / Light Theme" aria-label="Toggle Light/Dark theme">☾</button>\n'
        '      <select id="cx-theme-sel" class="cx-theme-select" aria-label="Select theme preset">\n'
        '        <option value="tokyo">Tokyo</option>\n'
        '        <option value="day">Light</option>\n'
        '        <option value="amber">Amber</option>\n'
        '        <option value="green">CRT</option>\n'
        '        <option value="synth">Synth</option>\n'
        "      </select>\n"
        f'      <a class="cx-icon-btn" href="{REPO_URL}" target="_blank" rel="noopener" title="GitHub Repository (kazizillani-oss/CAT_v1.0)" aria-label="GitHub">Git</a>\n'
        '      <button type="button" class="cx-icon-btn cx-mob-toggle" id="cx-mob-nav-btn" aria-label="Toggle site navigation" aria-expanded="false">≡</button>\n'
        "    </div>\n"
        "  </div>\n"
        "</header>\n"
        '<div class="cx-status-strip">\n'
        '  <strong>CAT CLI v1.0.0 — Completed Final Release.</strong> No further CAT CLI feature releases are planned. '
        '<a href="/releases/">Explore v1.0.0 Release Archive →</a>\n'
        "</div>\n"
    )


def render_footer() -> str:
    return (
        '<footer class="cx-ftr">\n'
        '  <div class="cx-ftr-in">\n'
        "    <div>\n"
        '      <h4>CAT CLI · Coding Agent Terminal</h4>\n'
        '      <p style="font-size:13px;color:var(--muted);margin:0 0 10px">Permanent digital knowledge hub, official documentation, verified downloads, engineering journal, and archive for CAT CLI v1.0.0 by Kazi Zillani.</p>\n'
        '      <span class="cx-pill">MIT License · Copyright © 2026 Kazi Zillani</span>\n'
        "    </div>\n"
        "    <div>\n"
        "      <h4>Knowledge Hub</h4>\n"
        "      <ul>\n"
        '        <li><a href="/docs/">Documentation (14 Guides)</a></li>\n'
        '        <li><a href="/articles/">Engineering Journal (10 Articles)</a></li>\n'
        '        <li><a href="/files/">Official Files Library</a></li>\n'
        '        <li><a href="/releases/">Permanent Release Archive</a></li>\n'
        '        <li><a href="/museum/">CAT Digital Museum</a></li>\n'
        "      </ul>\n"
        "    </div>\n"
        "    <div>\n"
        "      <h4>Official Resources</h4>\n"
        "      <ul>\n"
        f'        <li><a href="{REPO_URL}" target="_blank" rel="noopener">GitHub · kazizillani-oss/CAT_v1.0</a></li>\n'
        f'        <li><a href="{PYPI_URL}" target="_blank" rel="noopener">PyPI · cct-cli (1.0.0)</a></li>\n'
        f'        <li><a href="{VSCODE_URL}" target="_blank" rel="noopener">VS Code Extension</a></li>\n'
        f'        <li><a href="{RELEASE_V10_DL}/CAT-Setup.exe" target="_blank" rel="noopener">Windows CAT-Setup.exe (v1.0)</a></li>\n'
        "      </ul>\n"
        "    </div>\n"
        "    <div>\n"
        "      <h4>Feeds &amp; Extras</h4>\n"
        "      <ul>\n"
        '        <li><a href="/about/">About &amp; Attributions</a></li>\n'
        '        <li><a href="/arcade/">CAT Arcade &amp; Vault</a></li>\n'
        '        <li><a href="/feed.xml">RSS Feed (feed.xml)</a></li>\n'
        '        <li><a href="/atom.xml">Atom Feed (atom.xml)</a></li>\n'
        '        <li><a href="/sitemap.xml">Sitemap</a></li>\n'
        "      </ul>\n"
        "    </div>\n"
        "  </div>\n"
        "</footer>\n"
        '<script defer src="/hub/catx.js"></script>\n'
        "</body>\n</html>\n"
    )


def render_section_blocks(sections: List[dict]) -> str:
    parts: List[str] = []
    for sec in sections:
        parts.append(f'<h2 id="{esc(sec["id"])}">{inline_md(sec["heading"])}</h2>')
        for p in sec.get("paragraphs", []):
            parts.append(f"<p>{inline_ticks_only(p)}</p>")
        if "bullets" in sec:
            parts.append("<ul>" + "".join(f"<li>{inline_ticks_only(b)}</li>" for b in sec["bullets"]) + "</ul>")
        if "table" in sec:
            cols, rows = sec["table"]
            th = "".join(f"<th>{inline_md(c)}</th>" for c in cols)
            tb = "".join("<tr>" + "".join(f"<td>{inline_md(cell)}</td>" for cell in row) + "</tr>" for row in rows)
            parts.append(f'<div class="cx-table-wrap"><table class="cx-table"><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table></div>')
        if "code" in sec:
            lang, code = sec["code"]
            parts.append(render_code_block(lang, code))
        if "callout" in sec:
            kind, msg = sec["callout"]
            parts.append(f'<div class="cx-callout {esc(kind)}">{msg}</div>')
    return "\n".join(parts)


def render_doc_sidebar(active_slug: Optional[str] = None) -> str:
    groups_html: List[str] = []
    for gname, slugs in DOCS_GROUPS:
        link_parts = []
        for s in slugs:
            cur = ' aria-current="page"' if s == active_slug else ""
            link_parts.append(f'<a href="/docs/{s}/"{cur}><span>{esc(DOCS_BY_SLUG[s]["short"])}</span></a>')
        links = "".join(link_parts)
        groups_html.append(f'<div class="cx-side-group"><p class="cx-side-title">{esc(gname)}</p><div class="cx-side-links">{links}</div></div>')
    return f'<aside class="cx-sidebar" id="cx-sidebar" aria-label="Documentation Navigation">{"".join(groups_html)}</aside>'


def render_doc_page(idx: int) -> str:
    page = DOCS_PAGES[idx]
    prev_p = DOCS_PAGES[idx - 1] if idx > 0 else None
    next_p = DOCS_PAGES[idx + 1] if idx + 1 < len(DOCS_PAGES) else None
    body_blocks = render_section_blocks(page["sections"])
    if page.get("architecture_widget"):
        body_blocks += render_arch_explorer() + render_terminal_widget("cat — architecture & mode simulation")
    if page.get("faq_widget"):
        body_blocks += "".join(
            f'<div class="cx-card" style="margin-bottom:14px"><h2 id="faq-{i+1}" style="margin:0 0 6px;border:0;padding:0;font-size:16px">{inline_md(q)}</h2>'
            f'<p style="margin:0;color:var(--muted)">{inline_md(a)}</p></div>'
            for i, (q, a) in enumerate(FAQ_ITEMS)
        )

    pager = '<div class="cx-pager">'
    pager += (
        f'<a href="/docs/{prev_p["slug"]}/"><small>← Previous</small><span>{esc(prev_p["short"])}</span></a>'
        if prev_p
        else '<a href="/docs/"><small>← Overview</small><span>All Documentation</span></a>'
    )
    pager += (
        f'<a class="next" href="/docs/{next_p["slug"]}/"><small>Next →</small><span>{esc(next_p["short"])}</span></a>'
        if next_p
        else '<a class="next" href="/articles/"><small>Continue Reading →</small><span>Engineering Journal</span></a>'
    )
    pager += "</div>"

    return (
        render_head(
            f'{page["title"]} · CAT CLI v1.0.0 Docs',
            page["summary"],
            f'/docs/{page["slug"]}/',
            og_type="article",
        )
        + "<body>\n"
        + render_header("docs", has_sidebar=True)
        + '<main id="main-content" class="cx-wrap">\n'
        + '  <div class="cx-docs-layout">\n'
        + render_doc_sidebar(page["slug"])
        + '    <div class="cx-article-layout" style="grid-template-columns:minmax(0,1fr) 220px">\n'
        + '      <article class="cx-content">\n'
        + f'        <div class="cx-crumbs"><a href="/">Home</a><span>/</span><a href="/docs/">Docs</a><span>/</span><span>{esc(page["short"])}</span></div>\n'
        + f'        <h1>{esc(page["title"])}</h1>\n'
        + f'        <p class="cx-lead">{esc(page["summary"])}</p>\n'
        + body_blocks
        + pager
        + "      </article>\n"
        + '      <aside class="cx-toc" aria-label="On This Page"><h4>On This Page</h4><div id="cx-toc-links"></div></aside>\n'
        + "    </div>\n"
        + "  </div>\n"
        + "</main>\n"
        + render_footer()
    )


def render_docs_index() -> str:
    cards = "".join(
        f'<a class="cx-card" href="/docs/{d["slug"]}/">'
        f'<h3>{esc(d["short"])}</h3>'
        f'<p>{esc(d["summary"])}</p>'
        f'<span class="cx-card-meta">v1.0.0 Verified →</span></a>'
        for d in DOCS_PAGES
    )
    return (
        render_head(
            "Documentation · CAT CLI v1.0.0 Official Hub",
            "Complete documentation for CAT CLI v1.0.0: installation, CWD launch, CLI commands, configuration, 206+ providers, Six Kitties, MCP, security, and FAQ.",
            "/docs/",
        )
        + "<body>\n"
        + render_header("docs", has_sidebar=True)
        + '<main id="main-content" class="cx-wrap">\n'
        + '  <div class="cx-docs-layout">\n'
        + render_doc_sidebar(None)
        + '    <section class="cx-content">\n'
        + '      <div class="cx-crumbs"><a href="/">Home</a><span>/</span><span>Documentation</span></div>\n'
        + '      <h1>CAT CLI v1.0.0 Documentation</h1>\n'
        + '      <p class="cx-lead">Official technical documentation verified against the CAT v1.0.0 Python codebase, <code>calc_terminal/</code> runtime, and PyPI package <code>cct-cli</code>.</p>\n'
        + f'      <div class="cx-grid-2">{cards}</div>\n'
        + "    </section>\n"
        + "  </div>\n"
        + "</main>\n"
        + render_footer()
    )


def render_article_page(idx: int) -> str:
    art = ARTICLES_DATA[idx]
    mins, words = calc_reading_time(art)
    prev_a = ARTICLES_DATA[idx - 1] if idx > 0 else None
    next_a = ARTICLES_DATA[idx + 1] if idx + 1 < len(ARTICLES_DATA) else None
    related = [a for i, a in enumerate(ARTICLES_DATA) if i != idx][:3]

    tags_html = "".join(f'<span class="cx-pill">#{esc(t)}</span>' for t in art["tags"])
    rel_cards = "".join(
        f'<a class="cx-card" href="/articles/{r["slug"]}/"><h3>{esc(r["title"])}</h3><p>{esc(r["summary"])}</p></a>'
        for r in related
    )
    pager = '<div class="cx-pager">'
    pager += (
        f'<a href="/articles/{prev_a["slug"]}/"><small>← Previous Article</small><span>{esc(prev_a["title"])}</span></a>'
        if prev_a
        else '<a href="/articles/"><small>← Journal</small><span>All 10 Articles</span></a>'
    )
    pager += (
        f'<a class="next" href="/articles/{next_a["slug"]}/"><small>Next Article →</small><span>{esc(next_a["title"])}</span></a>'
        if next_a
        else '<a class="next" href="/releases/"><small>Archive →</small><span>Release History</span></a>'
    )
    pager += "</div>"

    ld = {
        "@context": "https://schema.org",
        "@type": "TechArticle",
        "headline": art["title"],
        "description": art["summary"],
        "author": {"@type": "Person", "name": "Kazi Zillani", "url": "https://github.com/kazizillani-oss"},
        "version": "1.0.0",
        "url": f'{SITE_BASE}/articles/{art["slug"]}/',
    }

    return (
        render_head(
            f'{art["title"]} · CATX Engineering Journal',
            art["summary"],
            f'/articles/{art["slug"]}/',
            og_type="article",
            json_ld=ld,
        )
        + "<body>\n"
        + render_header("articles")
        + '<main id="main-content" class="cx-wrap">\n'
        + '  <div class="cx-article-layout">\n'
        + '    <article class="cx-content">\n'
        + f'      <div class="cx-crumbs"><a href="/">Home</a><span>/</span><a href="/articles/">Articles</a><span>/</span><span>{esc(art["category"])}</span></div>\n'
        + f'      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px"><span class="cx-pill">{esc(art["category"])}</span><span class="cx-pill">{mins} min read · {words} words</span></div>\n'
        + f'      <h1>{esc(art["title"])}</h1>\n'
        + f'      <div class="cx-card-meta" style="margin-bottom:16px"><span>Author: Kazi Zillani</span><span>Timeline: {esc(art["published"])}</span><span>Archived: {esc(art["updated"])}</span></div>\n'
        + f'      <p class="cx-lead">{esc(art["summary"])}</p>\n'
        + f'      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:22px">{tags_html}<button type="button" class="cx-copy-btn" onclick="window.print()">🖨 Print / Save PDF</button></div>\n'
        + render_section_blocks(art["sections"])
        + pager
        + '      <h2 id="related-articles">Related Engineering Articles</h2>\n'
        + f'      <div class="cx-grid-3">{rel_cards}</div>\n'
        + "    </article>\n"
        + '    <aside class="cx-toc" aria-label="Article Contents"><h4>Table of Contents</h4><div id="cx-toc-links"></div></aside>\n'
        + "  </div>\n"
        + "</main>\n"
        + render_footer()
    )


def render_articles_index() -> str:
    cards: List[str] = []
    for i, a in enumerate(ARTICLES_DATA, 1):
        mins, _ = calc_reading_time(a)
        tags = "".join(f'<span class="cx-pill">{esc(t)}</span>' for t in a["tags"][:3])
        cards.append(
            f'<a class="cx-card" href="/articles/{a["slug"]}/">'
            f'<div class="cx-card-meta"><span>#{i:02d} · {esc(a["category"])}</span><span>{mins} min read</span></div>'
            f'<h3>{esc(a["title"])}</h3>'
            f'<p>{esc(a["summary"])}</p>'
            f'<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:auto">{tags}</div></a>'
        )
    return (
        render_head(
            "Engineering Journal · 10 Articles on CAT CLI v1.0.0",
            "Deep technical notes on CAT CLI's architecture, Chemistry Calc Terminal origin, 207 providers, Textual TUI, safety sandboxing, and final v1.0.0 release.",
            "/articles/",
        )
        + "<body>\n"
        + render_header("articles")
        + '<main id="main-content" class="cx-wrap">\n'
        + '  <section class="cx-content">\n'
        + '    <div class="cx-crumbs"><a href="/">Home</a><span>/</span><span>Engineering Journal</span></div>\n'
        + '    <h1>Engineering Journal</h1>\n'
        + '    <p class="cx-lead">Ten standalone deep-dives written directly from verified source files, internal architecture audits, design memos, and changelog history. <a href="/feed.xml">Subscribe via RSS</a> or <a href="/atom.xml">Atom</a>.</p>\n'
        + f'    <div class="cx-grid-2">{"".join(cards)}</div>\n'
        + "  </section>\n"
        + "</main>\n"
        + render_footer()
    )


def render_files_page(manifest_rows: List[dict]) -> str:
    cats = sorted({r["category"] for r in manifest_rows})
    cat_btns = '<button type="button" class="cx-modal-tab on" data-fcat="all">All (' + str(len(manifest_rows)) + ")</button>" + "".join(
        f'<button type="button" class="cx-modal-tab" data-fcat="{esc(c)}">{esc(c)}</button>' for c in cats
    )
    return (
        render_head(
            "Official Files Library · Verified Checksums & Smart Preview · CATX",
            "Searchable downloadable archive of verified CAT CLI v1.0.0 installers, SVGs, screenshots, VSIX, scientific plots, and markdown docs with SHA-256 checksums.",
            "/files/",
        )
        + "<body>\n"
        + render_header("files")
        + '<main id="main-content" class="cx-wrap">\n'
        + '  <section class="cx-content">\n'
        + '    <div class="cx-crumbs"><a href="/">Home</a><span>/</span><span>Files Library</span></div>\n'
        + '    <h1>Official Downloadable Files Library</h1>\n'
        + f'    <p class="cx-lead">Every item below is a verified file from <code>kazizillani-oss/CAT_v1.0</code> or GitHub Release <code>v1.0</code>, hashed dynamically with real SHA-256 checksums. Use <strong>Preview</strong> for instant inspection of SVGs, PNG/GIF/WebP, Markdown, JSON, HTML graphs, and install scripts.</p>\n'
        + '    <div class="cx-callout"><strong>Honesty Note on PDF / Slides:</strong> No standalone <code>.pdf</code> or presentation file ships inside the repository, so none is fabricated here. Every documentation page and article includes print-to-PDF support (<code>Ctrl+P</code> / Print button).</div>\n'
        + '    <div style="display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin:18px 0 12px">\n'
        + '      <input id="cx-files-q" type="search" aria-label="Search files library" placeholder="Filter by filename, format (SVG, PNG, EXE, VSIX, MD), or description…" style="flex:1;min-width:220px;padding:9px 12px;border-radius:6px;border:1.5px solid var(--border);background:var(--bg-card);color:var(--ink);font:500 13px var(--mo)">\n'
        + "    </div>\n"
        + f'    <div class="cx-modal-tabs" id="cx-files-cats" style="padding:0 0 14px;border:0">{cat_btns}</div>\n'
        + '    <div id="cx-files-host"><p class="mono" style="color:var(--muted)">Loading verified SHA-256 inventory…</p></div>\n'
        + "  </section>\n"
        + "</main>\n"
        + render_footer()
    )


def render_releases_page() -> str:
    blocks: List[str] = []
    for rel in RELEASE_ARCHIVE:
        hl = "".join(f"<li>{inline_md(h)}</li>" for h in rel["highlights"])
        shots = "".join(
            f'<figure class="cx-shot"><img loading="lazy" src="{esc(s)}" alt="{esc(rel["version"])} screenshot"><figcaption>{esc(s.split("/")[-1])} · Historical Archive Asset</figcaption></figure>'
            for s in rel["screenshots"]
        )
        shots_grid = f'<div class="cx-grid-2">{shots}</div>' if shots else ""
        blocks.append(
            f'<article class="cx-card" style="margin-bottom:20px" id="{esc(rel["version"].split()[0])}">'
            f'<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;align-items:center">'
            f'<h2 style="margin:0;border:0;padding:0">{esc(rel["version"])}</h2>'
            f'<span class="cx-pill" style="color:var(--green)">{esc(rel["status"])}</span></div>'
            f'<div class="cx-card-meta"><span>Date: {esc(rel["date"])}</span></div>'
            f'<h3 style="margin:4px 0">{esc(rel["title"])}</h3>'
            f'<ul>{hl}</ul>'
            f'{shots_grid}'
            "</article>"
        )
    return (
        render_head(
            "Permanent Release Archive · CAT CLI v0.5.8 to v1.0.0 Final",
            "Permanent chronological release history of CAT CLI from Kero Edition v0.5.8 and PyPI beta 0.8.0b1 to the final completed v1.0.0 release.",
            "/releases/",
        )
        + "<body>\n"
        + render_header("releases")
        + '<main id="main-content" class="cx-wrap">\n'
        + '  <section class="cx-content">\n'
        + '    <div class="cx-crumbs"><a href="/">Home</a><span>/</span><span>Release Archive</span></div>\n'
        + '    <h1>Permanent Release Archive</h1>\n'
        + '    <div class="cx-callout done"><strong>v1.0.0 Is the Final Release:</strong> All planned features for CAT CLI are complete and preserved here. No future feature development or release updates are planned.</div>\n'
        + "".join(blocks)
        + "  </section>\n"
        + "</main>\n"
        + render_footer()
    )


def render_museum_page() -> str:
    exhibits: List[str] = []
    for ex in MUSEUM_EXHIBITS:
        fig = (
            f'<figure class="cx-shot"><img loading="lazy" src="{esc(ex["image"])}" alt="{esc(ex["title"])}"><figcaption>{esc(ex["era"])} · Verified Artifact</figcaption></figure>'
            if ex["image"]
            else ""
        )
        exhibits.append(
            '<article class="cx-card" style="margin-bottom:20px">'
            f'<span class="cx-pill" style="align-self:flex-start">{esc(ex["era"])}</span>'
            f'<h2 style="margin:4px 0 8px;border:0;padding:0">{esc(ex["title"])}</h2>'
            f'<p>{inline_md(ex["body"])}</p>'
            f'<div class="mono" style="font-size:12px;color:var(--accent-2)">{inline_md(ex["artifact"])}</div>'
            f"{fig}</article>"
        )
    return (
        render_head(
            "CAT Digital Museum · Evolution From Calculator to Coding Agent",
            "Interactive engineering museum chronicling CAT CLI's journey from Chemistry Calc Terminal (CCT) to Coding Agent Terminal v1.0.0.",
            "/museum/",
        )
        + "<body>\n"
        + render_header("museum")
        + '<main id="main-content" class="cx-wrap">\n'
        + '  <section class="cx-content">\n'
        + '    <div class="cx-crumbs"><a href="/">Home</a><span>/</span><span>CAT Digital Museum</span></div>\n'
        + '    <h1>CAT Digital Museum &amp; Interactive Explorer</h1>\n'
        + '    <p class="cx-lead">Explore how a student scientific calculator project grew across 2026 into an autonomous multi-agent coding environment before reaching intentional completion at v1.0.0.</p>\n'
        + "".join(exhibits)
        + '    <h2 id="interactive-architecture">Interactive Architecture Explorer</h2>\n'
        + render_arch_explorer()
        + '    <h2 id="museum-terminal">Interactive Museum Terminal Simulation</h2>\n'
        + render_terminal_widget("cat — museum archive simulator")
        + "  </section>\n"
        + "</main>\n"
        + render_footer()
    )


def render_about_page(repo_root: Path) -> str:
    lic = (repo_root / "LICENSE").read_text(encoding="utf-8", errors="ignore").strip()
    attr_rows = [
        ("rea-reverse-engineer", "morluto (@morluto)", "MIT"),
        ("archify", "tt-a1i (@tt-a1i)", "MIT"),
        ("remotion-best-practices", "Remotion Team (@remotion-dev)", "MIT"),
        ("skillopt-sleep", "Microsoft Research (@microsoft)", "MIT"),
        ("page-mascot", "nilbuild (@nilbuild)", "MIT"),
        ("frontend-design / skill-creator / mcp-builder", "Anthropic (@anthropics)", "MIT"),
        ("find-skills", "Vercel Labs (@vercel-labs)", "MIT"),
        ("superpowers", "Jesse Vincent (@obra)", "MIT"),
        ("ts-wizard", "Matt Pocock (@mattpocock)", "MIT"),
        ("ui-ux-pro-max", "Next Level Builder", "MIT"),
        ("cloudflare-security", "Cloudflare (@cloudflare)", "Apache-2.0"),
        ("addy-agent-skills", "Addy Osmani (@addyosmani)", "MIT"),
        ("impeccable", "Paul Bakaus (@pbakaus)", "MIT"),
        ("humanizer", "Blader (@blader) & CAT", "MIT"),
    ]
    rows_html = "".join(
        f"<tr><td><code>{esc(a)}</code></td><td>{esc(b)}</td><td>{esc(c)}</td></tr>"
        for a, b, c in attr_rows
    )
    return (
        render_head(
            "About CAT CLI & Attributions · Kazi Zillani",
            "Meet creator Kazi Zillani, explore CAT's open-source philosophy, inspect third-party skill attributions (ATTRIBUTIONS.md), and view the MIT License.",
            "/about/",
        )
        + "<body>\n"
        + render_header("about")
        + '<main id="main-content" class="cx-wrap">\n'
        + '  <article class="cx-content">\n'
        + '    <div class="cx-crumbs"><a href="/">Home</a><span>/</span><span>About &amp; Attributions</span></div>\n'
        + '    <h1>About CAT CLI</h1>\n'
        + '    <p class="cx-lead">CAT (Coding Agent Terminal) is a completed independent software engineering project designed and built by <strong>Kazi Zillani</strong> (<code>@kazizillani-oss</code>), a student and solo developer.</p>\n'
        + '    <h2 id="philosophy">Philosophy &amp; Design Identity</h2>\n'
        + '    <ul>\n'
        + '      <li><strong>Terminal-First Clarity:</strong> Built around genuine Python, Textual, and 24-bit ANSI components that work offline and on low-end terminals alike.</li>\n'
        + '      <li><strong>Honest Scope &amp; Safety:</strong> Explicit distinction between read-only automation verbs and mutating operations, paired with transparent platform boundaries.</li>\n'
        + '      <li><strong>Clean Project Boundaries:</strong> Never claim authorship over upstream LLMs or open-source skill ecosystems—attribution stays explicit.</li>\n'
        + '    </ul>\n'
        + '    <h2 id="official-links">Official Project Links</h2>\n'
        + '    <div style="display:flex;gap:10px;flex-wrap:wrap;margin:14px 0">\n'
        + f'      <a class="cx-btn primary" href="{REPO_URL}" target="_blank" rel="noopener">GitHub Repository</a>\n'
        + f'      <a class="cx-btn" href="{PYPI_URL}" target="_blank" rel="noopener">PyPI · cct-cli</a>\n'
        + f'      <a class="cx-btn" href="{VSCODE_URL}" target="_blank" rel="noopener">VS Code Marketplace</a>\n'
        + f'      <a class="cx-btn" href="{RELEASE_V10_DL}/CAT-Setup.exe" target="_blank" rel="noopener">GitHub Release v1.0</a>\n'
        + "    </div>\n"
        + '    <h2 id="attributions">Credits &amp; Third-Party Skill Attributions</h2>\n'
        + '    <p>In addition to 24 CAT-native core skills, CAT CLI bundles 16 upstream open-source skill packages attributed in <a href="/files/">ATTRIBUTIONS.md</a>:</p>\n'
        + '    <div class="cx-table-wrap"><table class="cx-table"><thead><tr><th>CAT Skill ID(s)</th><th>Upstream Creator</th><th>License</th></tr></thead>'
        + f'<tbody>{rows_html}</tbody></table></div>\n'
        + '    <h2 id="license">MIT License</h2>\n'
        + render_code_block("txt", lic)
        + "  </article>\n"
        + "</main>\n"
        + render_footer()
    )


def render_404_page() -> str:
    return (
        render_head(
            "404 · Page Not Found · CATX",
            "The requested CATX documentation or archive page could not be found.",
            "/404.html",
        )
        + "<body>\n"
        + render_header("")
        + '<main id="main-content" class="cx-wrap">\n'
        + '  <section class="cx-content" style="text-align:center;max-width:680px;margin:24px auto">\n'
        + '    <div class="cx-pill" style="color:var(--red);margin-bottom:12px">HTTP 404 · ROUTE NOT FOUND</div>\n'
        + '    <h1>Path Not Found in CATX Archive</h1>\n'
        + '    <p class="cx-lead" style="margin:0 auto 20px">Try searching the full documentation, articles, and files index with Universal Search (<code>Ctrl+K</code>), or jump to a core hub below.</p>\n'
        + '    <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap">\n'
        + '      <button type="button" class="cx-btn primary" data-open-search>🔍 Search CATX</button>\n'
        + '      <a class="cx-btn" href="/">Home</a>\n'
        + '      <a class="cx-btn" href="/docs/">Documentation</a>\n'
        + '      <a class="cx-btn" href="/files/">Files Library</a>\n'
        + '      <a class="cx-btn" href="/arcade/">CAT Arcade</a>\n'
        + "    </div>\n"
        + "  </section>\n"
        + "</main>\n"
        + render_footer()
    )


def render_home_page(mascot_vars_css: str) -> str:
    """Build the streamlined, high-clarity Homepage (`/`), preserving required legacy IDs/sprites
    while separating Arcade minigames cleanly to `/arcade/`."""
    kitties_cards = "".join(
        f'<div class="cx-card"><h3>{esc(name)} <span class="cx-pill">{esc(cmd)}</span></h3><p>{esc(desc)}</p></div>'
        for name, _, cmd, desc in KITTIES_DATA
    )
    metrics_cards = "".join(
        f'<div class="cx-card"><div class="mono" style="font-size:24px;font-weight:800;color:var(--accent)">{esc(num)}</div>'
        f'<h3>{esc(lbl)}</h3><p>{esc(sub)}</p></div>'
        for num, lbl, sub in VERIFIED_METRICS
    )
    cmd_rows = "".join(
        f"<tr><td><code>{esc(c)}</code></td><td>{esc(p)}</td><td><span class=\"cx-pill\">{esc(s)}</span></td></tr>"
        for c, p, s in CLI_COMMANDS_DATA[:9]
    )
    article_cards = "".join(
        f'<a class="cx-card" href="/articles/{a["slug"]}/"><span class="cx-card-meta">{esc(a["category"])} · {calc_reading_time(a)[0]} min read</span><h3>{esc(a["title"])}</h3><p>{esc(a["summary"])}</p></a>'
        for a in ARTICLES_DATA[:6]
    )

    # Keep mascot CSS vars & minimal companion CSS + required responsive rules intact for compatibility
    extra_css = (
        "<style>\n"
        ":root{\n"
        f"{mascot_vars_css}"
        "}\n"
        ".home-hero-grid{display:grid;grid-template-columns:minmax(0,1.18fr) minmax(0,0.82fr);gap:24px;align-items:center}\n"
        ".home-hero-grid > div{min-width:0}\n"
        ".cat-block-svg{width:min(330px,84%);height:auto;display:block;margin-bottom:10px}\n"
        ".companion-dock{display:flex;align-items:center;gap:12px;padding:10px 14px;border:1.5px solid var(--border);border-radius:8px;background:var(--bg-card);margin:14px 0}\n"
        ".mascot-hero,.mascot-perch{width:54px;height:54px;border-radius:8px;border:1.5px solid var(--border-hi);background:var(--bg-elev);cursor:pointer;position:relative;overflow:hidden;padding:0;flex-shrink:0}\n"
        ".mascot-hero-sp,.mascot-sprite{display:block;width:100%;height:100%;background-image:var(--sp-pose);background-size:300% 300%;background-position:50% 50%;image-rendering:auto}\n"
        ".nav-cat{display:inline-flex;align-items:center;gap:6px;padding:4px 8px;border-radius:6px;border:1px solid var(--border);background:var(--bg-elev);color:var(--ink);font:700 11px var(--mo);cursor:pointer}\n"
        ".nav-cat-face{width:18px;height:18px;border-radius:4px;background-image:var(--sp-pose);background-size:300% 300%;background-position:50% 0%}\n"
        ".expr-pill{display:flex;gap:4px;flex-wrap:wrap}\n"
        ".expr-btn{width:26px;height:26px;border-radius:5px;border:1px solid var(--border);background:var(--bg-elev);cursor:pointer;font-size:13px;padding:0;display:grid;place-items:center}\n"
        "@media (min-width:768px) and (max-width:1080px){.home-hero-grid{grid-template-columns:minmax(0,1fr)}}\n"
        "@media (max-width:767px){.home-hero-grid{grid-template-columns:minmax(0,1fr);padding-top:env(safe-area-inset-top,0px)}}\n"
        "@media (prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}\n"
        "</style>\n"
    )

    ld = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "CAT CLI (Coding Agent Terminal)",
        "alternateName": ["cct-cli", "catx", "cct", "CAT_v1.0"],
        "applicationCategory": "DeveloperApplication",
        "operatingSystem": "Windows, macOS, Linux",
        "softwareVersion": "1.0.0",
        "license": "https://opensource.org/licenses/MIT",
        "url": f"{SITE_BASE}/",
        "downloadUrl": PYPI_URL,
        "codeRepository": REPO_URL,
        "author": {"@type": "Person", "name": "Kazi Zillani", "url": "https://github.com/kazizillani-oss"},
    }

    return (
        render_head(
            "CAT CLI v1.0.0 — Coding Agent Terminal | Official Documentation & Hub",
            "CAT CLI v1.0.0 (cct-cli / kazizillani-oss/CAT_v1.0): autonomous AI coding terminal with Six Specialized Kitties (Aria, Dex, Mira, Sage, Nova, Qala), 206+ AI providers, CWD-first workspace detection, native curl/brew/sudo, and permanent engineering archive.",
            "/",
            extra_css=extra_css,
            json_ld=ld,
        )
        + "<body>\n"
        + render_header("home")
        + '<main id="main-content" class="cx-wrap">\n'
        # HERO FIRST SCREEN — CLEAR PRODUCT INTRO + TERMINAL PREVIEW
        + '  <section class="cx-content" style="margin-bottom:26px">\n'
        + '    <div class="home-hero-grid">\n'
        + "      <div>\n"
        + '        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px">\n'
        + '          <span class="cx-pill" style="color:var(--green)">v1.0.0 · FINAL COMPLETED RELEASE</span>\n'
        + '          <span class="cx-pill">MIT Open Source</span>\n'
        + '          <button class="nav-cat" id="nav-cat" type="button" title="Cycle CAT companion pose"><span class="nav-cat-face" id="nav-cat-face"></span><span id="nav-cat-mood">READY</span></button>\n'
        + "        </div>\n"
        + '        <h1 class="cx-hero-title">CAT — Coding Agent Terminal <span style="color:var(--accent)">v1.0.0</span></h1>\n'
        + '        <p class="cx-lead">An autonomous AI coding and scientific computation CLI by solo developer <strong>Kazi Zillani</strong>. Launch directly inside any project folder on Windows, macOS, or Linux across <strong>206+ AI providers</strong>, Six Specialized Kitties, MCP tools, and native CLI utilities.</p>\n'
        + render_code_block("bash", "python -m pip install cct-cli\ncd /your/project\ncatx --version   # CAT v1.0.0 (Final Release)")
        + '        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:14px">\n'
        + '          <a class="cx-btn primary" href="/docs/getting-started/">Read Documentation</a>\n'
        + '          <a class="cx-btn" href="/files/">Files &amp; Checksums</a>\n'
        + '          <a class="cx-btn" href="/articles/">Engineering Journal (10)</a>\n'
        + '          <a class="cx-btn" href="/museum/">Digital Museum</a>\n'
        + '          <a class="cx-btn" href="/arcade/">CAT Arcade</a>\n'
        + "        </div>\n"
        + "      </div>\n"
        + "      <div>\n"
        + render_terminal_widget("cat — interactive CLI preview")
        + '        <div class="companion-dock">\n'
        + '          <button class="mascot-hero" id="mascot-hero" type="button" aria-label="CAT Hero Companion"><span class="mascot-hero-sp" id="mascot-hero-sp"></span></button>\n'
        + '          <button class="mascot-perch" id="mascot" type="button" aria-label="Cycle CAT Companion Expression"><span class="mascot-sprite" id="mascot-sp"></span></button>\n'
        + '          <div style="flex:1;min-width:0">\n'
        + '            <div class="mono" style="font-size:12px;font-weight:700;color:var(--accent)">CAT v1.0.0 Companion</div>\n'
        + '            <div style="font-size:11.5px;color:var(--muted);margin-bottom:6px">Standalone games &amp; secrets live in <a href="/arcade/">CAT Arcade</a>.</div>\n'
        + '            <div class="expr-pill" id="expr-pill" role="toolbar" aria-label="Companion expressions">\n'
        + '              <button type="button" class="expr-btn" data-pose="50% 0%" title="Center">😺</button>\n'
        + '              <button type="button" class="expr-btn" data-pose="0% 50%" title="Focus">⚡</button>\n'
        + '              <button type="button" class="expr-btn" data-pose="100% 50%" title="Build">🛠</button>\n'
        + '              <button type="button" class="expr-btn" data-pose="50% 100%" title="Happy">✨</button>\n'
        + "            </div>\n"
        + "          </div>\n"
        + "        </div>\n"
        + "      </div>\n"
        + "    </div>\n"
        + "  </section>\n"
        # VERIFIED METRICS & FEATURES
        + '  <section id="features" class="cx-content" style="margin-bottom:26px">\n'
        + '    <h2 style="margin-top:0">Verified Architecture &amp; Capabilities</h2>\n'
        + '    <p class="cx-lead">Every figure below is verified directly against <code>calc_terminal/</code> source modules in <code>kazizillani-oss/CAT_v1.0</code>.</p>\n'
        + f'    <div class="cx-grid-3">{metrics_cards}</div>\n'
        + '    <h3>Six Specialized Kitties</h3>\n'
        + f'    <div class="cx-grid-3">{kitties_cards}</div>\n'
        + "  </section>\n"
        # DOCS & ARCHITECTURE TEASER
        + '  <section id="docs" class="cx-content" style="margin-bottom:26px">\n'
        + '    <h2 style="margin-top:0">Documentation &amp; Architecture Explorer</h2>\n'
        + '    <p>Explore 14 structured technical guides covering CWD launching, 206+ providers, MCP servers, 40 bundled skills, AST sandboxing, and troubleshooting.</p>\n'
        + render_arch_explorer()
        + '    <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:12px">\n'
        + '      <a class="cx-btn primary" href="/docs/">Browse All 14 Doc Guides →</a>\n'
        + '      <a class="cx-btn" href="/docs/configuration/">Configuration &amp; Rules</a>\n'
        + '      <a class="cx-btn" href="/docs/mcp/">MCP Integration</a>\n'
        + '      <a class="cx-btn" href="/docs/faq/">FAQ</a>\n'
        + "    </div>\n"
        + "  </section>\n"
        # INSTALL SECTION
        + '  <section id="install" class="cx-content" style="margin-bottom:26px">\n'
        + '    <h2 style="margin-top:0">Install Channels</h2>\n'
        + '    <div class="cx-grid-2">\n'
        + f'      <div><h3>Windows Setup &amp; PowerShell</h3>{render_code_block("powershell", "irm https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main/install.ps1 | iex")}<a href="{RELEASE_V10_DL}/CAT-Setup.exe" target="_blank" rel="noopener">Download CAT-Setup.exe (v1.0 Release)</a></div>\n'
        + f'      <div><h3>macOS, Linux &amp; Source</h3>{render_code_block("bash", "curl -fsSL https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main/install.sh | bash")}<a href="/docs/installation/">All 7 installation options →</a></div>\n'
        + "    </div>\n"
        + "  </section>\n"
        # CLI COMMANDS SUMMARY
        + '  <section id="commands" class="cx-content" style="margin-bottom:26px">\n'
        + '    <h2 style="margin-top:0">Core CLI Commands</h2>\n'
        + f'    <div class="cx-table-wrap"><table class="cx-table"><thead><tr><th>Command</th><th>Purpose</th><th>Safety</th></tr></thead><tbody>{cmd_rows}</tbody></table></div>\n'
        + '    <a class="cx-btn" href="/docs/cli-commands/">Full CLI Commands Reference →</a>\n'
        + "  </section>\n"
        # ENGINEERING JOURNAL TEASER
        + '  <section id="articles" class="cx-content" style="margin-bottom:26px">\n'
        + '    <h2 style="margin-top:0">Engineering Journal &amp; Story</h2>\n'
        + '    <p class="cx-lead">Ten standalone articles documenting CAT from early Chemistry Calc Terminal code through the final v1.0.0 release.</p>\n'
        + f'    <div class="cx-grid-3">{article_cards}</div>\n'
        + '    <a class="cx-btn primary" href="/articles/">Read All 10 Articles →</a>\n'
        + "  </section>\n"
        # DISTRIBUTION / MILESTONES / SECURITY / LICENSE
        + '  <section id="distribution" class="cx-content" style="margin-bottom:26px">\n'
        + '    <h2 style="margin-top:0">Milestones, Files &amp; Completion Archive</h2>\n'
        + '    <div class="cx-grid-3">\n'
        + '      <a class="cx-card" href="/files/"><h3>Official Files Library</h3><p>Download verified installers, SVGs, screenshots, VSIX, scientific plots, and markdown specs with real SHA-256 checksums.</p></a>\n'
        + '      <a class="cx-card" href="/releases/"><h3>Permanent Release Archive</h3><p>v0.5.8 Kero Edition → v0.6 Science → v0.7 Permissions &amp; MCP → Public PyPI Beta → v1.0.0 Final Release (Dec 2026).</p></a>\n'
        + '      <a class="cx-card" href="/museum/"><h3>CAT Digital Museum</h3><p>Explore original reaction solvers, Bloch sphere visualizations, historical screenshots, and architecture notes.</p></a>\n'
        + "    </div>\n"
        + "  </section>\n"
        + '  <section id="security" class="cx-content" style="margin-bottom:26px">\n'
        + '    <h2 style="margin-top:0">Security &amp; Device Isolation</h2>\n'
        + '    <p>CAT keeps source clones free of user caches and keys, isolates config inside OS app-data folders (<code>%LOCALAPPDATA%\\CCT</code>, <code>~/.config/cct</code>), screens <code>AGENTS.md</code> overrides, and scans code blocks via AST before execution. <a href="/docs/security/">Read Security Architecture →</a></p>\n'
        + "  </section>\n"
        + '  <section id="license" class="cx-content" style="margin-bottom:26px">\n'
        + '    <h2 style="margin-top:0">Project Completion &amp; License</h2>\n'
        + '    <div class="cx-callout done"><strong>CAT CLI v1.0.0 Final Announcement:</strong> Development on CAT CLI concluded cleanly with v1.0.0 (December 2026). Published permanently under the <strong>MIT License</strong> (<code>Copyright © 2026 Kazi Zillani</code>). <a href="/about/">About Kazi Zillani &amp; 16 Skill Attributions →</a> · <a href="/arcade/">Visit Dedicated CAT Arcade →</a></div>\n'
        + "  </section>\n"
        + "</main>\n"
        + '<script>\n'
        + "document.addEventListener('DOMContentLoaded',function(){\n"
        + "  var h=document.getElementById('mascot-hero'),hs=document.getElementById('mascot-hero-sp'),m=document.getElementById('mascot'),ms=document.getElementById('mascot-sp'),nf=document.getElementById('nav-cat-face'),nm=document.getElementById('nav-cat-mood'),ep=document.getElementById('expr-pill');\n"
        + "  var poses=['0% 0%','50% 0%','100% 0%','0% 50%','50% 50%','100% 50%','0% 100%','50% 100%','100% 100%'],moods=['READY','BUILD','NOTEBOOK','RESEARCH','PLAN','DEBUG'],i=0;\n"
        + "  function setPose(p){if(hs)hs.style.backgroundPosition=p;if(ms)ms.style.backgroundPosition=p;if(nf)nf.style.backgroundPosition=p;}\n"
        + "  window.addEventListener('pointermove',function(ev){if(!h)return;var r=h.getBoundingClientRect();var dx=(ev.clientX-(r.left+r.width/2))/(innerWidth*0.45),dy=(ev.clientY-(r.top+r.height/2))/(innerHeight*0.45);var col=dx<-0.25?0:(dx>0.25?2:1),row=dy<-0.25?0:(dy>0.25?2:1);setPose((col*50)+'% '+(row*50)+'%');},{passive:true});\n"
        + "  [h,m,document.getElementById('nav-cat')].forEach(function(btn){if(btn)btn.addEventListener('click',function(){i=(i+1)%poses.length;setPose(poses[i]);if(nm)nm.textContent=moods[i%moods.length];});});\n"
        + "  if(ep)ep.addEventListener('click',function(e){var b=e.target.closest('[data-pose]');if(b)setPose(b.dataset.pose);});\n"
        + "});\n"
        + "</script>\n"
        + render_footer()
    )


def build_search_index(manifest_rows: List[dict]) -> List[dict]:
    items: List[dict] = []
    for d in DOCS_PAGES:
        items.append({"cat": "doc", "title": d["title"], "summary": d["summary"], "tags": d["tags"], "url": f'/docs/{d["slug"]}/'})
    for a in ARTICLES_DATA:
        items.append({"cat": "article", "title": a["title"], "summary": a["summary"], "tags": " ".join(a["tags"]) + " " + a["category"], "url": f'/articles/{a["slug"]}/'})
    for r in manifest_rows:
        items.append({"cat": "file", "title": f'{r["name"]} ({r["format"]})', "summary": r["description"], "tags": f'{r["category"]} {r["version"]}', "url": "/files/"})
    for cmd, purp, cls in CLI_COMMANDS_DATA:
        items.append({"cat": "command", "title": cmd, "summary": f"{purp} [{cls}]", "tags": "cli command safety", "url": "/docs/cli-commands/"})
    for rel in RELEASE_ARCHIVE:
        items.append({"cat": "release", "title": f'{rel["version"]} · {rel["title"]}', "summary": rel["highlights"][0], "tags": rel["date"], "url": "/releases/"})
    for q, ans in FAQ_ITEMS:
        items.append({"cat": "faq", "title": q, "summary": ans, "tags": "faq help", "url": "/docs/faq/"})
    return items


def build_rss_and_atom() -> Tuple[str, str]:
    rss_items = []
    atom_entries = []
    for a in ARTICLES_DATA:
        link = f'{SITE_BASE}/articles/{a["slug"]}/'
        rss_items.append(
            "  <item>\n"
            f"    <title>{esc(a['title'])}</title>\n"
            f"    <link>{esc(link)}</link>\n"
            f"    <guid isPermaLink=\"true\">{esc(link)}</guid>\n"
            f"    <category>{esc(a['category'])}</category>\n"
            f"    <description>{esc(a['summary'])}</description>\n"
            "  </item>"
        )
        atom_entries.append(
            "  <entry>\n"
            f"    <title>{esc(a['title'])}</title>\n"
            f"    <link href=\"{esc(link)}\" rel=\"alternate\"/>\n"
            f"    <id>{esc(link)}</id>\n"
            "    <updated>2026-12-16T00:00:00Z</updated>\n"
            f"    <summary>{esc(a['summary'])}</summary>\n"
            "  </entry>"
        )
    rss = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n<channel>\n'
        "  <title>CATX Engineering Journal</title>\n"
        f"  <link>{SITE_BASE}/articles/</link>\n"
        f'  <atom:link href="{SITE_BASE}/feed.xml" rel="self" type="application/rss+xml"/>\n'
        "  <description>Technical deep-dives and engineering notes from CAT CLI v1.0.0 by Kazi Zillani.</description>\n"
        "  <language>en-us</language>\n"
        + "\n".join(rss_items)
        + "\n</channel>\n</rss>\n"
    )
    atom = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom">\n'
        "  <title>CATX Engineering Journal</title>\n"
        f'  <link href="{SITE_BASE}/articles/" rel="alternate"/>\n'
        f'  <link href="{SITE_BASE}/atom.xml" rel="self"/>\n'
        f"  <id>{SITE_BASE}/articles/</id>\n"
        "  <updated>2026-12-16T00:00:00Z</updated>\n"
        + "\n".join(atom_entries)
        + "\n</feed>\n"
    )
    return rss, atom
