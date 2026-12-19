from pathlib import Path

p = Path("scratch/prev_0e642ee_index.html")
raw = p.read_bytes()
enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
lines = raw.decode(enc, errors="replace").splitlines()
print(f"ENC={enc} LINES={len(lines)}")
keys = [
    "<style", "</style", "<script", "</script", "<body", "</body",
    'id="sc-rail"', 'id="cat-cursor-fx"', 'class="fw', 'id="fw-',
    'id="dock', 'mascot-hero', 'mascot-perch', 'expr-pill',
    'EASTER', 'SECRETS', 'VAULT', 'konami', 'cat-mouse', 'chase',
    '__catCursor', 'pointermove', 'mousemove', 'initScroll', 'arcade',
    'retro', 'bohr', 'snake', 'bios', 'parallax', 'cube'
]
for i, l in enumerate(lines, 1):
    s = l.strip()
    if any(k in s for k in keys) and ("/* " in s or s.startswith(("<!--", "<section", "<div id=", "<div class=", "<style", "</style", "<script", "</script", "<body", "</body", "function ", "const ", "let ", "window.", "document."))) and len(s) < 160:
        print(f"{i:5d}: {s[:130]}")
