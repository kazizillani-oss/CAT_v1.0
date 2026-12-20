"""
CAT LaTeX Mathematics Engine.

Provides reusable LaTeX authoring, validation, terminal rendering, and PDF compilation:
- Expression validation: checks syntax of fractions, integrals, matrices, etc.
- Terminal rendering: renders LaTeX expressions into clean Unicode mathematical notation
- Source export: generates complete stand-alone LaTeX documents or snippet fragments
- PDF compilation: auto-detects installed LaTeX engines (tectonic, latexmk, pdflatex, xelatex),
  runs constrained compilation, and provides helpful instructions if missing.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time
from typing import Any, Dict, List, Optional, Tuple


# Greek symbol mapping for terminal rendering
_GREEK_SYMBOLS = {
    r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ",
    r"\epsilon": "ε", r"\zeta": "ζ", r"\eta": "η", r"\theta": "θ",
    r"\iota": "ι", r"\kappa": "κ", r"\lambda": "λ", r"\mu": "μ",
    r"\nu": "ν", r"\xi": "ξ", r"\pi": "π", r"\rho": "ρ",
    r"\sigma": "σ", r"\tau": "τ", r"\upsilon": "υ", r"\phi": "φ",
    r"\chi": "χ", r"\psi": "ψ", r"\omega": "ω",
    r"\Gamma": "Γ", r"\Delta": "Δ", r"\Theta": "Θ", r"\Lambda": "Λ",
    r"\Xi": "Ξ", r"\Pi": "Π", r"\Sigma": "Σ", r"\Upsilon": "Υ",
    r"\Phi": "Φ", r"\Psi": "Ψ", r"\Omega": "Ω",
}

_MATH_OPERATORS = {
    r"\iint": "∬", r"\iiint": "∭", r"\oint": "∮", r"\int": "∫",
    r"\sum": "∑", r"\prod": "∏", r"\partial": "∂", r"\nabla": "∇",
    r"\infty": "∞", r"\pm": "±", r"\mp": "∓", r"\times": "×",
    r"\div": "÷", r"\approx": "≈", r"\simeq": "≃", r"\equiv": "≡",
    r"\neq": "≠", r"\ne": "≠", r"\leq": "≤", r"\le": "≤",
    r"\geq": "≥", r"\ge": "≥", r"\ll": "≪", r"\gg": "≫",
    r"\notin": "∉", r"\in": "∈", r"\subseteq": "⊆", r"\subset": "⊂",
    r"\supseteq": "⊇", r"\supset": "⊃", r"\cup": "∪", r"\cap": "∩",
    r"\forall": "∀", r"\exists": "∃", r"\emptyset": "∅",
    r"\leftrightarrow": "↔", r"\Leftrightarrow": "⇔",
    r"\rightarrow": "→", r"\Rightarrow": "⇒", r"\to": "→",
    r"\leftarrow": "←", r"\Leftarrow": "⇐", r"\mapsto": "↦",
    r"\cdot": "·", r"\cdots": "⋯", r"\ldots": "…", r"\dots": "…",
    r"\hbar": "ℏ", r"\degree": "°", r"\circ": "∘", r"\propto": "∝",
}

# Subscript and superscript translation
_SUB_DIGITS = {
    "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄", "5": "₅", "6": "₆", "7": "₇", "8": "₈", "9": "₉",
    "+": "₊", "-": "₋", "=": "₌", "(": "₍", ")": "₎",
    "a": "ₐ", "e": "ₑ", "h": "ₕ", "i": "ᵢ", "j": "ⱼ", "k": "ₖ", "l": "ₗ", "m": "ₘ", "n": "ₙ",
    "o": "ₒ", "p": "ₚ", "r": "ᵣ", "s": "ₛ", "t": "ₜ", "u": "ᵤ", "v": "ᵥ", "x": "ₓ",
}
_SUP_DIGITS = {
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
    "+": "⁺", "-": "⁻", "=": "⁼", "(": "⁽", ")": "⁾",
    "a": "ᵃ", "b": "ᵇ", "c": "ᶜ", "d": "ᵈ", "e": "ᵉ", "f": "ᶠ", "g": "ᵍ", "h": "ʰ", "i": "ⁱ", "j": "ʲ",
    "k": "ᵏ", "l": "ˡ", "m": "ᵐ", "n": "ⁿ", "o": "ᵒ", "p": "ᵖ", "r": "ʳ", "s": "ˢ", "t": "ᵗ", "u": "ᵘ",
    "v": "ᵛ", "w": "ʷ", "x": "ˣ", "y": "ʸ", "z": "ᶻ",
}
_STD_FUNCS = ("arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "sin", "cos", "tan", "cot", "sec", "csc", "log", "ln", "exp", "lim", "det", "max", "min", "sup", "inf")


def _extract_braced(s: str, start: int) -> Tuple[Optional[str], int]:
    """Read a balanced `{...}` group starting at or after whitespace from `start`."""
    i = start
    n = len(s)
    while i < n and s[i].isspace():
        i += 1
    if i >= n or s[i] != "{":
        return None, start
    depth = 0
    for j in range(i, n):
        ch = s[j]
        if ch == "\\" and j + 1 < n:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1 : j], j + 1
    return None, start


def _render_matrix_env(env: str, body: str) -> str:
    rows = [r.strip() for r in re.split(r"\\\\", body.strip()) if r.strip()]
    parsed = [[render_to_terminal_unicode(cell.strip()) for cell in r.split("&")] for r in rows]
    if not parsed:
        return ""
    if env in ("aligned", "align", "align*", "gather", "gather*"):
        return "\n".join(" ".join(c for c in row if c) for row in parsed)
    if env == "cases":
        lines = []
        for idx, row in enumerate(parsed):
            brace = "⎧" if idx == 0 and len(parsed) > 1 else ("⎩" if idx == len(parsed) - 1 and len(parsed) > 1 else "⎨")
            lines.append(f"{brace} " + "  if ".join(c for c in row if c))
        return "\n".join(lines)
    cols = max(len(r) for r in parsed)
    padded = [r + [""] * (cols - len(r)) for r in parsed]
    widths = [max((len(r[c]) for r in padded), default=1) for c in range(cols)]
    lb, rb = ("[", "]") if "b" in env else (("(", ")") if "p" in env else ("|", "|"))
    return "\n".join(f"{lb} " + "  ".join(r[c].rjust(widths[c]) for c in range(cols)) + f" {rb}" for r in padded)


def validate_latex(latex_str: str) -> Tuple[bool, Optional[str]]:
    """Validates brace balance and matching `\\begin{env}...\\end{env}` stack."""
    if not latex_str or not latex_str.strip():
        return False, "Empty LaTeX string."

    s = latex_str.strip()
    # Track curly braces independently so valid half-open intervals like [0, 1) pass.
    brace_depth = 0
    last_open = -1
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s):
            i += 2
            continue
        if ch == "{":
            if brace_depth == 0:
                last_open = i
            brace_depth += 1
        elif ch == "}":
            if brace_depth == 0:
                return False, f"Unmatched closing brace '}}' at position {i}."
            brace_depth -= 1
        i += 1
    if brace_depth > 0:
        return False, f"Unclosed brace '{{' opened at position {last_open}."

    # Stack-check environment names (\begin{env} must match \end{env}).
    env_stack: List[str] = []
    for m in re.finditer(r"\\(begin|end)\{([a-zA-Z0-9*]+)\}", s):
        kind, env_name = m.group(1), m.group(2)
        if kind == "begin":
            env_stack.append(env_name)
        else:
            if not env_stack:
                return False, f"Unexpected \\end{{{env_name}}} without matching \\begin."
            top = env_stack.pop()
            if top != env_name:
                return False, f"Mismatched environment: \\begin{{{top}}} closed by \\end{{{env_name}}}."
    if env_stack:
        return False, f"Unclosed environment '\\begin{{{env_stack[-1]}}}'."

    return True, None


def _render_math_core(expr: str) -> str:
    """Recursively render a single LaTeX math expression (no outer `$` delimiters)."""
    s = expr.strip()
    if not s:
        return ""

    # 1. Environments first (matrices, cases, aligned)
    env_pat = re.compile(r"\\begin\{([a-zA-Z0-9*]+)\}([\s\S]*?)\\end\{\1\}")
    s = env_pat.sub(lambda m: "\n" + _render_matrix_env(m.group(1), m.group(2)) + "\n", s)

    # 2. Protect row breaks inside math before spacing replacements
    s = s.replace("\\\\", "\n")

    # 3. Handle \text / \mathrm / \mathbf / \mathbb / \overline / \vec / \hat / \bar recursively
    i = 0
    out_parts: List[str] = []
    n = len(s)
    while i < n:
        if s.startswith(r"\frac", i) and (i + 5 == n or not s[i + 5].isalpha()):
            num, p1 = _extract_braced(s, i + 5)
            if num is not None:
                den, p2 = _extract_braced(s, p1)
                if den is not None:
                    rnum = _render_math_core(num)
                    rden = _render_math_core(den)
                    out_parts.append(f"({rnum} / {rden})")
                    i = p2
                    continue
        if s.startswith(r"\binom", i) and (i + 6 == n or not s[i + 6].isalpha()):
            num, p1 = _extract_braced(s, i + 6)
            if num is not None:
                den, p2 = _extract_braced(s, p1)
                if den is not None:
                    out_parts.append(f"C({_render_math_core(num)}, {_render_math_core(den)})")
                    i = p2
                    continue
        if s.startswith(r"\sqrt", i) and (i + 5 == n or not s[i + 5].isalpha()):
            pos = i + 5
            degree = ""
            while pos < n and s[pos].isspace():
                pos += 1
            if pos < n and s[pos] == "[":
                end_br = s.find("]", pos + 1)
                if end_br != -1:
                    degree = s[pos + 1 : end_br].strip()
                    pos = end_br + 1
            arg, p2 = _extract_braced(s, pos)
            if arg is not None:
                inner = _render_math_core(arg)
                if degree == "3":
                    out_parts.append(f"∛({inner})")
                elif degree == "4":
                    out_parts.append(f"∜({inner})")
                elif degree:
                    deg_sup = "".join(_SUP_DIGITS.get(c, c) for c in degree)
                    out_parts.append(f"{deg_sup}√({inner})")
                else:
                    out_parts.append(f"√({inner})")
                i = p2
                continue
        m_wrap = re.match(r"\\(text|mathrm|mathbf|mathit|operatorname|mathcal|mathbb|overline|bar|hat|vec|tilde)\s*\{", s[i:])
        if m_wrap:
            cmd = m_wrap.group(1)
            arg, p2 = _extract_braced(s, i + len(m_wrap.group(0)) - 1)
            if arg is not None:
                inner = _render_math_core(arg)
                if cmd == "hat":
                    inner = f"{inner}̂"
                elif cmd == "vec":
                    inner = f"{inner}⃗"
                elif cmd in ("bar", "overline"):
                    inner = f"{inner}̄"
                elif cmd == "tilde":
                    inner = f"{inner}̃"
                out_parts.append(inner)
                i = p2
                continue
        out_parts.append(s[i])
        i += 1
    s = "".join(out_parts)

    # 4. Standard functions, Greek letters & math operators (longest-first with word boundary)
    for fn in _STD_FUNCS:
        s = re.sub(r"\\" + fn + r"(?![a-zA-Z])", fn, s)
    for cmd, sym in sorted(_GREEK_SYMBOLS.items(), key=lambda kv: -len(kv[0])):
        s = re.sub(re.escape(cmd) + r"(?![a-zA-Z])", sym, s)
    for cmd, sym in sorted(_MATH_OPERATORS.items(), key=lambda kv: -len(kv[0])):
        s = re.sub(re.escape(cmd) + r"(?![a-zA-Z])", sym, s)

    # 5. Superscripts & subscripts (supports negative unbraced exponents like 10^-5)
    def _rep_sup(m):
        content = m.group(1) if m.group(1) is not None else m.group(2)
        return "".join(_SUP_DIGITS.get(c, c) for c in content)

    def _rep_sub(m):
        content = m.group(1) if m.group(1) is not None else m.group(2)
        return "".join(_SUB_DIGITS.get(c, c) for c in content)

    s = re.sub(r"\^\{([^{}]+)\}", _rep_sup, s)
    s = re.sub(r"\^(-?[0-9a-zA-Z])", _rep_sup, s)
    s = re.sub(r"_\{([^{}]+)\}", _rep_sub, s)
    s = re.sub(r"_(-?[0-9a-zA-Z])", _rep_sub, s)

    # 6. Delimiters & spacing
    s = re.sub(r"\\(?:left|right)([.()\[\]|{}])", lambda m: "" if m.group(1) == "." else m.group(1), s)
    s = re.sub(r"\\(?:quad|qquad)", "  ", s)
    s = re.sub(r"\\[,;! ]", " ", s)
    return s.strip()


def render_to_terminal_unicode(latex_str: str) -> str:
    """Convert LaTeX math (standalone or mixed prose with `$$`, `\\[`, `\\(`, `$`) to clean Unicode."""
    raw = (latex_str or "").strip()
    if not raw:
        return ""
    # Replace explicit math spans when mixed with prose so bare identifiers like `file_name` stay intact.
    has_delims = ("$$" in raw) or (r"\[" in raw) or (r"\(" in raw) or (raw.count("$") >= 2)
    if has_delims:
        out = re.sub(r"\$\$([\s\S]*?)\$\$", lambda m: _render_math_core(m.group(1)), raw)
        out = re.sub(r"\\\[([\s\S]*?)\\\]", lambda m: _render_math_core(m.group(1)), out)
        out = re.sub(r"\\\(([\s\S]*?)\\\)", lambda m: _render_math_core(m.group(1)), out)
        out = re.sub(r"\$([^$\n]+?)\$", lambda m: _render_math_core(m.group(1)), out)
        return out.strip()
    return _render_math_core(raw)


def detect_latex_compiler() -> Optional[str]:
    """Detects available LaTeX compiler on the system PATH."""
    for cmd in ("tectonic", "latexmk", "pdflatex", "xelatex", "lualatex"):
        if shutil.which(cmd):
            return cmd
    return None


def get_compiler_installation_instructions() -> str:
    """Returns platform-specific instructions on installing a modern, lightweight LaTeX compiler."""
    return (
        "No LaTeX compiler was found on your system PATH.\n"
        "To compile LaTeX documents to PDF, install one of the following:\n"
        "  1. Tectonic (Recommended — lightweight, self-contained, auto-downloads packages):\n"
        "     • Windows (winget): `winget install tectonic` or `cargo install tectonic`\n"
        "     • macOS: `brew install tectonic`\n"
        "     • Linux: `cargo install tectonic` or distribution package manager\n"
        "  2. TeX Live / MiKTeX:\n"
        "     • Windows: Install MiKTeX from https://miktex.org/\n"
        "     • macOS: `brew install --cask mactex-no-gui`\n"
        "     • Ubuntu/Debian: `sudo apt install texlive-latex-base`\n"
    )


def compile_latex_to_pdf(
    latex_content: str,
    output_pdf_path: str,
    timeout_seconds: int = 30,
) -> Dict[str, Any]:
    """Compiles a complete LaTeX document or fragment into a PDF using an installed compiler.

    Guarantees:
    - Never leaves temporary build files lying around
    - Constrained process with timeout
    - Honest error diagnostics on compilation failure
    - Non-destructive execution
    """
    compiler = detect_latex_compiler()
    if not compiler:
        return {
            "success": False,
            "error": "CompilerNotFound",
            "message": get_compiler_installation_instructions(),
        }

    # Ensure document has preamble if missing
    if r"\begin{document}" not in latex_content:
        latex_content = (
            "\\documentclass[11pt]{article}\n"
            "\\usepackage{amsmath,amssymb,amsfonts,bm}\n"
            "\\usepackage[utf8]{inputenc}\n"
            "\\usepackage{geometry}\n"
            "\\geometry{margin=1in}\n"
            "\\begin{document}\n"
            f"{latex_content}\n"
            "\\end{document}\n"
        )

    with tempfile.TemporaryDirectory(prefix="cat_latex_") as tmp_dir:
        tex_path = os.path.join(tmp_dir, "document.tex")
        with open(tex_path, "w", encoding="utf-8") as f:
            f.write(latex_content)

        cmd = []
        if compiler == "tectonic":
            cmd = ["tectonic", "-o", tmp_dir, tex_path]
        elif compiler == "latexmk":
            cmd = ["latexmk", "-pdf", "-interaction=nonstopmode", "-outdir=" + tmp_dir, tex_path]
        elif compiler in ("pdflatex", "xelatex", "lualatex"):
            cmd = [compiler, "-interaction=nonstopmode", "-output-directory=" + tmp_dir, tex_path]

        try:
            res = subprocess.run(
                cmd,
                cwd=tmp_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout_seconds,
            )
            generated_pdf = os.path.join(tmp_dir, "document.pdf")
            if res.returncode == 0 and os.path.exists(generated_pdf):
                os.makedirs(os.path.dirname(os.path.abspath(output_pdf_path)), exist_ok=True)
                shutil.copy2(generated_pdf, output_pdf_path)
                return {
                    "success": True,
                    "compiler": compiler,
                    "pdf_path": output_pdf_path,
                    "file_size_bytes": os.path.getsize(output_pdf_path),
                }
            else:
                return {
                    "success": False,
                    "compiler": compiler,
                    "error": "CompilationFailed",
                    "stdout": res.stdout[-1500:] if res.stdout else "",
                    "stderr": res.stderr[-1000:] if res.stderr else "",
                }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "compiler": compiler,
                "error": "TimeoutExpired",
                "message": f"Compilation timed out after {timeout_seconds} seconds.",
            }
        except Exception as e:
            return {
                "success": False,
                "compiler": compiler,
                "error": "ExecutionError",
                "message": str(e),
            }
