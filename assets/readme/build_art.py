#!/usr/bin/env python3
"""Regenerate the animated SVG artwork used by README.md.

    python assets/readme/build_art.py

Standard library only. Colours are sampled from the CAT v1.0 terminal UI.
The 3D screenshot is built separately by build_screenshot.py.
"""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent

BG, PANEL, PANEL2, LINE = "#1e1e24", "#252839", "#202231", "#4a4b5a"
AMBER, AMBER2, GOLD = "#e69646", "#f7c179", "#e0af68"
BROWN, BROWN2 = "#8c551c", "#5c3812"
TEXT, DIM, DIM2, GREEN, BLUE = "#e8e9f5", "#8a8fb5", "#5a5e80", "#8be08b", "#7aa2f7"
MONO = "'JetBrains Mono','Fira Code','Cascadia Code',Consolas,Menlo,'DejaVu Sans Mono',monospace"
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def save(name, w, h, css, body, label):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
        f"<style>{css}{STILL}</style>{body}</svg>\n",
        encoding="utf-8",
    )


def text(x, y, s, size, fill, weight=700, anchor="start", length=None, extra=""):
    fit = f' textLength="{length:.1f}" lengthAdjust="spacingAndGlyphs"' if length else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{MONO}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" xml:space="preserve"{fit} {extra}>{escape(s)}</text>')


def tw(s, size):
    return len(s) * size * 0.6


def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}" {extra}/>'


def pixels(rows, x, y, cell, fill, extra=""):
    d = "".join(
        f"M{x + c * cell:.2f} {y + r * cell:.2f}h{cell + .35:.2f}v{cell + .35:.2f}h-{cell + .35:.2f}z"
        for r, row in enumerate(rows) for c, bit in enumerate(row) if bit == "#")
    return f'<path d="{d}" fill="{fill}" {extra}/>'


def bevel(x, y, w, h, fill, hi=LINE, lo="#12121a", t=2):
    """A panel with the light-top / dark-bottom border of CAT's buttons."""
    return (rect(x, y, w, h, fill) + rect(x, y, w, t, hi) + rect(x, y, t, h * .65, hi)
            + rect(x, y + h - t, w, t, lo) + rect(x + w - t, y + h * .35, t, h * .65, lo))


ICONS = {
    "box":    ["...##...", ".######.", "########", "#.####.#", "#..##..#", "#..##..#", ".#.##.#.", "...##..."],
    "tag":    ["#####...", "#..###..", "#..####.", "########", ".#######", "..#####.", "...###..", "....#..."],
    "puzzle": ["...##...", "...##...", "########", "######..", "########", "..######", "########", "########"],
    "check":  ["........", ".......#", "......##", "#....##.", "##..##..", ".####...", "..##....", "........"],
    "law":    ["...##...", "########", "#..##..#", "##.##.##", "##.##.##", "...##...", "...##...", ".######."],
    "star":   ["...##...", "...##...", "########", ".######.", "..####..", ".######.", ".##..##.", "##....##"],
    "merge":  ["##....##", "##....##", ".#....#.", ".##..##.", "..####..", "...##...", "...##...", "...##..."],
    "screen": ["########", "#......#", "#......#", "#......#", "########", "...##...", "..####..", ".######."],
    "snake":  ["..####..", "..#.##..", "..####..", "#######.", "##.....#", "##.#####", "...####.", "...####."],
    "bolt":   ["....###.", "...###..", "..###...", ".######.", "...###..", "..###...", ".##.....", "##......"],
    "chip":   [".#.##.#.", "########", ".#....#.", "##.##.##", "##.##.##", ".#....#.", "########", ".#.##.#."],
    "prompt": ["##......", ".##.....", "..##....", "...##...", "..##....", ".##.....", "##..####", "....####"],
    "down":   ["...##...", "...##...", "...##...", "########", ".######.", "..####..", "...##...", "########"],
    "mug":    [".#.#.#..", "######..", "######..", "########", "######.#", "########", "######..", "######.."],
    "heart":  [".##..##.", "########", "########", "########", ".######.", "..####..", "...##...", "........"],
    "apple":  [".....##.", "....##..", ".##..##.", "########", "#####...", "#####...", "########", ".##..##."],
    "linux":  ["..####..", ".#.##.#.", ".######.", ".##..##.", "##....##", "##....##", "##....##", "##.##.##"],
    "win":    ["###.###.", "###.###.", "###.###.", "........", "###.###.", "###.###.", "###.###.", "........"],
    "shield": ["########", "########", "##.##.##", "##....##", "###..###", ".######.", "..####..", "...##..."],
}


