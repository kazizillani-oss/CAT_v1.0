"""
CAT Offline Monochrome Retro BIOS Terminal Arcade.

Bundled pure-Python standard-library arcade launched automatically by `cat curl`
when offline (DNS error, connection error, or timeout) and the user opens any
non-`cat.cli` http:// or https:// URL (including GitHub links).

Design constraints:
- Strictly monochrome black-and-white output (zero ANSI color escape codes).
- Zero third-party dependencies and zero network calls.
- Clean Ctrl+C / `q` exit that restores terminal state via `terminal_host`
  when available.
- 22 self-contained playable mini-games plus a hidden 23rd mini-game
  (ASCII Dino/Cat Offline Runner) unlocked by secret BIOS codes.
"""

from __future__ import annotations

import collections
import random
import re
import sys
import time
from typing import Callable, Dict, List, Optional, Tuple


_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_ANSI_RE = re.compile(r"\x1b(?:\][^\x07\x1b]*(?:\x07|\x1b\\)|\[[0-?]*[ -/]*[@-~]|[@-Z\\-_])")


def _clean_text(value: str, max_len: int = 120) -> str:
    """Strip ANSI/control chars from untrusted strings (e.g. blocked URLs)."""
    text = _ANSI_RE.sub("", str(value or ""))
    text = _CTRL_RE.sub("", text)
    if len(text) > max_len:
        text = text[: max_len - 3] + "..."
    return text


def _restore_terminal() -> None:
    """Best-effort terminal restoration using calc_terminal.terminal_host."""
    try:
        from calc_terminal.terminal_host import sanitize_terminal
        sanitize_terminal()
    except Exception:
        pass


def _box(title: str, lines: List[str], width: int = 76) -> str:
    """Render a monochrome double-line box."""
    inner = width - 2
    out = ["╔" + "═" * inner + "╗"]
    hdr = f" {title} "
    out.append("║" + hdr[:inner].center(inner) + "║")
    out.append("╠" + "═" * inner + "╣")
    for line in lines:
        clean = _clean_text(line, inner - 2)
        out.append("║ " + clean.ljust(inner - 2) + " ║")
    out.append("╚" + "═" * inner + "╝")
    return "\n".join(out)


ARCADE_HEADER_ART = "\n".join([
    " █████╗ ██████╗  ██████╗ █████╗ ██████╗ ███████╗",
    "██╔══██╗██╔══██╗██╔════╝██╔══██╗██╔══██╗██╔════╝",
    "███████║██████╔╝██║     ███████║██║  ██║█████╗  ",
    "██╔══██║██╔══██╗██║     ██╔══██║██║  ██║██╔══╝  ",
    "██║  ██║██║  ██║╚██████╗██║  ██║██████╔╝███████╗",
    "╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝╚═╝  ╚═╝╚═════╝ ╚══════╝",
    "▒▒▒▒▒▒░▒▒▒▒▒▒░ ▒▒▒▒▒▒░▒▒▒▒▒▒░▒▒▒▒▒▒░▒▒▒▒▒▒▒░",
])


EASTER_EGGS: Dict[str, Dict[str, str]] = {
    "00": {
        "title": "BIOS SHADOW ROM // 0x0000",
        "art": (
            "╔══════════════════════════════════════════════════════╗\n"
            "║  █▀▀▀▀█ █▀▀▀█ █▀▀▀▀█   ZERO-VECTOR DIAGNOSTIC OK     ║\n"
            "║  █ ██ █ █ █ █ █ ██ █   SECRET RUNNER [23] UNLOCKED!  ║\n"
            "║  ▀▀▀▀▀▀ ▀▀▀▀▀ ▀▀▀▀▀▀   SOLO BUILD: KAZI ZILLANI      ║\n"
            "╚══════════════════════════════════════════════════════╝"
        ),
        "message": "Zero-page ROM unlocked. Secret game #23 (CAT RUNNER) is now active.",
        "unlocks_secret": "1",
    },
    "42": {
        "title": "THE ANSWER TO LIFE, TERMINALS & CHEMISTRY",
        "art": (
            "╔══════════════════════════════════════════════════════╗\n"
            "║    ██╗  ██╗██████╗     TROPHY: DEEP THOUGHT 1979     ║\n"
            "║    ██║  ██║╚════██╗    H2O = 18.015 g/mol            ║\n"
            "║    ███████║ █████╔╝    SECRET RUNNER [23] UNLOCKED!  ║\n"
            "║    ╚════██║██╔═══╝     CO2 = 44.009 g/mol            ║\n"
            "║         ██║███████╗    C4H4O = 68.074 g/mol          ║\n"
            "╚══════════════════════════════════════════════════════╝"
        ),
        "message": "You found 42. Secret game #23 (CAT RUNNER) unlocked.",
        "unlocks_secret": "1",
    },
    "CATX": {
        "title": "CATX v1.0.0 MONOCHROME TROPHY",
        "art": (
            "╔══════════════════════════════════════════════════════╗\n"
            "║   ██████╗ █████╗ ████████╗██╗  ██╗                   ║\n"
            "║  ██╔════╝██╔══██╗╚══██╔══╝╚██╗██╔╝   FINAL v1.0.0    ║\n"
            "║  ██║     ███████║   ██║    ╚███╔╝    NO FURTHER      ║\n"
            "║  ██║     ██╔══██║   ██║    ██╔██╗    RELEASES        ║\n"
            "║  ╚██████╗██║  ██║   ██║   ██╔╝ ██╗   PLANNED         ║\n"
            "║   ╚═════╝╚═╝  ╚═╝   ╚═╝   ╚═╝  ╚═╝                   ║\n"
            "╚══════════════════════════════════════════════════════╝"
        ),
        "message": "CATX Vault Trophy! Creator: Kazi Zillani (@kazizillani-oss). Secret #23 unlocked.",
        "unlocks_secret": "1",
    },
    "KITTY": {
        "title": "SIX KITTIES ROLL CALL",
        "art": (
            "╔══════════════════════════════════════════════════════╗\n"
            "║    /\\_/\\   QALA  ·  SAGE  ·  MIRA                    ║\n"
            "║   ( o.o )  ARIA  ·  DEX   ·  NOVA                    ║\n"
            "║    > ^ <   SIX SPECIALIZED MODES STANDING BY         ║\n"
            "╚══════════════════════════════════════════════════════╝"
        ),
        "message": "All six Kitties salute you offline! Secret game #23 (CAT RUNNER) unlocked.",
        "unlocks_secret": "1",
    },
    "BIOS": {
        "title": "CAT-BIOS CREDITS & HARDWARE MANIFEST",
        "art": (
            "╔══════════════════════════════════════════════════════╗\n"
            "║  CAT-BIOS v1.0.0 · PURE B/W OFFLINE EDITION          ║\n"
            "║  AUTHOR : KAZI ZILLANI (MIT LICENSE, 2026)           ║\n"
            "║  GAMES  : 22 STANDARD + 1 HIDDEN CAT RUNNER (#23)    ║\n"
            "║  NET    : 0 BYTES · 100% LOCAL PYTHON STDLIB         ║\n"
            "╚══════════════════════════════════════════════════════╝"
        ),
        "message": "Developer credits unlocked! Secret game #23 (CAT RUNNER) is ready.",
        "unlocks_secret": "1",
    },
}


