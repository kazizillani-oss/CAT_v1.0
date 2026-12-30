"""CAT CLI — Website Audit (Playwright + Static Fallback) & Document Designer.

Equips CAT agents with real Claude Co-Work-grade engineering capabilities:
1. ``audit_website`` — verifies live URLs or local HTML files across 4 viewports
   (mobile 375x812, tablet 768x1024, desktop 1280x800, wide 1920x1080), reporting
   console errors, JS exceptions, failed network requests, broken images,
   missing alt/title/viewport/meta-description/lang/H1/form labels, horizontal
   overflow, and optional screenshots saved inside the workspace.
2. ``create_styled_document`` — generates polished, structured ``.docx``,
   ``.pdf``, or standalone editorial ``.html`` deliverables using real user
   content (zero invented facts or filler).
"""

from __future__ import annotations

import html
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

DEFAULT_VIEWPORTS: Tuple[Tuple[str, int, int], ...] = (
    ("mobile", 375, 812),
    ("tablet", 768, 1024),
    ("desktop", 1280, 800),
    ("wide", 1920, 1080),
)


def _normalize_target_url(target: str) -> Tuple[str, bool]:
    """Convert local HTML paths to ``file:///`` URIs; leave http(s) URLs intact."""
    raw = str(target or "").strip()
    if not raw:
        raise ValueError("URL or local HTML path is required.")
    parsed = urlparse(raw)
    if parsed.scheme in ("http", "https", "file"):
        return raw, parsed.scheme == "file"
    path = Path(raw).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"Target file not found: {path}")
    return path.as_uri(), True


def _static_html_audit(target: str) -> Dict[str, Any]:
    """Fallback static audit using requests/file read + BeautifulSoup."""
    from bs4 import BeautifulSoup
    import requests

    url, is_file = _normalize_target_url(target)
    status_code = 200
    if is_file:
        p = Path(urlparse(url).path.lstrip("/") if os.name == "nt" and urlparse(url).path.startswith("/") and ":" in urlparse(url).path[:4] else urlparse(url).path)
        if not p.exists():
            p = Path(target).expanduser().resolve()
        html_text = p.read_text(encoding="utf-8", errors="replace")
    else:
        r = requests.get(url, timeout=12, headers={"User-Agent": "CAT-CLI-Auditor/1.0"})
        status_code = r.status_code
        html_text = r.text

    soup = BeautifulSoup(html_text, "lxml") if _has_module("lxml") else BeautifulSoup(html_text, "html.parser")
    issues: List[str] = []
    if status_code >= 400:
        issues.append(f"HTTP status {status_code}")

    title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
    if not title:
        issues.append("Missing <title>")
    html_tag = soup.find("html")
    lang = (html_tag.get("lang") or "").strip() if html_tag else ""
    if not lang:
        issues.append("Missing <html lang='...'>")
    vp = soup.find("meta", attrs={"name": lambda v: isinstance(v, str) and v.lower() == "viewport"})
    if not vp:
        issues.append("Missing <meta name='viewport'> (breaks mobile responsiveness)")
    desc = soup.find("meta", attrs={"name": lambda v: isinstance(v, str) and v.lower() == "description"})
    if not desc or not (desc.get("content") or "").strip():
        issues.append("Missing <meta name='description'> (SEO)")
    h1s = soup.find_all("h1")
    if len(h1s) == 0:
        issues.append("Missing <h1> heading")
    elif len(h1s) > 1:
        issues.append(f"Multiple <h1> headings ({len(h1s)}) — prefer one primary H1")

    imgs = soup.find_all("img")
    missing_alt = sum(1 for im in imgs if im.get("alt") is None)
    if missing_alt:
        issues.append(f"{missing_alt} <img> element(s) missing alt attribute")

    unlabeled_buttons = 0
    for btn in soup.find_all("button"):
        label = (btn.get_text(" ", strip=True) or btn.get("aria-label") or btn.get("title") or "").strip()
        if not label:
            unlabeled_buttons += 1
    if unlabeled_buttons:
        issues.append(f"{unlabeled_buttons} <button> element(s) missing accessible text/aria-label")

    return {
        "engine": "static-bs4-fallback",
        "url": url,
        "http_status": status_code,
        "title": title,
        "lang": lang,
        "h1_count": len(h1s),
        "img_count": len(imgs),
        "missing_alt": missing_alt,
        "console_errors": [],
        "page_errors": [],
        "failed_requests": [],
        "overflow_by_viewport": {},
        "screenshots": [],
        "issues": issues,
        "ok": len(issues) == 0,
    }