# ---------------------------------------------------------------- 3D badges
def badge(name, icon, label, value, accent, ink, index):
    fs, pad, h, d = 13, 11, 32, 7
    lw = 34 + tw(label, fs) + pad
    vw = tw(value, fs) + pad * 2
    w = lw + vw
    W, H = int(w + d + 3), h + d + 5
    delay = -(index * 0.37) % 3.2
    css = (
        f".cap{{animation:press 3.2s ease-in-out {-delay:.2f}s infinite}}"
        "@keyframes press{0%,100%{transform:translate(0,0)}50%{transform:translate(3px,3px)}}"
        f".shine{{animation:shine 3.2s ease-in-out {-delay:.2f}s infinite}}"
        f"@keyframes shine{{0%,55%{{transform:translateX(-60px)}}90%,100%{{transform:translateX({w + 60:.0f}px)}}}}"
        f".led{{animation:led 1.6s ease-in-out {-delay:.2f}s infinite}}"
        "@keyframes led{0%,100%{opacity:1}50%{opacity:.2}}"
    )
    x, y = 1, 2
    # extrusion: bottom and right faces stay put while the cap presses into them
    depth = (
        f'<path d="M{x} {y+h}L{x+d} {y+h+d}H{x+lw+d}V{y+h}Z" fill="#101017"/>'
        f'<path d="M{x+lw} {y+h}V{y+h+d}H{x+w+d}L{x+w} {y+h}Z" fill="{accent}"/>'
        f'<path d="M{x+lw} {y+h}V{y+h+d}H{x+w+d}L{x+w} {y+h}Z" fill="#000" opacity=".52"/>'
        f'<path d="M{x+w} {y}L{x+w+d} {y+d}V{y+h+d}L{x+w} {y+h}Z" fill="{accent}"/>'
        f'<path d="M{x+w} {y}L{x+w+d} {y+d}V{y+h+d}L{x+w} {y+h}Z" fill="#000" opacity=".34"/>'
    )
    cap = (
        rect(x, y, lw, h, PANEL) + rect(x + lw, y, vw, h, accent)
        + rect(x, y, w, h / 2, "#fff", 'opacity=".08"')
        + rect(x, y, w, 2, "#fff", 'opacity=".42"') + rect(x, y, 2, h, "#fff", 'opacity=".24"')
        + rect(x, y + h - 2, w, 2, "#000", 'opacity=".3"')
        + pixels(ICONS[icon], x + 11, y + 9, 1.75, accent if accent not in (PANEL, LINE) else GOLD)
        + text(x + 32, y + 21, label, fs, TEXT, length=tw(label, fs))
        + text(x + lw + pad, y + 21, value, fs, ink, 800, length=tw(value, fs))
        + f'<g clip-path="url(#c)"><g class="shine"><path d="M{x+16} {y}h18l-14 {h}h-18z" fill="#fff" opacity=".38"/></g></g>'
        + rect(x + w - 6, y + 4, 3, 3, ink, 'class="led"')
    )
    body = (f'<defs><clipPath id="c">{rect(x, y, w, h, "#fff")}</clipPath></defs>'
            f'{depth}<g class="cap">{cap}</g>')
    save(f"badges/{name}.svg", W, H, css, body, f"{label}: {value}")


