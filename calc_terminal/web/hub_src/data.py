"""Verified repository metadata, file inventory with SHA-256 checksums, release archive,
museum exhibits, and FAQ items for CATX v1.0.0."""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Dict, List

SITE_BASE = "https://catx.vercel.app"
REPO_URL = "https://github.com/kazizillani-oss/CAT_v1.0"
RAW_MAIN = "https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main"
RELEASE_V10_DL = f"{REPO_URL}/releases/download/v1.0"
PYPI_URL = "https://pypi.org/project/cct-cli/"
VSCODE_URL = "https://marketplace.visualstudio.com/items?itemName=KaziZillani.cat-cli"

PRIMARY_NAV = [
    ("Home", "/", "home"),
    ("Docs", "/docs/", "docs"),
    ("Articles", "/articles/", "articles"),
    ("Files", "/files/", "files"),
    ("Releases", "/releases/", "releases"),
    ("Museum", "/museum/", "museum"),
    ("About", "/about/", "about"),
    ("Arcade", "/arcade/", "arcade"),
]

VERIFIED_METRICS = [
    ("40", "Symbolic Formulas", "solver.FORMULA_LIBRARY (12 physical constants, 5 derivations)"),
    ("206+", "AI Providers", "207 entries in aicore.py · 206 in model catalog · offline Ollama"),
    ("61", "CLI Color Themes", "Handcrafted 24-bit ANSI & Textual themes + Day light mode"),
    ("40", "Bundled Skills", "16 attributed upstream ecosystems + 24 CAT-native skills"),
    ("6", "Specialized Kitties", "Qala · Sage · Mira · Aria · Dex · Nova (22 AgentSpecs)"),
    ("6", "MCP Presets", "SQLite · PostgreSQL · Filesystem · Git · Brave · Context Stream"),
]

KITTIES_DATA = [
    ("Qala", "notebook", "/mode notebook", "Equations, SymPy solver, Gaussian reaction balancer, RK4 kinetics & Bloch sphere workflows."),
    ("Sage", "research", "/mode research", "Web lookup, API inspection, documentation reading, and cited technical synthesis."),
    ("Mira", "plan", "/mode plan", "Read-only architecture reviews, roadmap planning, and dependency inspection without modifying files."),
    ("Aria", "build", "/mode build", "Default implementation mode: feature authoring, refactoring, syntax edits, and automated test runs."),
    ("Dex", "debugger", "/mode debugger", "Root-cause triage, traceback analysis, permission-checked test reruns, and targeted bug fixes."),
    ("Nova", "agent", "/mode agent", "Multi-step autonomous tool execution, delegation across built-in AgentSpecs, and verification."),
]

CLI_COMMANDS_DATA = [
    ("cat / catx / cct", "Launch the interactive CAT terminal in the active current working directory (CWD).", "Interactive"),
    ("cat <project_path>", "Launch CAT targeting an explicit workspace directory instead of current CWD.", "Interactive"),
    ("cat --version / -v", "Print the installed CAT CLI version (1.0.0) and exit without modifying state.", "Read-Only"),
    ("cat --help / -h", "Display CLI usage banner, options, and subcommands.", "Read-Only"),
    ("cat --doctor", "Run non-destructive health checks across Python, CWD workspace, tools, and providers.", "Diagnostic"),
    ("cat --debug", "Display platform, Python executable, active CWD, and automation safety contract.", "Read-Only"),
    ("cat --reset", "Restore terminal escape state (mouse tracking, alternate buffer) via terminal_host.", "Safe Utility"),
    ("cat curl <url>", "Built-in HTTP/REST client supporting GET/POST/PUT/DELETE/PATCH, -H, -d, --json, -o.", "GET: Read-Only / Write: Mutating"),
    ("cat brew <cmd>", "Cross-platform package bridge mapping brew commands across Homebrew, winget, scoop, choco, apt.", "doctor/search: Read-Only"),
    ("cat sudo <cmd>", "Cross-platform privilege elevation (--status and -v read-only checks; execution elevated).", "--status: Read-Only"),
    ("cat update --check", "Read-only release check against official GitHub Releases API.", "Read-Only"),
    ("cat update / rollback / repair", "State-changing self-modify ops disabled in public builds to avoid silent mutations.", "State-Changing (Disabled)"),
    ("cat git status", "Inspect local Git branch, origin remote URL, HEAD commit, and working tree status.", "Read-Only"),
    ("cat web / mascot", "Launch the local CAT Web documentation server / interactive mascot view.", "Local Server"),
]

