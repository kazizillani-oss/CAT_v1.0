"""
CAT Project Graph & Multi-Language Workspace Intelligence

- Multi-language indexing: Python AST + JS/TS/JSX/TSX + JSON/TOML/Markdown references
- `.gitignore` compliance + strict skipping of secrets/credentials/build dirs
- Incremental mtime caching (only re-parses changed files)
- Call/import dependency graph, impacted-test discovery, TUI tree view, and
  interactive HTML/SVG dependency explorer export
"""

from __future__ import annotations

import ast
import fnmatch
import html as _html
import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set


_IGNORED_DIRS = {
    ".git", "__pycache__", "node_modules", "venv", ".venv", ".pytest_cache",
    "dist", "build", ".next", ".nuxt", "coverage", ".cat_worktrees",
}

_SECRET_PATTERNS = (
    ".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx",
    "id_rsa*", "id_ed25519*", "*credentials*.json", "*secret*",
)

_SUPPORTED_EXTS = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}

_JS_IMPORT_RE = re.compile(
    r"""(?:import\s+[^;]*?from\s+|import\s+|require\s*\(\s*|export\s+[^;]*?from\s+)['"]([^'"]+)['"]"""
)
_JS_SYMBOL_RE = re.compile(
    r"""(?:export\s+(?:async\s+)?)?(function|class)\s+([A-Za-z_$][\w$]*)|(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\("""
)


@dataclass
class SymbolInfo:
    name: str
    kind: str  # function, class, method, variable, import
    file_path: str
    line_number: int
    docstring: Optional[str] = None
    parameters: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "docstring": self.docstring,
            "parameters": self.parameters,
        }


@dataclass
class FileNode:
    file_path: str
    language: str = "python"
    mtime: float = 0.0
    symbols: List[SymbolInfo] = field(default_factory=list)
    imports: List[str] = field(default_factory=list)
    imported_by: List[str] = field(default_factory=list)
    is_test_file: bool = False
    associated_sources: List[str] = field(default_factory=list)


def _load_gitignore(root_dir: str) -> List[str]:
    gi = os.path.join(root_dir, ".gitignore")
    if not os.path.isfile(gi):
        return []
    patterns: List[str] = []
    try:
        for line in open(gi, "r", encoding="utf-8", errors="ignore"):
            s = line.strip()
            if s and not s.startswith("#") and not s.startswith("!"):
                patterns.append(s.rstrip("/"))
    except OSError:
        pass
    return patterns


def _is_secret_filename(filename: str) -> bool:
    low = filename.lower()
    return any(fnmatch.fnmatch(low, pat) for pat in _SECRET_PATTERNS)


def _matches_gitignore(rel_path: str, patterns: List[str]) -> bool:
    if not patterns:
        return False
    rel_posix = rel_path.replace("\\", "/")
    parts = rel_posix.split("/")
    for pat in patterns:
        clean = pat.lstrip("/")
        if fnmatch.fnmatch(rel_posix, clean) or any(fnmatch.fnmatch(part, clean) for part in parts):
            return True
    return False


