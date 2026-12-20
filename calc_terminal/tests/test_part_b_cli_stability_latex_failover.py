"""Regression tests covering Qala LaTeX engine, safe qala_science, agent JSON-LaTeX,
backup failover fixes, chat turn-id/summary/tab sync, and non-blocking UI hooks."""

from __future__ import annotations

import inspect
from pathlib import Path

from calc_terminal.compute.latex_engine import render_to_terminal_unicode, validate_latex
from calc_terminal.compute.qala_science import (
    linear_algebra_ops,
    numerical_integration,
    numerical_root_finding,
    perform_calculus,
    solve_symbolic_equation,
)
from calc_terminal import agent, session
from calc_terminal.providers.provider_manager import get_env_api_key
from calc_terminal.resilience.failover_engine import FailoverEngine
from calc_terminal.ui.session_tabs import ChatSessionTabBar


def test_qala_latex_engine_nested_frac_sqrt_matrix_and_validation():
    # Order bug fixed: \sqrt{...} and \sqrt[3]{...} no longer break
    assert "√(x+1)" in render_to_terminal_unicode(r"\sqrt{x+1}")
    assert "∛(27)" in render_to_terminal_unicode(r"\sqrt[3]{27}")

    # Nested fraction + sqrt (quadratic formula)
    q = render_to_terminal_unicode(r"$$\frac{-b \pm \sqrt{b^2 - 4ac}}{2a}$$")
    assert r"\frac" not in q and r"\sqrt" not in q
    assert "±" in q and "√(" in q and "b²" in q

    # Negative unbraced exponent
    assert "10⁻⁵" in render_to_terminal_unicode(r"$10^-5$")

    # Matrix environment renders structured brackets instead of raw \begin{bmatrix}
    mat = render_to_terminal_unicode(r"\begin{bmatrix} 1 & 2 \\ 3 & 4 \end{bmatrix}")
    assert r"\begin" not in mat and "[" in mat and "]" in mat

    # Mixed prose preserves bare snake_case identifiers
    mixed = render_to_terminal_unicode(r"Use file_name with $\frac{1}{2}$ and $\alpha$.")
    assert "file_name" in mixed and "(1 / 2)" in mixed and "α" in mixed

    # Validation allows valid half-open intervals and catches mismatched environments
    assert validate_latex(r"\left[0, 1\right)")[0] is True
    assert validate_latex(r"\begin{bmatrix}1\end{matrix}")[0] is False
    assert validate_latex(r"\frac{1}{2")[0] is False


def test_qala_science_safe_sympy_and_numerical_no_eval():
    # Implicit multiplication works
    sol = solve_symbolic_equation("2x + 3 = 7", "x")
    assert sol["success"] is True and sol["solutions"] == ["2"]

    # Variable names N and Q no longer collide with SymPy builtins
    d_n = perform_calculus("diff", "N*x", "x")
    assert d_n["success"] is True and d_n["result"] == "N"

    # Limit op_label uses resolved point, not None
    lim = perform_calculus("limit", "sin(x)/x", "x", point=None)
    assert lim["success"] is True and "None" not in lim["operation"] and lim["result"] == "1"

    # Safe numerical integration & root finding support bare sin/cos without raw eval
    ni = numerical_integration("sin(x)", 0, 3.141592653589793)
    assert ni["success"] is True and abs(ni["value"] - 2.0) < 1e-6

    nr = numerical_root_finding("cos(x) - x", 0.5)
    assert nr["success"] is True and abs(nr["root"] - 0.739085) < 1e-4

    # Linear algebra rejects stray symbolic strings
    bad = linear_algebra_ops([[1, "not_a_number"], [0, 1]], "det")
    assert bad["success"] is False
    good = linear_algebra_ops([[1, 2], [3, 4]], "trace")
    assert good["success"] is True and good["result"] == "5"


def test_agent_json_latex_repair_and_qala_prompt_routing():
    # Unescaped LaTeX single backslash inside JSON string parses cleanly
    raw = '{"action": "tool", "tool": "qala_render_latex", "args": {"latex": "\\int_0^1 x^2 dx"}}'
    parsed = agent._extract_json(raw)
    assert parsed is not None and parsed["tool"] == "qala_render_latex"

    # customize_cat_cli permission key matches AgentSpec.permissions ("write_files")
    assert agent.TOOLS["customize_cat_cli"]["perm_key"] == "write_files"
    assert "current_chat_id" in inspect.signature(agent.run_agent).parameters


