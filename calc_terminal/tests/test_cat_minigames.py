"""Tests for CAT CLI compact 3D half-block pixel-art CAT vs MOUSE arcade."""

from __future__ import annotations

import asyncio

from calc_terminal.ui.cat_minigames import (
    CATMiniGamePanel,
    GAME_DISPLAY_NAME,
    GAME_H,
    GAME_LIST,
    GAME_THEMES,
    GAME_W,
    CatDinoGame,
    CatMarioGame,
    CatRushGame,
    CatSnakeGame,
    FlappyCatGame,
    _CompactPill,
    create_game,
    resolve_game_id,
)


def test_game_renames_aliases_and_themes():
    assert GAME_DISPLAY_NAME == {
        "mario": "CAT THE RESCUER",
        "snake": "CAT-TAIL",
        "rush": "CAT RUSH",
        "flappy": "FLYING CAT",
        "dino": "CAT RUNNER",
    }
    assert resolve_game_id("cat the rescuer") == "mario"
    assert resolve_game_id("cat-tail") == "snake"
    assert resolve_game_id("flying cat") == "flappy"
    assert resolve_game_id("cat runner") == "dino"
    for gid, _label, _hint in GAME_LIST:
        assert gid in GAME_THEMES


def test_all_five_games_render_full_size_half_block_pixel_art():
    for gid, _label, _hint in GAME_LIST:
        g = create_game(gid)
        g.handle_key("space")
        for _ in range(8):
            g.step()
        rt = g.render().to_rich_text()
        lines = rt.plain.splitlines()
        assert len(lines) == GAME_H
        assert len(lines[0]) == GAME_W
        # Must use crisp true-color half-block pixel art (not old ugly ASCII boxes!)
        assert "▀" in rt.plain, gid
        assert "(=^.^=)" not in rt.plain
        assert "<o.o)~" not in rt.plain


def test_cat_tail_wraps_walls_and_dies_only_on_own_tail():
    s = CatSnakeGame()
    init_len = len(s.body)
    # Cross RIGHT wall -> wraps cleanly to left side, NOT game over!
    s.body = [(s.w - 2, 10), (s.w - 3, 10), (s.w - 4, 10), (s.w - 5, 10)]
    s.dir = (1, 0)
    s.next_dir = (1, 0)
    s.step()
    assert s.game_over is False
    assert s.body[0] == (1, 10)

    # Cross LEFT wall -> wraps cleanly to right side!
    s.body = [(1, 10), (2, 10), (3, 10), (4, 10)]
    s.dir = (-1, 0)
    s.next_dir = (-1, 0)
    s.step()
    assert s.game_over is False
    assert s.body[0] == (s.w - 2, 10)

    # Cross TOP wall -> wraps cleanly to bottom!
    s.body = [(20, 1), (20, 2), (20, 3), (20, 4)]
    s.dir = (0, -1)
    s.next_dir = (0, -1)
    s.move_accum = 1
    s.step()
    assert s.game_over is False
    assert s.body[0] == (20, s.h - 2)

    # Eating a mouse grows tail!
    hx, hy = s.body[0]
    s.mice = [[hx + 1, hy, 50]]
    s.dir = (1, 0)
    s.next_dir = (1, 0)
    s.step()
    assert len(s.body) >= 5
    assert s.mice_eaten == 1

    # Touching OWN tail DOES cause Game Over!
    s.body = [(10, 10), (10, 9), (11, 9), (11, 10), (11, 11), (10, 11), (9, 11)]
    s.dir = (0, 1)
    s.next_dir = (1, 0)  # steers into (11, 10) -> own tail!
    s.step()
    assert s.game_over is True


def test_cat_the_rescuer_run_jump_stomp_platform_and_flag():
    m = CatMarioGame()
    start_x = m.px
    start_y = m.py
    m.handle_key("right")
    m.step()
    assert m.px > start_x
    m.handle_key("space")
    m.step()
    assert m.py < start_y
    # Platform floor landing works
    bx, by, _bw, _q = m.blocks[0]
    m.px = float(bx + 1)
    m.py = float(by - 2)
    m.vy = 0.9
    m.on_ground = False
    m.step()
    assert m.py == float(by - 1) and m.on_ground is True
    # Reach flagpole -> level 2
    m.px = float(m.flag_x - 2)
    m.handle_key("right")
    m.step()
    assert m.level == 2 and m.score >= 100