# Authentic files present in the CAT_v1.0 repository & GitHub v1.0 Release
_CURATED_FILES_SPEC = [
    {
        "src": "CAT-Setup.exe",
        "category": "Installers & Packages",
        "version": "v1.0.0",
        "description": "Official native Windows installer executable shipped on GitHub Release v1.0. Installs to %LOCALAPPDATA%\\Programs\\CAT without admin rights.",
        "download_url": f"{RELEASE_V10_DL}/CAT-Setup.exe",
        "preview": False,
    },
    {
        "src": "install.ps1",
        "category": "Installers & Packages",
        "version": "v1.0.0",
        "description": "PowerShell one-line installer for Windows with automatic pip SSL repair and PATH configuration.",
        "download_url": f"{RAW_MAIN}/install.ps1",
        "preview": True,
    },
    {
        "src": "install.sh",
        "category": "Installers & Packages",
        "version": "v1.0.0",
        "description": "POSIX installer script for macOS and Linux supporting user-local (~/.local/bin) and sudo installs.",
        "download_url": f"{RAW_MAIN}/install.sh",
        "preview": True,
    },
    {
        "src": "packages/cat-cli/cat-cli-0.9.0.tgz",
        "category": "Installers & Packages",
        "version": "0.9.0",
        "description": "Minimal Node.js / npm @cat/cli thin wrapper tarball (~4 KB) decoupling public launcher from core runtime.",
        "download_url": f"{RAW_MAIN}/packages/cat-cli/cat-cli-0.9.0.tgz",
        "preview": False,
    },
    {
        "src": "packaging/paru/PKGBUILD",
        "category": "Installers & Packages",
        "version": "v1.0.0",
        "description": "Arch Linux / AUR PKGBUILD packaging definition for paru and makepkg.",
        "download_url": f"{RAW_MAIN}/packaging/paru/PKGBUILD",
        "preview": True,
    },
    {
        "src": "cat-cli-0.7.9.vsix",
        "category": "VS Code Extension",
        "version": "0.7.9 (archive)",
        "description": "Tracked VS Code extension VSIX archive package for offline sideloading (`code --install-extension`).",
        "download_url": f"{RAW_MAIN}/cat-cli-0.7.9.vsix",
        "preview": False,
    },
    {
        "src": "cat-cli/package.json",
        "category": "VS Code Extension",
        "version": "1.0.0",
        "description": "VS Code extension manifest for `KaziZillani.cat-cli` (v1.0.0), activation commands, and metadata.",
        "download_url": f"{RAW_MAIN}/cat-cli/package.json",
        "preview": True,
    },
    {
        "src": "assets/release/screens/home.png",
        "category": "Screenshots",
        "version": "v1.0.0",
        "description": "Official CAT v1.0.0 home workspace screenshot showing Explorer tree, Aria Build mode, and Ask Every Time permission pill.",
        "download_url": f"{RAW_MAIN}/assets/release/screens/home.png",
        "preview": True,
    },
    {
        "src": "assets/release/screens/commands.png",
        "category": "Screenshots",
        "version": "v1.0.0",
        "description": "CAT v1.0.0 slash command palette screenshot highlighting /calculator, /solve, /formulas, /derive, and /bloch.",
        "download_url": f"{RAW_MAIN}/assets/release/screens/commands.png",
        "preview": True,
    },
    {
        "src": "assets/release/screens/modes-tour.gif",
        "category": "Screenshots",
        "version": "v1.0.0",
        "description": "Animated GIF tour switching across CAT's six specialized modes and Kitties in real time.",
        "download_url": f"{RAW_MAIN}/assets/release/screens/modes-tour.gif",
        "preview": True,
        "external_preview": True,
    },
    {
        "src": "assets/readme/screenshot.png",
        "category": "Screenshots",
        "version": "v1.0.0",
        "description": "CAT CLI v1.0.0 running on local Ollama deepseek-r1:latest with PAWS card in Windows Terminal.",
        "download_url": f"{RAW_MAIN}/assets/readme/screenshot.png",
        "preview": True,
    },
    {
        "src": "assets/readme/screenshot-3d.webp",
        "category": "Screenshots",
        "version": "v1.0.0",
        "description": "High-resolution 3D-framed showcase render of CAT CLI v1.0.0 home screen.",
        "download_url": f"{RAW_MAIN}/assets/readme/screenshot-3d.webp",
        "preview": True,
        "external_preview": True,
    },
    {
        "src": "assets/readme/hero.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Primary CAT — Coding Agent Terminal vector SVG hero artwork.",
        "download_url": f"{RAW_MAIN}/assets/readme/hero.svg",
        "preview": True,
    },
    {
        "src": "assets/release/hero-v2.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Final Release v1.0.0 (13 Dec 2026) commemorative SVG hero artwork.",
        "download_url": f"{RAW_MAIN}/assets/release/hero-v2.svg",
        "preview": True,
    },
    {
        "src": "assets/release/themes.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Vector showcase card featuring CAT CLI's 61 handcrafted terminal palettes.",
        "download_url": f"{RAW_MAIN}/assets/release/themes.svg",
        "preview": True,
    },
    {
        "src": "assets/release/journey.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Release timeline SVG illustrating milestones from v0.5.8 Kero Edition through v1.0.0 Final.",
        "download_url": f"{RAW_MAIN}/assets/release/journey.svg",
        "preview": True,
    },
    {
        "src": "assets/release/install-terminal.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Animated SVG terminal preview demonstrating install and startup sequence.",
        "download_url": f"{RAW_MAIN}/assets/release/install-terminal.svg",
        "preview": True,
    },
    {
        "src": "badge-mini.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Lightweight compact CAT SVG badge for markdown READMEs and dashboards.",
        "download_url": f"{RAW_MAIN}/badge-mini.svg",
        "preview": True,
    },
    {
        "src": "public/icons/icon.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Square CAT CLI icon SVG used across web manifest and desktop launchers.",
        "download_url": f"{RAW_MAIN}/public/icons/icon.svg",
        "preview": True,
    },
    {
        "src": "assets/release/agents/aria.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Agent card SVG for Aria (Build Mode · /mode build).",
        "download_url": f"{RAW_MAIN}/assets/release/agents/aria.svg",
        "preview": True,
    },
    {
        "src": "assets/release/agents/qala.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Agent card SVG for Qala (Notebook & Scientific Computing Mode).",
        "download_url": f"{RAW_MAIN}/assets/release/agents/qala.svg",
        "preview": True,
    },
    {
        "src": "assets/release/agents/sage.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Agent card SVG for Sage (Research Mode · /mode research).",
        "download_url": f"{RAW_MAIN}/assets/release/agents/sage.svg",
        "preview": True,
    },
    {
        "src": "assets/release/agents/mira.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Agent card SVG for Mira (Plan Mode · /mode plan).",
        "download_url": f"{RAW_MAIN}/assets/release/agents/mira.svg",
        "preview": True,
    },
    {
        "src": "assets/release/agents/dex.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Agent card SVG for Dex (Debugger Mode · /mode debugger).",
        "download_url": f"{RAW_MAIN}/assets/release/agents/dex.svg",
        "preview": True,
    },
    {
        "src": "assets/release/agents/nova.svg",
        "category": "Logos & Badges",
        "version": "v1.0.0",
        "description": "Agent card SVG for Nova (Autonomous Agent Mode · /mode agent).",
        "download_url": f"{RAW_MAIN}/assets/release/agents/nova.svg",
        "preview": True,
    },
    {
        "src": "simulations/bloch_sphere.png",
        "category": "Diagrams & Science",
        "version": "v0.6.13+",
        "description": "Single-qubit Bloch sphere render with Born-rule measurement probabilities from calc_terminal/sim3d.py & scires.py.",
        "download_url": f"{RAW_MAIN}/simulations/bloch_sphere.png",
        "preview": True,
    },
    {
        "src": "graphs/bonding_furan.png",
        "category": "Diagrams & Science",
        "version": "v0.6.x+",
        "description": "Furan stylized Electron Localization Function (ELF) bonding density plot generated by CAT's graph engine.",
        "download_url": f"{RAW_MAIN}/graphs/bonding_furan.png",
        "preview": True,
    },
    {
        "src": "cat_project_graph.html",
        "category": "Diagrams & Science",
        "version": "v1.0.0",
        "description": "Interactive HTML project architecture graph mapping CAT modules and dependencies.",
        "download_url": f"{RAW_MAIN}/cat_project_graph.html",
        "preview": True,
    },
    {
        "src": "README.md",
        "category": "Docs & Changelogs",
        "version": "v1.0.0",
        "description": "Main repository documentation covering installation, SSL repair, commands, tools, security, and license.",
        "download_url": f"{RAW_MAIN}/README.md",
        "preview": True,
    },
    {
        "src": "ATTRIBUTIONS.md",
        "category": "Docs & Changelogs",
        "version": "v1.0.0",
        "description": "Third-party acknowledgements for all 16 bundled upstream skill ecosystems and 24 CAT-native skills.",
        "download_url": f"{RAW_MAIN}/ATTRIBUTIONS.md",
        "preview": True,
    },
    {
        "src": "LICENSE",
        "category": "Docs & Changelogs",
        "version": "v1.0.0",
        "description": "MIT License text (Copyright 2026 Kazi Zillani).",
        "download_url": f"{RAW_MAIN}/LICENSE",
        "preview": True,
    },
    {
        "src": "CAT_v0.7.4/ARCHITECTURE_REVIEW_v0.7.4.md",
        "category": "Docs & Changelogs",
        "version": "v0.7.4",
        "description": "Candid engineering architecture audit reviewing dual AI layers, god-classes, and safety mechanisms.",
        "download_url": f"{RAW_MAIN}/CAT_v0.7.4/ARCHITECTURE_REVIEW_v0.7.4.md",
        "preview": True,
    },
    {
        "src": "CAT_v0.7.4/DESIGN_multi_agent_collaboration.md",
        "category": "Docs & Changelogs",
        "version": "v0.7.2",
        "description": "Design memo comparing sequential agent handoff vs parallel multi-agent workspace locking.",
        "download_url": f"{RAW_MAIN}/CAT_v0.7.4/DESIGN_multi_agent_collaboration.md",
        "preview": True,
    },
    {
        "src": "CAT_v0.7.4/CHANGELOG_v0.5.8.md",
        "category": "Docs & Changelogs",
        "version": "v0.5.8",
        "description": "Kero Edition changelog detailing Gaussian stoichiometry, RK4 kinetics, AST scanner, setrlimit, and Textual TUI.",
        "download_url": f"{RAW_MAIN}/CAT_v0.7.4/CHANGELOG_v0.5.8.md",
        "preview": True,
    },
    {
        "src": "CAT_v0.7.4/CHANGELOG_v0.7.9.md",
        "category": "Docs & Changelogs",
        "version": "v0.7.9",
        "description": "CCT-to-CAT rebrand changelog detailing OSC-0 title owner, goodbye wrap-proof renderer, and split layout.",
        "download_url": f"{RAW_MAIN}/CAT_v0.7.4/CHANGELOG_v0.7.9.md",
        "preview": True,
    },
    {
        "src": "CAT_v0.7.4/CHANGELOG_v0.7.10.md",
        "category": "Docs & Changelogs",
        "version": "v0.7.10",
        "description": "3-pane WorkspaceShell & Playwright live preview changelog.",
        "download_url": f"{RAW_MAIN}/CAT_v0.7.4/CHANGELOG_v0.7.10.md",
        "preview": True,
    },
    {
        "src": "release/manifest/releases.json",
        "category": "Docs & Changelogs",
        "version": "v1.0.0",
        "description": "Release manifest schema instance tracking Windows, Linux, and macOS target artifacts.",
        "download_url": f"{RAW_MAIN}/release/manifest/releases.json",
        "preview": True,
    },
]


