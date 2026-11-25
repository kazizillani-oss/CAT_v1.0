"""
CAT Multi-Framework Automated Test Runner & Impact Selector.

Auto-detects test frameworks (pytest, unittest, vitest, jest, playwright, mocha),
maps changed files to impacted tests via ProjectGraph/filename heuristics, runs
real test processes, and parses genuine pass/fail/skip/duration/failure output.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional


SUPPORTED_FRAMEWORKS = ("pytest", "unittest", "vitest", "jest", "playwright", "mocha")


@dataclass
class TestRunSummary:
    framework: str
    command: str
    workspace: str
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    total: int = 0
    exit_code: int = 0
    success: bool = False
    duration_ms: float = 0.0
    failed_tests: List[str] = field(default_factory=list)
    stdout_tail: str = ""
    stderr_tail: str = ""
    target_files: List[str] = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def detect_frameworks(workspace_root: str) -> List[str]:
    """Inspect real manifests/configs in workspace_root to detect available test runners."""
    root = Path(workspace_root)
    if not root.is_dir():
        return []

    found: List[str] = []

    def _add(fw: str) -> None:
        if fw not in found:
            found.append(fw)

    # Node / JS / TS frameworks via package.json & config files
    pkg_json = root / "package.json"
    if pkg_json.is_file():
        try:
            pkg = json.loads(pkg_json.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            pkg = {}
        deps = {}
        for k in ("dependencies", "devDependencies", "peerDependencies"):
            if isinstance(pkg.get(k), dict):
                deps.update(pkg[k])
        scripts = pkg.get("scripts", {}) if isinstance(pkg.get("scripts"), dict) else {}
        test_script = str(scripts.get("test", "")).lower()

        if "vitest" in deps or "vitest" in test_script or any((root / f).exists() for f in ("vitest.config.ts", "vitest.config.js", "vitest.config.mjs")):
            _add("vitest")
        if "@playwright/test" in deps or "playwright" in deps or "playwright" in test_script or any((root / f).exists() for f in ("playwright.config.ts", "playwright.config.js")):
            _add("playwright")
        if "jest" in deps or "jest" in test_script or any((root / f).exists() for f in ("jest.config.js", "jest.config.ts", "jest.config.mjs", "jest.config.json")):
            _add("jest")
        if "mocha" in deps or "mocha" in test_script or any((root / f).exists() for f in (".mocharc.js", ".mocharc.json", ".mocharc.yml")):
            _add("mocha")

    # Python frameworks
    if any((root / f).exists() for f in ("pytest.ini", "pyproject.toml", "conftest.py", "setup.cfg")):
        _add("pytest")

    # Fallback file walk check if manifests minimal
    has_py_tests = False
    has_py_unittest = False
    for dirpath, dirs, filenames in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build")]
        for fn in filenames:
            low = fn.lower()
            if (low.startswith("test_") or low.endswith("_test.py")) and low.endswith(".py"):
                has_py_tests = True
                try:
                    sample = (Path(dirpath) / fn).read_text(encoding="utf-8", errors="ignore")[:800]
                    if "unittest.TestCase" in sample:
                        has_py_unittest = True
                except Exception:
                    pass
            elif re.search(r"\.(spec|test)\.(ts|tsx|js|jsx|mjs)$", low):
                if "vitest" not in found and "jest" not in found and "playwright" not in found and "mocha" not in found:
                    _add("jest")
        if len(found) >= 4:
            break

    if has_py_tests and "pytest" not in found:
        _add("pytest")
    if has_py_unittest:
        _add("unittest")
    return found


def select_impacted_tests(workspace_root: str, changed_files: List[str]) -> List[str]:
    """Find test files likely impacted by changed_files (using ProjectGraph + naming heuristics)."""
    root = Path(workspace_root).resolve()
    candidates: List[str] = []

    try:
        from .core.project_graph import project_graph
        project_graph.index_workspace(str(root))
        impacted = project_graph.impacted_tests(changed_files)
        for p in impacted:
            if os.path.isfile(p) and p not in candidates:
                candidates.append(p)
    except Exception:
        pass

    stems = {Path(cf).stem.lower() for cf in changed_files if cf}
    for dirpath, dirs, filenames in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build")]
        for fn in filenames:
            low = fn.lower()
            is_test = (
                (low.endswith(".py") and (low.startswith("test_") or low.endswith("_test.py")))
                or bool(re.search(r"\.(test|spec)\.(js|jsx|ts|tsx|mjs)$", low))
            )
            if not is_test:
                continue
            if any(st in low for st in stems):
                full = str(Path(dirpath) / fn)
                if full not in candidates:
                    candidates.append(full)
    return candidates


def parse_test_output(framework: str, output: str, exit_code: int) -> Dict[str, Any]:
    """Parse real stdout+stderr counts & failure identifiers per framework."""
    text = output or ""
    passed = 0
    failed = 0
    skipped = 0
    failed_tests: List[str] = []

    if framework == "pytest":
        for m in re.finditer(r"(\d+)\s+passed", text):
            passed = int(m.group(1))
        for m in re.finditer(r"(\d+)\s+failed", text):
            failed += int(m.group(1))
        for m in re.finditer(r"(\d+)\s+error", text):
            failed += int(m.group(1))
        for m in re.finditer(r"(\d+)\s+skipped", text):
            skipped = int(m.group(1))
        for line in text.splitlines():
            if line.startswith("FAILED "):
                failed_tests.append(line[7:].strip())
    elif framework == "unittest":
        m_ran = re.search(r"Ran\s+(\d+)\s+test", text)
        ran = int(m_ran.group(1)) if m_ran else 0
        m_fail = re.search(r"failures=(\d+)", text)
        m_err = re.search(r"errors=(\d+)", text)
        m_skip = re.search(r"skipped=(\d+)", text)
        failed = (int(m_fail.group(1)) if m_fail else 0) + (int(m_err.group(1)) if m_err else 0)
        skipped = int(m_skip.group(1)) if m_skip else 0
        passed = max(0, ran - failed - skipped)
        for m in re.finditer(r"^(?:FAIL|ERROR):\s+(.+)$", text, re.M):
            failed_tests.append(m.group(1).strip())
    elif framework in ("vitest", "jest", "playwright", "mocha"):
        m_p = re.search(r"(?:Tests:\s*.*?|)(\d+)\s+(?:passed|passing)", text, re.I)
        m_f = re.search(r"(?:Tests:\s*.*?|)(\d+)\s+(?:failed|failing)", text, re.I)
        m_s = re.search(r"(?:Tests:\s*.*?|)(\d+)\s+(?:skipped|pending)", text, re.I)
        if m_p:
            passed = int(m_p.group(1))
        if m_f:
            failed = int(m_f.group(1))
        if m_s:
            skipped = int(m_s.group(1))
        for line in text.splitlines():
            if re.match(r"^\s*(?:FAIL|×|✕|✗)\s+", line):
                failed_tests.append(line.strip()[:140])

    total = passed + failed + skipped
    if total == 0 and exit_code != 0 and failed == 0:
        failed = 1
        total = 1
    return {
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "total": total,
        "failed_tests": failed_tests[:25],
    }


_HISTORY: List[TestRunSummary] = []


def build_command(framework: str, target_files: Optional[List[str]] = None) -> List[str]:
    targets = [str(t) for t in (target_files or []) if t]
    if framework == "pytest":
        return [sys.executable, "-m", "pytest", "-q"] + targets
    if framework == "unittest":
        if targets:
            return [sys.executable, "-m", "unittest"] + targets
        return [sys.executable, "-m", "unittest", "discover"]
    npx = "npx.cmd" if os.name == "nt" else "npx"
    if framework == "vitest":
        return [npx, "vitest", "run"] + targets
    if framework == "jest":
        return [npx, "jest"] + targets
    if framework == "playwright":
        return [npx, "playwright", "test"] + targets
    if framework == "mocha":
        return [npx, "mocha"] + targets
    raise ValueError(f"Unsupported test framework: {framework}")


def run_tests(
    workspace_root: str,
    framework: Optional[str] = None,
    target_files: Optional[List[str]] = None,
    timeout_seconds: float = 120.0,
) -> TestRunSummary:
    """Execute real workspace tests and return parsed structured summary."""
    root = os.path.abspath(workspace_root or os.getcwd())
    detected = detect_frameworks(root)
    fw = framework or (detected[0] if detected else "pytest")
    cmd_list = build_command(fw, target_files)
    cmd_str = " ".join(cmd_list)

    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd_list,
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(5.0, float(timeout_seconds)),
        )
        combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
        parsed = parse_test_output(fw, combined, proc.returncode)
        summary = TestRunSummary(
            framework=fw,
            command=cmd_str,
            workspace=root,
            passed=parsed["passed"],
            failed=parsed["failed"],
            skipped=parsed["skipped"],
            total=parsed["total"],
            exit_code=proc.returncode,
            success=(proc.returncode == 0 and parsed["failed"] == 0),
            duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            failed_tests=parsed["failed_tests"],
            stdout_tail=(proc.stdout or "")[-2000:],
            stderr_tail=(proc.stderr or "")[-1000:],
            target_files=list(target_files or []),
        )
    except Exception as exc:
        summary = TestRunSummary(
            framework=fw,
            command=cmd_str,
            workspace=root,
            failed=1,
            total=1,
            exit_code=-1,
            success=False,
            duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            failed_tests=[f"{type(exc).__name__}: {exc}"],
            stderr_tail=str(exc),
            target_files=list(target_files or []),
        )

    _HISTORY.append(summary)
    if len(_HISTORY) > 100:
        del _HISTORY[:-100]
    return summary


def get_test_history(limit: int = 20) -> List[Dict[str, Any]]:
    return [r.to_dict() for r in _HISTORY[-limit:]]
