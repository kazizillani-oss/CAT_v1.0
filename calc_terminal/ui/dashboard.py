"""
CCT UI — dashboard.py (spec v0.7 Welcome Dashboard section): shown
"When no workspace exists" — large logo, version/GPU/model line, quick
actions, and recent-items lists, all centered.

Mounted via ConversationView.show_dashboard() (see conversation.py) in
place of the plain WelcomeBanner, so everything WelcomeBanner already
did (removed the instant a real turn arrives) still happens; this
widget is a richer replacement, not a parallel system.

Honest scope: "Recent Simulations", "Recent Calculations", "Pinned
Notes", and "Recent Quantum Projects" from the spec's list would each
need their own dedicated history store, and none of those exist yet
(only calc_terminal/workspace.py's generated-file categories and
calc_terminal/projects.py's recent-folders list are real, queryable
data today). Rather than inventing numbers, this dashboard shows the
sections it can back with real data (Recent Projects, Recent Files via
workspace.py, Session Notebooks via the existing history list,
Workspace/API/Ollama status) and a plain "Documentation" quick action;
it does not fabricate placeholder content for the rest.

v0.7.2 roadmap addition: when a workspace is open (`workspace_root`
given), a third "Project & Workspace" column shows real, computed
stats — see calc_terminal/project_stats.py for exactly what's real vs.
honestly reported as unavailable (CPU%, "Indexed Status" — this
codebase has no separate file index). refresh_stats() updates that
column in place (no full recompose) so ui/app.py can call it from an
eventbus subscription without re-rendering the whole dashboard.
"""

if __name__ == "__main__":
    print("This is a library file and is not meant to be run directly.")
    import sys
    sys.exit(1)

import os
import platform
import shutil

from .. import projects
from .. import workspace as cct_workspace
from .. import project_stats
from .. import timeline
from .. import todos
from .. import aicore
from .events import FolderOpened, FileOpenRequested, CommandExecuted, MessageSubmitted

TEXTUAL_AVAILABLE = True
try:
    from textual.containers import Vertical, Horizontal, Center
    from textual.widgets import Static, Button
    from . import theme_css
    from .design_system import (
        RESPONSIVE_LOGOS,
        select_logo,
        wordmark_markup,
        breakpoint_for,
        CATResponsiveBreakpoints,
        BP_LARGE,
        BP_NORMAL,
        BP_MEDIUM,
        BP_SMALL,
        BP_VERY_SMALL,
        CATBorders,
        CATSpacing,
    )
    try:
        from .cat_greeting import get_cat_routine_display
    except Exception:
        get_cat_routine_display = None
except Exception:
    TEXTUAL_AVAILABLE = False
    get_cat_routine_display = None


# ─── 45 RESPONSIVE LAYOUT VARIANTS OF THE CAT WORDMARK LOGO ───────────────────
RESPONSIVE_LOGO_TIERS = [
    {"id": f"tier{i+1}", "name": meta["name"], "rows": meta["rows"], "art": meta["lines"], "key": key}
    for i, (key, meta) in enumerate(RESPONSIVE_LOGOS.items())
]