DARK = "#1b1208"
BADGES = [
    ("pypi", "box", "PyPI", "cct-cli", BLUE, DARK),
    ("version", "tag", "version", "1.0.0", GOLD, DARK),
    ("vscode", "puzzle", "VS Code", "extension", BLUE, DARK),
    ("ci", "check", "CI", "workflow", GREEN, DARK),
    ("license", "law", "License", "MIT", GREEN, DARK),
    ("stars", "star", "GitHub", "star us", AMBER2, DARK),
    ("prs", "merge", "PRs", "welcome", GREEN, DARK),
    ("platforms", "screen", "platform", "Win | macOS | Linux", GOLD, DARK),
    ("python", "snake", "Python", "3.10-3.13", BLUE, DARK),
    ("ai", "bolt", "AI", "Agentic Runtime", "#bb9af7", DARK),
    ("llms", "chip", "LLMs", "OpenAI | Claude | Gemini | Ollama", AMBER, DARK),
    ("terminal", "prompt", "CLI", "Terminal UI", AMBER2, DARK),
    ("install-curl", "down", "Install", "curl", BLUE, DARK),
    ("install-brew", "mug", "Install", "brew", AMBER, DARK),
    ("install-irm", "prompt", "Install", "irm (PowerShell)", BLUE, DARK),
    ("install-sudo", "shield", "Install", "sudo", "#f7768e", DARK),
    ("opensource", "heart", "Open Source", "forever", GREEN, DARK),
    ("irm-oneliner", "bolt", "install", "irm one-liner", BLUE, DARK),
    ("linux", "linux", "platform", "Linux", AMBER2, DARK),
    ("macos", "apple", "platform", "macOS", TEXT, DARK),
    ("windows", "win", "platform", "Windows", BLUE, DARK),
    ("system-wide", "screen", "scope", "system-wide", BLUE, DARK),
    ("root", "shield", "privileges", "root", "#f7768e", DARK),
]
PAW = ["..##.##..", "..##.##..", "##.....##", "##.###.##", "..#####..", ".#######.", ".#######.", "..##.##.."]


# ---------------------------------------------------------------- hero
# Block letters matching the wordmark on CAT's home screen
CAT = {
    "C": [".#####", "##....", "##....", "##....", "##....", "##....", ".#####"],
    "A": [".####.", "##..##", "##..##", "######", "##..##", "##..##", "##..##"],
    "T": ["######", "..##..", "..##..", "..##..", "..##..", "..##..", "..##.."],
}