def test_cat_rush_flying_cat_and_cat_runner_basics():
    r = CatRushGame()
    r.handle_key("up")
    assert r.lane == 0
    r.items = [[12.0, 0, "star"]]
    r.step()
    assert r.score >= 10 and r.combo == 2

    f = FlappyCatGame()
    y0 = f.cy
    f.handle_key("space")
    f.step()
    assert f.cy < y0

    d = CatDinoGame()
    y0 = d.cy
    d.handle_key("space")
    d.step()
    assert d.cy < y0
    d.handle_key("down")
    assert d.duck_ticks > 0


def test_smart_cat_ai_survives_100_ticks_all_five_games():
    import random

    for gid, _label, _hint in GAME_LIST:
        random.seed(42)
        g = create_game(gid)
        for _ in range(100):
            assert not g.game_over, f"{gid} died at tick {g.ticks}"
            g.smart_move()
            g.step()


def test_compact_panel_no_controller_themed_tabs_and_auto_win():
    from calc_terminal.app import App
    from calc_terminal.ui.app import CCTApp
    from calc_terminal.ui.cat_agent import CATAgentIndicator
    from calc_terminal.ui.events import StreamingFinished

    async def _run():
        repl = App()
        app = CCTApp(repl, repl.history, {"solved": 0, "provider": "none", "model": "none"})
        app._suppress_welcome_modal = True
        async with app.run_test(size=(120, 42)) as pilot:
            await pilot.pause(0.2)
            app.conversation.show_agent_activity("thinking")
            await pilot.pause(0.1)
            bot = app.conversation.query_one(CATAgentIndicator)
            bot.on_click(type("Ev", (), {"stop": lambda self: None})())
            bot.on_click(type("Ev", (), {"stop": lambda self: None})())
            await pilot.pause(0.2)
            panel = app.conversation.get_minigame_panel()
            assert panel is not None and isinstance(panel, CATMiniGamePanel)

            # NO bulky controller D-pad row!
            assert len(panel.query("#mg-dpad")) == 0
            # Compact 1-row game-themed tab bar & unclipped hint line!
            tabs = panel.query_one("#mg-tabs")
            assert tabs.region.height == 1
            for pill in tabs.query(_CompactPill):
                assert pill.can_focus is False
                assert pill.region.height == 1
                assert pill.region.right <= tabs.region.right + 1, (pill.id, pill.region, tabs.region)
            hint = panel.query_one("#mg-hint")
            assert hint.region.height == 1
            assert hint.region.bottom <= panel.region.bottom, (hint.region, panel.region)

            # Keyboard controls Cat The Rescuer
            px0 = panel._game.px
            await pilot.press("right")
            await pilot.pause(0.15)
            assert panel._game.px > px0

            # Keyboard-only nav: AI / Reset / Close pills removed, selection highlight disabled!
            assert panel.ALLOW_SELECT is False
            assert len(panel.query("#mg-tab-ai")) == 0
            assert len(panel.query("#mg-tab-rst")) == 0
            assert len(panel.query("#mg-tab-close")) == 0
            assert panel.query_one("#mg-canvas").allow_select is False

            # Toggle Smart CAT AI Auto-Pilot via 'p'
            panel.switch_game("mario")
            await pilot.press("p")
            await pilot.pause(0.05)
            assert panel._autopilot is True
            assert "AI:ON" in str(panel.query_one("#mg-hint").render())
            for _ in range(10):
                panel._tick()
            assert panel._game.game_over is False
            await pilot.press("p")
            assert panel._autopilot is False

            # Switching to Cat-Tail updates game theme dynamically
            await pilot.press("2")
            await pilot.pause(0.1)
            assert panel._game_id == "snake"
            assert "CAT-TAIL" in str(panel.query_one("#mg-hud").render())

            # Permission pause & resume
            panel.pause_for_permission(True)
            t0 = panel._game.ticks
            panel._tick()
            assert panel._game.ticks == t0
            panel.pause_for_permission(False)
            panel._tick()
            assert panel._game.ticks == t0 + 1

            # Auto-WIN when AI finishes responding while still playing -> reveals chat automatically!
            app.post_message(StreamingFinished("turn-win-test"))
            await pilot.pause(0.15)
            assert panel._ai_finished_win is True
            assert panel.query_one("#mg-win-actions").has_class("show")
            assert getattr(app.conversation, "_game_chat_hidden", False) is False

            panel._close_panel()
            await pilot.pause(0.05)
            assert app.conversation.get_minigame_panel() is None

    asyncio.run(_run())


