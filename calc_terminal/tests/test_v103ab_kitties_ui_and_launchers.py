"""Regression tests for v1.0.3ab: happy/stars faces, animated thinking mascot,
live zero-lag ThemesPanel hover preview, Personalize/Tools hover, Kitties Studio
skin tone -> agent color sync, clean dashboard, bottom-left v1.0.3ab version,
and collision-free catx/cat-cli packaging."""

from __future__ import annotations

import asyncio
import json
import os
import tomllib

from calc_terminal import ai_modes, config, identity
from calc_terminal.ui.cat_agent import CATAgentIndicator
from calc_terminal.ui.cat_sprites_sheet import (
    CAT_SHEET_HERO,
    CAT_SHEET_MINI,
    KITTY_SKIN_TONES,
    variant_sprite,
)


def test_happy_stars_and_animated_thinking_expressions():
    for table in (CAT_SHEET_HERO, CAT_SHEET_MINI):
        assert "happy" in table
        assert "stars" in table
        assert "thinking_1" in table
        assert "thinking_2" in table
        assert "thinking_bulb" in table

    # happy has crisp dark curved ^ ^ eyes (#1a0d06) and rosy cheeks (#ff8aa3)
    hp, hr = CAT_SHEET_HERO["happy"]
    colors = {v.lower() for v in hp.values()}
    assert "#1a0d06" in colors
    assert "#ff8aa3" in colors

    # stars has bright golden eyes (#ffe600) AND joyful open coral-pink mouth (#f43f5e)
    sp, _ = CAT_SHEET_HERO["stars"]
    scolors = {v.lower() for v in sp.values()}
    assert "#ffe600" in scolors
    assert "#f43f5e" in scolors

    # CATAgentIndicator thinking cycle includes the new animated expressions
    cycle = CATAgentIndicator._MASCOT_CYCLES["thinking"]
    assert "thinking_1" in cycle and "thinking_2" in cycle and "thinking_bulb" in cycle


def test_kitty_skin_tone_drives_agent_color_and_mascot_recolor():
    orig_cfg = config.load_config()
    orig_tones = dict(getattr(orig_cfg, "kitty_skin_tones", {}) or {})
    orig_mode_col = ai_modes.accent_hex("build")
    try:
        saved = ai_modes.set_kitty_skin_tone("build", "#34d399")
        assert saved == "#34d399"
        assert ai_modes.accent_hex("build") == "#34d399"
        assert ai_modes.get_kitty_skin_tone("build") == "#34d399"
        pal_mint, _ = variant_sprite(CAT_SHEET_HERO["happy"], "build", skin_hex="#34d399")
        pal_pink, _ = variant_sprite(CAT_SHEET_HERO["happy"], "build", skin_hex="#f472b6")
        assert pal_mint != pal_pink
        assert len(KITTY_SKIN_TONES) >= 10
    finally:
        ai_modes.set_mode_color("build", orig_mode_col)
        c = config.load_config()
        c.kitty_skin_tones = orig_tones
        config.save_config(c)


def test_version_v103ab_and_collision_free_catx_packaging():
    assert identity.APP_VERSION == "1.0.3ab"

    with open("pyproject.toml", "rb") as f:
        pyp = tomllib.load(f)
    assert pyp["project"]["version"] == "1.0.3a1"
    scripts = pyp["project"]["scripts"]
    assert scripts["catx"] == "calc_terminal.cli:main"
    assert scripts["cat-cli"] == "calc_terminal.cli:main"
    assert scripts["cat"] == "calc_terminal.cli:main"

    with open(os.path.join("packages", "cat-cli", "package.json"), "r", encoding="utf-8") as f:
        npm_pkg = json.load(f)
    assert npm_pkg["version"] == "1.0.3-ab"
    assert npm_pkg["bin"]["catx"] == "bin/cat.js"
    assert npm_pkg["bin"]["cat-cli"] == "bin/cat.js"
    assert npm_pkg["bin"]["cat"] == "bin/cat.js"

    with open(os.path.join("cat-cli", "package.json"), "r", encoding="utf-8") as f:
        ext_pkg = json.load(f)
    assert ext_pkg["version"] == "1.0.3"
    assert ext_pkg["contributes"]["configuration"]["properties"]["cat.executable"]["default"] == "catx"


def test_dashboard_cleaned_bottom_left_version_only_and_theme_hover_preview():
    from calc_terminal.app import App
    from calc_terminal.ui.app import CCTApp
    from calc_terminal.ui.nav_screens import ThemesPanel
    from calc_terminal.ui.mode_colors_panel import ModeColorsPanel

    async def _run():
        repl = App()
        app = CCTApp(repl, repl.history, {"solved": 0, "provider": "none", "model": "none"})
        app._suppress_welcome_modal = True
        async with app.run_test(size=(120, 38)) as pilot:
            await pilot.pause(0.25)

            # Removed dashboard tagline/ready/suggest/center-version elements
            assert len(app.conversation.query("#cct-empty-tagline")) == 0
            assert len(app.conversation.query("#cct-empty-ready")) == 0
            assert len(app.conversation.query("#cct-empty-suggest")) == 0
            assert len(app.conversation.query("#cct-empty-version")) == 0

            # Bottom-left status corner shows version ONLY ("v1.0.3ab"), NOT "CAT v1.0.3ab"
            left_txt = str(app.query_one("#cct-status-left").render())
            assert left_txt.startswith("v1.0.3ab"), repr(left_txt)
            assert not left_txt.startswith("CAT v"), repr(left_txt)

            # ThemesPanel live hover preview updates preview card without full-app CSS refresh
            tp = ThemesPanel("cat-origin")
            await app.push_screen(tp)
            await pilot.pause(0.1)
            tp.preview_theme("dracula")
            await pilot.pause(0.05)
            assert "dracula" in str(tp.query_one("#themes-preview-sample").render()).lower()
            tp.dismiss(None)
            await pilot.pause(0.05)

            # Kitties Studio displays mascot hero + 12 skin tone swatches
            mp = ModeColorsPanel()
            await app.push_screen(mp)
            await pilot.pause(0.15)
            assert mp.query_one("#mcc-hero-mascot") is not None
            assert len(mp.query(".mcc-preset")) == 12
            mp.dismiss(None)
            await pilot.pause(0.05)

    asyncio.run(_run())


def test_personalize_and_tools_hover_css_theme_safe():
    pc_src = open("calc_terminal/ui/personalize_center.py", "r", encoding="utf-8").read()
    tc_src = open("calc_terminal/ui/theme_css.py", "r", encoding="utf-8").read()
    assert ".pc-nav-btn:hover { background: $accent 28%;" in pc_src
    assert "border-left: thick $accent;" in pc_src
    assert "Button.cct-tools-action-btn:hover" in tc_src
    assert "color: $app-background;" in tc_src
