"""Regression tests for AI streaming timeout cutoff, mid-stream error concatenation,
and `runterminal` tool-call alias normalization.
"""

from __future__ import annotations

import json
import time

from calc_terminal import aicore, agent
from calc_terminal.tool_call_normalizer import normalize_tool_calls, resolve_tool_name


def test_runterminal_alias_resolves_to_run_terminal():
    assert resolve_tool_name("runterminal") == "run_terminal"
    raw = json.dumps({"action": "tool", "tool": "runterminal", "args": {"command": "echo ok"}})
    calls = normalize_tool_calls(raw, ["run_terminal"])
    assert len(calls) == 1
    assert calls[0].name == "run_terminal"
    assert calls[0].arguments == {"command": "echo ok"}


def test_nemotron_request_timeouts_are_generous():
    conn, idle, total = aicore.request_timeouts(
        {"provider": "nvidia", "model": "nvidia/nemotron-3.5-lightning-30b-a3b"},
        size_class="normal",
    )
    assert conn >= 5.0
    assert idle >= 90.0
    assert total >= 180.0

    _, _, large_total = aicore.request_timeouts(
        {"provider": "nvidia", "model": "nvidia/nemotron-3.5-lightning-30b-a3b"},
        size_class="large",
    )
    assert large_total >= 300.0


def test_query_ai_once_drops_truncated_json_on_midstream_timeout(monkeypatch):
    timeout_msg = (
        "The AI request timed out before the provider finished "
        "responding. Try again, or run `/model` to switch to a faster model."
    )

    def _fake_stream(*args, **kwargs):
        yield '{"action": "tool", "tool": "runterminal", "'
        yield timeout_msg

    monkeypatch.setattr(aicore, "_stream_ai_once", _fake_stream)
    out = aicore._query_ai_once("hi", config={"provider": "nvidia", "model": "x"})
    assert out == timeout_msg
    assert aicore.is_error_response(out) is True
    assert '{"action"' not in out


def test_clean_final_text_strips_truncated_tool_json_before_timeout():
    leaked = (
        '{"action": "tool", "tool": "runterminal", "'
        "The AI request timed out before the provider finished "
        "responding. Try again, or run `/model` to switch to a faster model."
    )
    cleaned = agent.clean_final_text(leaked)
    assert cleaned.startswith("The AI request timed out before the provider finished responding.")
    assert '{"action"' not in cleaned


def test_active_streaming_tokens_do_not_hit_initial_total_deadline(monkeypatch):
    """Simulate a stream whose first token arrives quickly and continues past
    `timeout_normal`, proving `_lines_with_deadline` does not kill active output."""

    class _FakeResp:
        status_code = 200
        headers = {"Content-Type": "text/event-stream"}

        def iter_lines(self, decode_unicode=True):
            yield 'data: {"choices":[{"delta":{"content":"hello "}}]}'
            time.sleep(0.15)
            yield 'data: {"choices":[{"delta":{"content":"world"}}]}'
            yield "data: [DONE]"

        def close(self):
            pass

    monkeypatch.setattr(aicore, "request_timeouts", lambda *a, **k: (5.0, 5.0, 0.05))
    monkeypatch.setattr(
        aicore,
        "_resolve_provider",
        lambda cfg: ("openai", "https://example.invalid/v1", "test-key", "test-model", 0.0, {}),
    )
    monkeypatch.setattr(aicore.requests, "post", lambda *a, **k: _FakeResp())
    monkeypatch.setattr(aicore, "record_usage", lambda *a, **k: None)

    chunks = list(
        aicore._stream_ai_once(
            "test",
            config={"provider": "nvidia", "model": "test-model", "api_key": "test-key"},
            size_class="normal",
        )
    )
    joined = "".join(chunks)
    assert joined == "hello world"
    assert "timed out" not in joined.lower()


def test_truncated_tool_json_with_prose_is_stripped_and_retried(monkeypatch):
    leaked = (
        "Let me verify the actual skills directory structure first, then read the configuration files.\n\n"
        '{"action": "tool", "tool": "runterminal", "args":'
    )
    cleaned = agent.clean_final_text(leaked)
    assert '{"action"' not in cleaned
    assert "runterminal" not in cleaned
    assert "Let me verify the actual skills directory structure first" in cleaned

    # run_agent retries once instead of leaking truncated tool-call JSON to user/Tester
    replies = iter([leaked, '{"action": "final", "text": "Verified cleanly."}'])
    monkeypatch.setattr(agent.aicore, "query_ai", lambda *a, **k: next(replies))
    out, _steps, _meta = agent.run_agent("check skills layout", verbose=False)
    assert out == "Verified cleanly."
    assert '{"action"' not in out
