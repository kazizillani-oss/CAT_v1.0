---
name: ui-ux-pro-max
display_name: "UI/UX Pro Max Design System"
version: "2.0.0"
author: "Next Level Builder"
github_username: "@nextlevelbuilder"
repository: "https://github.com/nextlevelbuilder/ui-ux-pro-max-skill"
license: "MIT"
category: "design"
description: "Production-grade micro-interactions, responsive fluid grids, accessible color palettes, and component hierarchy. Highly credited to @nextlevelbuilder."
tags: ["ui", "ux", "design-system", "accessibility", "styling", "nextlevelbuilder"]
permissions: ["read_files", "write_files"]
compatibility: ">=0.9.0"
---

# UI/UX Pro Max Design System

## Overview
Highly credited to Next Level Builder (@nextlevelbuilder) — https://github.com/nextlevelbuilder/ui-ux-pro-max-skill.
Guides the creation of world-class user interfaces: tactile 3D affordances, fluid micro-interactions, WCAG AAA accessibility, and coherent spatial rhythm.

## Design System Tokens
1. **Spatial Scale & Rhythm**:
   - Enforce an 4px/8px base grid system for all padding, margins, and gaps.
   - Fluid typography scales based on viewport clamp calculations.
2. **Color Science & Contrast**:
   - Surface hierarchy: Base Canvas -> Surface Elevated -> Surface Overlay -> Surface Highlight.
   - Minimum 4.5:1 contrast ratio for all text elements (WCAG AA) and 7:1 for critical controls (WCAG AAA).
## Tactile Feedback & Depth
- Subtle elevated surfaces and crisp 1px borders; reserve tall-bevel highlights for primary interactive actions.
- Smooth 80–120ms transitions on hover/active/focus states, disabled under `prefers-reduced-motion: reduce`.
- Minimum `44px` mobile tap targets (`min-height: 44px`).

## UI/UX Anti-Patterns to Avoid
- Never ship bulky multi-row button bars or wasted vertical chrome inside compact panels (use crisp 1-row themed pills/tabs).
- Never paint jarring high-contrast alternating stripe backgrounds behind content (use subtle smooth gradients or solid layered surfaces).
- Never put solid opaque rectangular backgrounds behind icons, logos, or transparent pixel/SVG sprites.
- Never clip bottom status/hint rows or overflow horizontally on `375px` mobile viewports.
- Never use raw low-contrast text colors (verify `>=4.5:1` normal, `>=3.0:1` large via `verify_website`).

## Recommended CAT Co-Work Workflow
1. Call `design_tokens` to generate WCAG-AA-verified CSS variables, fluid `clamp()` typography, and 4/8px spacing tokens.
2. Build responsive semantic HTML/UI with clear empty/loading/error states and visible `:focus-visible` outlines.
3. Call `verify_website` and fix every reported contrast, tap-target, heading-hierarchy, SEO, JS error, or overflow issue before finishing.

## Attribution
- Creator: Next Level Builder (@nextlevelbuilder)
- Upstream: https://github.com/nextlevelbuilder/ui-ux-pro-max-skill
- License: MIT