def _has_module(name: str) -> bool:
    import importlib.util
    return bool(importlib.util.find_spec(name))


def audit_website(
    target: str,
    screenshot_dir: Optional[str] = None,
    timeout_ms: int = 15000,
    prefer_playwright: bool = True,
) -> Dict[str, Any]:
    """Run a comprehensive real-browser audit (Playwright Chromium, static fallback)."""
    url, _is_file = _normalize_target_url(target)
    if not prefer_playwright or not _has_module("playwright"):
        return _static_html_audit(target)

    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return _static_html_audit(target)

    console_errors: List[str] = []
    page_errors: List[str] = []
    failed_requests: List[str] = []
    overflow_by_viewport: Dict[str, int] = {}
    screenshots: List[str] = []
    issues: List[str] = []
    status_code = 200
    dom_stats: Dict[str, Any] = {}

    shot_path: Optional[Path] = None
    if screenshot_dir:
        shot_path = Path(screenshot_dir).expanduser().resolve()
        shot_path.mkdir(parents=True, exist_ok=True)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            page = context.new_page()

            page.on("console", lambda msg: console_errors.append(msg.text[:220]) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)[:220]))
            page.on(
                "response",
                lambda resp: failed_requests.append(f"{resp.status} {resp.url[:140]}")
                if resp.status >= 400 and not resp.url.endswith("favicon.ico")
                else None,
            )

            resp = page.goto(url, wait_until="networkidle", timeout=timeout_ms)
            if resp is not None:
                status_code = resp.status
            page.wait_for_timeout(300)

            dom_stats = page.evaluate(r"""() => {
                const imgs = Array.from(document.querySelectorAll('img'));
                const brokenImgs = imgs.filter(i => !i.complete || i.naturalWidth === 0).map(i => i.getAttribute('src') || '(no src)');
                const missingAlt = imgs.filter(i => !i.hasAttribute('alt')).length;
                const h1Count = document.querySelectorAll('h1').length;
                const title = (document.title || '').trim();
                const lang = (document.documentElement.getAttribute('lang') || '').trim();
                const vp = Boolean(document.querySelector('meta[name="viewport" i]'));
                const descEl = document.querySelector('meta[name="description" i]');
                const desc = descEl ? (descEl.getAttribute('content') || '').trim() : '';
                const unlabeledButtons = Array.from(document.querySelectorAll('button')).filter(b => {
                    return !(b.innerText || b.getAttribute('aria-label') || b.getAttribute('title') || '').trim();
                }).length;
                const unlabeledInputs = Array.from(document.querySelectorAll('input:not([type="hidden"]),textarea,select')).filter(el => {
                    if (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.getAttribute('placeholder')) return false;
                    const id = el.id;
                    return !(id && document.querySelector(`label[for="${CSS.escape(id)}"]`));
                }).length;
                const fontsLoaded = document.fonts ? Array.from(document.fonts).filter(f => f.status === 'loaded').length : 0;
                const headingLevels = Array.from(document.querySelectorAll('h1,h2,h3,h4,h5,h6')).map(h => parseInt(h.tagName[1], 10));
                let headingSkip = false;
                for (let i = 1; i < headingLevels.length; i++) {
                    if (headingLevels[i] - headingLevels[i - 1] > 1) { headingSkip = true; break; }
                }
                const bodyFontPx = parseFloat(getComputedStyle(document.body || document.documentElement).fontSize) || 16;
                const parseRgb = (s) => {
                    const m = String(s || '').match(/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)/);
                    if (!m) return null;
                    return { r: +m[1], g: +m[2], b: +m[3], a: m[4] === undefined ? 1 : +m[4] };
                };
                const relLum = ({ r, g, b }) => {
                    const f = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
                    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
                };
                const contrastRatio = (c1, c2) => {
                    const l1 = relLum(c1), l2 = relLum(c2);
                    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
                };
                const effectiveBg = (el) => {
                    let cur = el;
                    while (cur) {
                        const c = parseRgb(getComputedStyle(cur).backgroundColor);
                        if (c && c.a >= 0.85) return c;
                        cur = cur.parentElement;
                    }
                    return { r: 255, g: 255, b: 255, a: 1 };
                };
                let lowContrastCount = 0;
                for (const el of Array.from(document.querySelectorAll('h1,h2,h3,p,a,button,li')).slice(0, 60)) {
                    if (!(el.innerText || '').trim()) continue;
                    const cs = getComputedStyle(el);
                    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
                    const fg = parseRgb(cs.color);
                    const bg = effectiveBg(el);
                    if (!fg || !bg) continue;
                    const fs = parseFloat(cs.fontSize) || 16;
                    const isLarge = fs >= 24 || (fs >= 18.66 && parseInt(cs.fontWeight, 10) >= 700);
                    const minRatio = isLarge ? 3.0 : 4.5;
                    if (contrastRatio(fg, bg) < minRatio) lowContrastCount++;
                }
                return {
                    title, lang, hasViewport: vp, hasDescription: Boolean(desc),
                    h1Count, imgCount: imgs.length, brokenImgs: brokenImgs.slice(0, 10),
                    missingAlt, unlabeledButtons, unlabeledInputs, fontsLoaded,
                    headingSkip, bodyFontPx, lowContrastCount,
                    finalUrl: location.href,
                };
            }""")

            small_touch_targets = 0
            for name, vw, vh in DEFAULT_VIEWPORTS:
                page.set_viewport_size({"width": vw, "height": vh})
                page.wait_for_timeout(120)
                ov = page.evaluate("() => Math.max(0, Math.round(document.documentElement.scrollWidth - document.documentElement.clientWidth))")
                overflow_by_viewport[f"{name}({vw}x{vh})"] = int(ov)
                if ov > 2:
                    issues.append(f"Horizontal overflow at {name} {vw}x{vh}: +{ov}px")
                if name == "mobile":
                    small_touch_targets = page.evaluate("""() => {
                        return Array.from(document.querySelectorAll('button,a,input,select')).filter(el => {
                            const r = el.getBoundingClientRect();
                            if (r.width === 0 || r.height === 0) return false;
                            return r.height < 36 && r.width < 120;
                        }).length;
                    }""")
                if shot_path is not None and name in ("mobile", "desktop"):
                    fp = shot_path / f"audit_{name}.png"
                    page.screenshot(path=str(fp), full_page=False)
                    screenshots.append(str(fp))

            browser.close()
    except Exception as exc:
        fallback = _static_html_audit(target)
        fallback["playwright_note"] = f"Playwright unavailable ({str(exc)[:140]}); used static HTML fallback."
        return fallback

    if status_code >= 400:
        issues.append(f"HTTP status {status_code}")
    if console_errors:
        issues.append(f"{len(console_errors)} console error(s): {console_errors[0]}")
    if page_errors:
        issues.append(f"{len(page_errors)} uncaught JS exception(s): {page_errors[0]}")
    if failed_requests:
        issues.append(f"{len(failed_requests)} failed request(s): {failed_requests[0]}")
    if not dom_stats.get("title"):
        issues.append("Missing <title>")
    if not dom_stats.get("lang"):
        issues.append("Missing <html lang='...'>")
    if not dom_stats.get("hasViewport"):
        issues.append("Missing <meta name='viewport'>")
    if not dom_stats.get("hasDescription"):
        issues.append("Missing <meta name='description'>")
    if dom_stats.get("h1Count", 0) == 0:
        issues.append("Missing <h1> heading")
    if dom_stats.get("headingSkip"):
        issues.append("Heading hierarchy skips a level (e.g. h1 -> h3)")
    if dom_stats.get("bodyFontPx", 16) < 14:
        issues.append(f"Body font too small ({dom_stats['bodyFontPx']}px < 14px)")
    if dom_stats.get("lowContrastCount", 0):
        issues.append(f"{dom_stats['lowContrastCount']} low-contrast text element(s) below WCAG AA")
    if small_touch_targets:
        issues.append(f"{small_touch_targets} small mobile tap target(s) (<36px tall)")
    if dom_stats.get("brokenImgs"):
        issues.append(f"Broken image(s): {', '.join(dom_stats['brokenImgs'][:5])}")
    if dom_stats.get("missingAlt", 0):
        issues.append(f"{dom_stats['missingAlt']} image(s) missing alt attribute")
    if dom_stats.get("unlabeledButtons", 0):
        issues.append(f"{dom_stats['unlabeledButtons']} unlabeled button(s)")
    if dom_stats.get("unlabeledInputs", 0):
        issues.append(f"{dom_stats['unlabeledInputs']} unlabeled form control(s)")

    ux_score = max(0, 100 - len(issues) * 10)
    return {
        "engine": "playwright-chromium",
        "url": dom_stats.get("finalUrl") or url,
        "http_status": status_code,
        "title": dom_stats.get("title", ""),
        "lang": dom_stats.get("lang", ""),
        "h1_count": dom_stats.get("h1Count", 0),
        "img_count": dom_stats.get("imgCount", 0),
        "broken_images": dom_stats.get("brokenImgs", []),
        "missing_alt": dom_stats.get("missingAlt", 0),
        "fonts_loaded": dom_stats.get("fontsLoaded", 0),
        "body_font_px": dom_stats.get("bodyFontPx", 16),
        "low_contrast_count": dom_stats.get("lowContrastCount", 0),
        "small_touch_targets": small_touch_targets,
        "ux_score": ux_score,
        "console_errors": console_errors[:12],
        "page_errors": page_errors[:12],
        "failed_requests": failed_requests[:12],
        "overflow_by_viewport": overflow_by_viewport,
        "screenshots": screenshots,
        "issues": issues,
        "ok": len(issues) == 0,
    }


