"""Structured documentation chapters for CAT CLI v1.0.0 (14 shareable guides)."""
from __future__ import annotations

DOCS_GROUPS = [
    ("Start Here", ["getting-started", "installation", "first-launch", "cli-commands"]),
    ("Core System", ["configuration", "providers", "agent-modes", "kitties"]),
    ("Ecosystem", ["mcp", "extensions", "architecture"]),
    ("Safety & Help", ["security", "troubleshooting", "faq"]),
]

DOCS_PAGES = [
    {
        "slug": "getting-started",
        "title": "Getting Started with CAT CLI v1.0.0",
        "short": "Getting Started",
        "summary": "What CAT CLI (Coding Agent Terminal) is, its final v1.0.0 release status, and how to run it in under two minutes.",
        "tags": "quickstart overview v1.0.0 cct-cli introduction",
        "sections": [
            {
                "id": "what-is-cat",
                "heading": "What Is CAT CLI?",
                "paragraphs": [
                    "<strong>CAT (Coding Agent Terminal)</strong> is an open-source, MIT-licensed autonomous AI coding terminal and scientific computation environment written primarily in Python by solo developer <strong>Kazi Zillani</strong> (<code>@kazizillani-oss</code>).",
                    "Published on PyPI as <code>cct-cli</code> (while installing global executables <code>cat</code>, <code>catx</code>, <code>cct</code>, <code>cat-curl</code>, <code>cat-brew</code>, and <code>cat-sudo</code>), CAT v1.0.0 is the <strong>final, completed release</strong> with no further development releases planned.",
                ],
                "callout": (
                    "done",
                    "<strong>Final Release Status:</strong> CAT CLI v1.0.0 (tagged <code>v1.0</code> on GitHub on 13 Dec 2026 and uploaded to PyPI on 14 Dec 2026) is feature-complete and archived for long-term use under the MIT License.",
                ),
            },
            {
                "id": "quick-workflow",
                "heading": "Two-Minute Workflow",
                "code": (
                    "bash",
                    "# 1. Install the official PyPI package\n"
                    "python -m pip install cct-cli\n\n"
                    "# 2. Open any project folder and launch CAT cleanly\n"
                    "cd /path/to/your/project\n"
                    "catx --version    # -> CAT v1.0.0\n"
                    "catx --doctor     # Verify Python, CWD engine & providers\n"
                    "catx              # Start interactive terminal workspace",
                ),
                "paragraphs": [
                    "Note on command aliases: <code>cat</code>, <code>catx</code>, and <code>cct</code> invoke the exact same CLI entry point (<code>calc_terminal.cli:main</code>). Use <code>catx</code> on Unix systems if you want to keep GNU coreutils <code>cat</code> shadowed, or on Windows PowerShell where <code>cat</code> is a built-in alias for <code>Get-Content</code>.",
                ],
            },
            {
                "id": "core-pillars",
                "heading": "What Ships Out of the Box",
                "bullets": [
                    "<strong>CWD-First Workspace Resolution:</strong> Launch from any project folder or from CAT's own source clone without unnecessary folder prompts.",
                    "<strong>Six Specialized Kitties:</strong> Qala (Notebook), Sage (Research), Mira (Plan), Aria (Build), Dex (Debugger), and Nova (Agent), plus 22 built-in <code>AgentSpec</code>s.",
                    "<strong>206+ AI Provider Catalog:</strong> 207 provider configs in <code>aicore.py</code> and 206 entries in <code>model.ALL_PROVIDERS</code>, including local offline Ollama support.",
                    "<strong>Built-In Native Utilities:</strong> Cross-platform <code>cat curl</code>, <code>cat brew</code>, and <code>cat sudo</code>.",
                    "<strong>Scientific Engine:</strong> 40 symbolic formulas (<code>solver.py</code>), 12 constants, 5 derivation walkthroughs, Gaussian reaction balancer, and Bohr/Bloch visualizers.",
                ],
            },
        ],
    },
    {
        "slug": "installation",
        "title": "Installation Guide (All Platforms)",
        "short": "Installation",
        "summary": "Recommended npm install (@fomojiauth/catcli@1.0.2-a) plus PyPI, Windows, macOS, Linux, Homebrew, and VS Code.",
        "tags": "npm install @fomojiauth/catcli recommended pip cct-cli irm curl brew sudo vscode setup.exe",
        "sections": [
            {
                "id": "npm-install",
                "heading": "Recommended · npm / Bun / pnpm (`@fomojiauth/catcli@1.0.2-a`)",
                "callout": (
                    "done",
                    "<strong>Recommended Install:</strong> Use <code>npm install -g @fomojiauth/catcli</code> (Node.js 18+ or Bun 1.0+ with Python 3.10+). Zero blocked install scripts on npm 12+. On Windows PowerShell, launch with <code>catx</code> so it never collides with <code>Get-Content</code>.",
                ),
                "paragraphs": [
                    "Install the official cross-platform launcher from <a href=\"https://www.npmjs.com/package/@fomojiauth/catcli\" target=\"_blank\" rel=\"noopener\">npm (<code>@fomojiauth/catcli</code>)</a>. Note: npm enforces strict SemVer, so the prerelease alpha is versioned <code>1.0.2-a</code> (rather than literal <code>1.0.a</code>).",
                ],
                "code": (
                    "bash",
                    "# Recommended global install (zero blocked scripts on npm 12+)\n"
                    "npm install -g @fomojiauth/catcli\n"
                    "# Or with Bun / pnpm:\n"
                    "bun add -g @fomojiauth/catcli\n"
                    "pnpm add -g @fomojiauth/catcli\n\n"
                    "# Or run without installing globally (npx):\n"
                    "npx --yes --package @fomojiauth/catcli catx\n\n"
                    "# Verify & launch:\n"
                    "catx --version\n"
                    "catx",
                ),
            },
            {
                "id": "pypi-install",
                "heading": "Option 1 · PyPI (`cct-cli`)",
                "paragraphs": [
                    "PyPI hosts the canonical Python package under the distribution name <code>cct-cli</code> (<code>1.0.2</code>, requires Python 3.10–3.13). Optional feature groups cover <code>[web]</code>, <code>[science]</code>, <code>[browser]</code>, and <code>[all]</code>.",
                ],
                "code": (
                    "bash",
                    "# Core installation (Textual TUI, Rich, Requests, Watchdog, FastAPI)\n"
                    "python -m pip install cct-cli\n\n"
                    "# Optional science & embedded browser extras\n"
                    'python -m pip install "cct-cli[science]"\n'
                    'python -m pip install "cct-cli[all]"',
                ),
            },
            {
                "id": "windows-install",
                "heading": "Option 2 · Windows Setup & PowerShell One-Liner",
                "paragraphs": [
                    "Download <code>CAT-Setup.exe</code> (138,752 bytes, verified SHA-256 on GitHub Release <code>v1.0</code>) for zero-admin installation into <code>%LOCALAPPDATA%\\Programs\\CAT</code>, or use the official PowerShell script <code>install.ps1</code>.",
                ],
                "code": (
                    "powershell",
                    "# Universal PowerShell one-liner\n"
                    "irm https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main/install.ps1 | iex\n\n"
                    "# Or download first from cmd.exe / PowerShell\n"
                    "curl.exe -fsSL https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main/install.ps1 -o \"$env:TEMP\\cat_install.ps1\"\n"
                    "powershell -ExecutionPolicy Bypass -File \"$env:TEMP\\cat_install.ps1\" -Install",
                ),
            },
            {
                "id": "unix-install",
                "heading": "Option 3 · macOS & Linux (`curl`, `brew`, `sudo`, AUR)",
                "code": (
                    "bash",
                    "# macOS & Linux user install\n"
                    "curl -fsSL https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main/install.sh | bash\n\n"
                    "# System-wide Linux installation\n"
                    "curl -fsSL https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main/install.sh | sudo bash\n\n"
                    "# Homebrew tap\n"
                    "brew tap kazizillani-oss/cat && brew install cat-cli",
                ),
            },
            {
                "id": "source-install",
                "heading": "Option 4 · Editable Source Clone (`CAT_v1.0`)",
                "code": (
                    "bash",
                    "git clone https://github.com/kazizillani-oss/CAT_v1.0.git\n"
                    "cd CAT_v1.0\n"
                    "python -m pip install -e .\n"
                    "catx --version",
                ),
            },
            {
                "id": "implementation-news",
                "heading": "Latest News, Changelog & Implementation Log",
                "paragraphs": [
                    "<strong>2026-12-26 (v1.0.2 / npm 1.0.2-a):</strong> npm launcher fixed for npm 12+ (removed blocking <code>postinstall</code>, safe <code>execFileSync</code> with spaces, PEP 668 <code>--user</code> fallback), Extensions integrated with Vercel Skills CLI (<code>cat-cli</code>), blank blue BIOS screen &amp; startup widget lag fixed (<code>217 → 172</code> widgets), VS Code extension opens CAT full screen, and Python 3.10/3.11 CI lint fixed.",
                    "See the complete timeline on the <a href=\"/releases/\">Releases &amp; Implementation Log page</a>.",
                ],
            },
        ],
    },
    {
        "slug": "first-launch",
        "title": "First Launch & CWD Workspace Detection",
        "short": "First Launch",
        "summary": "How CAT v1.0.0 separates its installation directory from your active project working directory and initializes OS app-data.",
        "tags": "cwd working directory workspace powershell cmd first_run initialized",
        "sections": [
            {
                "id": "cwd-behavior",
                "heading": "Launching CAT From Any Project Directory",
                "paragraphs": [
                    "In CAT v1.0.0, <code>calc_terminal.cli:main</code> preserves the caller's exact terminal working directory (<code>os.getcwd()</code>) across Windows PowerShell, CMD, bash, zsh, and VS Code integrated terminals—including directory paths containing spaces or braces.",
                    "Crucially, launching CAT from inside its own source checkout (such as <code>CAT_v1.0</code>) no longer forces users to switch directories before accessing chat or project tools.",
                ],
                "code": (
                    "powershell",
                    "cd \"D:\\MyProjects\\Python With Spaces\"\n"
                    "catx\n"
                    "# Active workspace resolves directly to D:\\MyProjects\\Python With Spaces",
                ),
            },
            {
                "id": "first-run-lifecycle",
                "heading": "Clean Machine Isolation (`first_run.py`)",
                "paragraphs": [
                    "Nothing writes to user profiles during <code>pip install</code>. On the very first launch of <code>cat</code>, <code>calc_terminal/first_run.py</code> runs <code>ensure_first_run()</code> and populates an OS-native app-data folder with <code>config.json</code>, seeded <code>models.json</code>/<code>providers.json</code>, <code>cache/</code>, <code>logs/</code>, and only writes <code>.initialized</code> if setup finishes cleanly.",
                ],
                "table": (
                    ["Platform", "Default App-Data Directory", "Override Variable"],
                    [
                        ["Windows", "%LOCALAPPDATA%\\CCT", "CCT_DATA_DIR"],
                        ["Linux / BSD", "$XDG_CONFIG_HOME/cct (~/.config/cct)", "CCT_DATA_DIR"],
                        ["macOS", "~/Library/Application Support/CCT", "CCT_DATA_DIR"],
                    ],
                ),
            },
        ],
    },
    {
        "slug": "cli-commands",
        "title": "CLI Commands & Safety Contracts",
        "short": "CLI Commands",
        "summary": "Complete reference for CAT CLI entrypoints, diagnostics, built-in curl/brew/sudo utilities, and automation classifications.",
        "tags": "cli commands curl brew sudo doctor debug update safety",
        "sections": [
            {
                "id": "automation-safety",
                "heading": "Command Safety Classification",
                "paragraphs": [
                    "<code>calc_terminal/cli.py</code> exposes <code>get_command_safety(argv)</code> to distinguish strictly <strong>read-only</strong> inspection flags (safe for unattended CI/CD automation with <code>changes_state=False</code>) from interactive sessions and disabled state-changing maintenance verbs.",
                ],
            },
            {
                "id": "cmd-reference",
                "heading": "Command Reference Table",
                "table": (
                    ["Command", "Purpose", "Safety Class"],
                    [
                        ["cat / catx / cct [path]", "Launch CAT interactive terminal in CWD (or explicit path).", "Interactive"],
                        ["cat --version / -v", "Print version (`CAT v1.0.0`) and exit.", "Read-Only"],
                        ["cat --help / -h", "Print CLI help usage and subcommands.", "Read-Only"],
                        ["cat --doctor", "Run non-destructive environment, CWD, and provider health checks.", "Diagnostic"],
                        ["cat --debug", "Print Python executable, OS, CWD, and safety contract report.", "Read-Only"],
                        ["cat --reset", "Clear terminal mouse-tracking / alt-buffer state.", "Safe Utility"],
                        ["cat update --check", "Query GitHub Releases API without mutating files.", "Read-Only"],
                        ["cat update / rollback / repair", "Disabled in public builds to avoid silent mutations.", "State-Changing (Disabled)"],
                        ["cat curl [opts] <url>", "Native HTTP/REST client with colorized JSON and file output.", "GET: Read-Only"],
                        ["cat brew <cmd>", "Cross-platform package bridge (Homebrew / winget / choco / scoop / apt).", "search/doctor: Read-Only"],
                        ["cat sudo <cmd>", "Cross-platform elevation (--status / -v non-destructive checks).", "--status: Read-Only"],
                        ["cat git status", "Inspect current Git branch, remote URL, HEAD, and dirty status.", "Read-Only"],
                    ],
                ),
            },
            {
                "id": "builtin-utils",
                "heading": "Using Built-In `curl`, `brew`, and `sudo`",
                "code": (
                    "bash",
                    "# REST API request via native cat curl\n"
                    "cat curl https://api.github.com/zen\n"
                    "cat-curl -X POST https://httpbin.org/post --json '{\"tool\":\"CAT\"}'\n\n"
                    "# Package bridge audit via native cat brew\n"
                    "cat brew doctor\n"
                    "cat brew search ripgrep\n\n"
                    "# Check privilege state safely via cat sudo\n"
                    "cat sudo --status",
                ),
            },
        ],
    },
    {
        "slug": "configuration",
        "title": "Configuration, Project Rules & Themes",
        "short": "Configuration",
        "summary": "Configuring API keys via environment variables, hierarchical AGENTS.md/CAT.md project instructions, and 61 built-in UI themes.",
        "tags": "config.json AGENTS.md CAT.md themes env variables eco mode",
        "sections": [
            {
                "id": "env-and-runtime",
                "heading": "Environment Variables & Performance Modes",
                "paragraphs": [
                    "Runtime configuration merges user settings in <code>&lt;data_dir&gt;/config.json</code> with environment variables. Secrets and API keys belong strictly in environment variables (never hardcoded into repo files). CAT automatically enables low-overhead rendering (<code>CAT_ECO_MODE=1</code>) on constrained hardware via <code>hardware_analyzer.py</code> or explicit CLI flags.",
                ],
                "code": (
                    "bash",
                    "# Override OS config location cleanly for isolated test profiles\n"
                    "export CCT_DATA_DIR=/tmp/clean-cat-profile\n\n"
                    "# Force eco / performance render modes\n"
                    "catx --eco\n"
                    "catx --performance",
                ),
            },
            {
                "id": "hierarchical-rules",
                "heading": "Hierarchical Rules (`AGENTS.md` / `CAT.md`)",
                "paragraphs": [
                    "<code>calc_terminal/project_rules.py</code> loads user-global and workspace/directory-scoped instruction files (<code>AGENTS.md</code>, <code>CAT.md</code>) using nearest-directory precedence. All untrusted markdown rules are screened against <code>_OVERRIDE_PATTERNS</code> so repository files can never disable security permissions or OS sandboxing.",
                ],
            },
            {
                "id": "theme-system",
                "heading": "61 Terminal Color Themes",
                "paragraphs": [
                    "<code>calc_terminal/theme.py</code> defines <code>_THEMES</code> (61 themes) plus 27 theme aliases spanning dark palettes (Tokyo Night variants), amber phosphor styles, cyber palettes, and high-contrast light palettes (<code>github-light</code>). Switch live anytime using <code>/theme</code>.",
                ],
            },
        ],
    },
    {
        "slug": "providers",
        "title": "AI Providers, Timeout Controls & Offline Ollama",
        "short": "AI Providers",
        "summary": "How CAT integrates 206+ AI providers, handles failover cooldowns, prevents hung streams, and runs locally with Ollama.",
        "tags": "providers aicore model ollama openai anthropic gemini failover timeouts",
        "sections": [
            {
                "id": "provider-scale",
                "heading": "Multi-Provider Adapter System",
                "paragraphs": [
                    "CAT connects to OpenAI, Anthropic, Google Gemini, Groq, OpenRouter, DeepSeek, Ollama, and over 200 additional endpoints registered across <code>calc_terminal/aicore.py</code> (207 entries), <code>calc_terminal/model.py</code> (206 in <code>ALL_PROVIDERS</code>), and <code>calc_terminal/providers/</code>.",
                ],
            },
            {
                "id": "offline-ollama",
                "heading": "Zero-Cost Offline Mode via Ollama",
                "code": (
                    "bash",
                    "# Start Ollama locally and verify available models\n"
                    "ollama serve\n"
                    "ollama pull deepseek-r1:latest\n\n"
                    "# Inside CAT terminal, select local Ollama without cloud API keys\n"
                    "/model ollama/deepseek-r1:latest",
                ),
            },
            {
                "id": "resilience",
                "heading": "Timeouts, Cooldowns & Stream Cancellation",
                "paragraphs": [
                    "As documented in <code>CHANGELOG_v0.7.9.5.md</code>, streaming calls enforce separate connect/idle timeout tuples across size classes (<code>30s</code> simple, <code>60s</code> normal, <code>300s</code> large agent tasks, <code>45s</code> idle silence), 20-second provider failure cooldowns, exponential backoff, and live socket closing when interrupting with <code>Esc</code>/<code>Ctrl+C</code>.",
                ],
            },
        ],
    },
    {
        "slug": "agent-modes",
        "title": "Agent Modes & Permission Boundaries",
        "short": "Agent Modes",
        "summary": "How CAT's six operational modes work together with Ask Every Time, Restricted Patch Review, and Full Access controls.",
        "tags": "modes ask restricted full permissions workflow",
        "sections": [
            {
                "id": "mode-overview",
                "heading": "Six Dedicated Operational Modes",
                "paragraphs": [
                    "CAT prevents context confusion by separating thinking, reading, planning, building, and debugging into six explicit modes recorded immutably on every conversation turn (<code>Turn.mode_snapshot</code> in <code>session.py</code>).",
                ],
                "table": (
                    ["Mode", "Command", "Persona", "Primary Behavior"],
                    [
                        ["Notebook", "/mode notebook", "Qala", "Symbolic equations, reaction balancing, derivations, plots."],
                        ["Research", "/mode research", "Sage", "Web lookups, API verification, cited summaries."],
                        ["Plan", "/mode plan", "Mira", "Architecture mapping and planning without mutating files."],
                        ["Build", "/mode build", "Aria", "Feature authoring, refactors, edits, and tests (default)."],
                        ["Debugger", "/mode debugger", "Dex", "Stack-trace analysis, reproduction, surgical fixes."],
                        ["Agent", "/mode agent", "Nova", "Multi-step tool loops and specialist handoff."],
                    ],
                ),
            },
            {
                "id": "permission-modes",
                "heading": "Three Permission Modes (`permissions.py`)",
                "bullets": [
                    "<strong>🔒 Ask Every Time (<code>ask</code>, default):</strong> Prompts inline before any mutating action (<code>write_files</code>, <code>delete_files</code>, <code>execute_python</code>, <code>shell_commands</code>, <code>install_packages</code>, <code>device_control</code>, <code>browser_automation</code>).",
                    "<strong>🟡 Restricted (<code>restricted</code>):</strong> Converts mutating tool requests into patch-style Accept/Reject inspection gates.",
                    "<strong>🟢 Full Access (<code>full</code>):</strong> Auto-approves configured tool keys with a clear visual badge in the header.",
                ],
            },
        ],
    },
    {
        "slug": "kitties",
        "title": "Kitties & Built-In Agent Specs",
        "short": "Kitties & Agents",
        "summary": "Meet the six Kitties (Qala, Sage, Mira, Aria, Dex, Nova) and CAT's 22 built-in AgentSpecs and orchestration pipeline.",
        "tags": "kitties Qala Sage Mira Aria Dex Nova orchestration AgentSpec",
        "sections": [
            {
                "id": "meet-kitties",
                "heading": "The Six Specialized Kitties",
                "paragraphs": [
                    "Each mode is paired with a named agent persona defined cleanly in <code>calc_terminal/ai_modes.py</code> (<code>KITTIES_META</code> and <code>MODE_META</code>):",
                ],
                "bullets": [
                    "<strong>Qala (Notebook):</strong> Scientific computing companion backed by <code>solver.py</code>, <code>reactionsim.py</code>, <code>atomsim.py</code>, and <code>derivations.py</code>.",
                    "<strong>Sage (Research):</strong> Information gatherer focused on accuracy, API documentation, and citations.",
                    "<strong>Mira (Plan):</strong> Read-only architect focused on design reviews before code touches disk.",
                    "<strong>Aria (Build):</strong> Default software engineer handling clean modular edits and test runs.",
                    "<strong>Dex (Debugger):</strong> Incident responder focused on reproducers and narrow fixes.",
                    "<strong>Nova (Agent):</strong> Autonomous orchestrator able to delegate sub-tasks sequentially across built-in <code>AgentSpec</code>s.",
                ],
            },
            {
                "id": "orchestration",
                "heading": "Sequential Orchestration Over Chaotic Swarms",
                "paragraphs": [
                    "<code>DESIGN_multi_agent_collaboration.md</code> laid down sequential handoffs (for example <code>cat-planner -> cat-coder -> cat-tester -> cat-reviewer</code>) ahead of blind parallel file writes—avoiding merge races and runaway token burn while giving each step clear verification boundaries.",
                ],
            },
        ],
    },
    {
        "slug": "mcp",
        "title": "Model Context Protocol (MCP) Integration",
        "short": "MCP Integration",
        "summary": "Connecting local stdio and remote HTTP MCP servers using CAT's built-in JSON-RPC 2.0 client and 6 presets.",
        "tags": "mcp json-rpc sqlite postgres filesystem git brave presets",
        "sections": [
            {
                "id": "mcp-engine",
                "heading": "Native JSON-RPC 2.0 MCP Client (`calc_terminal/mcp.py`)",
                "paragraphs": [
                    "CAT ships a 575-line MCP runtime supporting both local stdio transports (<code>_LocalTransport</code>) and remote HTTP endpoints (<code>_RemoteTransport</code>) managed via <code>McpSession</code>, <code>connect_server</code>, and <code>call_server_tool</code>.",
                ],
            },
            {
                "id": "mcp-presets",
                "heading": "Six Built-In MCP Presets",
                "table": (
                    ["Preset ID", "Name", "Transport", "Exposed Tools"],
                    [
                        ["mcp-sqlite", "SQLite Database MCP", "local", "read_query, write_query, list_tables, describe_table"],
                        ["mcp-postgres", "PostgreSQL Database MCP", "local", "query, schema, explain"],
                        ["mcp-filesystem", "Filesystem Tools MCP", "local", "read_file, write_file, list_directory, move_file"],
                        ["mcp-git", "Git Repository Engine MCP", "local", "git_status, git_diff, git_log, git_commit"],
                        ["mcp-brave", "Brave Web Search MCP", "remote", "brave_web_search, brave_local_search"],
                        ["mcp-context-stream", "Context Streams MCP", "local", "stream_context, ingest_stream, subscribe_channel"],
                    ],
                ),
            },
        ],
    },
    {
        "slug": "extensions",
        "title": "Extensions, 40 Bundled Skills & VS Code Bridge",
        "short": "Extensions & Skills",
        "summary": "Explore CAT's 40 bundled agent skills, .catxt extension registry, and the VS Code extension (KaziZillani.cat-cli).",
        "tags": "skills extensions catxt vscode vsix marketplace",
        "sections": [
            {
                "id": "bundled-skills",
                "heading": "40 Bundled Agent Skills",
                "paragraphs": [
                    "<code>calc_terminal/skills/builtin/</code> bundles 40 verified <code>SKILL.md</code> skill packages combining 16 third-party open-source ecosystems (attributed cleanly in <code>ATTRIBUTIONS.md</code>) and 24 CAT-native skills covering debugging, code review, testing, security audits, SEO, database design, quantum calculations, and 8085 assembly tooling.",
                ],
            },
            {
                "id": "vscode-companion",
                "heading": "VS Code Companion (`KaziZillani.cat-cli`)",
                "paragraphs": [
                    "The companion VS Code extension (version <code>1.0.0</code> in <code>cat-cli/package.json</code>) integrates CAT directly inside VS Code's integrated terminal and sidebar. Install via Marketplace ID <code>KaziZillani.cat-cli</code> or sideload the archived VSIX package:",
                ],
                "code": (
                    "bash",
                    "# Sideload tracked VSIX archive (verified in Files Library)\n"
                    "code --install-extension cat-cli-0.7.9.vsix",
                ),
            },
        ],
    },
    {
        "slug": "architecture",
        "title": "Interactive Architecture Explorer",
        "short": "Architecture",
        "summary": "Explore every layer of CAT CLI v1.0.0 interactively—from CWD entry and Six Kitties to providers, safety sandboxes, and MCP.",
        "tags": "architecture explorer diagram layers modules calc_terminal",
        "architecture_widget": True,
        "sections": [
            {
                "id": "dependency-direction",
                "heading": "Clean One-Way Dependency Flow",
                "paragraphs": [
                    "<code>ARCHITECTURE_REVIEW_v0.7.4.md</code> established a strict layering rule: UI & CLI frontends (<code>ui/</code>, <code>cli.py</code>, <code>web/</code>) depend on session/orchestration coordinators (<code>agent.py</code>, <code>session.py</code>, <code>eventbus.py</code>), which in turn consume state-free scientific & utility leaf modules (<code>solver.py</code>, <code>reactionsim.py</code>, <code>permissions.py</code>, <code>security_scanner.py</code>).",
                ],
            },
        ],
    },
    {
        "slug": "security",
        "title": "Security, Sandboxing & Secret Hygiene",
        "short": "Security & Privacy",
        "summary": "How CAT guards against prompt injection, isolates secrets across devices, scans generated code via AST, and enforces resource limits.",
        "tags": "security sandbox ast setrlimit secrets privacy prompt injection",
        "sections": [
            {
                "id": "device-isolation",
                "heading": "Zero-Secret Clean Clone Guarantee",
                "paragraphs": [
                    "Cloning <code>kazizillani-oss/CAT_v1.0</code> ships source code and curated non-secret config templates only. Personal logs, local SQLite databases, and API tokens stay strictly outside the repo inside your local OS app-data folder.",
                ],
            },
            {
                "id": "ast-and-rlimit",
                "heading": "AST Code Scanner & OS Sandbox",
                "bullets": [
                    "<strong>Static AST Scanner (<code>security_scanner.py</code>):</strong> Parses Python snippets for risky imports (<code>os</code>, <code>subprocess</code>, <code>socket</code>, <code>pickle</code>), dynamic execution (<code>eval</code>, <code>exec</code>), and dunder sandbox escapes (<code>__globals__</code>, <code>__subclasses__</code>).",
                    "<strong>POSIX Sandbox (<code>sandbox.py</code>):</strong> Applies real kernel <code>resource.setrlimit</code> caps (CPU, address space, process count) on Linux/macOS and transparently communicates timeout-only bounds on Windows without overclaiming isolation.",
                    "<strong>Untrusted Rule Screening:</strong> <code>project_rules.py</code> sanitizes rule injection phrases before prompts reach any model.",
                ],
            },
        ],
    },
    {
        "slug": "troubleshooting",
        "title": "Troubleshooting Common Issues",
        "short": "Troubleshooting",
        "summary": "Fixes for pip SSL certificate errors, PowerShell `cat` alias shadowing, missing PATH entries, and provider timeouts.",
        "tags": "troubleshooting ssl certificate powershell alias path doctor",
        "sections": [
            {
                "id": "ssl-verify",
                "heading": "Fix 1 · `pip` SSL `CERTIFICATE_VERIFY_FAILED`",
                "paragraphs": [
                    "If <code>pip install cct-cli</code> fails due to a missing CA bundle (common on fresh macOS python.org installs or corporate proxies), refresh certificates cleanly:",
                ],
                "code": (
                    "bash",
                    "# Universal pip trust bootstrap\n"
                    "python -m pip install --upgrade pip --trusted-host pypi.org --trusted-host files.pythonhosted.org\n\n"
                    "# macOS python.org certificate installer\n"
                    "\"/Applications/Python 3.12/Install Certificates.command\"",
                ),
            },
            {
                "id": "ps-alias",
                "heading": "Fix 2 · PowerShell `cat` Runs `Get-Content` Instead of CAT",
                "paragraphs": [
                    "PowerShell reserves the un-suffixed word <code>cat</code> as a built-in alias for <code>Get-Content</code>. Either launch via <code>catx</code> / <code>cat.exe</code> or run CAT's profile helper:",
                ],
                "code": (
                    "powershell",
                    "catx --version\n"
                    "# Or repair PowerShell profile integration:\n"
                    "catx --fix-powershell",
                ),
            },
            {
                "id": "doctor-check",
                "heading": "Fix 3 · Run Built-In Read-Only Diagnostics",
                "code": (
                    "bash",
                    "catx --doctor\n"
                    "catx --debug",
                ),
            },
        ],
    },
    {
        "slug": "faq",
        "title": "Frequently Asked Questions (FAQ)",
        "short": "FAQ",
        "summary": "Answers to common questions about PyPI naming (cct-cli), PowerShell aliases, offline Ollama, app-data privacy, and final v1.0.0 status.",
        "tags": "faq questions cct-cli final release offline privacy",
        "faq_widget": True,
        "sections": [],
    },
]