def build_files_manifest(repo_root: Path, static_dir: Path) -> List[Dict[str, object]]:
    """Verify every real file on disk, compute SHA-256, copy previewables to hub/media/, and return manifest rows."""
    media_root = static_dir / "hub" / "media"
    media_root.mkdir(parents=True, exist_ok=True)
    rows: List[Dict[str, object]] = []
    for item in _CURATED_FILES_SPEC:
        src_path = repo_root / item["src"]
        if not src_path.is_file():
            continue
        raw = src_path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        ext = src_path.suffix.lstrip(".").upper() or "TXT"
        if src_path.name == "LICENSE":
            ext = "TXT"
        elif src_path.name == "PKGBUILD":
            ext = "TXT"

        preview_url = None
        if item.get("preview"):
            if item.get("external_preview"):
                preview_url = item["download_url"]
            else:
                safe_rel = item["src"].replace("\\", "/")
                dst = media_root / safe_rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_path, dst)
                preview_url = "/hub/media/" + safe_rel

        dl_url = item["download_url"]
        if preview_url and preview_url.startswith("/hub/media/"):
            # Provide reliable local preview while linking official release/raw download
            pass

        rows.append({
            "name": src_path.name,
            "repoPath": item["src"],
            "description": item["description"],
            "format": ext,
            "size": len(raw),
            "version": item["version"],
            "category": item["category"],
            "sha256": sha,
            "downloadUrl": dl_url,
            "previewUrl": preview_url,
        })
    return rows