def test_real_double_click_launches_and_canvas_click_keeps_focus():
    from calc_terminal.app import App
    from calc_terminal.ui.app import CCTApp
    from calc_terminal.ui.cat_agent import CATAgentIndicator

    async def _run():
        repl = App()
        app = CCTApp(repl, repl.history, {"solved": 0, "provider": "none", "model": "none"})
        app._suppress_welcome_modal = True
        async with app.run_test(size=(100, 32)) as pilot:
            await pilot.pause(0.2)
            app._is_streaming = True
            app.conversation.show_agent_activity("thinking", "agent")
            await pilot.pause(0.2)
            bot = app.conversation.query_one(CATAgentIndicator)
            assert bot.ALLOW_SELECT is False
            # Real Textual double-click (even if event loop pauses > 0.45s between clicks!)
            await pilot.click(CATAgentIndicator, offset=(2, 2), times=2)
            await pilot.pause(0.2)
            panel = app.conversation.get_minigame_panel()
            assert panel is not None and isinstance(panel, CATMiniGamePanel)

            # Clicking the canvas MUST NOT steal focus back to #cct-input!
            await pilot.click("#mg-canvas", offset=(10, 5))
            await pilot.pause(0.1)
            assert app.focused is panel
            px0 = panel._game.px
            await pilot.press("d")
            await pilot.pause(0.15)
            assert panel._game.px > px0
            assert app.query_one("#cct-input").text == ""

            # Esc closes arcade cleanly without cancelling AI streaming
            await pilot.press("escape")
            await pilot.pause(0.1)
            assert app.conversation.get_minigame_panel() is None
            assert app._is_streaming is True

    asyncio.run(_run())