def test_backup_failover_and_anthropic_gemini_think_tracker():
    # 1. _create_think_tracker must be hoisted outside `if api_style == "openai":` inside _stream_ai_once
    ai_src = Path("calc_terminal/aicore.py").read_text(encoding="utf-8")
    once_src = ai_src[ai_src.index("def _stream_ai_once("):]
    idx_def = once_src.index("def _create_think_tracker(")
    idx_openai = once_src.index('if api_style == "openai":')
    assert idx_def < idx_openai, "_create_think_tracker must be defined before api_style branches"

    # 2. stream_ai updates health monitor
    stream_src = ai_src[ai_src.index("def stream_ai("):ai_src.index("def _stream_ai_once(")]
    assert "get_health_monitor().record_success" in stream_src
    assert "get_health_monitor().record_failure" in stream_src

    # 3. Normal prose mentioning 401/404/timeout/api key MUST NOT trigger false failover
    eng = FailoverEngine()
    prose = (
        "Here is how HTTP status codes work:\n"
        "- 401 means unauthorized or missing api key.\n"
        "- 429 means rate limit exceeded.\n"
        "- 500 or timeout means server error.\n"
    )
    assert eng.should_failover(prose) is False
    assert eng.should_failover("") is True
    assert eng.should_failover("Error connecting to openai: Connection refused") is True

    # 4. get_env_api_key(allow_generic=False) must NOT leak AI_API_KEY to unrelated backups
    import os
    old = os.environ.get("AI_API_KEY")
    old_g = os.environ.pop("GROQ_API_KEY", None)
    try:
        os.environ["AI_API_KEY"] = "sk-only-for-primary"
        assert get_env_api_key("groq", allow_generic=False) == ""
        assert get_env_api_key("groq", allow_generic=True) == "sk-only-for-primary"
    finally:
        if old is None:
            os.environ.pop("AI_API_KEY", None)
        else:
            os.environ["AI_API_KEY"] = old
        if old_g is not None:
            os.environ["GROQ_API_KEY"] = old_g

    # 5. provider_manager preserves Anthropic /v1 and does not silently re-enable disabled backups
    pm_src = Path("calc_terminal/providers/provider_manager.py").read_text(encoding="utf-8")
    assert '"anthropic": "https://api.anthropic.com/v1"' in pm_src
    assert '"gemini": "https://generativelanguage.googleapis.com/v1beta"' in pm_src
    assert "Auto-enabled disabled backup" not in pm_src


def test_chat_turn_id_counter_compact_summary_and_tab_dedupe():
    # Advancing turn counter past restored turn-50 prevents silent overwrite
    session.advance_turn_counter_past("turn-50")
    nid = session.next_turn_id()
    assert int(nid.split("-")[1]) > 50

    # older_summary is preserved in agent/build modes too (not just chat/notebook)
    s = session.ChatSession()
    s.older_summary = "Earlier: built CAT Browser enclave."
    for i in range(6):
        s.add_user_turn(f"msg {i}")
        s.start_assistant_turn().finish(f"reply {i}")
    hist_build = s.as_prompt_history(mode="build")
    assert hist_build and "Earlier: built CAT Browser enclave." in hist_build[0][1]

    # /compact signature works cleanly without TypeError
    s.summarize_older_turns(keep_recent=4)
    assert s.older_summary

    # ChatSessionTabBar deduplicates existing session_id
    bar = ChatSessionTabBar.__new__(ChatSessionTabBar)
    bar.sessions = [{"id": "s1", "title": "Old", "unread": True}]
    bar.active_id = "other"
    bar.refresh_tabs = lambda: None
    bar.add_session("s1", "Renamed")
    assert len(bar.sessions) == 1 and bar.sessions[0]["title"] == "Renamed" and bar.active_id == "s1"


def test_ui_freeze_fixes_present():
    assert "run_worker" in Path("calc_terminal/ui/sidebar.py").read_text(encoding="utf-8")
    assert "run_worker" in Path("calc_terminal/ui/doctor_screen.py").read_text(encoding="utf-8")
    assert "run_worker" in Path("calc_terminal/ui/command_center_screen.py").read_text(encoding="utf-8")
    assert "run_worker" in Path("calc_terminal/ui/project_graph_screen.py").read_text(encoding="utf-8")
    assert "_probe_and_record" in Path("calc_terminal/voice.py").read_text(encoding="utf-8")
    assert "_throttle_timer" in Path("calc_terminal/ui/resizers.py").read_text(encoding="utf-8")
    assert "fetch_latest_release()" not in Path("calc_terminal/ui/releases_modal.py").read_text(encoding="utf-8").split("def on_mount")[0].split("class GitHubReleasesModal")[1]