def hero():
    W, H, cell = 1200, 520, 25
    css = (
        ".l{animation:bob 4s ease-in-out infinite}.l2{animation-delay:.25s}.l3{animation-delay:.5s}"
        "@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-9px)}}"
        ".sweep{animation:sweep 5s ease-in-out infinite}"
        "@keyframes sweep{0%,35%{transform:translateX(-300px)}80%,100%{transform:translateX(900px)}}"
        ".floor{animation:floor 1.4s linear infinite}@keyframes floor{to{transform:translateY(24px)}}"
        ".p{animation:rise 7s linear infinite}"
        "@keyframes rise{0%{transform:translateY(30px);opacity:0}20%,70%{opacity:.55}100%{transform:translateY(-120px);opacity:0}}"
        ".dot{animation:dot 1.6s ease-in-out infinite}@keyframes dot{50%{opacity:.25}}"
        ".cur{animation:cur 1s steps(1) infinite}@keyframes cur{50%{opacity:0}}"
        ".blink{animation:blink 4s steps(1) infinite;opacity:0}@keyframes blink{0%,92%{opacity:0}93%,100%{opacity:1}}"
        ".open{animation:open 4s steps(1) infinite}@keyframes open{0%,92%{opacity:1}93%,100%{opacity:0}}"
        ".m{opacity:0;animation:mode 7.5s linear infinite}"
        "@keyframes mode{0%{opacity:0}3%,18%{opacity:1}21%,100%{opacity:0}}"
    )
    b = [f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
         f'<stop offset="0" stop-color="{AMBER}"/><stop offset="1" stop-color="{AMBER2}"/></linearGradient>'
         f'<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BG}"/>'
         f'<stop offset="1" stop-color="{BG}" stop-opacity="0"/></linearGradient>']
    total = (6 * 3 * cell) + 2 * 32
    x0 = (W - total) / 2
    xs = [x0 + i * (6 * cell + 32) for i in range(3)]
    y0 = 82
    face = "".join(pixels(CAT[ch], xs[i], y0, cell, "#fff") for i, ch in enumerate("CAT"))
    b.append(f'<clipPath id="word">{face}</clipPath><clipPath id="card"><rect width="{W}" height="{H}" rx="14"/></clipPath></defs>')
    b.append('<g clip-path="url(#card)">' + rect(0, 0, W, H, BG))
    # retro perspective floor
    floor_y = 395
    b.append("".join(f'<line x1="{600 + i * 40}" y1="{floor_y}" x2="{600 + i * 190}" y2="{H}" stroke="{BROWN}" stroke-opacity=".45"/>'
                     for i in range(-15, 16)))
    b.append('<g class="floor">' + "".join(
        rect(0, floor_y + i * 24, W, 1, BROWN, 'opacity=".45"') for i in range(-1, 6)) + "</g>")
    b.append(rect(0, floor_y - 24, W, 24, BG) + rect(0, floor_y, W, 70, "url(#fade)"))
    # header bar, as on the home screen
    b.append(bevel(24, 14, 46, 40, PANEL, "#c6cdf0") + text(47, 40, "≡", 18, TEXT, anchor="middle"))
    b.append(text(92, 40, "⬡ CAT", 16, GOLD))
    b.append(bevel(505, 14, 190, 40, PANEL, "#c6cdf0") + text(600, 39, "Ask Every Time", 14, TEXT, anchor="middle"))
    b.append(bevel(1066, 14, 110, 40, PANEL, "#c6cdf0") + text(1121, 39, "ADMIN", 14, TEXT, anchor="middle"))
    b.append(rect(16, 62, W - 32, 1.5, DIM2))
    # floating pixel paws
    for i, (px, py) in enumerate([(90, 330), (215, 200), (150, 440), (1010, 250), (975, 440), (840, 450), (265, 310), (930, 140)]):
        b.append(f'<g class="p" style="animation-delay:-{i * .9:.1f}s">{pixels(PAW, px, py, 2.8, GOLD)}</g>')
    # 3D wordmark
    for i, ch in enumerate("CAT"):
        g = [f'<g class="l l{i + 1}">']
        g.append(pixels(CAT[ch], xs[i] + 17, y0 + 17, cell, BG, f'stroke="{AMBER2}" stroke-width="4" paint-order="stroke"'))
        for k in range(11, 0, -1):
            g.append(pixels(CAT[ch], xs[i] + k, y0 + k, cell, BROWN2 if k > 5 else BROWN))
        g.append(pixels(CAT[ch], xs[i], y0, cell, "url(#g)"))
        g.append(f'<g clip-path="url(#word)"><g class="sweep"><path d="M{x0 + 60} {y0 - 10}h60l-80 {7 * cell + 30}h-60z" fill="#fff" opacity=".3"/></g></g></g>')
        b.append("".join(g))
    b.append(text(600, 307, "CAT v1.0.0", 20, DIM, anchor="middle"))
    b.append(text(600, 335, "Chemistry • Coding • Intelligence", 18, DIM, anchor="middle"))
    b.append(f'<circle class="dot" cx="373" cy="358" r="5" fill="{GREEN}"/>')
    b.append(text(387, 364, "CAT Build ready · type to start, / for commands", 16, DIM, length=442))
    modes = ["Create", "Analyze", "Build", "Debug", "Research"]
    b.append(bevel(330, 420, 540, 56, PANEL, AMBER2, BROWN))
    b.append(text(354, 455, "❯", 22, GOLD))
    for i, m in enumerate(modes):
        s = f"{m.lower()} something with CAT"
        b.append(f'<g class="m" style="animation-delay:{i * 1.5}s">'
                 + text(386, 455, s, 19, TEXT, length=tw(s, 19))
                 + rect(392 + tw(s, 19), 437, 11, 23, GOLD, 'class="cur"') + "</g>")
    # the cat
    b.append(text(1040, 320, " /\\_/\\", 24, GOLD))
    b.append(f'<g class="open">{text(1040, 350, "( o.o )", 24, GOLD)}</g>')
    b.append(f'<g class="blink">{text(1040, 350, "( -.- )", 24, GOLD)}</g>')
    b.append(text(1040, 380, " > ^ <", 24, GOLD))
    b.append("</g>")
    save("hero.svg", W, H, css, "".join(b), "CAT v1.0.0 — Coding Agent Terminal. Chemistry, Coding, Intelligence.")