def lookup_easter_egg(code: str) -> Optional[Dict[str, str]]:
    """Return monochrome Easter egg payload for secret menu code, or None."""
    key = (code or "").strip().upper()
    return EASTER_EGGS.get(key)


def _ask(prompt: str = "> ") -> Optional[str]:
    """Read input safely; return None on EOF, Ctrl+C, or `q`."""
    try:
        val = input(prompt)
    except (EOFError, KeyboardInterrupt):
        return None
    if val.strip().lower() in ("q", "quit", "exit"):
        return None
    return val


def _show(text: str, out=None) -> None:
    stream = sys.stdout if out is None else out
    stream.write(text + ("\n" if not text.endswith("\n") else ""))
    try:
        stream.flush()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 22 Self-Contained Pure-Python Monochrome Mini-Games
# ---------------------------------------------------------------------------

def play_snake() -> None:
    w, h = 18, 10
    snake: List[Tuple[int, int]] = [(5, 5), (4, 5), (3, 5)]
    direction = (1, 0)
    food = (12, 5)
    score = 0
    dirs = {"w": (0, -1), "s": (0, 1), "a": (-1, 0), "d": (1, 0)}
    _show("[SNAKE] Controls: w/a/s/d + Enter (empty=keep dir), q=quit")
    while True:
        rows = ["┌" + "─" * w + "┐"]
        for y in range(h):
            line = ""
            for x in range(w):
                if (x, y) == snake[0]:
                    line += "@"
                elif (x, y) in snake:
                    line += "█"
                elif (x, y) == food:
                    line += "◆"
                else:
                    line += " "
            rows.append("│" + line + "│")
        rows.append("└" + "─" * w + "┘")
        rows.append(f"SCORE: {score}  LEN: {len(snake)}")
        _show("\n".join(rows))
        cmd = _ask("move [w/a/s/d/q]> ")
        if cmd is None:
            return
        c = cmd.strip().lower()
        if c in dirs and (dirs[c][0] != -direction[0] or dirs[c][1] != -direction[1]):
            direction = dirs[c]
        nx = (snake[0][0] + direction[0]) % w
        ny = (snake[0][1] + direction[1]) % h
        if (nx, ny) in snake:
            _show(f"GAME OVER — FINAL SCORE: {score}")
            return
        snake.insert(0, (nx, ny))
        if (nx, ny) == food:
            score += 10
            free = [(x, y) for x in range(w) for y in range(h) if (x, y) not in snake]
            if not free:
                _show(f"PERFECT BOARD! SCORE: {score}")
                return
            food = random.choice(free)
        else:
            snake.pop()


