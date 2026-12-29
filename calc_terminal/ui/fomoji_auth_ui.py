"""
CAT — Fomoji Authentication Terminal UI.

Cohesive, zero-dependency terminal UI for the Fomoji device-login flow:

1. ``render_desert_auth_banner(...)`` — Colorless monochrome nighttime desert
   scene with crescent moon, twinkling stars, drifting clouds, gnarled leafless
   desert tree, layered sand dunes, smooth 4-corner fade, default peach-apricot
   CAT mascot (left, untinted base sprite — no agent color or accessory), and
   the CAT wordmark logo (right).
2. ``play_desert_auth_animation(...)`` — Smooth ANSI cursor-rewind animation:
   the CAT wordmark falls top-to-bottom onto the desert dunes with a negligible
   sand-particle puff, and the default CAT mascot walks calmly in from the left
   with subtle paw sand specks. Automatically falls back to the static settled
   frame in non-TTY / CI / pytest / dumb terminals.
3. ``render_connector_card(...)`` — Sleek rounded slate card with prominent
   connector-code badge, non-truncated clickable Sign In / Sign Up links
   (OSC 8 hyperlinks on ANSI TTYs), numbered steps, and responsive width.
4. ``select_browser_action(...)`` — Keyboard-navigable selector
   (↑/↓ move, Enter confirm, y/s/n/1-3 hotkeys, safe non-TTY input fallback).
5. ``wait_with_spinner(...)`` — Clean single-line live waiting indicator while
   polling Fomoji approval in the background.
"""

from __future__ import annotations

import math
import os
import re
import sys
import time
import unicodedata
from typing import Callable, Dict, List, Optional, Sequence, Tuple

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m|\x1b\]8;;[^\x1b\x07]*(?:\x1b\\|\x07)")

# Base dark slate used for smooth edge blending (close to Tokyo Night / CAT bg).
# Outer fully faded pixels emit reset/transparent spaces so the banner blends
# cleanly onto any dark terminal emulator background.
_BASE_BG = "#1a1b26"

# Pure colorless monochrome nighttime desert palette
_SKY_MID = "#232632"
_SKY_HORIZON = "#2c303d"
_CLOUD_HI = "#6e7482"
_CLOUD_MID = "#535866"
_CLOUD_LO = "#393e4a"
_STAR_HI = "#eef1f6"
_STAR_MID = "#a9b0bd"
_STAR_LO = "#5d6371"
_MOON_HI = "#f8fafc"
_MOON_MID = "#cfd5de"
_MOON_LO = "#8c93a1"
_DUNE_FAR = "#2a2e38"
_DUNE_MID = "#393e4b"
_DUNE_CREST = "#666d7c"
_DUNE_SAND = "#474d5c"
_DUNE_SHADE = "#323642"
_DUNE_PEB = "#787f8f"
_TREE_DARK = "#171920"
_TREE_MID = "#2c303a"
_TREE_RIM = "#555b69"
_SAND_SPECKS = ("#c4cad4", "#9aa1af", "#757c8a", "#565c69")

# Crisp CAT wordmark block font (6 rows x 26 cols — matches design_system._ART_HERO_LARGE)
_CAT_WORDMARK_LARGE = (
    " ██████╗  █████╗ ████████╗",
    "██╔════╝ ██╔══██╗╚══██╔══╝",
    "██║      ███████║   ██║   ",
    "██║      ██╔══██║   ██║   ",
    "╚██████╗ ██║  ██║   ██║   ",
    " ╚═════╝ ╚═╝  ╚═╝   ╚═╝   ",
)

# Compact fallback CAT wordmark for narrow/portrait terminals (4 rows x 18 cols)
_CAT_WORDMARK_SMALL = (
    " ████╗  ███╗ █████",
    "██╔══╝ ██╔═█╗╚═█╔╝",
    "██║    █████║  █║ ",
    "╚████╗ ██║ █║  █║ ",
)

# Monochrome crescent moon sprite (9x10 pixels — deterministic, crisp)
_MOON_SPRITE = (
    "     HHHH ",
    "   HHHMM  ",
    "  HHMML   ",
    " HHMML    ",
    " HHMML    ",
    " HHMMLL   ",
    "  HHMML   ",
    "   HHLLL  ",
    "     LLL  ",
)

# Gnarled leafless desert tree (14px tall x 15px wide — bare twisted branches, ZERO leaves)
_LEAFLESS_TREE = (
    "  R     R  R   ",
    "   R   R  R    ",
    " R  B R  B  R  ",
    "  B  BB B  B   ",
    "   BBdBBdBB    ",
    "     dBBd  R   ",
    "      BB  B    ",
    "      dBBd     ",
    "      dBB      ",
    "       BBd     ",
    "      dBB      ",
    "      dBBd     ",
    "     dBBBB     ",
    "    ddBBddR    ",
)

# Small distant desert dry twig silhouette (6px tall x 7px wide — bare, no leaves)
_DRY_SHRUB = (
    " R   R ",
    "  B B  ",
    "R  B  R",
    " B BdB ",
    "  dBB  ",
    "  dBBd ",
)

# UI accent tokens (restrained slate + soft peach matching the default CAT mascot)
_C_BORDER = (88, 95, 114)
_C_BORDER_SOFT = (66, 71, 86)
_C_TITLE = (241, 244, 250)
_C_TEXT = (224, 228, 238)
_C_MUTED = (145, 152, 170)
_C_FAINT = (100, 106, 124)
_C_PEACH = (245, 176, 114)      # Matches default CAT mascot fur
_C_PEACH_HI = (255, 214, 170)
_C_AMBER = (242, 190, 120)
_C_SILVER = (210, 216, 228)
_C_LINK = (168, 200, 242)
_C_OK = (134, 214, 162)
_C_ERR = (242, 128, 146)
_C_BADGE_BG = (34, 37, 48)
_C_SEL_BG = (42, 46, 60)

