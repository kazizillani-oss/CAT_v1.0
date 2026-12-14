#!/usr/bin/env python3
"""Draw every command block in README.md as an animated 3D terminal window.

The commands are read from the "Copy" sections of README.md, so edit the
command there and run:

    python assets/readme/build_code.py
"""
import re
from pathlib import Path

from build_art import AMBER, AMBER2, BG, BLUE, BROWN, BROWN2, DIM, DIM2, GOLD, GREEN, LINE, PANEL, TEXT, rect, save, text, tw

ROOT = Path(__file__).resolve().parents[2]
TITLES = ["SSL quick fix", "install from PyPI", "launch CAT", "SSL fix: all platforms", "SSL fix: macOS",
          "SSL fix: Linux", "SSL fix: corporate firewall", "SSL fix: last resort", "one-line install",
          "from the cloned repository", "install from source", "contributor setup", "VS Code extension",
          "curl installer", "Homebrew", "system-wide with sudo", "cat curl", "cat brew", "cat sudo",
          "run the test suite"]

W, FS, LH, BAR, D = 1000, 16, 27, 46, 14
TEXT_X, COLS = 68, 90          # characters that fit on one row
TYPE_SECONDS, LOOP = 4.0, 18.0
PURPLE = "#bb9af7"

TOKEN = re.compile(r"""(?P<str>"[^"]*"|'[^']*')|(?P<url>https?://\S+)|(?P<flag>(?<![\w-])--?[A-Za-z][\w-]*)"""
                   r"""|(?P<op>\|\||&&|[|;]|(?<=\s)=(?=\s))|(?P<var>\$[A-Za-z_][\w:]*|%\w+%)""")
COLORS = {"str": AMBER2, "url": PURPLE, "flag": BLUE, "op": AMBER, "var": PURPLE}


def colorize(line):
    """One colour per character of a command line."""
    colors = [TEXT] * len(line)
    for m in TOKEN.finditer(line):
        colors[m.start():m.end()] = [COLORS[m.lastgroup]] * len(m.group())
    first = re.match(r"\s*(?:sudo\s+)?([^\s]+)", line)
    if first and not line.lstrip().startswith('"'):
        colors[first.start(1):first.end(1)] = [GREEN] * len(first.group(1))
    comment = re.search(r"(^|\s)#.*$", line)
    if comment:
        colors[comment.start():] = [DIM] * (len(line) - comment.start())
    return colors


def wrap(line):
    """Split a long line at spaces; yields (start, end) slices."""
    start = 0
    while len(line) - start > COLS:
        cut = line.rfind(" ", start + 1, start + COLS)
        cut = cut + 1 if cut > start + COLS // 2 else start + COLS
        yield start, cut
        start = cut
    yield start, len(line)


def rows_for(code, shell):
    prompt = "PS>" if shell == "powershell" else "$"
    rows, continued, default = [], False, prompt
    for line in code:
        colors = colorize(line)
        comment = line.lstrip().startswith("#")
        if comment and shell == "bash":          # mixed blocks say which shell comes next
            prompt = "PS>" if "PowerShell" in line else ">" if "cmd.exe" in line else default
        for n, (a, b) in enumerate(wrap(line)):
            mark = "↪" if n else ("" if comment or continued or not line.strip() else prompt)
            rows.append((mark, line[a:b], colors[a:b]))
        continued = line.rstrip().endswith(("\\", "`")) and not comment
    return rows


def spans(x, y, s, colors):
    parts, i = [], 0
    while i < len(s):
        j = i
        while j < len(s) and colors[j] == colors[i]:
            j += 1
        if s[i:j].strip():
            parts.append(text(x + tw(s[:i], FS), y, s[i:j], FS, colors[i], 600, length=tw(s[i:j], FS)))
        i = j
    return "".join(parts)


