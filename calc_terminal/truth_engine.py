"""
CAT Truth Engine, Environment Intelligence & Stream Hygiene.

Addresses real failures observed in CAT CLI execution transcripts:
1. False success claims after exit code 1/2, timeouts, or unverified tool calls.
2. Linux commands (`ls -la ~/...`, `dir ~/.cat/skills/`) blindly run in Windows cmd.exe.
3. Degenerate stream repetition (`(testing environment)` x 500) and hallucinated
   `USER: TOOL RESULT:` transcripts inside assistant replies.
4. Raw ANSI mouse-tracking escape sequences leaking into tool output.
5. Nested JSON protocol blobs bypassing strip_tool_markup().
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import sys
from typing import Any, Dict, List, Optional, Tuple


STATUS_SUCCEEDED = "succeeded"
STATUS_VERIFIED = "verified"
STATUS_FAILED = "failed"
STATUS_TIMED_OUT = "timed_out"
STATUS_CANCELLED = "cancelled"
STATUS_PERMISSION_DENIED = "permission_denied"
STATUS_VERIFICATION_PENDING = "verification_pending"

_ANSI_RE = re.compile(
    r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]"
)

_SUCCESS_CLAIM_RE = re.compile(
    r"\b("
    r"successfully\s+installed|"
    r"installation\s+(?:is\s+)?complete|"
    r"installation\s+status\s*:\s*complete|"
    r"all\s+(?:installation\s+)?steps\s+(?:have\s+been\s+)?completed|"
    r"successfully\s+(?:created|deployed|pushed|fixed|configured|registered|enabled)"
    r")\b",
    re.IGNORECASE,
)

_FAILURE_PATTERNS = (
    r"\bexit\s+(?:code\s+)?[1-9]\d*\b",
    r"\bnot\s+recognized\s+as\s+an\s+internal\s+or\s+external\s+command\b",
    r"\binvalid\s+switch\b",
    r"\bthe\s+system\s+cannot\s+find\s+the\s+path\s+specified\b",
    r"\bno\s+such\s+file\s+or\s+directory\b",
    r"\bcommand\s+not\s+found\b",
    r"\bunknown\s+\w+\s+command\b",
    r"\bvalidation\s+failed\b",
    r"\bfailed\s+with\s+a\s+real\s+error\b",
    r"\btraceback\s+\(most\s+recent\s+call\s+last\)",
    r"\bskill\s+installation\s+failed\b",
    r"\berror\s+installing\s+skill\b",
    r"\busage:\s+cat\s+\[path\]",
)
_FAILURE_RE = re.compile("|".join(_FAILURE_PATTERNS), re.IGNORECASE)

TRUTH_ENGINE_POLICY = (
    "## Evidence & Truth Rules (Mandatory)\n"
    "1. Never claim an operation succeeded unless a tool verified its postconditions with exit code 0.\n"
    "2. Never invent tool outputs, file contents, citations, command flags, or MCP endpoints.\n"
    "3. Never emit fake `USER:` / `TOOL RESULT:` transcripts inside your response.\n"
    "4. If a command fails, times out, or is unverified, state exactly what failed and what remains unverified.\n"
    "5. Match terminal commands to the detected OS and active shell below — never run `ls -la ~/...` or `dir ~/...` in Windows `cmd.exe`."
)


def strip_ansi(text: str) -> str:
    """Remove ANSI CSI/OSC/control escape sequences from tool output."""
    if not text or "\x1b" not in text:
        return text or ""
    return _ANSI_RE.sub("", text)


def detect_environment(cwd: Optional[str] = None) -> Dict[str, str]:
    """Detect real runtime environment metadata (OS, arch, active shell, interpreters, cwd)."""
    os_name = platform.system()
    os_ver = platform.release()
    arch = platform.machine()
    shell_name = "unknown"
    shell_hint = ""

    if os_name == "Windows":
        comspec = os.environ.get("COMSPEC", "")
        ps_mod = os.environ.get("PSModulePath", "")
        if "pwsh" in comspec.lower():
            shell_name = "PowerShell 7 (pwsh)"
            shell_hint = "Use PowerShell cmdlets (Get-ChildItem, $env:USERPROFILE). Avoid bash `&&`/`||`."
        elif "cmd.exe" in comspec.lower():
            # Python subprocess(shell=True) on Windows always runs cmd.exe!
            shell_name = "Windows Command Prompt (cmd.exe)"
            shell_hint = (
                "subprocess(shell=True) executes via cmd.exe! "
                "Use `dir \"%USERPROFILE%\\path\"`, NOT `ls -la ~/...` or `dir ~/...` "
                "(forward slashes in `dir` fail with Invalid switch)."
            )
        elif ps_mod:
            shell_name = "Windows PowerShell"
            shell_hint = "Use PowerShell syntax and `$env:USERPROFILE`."
    else:
        sh = os.environ.get("SHELL", "/bin/sh")
        shell_name = os.path.basename(sh) or sh
        shell_hint = f"Use POSIX/{shell_name} syntax."

    node_path = shutil.which("node") or "not found"
    return {
        "os": f"{os_name} {os_ver} ({arch})",
        "shell": shell_name,
        "shell_hint": shell_hint,
        "python": f"{platform.python_version()} ({sys.executable})",
        "node": node_path,
        "cwd": cwd or os.getcwd(),
    }


def format_environment_prompt(cwd: Optional[str] = None) -> str:
    env = detect_environment(cwd=cwd)
    return (
        "## Execution Environment\n"
        f"- OS: {env['os']}\n"
        f"- Shell: {env['shell']}\n"
        f"- Shell rule: {env['shell_hint']}\n"
        f"- Python: {env['python']}\n"
        f"- Node: {env['node']}\n"
        f"- Working directory: {env['cwd']}"
    )


def classify_tool_result(tool_name: str, observation: Any) -> Tuple[str, str]:
    """Classify a tool observation honestly into an explicit status + concise reason."""
    raw = strip_ansi(str(observation or "")).strip()
    low = raw.lower()
    if not raw:
        return STATUS_VERIFICATION_PENDING, "empty output"
    if "interrupted by user" in low or "cancelled by user" in low:
        return STATUS_CANCELLED, "cancelled"
    if "timed out after" in low or "exit 124" in low:
        return STATUS_TIMED_OUT, "timed out"
    if low.startswith(("permission denied", "refused:", "denied:", "action blocked")):
        return STATUS_PERMISSION_DENIED, "permission denied"

    # Explicit terminal exit codes
    m_exit = re.search(r"\bexit(?:\s+code)?\s+(\d+)\b", low)
    if m_exit:
        code = int(m_exit.group(1))
        if code != 0:
            return STATUS_FAILED, f"exit code {code}"
        return STATUS_SUCCEEDED, "exit 0"

    if _FAILURE_RE.search(raw):
        m = _FAILURE_RE.search(raw)
        return STATUS_FAILED, (m.group(0)[:60] if m else "tool error")

    if tool_name in ("install_skill", "write_file", "edit_file"):
        if "successfully" in low or "enabled skill" in low or "wrote" in low or "updated" in low:
            return STATUS_VERIFICATION_PENDING, "postcondition check recommended"

    return STATUS_SUCCEEDED, "ok"


def collapse_repetitions(text: str, max_repeat: int = 3) -> str:
    """Collapse degenerate repeated lines (e.g. `(testing environment)` x 500)
    and truncate hallucinated `USER: TOOL RESULT:` fake transcripts."""
    if not text or not isinstance(text, str):
        return text or ""

    # Truncate hallucinated fake conversation continuation inside assistant output
    fake_turn = re.search(r"\n\s*(?:USER|HUMAN)\s*:\s*TOOL\s+RESULT\b", text, re.IGNORECASE)
    if fake_turn:
        text = text[:fake_turn.start()].rstrip()

    lines = text.splitlines()
    out: List[str] = []
    prev_norm: Optional[str] = None
    run_len = 0
    dropped = 0
    for line in lines:
        norm = line.strip()
        if norm and norm == prev_norm:
            run_len += 1
            if run_len <= max_repeat:
                out.append(line)
            else:
                dropped += 1
        else:
            if dropped > 0:
                out.append(f"... [{dropped} duplicate line(s) suppressed]")
                dropped = 0
            prev_norm = norm
            run_len = 1
            out.append(line)
    if dropped > 0:
        out.append(f"... [{dropped} duplicate line(s) suppressed]")
    return "\n".join(out).strip()


def verify_postconditions(steps: List[Tuple[Any, ...]], final_text: str) -> Dict[str, Any]:
    """Check whether final_text makes success claims unsupported by actual step results."""
    failed: List[str] = []
    timed_out: List[str] = []
    pending: List[str] = []
    for step in (steps or []):
        name = str(step[0]) if len(step) > 0 else "tool"
        args = step[1] if len(step) > 1 and isinstance(step[1], dict) else {}
        obs = step[2] if len(step) > 2 else ""
        st, reason = classify_tool_result(name, obs)
        target = str(args.get("command") or args.get("path") or args.get("target") or "").strip()[:60]
        label = f"`{name}`" + (f" ({target})" if target else "") + f" [{reason}]"
        if st == STATUS_FAILED:
            failed.append(label)
        elif st == STATUS_TIMED_OUT:
            timed_out.append(label)
        elif st == STATUS_VERIFICATION_PENDING:
            pending.append(label)

    has_success_claim = bool(_SUCCESS_CLAIM_RE.search(final_text or ""))
    false_success = bool(has_success_claim and (failed or timed_out))
    notes: List[str] = []
    if false_success:
        issues = failed + timed_out
        notes.append(
            "**Verification Check — Incomplete / Failed Steps Detected:** "
            "The summary above claimed completion, but these tool calls actually failed or timed out:\n"
            + "\n".join(f"- {it}" for it in issues[:8])
        )
    elif has_success_claim and pending and not steps:
        notes.append("**Verification Check:** No tool verification ran for that success claim.")
    return {
        "verified": not false_success and not failed and not timed_out,
        "false_success_detected": false_success,
        "failed_steps": failed,
        "timed_out_steps": timed_out,
        "pending_steps": pending,
        "notice": "\n\n".join(notes),
    }


def strip_nested_json_protocol(text: str) -> str:
    """Remove embedded JSON protocol objects containing `"action": "tool"|"final"`
    even when they contain nested `"args": {...}` dictionaries."""
    if not text or '"action"' not in text:
        return text or ""
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "{":
            depth = 0
            in_str = False
            esc = False
            end = -1
            for j in range(i, n):
                ch = text[j]
                if esc:
                    esc = False
                    continue
                if ch == "\\" and in_str:
                    esc = True
                    continue
                if ch == '"':
                    in_str = not in_str
                    continue
                if not in_str:
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                        if depth == 0:
                            end = j + 1
                            break
            if end != -1:
                blob = text[i:end]
                if re.search(r'"action"\s*:\s*"(?:tool|final|finish|done|answer)"', blob):
                    i = end
                    continue
        out.append(text[i])
        i += 1
    return "".join(out)