# ---------------------------------------------------------------- nav buttons
def button(name, icon, label, index):
    w, h, d = 186, 52, 8
    css = (f".c{{animation:f 3s ease-in-out {index * .3:.1f}s infinite}}"
           "@keyframes f{0%,100%{transform:translate(0,0);}50%{transform:translate(0,4px)}}"
           f".u{{animation:u 3s ease-in-out {index * .3:.1f}s infinite}}"
           "@keyframes u{0%,30%{opacity:.15}50%{opacity:1}70%,100%{opacity:.15}}")
    lw = tw(label, 16)
    sx = (w - lw - 26) / 2
    body = (rect(2, 2 + d, w, h, "#101017") + rect(2, h - 2, w, d, BROWN2)
            + '<g class="c">' + bevel(2, 2, w, h, PANEL, "#c6cdf0", BROWN, 3)
            + pixels(ICONS[icon], 2 + sx, 20, 2, GOLD)
            + text(2 + sx + 28, 34, label, 16, TEXT, length=lw)
            + rect(14, h - 6, w - 24, 2, GOLD, 'class="u"') + "</g>")
    save(f"buttons/{name}.svg", w + 8, h + d + 6, css, body, label)


# ---------------------------------------------------------------- walking-cat divider
def divider():
    W, H = 1200, 56
    css = (".w{animation:walk 11s linear infinite}@keyframes walk{from{transform:translateX(-80px)}to{transform:translateX(1260px)}}"
           ".a{animation:a .5s steps(1) infinite}@keyframes a{50%{opacity:0}}"
           ".b{opacity:0;animation:b .5s steps(1) infinite}@keyframes b{50%{opacity:1}}"
           ".q{opacity:.12;animation:q 11s linear infinite}@keyframes q{0%{opacity:.12}3%{opacity:.9}25%,100%{opacity:.12}}")
    top = ["..........#..#", "#.........####", "#.........#.#.", ".#........####",
           "..###########.", "..##########..", "..##########.."]
    f1 = top + ["..#.#....#.#..", ".#..#....#..#."]
    f2 = top + ["...##.....##..", "...#......#..."]
    b = [rect(0, 45, W, 2, LINE)]
    for i in range(22):
        x = 26 + i * 54
        b.append(f'<g class="q" style="animation-delay:{-11 + (x + 80) / 1340 * 11:.2f}s">{pixels(PAW, x, 47 if i % 2 else 48, 1.0, GOLD)}</g>')
    b.append(f'<g class="w"><g class="a">{pixels(f1, 0, 18, 3, GOLD)}</g><g class="b">{pixels(f2, 0, 18, 3, GOLD)}</g></g>')
    save("divider.svg", W, H, css, "".join(b), "A pixel cat walking across the page")


# ---------------------------------------------------------------- typing terminal
def terminal():
    W, H, fs = 1000, 410, 17
    lines = [
        ("$ ", "pip install cct-cli", TEXT),
        ("# ", "or the one-liner on Linux and macOS", DIM),
        ("$ ", "curl -fsSL .../CAT_v1.0/main/install.sh | bash", TEXT),
        ("$ ", "cat --version", TEXT),
        ("  ", "CAT v1.0.0", GOLD),
        ("$ ", "cat brew doctor", TEXT),
        ("$ ", "cat sudo --status", TEXT),
        ("$ ", "cat", GREEN),
    ]
    total, step = 14.0, 1.3
    css, b = [".cur{animation:cur 1s steps(1) infinite}@keyframes cur{50%{opacity:0}}"], []
    b.append(rect(0, 0, W, H, BG, 'rx="14"') + rect(0, 0, W, 44, PANEL, 'rx="14"') + rect(0, 30, W, 14, PANEL))
    for i, c in enumerate(["#ff5f57", "#febc2e", "#28c840"]):
        b.append(f'<circle cx="{26 + i * 24}" cy="22" r="7" fill="{c}"/>')
    b.append(text(W / 2, 27, "kazi — cat — zsh", 14, DIM, anchor="middle"))
    for i, (p, s, col) in enumerate(lines):
        y = 82 + i * 40
        x = 34
        full = p + s
        w = tw(full, fs)
        a = (0.3 + i * step) / total * 100
        z = a + min(len(s) * .03, 1.0) / total * 100
        n = max(len(s), 2)
        b.append(text(x, y, full, fs, col, length=w) if p != "$ " else
                 text(x, y, "$", fs, GOLD) + text(x + tw("$ ", fs), y, s, fs, col, length=tw(s, fs)))
        # a background-coloured cover slides right, revealing the line one character at a time
        css.append(f".k{i}{{animation:k{i} {total}s linear infinite}}"
                   f"@keyframes k{i}{{0%,{a:.2f}%{{transform:translateX(0);animation-timing-function:steps({n})}}"
                   f"{z:.2f}%,96%{{transform:translateX({w + 8:.0f}px)}}100%{{transform:translateX(0)}}}}")
        b.append(f'<svg x="{x - 2}" y="{y - 18}" width="{w + 8:.0f}" height="26">'
                 f'<rect class="k{i}" style="transform:translateX({w + 8:.0f}px)" width="{w + 8:.0f}" height="26" fill="{BG}"/></svg>')
    b.append(rect(34 + tw("$ cat ", fs), 347, 10, 20, GOLD, 'class="cur end"'))
    css.append(f".cur.end{{animation:cur 1s steps(1) infinite,end {total}s steps(1) infinite}}"
               "@keyframes end{0%{visibility:hidden}69%{visibility:visible}96%{visibility:hidden}}")
    b.append(rect(.75, .75, W - 1.5, H - 1.5, "none", f'rx="14" stroke="{LINE}" stroke-width="1.5"'))
    save("terminal.svg", W, H, "".join(css), "".join(b), "Terminal: pip install cct-cli, cat --version, cat brew doctor, cat sudo --status, cat")


