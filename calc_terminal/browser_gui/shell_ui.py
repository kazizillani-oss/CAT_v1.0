"""Custom-protocol (`cat://localhost/`) asset server & Safari 27.3 Liquid Glass UI shell.

Implements:
- Light, Dark, and System theme modes (`data-theme="light"|"dark"`, live OS tracking,
  localStorage persistence, exact Safari 27.3 December 2026 CSS custom properties).
- Transparent, borderless unified compact title bar with continuous `--glass-tint` (0-100%,
  default 22%), soft scroll-under edge fades (softer at <=25%), and
  `@media (prefers-reduced-transparency: reduce)` solid fallback.
- Floating Liquid Glass address capsule with Adaptive Dark Mode toggle on the left.
- Customizable tab styles (`separate` | `compact` | `vertical`) and all four edge placements
  (`top` | `bottom` | `left` | `right`), plus 48px->280px hover/drag vertical rails.
- Squircle outlined traffic-light controls (`corner-shape: squircle` fallback `4.5px`->`6px`),
  macOS `activeWindowId` key-window inactive grey state (incl. inner popover/drawer/modals)
  with hover-to-wake, iPadOS 27 two-tap touch expansion (`3500ms` auto-collapse), and desktop
  `1.15x` / `10px` hover expansion.
- Zero local HTTP port — served via wryview `custom_protocols["cat"]`.
"""

from __future__ import annotations

import mimetypes
import urllib.parse
from pathlib import Path
from typing import Callable, List, Tuple

from .error_pages import ERROR_PAGE_MAP
from .security_guard import is_url_allowed

PKG_DIR = Path(__file__).resolve().parent.parent
LEFT_RAIL_WIDTH = 48
TOP_STRIP_HEIGHT = 36
TITLE_BAR_HEIGHT = 44
COMPACT_BOTTOM_HEIGHT = 46
AGENT_DRAWER_WIDTH = 340
POPOVER_DOCK_WIDTH = 286
TASK_MANAGER_WIDTH = 390

