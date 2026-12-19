from pathlib import Path
import re

raw = Path("scratch/prev_0e642ee_index.html").read_bytes()
text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="replace")
lines = text.splitlines()

# 1. Extract --sp-pose, --sp-expr, --sp-logo to calc_terminal/web/hub_src/mascot_vars.txt
sp_lines = [l.strip() for l in lines[55:65] if any(k in l for k in ("--sp-pose:", "--sp-expr:", "--sp-logo:"))]
# Actually save sprite vars in a cacheable CSS file too: calc_terminal/web/static/hub/catx-sprites.css
sprite_css = ":root{\n  " + "\n  ".join(sp_lines) + "\n}\n"
Path("calc_terminal/web/static/hub/catx-sprites.css").write_text(sprite_css, encoding="utf-8", newline="\n")
print(f"Wrote catx-sprites.css ({len(sp_lines)} sprites, {len(sprite_css):,} bytes)")

# 2. Extract all 27 --cur-* cursor defs verbatim
cur_defs = [l.strip() for l in lines[85:125] if "--cur-" in l]
cursor_css = f"""/* CATX v1.0.0 — Restored 27-State Kawaii Cat Sticker Sheet Cursors (Zero-Jitter Palm-Aligned) */
:root {{
  {chr(10).join("  " + d for d in cur_defs)}
}}

@media (pointer: fine) {{
  html, body, main, section, div, p, span, h1, h2, h3, h4, ul, li, header, footer, article, nav {{
    cursor: var(--cur-auto);
  }}
  a, button, [role="button"], select, label, summary,
  .cx-tab, .cx-btn, .cx-pill, .cx-chip, .cx-card, .cx-arch-node, .cx-sr-item,
  .cx-modal-tab, .cx-copy-btn, .cx-dock-btn, .cx-ctx-btn, .cx-fw-btn,
  .bios-tab, .bios-item, .ascii-btn, .eb, .key, .egg {{
    cursor: var(--cur-hover) !important;
  }}
  html[data-cur-burst="click"], html[data-cur-burst="click"] *,
  a:active, button:active, [role="button"]:active, .cx-btn:active, .cx-dock-btn:active, .eb:active {{
    cursor: var(--cur-click) !important;
  }}
  html[data-cur-burst="dblclick"], html[data-cur-burst="dblclick"] * {{
    cursor: var(--cur-dblclick) !important;
  }}
  .mascot-hero, .mascot-hero *, .mascot-perch, .mascot-perch *, #nav-cat, #nav-cat *,
  .cx-mascot-dock, .cx-mascot-dock *, .eb, .vault-mascot-card, .vault-mascot-card * {{
    cursor: var(--cur-fav) !important;
  }}
  a[href^="http"], a[target="_blank"] {{
    cursor: var(--cur-link) !important;
  }}
  .cx-copy-btn, [data-copy], [data-copy-sha] {{
    cursor: var(--cur-copy) !important;
  }}
  input[type="text"], input[type="search"], input:not([type]), textarea, [contenteditable="true"], .cx-term-in, .fw-term-in {{
    cursor: var(--cur-text) !important;
  }}
  .fw-head, .cx-sc-thumb-wrap, #sc-cat {{
    cursor: var(--cur-grab) !important;
  }}
  .fw.is-dragging, .fw.is-dragging *, #sc-rail.dragging, #sc-rail.dragging * {{
    cursor: var(--cur-grabbing) !important;
  }}
  .fw-rz-e, .fw-rz-w {{ cursor: var(--cur-resize-h) !important; }}
  .fw-rz-s, .fw-rz-n {{ cursor: var(--cur-resize-v) !important; }}
  .fw-rz-se, .fw-rz-nw, .fw-rz-sw, .fw-rz-ne {{ cursor: var(--cur-resize-diag) !important; }}
  button:disabled, [aria-disabled="true"], .disabled {{
    cursor: var(--cur-not-allowed) !important;
  }}
  .cx-pin-btn {{ cursor: var(--cur-pin) !important; }}
  .cx-help, [title]:hover {{ cursor: var(--cur-hover) !important; }}
  pre, code {{ cursor: var(--cur-select); }}
  img.cx-zoomable {{ cursor: var(--cur-zoom-in) !important; }}
  body.cur-loading, body.cur-loading * {{ cursor: var(--cur-wait) !important; }}
}}

/* Toggle off custom cursor cleanly if user chooses Native Cursor in OS menu */
html[data-native-cursor="1"] *, html[data-native-cursor="1"] {{
  cursor: auto !important;
}}
html[data-native-cursor="1"] a, html[data-native-cursor="1"] button {{
  cursor: pointer !important;
}}
html[data-native-cursor="1"] input, html[data-native-cursor="1"] textarea {{
  cursor: text !important;
}}

/* Hide Native Page Scrollbar — Dynamic Animated CAT Emoji Scrollbar (#sc-rail) replaces it! */
html, body {{
  scrollbar-width: none !important;
  -ms-overflow-style: none !important;
}}
html::-webkit-scrollbar, body::-webkit-scrollbar {{
  display: none !important;
  width: 0 !important;
  height: 0 !important;
}}

/* Custom Animated Retro Scrollbars inside Modals, Sidebars, Code Boxes, Terminals & Floating Windows */
.cx-modal-body, .cx-sidebar, .cx-preview-stage, .cx-term-out, .fw-body, .cx-code pre, .bios-left, .bios-right, .codex-list {{
  scrollbar-width: thin;
  scrollbar-color: var(--accent) transparent;
}}
.cx-modal-body::-webkit-scrollbar, .cx-sidebar::-webkit-scrollbar, .cx-preview-stage::-webkit-scrollbar,
.cx-term-out::-webkit-scrollbar, .fw-body::-webkit-scrollbar, .cx-code pre::-webkit-scrollbar,
.bios-left::-webkit-scrollbar, .bios-right::-webkit-scrollbar, .codex-list::-webkit-scrollbar {{
  width: 8px;
  height: 8px;
}}
.cx-modal-body::-webkit-scrollbar-track, .cx-sidebar::-webkit-scrollbar-track, .cx-preview-stage::-webkit-scrollbar-track,
.cx-term-out::-webkit-scrollbar-track, .fw-body::-webkit-scrollbar-track, .cx-code pre::-webkit-scrollbar-track,
.bios-left::-webkit-scrollbar-track, .bios-right::-webkit-scrollbar-track, .codex-list::-webkit-scrollbar-track {{
  background: color-mix(in srgb, var(--bg-elev) 70%, transparent);
  border-radius: 99px;
}}
.cx-modal-body::-webkit-scrollbar-thumb, .cx-sidebar::-webkit-scrollbar-thumb, .cx-preview-stage::-webkit-scrollbar-thumb,
.cx-term-out::-webkit-scrollbar-thumb, .fw-body::-webkit-scrollbar-thumb, .cx-code pre::-webkit-scrollbar-thumb,
.bios-left::-webkit-scrollbar-thumb, .bios-right::-webkit-scrollbar-thumb, .codex-list::-webkit-scrollbar-thumb {{
  background: linear-gradient(180deg, var(--accent), var(--accent-2));
  border-radius: 99px;
  border: 2px solid transparent;
  background-clip: content-box;
  transition: filter .15s;
}}
.cx-modal-body::-webkit-scrollbar-thumb:hover, .fw-body::-webkit-scrollbar-thumb:hover, .cx-sidebar::-webkit-scrollbar-thumb:hover {{
  filter: brightness(1.2);
}}
"""
Path("calc_terminal/web/static/hub/catx-cursors.css").write_text(cursor_css, encoding="utf-8", newline="\n")
print(f"Wrote catx-cursors.css ({len(cur_defs)} cursor states, {len(cursor_css):,} bytes)")

# 3. Print exact octant mascot frame math from prev_0e642ee_index.html
print("\n=== MASCOT TRACKING JS (3687..3806) ===")
for i in range(3687, 3785):
    print(f"{i}: {lines[i-1]}")

print("\n=== CHASE / EXPR / SCROLL EMOJI LOGIC (6060..6095) ===")
for i in range(6060, 6095):
    print(f"{i}: {lines[i-1]}")