class ProjectGraph:
    """Incrementally updated multi-language semantic graph of project codebase."""

    def __init__(self, workspace_root: Optional[str] = None):
        self.workspace_root = os.path.abspath(workspace_root or os.getcwd())
        self.files: Dict[str, FileNode] = {}
        self.symbol_index: Dict[str, List[SymbolInfo]] = {}

    def scan_directory(self, root_dir: Optional[str] = None, max_files: int = 600) -> Dict[str, Any]:
        """Scan workspace incrementally respecting .gitignore & secret exclusions."""
        scan_root = os.path.abspath(root_dir or self.workspace_root)
        self.workspace_root = scan_root
        gi_patterns = _load_gitignore(scan_root)
        seen_paths: Set[str] = set()
        count = 0

        for dirpath, dirnames, filenames in os.walk(scan_root):
            pruned = []
            for d in dirnames:
                if d in _IGNORED_DIRS or d.startswith("."):
                    continue
                rel_d = os.path.relpath(os.path.join(dirpath, d), scan_root)
                if _matches_gitignore(rel_d, gi_patterns):
                    continue
                pruned.append(d)
            dirnames[:] = pruned

            for fname in filenames:
                if _is_secret_filename(fname):
                    continue
                ext = os.path.splitext(fname)[1].lower()
                if ext not in _SUPPORTED_EXTS:
                    continue
                full_path = os.path.normpath(os.path.join(dirpath, fname))
                rel_p = os.path.relpath(full_path, scan_root)
                if _matches_gitignore(rel_p, gi_patterns):
                    continue
                seen_paths.add(full_path)
                try:
                    cur_mtime = os.stat(full_path).st_mtime
                except OSError:
                    cur_mtime = 0.0
                cached = self.files.get(full_path)
                if cached is None or cached.mtime != cur_mtime:
                    self.index_file(full_path)
                count += 1
                if count >= max_files:
                    break
            if count >= max_files:
                break

        # Prune deleted files
        for stale_p in list(self.files.keys()):
            if stale_p not in seen_paths and stale_p.startswith(os.path.normpath(scan_root)):
                self.files.pop(stale_p, None)

        self._rebuild_symbol_index()
        self._resolve_dependencies()
        return self.summarize()

    def index_workspace(self, root_dir: Optional[str] = None, max_files: int = 600) -> Dict[str, Any]:
        """Alias for scan_directory()."""
        return self.scan_directory(root_dir=root_dir, max_files=max_files)

    def _rebuild_symbol_index(self) -> None:
        self.symbol_index = {}
        for node in self.files.values():
            for sym in node.symbols:
                self.symbol_index.setdefault(sym.name, []).append(sym)

    def index_file(self, file_path: str) -> None:
        """Parse Python AST or JS/TS modules incrementally."""
        norm_path = os.path.normpath(file_path)
        ext = os.path.splitext(norm_path)[1].lower()
        base = os.path.basename(norm_path).lower()
        if _is_secret_filename(base):
            return
        is_test = (
            base.startswith("test_")
            or base.endswith("_test.py")
            or ".test." in base
            or ".spec." in base
            or f"{os.sep}tests{os.sep}" in norm_path.lower()
        )
        lang = "python" if ext == ".py" else ("typescript" if ext in (".ts", ".tsx") else "javascript")
        try:
            mtime = os.stat(norm_path).st_mtime
            content = open(norm_path, "r", encoding="utf-8", errors="ignore").read()
        except Exception:
            return

        node = FileNode(file_path=norm_path, language=lang, mtime=mtime, is_test_file=is_test)
        if ext == ".py":
            self._parse_python(node, content)
        else:
            self._parse_jsts(node, content)

        self.files[norm_path] = node
        for sym in node.symbols:
            self.symbol_index.setdefault(sym.name, []).append(sym)

    def _parse_python(self, node: FileNode, content: str) -> None:
        try:
            tree = ast.parse(content, filename=node.file_path)
        except Exception:
            return
        for stmt in ast.walk(tree):
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                params = [a.arg for a in stmt.args.args]
                sym = SymbolInfo(
                    name=stmt.name,
                    kind="function",
                    file_path=node.file_path,
                    line_number=stmt.lineno,
                    docstring=ast.get_docstring(stmt),
                    parameters=params,
                )
                node.symbols.append(sym)
            elif isinstance(stmt, ast.ClassDef):
                sym = SymbolInfo(
                    name=stmt.name,
                    kind="class",
                    file_path=node.file_path,
                    line_number=stmt.lineno,
                    docstring=ast.get_docstring(stmt),
                )
                node.symbols.append(sym)
            elif isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    node.imports.append(alias.name)
            elif isinstance(stmt, ast.ImportFrom) and stmt.module:
                node.imports.append(stmt.module)

    def _parse_jsts(self, node: FileNode, content: str) -> None:
        for m in _JS_IMPORT_RE.finditer(content):
            node.imports.append(m.group(1))
        for lineno, line in enumerate(content.splitlines(), start=1):
            for sm in _JS_SYMBOL_RE.finditer(line):
                kind = sm.group(1) or "function"
                name = sm.group(2) or sm.group(3)
                if name:
                    node.symbols.append(SymbolInfo(
                        name=name,
                        kind=kind,
                        file_path=node.file_path,
                        line_number=lineno,
                    ))

    def _resolve_dependencies(self) -> None:
        """Cross-reference imports to determine internal file dependencies."""
        for node in self.files.values():
            node.imported_by = []
            node.associated_sources = []

        for path, node in self.files.items():
            for imp in node.imports:
                imp_clean = imp.lstrip("./").replace("/", ".")
                for target_path in self.files.keys():
                    if target_path == path:
                        continue
                    mod_name = os.path.splitext(os.path.basename(target_path))[0]
                    if imp_clean == mod_name or imp_clean.endswith(f".{mod_name}") or imp.endswith(f"/{mod_name}"):
                        if path not in self.files[target_path].imported_by:
                            self.files[target_path].imported_by.append(path)
                        if node.is_test_file and target_path not in node.associated_sources:
                            node.associated_sources.append(target_path)

    def find_symbols(self, name_query: str) -> List[SymbolInfo]:
        results: List[SymbolInfo] = []
        q = name_query.lower()
        for sym_name, syms in self.symbol_index.items():
            if q in sym_name.lower():
                results.extend(syms)
        return results

    def get_file_dependencies(self, file_path: str) -> List[str]:
        node = self.files.get(os.path.normpath(file_path))
        return list(node.imports) if node else []

    def get_file_dependents(self, file_path: str) -> List[str]:
        node = self.files.get(os.path.normpath(file_path))
        return list(node.imported_by) if node else []

    def get_test_files_for_source(self, source_path: str) -> List[str]:
        norm = os.path.normpath(source_path)
        base = os.path.splitext(os.path.basename(norm))[0].lower()
        matching_tests: List[str] = []
        for path, node in self.files.items():
            if node.is_test_file:
                if base in os.path.basename(path).lower() or norm in node.associated_sources:
                    matching_tests.append(path)
        return matching_tests

    def impacted_tests(self, changed_files: List[str]) -> List[str]:
        """Compute transitive dependents + direct test mappings for changed source files."""
        visited: Set[str] = set()
        queue = [os.path.normpath(f) for f in changed_files if f]
        while queue:
            cur = queue.pop(0)
            if cur in visited:
                continue
            visited.add(cur)
            for dep_by in self.get_file_dependents(cur):
                if dep_by not in visited:
                    queue.append(dep_by)
        tests: List[str] = []
        for f in visited:
            node = self.files.get(f)
            if node and node.is_test_file and f not in tests:
                tests.append(f)
            for t in self.get_test_files_for_source(f):
                if t not in tests:
                    tests.append(t)
        return tests

    def summarize(self) -> Dict[str, Any]:
        langs: Dict[str, int] = {}
        for n in self.files.values():
            langs[n.language] = langs.get(n.language, 0) + 1
        return {
            "total_files_indexed": len(self.files),
            "total_symbols": sum(len(s) for s in self.symbol_index.values()),
            "test_files_count": sum(1 for n in self.files.values() if n.is_test_file),
            "languages": langs,
            "edge_count": sum(len(n.imported_by) for n in self.files.values()),
        }

    def tree_summary(self, filter_query: str = "") -> List[Dict[str, Any]]:
        """Structured rows for TUI interactive tree & inspector."""
        q = (filter_query or "").strip().lower()
        rows: List[Dict[str, Any]] = []
        for path, node in sorted(self.files.items()):
            rel = os.path.relpath(path, self.workspace_root) if path.startswith(self.workspace_root) else path
            sym_names = [s.name for s in node.symbols]
            if q and q not in rel.lower() and not any(q in sn.lower() for sn in sym_names):
                continue
            rows.append({
                "path": path,
                "relative_path": rel.replace("\\", "/"),
                "language": node.language,
                "is_test": node.is_test_file,
                "symbol_count": len(node.symbols),
                "symbols": sym_names[:12],
                "imports": node.imports[:12],
                "imported_by": [os.path.relpath(p, self.workspace_root) for p in node.imported_by[:12]],
            })
        return rows

    def export_interactive_html(self, output_path: Optional[str] = None) -> str:
        """Render an interactive standalone HTML/SVG Project Intelligence Graph."""
        rows = self.tree_summary()[:80]
        nodes_js = []
        edges_js = []
        path_to_idx = {r["path"]: i for i, r in enumerate(rows)}
        for i, r in enumerate(rows):
            nodes_js.append({
                "id": i,
                "label": r["relative_path"],
                "lang": r["language"],
                "isTest": r["is_test"],
                "symbols": r["symbols"],
            })
            fnode = self.files.get(r["path"])
            if fnode:
                for dep_by in fnode.imported_by:
                    if dep_by in path_to_idx:
                        edges_js.append({"from": path_to_idx[dep_by], "to": i})

        summary_json = json.dumps(self.summarize())
        nodes_json = json.dumps(nodes_js)
        edges_json = json.dumps(edges_js)
        html_doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>CAT Project Intelligence Graph</title>
