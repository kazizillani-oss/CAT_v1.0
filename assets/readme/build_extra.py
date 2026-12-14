#!/usr/bin/env python3
"""Command board, package card, code-block headers, arcade cards and the box game.

    python assets/readme/build_extra.py
"""
from build_art import (AMBER, AMBER2, BG, BLUE, BROWN, BROWN2, DIM, DIM2, GOLD, GREEN, ICONS, LINE,
                       PANEL, PANEL2, TEXT, bevel, pixels, rect, save, text, tw)

RED, PURPLE, INK = "#f7768e", "#bb9af7", "#1b1208"
Q = chr(34)


def slab(x, y, w, h, depth, face=PANEL2, side="#101017", edge=BROWN2):
    return "".join(rect(x + k, y + k, w, h, side if k > depth // 2 else edge) for k in range(depth, 0, -1)) + bevel(x, y, w, h, face)


def poly(points, fill, extra=""):
    return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}" fill="{fill}" {extra}/>'


def cube(cx, cy, s, top, left, right):
    """Isometric cube centred on the top face's centre."""
    a, b = s * .866, s * .5
    return (poly([(cx, cy - b), (cx + a, cy), (cx, cy + b), (cx - a, cy)], top)
            + poly([(cx - a, cy), (cx, cy + b), (cx, cy + b + s), (cx - a, cy + s)], left)
            + poly([(cx + a, cy), (cx, cy + b), (cx, cy + b + s), (cx + a, cy + s)], right))


# ---------------------------------------------------------------- command board
def commands():
    rows = [
        ("cat / catx / cct", "Launch the interactive terminal and UI", "INTERACTIVE", BLUE),
        ("cat --version", "Show the installed CAT version", "READ-ONLY", GREEN),
        ("cat --debug", "Environment, paths and runtime debug info", "READ-ONLY", GREEN),
        ("cat curl <url>", "Built-in HTTP client with colorized JSON", "BY METHOD", AMBER),
        ("cat brew <command>", "Formula manager and package bridge", "BY COMMAND", AMBER),
        ("cat sudo <command>", "Cross-platform privilege elevation", "BY COMMAND", AMBER),
        ("cat update --check", "Check GitHub Releases without installing", "READ-ONLY", GREEN),
        ("cat update", "Disabled in public builds", "STATE-CHANGE", RED),
        ("cat rollback", "Disabled in public builds", "STATE-CHANGE", RED),
        ("cat repair", "Disabled in public builds; use --doctor", "STATE-CHANGE", RED),
        ("cat --doctor", "Health checks: Python, terminal, providers", "DIAGNOSTIC", PURPLE),
    ]
    W, step = 1000, 54
    H = 74 + len(rows) * step + 12
    n = len(rows)
    css = (".r{animation:wave 6s ease-in-out infinite}@keyframes wave{0%,16%,100%{transform:translate(0,0)}8%{transform:translate(-7px,-4px)}}"
           f".g{{opacity:0;animation:glow 6s linear infinite}}@keyframes glow{{0%{{opacity:0}}6%,10%{{opacity:1}}16%,100%{{opacity:0}}}}"
           ".led{animation:led 1.6s ease-in-out infinite}@keyframes led{50%{opacity:.2}}")
    b = [rect(0, 0, W, H, BG, 'rx="14"')]
    b.append(text(32, 40, "COMMAND", 15, GOLD) + text(286, 40, "PURPOSE", 15, GOLD) + text(886, 40, "SAFETY", 15, GOLD, anchor="middle"))
    b.append(rect(20, 54, W - 40, 2, LINE))
    for i, (cmd, desc, tag, col) in enumerate(rows):
        y = 70 + i * step
        d = f'style="animation-delay:{i * 6 / n:.2f}s"'
        g = [f'<g class="r" {d}>', slab(20, y, W - 48, 42, 7)]
        g.append(f'<g class="g" {d}>{rect(21, y + 1, W - 50, 40, "none", f"stroke={Q}{col}{Q} stroke-width={Q}2.5{Q}")}</g>')
        g.append(text(34, y + 27, cmd, 15, TEXT, length=tw(cmd, 15)))
        g.append(text(286, y + 27, desc, 14.5, DIM, 500, length=tw(desc, 14.5)))
        for k in range(4, 0, -1):
            g.append(rect(816 + k, y + 8 + k, 138, 26, BROWN2 if col == AMBER else "#101017"))
        g.append(rect(816, y + 8, 138, 26, col) + rect(816, y + 8, 138, 2, "#fff", 'opacity=".45"'))
        g.append(rect(824, y + 18, 6, 6, INK, f'class="led" {d}') + text(891, y + 26, tag, 13, INK, 800, "middle"))
        b.append("".join(g) + "</g>")
    save("commands-3d.svg", W, H, css, "".join(b), "CAT CLI commands, their purpose and automation safety")


# ---------------------------------------------------------------- package card
def package():
    W, H = 1000, 250
    css = (".f{animation:f 3.6s ease-in-out infinite}@keyframes f{50%{transform:translateY(-12px)}}"
           ".sh{transform-origin:150px 214px;animation:s 3.6s ease-in-out infinite}@keyframes s{50%{transform:scale(.8);opacity:.6}}"
           ".pk{animation:go 2.4s linear infinite}@keyframes go{0%{transform:translateX(0);opacity:0}15%,85%{opacity:1}100%{transform:translateX(190px);opacity:0}}"
           ".k{animation:press 2.4s ease-in-out infinite}@keyframes press{0%,70%,100%{transform:translateY(0)}82%{transform:translateY(7px)}}")
    b = [rect(0, 0, W, H, BG, 'rx="14"')]
    b.append(f'<ellipse class="sh" cx="150" cy="214" rx="74" ry="11" fill="#000" opacity=".45"/>')
    b.append('<g class="f">' + cube(150, 78, 74, AMBER2, AMBER, BROWN)
             + poly([(118, 59.5), (136, 49), (200, 86), (182, 96.5)], BROWN2, 'opacity=".55"')
             + text(118, 148, "PyPI", 20, INK, 800, "middle", extra='transform="rotate(0)"') + "</g>")
    b.append(text(150, 238, "package: cct-cli", 17, GOLD, anchor="middle"))
    for i in range(10):
        b.append(rect(300 + i * 24, 116, 12, 3, LINE))
    for i in range(3):
        b.append(f'<g class="pk" style="animation-delay:-{i * .8}s">{cube(318, 92, 15, AMBER2, AMBER, BROWN)}</g>')
    b.append(text(408, 156, "pip install cct-cli", 16, DIM, anchor="middle"))
    for i, (name, note) in enumerate([("cat", "canonical"), ("catx", "no collisions"), ("cct", "historic alias")]):
        x = 560 + i * 140
        b.append("".join(rect(x + k, 62 + k, 112, 100, "#101017" if k > 6 else BROWN2) for k in range(12, 0, -1)))
        b.append(f'<g class="k" style="animation-delay:{i * .35}s">' + bevel(x, 62, 112, 100, PANEL, "#c6cdf0", BROWN, 3)
                 + text(x + 56, 122, name, 30, GOLD, 800, "middle") + "</g>")
        b.append(text(x + 56, 204, note, 14, DIM, anchor="middle"))
    b.append(text(756, 34, "terminal commands", 16, GOLD, anchor="middle"))
    save("package.svg", W, H, css, "".join(b), "PyPI package cct-cli installs the commands cat, catx and cct")


# ---------------------------------------------------------------- 3D header for each code block
STRIPS = ["SSL quick fix", "install from PyPI", "launch CAT", "SSL fix: all platforms", "SSL fix: macOS",
          "SSL fix: Linux", "SSL fix: corporate firewall", "SSL fix: last resort", "one-line install",
          "from the cloned repository", "install from source", "contributor setup", "VS Code extension",
          "curl installer", "Homebrew", "system-wide with sudo", "cat curl", "cat brew", "cat sudo",
          "run the test suite"]


def strips():
    for i, title in enumerate(STRIPS):
        W, H = 1000, 46
        css = (".s{animation:s 5s ease-in-out infinite}@keyframes s{0%,50%{transform:translateX(-200px)}100%{transform:translateX(1100px)}}"
               ".d{animation:d 1.8s ease-in-out infinite}@keyframes d{0%,100%{transform:translateY(0)}30%{transform:translateY(-4px)}}"
               ".c{animation:c 1s steps(1) infinite}@keyframes c{50%{opacity:0}}")
        b = [slab(1, 1, W - 10, H - 10, 7, PANEL)]
        for k, col in enumerate(["#ff5f57", "#febc2e", "#28c840"]):
            b.append(f'<circle class="d" style="animation-delay:{k * .18}s" cx="{26 + k * 24}" cy="19" r="7" fill="{col}"/>')
        b.append(text(104, 25, f"❯ {title}", 17, GOLD))
        b.append(rect(104 + tw(f"❯ {title}", 17) + 8, 11, 9, 17, GOLD, 'class="c"'))
        b.append(f'<svg x="3" y="3" width="{W - 14}" height="{H - 14}"><g class="s"><path d="M30 0h60l-30 40h-60z" fill="#fff" opacity=".12"/></g></svg>')
        save(f"code/{i:02d}.svg", W, H, css, "".join(b), title)


# ---------------------------------------------------------------- arcade cards
def card(name, title, hint, scene, extra_css=""):
    W, H = 380, 300
    css = (".bob{animation:bob 1.4s ease-in-out infinite}@keyframes bob{50%{transform:translateY(-8px)}}"
           ".btn{animation:p 1.8s ease-in-out infinite}@keyframes p{50%{transform:translateY(4px)}}" + extra_css)
    b = [slab(2, 2, W - 16, H - 16, 12, PANEL2)]
    b.append(f'<svg x="14" y="14" width="{W - 40}" height="190" viewBox="0 0 340 190">{rect(0, 0, 340, 190, BG)}{scene}</svg>')
    b.append(text(182, 234, title, 22, GOLD, 800, "middle"))
    b.append(rect(106, 254, 152, 26, BROWN2) + '<g class="btn">' + rect(102, 248, 152, 26, GOLD) + text(178, 266, "▶ " + hint, 14, INK, 800, "middle") + "</g>")
    save(f"games/{name}.svg", W, H, css, "".join(b), f"{title}: {hint}")


def cards():
    cat = ["#...#", "##.##", "#####", "#.#.#", "#####", ".###.", "#####", "#.#.#"]
    # runner
    road = poly([(148, 30), (192, 30), (320, 190), (20, 190)], PANEL)
    road += "".join(f'<line x1="{a}" y1="30" x2="{b}" y2="190" stroke="{c}" stroke-width="2"/>'
                    for a, b, c in [(148, 20, AMBER), (163, 120, LINE), (177, 220, LINE), (192, 320, AMBER)])
    bugs = "".join(f'<g class="z" style="animation-delay:-{i * .9}s">{cube(0, 0, 11, "#ff9aad", RED, "#8e3b4c")}</g>' for i in range(3))
    card("runner", "PAW RUNNER 3D", "PLAY", road + bugs + f'<g class="bob">{pixels(cat, 148, 108, 9, GOLD)}</g>',
         ".z{animation:z 2.7s cubic-bezier(.6,0,1,1) infinite}@keyframes z{0%{transform:translate(170px,34px) scale(.3)}100%{transform:translate(250px,200px) scale(1.6)}}")
    # stack
    tower = ""
    for i in range(4):
        tower += cube(170, 140 - i * 26, 52 - i * 5, AMBER2 if i % 2 else GOLD, AMBER, BROWN)
    card("stack", "BOX STACK 3D", "PLAY", tower + f'<g class="mv">{cube(170, 26, 32, "#f7e08a", "#c9a22f", "#8a6f1f")}</g>',
         ".mv{animation:mv 1.6s ease-in-out infinite alternate}@keyframes mv{from{transform:translate(-90px,-4px)}to{transform:translate(90px,-4px)}}")
    # match
    tiles = ""
    for i in range(8):
        x, y = 30 + (i % 4) * 74, 22 + (i // 4) * 80
        word = ["curl", "brew", "sudo", "pip"][(i * 3) % 4]
        d = f'style="transform-origin:{x + 30}px {y + 34}px;animation-delay:-{i * .55:.2f}s"'
        tiles += rect(x + 5, y + 6, 60, 68, BROWN2)
        tiles += f'<g class="fa" {d}>{bevel(x, y, 60, 68, PANEL, "#c6cdf0", BROWN)}{text(x + 30, y + 40, "^.^", 17, GOLD, anchor="middle")}</g>'
        tiles += f'<g class="fb" {d}>{rect(x, y, 60, 68, GOLD)}{text(x + 30, y + 40, word, 17, INK, 800, "middle")}</g>'
    card("match", "COMMAND MATCH", "PLAY", tiles,
         ".fa{animation:fa 4.4s linear infinite}.fb{opacity:0;animation:fb 4.4s linear infinite}"
         "@keyframes fa{0%,40%{transform:scaleX(1);opacity:1}46%{transform:scaleX(0);opacity:1}46.1%,94%{transform:scaleX(0);opacity:0}100%{transform:scaleX(1);opacity:1}}"
         "@keyframes fb{0%,46%{transform:scaleX(0);opacity:0}46.1%{opacity:1}52%,88%{transform:scaleX(1);opacity:1}94%,100%{transform:scaleX(0);opacity:0}}")


# ---------------------------------------------------------------- in-README box game
def boxes():
    W, H = 240, 190

    def base(open_, inside="", css="", label=""):
        cx = 120
        b = [f'<ellipse cx="{cx}" cy="174" rx="78" ry="10" fill="#000" opacity=".35"/>']
        top, a, h = 92, 70, 40
        if open_:
            b.append(poly([(cx, top - h), (cx + a, top), (cx, top + h), (cx - a, top)], BROWN2))
            b.append(poly([(cx - a, top), (cx, top - h), (cx - 26, top - h - 26), (cx - a - 26, top - 26)], AMBER2))
            b.append(poly([(cx + a, top), (cx, top - h), (cx + 26, top - h - 26), (cx + a + 26, top - 26)], GOLD))
            b.append(inside)
        else:
            b.append(poly([(cx, top - h), (cx + a, top), (cx, top + h), (cx - a, top)], AMBER2))
            b.append(poly([(cx - 40, top - 17), (cx - 24, top - 26), (cx + 46, top + 14), (cx + 30, top + 23)], BROWN, 'opacity=".6"'))
        b.append(poly([(cx - a, top), (cx, top + h), (cx, top + h + 44), (cx - a, top + 44)], AMBER))
        b.append(poly([(cx + a, top), (cx, top + h), (cx, top + h + 44), (cx + a, top + 44)], BROWN))
        return "".join(b)

    for i in range(3):
        css = (".w{transform-origin:120px 150px;animation:w 2.6s ease-in-out infinite}"
               "@keyframes w{0%,60%,100%{transform:rotate(0)}68%{transform:rotate(-5deg)}76%{transform:rotate(5deg)}84%{transform:rotate(-3deg)}}")
        body = f'<g class="w" style="animation-delay:{i * .5}s">{base(False)}{text(84, 156, str(i + 1), 26, INK, 800, "middle")}</g>'
        save(f"games/box-{i + 1}.svg", W, H, css, body, f"Closed box {i + 1}")
    pop = ".u{animation:u 1.6s ease-in-out infinite}@keyframes u{50%{transform:translateY(-10px)}}"
    face = ["#.....#", "##...##", "#######", "#.###.#", "###.###", ".#####."]
    save("games/found.svg", W, H, pop, base(True, f'<g class="u">{pixels(face, 85, 56, 10, TEXT)}</g>'), "You found the cat")
    save("games/yarn.svg", W, H, pop, base(True, f'<g class="u"><circle cx="120" cy="92" r="24" fill="{RED}"/>'
         '<path d="M100 84q20-14 40 0M98 96q22 16 44-2M108 72q22 18 8 42" stroke="#8e3b4c" stroke-width="3" fill="none"/></g>'), "A ball of yarn")
    save("games/bug.svg", W, H, pop, base(True, f'<g class="u">{pixels(["#.....#", ".#...#.", "..###..", "#######", "..###..", ".#####.", "#.###.#"], 96, 62, 7, GREEN)}</g>'), "A bug")


if __name__ == "__main__":
    commands(); package(); strips(); cards(); boxes()
    print("extra artwork built")
