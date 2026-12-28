"""CAT CLI — 3D Half-Block Pixel-Art Retro CAT vs MOUSE Arcade (Inside Chat).

Double-click the animated CAT bot while CAT is responding (or run ``/games`` /
``/arcade``) to open a sleek, zero-bloat, game-themed retro arcade inside the
chat pane with true-color half-block (``▀``/``▄``/``█``) 3D pixel art:

1. **Cat The Rescuer** (``mario``) — sunlit sky-gradient platformer with beveled
   bricks, golden ``?`` blocks, spinning coins, waving rescue flag, pixel CAT
   hero, and stompable 3D pixel mice.
2. **Cat-Tail** (``snake``) — wrap-around neon garden arena with a pixel CAT
   head chasing scurrying mice; **walls wrap safely** — Game Over happens ONLY
   if CAT bites its own growing striped tail!
3. **Cat Rush** (``rush``) — 3-lane synthwave horizon runner with glowing sun,
   racing pixel CAT, golden stars, and charging pixel mice.
4. **Flying Cat** (``flappy``) — winged flapping pixel CAT gliding between
   3D-shaded emerald pipes and perched ninja mice.
5. **Cat Runner** (``dino``) — Day → Sunset → Midnight parallax runner with a
   2-frame running/crouching pixel CAT jumping ground mice and ducking bat-mice.

Zero bulky button chrome & no controller D-pad row — just a crisp 1-row
game-themed tab strip (with inline ``AI``, ``↻``, ``✕``), 1-row HUD, 20-row
(``84×40`` true-pixel) CRT canvas, and 1-row key hint.
"""

from __future__ import annotations

from collections import deque
import json
import os
import random
import time
from typing import Any, Dict, List, Optional, Tuple

from .cat_sprites_sheet import CAT_POSE_HERO, CAT_POSE_MINI, CAT_SHEET_HERO, CAT_SHEET_MINI, variant_sprite

try:
    from textual.binding import Binding
    from textual.containers import Horizontal, Vertical
    from textual.widgets import Static
    from rich.text import Text
    TEXTUAL_OK = True
except Exception:
    TEXTUAL_OK = False
    Binding = None  # type: ignore
    Horizontal = Vertical = Static = object  # type: ignore
    Text = None  # type: ignore

GAME_W = 84
GAME_H = 20
PIXEL_H = GAME_H * 2  # 40 true-color vertical pixels!
TICK_INTERVAL = 0.085  # ~12 FPS snappy retro arcade feel

_SCORES_PATH = os.path.join(os.path.expanduser("~"), ".cct_minigames.json")

GAME_LIST: Tuple[Tuple[str, str, str], ...] = (
    ("mario", "1 Cat The Rescuer", "←/→ Run · Space/↑ Jump · Stomp mice & reach flag"),
    ("snake", "2 Cat-Tail", "Arrows/WASD Steer · Walls wrap! Avoid own tail"),
    ("rush", "3 Cat Rush", "↑/↓ or ←/→ Lanes · Dodge mice & grab stars"),
    ("flappy", "4 Flying Cat", "Space/↑/Click Flap · Clear pipes & ninja mice"),
    ("dino", "5 Cat Runner", "Space/↑ Jump · ↓ Crouch under bat-mice"),
)
GAME_META = {gid: (label, hint) for gid, label, hint in GAME_LIST}

GAME_DISPLAY_NAME: Dict[str, str] = {
    "mario": "CAT THE RESCUER",
    "snake": "CAT-TAIL",
    "rush": "CAT RUSH",
    "flappy": "FLYING CAT",
    "dino": "CAT RUNNER",
}

GAME_ALIASES: Dict[str, str] = {
    "mario": "mario", "rescuer": "mario", "cat-the-rescuer": "mario", "cat the rescuer": "mario", "cat_the_rescuer": "mario",
    "snake": "snake", "cat-tail": "snake", "cattail": "snake", "cat tail": "snake", "tail": "snake",
    "rush": "rush", "cat-rush": "rush", "catrush": "rush", "cat rush": "rush",
    "flappy": "flappy", "flying": "flappy", "flying-cat": "flappy", "flyingcat": "flappy", "flying cat": "flappy",
    "dino": "dino", "runner": "dino", "cat-runner": "dino", "catrunner": "dino", "cat runner": "dino",
}


def resolve_game_id(name: Optional[str]) -> str:
    key = str(name or "mario").strip().lower()
    return GAME_ALIASES.get(key, "mario")


# Cohesive retro color theme applied to panel frame, tabs, HUD, and hints per game
GAME_THEMES: Dict[str, Dict[str, str]] = {
    "mario": {
        "panel_bg": "#0b1930",
        "border": "#f59e0b",
        "bar_bg": "#112a52",
        "tab_fg": "#bfdbfe",
        "active_bg": "#dc2626",
        "active_fg": "#fef08a",
        "hud_bg": "#0f2242",
        "hud_fg": "#fde68a",
        "hint_fg": "#93c5fd",
    },
    "snake": {
        "panel_bg": "#061a1e",
        "border": "#2dd4bf",
        "bar_bg": "#0a2e36",
        "tab_fg": "#99f6e4",
        "active_bg": "#10b981",
        "active_fg": "#042f2e",
        "hud_bg": "#08242b",
        "hud_fg": "#5eead4",
        "hint_fg": "#5eead4",
    },
    "rush": {
        "panel_bg": "#140926",
        "border": "#e879f9",
        "bar_bg": "#241046",
        "tab_fg": "#e9d5ff",
        "active_bg": "#d946ef",
        "active_fg": "#ffffff",
        "hud_bg": "#1c0d36",
        "hud_fg": "#67e8f9",
        "hint_fg": "#c084fc",
    },
    "flappy": {
        "panel_bg": "#08263b",
        "border": "#4ade80",
        "bar_bg": "#0c3d5e",
        "tab_fg": "#bae6fd",
        "active_bg": "#22c55e",
        "active_fg": "#052e16",
        "hud_bg": "#0a324d",
        "hud_fg": "#fde047",
        "hint_fg": "#7dd3fc",
    },
    "dino": {
        "panel_bg": "#1c1917",
        "border": "#fb923c",
        "bar_bg": "#292524",
        "tab_fg": "#fed7aa",
        "active_bg": "#f59e0b",
        "active_fg": "#1c1917",
        "hud_bg": "#231f1d",
        "hud_fg": "#fde68a",
        "hint_fg": "#fdba74",
    },
}