def play_tetris_lite() -> None:
    w, h = 10, 12
    board = [[" " for _ in range(w)] for _ in range(h)]
    shapes = [
        [(0, 0), (1, 0), (2, 0), (3, 0)],
        [(0, 0), (1, 0), (0, 1), (1, 1)],
        [(0, 0), (1, 0), (2, 0), (1, 1)],
        [(0, 0), (0, 1), (1, 1), (2, 1)],
        [(0, 0), (1, 0), (1, 1), (2, 1)],
    ]
    score = 0
    piece = [list(p) for p in random.choice(shapes)]
    px, py = 3, 0
    _show("[TETRIS-LITE] a=left d=right r=rotate s/Enter=drop w=hard drop q=quit")

    def valid(pts, ox, oy) -> bool:
        for x, y in pts:
            gx, gy = x + ox, y + oy
            if gx < 0 or gx >= w or gy < 0 or gy >= h or board[gy][gx] != " ":
                return False
        return True

    while True:
        pset = {(x + px, y + py) for x, y in piece}
        rows = ["┌" + "─" * w + "┐"]
        for y in range(h):
            rows.append("│" + "".join("▓" if (x, y) in pset else board[y][x] for x in range(w)) + "│")
        rows.append("└" + "─" * w + "┘")
        rows.append(f"LINES/SCORE: {score}")
        _show("\n".join(rows))
        cmd = _ask("cmd [a/d/r/s/w/q]> ")
        if cmd is None:
            return
        c = cmd.strip().lower()
        if c == "a" and valid(piece, px - 1, py):
            px -= 1
        elif c == "d" and valid(piece, px + 1, py):
            px += 1
        elif c == "r":
            rot = [(-y, x) for x, y in piece]
            minx = min(x for x, _ in rot)
            miny = min(y for _, y in rot)
            rot = [(x - minx, y - miny) for x, y in rot]
            if valid(rot, px, py):
                piece = [list(p) for p in rot]
        elif c == "w":
            while valid(piece, px, py + 1):
                py += 1
        if valid(piece, px, py + 1):
            py += 1
        else:
            for x, y in piece:
                board[y + py][x + px] = "█"
            kept = [r for r in board if any(ch == " " for ch in r)]
            cleared = h - len(kept)
            score += cleared * 100
            board = [[" " for _ in range(w)] for _ in range(cleared)] + kept
            piece = [list(p) for p in random.choice(shapes)]
            px, py = 3, 0
            if not valid(piece, px, py):
                _show(f"STACK FULL — FINAL SCORE: {score}")
                return


def play_pong() -> None:
    w, h = 24, 9
    py, ay = h // 2, h // 2
    bx, by, vx, vy = w // 2, h // 2, -1, 1
    p_score = a_score = 0
    _show("[PONG] w=up s=down Enter=hold q=quit (first to 5)")
    while p_score < 5 and a_score < 5:
        lines = ["┌" + "─" * w + "┐"]
        for y in range(h):
            row = []
            for x in range(w):
                if x == 1 and abs(y - py) <= 1:
                    row.append("█")
                elif x == w - 2 and abs(y - ay) <= 1:
                    row.append("▓")
                elif x == bx and y == by:
                    row.append("●")
                elif x == w // 2:
                    row.append("┆")
                else:
                    row.append(" ")
            lines.append("│" + "".join(row) + "│")
        lines.append("└" + "─" * w + "┘")
        lines.append(f"YOU {p_score} : {a_score} CPU")
        _show("\n".join(lines))
        cmd = _ask("[w/s/Enter/q]> ")
        if cmd is None:
            return
        if cmd.strip().lower() == "w":
            py = max(1, py - 1)
        elif cmd.strip().lower() == "s":
            py = min(h - 2, py + 1)
        if ay < by:
            ay = min(h - 2, ay + 1)
        elif ay > by:
            ay = max(1, ay - 1)
        bx += vx
        by += vy
        if by <= 0 or by >= h - 1:
            vy = -vy
            by = max(0, min(h - 1, by))
        if bx == 1 and abs(by - py) <= 1:
            vx = 1
            bx = 2
        elif bx == w - 2 and abs(by - ay) <= 1:
            vx = -1
            bx = w - 3
        elif bx <= 0:
            a_score += 1
            bx, by, vx = w // 2, h // 2, 1
        elif bx >= w - 1:
            p_score += 1
            bx, by, vx = w // 2, h // 2, -1
    _show("YOU WIN!" if p_score > a_score else "CPU WINS!")


def play_breakout() -> None:
    w, h = 20, 9
    bricks = {(x, y) for x in range(2, w - 2, 2) for y in range(1, 3)}
    px = w // 2
    bx, by, vx, vy = w // 2, h - 3, 1, -1
    lives = 3
    score = 0
    _show("[BREAKOUT] a=left d=right Enter=stay q=quit")
    while bricks and lives > 0:
        rows = ["┌" + "─" * w + "┐"]
        for y in range(h):
            line = ""
            for x in range(w):
                if (x, y) in bricks or (x - 1, y) in bricks:
                    line += "▓"
                elif x == bx and y == by:
                    line += "○"
                elif y == h - 1 and abs(x - px) <= 2:
                    line += "▀"
                else:
                    line += " "
            rows.append("│" + line + "│")
        rows.append("└" + "─" * w + "┘")
        rows.append(f"SCORE: {score}  BRICKS: {len(bricks)}  LIVES: {lives}")
        _show("\n".join(rows))
        cmd = _ask("[a/d/Enter/q]> ")
        if cmd is None:
            return
        c = cmd.strip().lower()
        if c == "a":
            px = max(2, px - 2)
        elif c == "d":
            px = min(w - 3, px + 2)
        bx += vx
        by += vy
        if bx <= 0 or bx >= w - 1:
            vx = -vx
            bx = max(0, min(w - 1, bx))
        if by <= 0:
            vy = 1
            by = 0
        hit = (bx, by) if (bx, by) in bricks else ((bx - 1, by) if (bx - 1, by) in bricks else None)
        if hit:
            bricks.discard(hit)
            vy = -vy
            score += 20
        elif by >= h - 1:
            if abs(bx - px) <= 2:
                vy = -1
                by = h - 2
            else:
                lives -= 1
                bx, by, vx, vy = px, h - 3, 1, -1
    _show(f"CLEARED! SCORE: {score}" if not bricks else f"GAME OVER — SCORE: {score}")