if TEXTUAL_AVAILABLE:

    def _hex_to_rgb(h):
        h = (h or "#1c1f2b").strip()
        if len(h) == 4 and h.startswith("#"):
            h = "#" + "".join(c * 2 for c in h[1:])
        if len(h) != 7 or not h.startswith("#"):
            return (28, 31, 43)
        return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16))

    def _lerp_hex(c1, c2, t):
        t = max(0.0, min(1.0, t))
        r1, g1, b1 = _hex_to_rgb(c1)
        r2, g2, b2 = _hex_to_rgb(c2)
        return f"#{int(r1 + (r2 - r1) * t):02x}{int(g1 + (g2 - g1) * t):02x}{int(b1 + (b2 - b1) * t):02x}"

    def render_theme_sky_banner(
        width,
        *,
        rows=10,
        tick=0,
        mode_key=None,
        logo_lines=None,
        mascot_x=None,
        mascot_bob=0,
        mascot_pose="happy",
        show_mascot=True,
        show_grass=True,
        walk_dust=False,
    ):
        """Reusable edge-to-edge, theme-reactive animated sky banner.

        Derives sky gradient, clouds, hills, crescent moon, stars, grass turf,
        and drifting particles directly from the ACTIVE theme palette so it
        blends seamlessly across dark AND light themes (fullscreen, Explorer
        open, portrait, Dashboard, and User Profile section!).
        """
        from rich.text import Text
        from .cat_sprites_sheet import CAT_POSE_HERO, CAT_SHEET_HERO, variant_sprite

        cw = max(28, int(width))
        rows = max(6, int(rows))
        ph = rows * 2

        # Pull REAL live colors from the currently active theme!
        def _tc(role, fallback):
            try:
                v = theme_css.current_hex(role)
                if isinstance(v, str) and v.startswith("#") and len(v) in (4, 7):
                    return v
            except Exception:
                pass
            return fallback

        app_bg = _tc("app-background", "#1c1f2b")
        surface = _tc("surface", "#24283b")
        accent = _tc("accent", "#7aa2f7")
        text_faint = _tc("text-faint", "#64748b")
        text_muted = _tc("text-muted", "#94a3b8")
        success = _tc("success", "#4ade80")
        warning = _tc("warning", "#fbbf24")

        r0, g0, b0 = _hex_to_rgb(app_bg)
        is_dark = (0.299 * r0 + 0.587 * g0 + 0.114 * b0) < 140

        if is_dark:
            # Seamless background match: sky edges & zenith use EXACT app_bg (ZERO seam!),
            # with only a soft ~10% mid-sky tint so the banner melts into EVERY theme!
            sky_top = app_bg
            sky_mid = _lerp_hex(app_bg, surface, 0.22)
            sky_bot = app_bg
            cloud_hi = _lerp_hex(app_bg, text_muted, 0.28)
            cloud_lo = _lerp_hex(app_bg, surface, 0.48)
            hill_col = _lerp_hex(app_bg, surface, 0.34)
            grass_tip = _lerp_hex(success, "#4ade80", 0.35)
            grass_top = _lerp_hex(app_bg, success, 0.72)
            grass_mid = _lerp_hex(app_bg, success, 0.42)
            soil_dark = _lerp_hex(app_bg, "#5c3d24", 0.50)
            soil_peb = _lerp_hex(app_bg, "#8a623f", 0.45)
            bark_mid = _lerp_hex(app_bg, "#6b4423", 0.78)
            bark_dk = _lerp_hex(app_bg, "#3e2715", 0.78)
            leaf_hi = _lerp_hex(success, "#4ade80", 0.45)
            leaf_mid = _lerp_hex(app_bg, success, 0.76)
            leaf_dk = _lerp_hex(app_bg, "#14532d", 0.78)
            # Fixed deterministic lunar shades (never random, never shifts on chat/mode change!)
            moon_hi = "#f8fafc"
            moon_mid = "#cbd5e1"
            moon_lo = "#94a3b8"
            star_a = _lerp_hex(text_muted, "#ffffff", 0.60)
            star_b = _lerp_hex(app_bg, text_muted, 0.45)
            mote_cols = (accent, warning, success, _lerp_hex(accent, "#ffffff", 0.40))
        else:
            # Light themes: seamless app_bg top & bottom with gentle airy horizon tint!
            sky_top = app_bg
            sky_mid = _lerp_hex(app_bg, accent, 0.12)
            sky_bot = app_bg
            cloud_hi = "#ffffff"
            cloud_lo = _lerp_hex(app_bg, text_faint, 0.18)
            hill_col = _lerp_hex(app_bg, success, 0.18)
            grass_tip = _lerp_hex(success, "#4ade80", 0.35)
            grass_top = _lerp_hex(success, "#16a34a", 0.55)
            grass_mid = _lerp_hex(success, "#166534", 0.45)
            soil_dark = _lerp_hex(app_bg, "#8a5a33", 0.52)
            soil_peb = _lerp_hex(app_bg, "#6b4423", 0.42)
            bark_mid = _lerp_hex(app_bg, "#7c4a21", 0.80)
            bark_dk = _lerp_hex(app_bg, "#4a2c13", 0.80)
            leaf_hi = _lerp_hex(success, "#4ade80", 0.45)
            leaf_mid = _lerp_hex(success, "#16a34a", 0.65)
            leaf_dk = _lerp_hex(success, "#14532d", 0.65)
            # Fixed deterministic pale-gold moon shades in light mode
            moon_hi = "#fef9c3"
            moon_mid = "#fde68a"
            moon_lo = "#cbd5e1"
            star_a = accent
            star_b = text_faint
            mote_cols = (accent, warning, success, _lerp_hex(accent, "#0f172a", 0.20))

        try:
            from .. import ai_modes as _am
            mk = mode_key or _am.current_mode() or "nova"
            g_start, g_end = _am.gradient(mk)
        except Exception:
            mk = mode_key or "nova"
            g_start, g_end = accent, _lerp_hex(accent, "#ffffff", 0.3)

        # Build two-stop seamless sky gradient blending directly into app_bg
        half = max(1, (ph - 1) * 0.55)
        px = [
            [
                _lerp_hex(sky_top, sky_mid, y / half) if y <= half else _lerp_hex(sky_mid, sky_bot, (y - half) / max(1, ph - 1 - half))
                for _ in range(cw)
            ]
            for y in range(ph)
        ]

        def _rect(x, y, rw, rh, col):
            x0, x1 = max(0, x), min(cw, x + rw)
            y0, y1 = max(0, y), min(ph, y + rh)
            for py in range(y0, y1):
                row = px[py]
                for qx in range(x0, x1):
                    row[qx] = col

        grass_y = (ph - 4) if show_grass else (ph - 1)

        # Distant rolling horizon hills across FULL width
        hill_step = 26
        for hx in range(0, cw + hill_step, hill_step):
            hh = 3 + ((hx // hill_step) % 2)
            for dy in range(hh):
                span = 22 - dy * 4
                _rect(hx - span // 2, grass_y - 1 - dy, span, 1, hill_col)

        # Layered smoothly drifting clouds spread evenly across FULL width
        n_clouds = max(3, cw // 28)
        c_step = max(24, (cw + 18) // n_clouds)
        for idx in range(n_clouds):
            sc = 2 if (idx % 3 == 1 and cw >= 70) else 1
            cy0 = 1 + (idx % 3) * 2
            cx = (idx * c_step + tick * (2 if sc == 2 else 1)) % (cw + 20) - 12
            if cy0 + 2 < grass_y - 1:
                _rect(cx + 2, cy0, 5 * sc, 1, cloud_hi)
                _rect(cx, cy0 + 1, 9 if sc == 1 else 13, 1, cloud_hi)
                _rect(cx + 1, cy0 + 2, 7 if sc == 1 else 11, 1, cloud_lo)

        # Bigger, richer crescent moon with consistent deterministic shading (never changes per chat!)
        if cw >= 36:
            mx = cw - 13
            my = 1
            moon_spr = (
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
            mpal = {"H": moon_hi, "M": moon_mid, "L": moon_lo}
            for dy, line in enumerate(moon_spr):
                py = my + dy
                if 0 <= py < grass_y - 1:
                    for dx, ch in enumerate(line):
                        col = mpal.get(ch)
                        if col and 0 <= mx + dx < cw:
                            px[py][mx + dx] = col

        # Twinkling sky stars across FULL width (floating square particles removed for a crisp sky!)
        star_cells = {}
        for i in range(max(5, cw // 11)):
            sx = (i * 19 + 5) % max(1, cw - 3)
            sy = (i * 3 + 1) % max(2, rows - (3 if show_grass else 1))
            if sx < cw - 11 or sy > 3:
                star_cells[(sx, sy)] = ("*" if (tick + i) % 5 < 3 else "·", star_a if (tick + i) % 4 < 2 else star_b)

        # Lush voxel grass turf + swaying blades + wildflowers + pebble soil
        if show_grass:
            _rect(0, grass_y + 1, cw, 1, grass_top)
            _rect(0, grass_y + 2, cw, 1, grass_mid)
            _rect(0, grass_y + 3, cw, 1, soil_dark)
            sway = (tick // 2) % 2
            for gx in range(cw):
                if (gx + sway) % 3 == 0:
                    px[grass_y][gx] = grass_tip
                elif (gx + 1) % 4 == 0:
                    px[grass_y][gx] = grass_top
                if gx % 7 == 2:
                    px[grass_y + 3][gx] = soil_peb
                if gx % 19 == 5 and grass_y - 1 >= 0:
                    px[grass_y - 1][gx] = warning if (gx // 19) % 2 == 0 else "#f472b6"
                elif gx % 23 == 11 and grass_y - 1 >= 0:
                    px[grass_y - 1][gx] = accent

        # Charmingly textured voxel TREE (landscape widths only so it never crowds portrait Kitty!)
        if show_grass and cw >= 72:
            t_spr = (
                "    HHH     ",
                "  HHMMMH H  ",
                " HMLMMHMMMH ",
                "HMMDLMDMMMDH",
                " MDL MM DMD ",
                "  D  BB  D  ",
                "     Bd     ",
                "     BB     ",
                "     Bd     ",
                "     BB     ",
                "    dBBd    ",
            )
            t_pal = {"H": leaf_hi, "M": leaf_mid, "L": leaf_hi, "D": leaf_dk, "B": bark_mid, "d": bark_dk}
            tx = max(3, min(cw // 5, 10))
            ty = grass_y + 1 - len(t_spr)
            for dy, line in enumerate(t_spr):
                py = ty + dy
                if 0 <= py < ph:
                    for dx, ch in enumerate(line):
                        col = t_pal.get(ch)
                        if col and 0 <= tx + dx < cw:
                            px[py][tx + dx] = col

        # Mascot + optional CAT wordmark centered cleanly inside full width
        l_lines = list(logo_lines) if logo_lines else []
        logo_w = max((len(ln) for ln in l_lines), default=0)
        logo_h = len(l_lines)
        use_mascot = show_mascot and cw >= 30
        mascot_w = 12 if use_mascot else 0
        gap = 2 if (use_mascot and logo_w > 0) else 0
        if l_lines and logo_w + mascot_w + gap > cw - 2:
            use_mascot = False
            mascot_w = 0
            gap = 0
        group_w = mascot_w + gap + logo_w
        group_x0 = max(1, (cw - group_w) // 2)
        logo_x0 = group_x0 + mascot_w + gap
        logo_y0 = max(1, (rows - (2 if show_grass else 1) - logo_h) // 2)

        if use_mascot:
            mx0 = group_x0 if mascot_x is None else mascot_x
            entry = CAT_POSE_HERO.get(mascot_pose) or CAT_SHEET_HERO.get(mascot_pose) or CAT_POSE_HERO["center"]
            pal, mrows = variant_sprite(entry, mk)
            feet_y = (grass_y + 1 if show_grass else ph - 1) + mascot_bob
            my0 = feet_y - len(mrows)
            for dy, line in enumerate(mrows):
                py = my0 + dy
                if 0 <= py < ph:
                    for dx, ch in enumerate(line):
                        col = pal.get(ch)
                        if col and 0 <= mx0 + dx < cw:
                            px[py][mx0 + dx] = col
            # Very negligible dirt specks trailing behind Kitty's paws while walking in
            if walk_dust and show_grass and grass_y >= 2:
                dust_x = mx0 - 1
                if 0 <= dust_x < cw:
                    px[grass_y - 1][dust_x] = soil_dark
                if (tick % 2 == 0) and 0 <= dust_x - 2 < cw:
                    px[grass_y][dust_x - 2] = soil_peb

        wordmark_cells = {}
        ground_row = rows - (2 if show_grass else 1)
        for ly, line in enumerate(l_lines):
            ry = logo_y0 + ly
            if 0 <= ry < ground_row:
                lcol = _lerp_hex(g_start, g_end, ly / max(1, logo_h - 1))
                for lx, ch in enumerate(line):
                    if ch != " " and 0 <= logo_x0 + lx < cw:
                        wordmark_cells[(logo_x0 + lx, ry)] = (ch, lcol)

        # Smooth 4-corner vignette + edge fade into EXACT app_bg (enhanced in portrait mode!)
        def _smoothstep(t):
            t = max(0.0, min(1.0, t))
            return t * t * (3.0 - 2.0 * t)

        is_portrait_w = cw < 80
        fx_span = float(max(5, min(11, cw // 6)) if is_portrait_w else max(4, min(8, cw // 16)))
        fy_top = float(max(4, min(7, ph // 3)) if is_portrait_w else max(3, min(5, ph // 4)))
        fy_bot = float(max(4, min(6, ph // 4)) if (is_portrait_w and not show_grass) else (max(2, min(4, ph // 5)) if not show_grass else 0.0))
        corner_rx = float(max(6, min(14, cw // 5)) if is_portrait_w else max(5, min(10, cw // 12)))
        corner_ry = float(max(4, min(7, ph // 2.8)) if is_portrait_w else max(3, min(5, ph // 3.5)))
        for y in range(ph):
            row = px[y]
            vt = _smoothstep((y + 0.5) / fy_top)
            vb = _smoothstep((ph - 0.5 - y) / fy_bot) if fy_bot > 0 else 1.0
            vy = vt * vb
            for x in range(cw):
                d_edge = min(x, cw - 1 - x)
                vx = _smoothstep((d_edge + 0.5) / fx_span)
                # Extra soft radial rounding on ALL 4 corners (top-left, top-right, bottom-left, bottom-right!)
                dx_c = max(0.0, corner_rx - (d_edge + 0.5)) / corner_rx
                d_y = min(y, ph - 1 - y)
                dy_c = max(0.0, corner_ry - (d_y + 0.5)) / corner_ry
                vc = 1.0 - 0.58 * (dx_c * dy_c) if (dx_c > 0.0 and dy_c > 0.0) else 1.0
                if not show_grass or y < grass_y:
                    alpha = vx * vy * vc
                else:
                    # Keep center grass flush with dirt while gently softening left/right bottom corners
                    alpha = vx * (1.0 - 0.45 * dx_c * dy_c if (dx_c > 0.0 and dy_c > 0.0) else 1.0)
                if alpha < 0.995:
                    row[x] = _lerp_hex(app_bg, row[x], alpha)

        out = Text(no_wrap=True, end="")
        for ry in range(rows):
            top_r = px[ry * 2]
            bot_r = px[ry * 2 + 1]
            run_st = None
            run_buf = []
            for x in range(cw):
                bg_c = top_r[x]
                if (x, ry) in wordmark_cells:
                    ch, fg_c = wordmark_cells[(x, ry)]
                    st = f"bold {fg_c} on {bg_c}"
                elif (x, ry) in star_cells and ry < ground_row:
                    ch, fg_c = star_cells[(x, ry)]
                    st = f"{fg_c} on {bg_c}"
                else:
                    bt_c = bot_r[x]
                    if bg_c == bt_c:
                        ch = " "
                        st = f"on {bg_c}"
                    else:
                        ch = "▀"
                        st = f"{bg_c} on {bt_c}"
                if st == run_st:
                    run_buf.append(ch)
                else:
                    if run_st is not None:
                        out.append("".join(run_buf), style=run_st)
                    run_st = st
                    run_buf = [ch]
            if run_st is not None:
                out.append("".join(run_buf), style=run_st)
            if ry < rows - 1:
                out.append("\n")
        return out

    def build_terrain_pixel_grid(width, rows):
        """Return (cw, ph, px_hex_2d) voxel DIRT -> STONES pixel grid with 4-edge/corner fade."""
        cw = max(28, int(width))
        rows = max(6, int(rows))
        ph = rows * 2

        def _tc(role, fallback):
            try:
                v = theme_css.current_hex(role)
                if isinstance(v, str) and v.startswith("#") and len(v) in (4, 7):
                    return v
            except Exception:
                pass
            return fallback

        app_bg = _tc("app-background", "#1e1e24")
        success = _tc("success", "#4ade80")
        r0, g0, b0 = _hex_to_rgb(app_bg)
        is_dark = (0.299 * r0 + 0.587 * g0 + 0.114 * b0) < 140

        def _mix_rgb(a, b, t):
            it = 1.0 - t
            return f"#{int(a[0] * it + b[0] * t):02x}{int(a[1] * it + b[1] * t):02x}{int(a[2] * it + b[2] * t):02x}"

        bg_rgb = _hex_to_rgb(app_bg)
        succ_rgb = _hex_to_rgb(success)
        if is_dark:
            grass_lo = _mix_rgb(bg_rgb, succ_rgb, 0.30)
            dirt_a = _mix_rgb(bg_rgb, (122, 78, 38), 0.58)
            dirt_b = _mix_rgb(bg_rgb, (84, 51, 24), 0.64)
            dirt_peb = _mix_rgb(bg_rgb, (168, 120, 77), 0.56)
            stone_a = _mix_rgb(bg_rgb, (114, 120, 133), 0.54)
            stone_b = _mix_rgb(bg_rgb, (74, 79, 92), 0.60)
            stone_hi = _mix_rgb(bg_rgb, (157, 163, 179), 0.46)
        else:
            grass_lo = _mix_rgb(bg_rgb, succ_rgb, 0.24)
            dirt_a = _mix_rgb(bg_rgb, (176, 125, 75), 0.40)
            dirt_b = _mix_rgb(bg_rgb, (143, 97, 56), 0.42)
            dirt_peb = _mix_rgb(bg_rgb, (117, 77, 43), 0.40)
            stone_a = _mix_rgb(bg_rgb, (148, 163, 184), 0.40)
            stone_b = _mix_rgb(bg_rgb, (100, 116, 139), 0.42)
            stone_hi = _mix_rgb(bg_rgb, (203, 213, 225), 0.36)

        pal_rgb = {
            c: _hex_to_rgb(c)
            for c in (grass_lo, dirt_a, dirt_b, dirt_peb, stone_a, stone_b, stone_hi)
        }

        def _ss(t):
            t = max(0.0, min(1.0, t))
            return t * t * (3.0 - 2.0 * t)

        fx_span = float(max(1, min(3, cw // 40)))
        fy_bot = float(max(4, min(7, ph // 3)))
        vx_tbl = [_ss((min(x, cw - 1 - x) + 0.5) / fx_span) for x in range(cw)]
        step_tbl = [((x // 10) * 3) % 5 - 2 for x in range(cw)]
        stone_base = int(ph * 0.42)
        px = []
        for y in range(ph):
            bot_fade = _ss((ph - 0.5 - y) / fy_bot)
            row = [app_bg] * cw
            ym = y * 19349663
            for x in range(cw):
                h = ((x * 73856093) ^ ym) & 0xFF
                if y == 0:
                    col = grass_lo if (h % 5 == 0) else (dirt_b if (h % 3 == 0) else dirt_a)
                elif y < stone_base + step_tbl[x]:
                    col = dirt_peb if (h % 13 == 0) else (dirt_b if (h % 3 == 0) else dirt_a)
                else:
                    col = stone_hi if (h % 17 == 0) else (stone_b if (h % 3 == 0) else stone_a)
                alpha = vx_tbl[x] * bot_fade
                if alpha < 0.995:
                    col = _mix_rgb(bg_rgb, pal_rgb[col], alpha)
                row[x] = col
            px.append(row)
        return cw, ph, px, app_bg

    def _terrain_strip_slice(ug_widget, child_widget, y: int):
        """Slice the exact voxel DIRT->STONES half-block row aligned to child_widget's region."""
        from rich.segment import Segment
        from rich.style import Style
        from textual.strip import Strip

        w = max(0, int(getattr(child_widget.size, "width", 0) or 0))
        if w <= 0 or ug_widget is None:
            return Strip.blank(w)
        grid = ug_widget._ensure_terrain_grid()
        if grid is None:
            return Strip.blank(w)
        gw, gph, px, app_bg = grid
        ox = int(getattr(child_widget.region, "x", 0) - getattr(ug_widget.region, "x", 0))
        oy = int(getattr(child_widget.region, "y", 0) - getattr(ug_widget.region, "y", 0)) + int(y)
        # Fast-path cached full-row Strip (O(1) lookup for zero-lag redraws!)
        if ox == 0 and w == gw and 0 <= oy < (gph // 2):
            cached = ug_widget._t_strips.get(oy)
            if cached is not None:
                return cached
        py_top = oy * 2
        py_bot = py_top + 1
        if py_top < 0 or py_top >= gph:
            return Strip([Segment(" " * w, Style(bgcolor=app_bg))], w)
        top_r = px[py_top]
        bot_r = px[py_bot] if py_bot < gph else top_r
        segs = []
        run_key = None
        run_buf = []
        for dx in range(w):
            gx = ox + dx
            if 0 <= gx < gw:
                tc, bc = top_r[gx], bot_r[gx]
            else:
                tc = bc = app_bg
            if tc == bc:
                ch, key = " ", (None, tc)
            else:
                ch, key = "▀", (tc, bc)
            if key == run_key:
                run_buf.append(ch)
            else:
                if run_key is not None:
                    fg_c, bg_c = run_key
                    segs.append(Segment("".join(run_buf), Style(color=fg_c, bgcolor=bg_c)))
                run_key = key
                run_buf = [ch]
        if run_key is not None:
            fg_c, bg_c = run_key
            segs.append(Segment("".join(run_buf), Style(color=fg_c, bgcolor=bg_c)))
        out_strip = Strip(segs, w)
        if ox == 0 and w == gw and 0 <= oy < (gph // 2):
            ug_widget._t_strips[oy] = out_strip
        return out_strip

    def _find_terrain_root(widget):
        curr = widget
        while curr is not None:
            if isinstance(curr, _TerrainUnderground):
                return curr
            curr = getattr(curr, "parent", None)
        return None

    class _TerrainUnderground(Vertical):
        """Continuous voxel DIRT -> STONES underground canvas behind dashboard widgets."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._t_cache_key = None
            self._t_grid = None
            self._t_strips = {}

        def invalidate_terrain(self):
            self._t_cache_key = None
            self._t_grid = None
            self._t_strips = {}
            try:
                for w in self.walk_children():
                    if hasattr(w, "refresh"):
                        w.refresh()
                self.refresh()
            except Exception:
                pass

        def _ensure_terrain_grid(self):
            try:
                w = max(28, int(getattr(self.size, "width", 0) or 0))
                h = max(8, int(getattr(self.size, "height", 0) or 0))
                app_bg = theme_css.current_hex("app-background")
                succ = theme_css.current_hex("success")
                key = (w, h, app_bg, succ)
                if key != self._t_cache_key or self._t_grid is None:
                    self._t_cache_key = key
                    self._t_strips = {}
                    self._t_grid = build_terrain_pixel_grid(w, h)
                return self._t_grid
            except Exception:
                return None

        def render_line(self, y: int):
            return _terrain_strip_slice(self, self, y)

    class _TerrainCenter(Center):
        """Center container that paints the parent's exact aligned dirt/stone slice."""

        def render_line(self, y: int):
            return _terrain_strip_slice(_find_terrain_root(self), self, y)

    class _TerrainHorizontal(Horizontal):
        """Horizontal row that paints the parent's exact aligned dirt/stone slice in gaps."""

        def render_line(self, y: int):
            return _terrain_strip_slice(_find_terrain_root(self), self, y)

    class _TerrainStatus(Static):
        """AI STATUS line rendered directly ON TOP of the aligned voxel dirt pixel row."""

        def render_line(self, y: int):
            from rich.segment import Segment
            from rich.style import Style
            from textual.strip import Strip

            ug = _find_terrain_root(self)
            base = super().render_line(y)
            if ug is None:
                return base
            grid = ug._ensure_terrain_grid()
            if grid is None:
                return base
            gw, gph, px, app_bg = grid
            w = max(0, int(getattr(self.size, "width", 0) or 0))
            ox = int(getattr(self.region, "x", 0) - getattr(ug.region, "x", 0))
            oy = int(getattr(self.region, "y", 0) - getattr(ug.region, "y", 0)) + int(y)
            py = oy * 2
            if py < 0 or py >= gph:
                return base
            row_px = px[py]
            out_segs = []
            x = 0
            from rich.cells import cell_len as _cell_len
            for seg in base._segments:
                txt = seg.text
                if not txt:
                    continue
                st = seg.style
                for ch in txt:
                    if x >= w:
                        break
                    ch_w = _cell_len(ch)
                    if ch_w <= 0:
                        continue
                    gx = ox + x
                    bg_c = row_px[gx] if 0 <= gx < gw else app_bg
                    if ch == " " or ch == "\u00a0":
                        t_c = bg_c
                        b_c = px[py + 1][gx] if (py + 1 < gph and 0 <= gx < gw) else bg_c
                        if t_c == b_c:
                            out_segs.append(Segment(" ", Style(bgcolor=t_c)))
                        else:
                            out_segs.append(Segment("▀", Style(color=t_c, bgcolor=b_c)))
                    else:
                        b_c = px[py + 1][gx] if (py + 1 < gph and 0 <= gx < gw) else bg_c
                        mid_bg = _lerp_hex(bg_c, b_c, 0.5)
                        new_st = (st + Style(bgcolor=mid_bg)) if st else Style(bgcolor=mid_bg)
                        out_segs.append(Segment(ch, new_st))
                    x += ch_w
            while x < w:
                gx = ox + x
                t_c = row_px[gx] if 0 <= gx < gw else app_bg
                b_c = px[py + 1][gx] if (py + 1 < gph and 0 <= gx < gw) else t_c
                out_segs.append(Segment(" " if t_c == b_c else "▀", Style(color=(None if t_c == b_c else t_c), bgcolor=b_c)))
                x += 1
            return Strip(out_segs, w)

    def render_terrain_backdrop(width, rows=16):
        """Render standalone dirt->stones Rich Text (for previews & tests)."""
        from rich.text import Text
        cw, ph, px, _bg = build_terrain_pixel_grid(width, rows)
        out = Text(no_wrap=True, end="")
        for ry in range(rows):
            top_r = px[ry * 2]
            bot_r = px[ry * 2 + 1]
            run_st = None
            run_buf = []
            for x in range(cw):
                t_c, b_c = top_r[x], bot_r[x]
                if t_c == b_c:
                    ch, st = " ", f"on {t_c}"
                else:
                    ch, st = "▀", f"{t_c} on {b_c}"
                if st == run_st:
                    run_buf.append(ch)
                else:
                    if run_st is not None:
                        out.append("".join(run_buf), style=run_st)
                    run_st = st
                    run_buf = [ch]
            if run_st is not None:
                out.append("".join(run_buf), style=run_st)
            if ry < rows - 1:
                out.append("\n")
        return out

    def _cave_row_colors(ug_widget, card_widget, abs_y: int, width: int, *,
                         is_button: bool = False, hovered: bool = False, focused: bool = False):
        """Return (top_hex_list, bot_hex_list) for a borderless recessed CAVE opening
        or faded dirt-carved button with organic smooth fade on ALL 4 edges & corners."""
        grid = ug_widget._ensure_terrain_grid() if ug_widget is not None else None
        if grid is None or card_widget is None or width <= 0:
            return None
        gw, gph, px, app_bg = grid
        ox = int(getattr(card_widget.region, "x", 0) - getattr(ug_widget.region, "x", 0))
        oy_base = int(getattr(card_widget.region, "y", 0) - getattr(ug_widget.region, "y", 0))
        ch = max(1, int(getattr(card_widget.size, "height", 1) or 1))
        cw_card = max(1, int(getattr(card_widget.size, "width", width) or width))
        oy = oy_base + int(abs_y)
        py_top = oy * 2
        py_bot = py_top + 1
        if py_top < 0 or py_top >= gph:
            return None

        r0, g0, b0 = _hex_to_rgb(app_bg)
        is_dark = (0.299 * r0 + 0.587 * g0 + 0.114 * b0) < 140
        accent_hex = theme_css.current_hex("accent") or "#7aa2f7"
        surf_hex = theme_css.current_hex("surface") or "#1c1f2b"

        if is_dark:
            # Deep carved subterranean cavern stone tones (dark overhang -> warm recessed rock!)
            cave_base = _lerp_hex(app_bg, "#090b12", 0.52)
            cave_rock = _lerp_hex(app_bg, "#1e2230", 0.42)
            cave_ceil = _lerp_hex(app_bg, "#05060a", 0.72)
            if is_button:
                cave_base = _lerp_hex(app_bg, "#0f131f", 0.56)
                cave_rock = _lerp_hex(surf_hex, "#262b3d", 0.40)
            if hovered or focused:
                glow = 0.24 if is_button else 0.14
                cave_base = _lerp_hex(cave_base, accent_hex, glow)
                cave_rock = _lerp_hex(cave_rock, accent_hex, glow * 0.85)
        else:
            cave_base = _lerp_hex(app_bg, "#94a3b8", 0.26)
            cave_rock = _lerp_hex(app_bg, "#64748b", 0.18)
            cave_ceil = _lerp_hex(app_bg, "#475569", 0.30)
            if hovered or focused:
                glow = 0.22 if is_button else 0.12
                cave_base = _lerp_hex(cave_base, accent_hex, glow)
                cave_rock = _lerp_hex(cave_rock, accent_hex, glow * 0.8)

        cb_rgb = _hex_to_rgb(cave_base)
        cr_rgb = _hex_to_rgb(cave_rock)
        cc_rgb = _hex_to_rgb(cave_ceil)

        def _ss(t):
            t = max(0.0, min(1.0, t))
            return t * t * (3.0 - 2.0 * t)

        def _mix(a, b, t):
            it = 1.0 - t
            return f"#{int(a[0] * it + b[0] * t):02x}{int(a[1] * it + b[1] * t):02x}{int(a[2] * it + b[2] * t):02x}"

        # Rounded-corner cave fade parameters (all 4 edges + generous rounded 4 corners!)
        ph_card = ch * 2
        narrow_card = cw_card < 44
        fx = 2.4 if is_button else (2.2 if narrow_card else 3.4)
        fy = 1.5 if is_button else 2.2
        rx_c = 3.6 if is_button else (3.4 if narrow_card else 5.2)
        ry_c = 2.2 if is_button else 3.4
        top_r = px[py_top]
        bot_r = px[py_bot] if py_bot < gph else top_r
        out_top = []
        out_bot = []
        for dx in range(width):
            gx = ox + dx
            raw_t = _hex_to_rgb(top_r[gx] if 0 <= gx < gw else app_bg)
            raw_b = _hex_to_rgb(bot_r[gx] if (0 <= gx < gw and py_bot < gph) else app_bg)
            d_x = min(dx, max(0, cw_card - 1 - dx))
            for py_local, raw_bg, target_list in (
                (abs_y * 2, raw_t, out_top),
                (abs_y * 2 + 1, raw_b, out_bot),
            ):
                d_y = min(py_local, max(0, ph_card - 1 - py_local))
                # Rounded-corner cave arch mask blending softly into voxel dirt/stones!
                vx = _ss((d_x + 0.6) / fx)
                vy = _ss((d_y + 0.6) / fy)
                cx_n = max(0.0, rx_c - (d_x + 0.6)) / rx_c
                cy_n = max(0.0, ry_c - (d_y + 0.6)) / ry_c
                corner_dist = (cx_n * cx_n + cy_n * cy_n) ** 0.5
                vc = _ss((1.15 - corner_dist) / 0.72) if corner_dist > 0.0 else 1.0
                # Ambient occlusion strength (0 = pure dirt/stone, ~0.88 = deep carved cave!)
                strength = (0.80 if is_button else 0.88) * vx * vy * vc
                # Deterministic rocky cavern grain inside the carved recess
                h = (((ox + dx) * 73856093) ^ ((oy * 2 + (py_local & 1)) * 19349663)) & 0xFF
                if py_local <= (0 if is_button else 1):
                    # Subtle dark top ceiling arch overhang shadow!
                    interior = cc_rgb
                elif h % 7 == 0:
                    interior = cr_rgb
                else:
                    interior = cb_rgb
                if strength <= 0.02:
                    target_list.append(f"#{raw_bg[0]:02x}{raw_bg[1]:02x}{raw_bg[2]:02x}")
                else:
                    target_list.append(_mix(raw_bg, interior, strength))
        return out_top, out_bot

    def _paint_text_over_cave(base_strip, top_bgs, bot_bgs):
        from rich.cells import cell_len as _cell_len
        from rich.segment import Segment
        from rich.style import Style
        from textual.strip import Strip

        w = len(top_bgs)
        out = []
        x = 0
        for seg in base_strip._segments:
            st = seg.style
            for ch in seg.text:
                if x >= w:
                    break
                ch_w = _cell_len(ch)
                if ch_w <= 0:
                    continue
                tc, bc = top_bgs[x], bot_bgs[x]
                if ch == " " or ch == "\u00a0":
                    if tc == bc:
                        out.append(Segment(" ", Style(bgcolor=tc)))
                    else:
                        out.append(Segment("▀", Style(color=tc, bgcolor=bc)))
                else:
                    mid = _lerp_hex(tc, bc, 0.5)
                    new_st = (st + Style(bgcolor=mid)) if st else Style(bgcolor=mid)
                    out.append(Segment(ch, new_st))
                x += ch_w
        while x < w:
            tc, bc = top_bgs[x], bot_bgs[x]
            out.append(Segment(" " if tc == bc else "▀", Style(color=(None if tc == bc else tc), bgcolor=bc)))
            x += 1
        return Strip(out, w)

    class _TerrainCard(Vertical):
        """Borderless carved subterranean CAVE card with smooth 4-corner fade into dirt/stones."""

        def render_line(self, y: int):
            base = super().render_line(y)
            ug = _find_terrain_root(self)
            w = max(0, int(getattr(self.size, "width", 0) or 0))
            hi = self.has_pseudo_class("hover") or self.has_pseudo_class("focus-within")
            pair = _cave_row_colors(ug, self, y, w, is_button=False, hovered=hi)
            if not pair:
                return base
            return _paint_text_over_cave(base, pair[0], pair[1])

    class _CaveStatic(Static):
        """Child text row inside a _TerrainCard painted seamlessly over the exact cave slice."""

        def render_line(self, y: int):
            base = super().render_line(y)
            card = self.parent
            while card is not None and not isinstance(card, _TerrainCard):
                card = getattr(card, "parent", None)
            ug = _find_terrain_root(card) if card is not None else None
            if card is None or ug is None:
                return base
            w = max(0, int(getattr(self.size, "width", 0) or 0))
            off_y = int(getattr(self.region, "y", 0) - getattr(card.region, "y", 0)) + int(y)
            off_x = max(0, int(getattr(self.region, "x", 0) - getattr(card.region, "x", 0)))
            card_w = max(w + off_x, int(getattr(card.size, "width", w) or w))
            hi = card.has_pseudo_class("hover") or card.has_pseudo_class("focus-within")
            pair = _cave_row_colors(ug, card, off_y, card_w, is_button=False, hovered=hi)
            if not pair:
                return base
            top_slice = pair[0][off_x:off_x + w]
            bot_slice = pair[1][off_x:off_x + w]
            return _paint_text_over_cave(base, top_slice, bot_slice)

    class _QuickAction(Button):
        """Borderless dirt-carved button with smooth 4-corner fade & soft hover glow."""

        def __init__(self, label, action_id):
            super().__init__(label, id=action_id, classes="cct-dash-action")

        def render_line(self, y: int):
            base = super().render_line(y)
            ug = _find_terrain_root(self)
            w = max(0, int(getattr(self.size, "width", 0) or 0))
            hi = self.has_pseudo_class("hover") or self.has_pseudo_class("focus")
            pair = _cave_row_colors(ug, self, y, w, is_button=True, hovered=hi)
            if not pair:
                return base
            return _paint_text_over_cave(base, pair[0], pair[1])

    class WelcomeDashboard(Vertical):
        """spec v0.7 Welcome Dashboard — v0.7.9.0: THE PRIMARY STARTUP
        SCREEN. Every application launch lands here (right after the
        animated Welcome modal), as does /clear and New Chat Session:
        the composition opens with the large CAT block-art hero +
        identity/ready lines (the branded centerpiece), then quick
        actions, then the real-data columns.
        """

        def __init__(self, logo_lines, version, model_label, notebook_count,
                     workspace_root=None, mode_key=None):
            super().__init__(classes="cct-dashboard")
            self._logo_lines = logo_lines
            self._version = version
            self._model_label = model_label
            self._notebook_count = notebook_count
            self._workspace_root = workspace_root
            self._mode_key = mode_key
            self._ai_state = None   # live state text pushed by CCTApp
            self._last_resize_w = None  # (width, height) of last handled resize
            self._manual_override_tier = None
            self._greeting_offset = 0
            self._scene_tick = 0
            self._walk_step = 0
            self._walk_done = False
            self._sky_timer = None
            self._cursor_pose = None
            self._click_mood = None
            self._click_mood_timer = None
            self._mascot_screen_xy = None
            self._sky_bg_cache_key = None
            self._sky_bg_cache = None

        def _get_viewport_size(self):
            w = 0
            h = 0
            # ALWAYS prefer WelcomeDashboard's own live content width so opening/closing
            # the Explorer sidebar shrinks the sky hero immediately with ZERO line-wrap shredding!
            try:
                if getattr(self, "is_attached", False):
                    cr = getattr(self, "content_region", None)
                    sz = getattr(self, "size", None)
                    if cr and cr.width > 0:
                        w = int(cr.width)
                    elif sz and sz.width > 0:
                        w = int(sz.width)
                    if cr and cr.height > 0:
                        h = int(cr.height)
                    elif sz and sz.height > 0:
                        h = int(sz.height)
            except Exception:
                pass
            p = getattr(self, "parent", None)
            if p is not None:
                p_cr = getattr(p, "content_region", None)
                p_sz = getattr(p, "size", None)
                pw = (p_cr.width if p_cr and p_cr.width > 0 else 0) or (p_sz.width if p_sz and p_sz.width > 0 else 0)
                ph = (p_cr.height if p_cr and p_cr.height > 0 else 0) or (p_sz.height if p_sz and p_sz.height > 0 else 0)
                if pw > 0:
                    w = min(w, int(pw)) if w > 0 else int(pw)
                if ph > 0:
                    h = min(h, int(ph)) if h > 0 else int(ph)
                try:
                    chat_col = p.parent
                    if chat_col is not None:
                        cc_reg = getattr(chat_col, "content_region", None) or getattr(chat_col, "region", None)
                        if cc_reg and cc_reg.width > 0:
                            w = min(w, int(cc_reg.width)) if w > 0 else int(cc_reg.width)
                        if cc_reg and cc_reg.height > 0:
                            comp = chat_col.query_one("#cct-composer")
                            comp_h = getattr(comp, "_explicit_height", None) or (comp.region.height if getattr(comp, "region", None) and comp.region.height > 0 else 5)
                            avail_h = max(10, int(cc_reg.height) - int(comp_h) - 2)
                            h = min(h, avail_h) if h > 0 else avail_h
                except Exception:
                    pass

            if not w or not h:
                try:
                    if getattr(self, "is_attached", False):
                        app = getattr(self, "app", None)
                        if app and getattr(app, "size", None):
                            w = w or app.size.width
                            h = h or max(1, app.size.height - 8)
                except Exception:
                    pass

            return (max(24, int(w or 80)), max(10, int(h or 24)))

        def force_reflow(self):
            """Force full hero + responsive card re-render after sidebar toggle/resize."""
            self._last_resize_w = None
            self.on_resize(event=None)

        # ----------------------------------------------------- artwork --
        def _art_lines(self):
            """Pick one of the 15 responsive layout variants of the CAT wordmark logo
            that perfectly matches the live viewport width and height. Never overflows."""
            if self._manual_override_tier is not None:
                idx = max(0, min(len(RESPONSIVE_LOGO_TIERS) - 1, self._manual_override_tier))
                return list(RESPONSIVE_LOGO_TIERS[idx]["art"])

            w, h = self._get_viewport_size()
            _key, lines = select_logo(w, h)
            return lines

        def _art_markup(self):
            """Large CAT word art with a restrained top-to-bottom mode-
            gradient tint (blended toward black in LIGHT mode so it stays
            readable on white). Rendered as plain styled text inside a
            Static — no input widget underneath, so it can never inherit
            a selection/highlight background."""
            w, h = self._get_viewport_size()
            override_key = None
            if self._manual_override_tier is not None:
                idx = max(0, min(len(RESPONSIVE_LOGO_TIERS) - 1, self._manual_override_tier))
                override_key = RESPONSIVE_LOGO_TIERS[idx].get("key")
            return wordmark_markup(w, h, variant_override=override_key)

        def set_logo_variant(self, idx):
            """Manually override responsive tier (0-4), or pass None to return to auto."""
            if idx is None:
                self._manual_override_tier = None
            else:
                self._manual_override_tier = max(0, min(len(RESPONSIVE_LOGO_TIERS) - 1, int(idx)))
            try:
                self.query_one("#cct-empty-art", Static).update(self._render_hero_scene())
            except Exception:
                pass

        def cycle_logo_variant(self):
            """Cycle through responsive layout tiers."""
            curr = self._manual_override_tier if self._manual_override_tier is not None else 0
            next_idx = (curr + 1) % len(RESPONSIVE_LOGO_TIERS)
            self.set_logo_variant(next_idx)

        # Remove duplicate early on_click (merged below into ONE unified click handler!)

        def _ready_markup(self):
            faint = theme_css.current_hex("text-faint")
            muted = theme_css.current_hex("text-muted")
            success = theme_css.current_hex("success")
            try:
                from .cat_agent import mode_label_for
                from .. import ai_modes as _am
                label = mode_label_for(self._mode_key or _am.current_mode())
            except Exception:
                label = "CAT Agent"
            return (f"[{success}]\u25cf[/] [{muted} b]{label}[/] "
                    f"[{faint}]ready \u00b7 type to start, / for commands[/]")

        def _ai_status_markup(self):
            """High-contrast, vibrant AI STATUS & Ready line popping crisply over voxel dirt."""
            try:
                bg_hex = theme_css.current_hex("app-background") or "#1e1e24"
                r0, g0, b0 = _hex_to_rgb(bg_hex)
                is_dark = (0.299 * r0 + 0.587 * g0 + 0.114 * b0) < 140
            except Exception:
                is_dark = True
            try:
                from .. import aicore as _aicore
                cfg = _aicore.load_config() or {}
            except Exception:
                cfg = {}
            provider = cfg.get("provider")
            model = cfg.get("model") or ""
            if is_dark:
                dot_ok, dot_warn = "#4ade80", "#fbbf24"
                lbl_c, sep_c, mod_c, state_c = "#fde68a", "#cbd5e1", "#f8fafc", "#5eead4"
            else:
                dot_ok, dot_warn = "#15803d", "#b45309"
                lbl_c, sep_c, mod_c, state_c = "#92400e", "#475569", "#0f172a", "#0f766e"
            if not provider:
                return (f"[{dot_warn}]\u25cb[/] [{lbl_c} b]AI STATUS[/] "
                        f"[{sep_c}]\u2014[/] [{mod_c}]not configured \u00b7 run /model[/]")
            state = self._ai_state or "Ready"
            return (f"[{dot_ok}]\u25cf[/] [{lbl_c} b]AI STATUS[/] "
                    f"[{sep_c}]\u2014[/] [{mod_c} b]{provider} {model}[/] "
                    f"[{sep_c}]\u00b7[/] [{state_c} b]{state}[/]")

        def _render_hero_scene(self):
            """Edge-to-edge, theme-reactive animated sky banner spanning 100% width
            with clouds, moon, stars, grass turf, particles, walking Kitty & CAT logo."""
            w, h = self._get_viewport_size()
            # Full 100% live pane width — seamless wall-to-wall sky in fullscreen & Explorer open!
            cw = max(28, int(w))
            logo_lines = self._art_lines()
            logo_w = max((len(ln) for ln in logo_lines), default=0)
            show_mascot = cw >= 32
            mascot_w = 12 if show_mascot else 0
            gap = 2 if (show_mascot and logo_w > 0) else 0
            if logo_w + mascot_w + gap + 4 > cw:
                try:
                    _k, logo_lines = select_logo(max(12, cw - mascot_w - gap - 6), h)
                    logo_w = max((len(ln) for ln in logo_lines), default=0)
                except Exception:
                    pass
            if logo_w + mascot_w + gap > cw - 2:
                show_mascot = False
                mascot_w = 0
                gap = 0
            logo_h = len(logo_lines)
            rows = max(8, min(11, logo_h + 4))
            group_w = mascot_w + gap + logo_w
            target_x = max(1, (cw - group_w) // 2)
            tick = self._scene_tick
            # Record mascot center cell for live cursor eye-tracking!
            self._mascot_local_xy = (target_x + 6, max(1, rows - 5))
            is_walking = show_mascot and not self._walk_done and self._walk_step < 18
            if is_walking:
                frac = self._walk_step / 18.0
                eased = 1.0 - (1.0 - frac) ** 3
                mx0 = int(round(-4 + (target_x + 4) * eased))
                bob = -1 if (self._walk_step % 2 == 0) else 0
                pose = "right"
            else:
                mx0 = target_x
                bob = 0
                # Click-triggered joyful reaction takes brief priority; cursor eye-tracking ALWAYS stays active!
                pose = self._click_mood or self._cursor_pose or ("happy" if (tick % 14 in (0, 1)) else "center")
            self._mascot_bbox_x = (mx0, mx0 + 12)
            return render_theme_sky_banner(
                cw,
                rows=rows,
                tick=tick,
                mode_key=self._mode_key,
                logo_lines=logo_lines,
                mascot_x=mx0,
                mascot_bob=bob,
                mascot_pose=pose,
                show_mascot=show_mascot,
                show_grass=True,
                walk_dust=is_walking,
            )

        def _render_terrain_bg(self):
            w, h = self._get_viewport_size()
            # Measure actual rendered height of foreground content so terrain fills 100%
            # behind AI status, all 4 buttons, AND all 3 cards (Recent Projects, CAT, Workspace)!
            t_rows = 0
            try:
                fg = self.query_one("#cct-dash-underground-fg")
                fr = getattr(fg, "region", None)
                if fr is not None and fr.height > 0:
                    t_rows = int(fr.height)
            except Exception:
                pass
            if t_rows <= 0:
                t_rows = max(16, min(28, h - 10))
            return render_terrain_backdrop(max(28, int(w)), rows=t_rows)

        def track_cursor(self, screen_x, screen_y):
            """Aim dashboard Kitty mascot's eyes smoothly toward the user's mouse cursor."""
            if not self.is_attached or not getattr(self, "_walk_done", False):
                return
            try:
                art = self.query_one("#cct-empty-art", Static)
                reg = getattr(art, "region", None)
                if reg is None or reg.width <= 0:
                    return
                lx, ly = getattr(self, "_mascot_local_xy", (reg.width // 2, reg.height // 2))
                mx = reg.x + lx
                my = reg.y + ly
                dx = float(screen_x) - float(mx)
                dy = float(screen_y) - float(my)
                if abs(dx) <= 4 and abs(dy) <= 2:
                    pose = "center"
                else:
                    # Aspect-corrected vertical angle (terminal cells are ~2x taller than wide!)
                    ady = dy * 2.0
                    if abs(dx) > abs(ady) * 2.0:
                        pose = "right" if dx > 0 else "left"
                    elif abs(ady) > abs(dx) * 2.0:
                        pose = "down" if ady > 0 else "up"
                    else:
                        v = "down" if ady > 0 else "up"
                        hh = "right" if dx > 0 else "left"
                        pose = f"{v}_{hh}"
                if pose != self._cursor_pose:
                    self._cursor_pose = pose
                    art.update(self._render_hero_scene())
            except Exception:
                pass

        def on_mouse_move(self, event):
            sx = getattr(event, "screen_x", None)
            sy = getattr(event, "screen_y", None)
            if sx is not None and sy is not None:
                self.track_cursor(sx, sy)

        # Smooth horizontal/vertical padding INSIDE _TerrainCard via spacer rows (never CSS padding,
        # which Textual fills with opaque background instead of calling render_line!).
        def compose(self):
            faint = theme_css.current_hex("text-faint")

            # --- Unified sky hero with voxel tree, clouds, crescent moon, stars,
            #     particles, lush grass, cursor-tracking Kitty & CAT wordmark logo ---
            with Center():
                with Vertical(id="cct-hero-row"):
                    yield Static(self._hero_mascot_markup(), id="cct-empty-mascot")
                    yield Static(self._render_hero_scene(), id="cct-empty-art")

            # --- REAL voxel DIRT -> STONES underground canvas painted directly into
            #     render_line() behind AI Status, all 4 Buttons, and all 3 Cave Sections! ---
            with _TerrainUnderground(id="cct-dash-underground"):
                yield _TerrainStatus(self._ai_status_markup(), id="cct-dash-ai-status",
                                     classes="cct-dash-line")

                with _TerrainCenter():
                    with _TerrainHorizontal(id="cct-dash-actions", classes="mode-4col"):
                        yield _QuickAction("📁 Open", "dash-open-folder")
                        yield _QuickAction("📝 New Chat", "dash-new-chat")
                        yield _QuickAction("🕘 Settings", "dash-settings")
                        yield _QuickAction("📖 Docs", "dash-docs")

                with _TerrainCenter():
                    with _TerrainHorizontal(id="cct-dash-columns", classes="mode-3col"):
                        with _TerrainCard(id="cct-dash-col-projects", classes="cct-dash-col cct-dash-card-3d"):
                            yield _CaveStatic("", classes="cct-cave-pad")
                            yield _CaveStatic("[b]Recent Projects[/b]", id="cct-dash-title-recent", classes="cct-dash-col-title")
                            try:
                                recent = projects.recent()
                                try:
                                    _, vh = self._get_viewport_size()
                                    max_p = 2 if vh < 28 else 4
                                except Exception:
                                    max_p = 2
                                recent = recent[:max_p]
                            except Exception:
                                recent = []
                            if recent:
                                for p in recent:
                                    raw_p = os.path.basename(p.rstrip(os.sep)) or p
                                    p_short = (raw_p[:19] + "…") if len(raw_p) > 20 else raw_p
                                    yield _CaveStatic(f"  📁 {p_short}", classes="cct-dash-row")
                            else:
                                yield _CaveStatic(f"[{faint}]  No projects opened yet.[/]", classes="cct-dash-row")
                            yield _CaveStatic("", classes="cct-cave-pad")

                        with _TerrainCard(classes="cct-dash-col cct-dash-card-3d", id="cct-dash-col-notebooks"):
                            yield _CaveStatic("", classes="cct-cave-pad")
                            yield _CaveStatic("[b]CAT[/b]", id="cct-dash-title-cat", classes="cct-dash-col-title")
                            yield _CaveStatic(self._cat_section_markup(), id="cct-dash-cat-content")
                            yield _CaveStatic("", classes="cct-cave-pad")

                        with _TerrainCard(id="cct-dash-col-workspace", classes="cct-dash-col cct-dash-card-3d"):
                            yield _CaveStatic("", classes="cct-cave-pad")
                            yield _CaveStatic("[b]Project & Workspace[/b]", id="cct-dash-title-ws", classes="cct-dash-col-title")
                            try:
                                stats_markup = self._stats_markup()
                            except Exception as e:
                                stats_markup = (
                                    f"  [{theme_css.current_hex('text-faint')}]"
                                    f"Workspace stats unavailable: "
                                    f"{type(e).__name__}[/]")
                            yield _CaveStatic(stats_markup, id="cct-dash-stats-body")
                            yield _CaveStatic("", classes="cct-cave-pad")

        def _stats_markup(self):
            """The whole Project & Workspace column body as one concise markup
            string, formatted cleanly without long paths and with compact line
            budgeting so content is never cut off or overflows."""
            from . import theme_css
            faint = theme_css.current_hex("text-faint")
            root = self._workspace_root or os.getcwd()
            stats = project_stats.scan_workspace(root)
            branch = project_stats.git_branch(root)
            mem = project_stats.memory_usage_mb()
            cpu = project_stats.cpu_percent()
            config = aicore.load_config()

            files_str = str(stats['total_files']) if stats['total_files'] is not None else "—"

            try:
                w, vh = self._get_viewport_size()
            except Exception:
                w, vh = 80, 24

            raw_name = os.path.basename(root.rstrip(os.sep)) or root
            card_col_w = int(w / 3) if getattr(self, "_col_mode", "") == "3col" else (int(w / 2) if getattr(self, "_col_mode", "") == "2col" else w)
            max_name_len = max(11, card_col_w - 6)
            folder_name = (raw_name[:max_name_len - 1] + "…") if len(raw_name) > max_name_len else raw_name
            line1 = f"  📁 [b]{folder_name}[/]"
            line2 = f"  {project_stats.human_size(stats['total_size'])}{'+' if stats['truncated'] else ''}  \u00b7  {files_str} files"

            # In floating window / compact dashboard / side-by-side columns:
            # exactly 2 lines ensures perfect alignment with CAT and Recent Projects
            # and prevents ANY vertical expansion or clipping!
            if vh < 34 or w < 90:
                return f"{line1}\n{line2}"

            lines = [line1, line2]
            if stats.get("languages"):
                top_langs = list(stats["languages"].items())[:2]
                langs = ", ".join(f"{lang} ({n})" for lang, n in top_langs)
                if len(stats["languages"]) > 2:
                    langs += f" +{len(stats['languages']) - 2}"
                lines.append(f"  [{faint}]Lang:[/] {langs}")
            git_str = branch or "—"
            lines.append(f"  [{faint}]Git:[/] {git_str}  \u00b7  [{faint}]Mod:[/] {project_stats.human_age(stats['last_modified'])}")
            return "\n".join(lines)

        def refresh_stats(self):
            """Called from ui/app.py after an eventbus publish (file
            saved, AI reply finished, workspace opened/closed, todo
            changed) — recomputes and repaints just the stats column,
            not the whole dashboard."""
            if not self._workspace_root:
                return
            try:
                self.query_one("#cct-dash-stats-body", Static).update(self._stats_markup())
            except Exception:
                pass

        # ------------------------------------- v0.7.9.0 live state APIs --
        def _hero_mascot_markup(self, mode_key=None):
            try:
                from .cat_sprites_sheet import CAT_SHEET_HERO, sprite_to_rich_text, variant_sprite
                from .. import ai_modes as _am
                mk = mode_key or self._mode_key or _am.current_mode() or "nova"
                entry = CAT_SHEET_HERO.get("happy")
                if entry is not None:
                    return sprite_to_rich_text(variant_sprite(entry, mk))
            except Exception:
                pass
            return "🐱"

        def set_mode(self, mode_key):
            """The ACTUAL active AI mode changed: repaint hero scene and CAT section."""
            self._mode_key = mode_key
            try:
                self.query_one("#cct-empty-art", Static).update(
                    self._render_hero_scene())
                new_cat = self._cat_section_markup(mode_key=mode_key)
                self._last_cat_markup = new_cat
                self.query_one("#cct-dash-cat-content", Static).update(new_cat)
            except Exception:
                pass

        def repaint_theme(self):
            """Theme switched: re-read every color in place (light/dark safe)."""
            try:
                self.query_one("#cct-empty-art", Static).update(
                    self._render_hero_scene())
                try:
                    self.query_one("#cct-dash-underground", _TerrainUnderground).invalidate_terrain()
                except Exception:
                    pass
                self.query_one("#cct-dash-ai-status", Static).update(
                    self._ai_status_markup())
                new_cat = self._cat_section_markup(mode_key=self._mode_key)
                self._last_cat_markup = new_cat
                self.query_one("#cct-dash-cat-content", Static).update(new_cat)
            except Exception:
                pass

        def update_ai_status(self, state=None, model_label=None):
            """Live model-state line inside THIS dashboard."""
            if state is not None:
                self._ai_state = state
            if model_label is not None:
                self._model_label = model_label
            try:
                self.query_one("#cct-dash-ai-status", Static).update(
                    self._ai_status_markup())
            except Exception:
                pass

        def _cat_section_markup(self, mode_key=None, compact=None):
            try:
                fn = get_cat_routine_display
                if fn is None:
                    from .cat_greeting import get_cat_routine_display as fn
                mk = mode_key or self._mode_key
                accent = None
                if mk:
                    try:
                        from .. import ai_modes
                        accent = ai_modes.accent_hex(mk)
                    except Exception:
                        pass
                if not accent:
                    accent = theme_css.current_hex("accent")
                muted = theme_css.current_hex("text-muted")
                faint = theme_css.current_hex("text-faint")
                w, h = self._get_viewport_size()
                is_portrait = (w < 55) or (w < 75 and (w / max(1, h)) <= 1.05)
                has_ws = bool(self._workspace_root)
                col_mode = getattr(self, "_col_mode", "3col" if (w >= 92 and h >= 22 and has_ws) else ("2col" if w >= 62 else "1col"))

                if col_mode == "1col" or col_mode == "stacked":
                    c_w = max(18, w - 6)
                elif col_mode == "2col":
                    c_w = max(18, (w if has_ws else int(w / 2)) - 6)
                else:
                    c_w = max(18, (int(w / 3) if has_ws else int(w / 2)) - 6)

                if compact is None:
                    compact = (h < 25) or (c_w < 26)

                return fn(
                    offset=getattr(self, "_greeting_offset", 0),
                    accent_hex=accent,
                    text_muted_hex=muted,
                    text_faint_hex=faint,
                    mode_key=mk,
                    compact=compact,
                    card_width=c_w,
                    is_portrait=is_portrait,
                )
            except Exception:
                return "  [b]CAT[/b] > Ready."

        def on_mount(self):
            try:
                self.styles.overflow_y = "auto"
                self.styles.width = "100%"
            except Exception:
                pass
            try:
                self.set_interval(60.0, self._tick_routine_greeting)
            except Exception:
                pass
            try:
                # Calm, natural 18-step walk-in (~3.2s total), then gentle 1.4s cloud drift!
                self._sky_timer = self.set_interval(0.18, self._tick_hero_scene)
            except Exception:
                pass
            try:
                self.fit_to_viewport()
            except Exception:
                pass
            try:
                self.call_after_refresh(self._sync_terrain_height)
            except Exception:
                pass

        def _sync_terrain_height(self):
            try:
                _w, h = self._get_viewport_size()
                art = self.query_one("#cct-empty-art", Static)
                sky_h = int(getattr(art.region, "height", 10) or 10)
                # Fill remaining viewport cleanly down to the composer (zero dead blank band!)
                ug = self.query_one("#cct-dash-underground", _TerrainUnderground)
                target_min = max(16, int(h) - sky_h)
                if ug.styles.min_height is None or int(ug.styles.min_height.value) != target_min:
                    ug.styles.min_height = target_min
                ug.invalidate_terrain()
            except Exception:
                pass

        def on_unmount(self):
            for _tn in ("_sky_timer", "_click_mood_timer"):
                tm = getattr(self, _tn, None)
                if tm is not None:
                    try:
                        tm.stop()
                    except Exception:
                        pass
                    setattr(self, _tn, None)

        def _clear_click_mood(self):
            self._click_mood = None
            self._click_mood_timer = None
            try:
                if self.is_attached:
                    self.query_one("#cct-empty-art", Static).update(self._render_hero_scene())
            except Exception:
                pass

        def _tick_hero_scene(self):
            if not self.is_attached or not getattr(self, "display", True):
                return
            try:
                app = self.app
                if len(getattr(app, "screen_stack", ())) > 1:
                    return
            except Exception:
                pass
            if not self._walk_done:
                self._walk_step += 1
                if self._walk_step >= 18:
                    self._walk_done = True
                    # Transition to a super lightweight 1.4s cloud-drift timer (smooth clouds, <0.2% CPU, zero lag!)
                    if self._sky_timer is not None:
                        try:
                            self._sky_timer.stop()
                        except Exception:
                            pass
                    try:
                        self._sky_timer = self.set_interval(1.4, self._tick_hero_scene)
                    except Exception:
                        self._sky_timer = None
            self._scene_tick += 1
            try:
                cur_sz = self._get_viewport_size()
                if cur_sz != getattr(self, "_last_resize_w", None):
                    self.on_resize(event=None)
                else:
                    self.query_one("#cct-empty-art", Static).update(self._render_hero_scene())
            except Exception:
                pass

        def _tick_routine_greeting(self):
            try:
                new_markup = self._cat_section_markup()
                if new_markup != getattr(self, "_last_cat_markup", None):
                    self._last_cat_markup = new_markup
                    content = self.query_one("#cct-dash-cat-content", Static)
                    content.update(new_markup)
            except Exception:
                pass

        def on_click(self, event):
            try:
                target = getattr(event, "widget", None) or getattr(event, "target", None)
                if target is None:
                    return
                tid = getattr(target, "id", None)
                pt = getattr(target, "parent", None)
                if tid == "cct-empty-art" or getattr(pt, "id", None) == "cct-empty-art":
                    lx = getattr(event, "x", None)
                    mx0, mx1 = getattr(self, "_mascot_bbox_x", (0, 0))
                    if lx is not None and (mx0 - 1) <= int(lx) <= (mx1 + 1):
                        # Clicking Kitty triggers a random happy expression while keeping cursor tracking alive!
                        import random as _rnd
                        self._click_mood = _rnd.choice(("happy", "laugh", "love", "sparkle"))
                        prev_t = getattr(self, "_click_mood_timer", None)
                        if prev_t is not None:
                            try:
                                prev_t.stop()
                            except Exception:
                                pass
                        self._click_mood_timer = self.set_timer(1.8, self._clear_click_mood)
                        try:
                            self.query_one("#cct-empty-art", Static).update(self._render_hero_scene())
                        except Exception:
                            pass
                    else:
                        self.cycle_logo_variant()
                    return
                try:
                    col = self.query_one("#cct-dash-col-notebooks")
                except Exception:
                    col = None
                if col is not None:
                    is_inside = (target == col or target in getattr(col, "children", []))
                    if not is_inside and hasattr(target, "ancestors"):
                        is_inside = col in target.ancestors
                    if is_inside:
                        self._greeting_offset = getattr(self, "_greeting_offset", 0) + 1
                        try:
                            new_markup = self._cat_section_markup()
                            self._last_cat_markup = new_markup
                            content = self.query_one("#cct-dash-cat-content", Static)
                            content.update(new_markup)
                        except Exception:
                            pass
            except Exception:
                pass

        def on_button_pressed(self, event: Button.Pressed):
            bid = event.button.id
            if not bid:
                return
            if bid == "dash-open-folder":
                self.post_message(FileOpenRequested("__open_folder_prompt__"))
            elif bid == "dash-new-chat":
                self.post_message(CommandExecuted("/clear"))
            elif bid == "dash-settings":
                self.post_message(CommandExecuted("/settings"))
            elif bid == "dash-docs":
                self.post_message(CommandExecuted("/help"))
            elif bid == "dash-solve-kinetics":
                self.post_message(MessageSubmitted("derive the first order rate law step by step"))
            elif bid == "dash-solve-arrhenius":
                self.post_message(MessageSubmitted("derive arrhenius equation step by step"))
            elif bid == "dash-solve-nernst":
                self.post_message(MessageSubmitted("derive nernst equation step by step"))
            elif bid == "dash-solve-gibbs":
                self.post_message(MessageSubmitted("derive gibbs free energy equation step by step"))

        
        def _scroll_conv(self, delta_y: int):
            try:
                conv = self.app.query_one("#cct-conversation")
                if conv is not None and hasattr(conv, "scroll_relative"):
                    conv.scroll_relative(y=delta_y, immediate=True, animate=False)
            except Exception:
                pass

        def on_mouse_scroll_down(self, event):
            self._scroll_conv(3)
            event.stop()

        def on_mouse_scroll_up(self, event):
            self._scroll_conv(-3)
            event.stop()

        def fit_to_viewport(self):
            """Re-evaluates live viewport height/width when dimensions changed,
            ensuring zero overflow, zero card clipping, and smooth logo scaling."""
            w, h = self._get_viewport_size()
            if (w, h) == getattr(self, "_last_resize_w", None):
                return
            self.on_resize(event=None)

        def _set_display_if(self, widget, val: bool):
            if widget.display != val:
                widget.display = val

        def _sync_mode_classes(self, widget, target_classes: tuple[str, ...], all_classes: tuple[str, ...]):
            target_set = set(target_classes)
            changed = False
            for cls in all_classes:
                want = cls in target_set
                if want != widget.has_class(cls):
                    widget.set_class(want, cls, update=False)
                    changed = True
            if changed:
                widget.update_node_styles()

        def on_resize(self, event=None):
            """Terminal / pane resized: re-pick art + make actions and cards responsive
            (Adaptive grid reflow across all 4 responsive tiers).
            """
            if not self.is_attached:
                return

            w, h = self._get_viewport_size()
            key = (w, h)
            if key == getattr(self, "_last_resize_w", None):
                return
            self._last_resize_w = key

            bp = breakpoint_for(w, h)

            # 1. Update animated sky + mascot + wordmark logo scene + full-height dirt/stone terrain
            try:
                self.query_one("#cct-empty-art", Static).update(self._render_hero_scene())
            except Exception:
                pass
            self._sync_terrain_height()

            try:
                app_s = getattr(self.app, "size", None)
                app_portrait = bool(app_s and ((app_s.width < 92) or (app_s.width <= 105 and (app_s.width / max(1, app_s.height)) < 2.3)))
            except Exception:
                app_portrait = False
            is_portrait = app_portrait or (w < 55) or (w < 85 and (w / max(1, h)) < 1.15)
            is_compact_floating = (h < 16) or (w < 46)
            if is_portrait != self.has_class("is-portrait"):
                self.set_class(is_portrait, "is-portrait")

            # 2. Adjust vertical breathing room based on available height and mode
            try:
                ai_w = self.query_one("#cct-dash-ai-status", Static)
                if is_portrait:
                    self._set_display_if(ai_w, h >= 32)
                elif is_compact_floating:
                    self._set_display_if(ai_w, h >= 24)
                else:
                    self._set_display_if(ai_w, h >= 20)
            except Exception:
                pass
            # 3. Responsive Button System (4-col -> 2x2 grid -> 1-col stack)
            try:
                actions = self.query_one("#cct-dash-actions")
                btn_open = self.query_one("#dash-open-folder", Button)
                btn_chat = self.query_one("#dash-new-chat", Button)
                btn_settings = self.query_one("#dash-settings", Button)
                btn_docs = self.query_one("#dash-docs", Button)

                _action_cls = ("mode-4col", "mode-2x2", "mode-1col", "stacked")
                if w >= 74:
                    self._sync_mode_classes(actions, ("mode-4col",), _action_cls)
                    btn_open.label = "📁 Open"
                    btn_chat.label = "📝 New Chat"
                    btn_settings.label = "🕘 Settings"
                    btn_docs.label = "📖 Docs"
                elif w >= 44:
                    self._sync_mode_classes(actions, ("mode-2x2",), _action_cls)
                    btn_open.label = "📁 Open"
                    btn_chat.label = "📝 Chat"
                    btn_settings.label = "🕘 Settings"
                    btn_docs.label = "📖 Docs"
                else:  # narrow w < 44
                    self._sync_mode_classes(actions, ("mode-1col", "stacked"), _action_cls)
                    btn_open.label = "Open"
                    btn_chat.label = "Chat"
                    btn_settings.label = "Settings"
                    btn_docs.label = "Docs"
            except Exception:
                pass

            # 4. Responsive Card System: 3 columns -> 2 columns -> 1 column stack
            try:
                columns = self.query_one("#cct-dash-columns")
                col_projects = self.query_one("#cct-dash-col-projects")
                col_workspace = self.query_one("#cct-dash-col-workspace")
                col_notebooks = self.query_one("#cct-dash-col-notebooks")

                # Hide Recent Projects & Project & Workspace ONLY in portrait mode
                # AND switch container to mode-portrait-single so CAT fills full width!
                if is_portrait:
                    self._set_display_if(col_projects, False)
                    self._set_display_if(col_workspace, False)
                    self._set_display_if(col_notebooks, True)
                    col_mode = "portrait-single"
                else:
                    self._set_display_if(col_projects, True)
                    self._set_display_if(col_workspace, True)
                    self._set_display_if(col_notebooks, True)
                    if w >= 70 and h >= 16:
                        col_mode = "3col"
                    elif w >= 48 and h >= 14:
                        col_mode = "2col"
                    else:
                        col_mode = "1col"

                _col_cls = ("mode-portrait-single", "mode-floating-single", "mode-3col", "mode-2col", "mode-1col", "stacked")
                want_col_cls = (f"mode-{col_mode}", "stacked") if col_mode == "1col" else (f"mode-{col_mode}",)
                self._sync_mode_classes(columns, want_col_cls, _col_cls)

                self._col_mode = col_mode

                # Dynamic card title formatting: prevent single-letter wrap ("Workspac\ne")
                card_col_w = max(24, w - 4) if col_mode in ("portrait-single", "1col") else (int(w / 3) if col_mode == "3col" else int(w / 2))
                try:
                    title_ws = self.query_one("#cct-dash-title-ws", Static)
                    title_ws.update("[b]Project & Workspace[/b]" if card_col_w >= 26 else "[b]Workspace[/b]")
                except Exception:
                    pass
                try:
                    title_rec = self.query_one("#cct-dash-title-recent", Static)
                    title_rec.update("[b]Recent Projects[/b]" if card_col_w >= 24 else "[b]Projects[/b]")
                except Exception:
                    pass
                try:
                    cat_content = self.query_one("#cct-dash-cat-content", Static)
                    cat_content.update(self._cat_section_markup())
                except Exception:
                    pass
                try:
                    stats_body = self.query_one("#cct-dash-stats-body", Static)
                    stats_body.update(self._stats_markup())
                except Exception:
                    pass
            except Exception:
                pass

else:
    WelcomeDashboard = None
