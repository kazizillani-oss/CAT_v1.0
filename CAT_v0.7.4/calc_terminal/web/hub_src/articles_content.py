"""Ten authentic engineering journal articles grounded in CAT_v1.0 source code,
architecture reviews, design memos, and verified release history."""
from __future__ import annotations

ARTICLES_DATA = [
    {
        "slug": "how-i-built-cat-solo-developer",
        "title": "How I Built CAT as a Solo Developer",
        "category": "Engineering Story",
        "tags": ["solo-dev", "origin", "identity", "v1.0.0"],
        "published": "2026-12-13 (v1.0.0 Milestone)",
        "updated": "2026-12-16 (CATX Archive)",
        "summary": "Inside building Coding Agent Terminal from initial commit on September 18, 2026 to the final v1.0.0 release as a student and independent developer.",
        "sections": [
            {
                "id": "why-identity-matters",
                "heading": "Why Identity Had to Be Explicit in Code",
                "paragraphs": [
                    "As documented in <code>calc_terminal/identity.py</code> and <code>CHANGELOG_identity_layer.md</code>, CAT was designed and built by <strong>Kazi Zillani</strong> (<code>@kazizillani-oss</code>), a student and independent developer. Early versions lacked an explicit application-identity boundary: an LLM answering inside the terminal didn't know that CAT was the host application rather than the AI model itself.",
                    "Solving that cleanly meant adding a single factual <code>IDENTITY_BLOCK</code> separating the developer tool (built by a solo developer) from whichever third-party or local Ollama model the user selects—never claiming to own or train underlying foundation models.",
                ],
                "code": (
                    "python",
                    "APP_NAME = \"Coding Agent Terminal\"\n"
                    "APP_VERSION = \"1.0.0\"\n"
                    "CREATOR_NAME = \"Kazi Zillani\"\n"
                    "DEVELOPMENT_NOTE = \"designed and developed by a single developer\"",
                ),
            },
            {
                "id": "shipping-without-a-team",
                "heading": "Managing Complexity Solo: Guardrails Over Heroics",
                "paragraphs": [
                    "Building a TUI, CLI, web server, scientific engine, and VS Code companion alone meant every brittle hack came straight back to bite me. Across September–December 2026, two habits saved the codebase: writing blunt self-critiques (like <code>ARCHITECTURE_REVIEW_v0.7.4.md</code>) and keeping regression probes under <code>calc_terminal/tests/</code> (82 test files).",
                ],
            },
        ],
    },
    {
        "slug": "from-scientific-calculator-to-coding-agent",
        "title": "From a Scientific Calculator Idea to a Universal Coding Agent",
        "category": "Origin & Science",
        "tags": ["cct", "sympy", "chemistry", "bloch-sphere", "solver"],
        "published": "2026-09 (Kero / CCT Series)",
        "updated": "2026-12-16",
        "summary": "How Chemistry Calc Terminal (CCT)—with exact Fraction reaction balancing, RK4 kinetics, 40 formulas, and Bloch sphere plots—grew into CAT.",
        "sections": [
            {
                "id": "real-math-not-stubs",
                "heading": "Real Math First: Gaussian Null-Space & RK4 Integration",
                "paragraphs": [
                    "Long before CAT orchestrated autonomous code refactors, it lived as <strong>CCT (Chemistry Calc Terminal)</strong>—and still carries PyPI name <code>cct-cli</code> and historic binary alias <code>cct</code>. As recorded in <code>CHANGELOG_v0.5.8.md</code>, the scientific commands were built to compute rather than imitate:",
                ],
                "bullets": [
                    "<strong>Exact Equation Balancing (<code>reactionsim.py</code>):</strong> Gaussian elimination null-space solves over exact <code>fractions.Fraction</code> arithmetic.",
                    "<strong>Kinetics & Equilibrium ODEs:</strong> 4th-order Runge-Kutta (<code>RK4</code>) integration for zero/first/second-order decay and mass-action equilibria.",
                    "<strong>Formula Library (<code>solver.py</code>):</strong> 40 curated chemical & physical formulas in <code>FORMULA_LIBRARY</code> plus 12 fundamental constants and 5 interactive derivations (<code>derivations.py</code>).",
                    "<strong>Quantum & Atomic Visuals (<code>atomsim.py</code>, <code>sim3d.py</code>):</strong> 36 elements and Born-rule Bloch sphere probabilities (<code>bloch_state_probs(theta, phi)</code>).",
                ],
            },
            {
                "id": "the-leap-to-coding",
                "heading": "From Scientific Notebook to Coding Agent Terminal",
                "paragraphs": [
                    "Once CCT already had a multi-pane Textual shell, persistent session history, markdown/PDF exports (<code>report.py</code>), and an inline `/codepad`, expanding into file inspection, AST safety gates, shell tools, and dedicated research/plan/build/debug modes transformed the calculator into a general engineering workbench—preserved inside CAT today under <strong>Qala</strong> (<code>/mode notebook</code>).",
                ],
            },
        ],
    },
    {
        "slug": "inside-cats-agent-architecture",
        "title": "Inside CAT's Agent Architecture",
        "category": "Architecture",
        "tags": ["architecture", "agent", "eventbus", "session", "modes"],
        "published": "2026-10 (v0.7.4 – v0.7.9)",
        "updated": "2026-12-16",
        "summary": "A walkthrough of CAT's layered Python modules: UI shell, immutable Turn sessions, decoupled EventBus, and clean dependency direction.",
        "sections": [
            {
                "id": "one-way-layers",
                "heading": "Enforcing One-Way Dependencies",
                "paragraphs": [
                    "As audited in <code>CAT_v0.7.4/ARCHITECTURE_REVIEW_v0.7.4.md</code>, CAT separates presentation from execution through a clear dependency boundary: <code>ui -> agent/session -> leaf utilities</code>.",
                    "Scientific solvers (<code>solver.py</code>, <code>atomsim.py</code>, <code>reactionsim.py</code>, <code>graphs.py</code>) and safety analyzers (<code>security_scanner.py</code>, <code>sandbox.py</code>) remain pure, state-free modules callable from TUI, fallback REPL, FastAPI server, or tests.",
                ],
            },
            {
                "id": "immutable-turns",
                "heading": "Immutable Mode Snapshots & Session Forks",
                "paragraphs": [
                    "<code>calc_terminal/session.py</code> records every conversational <code>Turn</code> with a frozen <code>mode_snapshot</code> and supports session branching via <code>fork_upto</code>. Changing modes mid-session never retroactively rewrites earlier turns' badge history.",
                    "Decoupled publishing runs over <code>calc_terminal/eventbus.py</code> with isolated subscriber exception handling so an experimental widget failure never crashes an agent turn.",
                ],
            },
        ],
    },
    {
        "slug": "understanding-cats-provider-integration",
        "title": "Understanding CAT's Provider Integration",
        "category": "AI Infrastructure",
        "tags": ["providers", "aicore", "ollama", "timeouts", "failover"],
        "published": "2026-11 (v0.7.8 – v0.7.9.5)",
        "updated": "2026-12-16",
        "summary": "How CAT supports 207 provider configurations, fixes the eternal '...' streaming hang bug, cools down dead endpoints, and supports local Ollama.",
        "sections": [
            {
                "id": "catalog-and-failover",
                "heading": "207 Registered Providers & Honest Cleanup",
                "paragraphs": [
                    "<code>calc_terminal/aicore.py</code> defines 207 provider configurations alongside <code>calc_terminal/model.py</code> (206 in <code>ALL_PROVIDERS</code>) and provider-specific modules under <code>calc_terminal/providers/</code> (<code>openai_provider.py</code>, <code>anthropic_provider.py</code>, <code>gemini_provider.py</code>, <code>ollama_adapter.py</code>).",
                    "Earlier development exposed a mismatch documented candidly in <code>ARCHITECTURE_REVIEW_v0.7.4.md</code>: two provider abstractions existed side by side. Subsequent releases converged failover callbacks (<code>set_failover_hook</code>), provider validation, and live model switching into one reliable pipeline.",
                ],
            },
            {
                "id": "fixing-infinite-dots",
                "heading": "Eliminating the `...` Infinite Hang Bug",
                "paragraphs": [
                    "<code>CHANGELOG_v0.7.9.5.md</code> documents how stalled network sockets once trapped users behind endless <code>...</code> spinners. Three fixes eliminated the class of failure:",
                ],
                "bullets": [
                    "<strong>Guaranteed Cleanup:</strong> <code>_stream_worker</code> posts <code>MessageFinished</code> inside a strict <code>finally:</code> block so success, cancel, or exception always restores prompt control.",
                    "<strong>Split `(connect, idle)` Timeouts:</strong> Classifies turns into <code>30s</code> (simple), <code>60s</code> (normal), <code>300s</code> (large agent loops), and <code>45s</code> max silence between chunks.",
                    "<strong>Cooldown & Socket Cancel:</strong> Failed endpoints enter a 20-second cooldown, and pressing <code>Ctrl+C</code> invokes <code>aicore.cancel_active_requests()</code> to close active sockets immediately.",
                ],
            },
        ],
    },
    {
        "slug": "building-a-terminal-ui-with-python-and-textual",
        "title": "Building a Terminal Interface with Python and Textual",
        "category": "UI Engineering",
        "tags": ["textual", "ansi", "themes", "tui", "goodbye"],
        "published": "2026-11 (v0.7.9 – v0.7.10)",
        "updated": "2026-12-16",
        "summary": "Lessons from building a 3-pane Textual IDE, 61 ANSI color themes, wrap-proof goodbye ASCII animations, and clean terminal host teardown.",
        "sections": [
            {
                "id": "three-pane-layout",
                "heading": "Three-Pane Workspace Without Composer Overlap",
                "paragraphs": [
                    "<code>calc_terminal/ui/workspace.py</code> composes three resizable columns—File Explorer, Chat + Composer, and Code Editor / Web Preview (with narrow-terminal fallback). Keeping Editor and Web Preview permanently mounted via display flips preserves unsaved editor cursors and browser history across switches.",
                ],
            },
            {
                "id": "wrap-proof-ansi",
                "heading": "Wrap-Proof ANSI Art & Title Stack Hygiene",
                "paragraphs": [
                    "<code>CHANGELOG_v0.7.9.md</code> captures a subtle terminal lesson: relative cursor-up ANSI clears corrupt animated art whenever center-padding causes narrow consoles to wrap lines. By keeping block width bounded (&le; 34 columns at fixed 2-column indent), clearing with <code>\\x1b[2J\\x1b[H</code>, and saving/restoring shell tab titles via xterm stack sequences (<code>ESC[22t/23t</code>), CAT shuts down cleanly even at 36 columns.",
                ],
            },
        ],
    },
    {
        "slug": "designing-a-multi-agent-coding-workflow",
        "title": "Designing a Multi-Agent Coding Workflow",
        "category": "Multi-Agent Systems",
        "tags": ["kitties", "orchestration", "agents", "handoff"],
        "published": "2026-09 – 2026-11 (Design Memo & Catalog)",
        "updated": "2026-12-16",
        "summary": "Why CAT separates Qala, Sage, Mira, Aria, Dex, and Nova cleanly—and why sequential handoffs beat blind concurrent file edits.",
        "sections": [
            {
                "id": "sequential-vs-concurrent",
                "heading": "Phase A Sequential Handoff Before Concurrent Writes",
                "paragraphs": [
                    "<code>DESIGN_multi_agent_collaboration.md</code> weighs two tempting approaches: simultaneous agents mutating one repo vs sequential staged handoffs (<code>Planner -> Builder -> Tester -> Reviewer</code>). Simultaneous unsynchronized agents risk conflicting writes on the same file, interleaved UI bubbles, and multiplied API spend.",
                    "CAT prioritizes content-gated stages and explicit <code>AgentSpec</code> contracts across its 22 built-in specs: read-only research/planning stages (Sage / Mira) synthesize context before Aria modifies code under active permission gates, followed by Dex's static AST + test verification.",
                ],
            },
        ],
    },
    {
        "slug": "cats-development-journey-early-to-v1",
        "title": "CAT's Development Journey: Early Versions to v1.0",
        "category": "Project History",
        "tags": ["timeline", "changelog", "v0.5.8", "v0.8.0b1", "v1.0.0"],
        "published": "2026-12-13 (v1.0.0 Milestone)",
        "updated": "2026-12-16",
        "summary": "Tracking every verified milestone from September 2026's Initial Commit through Kero Edition, Galvin Edition, PyPI beta, and v1.0.0.",
        "sections": [
            {
                "id": "verified-milestones",
                "heading": "Verified Repository Timeline (Sep – Dec 2026)",
                "paragraphs": [
                    "From initial commits on 18 September 2026 through the tagged <code>v1.0</code> release on 13 December 2026, CAT evolved rapidly across focused architectural drops documented across 30 markdown changelogs and design notes:",
                ],
                "bullets": [
                    "<strong>Sep 2026 · v0.5.8 Kero Edition:</strong> Reaction simulator, AST security scanner, POSIX setrlimit sandbox, Textual TUI, PDF/MD notebook export.",
                    "<strong>Sep 2026 · v0.6.x Series:</strong> Conversation memory, Six Kitties, Bloch sphere Born-rule plots, error recovery cards.",
                    "<strong>Oct 2026 · v0.7.x Series:</strong> Ask/Restricted/Full permission gates, NavBar redesign, `ARCHITECTURE_REVIEW_v0.7.4.md`, MCP client, live web preview.",
                    "<strong>27 Oct 2026 · v0.8.0b1 on PyPI:</strong> Public `cct-cli` wheel (10.91 MB), SSL self-heal installers, built-in `curl`/`brew`/`sudo`.",
                    "<strong>13–14 Dec 2026 · v1.0.0 Final Release:</strong> Clean CWD-first launching, device isolation, GitHub Release `v1.0` (`CAT-Setup.exe`), PyPI `1.0.0` (11.38 MB), and permanent archive.",
                ],
            },
        ],
    },
    {
        "slug": "lessons-learned-building-and-releasing-cat",
        "title": "Lessons Learned From Building and Releasing CAT",
        "category": "Retrospective",
        "tags": ["retrospective", "packaging", "pypi", "windows", "ssl"],
        "published": "2026-12-16",
        "updated": "2026-12-16",
        "summary": "Practical lessons from real-world shipping: PowerShell alias collisions, PyPI naming, SSL trust stores, and honest scope disclosures.",
        "sections": [
            {
                "id": "real-world-shipping",
                "heading": "Five Hard-Won Cross-Platform Lessons",
                "bullets": [
                    "<strong>1. OS Command Collisions Are Real:</strong> On Windows PowerShell <code>cat</code> aliases <code>Get-Content</code>, and on Linux/macOS GNU coreutils owns <code>cat</code>. Shipping <code>catx</code> and <code>cct</code> alongside <code>cat</code> prevented endless onboarding confusion.",
                    "<strong>2. Package vs CLI Separation:</strong> Because bare <code>cat</code> was already claimed on PyPI, publishing <code>cct-cli</code> while binding console scripts cleanly saved users from confusion.",
                    "<strong>3. Never Write User State During `pip install`:</strong> Deferring directory creation until first run via <code>first_run.data_dir()</code> kept installs clean even inside read-only containers and ephemeral serverless hosts.",
                    "<strong>4. Windows ConPTY & Encoding Traps:</strong> Reconfiguring stdout/stderr to UTF-8 with replacement prevented crash-on-boot when ANSI/box-drawing output was piped.",
                    "<strong>5. Be Honest About Platform Limits:</strong> Documenting clearly when Windows degrades from POSIX <code>setrlimit</code> to timeout-only bounds builds real developer trust.",
                ],
            },
        ],
    },
    {
        "slug": "understanding-cats-workspace-and-command-safety",
        "title": "Understanding CAT's Workspace and Command Safety",
        "category": "Security & Systems",
        "tags": ["workspace", "cwd", "permissions", "security_scanner", "rules"],
        "published": "2026-11 – 2026-12",
        "updated": "2026-12-16",
        "summary": "How CAT preserves caller CWD safely across shells, isolates user profiles, screens AGENTS.md overrides, and separates read-only vs mutating CLI verbs.",
        "sections": [
            {
                "id": "cwd-and-permissions",
                "heading": "Two Independent Safety Layers",
                "paragraphs": [
                    "CAT protects both the <strong>filesystem scope</strong> (operating strictly on your active working directory rather than mutating source installs or global profiles) and <strong>execution scope</strong> (gating <code>MUTATING_KEYS</code> behind <code>ask</code>/<code>restricted</code> modes while classifying CLI flags like <code>--version</code>, <code>--doctor</code>, <code>--debug</code>, and <code>update --check</code> as safe read-only operations).",
                    "Combined with AST static checks (<code>security_scanner.py</code>) and injection scrubbing on markdown rule files (<code>project_rules.py</code>), untrusted project repos cannot silently escalate permissions.",
                ],
            },
        ],
    },
    {
        "slug": "why-cat-v1-became-the-final-release",
        "title": "Why CAT v1.0 Became the Final Release",
        "category": "Project Completion",
        "tags": ["v1.0.0", "archive", "mit", "completion"],
        "published": "2026-12-13 (v1.0.0 Final)",
        "updated": "2026-12-16",
        "summary": "Why v1.0.0 marks an intentional, complete engineering finish rather than an endless beta—and how CATX preserves everything cleanly.",
        "sections": [
            {
                "id": "intentional-completion",
                "heading": "Shipping a Finished Standalone Tool",
                "paragraphs": [
                    "Too many independent tools either drift into SaaS lock-in or sit abandoned half-documented in stale feature branches. Reaching <strong>v1.0.0</strong> on GitHub and PyPI locked every critical piece into place cleanly: reliable CWD launch from any terminal folder, isolated multi-machine storage, clean remote GitHub configuration (<code>kazizillani-oss/CAT_v1.0</code>), verified SHA-256 release artifacts, and full MIT licensing.",
                    "No further feature development or release updates are planned after v1.0.0. CATX exists so anyone exploring, studying, forking, or installing CAT CLI has an accurate, permanent engineering archive.",
                ],
            },
        ],
    },
]