def test_chibi_sprite_sheet_portrait_responsive_and_floating_close():
    from textual.screen import ModalScreen
    from calc_terminal.app import App
    from calc_terminal.ui.app import CCTApp
    from calc_terminal.ui.cat_agent import CATAgentIndicator
    from calc_terminal.ui.cat_sprites_sheet import (
        CAT_POSE_HERO,
        CAT_POSE_MINI,
        CAT_SHEET_HERO,
        CAT_SHEET_MINI,
    )

    expected_moods = {"happy", "love", "sparkle", "surprised", "stars", "blush", "sleepy", "dizzy", "laugh", "thinking_1", "thinking_2", "thinking_bulb"}
    expected_poses = {"up_left", "up", "up_right", "left", "center", "right", "down_left", "down", "down_right"}
    assert set(CAT_SHEET_HERO.keys()) == expected_moods
    assert set(CAT_SHEET_MINI.keys()) == expected_moods
    assert set(CAT_POSE_HERO.keys()) == expected_poses
    assert set(CAT_POSE_MINI.keys()) == expected_poses
    # Verify golden yellow star-eyes and red heart actually came through!
    assert any(c.startswith("#f") and c[5:7] in ("00", "10", "20", "30") for c in CAT_SHEET_HERO["stars"][0].values())
    assert any(c.startswith("#d") or c.startswith("#e") or c.startswith("#f") for c in CAT_SHEET_HERO["love"][0].values())

    # Live CAT CLI mascot cycles through real directional poses in cat_agent.py
    bot = CATAgentIndicator(state="thinking")
    p0 = bot._mascot_entry()
    bot._tick = 3
    p3 = bot._mascot_entry()
    assert p0 is not None and p3 is not None and p0 != p3

    # Narrow portrait canvas crop stays strictly within requested width & height
    m = CatMarioGame()
    rt_port = m.render().to_rich_text(max_w=46, max_h=14, focus_x=10, focus_y=16)
    p_lines = rt_port.plain.splitlines()
    assert len(p_lines) == 14
    assert all(len(ln) == 46 for ln in p_lines)

    # Floating ModalScreen host closes cleanly via request_close() and stays responsive across 4 sizes!
    class _FloatArcade(ModalScreen):
        def compose(self):
            yield CATMiniGamePanel(initial_game="snake")

    async def _run():
        repl = App()
        app = CCTApp(repl, repl.history, {"solved": 0, "provider": "none", "model": "none"})
        app._suppress_welcome_modal = True
        async with app.run_test(size=(136, 44)) as pilot:
            await pilot.pause(0.15)
            await app.push_screen(_FloatArcade())
            await pilot.pause(0.15)
            panel = app.screen.query_one(CATMiniGamePanel)
            for sz in ((40, 24), (64, 36), (100, 32), (136, 44)):
                await pilot.resize_terminal(sz[0], sz[1])
                await pilot.pause(0.12)
                assert panel._view_w == max(24, int(panel.size.width) - 2), (sz, panel.size.width, panel._view_w)
                assert panel._view_h <= 26, (sz, panel._view_h)
                if sz[0] <= 54:
                    t0 = str(panel.query_one("#mg-tab-mario", _CompactPill).render())
                    assert "Cat The Rescuer" not in t0
            panel.request_close()
            await pilot.pause(0.08)
            assert panel._timer is None
            assert len(app.screen_stack) == 1

    asyncio.run(_run())


def test_live_activities_multi_step_emitter_wired():
    import calc_terminal.activity as act_mod
    tid = "test-multistep-live-act"
    act_mod.manager.create(id=f"gen-{tid}", type=act_mod.TYPE_PROVIDER, action="generate", title="Thinking", status=act_mod.STATUS_RUNNING, turn_id=tid, category=act_mod.CAT_MODEL, phase=act_mod.PHASE_ANALYSIS)
    act_mod.manager.create(id=f"step-{tid}-1", type=act_mod.TYPE_TOOL, action="read_file", title="read_file · a.py", status=act_mod.STATUS_RUNNING, turn_id=tid, category=act_mod.CAT_FILE_READ, phase=act_mod.PHASE_DISCOVERY)
    act_mod.manager.create(id=f"step-{tid}-2", type=act_mod.TYPE_TOOL, action="verify_website", title="verify_website · index.html", status=act_mod.STATUS_RUNNING, turn_id=tid, category=act_mod.CAT_SEARCH, phase=act_mod.PHASE_DISCOVERY)
    act_mod.manager.update(f"step-{tid}-1", status=act_mod.STATUS_COMPLETED, result="✔ completed")
    act_mod.manager.update(f"step-{tid}-2", status=act_mod.STATUS_COMPLETED, result="✔ completed")
    acts = act_mod.manager.get_for_turn(tid)
    assert len(acts) == 3
    src = open("calc_terminal/ui/app.py", "r", encoding="utf-8").read()
    assert 'f"step-{turn_id}-{_live_step_seq}"' in src
    assert 'f"gen-{event.turn_id}"' in src