def window(name, title, shell, code):
    rows = rows_for(code, shell)
    h = BAR + 22 + len(rows) * LH + 18
    w = W - D - 16
    H = h + D + 18
    css = [".win{animation:float 6s ease-in-out infinite}@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(6px)}}",
           ".dot{animation:dot 1.8s ease-in-out infinite}@keyframes dot{0%,100%{transform:translateY(0)}30%{transform:translateY(-4px)}}",
           ".cur{animation:cur 1s steps(1) infinite}@keyframes cur{50%{opacity:0}}",
           ".shine{animation:shine 6s ease-in-out infinite}@keyframes shine{0%,45%{transform:translateX(-260px)}100%{transform:translateX(1200px)}}",
           ".edge{animation:edge 3s ease-in-out infinite}@keyframes edge{50%{opacity:.25}}"]
    x, y = 6, 4
    body = []
    # 3D block: right and bottom faces
    body.append(f'<path d="M{x} {y + h}L{x + D} {y + h + D}H{x + w + D}L{x + w} {y + h}Z" fill="{BROWN}"/>')
    body.append(f'<path d="M{x + w} {y}L{x + w + D} {y + D}V{y + h + D}L{x + w} {y + h}Z" fill="{BROWN2}"/>')
    body.append(f'<path class="edge" d="M{x} {y + h}L{x + D} {y + h + D}H{x + w + D}V{y + D}" fill="none" stroke="{AMBER2}" stroke-width="2"/>')
    # front face
    body.append(rect(x, y, w, h, BG) + rect(x, y, w, BAR, PANEL) + rect(x, y + BAR, w, 2, "#12121a"))
    body.append(rect(x, y, w, 2, "#c6cdf0") + rect(x, y, 2, h, "#c6cdf0", 'opacity=".55"') + rect(x, y + h - 2, w, 2, BROWN))
    for k, col in enumerate(["#ff5f57", "#febc2e", "#28c840"]):
        body.append(f'<circle class="dot" style="animation-delay:{k * .18}s" cx="{x + 24 + k * 24}" cy="{y + 24}" r="7" fill="{col}"/>')
    body.append(text(x + 102, y + 29, f"❯ {title}", 16, GOLD))
    body.append(text(x + w - 18, y + 29, shell, 13, DIM, anchor="end"))

    total = sum(max(len(s), 6) for _, s, _ in rows) or 1
    at = 0.4
    for i, (mark, s, colors) in enumerate(rows):
        ty = y + BAR + 32 + i * LH
        if mark:
            body.append(text(x + TEXT_X - 14, ty, mark, 13 if mark == "PS>" else FS, DIM2 if mark == "↪" else GOLD, anchor="end"))
        if not s.strip():
            continue
        dur = max(len(s), 6) / total * TYPE_SECONDS
        a, z = at / LOOP * 100, (at + dur) / LOOP * 100
        at += dur
        body.append(spans(x + TEXT_X, ty, s, colors))
        lw = tw(s, FS) + 8
        # a background-coloured cover slides away, revealing the row one character at a time
        css.append(f".k{i}{{animation:k{i} {LOOP}s linear infinite}}@keyframes k{i}{{0%,{a:.2f}%{{transform:translateX(0);"
                   f"animation-timing-function:steps({max(len(s), 2)})}}{z:.2f}%,100%{{transform:translateX({lw:.0f}px)}}}}")
        body.append(f'<svg x="{x + TEXT_X - 2}" y="{ty - 19}" width="{lw:.0f}" height="{LH}">'
                    f'<rect class="k{i}" style="transform:translateX({lw:.0f}px)" width="{lw:.0f}" height="{LH}" fill="{BG}"/></svg>')
    last_mark, last, _ = rows[-1]
    end = (at + .1) / LOOP * 100
    css.append(f".last{{animation:cur 1s steps(1) infinite,last {LOOP}s steps(1) infinite}}@keyframes last{{0%{{visibility:hidden}}{end:.2f}%,100%{{visibility:visible}}}}")
    body.append(rect(x + TEXT_X + tw(last, FS) + 6, y + BAR + 17 + (len(rows) - 1) * LH, 9, 19, GOLD, 'class="last"'))
    # after typing, a light bar steps down the commands
    cmds = [i for i, (m, _, _) in enumerate(rows) if m in ("$", "PS>", ">")]
    if cmds:
        slot = 100 / len(cmds)
        css.append(f".run{{opacity:0;animation:run {max(len(cmds) * 1.2, 3):.1f}s linear infinite}}"
                   f"@keyframes run{{0%{{opacity:0}}{slot * .15:.2f}%,{slot * .75:.2f}%{{opacity:1}}{slot:.2f}%,100%{{opacity:0}}}}")
        for k, i in enumerate(cmds):
            delay = k * max(len(cmds) * 1.2, 3) / len(cmds)
            ry = y + BAR + 13 + i * LH
            body.append(f'<g class="run" style="animation-delay:{delay:.2f}s">{rect(x + 2, ry, w - 2, LH - 1, GOLD, "fill-opacity=" + chr(34) + ".09" + chr(34))}'
                        f'{rect(x + 2, ry, 4, LH - 1, GOLD)}</g>')
    body.append(f'<svg x="{x}" y="{y}" width="{w}" height="{h}"><g class="shine"><path d="M80 0h90l-{h * .45:.0f} {h}h-90z" fill="#fff" opacity=".045"/></g></svg>')
    save(name, W, H, "".join(css), f'<g class="win">{"".join(body)}</g>', f"{title}: " + " / ".join(c.strip() for c in code if c.strip()))


def blocks(readme):
    """(language, lines) for every fenced block except the plain-text one."""
    found, inside = [], None
    for raw in readme.splitlines():
        line = re.sub(r"^> ?", "", raw)
        fence = line.strip()
        if fence.startswith("```"):
            if inside is None:
                inside = (fence[3:], [])
            else:
                if inside[0] in ("bash", "powershell"):
                    found.append(inside)
                inside = None
        elif inside is not None:
            inside[1].append(line)
    return found


def main():
    found = blocks((ROOT / "README.md").read_text(encoding="utf-8"))
    assert len(found) == len(TITLES), f"{len(found)} blocks but {len(TITLES)} titles"
    for i, ((shell, code), title) in enumerate(zip(found, TITLES)):
        window(f"code/{i:02d}.svg", title, shell, code)
    window("terminal.svg", "quick start", "bash", [
        "pip install cct-cli", "# or the one-liner on Linux and macOS",
        "curl -fsSL https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main/install.sh | bash",
        "cat --version", "cat brew doctor", "cat sudo --status", "cat"])
    print(len(found) + 1, "terminal windows built")


if __name__ == "__main__":
    main()