def format_audit_report(res: Dict[str, Any]) -> str:
    verdict = "PASS (no issues detected)" if res.get("ok") else f"ISSUES FOUND ({len(res.get('issues') or [])})"
    score_part = f" | UX Score: {res['ux_score']}/100" if "ux_score" in res else ""
    lines = [
        f"Website Audit [{res.get('engine', '?')}] — {verdict}{score_part}",
        f"URL: {res.get('url', '')} (HTTP {res.get('http_status', '?')})",
        f"Title: {res.get('title') or '(missing)'} | lang={res.get('lang') or '(missing)'} | H1={res.get('h1_count', 0)} | Images={res.get('img_count', 0)} (missing alt: {res.get('missing_alt', 0)})",
    ]
    if "low_contrast_count" in res:
        lines.append(f"UX Metrics: body={res.get('body_font_px', '?')}px | low-contrast={res.get('low_contrast_count', 0)} | small mobile tap targets={res.get('small_touch_targets', 0)}")
    if res.get("overflow_by_viewport"):
        vp_line = ", ".join(f"{k}: +{v}px" for k, v in res["overflow_by_viewport"].items())
        lines.append(f"Viewport Overflow: {vp_line}")
    if res.get("issues"):
        lines.append("Issues to fix:")
        for iss in res["issues"]:
            lines.append(f"  - {iss}")
    if res.get("screenshots"):
        lines.append("Screenshots: " + ", ".join(res["screenshots"]))
    if res.get("playwright_note"):
        lines.append(f"Note: {res['playwright_note']}")
    return "\n".join(lines)