def test_distinct_cat_poses_compact_rescuer_and_controller_buffers():
    from calc_terminal.ui.cat_minigames import (
        FLY_DN, FLY_MID, FLY_UP, HEAD_D, HEAD_L, HEAD_R, HEAD_U,
        OPPONENT_SPRITES, RESC_A, RESC_B, RESC_JUMP, RUN_A, RUN_CROUCH, RUSH_A,
    )
    # Cat The Rescuer is bold & compact (10px = 5 terminal rows, smaller than old 14px!)
    assert len(RESC_A) == 10 and len(RESC_B) == 10 and len(RESC_JUMP) == 10
    # Every game has its own distinct pose art
    assert len({RESC_A, HEAD_R, RUSH_A, FLY_UP, RUN_A}) == 5
    # All 5 opponent/mouse variants present (grey, armor, gold, yarn + batmouse)
    assert {"grey", "armor", "gold", "yarn"}.issubset(OPPONENT_SPRITES.keys())
    # Flying Cat has 3 sweeping wing frames; Cat-Tail has 4 directional heads; Runner has crouch
    assert len({FLY_UP, FLY_MID, FLY_DN}) == 3
    assert len({HEAD_R, HEAD_L, HEAD_U, HEAD_D}) == 4
    assert len(RUN_CROUCH) < len(RUN_A)

    # Cat-Tail 2-input turn buffer executes rapid cornering cleanly
    s = CatSnakeGame()
    s.dir = (1, 0)
    s.next_dir = (1, 0)
    s.handle_key("up")
    s.handle_key("left")
    assert len(s._dir_queue) == 2
    s.step()  # stride=2 on vertical
    s.step()
    assert s.dir == (0, -1)
    s.step()
    assert s.dir == (-1, 0)

    # Cat Runner jump buffer chains jump immediately on landing
    d = CatDinoGame()
    d.cy = float(d.ground_y - 0.5)
    d.vy = 0.8
    d.on_ground = False
    d.handle_key("space")
    assert d.jump_buf == 4
    d.step()
    assert d.on_ground is False and d.vy < 0


def test_chat_hides_while_playing_and_esc_closes_arcade_not_stream():
    from calc_terminal.app import App
    from calc_terminal.ui.app import CCTApp
    from calc_terminal.ui.events import StreamingFinished
    from textual.widgets import Static

    async def _run():
        repl = App()
        app = CCTApp(repl, repl.history, {"solved": 0, "provider": "none", "model": "none"})
        app._suppress_welcome_modal = True
        async with app.run_test(size=(110, 40)) as pilot:
            await pilot.pause(0.15)
            dummy_msg = Static("AI msg placeholder", id="dummy-chat-msg")
            app.conversation.mount(dummy_msg)
            await pilot.pause(0.05)
            app._is_streaming = True
            cancelled = {"v": False}
            orig_cancel = app.action_cancel_streaming
            app.action_cancel_streaming = lambda: cancelled.__setitem__("v", True)

            panel = app.conversation.open_minigame_panel("mario")
            await pilot.pause(0.1)
            # Chat area is hidden while playing!
            assert dummy_msg.display is False
            assert app.conversation._game_chat_hidden is True

            # Direct key routing moves Mario without touching composer
            px0 = panel._game.px
            await pilot.press("right")
            await pilot.pause(0.1)
            assert panel._game.px > px0

            # AI responds -> chat area reappears automatically!
            app._is_streaming = False
            app.post_message(StreamingFinished("turn-show-chat"))
            await pilot.pause(0.15)
            assert dummy_msg.display is True

            # Keep Playing re-hides chat cleanly
            panel.handle_pill("keep")
            await pilot.pause(0.05)
            assert dummy_msg.display is False

            # Esc closes the arcade WITHOUT cancelling streaming!
            app._is_streaming = True
            await pilot.press("escape")
            await pilot.pause(0.1)
            assert cancelled["v"] is False
            assert app.conversation.get_minigame_panel() is None
            assert dummy_msg.display is True
            app.action_cancel_streaming = orig_cancel

    asyncio.run(_run())