# ---------------------------------------------------------------- feature panels
def features():
    W, H = 1200, 440
    cards = [
        ("prompt", "Developer Utilities", ["Built-in curl, brew and", "sudo, out of the box"]),
        ("screen", "Terminal UI", ["Split-pane Textual layout,", "spinners and sound effects"]),
        ("merge", "Workspaces", ["Detects git roots, parses", "manifests, indexes files"]),
        ("chip", "Science Calculator", ["39+ formulas, 2D/3D graphs,", "quantum orbital sims"]),
        ("bolt", "AI Orchestrator", ["Multi-provider with", "automatic failover"]),
        ("puzzle", "Extensible", [".cat chat store and", ".catxt extension registry"]),
    ]
    css = (".c{animation:float 5s ease-in-out infinite}@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}"
           ".g{opacity:0;animation:glow 9s linear infinite}@keyframes glow{0%{opacity:0}4%,13%{opacity:1}18%,100%{opacity:0}}"
           ".i{animation:hop 1.8s ease-in-out infinite}@keyframes hop{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}")
    b = [rect(0, 0, W, H, BG, 'rx="14"')]
    for n, (icon, title, desc) in enumerate(cards):
        x, y = 30 + (n % 3) * 388, 30 + (n // 3) * 200
        cw, ch = 352, 166
        g = [f'<g class="c" style="animation-delay:-{n * .7:.1f}s">']
        for k in range(10, 0, -1):
            g.append(rect(x + k, y + k, cw, ch, "#101017" if k > 3 else BROWN2))
        g.append(bevel(x, y, cw, ch, PANEL2, LINE))
        g.append(f'<g class="g" style="animation-delay:{n * 1.5}s">{rect(x + 1, y + 1, cw - 2, ch - 2, "none", f"stroke={chr(34)}{AMBER2}{chr(34)} stroke-width={chr(34)}3{chr(34)}")}</g>')
        g.append(f'<g class="i" style="animation-delay:-{n * .3:.1f}s">{pixels(ICONS[icon], x + 20, y + 20, 3.5, GOLD)}</g>')
        g.append(text(x + 62, y + 40, title, 19, GOLD))
        g.append(rect(x + 16, y + 64, cw - 32, 2, "#12121a"))
        for i, line in enumerate(desc):
            g.append(text(x + 20, y + 102 + i * 28, line, 17, TEXT, 500, length=min(tw(line, 17), cw - 36)))
        b.append("".join(g) + "</g>")
    save("features.svg", W, H, css, "".join(b), "Key features: developer utilities, terminal UI, workspaces, science calculator, AI orchestrator, extensibility")


# ---------------------------------------------------------------- provider marquee
def providers():
    W, H = 1200, 80
    names = [("OpenAI", GREEN), ("Anthropic", AMBER), ("Gemini", BLUE), ("Groq", "#f7768e"), ("OpenRouter", "#bb9af7"), ("Ollama", TEXT)]
    chips, x = [], 0
    for name, col in names:
        w = tw(name, 18) + 58
        chips.append(rect(x + 5, 25, w, 42, "#101017") + bevel(x, 19, w, 42, PANEL, "#c6cdf0", BROWN)
                     + rect(x + 17, 35, 10, 10, col) + text(x + 38, 46, name, 18, TEXT, length=tw(name, 18)))
        x += w + 28
    strip = "".join(chips)
    css = f".m{{animation:m 18s linear infinite}}@keyframes m{{to{{transform:translateX(-{x:.0f}px)}}}}"
    body = (rect(0, 0, W, H, BG, 'rx="12"') + f'<g class="m">' +
            "".join(f'<g transform="translate({k * x:.0f} 0)">{strip}</g>' for k in range(4)) + "</g>"
            f'<defs><linearGradient id="f"><stop offset="0" stop-color="{BG}"/><stop offset=".1" stop-color="{BG}" stop-opacity="0"/>'
            f'<stop offset=".9" stop-color="{BG}" stop-opacity="0"/><stop offset="1" stop-color="{BG}"/></linearGradient></defs>'
            + rect(0, 0, W, H, "url(#f)", 'rx="12"'))
    save("providers.svg", W, H, css, body, "AI providers: OpenAI, Anthropic, Gemini, Groq, OpenRouter, Ollama")


# ---------------------------------------------------------------- footer
def footer():
    W, H = 1200, 290
    font = {
        "P": ["####", "#..#", "####", "#...", "#..."], "A": ["####", "#..#", "####", "#..#", "#..#"],
        "W": ["#...#", "#...#", "#.#.#", "##.##", "#...#"], "S": ["####", "#...", "####", "...#", "####"],
    }
    css = (".l{animation:j 2.4s ease-in-out infinite}@keyframes j{0%,60%,100%{transform:translateY(0)}30%{transform:translateY(-14px)}}"
           ".s{animation:t 2.5s ease-in-out infinite}@keyframes t{50%{opacity:.1}}"
           ".open{animation:o 4s steps(1) infinite}@keyframes o{0%,92%{opacity:1}93%,100%{opacity:0}}"
           ".blink{opacity:0;animation:k 4s steps(1) infinite}@keyframes k{0%,92%{opacity:0}93%,100%{opacity:1}}")
    b = [rect(0, 0, W, H, BG, 'rx="14"')]
    for i in range(46):
        x, y = (i * 263 + 41) % (W - 20) + 10, (i * 97 + 17) % (H - 20) + 10
        b.append(rect(x, y, 3, 3, TEXT if i % 3 else GOLD, f'class="s" style="animation-delay:-{i * .31 % 2.5:.2f}s" opacity=".5"'))
    cell = 18
    x = (W - (4 + 4 + 5 + 4 + 3) * cell) / 2
    for i, ch in enumerate("PAWS"):
        g = [f'<g class="l" style="animation-delay:{i * .18:.2f}s">']
        for k in range(8, 0, -1):
            g.append(pixels(font[ch], x + k, 44 + k, cell, BROWN2 if k > 3 else BROWN))
        g.append(pixels(font[ch], x, 44, cell, GOLD))
        b.append("".join(g) + "</g>")
        x += (len(font[ch][0]) + 1) * cell
    for state, eyes in (("open", "o.o"), ("blink", "-.-")):
        line = "/\\_/\\  (" + eyes + ")  Paws on keyboard."
        b.append(f'<g class="{state}">' + text(600, 186, line, 20, GOLD, anchor="middle") + "</g>")
    b.append(text(600, 230, "CODING AGENT TERMINAL · v1.0.0", 17, DIM, anchor="middle"))
    b.append(text(600, 260, "MIT © Kazi Zillani", 14, DIM2, anchor="middle"))
    save("footer.svg", W, H, css, "".join(b), "PAWS — CAT Coding Agent Terminal v1.0.0, MIT, Kazi Zillani")


if __name__ == "__main__":
    for i, (n, icon, label, value, accent, ink) in enumerate(BADGES):
        badge(n, icon, label, value, accent, ink, i)
    for i, (n, icon, label) in enumerate([("install", "down", "Install"), ("commands", "prompt", "Commands"),
                                          ("features", "star", "Features"), ("arcade", "box", "Arcade"), ("contribute", "merge", "Contribute")]):
        button(n, icon, label, i)
    hero(); divider(); terminal(); features(); providers(); footer()
    print("built", len(list(OUT.rglob("*.svg"))), "SVG files")