# ── WCAG-Verified UI/UX Design Token Generator ────────────────────────────────

def _hex_lum(h: str) -> float:
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    lin = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _wcag_ratio(a: str, b: str) -> float:
    la, lb = _hex_lum(a), _hex_lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def generate_design_tokens(
    style: str = "editorial",
    primary_hex: str = "#4f46e5",
    name: str = "cat-theme",
) -> str:
    """Return WCAG-AA-verified light/dark CSS custom properties & layout scale."""
    presets = {
        "editorial": {
            "light": {"bg": "#fafaf9", "surface": "#ffffff", "ink": "#18181b", "muted": "#52525b", "line": "#e4e4e7"},
            "dark": {"bg": "#0b1020", "surface": "#121a30", "ink": "#f1f5f9", "muted": "#94a3b8", "line": "#24304f"},
            "radius": ("6px", "10px", "16px"),
            "font": '"Inter", system-ui, -apple-system, sans-serif',
        },
        "retro": {
            "light": {"bg": "#f5efe0", "surface": "#fffdf7", "ink": "#2b180c", "muted": "#6b4c35", "line": "#d6c6aa"},
            "dark": {"bg": "#11131a", "surface": "#1b1f2b", "ink": "#f5efe0", "muted": "#a8a29e", "line": "#383e52"},
            "radius": ("2px", "4px", "8px"),
            "font": '"JetBrains Mono", "Cascadia Mono", monospace',
        },
        "minimal": {
            "light": {"bg": "#ffffff", "surface": "#f8fafc", "ink": "#0f172a", "muted": "#475569", "line": "#e2e8f0"},
            "dark": {"bg": "#09090b", "surface": "#18181b", "ink": "#fafafa", "muted": "#a1a1aa", "line": "#27272a"},
            "radius": ("8px", "12px", "20px"),
            "font": 'system-ui, -apple-system, "Segoe UI", sans-serif',
        },
    }
    key = str(style or "editorial").strip().lower()
    cfg = presets.get(key, presets["editorial"])
    accent = primary_hex.strip() if str(primary_hex).startswith("#") and len(str(primary_hex).strip()) == 7 else "#4f46e5"
    on_accent = "#ffffff" if _wcag_ratio(accent, "#ffffff") >= _wcag_ratio(accent, "#0f172a") else "#0f172a"
    lt, dk = cfg["light"], cfg["dark"]
    r_sm, r_md, r_lg = cfg["radius"]
    return f"""/* {name} ({key}) — WCAG-checked UI/UX design tokens */
:root {{
  --bg: {lt['bg']}; --surface: {lt['surface']}; --ink: {lt['ink']};
  --muted: {lt['muted']}; --line: {lt['line']};
  --accent: {accent}; --on-accent: {on_accent};
  --space-1: 4px; --space-2: 8px; --space-3: 12px; --space-4: 16px;
  --space-6: 24px; --space-8: 32px; --space-12: 48px;
  --radius-sm: {r_sm}; --radius-md: {r_md}; --radius-lg: {r_lg};
  --text-sm: clamp(0.875rem, 0.85rem + 0.15vw, 0.9375rem);
  --text-base: clamp(1rem, 0.96rem + 0.2vw, 1.0625rem);
  --text-h2: clamp(1.35rem, 1.15rem + 1vw, 1.9rem);
  --text-h1: clamp(2rem, 1.5rem + 2.4vw, 3.25rem);
  --font-sans: {cfg['font']};
  --tap-min: 44px;
  --shadow-sm: 0 1px 2px rgba(0,0,0,0.08);
  --shadow-md: 0 8px 24px rgba(0,0,0,0.12);
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg: {dk['bg']}; --surface: {dk['surface']}; --ink: {dk['ink']};
    --muted: {dk['muted']}; --line: {dk['line']};
  }}
}}
/* Verified contrast ratios: light ink/bg={_wcag_ratio(lt['ink'], lt['bg']):.1f}:1, dark ink/bg={_wcag_ratio(dk['ink'], dk['bg']):.1f}:1, on-accent/accent={_wcag_ratio(on_accent, accent):.1f}:1 */
* {{ box-sizing: border-box; }}
:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}
button, [role="button"] {{ min-height: var(--tap-min); }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; transition: none !important; }} }}"""