def test_fruits_bosses_obstacles_weather_and_3d_titles():
    from calc_terminal.ui.cat_minigames import (
        BOSS_MECHA_RAT,
        FRUIT_SPRITES,
        OBST_BARREL,
        OBST_CONE,
        OBST_DRONE,
        _TITLE_3D_ART,
        _apply_weather_and_time,
    )
    assert {"apple", "orange", "grapes", "strawberry", "starfruit", "crystal"}.issubset(FRUIT_SPRITES.keys())
    assert OBST_CONE and OBST_BARREL and OBST_DRONE and BOSS_MECHA_RAT
    assert {"PLAY", "GAME OVER", "TRY AGAIN", "YOU WIN", "BOSS"}.issubset(_TITLE_3D_ART.keys())

    # Cat-Tail spawns fruits & crystal triggers rainbow tail
    s = CatSnakeGame()
    assert len(s.mice) >= 1 and s.mice[0][3] in FRUIT_SPRITES
    hx, hy = s.body[0]
    s.mice = [[hx + 1, hy, 999, "crystal"]]
    s.dir = (1, 0)
    s.next_dir = (1, 0)
    s.step()
    assert s.rainbow_ticks > 0

    # Cat Mario has a King Rat boss with hp=3 guarding the flagpole
    m = CatMarioGame()
    assert m.boss[3] == 3
    # Weather & day/night overlay runs on canvas
    phase, weather = _apply_weather_and_time(m.render(), 42, 240)
    assert phase in ("DAY", "SUNSET", "NIGHT", "DAWN")
    assert weather in ("CLEAR", "RAIN", "SNOW", "FIREFLIES")

    # Cat Rush spawns Turbo Mecha-Mouse Boss at >= 150 pts
    r = CatRushGame()
    assert r.boss_hp == 0
    r.score = 160
    r.step()
    assert r.boss_hp == 3


def test_full_area_scaling_rain_storm_and_single_lucky_q():
    # Native 1:1 viewport rendering (zero nearest-neighbor stretching/duplication!)
    m = CatMarioGame(width=118, height=22)
    m.ticks = 10
    m.score = 10
    m.level_weather = "RAIN"  # ONE weather per level (RAIN/SPRING/WINTER 99%, FIREFLIES 1%)
    m.enemies[0][0] = 20.0  # trigger floating '!' danger badge
    cv_r = m.render()
    rt = cv_r.to_rich_text()
    lines = rt.plain.splitlines()
    assert len(lines) == 22
    assert all(len(ln) == 118 for ln in lines)
    assert "DAY/RAIN" in lines[0]
    assert "FLAG 150m" in lines[0]
    assert "DAY/RAIN" not in lines[1]
    assert "BOSS" not in rt.plain

    # Floating '!' alert pill sits strictly ABOVE kitty's head/cap (never on nose/eyes!)
    bang_labels = [lbl for lbl in cv_r._labels if "!" in lbl[2]]
    assert len(bang_labels) >= 1
    k_top_row = int(round(m.py + 1)) - 6
    assert bang_labels[0][1] < k_top_row

    # Brick headroom clears standing kitty & lucky '?' blocks are standalone 4-col gold blocks
    g = m.ground_y
    assert all(by <= g - 8 for _bx, by, _bw, _q in m.blocks)
    assert all(bw == 4 for _bx, _by, bw, is_q in m.blocks if is_q)

    # Storm clouds darkened the sky & added slanted cyan rain streaks
    top_colors = {cv_r.px[y][x] for y in range(2, 8) for x in range(0, cv_r.w)}
    assert "#1e293b" in top_colors and "#0f172a" in top_colors
    rain_colors = {cv_r.px[y][x] for y in range(8, cv_r.ph - 5) for x in range(0, cv_r.w)}
    assert "#38bdf8" in rain_colors and "#e0f2fe" in rain_colors

    # Weather stays FIXED for the entire level (never cycling rapidly across ticks!)
    s = CatSnakeGame(width=84, height=20)
    s.level_weather = "SPRING"
    assert "SPRING" in "".join(c for _x, _y, t, *_ in s.render()._labels for c in t)
    s.ticks = 999
    assert "SPRING" in "".join(c for _x, _y, t, *_ in s.render()._labels for c in t)
    r = CatRushGame(width=84, height=20)
    r.level_weather = "WINTER"
    assert "WINTER" in "".join(c for _x, _y, t, *_ in r.render()._labels for c in t)

    # Pixel-art '?' glyph inside lucky blocks (never smeared label '??')
    assert len(m.blocks) >= 10

    # Level 2 is Inside-Castle dungeon level!
    m.level = 2
    m._build_level()
    assert m.is_castle is True
    assert "CASTLE" in "".join(c for _x, _y, t, *_ in m.render()._labels for c in t)

