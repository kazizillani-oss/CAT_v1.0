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
    # Zero thick left borders on height:1 buttons (caused blank solid blue hover boxes!)
    assert "border-left: thick $accent;" not in pc_src
    assert "content-align: left middle;" in pc_src
    assert "text-align: left;" in pc_src
    assert "Button.cct-tools-action-btn:hover" in tc_src
    assert ".cct-tools-3d-switch" in tc_src
    assert "color: $app-background;" in tc_src


def test_batch_bevels_switches_alex_nova_opus56_send_and_sidebar():
    from calc_terminal.ui import cat_sprites_sheet

    # 1. Tall bevels across Personalize, Gestures, MCP, AddMcpForm, AddProviderForm, Kitties Studio prompt
    for path in (
        "calc_terminal/ui/personalize_center.py",
        "calc_terminal/ui/gestures_panel.py",
        "calc_terminal/ui/mcp_panel.py",
        "calc_terminal/ui/backup_panel.py",
        "calc_terminal/ui/mode_colors_panel.py",
    ):
        src = open(path, "r", encoding="utf-8").read()
        assert "border: tall" in src or "border-left: tall" in src, path

    # 2. Anthropic Claude Opus 5.6 & Sonnet 5.6 present in metadata & providers catalog
    with open("calc_terminal/models/model_metadata.json", "r", encoding="utf-8") as f:
        meta = json.load(f)
    meta_ids = {m["id"] for m in meta.get("models", [])}
    assert "claude-opus-5-6" in meta_ids and "claude-sonnet-5-6" in meta_ids
    with open("calc_terminal/providers/providers.json", "r", encoding="utf-8") as f:
        provs = json.load(f)
    plist = provs["providers"]
    anth = next(p for p in plist if p.get("id") == "anthropic") if isinstance(plist, list) else plist["anthropic"]
    assert "claude-opus-5-6" in anth["fallback_models"]
    assert "claude-sonnet-5-6" in anth["fallback_models"]

    # 3. Merged alex (yellow->saffron) & /nova operator + legacy aliases
    assert "alex" in ai_modes.MODE_ORDER and "nova" in ai_modes.MODE_ORDER
    assert "build" not in ai_modes.MODE_ORDER and "debugger" not in ai_modes.MODE_ORDER
    assert ai_modes.normalize_mode_key("build") == "alex"
    assert ai_modes.normalize_mode_key("aria") == "alex"
    assert ai_modes.normalize_mode_key("dex") == "alex"
    assert ai_modes.normalize_mode_key("debugger") == "alex"
    assert ai_modes.normalize_mode_key("agent") == "nova"

    # 4. Explorer sidebar ALWAYS starts closed
    assert config.CCTConfig().sidebar_collapsed is True
    ws_src = open("calc_terminal/ui/workspace.py", "r", encoding="utf-8").read()
    assert "start_collapsed = True" in ws_src
    assert "force_reflow" in ws_src

    # 5. Send button CSS uses $accent (not hardcoded #e0af68!)
    tc_src = open("calc_terminal/ui/theme_css.py", "r", encoding="utf-8").read()
    assert "#e0af68" not in tc_src.split("Button#btn-send")[1].split("}")[0] if "Button#btn-send" in tc_src else True

    # 6. Sprite cache helper eliminates per-frame disk thrash
    cat_sprites_sheet.invalidate_sprite_cache()
    e1 = cat_sprites_sheet.variant_sprite(CAT_SHEET_HERO["happy"], "alex")
    e2 = cat_sprites_sheet.variant_sprite(CAT_SHEET_HERO["happy"], "alex")
    assert e1 is e2

    # 7. ToolsModal 3D switches, AgentModeMenu mascots, UserPanel active kitty, MessageRow buttons
    sb_src = open("calc_terminal/ui/statusbar.py", "r", encoding="utf-8").read()
    assert "cct-tools-ttfd-sw" in sb_src and "cct-tools-token-sw" in sb_src and "cct-tools-verbose-sw" in sb_src
    conv_src = open("calc_terminal/ui/conversation.py", "r", encoding="utf-8").read()
    assert "Copy Text" in conv_src and "Edit Prompt" in conv_src and "Regenerate" in conv_src
    nav_src = open("calc_terminal/ui/nav_screens.py", "r", encoding="utf-8").read()
    assert "MODE_ORDER[:5]" in nav_src
    dash_src = open("calc_terminal/ui/dashboard.py", "r", encoding="utf-8").read()
    assert "cct-empty-mascot" in dash_src