def play_space_invaders() -> None:
    w, h = 21, 9
    aliens = {(x, y) for x in range(3, w - 3, 3) for y in (1, 2)}
    ship = w // 2
    shots: List[Tuple[int, int]] = []
    ad = 1
    score = 0
    _show("[SPACE INVADERS] a=left d=right f/Enter=fire q=quit")
    while aliens:
        rows = ["┌" + "─" * w + "┐"]
        for y in range(h):
            line = ""
            for x in range(w):
                if (x, y) in aliens:
                    line += "M"
                elif (x, y) in shots:
                    line += "│"
                elif y == h - 1 and x == ship:
                    line += "▲"
                else:
                    line += " "
            rows.append("│" + line + "│")
        rows.append("└" + "─" * w + "┘")
        rows.append(f"SCORE: {score}  ALIENS: {len(aliens)}")
        _show("\n".join(rows))
        cmd = _ask("[a/d/f/q]> ")
        if cmd is None:
            return
        c = cmd.strip().lower()
        if c == "a":
            ship = max(0, ship - 1)
        elif c == "d":
            ship = min(w - 1, ship + 1)
        elif c in ("f", ""):
            shots.append((ship, h - 2))
        new_shots = []
        for sx, sy in shots:
            if (sx, sy) in aliens:
                aliens.discard((sx, sy))
                score += 50
            elif sy > 0:
                if (sx, sy - 1) in aliens:
                    aliens.discard((sx, sy - 1))
                    score += 50
                else:
                    new_shots.append((sx, sy - 1))
        shots = new_shots
        if aliens:
            min_x = min(x for x, _ in aliens)
            max_x = max(x for x, _ in aliens)
            if (ad > 0 and max_x >= w - 2) or (ad < 0 and min_x <= 1):
                ad = -ad
                aliens = {(x, y + 1) for x, y in aliens}
            else:
                aliens = {(x + ad, y) for x, y in aliens}
            if any(y >= h - 1 for _, y in aliens):
                _show(f"INVADED! FINAL SCORE: {score}")
                return
    _show(f"SECTOR CLEARED! SCORE: {score}")


def play_minesweeper() -> None:
    size, num_mines = 6, 6
    mines = set(random.sample([(r, c) for r in range(size) for c in range(size)], num_mines))
    revealed = set()
    flagged = set()

    def adj(r, c) -> int:
        return sum((r + dr, c + dc) in mines for dr in (-1, 0, 1) for dc in (-1, 0, 1))

    _show("[MINESWEEPER] Enter 'r c' to dig or 'f r c' to flag (0-5). q=quit")
    while True:
        out = ["   " + " ".join(str(c) for c in range(size))]
        for r in range(size):
            cells = []
            for c in range(size):
                if (r, c) in revealed:
                    n = adj(r, c)
                    cells.append("." if n == 0 else str(n))
                elif (r, c) in flagged:
                    cells.append("F")
                else:
                    cells.append("■")
            out.append(f" {r} " + " ".join(cells))
        _show("\n".join(out))
        if len(revealed) == size * size - num_mines:
            _show("ALL SAFE CELLS CLEARED! YOU WIN!")
            return
        cmd = _ask("cmd> ")
        if cmd is None:
            return
        parts = cmd.strip().lower().split()
        try:
            if len(parts) == 3 and parts[0] == "f":
                rc = (int(parts[1]), int(parts[2]))
                if rc in flagged:
                    flagged.remove(rc)
                else:
                    flagged.add(rc)
            elif len(parts) == 2:
                r, c = int(parts[0]), int(parts[1])
                if not (0 <= r < size and 0 <= c < size):
                    continue
                if (r, c) in mines:
                    _show("BOOM! HIT A MINE. GAME OVER.")
                    return
                q = collections.deque([(r, c)])
                while q:
                    cr, cc = q.popleft()
                    if (cr, cc) in revealed:
                        continue
                    revealed.add((cr, cc))
                    if adj(cr, cc) == 0:
                        for dr in (-1, 0, 1):
                            for dc in (-1, 0, 1):
                                nr, nc = cr + dr, cc + dc
                                if 0 <= nr < size and 0 <= nc < size and (nr, nc) not in revealed:
                                    q.append((nr, nc))
        except ValueError:
            _show("Use e.g. '2 3' or 'f 1 4'.")


def play_2048() -> None:
    grid = [[0] * 4 for _ in range(4)]

    def spawn() -> None:
        empty = [(r, c) for r in range(4) for c in range(4) if grid[r][c] == 0]
        if empty:
            r, c = random.choice(empty)
            grid[r][c] = 4 if random.random() < 0.1 else 2

    def slide(row: List[int]) -> Tuple[List[int], int]:
        vals = [x for x in row if x]
        res: List[int] = []
        pts = 0
        i = 0
        while i < len(vals):
            if i + 1 < len(vals) and vals[i] == vals[i + 1]:
                m = vals[i] * 2
                res.append(m)
                pts += m
                i += 2
            else:
                res.append(vals[i])
                i += 1
        return res + [0] * (4 - len(res)), pts

    spawn()
    spawn()
    score = 0
    _show("[2048] w/a/s/d to slide tiles, q=quit")
    while True:
        _show("\n".join("".join(f"{x:5d}" if x else "    ." for x in r) for r in grid))
        _show(f"SCORE: {score}")
        if any(2048 in r for r in grid):
            _show("REACHED 2048! YOU WIN!")
            return
        cmd = _ask("[w/a/s/d/q]> ")
        if cmd is None:
            return
        c = cmd.strip().lower()
        old = [r[:] for r in grid]
        if c == "a":
            for r in range(4):
                grid[r], p = slide(grid[r])
                score += p
        elif c == "d":
            for r in range(4):
                nr, p = slide(grid[r][::-1])
                grid[r] = nr[::-1]
                score += p
        elif c == "w":
            for col in range(4):
                nc, p = slide([grid[r][col] for r in range(4)])
                score += p
                for r in range(4):
                    grid[r][col] = nc[r]
        elif c == "s":
            for col in range(4):
                nc, p = slide([grid[r][col] for r in range(3, -1, -1)])
                score += p
                for r in range(4):
                    grid[3 - r][col] = nc[r]
        if grid != old:
            spawn()