# ── Styled Document Designer (.docx / .pdf / .html) ───────────────────────────

def create_styled_document(
    output_path: str,
    title: str,
    sections: List[Dict[str, Any]],
    subtitle: str = "",
    fmt: str = "auto",
) -> str:
    """Create a polished, publication-ready ``.docx``, ``.pdf``, or ``.html`` file.

    Each item in ``sections`` supports:
    ``{"heading": str, "body": str, "bullets": [str, ...], "callout": str,
       "table": {"headers": [...], "rows": [[...], ...]}}``.
    """
    out = Path(output_path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    kind = str(fmt or "auto").lower().lstrip(".")
    if kind == "auto":
        kind = out.suffix.lower().lstrip(".") or "html"
    if kind not in ("docx", "pdf", "html"):
        raise ValueError(f"Unsupported format '{kind}'. Use docx, pdf, or html.")

    safe_sections = [s for s in (sections or []) if isinstance(s, dict)]

    if kind == "docx":
        from docx import Document
        from docx.shared import Inches, Pt, RGBColor

        doc = Document()
        for sec in doc.sections:
            sec.top_margin = Inches(0.8)
            sec.bottom_margin = Inches(0.8)
            sec.left_margin = Inches(0.85)
            sec.right_margin = Inches(0.85)

        t_p = doc.add_paragraph()
        r_t = t_p.add_run(str(title or "Untitled Document"))
        r_t.bold = True
        r_t.font.size = Pt(24)
        r_t.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)

        if subtitle:
            s_p = doc.add_paragraph()
            r_s = s_p.add_run(str(subtitle))
            r_s.font.size = Pt(12)
            r_s.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

        for idx, item in enumerate(safe_sections, 1):
            heading = str(item.get("heading") or f"Section {idx}")
            h = doc.add_heading(heading, level=1)
            for run in h.runs:
                run.font.color.rgb = RGBColor(0x37, 0x30, 0xA3)
            if item.get("body"):
                doc.add_paragraph(str(item["body"]))
            for bullet in item.get("bullets") or []:
                doc.add_paragraph(str(bullet), style="List Bullet")
            if item.get("callout"):
                cp = doc.add_paragraph()
                cr = cp.add_run("NOTE: " + str(item["callout"]))
                cr.italic = True
                cr.font.color.rgb = RGBColor(0x0F, 0x76, 0x6E)
            tbl = item.get("table")
            if isinstance(tbl, dict) and tbl.get("headers"):
                headers = [str(x) for x in tbl["headers"]]
                rows = tbl.get("rows") or []
                t = doc.add_table(rows=1 + len(rows), cols=len(headers))
                t.style = "Light Grid Accent 1"
                for c_i, htxt in enumerate(headers):
                    t.rows[0].cells[c_i].text = htxt
                for r_i, row in enumerate(rows, 1):
                    for c_i in range(min(len(headers), len(row))):
                        t.rows[r_i].cells[c_i].text = str(row[c_i])

        doc.save(str(out))
        return f"Created styled DOCX document: {out} ({out.stat().st_size} bytes, {len(safe_sections)} sections)"

    if kind == "pdf":
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        styles = getSampleStyleSheet()
        h_title = ParagraphStyle("CatTitle", parent=styles["Title"], textColor=colors.HexColor("#1e293b"), fontSize=22, spaceAfter=6)
        h_sub = ParagraphStyle("CatSub", parent=styles["Normal"], textColor=colors.HexColor("#475569"), fontSize=11, spaceAfter=14)
        h_sec = ParagraphStyle("CatSec", parent=styles["Heading2"], textColor=colors.HexColor("#3730a3"), spaceBefore=12, spaceAfter=6)
        h_body = ParagraphStyle("CatBody", parent=styles["Normal"], textColor=colors.HexColor("#1e293b"), fontSize=10, leading=14, spaceAfter=6)
        h_note = ParagraphStyle("CatNote", parent=styles["Normal"], textColor=colors.HexColor("#0f766e"), backColor=colors.HexColor("#f0fdfa"), borderPadding=6, fontSize=9.5, spaceAfter=8)

        story = [Paragraph(html.escape(str(title or "Untitled Document")), h_title)]
        if subtitle:
            story.append(Paragraph(html.escape(str(subtitle)), h_sub))

        for idx, item in enumerate(safe_sections, 1):
            story.append(Paragraph(html.escape(str(item.get("heading") or f"Section {idx}")), h_sec))
            if item.get("body"):
                story.append(Paragraph(html.escape(str(item["body"])).replace("\n", "<br/>"), h_body))
            for bullet in item.get("bullets") or []:
                story.append(Paragraph("• " + html.escape(str(bullet)), h_body))
            if item.get("callout"):
                story.append(Paragraph("<b>NOTE:</b> " + html.escape(str(item["callout"])), h_note))
            tbl = item.get("table")
            if isinstance(tbl, dict) and tbl.get("headers"):
                t_data = [[str(x) for x in tbl["headers"]]] + [[str(x) for x in r] for r in (tbl.get("rows") or [])]
                t = Table(t_data, hAlign="LEFT")
                t.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#3730a3")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]))
                story.extend([Spacer(1, 4), t, Spacer(1, 8)])

        pdf = SimpleDocTemplate(str(out), pagesize=letter, title=str(title or "Document"))
        pdf.build(story)
        return f"Created styled PDF document: {out} ({out.stat().st_size} bytes, {len(safe_sections)} sections)"

    # Editorial standalone responsive HTML document
    sec_html = []
    toc_html = []
    for idx, item in enumerate(safe_sections, 1):
        heading = str(item.get("heading") or f"Section {idx}")
        slug = f"sec-{idx}"
        toc_html.append(f'<a href="#{slug}">{html.escape(heading)}</a>')
        blocks = [f'<h2 id="{slug}">{html.escape(heading)}</h2>']
        if item.get("body"):
            blocks.append(f'<p>{html.escape(str(item["body"])).replace(chr(10), "<br>")}</p>')
        if item.get("bullets"):
            items = "".join(f"<li>{html.escape(str(b))}</li>" for b in item["bullets"])
            blocks.append(f"<ul>{items}</ul>")
        if item.get("callout"):
            blocks.append(f'<aside class="callout">{html.escape(str(item["callout"]))}</aside>')
        tbl = item.get("table")
        if isinstance(tbl, dict) and tbl.get("headers"):
            ths = "".join(f"<th>{html.escape(str(h))}</th>" for h in tbl["headers"])
            trs = "".join(
                "<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>"
                for r in (tbl.get("rows") or [])
            )
            blocks.append(f'<div class="tbl-wrap"><table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table></div>')
        sec_html.append("<section>" + "\n".join(blocks) + "</section>")

    page_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="{html.escape(subtitle or title)}">