RELEASE_ARCHIVE = [
    {
        "version": "v1.0.0 (tag: v1.0)",
        "date": "2026-12-13 (GitHub Release) · 2026-12-14 (PyPI 1.0.0)",
        "status": "FINAL RELEASE — COMPLETED PROJECT",
        "title": "CAT CLI v1.0.0 — Standalone Knowledge, CWD Engine & Final Archive",
        "highlights": [
            "Clean CWD-first workspace detection across Windows PowerShell, CMD, macOS, and Linux — launching `cat` inside any project folder or source clone works immediately without forced folder prompts.",
            "Strict multi-machine profile isolation (%LOCALAPPDATA%\\CCT, ~/.config/cct, ~/Library/Application Support/CCT) using `first_run.data_dir()` and `.initialized` markers.",
            "207 registered AI provider adapters (`aicore.py`), 6 named Kitties (`Qala`, `Sage`, `Mira`, `Aria`, `Dex`, `Nova`), 40 symbolic formulas (`solver.py`), 61 themes (`theme.py`), 40 bundled skills, and 6 MCP presets.",
            "Official Windows installer `CAT-Setup.exe` (138,752 B, SHA-256 `315c484f...`) uploaded to GitHub Release `v1.0`, PyPI package `cct-cli` `1.0.0` (11.38 MB wheel), and VS Code extension `KaziZillani.cat-cli` v1.0.0.",
            "No further feature releases are planned; CATX preserves the complete documentation, files, history, and tools permanently.",
        ],
        "screenshots": ["/hub/media/assets/release/screens/home.png", "/hub/media/assets/release/screens/commands.png"],
    },
    {
        "version": "v0.8.0b1",
        "date": "2026-10-27",
        "status": "PyPI Public Beta Milestone",
        "title": "Public PyPI Release (`cct-cli`), Native `curl`/`brew`/`sudo` Bridges & Provider Center",
        "highlights": [
            "First public beta uploaded to PyPI (`cct_cli-0.8.0b1-py3-none-any.whl`, 10.91 MB) decoupling `cct-cli` distribution name from the global `cat` / `catx` / `cct` commands.",
            "Cross-platform built-in subcommands `cat curl`, `cat brew`, and `cat sudo` with read-only vs state-changing safety contracts.",
            "Auto-healing SSL hints and installer scripts (`install.ps1` / `install.sh`) plus collision handling for PowerShell's built-in `cat -> Get-Content` alias and GNU coreutils.",
        ],
        "screenshots": ["/hub/media/assets/readme/screenshot.png"],
    },
    {
        "version": "v0.7.9 – v0.7.10",
        "date": "2026-10-29 – 2026-11-15 (Repo History)",
        "status": "Rebrand & Architecture Stabilization",
        "title": "CAT Rebrand, 3-Pane WorkspaceShell, Live Preview & Request Lifecycle Overhaul",
        "highlights": [
            "Formal rebrand from CCT to CAT (Coding Agent Terminal) with centralized OSC-0 terminal title ownership (`terminal_identity.py`) and wrap-proof animated goodbye (`goodbye.py`).",
            "Rebuilt `_stream_worker` request lifecycle in `CHANGELOG_v0.7.9.5.md`: guaranteed `MessageFinished` cleanup, `(connect, idle)` timeouts, 20s provider cooldowns, exponential backoff, and live HTTP socket cancellation.",
            "Introduced 3-pane `WorkspaceShell` (`v0.7.10`) eliminating chat/preview overlap plus OS-assigned `:0` `LiveServer` and embedded Chromium preview.",
        ],
        "screenshots": [],
    },
    {
        "version": "v0.7.0 – v0.7.8",
        "date": "2026-09-25 – 2026-10-28 (Repo History)",
        "status": "Safety, Permissions & MCP Series",
        "title": "Three-Mode Permissions, Hierarchical Rules, MCP Client & Architecture Self-Audit",
        "highlights": [
            "`permissions.py` added `ask` (default), `restricted`, and `full` modes gating mutating tool keys alongside `project_rules.py` injection screening.",
            "`ARCHITECTURE_REVIEW_v0.7.4.md` audited legacy `aicore.py` vs newer `provider_manager.py`, driving backup provider failover chains and JSON-RPC 2.0 MCP support (`mcp.py`).",
            "`DESIGN_multi_agent_collaboration.md` laid down sequential agent handoffs ahead of parallel orchestration (`AgentOrchestrationEngine`).",
        ],
        "screenshots": [],
    },
    {
        "version": "v0.6.x",
        "date": "2026-09 (Repo History)",
        "status": "Multi-Mode & Scientific Visualization",
        "title": "Conversation Memory, Six Kitties, Scientific Rendering & Bloch Sphere",
        "highlights": [
            "Introduced persistent `Turn` history with frozen `mode_snapshot` and session forks (`session.py`).",
            "Added exact single-qubit Bloch sphere Born-rule probabilities (`bloch_state_probs`, `simulations/bloch_sphere.png`) and Electron Localization plots (`graphs/bonding_furan.png`).",
            "Shipped staged AI thinking animations (`ui/thinking.py`) and error recovery cards (`errors.py`).",
        ],
        "screenshots": ["/hub/media/simulations/bloch_sphere.png", "/hub/media/graphs/bonding_furan.png"],
    },
    {
        "version": "v0.5.8",
        "date": "2026-09 (Kero Edition)",
        "status": "Early Terminal Foundation",
        "title": "Kero Edition — Reaction Balancing, AST Security Scanner, Sandbox & Textual TUI",
        "highlights": [
            "Genuine Gaussian-elimination null-space chemical equation balancer using `fractions.Fraction` and RK4 rate-law ODE integration (`reactionsim.py`).",
            "Python `ast` static security scanner (`security_scanner.py`) paired with POSIX `resource.setrlimit` sandboxing (`sandbox.py`) and honest Windows timeout disclosure.",
            "First genuine Textual TUI dashboard (`tui.py`) and PDF/Markdown notebook export (`report.py`).",
        ],
        "screenshots": [],
    },
]