def _ttt_winner(b: List[str]) -> Optional[str]:
    wins = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
    for i, j, k in wins:
        if b[i] != " " and b[i] == b[j] == b[k]:
            return b[i]
    return "DRAW" if " " not in b else None


def _ttt_minimax(b: List[str], turn: str) -> Tuple[int, Optional[int]]:
    w = _ttt_winner(b)
    if w == "O":
        return 1, None
    if w == "X":
        return -1, None
    if w == "DRAW":
        return 0, None
    best = -2 if turn == "O" else 2
    move = None
    for i in range(9):
        if b[i] == " ":
            b[i] = turn
            val, _ = _ttt_minimax(b, "X" if turn == "O" else "O")
            b[i] = " "
            if (turn == "O" and val > best) or (turn == "X" and val < best):
                best, move = val, i
    return best, move


def play_tictactoe() -> None:
    b = [" "] * 9
    _show("[TIC-TAC-TOE] You=X vs Unbeatable Minimax AI=O. Cells 1-9, q=quit")
    while True:
        _show(
            f" {b[0]} │ {b[1]} │ {b[2]}\n───┼───┼───\n {b[3]} │ {b[4]} │ {b[5]}\n───┼───┼───\n {b[6]} │ {b[7]} │ {b[8]}"
        )
        w = _ttt_winner(b)
        if w:
            _show("DRAW!" if w == "DRAW" else f"{w} WINS!")
            return
        cmd = _ask("cell [1-9]> ")
        if cmd is None:
            return
        try:
            idx = int(cmd.strip()) - 1
            if not (0 <= idx < 9 and b[idx] == " "):
                continue
        except ValueError:
            continue
        b[idx] = "X"
        if not _ttt_winner(b):
            _, mv = _ttt_minimax(b, "O")
            if mv is not None:
                b[mv] = "O"


def play_connect_four() -> None:
    rows, cols = 6, 7
    grid = [["." for _ in range(cols)] for _ in range(rows)]

    def drop(col: int, tok: str) -> bool:
        for r in range(rows - 1, -1, -1):
            if grid[r][col] == ".":
                grid[r][col] = tok
                return True
        return False

    def won(tok: str) -> bool:
        for r in range(rows):
            for c in range(cols):
                for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                    if all(
                        0 <= r + i * dr < rows and 0 <= c + i * dc < cols and grid[r + i * dr][c + i * dc] == tok
                        for i in range(4)
                    ):
                        return True
        return False

    _show("[CONNECT FOUR] You=X vs CPU=O. Choose column 1-7, q=quit")
    while True:
        _show("\n".join(" ".join(r) for r in grid) + "\n1 2 3 4 5 6 7")
        cmd = _ask("col [1-7]> ")
        if cmd is None:
            return
        try:
            col = int(cmd.strip()) - 1
            if not (0 <= col < cols) or not drop(col, "X"):
                continue
        except ValueError:
            continue
        if won("X"):
            _show("YOU WIN!")
            return
        valid_cols = [c for c in range(cols) if grid[0][c] == "."]
        if not valid_cols:
            _show("DRAW!")
            return
        drop(random.choice(valid_cols), "O")
        if won("O"):
            _show("CPU WINS!")
            return


def play_hangman() -> None:
    words = ["PYTHON", "TERMINAL", "QUANTUM", "BENZENE", "ORBITAL", "COMPILER", "KERNEL", "CATALYST"]
    word = random.choice(words)
    guessed = set()
    tries = 6
    _show("[HANGMAN] Guess CLI & science letters. q=quit")
    while tries > 0:
        masked = " ".join(ch if ch in guessed else "_" for ch in word)
        _show(f"WORD: {masked}   TRIES: {tries}   USED: {''.join(sorted(guessed))}")
        if all(ch in guessed for ch in word):
            _show(f"SOLVED: {word}!")
            return
        cmd = _ask("letter> ")
        if cmd is None:
            return
        ch = cmd.strip().upper()[:1]
        if not ch or not ch.isalpha() or ch in guessed:
            continue
        guessed.add(ch)
        if ch not in word:
            tries -= 1
    _show(f"OUT OF TRIES — WORD WAS {word}")


def play_wordle() -> None:
    words = ["STACK", "SHELL", "ATOMS", "LINUX", "BYTES", "ASYNC", "REACT", "CLASS", "PARSE", "TOKEN"]
    target = random.choice(words)
    _show("[WORDLE-5] Guess the 5-letter tech word in 6 tries (# exact, ? present, . miss)")
    for attempt in range(1, 7):
        cmd = _ask(f"guess {attempt}/6> ")
        if cmd is None:
            return
        g = cmd.strip().upper()
        if len(g) != 5 or not g.isalpha():
            _show("Enter exactly 5 letters.")
            continue
        marks = "".join("#" if g[i] == target[i] else ("?" if g[i] in target else ".") for i in range(5))
        _show(f"  {g}  ->  {marks}")
        if g == target:
            _show(f"CORRECT IN {attempt}!")
            return
    _show(f"TARGET WAS: {target}")