SHELL_HTML = r"""<!doctype html>
<html lang="en" data-theme="dark" data-tab-style="vertical" data-tab-position="left">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<link rel="icon" href="/favicon.ico">
<title>CAT Browser</title>
<style>
  /* ── Exact Safari 27.3 December 2026 Theme Tokens ── */
  :root,
  html[data-theme="dark"] {
    --glass-rgb: 18, 22, 32;
    --glass-tint: 22%;
    --glass-alpha: 0.22;
    --solid-fallback: #141821;
    --canvas-bg: #0b0e14;
    --capsule-bg: rgba(255, 255, 255, 0.08);
    --capsule-bg-hover: rgba(255, 255, 255, 0.13);
    --capsule-border: 1px solid rgba(255, 255, 255, 0.14);
    --capsule-highlight: inset 0 1px 0 rgba(255, 255, 255, 0.18);
    --text-primary: #f3f5f9;
    --text-muted: rgba(243, 245, 249, 0.62);
    --accent: #6ea8fe;
    --gold: #f5c063;
    --surface-subtle: rgba(255, 255, 255, 0.06);
    --surface-active: rgba(255, 255, 255, 0.14);
    --border-subtle: rgba(255, 255, 255, 0.12);
    --tl-outline: 1.25px solid rgba(255, 255, 255, 0.24);
    --tl-inner-ring: inset 0 0 0 1px rgba(0, 0, 0, 0.32);
    --tl-inactive-fill: #4d515c;
    --tl-inactive-outline: rgba(255, 255, 255, 0.14);
    --tl-pill-bg: rgba(22, 26, 36, 0.92);
    --tl-pill-border: 1px solid rgba(255, 255, 255, 0.14);
    --tl-pill-shadow: 0 8px 22px rgba(0, 0, 0, 0.45);
    --popover-bg: rgba(22, 26, 36, 0.92);
    --title-h: 44px;
    --strip-h: 36px;
    --rail-w: 48px;
    --rail-expanded-w: 220px;
    --drawer-w: 340px;
    --popover-w: 268px;
    --tm-w: 390px;
    --compact-bottom-h: 46px;
    --glass-btn-bg: linear-gradient(180deg, rgba(255, 255, 255, 0.20) 0%, rgba(255, 255, 255, 0.06) 48%, rgba(0, 0, 0, 0.14) 100%);
    --glass-btn-hover: linear-gradient(180deg, rgba(255, 255, 255, 0.28) 0%, rgba(255, 255, 255, 0.10) 50%, rgba(0, 0, 0, 0.08) 100%);
    --glass-btn-shadow: 0 2px 6px rgba(0, 0, 0, 0.34), 0 0 0 0.5px rgba(255, 255, 255, 0.10), inset 0 1px 0 rgba(255, 255, 255, 0.36), inset 0 -1px 1px rgba(0, 0, 0, 0.32);
    --glass-btn-press: 0 1px 2px rgba(0, 0, 0, 0.42), inset 0 2px 4px rgba(0, 0, 0, 0.42), inset 0 -0.5px 0 rgba(255, 255, 255, 0.14);
    --tl-rim-stroke: rgba(255, 255, 255, 0.38);
    --tl-inner-stroke: rgba(0, 0, 0, 0.34);
    --tl-shadow: drop-shadow(0 1.5px 2.5px rgba(0, 0, 0, 0.48));
    --ok: #34d399;
    --warn: #fbbf24;
    --danger: #f87171;
  }

  html[data-theme="light"] {
    --glass-rgb: 246, 248, 252;
    --solid-fallback: #f4f6fa;
    --canvas-bg: #eef2f8;
    --capsule-bg: rgba(255, 255, 255, 0.66);
    --capsule-bg-hover: rgba(255, 255, 255, 0.88);
    --capsule-border: 1px solid rgba(15, 23, 42, 0.12);
    --capsule-highlight: inset 0 1px 0 rgba(255, 255, 255, 0.9);
    --text-primary: #141821;
    --text-muted: rgba(20, 24, 33, 0.58);
    --accent: #2563eb;
    --gold: #b45309;
    --surface-subtle: rgba(15, 23, 42, 0.05);
    --surface-active: rgba(255, 255, 255, 0.82);
    --border-subtle: rgba(15, 23, 42, 0.12);
    --tl-outline: 1.25px solid rgba(15, 23, 42, 0.22);
    --tl-inner-ring: inset 0 0 0 1px rgba(255, 255, 255, 0.45);
    --tl-inactive-fill: #c6cad2;
    --tl-inactive-outline: rgba(15, 23, 42, 0.14);
    --tl-pill-bg: rgba(248, 250, 253, 0.92);
    --tl-pill-border: 1px solid rgba(15, 23, 42, 0.12);
    --tl-pill-shadow: 0 8px 22px rgba(15, 23, 42, 0.16);
    --popover-bg: rgba(248, 250, 253, 0.94);
    --glass-btn-bg: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%, rgba(241, 245, 251, 0.68) 52%, rgba(215, 223, 236, 0.56) 100%);
    --glass-btn-hover: linear-gradient(180deg, rgba(255, 255, 255, 1) 0%, rgba(248, 250, 253, 0.85) 55%, rgba(226, 232, 240, 0.72) 100%);
    --glass-btn-shadow: 0 2px 6px rgba(15, 23, 42, 0.14), 0 0 0 0.5px rgba(15, 23, 42, 0.08), inset 0 1px 0 rgba(255, 255, 255, 0.95), inset 0 -1px 1px rgba(15, 23, 42, 0.10);
    --glass-btn-press: 0 1px 2px rgba(15, 23, 42, 0.16), inset 0 2px 4px rgba(15, 23, 42, 0.14), inset 0 -0.5px 0 rgba(255, 255, 255, 0.85);
    --tl-rim-stroke: rgba(15, 23, 42, 0.28);
    --tl-inner-stroke: rgba(255, 255, 255, 0.60);
    --tl-shadow: drop-shadow(0 1.5px 2px rgba(15, 23, 42, 0.22));
    --ok: #059669;
    --warn: #d97706;
    --danger: #dc2626;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }

  /* ── Custom Selector Highlight (Liquid Glass Selection) ── */
  ::selection {
    background: rgba(110, 168, 254, 0.36);
    color: #ffffff;
    text-shadow: 0 0 8px rgba(110, 168, 254, 0.45);
  }
  ::-moz-selection {
    background: rgba(110, 168, 254, 0.36);
    color: #ffffff;
  }
  html[data-theme="light"] ::selection {
    background: rgba(37, 99, 235, 0.24);
    color: #0f172a;
    text-shadow: none;
  }
  .addr-capsule.is-fomoji .addr-input::selection {
    background: rgba(52, 211, 153, 0.34);
    color: #ffffff;
  }

  /* ── Custom Animated Liquid Glass Scrollbars ── */
  @keyframes catChromeSbFlow {
    0%   { background-position: 0% 0%; }
    50%  { background-position: 0% 100%; }
    100% { background-position: 0% 0%; }
  }
  * {
    scrollbar-width: thin;
    scrollbar-color: rgba(110, 168, 254, 0.44) transparent;
  }
  html[data-theme="light"] * {
    scrollbar-color: rgba(37, 99, 235, 0.36) transparent;
  }
  *::-webkit-scrollbar { width: 10px; height: 8px; background: transparent; }
  *::-webkit-scrollbar-track {
    background: transparent;
    border-radius: 999px;
    margin: 3px;
  }
  *::-webkit-scrollbar-thumb {
    border-radius: 999px;
    border: 3px solid transparent;
    background-clip: padding-box;
    background-image: linear-gradient(180deg, rgba(96, 165, 250, 0.56) 0%, rgba(167, 139, 250, 0.46) 50%, rgba(251, 191, 36, 0.50) 100%);
    background-size: 100% 260%;
    background-position: 0% 0%;
    background-color: rgba(110, 168, 254, 0.20);
    transition: border-width 180ms cubic-bezier(.2,.8,.2,1), background-color 220ms ease, box-shadow 220ms ease;
  }
  html[data-theme="light"] *::-webkit-scrollbar-thumb {
    background-image: linear-gradient(180deg, rgba(37, 99, 235, 0.44) 0%, rgba(99, 102, 241, 0.40) 50%, rgba(14, 165, 233, 0.42) 100%);
    background-color: rgba(15, 23, 42, 0.14);
  }
  .is-scrolling::-webkit-scrollbar-thumb,
  *::-webkit-scrollbar-thumb:hover {
    border-width: 1px;
    background-image: linear-gradient(180deg, #60a5fa 0%, #818cf8 32%, #c084fc 60%, #fbbf24 88%, #34d399 100%);
    box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.65);
    animation: catChromeSbFlow 2.4s ease-in-out infinite;
  }
  *::-webkit-scrollbar-thumb:active {
    border-width: 0px;
    background-image: linear-gradient(180deg, #3b82f6 0%, #a855f7 50%, #f59e0b 100%);
  }
  *::-webkit-scrollbar-corner { background: transparent; }

  html, body {
    width: 100%; height: 100%; overflow: hidden;
    background: var(--canvas-bg); color: var(--text-primary);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }
  body.is-minimized-preview .viewport,
  body.is-minimized-preview .tab-strip,
  body.is-minimized-preview .rail { opacity: 0.25; pointer-events: none; }

  /* Curved liquid focus selector highlight (never sharp rectangles inside pills) */
  button:focus-visible {
    outline: none;
    box-shadow: 0 0 0 2px rgba(110, 168, 254, 0.65), 0 0 12px rgba(110, 168, 254, 0.32);
    border-radius: 11px;
  }
  input:focus,
  input:focus-visible {
    outline: none !important;
    outline-offset: 0 !important;
  }
  .addr-capsule .addr-input:focus,
  .addr-capsule .addr-input:focus-visible,
  .ntp-search input:focus,
  .ntp-search input:focus-visible {
    outline: none !important;
    box-shadow: none !important;
    border: none !important;
  }

  /* ── Unified Borderless Safari 27.3 Liquid Glass Title Bar ── */
  .titlebar {
    position: fixed; top: 0; left: 0; right: 0; height: var(--title-h);
    display: flex; align-items: center; gap: 8px; padding: 0 12px;
    background: rgba(var(--glass-rgb), var(--glass-alpha));
    -webkit-backdrop-filter: blur(22px) saturate(160%);
    backdrop-filter: blur(22px) saturate(160%);
    border: none;
    overflow: visible;
    z-index: 60;
    -webkit-app-region: drag;
  }

  /* Soft scroll-under gradual edge fades (softer when --glass-tint <= 25%) */
  .edge-fade {
    position: fixed; left: 0; right: 0; height: 14px;
    pointer-events: none; z-index: 25;
  }
  .edge-fade-top {
    top: var(--title-h);
    background: linear-gradient(to bottom, rgba(var(--glass-rgb), calc(var(--glass-alpha) * 0.65 + 0.10)), rgba(var(--glass-rgb), 0));
  }
  .edge-fade-bottom {
    bottom: calc(env(safe-area-inset-bottom, 0px) + var(--strip-h));
    background: linear-gradient(to top, rgba(var(--glass-rgb), calc(var(--glass-alpha) * 0.65 + 0.10)), rgba(var(--glass-rgb), 0));
    display: none;
  }
  html.is-ultra-clear .edge-fade-top {
    background: linear-gradient(to bottom, rgba(var(--glass-rgb), 0.14), rgba(var(--glass-rgb), 0));
  }
  html.is-ultra-clear .edge-fade-bottom {
    background: linear-gradient(to top, rgba(var(--glass-rgb), 0.14), rgba(var(--glass-rgb), 0));
  }
  html[data-tab-position="bottom"] .edge-fade-bottom { display: block; }
  html[data-tab-style="compact"][data-tab-position="bottom"] .edge-fade-bottom {
    bottom: calc(env(safe-area-inset-bottom, 0px) + var(--compact-bottom-h));
  }

  /* Interactive controls opt out of window drag */
  .titlebar button,
  .titlebar input,
  .titlebar .addr-capsule,
  .titlebar .traffic,
  .titlebar .inline-tabs,
  .brand-controls {
    -webkit-app-region: no-drag;
  }

  /* ── True Squircle (Circle + Square Superellipse) Liquid Glass Traffic Lights ── */
  /* Transparent at rest — pill glass backdrop appears ONLY on hover or touch expansion */
  .traffic {
    display: inline-flex; align-items: center; gap: 7px;
    position: relative; z-index: 80;
    transform-origin: left center;
    overflow: visible;
    padding: 4px 6px;
    border-radius: 999px;
    background: transparent;
    border: 1px solid transparent;
    box-shadow: none;
    -webkit-backdrop-filter: none;
    backdrop-filter: none;
    touch-action: manipulation;
    flex-shrink: 0;
    transition: transform 200ms cubic-bezier(.22, 1.35, .36, 1), gap 170ms ease,
                padding 170ms ease, background 180ms ease, box-shadow 180ms ease,
                border-color 180ms ease, border-radius 180ms ease;
  }
  .tl-btn {
    position: relative;
    width: 17px; height: 17px;
    border-radius: 5.5px;
    border: none;
    background: transparent;
    cursor: pointer;
    display: inline-flex; align-items: center; justify-content: center;
    padding: 0;
    filter: var(--tl-shadow);
    transition: transform 170ms cubic-bezier(.22, 1.4, .36, 1), filter 150ms ease;
  }
  @supports (corner-shape: squircle) {
    .tl-btn { corner-shape: squircle; border-radius: 6.5px; }
  }
  .tl-squircle {
    position: absolute; inset: 0; width: 100%; height: 100%;
    overflow: visible; pointer-events: none;
  }
  .tl-body {
    transition: fill 150ms ease;
  }
  .tl-close .tl-body { fill: url(#grad-tl-close); }
  .tl-min .tl-body { fill: url(#grad-tl-min); }
  .tl-zoom .tl-body { fill: url(#grad-tl-zoom); }
  .tl-rim { fill: none; stroke: var(--tl-rim-stroke); stroke-width: 7; }
  .tl-inner-rim { fill: none; stroke: var(--tl-inner-stroke); stroke-width: 3.5; }
  .tl-gloss { fill: url(#grad-tl-gloss); transition: opacity 150ms ease; }
  .tl-sheen {
    fill: url(#grad-tl-sheen);
    opacity: 0;
    transform-box: fill-box;
    transform-origin: center;
  }
  .tl-glyph {
    position: relative; z-index: 2;
    font-size: 9.5px; font-weight: 900; line-height: 1;
    color: rgba(25, 16, 12, 0.88);
    text-shadow: 0 0.5px 0 rgba(255, 255, 255, 0.35);
    opacity: 0;
    transition: opacity 130ms ease, transform 160ms ease;
    pointer-events: none;
  }
  .tl-btn:hover { transform: scale(1.12) translateY(-0.5px); }
  .tl-btn:active { transform: scale(0.90) translateY(0.8px); filter: drop-shadow(0 0.5px 1px rgba(0, 0, 0, 0.35)); }
  .tl-btn:active .tl-gloss { opacity: 0.45; }

  @keyframes tlSheenSweep {
    0% { opacity: 0; transform: translateX(-85%) rotate(22deg); }
    40% { opacity: 0.85; }
    100% { opacity: 0; transform: translateX(85%) rotate(22deg); }
  }
  @keyframes btnSheenSweep {
    0% { transform: translateX(-140%) skewX(-22deg); opacity: 0; }
    35% { opacity: 0.65; }
    100% { transform: translateX(240%) skewX(-22deg); opacity: 0; }
  }
  @keyframes pulseDot {
    0%, 100% { transform: scale(1); opacity: 1; }
    50% { transform: scale(1.35); opacity: 0.65; }
  }

  /* macOS non-key / inactive window state */
  .is-inactive .tl-btn .tl-body {
    fill: var(--tl-inactive-fill) !important;
  }
  .is-inactive .tl-btn .tl-rim { stroke: var(--tl-inactive-outline); }

  /* Hover-to-wake restores full active colors immediately on inactive windows */
  .is-inactive .traffic:hover .tl-close .tl-body,
  .is-inactive .traffic.is-expanded .tl-close .tl-body { fill: url(#grad-tl-close) !important; }
  .is-inactive .traffic:hover .tl-min .tl-body,
  .is-inactive .traffic.is-expanded .tl-min .tl-body { fill: url(#grad-tl-min) !important; }
  .is-inactive .traffic:hover .tl-zoom .tl-body,
  .is-inactive .traffic.is-expanded .tl-zoom .tl-body { fill: url(#grad-tl-zoom) !important; }
  .is-inactive .traffic:hover .tl-rim,
  .is-inactive .traffic.is-expanded .tl-rim { stroke: var(--tl-rim-stroke); }

  /* Desktop / fine pointer hover — frosted curved pill fades in ONLY while hovering */
  @media (hover: hover) and (pointer: fine) {
    .traffic:hover {
      transform: scale(1.13);
      gap: 9px;
      padding: 4px 8px;
      border-radius: 999px;
      background: var(--tl-pill-bg);
      border: var(--tl-pill-border);
      box-shadow: var(--tl-pill-shadow), inset 0 1px 0 rgba(255, 255, 255, 0.28);
      -webkit-backdrop-filter: blur(14px) saturate(175%);
      backdrop-filter: blur(14px) saturate(175%);
    }
    .traffic:hover .tl-glyph { opacity: 1; }
    .traffic:hover .tl-sheen { animation: tlSheenSweep 650ms cubic-bezier(.22,1,.36,1) 1; }
  }

  /* Touch / coarse pointer iPadOS 27 two-tap expansion */
  @media (pointer: coarse) {
    .traffic.is-expanded {
      transform: scale(1.35);
      gap: 12px;
      padding: 6px 10px;
      border-radius: 999px;
      background: var(--tl-pill-bg);
      border: var(--tl-pill-border);
      box-shadow: var(--tl-pill-shadow);
      -webkit-backdrop-filter: blur(12px);
      backdrop-filter: blur(12px);
      z-index: 120;
    }
    .traffic.is-expanded .tl-glyph { opacity: 1; }
  }

  .brand {
    display: inline-flex; align-items: center; gap: 6px; padding: 3px 9px 3px 5px;
    border-radius: 10px;
    background: var(--glass-btn-bg);
    border: var(--capsule-border);
    box-shadow: var(--glass-btn-shadow);
    -webkit-backdrop-filter: blur(16px) saturate(175%);
    backdrop-filter: blur(16px) saturate(175%);
    flex-shrink: 0; pointer-events: none;
  }
  .brand img { width: 19px; height: 19px; border-radius: 5px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3); }
  .brand span { font-size: 11px; font-weight: 800; letter-spacing: 1.25px; color: var(--accent); text-shadow: 0 1px 0 rgba(0,0,0,0.22); }

  /* ── Liquid Glass + Skeuomorphic Title Bar Buttons with Animations ── */
  .icon-btn {
    position: relative; overflow: hidden;
    height: 28px; min-width: 28px; padding: 0 9px;
    background: var(--glass-btn-bg); color: var(--text-primary);
    border: var(--capsule-border); border-radius: 12px;
    box-shadow: var(--glass-btn-shadow);
    -webkit-backdrop-filter: blur(18px) saturate(180%);
    backdrop-filter: blur(18px) saturate(180%);
    font-size: 11.5px; font-weight: 700; cursor: pointer;
    display: inline-flex; align-items: center; justify-content: center; gap: 4px;
    white-space: nowrap; flex-shrink: 0;
    transition: transform 170ms cubic-bezier(.22, 1.35, .36, 1), background 160ms ease,
                box-shadow 160ms ease, border-color 160ms ease;
  }
  .icon-btn::after {
    content: "";
    position: absolute; top: 0; bottom: 0; left: -20%; width: 45%;
    background: linear-gradient(90deg, rgba(255,255,255,0), rgba(255,255,255,0.42), rgba(255,255,255,0));
    pointer-events: none; opacity: 0;
  }
  .icon-btn:hover {
    background: var(--glass-btn-hover);
    border-color: rgba(110, 168, 254, 0.45);
    transform: translateY(-1px);
  }
  .icon-btn:hover::after {
    animation: btnSheenSweep 650ms cubic-bezier(.22,1,.36,1) 1;
  }
  .icon-btn:active {
    transform: translateY(1px) scale(0.95);
    box-shadow: var(--glass-btn-press);
  }
  .icon-btn.active {
    background: linear-gradient(180deg, rgba(110, 168, 254, 0.34) 0%, rgba(110, 168, 254, 0.16) 100%);
    border-color: var(--accent);
    box-shadow: 0 2px 10px rgba(37, 99, 235, 0.30), inset 0 1px 0 rgba(255,255,255,0.45), inset 0 -1px 1px rgba(0,0,0,0.22);
  }
  html[data-theme="light"] .icon-btn.active {
    background: linear-gradient(180deg, rgba(59, 130, 246, 0.24) 0%, rgba(37, 99, 235, 0.12) 100%);
  }

  .title-spacer { flex: 1; display: none; min-width: 8px; }
  html[data-tab-style="compact"][data-tab-position="bottom"] .title-spacer { display: block; }

  /* ── Floating Liquid Glass Address Capsule + Animated Rim & FOMOJI Badge ── */
  @property --cat-rim-angle {
    syntax: "<angle>";
    inherits: false;
    initial-value: 0deg;
  }
  @keyframes catRimSpin {
    to { --cat-rim-angle: 360deg; }
  }
  @keyframes catReloadSpin {
    to { transform: rotate(360deg); }
  }
  @keyframes catLockPulse {
    0%, 100% { transform: scale(1); filter: drop-shadow(0 0 0 rgba(52,211,153,0)); }
    50% { transform: scale(1.12); filter: drop-shadow(0 0 6px rgba(52,211,153,0.65)); }
  }
  @keyframes catAuroraDriftA {
    0%, 100% { transform: translate3d(-6%, -4%, 0) scale(1); }
    50% { transform: translate3d(8%, 6%, 0) scale(1.14); }
  }
  @keyframes catAuroraDriftB {
    0%, 100% { transform: translate3d(6%, 5%, 0) scale(1.06); }
    50% { transform: translate3d(-7%, -6%, 0) scale(0.94); }
  }

  .addr-capsule {
    position: relative;
    flex: 1; min-width: 110px; height: 30px;
    display: flex; align-items: center; gap: 6px; padding: 0 10px;
    background: var(--capsule-bg);
    border: var(--capsule-border);
    box-shadow: var(--capsule-highlight), 0 2px 10px rgba(0, 0, 0, 0.16);
    border-radius: 999px;
    -webkit-backdrop-filter: blur(18px) saturate(175%);
    backdrop-filter: blur(18px) saturate(175%);
    overflow: visible;
    transition: border-color 180ms ease, background 180ms ease, box-shadow 200ms ease, transform 180ms ease;
  }
  /* Animated liquid edge halo traveling softly along the URL capsule rim */
  .addr-capsule::before {
    content: "";
    position: absolute; inset: -1.5px; border-radius: 999px; padding: 1.5px;
    background: conic-gradient(from var(--cat-rim-angle), rgba(110,168,254,0) 0%, rgba(110,168,254,0.85) 22%, rgba(245,192,99,0.75) 40%, rgba(110,168,254,0) 62%, rgba(167,139,250,0.65) 82%, rgba(110,168,254,0) 100%);
    -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    -webkit-mask-composite: xor;
    mask-composite: exclude;
    opacity: 0;
    pointer-events: none;
    transition: opacity 220ms ease;
  }
  .addr-capsule:hover::before,
  .addr-capsule:focus-within::before {
    opacity: 0.9;
    animation: catRimSpin 4.2s linear infinite;
  }
  .addr-capsule:focus-within {
    border-color: transparent;
    background: var(--capsule-bg-hover);
    box-shadow: var(--capsule-highlight), 0 0 0 3px rgba(110, 168, 254, 0.20), 0 4px 16px rgba(37, 99, 235, 0.18);
  }
  .addr-capsule.is-fomoji {
    border-color: transparent;
    box-shadow: var(--capsule-highlight), 0 0 14px rgba(52, 211, 153, 0.24);
  }
  .addr-capsule.is-fomoji::before {
    opacity: 0.85;
    background: conic-gradient(from var(--cat-rim-angle), rgba(52,211,153,0) 0%, #34d399 28%, #6ee7b7 48%, rgba(52,211,153,0) 72%, #10b981 90%, rgba(52,211,153,0) 100%);
    animation: catRimSpin 5.5s linear infinite;
  }
  .addr-capsule.is-fomoji .addr-input {
    font-weight: 800; letter-spacing: 1.8px; color: var(--ok); text-align: center;
  }
  .fomoji-lock {
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 11.5px; color: var(--text-muted); flex-shrink: 0;
    transition: transform 200ms ease, color 200ms ease;
  }
  .addr-capsule.is-fomoji .fomoji-lock { color: var(--ok); animation: catLockPulse 2.8s ease-in-out infinite; }
  .adaptive-btn, .reload-btn {
    width: 22px; height: 22px; border-radius: 999px;
    border: none; background: transparent; color: var(--text-muted);
    cursor: pointer; font-size: 12px; font-weight: 700; flex-shrink: 0;
    display: inline-flex; align-items: center; justify-content: center;
    transition: transform 220ms cubic-bezier(.22,1.35,.36,1), background 160ms ease, color 160ms ease;
  }
  .adaptive-btn:hover, .reload-btn:hover { background: var(--surface-subtle); color: var(--text-primary); transform: scale(1.10); }
  .adaptive-btn:active, .reload-btn:active { transform: scale(0.88); }
  .adaptive-btn.active { background: rgba(110, 168, 254, 0.24); color: var(--accent); transform: rotate(180deg); }
  .reload-btn.is-spinning { animation: catReloadSpin 520ms cubic-bezier(.22,1,.36,1) 1; }
  .addr-input {
    flex: 1; min-width: 40px; height: 100%; border: none; outline: none; border-radius: 999px;
    background: transparent; color: var(--text-primary); font-size: 12px; user-select: text;
    caret-color: var(--accent);
  }
  .addr-capsule.is-fomoji .addr-input { caret-color: var(--ok); }
  .addr-input::placeholder { color: var(--text-muted); }

  /* ── Compact Bottom Dock (when data-tab-style="compact" & data-tab-position="bottom") ── */
  .compact-bottom-dock {
    position: fixed; left: 0; right: 0; bottom: 0;
    height: calc(var(--compact-bottom-h) + env(safe-area-inset-bottom, 0px));
    padding: 6px 12px calc(6px + env(safe-area-inset-bottom, 0px));
    display: none; align-items: center; gap: 8px;
    background: rgba(var(--glass-rgb), var(--glass-alpha));
    -webkit-backdrop-filter: blur(22px) saturate(160%);
    backdrop-filter: blur(22px) saturate(160%);
    z-index: 45;
  }
  html[data-tab-style="compact"][data-tab-position="bottom"] .compact-bottom-dock { display: flex; }

  .inline-tabs {
    display: none; align-items: center; gap: 5px; max-width: 52%;
    overflow-x: auto; flex-shrink: 1; scrollbar-width: none;
  }
  .inline-tabs::-webkit-scrollbar { display: none; }
  html[data-tab-style="compact"] .inline-tabs { display: flex; }

  /* ── Separate Horizontal Tab Strip (Top or Bottom, 36px) ── */
  .tab-strip {
    position: fixed; left: 0; right: 0; height: var(--strip-h);
    top: var(--title-h);
    padding: 4px 10px;
    background: rgba(var(--glass-rgb), var(--glass-alpha));
    -webkit-backdrop-filter: blur(18px) saturate(150%);
    backdrop-filter: blur(18px) saturate(150%);
    display: none; align-items: center; gap: 5px;
    overflow-x: auto; z-index: 40;
  }
  html[data-tab-style="separate"][data-tab-position="top"] .tab-strip { display: flex; }
  html[data-tab-style="separate"][data-tab-position="bottom"] .tab-strip {
    display: flex; top: auto; bottom: 0;
    height: calc(var(--strip-h) + env(safe-area-inset-bottom, 0px));
    padding-bottom: calc(4px + env(safe-area-inset-bottom, 0px));
  }

  .strip-tab {
    height: 26px; max-width: 200px; min-width: 96px; padding: 0 10px;
    border-radius: 11px; background: var(--surface-subtle); color: var(--text-muted);
    border: 1px solid var(--border-subtle); cursor: pointer;
    display: inline-flex; align-items: center; gap: 6px; font-size: 11px; white-space: nowrap;
    flex-shrink: 0;
  }
  .strip-tab.active {
    background: var(--surface-active); border-color: var(--accent);
    color: var(--text-primary); font-weight: 700;
  }
  .strip-tab .t-label { overflow: hidden; text-overflow: ellipsis; flex: 1; text-align: left; }
  .strip-tab .t-close { opacity: 0.6; font-size: 12px; padding: 0 2px; }
  .strip-tab .t-close:hover { opacity: 1; color: #ff5f57; }

  /* ── Vertical Tab Rail (Left or Right; instant lockstep sync with WebView2 bounds — zero slicing) ── */
  @keyframes catRailReveal {
    from { opacity: 0; transform: translateX(-4px); }
    to   { opacity: 1; transform: translateX(0); }
  }
  .rail {
    position: fixed; top: var(--title-h); bottom: 0; width: var(--rail-w);
    left: 0; right: auto; box-sizing: border-box;
    background: rgba(var(--glass-rgb), var(--glass-alpha));
    -webkit-backdrop-filter: blur(18px) saturate(150%);
    backdrop-filter: blur(18px) saturate(150%);
    display: none; flex-direction: column; align-items: stretch; gap: 5px; padding: 8px 6px;
    overflow-y: auto; overflow-x: hidden; z-index: 45;
    scrollbar-width: none;
  }
  .rail::-webkit-scrollbar { width: 0; height: 0; }
  html[data-tab-position="left"] .rail { display: flex; left: 0; right: auto; border-right: 1px solid var(--border-subtle); }
  html[data-tab-position="right"] .rail { display: flex; right: 0; left: auto; border-left: 1px solid var(--border-subtle); }
  .rail.is-hovered,
  .rail.is-dragging,
  .rail.is-pinned {
    width: var(--rail-expanded-w);
    padding: 8px 8px;
    scrollbar-width: thin;
  }
  .rail.is-hovered::-webkit-scrollbar,
  .rail.is-dragging::-webkit-scrollbar,
  .rail.is-pinned::-webkit-scrollbar { width: 7px; height: 7px; }
  .rail-resizer {
    position: absolute; top: 0; bottom: 0; width: 6px; cursor: ew-resize; z-index: 5;
  }
  html[data-tab-position="left"] .rail-resizer { right: 0; }
  html[data-tab-position="right"] .rail-resizer { left: 0; }

  .rail-tab {
    height: 34px; border-radius: 10px; padding: 0 9px;
    background: transparent; color: var(--text-muted);
    border: 1px solid transparent; cursor: pointer;
    display: flex; align-items: center; gap: 9px; overflow: hidden; white-space: nowrap;
    font-size: 12px; font-weight: 600; flex-shrink: 0;
    width: 100%; min-width: 0; box-sizing: border-box;
    transition: background-color 120ms ease, border-color 120ms ease, color 120ms ease;
  }
  .rail-tab:hover { background: var(--surface-subtle); color: var(--text-primary); }
  .rail-tab.active { background: var(--surface-active); border-color: var(--accent); color: var(--text-primary); }
  .rail-tab .r-fav { width: 20px; text-align: center; flex-shrink: 0; font-size: 13px; line-height: 1; }
  .rail-tab .r-title { flex: 1; min-width: 0; text-align: left; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; display: none; }
  .rail-tab .r-close { font-size: 12px; padding: 0 3px; flex-shrink: 0; display: none; line-height: 1; }
  .rail:not(.is-hovered):not(.is-dragging):not(.is-pinned) .rail-tab {
    justify-content: center; gap: 0; padding: 0; width: 100%; align-self: stretch;
  }
  .rail:not(.is-hovered):not(.is-dragging):not(.is-pinned) .rail-tab .r-fav {
    width: auto; margin: 0;
  }
  .rail.is-hovered .rail-tab .r-title,
  .rail.is-dragging .rail-tab .r-title,
  .rail.is-pinned .rail-tab .r-title,
  .rail.is-hovered .rail-tab .r-close,
  .rail.is-dragging .rail-tab .r-close,
  .rail.is-pinned .rail-tab .r-close {
    display: inline-block;
    animation: catRailReveal 110ms ease-out;
  }
  .rail-tab .r-close:hover { color: #ff5f57; }
  .rail-add,
  .rail-pin {
    height: 30px; border-radius: 8px; background: var(--surface-subtle); color: var(--text-primary);
    border: var(--capsule-border); cursor: pointer; font-size: 15px; font-weight: 700; flex-shrink: 0;
    display: flex; align-items: center; justify-content: center; width: 100%; box-sizing: border-box;
  }
  .rail-pin { font-size: 12px; opacity: 0.78; }
  .rail-pin:hover,
  .rail.is-pinned .rail-pin { opacity: 1; border-color: var(--accent); color: var(--accent); }

  /* Android slide-over drawer mode */
  html[data-layout="drawer"] .rail {
    display: flex; left: 0; right: auto; width: 240px;
    transform: translateX(-100%); transition: transform 180ms ease;
    border-right: 1px solid var(--border-subtle);
  }
  html[data-layout="drawer"].drawer-open .rail { transform: translateX(0); }

  /* ── Preserved Gold-Wave New Tab Viewport + Subtle Ambient Aurora Background ── */
  .viewport {
    position: fixed;
    top: var(--title-h); bottom: 0; left: 0; right: 0;
    background: #0b0e14 url("/wallpaper.png") center/cover no-repeat;
    display: flex; align-items: center; justify-content: center; padding: 24px;
    overflow-y: auto; overflow-x: hidden; z-index: 10;
  }
  .bg-aurora {
    position: fixed; inset: 0; pointer-events: none; overflow: hidden; z-index: 0;
  }
  .bg-aurora i {
    position: absolute; border-radius: 50%; filter: blur(68px); opacity: 0.24;
    will-change: transform;
  }
  .bg-aurora .orb-a {
    width: 46vw; height: 46vw; max-width: 560px; max-height: 560px;
    top: -10%; left: -8%;
    background: radial-gradient(circle, rgba(110, 168, 254, 0.65) 0%, rgba(167, 139, 250, 0.28) 55%, transparent 75%);
    animation: catAuroraDriftA 16s ease-in-out infinite;
  }
  .bg-aurora .orb-b {
    width: 42vw; height: 42vw; max-width: 500px; max-height: 500px;
    bottom: -14%; right: -6%;
    background: radial-gradient(circle, rgba(245, 192, 99, 0.58) 0%, rgba(52, 211, 153, 0.22) 55%, transparent 75%);
    animation: catAuroraDriftB 19s ease-in-out infinite;
  }
  html[data-theme="light"] .bg-aurora i { opacity: 0.34; }
  .viewport.hidden .bg-aurora i { animation-play-state: paused; }
  html[data-theme="light"] .viewport {
    background: linear-gradient(155deg, #eef2f8 0%, #e1e8f5 60%, #f5efe3 100%);
  }
  html[data-tab-position="left"] .viewport { left: var(--rail-w); }
  html[data-tab-position="right"] .viewport { right: var(--rail-w); }
  html[data-tab-style="separate"][data-tab-position="top"] .viewport { top: calc(var(--title-h) + var(--strip-h)); }
  html[data-tab-style="separate"][data-tab-position="bottom"] .viewport { bottom: calc(var(--strip-h) + env(safe-area-inset-bottom, 0px)); }
  html[data-tab-style="compact"][data-tab-position="bottom"] .viewport { bottom: calc(var(--compact-bottom-h) + env(safe-area-inset-bottom, 0px)); }
  html[data-layout="drawer"] .viewport { left: 0; right: 0; }
  .viewport.hidden { visibility: hidden; pointer-events: none; }

  .ntp-wrap { position: relative; z-index: 2; max-width: 680px; width: 100%; text-align: center; margin: auto; }
  .ntp-logo { width: 64px; height: 64px; border-radius: 18px; margin-bottom: 10px; box-shadow: 0 8px 24px rgba(0,0,0,0.35); }
  .ntp-title { font-size: 46px; font-weight: 900; letter-spacing: 8px; color: var(--accent); line-height: 1.05; }
  .ntp-sub { font-size: 13px; font-weight: 600; letter-spacing: 3px; color: var(--text-muted); margin-top: 4px; }
  .ntp-pill {
    display: inline-block; margin-top: 12px; padding: 5px 14px; border-radius: 999px;
    font-size: 10px; font-weight: 700; color: var(--gold);
    background: var(--capsule-bg); border: 1px solid rgba(245, 192, 99, 0.35);
    -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px);
  }
  .ntp-search {
    position: relative;
    z-index: 60;
    margin: 20px auto 18px; max-width: 620px; height: 44px;
    display: flex; align-items: center; gap: 10px; padding: 0 18px;
    background: var(--capsule-bg); border: var(--capsule-border);
    box-shadow: var(--capsule-highlight), 0 8px 26px rgba(0, 0, 0, 0.22); border-radius: 999px;
    -webkit-backdrop-filter: blur(16px) saturate(165%); backdrop-filter: blur(16px) saturate(165%);
    transition: border-color 180ms ease, box-shadow 200ms ease, background 180ms ease;
  }
  .ntp-search:focus-within {
    z-index: 90;
    border-color: var(--accent);
    background: var(--capsule-bg-hover);
    box-shadow: var(--capsule-highlight), 0 0 0 3px rgba(110, 168, 254, 0.22), 0 10px 30px rgba(37, 99, 235, 0.22);
  }
  .ntp-search input { flex: 1; background: transparent; border: none; outline: none; color: var(--text-primary); font-size: 13px; user-select: text; caret-color: var(--accent); }
  .grid { position: relative; z-index: 1; display: flex; flex-wrap: wrap; justify-content: center; gap: 12px; }
  .dial {
    flex: 1 1 185px; max-width: 218px;
    background: rgba(var(--glass-rgb), 0.72); border: var(--capsule-border);
    box-shadow: var(--capsule-highlight), 0 6px 18px rgba(0, 0, 0, 0.18); border-radius: 18px;
    padding: 14px 13px; text-align: left; cursor: pointer; color: var(--text-primary);
    -webkit-backdrop-filter: blur(14px) saturate(160%); backdrop-filter: blur(14px) saturate(160%);
    transition: transform 0.18s cubic-bezier(.22,1.35,.36,1), border-color 0.16s ease, box-shadow 0.18s ease;
  }
  .dial:hover { transform: translateY(-3px); border-color: var(--accent); box-shadow: var(--capsule-highlight), 0 12px 26px rgba(37, 99, 235, 0.22); }
  .dial .d-ico { font-size: 16px; margin-bottom: 6px; }
  .dial .d-name { font-size: 13px; font-weight: 700; }
  .dial .d-desc { font-size: 11px; color: var(--text-muted); margin-top: 2px; }

  /* ── Inner Child Window: Appearance & Tabs Popover ── */
  .popover {
    position: fixed; top: calc(var(--title-h) + 6px); right: 10px; width: var(--popover-w);
    background: var(--popover-bg); border: var(--tl-pill-border);
    box-shadow: var(--tl-pill-shadow); border-radius: 18px;
    -webkit-backdrop-filter: blur(22px) saturate(160%);
    backdrop-filter: blur(22px) saturate(160%);
    padding: 14px; display: none; flex-direction: column; gap: 10px;
    z-index: 95;
  }
  .popover.open { display: flex; }
  .pop-hdr { display: flex; align-items: center; justify-content: space-between; font-size: 12px; font-weight: 800; }
  .pop-sec { display: flex; flex-direction: column; gap: 5px; }
  .pop-label { display: flex; justify-content: space-between; font-size: 9px; font-weight: 800; letter-spacing: 0.9px; color: var(--text-muted); text-transform: uppercase; }
  .seg { display: flex; gap: 2px; padding: 2px; border-radius: 9px; background: var(--surface-subtle); border: 1px solid var(--border-subtle); }
  .seg button {
    flex: 1; height: 24px; border: 1px solid transparent; border-radius: 7px;
    background: transparent; color: var(--text-muted); font-size: 11px; font-weight: 600; cursor: pointer;
  }
  .seg button.active { background: var(--surface-active); border-color: var(--accent); color: var(--text-primary); font-weight: 700; }
  .clarity-slider { width: 100%; accent-color: var(--accent); cursor: pointer; }
  .check-row { display: flex; align-items: center; gap: 8px; font-size: 11px; font-weight: 600; cursor: pointer; }

  /* ── Inner Child Window: Slide-over Agent Drawer ── */
  .agent-drawer {
    position: fixed; top: var(--title-h); right: 0; bottom: 0; width: var(--drawer-w);
    background: var(--popover-bg);
    -webkit-backdrop-filter: blur(20px) saturate(150%);
    backdrop-filter: blur(20px) saturate(150%);
    border-left: 1px solid var(--border-subtle);
    transform: translateX(100%); transition: transform 0.18s ease;
    display: flex; flex-direction: column; z-index: 90; padding: 12px; gap: 10px;
  }
  .agent-drawer.open { transform: translateX(0); }
  .drawer-hdr { display: flex; align-items: center; justify-content: space-between; font-size: 12px; font-weight: 800; letter-spacing: 0.8px; }
  .agent-form { display: flex; gap: 6px; }
  .agent-form input {
    flex: 1; height: 30px; border-radius: 8px; border: var(--capsule-border);
    background: var(--capsule-bg); color: var(--text-primary); padding: 0 10px; font-size: 12px; user-select: text;
  }
  .agent-list { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; }
  .agent-card {
    background: var(--surface-subtle); border: 1px solid var(--border-subtle);
    border-radius: 12px; padding: 10px; font-size: 11px; user-select: text;
  }
  .agent-card .a-top { display: flex; justify-content: space-between; gap: 6px; font-weight: 700; margin-bottom: 4px; }
  .agent-card .a-stage { color: var(--gold); text-transform: uppercase; font-size: 10px; }
  .agent-card .a-url { color: var(--text-muted); word-break: break-all; margin-bottom: 4px; }
  .agent-card .a-steps { color: var(--text-muted); font-family: ui-monospace, Consolas, monospace; font-size: 10px; max-height: 92px; overflow-y: auto; }
  .agent-card .a-actions { margin-top: 6px; display: flex; gap: 6px; }

  /* ── Inner Child Window: Real-Time Task Manager Drawer ── */
  .tm-drawer {
    position: fixed; top: var(--title-h); right: 0; bottom: 0; width: var(--tm-w);
    background: var(--popover-bg);
    -webkit-backdrop-filter: blur(22px) saturate(165%);
    backdrop-filter: blur(22px) saturate(165%);
    border-left: 1px solid var(--border-subtle);
    transform: translateX(100%); transition: transform 0.20s cubic-bezier(.22,1,.36,1);
    display: flex; flex-direction: column; z-index: 92; padding: 12px; gap: 9px;
  }
  .tm-drawer.open { transform: translateX(0); }
  .live-dot {
    width: 7px; height: 7px; border-radius: 50%; background: var(--ok);
    display: inline-block; margin-right: 5px; animation: pulseDot 1.6s ease-in-out infinite;
  }
  .live-dot.paused { background: var(--warn); animation: none; }
  .tm-kpis { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }
  .tm-kpi {
    background: var(--surface-subtle); border: 1px solid var(--border-subtle);
    border-radius: 12px; padding: 7px 8px;
  }
  .tm-kpi-l { font-size: 8.5px; font-weight: 800; letter-spacing: 0.7px; color: var(--text-muted); text-transform: uppercase; }
  .tm-kpi-v { font-size: 13px; font-weight: 800; margin-top: 2px; font-variant-numeric: tabular-nums; }
  .tm-sysbar {
    height: 5px; border-radius: 99px; background: var(--surface-subtle); overflow: hidden;
    border: 1px solid var(--border-subtle);
  }
  .tm-sysbar > i {
    display: block; height: 100%; width: 0%;
    background: linear-gradient(90deg, var(--ok), var(--accent), var(--warn));
    transition: width 280ms ease;
  }
  .tm-spark-wrap {
    background: var(--surface-subtle); border: 1px solid var(--border-subtle);
    border-radius: 9px; padding: 5px 7px;
  }
  .tm-spark-lbl { display: flex; justify-content: space-between; font-size: 9px; color: var(--text-muted); margin-bottom: 3px; font-variant-numeric: tabular-nums; }
  .tm-body { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 5px; }
  .tm-row {
    display: grid; grid-template-columns: 1fr auto; gap: 4px 8px; align-items: center;
    background: var(--surface-subtle); border: 1px solid var(--border-subtle);
    border-radius: 12px; padding: 7px 9px; font-size: 11px;
  }
  .tm-row-title { font-weight: 700; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .tm-row-sub { font-size: 9.5px; color: var(--text-muted); font-variant-numeric: tabular-nums; }
  .tm-pill {
    display: inline-block; padding: 2px 6px; border-radius: 999px; font-size: 9px; font-weight: 700;
    background: var(--surface-active); color: var(--text-primary);
  }
  .tm-pill.live { color: var(--ok); }
  .tm-pill.warm { color: var(--warn); }
  .tm-btn-sm {
    height: 21px; padding: 0 7px; border-radius: 6px; border: 1px solid var(--border-subtle);
    background: var(--surface-active); color: var(--text-primary); font-size: 9.5px; font-weight: 700; cursor: pointer;
  }
  .tm-btn-sm.danger { color: var(--danger); border-color: rgba(248, 113, 113, 0.35); }
  .tm-foot { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
  .tm-toast { font-size: 9.5px; color: var(--text-muted); flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  /* ── Custom Right-Click Menu (New Tab / Install as App / Task Manager) ── */
  .cat-ctx-menu {
    position: fixed; z-index: 120; min-width: 220px; padding: 6px;
    border-radius: 14px;
    background: var(--popover-bg);
    -webkit-backdrop-filter: blur(22px) saturate(160%);
    backdrop-filter: blur(22px) saturate(160%);
    border: var(--tl-pill-border);
    box-shadow: var(--tl-pill-shadow);
    display: none; flex-direction: column; gap: 2px;
  }
  .cat-ctx-menu.open { display: flex; }
  .cat-ctx-item {
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    width: 100%; border: 0; border-radius: 9px; padding: 7px 10px;
    background: transparent; color: var(--text-primary);
    font-size: 12px; font-weight: 600; cursor: pointer; text-align: left;
  }
  .cat-ctx-item:hover { background: var(--surface-active); color: var(--accent); }
  .cat-ctx-item small { color: var(--text-muted); font-size: 10px; font-weight: 500; }
  .cat-ctx-sep { height: 1px; background: var(--border-subtle); margin: 3px 6px; }
  .cat-app-toast {
    position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%);
    z-index: 130; padding: 8px 16px; border-radius: 999px;
    background: var(--popover-bg); border: var(--tl-pill-border);
    box-shadow: var(--tl-pill-shadow); color: var(--text-primary);
    font-size: 12px; font-weight: 600; display: none; pointer-events: none;
  }
  .cat-app-toast.show { display: block; }

  .is-inactive .addr-capsule::before,
  .is-inactive .fomoji-lock { animation-play-state: paused !important; }
  .rail, .tm-body, .agent-list { contain: layout style; }

  /* ── History & Search Recommendations Dropdown (URL bar + NTP search) ── */
  .suggest-pop {
    position: absolute; left: 0; right: 0; top: calc(100% + 6px);
    background: var(--popover-bg);
    border: var(--tl-pill-border);
    box-shadow: var(--tl-pill-shadow), inset 0 1px 0 rgba(255, 255, 255, 0.16);
    border-radius: 16px;
    -webkit-backdrop-filter: blur(22px) saturate(170%);
    backdrop-filter: blur(22px) saturate(170%);
    padding: 5px;
    display: none; flex-direction: column; gap: 2px;
    z-index: 160;
    max-height: 290px; overflow-y: auto;
    text-align: left;
  }
  .suggest-pop.open { display: flex; }
  #ntp-suggest {
    z-index: 220;
    background: rgba(18, 22, 32, 0.96);
    border: 1px solid rgba(255, 255, 255, 0.18);
    box-shadow: 0 18px 46px rgba(0, 0, 0, 0.62), inset 0 1px 0 rgba(255, 255, 255, 0.18);
    max-height: min(300px, 42vh);
    overflow-y: auto;
  }
  html[data-theme="light"] #ntp-suggest {
    background: rgba(248, 250, 253, 0.97);
    border: 1px solid rgba(15, 23, 42, 0.14);
    box-shadow: 0 18px 40px rgba(15, 23, 42, 0.2), inset 0 1px 0 rgba(255, 255, 255, 0.92);
  }
  html.has-live-tab #addr-capsule .suggest-pop.open {
    position: fixed; left: 10px; right: 10px; top: calc(var(--title-h) + 2px);
    flex-direction: row; flex-wrap: nowrap; align-items: center; gap: 6px;
    max-height: 40px; height: 38px; overflow-x: auto; overflow-y: hidden;
    padding: 4px 8px; border-radius: 999px;
  }
  html.has-live-tab #addr-capsule .suggest-pop.open .suggest-item {
    width: auto; flex-shrink: 0; padding: 4px 10px; border-radius: 999px;
  }
  html.has-live-tab #addr-capsule .suggest-pop.open .suggest-sub,
  html.has-live-tab #addr-capsule .suggest-pop.open .suggest-foot { display: none; }
  html[data-tab-style="compact"][data-tab-position="bottom"] #addr-capsule .suggest-pop {
    top: auto; bottom: calc(100% + 6px);
  }
  .suggest-item {
    display: flex; align-items: center; gap: 8px; padding: 7px 10px;
    border-radius: 11px; border: 1px solid transparent;
    background: transparent; color: var(--text-primary);
    cursor: pointer; font-size: 12px; width: 100%; text-align: left;
    transition: background 120ms ease, border-color 120ms ease;
  }
  .suggest-item:hover,
  .suggest-item.active {
    background: var(--surface-active);
    border-color: rgba(110, 168, 254, 0.42);
  }
  .suggest-ico { width: 18px; text-align: center; flex-shrink: 0; font-size: 12px; opacity: 0.9; }
  .suggest-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
  .suggest-disp { font-weight: 700; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .suggest-sub { font-size: 10px; color: var(--text-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .suggest-tag {
    font-size: 8.5px; font-weight: 800; letter-spacing: 0.7px; text-transform: uppercase;
    padding: 2px 6px; border-radius: 999px; background: var(--surface-subtle); color: var(--text-muted);
    flex-shrink: 0;
  }
  .suggest-tag.enclave { color: var(--ok); }
  .suggest-del {
    width: 18px; height: 18px; border-radius: 999px; border: none; background: transparent;
    color: var(--text-muted); cursor: pointer; font-size: 12px; flex-shrink: 0;
    display: inline-flex; align-items: center; justify-content: center;
  }
  .suggest-del:hover { background: rgba(248, 113, 113, 0.22); color: var(--danger); }
  .suggest-foot {
    display: flex; justify-content: space-between; align-items: center;
    padding: 4px 10px 3px; font-size: 9.5px; color: var(--text-muted);
    border-top: 1px solid var(--border-subtle); margin-top: 2px;
  }
  .suggest-clear {
    background: transparent; border: none; color: var(--accent); cursor: pointer;
    font-size: 9.5px; font-weight: 700; padding: 2px 4px; border-radius: 6px;
  }
  .suggest-clear:hover { text-decoration: underline; }

  /* ── Reduced Motion & Reduced Transparency Accessibility Fallbacks ── */
  @media (prefers-reduced-motion: reduce) {
    .tl-btn, .icon-btn, .traffic, .live-dot, .tm-drawer, .agent-drawer,
    .bg-aurora i, .addr-capsule::before, .fomoji-lock, .reload-btn {
      animation: none !important; transition: none !important;
    }
    .icon-btn::after, .tl-sheen { display: none !important; }
  }
  @media (prefers-reduced-transparency: reduce) {
    .titlebar, .tab-strip, .compact-bottom-dock, .rail, .popover, .agent-drawer, .tm-drawer,
    .addr-capsule, .ntp-pill, .ntp-search, .dial, .traffic.is-expanded, .icon-btn, .brand {
      -webkit-backdrop-filter: none !important;
      backdrop-filter: none !important;
      background: var(--solid-fallback) !important;
    }
  }
</style>
</head>
<body data-window-id="main-window">
  <!-- Shared SVG gradients for true mathematical squircle (superellipse) Liquid Glass window controls -->
  <svg width="0" height="0" style="position:absolute;overflow:hidden" aria-hidden="true">
    <defs>
      <radialGradient id="grad-tl-close" cx="50%" cy="28%" r="74%">
        <stop offset="0%" stop-color="#ff8a80"/>
        <stop offset="55%" stop-color="#ff5f57"/>
        <stop offset="100%" stop-color="#d63a33"/>
      </radialGradient>
      <radialGradient id="grad-tl-min" cx="50%" cy="28%" r="74%">
        <stop offset="0%" stop-color="#ffe17d"/>
        <stop offset="55%" stop-color="#febc2e"/>
        <stop offset="100%" stop-color="#cf9212"/>
      </radialGradient>
      <radialGradient id="grad-tl-zoom" cx="50%" cy="28%" r="74%">
        <stop offset="0%" stop-color="#6ef082"/>
        <stop offset="55%" stop-color="#28c840"/>
        <stop offset="100%" stop-color="#19962b"/>
      </radialGradient>
      <linearGradient id="grad-tl-gloss" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="rgba(255,255,255,0.72)"/>
        <stop offset="55%" stop-color="rgba(255,255,255,0.16)"/>
        <stop offset="100%" stop-color="rgba(255,255,255,0)"/>
      </linearGradient>
      <linearGradient id="grad-tl-sheen" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0%" stop-color="rgba(255,255,255,0)"/>
        <stop offset="50%" stop-color="rgba(255,255,255,0.78)"/>
        <stop offset="100%" stop-color="rgba(255,255,255,0)"/>
      </linearGradient>
      <clipPath id="squircle-clip" clipPathUnits="objectBoundingBox">
        <path d="M 0.5,0 C 0.86,0 1,0.14 1,0.5 C 1,0.86 0.86,1 0.5,1 C 0.14,1 0,0.86 0,0.5 C 0,0.14 0.14,0 0.5,0 Z"/>
      </clipPath>
    </defs>
  </svg>
  <header class="titlebar" id="titlebar" data-window-id="main-window">
    <div class="traffic" id="tl-cluster" role="group" aria-label="Window controls">
      <button type="button" class="tl-btn tl-close" data-action="close" aria-label="Close window">
        <svg class="tl-squircle" viewBox="0 0 100 100" aria-hidden="true">
          <path class="tl-body" d="M 50,2 C 85,2 98,15 98,50 C 98,85 85,98 50,98 C 15,98 2,85 2,50 C 2,15 15,2 50,2 Z"/>
          <path class="tl-gloss" d="M 50,7 C 79,7 91,17 92,43 C 72,50 28,50 8,43 C 9,17 21,7 50,7 Z"/>
          <rect class="tl-sheen" x="0" y="0" width="52" height="100" clip-path="url(#squircle-clip)"/>
          <path class="tl-inner-rim" d="M 50,6 C 82,6 94,18 94,50 C 94,82 82,94 50,94 C 18,94 6,82 6,50 C 6,18 18,6 50,6 Z"/>
          <path class="tl-rim" d="M 50,2 C 85,2 98,15 98,50 C 98,85 85,98 50,98 C 15,98 2,85 2,50 C 2,15 15,2 50,2 Z"/>
        </svg>
        <span class="tl-glyph">×</span>
      </button>
      <button type="button" class="tl-btn tl-min" data-action="minimize" aria-label="Minimize window">
        <svg class="tl-squircle" viewBox="0 0 100 100" aria-hidden="true">
          <path class="tl-body" d="M 50,2 C 85,2 98,15 98,50 C 98,85 85,98 50,98 C 15,98 2,85 2,50 C 2,15 15,2 50,2 Z"/>
          <path class="tl-gloss" d="M 50,7 C 79,7 91,17 92,43 C 72,50 28,50 8,43 C 9,17 21,7 50,7 Z"/>
          <rect class="tl-sheen" x="0" y="0" width="52" height="100" clip-path="url(#squircle-clip)"/>
          <path class="tl-inner-rim" d="M 50,6 C 82,6 94,18 94,50 C 94,82 82,94 50,94 C 18,94 6,82 6,50 C 6,18 18,6 50,6 Z"/>
          <path class="tl-rim" d="M 50,2 C 85,2 98,15 98,50 C 98,85 85,98 50,98 C 15,98 2,85 2,50 C 2,15 15,2 50,2 Z"/>
        </svg>
        <span class="tl-glyph">−</span>
      </button>
      <button type="button" class="tl-btn tl-zoom" data-action="zoom" aria-label="Zoom window">
        <svg class="tl-squircle" viewBox="0 0 100 100" aria-hidden="true">
          <path class="tl-body" d="M 50,2 C 85,2 98,15 98,50 C 98,85 85,98 50,98 C 15,98 2,85 2,50 C 2,15 15,2 50,2 Z"/>
          <path class="tl-gloss" d="M 50,7 C 79,7 91,17 92,43 C 72,50 28,50 8,43 C 9,17 21,7 50,7 Z"/>
          <rect class="tl-sheen" x="0" y="0" width="52" height="100" clip-path="url(#squircle-clip)"/>
          <path class="tl-inner-rim" d="M 50,6 C 82,6 94,18 94,50 C 94,82 82,94 50,94 C 18,94 6,82 6,50 C 6,18 18,6 50,6 Z"/>
          <path class="tl-rim" d="M 50,2 C 85,2 98,15 98,50 C 98,85 85,98 50,98 C 15,98 2,85 2,50 C 2,15 15,2 50,2 Z"/>
        </svg>
        <span class="tl-glyph">↗</span>
      </button>
    </div>
    <div class="brand" id="drag-handle">
      <img src="/logo.png" alt="CAT">
      <span>CAT</span>
    </div>
    <button type="button" class="icon-btn" title="Back" aria-label="Back" data-cmd="back">◀</button>
    <button type="button" class="icon-btn" title="Forward" aria-label="Forward" data-cmd="forward">▶</button>

    <div class="title-spacer" id="title-spacer"></div>

    <div class="addr-capsule" id="addr-capsule">
      <button type="button" class="adaptive-btn" id="adaptive-btn" title="Adaptive Dark Mode for light sites" aria-label="Toggle Adaptive Dark Mode">◐</button>
      <span id="lock-icon" class="fomoji-lock">⌕</span>
      <input id="addr" class="addr-input" autocomplete="off" placeholder="Search or enter address">
      <button type="button" class="reload-btn" title="Reload" aria-label="Reload" data-cmd="reload">⟳</button>
      <div class="suggest-pop" id="addr-suggest" role="listbox" aria-label="URL and search history suggestions"></div>
    </div>

    <div class="inline-tabs" id="inline-tabs" aria-label="Inline tabs"></div>

    <button type="button" class="icon-btn" id="tabs-btn" title="Appearance &amp; Tabs" aria-label="Appearance and tabs">⊞ Tabs</button>
    <button type="button" class="icon-btn" title="New Tab" aria-label="New tab" data-cmd="new_tab">+</button>
    <button type="button" class="icon-btn" id="agent-btn" title="Agent Workflow Monitor" aria-label="Toggle Agent drawer">Agent</button>
  </header>

  <div class="edge-fade edge-fade-top" aria-hidden="true"></div>
  <div class="edge-fade edge-fade-bottom" aria-hidden="true"></div>

  <nav class="rail" id="rail" aria-label="Vertical tabs">
    <div class="rail-resizer" id="rail-resizer" aria-hidden="true"></div>
  </nav>
  <nav class="tab-strip" id="tab-strip" aria-label="Horizontal tabs"></nav>
  <div class="compact-bottom-dock" id="compact-bottom-dock" aria-label="Compact bottom toolbar"></div>

  <main class="viewport" id="ntp-viewport">
    <div class="bg-aurora" aria-hidden="true"><i class="orb-a"></i><i class="orb-b"></i></div>
    <div class="ntp-wrap">
      <img class="ntp-logo" src="/logo.png" alt="CAT Browser">
      <div class="ntp-title">C A T</div>
      <div class="ntp-sub">B R O W S E R</div>
      <div class="ntp-pill">OS-NATIVE WEBVIEW · ZERO EXTENSIONS · HARDWARE VIDEO · AGENT POOL</div>
      <div class="ntp-search" id="ntp-search-box">
        <span>🔍</span>
        <input id="ntp-search-input" autocomplete="off" placeholder="Search the web or enter URL (e.g. catx.vercel.app, github.com)...">
        <div class="suggest-pop" id="ntp-suggest" role="listbox" aria-label="Search history suggestions"></div>
      </div>
      <div class="grid">
        <button type="button" class="dial" data-nav="https://catx.vercel.app/"><div class="d-ico">⚡</div><div class="d-name">CAT Docs</div><div class="d-desc">Docs &amp; Web Portal</div></button>
        <button type="button" class="dial" data-nav="FOMOJI"><div class="d-ico">🔒</div><div class="d-name">Fomoji Portal</div><div class="d-desc">Auth &amp; Passkeys</div></button>
        <button type="button" class="dial" data-nav="fomoji://cat-manual.html"><div class="d-ico">📖</div><div class="d-name">CAT Manual</div><div class="d-desc">CLI Docs &amp; Guide</div></button>
        <button type="button" class="dial" data-nav="fomoji://settings.html"><div class="d-ico">⚙</div><div class="d-name">Settings</div><div class="d-desc">Browser &amp; System</div></button>
        <button type="button" class="dial" data-cmd="new_tab"><div class="d-ico">○</div><div class="d-name">New Window</div><div class="d-desc">Open Blank Tab</div></button>
      </div>
    </div>
  </main>

  <!-- Inner child window: Safari 27.3 Appearance & Tabs Popover -->
  <section class="popover" id="appearance-popover" data-window-id="appearance-popover" role="dialog" aria-label="Appearance and Tabs">
    <div class="pop-hdr">
      <span>Appearance &amp; Tabs</span>
      <button type="button" class="icon-btn" style="height:22px;min-width:22px;padding:0;" id="popover-close" aria-label="Close appearance popover">✕</button>
    </div>
    <div class="pop-sec">
      <div class="pop-label"><span>Theme</span></div>
      <div class="seg" id="theme-seg">
        <button type="button" data-theme-pref="system">System</button>
        <button type="button" data-theme-pref="light">Light</button>
        <button type="button" data-theme-pref="dark">Dark</button>
      </div>
    </div>
    <div class="pop-sec">
      <div class="pop-label"><span>Glass Clarity</span><span id="tint-readout">22%</span></div>
      <input type="range" min="0" max="100" value="22" class="clarity-slider" id="tint-slider" aria-label="Glass clarity">
    </div>
    <div class="pop-sec">
      <div class="pop-label"><span>Search Engine</span></div>
      <div class="seg" id="search-engine-seg">
        <button type="button" data-search-engine="duckduckgo">DuckDuckGo</button>
        <button type="button" data-search-engine="google">Google</button>
      </div>
    </div>
    <div class="pop-sec">
      <div class="pop-label"><span>Orientation</span></div>
      <div class="seg" id="orient-seg">
        <button type="button" data-orient="horizontal">Horizontal</button>
        <button type="button" data-orient="vertical">Vertical</button>
      </div>
    </div>
    <div class="pop-sec">
      <div class="pop-label"><span>Edge</span></div>
      <div class="seg" id="edge-seg"></div>
    </div>
    <div class="pop-sec" id="hstyle-sec">
      <div class="pop-label"><span>Horizontal Style</span></div>
      <div class="seg" id="hstyle-seg">
        <button type="button" data-hstyle="separate">Separate</button>
        <button type="button" data-hstyle="compact">Compact</button>
      </div>
    </div>
    <label class="check-row">
      <input type="checkbox" id="adaptive-chk">
      <span>Adaptive Dark Mode for light sites</span>
    </label>
  </section>

  <!-- Inner child window: Real-Time Task Manager -->
  <aside class="tm-drawer" id="task-manager" data-window-id="task-manager" aria-label="Real-Time Task Manager">
    <div class="drawer-hdr">
      <span><span class="live-dot" id="tm-live-dot"></span>TASK MANAGER</span>
      <div style="display:flex;gap:4px;">
        <button type="button" class="tm-btn-sm" id="tm-pause-btn">Pause</button>
        <button type="button" class="tm-btn-sm" id="tm-refresh-btn">↻</button>
        <button type="button" class="tm-btn-sm" id="tm-close" aria-label="Close Task Manager">✕</button>
      </div>
    </div>
    <div class="tm-kpis">
      <div class="tm-kpi"><div class="tm-kpi-l">Total RAM</div><div class="tm-kpi-v" id="tm-total-ram">—</div></div>
      <div class="tm-kpi"><div class="tm-kpi-l">Host RAM</div><div class="tm-kpi-v" id="tm-host-ram">—</div></div>
      <div class="tm-kpi"><div class="tm-kpi-l">CPU</div><div class="tm-kpi-v" id="tm-total-cpu">—</div></div>
      <div class="tm-kpi"><div class="tm-kpi-l">Live Views</div><div class="tm-kpi-v" id="tm-live-views">—</div></div>
      <div class="tm-kpi"><div class="tm-kpi-l">Processes</div><div class="tm-kpi-v" id="tm-proc-count">—</div></div>
      <div class="tm-kpi"><div class="tm-kpi-l">Uptime</div><div class="tm-kpi-v" id="tm-uptime">—</div></div>
    </div>
    <div>
      <div class="tm-spark-lbl"><span>System RAM</span><span id="tm-sys-ram-txt">—</span></div>
      <div class="tm-sysbar"><i id="tm-sys-ram-bar"></i></div>
    </div>
    <div class="tm-spark-wrap">
      <div class="tm-spark-lbl"><span>Real-Time RAM (MB)</span><span id="tm-spark-peak">—</span></div>
      <svg id="tm-spark-svg" viewBox="0 0 320 44" style="width:100%;height:44px;display:block;">
        <polyline id="tm-spark-ram" fill="none" stroke="var(--accent)" stroke-width="2" points="0,42 320,42"/>
        <polyline id="tm-spark-cpu" fill="none" stroke="var(--ok)" stroke-width="1.5" stroke-dasharray="3,2" points="0,42 320,42"/>
      </svg>
    </div>
    <div class="seg" id="tm-tab-seg">
      <button type="button" class="active" data-tm-tab="procs">Processes</button>
      <button type="button" data-tm-tab="tabs">Tabs</button>
      <button type="button" data-tm-tab="agents">Agents</button>
    </div>
    <div class="tm-body" id="tm-body"></div>
    <div class="tm-foot">
      <span class="tm-toast" id="tm-toast">Shift+Esc / Ctrl+Shift+Esc · 1s live polling</span>
      <button type="button" class="tm-btn-sm" id="tm-install-app" title="Add CAT Browser to Desktop &amp; Start Menu">＋ Add to Home Screen</button>
      <button type="button" class="tm-btn-sm" id="tm-free-btn">Free Idle RAM</button>
    </div>
  </aside>

  <div class="cat-ctx-menu" id="cat-ctx-menu" role="menu" aria-label="CAT Browser menu">
    <button type="button" class="cat-ctx-item" data-ctx="install_app"><span>📲 Install CAT Browser as App</span><small>Desktop</small></button>
    <button type="button" class="cat-ctx-item" data-ctx="install_app"><span>📌 Add to Home Screen</span><small>Start Menu</small></button>
    <div class="cat-ctx-sep"></div>
    <button type="button" class="cat-ctx-item" data-ctx="new_tab"><span>＋ New Tab</span><small>Ctrl+T</small></button>
    <button type="button" class="cat-ctx-item" data-ctx="open_tm"><span>◉ Task Manager</span><small>Shift+Esc</small></button>
  </div>
  <div class="cat-app-toast" id="cat-app-toast" role="status"></div>

  <!-- Inner child window: Slide-over Agent Drawer -->
  <aside class="agent-drawer" id="agent-drawer" data-window-id="agent-drawer" aria-label="Agent Workflow Monitor">
    <div class="drawer-hdr">
      <span>AGENT WORKFLOW MONITOR</span>
      <button type="button" class="icon-btn" id="agent-close" aria-label="Close Agent drawer">✕</button>
    </div>
    <div class="agent-form">
      <input id="agent-url" placeholder="https://example.com to research">
      <button type="button" class="icon-btn" id="agent-run">Run</button>
    </div>
    <div class="agent-list" id="agent-list"><div style="color:var(--text-muted);font-size:11px;">No background research tasks running.</div></div>
  </aside>

<script>
(function () {
  var root = document.documentElement;
  var body = document.body;
  var LS = {
    theme: "cat.themePref",
    tint: "cat.glassTint",
    style: "cat.tabStyle",
    pos: "cat.tabPosition",
    railW: "cat.railWidth",
    adaptive: "cat.adaptiveDark",
    searchEngine: "cat.searchEngine",
  };
  var mediaDark = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  var isCoarse = window.matchMedia ? window.matchMedia("(pointer: coarse)").matches : false;

  var _rawStyle = localStorage.getItem(LS.style) || "vertical";
  var _rawPos = localStorage.getItem(LS.pos) || "left";
  var _rawEngine = (localStorage.getItem(LS.searchEngine) || "duckduckgo").toLowerCase();
  var _validStyles = { vertical: 1, separate: 1, compact: 1 };
  var _validPos = { left: 1, right: 1, top: 1, bottom: 1 };
  var _validEngines = { duckduckgo: 1, google: 1 };
  var prefs = {
    themePref: localStorage.getItem(LS.theme) || "system",
    glassTint: Math.max(0, Math.min(100, parseInt(localStorage.getItem(LS.tint) || "22", 10) || 22)),
    tabStyle: _validStyles[_rawStyle] ? _rawStyle : "vertical",
    tabPosition: _validPos[_rawPos] ? _rawPos : "left",
    railWidth: Math.max(48, Math.min(280, parseInt(localStorage.getItem(LS.railW) || "220", 10) || 220)),
    adaptiveDark: localStorage.getItem(LS.adaptive) === "1",
    searchEngine: _validEngines[_rawEngine] ? _rawEngine : "duckduckgo",
  };
  var isDrawerPlatform = false;
  var useNativeCtxMenu = false;
  var popoverOpen = false;
  var agentOpen = false;
  var tmOpen = false;
  var tmPaused = false;
  var tmViewTab = "procs";
  var lastTaskSnap = null;
  var currentTabs = [];
  var currentActiveId = "";

  // ── IPC Bridge & Safe Window Actions ──
  function send(payload) {
    try {
      if (window.ipc && window.ipc.postMessage) {
        window.ipc.postMessage(JSON.stringify(payload));
        return true;
      }
    } catch (_) {}
    return false;
  }
  function esc(s) {
    return String(s || "").replace(/[&<>"']/g, function (c) {
      return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];
    });
  }
  function syncLayoutToHost() {
    var railNode = document.getElementById("rail");
    var railExp = !!(railNode && (railNode.classList.contains("is-hovered") || railNode.classList.contains("is-dragging")));
    var railPin = !!(railNode && railNode.classList.contains("is-pinned"));
    send({
      cmd: "layout_sync",
      tab_style: prefs.tabStyle,
      tab_position: prefs.tabPosition,
      rail_w: prefs.railWidth,
      rail_expanded: railExp,
      rail_pinned: railPin,
      popover_open: popoverOpen,
      agent_open: agentOpen,
      tm_open: tmOpen,
      adaptive_dark: prefs.adaptiveDark,
      search_engine: prefs.searchEngine,
    });
  }

  function applySearchEngine() {
    if (!_validEngines[prefs.searchEngine]) prefs.searchEngine = "duckduckgo";
    var label = prefs.searchEngine === "google" ? "Google" : "DuckDuckGo";
    document.querySelectorAll("#search-engine-seg button").forEach(function (b) {
      b.classList.toggle("active", b.getAttribute("data-search-engine") === prefs.searchEngine);
    });
    var ntpInput = document.getElementById("ntp-search-input");
    if (ntpInput) ntpInput.placeholder = "Search with " + label + " or enter URL (e.g. catx.vercel.app, github.com)...";
    var addrInput = document.getElementById("addr");
    if (addrInput) addrInput.placeholder = "Search " + label + " or enter address";
  }

  // ── Theme & Continuous --glass-tint ──
  function resolveTheme(pref) {
    if (pref === "light" || pref === "dark") return pref;
    return (mediaDark && !mediaDark.matches) ? "light" : "dark";
  }
  function applyThemeAndGlass() {
    var resolved = resolveTheme(prefs.themePref);
    root.setAttribute("data-theme", resolved);
    root.style.setProperty("--glass-tint", prefs.glassTint + "%");
    root.style.setProperty("--glass-alpha", (prefs.glassTint / 100).toFixed(3));
    if (prefs.glassTint <= 25) root.classList.add("is-ultra-clear");
    else root.classList.remove("is-ultra-clear");

    document.getElementById("tint-slider").value = String(prefs.glassTint);
    document.getElementById("tint-readout").textContent = prefs.glassTint + "%";
    document.querySelectorAll("#theme-seg button").forEach(function (b) {
      b.classList.toggle("active", b.getAttribute("data-theme-pref") === prefs.themePref);
    });
    document.getElementById("adaptive-chk").checked = prefs.adaptiveDark;
    document.getElementById("adaptive-btn").classList.toggle("active", prefs.adaptiveDark);
    send({cmd: "theme_sync", theme: resolved});
  }
  if (mediaDark && mediaDark.addEventListener) {
    mediaDark.addEventListener("change", function () {
      if (prefs.themePref === "system") applyThemeAndGlass();
    });
  }

  // ── Customizable Tab Layouts & Edge Placement ──
  function applyTabLayout() {
    if (!_validPos[prefs.tabPosition]) prefs.tabPosition = "left";
    if (!_validStyles[prefs.tabStyle]) prefs.tabStyle = "vertical";
    var orient = (prefs.tabPosition === "left" || prefs.tabPosition === "right") ? "vertical" : "horizontal";
    if (orient === "vertical") prefs.tabStyle = "vertical";
    else if (prefs.tabStyle === "vertical") prefs.tabStyle = "separate";

    root.setAttribute("data-tab-style", prefs.tabStyle);
    root.setAttribute("data-tab-position", prefs.tabPosition);
    root.style.setProperty("--rail-expanded-w", prefs.railWidth + "px");
    if (isDrawerPlatform) root.setAttribute("data-layout", "drawer");
    else root.removeAttribute("data-layout");

    // Reparent address capsule + inline tabs cleanly between top titlebar and compact bottom dock
    var titlebar = document.getElementById("titlebar");
    var bottomDock = document.getElementById("compact-bottom-dock");
    var capsule = document.getElementById("addr-capsule");
    var inlineTabs = document.getElementById("inline-tabs");
    var tabsBtn = document.getElementById("tabs-btn");
    if (prefs.tabStyle === "compact" && prefs.tabPosition === "bottom") {
      bottomDock.appendChild(capsule);
      bottomDock.appendChild(inlineTabs);
    } else {
      titlebar.insertBefore(capsule, tabsBtn);
      titlebar.insertBefore(inlineTabs, tabsBtn);
    }

    // Sync popover segmented controls
    document.querySelectorAll("#orient-seg button").forEach(function (b) {
      b.classList.toggle("active", b.getAttribute("data-orient") === orient);
    });
    var edgeSeg = document.getElementById("edge-seg");
    var edges = orient === "vertical" ? [["left","Left"],["right","Right"]] : [["top","Top"],["bottom","Bottom"]];
    edgeSeg.innerHTML = edges.map(function (pair) {
      var act = prefs.tabPosition === pair[0] ? " active" : "";
      return '<button type="button" class="' + act + '" data-edge="' + pair[0] + '">' + pair[1] + '</button>';
    }).join("");
    edgeSeg.querySelectorAll("button").forEach(function (b) {
      b.addEventListener("click", function () {
        prefs.tabPosition = b.getAttribute("data-edge");
        localStorage.setItem(LS.pos, prefs.tabPosition);
        applyTabLayout();
        syncLayoutToHost();
      });
    });
    document.getElementById("hstyle-sec").style.display = orient === "horizontal" ? "flex" : "none";
    document.querySelectorAll("#hstyle-seg button").forEach(function (b) {
      b.classList.toggle("active", b.getAttribute("data-hstyle") === prefs.tabStyle);
    });
  }

  function renderTabs() {
    var rail = document.getElementById("rail");
    var strip = document.getElementById("tab-strip");
    var inlineTabs = document.getElementById("inline-tabs");
    var resizer = document.getElementById("rail-resizer");

    var rhtml = "", shtml = "";
    currentTabs.forEach(function (t) {
      var act = t.id === currentActiveId ? " active" : "";
      var glyph = ((t.title || "C").trim().charAt(0) || "○").toUpperCase();
      var title = esc(t.title || "New Tab");
      var id = esc(t.id);
      rhtml += '<button type="button" class="rail-tab' + act + '" data-tab-id="' + id + '" title="' + title + '">' +
        '<span class="r-fav">' + esc(glyph) + '</span><span class="r-title">' + title + '</span>' +
        '<span class="r-close" data-close-id="' + id + '">×</span></button>';
      shtml += '<button type="button" class="strip-tab' + act + '" data-tab-id="' + id + '">' +
        '<span class="t-label">' + title + '</span><span class="t-close" data-close-id="' + id + '">×</span></button>';
    });
    var pinGlyph = rail.classList.contains("is-pinned") ? "⇤" : "⇥";
    rhtml += '<button type="button" class="rail-add" data-cmd="new_tab" title="New Tab">+</button>';
    rhtml += '<button type="button" class="rail-pin" id="rail-pin" title="Pin/Unpin Vertical Tabs">' + pinGlyph + '</button>';
    rail.innerHTML = rhtml;
    if (resizer) rail.appendChild(resizer);
    var addBtn = '<button type="button" class="icon-btn" style="height:24px;min-width:24px;padding:0 6px;" data-cmd="new_tab">+</button>';
    strip.innerHTML = shtml + addBtn;
    inlineTabs.innerHTML = shtml;
  }

  // ── macOS Key-Window Tracking (activeWindowId, including inner modals/drawers) ──
  var activeWindowId = "main-window";
  function setActiveWindow(winId) {
    activeWindowId = winId;
    var titlebar = document.getElementById("titlebar");
    var isMainKey = (winId === "main-window");
    titlebar.classList.toggle("is-inactive", !isMainKey);
    body.classList.toggle("is-inactive", !isMainKey);
    document.querySelectorAll("[data-window-id]").forEach(function (el) {
      if (el.id === "titlebar" || el === body) return;
      el.classList.toggle("is-inactive", el.getAttribute("data-window-id") !== winId);
    });
  }
  document.addEventListener("pointerdown", function (e) {
    var win = e.target.closest ? e.target.closest("[data-window-id]") : null;
    if (win) setActiveWindow(win.getAttribute("data-window-id"));
    else setActiveWindow("main-window");
  }, true);
  document.addEventListener("focusin", function (e) {
    var win = e.target.closest ? e.target.closest("[data-window-id]") : null;
    if (win) setActiveWindow(win.getAttribute("data-window-id"));
  }, true);
  window.addEventListener("blur", function () { setActiveWindow(null); });
  window.addEventListener("focus", function () {
    if (popoverOpen) setActiveWindow("appearance-popover");
    else if (tmOpen) setActiveWindow("task-manager");
    else if (agentOpen) setActiveWindow("agent-drawer");
    else setActiveWindow("main-window");
  });

  // ── Traffic-Light Controls (Desktop Hover + iPadOS 27 Two-Tap Touch Expansion) ──
  var tlCluster = document.getElementById("tl-cluster");
  var tlTimer = null;
  function collapseTL() {
    tlCluster.classList.remove("is-expanded");
    if (tlTimer) { clearTimeout(tlTimer); tlTimer = null; }
  }
  function expandTL() {
    tlCluster.classList.add("is-expanded");
    if (tlTimer) clearTimeout(tlTimer);
    tlTimer = setTimeout(collapseTL, 3500);
  }
  function runWindowAction(action) {
    if (action === "close") {
      if (!send({cmd: "window_close"})) window.close();
    } else if (action === "minimize") {
      if (!send({cmd: "window_minimize"})) body.classList.toggle("is-minimized-preview");
    } else if (action === "zoom") {
      if (!send({cmd: "window_zoom"})) {
        if (!document.fullscreenElement) document.documentElement.requestFullscreen().catch(function () {});
        else document.exitFullscreen().catch(function () {});
      }
    }
  }
  tlCluster.addEventListener("pointerdown", function (e) { e.stopPropagation(); });
  tlCluster.addEventListener("click", function (e) {
    e.stopPropagation();
    var btn = e.target.closest ? e.target.closest(".tl-btn") : null;
    var touch = isCoarse || (e.pointerType === "touch");
    if (touch) {
      if (!tlCluster.classList.contains("is-expanded")) {
        e.preventDefault();
        expandTL();
        return;
      }
      if (btn) {
        collapseTL();
        runWindowAction(btn.getAttribute("data-action"));
      } else {
        expandTL(); // reset 3.5s timer
      }
      return;
    }
    if (btn) runWindowAction(btn.getAttribute("data-action"));
  });
  document.addEventListener("pointerdown", function (e) {
    if (tlCluster.classList.contains("is-expanded") && !tlCluster.contains(e.target)) {
      collapseTL();
    }
  }, true);

  // ── Title bar dragging (empty space only) & double-click zoom ──
  var titlebarEl = document.getElementById("titlebar");
  titlebarEl.addEventListener("mousedown", function (e) {
    if (e.button !== 0) return;
    if (e.target.closest("button,input,.addr-capsule,.traffic,.inline-tabs")) return;
    send({cmd: "window_drag"});
  });
  titlebarEl.addEventListener("dblclick", function (e) {
    if (e.target.closest("button,input,.addr-capsule,.traffic,.inline-tabs")) return;
    runWindowAction("zoom");
  });

  // ── Vertical rail hover, pin & divider drag (instant lockstep with WebView2 — zero clipping) ──
  var railEl = document.getElementById("rail");
  var railResizer = document.getElementById("rail-resizer");
  var draggingRail = false, dragStartX = 0, dragStartW = prefs.railWidth, lastRailSync = 0, railCollapseTimer = null;
  railEl.addEventListener("mouseenter", function () {
    if (isDrawerPlatform) return;
    if (railCollapseTimer) { clearTimeout(railCollapseTimer); railCollapseTimer = null; }
    if (!railEl.classList.contains("is-hovered")) {
      railEl.classList.add("is-hovered");
      syncLayoutToHost();
    }
  });
  railEl.addEventListener("mouseleave", function () {
    if (draggingRail || railEl.classList.contains("is-pinned")) return;
    if (railCollapseTimer) clearTimeout(railCollapseTimer);
    railCollapseTimer = setTimeout(function () {
      railCollapseTimer = null;
      if (draggingRail || railEl.classList.contains("is-pinned")) return;
      railEl.classList.remove("is-hovered");
      syncLayoutToHost();
    }, 65);
  });
  railEl.addEventListener("click", function (e) {
    var pinBtn = e.target.closest ? e.target.closest("#rail-pin") : null;
    if (!pinBtn) return;
    e.stopPropagation();
    var pinned = railEl.classList.toggle("is-pinned");
    pinBtn.textContent = pinned ? "⇤" : "⇥";
    syncLayoutToHost();
  });
  railResizer.addEventListener("pointerdown", function (e) {
    if (isDrawerPlatform) return;
    draggingRail = true; dragStartX = e.clientX; dragStartW = railEl.getBoundingClientRect().width;
    railEl.classList.add("is-dragging");
    syncLayoutToHost();
    e.preventDefault(); e.stopPropagation();
  });
  window.addEventListener("pointermove", function (e) {
    if (!draggingRail) return;
    var delta = prefs.tabPosition === "left" ? (e.clientX - dragStartX) : (dragStartX - e.clientX);
    var nw = Math.max(48, Math.min(280, Math.round(dragStartW + delta)));
    prefs.railWidth = nw;
    root.style.setProperty("--rail-expanded-w", nw + "px");
    var now = Date.now();
    if (now - lastRailSync >= 40) { lastRailSync = now; syncLayoutToHost(); }
  });
  window.addEventListener("pointerup", function () {
    if (!draggingRail) return;
    draggingRail = false;
    railEl.classList.remove("is-dragging");
    localStorage.setItem(LS.railW, String(prefs.railWidth));
    syncLayoutToHost();
  });

  // ── Delegated UI events ──
  document.addEventListener("click", function (e) {
    var closeSpan = e.target.closest ? e.target.closest("[data-close-id]") : null;
    if (closeSpan) { e.stopPropagation(); send({cmd: "close_tab", id: closeSpan.getAttribute("data-close-id")}); return; }
    var tabBtn = e.target.closest ? e.target.closest("[data-tab-id]") : null;
    if (tabBtn) { send({cmd: "switch_tab", id: tabBtn.getAttribute("data-tab-id")}); return; }
    var navBtn = e.target.closest ? e.target.closest("[data-nav]") : null;
    if (navBtn) { send({cmd: "navigate", url: navBtn.getAttribute("data-nav")}); return; }
    var cmdBtn = e.target.closest ? e.target.closest("[data-cmd]") : null;
    if (cmdBtn) { send({cmd: cmdBtn.getAttribute("data-cmd")}); return; }
  });

  function _focusKeyPanel() {
    if (popoverOpen) setActiveWindow("appearance-popover");
    else if (tmOpen) setActiveWindow("task-manager");
    else if (agentOpen) setActiveWindow("agent-drawer");
    else setActiveWindow("main-window");
  }
  function _syncDrawerBtns() {
    var tmBtn = document.getElementById("tasks-btn");
    if (tmBtn) tmBtn.classList.toggle("active", tmOpen);
    document.getElementById("tabs-btn").classList.toggle("active", popoverOpen);
    document.getElementById("agent-btn").classList.toggle("active", agentOpen);
    document.getElementById("appearance-popover").classList.toggle("open", popoverOpen);
    document.getElementById("agent-drawer").classList.toggle("open", agentOpen);
    document.getElementById("task-manager").classList.toggle("open", tmOpen);
  }
  function setPopoverOpen(open) {
    popoverOpen = Boolean(open);
    if (popoverOpen) { agentOpen = false; tmOpen = false; }
    _syncDrawerBtns();
    _focusKeyPanel();
    syncLayoutToHost();
  }
  function setAgentOpen(open) {
    agentOpen = Boolean(open);
    if (agentOpen) { popoverOpen = false; tmOpen = false; }
    _syncDrawerBtns();
    _focusKeyPanel();
    syncLayoutToHost();
  }
  function setTmOpen(open) {
    tmOpen = Boolean(open);
    if (tmOpen) { popoverOpen = false; agentOpen = false; }
    _syncDrawerBtns();
    _focusKeyPanel();
    syncLayoutToHost();
  }
  var appToastTimer = null;
  window.__catToast = function (msg) {
    var el = document.getElementById("cat-app-toast");
    if (!el || !msg) return;
    el.textContent = String(msg);
    el.classList.add("show");
    if (appToastTimer) clearTimeout(appToastTimer);
    appToastTimer = setTimeout(function () { el.classList.remove("show"); }, 3200);
    var tmToast = document.getElementById("tm-toast");
    if (tmToast) tmToast.textContent = String(msg);
  };
  var ctxMenuEl = document.getElementById("cat-ctx-menu");
  function hideCtxMenu() { if (ctxMenuEl) ctxMenuEl.classList.remove("open"); }
  function showCtxMenu(x, y) {
    if (!ctxMenuEl) return;
    ctxMenuEl.classList.add("open");
    var maxX = Math.max(8, window.innerWidth - 236);
    var maxY = Math.max(8, window.innerHeight - 160);
    ctxMenuEl.style.left = Math.max(8, Math.min(x, maxX)) + "px";
    ctxMenuEl.style.top = Math.max(8, Math.min(y, maxY)) + "px";
  }

  document.getElementById("tabs-btn").addEventListener("click", function (e) {
    e.stopPropagation();
    if (isDrawerPlatform) { root.classList.toggle("drawer-open"); return; }
    setPopoverOpen(!popoverOpen);
  });
  document.getElementById("popover-close").addEventListener("click", function () { setPopoverOpen(false); });
  document.getElementById("tm-close").addEventListener("click", function () { setTmOpen(false); });
  document.getElementById("tm-install-app").addEventListener("click", function () { send({cmd: "install_app"}); });
  document.getElementById("tm-refresh-btn").addEventListener("click", function () { send({cmd: "tm_refresh"}); });
  document.getElementById("tm-pause-btn").addEventListener("click", function () {
    tmPaused = !tmPaused;
    this.textContent = tmPaused ? "Resume" : "Pause";
    document.getElementById("tm-live-dot").classList.toggle("paused", tmPaused);
    send({cmd: "tm_pause", paused: tmPaused});
  });
  document.getElementById("tm-free-btn").addEventListener("click", function () { send({cmd: "tm_free_idle"}); });
  document.querySelectorAll("#tm-tab-seg button").forEach(function (b) {
    b.addEventListener("click", function () {
      tmViewTab = b.getAttribute("data-tm-tab");
      document.querySelectorAll("#tm-tab-seg button").forEach(function (x) {
        x.classList.toggle("active", x === b);
      });
      if (lastTaskSnap) renderTaskManager(lastTaskSnap);
    });
  });
  document.getElementById("tm-body").addEventListener("click", function (e) {
    var endBtn = e.target.closest ? e.target.closest("[data-tm-end]") : null;
    if (endBtn) { send({cmd: "tm_end_process", pid: parseInt(endBtn.getAttribute("data-tm-end"), 10)}); return; }
    var dehydBtn = e.target.closest ? e.target.closest("[data-tm-dehyd]") : null;
    if (dehydBtn) { send({cmd: "tm_dehydrate_tab", id: dehydBtn.getAttribute("data-tm-dehyd")}); return; }
    var swBtn = e.target.closest ? e.target.closest("[data-tm-switch]") : null;
    if (swBtn) { send({cmd: "switch_tab", id: swBtn.getAttribute("data-tm-switch")}); return; }
    var clBtn = e.target.closest ? e.target.closest("[data-tm-close-tab]") : null;
    if (clBtn) { send({cmd: "close_tab", id: clBtn.getAttribute("data-tm-close-tab")}); return; }
    var rmAgent = e.target.closest ? e.target.closest("[data-tm-rm-agent]") : null;
    if (rmAgent) { send({cmd: "tm_cancel_agent", id: rmAgent.getAttribute("data-tm-rm-agent")}); return; }
  });
  document.getElementById("agent-btn").addEventListener("click", function (e) {
    e.stopPropagation();
    setAgentOpen(!agentOpen);
  });
  document.getElementById("agent-close").addEventListener("click", function () { setAgentOpen(false); });
  window.addEventListener("keydown", function (e) {
    if ((e.shiftKey && e.key === "Escape") || (e.ctrlKey && e.shiftKey && e.key === "Escape")) {
      e.preventDefault();
      hideCtxMenu();
      setTmOpen(!tmOpen);
    } else if (e.key === "Escape") {
      hideCtxMenu();
    }
  });
  document.addEventListener("contextmenu", function (e) {
    var hit = e.target.closest && e.target.closest('#ntp-viewport, [data-cmd="new_tab"], #tabs-btn, .rail-add, .rail-tab, .strip-tab, .inline-tabs');
    if (hit) {
      e.preventDefault();
      e.stopPropagation();
      hideCtxMenu();
      var tabEl = e.target.closest("[data-tab-id]");
      var tabId = tabEl ? (tabEl.getAttribute("data-tab-id") || "") : "";
      if (useNativeCtxMenu) {
        send({cmd: "show_ctx_menu", x: Math.round(e.clientX), y: Math.round(e.clientY), tab_id: tabId});
      } else {
        showCtxMenu(e.clientX, e.clientY);
      }
    } else {
      hideCtxMenu();
    }
  }, true);
  document.addEventListener("click", function (e) {
    var item = e.target.closest ? e.target.closest("[data-ctx]") : null;
    if (item) {
      e.stopPropagation();
      var act = item.getAttribute("data-ctx");
      hideCtxMenu();
      if (act === "install_app") send({cmd: "install_app"});
      else if (act === "new_tab") send({cmd: "new_tab"});
      else if (act === "open_tm") setTmOpen(true);
      return;
    }
    if (ctxMenuEl && !ctxMenuEl.contains(e.target)) hideCtxMenu();
  });

  document.querySelectorAll("#theme-seg button").forEach(function (b) {
    b.addEventListener("click", function () {
      prefs.themePref = b.getAttribute("data-theme-pref");
      localStorage.setItem(LS.theme, prefs.themePref);
      applyThemeAndGlass();
    });
  });
  document.getElementById("tint-slider").addEventListener("input", function (e) {
    prefs.glassTint = Math.max(0, Math.min(100, parseInt(e.target.value, 10) || 0));
    localStorage.setItem(LS.tint, String(prefs.glassTint));
    applyThemeAndGlass();
  });
  document.querySelectorAll("#orient-seg button").forEach(function (b) {
    b.addEventListener("click", function () {
      var orient = b.getAttribute("data-orient");
      if (orient === "vertical") {
        prefs.tabPosition = (prefs.tabPosition === "bottom" || prefs.tabPosition === "right") ? "right" : "left";
        prefs.tabStyle = "vertical";
      } else {
        prefs.tabPosition = (prefs.tabPosition === "right" || prefs.tabPosition === "bottom") ? "bottom" : "top";
        prefs.tabStyle = "separate";
      }
      localStorage.setItem(LS.pos, prefs.tabPosition);
      localStorage.setItem(LS.style, prefs.tabStyle);
      applyTabLayout();
      syncLayoutToHost();
    });
  });
  document.querySelectorAll("#hstyle-seg button").forEach(function (b) {
    b.addEventListener("click", function () {
      prefs.tabStyle = b.getAttribute("data-hstyle");
      if (prefs.tabPosition !== "top" && prefs.tabPosition !== "bottom") prefs.tabPosition = "top";
      localStorage.setItem(LS.style, prefs.tabStyle);
      localStorage.setItem(LS.pos, prefs.tabPosition);
      applyTabLayout();
      syncLayoutToHost();
    });
  });

  function toggleAdaptive(val) {
    prefs.adaptiveDark = Boolean(val);
    localStorage.setItem(LS.adaptive, prefs.adaptiveDark ? "1" : "0");
    applyThemeAndGlass();
    send({cmd: "set_adaptive_dark", enabled: prefs.adaptiveDark});
  }
  document.getElementById("adaptive-btn").addEventListener("click", function () { toggleAdaptive(!prefs.adaptiveDark); });
  document.getElementById("adaptive-chk").addEventListener("change", function (e) { toggleAdaptive(e.target.checked); });
  document.querySelectorAll("#search-engine-seg button").forEach(function (b) {
    b.addEventListener("click", function () {
      var eng = b.getAttribute("data-search-engine");
      if (!_validEngines[eng]) return;
      prefs.searchEngine = eng;
      localStorage.setItem(LS.searchEngine, eng);
      applySearchEngine();
      send({cmd: "set_search_engine", engine: eng});
    });
  });

  // ── URL & Search History Autocomplete (both URL bar + New Tab search box) ──
  var _sugState = {
    addr: { items: [], idx: -1, timer: null },
    ntp: { items: [], idx: -1, timer: null },
  };
  function _sugEls(which) {
    return which === "ntp"
      ? { input: document.getElementById("ntp-search-input"), box: document.getElementById("ntp-suggest") }
      : { input: document.getElementById("addr"), box: document.getElementById("addr-suggest") };
  }
  function closeSuggest(which) {
    var box = _sugEls(which).box;
    if (box) box.classList.remove("open");
    _sugState[which].idx = -1;
    if (which === "addr") send({cmd: "suggest_state", open: false});
  }
  function requestSuggest(which, q) {
    var st = _sugState[which];
    if (st.timer) clearTimeout(st.timer);
    st.timer = setTimeout(function () {
      send({cmd: "history_suggest", target: which, q: q || ""});
    }, 60);
  }
  function renderSuggest(which, items, query) {
    var els = _sugEls(which);
    var st = _sugState[which];
    st.items = items || [];
    st.idx = -1;
    if (!st.items.length) {
      els.box.classList.remove("open");
      els.box.innerHTML = "";
      if (which === "addr") send({cmd: "suggest_state", open: false});
      return;
    }
    var hasDeletable = st.items.some(function (it) { return it.deletable; });
    var html = st.items.map(function (it, i) {
      var ico = it.kind === "enclave" ? "🔒" : (it.kind === "search" ? "🔍" : (it.kind === "site" ? "⚡" : "🕘"));
      var tagCls = it.kind === "enclave" ? " enclave" : "";
      var tagTxt = it.kind === "enclave" ? "ENCLAVE" : (it.kind === "search" ? "SEARCH" : (it.kind === "site" ? "QUICK" : (it.visits > 1 ? it.visits + "×" : "URL")));
      var delBtn = it.deletable
        ? '<button type="button" class="suggest-del" data-sug-del="' + esc(it.key) + '" title="Remove from history">×</button>'
        : "";
      return '<div class="suggest-item" role="option" data-sug-idx="' + i + '">' +
        '<span class="suggest-ico">' + ico + '</span>' +
        '<div class="suggest-main"><div class="suggest-disp">' + esc(it.display) + '</div>' +
        '<div class="suggest-sub">' + esc(it.title || "") + '</div></div>' +
        '<span class="suggest-tag' + tagCls + '">' + esc(tagTxt) + '</span>' + delBtn + '</div>';
    }).join("");
    html += '<div class="suggest-foot"><span>↑↓ navigate · Enter open · Esc close</span>' +
      (hasDeletable ? '<button type="button" class="suggest-clear" data-sug-clear="' + which + '">Clear history</button>' : '') +
      '</div>';
    els.box.innerHTML = html;
    els.box.classList.add("open");
    if (which === "addr") send({cmd: "suggest_state", open: true});
  }
  window.__catApplySuggest = function (payload) {
    if (!payload) return;
    renderSuggest(payload.target === "ntp" ? "ntp" : "addr", payload.items || [], payload.query || "");
  };
  function _wireSuggest(which) {
    var els = _sugEls(which);
    els.input.addEventListener("focus", function () {
      var cur = (this.value === "FOMOJI") ? "" : this.value;
      requestSuggest(which, cur);
    });
    els.input.addEventListener("input", function () {
      requestSuggest(which, this.value);
    });
    els.input.addEventListener("keydown", function (e) {
      var st = _sugState[which];
      if (e.key === "ArrowDown" && st.items.length) {
        e.preventDefault();
        st.idx = (st.idx + 1) % st.items.length;
        els.box.querySelectorAll(".suggest-item").forEach(function (el, i) { el.classList.toggle("active", i === st.idx); });
        return;
      }
      if (e.key === "ArrowUp" && st.items.length) {
        e.preventDefault();
        st.idx = (st.idx <= 0 ? st.items.length - 1 : st.idx - 1);
        els.box.querySelectorAll(".suggest-item").forEach(function (el, i) { el.classList.toggle("active", i === st.idx); });
        return;
      }
      if (e.key === "Escape") { closeSuggest(which); return; }
      if (e.key === "Enter") {
        var chosen = (st.idx >= 0 && st.items[st.idx]) ? st.items[st.idx].target : this.value;
        closeSuggest(which);
        send({cmd: "navigate", url: chosen});
        this.blur();
      }
    });
    els.box.addEventListener("mousedown", function (e) {
      e.preventDefault(); // Keep focus cleanly so click handler fires before blur.
      var del = e.target.closest ? e.target.closest("[data-sug-del]") : null;
      if (del) {
        send({cmd: "history_delete", target: which, key: del.getAttribute("data-sug-del"), q: els.input.value});
        return;
      }
      var clr = e.target.closest ? e.target.closest("[data-sug-clear]") : null;
      if (clr) {
        send({cmd: "history_clear", target: which});
        return;
      }
      var row = e.target.closest ? e.target.closest("[data-sug-idx]") : null;
      if (row) {
        var idx = parseInt(row.getAttribute("data-sug-idx"), 10);
        var item = _sugState[which].items[idx];
        if (item) {
          closeSuggest(which);
          send({cmd: "navigate", url: item.target});
          els.input.blur();
        }
      }
    });
    els.input.addEventListener("blur", function () {
      setTimeout(function () { closeSuggest(which); }, 120);
    });
  }
  _wireSuggest("addr");
  _wireSuggest("ntp");
  document.addEventListener("pointerdown", function (e) {
    if (!e.target.closest || !e.target.closest("#addr-capsule")) closeSuggest("addr");
    if (!e.target.closest || !e.target.closest("#ntp-search-box")) closeSuggest("ntp");
  }, true);
  document.getElementById("agent-run").addEventListener("click", function () {
    var el = document.getElementById("agent-url");
    if (el.value.trim()) { send({cmd: "agent_submit", url: el.value.trim()}); el.value = ""; }
  });

  // ── Host State Receivers ──
  window.__catApplyState = function (st) {
    isDrawerPlatform = (st.layout === "drawer");
    useNativeCtxMenu = Boolean(st.native_ctx_menu);
    hideCtxMenu();
    if (st.search_engine && _validEngines[st.search_engine]) {
      prefs.searchEngine = st.search_engine;
      localStorage.setItem(LS.searchEngine, st.search_engine);
      applySearchEngine();
    }
    currentTabs = st.tabs || [];
    currentActiveId = st.active_id || "";
    agentOpen = Boolean(st.agent_open);
    tmOpen = Boolean(st.tm_open);
    document.getElementById("agent-drawer").classList.toggle("open", agentOpen);
    document.getElementById("agent-btn").classList.toggle("active", agentOpen);
    document.getElementById("task-manager").classList.toggle("open", tmOpen);
    var _tb = document.getElementById("tasks-btn");
    if (_tb) _tb.classList.toggle("active", tmOpen);
    var disp = st.active_url_display || "";
    var isFomoji = Boolean(st.is_fomoji || disp === "FOMOJI");
    var addrCap = document.getElementById("addr-capsule");
    var lockIcon = document.getElementById("lock-icon");
    addrCap.classList.toggle("is-fomoji", isFomoji);
    lockIcon.textContent = isFomoji ? "🔒" : (disp.indexOf("https://") === 0 ? "🔒" : "⌕");
    lockIcon.title = isFomoji ? "FOMOJI · CAT Browser Exclusive Enclave" : "";
    document.getElementById("addr").value = isFomoji ? "FOMOJI" : disp;
    var ntp = document.getElementById("ntp-viewport");
    ntp.classList.toggle("hidden", !st.show_ntp);
    root.classList.toggle("has-live-tab", !st.show_ntp);
    renderTabs();
    applyTabLayout();
  };
  function fmtUptime(sec) {
    sec = Math.max(0, sec | 0);
    var m = Math.floor(sec / 60), s = sec % 60;
    var h = Math.floor(m / 60); m = m % 60;
    return h > 0 ? (h + "h " + m + "m") : (m > 0 ? (m + "m " + s + "s") : (s + "s"));
  }
  function renderSpark(id, vals, maxV) {
    var el = document.getElementById(id);
    if (!el || !vals || !vals.length) return;
    var w = 320, h = 40, pad = 2;
    var denom = Math.max(maxV || 1, 1);
    var step = vals.length > 1 ? w / (vals.length - 1) : w;
    var pts = vals.map(function (v, i) {
      var x = (i * step).toFixed(1);
      var y = (pad + h - Math.min(1, Math.max(0, v / denom)) * h).toFixed(1);
      return x + "," + y;
    }).join(" ");
    el.setAttribute("points", pts);
  }
  function renderTaskManager(snap) {
    lastTaskSnap = snap;
    document.getElementById("tm-total-ram").textContent = (snap.total_rss_mb || 0).toFixed(1) + " MB";
    document.getElementById("tm-host-ram").textContent = (snap.host_rss_mb || 0).toFixed(1) + " MB";
    document.getElementById("tm-total-cpu").textContent = (snap.total_cpu_percent || 0).toFixed(1) + "%";
    document.getElementById("tm-live-views").textContent = (snap.live_view_count || 0) + " / " + (snap.max_live_views || 2);
    document.getElementById("tm-proc-count").textContent = String(snap.process_count || 0);
    document.getElementById("tm-uptime").textContent = fmtUptime(snap.uptime_s || 0);
    var sr = snap.system_ram || {};
    document.getElementById("tm-sys-ram-txt").textContent = (sr.used_gb || 0) + " / " + (sr.total_gb || 0) + " GB (" + (sr.percent || 0) + "%)";
    document.getElementById("tm-sys-ram-bar").style.width = Math.min(100, sr.percent || 0) + "%";
    var hist = snap.history_ram || [0];
    var peak = Math.max.apply(null, hist.concat([100]));
    document.getElementById("tm-spark-peak").textContent = "Peak " + peak.toFixed(0) + " MB";
    renderSpark("tm-spark-ram", hist, peak * 1.15);
    renderSpark("tm-spark-cpu", snap.history_cpu || [0], 100);
    if (snap.toast) document.getElementById("tm-toast").textContent = snap.toast;

    var bodyEl = document.getElementById("tm-body");
    if (tmViewTab === "procs") {
      var procs = snap.processes || [];
      bodyEl.innerHTML = procs.map(function (p) {
        var actBtn = p.terminable
          ? '<button type="button" class="tm-btn-sm danger" data-tm-end="' + p.pid + '">End</button>'
          : '<span class="tm-pill live">Host</span>';
        return '<div class="tm-row">' +
          '<div><div class="tm-row-title">' + esc(p.role) + ' <span class="tm-row-sub">#' + p.pid + '</span></div>' +
          '<div class="tm-row-sub">RSS ' + p.rss_mb.toFixed(1) + ' MB · USS ' + (p.uss_mb || 0).toFixed(1) + ' MB · CPU ' + p.cpu_percent.toFixed(1) + '% · ' + (p.threads || 0) + ' thr</div></div>' +
          '<div>' + actBtn + '</div></div>';
      }).join("") || '<div class="tm-row-sub">No processes reported.</div>';
    } else if (tmViewTab === "tabs") {
      var tabs = snap.tabs || [];
      bodyEl.innerHTML = tabs.map(function (t) {
        var cls = t.active ? "live" : (t.live ? "warm" : "");
        var btns = '<button type="button" class="tm-btn-sm" data-tm-switch="' + esc(t.id) + '">Go</button> ';
        if (t.live && !t.active) btns += '<button type="button" class="tm-btn-sm" data-tm-dehyd="' + esc(t.id) + '">Dehydrate</button> ';
        btns += '<button type="button" class="tm-btn-sm danger" data-tm-close-tab="' + esc(t.id) + '">×</button>';
        return '<div class="tm-row">' +
          '<div><div class="tm-row-title">' + esc(t.title) + '</div>' +
          '<div class="tm-row-sub">' + esc(t.host) + ' · <span class="tm-pill ' + cls + '">' + esc(t.status) + '</span></div></div>' +
          '<div style="display:flex;gap:3px;">' + btns + '</div></div>';
      }).join("") || '<div class="tm-row-sub">No tabs open.</div>';
    } else {
      var agents = snap.agents || [];
      bodyEl.innerHTML = agents.map(function (a) {
        return '<div class="tm-row">' +
          '<div><div class="tm-row-title">' + esc(a.id) + ' · ' + esc(a.domain || "local") + '</div>' +
          '<div class="tm-row-sub">' + esc(a.stage) + ' · ' + (a.elapsed_ms || 0) + ' ms</div></div>' +
          '<button type="button" class="tm-btn-sm danger" data-tm-rm-agent="' + esc(a.id) + '">Remove</button></div>';
      }).join("") || '<div class="tm-row-sub">No background agents active.</div>';
    }
  }
  window.__catApplyTasks = renderTaskManager;
  window.__catApplyAgents = function (payload) {
    var list = document.getElementById("agent-list");
    var agents = (payload && payload.agents) || [];
    if (!agents.length) {
      list.innerHTML = '<div style="color:var(--text-muted);font-size:11px;">No background research tasks running.</div>';
      return;
    }
    list.innerHTML = agents.map(function (a) {
      var steps = (a.steps || []).slice(-6).map(esc).join("<br>");
      return '<div class="agent-card">' +
        '<div class="a-top"><span>' + esc(a.id) + ' · ' + esc(a.auth_domain || "local") + '</span><span class="a-stage">' + esc(a.stage) + ' (' + (a.elapsed_ms || 0) + 'ms)</span></div>' +
        '<div class="a-url">' + esc(a.url) + '</div>' +
        '<div class="a-steps">' + steps + '</div>' +
        (a.url && a.stage !== "blocked" ? '<div class="a-actions"><button type="button" class="icon-btn" style="height:22px;font-size:10px;" data-nav="' + esc(a.url) + '">Open in Tab</button></div>' : '') +
      '</div>';
    }).join("");
  };

  // Animate reload button spin and illuminate scrollbars while scrolling
  document.querySelectorAll(".reload-btn").forEach(function (rb) {
    rb.addEventListener("click", function () {
      rb.classList.remove("is-spinning");
      void rb.offsetWidth;
      rb.classList.add("is-spinning");
    });
  });
  var _scrollTimers = new WeakMap();
  document.addEventListener("scroll", function (e) {
    var el = e.target;
    if (!el || !el.classList) return;
    el.classList.add("is-scrolling");
    var prev = _scrollTimers.get(el);
    if (prev) clearTimeout(prev);
    _scrollTimers.set(el, setTimeout(function () {
      el.classList.remove("is-scrolling");
    }, 700));
  }, true);

  applyThemeAndGlass();
  applySearchEngine();
  applyTabLayout();
  renderTabs();
  function bootShell() {
    syncLayoutToHost();
    send({cmd: "shell_ready"});
    setTimeout(function () {
      if (!currentTabs.length) send({cmd: "shell_ready"});
    }, 250);
  }
  if (document.readyState === "loading") {
    window.addEventListener("DOMContentLoaded", bootShell, { once: true });
  } else {
    bootShell();
  }
})();
</script>
</body>
</html>
"""