MUSEUM_EXHIBITS = [
    {
        "era": "Era 01 · Origin Concept",
        "title": "Chemistry Calc Terminal (CCT): Exact Math Before Hype",
        "body": "CAT began as **CCT (Chemistry Calc Terminal)** built by Kazi Zillani — a terminal companion focused on symbolic formulas, reaction balancing, and step-by-step derivations. Instead of faking calculations with animations, modules like `calc_terminal/reactionsim.py` solved stoichiometry using exact rational Gaussian elimination (`fractions.Fraction`), integrated kinetics ODEs with 4th-order Runge-Kutta (`RK4`), and plotted Born-rule quantum state probabilities on the Bloch sphere.",
        "artifact": "Verified code: `solver.FORMULA_LIBRARY` (40 formulas), `atomsim.ELEMENTS` (36 elements), `simulations/bloch_sphere.png`, `graphs/bonding_furan.png`.",
        "image": "/hub/media/simulations/bloch_sphere.png",
    },
    {
        "era": "Era 02 · Early Terminal UI",
        "title": "Wrap-Proof ANSI Art, Oscillating Spinners & Textual Split Panes",
        "body": "Transitioning from a script REPL into a rich terminal application exposed subtle terminal emulator edge cases. As documented in `CHANGELOG_v0.7.9.md`, relative cursor-up ANSI clears corrupted shutdown artwork whenever narrow terminals wrapped center-padded lines. The fix enforced a strict <=34-column indent, pre-render width budgeting, and xterm title-stack push/pop (`ESC[22t`/`23t`).",
        "artifact": "Verified code: `calc_terminal/goodbye.py`, `calc_terminal/terminal_identity.py`, `calc_terminal/ui/` (68 files).",
        "image": "/hub/media/graphs/bonding_furan.png",
    },
    {
        "era": "Era 03 · Honest Engineering Audits",
        "title": "Writing Architecture Reviews Against One's Own Code",
        "body": "During `v0.7.4`, Kazi wrote `ARCHITECTURE_REVIEW_v0.7.4.md` — a blunt internal critique noting two overlapping provider layers (`aicore.py` vs newer `provider_manager.py`) and oversized UI classes (`app.py`, `ui/app.py`). That self-audit steered `v0.7.8–v0.7.9.5` toward failover chains, `(connect, idle)` timeouts, socket cancellation on `Ctrl+C`, and unit-test probes.",
        "artifact": "Verified document: `CAT_v0.7.4/ARCHITECTURE_REVIEW_v0.7.4.md` (inspectable in Files Library).",
        "image": None,
    },
    {
        "era": "Era 04 · Six Kitties & Safety Gates",
        "title": "From Single Prompt to Six Mode Personas & Permission Boundaries",
        "body": "`DESIGN_multi_agent_collaboration.md` intentionally rejected fragile simultaneous file-writing swarms in favor of explicit sequential handoffs (`Qala -> Sage -> Mira -> Aria -> Dex -> Nova`) backed by immutable `Turn.mode_snapshot` metadata, AST code scanning (`security_scanner.py`), `AGENTS.md` override sanitization (`project_rules.py`), and three transparent permission states (`ask`, `restricted`, `full`).",
        "artifact": "Verified modules: `ai_modes.py`, `permissions.py`, `project_rules.py`, `agents/` (22 `AgentSpec`s).",
        "image": "/hub/media/assets/release/screens/commands.png",
    },
    {
        "era": "Era 05 · Ecosystem & Standalone CLI",
        "title": "PyPI (`cct-cli`), VS Code Extension, MCP & Native System Tools",
        "body": "To feel like a true standalone developer CLI anywhere on Windows, macOS, or Linux, CAT added CWD-first launching (`cat`), collision aliases (`catx`, `cct`), native cross-platform `cat curl`, `cat brew`, and `cat sudo`, 6 JSON-RPC 2.0 MCP server presets (`mcp.py`), 40 bundled skills, and the `KaziZillani.cat-cli` VS Code companion.",
        "artifact": "Verified assets: `CAT-Setup.exe`, `cat-cli/`, `packaging/paru/PKGBUILD`, `packages/cat-cli/`.",
        "image": "/hub/media/assets/release/screens/home.png",
    },
    {
        "era": "Era 06 · Completion & Permanent Archive",
        "title": "v1.0.0 — Final Release & Living Digital Knowledge Hub",
        "body": "On 13–14 December 2026, CAT reached **v1.0.0** across GitHub Releases and PyPI. Rather than leaving users with sparse beta changelogs or scattered docs, CATX preserves the complete documentation, engineering journal, verified downloads, release timeline, and even the retro CAT Arcade in one clean MIT-licensed permanent archive.",
        "artifact": "Status: Completed Project · MIT License · Repository `kazizillani-oss/CAT_v1.0`.",
        "image": "/hub/media/assets/readme/screenshot.png",
    },
]

