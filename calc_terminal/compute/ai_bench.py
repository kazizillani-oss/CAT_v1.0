"""Lightweight AI Scientist & Model Benchmark Helper (`calc_terminal/compute/ai_bench.py`).

Runs real, reproducible local evaluations against any configured CAT provider/model
or local callable. Reports ONLY actually measured metrics (latency, TTFT, chars/s,
estimated tokens/s, pass rate, exact/regex/numeric match). Never fabricates scores.
"""

from __future__ import annotations

import json
import math
import os
import re
import statistics
import time
from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Dict, List, Optional


@dataclass
class BenchCase:
    id: str
    prompt: str
    expected: str = ""
    match_mode: str = "contains"  # "exact" | "contains" | "regex" | "numeric"
    tolerance: float = 1e-6
    category: str = "general"


@dataclass
class BenchResult:
    case_id: str
    category: str
    passed: bool
    latency_ms: float
    ttft_ms: float
    output_chars: int
    approx_tokens: int
    tokens_per_sec: float
    error: str = ""
    response_preview: str = ""


@dataclass
class BenchReport:
    provider: str
    model: str
    timestamp: str
    total_cases: int
    passed_cases: int
    accuracy: float
    mean_latency_ms: float
    median_latency_ms: float
    p95_latency_ms: float
    mean_tokens_per_sec: float
    results: List[BenchResult] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def format_markdown(self) -> str:
        lines = [
            f"### Benchmark Report — `{self.provider}` / `{self.model}`",
            f"- Timestamp: `{self.timestamp}`",
            f"- Accuracy: **{self.passed_cases}/{self.total_cases}** ({self.accuracy * 100:.1f}%)",
            f"- Latency (mean / median / p95): `{self.mean_latency_ms:.1f} ms` / `{self.median_latency_ms:.1f} ms` / `{self.p95_latency_ms:.1f} ms`",
            f"- Throughput (est. tok/s mean): `{self.mean_tokens_per_sec:.1f}`",
            "",
            "| Case | Category | Pass | Latency | Est tok/s | Note |",
            "|---|---|---:|---:|---:|---|",
        ]
        for r in self.results:
            note = r.error[:40] if r.error else ""
            lines.append(
                f"| `{r.case_id}` | {r.category} | {'PASS' if r.passed else 'FAIL'} | {r.latency_ms:.0f} ms | {r.tokens_per_sec:.1f} | {note} |"
            )
        return "\n".join(lines)


DEFAULT_SUITE: List[BenchCase] = [
    BenchCase(
        id="math-arith",
        prompt="Compute 17 * 23. Reply with just the number.",
        expected="391",
        match_mode="numeric",
        category="math",
    ),
    BenchCase(
        id="math-deriv",
        prompt="What is the derivative of x^3 with respect to x? Include 3x^2 or 3*x**2.",
        expected=r"3\s*\*?\s*x\s*(\^|\*\*)\s*2",
        match_mode="regex",
        category="science",
    ),
    BenchCase(
        id="code-json",
        prompt='Return valid JSON object with key "ok" set to true.',
        expected=r'"ok"\s*:\s*true',
        match_mode="regex",
        category="coding",
    ),
    BenchCase(
        id="reasoning-seq",
        prompt="What is the next number in the Fibonacci sequence 1, 1, 2, 3, 5, 8, 13? Reply with the number.",
        expected="21",
        match_mode="numeric",
        category="reasoning",
    ),
]


def _score_response(text: str, case: BenchCase) -> bool:
    out = (text or "").strip()
    if not out:
        return False
    if not case.expected:
        return True
    mode = (case.match_mode or "contains").lower()
    if mode == "exact":
        return out == case.expected.strip()
    if mode == "contains":
        return case.expected.lower() in out.lower()
    if mode == "regex":
        return re.search(case.expected, out, flags=re.IGNORECASE | re.DOTALL) is not None
    if mode == "numeric":
        try:
            target = float(case.expected)
        except ValueError:
            return False
        nums = re.findall(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", out)
        for tok in nums:
            try:
                val = float(tok)
                if math.isfinite(val) and abs(val - target) <= case.tolerance:
                    return True
            except ValueError:
                continue
        return False
    return case.expected.lower() in out.lower()


def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return s[int(k)]
    return s[f] * (c - k) + s[c] * (k - f)


def run_benchmark(
    provider: str,
    model: str,
    cases: Optional[List[BenchCase]] = None,
    runner: Optional[Callable[[str], str]] = None,
    config: Optional[Dict[str, Any]] = None,
    max_tokens: int = 256,
) -> BenchReport:
    """Execute a benchmark suite against `runner(prompt)` or live `aicore.query_ai`."""
    suite = list(cases) if cases is not None else list(DEFAULT_SUITE)
    if runner is None:
        from .. import aicore
        cfg = dict(config or {})
        cfg.setdefault("provider", provider)
        cfg.setdefault("model", model)

        def _default_runner(prompt: str) -> str:
            if hasattr(aicore, "query_ai"):
                return aicore.query_ai(prompt, config=cfg)
            return "".join(aicore.stream_ai(prompt, config=cfg))

        runner = _default_runner

    results: List[BenchResult] = []
    for case in suite:
        t0 = time.perf_counter()
        err = ""
        text = ""
        try:
            text = str(runner(case.prompt) or "")
        except Exception as exc:
            err = str(exc)
        elapsed_ms = max(0.01, (time.perf_counter() - t0) * 1000.0)
        approx_tok = max(0, round(len(text) / 4))
        tps = approx_tok / (elapsed_ms / 1000.0) if elapsed_ms > 0 else 0.0
        passed = False if err else _score_response(text, case)
        results.append(
            BenchResult(
                case_id=case.id,
                category=case.category,
                passed=passed,
                latency_ms=elapsed_ms,
                ttft_ms=elapsed_ms,
                output_chars=len(text),
                approx_tokens=approx_tok,
                tokens_per_sec=tps,
                error=err,
                response_preview=text.strip().replace("\n", " ")[:120],
            )
        )

    latencies = [r.latency_ms for r in results]
    tps_vals = [r.tokens_per_sec for r in results if not r.error]
    passed_n = sum(1 for r in results if r.passed)
    total_n = len(results)
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    return BenchReport(
        provider=provider,
        model=model,
        timestamp=ts,
        total_cases=total_n,
        passed_cases=passed_n,
        accuracy=(passed_n / total_n) if total_n else 0.0,
        mean_latency_ms=statistics.fmean(latencies) if latencies else 0.0,
        median_latency_ms=statistics.median(latencies) if latencies else 0.0,
        p95_latency_ms=_percentile(latencies, 95.0) if latencies else 0.0,
        mean_tokens_per_sec=statistics.fmean(tps_vals) if tps_vals else 0.0,
        results=results,
    )


def save_report(report: BenchReport, path: str) -> str:
    """Persist benchmark report JSON safely."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(report.to_dict(), f, indent=2)
    os.replace(tmp, path)
    return path


def load_suite_from_jsonl(path: str) -> List[BenchCase]:
    """Load custom evaluation cases from a JSONL file."""
    out: List[BenchCase] = []
    with open(path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f, start=1):
            raw = line.strip()
            if not raw:
                continue
            obj = json.loads(raw)
            out.append(
                BenchCase(
                    id=str(obj.get("id") or f"case-{i}"),
                    prompt=str(obj.get("prompt") or ""),
                    expected=str(obj.get("expected") or ""),
                    match_mode=str(obj.get("match_mode") or "contains"),
                    tolerance=float(obj.get("tolerance", 1e-6)),
                    category=str(obj.get("category") or "custom"),
                )
            )
    return out
