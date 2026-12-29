"""Regression tests for theme hover lag fix, agent cursor/model color sync,
8 agent-colored mascot variants with accessories, Cat Rush / Flying Cat polish,
and portrait-mode dashboard CAT layout."""

from __future__ import annotations

import asyncio

from calc_terminal import ai_modes
from calc_terminal.ui import cat_cursor, theme_css
from calc_terminal.ui.cat_minigames import CatRushGame, FlappyCatGame
from calc_terminal.ui.cat_sprites_sheet import (
    AGENT_MASCOT_VARIANTS,
    CAT_POSE_HERO,
    variant_sprite,
)


def test_theme_hover_no_longer_triggers_css_thrash():
    app_src = open("calc_terminal/ui/app.py", "r", encoding="utf-8").read()
    nav_src = open("calc_terminal/ui/nav_screens.py", "r", encoding="utf-8").read()
    assert "Hovering over a theme row must NOT trigger full-app CSS swaps" in app_src
    assert "self._preview_theme = name" not in app_src
    assert "self.post_message(ThemePreviewRequested" not in nav_src


def test_agent_switch_updates_cursor_and_model_color():
    orig = ai_modes.current_mode()
    try:
        # build/aria/debugger/dex all merge into alex (yellow -> saffron gradient)
        ai_modes.set_mode("build")
        assert ai_modes.current_mode() == "alex"
        theme_css.invalidate_css_cache()
        alex_acc = ai_modes.accent_hex()
        seq_alex = cat_cursor.build_escape_sequence("paw-bar")
        assert alex_acc in seq_alex

        ai_modes.set_mode("debugger")
        assert ai_modes.current_mode() == "alex"
        assert ai_modes.accent_hex() == alex_acc

        # Switching to nova (merged /agent operator) updates cursor color distinctly
        ai_modes.set_mode("agent")
        assert ai_modes.current_mode() == "nova"
        theme_css.invalidate_css_cache()
        nova_acc = ai_modes.accent_hex()
        seq_nova = cat_cursor.build_escape_sequence("paw-bar")
        assert nova_acc in seq_nova
        assert nova_acc != alex_acc

        # Composer set_ai_mode refreshes footer model badge + app calls apply_cat_cursor
        comp_src = open("calc_terminal/ui/composer.py", "r", encoding="utf-8").read()
        app_src = open("calc_terminal/ui/app.py", "r", encoding="utf-8").read()
        assert "_render_model_badge()" in comp_src
        assert "cat_cursor.apply_cat_cursor(app=self)" in app_src
    finally:
        ai_modes.set_mode(orig)
        theme_css.invalidate_css_cache()


def test_eight_agent_mascot_variants_have_distinct_colors_and_accessories():
    # 5 core kitties (notebook, research, plan, alex, nova) + vision + multi_ai + 3 legacy aliases
    assert len(AGENT_MASCOT_VARIANTS) == 10
    assert "alex" in AGENT_MASCOT_VARIANTS and "nova" in AGENT_MASCOT_VARIANTS
    assert AGENT_MASCOT_VARIANTS["alex"].get("tint_end") is not None
    palettes = set()
    accessories = set()
    for mk in ("notebook", "research", "plan", "alex", "nova", "vision", "multi_ai"):
        cfg = AGENT_MASCOT_VARIANTS[mk]
        pal, rows = variant_sprite(CAT_POSE_HERO["center"], mk)
        assert len(rows) == 12
        assert all(len(k) == 1 and ord(k) >= 32 for k in pal.keys())
        palettes.add(tuple(sorted(pal.items())))
        accessories.add(cfg["accessory"])
    assert len(palettes) == 7
    assert len(accessories) == 7


def test_research_and_vision_variants_leave_eyes_unobstructed():
    from calc_terminal.ui.cat_sprites_sheet import CAT_POSE_MINI

    base_h_pal, base_h_rows = CAT_POSE_HERO["center"]
    base_m_pal, base_m_rows = CAT_POSE_MINI["center"]

    def _eye_coords(pal, rows):
        coords = []
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                hx = pal.get(ch)
                if hx and hx.startswith("#"):
                    r, g, b = int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16)
                    if 0.299 * r + 0.587 * g + 0.114 * b < 45 and 2 <= y <= len(rows) - 3:
                        coords.append((x, y))
        return coords

    h_eyes = _eye_coords(base_h_pal, base_h_rows)
    m_eyes = _eye_coords(base_m_pal, base_m_rows)
    assert h_eyes and m_eyes

    for mk in ("research", "vision"):
        vp, vr = variant_sprite(CAT_POSE_HERO["center"], mk)
        for x, y in h_eyes:
            assert vp.get(vr[y][x]) == base_h_pal[base_h_rows[y][x]], (mk, "hero eye covered", x, y)
        mp, mr = variant_sprite(CAT_POSE_MINI["center"], mk)
        for x, y in m_eyes:
            assert mp.get(mr[y][x]) == base_m_pal[base_m_rows[y][x]], (mk, "mini eye covered", x, y)


def test_cat_rush_no_three_lane_wall_and_flying_cat_smooth_gaps():
    import random

    random.seed(123)
    r = CatRushGame()
    for _ in range(120):
        r.smart_move()
        r.step()
        # At any spawn window near right edge, at most 2 lanes may hold mice simultaneously!
        near_mice = {it[1] for it in r.items if it[2] == "mouse" and it[0] >= r.w - 20}
        assert len(near_mice) <= 2, f"Impossible 3-lane wall spawned: {r.items}"
        assert not r.game_over

    random.seed(456)
    f = FlappyCatGame()
    prev_top = f._last_gap_top
    for _ in range(120):
        f.smart_move()
        f.step()
        assert not f.game_over
        if len(f.pipes) >= 2:
            for i in range(1, len(f.pipes)):
                if abs(f.pipes[i][0] - f.pipes[i - 1][0]) < 32:
                    assert abs(f.pipes[i][1] - f.pipes[i - 1][1]) <= 4
    assert hasattr(f, "gap_coins")


def test_portrait_dashboard_switches_cat_column_to_full_single_mode():
    from calc_terminal.app import App
    from calc_terminal.ui.app import CCTApp

    async def _run():
        repl = App()
        app = CCTApp(repl, repl.history, {"solved": 0, "provider": "none", "model": "none"})
        app._suppress_welcome_modal = True
        async with app.run_test(size=(60, 38)) as pilot:
            await pilot.pause(0.25)
            dash = app.conversation.query_one("#cct-dash-columns")
            assert dash.has_class("mode-portrait-single"), f"Classes: {dash.classes}"
            assert app.conversation.query_one("#cct-dash-col-projects").display is False
            assert app.conversation.query_one("#cct-dash-col-workspace").display is False
            assert app.conversation.query_one("#cct-dash-col-notebooks").display is True

    asyncio.run(_run())
