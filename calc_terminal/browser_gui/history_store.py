"""Lightweight, privacy-safe URL & search history store with ranked recommendations.

- Persists to `<data_dir>/history.json` (bounded to 500 entries, atomic write).
- Never stores raw Fomoji localhost URLs or tokens (stored strictly as `FOMOJI`).
- Rejects disallowed schemes (`javascript:`, `data:`, `devtools:`, `view-source:`, etc.).
- Fast in-memory fuzzy/prefix/recency/frequency ranking for both the URL bar and
  the New Tab search bar.
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional

from .security_guard import format_display_url, is_fomoji_url, is_url_allowed, mask_fomoji_text

MAX_HISTORY_ENTRIES = 500

_PINNED_QUICK_ITEMS: tuple[Dict[str, str], ...] = (
    {"kind": "enclave", "key": "FOMOJI", "display": "FOMOJI", "target": "FOMOJI", "title": "FOMOJI Portal (CAT Exclusive)"},
    {"kind": "site", "key": "https://catx.vercel.app/", "display": "https://catx.vercel.app/", "target": "https://catx.vercel.app/", "title": "CAT Docs & Portal"},
    {"kind": "enclave", "key": "fomoji://cat-manual.html", "display": "FOMOJI · Manual", "target": "fomoji://cat-manual.html", "title": "CAT CLI Manual"},
    {"kind": "enclave", "key": "fomoji://settings.html", "display": "FOMOJI · Settings", "target": "fomoji://settings.html", "title": "FOMOJI Settings"},
    {"kind": "site", "key": "https://github.com/kazizillani-oss/CAT_v1.0", "display": "https://github.com/kazizillani-oss/CAT_v1.0", "target": "https://github.com/kazizillani-oss/CAT_v1.0", "title": "CAT GitHub Repository"},
)


class BrowserHistoryStore:
    """Thread-safe, bounded URL + search history with instant suggestion ranking."""

    def __init__(self, data_dir: str | Path, *, max_entries: int = MAX_HISTORY_ENTRIES):
        self._path = Path(data_dir) / "history.json"
        self._max = max(50, int(max_entries))
        self._lock = threading.Lock()
        self._entries: Dict[str, Dict[str, Any]] = {}
        self._dirty = False
        self._last_flush = 0.0
        self._load()

    def _load(self) -> None:
        if not self._path.is_file():
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                for item in raw[-self._max:]:
                    if isinstance(item, dict) and item.get("key") and item.get("target"):
                        self._entries[str(item["key"])] = {
                            "key": str(item["key"]),
                            "kind": str(item.get("kind") or "url"),
                            "display": mask_fomoji_text(str(item.get("display") or item["key"]))[:180],
                            "target": str(item["target"])[:512],
                            "title": mask_fomoji_text(str(item.get("title") or ""))[:100],
                            "visits": max(1, int(item.get("visits") or 1)),
                            "last_ts": float(item.get("last_ts") or time.time()),
                        }
        except Exception:
            self._entries = {}

    def flush(self, *, force: bool = False) -> None:
        with self._lock:
            if not self._dirty:
                return
            now = time.monotonic()
            if not force and (now - self._last_flush) < 1.5:
                return
            ordered = sorted(self._entries.values(), key=lambda e: e.get("last_ts", 0.0), reverse=True)[: self._max]
            if len(ordered) < len(self._entries):
                self._entries = {e["key"]: e for e in ordered}
            self._dirty = False
            self._last_flush = now
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(ordered, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, self._path)
        except Exception:
            pass

    def record_url(self, url: str, title: str = "") -> None:
        raw = (url or "").strip()
        if not raw or raw.lower().startswith("cat://"):
            return
        if is_fomoji_url(raw):
            # Never persist localhost:3000 or query tokens for FOMOJI.
            key = "FOMOJI"
            display = "FOMOJI"
            target = "FOMOJI"
            clean_title = "FOMOJI Portal"
            kind = "enclave"
        else:
            if not is_url_allowed(raw):
                return
            parts = urllib.parse.urlsplit(raw)
            clean_target = urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, ""))
            key = clean_target.lower()
            display = clean_target[:180]
            target = clean_target[:512]
            clean_title = mask_fomoji_text(title or parts.hostname or clean_target)[:100]
            kind = "url"

        now = time.time()
        with self._lock:
            existing = self._entries.get(key)
            if existing:
                existing["visits"] = int(existing.get("visits", 1)) + 1
                existing["last_ts"] = now
                if clean_title and clean_title != display:
                    existing["title"] = clean_title
            else:
                self._entries[key] = {
                    "key": key,
                    "kind": kind,
                    "display": display,
                    "target": target,
                    "title": clean_title,
                    "visits": 1,
                    "last_ts": now,
                }
            self._dirty = True
        self.flush()

    def record_search(self, query: str) -> None:
        q = " ".join((query or "").split()).strip()
        if not q or len(q) > 160 or is_fomoji_url(q):
            return
        key = f"search:{q.lower()}"
        now = time.time()
        with self._lock:
            existing = self._entries.get(key)
            if existing:
                existing["visits"] = int(existing.get("visits", 1)) + 1
                existing["last_ts"] = now
            else:
                self._entries[key] = {
                    "key": key,
                    "kind": "search",
                    "display": q,
                    "target": q,
                    "title": "Search",
                    "visits": 1,
                    "last_ts": now,
                }
            self._dirty = True
        self.flush()

    def remove(self, key: str) -> bool:
        with self._lock:
            removed = self._entries.pop(str(key), None) is not None
            if removed:
                self._dirty = True
        if removed:
            self.flush(force=True)
        return removed

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._dirty = True
        self.flush(force=True)

    def suggest(self, prefix: str = "", *, limit: int = 7) -> List[Dict[str, Any]]:
        q = (prefix or "").strip().lower()
        now = time.time()
        with self._lock:
            pool = [dict(e) for e in self._entries.values()]

        scored: List[tuple[float, Dict[str, Any]]] = []
        seen_displays: set[str] = set()

        def _score_item(item: Dict[str, Any], is_pinned: bool = False) -> Optional[float]:
            disp = str(item.get("display") or "").lower()
            title = str(item.get("title") or "").lower()
            host = disp.split("://", 1)[-1].split("/", 1)[0]
            visits = int(item.get("visits") or 1)
            age_h = max(0.0, (now - float(item.get("last_ts") or now)) / 3600.0)
            recency = 1.0 / (1.0 + age_h / 24.0)

            if not q:
                if is_pinned:
                    return 4.0 + (0.5 if item["display"] == "FOMOJI" else 0.0)
                return 6.0 + min(visits, 20) * 0.35 + recency * 3.0

            score = 0.0
            if disp.startswith(q) or host.startswith(q):
                score = 100.0
            elif f" {q}" in title or title.startswith(q):
                score = 80.0
            elif q in host:
                score = 65.0
            elif q in disp:
                score = 50.0
            elif q in title:
                score = 35.0
            else:
                return None

            if not is_pinned:
                score += min(visits, 20) * 0.8 + recency * 6.0
            else:
                score += 2.0
            return score

        for item in pool:
            sc = _score_item(item, is_pinned=False)
            if sc is not None:
                norm_d = str(item["display"]).lower()
                if norm_d not in seen_displays:
                    seen_displays.add(norm_d)
                    item["deletable"] = True
                    scored.append((sc, item))

        for pin in _PINNED_QUICK_ITEMS:
            norm_d = pin["display"].lower()
            if norm_d in seen_displays:
                continue
            sc = _score_item(pin, is_pinned=True)
            if sc is not None:
                seen_displays.add(norm_d)
                entry = dict(pin)
                entry["visits"] = 0
                entry["deletable"] = False
                scored.append((sc, entry))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        out = [pair[1] for pair in scored[: max(1, int(limit))]]
        # Safety check: never leak localhost FOMOJI URLs in any suggestion output.
        for item in out:
            item["display"] = format_display_url(item["display"]) if is_fomoji_url(item["display"]) else mask_fomoji_text(item["display"])
            item["title"] = mask_fomoji_text(item.get("title") or "")
        return out
