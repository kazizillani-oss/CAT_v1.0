import ast
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
CT = ROOT / "calc_terminal"


def audit_code_counts():
    # 1. Theme names in calc_terminal/theme.py
    theme_src = (CT / "theme.py").read_text(encoding="utf-8", errors="ignore")
    themes = re.findall(r'^    "([a-z0-9_-]+)":\s*\{', theme_src, re.M)
    print(f"Themes in theme.py ({len(themes)}): {themes[:15]} ...")

    # 2. Formulas in calc_terminal/formulas.py
    form_src = (CT / "formulas.py").read_text(encoding="utf-8", errors="ignore")
    try:
        tree = ast.parse(form_src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and "FORMULA" in t.id.upper() and isinstance(node.value, ast.Dict):
                        print(f"Formulas dict `{t.id}`: {len(node.value.keys)} entries")
    except Exception as exc:
        print("Formula AST err:", exc)

    # 3. Providers in calc_terminal/providers + aicore.py
    prov_dir = CT / "providers"
    prov_files = [p.name for p in sorted(prov_dir.glob("*.py")) if p.name != "__init__.py"]
    print(f"providers/*.py ({len(prov_files)}): {prov_files}")
    aicore_src = (CT / "aicore.py").read_text(encoding="utf-8", errors="ignore")
    for m in re.finditer(r"^(?:BUILTIN_PROVIDERS|PROVIDERS|PROVIDER_CATALOG|_PROVIDERS)\s*(?::[^=]+)?=\s*[\{\[]", aicore_src, re.M):
        print("Found provider catalog in aicore.py at line:", aicore_src[: m.start()].count("\n") + 1)

    # Check model.py / aicore / registry counts
    reg_py = prov_dir / "registry.py"
    if reg_py.exists():
        reg_src = reg_py.read_text(encoding="utf-8", errors="ignore")
        prov_ids = re.findall(r'^\s*"([a-z0-9_-]+)"\s*:\s*(?:ProviderInfo|ProviderMeta|\{)', reg_src, re.M)
        print(f"providers/registry.py entries ({len(prov_ids)}): {prov_ids[:15]}")

    model_src = (CT / "model.py").read_text(encoding="utf-8", errors="ignore")
    for name in ("PROVIDERS", "PROVIDER_CATALOG", "MODELS", "MODEL_CATALOG", "FREE_MODELS", "POPULAR_MODELS"):
        if name in model_src or name in aicore_src:
            print(f"Symbol {name} present")

    # 4. Agents / Kitties
    modes_src = (CT / "ai_modes.py").read_text(encoding="utf-8", errors="ignore")
    print("ai_modes keys:", re.findall(r'^\s*"([a-z_]+)":\s*ModeConfig|AIMode|^\s*"([a-z_]+)":\s*\{', modes_src, re.M)[:20])
    cat_ag = CT / "agents" / "catalog.py"
    if cat_ag.exists():
        c_src = cat_ag.read_text(encoding="utf-8", errors="ignore")
        ag_ids = re.findall(r'id\s*=\s*["\']([^"\']+)["\']', c_src)
        print(f"agents/catalog.py AgentSpecs ({len(ag_ids)}): {ag_ids}")

    # 5. Skills
    skills_dir = CT / "skills"
    skill_md = list(skills_dir.rglob("SKILL.md")) if skills_dir.exists() else []
    print(f"Bundled SKILL.md files in calc_terminal/skills: {len(skill_md)}")
    for s in sorted(skill_md):
        print("  skill:", s.relative_to(skills_dir))

    # 6. CLI subcommands & options
    cli_src = (CT / "cli.py").read_text(encoding="utf-8", errors="ignore")
    subcmds = re.findall(r'\.add_parser\(\s*["\']([^"\']+)["\']', cli_src)
    flags = re.findall(r'\.add_argument\(\s*(["\']--?[^"\']+["\'](?:,\s*["\']--?[^"\']+["\'])*)', cli_src)
    print(f"cli.py subparsers: {subcmds}")
    print(f"cli.py flags sample ({len(flags)}): {flags[:20]}")

    # 7. MCP
    mcp_src = (CT / "mcp.py").read_text(encoding="utf-8", errors="ignore")
    mcp_defs = re.findall(r"^(?:class|def)\s+(\w+)", mcp_src, re.M)[:20]
    print(f"mcp.py lines: {len(mcp_src.splitlines())}, classes/defs: {mcp_defs}")

    # 8. VS Code extension
    pkg = ROOT / "cat-cli" / "package.json"
    if pkg.exists():
        import json
        d = json.loads(pkg.read_text(encoding="utf-8"))
        print("cat-cli/package.json:", d.get("name"), d.get("version"), d.get("displayName"))
    for v in sorted(ROOT.glob("*.vsix")) + sorted((ROOT / "cat-cli").glob("*.vsix")):
        print("VSIX on disk:", v.name, v.stat().st_size)

    # 9. Test exact runtime imports for provider/model counts if available
    try:
        import sys
        sys.path.insert(0, str(ROOT))
        from calc_terminal.aicore import BUILTIN_PROVIDERS  # type: ignore
        print("Runtime aicore.BUILTIN_PROVIDERS:", len(BUILTIN_PROVIDERS))
    except Exception as exc:
        print("aicore import check:", exc)
    try:
        from calc_terminal.providers.registry import PROVIDERS as P_REG  # type: ignore
        print("Runtime providers.registry.PROVIDERS:", len(P_REG))
    except Exception as exc:
        print("providers.registry check:", exc)


def audit_index_breakdown():
    txt = (CT / "web" / "static" / "index.html").read_text(encoding="utf-8")
    b64 = re.findall(r'data:image/[^;]+;base64,[A-Za-z0-9+/=]+', txt)
    b64_bytes = sum(len(x) for x in b64)
    style_m = re.search(r"<style>(.*?)</style>", txt, re.S)
    script_m = re.search(r"<script>\s*\(function\(\)\{(.*?)</script>", txt, re.S)
    print(f"\n=== INDEX.HTML BREAKDOWN ===")
    print(f"Total size: {len(txt):,} chars | Embedded base64 items: {len(b64)} ({b64_bytes:,} chars)")
    if style_m:
        print(f"CSS size: {len(style_m.group(1)):,} chars")
    if script_m:
        print(f"Main JS size: {len(script_m.group(1)):,} chars")


if __name__ == "__main__":
    audit_code_counts()
    audit_index_breakdown()
