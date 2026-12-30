"""Regression tests for free & no-API-key AI provider reliability."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import requests

from calc_terminal import aicore, model as model_ui
from calc_terminal.models import manager as models_mgr
from calc_terminal.resilience.capability_matcher import CapabilityMatcher
from calc_terminal.resilience.failover_engine import FailoverEngine
from calc_terminal.resilience.types import FailureType, SecurityLevel


def test_failover_engine_should_failover_auth_error_no_attribute_error():
    engine = FailoverEngine()
    assert engine.should_failover("HTTP 401 unauthorized") is True
    assert engine.should_failover("Error: 403 forbidden") is True
    assert engine.should_failover("Here is a normal answer mentioning 401 and api key.") is False


def test_normalize_provider_model_preserves_free_nemotron_on_gateways():
    assert aicore._normalize_provider_model(
        "kilo-free", "nvidia/nemotron-3.5-lightning:free", "https://api.kilo.ai/api/gateway"
    ) == "nvidia/nemotron-3.5-lightning:free"
    assert aicore._normalize_provider_model(
        "kilo-free", "nvidia/nemotron-3.5-super-vl:free", "https://api.kilo.ai/api/gateway"
    ) == "nvidia/nemotron-3.5-super-vl:free"
    assert aicore._normalize_provider_model(
        "kilo-free", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free", "https://api.kilo.ai/api/gateway"
    ) == "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free"
    assert aicore._normalize_provider_model(
        "openrouter", "nvidia/nemotron-3-super-120b-a12b:free", "https://openrouter.ai/api/v1"
    ) == "nvidia/nemotron-3-super-120b-a12b:free"
    # Direct NVIDIA NIM aliases still resolve as before
    assert aicore._normalize_provider_model(
        "nvidia", "nematron 3.5 lightning", "https://integrate.api.nvidia.com/v1"
    ) == "nvidia/nemotron-3.5-lightning-30b-a3b"


def test_sse_error_chunk_triggers_error_and_failover():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {"Content-Type": "text/event-stream"}
    mock_resp.iter_lines.return_value = iter([
        'data: {"error":{"message":"Provider returned error","code":429}}',
    ])
    mock_resp.close = MagicMock()

    cfg = {
        "provider": "kilo-free",
        "model": "kilo-auto/free",
        "base_url": "https://api.kilo.ai/api/gateway",
        "api_style": "openai",
        "api_key": "",
        "needs_key": False,
    }
    with patch("calc_terminal.aicore.requests.post", return_value=mock_resp):
        out = "".join(aicore._stream_ai_once("hi", config=cfg))
    assert aicore.is_error_response(out)
    assert "rate limit" in out.lower() or "429" in out


def test_non_streaming_json_response_in_openai_path():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {"Content-Type": "application/json"}
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": "Hello from JSON"}}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 3},
    }
    mock_resp.close = MagicMock()

    cfg = {
        "provider": "kilo-free",
        "model": "upstage/solar-mini-4-5-free",
        "base_url": "https://api.kilo.ai/api/gateway",
        "api_style": "openai",
        "api_key": "",
        "needs_key": False,
    }
    with patch("calc_terminal.aicore.requests.post", return_value=mock_resp):
        out = "".join(aicore._stream_ai_once("hi", config=cfg))
    assert out == "Hello from JSON"


def test_no_key_401_yields_anonymous_message_not_invalid_key():
    mock_resp = MagicMock()
    mock_resp.status_code = 401
    mock_resp.headers = {"Content-Type": "application/json"}
    mock_resp.json.return_value = {"error": {"message": "You need to sign in to use this model."}}
    mock_resp.text = json.dumps(mock_resp.json.return_value)
    mock_resp.close = MagicMock()

    cfg = {
        "provider": "kilo-free",
        "model": "kilo-auto/free",
        "base_url": "https://api.kilo.ai/api/gateway",
        "api_style": "openai",
        "api_key": "",
        "needs_key": False,
    }
    with patch("calc_terminal.aicore.requests.post", return_value=mock_resp):
        out = "".join(aicore._stream_ai_once("hi", config=cfg))
    assert out.startswith("Anonymous free access ")
    assert "Invalid API key" not in out
    assert aicore.is_error_response(out) is True
    assert aicore._retryable_failure(out) is False


def test_non_ollama_localhost_connection_error_gives_clear_hint():
    cfg = {
        "provider": "aphrodite-engine",
        "model": "aphrodite-loaded-model",
        "base_url": "http://localhost:2242/v1",
        "api_style": "openai",
        "api_key": "",
        "needs_key": False,
    }
    with patch("calc_terminal.aicore.requests.post", side_effect=requests.exceptions.ConnectionError("refused")):
        out = "".join(aicore._stream_ai_once("hi", config=cfg))
    assert "aphrodite-engine" in out
    assert "Ollama" not in out
    assert "Kilo Gateway" in out
    assert aicore.is_error_response(out) is True


def test_cross_fallback_targets_and_free_policy():
    matcher = CapabilityMatcher()
    assert matcher.is_free_provider("kilo-free", "kilo-auto/free") is True
    assert matcher.is_free_provider("ovhcloud-free", "Qwen3.8-27B") is True
    assert matcher.is_free_provider("pollinations", "openai-fast") is True
    assert matcher.is_free_provider("openrouter", "nvidia/nemotron-3-nano:free") is True

    engine = FailoverEngine()
    with patch("calc_terminal.providers.provider_manager.backup_configs", return_value=[]):
        kilo_targets = engine.build_failover_targets(
            {"provider": "kilo-free", "model": "kilo-auto/free", "base_url": "https://api.kilo.ai/api/gateway", "api_key": "", "needs_key": False},
            privacy_policy="local_first",
            security_level=SecurityLevel.BALANCED,
        )
        kilo_pairs = [(t.provider, t.model) for t in kilo_targets]
        assert ("ovhcloud-free", "Qwen3.8-27B") in kilo_pairs
        assert ("pollinations", "openai-fast") in kilo_pairs

        ovh_targets = engine.build_failover_targets(
            {"provider": "ovhcloud-free", "model": "Qwen3.8-27B", "base_url": "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1", "api_key": "", "needs_key": False},
            privacy_policy="local_first",
            security_level=SecurityLevel.BALANCED,
        )
        ovh_pairs = [(t.provider, t.model) for t in ovh_targets]
        assert ("kilo-free", "kilo-auto/free") in ovh_pairs
        assert ("pollinations", "openai-fast") in ovh_pairs

        poll_targets = engine.build_failover_targets(
            {"provider": "pollinations", "model": "openai-fast", "base_url": "https://text.pollinations.ai/openai", "api_key": "", "needs_key": False},
            privacy_policy="local_first",
            security_level=SecurityLevel.BALANCED,
        )
        poll_pairs = [(t.provider, t.model) for t in poll_targets]
        assert ("kilo-free", "kilo-auto/free") in poll_pairs
        assert ("ovhcloud-free", "Qwen3.8-27B") in poll_pairs
        # Pollinations aliases must NOT be stacked as Tier-1 fallbacks (1-request-at-a-time Classic API)
        assert all(not (p == "pollinations" and m != "openai-fast") for p, m in poll_pairs)


def test_ovhcloud_free_filter_excludes_audio_image_guard_and_404():
    raw = [
        "nvr-tts-en-us",
        "stable-diffusion-xl-base-v10",
        "Qwen3Guard-Gen-8B",
        "clef-flash",
        "solaria-3",
        "Qwen3.8-27B",
        "New-Future-Model-2027",
    ]
    out = models_mgr._filter_free_gateway_models("ovhcloud-free", raw)
    assert out[0] == "Qwen3.8-27B"
    assert "nvr-tts-en-us" not in out
    assert "stable-diffusion-xl-base-v10" not in out
    assert "Qwen3Guard-Gen-8B" not in out
    assert "clef-flash" not in out
    assert "solaria-3" not in out
    assert "New-Future-Model-2027" in out


def test_local_daemon_detector_discovers_live_server_and_models():
    import http.server
    import threading
    from calc_terminal.providers import free_and_local_hub as hub

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps({"data": [{"id": "local-test-coder-7b"}]}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            return

    srv = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        fake_daemons = (
            {"id": "lmstudio", "name": "LM Studio", "port": port, "base_url": f"http://localhost:{port}/v1", "probe_path": "/v1/models", "style": "openai"},
        )
        with patch.object(hub, "LOCAL_DAEMONS", fake_daemons):
            res = hub.detect_local_daemons(tcp_timeout=0.3, http_timeout=1.0, write_model_cache=False)
        assert res["lmstudio"]["online"] is True
        assert res["lmstudio"]["models"] == ["local-test-coder-7b"]
    finally:
        srv.shutdown()
        srv.server_close()


def test_kilo_free_model_filter_excludes_paid_and_known_bad():
    raw = [
        "openai/gpt-4o",
        "anthropic/claude-sonnet-4",
        "liquid/lfm-3-1.7b:free",
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "scaledown/toolcall:free",
        "google/lyria-4",
        "custom-vendor/awesome-model:free",
        "kilo-auto/free",
    ]
    out = models_mgr._filter_free_gateway_models("kilo-free", raw)
    assert out[0] == "kilo-auto/free"
    assert "openai/gpt-4o" not in out
    assert "anthropic/claude-sonnet-4" not in out
    assert "liquid/lfm-3-1.7b:free" not in out
    assert "nvidia/nemotron-3-ultra-550b-a55b:free" not in out
    assert "scaledown/toolcall:free" not in out
    assert "google/lyria-4" not in out
    assert "custom-vendor/awesome-model:free" in out


def test_rate_limit_quota_and_server_errors_recognized_for_failover():
    assert aicore.is_error_response("kilo-free rate limit hit. Wait a moment and retry, or run `/model` to switch providers.") is True
    assert aicore.is_error_response("kilo-free quota exceeded. Run `/model` to switch to a free provider or add credits to your account.") is True
    assert aicore.is_error_response("kilo-free server error. This is usually temporary — try again in a moment, or run `/model` to switch.") is True
    assert aicore.is_error_response("Endpoint on freebuff returned an HTML 404 webpage instead of an OpenAI API response.") is True
    # Normal assistant prose must NOT trigger failover
    assert aicore.is_error_response("To handle a rate limit hit in Python, use exponential backoff:\n```python\ntime.sleep(2)\n```") is False


def test_stream_ai_auto_fails_over_on_free_rate_limit():
    cfg = {
        "provider": "kilo-free",
        "model": "kilo-auto/free",
        "base_url": "https://api.kilo.ai/api/gateway",
        "api_style": "openai",
        "api_key": "",
        "needs_key": False,
    }
    calls = []

    def fake_once(prompt, system_prompt=None, history=None, config=None, attachments=None, size_class="normal", request_id=None):
        calls.append((config.get("provider"), config.get("model")))
        if len(calls) == 1:
            yield "kilo-free rate limit hit. Wait a moment and retry, or run `/model` to switch providers."
        else:
            yield "Recovered via failover!"

    with patch("calc_terminal.aicore._stream_ai_once", side_effect=fake_once), \
         patch("calc_terminal.providers.provider_manager.backup_configs", return_value=[]):
        out = "".join(aicore.stream_ai("hello", config=cfg))
    assert out == "Recovered via failover!"
    assert len(calls) == 2
    assert calls[0] == ("kilo-free", "kilo-auto/free")
    assert calls[1] != calls[0]


def test_ovhcloud_free_compacts_short_and_fails_over_long_prompt():
    # Long user prompt (> ~860 chars) immediately fails over without sending 400
    cfg = {
        "provider": "ovhcloud-free",
        "model": "Qwen3.8-27B",
        "base_url": "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1",
        "api_style": "openai",
        "api_key": "",
        "needs_key": False,
    }
    with patch("calc_terminal.aicore.requests.post") as mock_post:
        out = "".join(aicore._stream_ai_once("x" * 1200, config=cfg))
    assert not mock_post.called
    assert out.startswith("Anonymous free access ")
    assert aicore.is_error_response(out) is True

    # Agent tool-calling system prompt must NEVER be stripped on ovhcloud-free — fail over instead
    with patch("calc_terminal.aicore.requests.post") as mock_post:
        out_agent = "".join(aicore._stream_ai_once(
            "List files",
            system_prompt='Available tools: list_directory. Reply {"action": "tool", "tool": "list_directory", "args": {}}',
            config=cfg,
        ))
    assert not mock_post.called
    assert out_agent.startswith("Anonymous free access ")
    assert aicore.is_error_response(out_agent) is True

    # Short non-agent chat prompt compacts system prompt strictly under 1000 chars total
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {"Content-Type": "application/json"}
    mock_resp.json.return_value = {"choices": [{"message": {"content": "OK"}}]}
    mock_resp.close = MagicMock()
    with patch("calc_terminal.aicore.requests.post", return_value=mock_resp) as mock_post:
        out2 = "".join(aicore._stream_ai_once("Reply OK", system_prompt="S" * 5000, config=cfg))
    assert out2 == "OK"
    sent_msgs = mock_post.call_args.kwargs["json"]["messages"]
    assert sum(len(m["content"]) for m in sent_msgs) <= 950


def test_cat_mouse_cursor_builds_valid_cur_files(tmp_path):
    from calc_terminal.ui import cat_mouse_cursor
    built = cat_mouse_cursor.build_cat_cursors(output_dir=tmp_path)
    assert "--cur-auto" in built
    assert "--cur-ptr" in built
    assert "--cur-text" in built
    for _k, path in built.items():
        data = path.read_bytes()
        assert data[:4] == b"\x00\x00\x02\x00"  # ICONDIR cursor header
        assert len(data) > 1000


def test_opencode_harness_aliases_and_cursor_styles():
    from calc_terminal.providers import free_and_local_hub as hub
    from calc_terminal.ui import cat_cursor

    assert hub.normalize_opencode_model("deepseek-v4.1-flash") == "opencode/deepseek-v4.1-flash-free"
    assert hub.normalize_opencode_model("opencode-auto") == "opencode/deepseek-v4.1-flash-free"
    assert hub.normalize_opencode_model("big-pickle") == "opencode/big-pickle"
    assert hub.normalize_opencode_model("omniroute/oc/deepseek-v4-flash-free") == "omniroute/oc/deepseek-v4-flash-free"

    assert "paw-bar" in cat_cursor.CURSOR_STYLES
    assert "\x1b[5 q" in cat_cursor.build_escape_sequence("paw-bar")
    assert "\x1b]12;" in cat_cursor.build_escape_sequence("retro-cat")
    assert "#f5c542" in cat_cursor.build_escape_sequence("retro-cat")
    assert cat_cursor.build_escape_sequence("off") == "\x1b[0 q\x1b]112\x07"
    assert cat_cursor.prompt_glyph("neon-block") == "\u25ae"


def test_free_and_no_key_provider_sort_ranks_verified_cloud_first():
    provs = model_ui._load_provider_database()
    by_id = {p["id"]: p for p in provs}
    assert by_id["kilo-free"]["verified_no_key"] is True
    assert by_id["pollinations"]["verified_no_key"] is True
    assert by_id["aphrodite-engine"]["status"] == "local"

    ranked = sorted(
        [p for p in provs if not p.get("needs_key") or p.get("free_models_available")],
        key=model_ui._free_provider_sort_key,
    )
    assert ranked[0]["id"] == "kilo-free"
    assert ranked[1]["id"] == "opencode"
    assert ranked[2]["id"] == "pollinations"
    assert ranked[3]["id"] == "ovhcloud-free"
    assert ranked[4]["id"] == "ollama"
    assert by_id["ovhcloud-free"]["verified_no_key"] is True
    assert by_id["opencode"]["default_model"] == "opencode/deepseek-v4.1-flash-free"
    assert "docker-model-runner" in by_id
    assert "mlx-lm" in by_id
    assert "lemonade-local" in by_id
    assert "ramalama" in by_id
    aph_idx = next(i for i, p in enumerate(ranked) if p["id"] == "aphrodite-engine")
    assert aph_idx > ranked.index(by_id["ovhcloud-free"])


def test_sse_utf8_no_mojibake_when_charset_omitted():
    # Simulates kilo-free returning Content-Type: text/event-stream without charset=utf-8
    payload = 'data: {"choices":[{"delta":{"content":"Hey now! \\ud83d\\udc4b CAT \\u2014 ready"}}]}\n\n'.encode("utf-8")
    raw_literal = 'data: {"choices":[{"delta":{"content":"Hey now! 👋 CAT — ready"}}]}\n\n'.encode("utf-8")
    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.headers = {"content-type": "text/event-stream"}
    fake_resp.encoding = "ISO-8859-1"  # requests RFC-2616 bug!
    fake_resp.iter_lines = lambda decode_unicode=False: (
        [line.decode("iso-8859-1") for line in raw_literal.splitlines()]
        if decode_unicode else raw_literal.splitlines()
    )
    fake_resp.close = MagicMock()
    cfg = {
        "provider": "kilo-free",
        "model": "nvidia/nemotron-3.5-lightning:free",
        "base_url": "https://api.kilo.ai/api/gateway",
        "api_style": "openai",
        "api_key": "",
        "needs_key": False,
    }
    with patch("calc_terminal.aicore.requests.post", return_value=fake_resp):
        out = "".join(aicore._stream_ai_once("hi", config=cfg))
    assert out == "Hey now! 👋 CAT — ready"
    assert "ðŸ" not in out and "â€" not in out
    assert fake_resp.encoding == "utf-8"


def test_opencode_uses_stdin_not_cat_oc_attachment():
    src = open("calc_terminal/aicore.py", "r", encoding="utf-8").read()
    assert 'prefix="cat_oc_"' not in src
    assert "stdin=_sp.PIPE" in src
    assert "_feed_stdin" in src
