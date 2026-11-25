"""
CCT Security Scanner — real static analysis (Python `ast` module + secret scan),
providing actionable findings AND concrete remediation guidance before code runs.
"""

from __future__ import annotations

import ast
import os
import re
from typing import List, Dict, Any

HIGH = "high"
MEDIUM = "medium"
LOW = "low"

_DANGEROUS_CALLS = {
    "eval": HIGH,
    "exec": HIGH,
    "compile": MEDIUM,
    "__import__": MEDIUM,
}
_DANGEROUS_MODULES = {
    "os": MEDIUM,
    "subprocess": HIGH,
    "shutil": MEDIUM,
    "socket": HIGH,
    "ctypes": HIGH,
    "multiprocessing": MEDIUM,
    "pickle": HIGH,
    "marshal": HIGH,
    "importlib": MEDIUM,
    "sys": LOW,
}
_DANGEROUS_ATTRS = {
    "system": HIGH,
    "popen": HIGH,
    "spawn": HIGH,
    "remove": MEDIUM,
    "rmtree": HIGH,
    "unlink": MEDIUM,
    "chmod": MEDIUM,
    "kill": HIGH,
    "fork": HIGH,
    "loads": MEDIUM,
}

_REMEDIATIONS = {
    "eval": "Use `ast.literal_eval()` or an explicit expression parser instead of `eval()`.",
    "exec": "Avoid dynamic `exec()`; dispatch to explicit registered functions.",
    "subprocess": "Pass argument lists with `shell=False` and validate inputs strictly.",
    "os": "Prefer `pathlib.Path` for paths and avoid `os.system()` / `os.popen()`.",
    "pickle": "Avoid deserializing untrusted data with `pickle`; use JSON or MsgPack.",
    "marshal": "Do not load untrusted bytecode with `marshal`; use JSON.",
    "ctypes": "Isolate native FFI calls or run inside an OS-enforced sandbox.",
    "socket": "Restrict outbound hosts and enforce TLS certificate verification.",
    "secret": "Move credentials into environment variables / secret manager and rotate exposed keys immediately.",
}


class Finding:
    __slots__ = ("severity", "line", "message", "remediation")

    def __init__(self, severity: str, line: int, message: str, remediation: str = ""):
        self.severity = severity
        self.line = line
        self.message = message
        self.remediation = remediation

    def to_dict(self) -> Dict[str, Any]:
        return {
            "severity": self.severity,
            "line": self.line,
            "message": self.message,
            "remediation": self.remediation,
        }

    def __repr__(self) -> str:
        return f"[{self.severity.upper()}] line {self.line}: {self.message}"


def scan_secrets(text: str) -> List[Finding]:
    """Detect exposed API keys/tokens with remediation guidance."""
    findings: List[Finding] = []
    try:
        from .core.security_layer import SECRET_PATTERNS
    except Exception:
        return findings

    compiled = [(re.compile(pat), label) for pat, label in SECRET_PATTERNS]
    for lineno, line in enumerate((text or "").splitlines(), start=1):
        for rx, label in compiled:
            if rx.search(line):
                findings.append(Finding(
                    HIGH,
                    lineno,
                    f"Potential exposed credential ({label})",
                    _REMEDIATIONS["secret"],
                ))
                break
    return findings


def scan_code(code: str) -> List[Finding]:
    """Static AST + secret scan returning Finding objects with remediation guidance."""
    findings: List[Finding] = scan_secrets(code)
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        findings.append(Finding(LOW, getattr(e, "lineno", 0) or 0, f"Syntax error: {e.msg}"))
        return findings

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name.split(".")[0]
                if mod in _DANGEROUS_MODULES:
                    findings.append(Finding(
                        _DANGEROUS_MODULES[mod],
                        node.lineno,
                        f"imports '{mod}' — can affect the host system if misused",
                        _REMEDIATIONS.get(mod, "Review module usage carefully."),
                    ))
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if mod in _DANGEROUS_MODULES:
                findings.append(Finding(
                    _DANGEROUS_MODULES[mod],
                    node.lineno,
                    f"imports from '{mod}' — can affect the host system if misused",
                    _REMEDIATIONS.get(mod, "Review module usage carefully."),
                ))
        elif isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Name) and fn.id in _DANGEROUS_CALLS:
                findings.append(Finding(
                    _DANGEROUS_CALLS[fn.id],
                    node.lineno,
                    f"calls {fn.id}(...) — dynamic code execution",
                    _REMEDIATIONS.get(fn.id, "Avoid dynamic code execution."),
                ))
            elif isinstance(fn, ast.Attribute) and fn.attr in _DANGEROUS_ATTRS:
                base = fn.value.id if isinstance(fn.value, ast.Name) else "?"
                rem = _REMEDIATIONS.get(base, "Validate arguments and prefer safer pathlib/subprocess helpers.")
                findings.append(Finding(
                    _DANGEROUS_ATTRS[fn.attr],
                    node.lineno,
                    f"calls {base}.{fn.attr}(...) — potentially dangerous operation",
                    rem,
                ))
        elif isinstance(node, ast.Attribute) and node.attr in ("__globals__", "__subclasses__", "__bases__"):
            findings.append(Finding(
                MEDIUM,
                node.lineno,
                f"accesses {node.attr} — a classic sandbox-escape technique",
                "Remove reflection access into Python internals.",
            ))

    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open":
            mode = None
            if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                mode = node.args[1].value
            for kw in node.keywords:
                if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
                    mode = kw.value.value
            if mode and any(c in str(mode) for c in "wax+"):
                findings.append(Finding(
                    MEDIUM,
                    node.lineno,
                    f"opens a file for writing (mode='{mode}')",
                    "Ensure write target path stays constrained inside the active workspace.",
                ))

    return findings


def scan_file(path: str) -> List[Finding]:
    """Scan a workspace file cleanly (AST for Python, secret scan for any text file)."""
    if not os.path.isfile(path):
        return []
    try:
        content = open(path, "r", encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    if path.lower().endswith(".py"):
        return scan_code(content)
    return scan_secrets(content)


def risk_level(findings: List[Finding]) -> str:
    if any(f.severity == HIGH for f in findings):
        return HIGH
    if any(f.severity == MEDIUM for f in findings):
        return MEDIUM
    if findings:
        return LOW
    return "none"


def summarize(findings: List[Finding]) -> str:
    """Short human-readable summary line for a permission card."""
    if not findings:
        return "No risky patterns detected."
    counts: Dict[str, int] = {}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1
    parts = [f"{counts[s]} {s}" for s in (HIGH, MEDIUM, LOW) if s in counts]
    return ", ".join(parts) + " finding(s)"
