import pathlib, sys
sys.path.insert(0, '.')
from calc_terminal import solver, derivations, atomsim, cli, ai_modes, aicore, model, mcp, theme

print("solver.CONSTANTS:", len(solver.CONSTANTS))
print("solver.FORMULA_LIBRARY:", len(solver.FORMULA_LIBRARY), list(solver.FORMULA_LIBRARY.keys())[:10])
print("derivations.DERIVATIONS:", len(derivations.DERIVATIONS))
print("atomsim.ELEMENTS:", len(atomsim.ELEMENTS))
print("mcp.MCP_BUILTIN_PRESETS:", mcp.MCP_BUILTIN_PRESETS)
print("ai_modes.KITTIES_META:", {k: (v.get('name'), v.get('role')) for k, v in ai_modes.KITTIES_META.items()})
print("ai_modes.MODE_META:", {k: (v.get('label'), v.get('tagline')) for k, v in ai_modes.MODE_META.items()})
print("theme._THEMES count:", len(theme._THEMES))
print("aicore.PROVIDERS count:", len(aicore.PROVIDERS))
print("model.ALL_PROVIDERS count:", len(model.ALL_PROVIDERS))
# Count curated models across model catalogs
curated = set()
for k, v in getattr(model, "POPULAR_MODELS", {}).items():
    if isinstance(v, list):
        curated.update(str(x) for x in v)
for k, v in getattr(model, "MODELS", {}).items():
    if isinstance(v, list):
        curated.update(str(x) for x in v)
print("Unique curated models in model.MODELS/POPULAR_MODELS:", len(curated))

# Inspect calc_terminal/agent.py tools list & web/static/index.html performance bottlenecks
idx = pathlib.Path("calc_terminal/web/static/index.html").read_text(encoding="utf-8")
import re
print("\nindex.html size (bytes):", len(idx.encode("utf-8")))
# Check hardcoded claim discrepancies in index.html
for pattern in ["142+", "206+", "39+", "61", "40", "v0.8", "0.7.9", "160+"]:
    cnt = idx.count(pattern)
    if cnt:
        print(f"  index.html mentions {pattern!r}: {cnt}x")
