"""Lightweight Hugging Face Hub open-weight model search & lookup.

Uses only Python stdlib (`urllib`) + optional `requests` fallback — zero
`huggingface_hub` dependency required. Safe for background UI threads.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

HF_API_BASE = "https://huggingface.co/api"

# Curated verified open-weight landmarks (available offline without network calls).
CURATED_OPEN_WEIGHT_MODELS: List[Dict[str, Any]] = [
    {
        "id": "Amazon-FMR/Ergo",
        "author": "Amazon-FMR",
        "pipeline_tag": "text-generation",
        "downloads": 0,
        "likes": 0,
        "quant": "MXFP4 (~626 GB)",
        "license": "Open Weights",
        "notes": "Amazon Ergo 1.0 (1.1T total MoE, 55B active). Also available via AWS Bedrock: global.amazon.ergo-1.0.",
        "source": "curated",
    },
    {
        "id": "Amazon-FMR/Ergo-mxfp8",
        "author": "Amazon-FMR",
        "pipeline_tag": "text-generation",
        "downloads": 0,
        "likes": 0,
        "quant": "MXFP8 (~1.17 TB)",
        "license": "Open Weights",
        "notes": "Amazon Ergo 1.0 MXFP8 checkpoint.",
        "source": "curated",
    },
    {
        "id": "Amazon-FMR/Ergo-bf16",
        "author": "Amazon-FMR",
        "pipeline_tag": "text-generation",
        "downloads": 0,
        "likes": 0,
        "quant": "BF16 (~2.22 TB)",
        "license": "Open Weights",
        "notes": "Amazon Ergo 1.0 full BF16 weights.",
        "source": "curated",
    },
]


def _hf_headers() -> Dict[str, str]:
    headers = {
        "Accept": "application/json",
        "User-Agent": "CAT-CLI/1.0 (+https://catx.vercel.app)",
    }
    token = (
        os.environ.get("HF_TOKEN")
        or os.environ.get("HUGGINGFACEHUB_API_TOKEN")
        or os.environ.get("HUGGINGFACE_API_KEY")
        or ""
    ).strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def search_hf_models(
    query: str = "",
    limit: int = 20,
    pipeline_tag: Optional[str] = "text-generation",
    sort: str = "downloads",
    timeout: float = 8.0,
) -> Dict[str, Any]:
    """Query Hugging Face Hub API for open-weight models.

    Returns ``{"models": [...], "source": "live"|"curated", "error": str}``.
    Never raises — falls back cleanly to curated entries if offline.
    """
    params = {
        "limit": max(1, min(int(limit or 20), 50)),
        "sort": sort if sort in ("downloads", "likes", "lastModified", "trendingScore") else "downloads",
        "direction": "-1",
    }
    q = (query or "").strip()
    if q:
        params["search"] = q
    if pipeline_tag:
        params["pipeline_tag"] = pipeline_tag

    url = f"{HF_API_BASE}/models?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers=_hf_headers(), method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(2 * 1024 * 1024)
        payload = json.loads(raw.decode("utf-8", errors="replace"))
        if not isinstance(payload, list):
            return {"models": _filter_curated(q), "source": "curated", "error": "Unexpected HF API response"}
        out: List[Dict[str, Any]] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            mid = str(item.get("id") or item.get("modelId") or "").strip()
            if not mid:
                continue
            author = mid.split("/", 1)[0] if "/" in mid else str(item.get("author") or "")
            tags = item.get("tags") if isinstance(item.get("tags"), list) else []
            out.append({
                "id": mid,
                "author": author,
                "pipeline_tag": str(item.get("pipeline_tag") or pipeline_tag or ""),
                "downloads": int(item.get("downloads") or 0),
                "likes": int(item.get("likes") or 0),
                "gated": bool(item.get("gated")),
                "tags": [str(t) for t in tags[:8]],
                "last_modified": str(item.get("lastModified") or ""),
                "source": "live",
            })
        return {"models": out, "source": "live", "error": ""}
    except Exception as exc:
        return {"models": _filter_curated(q), "source": "curated", "error": str(exc)}


def fetch_hf_model_info(repo_id: str, timeout: float = 8.0) -> Optional[Dict[str, Any]]:
    """Fetch metadata for a single Hugging Face repo (`owner/model`)."""
    rid = (repo_id or "").strip().strip("/")
    if not rid or "/" not in rid:
        return None
    safe_path = "/".join(urllib.parse.quote(seg, safe="") for seg in rid.split("/", 1))
    url = f"{HF_API_BASE}/models/{safe_path}"
    req = urllib.request.Request(url, headers=_hf_headers(), method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(2 * 1024 * 1024)
        data = json.loads(raw.decode("utf-8", errors="replace"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _filter_curated(query: str) -> List[Dict[str, Any]]:
    if not query:
        return [dict(m) for m in CURATED_OPEN_WEIGHT_MODELS]
    q = query.lower()
    hits = [
        dict(m) for m in CURATED_OPEN_WEIGHT_MODELS
        if q in m["id"].lower() or q in m.get("notes", "").lower() or q in m.get("author", "").lower()
    ]
    return hits or [dict(m) for m in CURATED_OPEN_WEIGHT_MODELS]


def build_hf_inference_config(repo_id: str) -> Dict[str, Any]:
    """Build a ready-to-use OpenAI-compatible Hugging Face Router config dict."""
    rid = (repo_id or "").strip()
    return {
        "provider": "huggingface",
        "model": rid,
        "api_style": "openai",
        "base_url": "https://router.huggingface.co/v1",
        "api_key": os.environ.get("HF_TOKEN", ""),
        "open_weight": True,
    }