<style>
body{{margin:0;background:#0a0b10;color:#e6edf3;font-family:system-ui,sans-serif;display:flex;height:100vh;overflow:hidden;}}
#sidebar{{width:340px;background:#12131c;border-right:1px solid #d4af3744;padding:16px;overflow:auto;}}
h1{{font-size:16px;color:#e0af68;margin:0 0 8px 0;}}
input{{width:100%;padding:8px;background:#0a0b10;border:1px solid #3b4261;color:#fff;border-radius:6px;box-sizing:border-box;margin-bottom:10px;}}
.node-item{{padding:6px 8px;border-radius:6px;cursor:pointer;font-size:12px;margin-bottom:4px;border:1px solid transparent;}}
.node-item:hover,.node-item.active{{background:#1f2335;border-color:#e0af68;}}
#canvas-wrap{{flex:1;position:relative;}}
svg{{width:100%;height:100%;display:block;}}
#stats{{font-size:12px;color:#9aa5ce;margin-bottom:12px;}}
</style></head><body>
<div id="sidebar"><h1>CAT Project Intelligence Graph</h1><div id="stats"></div>
<input id="filter" placeholder="Filter files or symbols...">
<div id="list"></div></div>
<div id="canvas-wrap"><svg id="graph" viewBox="0 0 1200 800"></svg></div>
<script>
const SUMMARY={summary_json};
const NODES={nodes_json};
const EDGES={edges_json};
document.getElementById('stats').textContent = `Files: ${{SUMMARY.total_files_indexed}} | Symbols: ${{SUMMARY.total_symbols}} | Edges: ${{SUMMARY.edge_count}}`;
const svg=document.getElementById('graph'); const list=document.getElementById('list'); const filt=document.getElementById('filter');
const coords=NODES.map((n,i)=>({{x:160+(i%6)*180,y:90+Math.floor(i/6)*75}}));
function render(q=''){{
  svg.innerHTML=''; list.innerHTML=''; q=q.toLowerCase();
  EDGES.forEach(e=>{{
    const a=coords[e.from], b=coords[e.to]; if(!a||!b) return;
    const line=document.createElementNS('http://www.w3.org/2000/svg','line');
    line.setAttribute('x1',a.x); line.setAttribute('y1',a.y); line.setAttribute('x2',b.x); line.setAttribute('y2',b.y);
    line.setAttribute('stroke','#7aa2f755'); line.setAttribute('stroke-width','1.5'); svg.appendChild(line);
  }});
  NODES.forEach((n,i)=>{{
    if(q && !n.label.toLowerCase().includes(q) && !n.symbols.some(s=>s.toLowerCase().includes(q))) return;
    const p=coords[i];
    const c=document.createElementNS('http://www.w3.org/2000/svg','circle');
    c.setAttribute('cx',p.x); c.setAttribute('cy',p.y); c.setAttribute('r', n.isTest?8:11);
    c.setAttribute('fill', n.isTest?'#9ece6a':'#e0af68'); c.setAttribute('stroke','#fff'); c.setAttribute('stroke-width','1');
    svg.appendChild(c);
    const t=document.createElementNS('http://www.w3.org/2000/svg','text');
    t.setAttribute('x',p.x+14); t.setAttribute('y',p.y+4); t.setAttribute('fill','#c0caf5'); t.setAttribute('font-size','11');
    t.textContent=n.label.split('/').pop(); svg.appendChild(t);
    const div=document.createElement('div'); div.className='node-item';
    div.textContent=`${{n.isTest?'🧪':'📄'}} ${{n.label}} (${{n.symbols.length}} syms)`;
    list.appendChild(div);
  }});
}}
filt.addEventListener('input', e=>render(e.target.value));
render();
</script></body></html>"""
        if output_path:
            os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(html_doc)
        return html_doc


project_graph = ProjectGraph()