FAQ_ITEMS = [
    ("Why is the PyPI package named `cct-cli` while the CLI command is `cat`?",
     "The bare package name `cat` on PyPI was already taken by an unrelated project. `pyproject.toml` therefore publishes `cct-cli` (`python -m pip install cct-cli`) while exposing `[project.scripts]` entrypoints `cat`, `catx`, `cct`, `cat-curl`, `cat-brew`, and `cat-sudo`."),
    ("Why does typing `cat` inside PowerShell print file contents or expect input instead of starting CAT?",
     "On Windows PowerShell, `cat` is a built-in default alias for `Get-Content`. Run `catx` (collision-free alias installed by `cct-cli`) or `cat.exe`, or run `cat --fix-powershell` cleanly."),
    ("What happens when I launch `cat` inside CAT's own source directory or any unrelated folder?",
     "CAT v1.0.0 distinguishes between its installation directory and your active working directory (CWD). It binds file exploration, project detection, and agent edits directly to whichever folder you launched from without forcing a folder picker."),
    ("Does CAT support completely offline / air-gapped AI usage?",
     "Yes. Connect local Ollama (`ollama serve`, e.g., `deepseek-r1:latest`) via CAT's provider/model selector, or use CAT's offline symbolic math, 40 formulas, reaction balancer, `cat curl`, and `cat brew` tools without cloud API keys."),
    ("Where does CAT store user config, caches, and logs?",
     "Never inside your project repo or package folder. CAT stores runtime state strictly in your OS app-data folder (`%LOCALAPPDATA%\\CCT` on Windows, `$XDG_CONFIG_HOME/cct` / `~/.config/cct` on Linux, `~/Library/Application Support/CCT` on macOS, overridable via `CCT_DATA_DIR`)."),
    ("Are more CAT CLI feature updates planned after v1.0.0?",
     "No. Version v1.0.0 (published December 2026 under the MIT License) is the final completed release of CAT CLI. The codebase, PyPI package, GitHub release assets, and CATX documentation hub remain permanently archived."),
    ("Can project rules (`AGENTS.md`) disable CAT's permission prompts or security sandbox?",
     "No. `calc_terminal/project_rules.py` treats `AGENTS.md` and `CAT.md` as data-only guidance and scrubs override phrases (`_OVERRIDE_PATTERNS`). Security boundaries and permission gates stay enforced independently."),
]
