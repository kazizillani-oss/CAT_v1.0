from pathlib import Path

raw = Path("scratch/prev_0e642ee_index.html").read_bytes()
text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="replace")
lines = text.splitlines()

print("=== CSS BLOCK HEADERS ===")
for i, l in enumerate(lines[:2400], 1):
    s = l.strip()
    if s.startswith("/*") and ("===" in s or len(s) > 45 or "SCROLL" in s.upper() or "CURSOR" in s.upper() or "FLOATING" in s.upper() or "MASCOT" in s.upper() or "CHASE" in s.upper() or "EASTER" in s.upper() or "PARALLAX" in s.upper() or "RETRO" in s.upper()):
        print(f"{i:5d}: {s[:115]}")

print("\n=== BODY KEY CONTAINERS (2389..3361) ===")
for i in range(2389, 3362):
    s = lines[i-1].strip()
    if any(t in s for t in ('id="sc-', 'id="cat-cursor', 'id="mascot', 'id="fw', 'id="dock', 'id="bios', 'id="eggs', 'id="easter', 'id="vault', 'id="chase', 'id="desk', 'id="win', 'id="hero-speech', 'id="expr-pill', 'class="fw', 'class="cube', '<!-- ')):
        print(f"{i:5d}: {s[:115]}")

print("\n=== JS FUNCTION / SECTION HEADERS (3361..6871) ===")
for i in range(3361, len(lines)+1):
    s = lines[i-1].strip()
    if (s.startswith("/*") and ("===" in s or "EASTER" in s.upper() or "CURSOR" in s.upper() or "SCROLL" in s.upper() or "WINDOW" in s.upper() or "FLOAT" in s.upper() or "MASCOT" in s.upper() or "SECRET" in s.upper() or "CHASE" in s.upper() or "SHAKE" in s.upper() or "KONAMI" in s.upper() or "PARALLAX" in s.upper() or "BOHR" in s.upper())) or s.startswith(("function openWin", "function closeWin", "function minWin", "function maxWin", "function spawn", "function unlock", "function discover", "const SECRETS", "const EGGS", "const CUR_", "function initCursor", "function initScroll")):
        print(f"{i:5d}: {s[:115]}")