def play_number_guess() -> None:
    lo, hi = 1, 100
    secret = random.randint(lo, hi)
    _show("[BIOS BINARY SEARCH DUEL] Guess 1..100 in 7 tries.")
    for step in range(1, 8):
        cmd = _ask(f"try {step}/7> ")
        if cmd is None:
            return
        try:
            n = int(cmd.strip())
        except ValueError:
            continue
        if n == secret:
            _show(f"LOCKED ON {secret} IN {step} STEPS!")
            return
        _show("TOO LOW" if n < secret else "TOO HIGH")
    _show(f"MISS — NUMBER WAS {secret}")


def play_rpsls() -> None:
    wins = {
        "rock": ("scissors", "lizard"),
        "paper": ("rock", "spock"),
        "scissors": ("paper", "lizard"),
        "lizard": ("spock", "paper"),
        "spock": ("scissors", "rock"),
    }
    _show("[RPSLS] Choices: rock, paper, scissors, lizard, spock. q=quit")
    while True:
        cmd = _ask("pick> ")
        if cmd is None:
            return
        p = cmd.strip().lower()
        if p not in wins:
            continue
        c = random.choice(list(wins.keys()))
        if p == c:
            res = "DRAW"
        elif c in wins[p]:
            res = "YOU WIN"
        else:
            res = "CPU WINS"
        _show(f"YOU={p}  CPU={c}  =>  {res}")


def play_blackjack() -> None:
    deck = [2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10, 11] * 4
    random.shuffle(deck)

    def total(hand: List[int]) -> int:
        s = sum(hand)
        aces = hand.count(11)
        while s > 21 and aces:
            s -= 10
            aces -= 1
        return s

    player = [deck.pop(), deck.pop()]
    dealer = [deck.pop(), deck.pop()]
    _show("[BLACKJACK 21] h=hit s=stand q=quit")
    while True:
        _show(f"YOU: {player} ({total(player)})   DEALER: [{dealer[0]}, ?]")
        if total(player) > 21:
            _show("BUST! DEALER WINS.")
            return
        cmd = _ask("[h/s/q]> ")
        if cmd is None:
            return
        if cmd.strip().lower() == "h":
            player.append(deck.pop())
        elif cmd.strip().lower() == "s":
            break
    while total(dealer) < 17:
        dealer.append(deck.pop())
    pt, dt = total(player), total(dealer)
    _show(f"DEALER: {dealer} ({dt})  |  YOU: {pt}")
    if dt > 21 or pt > dt:
        _show("YOU WIN!")
    elif pt == dt:
        _show("PUSH (DRAW)")
    else:
        _show("DEALER WINS")


def play_memory_match() -> None:
    syms = list("AABBCCDDEEFF")
    random.shuffle(syms)
    shown = [False] * 12
    moves = 0
    _show("[MEMORY MATCH] Pick two slots 1-12 (e.g. '1 7'). q=quit")
    while not all(shown):
        disp = " ".join(f"[{syms[i]}]" if shown[i] else f"[{i + 1:2d}]" for i in range(12))
        _show(disp)
        cmd = _ask("pair> ")
        if cmd is None:
            return
        try:
            a, b = [int(x) - 1 for x in cmd.split()]
            if not (0 <= a < 12 and 0 <= b < 12 and a != b):
                continue
        except ValueError:
            continue
        moves += 1
        _show(f"REVEAL: #{a + 1}={syms[a]}  #{b + 1}={syms[b]}")
        if syms[a] == syms[b]:
            shown[a] = shown[b] = True
    _show(f"ALL MATCHED IN {moves} MOVES!")


