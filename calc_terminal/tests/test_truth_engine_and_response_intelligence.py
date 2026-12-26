"""Regression tests reproducing EVERY failure from the user's real exported `Hi` chat
and verifying CAT Truth Engine, Environment Intelligence, and Stream Hygiene."""

import pytest


def test_classify_tool_result_catches_real_transcript_failures():
    from calc_terminal.truth_engine import (
        classify_tool_result,
        STATUS_FAILED,
        STATUS_TIMED_OUT,
        STATUS_PERMISSION_DENIED,
        STATUS_VERIFICATION_PENDING,
        STATUS_SUCCEEDED,
    )

    samples = [
        ("run_terminal", "'ls' is not recognized as an internal or external command,\n✗ exit code 1 (0.25s)", STATUS_FAILED),
        ("run_terminal", "usage: cat [path] [options]\n✗ exit code 2 (1.57s)", STATUS_FAILED),
        ("run_terminal", "Unknown skills command: install. Run `cat skills --help`.\n✗ exit code 1 (2.05s)", STATUS_FAILED),
        ("run_terminal", "'gnu8085' is not recognized as an internal or external command\n✗ exit code 1 (0.17s)", STATUS_FAILED),
        ("run_terminal", 'Invalid switch - ".cat".\n✗ exit code 1 (0.3s)', STATUS_FAILED),
        ("archive_extract", "Tool 'archive_extract' execution timed out after 45s.", STATUS_TIMED_OUT),
        ("write_file", "Permission denied by user.", STATUS_PERMISSION_DENIED),
        ("install_skill", "Successfully installed 'demo-skill'.", STATUS_VERIFICATION_PENDING),
        ("run_terminal", "ok\n✓ success (0.1s)", STATUS_SUCCEEDED),
    ]
    for tool, obs, expected in samples:
        got, reason = classify_tool_result(tool, obs)
        assert got == expected, f"{tool}: got {got} ({reason}), expected {expected} for {obs!r}"


def test_strip_ansi_removes_mouse_tracking_leaks():
    from calc_terminal.truth_engine import strip_ansi

    raw = "Unknown skills command: install.\n\x1b[?1000l\x1b[?1002l\x1b[?1003l\x1b[?1049l\x1b[?25h"
    cleaned = strip_ansi(raw)
    assert "\x1b" not in cleaned
    assert "Unknown skills command: install." in cleaned


def test_collapse_repetitions_and_fake_user_tool_result():
    from calc_terminal.agent import clean_final_text

    spam = (
        'Let me check Python.\n'
        '{"action": "tool", "tool": "run_terminal", "args": {"command": "python -c \\"print(1)\\""}}\n'
        'USER: TOOL RESULT: [run_terminal] C:\\Users\\ADMIN>python\n\n'
        + "\n\n".join(["(testing environment)"] * 120)
    )
    cleaned = clean_final_text(spam)
    assert "USER: TOOL RESULT:" not in cleaned
    assert '"action": "tool"' not in cleaned
    assert cleaned.count("(testing environment)") == 0


def test_mojibake_checkmark_and_nested_protocol_strip():
    from calc_terminal.agent import repair_mojibake, strip_tool_markup

    assert "✓" in repair_mojibake("Skill Installation Complete â")
    leaked = 'Before {"action": "tool", "tool": "x", "args": {"nested": {"a": 1}}} After'
    stripped = strip_tool_markup(leaked)
    assert '"action"' not in stripped
    assert "Before" in stripped and "After" in stripped


def test_verify_postconditions_flags_false_success_claims():
    from calc_terminal.truth_engine import verify_postconditions

    steps = [
        ("run_terminal", {"command": "ls -la ~/.cat/skills/"}, "'ls' is not recognized\n✗ exit code 1 (0.2s)"),
        ("run_terminal", {"command": "cat skill install x"}, "Unknown skills command: install.\n✗ exit code 1 (2.0s)"),
    ]
    res = verify_postconditions(steps, "The skill has been successfully installed! Installation Status: Complete.")
    assert res["verified"] is False
    assert res["false_success_detected"] is True
    assert "Verification Check" in res["notice"]
    assert len(res["failed_steps"]) == 2


def test_environment_intelligence_reports_real_windows_shell():
    from calc_terminal.truth_engine import format_environment_prompt, detect_environment

    env = detect_environment()
    assert env["os"] and env["shell"] and env["python"] and env["cwd"]
    prompt = format_environment_prompt()
    assert "Execution Environment" in prompt
    assert "cmd.exe" in prompt or "PowerShell" in prompt or "Shell:" in prompt