def make_cat_protocol_handler(
    *,
    bundle_loader=None,
) -> Callable[[str, str, List[Tuple[str, str]], bytes, Callable[[int, List[Tuple[str, str]], bytes], None]], None]:
    """Return wryview `custom_protocols['cat']` handler serving local UI assets with zero TCP ports.

    When an encrypted signed bundle exists under `browser_gui/dist/` (or
    `CAT_REQUIRE_SIGNED_BUNDLE=1`), verifies the Ed25519 manifest signature
    against the pinned public key before serving any asset and decrypts strictly
    in RAM with a strict CSP header (no `unsafe-eval`).
    """
    import os
    from .bundle_loader import STRICT_BUNDLE_CSP, VerifiedBundleLoader

    wallpaper_path = PKG_DIR / "cat_browser_wallpaper.png"
    logo_path = PKG_DIR / "cat_browser.png"
    icon_path = PKG_DIR / "cat_browser.ico"
    static_root = (PKG_DIR / "web" / "static").resolve()
    dist_dir = Path(__file__).resolve().parent / "dist"

    loader = bundle_loader
    if loader is None and ((dist_dir / "manifest.json").is_file() or os.environ.get("CAT_REQUIRE_SIGNED_BUNDLE") == "1"):
        # Fail-closed: raises BundleIntegrityError on any missing/tampered file or signature
        loader = VerifiedBundleLoader(dist_dir)

    def _with_csp(headers_list: List[Tuple[str, str]]) -> List[Tuple[str, str]]:
        return list(headers_list) + [
            ("Content-Security-Policy", STRICT_BUNDLE_CSP),
            ("X-Content-Type-Options", "nosniff"),
            ("X-Frame-Options", "DENY"),
        ]

    def _handle(method: str, uri: str, headers, body, respond) -> None:
        if not is_url_allowed(uri):
            respond(403, _with_csp([("Content-Type", "text/plain; charset=utf-8")]), b"Blocked by CAT security policy")
            return
        parsed = urllib.parse.urlsplit(uri)
        path = urllib.parse.unquote(parsed.path or "/").lstrip("/")
        if not path or path in ("shell.html", "newtab.html", "index.html"):
            key = "newtab.html" if path == "newtab.html" else "shell.html"
            if loader is not None and loader.has_asset(key):
                raw, ctype = loader.get_asset(key)
                respond(200, _with_csp([("Content-Type", f"{ctype}; charset=utf-8"), ("Cache-Control", "no-store")]), raw)
                return
            respond(200, _with_csp([("Content-Type", "text/html; charset=utf-8"), ("Cache-Control", "no-store")]), SHELL_HTML.encode("utf-8"))
            return
        if loader is not None and loader.has_asset(path):
            raw, ctype = loader.get_asset(path)
            if ctype.startswith("text/") or ctype == "application/javascript":
                ctype = f"{ctype}; charset=utf-8"
            respond(200, _with_csp([("Content-Type", ctype), ("Cache-Control", "no-store")]), raw)
            return
        if path in ERROR_PAGE_MAP:
            respond(200, _with_csp([("Content-Type", "text/html; charset=utf-8"), ("Cache-Control", "no-store")]), ERROR_PAGE_MAP[path].encode("utf-8"))
            return
        if path == "wallpaper.png" and wallpaper_path.is_file():
            respond(200, _with_csp([("Content-Type", "image/png"), ("Cache-Control", "public, max-age=86400")]), wallpaper_path.read_bytes())
            return
        if path == "logo.png" and logo_path.is_file():
            respond(200, _with_csp([("Content-Type", "image/png"), ("Cache-Control", "public, max-age=86400")]), logo_path.read_bytes())
            return
        if path == "favicon.ico" and icon_path.is_file():
            respond(200, _with_csp([("Content-Type", "image/x-icon"), ("Cache-Control", "public, max-age=86400")]), icon_path.read_bytes())
            return

        if static_root.is_dir():
            cand = (static_root / path).resolve()
            try:
                cand.relative_to(static_root)
            except ValueError:
                respond(403, _with_csp([("Content-Type", "text/plain")]), b"Forbidden")
                return
            if cand.is_file():
                ctype, _ = mimetypes.guess_type(str(cand))
                respond(200, _with_csp([("Content-Type", ctype or "application/octet-stream")]), cand.read_bytes())
                return

        respond(404, _with_csp([("Content-Type", "text/plain; charset=utf-8")]), b"Not Found")

    return _handle
