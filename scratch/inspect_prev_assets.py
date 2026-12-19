from pathlib import Path
import re

raw = Path("scratch/prev_0e642ee_index.html").read_bytes()
text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="replace")
lines = text.splitlines()

# 1. Inspect cursor variables (lines 88..122)
print("=== CURSOR VARS COUNT ===")
cur_vars = [l.strip()[:55] for l in lines[87:125] if "--cur-" in l]
print(f"Found {len(cur_vars)} --cur-* defs")
for v in cur_vars:
    print(" ", v)

# 2. Check sprite variables (lines 55..65)
print("\n=== SPRITE VARS ===")
for i in range(55, 65):
    print(f"{i}: {lines[i-1][:80]}... (len={len(lines[i-1])})")

# 3. Check custom scrollbar CSS (lines 285..432) & cursor FX CSS (1570..1720)
print("\n=== CURSOR SELECTOR RULES (1575..1670) ===")
for i in range(1575, 1665):
    if lines[i-1].strip():
        print(f"{i}: {lines[i-1][:120]}")

# 4. Find all egg / unlockEgg / secret definitions in JS
print("\n=== UNLOCKEGG CALLS ===")
eggs = sorted(set(re.findall(r"unlockEgg\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"]([^'\"]+)['\"]", text)))
print(f"Total unique unlockEgg entries: {len(eggs)}")
for eid, ename in eggs:
    print(f"  {eid}: {ename}")

# 5. Check floating window IDs in HTML
print("\n=== FLOATING WINDOW IDS ===")
fws = re.findall(r'id="(fw-[^"]+)"', text)
print(fws)

# 6. Check #expr-pill HTML
print("\n=== EXPR PILL ===")
for i in range(2734, 2750):
    print(f"{i}: {lines[i-1][:140]}")