_SPINNER = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
_WIDE_RANGES = ((0x2600, 0x27BF), (0x1F300, 0x1FAFF))


def _hex_to_rgb(hx: str) -> Tuple[int, int, int]:
    s = str(hx or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        return (26, 27, 38)
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return (26, 27, 38)


def _rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return f"#{max(0, min(255, int(rgb[0]))):02x}{max(0, min(255, int(rgb[1]))):02x}{max(0, min(255, int(rgb[2]))):02x}"


def _lerp_hex(a: str, b: str, t: float) -> str:
    tt = max(0.0, min(1.0, float(t)))
    ar, ag, ab = _hex_to_rgb(a)
    br, bg, bb = _hex_to_rgb(b)
    return _rgb_to_hex((ar + (br - ar) * tt, ag + (bg - ag) * tt, ab + (bb - ab) * tt))


def _smoothstep(t: float) -> float:
    x = max(0.0, min(1.0, float(t)))
    return x * x * (3.0 - 2.0 * x)


def _char_width(ch: str) -> int:
    o = ord(ch)
    for lo, hi in _WIDE_RANGES:
        if lo <= o <= hi:
            return 2
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def _vlen(s: str) -> int:
    return sum(_char_width(ch) for ch in _ANSI_RE.sub("", s))


def _pad_visible(s: str, width: int) -> str:
    pad = max(0, width - _vlen(s))
    return s + (" " * pad)


def _fg(rgb: Tuple[int, int, int], text: str, bold: bool = False) -> str:
    b = "\x1b[1m" if bold else ""
    return f"{b}\x1b[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m{text}\x1b[0m"


def _fg_bg(fg_rgb: Tuple[int, int, int], bg_rgb: Tuple[int, int, int], text: str, bold: bool = False) -> str:
    b = "\x1b[1m" if bold else ""
    return (
        f"{b}\x1b[38;2;{fg_rgb[0]};{fg_rgb[1]};{fg_rgb[2]}m"
        f"\x1b[48;2;{bg_rgb[0]};{bg_rgb[1]};{bg_rgb[2]}m{text}\x1b[0m"
    )


def _supports_ansi(stream=None) -> bool:
    st = stream if stream is not None else sys.stdout
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("TERM", "").lower() == "dumb":
        return False
    return bool(getattr(st, "isatty", lambda: False)())


def _should_animate(stream=None) -> bool:
    if not _supports_ansi(stream):
        return False
    if os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("CI"):
        return False
    if os.environ.get("CAT_NO_AUTH_ANIM") == "1":
        return False
    return True


def _enable_win_vt() -> None:
    if sys.platform != "win32":
        return
    try:
        import colorama
        colorama.init()
    except Exception:
        pass
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_ulong()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except Exception:
        pass


def _term_width(default: int = 92) -> int:
    try:
        import shutil
        return max(44, shutil.get_terminal_size((default, 30)).columns)
    except Exception:
        return default


def _osc8_link(url: str, label: Optional[str] = None, *, enable: bool = True) -> str:
    shown = label if label is not None else url
    if not enable:
        return shown
    return f"\x1b]8;;{url}\x1b\\{shown}\x1b]8;;\x1b\\"


def _load_default_mascot_sprite(pose: str = "center") -> Tuple[Dict[str, str], Tuple[str, ...]]:
    """Return the RAW default peach-apricot CAT mascot sprite (no tint, no accessory!)."""
    try:
        from .cat_sprites_sheet import CAT_POSE_HERO, CAT_SHEET_HERO
        entry = CAT_POSE_HERO.get(pose) or CAT_SHEET_HERO.get(pose) or CAT_POSE_HERO["center"]
        return entry
    except Exception:
        return ({}, ())


def _ease_drop_bounce(t: float) -> float:
    """Smooth top-to-bottom fall onto desert sand with a soft, subtle landing bounce."""
    x = max(0.0, min(1.0, float(t)))
    if x < 0.72:
        p = x / 0.72
        return p * p * (1.05 if p > 0.9 else 1.0)
    if x < 0.88:
        p = (x - 0.72) / 0.16
        return 1.0 - 0.08 * math.sin(p * math.pi)
    p = (x - 0.88) / 0.12
    return 1.0 - 0.025 * math.sin(p * math.pi)


def _sand_landing_particles(
    logo_x0: int,
    logo_w: int,
    dune_y: int,
    phase_age: float,
) -> List[Tuple[float, float, str]]:
    """Generate a negligible, gentle spread of monochrome sand specks upon wordmark landing."""
    if phase_age <= 0.0 or phase_age > 1.8:
        return []
    fade = max(0.0, 1.0 - (phase_age / 1.8))
    count = 10
    pts: List[Tuple[float, float, str]] = []
    for i in range(count):
        # Deterministic fan outward along both edges and underneath the wordmark
        frac = (i + 0.5) / count
        base_x = logo_x0 + frac * logo_w
        dir_x = -1.0 if i % 2 == 0 else 1.0
        speed_x = 1.8 + (i % 4) * 1.15
        spread_x = base_x + dir_x * speed_x * phase_age + (frac - 0.5) * 4.0 * phase_age
        lift_y = dune_y - 0.6 - max(0.0, (2.2 + (i % 3) * 0.9) * phase_age - 3.6 * phase_age * phase_age)
        # Keep strictly subtle — pick dimmer speck hex as particles settle
        col_idx = min(len(_SAND_SPECKS) - 1, int((1.0 - fade) * len(_SAND_SPECKS)) + (i % 2))
        if fade > 0.18:
            pts.append((spread_x, lift_y, _SAND_SPECKS[col_idx]))
    return pts


def build_desert_scene_grid(
    width: int,
    *,
    rows: int = 11,
    wordmark_progress: float = 1.0,
    mascot_x: Optional[int] = None,
    mascot_bob: int = 0,
    mascot_pose: str = "center",
    tick: int = 0,
    walk_dust: bool = False,
    sand_age: float = 0.0,
    base_bg: str = _BASE_BG,
) -> Tuple[List[List[str]], Dict[Tuple[int, int], Tuple[str, str]], Dict[Tuple[int, int], Tuple[str, str]], List[List[float]]]:
    """Build pixel buffer + star/wordmark overlays + alpha mask for the desert hero.

    Pure function (easy to unit-test and render directly to either ANSI or PIL).
    """
    cw = max(44, min(94, int(width)))
    rows = max(9, int(rows))
    ph = rows * 2

    # Subtle monochrome desert night sky fading seamlessly into terminal base_bg
    half = max(1.0, (ph - 1) * 0.62)
    px: List[List[str]] = [
        [
            _lerp_hex(base_bg, _SKY_MID, y / half)
            if y <= half
            else _lerp_hex(_SKY_MID, _SKY_HORIZON, (y - half) / max(1.0, ph - 1 - half))
            for _ in range(cw)
        ]
        for y in range(ph)
    ]

    def _dune_height(x: int, phase: float, base: int, amp1: float, amp2: float) -> int:
        return int(round(base + amp1 * math.sin(x * 0.085 + phase) + amp2 * math.sin(x * 0.19 - phase * 0.7)))

    def _rect(x: int, y: int, rw: int, rh: int, col: str) -> None:
        x0, x1 = max(0, x), min(cw, x + rw)
        y0, y1 = max(0, y), min(ph, y + rh)
        for yy in range(y0, y1):
            r = px[yy]
            for xx in range(x0, x1):
                r[xx] = col

    # 1. Undulating monochrome dune horizon lines
    far_y = ph - 7
    mid_y = ph - 5
    ground_px = ph - 4  # Mascot feet & wordmark settle along this sand plane

    # 2. Nighttime drifting monochrome clouds (slow, calm drift)
    n_clouds = max(3, cw // 28)
    c_step = max(24, (cw + 18) // n_clouds)
    for idx in range(n_clouds):
        wide = idx % 3 == 1 and cw >= 64
        cy0 = 1 + (idx % 3) * 2
        cx = int(idx * c_step + (tick * (0.45 if wide else 0.25))) % (cw + 22) - 12
        if cy0 + 2 < far_y - 2:
            top_w = 8 if wide else 5
            mid_w = 13 if wide else 9
            bot_w = 11 if wide else 7
            _rect(cx + 2, cy0, top_w, 1, _CLOUD_HI)
            _rect(cx, cy0 + 1, mid_w, 1, _CLOUD_MID)
            _rect(cx + 1, cy0 + 2, bot_w, 1, _CLOUD_LO)

    # 3. Deterministic monochrome crescent moon (upper-right sky)
    mx = cw - 13 if cw < 64 else cw - 14
    my = 0 if cw < 64 else 1
    mpal = {"H": _MOON_HI, "M": _MOON_MID, "L": _MOON_LO}
    for dy, line in enumerate(_MOON_SPRITE):
        py = my + dy
        if 0 <= py < far_y - 1:
            for dx, ch in enumerate(line):
                col = mpal.get(ch)
                if col and 0 <= mx + dx < cw:
                    px[py][mx + dx] = col

    # 4. Distant rolling monochrome desert dune ridge
    for x in range(cw):
        hy = max(6, min(ph - 4, _dune_height(x, 0.4, far_y, 1.35, 0.65)))
        for y in range(hy, ph):
            px[y][x] = _DUNE_FAR

    # 5. Mid desert dune ridge + subtle moonlit silver crest
    for x in range(cw):
        hy = max(ph - 6, min(ph - 2, _dune_height(x, 2.2, mid_y, 0.9, 0.45)))
        for y in range(hy, ph):
            px[y][x] = _DUNE_MID if y > hy else _DUNE_CREST

    # 6. Foreground desert sand bed with subtle wind-ripples & tiny pebbles
    for x in range(cw):
        surf_y = ground_px + (1 if (x % 29) in (0, 1, 2) else 0)
        for y in range(max(0, surf_y), ph):
            if y == surf_y:
                px[y][x] = _DUNE_CREST if (x % 4 != 1) else _DUNE_SAND
            elif y == surf_y + 1:
                px[y][x] = _DUNE_SAND if (x % 6 != 0) else _DUNE_SHADE
            elif y == surf_y + 2:
                px[y][x] = _DUNE_SHADE if (x % 9 != 4) else _DUNE_SAND
            else:
                px[y][x] = _lerp_hex(_DUNE_SHADE, base_bg, 0.45)
        # Subtle sparse desert sand pebbles / wind-blown glint
        if x % 17 == 5 and surf_y + 2 < ph:
            px[surf_y + 2][x] = _DUNE_PEB
        if x % 23 == 11 and surf_y + 1 < ph:
            px[surf_y + 1][x] = _DUNE_CREST

    # 7. Gnarled leafless desert tree (left framing) + tiny bare desert shrub (right dune)
    t_pal = {"B": _TREE_MID, "d": _TREE_DARK, "R": _TREE_RIM}
    tx = -99
    if cw >= 58:
        tx = max(3, min(8, cw // 11))
        ty = ground_px + 1 - len(_LEAFLESS_TREE)
        for dy, line in enumerate(_LEAFLESS_TREE):
            py = ty + dy
            if 0 <= py < ph:
                for dx, ch in enumerate(line):
                    col = t_pal.get(ch)
                    if col and 0 <= tx + dx < cw:
                        px[py][tx + dx] = col
    if cw >= 70:
        sx = cw - 15
        sy = ground_px + 1 - len(_DRY_SHRUB)
        for dy, line in enumerate(_DRY_SHRUB):
            py = sy + dy
            if 0 <= py < ph:
                for dx, ch in enumerate(line):
                    col = t_pal.get(ch)
                    if col and 0 <= sx + dx < cw:
                        px[py][sx + dx] = col

    # 8. Twinkling monochrome sky stars (never overlapping moon or dunes)
    star_cells: Dict[Tuple[int, int], Tuple[str, str]] = {}
    ground_row = max(2, ground_px // 2)
    n_stars = max(8, cw // 7)
    for i in range(n_stars):
        stx = (i * 17 + 7) % max(2, cw - 4)
        sty = (i * 3 + 1) % max(2, ground_row - 1)
        if stx >= mx - 2 and sty <= 5:
            continue
        if cw >= 58 and tx <= stx <= tx + 14 and sty >= max(0, (ground_px - len(_LEAFLESS_TREE)) // 2):
            continue
        phase = (tick // 2 + i * 3) % 7
        if phase < 2:
            glyph, scol = ("*" if (i % 3 == 0) else "+"), _STAR_HI
        elif phase < 5:
            glyph, scol = "·", _STAR_MID
        else:
            glyph, scol = "·", _STAR_LO
        star_cells[(stx, sty)] = (glyph, scol)

    # 9. Wordmark & default peach-apricot CAT mascot placement
    l_lines = _CAT_WORDMARK_LARGE if cw >= 64 else _CAT_WORDMARK_SMALL
    logo_w = max(len(ln) for ln in l_lines)
    logo_h = len(l_lines)
    mascot_w = 12
    gap = 3 if cw >= 60 else 2
    group_w = mascot_w + gap + logo_w
    group_x0 = max(2, (cw - group_w) // 2 + (3 if cw >= 74 else -2 if cw < 64 else 0))
    logo_x0 = group_x0 + mascot_w + gap
    settled_logo_row = max(1, ground_row - logo_h)

    # Wordmark drops smoothly from above the top edge down to settled_logo_row
    drop_ease = _ease_drop_bounce(wordmark_progress)
    logo_row_f = -logo_h + (settled_logo_row + logo_h) * drop_ease
    logo_y0 = int(round(logo_row_f))

    # Negligible sand particles upon wordmark landing
    if sand_age > 0.0:
        for sp_x, sp_y, sp_col in _sand_landing_particles(logo_x0, logo_w, ground_px, sand_age):
            ix, iy = int(round(sp_x)), int(round(sp_y))
            if 0 <= ix < cw and 0 <= iy < ph:
                px[iy][ix] = sp_col

    # Default skin-tone CAT mascot (RAW sprite, NO variant_sprite tint/accessory!)
    cur_mx = group_x0 if mascot_x is None else int(mascot_x)
    if -mascot_w < cur_mx < cw:
        mpal_cat, mrows = _load_default_mascot_sprite(mascot_pose)
        feet_y = ground_px + 1 + int(mascot_bob)
        my0 = feet_y - len(mrows)
        for dy, line in enumerate(mrows):
            py = my0 + dy
            if 0 <= py < ph:
                for dx, ch in enumerate(line):
                    col = mpal_cat.get(ch)
                    if col and 0 <= cur_mx + dx < cw:
                        px[py][cur_mx + dx] = col
        # Tiny negligible paw sand specks trailing behind Kitty while walking in
        if walk_dust and ground_px >= 1:
            dx1 = cur_mx - 1
            if 0 <= dx1 < cw:
                px[ground_px][dx1] = _SAND_SPECKS[1]
            if tick % 2 == 0 and 0 <= dx1 - 2 < cw:
                px[ground_px - 1][dx1 - 2] = _SAND_SPECKS[2]
            if tick % 3 == 0 and 0 <= dx1 - 4 < cw:
                px[ground_px][dx1 - 4] = _SAND_SPECKS[3]

    # Wordmark glyph overlay (crisp colorless silver-white vertical gradient)
    wordmark_cells: Dict[Tuple[int, int], Tuple[str, str]] = {}
    for ly, line in enumerate(l_lines):
        ry = logo_y0 + ly
        if 0 <= ry < ground_row + 1:
            lcol = _lerp_hex("#f8fafc", "#a6adb9", ly / max(1, logo_h - 1))
            for lx, ch in enumerate(line):
                if ch != " " and 0 <= logo_x0 + lx < cw:
                    wordmark_cells[(logo_x0 + lx, ry)] = (ch, lcol)

    # 10. Smooth 4-corner + 4-edge fade into terminal background
    fx_span = float(max(6, min(12, cw // 7)))
    fy_top = float(max(3, min(5, ph // 4)))
    fy_bot = float(max(3, min(4, ph // 5)))
    corner_rx = float(max(8, min(16, cw // 5)))
    corner_ry = float(max(4, min(7, ph // 2.8)))

    alphas: List[List[float]] = [[1.0] * cw for _ in range(ph)]
    for y in range(ph):
        vt = _smoothstep((y + 0.5) / fy_top)
        vb = _smoothstep((ph - 0.5 - y) / fy_bot)
        vy = vt * vb
        row = px[y]
        arow = alphas[y]
        for x in range(cw):
            d_x = min(x, cw - 1 - x)
            d_y = min(y, ph - 1 - y)
            vx = _smoothstep((d_x + 0.5) / fx_span)
            dx_c = max(0.0, corner_rx - (d_x + 0.5)) / corner_rx
            dy_c = max(0.0, corner_ry - (d_y + 0.5)) / corner_ry
            vc = 1.0 - 0.72 * (dx_c * dy_c) if (dx_c > 0.0 and dy_c > 0.0) else 1.0
            a = max(0.0, min(1.0, vx * vy * vc))
            arow[x] = a
            if a < 0.995:
                row[x] = _lerp_hex(base_bg, row[x], a)

    return px, star_cells, wordmark_cells, alphas


def render_desert_auth_banner(
    width: int,
    *,
    rows: int = 11,
    wordmark_progress: float = 1.0,
    mascot_x: Optional[int] = None,
    mascot_bob: int = 0,
    mascot_pose: str = "center",
    tick: int = 0,
    walk_dust: bool = False,
    sand_age: float = 0.0,
    indent: int = 2,
    ansi: bool = True,
) -> List[str]:
    """Render the colorless desert banner as a list of ANSI half-block terminal lines."""
    cw = max(44, min(94, int(width)))
    rows = max(9, int(rows))
    if not ansi:
        pad = " " * indent
        lines = [
            f"{pad}        .   *     .          ·    ☽",
            f"{pad}  /\\    {(' '.join('CAT'))}   ·    *",
            f"{pad} (o.o)  ── colorless desert night ──",
            f"{pad}  \\|/   ────────────────────────────",
        ]
        return lines

    px, star_cells, wordmark_cells, alphas = build_desert_scene_grid(
        cw,
        rows=rows,
        wordmark_progress=wordmark_progress,
        mascot_x=mascot_x,
        mascot_bob=mascot_bob,
        mascot_pose=mascot_pose,
        tick=tick,
        walk_dust=walk_dust,
        sand_age=sand_age,
    )

    pad = " " * indent
    out_lines: List[str] = []
    for ry in range(rows):
        top_r = px[ry * 2]
        bot_r = px[ry * 2 + 1]
        at_r = alphas[ry * 2]
        ab_r = alphas[ry * 2 + 1]
        parts: List[str] = [pad]
        last_code: Optional[str] = None
        for x in range(cw):
            at = at_r[x]
            ab = ab_r[x]
            if (x, ry) in wordmark_cells and max(at, ab) > 0.14:
                ch, fg_hex = wordmark_cells[(x, ry)]
                fg_r, fg_g, fg_b = _hex_to_rgb(fg_hex)
                if at < 0.08:
                    code = f"\x1b[1;38;2;{fg_r};{fg_g};{fg_b};49m"
                else:
                    br, bg, bb = _hex_to_rgb(top_r[x])
                    code = f"\x1b[1;38;2;{fg_r};{fg_g};{fg_b};48;2;{br};{bg};{bb}m"
            elif (x, ry) in star_cells and max(at, ab) > 0.22:
                ch, fg_hex = star_cells[(x, ry)]
                s_hex = _lerp_hex(_BASE_BG, fg_hex, max(at, ab))
                fg_r, fg_g, fg_b = _hex_to_rgb(s_hex)
                if at < 0.08:
                    code = f"\x1b[22;38;2;{fg_r};{fg_g};{fg_b};49m"
                else:
                    br, bg, bb = _hex_to_rgb(top_r[x])
                    code = f"\x1b[22;38;2;{fg_r};{fg_g};{fg_b};48;2;{br};{bg};{bb}m"
            elif at < 0.07 and ab < 0.07:
                # Fully faded corners emit default terminal background (seamless!)
                ch = " "
                code = "\x1b[0m"
            else:
                tc = top_r[x]
                bc = bot_r[x]
                if tc == bc:
                    br, bg, bb = _hex_to_rgb(tc)
                    ch = " "
                    code = f"\x1b[22;48;2;{br};{bg};{bb}m"
                else:
                    fr, fg_, fb = _hex_to_rgb(tc)
                    br, bg, bb = _hex_to_rgb(bc)
                    ch = "▀"
                    code = f"\x1b[22;38;2;{fr};{fg_};{fb};48;2;{br};{bg};{bb}m"
            if code != last_code:
                parts.append(code)
                last_code = code
            parts.append(ch)
        if last_code != "\x1b[0m":
            parts.append("\x1b[0m")
        out_lines.append("".join(parts))
    return out_lines


def compute_mascot_settled_x(width: int) -> int:
    """Return the exact horizontal pixel column where the default CAT mascot rests."""
    cw = max(44, min(94, int(width)))
    l_lines = _CAT_WORDMARK_LARGE if cw >= 64 else _CAT_WORDMARK_SMALL
    logo_w = max(len(ln) for ln in l_lines)
    mascot_w = 12
    gap = 3 if cw >= 60 else 2
    group_w = mascot_w + gap + logo_w
    return max(2, (cw - group_w) // 2 + (3 if cw >= 74 else -2 if cw < 64 else 0))


def play_desert_auth_animation(
    *,
    width: Optional[int] = None,
    rows: int = 11,
    stream=None,
) -> int:
    """Play the colorless desert CAT wordmark drop + mascot walk-in animation.

    Returns the number of terminal lines rendered.
    """
    st = stream if stream is not None else sys.stdout
    _enable_win_vt()
    tw = _term_width() if width is None else int(width)
    banner_w = max(44, min(90, tw - 4))
    settled_x = compute_mascot_settled_x(banner_w)
    ansi = _supports_ansi(st)
    animate = _should_animate(st)

    if not animate:
        lines = render_desert_auth_banner(
            banner_w,
            rows=rows,
            wordmark_progress=1.0,
            mascot_x=settled_x,
            mascot_pose="center",
            tick=0,
            walk_dust=False,
            sand_age=0.0,
            indent=2,
            ansi=ansi,
        )
        st.write("\n" + "\n".join(lines) + "\n")
        st.flush()
        return len(lines)

    # Phase 1: CAT wordmark drops smoothly onto the desert sand (~0.62s)
    # Phase 2: Negligible sand puff settles + default mascot walks calmly in (~1.05s)
    # Phase 3: Mascot stops on the left, turns front-facing (~0.18s)
    frames: List[Tuple[float, int, int, str, int, bool, float, float]] = []

    drop_steps = 12
    for i in range(drop_steps):
        p = (i + 1) / drop_steps
        sand_t = max(0.0, (p - 0.68) * 1.4)
        frames.append((p, -14, 0, "right", i, False, sand_t, 0.048))

    start_x = -12
    walk_steps = 18
    for i in range(walk_steps):
        t = (i + 1) / walk_steps
        # Smooth ease-out calm walk (no jarring teleporting)
        e = 1.0 - (1.0 - t) ** 2.1
        cur_x = int(round(start_x + (settled_x - start_x) * e))
        bob = -1 if (i % 4 in (1, 2) and i < walk_steps - 1) else 0
        sand_t = 0.45 + (i + 1) * 0.08
        frames.append((1.0, cur_x, bob, "right", drop_steps + i, cur_x > 0, sand_t, 0.052))

    # Settle cleanly facing front
    frames.append((1.0, settled_x, 0, "center", drop_steps + walk_steps, False, 2.0, 0.04))

    printed_rows = 0
    try:
        st.write("\n\x1b[?25l")
        st.flush()
        for wp, mx, mbob, mpose, tick, dust, sage, delay in frames:
            lines = render_desert_auth_banner(
                banner_w,
                rows=rows,
                wordmark_progress=wp,
                mascot_x=mx,
                mascot_bob=mbob,
                mascot_pose=mpose,
                tick=tick,
                walk_dust=dust,
                sand_age=sage,
                indent=2,
                ansi=True,
            )
            if printed_rows:
                st.write(f"\x1b[{printed_rows}A\r")
            st.write("\n".join(lines) + "\n")
            st.flush()
            printed_rows = len(lines)
            time.sleep(delay)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            st.write("\x1b[?25h")
            st.flush()
        except Exception:
            pass
    return printed_rows


def _spaced_code(code: str) -> str:
    clean = str(code or "").strip().upper()
    if "-" in clean:
        parts = clean.split("-", 1)
        return "  ".join(parts[0]) + "  ─  " + "  ".join(parts[1])
    return "  ".join(clean)


def render_connector_card(
    user_code: str,
    sign_in_url: str,
    sign_up_url: str,
    *,
    width: Optional[int] = None,
    ansi: bool = True,
    copied: bool = True,
    status_label: str = "Awaiting browser approval",
) -> List[str]:
    """Render the redesigned CAT Connector Code & Authentication card.

    - Zero URL truncation (auto-widens up to terminal width or puts URL cleanly
      on its own full-width row on narrow/portrait terminals).
    - Uses OSC 8 clickable links on ANSI-capable terminals.
    """
    import textwrap
    tw = _term_width() if width is None else int(width)
    # Match banner width cleanly (max 90 cols, min 44 cols) so card + hero align
    max_url_len = max(len(sign_in_url), len(sign_up_url))
    box_w = max(44, min(90, tw - 4))
    inner = box_w - 4  # 2 side borders + 1 left/right inner space
    single_row_urls = (max_url_len + 12) <= inner

    def _box_line(content: str, *, border_rgb=_C_BORDER) -> str:
        vis = _vlen(content)
        pad = max(0, inner - vis)
        if not ansi:
            return f"  │ {content}{' ' * pad} │"
        return f"  {_fg(border_rgb, '│')} {content}{' ' * pad} {_fg(border_rgb, '│')}"

    def _wrap_chunks(text: str, max_w: int) -> List[str]:
        if max_w <= 4 or len(text) <= max_w:
            return [text]
        return [text[i:i + max_w] for i in range(0, len(text), max_w)]

    def _center_text(s: str, target_w: int) -> str:
        vis = _vlen(s)
        if vis >= target_w:
            return s
        left = (target_w - vis) // 2
        right = target_w - vis - left
        return (" " * left) + s + (" " * right)

    out: List[str] = []

    # Top border with subtle integrated title label
    hdr_plain = " CAT · FOMOJI AUTH "
    top_fill = max(2, box_w - 2 - len(hdr_plain) - 2)
    if ansi:
        top = (
            "  "
            + _fg(_C_BORDER, "╭──")
            + _fg(_C_PEACH_HI, hdr_plain, bold=True)
            + _fg(_C_BORDER, "─" * top_fill + "╮")
        )
        mid_div = "  " + _fg(_C_BORDER_SOFT, "├" + "─" * (box_w - 2) + "┤")
        bot = "  " + _fg(_C_BORDER, "╰" + "─" * (box_w - 2) + "╯")
    else:
        top = f"  ╭──{hdr_plain}{'─' * top_fill}╮"
        mid_div = f"  ├{'─' * (box_w - 2)}┤"
        bot = f"  ╰{'─' * (box_w - 2)}╯"

    out.append(top)

    # Header status row
    title_txt = "Connect Your CAT Session"
    status_txt = f"● {status_label}"
    gap = inner - _vlen(title_txt) - _vlen(status_txt)
    if ansi:
        if gap >= 2:
            out.append(_box_line(_fg(_C_TITLE, title_txt, bold=True) + (" " * gap) + _fg(_C_AMBER, status_txt)))
        else:
            out.append(_box_line(_fg(_C_TITLE, title_txt, bold=True)))
            out.append(_box_line(_fg(_C_AMBER, status_txt)))
    else:
        out.append(_box_line(f"{title_txt}  [{status_label}]"))

    out.append(_box_line(""))

    # Prominent centered connector-code pill
    code_display = _spaced_code(user_code) if inner >= 36 else str(user_code).strip().upper()
    pill_w = min(inner - 2, max(len(code_display) + 8, 28))
    pill_inner = pill_w - 2
    code_centered = _center_text(code_display, pill_inner)
    caption = "CONNECTOR CODE" + (" · COPIED" if copied else "")
    cap_centered = _center_text(caption, pill_inner)

    if ansi:
        out.append(_box_line(_center_text(_fg(_C_PEACH, "╭" + "─" * pill_inner + "╮"), inner)))
        out.append(
            _box_line(
                _center_text(
                    _fg(_C_PEACH, "│")
                    + _fg_bg(_C_MUTED, _C_BADGE_BG, cap_centered, bold=False)
                    + _fg(_C_PEACH, "│"),
                    inner,
                )
            )
        )
        out.append(
            _box_line(
                _center_text(
                    _fg(_C_PEACH, "│")
                    + _fg_bg(_C_PEACH_HI, _C_BADGE_BG, code_centered, bold=True)
                    + _fg(_C_PEACH, "│"),
                    inner,
                )
            )
        )
        out.append(_box_line(_center_text(_fg(_C_PEACH, "╰" + "─" * pill_inner + "╯"), inner)))
    else:
        out.append(_box_line(_center_text(f"╭{'─' * pill_inner}╮", inner)))
        out.append(_box_line(_center_text(f"│{code_centered}│", inner)))
        out.append(_box_line(_center_text(f"╰{'─' * pill_inner}╯", inner)))

    out.append(_box_line(""))
    out.append(mid_div)

    # Full, non-truncated clickable Sign In & Sign Up rows (wraps cleanly on narrow screens)
    def _url_rows(lbl: str, url: str) -> None:
        if single_row_urls:
            link_txt = _osc8_link(url, url, enable=ansi)
            row = (
                f"{_fg(_C_PEACH, lbl, bold=True)}  {_fg(_C_LINK, link_txt)}"
                if ansi
                else f"{lbl}  {url}"
            )
            out.append(_box_line(row))
        else:
            out.append(_box_line(_fg(_C_PEACH, lbl, bold=True) if ansi else lbl))
            for chunk in _wrap_chunks(url, max(16, inner - 2)):
                link_txt = _osc8_link(url, chunk, enable=ansi)
                out.append(_box_line(f"  {_fg(_C_LINK, link_txt)}" if ansi else f"  {chunk}"))

    _url_rows("Sign In ▸", sign_in_url)
    _url_rows("Sign Up ▸", sign_up_url)

    out.append(mid_div)

    # Clean numbered steps + exclusivity notice (wrapped cleanly inside card border)
    step_1 = "Approve the connector code in CAT Browser (Sign In or Sign Up)."
    step_2 = "CAT detects approval automatically and launches your workspace."
    foot = "• Fomoji runs exclusively inside CAT Browser · Ctrl+C cancels"
    for num, body in (("1", step_1), ("2", step_2)):
        wrapped = textwrap.wrap(body, width=max(20, inner - 3)) or [body]
        for idx, seg in enumerate(wrapped):
            prefix = f"{_fg(_C_SILVER, num, bold=True)}  " if (idx == 0 and ansi) else (f"{num}  " if idx == 0 else "   ")
            out.append(_box_line(prefix + (_fg(_C_MUTED, seg) if ansi else seg)))
    out.append(_box_line(""))
    for seg in (textwrap.wrap(foot, width=max(20, inner)) or [foot]):
        out.append(_box_line(_fg(_C_FAINT, seg) if ansi else seg))

    out.append(bot)
    return out


def print_auth_screen(
    user_code: str,
    sign_in_url: str,
    sign_up_url: str,
    *,
    copied: bool = True,
    animate: bool = True,
    stream=None,
) -> None:
    """Display the animated colorless desert banner followed by the redesigned auth card."""
    st = stream if stream is not None else sys.stdout
    _enable_win_vt()
    ansi = _supports_ansi(st)
    tw = _term_width()
    if animate:
        play_desert_auth_animation(width=tw, rows=11, stream=st)
    else:
        banner_w = max(44, min(90, tw - 4))
        lines = render_desert_auth_banner(
            banner_w,
            rows=11,
            mascot_x=compute_mascot_settled_x(banner_w),
            ansi=ansi,
        )
        st.write("\n" + "\n".join(lines) + "\n")
    card_lines = render_connector_card(
        user_code,
        sign_in_url,
        sign_up_url,
        width=tw,
        ansi=ansi,
        copied=copied,
    )
    st.write("\n" + "\n".join(card_lines) + "\n")
    st.flush()


# ---------------------------------------------------------------------------
# Interactive Browser Action Selector (replaces plain "Open CAT browser? y/n")
# ---------------------------------------------------------------------------

BROWSER_OPTIONS: Tuple[Tuple[str, str, str], ...] = (
    ("signin", "Sign In in CAT Browser", "Recommended · opens Fomoji Sign In"),
    ("signup", "Sign Up in CAT Browser", "Create a new Fomoji account"),
    ("skip", "Skip for now", "Keep code & links visible here"),
)


def _format_selector_lines(
    selected: int,
    options: Sequence[Tuple[str, str, str]],
    *,
    width: int,
    ansi: bool = True,
) -> List[str]:
    tw = max(44, min(90, width - 4))
    lines: List[str] = []
    header = "Open verification in CAT Browser?"
    hint = "↑/↓ move · Enter confirm · y/s/n"
    if ansi:
        gap = tw - len(header) - len(hint)
        if gap >= 2:
            lines.append(f"  {_fg(_C_TITLE, header, bold=True)}{' ' * gap}{_fg(_C_FAINT, hint)}")
        else:
            lines.append(f"  {_fg(_C_TITLE, header, bold=True)}")
            lines.append(f"  {_fg(_C_FAINT, hint)}")
    else:
        lines.append(f"  {header}  ({hint})")

    row_w = tw
    show_desc = all(
        (len(f" ❯ [{idx + 1}]  {lbl}") + len(dsc) + 3) <= row_w
        for idx, (_k, lbl, dsc) in enumerate(options)
    )
    for idx, (_key, label, desc) in enumerate(options):
        active = idx == selected
        num = f"[{idx + 1}]"
        if ansi:
            left_plain = f" ❯ {num}  {label}"
            if active:
                left_seg = _fg_bg(_C_PEACH_HI, _C_SEL_BG, left_plain, bold=True)
                rem = max(0, row_w - _vlen(left_plain))
                if show_desc:
                    mid = max(2, rem - len(desc) - 1)
                    right_seg = _fg_bg(_C_MUTED, _C_SEL_BG, (" " * mid) + desc + " ", bold=False)
                else:
                    right_seg = _fg_bg(_C_MUTED, _C_SEL_BG, " " * rem, bold=False)
                lines.append("  " + left_seg + right_seg)
            else:
                if show_desc:
                    mid = max(2, row_w - _vlen(left_plain) - len(desc) - 1)
                    lines.append(
                        f"   {_fg(_C_FAINT, num)}  {_fg(_C_MUTED, label)}"
                        + (" " * mid)
                        + _fg(_C_FAINT, desc)
                    )
                else:
                    lines.append(f"   {_fg(_C_FAINT, num)}  {_fg(_C_MUTED, label)}")
        else:
            mark = ">" if active else " "
            lines.append(f"  {mark} {num} {label} — {desc}")
    return lines


def _read_key_event() -> str:
    """Read a single navigation/hotkey event from an interactive terminal."""
    if sys.platform == "win32":
        import msvcrt
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            ext = msvcrt.getwch()
            return {"H": "UP", "P": "DOWN", "K": "UP", "M": "DOWN"}.get(ext, "")
        if ch in ("\r", "\n"):
            return "ENTER"
        if ch == "\x03":
            raise KeyboardInterrupt
        if ch == "\x1b":
            return "ESC"
        if ch == "\t":
            return "DOWN"
        return ch.lower()

    import termios
    import tty
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        if ch == "\x1b":
            # Peek ANSI arrow escape sequence
            import select
            if select.select([fd], [], [], 0.05)[0]:
                seq = sys.stdin.read(2)
                if seq == "[A":
                    return "UP"
                if seq == "[B":
                    return "DOWN"
                if seq == "[C":
                    return "DOWN"
                if seq == "[D":
                    return "UP"
            return "ESC"
        if ch in ("\r", "\n"):
            return "ENTER"
        if ch == "\x03":
            raise KeyboardInterrupt
        if ch == "\t":
            return "DOWN"
        return ch.lower()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def map_selector_key(key: str, selected: int, count: int) -> Tuple[int, Optional[int]]:
    """Pure state transition for browser action selector (unit-testable).

    Returns ``(new_selected, confirmed_index_or_None)``.
    """
    if key in ("UP", "k"):
        return (selected - 1) % count, None
    if key in ("DOWN", "j"):
        return (selected + 1) % count, None
    if key in ("ENTER", " "):
        return selected, selected
    if key in ("1", "y"):
        return 0, 0
    if key in ("2", "s"):
        return min(1, count - 1), min(1, count - 1)
    if key in ("3", "n", "ESC"):
        return count - 1, count - 1
    return selected, None


def select_browser_action(
    *,
    options: Sequence[Tuple[str, str, str]] = BROWSER_OPTIONS,
    default_index: int = 0,
    input_fn: Optional[Callable[[str], str]] = None,
    stream=None,
) -> str:
    """Interactive keyboard selector returning ``'signin'``, ``'signup'``, or ``'skip'``.

    Falls back gracefully to a plain ``input()`` prompt on non-TTY / piped streams.
    """
    st = stream if stream is not None else sys.stdout
    interactive = bool(
        input_fn is None
        and getattr(sys.stdin, "isatty", lambda: False)()
        and getattr(st, "isatty", lambda: False)()
        and not os.environ.get("PYTEST_CURRENT_TEST")
    )

    if not interactive:
        fn = input_fn if input_fn is not None else input
        try:
            ans = fn("\n  Open CAT browser now? (y/s/n): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return "skip"
        if ans in ("s", "signup", "2"):
            return "signup"
        if ans in ("y", "yes", "1", ""):
            return "signin" if ans != "" else "skip"
        return "skip"

    _enable_win_vt()
    ansi = _supports_ansi(st)
    tw = _term_width()
    selected = max(0, min(len(options) - 1, int(default_index)))
    drawn = 0
    try:
        st.write("\n\x1b[?25l")
        st.flush()
        while True:
            lines = _format_selector_lines(selected, options, width=tw, ansi=ansi)
            if drawn:
                st.write(f"\x1b[{drawn}A\r")
            # Clear each line so shorter descriptions leave zero trailing artifacts
            st.write("\n".join("\x1b[2K" + ln for ln in lines) + "\n")
            st.flush()
            drawn = len(lines)
            key = _read_key_event()
            selected, chosen = map_selector_key(key, selected, len(options))
            if chosen is not None:
                key_id, label, _desc = options[chosen]
                # Collapse menu cleanly into one crisp confirmation line
                st.write(f"\x1b[{drawn}A\r")
                for i in range(drawn):
                    st.write("\x1b[2K\n" if i < drawn - 1 else "\x1b[2K")
                st.write(f"\x1b[{drawn - 1}A\r" if drawn > 1 else "\r")
                icon = "✓" if key_id != "skip" else "·"
                col = _C_OK if key_id != "skip" else _C_MUTED
                msg = f"  {_fg(col, icon, bold=True)} {_fg(_C_TEXT, label)}" if ansi else f"  {icon} {label}"
                st.write(msg + "\n")
                st.flush()
                return key_id
    except KeyboardInterrupt:
        if drawn:
            st.write("\n")
        return "skip"
    finally:
        try:
            st.write("\x1b[?25h")
            st.flush()
        except Exception:
            pass


def format_waiting_status(elapsed_seconds: float, frame_idx: int, *, ansi: bool = True) -> str:
    """Single-line animated approval-polling indicator."""
    spin = _SPINNER[frame_idx % len(_SPINNER)]
    mins = int(elapsed_seconds // 60)
    secs = int(elapsed_seconds % 60)
    clock = f"{mins}:{secs:02d}"
    if not ansi:
        return f"  Waiting for approval... ({clock}) — Ctrl+C to cancel"
    return (
        f"  {_fg(_C_PEACH, spin, bold=True)} "
        f"{_fg(_C_MUTED, 'Waiting for Fomoji approval')} "
        f"{_fg(_C_FAINT, f'· {clock} · Ctrl+C to cancel')}"
    )


def clear_waiting_line(stream=None) -> None:
    st = stream if stream is not None else sys.stdout
    if _supports_ansi(st):
        try:
            st.write("\r\x1b[2K")
            st.flush()
        except Exception:
            pass
