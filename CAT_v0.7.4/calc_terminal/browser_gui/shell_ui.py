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

from .security_guard import is_url_allowed

PKG_DIR = Path(__file__).resolve().parent.parent
LEFT_RAIL_WIDTH = 48
TOP_STRIP_HEIGHT = 36
TITLE_BAR_HEIGHT = 44
COMPACT_BOTTOM_HEIGHT = 46
AGENT_DRAWER_WIDTH = 340
POPOVER_DOCK_WIDTH = 286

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
    --compact-bottom-h: 46px;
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
  }

  * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }
  html, body {
    width: 100%; height: 100%; overflow: hidden;
    background: var(--canvas-bg); color: var(--text-primary);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }
  body.is-minimized-preview .viewport,
  body.is-minimized-preview .tab-strip,
  body.is-minimized-preview .rail { opacity: 0.25; pointer-events: none; }

  button:focus-visible,
  input:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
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

  /* ── Squircle Outlined Traffic-Light Controls (Far Left) ── */
  .traffic {
    display: inline-flex; align-items: center; gap: 8px;
    position: relative; z-index: 80;
    transform-origin: left center;
    overflow: visible;
    padding: 2px 2px;
    border-radius: 10px;
    touch-action: manipulation;
    flex-shrink: 0;
    transition: transform 150ms cubic-bezier(.2,.8,.2,1), gap 150ms ease,
                padding 150ms ease, background 150ms ease, box-shadow 150ms ease,
                border-color 150ms ease;
    border: 1px solid transparent;
  }
  .tl-btn {
    width: 14px; height: 14px;
    border-radius: 4.5px;
    border: var(--tl-outline);
    box-shadow: var(--tl-inner-ring);
    cursor: pointer;
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 9px; font-weight: 800; line-height: 1;
    color: rgba(25, 16, 12, 0.85);
    padding: 0;
    transition: transform 140ms ease, border-radius 140ms ease,
                background 140ms ease, border-color 140ms ease;
  }
  @supports (corner-shape: squircle) {
    .tl-btn { corner-shape: squircle; }
  }
  .tl-glyph { opacity: 0; transition: opacity 130ms ease; pointer-events: none; }
  .tl-close { background: #ff5f57; }
  .tl-min { background: #febc2e; }
  .tl-zoom { background: #28c840; }

  /* macOS non-key / inactive window state */
  .is-inactive .tl-btn {
    background: var(--tl-inactive-fill);
    border-color: var(--tl-inactive-outline);
    box-shadow: none;
  }

  /* Hover-to-wake restores full active colors immediately on inactive windows */
  .is-inactive .traffic:hover .tl-close,
  .is-inactive .traffic.is-expanded .tl-close { background: #ff5f57; border: var(--tl-outline); box-shadow: var(--tl-inner-ring); }
  .is-inactive .traffic:hover .tl-min,
  .is-inactive .traffic.is-expanded .tl-min { background: #febc2e; border: var(--tl-outline); box-shadow: var(--tl-inner-ring); }
  .is-inactive .traffic:hover .tl-zoom,
  .is-inactive .traffic.is-expanded .tl-zoom { background: #28c840; border: var(--tl-outline); box-shadow: var(--tl-inner-ring); }

  /* Desktop / fine pointer hover */
  @media (hover: hover) and (pointer: fine) {
    .traffic:hover {
      transform: scale(1.15);
      gap: 10px;
    }
    .traffic:hover .tl-btn { border-radius: 6px; }
    .traffic:hover .tl-glyph { opacity: 1; }
  }

  /* Touch / coarse pointer iPadOS 27 two-tap expansion */
  @media (pointer: coarse) {
    .traffic.is-expanded {
      transform: scale(1.35);
      gap: 12px;
      padding: 6px 10px;
      border-radius: 10px;
      background: var(--tl-pill-bg);
      border: var(--tl-pill-border);
      box-shadow: var(--tl-pill-shadow);
      -webkit-backdrop-filter: blur(12px);
      backdrop-filter: blur(12px);
      z-index: 120;
    }
    .traffic.is-expanded .tl-btn { border-radius: 6px; }
    .traffic.is-expanded .tl-glyph { opacity: 1; }
  }

  .brand {
    display: inline-flex; align-items: center; gap: 6px; padding: 0 4px;
    flex-shrink: 0; pointer-events: none;
  }
  .brand img { width: 20px; height: 20px; border-radius: 5px; }
  .brand span { font-size: 11px; font-weight: 800; letter-spacing: 1.2px; color: var(--accent); }

  .icon-btn {
    height: 26px; min-width: 26px; padding: 0 8px;
    background: var(--surface-subtle); color: var(--text-primary);
    border: var(--capsule-border); border-radius: 7px;
    font-size: 12px; font-weight: 600; cursor: pointer;
    display: inline-flex; align-items: center; justify-content: center; gap: 4px;
    white-space: nowrap; flex-shrink: 0;
  }
  .icon-btn:hover { background: var(--capsule-bg-hover); }
  .icon-btn.active { background: rgba(110, 168, 254, 0.24); border-color: var(--accent); }
  html[data-theme="light"] .icon-btn.active { background: rgba(37, 99, 235, 0.14); }

  .title-spacer { flex: 1; display: none; min-width: 8px; }
  html[data-tab-style="compact"][data-tab-position="bottom"] .title-spacer { display: block; }

  /* ── Floating Liquid Glass Address Capsule + Adaptive Dark Toggle ── */
  .addr-capsule {
    flex: 1; min-width: 110px; height: 28px;
    display: flex; align-items: center; gap: 6px; padding: 0 8px;
    background: var(--capsule-bg);
    border: var(--capsule-border);
    box-shadow: var(--capsule-highlight);
    border-radius: 14px;
    -webkit-backdrop-filter: blur(14px);
    backdrop-filter: blur(14px);
  }
  .addr-capsule:focus-within {
    border-color: var(--accent);
    background: var(--capsule-bg-hover);
  }
  .adaptive-btn {
    width: 20px; height: 20px; border-radius: 50%;
    border: none; background: transparent; color: var(--text-muted);
    cursor: pointer; font-size: 12px; font-weight: 700; flex-shrink: 0;
    display: inline-flex; align-items: center; justify-content: center;
  }
  .adaptive-btn:hover { background: var(--surface-subtle); color: var(--text-primary); }
  .adaptive-btn.active { background: rgba(110, 168, 254, 0.24); color: var(--accent); }
  .addr-input {
    flex: 1; min-width: 40px; height: 100%; border: none; outline: none;
    background: transparent; color: var(--text-primary); font-size: 12px; user-select: text;
  }
  .addr-input::placeholder { color: var(--text-muted); }
  .reload-btn {
    width: 20px; height: 20px; border: none; background: transparent;
    color: var(--text-muted); cursor: pointer; font-size: 13px; border-radius: 5px; flex-shrink: 0;
  }
  .reload-btn:hover { background: var(--surface-subtle); color: var(--text-primary); }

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
    border-radius: 9px; background: var(--surface-subtle); color: var(--text-muted);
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

  /* ── Vertical Tab Rail (Left or Right, 48px collapsed -> 280px hover/drag) ── */
  .rail {
    position: fixed; top: var(--title-h); bottom: 0; width: var(--rail-w);
    left: 0; right: auto;
    background: rgba(var(--glass-rgb), var(--glass-alpha));
    -webkit-backdrop-filter: blur(18px) saturate(150%);
    backdrop-filter: blur(18px) saturate(150%);
    display: none; flex-direction: column; align-items: stretch; gap: 5px; padding: 8px 6px;
    overflow-y: auto; overflow-x: hidden; z-index: 45;
    transition: width 150ms cubic-bezier(.2,.8,.2,1);
  }
  html[data-tab-position="left"] .rail { display: flex; left: 0; right: auto; border-right: 1px solid var(--border-subtle); }
  html[data-tab-position="right"] .rail { display: flex; right: 0; left: auto; border-left: 1px solid var(--border-subtle); }
  .rail.is-hovered,
  .rail.is-dragging { width: var(--rail-expanded-w); }
  .rail-resizer {
    position: absolute; top: 0; bottom: 0; width: 6px; cursor: ew-resize; z-index: 5;
  }
  html[data-tab-position="left"] .rail-resizer { right: 0; }
  html[data-tab-position="right"] .rail-resizer { left: 0; }

  .rail-tab {
    height: 34px; border-radius: 8px; padding: 0 7px;
    background: transparent; color: var(--text-muted);
    border: 1px solid transparent; cursor: pointer;
    display: flex; align-items: center; gap: 9px; overflow: hidden; white-space: nowrap;
    font-size: 12px; font-weight: 600; flex-shrink: 0;
  }
  .rail-tab:hover { background: var(--surface-subtle); color: var(--text-primary); }
  .rail-tab.active { background: var(--surface-active); border-color: var(--accent); color: var(--text-primary); }
  .rail-tab .r-fav { width: 20px; text-align: center; flex-shrink: 0; font-size: 13px; }
  .rail-tab .r-title { flex: 1; text-align: left; overflow: hidden; text-overflow: ellipsis; opacity: 0; transition: opacity 120ms ease; }
  .rail-tab .r-close { opacity: 0; font-size: 12px; padding: 0 3px; flex-shrink: 0; transition: opacity 120ms ease; }
  .rail.is-hovered .rail-tab .r-title,
  .rail.is-dragging .rail-tab .r-title,
  .rail.is-hovered .rail-tab .r-close,
  .rail.is-dragging .rail-tab .r-close { opacity: 1; }
  .rail-tab .r-close:hover { color: #ff5f57; }
  .rail-add {
    height: 30px; border-radius: 8px; background: var(--surface-subtle); color: var(--text-primary);
    border: var(--capsule-border); cursor: pointer; font-size: 16px; font-weight: 700; flex-shrink: 0;
  }

  /* Android slide-over drawer mode */
  html[data-layout="drawer"] .rail {
    display: flex; left: 0; right: auto; width: 240px;
    transform: translateX(-100%); transition: transform 180ms ease;
    border-right: 1px solid var(--border-subtle);
  }
  html[data-layout="drawer"].drawer-open .rail { transform: translateX(0); }

  /* ── Preserved Gold-Wave New Tab Viewport ── */
  .viewport {
    position: fixed;
    top: var(--title-h); bottom: 0; left: 0; right: 0;
    background: #0b0e14 url("/wallpaper.png") center/cover no-repeat;
    display: flex; align-items: center; justify-content: center; padding: 24px;
    overflow-y: auto; z-index: 10;
  }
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

  .ntp-wrap { max-width: 680px; width: 100%; text-align: center; margin: auto; }
  .ntp-logo { width: 64px; height: 64px; border-radius: 16px; margin-bottom: 10px; }
  .ntp-title { font-size: 46px; font-weight: 900; letter-spacing: 8px; color: var(--accent); line-height: 1.05; }
  .ntp-sub { font-size: 13px; font-weight: 600; letter-spacing: 3px; color: var(--text-muted); margin-top: 4px; }
  .ntp-pill {
    display: inline-block; margin-top: 12px; padding: 5px 14px; border-radius: 999px;
    font-size: 10px; font-weight: 700; color: var(--gold);
    background: var(--capsule-bg); border: 1px solid rgba(245, 192, 99, 0.35);
    -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px);
  }
  .ntp-search {
    margin: 20px auto 18px; max-width: 620px; height: 42px;
    display: flex; align-items: center; gap: 10px; padding: 0 16px;
    background: var(--capsule-bg); border: var(--capsule-border);
    box-shadow: var(--capsule-highlight); border-radius: 21px;
    -webkit-backdrop-filter: blur(14px); backdrop-filter: blur(14px);
  }
  .ntp-search:focus-within { border-color: var(--accent); }
  .ntp-search input { flex: 1; background: transparent; border: none; outline: none; color: var(--text-primary); font-size: 13px; user-select: text; }
  .grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
  .dial {
    background: rgba(var(--glass-rgb), 0.72); border: var(--capsule-border);
    box-shadow: var(--capsule-highlight); border-radius: 12px;
    padding: 14px 12px; text-align: left; cursor: pointer; color: var(--text-primary);
    -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px);
    transition: transform 0.15s ease, border-color 0.15s ease;
  }
  .dial:hover { transform: translateY(-2px); border-color: var(--accent); }
  .dial .d-ico { font-size: 16px; margin-bottom: 6px; }
  .dial .d-name { font-size: 13px; font-weight: 700; }
  .dial .d-desc { font-size: 11px; color: var(--text-muted); margin-top: 2px; }

  /* ── Inner Child Window: Appearance & Tabs Popover ── */
  .popover {
    position: fixed; top: calc(var(--title-h) + 6px); right: 10px; width: var(--popover-w);
    background: var(--popover-bg); border: var(--tl-pill-border);
    box-shadow: var(--tl-pill-shadow); border-radius: 14px;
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
    border-radius: 10px; padding: 10px; font-size: 11px; user-select: text;
  }
  .agent-card .a-top { display: flex; justify-content: space-between; gap: 6px; font-weight: 700; margin-bottom: 4px; }
  .agent-card .a-stage { color: var(--gold); text-transform: uppercase; font-size: 10px; }
  .agent-card .a-url { color: var(--text-muted); word-break: break-all; margin-bottom: 4px; }
  .agent-card .a-steps { color: var(--text-muted); font-family: ui-monospace, Consolas, monospace; font-size: 10px; max-height: 92px; overflow-y: auto; }
  .agent-card .a-actions { margin-top: 6px; display: flex; gap: 6px; }

  /* ── Reduced Transparency Accessibility Fallback ── */
  @media (prefers-reduced-transparency: reduce) {
    .titlebar, .tab-strip, .compact-bottom-dock, .rail, .popover, .agent-drawer,
    .addr-capsule, .ntp-pill, .ntp-search, .dial, .traffic.is-expanded {
      -webkit-backdrop-filter: none !important;
      backdrop-filter: none !important;
      background: var(--solid-fallback) !important;
    }
  }
</style>
</head>
<body data-window-id="main-window">
  <header class="titlebar" id="titlebar" data-window-id="main-window">
    <div class="traffic" id="tl-cluster" role="group" aria-label="Window controls">
      <button type="button" class="tl-btn tl-close" data-action="close" aria-label="Close window"><span class="tl-glyph">×</span></button>
      <button type="button" class="tl-btn tl-min" data-action="minimize" aria-label="Minimize window"><span class="tl-glyph">−</span></button>
      <button type="button" class="tl-btn tl-zoom" data-action="zoom" aria-label="Zoom window"><span class="tl-glyph">↗</span></button>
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
      <span id="lock-icon" style="color:var(--text-muted);font-size:12px;flex-shrink:0;">⌕</span>
      <input id="addr" class="addr-input" placeholder="Search or enter address">
      <button type="button" class="reload-btn" title="Reload" aria-label="Reload" data-cmd="reload">⟳</button>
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
    <div class="ntp-wrap">
      <img class="ntp-logo" src="/logo.png" alt="CAT Browser">
      <div class="ntp-title">C A T</div>
      <div class="ntp-sub">B R O W S E R</div>
      <div class="ntp-pill">OS-NATIVE WEBVIEW · ZERO EXTENSIONS · HARDWARE VIDEO · AGENT POOL</div>
      <div class="ntp-search">
        <span>🔍</span>
        <input id="ntp-search-input" placeholder="Search the web or enter URL (e.g. catx.vercel.app, github.com)...">
      </div>
      <div class="grid">
        <button type="button" class="dial" data-nav="https://catx.vercel.app/"><div class="d-ico">⚡</div><div class="d-name">CAT Docs</div><div class="d-desc">Docs &amp; Web Portal</div></button>
        <button type="button" class="dial" data-nav="http://localhost:3000/home.html?cat=1"><div class="d-ico">🔒</div><div class="d-name">Fomoji Portal</div><div class="d-desc">Auth &amp; Passkeys</div></button>
        <button type="button" class="dial" data-nav="http://localhost:3000/cat-manual.html"><div class="d-ico">📖</div><div class="d-name">CAT Manual</div><div class="d-desc">CLI Docs &amp; Guide</div></button>
        <button type="button" class="dial" data-nav="http://localhost:8765/viewer.html"><div class="d-ico">📄</div><div class="d-name">Media Viewer</div><div class="d-desc">Images, PDFs &amp; Docs</div></button>
        <button type="button" class="dial" data-nav="http://localhost:3000/settings.html"><div class="d-ico">⚙</div><div class="d-name">Settings</div><div class="d-desc">Browser &amp; System</div></button>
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
  };
  var mediaDark = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  var isCoarse = window.matchMedia ? window.matchMedia("(pointer: coarse)").matches : false;

  var prefs = {
    themePref: localStorage.getItem(LS.theme) || "system",
    glassTint: Math.max(0, Math.min(100, parseInt(localStorage.getItem(LS.tint) || "22", 10) || 22)),
    tabStyle: localStorage.getItem(LS.style) || "vertical",
    tabPosition: localStorage.getItem(LS.pos) || "left",
    railWidth: Math.max(48, Math.min(280, parseInt(localStorage.getItem(LS.railW) || "220", 10) || 220)),
    adaptiveDark: localStorage.getItem(LS.adaptive) === "1",
  };
  var isDrawerPlatform = false;
  var popoverOpen = false;
  var agentOpen = false;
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
    send({
      cmd: "layout_sync",
      tab_style: prefs.tabStyle,
      tab_position: prefs.tabPosition,
      rail_w: prefs.railWidth,
      popover_open: popoverOpen,
      agent_open: agentOpen,
      adaptive_dark: prefs.adaptiveDark,
    });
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
  }
  if (mediaDark && mediaDark.addEventListener) {
    mediaDark.addEventListener("change", function () {
      if (prefs.themePref === "system") applyThemeAndGlass();
    });
  }

  // ── Customizable Tab Layouts & Edge Placement ──
  function applyTabLayout() {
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
    rhtml += '<button type="button" class="rail-add" data-cmd="new_tab" title="New Tab">+</button>';
    rail.innerHTML = rhtml;
    rail.appendChild(resizer);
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

  // ── Vertical rail hover & divider drag (48px <-> 280px) ──
  var railEl = document.getElementById("rail");
  var railResizer = document.getElementById("rail-resizer");
  var draggingRail = false, dragStartX = 0, dragStartW = prefs.railWidth;
  railEl.addEventListener("mouseenter", function () { if (!isDrawerPlatform) railEl.classList.add("is-hovered"); });
  railEl.addEventListener("mouseleave", function () { if (!draggingRail) railEl.classList.remove("is-hovered"); });
  railResizer.addEventListener("pointerdown", function (e) {
    if (isDrawerPlatform) return;
    draggingRail = true; dragStartX = e.clientX; dragStartW = railEl.getBoundingClientRect().width;
    railEl.classList.add("is-dragging");
    e.preventDefault(); e.stopPropagation();
  });
  window.addEventListener("pointermove", function (e) {
    if (!draggingRail) return;
    var delta = prefs.tabPosition === "left" ? (e.clientX - dragStartX) : (dragStartX - e.clientX);
    var nw = Math.max(48, Math.min(280, Math.round(dragStartW + delta)));
    prefs.railWidth = nw;
    root.style.setProperty("--rail-expanded-w", nw + "px");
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

  function setPopoverOpen(open) {
    popoverOpen = Boolean(open);
    document.getElementById("appearance-popover").classList.toggle("open", popoverOpen);
    document.getElementById("tabs-btn").classList.toggle("active", popoverOpen);
    setActiveWindow(popoverOpen ? "appearance-popover" : (agentOpen ? "agent-drawer" : "main-window"));
    syncLayoutToHost();
  }
  function setAgentOpen(open) {
    agentOpen = Boolean(open);
    document.getElementById("agent-drawer").classList.toggle("open", agentOpen);
    document.getElementById("agent-btn").classList.toggle("active", agentOpen);
    setActiveWindow(agentOpen ? "agent-drawer" : (popoverOpen ? "appearance-popover" : "main-window"));
    syncLayoutToHost();
  }

  document.getElementById("tabs-btn").addEventListener("click", function (e) {
    e.stopPropagation();
    if (isDrawerPlatform) { root.classList.toggle("drawer-open"); return; }
    setPopoverOpen(!popoverOpen);
  });
  document.getElementById("popover-close").addEventListener("click", function () { setPopoverOpen(false); });
  document.getElementById("agent-btn").addEventListener("click", function (e) {
    e.stopPropagation();
    setAgentOpen(!agentOpen);
  });
  document.getElementById("agent-close").addEventListener("click", function () { setAgentOpen(false); });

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

  document.getElementById("addr").addEventListener("keydown", function (e) {
    if (e.key === "Enter") { send({cmd: "navigate", url: this.value}); this.blur(); }
  });
  document.getElementById("ntp-search-input").addEventListener("keydown", function (e) {
    if (e.key === "Enter") send({cmd: "navigate", url: this.value});
  });
  document.getElementById("agent-run").addEventListener("click", function () {
    var el = document.getElementById("agent-url");
    if (el.value.trim()) { send({cmd: "agent_submit", url: el.value.trim()}); el.value = ""; }
  });

  // ── Host State Receivers ──
  window.__catApplyState = function (st) {
    isDrawerPlatform = (st.layout === "drawer");
    currentTabs = st.tabs || [];
    currentActiveId = st.active_id || "";
    agentOpen = Boolean(st.agent_open);
    document.getElementById("agent-drawer").classList.toggle("open", agentOpen);
    document.getElementById("agent-btn").classList.toggle("active", agentOpen);
    document.getElementById("addr").value = st.active_url_display || "";
    var ntp = document.getElementById("ntp-viewport");
    ntp.classList.toggle("hidden", !st.show_ntp);
    renderTabs();
    applyTabLayout();
  };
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

  applyThemeAndGlass();
  applyTabLayout();
  window.addEventListener("DOMContentLoaded", function () {
    syncLayoutToHost();
    send({cmd: "shell_ready"});
  });
})();
</script>
</body>
</html>
"""


def make_cat_protocol_handler() -> Callable[[str, str, List[Tuple[str, str]], bytes, Callable[[int, List[Tuple[str, str]], bytes], None]], None]:
    """Return wryview `custom_protocols['cat']` handler serving local UI assets with zero TCP ports."""
    wallpaper_path = PKG_DIR / "cat_browser_wallpaper.png"
    logo_path = PKG_DIR / "cat_browser.png"
    icon_path = PKG_DIR / "cat_browser.ico"
    static_root = (PKG_DIR / "web" / "static").resolve()

    def _handle(method: str, uri: str, headers, body, respond) -> None:
        if not is_url_allowed(uri):
            respond(403, [("Content-Type", "text/plain; charset=utf-8")], b"Blocked by CAT security policy")
            return
        parsed = urllib.parse.urlsplit(uri)
        path = urllib.parse.unquote(parsed.path or "/").lstrip("/")
        if not path or path in ("shell.html", "newtab.html", "index.html"):
            respond(200, [("Content-Type", "text/html; charset=utf-8"), ("Cache-Control", "no-store")], SHELL_HTML.encode("utf-8"))
            return
        if path == "wallpaper.png" and wallpaper_path.is_file():
            respond(200, [("Content-Type", "image/png"), ("Cache-Control", "public, max-age=86400")], wallpaper_path.read_bytes())
            return
        if path == "logo.png" and logo_path.is_file():
            respond(200, [("Content-Type", "image/png"), ("Cache-Control", "public, max-age=86400")], logo_path.read_bytes())
            return
        if path == "favicon.ico" and icon_path.is_file():
            respond(200, [("Content-Type", "image/x-icon"), ("Cache-Control", "public, max-age=86400")], icon_path.read_bytes())
            return

        if static_root.is_dir():
            cand = (static_root / path).resolve()
            try:
                cand.relative_to(static_root)
            except ValueError:
                respond(403, [("Content-Type", "text/plain")], b"Forbidden")
                return
            if cand.is_file():
                ctype, _ = mimetypes.guess_type(str(cand))
                respond(200, [("Content-Type", ctype or "application/octet-stream")], cand.read_bytes())
                return

        respond(404, [("Content-Type", "text/plain; charset=utf-8")], b"Not Found")

    return _handle