def _load_high_scores() -> Dict[str, int]:
    try:
        if os.path.exists(_SCORES_PATH):
            with open(_SCORES_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return {str(k): int(v) for k, v in data.items() if isinstance(v, (int, float))}
    except Exception:
        pass
    return {}


def _save_high_scores(scores: Dict[str, int]) -> None:
    try:
        with open(_SCORES_PATH, "w", encoding="utf-8") as f:
            json.dump(scores, f, indent=2)
    except Exception:
        pass


def _lerp_hex(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    return f"#{int(r1 + (r2 - r1) * t):02x}{int(g1 + (g2 - g1) * t):02x}{int(b1 + (b2 - b1) * t):02x}"


# ── True-Color Half-Block 3D Pixel Canvas (84 cols × 40 vertical pixels!) ────

class _PixelCanvas:
    """Renders crisp 2-vertical-pixels-per-cell true-color block art via ``▀``/``▄``/``█``."""

    def __init__(self, width: int = GAME_W, rows: int = GAME_H, bg: str = "#0d1326"):
        self.w = width
        self.rows = rows
        self.ph = rows * 2
        self.px: List[List[str]] = [[bg for _ in range(width)] for _ in range(self.ph)]
        # Sparse text overlay: (x, row_y) -> (ch, fg, bold)
        self.text_layer: Dict[Tuple[int, int], Tuple[str, str, bool]] = {}

    def vgrad(self, top_hex: str, bot_hex: str, y0: int = 0, y1: Optional[int] = None) -> None:
        end = self.ph if y1 is None else min(self.ph, y1)
        span = max(1, end - y0 - 1)
        for y in range(max(0, y0), end):
            col = _lerp_hex(top_hex, bot_hex, (y - y0) / span)
            row = self.px[y]
            for x in range(self.w):
                row[x] = col

    def pset(self, x: int, y: int, col: str) -> None:
        if 0 <= x < self.w and 0 <= y < self.ph:
            self.px[y][x] = col

    def rect(self, x: int, y: int, w: int, h: int, col: str) -> None:
        x0, x1 = max(0, x), min(self.w, x + w)
        y0, y1 = max(0, y), min(self.ph, y + h)
        for py in range(y0, y1):
            row = self.px[py]
            for px in range(x0, x1):
                row[px] = col

    def sprite(self, x: int, y: int, grid: Tuple[str, ...], palette: Dict[str, str], flip_x: bool = False) -> None:
        for dy, line in enumerate(grid):
            py = y + dy
            if not (0 <= py < self.ph):
                continue
            src = line[::-1] if flip_x else line
            for dx, ch in enumerate(src):
                col = palette.get(ch)
                if col:
                    px = x + dx
                    if 0 <= px < self.w:
                        self.px[py][px] = col

    def label(self, x: int, row_y: int, text: str, fg: str, bold: bool = True, pill_bg: Optional[str] = None) -> None:
        if not (0 <= row_y < self.rows):
            return
        for i, ch in enumerate(text):
            cx = x + i
            if 0 <= cx < self.w:
                if pill_bg:
                    self.px[row_y * 2][cx] = pill_bg
                    self.px[row_y * 2 + 1][cx] = pill_bg
                self.text_layer[(cx, row_y)] = (ch, fg, bold)

    def to_rich_text(
        self,
        max_w: Optional[int] = None,
        max_h: Optional[int] = None,
        focus_x: Optional[int] = None,
        focus_y: Optional[int] = None,
    ):
        # Responsive viewport slicing centered on kitty hero (zero wrapping on portrait terminals!)
        vw = self.w if max_w is None else max(24, min(self.w, int(max_w)))
        vh = self.rows if max_h is None else max(8, min(self.rows, int(max_h)))
        x0 = 0
        if vw < self.w:
            fx = self.w // 2 if focus_x is None else int(focus_x)
            x0 = max(0, min(self.w - vw, fx - vw // 2))
        y0 = 0
        if vh < self.rows:
            fy = self.rows - vh // 2 if focus_y is None else int(focus_y)
            y0 = max(0, min(self.rows - vh, fy - vh // 2))

        t = Text(no_wrap=True, end="")
        for ry in range(y0, y0 + vh):
            top_row = self.px[ry * 2]
            bot_row = self.px[ry * 2 + 1]
            run_s: Optional[str] = None
            run_buf: List[str] = []
            for x in range(x0, x0 + vw):
                top = top_row[x]
                bot = bot_row[x]
                ov = self.text_layer.get((x, ry))
                if ov is not None:
                    ch, fg, bold = ov
                    st = f"{'bold ' if bold else ''}{fg} on {top}"
                elif top == bot:
                    ch = " "
                    st = f"on {top}"
                else:
                    ch = "▀"
                    st = f"{top} on {bot}"
                if st == run_s:
                    run_buf.append(ch)
                else:
                    if run_s is not None:
                        t.append("".join(run_buf), style=run_s)
                    run_s = st
                    run_buf = [ch]
            if run_s is not None:
                t.append("".join(run_buf), style=run_s)
            if ry < y0 + vh - 1:
                t.append("\n")
        return t

    def kitty(
        self,
        center_x: int,
        feet_px: int,
        mood: str = "happy",
        *,
        use_mini: bool = False,
        flip_x: bool = False,
        wings: bool = False,
        wing_up: bool = True,
        wing_mid: bool = False,
        squish_y: bool = False,
        scarf: bool = False,
        cap: bool = False,
    ) -> None:
        """Draw the user's EXACT peach-apricot mascot (18 expressions + directional poses!)
        recolored dynamically with the active agent's color variant & cute accessory."""
        if use_mini:
            entry = CAT_POSE_MINI.get(mood) or CAT_SHEET_MINI.get(mood) or CAT_POSE_MINI["center"]
        else:
            entry = CAT_POSE_HERO.get(mood) or CAT_SHEET_HERO.get(mood) or CAT_POSE_HERO["center"]
        try:
            from .. import ai_modes
            active_mk = ai_modes.current_mode() or "agent"
        except Exception:
            active_mk = "agent"
        pal, rows = variant_sprite(entry, active_mk)
        if squish_y and len(rows) >= 8:
            rows = rows[0:1] + rows[2:3] + rows[4:6] + rows[8:10] + rows[-2:]
        h = len(rows)
        w = len(rows[0]) if rows else 0
        x0 = center_x - w // 2
        y0 = feet_px - h
        if wings:
            # Big layered pure-white feathered angel wings!
            if wing_mid:
                wy = y0 + max(2, h // 3)
                for dx in range(1, 5):
                    self.pset(x0 - dx, wy, "#ffffff")
                    self.pset(x0 - dx, wy + 1, "#cbd5e1")
                    self.pset(x0 - dx, wy + 2, "#64748b")
            elif wing_up:
                wy = y0 + 1
                self.rect(x0 - 5, wy, 4, 2, "#ffffff")
                self.rect(x0 - 4, wy + 2, 3, 2, "#cbd5e1")
                self.pset(x0 - 2, wy + 4, "#64748b")
            else:
                wy = y0 + h // 2
                self.rect(x0 - 2, wy - 1, 2, 2, "#64748b")
                self.rect(x0 - 4, wy + 1, 3, 2, "#cbd5e1")
                self.rect(x0 - 5, wy + 3, 4, 2, "#ffffff")
        if scarf:
            sy = y0 + h - 4
            self.rect(x0 - 4, sy, 4, 1, "#38bdf8")
            self.rect(x0 - 3, sy + 1, 3, 1, "#0284c7")
        self.sprite(x0, y0, rows, pal, flip_x=flip_x)
        if cap:
            # Tiny iconic hero red cap nestled cleanly between the mascot's pointy ears
            self.rect(x0 + 3, y0 + 1, w - 6, 1, "#ef4444")
            self.rect(x0 + 2, y0 + 2, w - 4, 1, "#b91c1c")


# ── Shared 3D Pixel-Art Sprites (unmistakable CAT heroes & MOUSE enemies!) ────
# Palette keys:
#   K = dark outline / pupil   G = bright fur highlight   O = main ginger fur
#   D = deep ginger stripe/sh  C = cream belly/cheek/muzzle  P = pink ear/nose
#   E = eye color (emerald/dark)  W = white eye gleam/wing  R = red cap/bandana
#   S = scarf / wing shadow

CAT_PAL_BASE: Dict[str, str] = {
    "K": "#271408",
    "G": "#fde68a",
    "O": "#f59e0b",
    "D": "#b45309",
    "C": "#fef3c7",
    "P": "#f9a8d4",
    "N": "#fb7185",
    "E": "#064e3b",
    "W": "#ffffff",
    "R": "#dc2626",
    "r": "#991b1b",
    "Y": "#fde047",
    "B": "#38bdf8",
    "b": "#0284c7",
}

CAT_PAL_ALERT: Dict[str, str] = {
    **CAT_PAL_BASE,
    "E": "#dc2626",
    "W": "#fef08a",
}

# 10×10 3D side-facing CAT (Super cute! Real pointed ears, pink inner, nose, whiskers, tail!)
CAT_RUN_A = (
    "  OK  OK  ",
    " OPOGGOPO ",
    "KOGOOOOOK ",
    "KOEOWNWOK ",
    " KOCNCOK  ",
    "  KOOOK  K",
    " KOCOCODK ",
    "KOOOCOOOK ",
    " KDK  KDK ",
    "  K    K  ",
)
CAT_RUN_B = (
    "  OK  OK  ",
    " OPOGGOPO ",
    "KOGOOOOOK ",
    "KOEOWNWOK ",
    " KOCNCOK  ",
    "  KOOOK K ",
    " KOCOCODK ",
    " KOOOCOK  ",
    "KDK    KDK",
    " K      K ",
)
CAT_BLINK = (
    "  OK  OK  ",
    " OPOGGOPO ",
    "KOGOOOOOK ",
    "KODONODOK ",
    " KOCNCOK  ",
    "  KOOOK  K",
    " KOCOCODK ",
    "KOOOCOOOK ",
    " KDK  KDK ",
    "  K    K  ",
)
CAT_JUMP = (
    "  OK  OK  ",
    " OPOGGOPO ",
    "KOGOOOOOK ",
    "KOWOWOWOK ",
    " KOCNCOK  ",
    "K KOOOK K ",
    " KOCOCODK ",
    "  KOOOK   ",
    " KDK KDK  ",
    "          ",
)

# Rescuer CAT wearing tiny red hero cap on top!
CAT_RESCUER_A = (
    "  RRRRR   ",
    " rRRRRRRR ",
    " OPOGGOPO ",
    "KOGOOOOOK ",
    "KOEOWEOOK ",
    " KOCNCOK  ",
    "  KOOOK  K",
    " KOBOBODK ",
    "KOOOCOOOK ",
    " KDK  KDK ",
)
CAT_RESCUER_B = (
    "  RRRRR   ",
    " rRRRRRRR ",
    " OPOGGOPO ",
    "KOGOOOOOK ",
    "KOEOWEOOK ",
    " KOCNCOK  ",
    "  KOOOK K ",
    " KOBOBODK ",
    " KOOOCOK  ",
    "KDK    KDK",
)
CAT_RESCUER_BLINK = (
    "  RRRRR   ",
    " rRRRRRRR ",
    " OPOGGOPO ",
    "KOGOOOOOK ",
    "KODONODOK ",
    " KOCNCOK  ",
    "  KOOOK  K",
    " KOBOBODK ",
    "KOOOCOOOK ",
    " KDK  KDK ",
)
CAT_RESCUER_JUMP = (
    "  RRRRR   ",
    " rRRRRRRR ",
    " OPOGGOPO ",
    "KOGOOOOOK ",
    "KOWOEOWOK ",
    " KOCNCOK  ",
    " K KOOOK  ",
    " KOBOBODK ",
    "  KOOOK   ",
    " KDK KDK  ",
)

# Sleek crouched CAT for ducking under bat-mice in Cat Runner (12×5 pixels!)
CAT_CROUCH = (
    "   OK OK    ",
    "  OPOGGOPOK ",
    "K KOEOWENK  ",
    "KOOOCOCOOOK ",
    " KD K  KD K ",
)

# Winged Flying CAT (12×8 pixels!) — up & down wing frames
CAT_FLY_UP = (
    "W   OK  OK W",
    "WW OPOGGOPOW",
    "SW KOGOOOK W",
    " SWKOEOWEKWS",
    "   KOCNCOK  ",
    "  KOCOCODK  ",
    "   KOOOK    ",
    "  KDK KDK   ",
)
CAT_FLY_DN = (
    "    OK  OK  ",
    "   OPOGGOPO ",
    "  KOGOOOOOK ",
    "WW KOEOWEKWW",
    "SWWKOCNCOKWS",
    "SWKOCOCODKWS",
    "   KOOOK    ",
    "  KDK KDK   ",
)

# Side-profile Racing / Running CAT (11×8 pixels!) — unmistakable sleek cat!
CAT_RUNNER_A = (
    "     OK OK ",
    "K   OPOGOPO",
    "K  KOGOOOOK",
    " K KOOEOWOK",
    "  KOOOCONK ",
    "  KOCOCOK  ",
    " KDK   KDK ",
    "K       K  ",
)
CAT_RUNNER_B = (
    "     OK OK ",
    " K  OPOGOPO",
    "K  KOGOOOOK",
    "  KKOOEOWOK",
    "  KOOOCONK ",
    "  KOCOCOK  ",
    "  KDK KDK  ",
    "   K   K   ",
)
CAT_RUNNER_JUMP = (
    "     OK OK ",
    " K  OPOGOPO",
    "K  KOGOOOOK",
    "  KKOWOEOWK",
    "  KOOOCONK ",
    " KOCOCOOOK ",
    " KDK   KDK ",
    "           ",
)
CAT_RUNNER_BLINK = (
    "     OK OK ",
    "K   OPOGOPO",
    "K  KOGOOOOK",
    " K KOODODOK",
    "  KOOOCONK ",
    "  KOCOCOK  ",
    " KDK   KDK ",
    "K       K  ",
)

# Cat-Tail compact 5×5 rounded CAT head (sits cleanly on arena grid)
CAT_HEAD_MINI = (
    "OK KO",
    "OPOPO",
    "OEWEO",
    "KCNK ",
    " KDK ",
)
CAT_HEAD_MINI_ALERT = (
    "OK KO",
    "OPOPO",
    "WOWOW",
    "KCNK ",
    " KDK ",
)

# ── 5 Distinct Opponent / Mouse Variants (bold outlines, pink ears, tails!) ──
MPAL_GREY: Dict[str, str] = {
    "M": "#94a3b8", "m": "#64748b", "s": "#334155",
    "W": "#ffffff", "P": "#f472b6", "N": "#fb7185", "R": "#ef4444", "K": "#0f172a",
}
MOUSE_GREY = (
    "   KP     ",
    "  KMPM   P",
    " KMMMMK P ",
    "KNRMmmKPK ",
    " WMMMMms  ",
    "  K   K   ",
)
MPAL_ARMOR: Dict[str, str] = {
    "M": "#6366f1", "m": "#4338ca", "s": "#1e1b4b",
    "H": "#cbd5e1", "h": "#64748b", "V": "#f97316", "P": "#f472b6", "K": "#090d1a", "W": "#ffffff",
}
MOUSE_ARMOR = (
    "  KHHHHK   ",
    " KHWWWhhK P",
    " KVVMMMmKP ",
    "KMMMMMmsPK ",
    " KmmssmsK  ",
    "  KK  KK   ",
)
MPAL_GOLD: Dict[str, str] = {
    "M": "#fde047", "m": "#eab308", "s": "#a16207",
    "W": "#ffffff", "P": "#f9a8d4", "N": "#fb7185", "K": "#422006", "R": "#dc2626",
}
MOUSE_GOLD = (
    "   KP    W",
    "  KMPM  P ",
    " KMWMMKP  ",
    "KNRMmmK   ",
    " WMMMMs   ",
    "  K  K    ",
)
MPAL_BAT: Dict[str, str] = {
    "V": "#581c87", "v": "#9333ea", "M": "#64748b",
    "P": "#f472b6", "Y": "#fde047", "N": "#fb7185", "K": "#0f172a",
}
BAT_MOUSE_A = (
    "KK        KK",
    "KVK KPPK KVK",
    " KvKMMMMKvK ",
    "  vMYMMYMv  ",
    "   KMPPMK   ",
    "    K  K    ",
)
BAT_MOUSE_B = (
    "    KPPK    ",
    "   KMMMMK   ",
    "KVKMYMMYMKVK",
    " KvKMPPMKvK ",
    "  KK    KK  ",
    "            ",
)
MPAL_BOT: Dict[str, str] = {
    "R": "#dc2626", "r": "#7f1d1d", "W": "#fca5a5", "K": "#090d1a", "Y": "#facc15",
}
YARN_BOT = (
    "  KRRRRK  ",
    " KRWWYRRK ",
    "KRRrRrRrrK",
    "KYrRrRrRYK",
    " KrrRRrrK ",
    "  KKKKKK  ",
)

# Backwards-compatible aliases
MOUSE_PAL = MPAL_GREY
MOUSE_SPR = MOUSE_GREY
BAT_PAL = MPAL_BAT

OPPONENT_SPRITES: Dict[str, Tuple[Tuple[str, ...], Dict[str, str]]] = {
    "grey": (MOUSE_GREY, MPAL_GREY),
    "mouse": (MOUSE_GREY, MPAL_GREY),
    "armor": (MOUSE_ARMOR, MPAL_ARMOR),
    "gold": (MOUSE_GOLD, MPAL_GOLD),
    "yarn": (YARN_BOT, MPAL_BOT),
}


def _draw_opponent(cv: _PixelCanvas, x: int, feet_px: int, variant: str, *, flip_x: bool = False, tick: int = 0) -> None:
    if variant == "batmouse":
        spr = BAT_MOUSE_A if (tick // 2) % 2 == 0 else BAT_MOUSE_B
        cv.sprite(x, feet_px - len(spr), spr, MPAL_BAT, flip_x=flip_x)
        return
    spr, pal = OPPONENT_SPRITES.get(variant, (MOUSE_GREY, MPAL_GREY))
    if variant == "yarn" and (tick // 2) % 2 == 0:
        flip_x = not flip_x
    cv.sprite(x, feet_px - len(spr), spr, pal, flip_x=flip_x)


def _draw_cloud(cv: _PixelCanvas, x: int, y: int, c_hi: str = "#f8fafc", c_sh: str = "#cbd5e1") -> None:
    cv.rect(x + 2, y, 6, 2, c_hi)
    cv.rect(x, y + 1, 10, 2, c_hi)
    cv.rect(x + 1, y + 3, 8, 1, c_sh)


def _draw_hill(cv: _PixelCanvas, x: int, base_y: int, w: int, h: int, c_hi: str, c_lo: str) -> None:
    for row in range(h):
        span = max(2, int(w * (1.0 - row / max(1, h)) ** 0.72))
        sx = x + (w - span) // 2
        col = c_hi if row > h // 2 else c_lo
        cv.rect(sx, base_y - row, span, 1, col)


# ── Verified v3 Mascot-Matched CAT Palette (exact peach-apricot mascot colors!) ──
POSE_PAL: Dict[str, str] = {
    "K": "#211108",  # deep espresso outline, eyes & tiny black nose
    "O": "#f5a962",  # exact mascot peach-apricot fur
    "G": "#ffdfb8",  # exact soft light peach highlight
    "D": "#d98245",  # warm shading fur
    "W": "#ffffff",  # bright eye gleam / angel wing tops
    "C": "#fff6eb",  # exact mascot cream chest & muzzle fluff
    "P": "#ffa0a8",  # exact mascot coral-pink inner ears & rosy blush
    "R": "#ef4444",  # hero red cap
    "r": "#991b1b",  # cap shadow
    "B": "#0284c7",  # blue overalls / racing scarf
    "b": "#38bdf8",  # scarf highlight
    "S": "#cbd5e1",  # wing mid / steel
    "s": "#475569",  # wing shadow
    "Y": "#facc15",  # gold highlight
}
POSE_PAL_ALERT: Dict[str, str] = {**POSE_PAL, "K": "#050302", "G": "#fef08a", "R": "#ff3b30"}
POSE_PAL_DIZZY: Dict[str, str] = {**POSE_PAL, "O": "#d97706", "P": "#fca5a5"}

# 1. Cat The Rescuer — 11x10 (5 rows! Big ears, white belly/cheeks, red cap, blue overalls!)
RESC_A = (
    "  K     K  ",
    " KPKRRRPK  ",
    " KOGRWWGOK ",
    "KOWOKOKOWOK",
    " KOOCPCOCK ",
    "  KOKOKOK K",
    " KOWBCBOKW ",
    "  KOBCBOK  ",
    " KDK   KDK ",
    "  K     K  ",
)
RESC_B = (
    "  K     K  ",
    " KPKRRRPK  ",
    " KOGRWWGOK ",
    "KOWOKOKOWOK",
    " KOOCPCOCK ",
    "K KOKOKOK  ",
    "WKOWBCBOK  ",
    "  KOBCBOK  ",
    "KDK     KDK",
    " K       K ",
)
RESC_JUMP = (
    "  K     K  ",
    " KPKRRRPK  ",
    " KOGRWWGOK ",
    "KOWOKOKOWOK",
    " KOOCPCOCK ",
    "K KOBCBOK K",
    "  KOBCBOKW ",
    "  KDK KDK  ",
    "   K   K   ",
    "           ",
)

# 2. Cat-Tail Directional Heads — 9x8 (4 rows! Crisp ears, white cheeks, pink nose!)
HEAD_R = (
    " K     K ",
    "KPK   KPK",
    "KOGGGGGOK",
    "KOGKOKWOK",
    "KOWOCPCWK",
    " KOWWWOK ",
    "  KOOOK  ",
    "   KKK   ",
)
HEAD_L = tuple(row[::-1] for row in HEAD_R)
HEAD_U = (
    " K     K ",
    "KPK   KPK",
    "KOGGGGGOK",
    "KODOGODOK",
    "KOOOOOOOK",
    " KOODDOK ",
    "  KOOOK  ",
    "   KKK   ",
)
HEAD_D = (
    " K     K ",
    "KPK   KPK",
    "KOGGGGGOK",
    "KOGOGOGOK",
    "KOGKOKWOK",
    "KOWOCPCWK",
    "  KWWWK  ",
    "   KKK   ",
)

# 3. Cat Rush — 13x9 (sleek racing side-profile cat, billowing blue scarf, white-tipped tail!)
RUSH_A = (
    "        K  K ",
    "KW     KPKPK ",
    " OK   KOGGGOK",
    "  OK  KOKOWOK",
    "   KDKKOWCCPK",
    "  KbbBBOWWWOK",
    " KDK  KOOOK  ",
    "KDK     KDK  ",
    " K       K   ",
)
RUSH_B = (
    "KW      K  K ",
    " OK    KPKPK ",
    "  OK  KOGGGOK",
    "   KDKOKOWOK ",
    "  KbbBBOWCCPK",
    "   K  KOWWWOK",
    "   KDK KOOOK ",
    "    KDK KDK  ",
    "     K   K   ",
)

# 4. Flying Cat — 15x10 (BIG pure-white arched feathered angel wings + crisp cat face!)
FLY_UP = (
    " WWW    K   K  ",
    "WWWWW  KPK KPK ",
    " SWWW  KOGGGOK ",
    "  sSWW KOGKOWK ",
    "   sSK KOWCPCK ",
    "KWK DK KOWWWOK ",
    " OK   KOGOGOK  ",
    "  KK   KD  KD  ",
    "       K    K  ",
    "               ",
)
FLY_MID = (
    "        K   K  ",
    "       KPK KPK ",
    "WWWWW  KOGGGOK ",
    "WWWWWSKOGKOWK  ",
    "SSSSsSKOWCPCK  ",
    "KWKss KOWWWOK  ",
    " OK   KOGOGOK  ",
    "  KK   KD  KD  ",
    "       K    K  ",
    "               ",
)
FLY_DN = (
    "        K   K  ",
    "       KPK KPK ",
    "       KOGGGOK ",
    "KWK    KOGKOWK ",
    " OK KK KOWCPCK ",
    "  KKsSKOWWWOK  ",
    "  SWWWKOGOGOK  ",
    " WWWWW KD  KD  ",
    "  WWW  K    K  ",
    "               ",
)

# 5. Cat Runner — 14x9 sprinting side-profile cat + 15x5 sleek prowling crouch!
RUN_A = (
    "KW       K  K ",
    " OK     KPKPK ",
    "  OK   KOGGGOK",
    "   KK  KOKOWOK",
    "   KOOOKOWCCPK",
    "   KOWWWOWWWK ",
    "  KDK KOOOKDK ",
    " KDK     KDK  ",
    " K        K   ",
)
RUN_B = (
    " KW      K  K ",
    " OK     KPKPK ",
    "  OK   KOGGGOK",
    "   KK  KOKOWOK",
    "   KOOOKOWCCPK",
    "   KOWWWOWWWK ",
    "    KDK KOOOK ",
    "     KDK KDK  ",
    "      K   K   ",
)
RUN_JUMP = (
    "         K  K ",
    "KW      KPKPK ",
    " OK    KOGGGOK",
    "  OKKK KOKOWOK",
    "   KOOOKOWCCPK",
    "  KOWWWOWWWKK ",
    " KDK     KDK  ",
    "K          K  ",
    "              ",
)
RUN_CROUCH = (
    "          K  K ",
    "KW       KPKPK ",
    " OKDDDDKKOGGGOK",
    "   KOOOOKOWCCPK",
    "    KDDK KDDDK ",
)


# ── Base Game ─────────────────────────────────────────────────────────────────

class _BaseCatGame:
    game_id = "base"

    def __init__(self, width: int = GAME_W, height: int = GAME_H):
        self.w = width
        self.h = height
        self.score = 0
        self.game_over = False
        self.ticks = 0
        self.mood_override: Optional[str] = None
        self.reset()

    def reset(self) -> None:
        self.score = 0
        self.game_over = False
        self.ticks = 0
        self.mood_override = None

    def focus_cell(self) -> Tuple[int, int]:
        return (self.w // 2, self.h // 2)

    def _pick_mood(self, default_mood: str = "happy", blink_ok: bool = True) -> str:
        if self.mood_override:
            return self.mood_override
        if self.game_over:
            return "dizzy"
        if self.danger_nearby():
            return "surprised"
        if blink_ok and (self.ticks % 40) in (0, 1):
            return "blush"
        return default_mood

    def handle_key(self, key: str) -> None:
        pass

    def smart_move(self) -> None:
        pass

    def danger_nearby(self) -> bool:
        return False

    def step(self) -> None:
        self.ticks += 1

    def render(self) -> _PixelCanvas:
        return _PixelCanvas(self.w, self.h)


# ── 1. Cat The Rescuer (3D Pixel Platformer · CAT Hero vs Evil Mice) ──────────

class CatMarioGame(_BaseCatGame):
    game_id = "mario"

    def reset(self) -> None:
        super().reset()
        self.level = 1
        self._build_level()

    def _build_level(self) -> None:
        self.level_len = 160
        self.ground_y = self.h - 3
        self.px = 8.0
        self.py = float(self.ground_y - 1)
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1
        self.on_ground = True
        self.jump_buf = 0
        self.move_hold = 0
        self.move_dir = 0
        self.cam_x = 0
        self.coyote = 0

        g = self.ground_y
        self.blocks = [
            (20, g - 6, 8, False),
            (23, g - 6, 2, True),
            (36, g - 8, 10, False),
            (40, g - 8, 2, True),
            (54, g - 6, 8, False),
            (68, g - 7, 10, False),
            (72, g - 7, 2, True),
            (88, g - 6, 8, False),
            (104, g - 8, 10, False),
            (108, g - 8, 2, True),
            (122, g - 6, 8, False),
            (136, g - 8, 6, False),
        ]
        self.q_hit: set = set()
        self.coins: set = set()
        for cx in (22, 24, 26, 38, 40, 42, 44, 56, 58, 70, 72, 74, 90, 92, 106, 108, 110, 124, 126, 138):
            plat_y = next((by for bx, by, bw, _q in self.blocks if bx <= cx < bx + bw), g - 2)
            self.coins.add((cx, plat_y - 2))
        for cx in (14, 30, 48, 63, 83, 98, 116):
            self.coins.add((cx, g - 2))

        # Varied mouse & opponent squads! [x, y_feet, dir, min_x, max_x, variant]
        self.enemies = [
            [30.0, float(g - 1), -1, 18.0, 46.0, "grey"],
            [42.0, float(g - 9), -1, 36.0, 42.0, "gold"],
            [62.0, float(g - 1), 1, 50.0, 78.0, "armor"],
            [86.0, float(g - 1), -1, 74.0, 102.0, "yarn"],
            [110.0, float(g - 9), 1, 104.0, 110.0, "armor"],
            [128.0, float(g - 1), -1, 112.0, 144.0, "gold"],
        ]
        self.flag_x = 148
        self.banner_ticks = 14 if self.level > 1 else 0

    def handle_key(self, key: str) -> None:
        if key in ("left", "a"):
            self.move_dir = -1
            self.facing = -1
            self.move_hold = 6
            self.vx = -1.65
        elif key in ("right", "d"):
            self.move_dir = 1
            self.facing = 1
            self.move_hold = 6
            self.vx = 1.65
        elif key in ("space", "up", "w", "click"):
            self.jump_buf = 5

    def danger_nearby(self) -> bool:
        return any(
            0 < (en[0] - self.px) <= 14 or (0 < (self.px - en[0]) <= 10)
            for en in self.enemies
            if abs(en[1] - self.py) <= 2
        )

    def smart_move(self) -> None:
        self.move_dir = 1
        self.facing = 1
        self.move_hold = 3
        self.vx = 1.55
        if self.on_ground:
            mouse_ahead = any(
                0 <= (en[0] - (self.px + 4)) <= 9.5 and abs(en[1] - self.py) <= 2
                for en in self.enemies
            )
            q_above = any(
                bx <= self.px + 4 <= bx + bw and self.py - 8 <= by <= self.py - 4 and (bx, by) not in self.q_hit
                for bx, by, bw, is_q in self.blocks if is_q
            )
            if mouse_ahead or q_above:
                self.jump_buf = 4

    def _find_floor_under(self, x_left: int, x_right: int, old_y: float, new_y: float) -> Optional[float]:
        if new_y >= self.ground_y - 1:
            return float(self.ground_y - 1)
        for bx, by, bw, _q in self.blocks:
            if x_right >= bx and x_left < bx + bw:
                top_feet = float(by - 1)
                if old_y <= top_feet + 0.6 and new_y >= top_feet:
                    return top_feet
        return None

    def step(self) -> None:
        if self.game_over:
            return
        self.ticks += 1
        if self.banner_ticks > 0:
            self.banner_ticks -= 1

        if self.move_hold > 0:
            self.move_hold -= 1
            self.vx = self.move_dir * 1.55
        else:
            self.vx *= 0.62
            if abs(self.vx) < 0.12:
                self.vx = 0.0
        self.px = max(2.0, min(float(self.level_len - 8), self.px + self.vx))

        if self.on_ground:
            self.coyote = 3
        elif self.coyote > 0:
            self.coyote -= 1

        if self.jump_buf > 0:
            self.jump_buf -= 1
            if self.on_ground or self.coyote > 0:
                self.vy = -2.05
                self.on_ground = False
                self.coyote = 0
                self.jump_buf = 0

        old_y = self.py
        self.vy = min(1.8, self.vy + 0.28)
        new_y = self.py + self.vy
        ix = int(round(self.px))

        # Golden ? blocks bonk from underneath; brick ledges are smooth jump-through platforms
        if self.vy < 0:
            head_y = new_y - 2.0
            for bx, by, bw, is_q in self.blocks:
                if not is_q:
                    continue
                if (ix + 4 >= bx and ix + 1 <= bx + bw) and (old_y - 2.0 >= by) and head_y <= by:
                    self.vy = 0.25
                    new_y = float(by + 3)
                    if (bx, by) not in self.q_hit:
                        self.q_hit.add((bx, by))
                        self.score += 15
                    break

        floor_y = self._find_floor_under(ix, ix + 5, old_y, new_y) if self.vy >= 0 else None
        if floor_y is not None:
            self.py = floor_y
            self.vy = 0.0
            self.on_ground = True
        else:
            self.py = max(2.0, new_y)
            self.on_ground = False

        py_i = int(round(self.py))
        for cx, cy in list(self.coins):
            if ix - 1 <= cx <= ix + 6 and py_i - 3 <= cy <= py_i + 1:
                self.coins.discard((cx, cy))
                self.score += 10

        speed = 0.42 + 0.08 * min(self.level - 1, 4)
        alive = []
        for en in self.enemies:
            variant = en[5] if len(en) > 5 else "grey"
            v_mult = 1.35 if variant == "gold" else (1.15 if variant == "armor" else 1.0)
            en[0] += en[2] * speed * v_mult
            if en[0] <= en[3] or en[0] >= en[4]:
                en[2] *= -1
                en[0] = max(en[3], min(en[4], en[0]))
            ex = int(round(en[0]))
            ey = int(round(en[1]))
            horiz = (ix + 5 >= ex) and (ix + 1 <= ex + 5)
            vert = (py_i >= ey - 1) and (py_i - 2 <= ey)
            if horiz and vert:
                if self.vy > 0.05 and old_y <= ey - 0.35:
                    pts = 50 if variant == "gold" else (40 if variant == "armor" else 25)
                    self.score += pts
                    self.vy = -1.65
                    continue
                else:
                    self.game_over = True
                    return
            alive.append(en)
        self.enemies = alive

        if ix + 5 >= self.flag_x:
            self.score += 100
            self.level += 1
            self._build_level()
            return

        target_cam = max(0, min(self.level_len - self.w, ix - self.w // 3))
        self.cam_x = int(target_cam)

    def focus_cell(self) -> Tuple[int, int]:
        return (max(0, min(self.w - 1, int(round(self.px)) - self.cam_x)), int(round(self.py)))

    def render(self) -> _PixelCanvas:
        cv = _PixelCanvas(self.w, self.h, bg="#3b82f6")
        gy_px = self.ground_y * 2
        # Smooth sunlit sky gradient (NO harsh zebra stripes!)
        cv.vgrad("#1d4ed8", "#60a5fa", 0, gy_px // 2)
        cv.vgrad("#60a5fa", "#bae6fd", gy_px // 2, gy_px)
        # Warm glowing sun
        cv.rect(68, 4, 8, 5, "#fde68a")
        cv.rect(69, 3, 6, 7, "#fef08a")
        # Fluffy 3D shaded clouds
        for cx in (6, 30, 56, 86, 114, 140):
            sx = cx - (self.cam_x // 2) % 150
            _draw_cloud(cv, sx, 4 + (cx % 3))
        # Distant layered rolling hills (smooth parallax!)
        for hx in (0, 34, 70, 108, 144):
            sx = hx - (self.cam_x // 3) % 156
            _draw_hill(cv, sx, gy_px - 1, 24, 10, "#15803d", "#166534")
        for hx in (12, 48, 84, 122):
            sx = hx - (self.cam_x // 2) % 150
            _draw_hill(cv, sx, gy_px - 1, 18, 7, "#22c55e", "#15803d")

        # Grass top edge & 3D beveled terracotta soil
        cv.rect(0, gy_px, self.w, 1, "#86efac")
        cv.rect(0, gy_px + 1, self.w, 1, "#16a34a")
        cv.rect(0, gy_px + 2, self.w, 4, "#92400e")
        for bx in range(-(self.cam_x % 6), self.w, 6):
            cv.rect(bx, gy_px + 2, 5, 1, "#b45309")
            cv.rect(bx + 3, gy_px + 4, 5, 1, "#78350f")

        # 3D Beveled platforms & golden ? blocks
        for bx, by, bw, is_q in self.blocks:
            sx = bx - self.cam_x
            py = by * 2
            if is_q:
                used = (bx, by) in self.q_hit
                if used:
                    cv.rect(sx, py, bw, 2, "#64748b")
                    cv.rect(sx, py, bw, 1, "#94a3b8")
                else:
                    cv.rect(sx, py, bw, 2, "#eab308")
                    cv.rect(sx, py, bw, 1, "#fef08a")
                    cv.rect(sx + bw - 1, py + 1, 1, 1, "#a16207")
                    cv.label(sx, by, "?", "#713f12", bold=True)
            else:
                cv.rect(sx, py, bw, 2, "#b45309")
                cv.rect(sx, py, bw, 1, "#fb923c")
                cv.rect(sx, py + 1, bw, 1, "#7c2d12")
                for dx in range(1, bw, 2):
                    cv.pset(sx + dx, py + 1, "#431407")

        # Spinning 3D golden coins
        wide = (self.ticks // 3) % 2 == 0
        for cx, cy in self.coins:
            sx = cx - self.cam_x
            py = cy * 2
            if wide:
                cv.rect(sx, py, 2, 2, "#facc15")
                cv.pset(sx, py, "#fef9c3")
                cv.pset(sx + 1, py + 1, "#ca8a04")
            else:
                cv.rect(sx, py, 1, 2, "#fde047")

        # Flagpole & rescue banner
        fx = self.flag_x - self.cam_x
        cv.rect(fx, 6, 1, gy_px - 6, "#e2e8f0")
        cv.rect(fx - 1, 4, 3, 2, "#facc15")
        cv.rect(fx + 1, 6, 5, 3, "#dc2626")
        cv.rect(fx + 2, 7, 3, 1, "#fef08a")

        # 5 Distinct Opponent Variants (grey mouse, armored rat, golden mouse, rolling yarn!)
        for en in self.enemies:
            ex_f, ey_f, d = en[0], en[1], en[2]
            variant = en[5] if len(en) > 5 else "grey"
            sx = int(round(ex_f)) - self.cam_x
            feet_py = int(round(ey_f + 1)) * 2
            _draw_opponent(cv, sx - 2, feet_py, variant, flip_x=(d > 0), tick=self.ticks)

        # Authentic peach-apricot mascot hero in Cat The Rescuer (directional pose + tiny red cap!)
        px_s = int(round(self.px)) - self.cam_x
        py_feet_px = int(round(self.py + 1)) * 2
        bob = -1 if (self.on_ground and abs(self.vx) > 0.15 and (self.ticks // 2) % 2 == 0) else 0
        if self.on_ground:
            cv.rect(px_s - 2, py_feet_px, 10, 1, "#14532d")
        danger = self.danger_nearby()
        if self.mood_override:
            mpose = self.mood_override
        elif self.game_over:
            mpose = "dizzy"
        elif danger:
            mpose = "surprised"
        elif self.banner_ticks > 0:
            mpose = "laugh"
        elif not self.on_ground:
            mpose = "up_right" if self.facing >= 0 else "up_left"
        else:
            mpose = "right" if self.facing >= 0 else "left"
        cv.kitty(px_s + 3, py_feet_px + bob, mpose, cap=True)
        if danger and int(round(self.py)) - 6 >= 0:
            cv.label(px_s + 2, max(1, int(round(self.py)) - 6), "!", "#fef08a", pill_bg="#dc2626")

        cv.label(2, 0, f" WORLD 1-{self.level} ", "#fde047", pill_bg="#0f172a")
        cv.label(self.w - 17, 0, f" FLAG {max(0, self.flag_x - int(self.px)):3d}m ", "#7dd3fc", pill_bg="#0f172a")
        if self.banner_ticks > 0:
            cv.label(self.w // 2 - 6, 4, f" LEVEL {self.level}! ", "#0f172a", pill_bg="#fde047")
        return cv


# ── 2. Cat-Tail (Walls WRAP Safely · Die ONLY When Biting Own Tail!) ──────────

class CatSnakeGame(_BaseCatGame):
    game_id = "snake"

    def reset(self) -> None:
        super().reset()
        cy = self.h // 2
        cx = self.w // 2
        self.body: List[Tuple[int, int]] = [(cx - i, cy) for i in range(7)]
        self.dir = (1, 0)
        self.next_dir = (1, 0)
        self._dir_queue: List[Tuple[int, int]] = []
        self.move_accum = 0
        self.mice_eaten = 0
        self.mice: List[List[Any]] = []
        self._spawn_mouse()
        self._spawn_mouse()

    def _wrap(self, x: int, y: int) -> Tuple[int, int]:
        w_min, w_max = 1, self.w - 2
        h_min, h_max = 1, self.h - 2
        if x < w_min:
            x = w_max
        elif x > w_max:
            x = w_min
        if y < h_min:
            y = h_max
        elif y > h_max:
            y = h_min
        return x, y

    def _spawn_mouse(self) -> None:
        occupied = set(self.body) | {(int(m[0]), int(m[1])) for m in self.mice}
        for _ in range(150):
            mx = random.randint(4, self.w - 7)
            my = random.randint(2, self.h - 3)
            if (mx, my) not in occupied:
                variant = "gold" if random.random() < 0.28 else "grey"
                self.mice.append([mx, my, random.randint(4, 9) if variant == "gold" else random.randint(6, 12), variant])
                return

    def handle_key(self, key: str) -> None:
        mapping = {
            "up": (0, -1), "w": (0, -1),
            "down": (0, 1), "s": (0, 1),
            "left": (-1, 0), "a": (-1, 0),
            "right": (1, 0), "d": (1, 0),
        }
        nd = mapping.get(key)
        if not nd:
            return
        ref = self._dir_queue[-1] if self._dir_queue else self.dir
        if (nd[0] + ref[0] != 0 or nd[1] + ref[1] != 0) and nd != ref:
            if len(self._dir_queue) < 2:
                self._dir_queue.append(nd)
            else:
                self._dir_queue[-1] = nd
            self.next_dir = self._dir_queue[0]

    def _is_tail_blocked(self, x: int, y: int, body_set: set) -> bool:
        """ONLY own tail blocks movement — walls wrap smoothly!"""
        return (x, y) in body_set

    def _toroidal_dist(self, ax: int, ay: int, bx: int, by: int) -> int:
        dx = abs(ax - bx)
        dy = abs(ay - by)
        dx = min(dx, (self.w - 2) - dx)
        dy = min(dy, (self.h - 2) - dy)
        return dx + dy

    def danger_nearby(self) -> bool:
        """Danger ONLY when about to bite own tail (walls are safe wrap portals!)."""
        hx, hy = self.body[0]
        body_set = set(self.body[:-1])
        nx, ny = self._wrap(hx + self.dir[0], hy + self.dir[1])
        return self._is_tail_blocked(nx, ny, body_set)

    def smart_move(self) -> None:
        hx, hy = self.body[0]
        body_set = set(self.body[:-1])
        dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        legal = [
            d for d in dirs
            if (d[0] + self.dir[0] != 0 or d[1] + self.dir[1] != 0)
            and not self._is_tail_blocked(*self._wrap(hx + d[0], hy + d[1]), body_set)
        ]
        if not legal:
            return
        targets = {(int(m[0]), int(m[1])) for m in self.mice}
        q = deque()
        seen = {(hx, hy)}
        for d in legal:
            pos = self._wrap(hx + d[0], hy + d[1])
            seen.add(pos)
            q.append((pos, d, 1))
        chosen = None
        while q:
            (cx, cy), first_d, dist = q.popleft()
            if any(self._toroidal_dist(cx, cy, tx, ty) <= 2 for tx, ty in targets):
                chosen = first_d
                break
            if dist >= 44:
                continue
            for d in dirs:
                np = self._wrap(cx + d[0], cy + d[1])
                if np not in seen and not self._is_tail_blocked(np[0], np[1], body_set):
                    seen.add(np)
                    q.append((np, first_d, dist + 1))
        if chosen is not None:
            self.next_dir = chosen
            return

        def _space(start: Tuple[int, int]) -> int:
            sq = deque([start])
            vis = {start}
            while sq and len(vis) < 36:
                px, py = sq.popleft()
                for d in dirs:
                    np = self._wrap(px + d[0], py + d[1])
                    if np not in vis and not self._is_tail_blocked(np[0], np[1], body_set):
                        vis.add(np)
                        sq.append(np)
            return len(vis)

        self.next_dir = max(legal, key=lambda d: _space(self._wrap(hx + d[0], hy + d[1])))

    def step(self) -> None:
        if self.game_over:
            return
        self.ticks += 1
        self.move_accum += 1
        pending = self._dir_queue[0] if self._dir_queue else self.next_dir
        stride = 2 if pending[1] != 0 else 1
        if self.move_accum < stride:
            return
        self.move_accum = 0

        if self._dir_queue:
            self.dir = self._dir_queue.pop(0)
            self.next_dir = self._dir_queue[0] if self._dir_queue else self.dir
        else:
            self.dir = self.next_dir
        hx, hy = self.body[0]
        # Smooth toroidal wall wrap — touching walls NEVER causes Game Over!
        nx, ny = self._wrap(hx + self.dir[0], hy + self.dir[1])
        # ONLY touching own striped cat tail ends the game!
        if (nx, ny) in self.body[:-1]:
            self.game_over = True
            return

        for m in self.mice:
            m[2] -= 1
            if m[2] <= 0:
                m[2] = random.randint(5, 10)
                dx, dy = random.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
                tx, ty = self._wrap(m[0] + dx, m[1] + dy)
                if (tx, ty) not in self.body:
                    m[0], m[1] = tx, ty

        self.body.insert(0, (nx, ny))
        ate = False
        keep_mice = []
        for m in self.mice:
            if self._toroidal_dist(nx, ny, m[0], m[1]) <= 2 and not ate:
                ate = True
                self.mice_eaten += 1
                var = m[3] if len(m) > 3 else "grey"
                self.score += 30 if var == "gold" else 10
                self.body.append(self.body[-1])
                if var == "gold":
                    self.body.append(self.body[-1])
            else:
                keep_mice.append(m)
        self.mice = keep_mice
        if ate:
            self._spawn_mouse()
        else:
            self.body.pop()

    def focus_cell(self) -> Tuple[int, int]:
        return self.body[0]

    def render(self) -> _PixelCanvas:
        cv = _PixelCanvas(self.w, self.h, bg="#042f2e")
        # Subtle lush retro garden checkerboard (no harsh lines!)
        for ry in range(self.h):
            for rx in range(self.w):
                alt = (rx // 2 + ry) % 2 == 0
                c = "#063b38" if alt else "#053330"
                cv.px[ry * 2][rx] = c
                cv.px[ry * 2 + 1][rx] = c

        # Soft dotted cyan wrap-portal perimeter (visual cue: walls wrap safely!)
        for x in range(0, self.w, 2):
            cv.pset(x, 0, "#2dd4bf")
            cv.pset(x, cv.ph - 1, "#2dd4bf")
        for y in range(0, cv.ph, 2):
            cv.pset(0, y, "#2dd4bf")
            cv.pset(self.w - 1, y, "#2dd4bf")

        # Grey (+10) & Golden Speed Mice (+30)!
        for m in self.mice:
            mx, my = m[0], m[1]
            var = m[3] if len(m) > 3 else "grey"
            _draw_opponent(cv, mx - 4, my * 2 + 3, var, tick=self.ticks)

        # Seamless continuous 3D-shaded mascot peach-apricot/cream CAT tail (zero gaps!)
        last = len(self.body) - 1
        for i in range(last, 0, -1):
            bx, by = self.body[i]
            px, py = bx, by * 2
            c_top = "#f5a962" if i % 3 == 0 else ("#ffdfb8" if i % 3 == 1 else "#fff6eb")
            c_bot = "#d98245" if i % 3 == 0 else ("#e8904a" if i % 3 == 1 else "#f5a962")
            nbx, nby = self.body[i - 1]
            if abs(bx - nbx) <= 1 and abs(by - nby) <= 1:
                mx = (bx + nbx) // 2
                my = by * 2 + (nby - by)
                cv.rect(mx, my, 2, 2, c_bot)
                cv.rect(mx, my, 2, 1, c_top)
            if i == last:
                cv.rect(px, py, 2, 2, "#fff6eb")
                cv.pset(px, py, "#ffdfb8")
            else:
                cv.rect(px, py, 2, 2, c_bot)
                cv.rect(px, py, 2, 1, c_top)

        # Authentic 4-way directional mini mascot CAT head (8×8 = 4 rows!)
        hx, hy = self.body[0]
        danger = self.danger_nearby()
        if self.mood_override:
            mpose = self.mood_override
        elif self.game_over:
            mpose = "dizzy"
        elif danger:
            mpose = "surprised"
        elif self.dir == (-1, 0):
            mpose = "left"
        elif self.dir == (0, -1):
            mpose = "up"
        elif self.dir == (0, 1):
            mpose = "down"
        else:
            mpose = "right"
        cv.kitty(
            max(4, min(self.w - 4, hx)),
            max(8, min(cv.ph - 1, hy * 2 + 4)),
            mpose,
            use_mini=True,
        )
        if danger and hy > 3:
            cv.label(max(1, hx), max(0, hy - 3), "!", "#fef08a", pill_bg="#dc2626")

        cv.label(2, 0, f" TAIL {len(self.body):2d} · MICE {self.mice_eaten:2d} · WALLS WRAP ", "#5eead4", pill_bg="#042f2e")
        return cv


# ── 3. Cat Rush (Synthwave 3D Horizon Runner · Enemies = Racing Pixel Mice) ───

class CatRushGame(_BaseCatGame):
    game_id = "rush"

    def reset(self) -> None:
        super().reset()
        self.lane = 1
        self.lane_ys = (5, 11, 16)
        self.items: List[List[Any]] = []
        self.combo = 1
        self.spawn_cd = 6

    def handle_key(self, key: str) -> None:
        if key in ("up", "w", "left", "a"):
            self.lane = max(0, self.lane - 1)
        elif key in ("down", "s", "right", "d"):
            self.lane = min(2, self.lane + 1)
        elif key in ("space", "click"):
            self.lane = (self.lane + 1) % 3

    def danger_nearby(self) -> bool:
        return any(it[2] == "mouse" and it[1] == self.lane and 0 < (it[0] - 10) <= 22 for it in self.items)

    def smart_move(self) -> None:
        best_lane = self.lane
        best_score = -1e9
        for ln in (0, 1, 2):
            val = 0.25 if ln == self.lane else 0.0
            for it in self.items:
                ix_f, iln, kind = it[0], it[1], it[2]
                if iln != ln:
                    continue
                dist = ix_f - 10.0
                if -4.0 <= dist <= 40.0:
                    if kind == "mouse":
                        val -= 100.0 / max(2.0, dist + 6.0)
                    else:
                        val += 18.0 / max(4.0, dist + 6.0)
            if val > best_score:
                best_score = val
                best_lane = ln
        if best_lane < self.lane:
            self.lane -= 1
        elif best_lane > self.lane:
            self.lane += 1

    def step(self) -> None:
        if self.game_over:
            return
        self.ticks += 1
        speed = 1.6 + min(1.8, self.score / 280.0)
        self.spawn_cd -= 1
        if self.spawn_cd <= 0:
            # Never spawn an impossible 3-lane wall — keep >=1 lane open within 18 cols!
            blocked_lanes = {
                it[1] for it in self.items
                if it[2] == "mouse" and it[0] >= self.w - 25
            }
            open_lanes = [l for l in (0, 1, 2) if l not in blocked_lanes]
            ln = random.choice(open_lanes) if open_lanes else random.randint(0, 2)
            if random.random() < 0.38 or len(blocked_lanes) >= 2:
                self.items.append([float(self.w - 7), ln, "star", "star"])
            else:
                var = random.choice(("grey", "armor", "gold", "yarn"))
                self.items.append([float(self.w - 7), ln, "mouse", var])
            self.spawn_cd = max(6, 12 - int(self.score // 100))

        cat_x = 10
        nxt = []
        for it in self.items:
            it[0] -= speed
            ix = int(round(it[0]))
            if it[1] == self.lane and cat_x + 5 >= ix and cat_x <= ix + 4:
                if it[2] == "star":
                    self.score += 10 * self.combo
                    self.combo = min(5, self.combo + 1)
                    self.star_flash = 4
                    continue
                else:
                    self.game_over = True
                    return
            if ix >= -6:
                nxt.append(it)
            elif it[2] == "mouse":
                self.score += 3
        self.items = nxt
        if getattr(self, "star_flash", 0) > 0:
            self.star_flash -= 1

    def focus_cell(self) -> Tuple[int, int]:
        return (14, self.lane_ys[self.lane])

    def render(self) -> _PixelCanvas:
        cv = _PixelCanvas(self.w, self.h, bg="#140926")
        # Synthwave horizon sky + glowing retro sun
        cv.vgrad("#090418", "#581c87", 0, 8)
        cv.rect(62, 1, 14, 7, "#fb7185")
        cv.rect(64, 0, 10, 8, "#fbbf24")
        cv.rect(62, 4, 14, 1, "#581c87")
        cv.rect(62, 6, 14, 1, "#4c1d95")
        # Neon asphalt highway gradient + 3D perspective road shoulders & chevrons!
        cv.vgrad("#1e1038", "#0f0722", 8, cv.ph)
        cv.rect(0, 8, self.w, 1, "#e879f9")
        cv.rect(0, 9, self.w, 1, "#701a75")
        cv.rect(0, cv.ph - 2, self.w, 1, "#0891b2")
        cv.rect(0, cv.ph - 1, self.w, 1, "#22d3ee")
        # Animated neon lane dashes + subtle speed chevrons
        for div_py in (18, 29):
            for x in range(self.w):
                if (x + self.ticks * 2) % 10 < 5:
                    cv.pset(x, div_py, "#c084fc")
                    cv.pset(x, div_py + 1, "#7e22ce")
        if getattr(self, "star_flash", 0) > 0:
            for y_s in (11, 21, 32):
                cv.rect(0, y_s, self.w, 1, "#3b0764")

        # Items: 3D glowing stars & 4 opponent variants!
        for it in self.items:
            ix_f, ln, kind = it[0], it[1], it[2]
            var = it[3] if len(it) > 3 else "grey"
            x = int(round(ix_f))
            py_base = self.lane_ys[ln] * 2
            if kind == "star":
                cv.pset(x + 2, py_base - 4, "#fef9c3")
                cv.rect(x + 1, py_base - 3, 3, 2, "#facc15")
                cv.pset(x, py_base - 2, "#eab308")
                cv.pset(x + 4, py_base - 2, "#eab308")
                cv.pset(x + 2, py_base - 1, "#fde047")
            else:
                _draw_opponent(cv, x, py_base + 1, var, tick=self.ticks)

        # Authentic right-facing peach-apricot mascot racing with billowing cyan scarf!
        cy_py = self.lane_ys[self.lane] * 2
        danger = self.danger_nearby()
        bob = -1 if (self.ticks // 2) % 2 == 0 else 0
        for k in range(3):
            col = "#22d3ee" if (k + self.ticks) % 2 == 0 else "#e879f9"
            cv.rect(1 + k * 2, cy_py - 4 + (k % 2), 2, 1, col)
        mpose = (
            self.mood_override if self.mood_override
            else ("dizzy" if self.game_over else ("surprised" if danger else ("stars" if self.combo >= 3 else "right")))
        )
        cv.kitty(14, cy_py + 2 + bob, mpose, scarf=True)
        if danger and self.lane_ys[self.lane] - 6 >= 0:
            cv.label(14, max(1, self.lane_ys[self.lane] - 6), "!", "#fef08a", pill_bg="#dc2626")

        cv.label(2, 0, f" COMBO x{self.combo} · LANE {self.lane + 1} ", "#67e8f9", pill_bg="#241046")
        return cv


# ── 4. Flying Cat (Winged 3D Pixel CAT · Shaded Pipes + Ninja Mice) ───────────

class FlappyCatGame(_BaseCatGame):
    game_id = "flappy"

    def reset(self) -> None:
        super().reset()
        self.cy = float(self.h // 2)
        self.vy = 0.0
        self.pipes: List[List[Any]] = []
        self.gap_coins: List[List[Any]] = []  # [x, y, collected]
        self._last_gap_top = 5
        self.spawn_cd = 10

    def handle_key(self, key: str) -> None:
        if key in ("space", "up", "w", "click"):
            self.vy = -1.38

    def danger_nearby(self) -> bool:
        if self.cy <= 2.5 or self.cy >= self.h - 4.0:
            return True
        for p in self.pipes:
            if -2 <= (p[0] - 16) <= 14:
                if self.cy <= p[1] + 1 or self.cy >= p[1] + p[2] - (2 if p[4] else 1):
                    return True
        return False

    def smart_move(self) -> None:
        target_y = self.h * 0.50
        upcoming = [p for p in self.pipes if p[0] + 6 >= 16]
        min_safe_y = 4.2
        if upcoming:
            nxt = min(upcoming, key=lambda p: p[0])
            gap_top, gap_h, has_m = nxt[1], nxt[2], nxt[4]
            target_y = gap_top + gap_h * (0.48 if has_m else 0.58)
            min_safe_y = gap_top + 2.8
        if self.cy > min_safe_y and ((self.vy >= 0.0 and self.cy >= target_y + 0.3) or self.cy >= self.h - 4.0):
            self.vy = -1.45

    def step(self) -> None:
        if self.game_over:
            return
        self.ticks += 1
        self.vy = min(1.30, self.vy + 0.22)
        self.cy += self.vy
        if self.cy < 1 or self.cy >= self.h - 2:
            self.game_over = True
            return

        self.spawn_cd -= 1
        if self.spawn_cd <= 0:
            gap_h = 7
            # Clamp consecutive gap jump within ±4 rows so flights are always fair & rhythmic!
            lo = max(2, self._last_gap_top - 4)
            hi = min(self.h - gap_h - 3, self._last_gap_top + 4)
            gap_top = random.randint(lo, max(lo, hi))
            self._last_gap_top = gap_top
            mvar = random.choice(("grey", "armor", "gold")) if self.score >= 20 else ""
            self.pipes.append([float(self.w - 6), gap_top, gap_h, False, mvar])
            self.gap_coins.append([float(self.w - 3), gap_top + gap_h // 2, False])
            self.spawn_cd = 25

        # Collect golden bonus coins floating in the center of pipe gaps!
        nxt_coins = []
        for gc in self.gap_coins:
            gc[0] -= 1.15
            if not gc[2] and abs(gc[0] - 18) <= 3 and abs(gc[1] - self.cy) <= 2:
                gc[2] = True
                self.score += 5
            if not gc[2] and gc[0] >= -2:
                nxt_coins.append(gc)
        self.gap_coins = nxt_coins

        cat_x = 16
        cat_top = int(round(self.cy)) - 1
        cat_bot = int(round(self.cy))
        nxt = []
        for p in self.pipes:
            p[0] -= 1.15
            px = int(round(p[0]))
            # Fair forgiving hitbox matching visible mascot core
            if cat_x + 4 >= px and cat_x <= px + 5:
                if cat_top < p[1] or cat_bot >= p[1] + p[2]:
                    self.game_over = True
                    return
            if p[4]:
                my = p[1] + p[2] - 1
                mx = px
                if (cat_x + 4 >= mx and cat_x <= mx + 5) and (cat_bot >= my and cat_top <= my):
                    self.game_over = True
                    return
            if not p[3] and px + 5 < cat_x:
                p[3] = True
                self.score += 10
            if px + 6 >= 0:
                nxt.append(p)
        self.pipes = nxt

    def focus_cell(self) -> Tuple[int, int]:
        return (18, max(3, min(self.h - 3, int(round(self.cy)))))

    def render(self) -> _PixelCanvas:
        cv = _PixelCanvas(self.w, self.h, bg="#0ea5e9")
        ground_py = (self.h - 2) * 2
        cv.vgrad("#0369a1", "#7dd3fc", 0, ground_py)
        for cx in (10, 38, 66):
            _draw_cloud(cv, (cx - self.ticks // 4) % self.w, 5 + (cx % 3))
        for hx in (0, 28, 56):
            _draw_hill(cv, (hx - self.ticks // 5) % (self.w + 16) - 8, ground_py - 1, 22, 6, "#0284c7", "#0369a1")

        # Shaded 3D emerald pipes (specular highlight + dark shadow + lips!)
        for px_f, gap_top, gap_h, _sc, has_m in self.pipes:
            px = int(round(px_f))
            gt_py = gap_top * 2
            gb_py = (gap_top + gap_h) * 2
            for py_a, py_b in ((0, gt_py), (gb_py, ground_py)):
                cv.rect(px, py_a, 6, max(0, py_b - py_a), "#16a34a")
                cv.rect(px, py_a, 1, max(0, py_b - py_a), "#86efac")
                cv.rect(px + 5, py_a, 1, max(0, py_b - py_a), "#14532d")
            if gt_py >= 2:
                cv.rect(px - 1, gt_py - 2, 8, 2, "#22c55e")
                cv.rect(px - 1, gt_py - 2, 2, 2, "#bbf7d0")
                cv.rect(px + 6, gt_py - 2, 1, 2, "#14532d")
            if gb_py + 2 <= ground_py:
                cv.rect(px - 1, gb_py, 8, 2, "#22c55e")
                cv.rect(px - 1, gb_py, 2, 2, "#bbf7d0")
                cv.rect(px + 6, gb_py, 1, 2, "#14532d")
            if has_m:
                mvar = has_m if isinstance(has_m, str) else "grey"
                _draw_opponent(cv, px - 2, gb_py, mvar, tick=self.ticks)

        # Golden spinning coins centered inside pipe gaps (+5 bonus!)
        wide = (self.ticks // 3) % 2 == 0
        for gx, gy, collected in getattr(self, "gap_coins", []):
            if collected:
                continue
            sx = int(round(gx))
            sy = int(round(gy)) * 2
            if wide:
                cv.rect(sx, sy, 2, 2, "#facc15")
                cv.pset(sx, sy, "#fef9c3")
            else:
                cv.rect(sx, sy, 1, 2, "#fde047")

        # Ground strip
        cv.rect(0, ground_py, self.w, 1, "#86efac")
        cv.rect(0, ground_py + 1, self.w, 1, "#16a34a")
        cv.rect(0, ground_py + 2, self.w, 2, "#78350f")

        # Authentic Flying Cat mascot looking UP / RIGHT / DOWN with layered white angel wings!
        cy_py = max(12, min(ground_py, int(round(self.cy * 2)) + 4))
        danger = self.danger_nearby()
        if self.mood_override:
            mpose = self.mood_override
        elif self.game_over:
            mpose = "dizzy"
        elif danger:
            mpose = "surprised"
        elif self.vy < -0.35:
            mpose = "up_right"
        elif self.vy > 0.35:
            mpose = "down_right"
        else:
            mpose = "right"
        cv.kitty(
            18,
            cy_py,
            mpose,
            wings=True,
            wing_up=(self.vy < -0.35),
            wing_mid=(-0.35 <= self.vy <= 0.35),
        )
        if danger and int(round(self.cy)) - 5 >= 0:
            cv.label(18, max(0, int(round(self.cy)) - 5), "!", "#fef08a", pill_bg="#dc2626")
        return cv


# ── 5. Cat Runner (Day/Sunset/Midnight 3D Pixel Parallax Runner) ──────────────

class CatDinoGame(_BaseCatGame):
    game_id = "dino"

    def reset(self) -> None:
        super().reset()
        self.ground_y = self.h - 3
        self.cy = float(self.ground_y)
        self.vy = 0.0
        self.on_ground = True
        self.duck_ticks = 0
        self.jump_buf = 0
        self.obstacles: List[List[Any]] = []
        self.spawn_cd = 12

    def handle_key(self, key: str) -> None:
        if key in ("space", "up", "w", "click"):
            self.jump_buf = 4
            if self.on_ground:
                self.vy = -2.15
                self.on_ground = False
                self.duck_ticks = 0
                self.jump_buf = 0
        elif key in ("down", "s"):
            self.duck_ticks = 9
            self.jump_buf = 0
            if not self.on_ground:
                self.vy = 1.65

    def danger_nearby(self) -> bool:
        return any(0 < (ob[0] - 12) <= 22 for ob in self.obstacles)

    def smart_move(self) -> None:
        ahead = [ob for ob in self.obstacles if 10 <= ob[0] <= 30]
        if not ahead:
            return
        nxt = min(ahead, key=lambda o: o[0])
        if nxt[1] == "batmouse":
            self.duck_ticks = 9
            if not self.on_ground:
                self.vy = 1.65
        elif self.on_ground:
            self.vy = -2.15
            self.on_ground = False
            self.duck_ticks = 0

    def step(self) -> None:
        if self.game_over:
            return
        self.ticks += 1
        self.score += 1
        if self.duck_ticks > 0:
            self.duck_ticks -= 1

        self.vy = min(1.85, self.vy + 0.30)
        self.cy += self.vy
        if self.cy >= self.ground_y:
            self.cy = float(self.ground_y)
            self.vy = 0.0
            self.on_ground = True
            if self.jump_buf > 0:
                self.vy = -2.15
                self.on_ground = False
                self.duck_ticks = 0
                self.jump_buf = 0
        elif self.jump_buf > 0:
            self.jump_buf -= 1

        speed = 1.55 + min(1.8, self.score / 350.0)
        self.spawn_cd -= 1
        if self.spawn_cd <= 0:
            if self.score > 90 and random.random() < 0.36:
                self.obstacles.append([float(self.w - 8), "batmouse", self.ground_y - 2])
            else:
                var = random.choice(("mouse", "armor", "gold", "yarn"))
                self.obstacles.append([float(self.w - 7), var, self.ground_y])
            self.spawn_cd = max(12, 24 - int(self.score // 100))

        cat_x = 12
        cat_top = int(round(self.cy)) if self.duck_ticks > 0 else int(round(self.cy)) - 2
        cat_bot = int(round(self.cy))
        nxt = []
        for ob in self.obstacles:
            ob[0] -= speed
            ox = int(round(ob[0]))
            oy = int(ob[2])
            if (cat_x + 6 >= ox and cat_x + 1 <= ox + 6) and (cat_top <= oy <= cat_bot):
                self.game_over = True
                return
            if ox >= -8:
                nxt.append(ob)
        self.obstacles = nxt

    def focus_cell(self) -> Tuple[int, int]:
        return (15, int(round(self.cy)))

    def render(self) -> _PixelCanvas:
        phase = (self.score // 160) % 3
        if phase == 0:
            sky_a, sky_b, hill_a, hill_b = "#60a5fa", "#fef3c7", "#d97706", "#b45309"
            g_top, g_bot, orb = "#f59e0b", "#78350f", "#fde047"
            cloud_hi, cloud_sh = "#ffffff", "#e2e8f0"
            badge_fg, badge_bg = "#1c1917", "#fbbf24"
            phase_name = "DAY"
        elif phase == 1:
            sky_a, sky_b, hill_a, hill_b = "#4c1d95", "#fb7185", "#9f1239", "#701a75"
            g_top, g_bot, orb = "#ea580c", "#431407", "#fde047"
            cloud_hi, cloud_sh = "#fecdd3", "#be123c"
            badge_fg, badge_bg = "#ffffff", "#be123c"
            phase_name = "SUNSET"
        else:
            sky_a, sky_b, hill_a, hill_b = "#020617", "#1e1b4b", "#1e293b", "#0f172a"
            g_top, g_bot, orb = "#38bdf8", "#0f172a", "#fef9c3"
            cloud_hi, cloud_sh = "#475569", "#334155"
            badge_fg, badge_bg = "#0f172a", "#38bdf8"
            phase_name = "NIGHT"

        cv = _PixelCanvas(self.w, self.h, bg=sky_a)
        gy_px = (self.ground_y + 1) * 2
        cv.vgrad(sky_a, sky_b, 0, gy_px)

        # Sun / Moon & Stars
        cv.rect(68, 3, 6, 5, orb)
        if phase == 2:
            cv.rect(70, 3, 4, 4, sky_a)  # crescent moon
            for sx, sy in ((8, 3), (20, 6), (34, 2), (48, 7), (58, 4), (78, 6)):
                cv.pset((sx - self.ticks // 5) % self.w, sy, "#fef08a")
        else:
            for cx in (10, 38, 62):
                _draw_cloud(cv, (cx - self.ticks // 4) % self.w, 5 + (cx % 2), cloud_hi, cloud_sh)

        # Parallax dunes & mesas
        for hx in (0, 30, 60, 90):
            sx = (hx - self.ticks // 3) % (self.w + 24) - 12
            _draw_hill(cv, sx, gy_px - 1, 26, 8, hill_a, hill_b)

        # Crisp ground line + scrolling desert pebbles
        cv.rect(0, gy_px, self.w, 1, g_top)
        cv.rect(0, gy_px + 1, self.w, cv.ph - gy_px - 1, g_bot)
        for x in range(self.w):
            if (x + self.ticks * 2) % 11 == 0:
                cv.pset(x, gy_px + 2, g_top)
            elif (x + self.ticks * 2) % 17 == 3:
                cv.pset(x, gy_px + 3, "#fef3c7" if phase == 0 else g_top)

        # 5 Distinct Opponent Variants (grey mouse, armored rat, golden mouse, yarn bot, bat-mouse!)
        for ox_f, kind, oy in self.obstacles:
            ox = int(round(ox_f))
            if kind == "batmouse":
                _draw_opponent(cv, ox - 2, oy * 2 + 4, "batmouse", tick=self.ticks)
            else:
                _draw_opponent(cv, ox - 2, (oy + 1) * 2, kind, tick=self.ticks)

        # Authentic peach-apricot mascot running / leaping / ducking across parallax dunes!
        cy_feet_px = int(round((self.cy + 1) * 2))
        danger = self.danger_nearby()
        hop = -1 if (self.on_ground and self.duck_ticks == 0 and (self.ticks // 2) % 2 == 0) else 0
        if self.on_ground:
            cv.rect(9, cy_feet_px, 12, 1, "#451a03" if phase == 0 else "#020617")
        if self.mood_override:
            mpose = self.mood_override
        elif self.game_over:
            mpose = "dizzy"
        elif danger:
            mpose = "surprised"
        elif self.duck_ticks > 0:
            mpose = "down_right"
        elif not self.on_ground:
            mpose = "up_right"
        else:
            mpose = "right"
        cv.kitty(15, cy_feet_px + hop, mpose, squish_y=(self.duck_ticks > 0))
        if danger and int(round(self.cy)) - 6 >= 0:
            cv.label(14, max(1, int(round(self.cy)) - 6), "!", "#fef08a", pill_bg="#dc2626")

        cv.label(2, 0, f" {phase_name} · {self.score:04d}m ", badge_fg, pill_bg=badge_bg)
        return cv


_GAME_CLASSES = {
    "mario": CatMarioGame,
    "snake": CatSnakeGame,
    "rush": CatRushGame,
    "flappy": FlappyCatGame,
    "dino": CatDinoGame,
}


def create_game(game_id: str) -> _BaseCatGame:
    gid = resolve_game_id(game_id)
    cls = _GAME_CLASSES.get(gid, CatMarioGame)
    return cls(width=GAME_W, height=GAME_H)


if TEXTUAL_OK:

    class _CompactPill(Static):
        """Sleek 1-row clickable pill (zero bulky 3-row Button chrome, never steals focus)."""

        can_focus = False

        def __init__(self, label: str, action: str, pill_id: str = "", **kwargs):
            super().__init__(label, id=pill_id or None, **kwargs)
            self._action = action

        def on_click(self, event) -> None:
            event.stop()
            panel = self.parent
            while panel is not None and not isinstance(panel, CATMiniGamePanel):
                panel = panel.parent
            if panel is not None:
                panel.handle_pill(self._action)

    class CATMiniGamePanel(Vertical):
        """Compact, game-themed 3D pixel-art retro CAT vs MOUSE arcade (NO bulky controller!)."""

        can_focus = True

        BINDINGS = [
            Binding("left", "game_key('left')", "Left", show=False, priority=True),
            Binding("right", "game_key('right')", "Right", show=False, priority=True),
            Binding("up", "game_key('up')", "Up", show=False, priority=True),
            Binding("down", "game_key('down')", "Down", show=False, priority=True),
            Binding("w", "game_key('w')", "Up", show=False, priority=True),
            Binding("a", "game_key('a')", "Left", show=False, priority=True),
            Binding("s", "game_key('s')", "Down", show=False, priority=True),
            Binding("d", "game_key('d')", "Right", show=False, priority=True),
            Binding("space", "game_key('space')", "Action", show=False, priority=True),
            Binding("enter", "game_key('space')", "Action", show=False, priority=True),
            Binding("r", "restart_game", "Restart", show=False, priority=True),
            Binding("p", "toggle_autopilot", "AI Pilot", show=False, priority=True),
            Binding("1", "switch_to('mario')", "Cat The Rescuer", show=False, priority=True),
            Binding("2", "switch_to('snake')", "Cat-Tail", show=False, priority=True),
            Binding("3", "switch_to('rush')", "Cat Rush", show=False, priority=True),
            Binding("4", "switch_to('flappy')", "Flying Cat", show=False, priority=True),
            Binding("5", "switch_to('dino')", "Cat Runner", show=False, priority=True),
            Binding("escape", "close_arcade", "Close", show=False, priority=True),
        ]

        DEFAULT_CSS = """
        CATMiniGamePanel {
            width: 100%;
            min-width: 28;
            max-width: 100%;
            height: auto;
            margin: 0 0 1 0;
            padding: 0;
            background: #0b1930;
            border: tall #f59e0b;
        }
        #mg-tabs {
            height: 1;
            min-height: 1;
            max-height: 1;
            width: 100%;
            layout: horizontal;
            padding: 0;
            background: #112a52;
            overflow: hidden;
        }
        #mg-tabs > _CompactPill {
            width: auto;
            height: 1;
            padding: 0 1;
            margin: 0;
            color: #bfdbfe;
            background: transparent;
            text-style: bold;
        }
        #mg-tab-spacer {
            width: 1fr;
            height: 1;
        }
        #mg-tabs > _CompactPill.mg-active {
            background: #dc2626;
            color: #fef08a;
        }
        #mg-tabs > _CompactPill.mg-ai-on {
            background: #16a34a;
            color: #ffffff;
        }
        #mg-tabs > _CompactPill#mg-tab-close {
            color: #fecaca;
            background: #7f1d1d;
        }
        #mg-hud {
            height: 1;
            width: 100%;
            color: #fde68a;
            background: #0f2242;
            text-style: bold;
            content-align: center middle;
            overflow: hidden;
        }
        #mg-canvas {
            width: 100%;
            height: auto;
            min-height: 8;
            padding: 0;
            content-align: center middle;
            background: #0b1930;
        }
        #mg-banner {
            height: auto;
            width: 100%;
            text-align: center;
        }
        #mg-win-actions {
            height: 1;
            width: 100%;
            layout: horizontal;
            align: center middle;
            display: none;
        }
        #mg-win-actions.show {
            display: block;
        }
        #mg-win-actions > _CompactPill {
            width: auto;
            height: 1;
            padding: 0 2;
            margin: 0 1;
            background: #1e293b;
            color: #fde047;
            text-style: bold;
        }
        #mg-hint {
            height: 1;
            width: 100%;
            color: #93c5fd;
            background: #0f2242;
            content-align: center middle;
            overflow: hidden;
        }
        """

        _SHORT_LABELS = {
            "mario": "1 Rescuer",
            "snake": "2 Tail",
            "rush": "3 Rush",
            "flappy": "4 Fly",
            "dino": "5 Run",
        }
        _TINY_LABELS = {
            "mario": "1",
            "snake": "2",
            "rush": "3",
            "flappy": "4",
            "dino": "5",
        }

        def __init__(self, initial_game: str = "mario", **kwargs):
            super().__init__(**kwargs)
            self._game_id = resolve_game_id(initial_game)
            self._game = create_game(self._game_id)
            self._high_scores = _load_high_scores()
            self._paused_for_permission = False
            self._ai_finished_win = False
            self._keep_playing_after_win = False
            self._autopilot = False
            self._view_w = GAME_W
            self._view_h = GAME_H
            self._last_key_glyph = ""
            self._key_flash_ticks = 0
            self._started_at = time.monotonic()
            self._timer = None

        def compose(self):
            with Horizontal(id="mg-tabs"):
                for gid, label, _hint in GAME_LIST:
                    cls = "mg-active" if gid == self._game_id else ""
                    yield _CompactPill(label, f"tab:{gid}", pill_id=f"mg-tab-{gid}", classes=cls)
                yield Static("", id="mg-tab-spacer")
                yield _CompactPill("AI", "ai", pill_id="mg-tab-ai")
                yield _CompactPill("↻", "restart", pill_id="mg-tab-rst")
                yield _CompactPill("✕", "close", pill_id="mg-tab-close")
            yield Static("", id="mg-hud")
            yield Static("", id="mg-canvas")
            yield Static("", id="mg-banner")
            with Horizontal(id="mg-win-actions"):
                yield _CompactPill("▶ Keep Playing", "keep", pill_id="mg-keep-playing")
                yield _CompactPill("↻ Replay", "restart", pill_id="mg-replay")
                yield _CompactPill("✕ View Reply", "close", pill_id="mg-view-reply")
            yield Static("", id="mg-hint")

        def _sync_viewport(self) -> None:
            try:
                pw = int(self.size.width or 0)
                if pw <= 0 and self.parent is not None:
                    pw = int(getattr(self.parent.size, "width", 0) or 0)
                if pw <= 0:
                    pw = int(getattr(self.app.size, "width", GAME_W + 4) or (GAME_W + 4))
                app_h = int(getattr(self.app.size, "height", 40) or 40)
            except Exception:
                pw, app_h = GAME_W + 2, 40
            inner_w = max(24, pw - 2)
            self._view_w = min(GAME_W, inner_w)
            if app_h <= 26:
                self._view_h = 10
            elif app_h <= 32:
                self._view_h = 14
            elif self._view_w < 60:
                self._view_h = 16
            else:
                self._view_h = GAME_H
            for gid, full_label, _hint in GAME_LIST:
                try:
                    pill = self.query_one(f"#mg-tab-{gid}", _CompactPill)
                    if inner_w >= 82:
                        pill.update(full_label)
                    elif inner_w >= 54:
                        pill.update(self._SHORT_LABELS[gid])
                    else:
                        pill.update(self._TINY_LABELS[gid])
                except Exception:
                    pass
            try:
                canvas = self.query_one("#mg-canvas", Static)
                canvas.styles.height = self._view_h
            except Exception:
                pass

        def on_resize(self, _event) -> None:
            self._sync_viewport()
            self._sync_hint()
            self._render_frame()

        def on_mount(self) -> None:
            self._sync_viewport()
            self._apply_game_theme()
            self._sync_hint()
            self._render_frame()
            self._start_timer()
            try:
                self.focus()
                self.call_after_refresh(self.focus)
            except Exception:
                pass

        def _apply_game_theme(self) -> None:
            th = GAME_THEMES.get(self._game_id, GAME_THEMES["mario"])
            try:
                self.styles.background = th["panel_bg"]
                self.styles.border = ("tall", th["border"])
                tabs = self.query_one("#mg-tabs", Horizontal)
                tabs.styles.background = th["bar_bg"]
                for g, _lbl, _h in GAME_LIST:
                    pill = self.query_one(f"#mg-tab-{g}", _CompactPill)
                    if g == self._game_id:
                        pill.styles.background = th["active_bg"]
                        pill.styles.color = th["active_fg"]
                        pill.add_class("mg-active")
                    else:
                        pill.styles.background = "transparent"
                        pill.styles.color = th["tab_fg"]
                        pill.remove_class("mg-active")
                ai_pill = self.query_one("#mg-tab-ai", _CompactPill)
                if self._autopilot:
                    ai_pill.styles.background = "#16a34a"
                    ai_pill.styles.color = "#ffffff"
                    ai_pill.add_class("mg-ai-on")
                else:
                    ai_pill.styles.background = "transparent"
                    ai_pill.styles.color = th["tab_fg"]
                    ai_pill.remove_class("mg-ai-on")
                rst = self.query_one("#mg-tab-rst", _CompactPill)
                rst.styles.color = th["tab_fg"]
                hud = self.query_one("#mg-hud", Static)
                hud.styles.background = th["hud_bg"]
                hud.styles.color = th["hud_fg"]
                canvas = self.query_one("#mg-canvas", Static)
                canvas.styles.background = th["panel_bg"]
                hint = self.query_one("#mg-hint", Static)
                hint.styles.background = th["hud_bg"]
                hint.styles.color = th["hint_fg"]
            except Exception:
                pass

        def on_unmount(self) -> None:
            self.stop_game()

        def stop_game(self) -> None:
            if self._timer is not None:
                try:
                    self._timer.stop()
                except Exception:
                    pass
                self._timer = None

        def _start_timer(self) -> None:
            if self._timer is not None:
                return
            self._timer = self.set_interval(TICK_INTERVAL, self._tick)

        def switch_game(self, game_id: str) -> None:
            gid = resolve_game_id(game_id)
            if gid not in _GAME_CLASSES:
                return
            self._game_id = gid
            self._game = create_game(gid)
            self._ai_finished_win = False
            self._keep_playing_after_win = False
            self._started_at = time.monotonic()
            try:
                self.query_one("#mg-win-actions").remove_class("show")
            except Exception:
                pass
            self._apply_game_theme()
            self._sync_hint()
            self._render_frame()
            try:
                self.focus()
            except Exception:
                pass

        def handle_pill(self, action: str) -> None:
            try:
                self.focus()
            except Exception:
                pass
            if action == "close":
                self._close_panel()
            elif action == "restart":
                self.switch_game(self._game_id)
            elif action == "ai":
                self.action_toggle_autopilot()
            elif action == "keep":
                self._ai_finished_win = False
                self._keep_playing_after_win = True
                try:
                    self.query_one("#mg-win-actions").remove_class("show")
                except Exception:
                    pass
                try:
                    if self.parent is not None and hasattr(self.parent, "set_chat_hidden_for_game"):
                        self.parent.set_chat_hidden_for_game(True)
                except Exception:
                    pass
                self._render_frame()
            elif action.startswith("tab:"):
                self.switch_game(action[4:])

        def handle_direct_key(self, key: str) -> bool:
            """Direct zero-lag key router called by CCTApp.on_key() while arcade is open."""
            k = str(key or "").lower()
            if k == "escape":
                self._close_panel()
                return True
            if k in ("1", "2", "3", "4", "5"):
                idx_map = {"1": "mario", "2": "snake", "3": "rush", "4": "flappy", "5": "dino"}
                self.switch_game(idx_map[k])
                return True
            if k == "p":
                self.action_toggle_autopilot()
                return True
            if k == "r":
                self.switch_game(self._game_id)
                return True
            if k in ("left", "right", "up", "down", "w", "a", "s", "d", "space", "enter"):
                norm_k = "space" if k == "enter" else k
                self.action_game_key(norm_k)
                return True
            return False

        def action_game_key(self, key: str) -> None:
            if self._paused_for_permission:
                return
            if self._game.game_over and key in ("space", "up"):
                self.switch_game(self._game_id)
                return
            if not self._ai_finished_win:
                glyphs = {"left": "◄", "a": "◄", "right": "►", "d": "►", "up": "▲", "w": "▲", "down": "▼", "s": "▼", "space": "●", "click": "●"}
                self._last_key_glyph = glyphs.get(key, "")
                self._key_flash_ticks = 4
                self._game.handle_key(key)
                self._render_frame()

        def action_restart_game(self) -> None:
            self.switch_game(self._game_id)

        def action_toggle_autopilot(self) -> None:
            self._autopilot = not self._autopilot
            try:
                ai_pill = self.query_one("#mg-tab-ai", _CompactPill)
                ai_pill.update("AI•" if self._autopilot else "AI")
            except Exception:
                pass
            self._apply_game_theme()
            self._render_frame()

        def action_switch_to(self, game_id: str) -> None:
            self.switch_game(game_id)

        def action_close_arcade(self) -> None:
            self._close_panel()

        def pause_for_permission(self, paused: bool) -> None:
            self._paused_for_permission = bool(paused)
            self._render_frame()

        def notify_ai_finished(self) -> None:
            if self._game.game_over or self._ai_finished_win or self._keep_playing_after_win:
                return
            self._ai_finished_win = True
            self._update_high_score()
            try:
                self.query_one("#mg-win-actions").add_class("show")
            except Exception:
                pass
            self._render_frame()

        def _update_high_score(self) -> None:
            prev = self._high_scores.get(self._game_id, 0)
            if self._game.score > prev:
                self._high_scores[self._game_id] = int(self._game.score)
                _save_high_scores(self._high_scores)

        def _sync_hint(self) -> None:
            _, hint = GAME_META.get(self._game_id, ("", ""))
            txt = (
                f"{hint} · 1-5 · P AI · R Retry · Esc Close"
                if self._view_w >= 72
                else ("←→↑↓/Space · P AI · R · Esc" if self._view_w >= 40 else "P:AI R:↻ Esc:✕")
            )
            try:
                self.query_one("#mg-hint", Static).update(txt[:self._view_w])
            except Exception:
                pass

        def _tick(self) -> None:
            if self._paused_for_permission or self._ai_finished_win or self._game.game_over:
                return
            if self._key_flash_ticks > 0:
                self._key_flash_ticks -= 1
                if self._key_flash_ticks == 0:
                    self._last_key_glyph = ""
            if self._autopilot:
                try:
                    self._game.smart_move()
                except Exception:
                    pass
            self._game.step()
            if self._game.game_over:
                self._update_high_score()
            self._render_frame()

        def _render_frame(self) -> None:
            elapsed = max(0, int(time.monotonic() - self._started_at))
            best = max(self._high_scores.get(self._game_id, 0), self._game.score)
            if self._paused_for_permission:
                self._game.mood_override = "sleepy"
            elif self._ai_finished_win:
                self._game.mood_override = "love"
            elif self._game.game_over:
                self._game.mood_override = "dizzy"
            elif self._autopilot:
                self._game.mood_override = "stars"
            else:
                self._game.mood_override = None

            status_tag = (
                "PAUSE" if self._paused_for_permission
                else ("WIN!" if self._ai_finished_win
                      else ("OVER" if self._game.game_over
                            else ("AI" if self._autopilot else "LIVE")))
            )
            title = GAME_DISPLAY_NAME.get(self._game_id, self._game_id.upper())
            ktag = f" {self._last_key_glyph}" if self._last_key_glyph else ""
            if self._view_w >= 72:
                hud_txt = f" {title} │ SCORE {self._game.score:06d} │ BEST {best:06d} │ {elapsed:02d}s │ {status_tag}{ktag} "
            elif self._view_w >= 48:
                hud_txt = f" {title} │ {self._game.score:04d} │ B:{best:04d} │ {status_tag}{ktag} "
            else:
                hud_txt = f" {self._game.score:04d} │ {status_tag}{ktag} "
            try:
                self.query_one("#mg-hud", Static).update(hud_txt[:self._view_w])
            except Exception:
                pass
            try:
                fx, fy = self._game.focus_cell()
                self.query_one("#mg-canvas", Static).update(
                    self._game.render().to_rich_text(
                        max_w=self._view_w,
                        max_h=self._view_h,
                        focus_x=fx,
                        focus_y=fy,
                    )
                )
            except Exception:
                pass
            try:
                banner = self.query_one("#mg-banner", Static)
                if self._paused_for_permission:
                    banner.update(Text(
                        " ⏸ PAUSED — Permission Request Waiting ",
                        style="bold #090d1a on #fbbf24",
                    ))
                elif self._ai_finished_win:
                    banner.update(Text(
                        f" ★ YOU WIN! CAT finished responding while you survived! Score {self._game.score} · {elapsed}s ",
                        style="bold #090d1a on #22c55e",
                    ))
                elif self._game.game_over:
                    msg = (
                        f" ✖ BIT OWN TAIL! Score {self._game.score} · Press R or Space to retry "
                        if self._game_id == "snake"
                        else f" ✖ CAUGHT BY MOUSE! Score {self._game.score} · Press R or Space to retry "
                    )
                    banner.update(Text(msg, style="bold #ffffff on #dc2626"))
                else:
                    banner.update("")
            except Exception:
                pass

        def request_close(self) -> None:
            """Public close entry-point safe from both embedded chat & floating/modal windows."""
            self._close_panel()

        def _close_panel(self) -> None:
            self.stop_game()
            curr = self.parent
            while curr is not None:
                if hasattr(curr, "_minigame_panel") and getattr(curr, "_minigame_panel", None) is self:
                    try:
                        curr._minigame_panel = None
                    except Exception:
                        pass
                if hasattr(curr, "restore_chat_after_game"):
                    try:
                        curr.restore_chat_after_game()
                    except Exception:
                        pass
                curr = getattr(curr, "parent", None)
            try:
                scr = self.screen
                if scr is not None and scr is not getattr(self.app, "screen_stack", [None])[0]:
                    if hasattr(scr, "dismiss"):
                        scr.dismiss(None)
                        return
                    if hasattr(self.app, "pop_screen"):
                        self.app.pop_screen()
                        return
            except Exception:
                pass
            try:
                self.remove()
            except Exception:
                pass
            try:
                from .composer import ComposerInput
                self.app.query_one("#cct-input", ComposerInput).focus()
            except Exception:
                pass

        def on_click(self, event) -> None:
            try:
                event.stop()
            except Exception:
                pass
            wid = getattr(getattr(event, "widget", None), "id", "")
            if wid in ("", "mg-canvas", "mg-hud") or getattr(event, "widget", None) is self:
                try:
                    self.focus()
                except Exception:
                    pass
                if self._paused_for_permission:
                    return
                if self._game.game_over:
                    self.switch_game(self._game_id)
                    return
                if self._ai_finished_win:
                    return
                # Smart zero-bloat mouse/touch control mapped across the canvas!
                ex = getattr(event, "x", None)
                ey = getattr(event, "y", None)
                cw = max(1, int(getattr(getattr(event, "widget", None), "size", self.size).width or self._view_w))
                ch = max(1, int(getattr(getattr(event, "widget", None), "size", self.size).height or self._view_h))
                key = "click"
                if ex is not None and ey is not None and wid == "mg-canvas":
                    if self._game_id == "mario":
                        if ey < ch * 0.45:
                            key = "space"
                        elif ex < cw * 0.35:
                            key = "left"
                        elif ex > cw * 0.65:
                            key = "right"
                        else:
                            key = "space"
                    elif self._game_id == "snake":
                        dx = ex - cw / 2.0
                        dy = (ey - ch / 2.0) * 2.0
                        if abs(dx) >= abs(dy):
                            key = "right" if dx >= 0 else "left"
                        else:
                            key = "down" if dy >= 0 else "up"
                    elif self._game_id == "rush":
                        key = "up" if ey < ch * 0.5 else "down"
                    elif self._game_id == "dino":
                        key = "down" if ey > ch * 0.65 else "space"
                self.action_game_key(key)

else:
    CATMiniGamePanel = None  # type: ignore
