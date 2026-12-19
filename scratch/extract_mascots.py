import pathlib, re

idx = pathlib.Path("calc_terminal/web/static/index.html").read_text(encoding="utf-8")
m1 = re.search(r'(--sp-pose:url\("data:image/webp;base64,[^"]+"\);)', idx)
m2 = re.search(r'(--sp-expr:url\("data:image/webp;base64,[^"]+"\);)', idx)
out = pathlib.Path("calc_terminal/web/hub_src/mascot_vars.txt")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text((m1.group(1) if m1 else "") + "\n" + (m2.group(1) if m2 else "") + "\n", encoding="utf-8")
print("Extracted:", bool(m1), bool(m2), len(out.read_text()))
