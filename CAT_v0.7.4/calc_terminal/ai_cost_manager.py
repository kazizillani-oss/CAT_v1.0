"""
CAT AI Cost & Usage Manager

Tracks token consumption (prompt, completion, cached), multi-provider pricing,
budget caps, session vs total summaries, and honest unknown-pricing reporting.
Never fabricates pricing for unknown models.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass, asdict
from typing import Dict, List, Any, Optional, Tuple


# Verified pricing in USD per 1,000,000 tokens: (input_usd, output_usd, cached_input_usd)
MODEL_PRICING: Dict[str, Tuple[float, float, float]] = {
    "gpt-4o-mini": (0.15, 0.60, 0.075),
    "gpt-4o": (2.50, 10.00, 1.25),
    "gpt-4.1-mini": (0.40, 1.60, 0.10),
    "gpt-4.1-nano": (0.10, 0.40, 0.025),
    "gpt-4.1": (2.00, 8.00, 0.50),
    "o3-mini": (1.10, 4.40, 0.55),
    "o4-mini": (1.10, 4.40, 0.275),
    "claude-3-5-sonnet": (3.00, 15.00, 0.30),
    "claude-3-7-sonnet": (3.00, 15.00, 0.30),
    "claude-3-5-haiku": (0.80, 4.00, 0.08),
    "claude-3-haiku": (0.25, 1.25, 0.03),
    "gemini-2.5-pro": (1.25, 10.00, 0.31),
    "gemini-2.5-flash": (0.15, 0.60, 0.0375),
    "gemini-2.0-flash": (0.10, 0.40, 0.025),
    "gemini-1.5-pro": (1.25, 5.00, 0.3125),
    "gemini-1.5-flash": (0.075, 0.30, 0.01875),
    "deepseek-chat": (0.27, 1.10, 0.07),
    "deepseek-reasoner": (0.55, 2.19, 0.14),
    "ollama": (0.00, 0.00, 0.00),
}


@dataclass
class UsageEntry:
    timestamp: float
    model: str
    provider: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: Optional[float]
    cached_tokens: int = 0
    pricing_known: bool = True
    pricing_source: str = "verified_table"
    session_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UsageEntry":
        fields = {f.name for f in cls.__dataclass_fields__.values()}
        cleaned = {k: v for k, v in data.items() if k in fields}
        return cls(**cleaned)


def lookup_model_pricing(model: str, provider: str = "auto") -> Optional[Tuple[float, float, float]]:
    """Return (input_per_1m, output_per_1m, cached_per_1m) if verified, else None."""
    p_low = str(provider or "").strip().lower()
    m_low = str(model or "").strip().lower()
    if p_low == "ollama" or m_low == "ollama":
        return (0.0, 0.0, 0.0)
    # Match longest key first so gpt-4o-mini matches before gpt-4o
    for key in sorted(MODEL_PRICING.keys(), key=len, reverse=True):
        if key in m_low:
            return MODEL_PRICING[key]
    return None


class AICostManager:
    """Tracks token consumption and honest cost estimates across AI queries."""
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._entries: List[UsageEntry] = []
            cls._instance._budget_limit_usd: float = 10.00
            cls._instance._session_id: str = f"sess-{uuid.uuid4().hex[:8]}"
            cls._instance._storage_path = os.path.expanduser("~/.cat/ai_usage.json")
            os.makedirs(os.path.dirname(cls._instance._storage_path), exist_ok=True)
            cls._instance._load_usage()
        return cls._instance

    def _load_usage(self) -> None:
        if os.path.exists(self._storage_path):
            try:
                with open(self._storage_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._budget_limit_usd = float(data.get("budget_limit_usd", 10.00))
                raw_entries = data.get("entries", [])
                self._entries = [UsageEntry.from_dict(e) for e in raw_entries if isinstance(e, dict)]
            except Exception:
                self._entries = []

    def _save_usage(self) -> None:
        try:
            with open(self._storage_path, "w", encoding="utf-8") as f:
                json.dump({
                    "budget_limit_usd": self._budget_limit_usd,
                    "entries": [e.to_dict() for e in self._entries[-1000:]],
                }, f, indent=2)
        except Exception:
            pass

    def record_usage(
        self,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        provider: str = "auto",
        cached_tokens: int = 0,
        exact_cost_usd: Optional[float] = None,
        session_id: Optional[str] = None,
    ) -> UsageEntry:
        """Record token consumption with honest pricing (None if model pricing is unknown)."""
        p_tok = max(0, int(prompt_tokens or 0))
        c_tok = max(0, int(completion_tokens or 0))
        cached = max(0, min(p_tok, int(cached_tokens or 0)))
        non_cached_p = max(0, p_tok - cached)
        total = p_tok + c_tok

        if exact_cost_usd is not None:
            cost: Optional[float] = round(float(exact_cost_usd), 6)
            pricing_known = True
            pricing_source = "provider_reported"
        else:
            price = lookup_model_pricing(model, provider)
            if price is not None:
                in_p, out_p, cache_p = price
                cost = round(
                    (non_cached_p / 1_000_000.0 * in_p)
                    + (cached / 1_000_000.0 * cache_p)
                    + (c_tok / 1_000_000.0 * out_p),
                    6,
                )
                pricing_known = True
                pricing_source = "verified_table"
            else:
                cost = None
                pricing_known = False
                pricing_source = "unknown"

        entry = UsageEntry(
            timestamp=time.time(),
            model=model,
            provider=provider,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=total,
            estimated_cost_usd=cost,
            cached_tokens=cached,
            pricing_known=pricing_known,
            pricing_source=pricing_source,
            session_id=session_id or self._session_id,
        )
        self._entries.append(entry)
        self._save_usage()
        return entry

    def _aggregate(self, entries: List[UsageEntry]) -> Dict[str, Any]:
        total_prompt = sum(e.prompt_tokens for e in entries)
        total_comp = sum(e.completion_tokens for e in entries)
        total_cached = sum(e.cached_tokens for e in entries)
        total_tokens = sum(e.total_tokens for e in entries)
        known_costs = [e.estimated_cost_usd for e in entries if e.estimated_cost_usd is not None]
        known_cost_sum = sum(known_costs)
        unpriced_calls = sum(1 for e in entries if e.estimated_cost_usd is None)

        by_model: Dict[str, Dict[str, Any]] = {}
        by_provider: Dict[str, Dict[str, Any]] = {}
        for e in entries:
            m = e.model or "unknown"
            if m not in by_model:
                by_model[m] = {"calls": 0, "tokens": 0, "cached_tokens": 0, "cost_usd": 0.0, "pricing_known": True}
            by_model[m]["calls"] += 1
            by_model[m]["tokens"] += e.total_tokens
            by_model[m]["cached_tokens"] += e.cached_tokens
            if e.estimated_cost_usd is not None:
                by_model[m]["cost_usd"] = round(by_model[m]["cost_usd"] + e.estimated_cost_usd, 6)
            else:
                by_model[m]["pricing_known"] = False

            prov = e.provider or "auto"
            if prov not in by_provider:
                by_provider[prov] = {"calls": 0, "tokens": 0, "cost_usd": 0.0}
            by_provider[prov]["calls"] += 1
            by_provider[prov]["tokens"] += e.total_tokens
            if e.estimated_cost_usd is not None:
                by_provider[prov]["cost_usd"] = round(by_provider[prov]["cost_usd"] + e.estimated_cost_usd, 6)

        budget_remaining = max(0.0, self._budget_limit_usd - known_cost_sum)
        pct_used = (known_cost_sum / self._budget_limit_usd * 100.0) if self._budget_limit_usd > 0 else 0.0

        return {
            "total_calls": len(entries),
            "total_tokens": total_tokens,
            "prompt_tokens": total_prompt,
            "completion_tokens": total_comp,
            "cached_tokens": total_cached,
            "total_cost_usd": round(known_cost_sum, 4) if entries else 0.0,
            "known_cost_usd": round(known_cost_sum, 6),
            "all_pricing_known": unpriced_calls == 0,
            "unpriced_calls": unpriced_calls,
            "budget_limit_usd": self._budget_limit_usd,
            "budget_remaining_usd": round(budget_remaining, 4),
            "budget_used_percent": round(pct_used, 1),
            "by_model": by_model,
            "by_provider": by_provider,
        }

    def get_summary(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        """Aggregate totals, plus session-specific breakdown."""
        sid = session_id or self._session_id
        overall = self._aggregate(self._entries)
        session_entries = [e for e in self._entries if e.session_id == sid]
        overall["session_id"] = sid
        overall["session"] = self._aggregate(session_entries)
        return overall

    def set_budget(self, limit_usd: float) -> float:
        self._budget_limit_usd = max(0.1, float(limit_usd))
        self._save_usage()
        return self._budget_limit_usd

    def reset_usage(self) -> None:
        self._entries.clear()
        self._save_usage()


ai_cost_manager = AICostManager()


def get_ai_cost_manager() -> AICostManager:
    return ai_cost_manager