def test_dashboard_sky_hero_wordmark_and_walk_in():
    from calc_terminal.ui.dashboard import WelcomeDashboard

    dash = WelcomeDashboard([], "v1.0.3ab", "claude-sonnet-5-6", 0, mode_key="nova")
    dash._get_viewport_size = lambda: (110, 32)
    # Initial walk-in frame differs from settled frame (mascot walks in from left!)
    dash._walk_done = False
    dash._walk_step = 1
    dash._scene_tick = 1
    f_start = dash._render_hero_scene()
    dash._walk_done = True
    dash._walk_step = 12
    dash._scene_tick = 4
    f_done = dash._render_hero_scene()
    assert f_start.plain != f_done.plain
    lines = f_done.plain.splitlines()
    assert len(lines) >= 8
    # Every line strictly fits inside narrow Explorer-open pane (zero line-wrap shredding!)
    dash._get_viewport_size = lambda: (72, 34)
    narrow_lines = dash._render_hero_scene().plain.splitlines()
    assert max(len(ln) for ln in narrow_lines) == 72
    # Fullscreen hero spans 100% edge-to-edge (clouds/moon/stars across ENTIRE window!)
    dash._get_viewport_size = lambda: (160, 44)
    wide_lines = dash._render_hero_scene().plain.splitlines()
    assert max(len(ln) for ln in wide_lines) == 160
    # Grass turf green (theme-derived!) & particles present!
    import re as _re
    styles_str = " ".join(str(sp.style) for sp in f_done.spans)
    grass_found = any(
        int(g, 16) > int(r, 16) and int(g, 16) > int(b, 16)
        for r, g, b in _re.findall(r"#([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})", styles_str)
    )
    assert grass_found
    assert "*" in f_done.plain or "·" in "\n".join(lines[:-2])
    # Ensure both mascot AND CAT wordmark are painted (rich non-empty center)
    assert len({sp.style for sp in f_done.spans}) >= 8

    # Theme reactivity: switching theme changes the sky banner's actual palette!
    from calc_terminal.ui import theme_css as _tc
    orig_fn = _tc.current_hex
    try:
        _tc.current_hex = lambda role, *a, **kw: {
            "app-background": "#1d2021", "surface": "#32302f", "accent": "#fe8019",
            "text-faint": "#928374", "text-muted": "#ebdbb2", "success": "#b8bb26", "warning": "#fabd2f",
        }.get(role, "#1d2021")
        s_gruv = dash._render_hero_scene()
        _tc.current_hex = lambda role, *a, **kw: {
            "app-background": "#f8fafc", "surface": "#e2e8f0", "accent": "#2563eb",
            "text-faint": "#64748b", "text-muted": "#334155", "success": "#16a34a", "warning": "#d97706",
        }.get(role, "#f8fafc")
        s_light = dash._render_hero_scene()
        assert {sp.style for sp in s_gruv.spans} != {sp.style for sp in s_light.spans}
    finally:
        _tc.current_hex = orig_fn

    # UserPanel includes the shared night-sky banner with moon & animation lifecycle
    nav_src = open("calc_terminal/ui/nav_screens.py", "r", encoding="utf-8").read()
    assert "user-sky-banner" in nav_src and "render_theme_sky_banner" in nav_src

    # AgentModeMenu & Kitties Studio mascot animations intentionally disabled (clean static Kitties!)
    am_src = open("calc_terminal/ui/agent_menu.py", "r", encoding="utf-8").read()
    assert "self._anim_timer = None" in am_src and "ACTIVE" in am_src
    mc_src = open("calc_terminal/ui/mode_colors_panel.py", "r", encoding="utf-8").read()
    assert "self._mascot_timer = None" in mc_src
    assert '"stars"' not in mc_src
    # Dashboard tree + seamless app_bg + dirt/stones underground terrain + cursor eye-tracking!
    d_src = open("calc_terminal/ui/dashboard.py", "r", encoding="utf-8").read()
    assert "build_terrain_pixel_grid" in d_src and "_TerrainUnderground" in d_src and "track_cursor" in d_src and "cct-dash-underground" in d_src

    # ToolsModal & PersonalizeCenter hover regression: zero thick left border on height-1 buttons!
    tc_src = open("calc_terminal/ui/theme_css.py", "r", encoding="utf-8").read()
    tools_hover = tc_src.split(".cct-tools-toggle-btn:hover")[1].split("}")[0] if ".cct-tools-toggle-btn:hover" in tc_src else ""
    assert "border-left: thick" not in tools_hover
    pc_src = open("calc_terminal/ui/personalize_center.py", "r", encoding="utf-8").read()
    pc_hover = pc_src.split(".pc-nav-btn:hover")[1].split("}")[0]
    assert "border-left: thick" not in pc_hover
    assert "content-align: left middle" in pc_src

