import hashlib
import os
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]


def list_tracked_assets():
    out = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
    interesting_prefixes = (
        "assets/",
        "public/",
        "docs/",
        "packaging/",
        "packages/",
        "release/",
        "installer/",
        "simulations/",
        "graphs/",
    )
    interesting_ext = (".vsix", ".exe", ".svg", ".png", ".webp", ".gif", ".pdf", ".md", ".ps1", ".sh", ".json", ".html")
    print("=== TRACKED REPOSITORY ASSETS & PACKAGES ===")
    for rel in out:
        if "/" not in rel or rel.startswith(interesting_prefixes):
            if "/" not in rel and not (rel.endswith(interesting_ext) or rel in ("LICENSE", "pyproject.toml")):
                continue
            p = ROOT / rel
            if p.is_file():
                try:
                    sz = p.stat().st_size
                    sha = hashlib.sha256(p.read_bytes()).hexdigest()[:16] if sz < 25_000_000 else "large"
                    print(f"{rel:62s} | {sz:10d} B | sha256={sha}")
                except Exception as exc:
                    print(f"{rel:62s} | ERROR: {exc}")


def inspect_calc_terminal():
    ct = ROOT / "calc_terminal"
    print("\n=== CALC_TERMINAL STRUCTURE ===")
    for p in sorted(ct.iterdir()):
        if p.name.startswith("__"):
            continue
        if p.is_dir():
            py_count = len(list(p.rglob("*.py")))
            print(f"DIR  {p.name:28s} ({py_count} .py files)")
        elif p.suffix == ".py":
            print(f"FILE {p.name:28s} ({p.stat().st_size} B)")


def inspect_index_html():
    idx = ROOT / "calc_terminal" / "web" / "static" / "index.html"
    txt = idx.read_text(encoding="utf-8")
    print(f"\n=== INDEX.HTML ({len(txt)} chars, {len(txt.splitlines())} lines) ===")
    ids = re.findall(r'<section[^>]*id="([^"]+)"|<div[^>]*id="(docs|articles|arc)"', txt)
    print("Section IDs:", ids)
    headings = re.findall(r"<(h[1-3])[^>]*>(.*?)</\1>", txt, re.S)
    for tag, inner in headings[:50]:
        clean = re.sub(r"<[^>]+>", "", inner).strip().replace("\n", " ")
        print(f"  {tag}: {clean[:90]}")
    links = re.findall(r'(?:href|src)="([^"]+)"', txt)
    ext = sorted({l for l in links if l.startswith("http")})
    loc = sorted({l for l in links if not l.startswith("http") and not l.startswith("#") and not l.startswith("data:")})
    print("Local refs:", loc)
    print("External refs:", ext)


if __name__ == "__main__":
    list_tracked_assets()
    inspect_calc_terminal()
    inspect_index_html()