def play_15_puzzle() -> None:
    board = list(range(1, 16)) + [0]
    blank = 15
    for _ in range(30):
        opts = []
        if blank % 4 > 0:
            opts.append(blank - 1)
        if blank % 4 < 3:
            opts.append(blank + 1)
        if blank >= 4:
            opts.append(blank - 4)
        if blank < 12:
            opts.append(blank + 4)
        sw = random.choice(opts)
        board[blank], board[sw] = board[sw], board[blank]
        blank = sw
    _show("[SLIDING 15-PUZZLE] Type tile number adjacent to blank. q=quit")
    goal = list(range(1, 16)) + [0]
    while board != goal:
        for r in range(4):
            _show(" ".join(f"{board[r * 4 + c]:2d}" if board[r * 4 + c] else "  " for c in range(4)))
        cmd = _ask("tile> ")
        if cmd is None:
            return
        try:
            t = int(cmd.strip())
            pos = board.index(t)
        except ValueError:
            continue
        if abs(pos // 4 - blank // 4) + abs(pos % 4 - blank % 4) == 1:
            board[blank], board[pos] = board[pos], board[blank]
            blank = pos
    _show("15-PUZZLE SOLVED!")


def play_hanoi() -> None:
    pegs: Dict[str, List[int]] = {"A": [3, 2, 1], "B": [], "C": []}
    moves = 0
    _show("[TOWERS OF HANOI] Move stack A -> C. Input like 'A C'. q=quit")
    while pegs["C"] != [3, 2, 1]:
        _show(f"A: {pegs['A']}  |  B: {pegs['B']}  |  C: {pegs['C']}   MOVES: {moves}")
        cmd = _ask("from to> ")
        if cmd is None:
            return
        parts = cmd.upper().split()
        if len(parts) != 2 or parts[0] not in pegs or parts[1] not in pegs:
            continue
        src, dst = pegs[parts[0]], pegs[parts[1]]
        if src and (not dst or dst[-1] > src[-1]):
            dst.append(src.pop())
            moves += 1
        else:
            _show("Illegal move.")
    _show(f"SOLVED IN {moves} MOVES (optimal: 7)!")


def play_game_of_life() -> None:
    w, h = 18, 9
    cells = {(5, 3), (6, 3), (7, 3), (6, 2), (7, 4)}
    _show("[GAME OF LIFE] Enter=step, 't x y'=toggle cell, 'g'=glider, q=quit")
    while True:
        rows = ["┌" + "─" * w + "┐"]
        for y in range(h):
            rows.append("│" + "".join("█" if (x, y) in cells else " " for x in range(w)) + "│")
        rows.append("└" + "─" * w + "┘")
        rows.append(f"LIVE CELLS: {len(cells)}")
        _show("\n".join(rows))
        cmd = _ask("[Enter/t x y/g/q]> ")
        if cmd is None:
            return
        p = cmd.strip().lower().split()
        if p and p[0] == "t" and len(p) == 3:
            try:
                pt = (int(p[1]) % w, int(p[2]) % h)
                cells.symmetric_difference_update({pt})
            except ValueError:
                pass
            continue
        if p and p[0] == "g":
            cells |= {(2, 1), (3, 2), (1, 3), (2, 3), (3, 3)}
            continue
        nxt = set()
        for y in range(h):
            for x in range(w):
                nb = sum(
                    ((x + dx) % w, (y + dy) % h) in cells
                    for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy
                )
                if nb == 3 or (nb == 2 and (x, y) in cells):
                    nxt.add((x, y))
        cells = nxt


def play_maze_runner() -> None:
    cw, ch = 5, 4
    w, h = cw * 2 + 1, ch * 2 + 1
    maze = [["█" for _ in range(w)] for _ in range(h)]
    seen = {(0, 0)}
    stack = [(0, 0)]
    maze[1][1] = " "
    while stack:
        cx, cy = stack[-1]
        nbrs = [(cx + dx, cy + dy, dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                if 0 <= cx + dx < cw and 0 <= cy + dy < ch and (cx + dx, cy + dy) not in seen]
        if nbrs:
            nx, ny, dx, dy = random.choice(nbrs)
            maze[cy * 2 + 1 + dy][cx * 2 + 1 + dx] = " "
            maze[ny * 2 + 1][nx * 2 + 1] = " "
            seen.add((nx, ny))
            stack.append((nx, ny))
        else:
            stack.pop()
    px, py = 1, 1
    gx, gy = w - 2, h - 2
    _show("[MAZE RUNNER] Reach 'E' using w/a/s/d. q=quit")
    dirs = {"w": (0, -1), "s": (0, 1), "a": (-1, 0), "d": (1, 0)}
    while (px, py) != (gx, gy):
        out = []
        for y in range(h):
            out.append("".join("@" if (x, y) == (px, py) else ("E" if (x, y) == (gx, gy) else maze[y][x]) for x in range(w)))
        _show("\n".join(out))
        cmd = _ask("[w/a/s/d/q]> ")
        if cmd is None:
            return
        d = dirs.get(cmd.strip().lower())
        if d and maze[py + d[1]][px + d[0]] != "█":
            px += d[0]
            py += d[1]
    _show("ESCAPED THE DFS MAZE!")


def play_typing_speed() -> None:
    phrases = [
        "cat curl cat.cli/feed.xml",
        "git status --short --branch",
        "python -m pytest -q",
        "ollama run deepseek-r1:latest",
    ]
    target = random.choice(phrases)
    _show(f"[TYPING SPEED TEST]\nType: {target}")
    t0 = time.monotonic()
    ans = _ask("type> ")
    if ans is None:
        return
    dt = max(0.05, time.monotonic() - t0)
    exact = sum(1 for a, b in zip(ans, target) if a == b)
    acc = int(100 * exact / max(1, len(target)))
    wpm = int((len(ans) / 5.0) / (dt / 60.0))
    _show(f"TIME: {dt:.2f}s  |  SPEED: {wpm} WPM  |  ACCURACY: {acc}%")


def play_reaction_timer() -> None:
    _show("[REACTION TIMER — BIOS IRQ TEST] Press Enter when prompt says GO!")
    delay = random.uniform(0.6, 1.8)
    _show("WAIT...")
    time.sleep(delay)
    t0 = time.perf_counter()
    res = _ask("GO! [press Enter]> ")
    if res is None:
        return
    ms = (time.perf_counter() - t0) * 1000.0
    _show(f"IRQ LATENCY: {ms:.1f} ms")


def play_trivia_quiz() -> None:
    qs = [
        ("What Python module makes a mapping immutable?", "types", "MappingProxyType"),
        ("What is the molar mass of H2O (approx integer)?", "18", "18 g/mol"),
        ("Default HTTPS TCP port?", "443", "443"),
        ("In BIOS terminology, what does POST stand for?", "power-on self-test", "Power-On Self-Test"),
        ("What data structure yields FIFO order?", "queue", "queue"),
    ]
    score = 0
    _show("[TRIVIA QUIZ] Python, chemistry, and retro computing. q=quit")
    for q, key, display in qs:
        _show(f"Q: {q}")
        ans = _ask("answer> ")
        if ans is None:
            return
        if key in ans.strip().lower():
            score += 1
            _show("  [OK] CORRECT")
        else:
            _show(f"  [--] ANSWER: {display}")
    _show(f"FINAL SCORE: {score} / {len(qs)}")


def play_secret_cat_runner() -> None:
    """Hidden 23rd mini-game: ASCII Dino/Cat offline runner."""
    score = 0
    obs = 18
    jumping = 0
    _show("[SECRET #23: ASCII CAT RUNNER] j=jump Enter=run q=quit")
    while True:
        ground = list("─" * 24)
        air = list(" " * 24)
        if obs < 24:
            ground[obs] = "█"
        if jumping > 0:
            air[3] = "^"
        else:
            ground[3] = "C"
        _show("".join(air) + "\n" + "".join(ground) + f"   SCORE: {score}")
        if obs == 3 and jumping == 0:
            _show(f"BONK! FINAL RUN SCORE: {score}")
            return
        cmd = _ask("[j/Enter/q]> ")
        if cmd is None:
            return
        if cmd.strip().lower() == "j":
            jumping = 2
        elif jumping > 0:
            jumping -= 1
        obs -= 1
        score += 5
        if obs < 0:
            obs = random.randint(12, 22)


GAMES: List[Tuple[str, str, Callable[[], None]]] = [
    ("01", "Snake", play_snake),
    ("02", "Tetris-lite (Falling Blocks)", play_tetris_lite),
    ("03", "Pong", play_pong),
    ("04", "Breakout", play_breakout),
    ("05", "Space Invaders", play_space_invaders),
    ("06", "Minesweeper", play_minesweeper),
    ("07", "2048", play_2048),
    ("08", "Tic-Tac-Toe (Minimax AI)", play_tictactoe),
    ("09", "Connect Four", play_connect_four),
    ("10", "Hangman (CLI & Science)", play_hangman),
    ("11", "Wordle-5 Guesser", play_wordle),
    ("12", "Number Guess (Binary Search)", play_number_guess),
    ("13", "Rock-Paper-Scissors-Lizard-Spock", play_rpsls),
    ("14", "Blackjack (21)", play_blackjack),
    ("15", "Memory Card Match", play_memory_match),
    ("16", "Sliding 15-Puzzle", play_15_puzzle),
    ("17", "Towers of Hanoi", play_hanoi),
    ("18", "Conway's Game of Life", play_game_of_life),
    ("19", "Maze Runner (DFS)", play_maze_runner),
    ("20", "Typing Speed Test", play_typing_speed),
    ("21", "Reaction Timer (BIOS IRQ)", play_reaction_timer),
    ("22", "Trivia Quiz (Py/Chem/Retro)", play_trivia_quiz),
]

SECRET_GAMES: Dict[str, Tuple[str, Callable[[], None]]] = {
    "23": ("ASCII Cat Offline Runner (SECRET)", play_secret_cat_runner),
}


def format_arcade_menu(blocked_url: str = "", secret_unlocked: bool = False) -> str:
    """Return the monochrome retro BIOS link-interrupt banner and game menu."""
    safe_url = _clean_text(blocked_url or "unknown URL", 68)
    banner = _box(
        "LINK INTERRUPT / NO CARRIER — OFFLINE MONOCHROME ARCADE",
        [
            f"BLOCKED URL : {safe_url}",
            "CARRIER     : NO LINK (DNS / CONNECT / TIMEOUT)",
            "MODE        : PURE B/W (#000000 / #FFFFFF) · ZERO NETWORK CALLS",
            "EXIT        : Type 'q' or press Ctrl+C anytime",
        ],
    )
    rows: List[str] = []
    half = (len(GAMES) + 1) // 2
    for i in range(half):
        left = f" [{GAMES[i][0]}] {GAMES[i][1]}"
        right = ""
        if i + half < len(GAMES):
            right = f"[{GAMES[i + half][0]}] {GAMES[i + half][1]}"
        rows.append(f" {left:<36} {right}")
    if secret_unlocked:
        rows.append(" [23] ASCII Cat Offline Runner (SECRET UNLOCKED!)")
    rows.append("")
    rows.append(" SECRET BIOS CODES: try typing 00, 42, CATX, KITTY, or BIOS")
    return ARCADE_HEADER_ART + "\n\n" + banner + "\n\n" + "\n".join(rows) + "\n"


def launch_offline_arcade(blocked_url: str = "", interactive: Optional[bool] = None) -> int:
    """Run the monochrome offline arcade menu loop; returns exit code 0."""
    is_tty = sys.stdout.isatty() and sys.stdin.isatty() if interactive is None else bool(interactive)
    secret_unlocked = False
    if not is_tty:
        _show(format_arcade_menu(blocked_url, secret_unlocked=False))
        return 0
    try:
        while True:
            _show(format_arcade_menu(blocked_url, secret_unlocked=secret_unlocked))
            choice = _ask("SELECT GAME [01-22 / SECRET CODE / q]> ")
            if choice is None:
                return 0
            key = choice.strip()
            egg = lookup_easter_egg(key)
            if egg:
                _show("\n" + egg["art"] + "\n" + egg["message"] + "\n")
                if egg.get("unlocks_secret") == "1":
                    secret_unlocked = True
                continue
            if key == "23" and secret_unlocked:
                play_secret_cat_runner()
                continue
            norm = key.zfill(2) if key.isdigit() else key
            game_map = {code: fn for code, _, fn in GAMES}
            if norm in game_map:
                try:
                    game_map[norm]()
                except KeyboardInterrupt:
                    _show("\n[RETURN TO ARCADE MENU]")
            else:
                _show(f"Unknown selection: {_clean_text(key, 24)}")
    except KeyboardInterrupt:
        return 0
    finally:
        _restore_terminal()


if __name__ == "__main__":
    raise SystemExit(launch_offline_arcade(sys.argv[1] if len(sys.argv) > 1 else ""))
