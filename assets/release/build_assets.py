#!/usr/bin/env python3
"""Regenerate the hand-made SVG assets used by the v1.0.0 README.

    python assets/release/build_assets.py

Standard library only. Screenshots and themes.svg are captured separately
from the running app and are not rebuilt here.
"""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent

INK, COAL, LINE = "#0a0910", "#15131f", "#2c2740"
VIOLET, VIOLET_D, LILAC = "#7c3aed", "#3b1d78", "#c4b5fd"
AMBER, GOLD, CREAM = "#f59e0b", "#f5c86b", "#fdf6e3"
SANS = "'Segoe UI',Inter,-apple-system,Helvetica,Arial,sans-serif"
MONO = "'JetBrains Mono','Cascadia Code',Consolas,Menlo,monospace"
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def save(name, w, h, body, label):
    (OUT / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}">'
        f"<title>{escape(label)}</title>{body}</svg>\n", encoding="utf-8")


def text(x, y, s, size, fill, font=SANS, weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" {extra}>{escape(s)}</text>')


# ---------------------------------------------------------------- hero
GLYPHS = {
    "C": ["01111", "11000", "11000", "11000", "11000", "11000", "01111"],
    "A": ["01110", "11011", "11011", "11111", "11011", "11011", "11011"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
}


def wordmark_path(cell, gap):
    d, x = [], 0
    for ch in "CAT":
        for r, row in enumerate(GLYPHS[ch]):
            for c, bit in enumerate(row):
                if bit == "1":
                    d.append(f"M{x + c * cell} {r * cell}h{cell + .6}v{cell + .6}h-{cell + .6}z")
        x += 5 * cell + gap
    return "".join(d), x - gap


def typing(cx, y, phrases, seconds=4.0, size=22):
    """Looping typewriter line. SMIL only, so it runs inside <img> on GitHub."""
    total, cw, out = seconds * len(phrases), size * .6, []
    for i, p in enumerate(phrases):
        w = round(len(p) * cw)
        x = cx - w / 2
        a = i / len(phrases)
        span = 1 / len(phrases)
        keys = [0, a, a + span * .34, a + span * .84, a + span * .98, 1]
        widths = [0, 0, w, w, 0, 0]
        if i == 0:
            keys, widths = keys[1:], widths[1:]
        kt = ";".join(f"{k:.4f}" for k in keys)
        anim = lambda attr, vals: (f'<animate attributeName="{attr}" dur="{total}s" repeatCount="indefinite" '
                                   f'keyTimes="{kt}" values="{";".join(str(v) for v in vals)}"/>')
        show_kt = f"0;{a:.4f};{a + span:.4f}" if i else f"0;{span:.4f}"
        show_v = ("0;1;0" if i else "1;0")
        if i == len(phrases) - 1:
            show_kt, show_v = f"0;{a:.4f}", "0;1"
        out.append(
            f'<g opacity="{1 if i == 0 else 0}"><animate attributeName="opacity" dur="{total}s" '
            f'repeatCount="indefinite" calcMode="discrete" keyTimes="{show_kt}" values="{show_v}"/>'
            f'<clipPath id="t{i}"><rect x="{x}" y="{y - size}" height="{size * 1.5}" width="{w if i == 0 else 0}">'
            f'{anim("width", widths)}</rect></clipPath>'
            + text(x, y, p, size, CREAM, MONO, 500,
                   extra=f'clip-path="url(#t{i})" textLength="{w}" lengthAdjust="spacingAndGlyphs"')
            + f'<rect x="{x + (w if i == 0 else 0) + 4}" y="{y - size + 4}" width="11" height="{size}" fill="{AMBER}">'
              f'{anim("x", [x + v + 4 for v in widths])}</rect></g>')
    return "".join(out)


def hero():
    W, H, cell, gap = 1200, 500, 24, 40
    d, ww = wordmark_path(cell, gap)
    x0, y0 = (W - ww) / 2, 112
    extrude = "".join(
        f'<path d="{d}" transform="translate({i},{i})" fill="{VIOLET if i < 4 else VIOLET_D}"/>'
        for i in range(13, 0, -1))
    grid = "".join(f'<path d="M{x} 500L{600 + (x - 600) * .25} 340" />' for x in range(-600, 1801, 120))
    grid += "".join(f'<path d="M0 {y}H1200"/>' for y in (348, 362, 384, 418, 468))
    stars = "".join(
        f'<circle cx="{(i * 137) % 1160 + 20}" cy="{(i * 89) % 300 + 20}" r="{1 + i % 3 * .5}" fill="{GOLD if i % 4 == 0 else LILAC}" '
        f'opacity=".5"><animate attributeName="opacity" values=".1;.8;.1" dur="{3 + i % 5}s" begin="{i % 7 * .4}s" repeatCount="indefinite"/></circle>'
        for i in range(34))
    body = f'''<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{INK}"/><stop offset=".55" stop-color="#171030"/><stop offset="1" stop-color="{INK}"/></linearGradient>
<linearGradient id="face" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="{7 * cell}"><stop stop-color="#fff0c2"/><stop offset=".45" stop-color="{GOLD}"/><stop offset="1" stop-color="#d97706"/></linearGradient>
<radialGradient id="o1"><stop stop-color="{VIOLET}" stop-opacity=".6"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient>
<radialGradient id="o2"><stop stop-color="{AMBER}" stop-opacity=".35"/><stop offset="1" stop-color="{AMBER}" stop-opacity="0"/></radialGradient>
<linearGradient id="shine" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".75"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<clipPath id="letters"><path d="{d}"/></clipPath>
<clipPath id="card"><rect width="{W}" height="{H}" rx="24"/></clipPath></defs>
<style>{STILL}</style>
<g clip-path="url(#card)"><rect width="{W}" height="{H}" fill="url(#bg)"/>
<ellipse cx="240" cy="120" rx="420" ry="300" fill="url(#o1)"><animate attributeName="cx" values="180;420;180" dur="14s" repeatCount="indefinite"/></ellipse>
<ellipse cx="980" cy="330" rx="380" ry="260" fill="url(#o2)"><animate attributeName="cx" values="1020;800;1020" dur="17s" repeatCount="indefinite"/></ellipse>
<g stroke="{VIOLET}" stroke-opacity=".22" fill="none">{grid}</g>{stars}
<rect x="372" y="34" width="456" height="40" rx="20" fill="#ffffff" fill-opacity=".06" stroke="{GOLD}" stroke-opacity=".55"/>
<circle cx="398" cy="54" r="5" fill="{AMBER}"><animate attributeName="opacity" values="1;.25;1" dur="1.8s" repeatCount="indefinite"/></circle>
{text(612, 60, "VERSION 1.0.0  ·  THE FINAL RELEASE", 16, CREAM, weight=700, anchor="middle", extra='textLength="390" lengthAdjust="spacingAndGlyphs"')}
<g transform="translate({x0},{y0})">{extrude}<path d="{d}" fill="url(#face)"/>
<g clip-path="url(#letters)"><rect x="-160" y="-10" width="120" height="{7 * cell + 20}" fill="url(#shine)" transform="skewX(-18)"><animate attributeName="x" values="-160;{ww + 200};{ww + 200}" keyTimes="0;.45;1" dur="6s" repeatCount="indefinite"/></rect></g></g>
{text(600, 326, "CODING AGENT TERMINAL", 24, LILAC, weight=600, anchor="middle", extra='letter-spacing="9"')}
<rect x="260" y="354" width="680" height="62" rx="14" fill="{INK}" fill-opacity=".82" stroke="#ffffff" stroke-opacity=".12"/>
{typing(600, 393, ["$ cat  — an AI agent in your terminal", "six modes. six named agents.", "61 themes. your terminal, your colours.", "one developer. one final release."])}
{text(600, 462, "13 DECEMBER 2026  ·  BUILT BY KAZI ZILLANI  ·  MIT", 14, "#a89fc4", weight=600, anchor="middle", extra='letter-spacing="3"')}
</g><rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="23" fill="none" stroke="{LINE}" stroke-width="1.5"/>'''
    save("hero.svg", W, H, body, "CAT, Coding Agent Terminal. Version 1.0.0, the final release, 13 December 2026")


# ---------------------------------------------------------------- badges
TONES = {
    "gold": ("#fbdc8e", "#d99212", "#7a4a05", "#241703"),
    "violet": ("#8b5cf6", "#5b21b6", "#2b0f66", "#ffffff"),
    "coal": ("#2b2740", "#181524", "#06050a", "#ece8ff"),
}


def badge(slug, label, tone, live=False):
    top, bottom, edge, ink = TONES[tone]
    tw = round(len(label) * 8.3)
    w = tw + 50
    dot = f'<circle cx="21" cy="21" r="4.5" fill="{ink}"/>'
    if live:
        dot += (f'<circle cx="21" cy="21" r="4.5" fill="none" stroke="{ink}">'
                '<animate attributeName="r" values="4.5;11" dur="1.8s" repeatCount="indefinite"/>'
                '<animate attributeName="opacity" values=".9;0" dur="1.8s" repeatCount="indefinite"/></circle>')
    save(f"badges/{slug}.svg", w, 48,
         f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient></defs>'
         f'<rect x="1" y="7" width="{w - 2}" height="40" rx="11" fill="{edge}"/>'
         f'<rect x="1" y="1" width="{w - 2}" height="40" rx="11" fill="url(#g)"/>'
         f'<rect x="2.5" y="2.5" width="{w - 5}" height="37" rx="9.5" fill="none" stroke="#fff" stroke-opacity=".22"/>'
         + dot + text(35, 26, label, 14, ink, weight=700,
                      extra=f'textLength="{tw}" lengthAdjust="spacingAndGlyphs"'), label)


def badges():
    for args in [
        ("version", "v1.0.0 FINAL", "gold", True), ("final", "Final Release", "gold"),
        ("stable", "Stable Source Release", "violet"), ("archived", "No Further Updates", "coal"),
        ("python", "Python 3.10 – 3.13", "violet"), ("node", "Node.js · VS Code", "coal"),
        ("ai", "Multi-Provider AI", "violet"), ("agentic", "Agentic Runtime", "coal"),
        ("terminal", "Terminal UI", "violet"), ("devtools", "Developer Tools", "coal"),
        ("agents", "6 Named Agents", "gold"), ("themes", "61 Themes", "gold"),
        ("skills", "40 Agent Skills", "gold"), ("mit", "MIT Licensed", "coal"),
    ]:
        badge(*args)


# ---------------------------------------------------------------- agents
def agents():
    for slug, name, mode, cmd, colour, l1, l2 in [
        ("qala", "Qala", "NOTEBOOK", "/mode notebook", "#7aa2f7", "Equations, SymPy, numerics", "and LaTeX"),
        ("sage", "Sage", "RESEARCH", "/mode research", "#ff69b4", "Web search, API checks,", "cited synthesis"),
        ("mira", "Mira", "PLAN", "/mode plan", "#9ece6a", "Reviews and roadmaps without", "editing your files"),
        ("aria", "Aria", "BUILD", "/mode build", "#e0af68", "Features, refactoring", "and tests"),
        ("dex", "Dex", "DEBUG", "/mode debugger", "#ff4d6d", "Root causes, stack traces,", "surgical fixes"),
        ("nova", "Nova", "AGENT", "/mode agent", "#bb9af7", "Multi-step work, tools", "and delegation"),
    ]:
        body = (f'<defs><radialGradient id="g" cx="1" cy="0" r="1"><stop stop-color="{colour}" stop-opacity=".38"/>'
                f'<stop offset="1" stop-color="{colour}" stop-opacity="0"/></radialGradient></defs>'
                f'<rect x="2" y="6" width="272" height="164" rx="18" fill="#000" opacity=".45"/>'
                f'<rect x="1" y="1" width="272" height="164" rx="18" fill="{COAL}"/>'
                f'<rect x="1" y="1" width="272" height="164" rx="18" fill="url(#g)"/>'
                f'<rect x="1.5" y="1.5" width="271" height="163" rx="17.5" fill="none" stroke="{colour}" stroke-opacity=".5"/>'
                + text(22, 34, mode, 12, colour, weight=700, extra='letter-spacing="3"')
                + f'<circle cx="244" cy="30" r="6" fill="{colour}"><animate attributeName="opacity" values="1;.3;1" dur="2.4s" repeatCount="indefinite"/></circle>'
                + text(22, 72, name, 32, "#fff", weight=800)
                + text(22, 100, l1, 14, "#cfc9e6") + text(22, 119, l2, 14, "#cfc9e6")
                + text(22, 149, cmd, 12.5, colour, MONO))
        save(f"agents/{slug}.svg", 276, 172, body, f"{name}, the {mode.title()} agent: {l1} {l2}")


# ---------------------------------------------------------------- divider + finale
def divider():
    body = (f'<defs><linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="600" y2="0" spreadMethod="repeat">'
            f'<stop stop-color="{VIOLET}" stop-opacity="0"/><stop offset=".35" stop-color="{VIOLET}"/>'
            f'<stop offset=".6" stop-color="{GOLD}"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/>'
            '<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="600 0" dur="5s" repeatCount="indefinite"/>'
            '</linearGradient></defs><rect x="0" y="7" width="1200" height="3" rx="1.5" fill="url(#g)"/>'
            f'<path d="M600 2l7 6.5-7 6.5-7-6.5z" fill="{GOLD}"/>')
    save("divider.svg", 1200, 17, body, "section divider")


def finale():
    lines = [("One developer.", CREAM), ("One project.", CREAM), ("Countless experiments.", LILAC), ("One final release.", GOLD)]
    rows = "".join(
        f'<g class="l" style="animation-delay:{.3 + i * .9}s">{text(600, 150 + i * 52, s, 36, c, weight=700, anchor="middle")}</g>'
        for i, (s, c) in enumerate(lines))
    body = (f'<defs><radialGradient id="o" cx=".5" cy="0" r=".9"><stop stop-color="{VIOLET}" stop-opacity=".55"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient></defs>'
            f'<style>.l{{animation:in 1.1s ease-out both}}@keyframes in{{from{{opacity:.15;transform:translateY(14px)}}to{{opacity:1;transform:none}}}}{STILL}</style>'
            f'<rect width="1200" height="440" rx="24" fill="{INK}"/><rect width="1200" height="440" rx="24" fill="url(#o)"/>'
            f'<g font-family="{MONO}" font-size="20" fill="{GOLD}" text-anchor="middle"><text x="600" y="50">/\\_/\\</text>'
            '<text x="600" y="76">( o.o )<animate attributeName="opacity" values="1;1;0;1" keyTimes="0;.92;.94;.96" dur="5s" repeatCount="indefinite"/></text>'
            '<text x="600" y="76" opacity="0">( -.- )<animate attributeName="opacity" values="0;0;1;0" keyTimes="0;.92;.94;.96" dur="5s" repeatCount="indefinite"/></text></g>'
            + rows +
            f'<rect x="520" y="358" width="160" height="2" fill="{GOLD}" opacity=".6"/>'
            + text(600, 402, "Thank you for using CAT.", 18, "#a89fc4", anchor="middle"))
    save("finale.svg", 1200, 440, body, "One developer. One project. Countless experiments. One final release. Thank you for using CAT.")


if __name__ == "__main__":
    hero(); badges(); agents(); divider(); finale()
    print("assets written to", OUT)
