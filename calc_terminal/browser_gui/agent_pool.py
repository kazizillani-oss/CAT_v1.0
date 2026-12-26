"""Background two-tier Agentic Deep Research Pool & throttled AgentWorkflowMonitor.

- Never spawns visible GUI tabs for background agents.
- Runs on a dedicated daemon asyncio thread.
- Tier 1 (default): httpx AsyncClient with connection pooling, HTTP/2, strict
  per-request timeouts, retry backoff, and HTML/JSON extraction.
- Tier 2 (JS/auth fallback only): Concurrency-capped Semaphore(2) worker that
  aborts image/media/font/stylesheet requests, injects domain-matched cookies
  from FomojiVaultStore, and always closes each context inside `try ... finally`.
- AgentWorkflowMonitor maintains bounded deque(maxlen=40) step history per agent
  and flushes compact JSON snapshots every 200 ms to the slide-over Agent drawer.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import threading
import time
import urllib.parse
import uuid
from collections import deque
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any, Callable, Deque, Dict, List, Optional

import httpx

from .security_guard import FomojiVaultStore, is_url_allowed

logger = logging.getLogger("cat_browser.agent_pool")

BLOCKED_AGENT_RESOURCE_TYPES = frozenset({"image", "media", "font", "stylesheet"})


class _TextExtractor(HTMLParser):
    """Zero-dependency HTML title & body text extractor."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._in_title = False
        self._skip_depth = 0
        self._chunks: List[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = True
        elif t in ("script", "style", "noscript", "svg"):
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t in ("script", "style", "noscript", "svg") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        text = " ".join(data.split())
        if not text:
            return
        if self._in_title and not self.title:
            self.title = text[:160]
        elif len(self._chunks) < 200:
            self._chunks.append(text)

    @property
    def text(self) -> str:
        return " ".join(self._chunks)[:8000]


def _extract_html_summary(raw_html: str) -> tuple[str, str]:
    parser = _TextExtractor()
    try:
        parser.feed(raw_html)
        parser.close()
    except Exception:
        pass
    return parser.title, parser.text


@dataclass
class AgentRecord:
    agent_id: str
    stage: str = "queued"
    url: str = ""
    auth_domain: str = ""
    started_at: float = field(default_factory=time.monotonic)
    steps: Deque[str] = field(default_factory=lambda: deque(maxlen=40))
    snapshot_b64: Optional[str] = None
    result_summary: str = ""
    error: str = ""

    def to_compact_dict(self) -> Dict[str, Any]:
        return {
            "id": self.agent_id,
            "stage": self.stage,
            "url": self.url,
            "auth_domain": self.auth_domain,
            "elapsed_ms": int((time.monotonic() - self.started_at) * 1000),
            "steps": list(self.steps),
            "summary": self.result_summary[:400] if self.result_summary else "",
            "error": self.error,
        }


_GLOBAL_MONITOR: Optional["AgentWorkflowMonitor"] = None


def set_global_monitor(monitor: Optional["AgentWorkflowMonitor"]) -> None:
    global _GLOBAL_MONITOR
    _GLOBAL_MONITOR = monitor


def get_global_monitor() -> Optional["AgentWorkflowMonitor"]:
    return _GLOBAL_MONITOR


class AgentWorkflowMonitor:
    """Bounded per-agent workflow tracker flushing compact JSON every 200 ms."""

    def __init__(self, flush_callback: Optional[Callable[[str], None]] = None, min_interval_ms: int = 200):
        self._lock = threading.Lock()
        self._agents: Dict[str, AgentRecord] = {}
        self._dirty = False
        self._last_flush = 0.0
        self._min_interval_s = max(0.05, float(min_interval_ms) / 1000.0)
        self._flush_callback = flush_callback

    def set_flush_callback(self, cb: Callable[[str], None]) -> None:
        self._flush_callback = cb

    def create(self, url: str, *, agent_id: Optional[str] = None, stage: str = "queued") -> str:
        aid = agent_id or uuid.uuid4().hex[:8]
        host = (urllib.parse.urlsplit(url).hostname or "").lower()
        rec = AgentRecord(agent_id=aid, stage=stage, url=url, auth_domain=host)
        rec.steps.append(f"queued: {url[:90]}")
        with self._lock:
            self._agents[aid] = rec
            self._dirty = True
        return aid

    def update(
        self,
        agent_id: str,
        *,
        stage: Optional[str] = None,
        url: Optional[str] = None,
        step: Optional[str] = None,
        summary: Optional[str] = None,
        error: Optional[str] = None,
    ) -> None:
        with self._lock:
            rec = self._agents.get(agent_id)
            if rec is None:
                return
            if stage is not None:
                rec.stage = stage
            if url is not None:
                rec.url = url
                rec.auth_domain = (urllib.parse.urlsplit(url).hostname or "").lower()
            if step:
                rec.steps.append(step[:140])
            if summary is not None:
                rec.result_summary = summary
            if error is not None:
                rec.error = error
            self._dirty = True

    def snapshot_json(self) -> str:
        with self._lock:
            payload = {"agents": [r.to_compact_dict() for r in self._agents.values()]}
        return json.dumps(payload, separators=(",", ":"))

    def maybe_flush(self, force: bool = False) -> bool:
        cb = self._flush_callback
        if cb is None:
            return False
        now = time.monotonic()
        with self._lock:
            if not self._dirty and not force:
                return False
            if not force and (now - self._last_flush) < self._min_interval_s:
                return False
            payload = json.dumps({"agents": [r.to_compact_dict() for r in self._agents.values()]}, separators=(",", ":"))
            self._dirty = False
            self._last_flush = now
        try:
            cb(payload)
        except Exception:
            logger.exception("AgentWorkflowMonitor flush callback failed")
        return True

    def remove(self, agent_id: str) -> None:
        with self._lock:
            if self._agents.pop(agent_id, None) is not None:
                self._dirty = True


class AgentResearchPool:
    """Two-tier daemon asyncio research pool (Tier 1 httpx HTTP/2, Tier 2 Semaphore(2) JS/auth)."""

    def __init__(
        self,
        monitor: Optional[AgentWorkflowMonitor] = None,
        vault: Optional[FomojiVaultStore] = None,
        *,
        max_tier2_concurrency: int = 2,
        request_timeout_s: float = 12.0,
        max_retries: int = 2,
    ):
        self.monitor = monitor or AgentWorkflowMonitor()
        self.vault = vault or FomojiVaultStore()
        self._max_tier2 = max(1, int(max_tier2_concurrency))
        self._timeout_s = float(request_timeout_s)
        self._max_retries = max(0, int(max_retries))

        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._ready = threading.Event()
        self._stopping = False
        self._tier1_client: Optional[httpx.AsyncClient] = None
        self._tier2_sem: Optional[asyncio.Semaphore] = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stopping = False
        self._ready.clear()
        self._thread = threading.Thread(target=self._run_loop, name="cat-agent-pool", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=3.0)

    def stop(self) -> None:
        self._stopping = True
        loop = self._loop
        if loop is not None and loop.is_running():
            fut = asyncio.run_coroutine_threadsafe(self._shutdown_async(), loop)
            try:
                fut.result(timeout=2.0)
            except Exception:
                pass
            loop.call_soon_threadsafe(loop.stop)
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def _run_loop(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        self._tier2_sem = asyncio.Semaphore(self._max_tier2)
        loop.run_until_complete(self._init_async())
        self._ready.set()
        try:
            loop.run_forever()
        finally:
            pending = asyncio.all_tasks(loop)
            for t in pending:
                t.cancel()
            try:
                loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            except Exception:
                pass
            loop.close()
            self._loop = None

    async def _init_async(self) -> None:
        limits = httpx.Limits(max_connections=32, max_keepalive_connections=16)
        try:
            self._tier1_client = httpx.AsyncClient(
                http2=True,
                follow_redirects=True,
                timeout=httpx.Timeout(self._timeout_s),
                limits=limits,
                headers={"User-Agent": "CATBrowser-AgentPool/1.0"},
            )
        except ImportError:
            # Graceful fallback if h2 is absent in a minimal env.
            self._tier1_client = httpx.AsyncClient(
                http2=False,
                follow_redirects=True,
                timeout=httpx.Timeout(self._timeout_s),
                limits=limits,
                headers={"User-Agent": "CATBrowser-AgentPool/1.0"},
            )

    async def _shutdown_async(self) -> None:
        if self._tier1_client is not None:
            try:
                await self._tier1_client.aclose()
            except Exception:
                pass
            self._tier1_client = None

    def submit_research(self, url: str, *, require_js: bool = False) -> str:
        """Queue a background research task; returns agent_id immediately."""
        self.start()
        aid = self.monitor.create(url, stage="validating")
        if not is_url_allowed(url):
            self.monitor.update(aid, stage="blocked", step="URL blocked by security policy", error="Blocked URL")
            return aid
        loop = self._loop
        if loop is None:
            self.monitor.update(aid, stage="error", step="Research loop unavailable", error="Loop stopped")
            return aid
        asyncio.run_coroutine_threadsafe(self._run_task(aid, url, require_js=require_js), loop)
        return aid

    async def _run_task(self, aid: str, url: str, *, require_js: bool = False) -> Dict[str, Any]:
        if not require_js:
            res = await self._fetch_tier1(aid, url)
            if res.get("ok") and not self._needs_js_fallback(res):
                return res
            if res.get("blocked"):
                return res
            self.monitor.update(aid, stage="tier2_fallback", step="Escalating to JS/auth Tier-2 context")
        return await self._fetch_tier2(aid, url)

    @staticmethod
    def _needs_js_fallback(res: Dict[str, Any]) -> bool:
        body = (res.get("text") or "").strip()
        if res.get("content_type", "").startswith("application/json"):
            return False
        if len(body) < 80 and re.search(r"enable javascript|__next|cf-challenge|captcha", res.get("raw", ""), re.I):
            return True
        return False

    async def _fetch_tier1(self, aid: str, url: str) -> Dict[str, Any]:
        self.monitor.update(aid, stage="tier1_http", step=f"HTTP/2 GET {url[:80]}")
        client = self._tier1_client
        if client is None:
            return {"ok": False, "error": "HTTP client closed"}
        headers: Dict[str, str] = {}
        cookie_hdr = self.vault.cookie_header_for_url(url)
        if cookie_hdr:
            headers["Cookie"] = cookie_hdr
        last_err = ""
        for attempt in range(self._max_retries + 1):
            try:
                resp = await client.get(url, headers=headers)
                final_url = str(resp.url)
                if not is_url_allowed(final_url):
                    self.monitor.update(aid, stage="blocked", step="Redirect blocked by security policy", error="Blocked redirect")
                    return {"ok": False, "blocked": True, "error": "Blocked redirect"}
                ctype = (resp.headers.get("content-type") or "").lower()
                if "application/json" in ctype:
                    data = resp.json()
                    summary = json.dumps(data)[:320]
                    self.monitor.update(aid, stage="done", url=final_url, step=f"JSON {resp.status_code} ({len(resp.content)} B)", summary=summary)
                    return {"ok": True, "status": resp.status_code, "url": final_url, "content_type": ctype, "json": data, "text": summary}
                raw = resp.text[:250_000]
                title, text = _extract_html_summary(raw)
                summary = f"{title}: {text[:220]}" if title else text[:260]
                self.monitor.update(
                    aid,
                    stage="done",
                    url=final_url,
                    step=f"HTTP {resp.status_code} ({len(resp.content)} B)",
                    summary=summary,
                )
                return {"ok": True, "status": resp.status_code, "url": final_url, "content_type": ctype, "title": title, "text": text, "raw": raw}
            except Exception as exc:
                last_err = str(exc)
                if attempt < self._max_retries:
                    backoff = 0.25 * (2 ** attempt)
                    self.monitor.update(aid, step=f"Retry {attempt + 1} in {backoff:.2f}s ({last_err[:50]})")
                    await asyncio.sleep(backoff)
        self.monitor.update(aid, step=f"Tier-1 error: {last_err[:80]}", error=last_err)
        return {"ok": False, "error": last_err}

    async def _fetch_tier2(self, aid: str, url: str) -> Dict[str, Any]:
        """JS/auth fallback capped at Semaphore(2); aborts image/media/font/stylesheet."""
        sem = self._tier2_sem or asyncio.Semaphore(self._max_tier2)
        async with sem:
            self.monitor.update(aid, stage="tier2_running", step="Acquired Tier-2 slot (blocking heavy media)")
            try:
                from playwright.async_api import async_playwright  # type: ignore
            except ImportError:
                msg = "Tier-2 JS fallback unavailable (playwright not installed); Tier-1 retained."
                self.monitor.update(aid, stage="needs_handoff", step=msg, error=msg)
                return {"ok": False, "error": msg, "handoff_url": url}

            pw = None
            browser = None
            context = None
            try:
                pw = await async_playwright().start()
                browser = await pw.chromium.launch(headless=True)
                context = await browser.new_context(viewport={"width": 1280, "height": 720})
                cookies = self.vault.cookies_for_url(url)
                if cookies:
                    await context.add_cookies(cookies)
                page = await context.new_page()

                async def _route_filter(route):
                    if route.request.resource_type in BLOCKED_AGENT_RESOURCE_TYPES or not is_url_allowed(route.request.url):
                        await route.abort()
                    else:
                        await route.continue_()

                await page.route("**/*", _route_filter)
                await page.goto(url, wait_until="domcontentloaded", timeout=int(self._timeout_s * 1000))
                final_url = page.url
                title = await page.title()
                body_text = (await page.evaluate("() => (document.body && document.body.innerText || '').slice(0, 4000)")) or ""
                # Detect login/captcha/2FA -> offer Open in Tab handoff rather than streaming video.
                if re.search(r"captcha|two-factor|2fa|sign in to continue|verify you are human", body_text, re.I):
                    self.monitor.update(
                        aid,
                        stage="needs_handoff",
                        url=final_url,
                        step="Login/CAPTCHA detected — click Open in Tab to complete auth",
                        summary=body_text[:260],
                    )
                    return {"ok": True, "url": final_url, "title": title, "handoff_url": final_url, "text": body_text}

                summary = f"{title}: {body_text[:220]}" if title else body_text[:260]
                self.monitor.update(aid, stage="done", url=final_url, step="Tier-2 extraction complete", summary=summary)
                return {"ok": True, "url": final_url, "title": title, "text": body_text}
            except Exception as exc:
                err = str(exc)
                self.monitor.update(aid, stage="error", step=f"Tier-2 error: {err[:80]}", error=err)
                return {"ok": False, "error": err}
            finally:
                # Always close context, browser, and playwright to prevent leaked RAM/processes.
                if context is not None:
                    try:
                        await context.close()
                    except Exception:
                        pass
                if browser is not None:
                    try:
                        await browser.close()
                    except Exception:
                        pass
                if pw is not None:
                    try:
                        await pw.stop()
                    except Exception:
                        pass

    def handoff_cookies_for_tab(self, url: str) -> List[Dict[str, str]]:
        """Return vault cookies matching *url* so user tabs can complete login/2FA."""
        return self.vault.cookies_for_url(url)