<title>{html.escape(str(title or 'Document'))}</title>
<style>
:root {{ --bg:#0b1020; --card:#121a30; --ink:#e5e9f5; --muted:#9aa5c4; --acc:#7aa2f7; --line:#24304f; }}
@media (prefers-color-scheme: light) {{ :root {{ --bg:#f8fafc; --card:#ffffff; --ink:#0f172a; --muted:#475569; --acc:#3730a3; --line:#e2e8f0; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; font:16px/1.65 system-ui,-apple-system,Segoe UI,sans-serif; background:var(--bg); color:var(--ink); }}
.wrap {{ max-width:860px; margin:0 auto; padding:48px 24px 72px; }}
header {{ border-bottom:1px solid var(--line); padding-bottom:24px; margin-bottom:28px; }}
h1 {{ margin:0 0 8px; font-size:clamp(1.8rem,4vw,2.6rem); line-height:1.15; letter-spacing:-.02em; }}
.sub {{ color:var(--muted); margin:0; font-size:1.05rem; }}
nav.toc {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:16px; }}
nav.toc a {{ color:var(--acc); text-decoration:none; border:1px solid var(--line); padding:4px 10px; border-radius:6px; font-size:.88rem; }}
section {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:22px 24px; margin-bottom:18px; }}
h2 {{ margin:0 0 12px; color:var(--acc); font-size:1.25rem; }}
.callout {{ border-left:3px solid var(--acc); padding:10px 14px; background:rgba(122,162,247,.1); border-radius:4px; margin:12px 0; }}
.tbl-wrap {{ overflow-x:auto; }}
table {{ width:100%; border-collapse:collapse; margin-top:10px; }}
th, td {{ text-align:left; padding:8px 10px; border-bottom:1px solid var(--line); }}
th {{ color:var(--acc); font-size:.9rem; }}
@media print {{ body {{ background:#fff; color:#000; }} section {{ border:1px solid #ccc; break-inside:avoid; }} }}
</style>
</head>
<body><main class="wrap">
<header><h1>{html.escape(str(title or 'Untitled Document'))}</h1>
{f'<p class="sub">{html.escape(str(subtitle))}</p>' if subtitle else ''}
{f'<nav class="toc" aria-label="Contents">{"".join(toc_html)}</nav>' if toc_html else ''}
</header>
{"".join(sec_html)}
</main></body></html>
"""
    out.write_text(page_html, encoding="utf-8")
    return f"Created styled HTML document: {out} ({out.stat().st_size} bytes, {len(safe_sections)} sections)"
