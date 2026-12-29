"""
CAT — global command-line entry point (`cat`).

This module is what the installed console script calls:

    cat = calc_terminal.cli:main

It makes CAT launchable from any working directory (no `python main.py`,
no need to be inside the source repository), supports normal CLI
behavior (`--help`, `--version`, an optional project/workspace path),
and then hands off to the exact same launch flow the classic
`python main.py` used: fallback REPL when Textual/attached-terminal
aren't available, primary chat UI otherwise.
"""

import argparse
import os
import pathlib
import re
import sys

if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stdin, "reconfigure"):
            sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


# -----------------------------------------------------------------------------
# Command-safety contract constants
# -----------------------------------------------------------------------------
SAFETY_READ_ONLY = "read-only"
SAFETY_STATE_CHANGING = "state-changing"
SAFETY_INTERACTIVE = "interactive"

CAT_GITHUB_REPO = "kazizillani-oss/CAT_v1.0"
CAT_RELEASES_API_URL = f"https://api.github.com/repos/{CAT_GITHUB_REPO}/releases/latest"


def get_command_safety(argv=None) -> dict:
    """Classifies CLI arguments under the centralized command-safety contract.

    Returns a dict with:
      classification: "read-only" | "state-changing" | "interactive"
      safe_to_automate: bool
      changes_state: bool | None
      reason: str
    """
    args = list(sys.argv[1:] if argv is None else argv)

    # 1. READ-ONLY / SAFE TO AUTOMATE
    if args in (["--version"], ["-v"], ["version"]):
        return {
            "classification": SAFETY_READ_ONLY,
            "safe_to_automate": True,
            "changes_state": False,
            "reason": "Prints CAT version information and exits without modifying state.",
        }

    if args in (["--debug"], ["debug"]):
        return {
            "classification": SAFETY_READ_ONLY,
            "safe_to_automate": True,
            "changes_state": False,
            "reason": "Prints read-only runtime diagnostics and exits without modifying state.",
        }

    if len(args) >= 2 and args[0] in ("update", "--update") and args[1] in ("--check", "check"):
        return {
            "classification": SAFETY_READ_ONLY,
            "safe_to_automate": True,
            "changes_state": False,
            "reason": "Queries remote release metadata to check for updates without installing or modifying files.",
        }

    if args in (["--help"], ["-h"], ["help"]):
        return {
            "classification": SAFETY_READ_ONLY,
            "safe_to_automate": True,
            "changes_state": False,
            "reason": "Displays command-line help documentation and exits without modifying state.",
        }

    if args and args[0] in ("mascot", "--mascot", "mascots", "--mascots"):
        return {
            "classification": SAFETY_READ_ONLY,
            "safe_to_automate": True,
            "changes_state": False,
            "reason": "Launches the interactive Page Mascot studio in Fatty CAT.",
        }

    # 2. STATE-CHANGING / NOT SAFE FOR UNATTENDED AUTOMATION
    if args and args[0] in ("update", "--update"):
        return {
            "classification": SAFETY_STATE_CHANGING,
            "safe_to_automate": False,
            "changes_state": True,
            "reason": "Update operation modifies installation files, binary executables, or configurations.",
        }

    if args and args[0] in ("rollback", "--rollback"):
        return {
            "classification": SAFETY_STATE_CHANGING,
            "safe_to_automate": False,
            "changes_state": True,
            "reason": "Rollback operation reverts installation or workspace state to a prior snapshot.",
        }

    if args and args[0] in ("repair", "--repair"):
        return {
            "classification": SAFETY_STATE_CHANGING,
            "safe_to_automate": False,
            "changes_state": True,
            "reason": "Repair operation repairs or modifies filesystem permissions, directory structures, or configurations.",
        }

    if args and args[0] in ("models", "--models") and len(args) == 1:
        pass
    elif args and args[0] in (
        "command-center", "command_center", "rules", "--rules"
    ):
        return {
            "classification": SAFETY_READ_ONLY,
            "safe_to_automate": True,
            "changes_state": False,
            "reason": f"Read-only query of CAT {args[0]}.",
        }
    elif args and args[0] in (
        "agents", "agent", "missions", "mission", "storage", "integrations", "integration",
        "doctor", "--doctor", "hardware", "--hardware", "lab", "--lab",
        "benchmark", "benchmarks", "--benchmark", "model", "--model",
        "dataset", "datasets", "--dataset", "experiment", "experiments", "--experiment",
        "graph", "--graph", "workflows", "--workflows", "remote", "--remote",
        "worktrees", "--worktrees", "hooks", "--hooks"
    ):
        if len(args) == 1 or args[1] in ("list", "ls", "search", "status", "path", "info", "view", "open", "gpu", "cpu", "memory", "summary", "tree", "devices", "history", "export", "diff", "impact", "--json"):
            return {
                "classification": SAFETY_READ_ONLY,
                "safe_to_automate": True,
                "changes_state": False,
                "reason": f"Read-only query of CAT {args[0]} state.",
            }
        return {
            "classification": SAFETY_STATE_CHANGING,
            "safe_to_automate": False,
            "changes_state": True,
            "reason": f"Modifies CAT {args[0]} state.",
        }

    if args and args[0] in ("backup", "restore", "import", "export"):
        return {
            "classification": SAFETY_STATE_CHANGING,
            "safe_to_automate": False,
            "changes_state": True,
            "reason": f"State-changing CAT {args[0]} operation.",
        }

    if args and args[0] in ("curl", "--curl"):
        is_write = any(a in ("-d", "--data", "--data-raw", "--data-ascii", "--json", "-F", "--form") for a in args) or any(
            args[i] in ("-X", "--request") and i + 1 < len(args) and args[i + 1].upper() in ("POST", "PUT", "DELETE", "PATCH")
            for i in range(len(args))
        )
        if is_write:
            return {
                "classification": SAFETY_STATE_CHANGING,
                "safe_to_automate": False,
                "changes_state": True,
                "reason": "HTTP state-changing request via built-in CAT curl.",
            }
        return {
            "classification": SAFETY_READ_ONLY,
            "safe_to_automate": True,
            "changes_state": False,
            "reason": "HTTP read-only request via built-in CAT curl.",
        }

    if args and args[0] in ("brew", "--brew"):
        if len(args) == 1 or (len(args) > 1 and args[1] in ("list", "ls", "search", "info", "doctor", "cat", "config")):
            return {
                "classification": SAFETY_READ_ONLY,
                "safe_to_automate": True,
                "changes_state": False,
                "reason": "Read-only query of CAT brew packages and system state.",
            }
        return {
            "classification": SAFETY_STATE_CHANGING,
            "safe_to_automate": False,
            "changes_state": True,
            "reason": "Modifies system packages via CAT brew.",
        }

    if args and args[0] in ("sudo", "--sudo"):
        if len(args) > 1 and args[1] in ("--status", "-v", "--validate"):
            return {
                "classification": SAFETY_READ_ONLY,
                "safe_to_automate": True,
                "changes_state": False,
                "reason": "Read-only check of administrative privilege status.",
            }
        return {
            "classification": SAFETY_STATE_CHANGING,
            "safe_to_automate": False,
            "changes_state": True,
            "reason": "Administrative privilege elevation operation.",
        }

    # 3. INTERACTIVE / WORKSPACE / COMPLEX COMMANDS
    return {
        "classification": SAFETY_INTERACTIVE,
        "safe_to_automate": False,
        "changes_state": None,
        "reason": "Interactive TUI session, workspace launcher, or interactive subsystem requiring user control.",
    }


def _usage(prog: str = None) -> str:
    if not prog:
        raw_prog = os.path.basename(sys.argv[0] if sys.argv else "cat").lower()
        prog = "cct" if "cct" in raw_prog else "cat"
    alt_prog = "cat" if prog == "cct" else "cct"

    return (
        f"usage: {prog} [path] [options]\n"
        "\n"
        f"CAT CLI v{_version()} \u2014 Coding Agent Terminal / terminal AI coding agent.\n"
        "Protected by Fomoji authentication — no valid Fomoji identity = no access.\n"
        "\n"
        "positional arguments:\n"
        "  path            project/workspace directory to open (defaults to\n"
        "                  the current working directory)\n"
        "\n"
        "options:\n"
        "  -h, --help      show this help message and exit\n"
        "  -v, --version   print the CAT version and exit\n"
        "  --debug         display read-only runtime diagnostics and environment info\n"
        "  --eco           run in Eco Mode (power-saving, optimized for screen recording/low-end PCs)\n"
        "  --low-end       alias for --eco (throttled animations, minimal GPU draws)\n"
        "  --doctor        diagnose the CLI install (PATH, launcher,\n"
        "  push [msg]      stage intended files, create verified commit and push to GitHub\n"
        "  publish [msg]   same as push — synchronized GitHub update workflow\n"
        "  update --check  check for newer releases from official GitHub repository\n"
        "  --auth <cmd>    Fomoji auth: status | login | logout | whoami\n"
        "  browse, open, view [target]  open CAT Browser at URL, local file (PDF/image/doc), or page\n"
        "  terminal, cli   launch native CAT CLI interactive terminal\n"
        "  fomoji          open Fomoji Identity Portal in CAT Browser\n"
        "  viewer [file]   open Document & Media Viewer in CAT Browser\n"
        "  workspace, web  launch CAT Workspace in CAT Browser (starts server on :8765)\n"
        "  server          start CAT Workspace server in foreground (:8765)\n"
        "  vision          CAT Vision commands: start | stop | pause | analyze | screenshot | clear\n"
        "  models          dynamic AI models: [--provider <id>] [--new] [--updated] [--deprecated] [refresh]\n"
        "  providers       manage AI providers: list | audit | refresh | status | test | backup\n"
        "  offline         activate Emergency Local Mode (zero cloud, Ollama local only)\n"
        "  agents, agent   manage AI agents: list | search | create | edit | delete | run | status\n"
        "  missions        persistent missions & tasks: list | create | open | pause | resume\n"
        "  storage         user file storage & health: status | path | open | clean\n"
        "  backup, restore local backup & restore of user state\n"
        "  integrations    external platform & tool integrations: list | status | connect\n"
        "  import, export  import/export portable .cat files (agents, missions)\n"
        "  extensions      manage extensions: list | info | install | uninstall | update | enable | disable\n"
        "  skills          manage Kitty skills: list | info\n"
        "  commands        custom CLI commands: list\n"
        "  command-center  live operational snapshot (agents, processes, checkpoints, cost) [--json]\n"
        "  graph           project intelligence graph: summary | tree | impact <file> | --html [out] [--json]\n"
        "  workflows       DAG workflow studio: list | history | run <id> | export <id> [--json]\n"
        "  remote          localhost encrypted remote bridge: status | devices | pair [name] | revoke <id> [--json]\n"
        "  rules           inspect hierarchical AGENTS.md / CAT.md / .cat/rules files [--json]\n"
        "  worktrees       manage Git worktrees: list | create <kitty> | diff <branch> | remove <path> | merge <branch>\n"
        "  hooks           manage lifecycle hooks: list | history | load | trust <id> [--json]\n"
        "  curl [options] <url>  HTTP/REST client: GET, POST, headers, json, output download\n"
        "  brew <subcommand>     package manager & formula bridge: install, list, search, doctor\n"
        "  sudo <command>        execute commands with elevated administrator privileges\n"
        "\n"
        "Automation safety:\n"
        "  Read-only (safe to automate):\n"
        f"    {prog} --version\n"
        f"    {prog} --debug\n"
        f"    {prog} update --check\n"
        "\n"
        "  State-changing (not safe for unattended automation):\n"
        f"    {prog} update\n"
        f"    {prog} rollback\n"
        f"    {prog} repair\n"
        "\n"
        "  State-changing commands should not be run unattended unless the caller\n"
        "  explicitly provides its own approval/control mechanism.\n"
        f"  (The exact same safety contract applies to '{alt_prog}'.)\n"
        "\n"
        "examples:\n"
        f"  {prog}                 open CAT in the current directory\n"
        f"  {prog} .               same as above\n"
        f"  {prog} my-project      open CAT with my-project as the workspace\n"
        f"  {prog} /path/to/proj   open CAT with an absolute workspace path\n"
        f"  {prog} --debug         view read-only system and runtime diagnostics\n"
        f"  {prog} update --check  check for available releases\n"
        f"  {prog} --auth login    pair this device with your Fomoji identity\n"
        f"  {prog} --auth status   check Fomoji session\n"
        f"  {prog} models          list dynamically registered AI models\n"
        f"  {prog} lab             open CAT Lab AI experimentation studio & benchmark hub\n"
        f"  {prog} benchmark list  list and run standardized AI benchmarks\n"
        f"  {prog} model list      inspect registered models and check hardware compatibility\n"
        f"  {prog} dataset list    view and inspect local training and eval datasets\n"
        f"  {prog} experiment list track and reproduce machine learning experiments\n"
        f"  {prog} hardware        inspect hardware accelerators, CUDA, PyTorch, and VRAM\n"
        f"  {prog} fatty           launch Fatty CAT (opens browser + starts server)\n"
        f"  {prog} browse https://example.com   open CAT Browser at a URL\n"
        f"  {prog} terminal                     launch native CAT CLI interactive terminal\n"
        f"  {prog} fomoji                       launch Fomoji Portal in CAT Browser\n"
        f"  {prog} curl https://api.github.com/zen  execute HTTP GET via built-in CAT curl\n"
        f"  {prog} brew doctor                  audit local toolchains and package managers\n"
        f"  {prog} brew install node            install software packages via CAT brew bridge\n"
        f"  {prog} sudo whoami                  run command with administrative privileges\n"
    )


def _version():
    """Best-effort version: source-tree constant first (reflects active code
    and beta releases), then installed-distribution metadata, then static fallback."""
    try:
        from .identity import APP_VERSION
        if APP_VERSION:
            return APP_VERSION
    except Exception:
        pass
    for dist in ("cct-cli", "cat-cli", "cct-ai-ide", "cct"):
        try:
            from importlib.metadata import version as _dist_version
            return _dist_version(dist)
        except Exception:
            continue
    try:
        from .identity import APP_VERSION
        return APP_VERSION
    except Exception:
        pass
    try:
        from .app import VERSION
        return VERSION
    except Exception:
        return "1.0.0"


def _format_context(ctx: int) -> str:
    if not ctx or ctx <= 0:
        return "-"
    if ctx >= 1_000_000:
        val = f"{ctx / 1_000_000:.2f}".rstrip("0").rstrip(".")
        return f"{val}M"
    if ctx >= 1000:
        return f"{ctx // 1000}K"
    return str(ctx)


def _models_cli(argv: list[str]) -> int:
    """Full-featured CAT Model Center CLI: list, search, info, install, remove, benchmark, recommend."""
    args = argv[1:]
    sub = args[0].lower() if args else "list"

    if sub in ("--help", "-h", "help"):
        print("Usage: cat models [command] [options]")
        print("\nCommands:")
        print("  list (default)      List available models with device compatibility")
        print("  search <query>      Search models by name, family, capability, or category")
        print("  info <name>         Detailed model specs, hardware analysis & benchmarks")
        print("  install <name>      Download / pull model into local Ollama engine")
        print("  remove <name>       Delete local model from Ollama engine")
        print("  benchmark [name]    Run benchmark suite on model, or view leaderboard")
        print("  recommend           Device-specific model recommendations based on hardware")
        print("  refresh             Discover live models from active cloud/local providers")
        print("\nOptions:")
        print("  --category <cat>    Filter by category (coding, reasoning, vision, small, large)")
        print("  --provider <id>     Filter models by provider (ollama, openai, anthropic, etc.)")
        print("  --new, -n           Show newly discovered models")
        return 0

    from .hardware_analyzer import HardwareAnalyzer
    from .compatibility_engine import ModelCompatibilityEngine
    from .benchmark_system import CATBenchmarkSystem
    import calc_terminal.ollama_catalog as catalog
    import calc_terminal.ollama_download as ollama

    # Dynamic sync with local Ollama if running
    installed_local = []
    if ollama.is_ollama_running():
        installed_local = ollama.installed_models()
        catalog.register_installed_models(installed_local)

    # 1. RECOMMEND COMMAND
    if sub in ("recommend", "rec", "hardware"):
        print("=" * 72)
        print("          CAT HARDWARE ANALYZER & MODEL RECOMMENDATION ENGINE")
        print("=" * 72)
        engine = ModelCompatibilityEngine()
        recs = engine.recommend_models(catalog.all_models(include_dynamic=True))
        prof = engine.profile

        print(f"  System CPU  : {prof.cpu_model} ({prof.cpu_threads} threads)")
        print(f"  System RAM  : {prof.ram_total_gb:.1f} GB ({prof.ram_available_gb:.1f} GB available)")
        if prof.has_gpu:
            print(f"  GPU Compute : {prof.gpu_name} ({prof.vram_gb:.1f} GB VRAM via {prof.gpu_backend})")
        else:
            print("  GPU Compute : None detected (CPU / System RAM execution)")
        print(f"  AI Capability: {prof.local_ai_tier.value}")
        print("-" * 72)

        for cat_name, title in [
            ("best_coding", "Recommended for Coding & Software Engineering:"),
            ("best_reasoning", "Recommended for Complex Reasoning & Math:"),
            ("best_fast", "Recommended for Fast On-Device Chat & Autocomplete:"),
        ]:
            print(f"\n  {title}")
            m_list = recs.get(cat_name, [])
            if not m_list:
                print("    (No specific model found in catalog)")
            for item in m_list[:3]:
                m = item["model"]
                c = item["compat"]
                inst = " [INSTALLED]" if m["name"] in installed_local else ""
                print(f"    * {m['name']:<24} {c.tier_label_ascii:<16} | {m['desc']}{inst}")

        print("\n" + "=" * 72)
        return 0

    # 2. SEARCH COMMAND
    if sub in ("search", "find"):
        query = args[1] if len(args) > 1 else ""
        if not query:
            print("Usage: cat models search <query>")
            return 1
        matches = catalog.search_models(query=query)
        print(f"\nCAT Model Search for '{query}' ({len(matches)} results):\n")
        engine = ModelCompatibilityEngine()
        header = f"{'Model Name':<28} | {'Params':<8} | {'Size':<8} | {'Compatibility':<16} | {'Installed'}"
        print(header)
        print("-" * len(header))
        for m in matches[:25]:
            compat = engine.evaluate(m)
            inst = "YES" if m["name"] in installed_local else "-"
            print(f"{m['name']:<28} | {m.get('params','?'):<8} | {m.get('size_gb',0):.1f} GB  | {compat.tier_label_ascii:<16} | {inst}")
        return 0

    # 3. INFO COMMAND
    if sub in ("info", "inspect", "show"):
        name = args[1] if len(args) > 1 else ""
        if not name:
            print("Usage: cat models info <model_name>")
            return 1
        m = catalog.get_model(name)
        if not m:
            # Fallback to local inspect
            m = {"name": name, "params": "Unknown", "size_gb": 4.0, "family": "unknown", "desc": "Custom model", "context": 8192, "caps": ["chat"]}

        engine = ModelCompatibilityEngine()
        compat = engine.evaluate(m)
        bench = CATBenchmarkSystem()
        bench_score = bench.get_score_for_model(name)

        print("=" * 72)
        print(f"                      MODEL INFO: {m['name']}")
        print("=" * 72)
        print(f"  Family          : {m.get('family', 'Unknown')}")
        print(f"  Parameters      : {m.get('params', 'Unknown')}")
        print(f"  Disk Size       : {m.get('size_gb', 0):.1f} GB")
        print(f"  Context Window  : {m.get('context', 8192)} tokens")
        print(f"  Capabilities    : {', '.join(m.get('caps', []))}")
        print(f"  Description     : {m.get('desc', '')}")
        print("-" * 72)
        print("  DEVICE COMPATIBILITY ANALYSIS:")
        print(f"    Rating        : {compat.tier_label_ascii}")
        print(f"    Total Memory  : {compat.total_memory_gb:.1f} GB (Weights: {compat.weights_gb:.1f} GB, KV Cache: {compat.kv_cache_gb:.1f} GB)")
        print(f"    VRAM Usage    : {compat.vram_used_gb:.1f} GB")
        print(f"    RAM Offload   : {compat.ram_offload_gb:.1f} GB")
        print(f"    Est. Speed    : {compat.estimated_tps:.1f} tokens/sec")
        print(f"    Summary       : {compat.summary}")
        if compat.details:
            for d in compat.details:
                print(f"    * {d}")
        print("-" * 72)
        print("  BENCHMARK SCORES & METRICS:")
        if bench_score:
            src = bench_score.source.value if hasattr(bench_score.source, "value") else str(bench_score.source)
            print(f"    Source Attribution : [{src}]")
            print(f"    Overall Score      : {bench_score.overall:5.1f} / 100")
            print(f"    Coding Capability  : {bench_score.coding:5.1f} / 100")
            print(f"    Reasoning & Math   : {bench_score.reasoning:5.1f} / 100")
            print(f"    Tool Use Execution : {bench_score.tool_use:5.1f} / 100")
            print(f"    Agentic Tasks      : {bench_score.agent_tasks:5.1f} / 100")
            print(f"    Inference Speed    : {bench_score.speed:5.1f} / 100")
            print(f"    Stability & Context: {bench_score.stability:5.1f} / 100")
        else:
            print("    No CAT benchmarks recorded for this model yet.")
            print(f"    Run `cat models benchmark {m['name']}` to benchmark on this machine.")
        print("=" * 72)
        return 0

    # 4. INSTALL / PULL COMMAND
    if sub in ("install", "pull", "get", "download"):
        name = args[1] if len(args) > 1 else ""
        if not name:
            print("Usage: cat models install <model_name>")
            return 1
        if not ollama.is_ollama_running():
            print("Error: Local Ollama service is not running. Please start Ollama first.", file=sys.stderr)
            return 1
        print(f"Pulling model '{name}' from Ollama library...")
        ok, msg = ollama.pull_model(name)
        if ok:
            print(f"Successfully installed '{name}'.")
            return 0
        else:
            print(f"Failed to install '{name}': {msg}", file=sys.stderr)
            return 1

    # 5. REMOVE / DELETE COMMAND
    if sub in ("remove", "delete", "rm"):
        name = args[1] if len(args) > 1 else ""
        if not name:
            print("Usage: cat models remove <model_name>")
            return 1
        if not ollama.is_ollama_running():
            print("Error: Local Ollama service is not running.", file=sys.stderr)
            return 1
        print(f"Removing model '{name}' from local Ollama...")
        ok, msg = ollama.delete_model(name)
        if ok:
            print(f"Successfully removed '{name}'.")
            return 0
        else:
            print(f"Failed to remove '{name}': {msg}", file=sys.stderr)
            return 1

    # 6. BENCHMARK COMMAND
    if sub in ("benchmark", "bench"):
        bench = CATBenchmarkSystem()
        if len(args) > 1 and not args[1].startswith("-"):
            name = args[1]
            print(f"Running CAT Benchmark Suite on model '{name}'...")
            res = bench.run_full_benchmark(name)
            print(f"\nBenchmark Complete for '{name}':")
            for cat_k, score in res.items():
                print(f"  - {cat_k:<16} : {score.score:.1f}/100 [{score.source}]")
            return 0
        else:
            print(bench.format_leaderboard())
            print("\nTo benchmark a specific model: cat models benchmark <name>")
            return 0

    # 7. LIST COMMAND (DEFAULT)
    # Parse options: --category, --provider, refresh
    cat_filter = None
    provider_filter = None
    state_filter = None
    refresh_requested = False

    i = 0
    while i < len(args):
        a = args[i]
        if a in ("--category", "-c") and i + 1 < len(args):
            cat_filter = args[i + 1]
            i += 2
        elif a in ("--provider", "-p") and i + 1 < len(args):
            provider_filter = args[i + 1]
            i += 2
        elif a in ("--new", "-n"):
            state_filter = "new"
            i += 1
        elif a in ("refresh", "--refresh", "-r"):
            refresh_requested = True
            i += 1
        elif a in ("list",):
            i += 1
        else:
            if not cat_filter and a in catalog.categories():
                cat_filter = a
            i += 1

    if refresh_requested:
        print("Refreshing models from AI providers and local engine...")
        try:
            from .providers.discovery_manager import get_discovery_manager
            dm = get_discovery_manager()
            res = dm.discover_all(timeout=6.0)
            total_discovered = sum(len(m) for m in res.values())
            print(f"Discovery complete: {total_discovered} models found across {len(res)} providers.\n")
        except Exception as e:
            print(f"cat models: refresh note: {e}", file=sys.stderr)

    # If provider specified, query dynamic registry
    if provider_filter and provider_filter != "ollama":
        try:
            from .models.dynamic_registry import get_dynamic_registry
            reg = get_dynamic_registry()
            models = reg.list_models(provider=provider_filter, state=state_filter)
            print(f"CAT Dynamic Model Registry ({len(models)} models for provider '{provider_filter}'):\n")
            header = f"{'Provider':<14} | {'Model ID':<34} | {'Context':<8} | {'State':<10} | {'Capabilities'}"
            print(header)
            print("-" * len(header))
            for m in models:
                caps = ", ".join(m.capabilities[:4])
                ctx = _format_context(m.context_window)
                print(f"{m.provider:<14} | {m.model_id:<34} | {ctx:<8} | {m.availability_state:<10} | {caps}")
            return 0
        except Exception as e:
            print(f"cat models: failed to query registry: {e}", file=sys.stderr)
            return 1

    engine = ModelCompatibilityEngine()
    models_to_display = catalog.search_models(category=cat_filter)
    title_suffix = f" [Category: {cat_filter}]" if cat_filter else ""
    print(f"CAT Local & Curated Models ({len(models_to_display)} models){title_suffix}:\n")

    header = f"{'Model Name':<28} | {'Params':<8} | {'Size':<8} | {'Compatibility':<16} | {'Status'}"
    print(header)
    print("-" * len(header))

    for m in models_to_display:
        compat = engine.evaluate(m)
        is_inst = m["name"] in installed_local
        status_str = "INSTALLED" if is_inst else "Available"
        print(f"{m['name']:<28} | {m.get('params','?'):<8} | {m.get('size_gb',0):.1f} GB  | {compat.tier_label_ascii:<16} | {status_str}")

    print("\nCommands:")
    print("  cat models recommend        Get hardware-tailored recommendations")
    print("  cat models info <name>      Inspect model memory footprint & details")
    print("  cat models install <name>   Download model into local Ollama engine")
    print("  cat models benchmark        View standard benchmark leaderboard")
    return 0


def _providers_cli(argv: list[str]) -> int:
    args = argv[1:]
    sub = args[0] if args else "list"

    if sub in ("--help", "-h", "help"):
        print("Usage: cat providers [command]")
        print("\nCommands:")
        print("  status          Real-time provider health, latencies & backup failover pool")
        print("  backup          Manage dynamic backup provider pool (list|add|remove|reorder|toggle|test)")
        print("  test [id]       Test connectivity, models, and response latency for a provider")
        print("  list (default)  List all registered providers and model counts")
        print("  audit           Comprehensive audit of providers, model coverage & status")
        print("  refresh         Trigger parallel model discovery across all providers")
        return 0

    if sub in ("status", "health"):
        try:
            from .resilience.health_monitor import get_health_monitor
            from .providers import provider_manager as pm
            from . import aicore
            mon = get_health_monitor()
            prim = aicore.load_config() or {}
            p_prov = prim.get("provider", "Not configured")
            p_model = prim.get("model", "")
            p_badge, p_label = mon.get_status_badge(p_prov, p_model)
            p_health = mon.get_health(p_prov, p_model)
            p_lat = f"{p_health.latency_ms}ms" if p_health.latency_ms else "—"

            print("=" * 74)
            print("                 CAT AI PROVIDER RESILIENCE & HEALTH REPORT")
            print("=" * 74)
            print("  PRIMARY PROVIDER:")
            print(f"    {p_badge} {p_prov:<16} model: {p_model:<22} [{p_label}]  latency: {p_lat}")
            print("-" * 74)
            print("  BACKUP PROVIDERS (Automatic Failover Pool):")
            backups = pm.load_backup_providers()
            if not backups:
                print("    No backup providers configured. Use `cat providers backup add <provider>`")
            else:
                print(f"    {'#':<3} | {'Provider':<14} | {'Model':<22} | {'Health / Status':<16} | {'State'}")
                print("    " + "-" * 68)
                for i, b in enumerate(backups):
                    bp = b.get("provider", "?")
                    bm = b.get("model", "?")
                    glyph, lbl = mon.get_status_badge(bp, bm)
                    en = "✓ Enabled" if b.get("enabled", True) else "✗ Disabled"
                    b_health = mon.get_health(bp, bm)
                    lat_str = f" ({b_health.latency_ms}ms)" if b_health.latency_ms else ""
                    stat_str = f"{glyph} {lbl}{lat_str}"
                    print(f"    {i+1:<3} | {bp:<14} | {bm:<22} | {stat_str:<16} | {en}")
            print("=" * 74)
            print("Commands: cat providers test [id] | cat providers backup [list|add|remove|reorder]")
            return 0
        except Exception as e:
            print(f"cat providers status: error: {e}", file=sys.stderr)
            return 1

    elif sub in ("test", "check"):
        try:
            from .providers import provider_manager as pm
            target = args[1] if len(args) > 1 else ""
            if not target:
                from . import aicore
                cfg = aicore.load_config() or {}
                target = cfg.get("provider", "")
                model = cfg.get("model", "")
            else:
                target = target.strip().lower()
                # Find configured backup or default
                backups = pm.load_backup_providers()
                matched = next((b for b in backups if b.get("provider", "").lower() == target), None)
                if matched:
                    cfg = dict(matched)
                    model = cfg.get("model", "")
                else:
                    cfg = {"provider": target, "model": "default"}
                    model = "default"

            if not target:
                print("cat providers test: specify a provider (e.g. `cat providers test groq` or `cat providers test ollama`)")
                return 1

            print(f"Testing provider '{target}' ({model})...")
            ok, msg, models = pm.test_provider_connectivity(cfg)
            status = "READY" if ok else "FAILED"
            glyph = "✓" if ok else "✗"
            print(f"  {glyph} Status: {status}")
            print(f"  Details: {msg}")
            if models:
                disp_models = models[:6]
                print(f"  Models detected: {len(models)} ({', '.join(disp_models)}{'...' if len(models) > 6 else ''})")
            return 0 if ok else 1
        except Exception as e:
            print(f"cat providers test: error: {e}", file=sys.stderr)
            return 1

    elif sub == "backup":
        try:
            from .providers import provider_manager as pm
            b_cmd = args[1] if len(args) > 1 else "list"

            if b_cmd in ("list", "ls"):
                backups = pm.load_backup_providers()
                print(f"CAT Backup Provider Pool ({len(backups)} configured):")
                print(f"  {'#':<3} | {'Provider':<16} | {'Model':<24} | {'Status':<12} | {'State'}")
                print("  " + "-" * 66)
                for i, b in enumerate(backups):
                    bp = b.get("provider", "?")
                    bm = b.get("model", "?")
                    st = b.get("status", "disconnected")
                    en = "Enabled" if b.get("enabled", True) else "Disabled"
                    print(f"  {i+1:<3} | {bp:<16} | {bm:<24} | {st:<12} | {en}")
                print("\nSubcommands:")
                print("  cat providers backup add <provider> [model]")
                print("  cat providers backup remove <index_or_provider>")
                print("  cat providers backup reorder <from_1_based> <to_1_based>")
                print("  cat providers backup enable <index_or_provider>")
                print("  cat providers backup disable <index_or_provider>")
                print("  cat providers backup test [index_or_provider]")
                return 0

            elif b_cmd == "add":
                if len(args) < 3:
                    print("Usage: cat providers backup add <provider> [model]")
                    return 1
                prov = args[2].strip().lower()
                model = args[3].strip() if len(args) > 3 else ("llama3.3" if prov == "ollama" else "default")
                entry = {
                    "provider": prov,
                    "model": model,
                    "enabled": True,
                    "api_style": "ollama" if prov == "ollama" else "openai",
                    "base_url": "http://localhost:11434" if prov == "ollama" else "",
                }
                ok = pm.add_backup_provider(entry)
                if ok:
                    print(f"✓ Added '{prov}' ({model}) to backup pool.")
                    return 0
                print(f"✗ Failed to add '{prov}' to backup pool.", file=sys.stderr)
                return 1

            elif b_cmd in ("remove", "rm", "delete"):
                if len(args) < 3:
                    print("Usage: cat providers backup remove <index_or_provider>")
                    return 1
                target = args[2].strip()
                if target.isdigit():
                    target_idx = int(target) - 1
                    ok = pm.remove_backup_provider(target_idx)
                else:
                    ok = pm.remove_backup_provider(target)
                if ok:
                    print(f"✓ Removed backup provider '{args[2]}'.")
                    return 0
                print(f"✗ Backup provider '{args[2]}' not found.", file=sys.stderr)
                return 1

            elif b_cmd in ("reorder", "move"):
                if len(args) < 4:
                    print("Usage: cat providers backup reorder <from_1_based> <to_1_based>")
                    return 1
                try:
                    f_idx = int(args[2]) - 1
                    t_idx = int(args[3]) - 1
                    ok = pm.reorder_backup_provider(f_idx, t_idx)
                    if ok:
                        print(f"✓ Reordered backup priority position {args[2]} → {args[3]}.")
                        return 0
                    print("✗ Invalid index specified.", file=sys.stderr)
                    return 1
                except ValueError:
                    print("✗ Indices must be integers.", file=sys.stderr)
                    return 1

            elif b_cmd in ("enable", "disable"):
                if len(args) < 3:
                    print(f"Usage: cat providers backup {b_cmd} <index_or_provider>")
                    return 1
                target = args[2].strip()
                enabled = (b_cmd == "enable")
                if target.isdigit():
                    target_idx = int(target) - 1
                    ok = pm.set_backup_provider_enabled(target_idx, enabled)
                else:
                    ok = pm.set_backup_provider_enabled(target, enabled)
                if ok:
                    print(f"✓ {b_cmd.capitalize()}d backup provider '{args[2]}'.")
                    return 0
                print(f"✗ Backup provider '{args[2]}' not found.", file=sys.stderr)
                return 1

            elif b_cmd == "test":
                target = args[2].strip() if len(args) > 2 else "1"
                backups = pm.load_backup_providers()
                if not backups:
                    print("No backup providers configured.")
                    return 1
                if target.isdigit():
                    idx = int(target) - 1
                    entry = backups[idx] if 0 <= idx < len(backups) else None
                else:
                    entry = next((b for b in backups if b.get("provider", "").lower() == target.lower()), None)
                if not entry:
                    print(f"Backup provider '{target}' not found.", file=sys.stderr)
                    return 1
                print(f"Testing backup provider '{entry.get('provider')}' ({entry.get('model')})...")
                ok, msg, models = pm.test_provider_connectivity(entry)
                glyph = "✓" if ok else "✗"
                print(f"  {glyph} Status: {'READY' if ok else 'FAILED'}")
                print(f"  Details: {msg}")
                return 0 if ok else 1

            else:
                print(f"cat providers backup: unknown subcommand '{b_cmd}'. Use: list | add | remove | reorder | enable | disable | test")
                return 1
        except Exception as e:
            print(f"cat providers backup: error: {e}", file=sys.stderr)
            return 1

    try:
        from .models.dynamic_registry import get_dynamic_registry
        from .providers.discovery_manager import get_discovery_manager
        registry = get_dynamic_registry()
        dm = get_discovery_manager()
    except Exception as e:
        print(f"cat providers: initialization error: {e}", file=sys.stderr)
        return 1

    if sub == "audit":
        audit = registry.get_audit_summary()
        status_map = dm.get_all_provider_status()
        print("=" * 72)
        print("                   CAT AI PROVIDER & MODEL AUDIT REPORT")
        print("=" * 72)
        print(f"  Total Models in Dynamic Registry : {audit.get('total_models', 0)}")
        print(f"  Registered Providers             : {audit.get('total_providers', 0)}")
        print(f"  Verified Active Models           : {audit.get('models_by_state', {}).get('available', 0)}")
        print(f"  Newly Discovered Models          : {audit.get('models_by_state', {}).get('new', 0)}")
        print(f"  Deprecated Models                : {audit.get('models_by_state', {}).get('deprecated', 0)}")
        print("-" * 72)
        print(f"  {'Provider':<18} | {'Status':<10} | {'Models':<8} | {'Sample Flagship Models'}")
        print("-" * 72)
        by_prov = audit.get("models_by_provider", {})
        for pid in sorted(by_prov.keys()):
            cnt = by_prov[pid]
            pstatus = status_map.get(pid, {}).get("status", "registered")
            prov_models = registry.list_models(provider=pid)
            sample_ids = [m.model_id for m in prov_models[:2]]
            sample_str = ", ".join(sample_ids)
            print(f"  {pid:<18} | {pstatus:<10} | {cnt:<8} | {sample_str}")
        print("=" * 72)
        return 0

    elif sub in ("refresh", "discover", "update"):
        print("Initiating dynamic discovery across AI providers...")
        res = dm.discover_all(timeout=6.0)
        print("\nDiscovery Results:")
        print(f"  {'Provider':<18} | {'Discovered':<14} | {'Status'}")
        print("-" * 52)
        for pid, models in sorted(res.items()):
            status_desc = f"{len(models)} models" if models else "0 models"
            st = "OK" if models else "Degraded / Offline"
            print(f"  {pid:<18} | {status_desc:<14} | {st}")
        total = sum(len(m) for m in res.values())
        print("-" * 52)
        print(f"Total discovered models: {total}.")
        return 0

    elif sub in ("list", "ls"):
        by_prov = registry.get_audit_summary().get("models_by_provider", {})
        print(f"CAT AI Providers ({len(by_prov)} providers registered):\n")
        print(f"  {'Provider ID':<22} | {'Registered Models'}")
        print("-" * 48)
        for pid in sorted(by_prov.keys()):
            print(f"  {pid:<22} | {by_prov[pid]} models")
        print(f"\nRun `cat models --provider <id>` to inspect models for a provider.")
        print(f"Run `cat providers status` to check real-time health and backup failover.")
        print(f"Run `cat providers audit` for full diagnostic report.")
        return 0

    else:
        print(f"cat providers: unknown command '{sub}'. Use: status | backup | test | list | audit | refresh")
        return 1


def _offline_cli(argv: list[str]) -> int:
    """Switch CAT to Emergency Local Mode."""
    try:
        from .resilience.orchestrator import get_orchestrator
        orch = get_orchestrator()
        ok, msg = orch.enable_emergency_offline_mode()
        glyph = "✓" if ok else "⚠"
        print("=" * 72)
        print("                       CAT EMERGENCY LOCAL MODE")
        print("=" * 72)
        print(f"  {glyph} {msg}")
        print("  - All third-party cloud AI network queries are strictly disabled.")
        print("  - Local inference will be used as the primary and backup engine.")
        print("=" * 72)
        return 0 if ok else 1
    except Exception as e:
        print(f"cat offline: error: {e}", file=sys.stderr)
        return 1


def _parse_version_tuple(v_str: str) -> tuple:
    """Convert version string like '0.7.9.0' or 'v0.8.0' to a comparable integer tuple."""
    import re
    cleaned = v_str.strip().lstrip("vV")
    parts = []
    for part in re.split(r"[.\-+]", cleaned):
        digits = re.match(r"^\d+", part)
        if digits:
            parts.append(int(digits.group(0)))
        else:
            break
    if not parts:
        raise ValueError(f"Invalid non-semver version string: '{v_str}'")
    return tuple(parts)


def _debug_cli(argv: list[str]) -> int:
    """Print deterministic diagnostic runtime and environment information (read-only)."""
    import platform
    ver = _version()
    py_ver = sys.version.replace("\n", " ")
    py_exe = sys.executable
    plat = f"{platform.system()} ({sys.platform}) {platform.release()}"
    arch = platform.machine() or "unknown"
    cwd = os.getcwd()

    raw_prog = os.path.basename(sys.argv[0] if sys.argv else "cat").lower()
    prog = "cct" if "cct" in raw_prog else "cat"

    print("=" * 72)
    print("                CAT DIAGNOSTIC ENVIRONMENT & RUNTIME")
    print("=" * 72)
    print(f"  Command           : {prog} {' '.join(argv)}")
    print(f"  Automation Safety : {SAFETY_READ_ONLY} (safe to automate, changes_state=False)")
    print(f"  CAT Version       : {ver}")
    print(f"  Python Version    : {py_ver}")
    print(f"  Python Executable : {py_exe}")
    print(f"  Platform          : {plat}")
    print(f"  Architecture      : {arch}")
    print(f"  Working Directory : {cwd}")
    print("  Available Scripts : cat (calc_terminal.cli:main), cct (calc_terminal.cli:main)")
    print("  Mode              : Read-only diagnostics (no files, config, or state modified)")
    print("=" * 72)
    return 0


def _update_check_cli(argv: list[str]) -> int:
    """Perform read-only release check against official GitHub releases."""
    import json
    import urllib.request
    import urllib.error

    raw_prog = os.path.basename(sys.argv[0] if sys.argv else "cat").lower()
    prog = "cct" if "cct" in raw_prog else "cat"

    current_ver_str = _version()
    try:
        current_tuple = _parse_version_tuple(current_ver_str)
    except Exception as e:
        print(f"{prog} update --check: error: cannot parse installed version '{current_ver_str}': {e}", file=sys.stderr)
        return 1

    print("Checking for CAT updates from official repository...")
    print(f"  Source: {CAT_RELEASES_API_URL}")

    req = urllib.request.Request(
        CAT_RELEASES_API_URL,
        headers={
            "User-Agent": f"CAT-CLI/{current_ver_str}",
            "Accept": "application/vnd.github.v3+json",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print(f"{prog} update --check: HTTP error {e.code}: {e.reason}", file=sys.stderr)
        return 1
    except urllib.error.URLError as e:
        print(f"{prog} update --check: network error: {e.reason}", file=sys.stderr)
        return 1
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        print(f"{prog} update --check: malformed release metadata: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"{prog} update --check: unexpected error: {e}", file=sys.stderr)
        return 1

    tag_name = data.get("tag_name")
    if not tag_name:
        print(f"{prog} update --check: error: release metadata is missing 'tag_name'", file=sys.stderr)
        return 1

    latest_ver_str = tag_name.lstrip("vV")
    try:
        latest_tuple = _parse_version_tuple(latest_ver_str)
    except Exception as e:
        print(f"{prog} update --check: error: unparseable remote version '{tag_name}': {e}", file=sys.stderr)
        return 1

    print("\nCAT Release Check (Read-Only)")
    print("-" * 40)
    print(f"  Installed Version : {current_ver_str}")
    print(f"  Latest Version    : {latest_ver_str} ({tag_name})")

    if latest_tuple > current_tuple:
        print(f"  Update Available  : YES ({current_ver_str} -> {latest_ver_str})")
        print(f"  Release URL       : {data.get('html_url', f'https://github.com/{CAT_GITHUB_REPO}/releases')}")
    else:
        print("  Update Available  : NO (CAT is up to date)")

    print("  Status            : Read-only check complete — no installation was performed.")
    print("-" * 40)
    return 0


def _state_changing_disabled(cmd: str, argv: list[str]) -> int:
    """State-changing commands (update, rollback, repair) are not enabled in this public build.
    Returns non-zero exit code with informative guidance."""
    raw_prog = os.path.basename(sys.argv[0] if sys.argv else "cat").lower()
    prog = "cct" if "cct" in raw_prog else "cat"

    print(f"{prog}: error: state-changing operation '{cmd}' is not enabled in this public CLI build.", file=sys.stderr)
    if cmd == "update":
        print("  To safely check for available releases without altering your system, run:", file=sys.stderr)
        print(f"      {prog} update --check", file=sys.stderr)
    elif cmd == "rollback":
        print("  Automated rollbacks are disabled to prevent unintended workspace or installation changes.", file=sys.stderr)
    elif cmd == "repair":
        print("  To run non-destructive diagnostic health checks on your installation, run:", file=sys.stderr)
        print(f"      {prog} --doctor", file=sys.stderr)
    return 1


def _git_sync_cli(argv: list[str]) -> int:
    """Publish and sync repository changes to GitHub with verified status."""
    from .git_sync import sync_and_publish
    args = argv[1:]
    if argv and argv[0] == "git" and len(argv) > 1:
        args = argv[2:]
    message = " ".join(args).strip() if args else None
    return sync_and_publish(message=message)


def main(argv=None):
    """Console entry point. Returns the process exit code."""
    argv = list(sys.argv[1:] if argv is None else argv)

    # CAT's art/UI use Unicode (box drawing, arrows, ...). When stdout is
    # piped or redirected on Windows it defaults to the legacy code page
    # (cp1252) and print() would crash with UnicodeEncodeError mid-boot.
    # Force UTF-8 with lossy fallback; interactive consoles are unaffected.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    try:
        from .terminal_host import install_terminal_guard, sanitize_terminal
        install_terminal_guard()
    except Exception:
        pass

    # Process Eco / Performance / Low-end device mode flags
    if "--eco" in argv:
        os.environ["CAT_ECO_MODE"] = "1"
        argv = [a for a in argv if a != "--eco"]
    elif "--low-end" in argv or "--smooth" in argv:
        os.environ["CAT_ECO_MODE"] = "1"
        argv = [a for a in argv if a not in ("--low-end", "--smooth")]
    elif "--performance" in argv or "--no-eco" in argv:
        os.environ["CAT_ECO_MODE"] = "0"
        argv = [a for a in argv if a not in ("--performance", "--no-eco")]

    # Defer cold hardware probe so `cat` launches instantly (never blocks on nvidia-smi/wmic)
    if "CAT_ECO_MODE" not in os.environ:
        try:
            _hp = os.path.join(os.path.expanduser("~"), ".cat_hardware_profile.json")
            if os.path.exists(_hp):
                import json as _json
                with open(_hp, "r", encoding="utf-8") as _hf:
                    _cached_hw = _json.load(_hf)
                if _cached_hw.get("is_low_end"):
                    os.environ["CAT_ECO_MODE"] = "1"
        except Exception:
            pass

    if argv in (["--reset"], ["reset"], ["--clean"], ["clean"]):
        try:
            from .terminal_host import sanitize_terminal
            sanitize_terminal()
            print("✓ Terminal sanitized: mouse tracking, focus reporting, and alternate buffer cleared.")
        except Exception as e:
            print(f"Failed to reset terminal: {e}")
        return 0

    if argv in (["-h"], ["--help"], ["help"]):
        print(_usage())
        return 0

    if argv in (["-v"], ["--version"], ["version"]):
        print(f"CAT v{_version()}")
        return 0

    if argv in (["--debug"], ["debug"]):
        return _debug_cli(argv)

    # Route Git / GitHub synchronization commands
    if argv and argv[0] in ("push", "--push", "publish", "--publish", "sync", "--sync"):
        return _git_sync_cli(argv)

    if argv and argv[0] == "git" and len(argv) > 1 and argv[1] in ("push", "publish", "sync", "status"):
        if argv[1] == "status":
            from .git_sync import inspect_repository
            st = inspect_repository()
            print(f"Branch : {st.current_branch}")
            print(f"Remote : {st.remote_url}")
            print(f"HEAD   : {st.head_commit}")
            print(f"Changes: {'Yes' if st.has_changes else 'Clean'}")
            return 0
        return _git_sync_cli(argv)

    # Route maintenance commands before workspace parsing
    if argv and argv[0] in ("update", "--update"):
        if len(argv) > 1 and argv[1] in ("--check", "check"):
            return _update_check_cli(argv)
        return _state_changing_disabled("update", argv)

    if argv and argv[0] in ("rollback", "--rollback"):
        return _state_changing_disabled("rollback", argv)

    if argv and argv[0] in ("repair", "--repair"):
        return _state_changing_disabled("repair", argv)

    # Assert CAT CLI terminal tab & window identity
    try:
        from .terminal_identity import init_terminal_identity

        init_terminal_identity()
    except Exception:
        pass

    if argv and argv[0] in ("--fix-powershell", "fix-powershell", "--fix-ps", "fix-ps"):
        from .doctor import fix_powershell
        return fix_powershell(assume_yes=True)

    if argv and argv[0] in ("--doctor", "doctor"):
        from .doctor import main as _doctor_main
        return _doctor_main(argv[1:])

    # --- Fomoji auth subcommands (never gated — they ARE the gate) ---
    if argv and argv[0] in ("--auth", "auth"):
        try:
            from .fomoji_auth import _auth_cli
            return _auth_cli(argv)
        except Exception as e:
            print(f"cat: auth error: {e}", file=sys.stderr)
            return 1
    if argv and argv[0] in ("--signout", "--sign-out", "--logout", "signout", "sign-out", "logout"):
        try:
            from .fomoji_auth import logout, get_identity
            ident = get_identity()
            who = ident.get("name") if ident else None
            logout()
            try:
                import urllib.request
                from .fomoji_auth import get_fomoji_url
                base = get_fomoji_url()
                req = urllib.request.Request(base + "/api/logout", data=b"{}", method="POST")
                req.add_header("Content-Type", "application/json")
                urllib.request.urlopen(req, timeout=3)
            except Exception:
                pass
            if who:
                print(f"Signed out — {who} disconnected. Run `cat --auth login` to sign in again.")
            else:
                print("Signed out — no active session.")
            return 0
        except Exception as e:
            print(f"cat: signout error: {e}", file=sys.stderr)
            return 1
    # --- CAT Vision (spec 40: cat vision / cat vision start etc) ----
    if argv and argv[0] == "vision":
        sub = argv[1] if len(argv) > 1 else "status"
        if sub in ("status", "start", "stop", "pause", "resume", "analyze", "screenshot", "clear", "help"):
            # Route through the shared VisionSessionManager logic, not a duplicate.
            try:
                from calc_terminal.vision.session import VisionSessionManager
                from calc_terminal.vision.capture import CaptureConfig
                import asyncio
                mgr = VisionSessionManager()
                print(f"CAT Vision: {sub} — launching CAT to handle vision session...")
                print("Open CAT and use the CAT Vision panel (eye icon in main menu) for full screen sharing + annotation.")
                print("Browser/PWA: open FATTY CAT at http://localhost:8765 for live capture.")
                if sub == "help":
                    print("\n  cat vision start     Start capture (browser will prompt)")
                    print("  cat vision stop      Stop sharing")
                    print("  cat vision pause     Pause capture")
                    print("  cat vision analyze   Analyze current screen")
                    print("  cat vision clear     Clear vision session")
                return 0
            except Exception as e:
                print(f"cat vision {sub} failed: {e}", file=sys.stderr)
                return 1
        print(f"cat: unknown vision subcommand: {sub} (try: cat vision help)")
        return 2

    # --- CAT Workspace Web / PWA Server & Launcher ---------------------------
    # `cat workspace` / `cat fatty` / `cat web` / `cat server` / `cat --workspace` / `cat mascot`
    if argv and argv[0] in ("workspace", "--workspace", "fatty", "--fatty", "web", "--web", "pwa", "--pwa", "server", "--server", "mascot", "--mascot", "mascots", "--mascots"):
        cmd = argv[0].lstrip("-")
        try:
            from .web.server import ensure_fatty_server, is_server_running, main as _server_main
        except ImportError as e:
            print("cat: the CAT Workspace web server needs the optional `web` extra.", file=sys.stderr)
            print(f"  (missing: {e})", file=sys.stderr)
            print("  Install it with:  pip install \"cct-cli[web]\"", file=sys.stderr)
            return 1
        if cmd in ("server",):
            print("Starting CAT Workspace server on http://localhost:8765 ... (Press Ctrl+C to stop)")
            try:
                _server_main()
                return 0
            except KeyboardInterrupt:
                print("\nCAT Workspace server stopped.")
                return 0
            except Exception as e:
                print(f"cat server error: {e}", file=sys.stderr)
                return 1

        # `cat workspace` or `cat web` or `cat mascot`: ensure server is running, then open browser
        if cmd in ("mascot", "mascots"):
            print("🐾 Launching CAT Mascot Studio (Chibi Otter) at http://localhost:8765/ ...")
        else:
            print("Launching CAT Workspace at http://localhost:8765 ...")
        if not is_server_running():
            print("Starting background CAT Workspace server...")
            if not ensure_fatty_server(timeout=10.0, auto_start=True):
                print("cat: failed to start CAT Workspace server on port 8765", file=sys.stderr)
                return 1
            print("✓ CAT Workspace server is running at http://localhost:8765/")
        else:
            print("✓ CAT Workspace server is already active at http://localhost:8765/")

        # Try to launch inside CAT's own browser first
        try:
            from .host.launcher import launch_cat_host, can_launch_host
            if can_launch_host():
                return launch_cat_host(
                    start_browser_url="http://localhost:8765/",
                    start_mode="browser",
                )
        except SystemExit:
            raise
        except Exception:
            pass

        # Fallback to system web browser
        import webbrowser
        webbrowser.open("http://localhost:8765/")
        print("Opened http://localhost:8765/ in your default browser.")
        return 0

    # --- CAT AI Dev Environment Subcommands (also consumed by VS Code bridge via --json) ---
    if argv and argv[0] in ("command-center", "command_center", "--command-center"):
        import json as _json
        from .command_center import get_command_center_snapshot
        snap = get_command_center_snapshot(os.getcwd())
        if "--json" in argv:
            print(_json.dumps(snap, indent=2, default=str))
        else:
            print(
                f"CAT Command Center | Agents: {len(snap.get('agents', []))} | "
                f"Swarms: {len(snap.get('swarms', []))} | "
                f"Processes: {len(snap.get('processes', []))} | "
                f"Checkpoints: {len(snap.get('checkpoints', []))}"
            )
            cost = snap.get("cost") or {}
            print(f"Estimated Cost (total): ${cost.get('total_cost_usd', 0):.4f}")
        return 0

    if argv and argv[0] in ("graph", "--graph"):
        import json as _json
        from .core.project_graph import project_graph
        sub = [a for a in argv[1:] if a != "--json"]
        action = sub[0] if sub else "summary"
        target_dir = os.getcwd()
        project_graph.scan_directory(target_dir)
        if action in ("summary", "status"):
            data = project_graph.summarize()
        elif action == "tree":
            q = sub[1] if len(sub) > 1 else ""
            data = {"summary": project_graph.summarize(), "nodes": project_graph.tree_summary(filter_query=q)}
        elif action == "impact":
            changed = sub[1:] or []
            data = {"changed": changed, "impacted_tests": project_graph.impacted_tests(changed)}
        elif action in ("--html", "html"):
            out_path = sub[1] if len(sub) > 1 else os.path.join(target_dir, "cat_project_graph.html")
            project_graph.export_interactive_html(out_path)
            data = {"exported": out_path, **project_graph.summarize()}
        else:
            data = project_graph.summarize()
        if "--json" in argv:
            print(_json.dumps(data, indent=2, default=str))
        else:
            print(f"Project Graph: {data}")
        return 0

    if argv and argv[0] in ("workflows", "--workflows"):
        import json as _json
        from .workflow_builder import get_workflow_builder
        wb = get_workflow_builder()
        sub = [a for a in argv[1:] if a != "--json"]
        action = sub[0] if sub else "list"
        if action == "list":
            data = {"workflows": wb.list_workflows()}
        elif action == "history":
            data = {"history": wb.get_run_history()}
        elif action == "export" and len(sub) > 1:
            exported = wb.export_workflow(sub[1])
            if "--json" in argv:
                print(exported or _json.dumps({"error": "Workflow not found"}))
            else:
                print(exported or f"Workflow '{sub[1]}' not found.")
            return 0 if exported else 1
        elif action == "run" and len(sub) > 1:
            data = wb.run_workflow(sub[1], workspace_root=os.getcwd())
        else:
            data = {"workflows": wb.list_workflows(), "history": wb.get_run_history(limit=10)}
        if "--json" in argv:
            print(_json.dumps(data, indent=2, default=str))
        else:
            for wf in data.get("workflows", []):
                print(f"- {wf.get('id')}: {wf.get('name')} ({len(wf.get('nodes', []))} nodes)")
            if "workflows" not in data:
                print(_json.dumps(data, indent=2, default=str))
        return 0

    if argv and argv[0] in ("remote", "--remote"):
        import json as _json
        from .remote import get_remote_manager
        mgr = get_remote_manager()
        sub = [a for a in argv[1:] if a != "--json"]
        action = sub[0] if sub else "status"
        if action in ("status", "devices", "list"):
            data = {
                "bind_host": mgr.bind_host,
                "localhost_only": mgr.is_localhost_only(),
                "devices": mgr.list_devices(include_revoked=True),
            }
        elif action == "pair":
            name = sub[1] if len(sub) > 1 else "cli-device"
            req = mgr.create_pairing_code(name)
            data = {"pairing_code": req.code, "device_name": req.device_name, "expires_at": req.expires_at, "localhost_only": mgr.is_localhost_only()}
        elif action == "revoke" and len(sub) > 1:
            ok = mgr.revoke_device(sub[1])
            data = {"revoked": ok, "device_id": sub[1]}
        else:
            data = {"error": f"Unknown remote subcommand: {action}"}
        if "--json" in argv:
            print(_json.dumps(data, indent=2, default=str))
        else:
            print(_json.dumps(data, indent=2, default=str))
        return 0

    if argv and argv[0] in ("rules", "--rules"):
        import json as _json
        from .project_rules import discover_rules, format_rules_summary
        cwd = os.getcwd()
        if "--json" in argv:
            docs = [d.to_dict() for d in discover_rules(workspace_root=cwd)]
            print(_json.dumps({"workspace": cwd, "rules": docs}, indent=2, default=str))
        else:
            print(format_rules_summary(workspace_root=cwd))
        return 0

    if argv and argv[0] in ("worktrees", "--worktrees"):
        import json as _json
        from .worktrees import get_worktree_manager
        wm = get_worktree_manager()
        cwd = os.getcwd()
        sub = [a for a in argv[1:] if a not in ("--json", "--force")]
        force = "--force" in argv
        action = sub[0] if sub else "list"
        if action == "list":
            data = {"worktrees": wm.list_worktrees(cwd)}
        elif action == "create" and len(sub) > 1:
            data = wm.create_worktree(cwd, kitty_id=sub[1])
        elif action == "diff" and len(sub) > 1:
            data = wm.diff_worktree(cwd, branch=sub[1])
        elif action == "merge" and len(sub) > 1:
            data = wm.merge_worktree(cwd, branch=sub[1])
        elif action == "remove" and len(sub) > 1:
            data = wm.remove_worktree(cwd, sub[1], force=force)
        else:
            data = {"worktrees": wm.list_worktrees(cwd)}
        if "--json" in argv:
            print(_json.dumps(data, indent=2, default=str))
        else:
            print(_json.dumps(data, indent=2, default=str))
        return 0

    if argv and argv[0] in ("hooks", "--hooks"):
        import json as _json
        from .hooks import get_hooks_manager
        hm = get_hooks_manager()
        cwd = os.getcwd()
        sub = [a for a in argv[1:] if a != "--json"]
        action = sub[0] if sub else "list"
        if action == "list":
            data = {"hooks": hm.list_hooks()}
        elif action == "history":
            data = {"history": hm.get_history()}
        elif action == "load":
            count = hm.load_config_hooks(workspace_root=cwd)
            data = {"loaded": count, "hooks": hm.list_hooks()}
        elif action == "trust" and len(sub) > 1:
            hm.trust_hook(sub[1])
            data = {"trusted": sub[1]}
        else:
            data = {"hooks": hm.list_hooks(), "history": hm.get_history(limit=10)}
        if "--json" in argv:
            print(_json.dumps(data, indent=2, default=str))
        else:
            print(_json.dumps(data, indent=2, default=str))
        return 0

    # --- CAT Browser (real Qt WebEngine / Chromium) ----------------------
    # `cat browse [url]` / `cat --browser [url]` — opens CAT's real browser
    # using QWebEngineView (Chromium via Qt WebEngine). Real HTML/CSS/JS.
    # --- CAT Browser (real Qt WebEngine / Chromium) ----------------------
    # `cat browse [url]` / `cat open [target]` / `cat view [target]` — opens CAT's real browser
    # using QWebEngineView (Chromium via Qt WebEngine). Real HTML/CSS/JS.
    if argv and argv[0] in ("browse", "--browse", "--browser", "browser", "open", "--open", "view", "--view", "preview", "--preview", "viewer", "--viewer", "--host", "--host-browser", "host", "/browser", "/browse", "cat-browser"):
        _browse_args = argv[1:]
        if "--status" in _browse_args or "-s" in _browse_args:
            try:
                from .host.launcher import get_host_status
                import json
                print(json.dumps(get_host_status(), indent=2))
                return 0
            except Exception as e:
                print(f"cat: status error: {e}", file=sys.stderr)
                return 1

        no_block = "--no-block" in _browse_args
        clean_args = [a for a in _browse_args if not a.startswith("-")]
        url = clean_args[0] if clean_args else None
        if url and url.lower() in ("workspace", "--workspace", "fatty", "--fatty", "web", "--web"):
            url = "http://localhost:8765/"
        elif url and url.lower() in ("terminal", "--terminal", "cli", "--cli", "console", "cat terminal"):
            url = "about:home"
        elif url and url.lower() in ("fomoji", "login", "auth", "portal"):
            url = "http://localhost:3000/home.html"
        elif url and url.lower() in ("viewer", "docs", "document"):
            url = "http://localhost:8765/viewer.html"
        elif url:
            # Check if it is a local file on disk
            try:
                p = pathlib.Path(url).expanduser()
                if p.is_file():
                    if argv[0].lstrip("-") == "viewer":
                        # Keep the document inside CAT's viewer so it receives
                        # the format-aware PDF/image/table/code preview.
                        from urllib.parse import quote
                        from .web.server import ensure_fatty_server, is_server_running
                        if not is_server_running():
                            if not ensure_fatty_server(timeout=10.0, auto_start=True):
                                raise RuntimeError("CAT Workspace's local file viewer could not start")
                        url = "http://localhost:8765/viewer.html?path=" + quote(str(p.resolve()), safe="")
                    else:
                        url = p.resolve().as_uri()
            except Exception:
                pass

        # Try the real browser first (Qt WebEngine / Chromium)
        try:
            from .host.launcher import launch_cat_host, can_launch_host
            if can_launch_host():
                return launch_cat_host(
                    start_browser_url=url or "about:home",
                    start_mode="browser",
                    block=not no_block,
                )
        except SystemExit:
            raise
        except Exception:
            pass
        # Fallback: standalone Qt browser window
        try:
            from .browser_gui.qt_browser import launch_qt_browser
            return launch_qt_browser(start_url=url)
        except Exception:
            pass
        print("[CAT Browser] No browser engine found.", file=sys.stderr)
        print("Install PySide6 for real HTML/CSS/JS rendering in CAT Browser:", file=sys.stderr)
        print("  pip install PySide6", file=sys.stderr)
        return 1

    # --- Fomoji Authentication Portal & Dashboard -----------------------
    # `cat fomoji` / `cat --fomoji` — opens Fomoji portal in CAT Browser
    if argv and argv[0] in ("fomoji", "--fomoji"):
        fomoji_sub = argv[1] if len(argv) > 1 and not argv[1].startswith("-") else "home"
        fomoji_url = "http://localhost:3000/home.html"
        if fomoji_sub in ("login", "auth"):
            fomoji_url = "http://localhost:3000/login.html"
        elif fomoji_sub in ("settings", "config"):
            fomoji_url = "http://localhost:3000/settings.html"
        elif fomoji_sub.startswith("http"):
            fomoji_url = fomoji_sub

        print("Launching Fomoji Portal in CAT Browser...")
        try:
            from .fomoji_manager import check_server_reachable, initialize_fomoji_subsystem
            if not check_server_reachable(timeout=0.8):
                print("Starting Fomoji server on port 3000...")
                initialize_fomoji_subsystem(interactive=False)
        except Exception:
            pass

        try:
            from .host.launcher import launch_cat_host, can_launch_host
            if can_launch_host():
                return launch_cat_host(start_browser_url=fomoji_url, start_mode="browser", block=True)
        except SystemExit:
            raise
        except Exception:
            pass
        try:
            from .browser_gui.qt_browser import launch_qt_browser
            return launch_qt_browser(start_url=fomoji_url)
        except Exception:
            pass
        import webbrowser
        webbrowser.open(fomoji_url)
        return 0

    # --- Native CAT CLI Terminal ----------------------------------------
    # `cat terminal` / `cat cli` / `cat --terminal` / `cat --cli`
    if argv and argv[0] in ("terminal", "--terminal", "cli", "--cli", "console", "--console"):
        return _launch_cat_terminal()

    # --- Hardware & ML Accelerators Profiler ----------------------------
    if argv and argv[0] in ("hardware", "--hardware"):
        from .cli_commands import hardware_cli
        return hardware_cli(argv)

    # --- CAT Lab AI Experimentation Studio ------------------------------
    if argv and argv[0] in ("lab", "--lab"):
        from .cli_commands import lab_cli
        return lab_cli(argv)

    # --- Benchmark Studio -----------------------------------------------
    if argv and argv[0] in ("benchmark", "benchmarks", "--benchmark", "--benchmarks"):
        from .cli_commands import benchmark_cli
        return benchmark_cli(argv)

    # --- Dataset Registry -----------------------------------------------
    if argv and argv[0] in ("dataset", "datasets", "--dataset", "--datasets"):
        from .cli_commands import dataset_cli
        return dataset_cli(argv)

    # --- Experiment Tracker & PyTorch Lab -------------------------------
    if argv and argv[0] in ("experiment", "experiments", "--experiment", "--experiments"):
        from .cli_commands import experiment_cli
        return experiment_cli(argv)

    # --- Dynamic Model & Provider CLI -----------------------------------
    if argv and argv[0] in ("models", "--models", "model", "--model"):
        # If user runs Model Lab actions (add, test, capacity, info, remove), dispatch to model_cli
        if len(argv) > 1 and argv[1] in ("add", "test", "capacity", "remove", "benchmark"):
            from .cli_commands import model_cli
            return model_cli(argv)
        if len(argv) == 1 or (len(argv) > 1 and argv[1] in ("list", "ls") and ("--provider" not in argv and "-p" not in argv)):
            from .cli_commands import model_cli
            return model_cli(argv)
        return _models_cli(argv)

    if argv and argv[0] in ("providers", "--providers", "provider", "--provider"):
        return _providers_cli(argv)

    if argv and argv[0] in ("offline", "--offline", "local-only", "--local-only"):
        return _offline_cli(argv)

    # --- Agents & AI Bots System ----------------------------------------
    if argv and argv[0] in ("agents", "--agents", "agent", "--agent"):
        from .cli_commands import agents_cli
        return agents_cli(argv)

    # --- Missions & Tasks System ----------------------------------------
    if argv and argv[0] in ("missions", "--missions", "mission", "--mission"):
        from .cli_commands import missions_cli
        return missions_cli(argv)

    # --- Storage & Native .cat Subsystem --------------------------------
    if argv and argv[0] in ("storage", "--storage"):
        from .cli_commands import storage_cli
        return storage_cli(argv)

    if argv and argv[0] in ("backup", "--backup", "restore", "--restore"):
        from .cli_commands import backup_cli
        return backup_cli(argv)

    # --- Integrations Center --------------------------------------------
    if argv and argv[0] in ("integrations", "--integrations", "integration", "--integration"):
        from .cli_commands import integrations_cli
        return integrations_cli(argv)

    # --- Generic .cat Import / Export -----------------------------------
    if argv and argv[0] in ("import", "export"):
        from .cli_commands import cat_file_cli
        return cat_file_cli(argv)

    # --- Extensions, Skills & Custom Commands System --------------------
    if argv and argv[0] in ("extensions", "--extensions", "extension", "--extension"):
        from .cli_commands import extensions_cli
        return extensions_cli(argv)

    if argv and argv[0] in ("skills", "--skills", "skill", "--skill"):
        from .cli_commands import skills_cli
        return skills_cli(argv)

    if argv and argv[0] in ("commands", "--commands", "command", "--command"):
        from .cli_commands import commands_cli
        return commands_cli(argv)

    # --- Built-in CLI Tools: curl, brew, sudo --------------------------
    if argv and argv[0] in ("curl", "--curl"):
        from .cli_commands import curl_cli
        return curl_cli(argv)

    if argv and argv[0] in ("brew", "--brew"):
        from .cli_commands import brew_cli
        return brew_cli(argv)

    if argv and argv[0] in ("sudo", "--sudo"):
        from .cli_commands import sudo_cli
        return sudo_cli(argv)

    # --- Custom Commands Dispatch from Extensions -----------------------
    if argv and not argv[0].startswith("-"):
        try:
            from .commands_registry import get_command_registry
            cmd_reg = get_command_registry()
            matched_cmd = cmd_reg.get(argv[0])
            if matched_cmd:
                return cmd_reg.dispatch(argv)
        except Exception:
            pass

    # Optional single positional: the workspace/project directory.
    path = None
    rest = []
    for arg in argv:
        if arg.startswith("-") and arg not in ("-",):
            print(_usage())
            print(f"cat: error: unrecognized argument: {arg}")
            return 2
        if path is None:
            path = arg
        else:
            rest.append(arg)
    if rest:
        print(_usage())
        print(f"cat: error: too many arguments: {' '.join(rest)}")
        return 2

    if path is not None:
        # 1. Direct URL check (http://, https://, file://)
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", path):
            print(f"Opening {path} in CAT Browser...")
            try:
                from .host.launcher import launch_cat_host, can_launch_host
                if can_launch_host():
                    return launch_cat_host(start_browser_url=path, start_mode="browser", block=True)
            except Exception:
                pass
            try:
                from .browser_gui.qt_browser import launch_qt_browser
                return launch_qt_browser(start_url=path)
            except Exception:
                pass
            import webbrowser
            webbrowser.open(path)
            return 0

        raw_path = path.strip()
        if len(raw_path) >= 2 and raw_path[0] == raw_path[-1] and raw_path[0] in ('"', "'"):
            raw_path = raw_path[1:-1]
        expanded = os.path.abspath(os.path.expanduser(raw_path))
        # 2. Local file on disk (image, PDF, document, code, text, HTML, etc.) -> open in CAT Browser!
        if os.path.isfile(expanded):
            file_uri = pathlib.Path(expanded).resolve().as_uri()
            print(f"Opening file in CAT Browser: {expanded}")
            try:
                from .host.launcher import launch_cat_host, can_launch_host
                if can_launch_host():
                    return launch_cat_host(start_browser_url=file_uri, start_mode="browser", block=True)
            except Exception:
                pass
            try:
                from .browser_gui.qt_browser import launch_qt_browser
                return launch_qt_browser(start_url=file_uri)
            except Exception:
                pass
            import webbrowser
            webbrowser.open(file_uri)
            return 0

        # 3. Must be an existing directory to serve as workspace
        if not os.path.isdir(expanded):
            print(f"cat: error: not a directory: {expanded}", file=sys.stderr)
            return 2
        try:
            from . import workspace as _ws_paths
            from . import projects as _projects_mod
            home = os.path.abspath(os.path.expanduser("~"))
            if _ws_paths.path_is_cat_source_dir(expanded):
                os.chdir(home)
                _ws_paths.set_active_project(home)
                print(f"CAT source directory detected — switched workspace to ~ ({home})")
            else:
                os.chdir(expanded)
                if (os.path.isdir(expanded)
                        and not _ws_paths.path_is_protected(expanded)
                        and not _ws_paths.path_is_app_tree(expanded)
                        and not _ws_paths._is_launcher_dir(expanded)):
                    _ws_paths.set_active_project(expanded)
                    _projects_mod.record_opened(expanded)
        except OSError as e:
            print(f"cat: error: cannot open workspace {expanded}: {e}", file=sys.stderr)
            return 2
        except Exception:
            try:
                os.chdir(expanded)
            except OSError as e:
                print(f"cat: error: cannot open workspace {expanded}: {e}", file=sys.stderr)
                return 2
    else:
        # When launched without an explicit folder argument, use cwd — except
        # CAT's own source/repo directory (CAT_v0.7.9, CAT_v1.0, install tree),
        # which redirects cleanly to the user's home directory (~).
        try:
            from . import workspace as _ws_paths
            cwd = os.path.abspath(os.getcwd())
            home = os.path.abspath(os.path.expanduser("~"))
            if _ws_paths.path_is_cat_source_dir(cwd):
                if os.path.isdir(home):
                    os.chdir(home)
                _ws_paths.set_active_project(home)
                print(f"CAT source directory detected — switched workspace to ~ ({home})")
            elif (os.path.isdir(cwd)
                    and not _ws_paths.path_is_protected(cwd)
                    and not _ws_paths.path_is_app_tree(cwd)
                    and not _ws_paths._is_launcher_dir(cwd)):
                _ws_paths.set_active_project(cwd)
        except Exception:
            pass

    # First-run detection: on the very first launch only, prepare the
    # application-data directory and run model.py's one-time
    # initialization before the main application starts. If that fails
    # nothing is marked as done, the error is reported, and the next
    # `cct` retries. Every later launch skips straight to the app.
    try:
        from .first_run import ensure_first_run
        rc = ensure_first_run()
        if rc != 0:
            return rc
        return bootstrap()
    except KeyboardInterrupt:
        try:
            from .terminal_host import sanitize_terminal
            sanitize_terminal()
        except Exception:
            pass
        return 130
    except Exception as exc:
        import traceback
        tb = traceback.format_exc()
        _log_startup_failure("fatal_main", f"{type(exc).__name__}: {exc}\n{tb}")
        try:
            from .terminal_host import sanitize_terminal
            sanitize_terminal()
        except Exception:
            pass
        try:
            cat_log_dir = os.path.join(os.path.expanduser("~"), ".cat", "logs")
            os.makedirs(cat_log_dir, exist_ok=True)
            with open(os.path.join(cat_log_dir, "crash.log"), "a", encoding="utf-8") as cf:
                cf.write(f"\n=== FATAL CLI CRASH ===\n{tb}\n")
        except Exception:
            pass
        print(f"\n  [CAT CLI Crash Guard] Unexpected error: {exc}", file=sys.stderr)
        print("  Details logged to ~/.cct_startup.log and ~/.cat/logs/crash.log", file=sys.stderr)
        if sys.stdin.isatty() and sys.stdout.isatty():
            try:
                input("\n  Press [Enter] to exit CAT CLI...")
            except (EOFError, KeyboardInterrupt):
                pass
        return 1


def _launch_cat_terminal():
    """Launch the CAT Textual TUI (CCTApp). This is the main CAT experience:
    model.py setup wizard, /ai chat, /agent notebook, etc."""
    from .terminal_host import sanitize_terminal, install_terminal_guard, prepare_terminal_for_tui
    install_terminal_guard()
    prepare_terminal_for_tui()
    bios_backdrop_active = False
    try:
        try:
            from .terminal_identity import init_terminal_identity
            init_terminal_identity()
        except Exception:
            pass

        # Enforce 3-hour guest watchdog if running in guest mode
        try:
            from .fomoji_auth import start_guest_watchdog
            start_guest_watchdog()
        except Exception:
            pass

        # Instant unified Retro Blue BIOS Boot & Welcome Screen on interactive TTY launch.
        # Heavy Python imports run in a background thread while millisecond-0 renders the
        # EXACT same truecolor #0000AA BIOS POST + Welcome frame as WelcomeModal (zero
        # blank blue screen, zero ANSI 44 palette wash-out, exact box-width padding).
        import_box = {}
        bios_thread = None
        if sys.stdout.isatty():
            import threading as _thr
            import shutil as _shutil

            _import_done = _thr.Event()

            def _bg_load_runtime():
                try:
                    import_box["stage"] = "Loading CAT CLI core runtime..."
                    import_box["pct"] = 22
                    from .app import App as _App
                    import_box["stage"] = "Loading Textual UI & workspace..."
                    import_box["pct"] = 58
                    from .ui.app import launch_chat_app as _lca
                    import_box["stage"] = "Initializing AI config & shell..."
                    import_box["pct"] = 78
                    _repl = _App()
                    _cfg = {}
                    try:
                        from . import aicore as _aicore
                        _cfg = _aicore.load_config() or {}
                    except Exception:
                        pass
                    import_box["repl"] = _repl
                    import_box["cfg"] = _cfg
                    import_box["launch"] = _lca
                    import_box["pct"] = 85
                except BaseException as _exc:
                    import_box["error"] = _exc
                finally:
                    _import_done.set()

            def _row_line(text: str, inner_w: int, bg_sgr: str, fg_sgr: str) -> str:
                vis = text[:inner_w]
                pad = max(0, inner_w - len(vis))
                return f"{bg_sgr}{fg_sgr}{vis}{' ' * pad}"

            _last_term_size = [None]

            def _read_model_label() -> str:
                cfg = import_box.get("cfg") or {}
                prov = str(cfg.get("provider") or "").strip()
                mdl = str(cfg.get("model") or "").strip()
                if not mdl or mdl.lower() in ("none", "no model"):
                    return "No model configured (/model to select)"
                return f"{prov.upper() if prov else 'AI'} / {mdl[:28]}"

            def _draw_bios_frame(frame: int, pct: int, stage: str) -> None:
                sz = _shutil.get_terminal_size((80, 24))
                tw = max(40, sz.columns)
                th = max(16, sz.lines)
                resized = _last_term_size[0] != (tw, th)
                _last_term_size[0] = (tw, th)

                box_w = min(78, max(38, tw - 2))
                inner_w = max(20, box_w - 4)  # border chars + 1-col inner margins
                bar_w = max(12, min(34, inner_w - 10))
                filled = int(round((max(0, min(100, pct)) / 100.0) * bar_w))
                spin = "|/-\\"[frame % 4]
                ver = _version()
                ws_name = os.path.basename(os.path.normpath(os.getcwd())) or os.getcwd()
                ws_name = ws_name[:max(8, inner_w - 20)]

                BG = "\033[48;2;0;0;170m"
                SUNKEN = "\033[48;2;0;0;119m"
                HDR_BG = "\033[48;2;200;210;232m"
                HDR_FG = "\033[38;2;0;0;128m\033[1m"
                WHT = "\033[38;2;255;255;255m\033[1m"
                ICE = "\033[38;2;219;231;255m\033[22m"
                YEL = "\033[38;2;255;255;85m\033[1m"
                GRN = "\033[38;2;85;255;85m\033[1m"
                TRK = "\033[38;2;51;85;204m\033[22m"
                SHD = "\033[38;2;0;0;68m\033[22m"

                title_txt = f" CAT-BIOS SETUP & POST UTILITY v{ver}  ·  CODING AGENT TERMINAL "
                title_line = title_txt[:inner_w].center(inner_w)

                logo = [
                    "  ██████╗ █████╗ ████████╗",
                    " ██╔════╝██╔══██╗╚══██╔══╝",
                    " ██║     ███████║   ██║   ",
                    " ██║     ██╔══██║   ██║   ",
                    " ╚██████╗██║  ██║   ██║   ",
                    "  ╚═════╝╚═╝  ╚═╝   ╚═╝   ",
                ] if th >= 28 else [
                    "  /\\_/\\   CAT CLI — CODING AGENT TERMINAL",
                    " ( o.o )  UNIFIED BIOS POST & WELCOME SCREEN",
                    "  > ^ <   ----------------------------------",
                ]

                mdl_line = _read_model_label()
                post_rows = [
                    (GRN, "[OK]", f"  SYSTEM   : CAT CLI v{ver}  ·  6 Kitties Ready"),
                    (GRN if pct >= 20 else YEL, "[OK]" if pct >= 20 else "[..]", f"  WORKSPACE: {ws_name}"),
                    (GRN if pct >= 58 else YEL, "[OK]" if pct >= 58 else "[..]", f"  AI MODEL : {mdl_line}"),
                    (GRN if pct >= 78 else YEL, "[OK]" if pct >= 78 else "[..]", f"  HARDWARE : {stage}"),
                    (GRN if pct >= 82 else YEL, "[OK]" if pct >= 82 else "[..]", "  FOMOJI   : background check ready"),
                ]

                left_pad = max(1, (tw - box_w) // 2)
                content_h = 1 + 1 + len(logo) + 2 + len(post_rows) + 2 + 2 + 1
                top_pad = max(1, (th - content_h - 1) // 2)

                # Clear full terminal on every resize/maximize so no ghost borders remain.
                out = [f"{BG}\033[2J\033[H"] if resized else [f"\033[H{BG}"]
                row_idx = top_pad

                def _at(r: int, c: int, s: str) -> None:
                    if 1 <= r < th:
                        out.append(f"\033[{r};{c}H{s}")

                _at(row_idx, left_pad, f"{BG}{ICE}╔{'═' * (box_w - 2)}╗")
                row_idx += 1
                _at(row_idx, left_pad, f"{BG}{ICE}║ {HDR_BG}{HDR_FG}{title_line}{BG}{SHD} ║")
                row_idx += 1
                _at(row_idx, left_pad, f"{BG}{ICE}║{' ' * (box_w - 2)}{SHD}║")
                row_idx += 1
                logo_fg = WHT if (frame // 3) % 2 == 0 else f"{ICE}\033[1m"
                for ln in logo:
                    _at(row_idx, left_pad, f"{BG}{ICE}║ {logo_fg}{ln[:inner_w].center(inner_w)}{BG}{SHD} ║")
                    row_idx += 1
                _at(row_idx, left_pad, f"{BG}{ICE}║ {SUNKEN}{SHD}┌{'─' * (inner_w - 2)}┐{BG}{SHD} ║")
                row_idx += 1
                for bcol, btxt, rtxt in post_rows:
                    body = rtxt[:max(0, inner_w - 6)]
                    pad_n = max(0, inner_w - 2 - len(btxt) - len(body))
                    _at(
                        row_idx,
                        left_pad,
                        f"{BG}{ICE}║ {SUNKEN}{SHD}│{bcol}{btxt}{WHT}{body}{' ' * pad_n}{ICE}│{BG}{SHD} ║",
                    )
                    row_idx += 1
                _at(row_idx, left_pad, f"{BG}{ICE}║ {SUNKEN}{ICE}└{'─' * (inner_w - 2)}┘{BG}{SHD} ║")
                row_idx += 1
                status_txt = f" [{spin}] {stage}"
                _at(row_idx, left_pad, f"{BG}{ICE}║ {YEL}{status_txt[:inner_w].center(inner_w)}{BG}{SHD} ║")
                row_idx += 1
                bar_plain_len = bar_w + 5
                bl = max(0, (inner_w - bar_plain_len) // 2)
                br = max(0, inner_w - bar_plain_len - bl)
                _at(
                    row_idx,
                    left_pad,
                    f"{BG}{ICE}║ {' ' * bl}{WHT}{'█' * filled}{TRK}{'░' * (bar_w - filled)} {YEL}{pct:3d}%{' ' * br}{BG}{SHD} ║",
                )
                row_idx += 1
                _at(row_idx, left_pad, f"{BG}{SHD}╚{'═' * (box_w - 2)}╝")

                keybar = " Enter/Space Continue  │  Esc Skip POST  │  Any Key / Tap Enter CAT CLI "
                out.append(f"\033[{th};1H{SUNKEN}{ICE}{keybar[:tw].center(tw)}")
                sys.stdout.write("".join(out))
                sys.stdout.flush()

            try:
                try:
                    from . import theme as _bios_theme
                    _bios_theme.enable_windows_ansi()
                except Exception:
                    pass
                try:
                    from .terminal_identity import apply_console_icon
                    apply_console_icon()
                except Exception:
                    pass
                # Paint frame-0 BIOS POST box immediately in the same write as alt-screen
                # switch so no blank solid-blue screen can flash before the first frame.
                sys.stdout.write("\033[?1049h\033[?25l\033[48;2;0;0;170m\033[38;2;255;255;255m\033[2J\033[H")
                bios_backdrop_active = True
                import_box["pct"] = 8
                import_box["stage"] = "Starting CAT BIOS POST..."
                _last_term_size[0] = (
                    max(40, _shutil.get_terminal_size((80, 24)).columns),
                    max(16, _shutil.get_terminal_size((80, 24)).lines),
                )
                _draw_bios_frame(0, 8, "Starting CAT BIOS POST...")
                bios_thread = _thr.Thread(target=_bg_load_runtime, name="cat-bios-load", daemon=True)
                bios_thread.start()
                frame = 1
                shown_pct = 8
                while not _import_done.is_set():
                    target_pct = int(import_box.get("pct", 12))
                    if shown_pct < target_pct:
                        shown_pct = min(target_pct, shown_pct + 4)
                    else:
                        shown_pct = min(84, shown_pct + (1 if frame % 2 == 0 else 0))
                    _draw_bios_frame(frame, shown_pct, str(import_box.get("stage", "Loading runtime...")))
                    frame += 1
                    _import_done.wait(0.06)
                os.environ["CAT_BIOS_HANDOFF_PCT"] = str(max(25, min(90, shown_pct)))
                _draw_bios_frame(frame, max(85, shown_pct), "Launching CAT CLI interface...")
            except Exception as _bios_exc:
                # Never leave users on a silent blank blue screen — restore and print stage.
                try:
                    sys.stdout.write(f"\033[0m\033[H\n  CAT CLI v{_version()} — Loading runtime...\n")
                    sys.stdout.flush()
                    log_dir = pathlib.Path.home() / ".cat" / "logs"
                    log_dir.mkdir(parents=True, exist_ok=True)
                    with open(log_dir / "crash.log", "a", encoding="utf-8") as _lf:
                        _lf.write(f"[bios_frame_error] {type(_bios_exc).__name__}: {_bios_exc}\n")
                except Exception:
                    pass

        if "error" in import_box:
            raise import_box["error"]
        if "launch" in import_box:
            repl = import_box["repl"]
            config = import_box.get("cfg") or {}
            launch_chat_app = import_box["launch"]
        else:
            from .app import App
            from .ui.app import launch_chat_app
            repl = App()
            config = {}
            try:
                from . import aicore
                config = aicore.load_config()
            except Exception:
                pass
        stats = {
            "solved": len(repl.history),
            "provider": config.get("provider") or "none",
            "model": config.get("model") or "none",
        }
        while True:
            ok, msg = launch_chat_app(repl, repl.history, stats)
            restart_req = None
            try:
                from .ui.releases_modal import consume_restart_request
                restart_req = consume_restart_request()
            except Exception:
                restart_req = None
            if restart_req is not None:
                # Textual has now completely torn down and released CONIN$/CONOUT$.
                sanitize_terminal()
                if restart_req.get("restart_browser", True):
                    try:
                        from .ui.releases_modal import _restart_cat_browser_if_running
                        _restart_cat_browser_if_running()
                    except Exception:
                        pass
                target_cwd = restart_req.get("cwd") or os.path.abspath(os.path.expanduser("~"))
                try:
                    from . import workspace as _ws
                    if _ws.path_is_cat_source_dir(target_cwd) or not os.path.isdir(target_cwd):
                        target_cwd = os.path.abspath(os.path.expanduser("~"))
                except Exception:
                    target_cwd = os.path.abspath(os.path.expanduser("~"))
                import subprocess as _sp
                cmd = [sys.executable, "-m", "calc_terminal.cli"]
                env = os.environ.copy()
                if sys.platform == "win32":
                    lib_dir = os.path.join(
                        os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local"),
                        "Programs",
                        "CAT",
                        "lib",
                    )
                    if os.path.isdir(os.path.join(lib_dir, "calc_terminal")):
                        env["PYTHONPATH"] = lib_dir + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
                    return _sp.call(cmd, cwd=target_cwd, env=env)
                os.execve(sys.executable, cmd, env)
            if ok:
                break
            if bios_backdrop_active:
                try:
                    sys.stdout.write("\033[0m\033[?25h\033[?1049l")
                    sys.stdout.flush()
                except Exception:
                    pass
                bios_backdrop_active = False
            try:
                from . import theme
                theme.enable_windows_ansi()
                print(theme.orange(f"\n  ⚠ {msg}"))
                print(theme.cyan("  ✦ CAT CLI Auto-Recovery Guard engaged."))
            except Exception:
                print(f"\n  ⚠ {msg}")
                print("  ✦ CAT CLI Auto-Recovery Guard engaged.")

            if sys.stdin.isatty() and sys.stdout.isatty():
                try:
                    choice = input("\n  Press [Enter] to restart CAT CLI, or 'q' + [Enter] to exit: ").strip().lower()
                    if choice in ("q", "quit", "exit"):
                        break
                    print("  Restarting CAT CLI runtime...\n")
                    continue
                except (EOFError, KeyboardInterrupt):
                    break
            else:
                print("  Falling back to terminal REPL...")
                repl.run()
                break
        return 0
    finally:
        if bios_backdrop_active:
            try:
                sys.stdout.write("\033[0m\033[?25h\033[?1049l")
                sys.stdout.flush()
            except Exception:
                pass
        sanitize_terminal()


def bootstrap():
    """CAT entry point - handles Fomoji auth, then launches the CAT terminal.

    Flow:
      1. Ensure Fomoji server is running (auto-start if needed)
      2. Check auth status (fast, reads local file)
      3. If already authenticated -> launch CAT terminal directly
      4. If not authenticated:
         a. Start device flow, get code + notification
         b. Open browser to Fomoji connector page (y/n permission)
         c. Poll for approval in BACKGROUND THREAD
         d. After approval -> verify session -> launch CAT terminal
    """
    from .fomoji_auth import (
        ensure_fomoji_server, status, get_identity,
        check_server_reachable, get_fomoji_url,
        _device_start, _device_poll, _save_local, _load_local, _print_device_prompt,
        invalidate_cache,
        DEFAULT_PERMISSIONS,
    )

    # Start Fomoji server/install in background so CAT CLI opens instantaneously
    from .fomoji_manager import initialize_fomoji_subsystem
    try:
        initialize_fomoji_subsystem(interactive=False, background=True)
    except Exception:
        pass
    if os.environ.get("CAT_REQUIRE_AUTH") != "1":
        if not check_server_reachable(timeout=0.4):
            os.environ["CAT_ALLOW_NO_AUTH"] = "1"
            return _launch_cat_terminal()
    elif not check_server_reachable(timeout=3):
        os.environ["CAT_ALLOW_NO_AUTH"] = "1"
        return _launch_cat_terminal()

    # Check if user is already authenticated
    try:
        auth_status = status()
    except Exception:
        auth_status = "server_unreachable"

    if auth_status == "connected":
        # Already authenticated - launch CAT terminal directly
        try:
            from . import theme
            theme.enable_windows_ansi()
            ident = get_identity()
            name = ident.get("name", "?") if ident else "?"
            fid = ident.get("fomojiId", "?") if ident else "?"
            itype = ident.get("identityType", "PERSON") if ident else "PERSON"
            is_gst = ident.get("isGuest") or itype == "TEMPORARY"
            print(theme.green(f"\n  ✓ Authenticated as {name} ({fid}) [{itype}]", bold=True))
            if is_gst:
                from .fomoji_auth import get_guest_remaining_seconds, format_guest_timer
                rem_sec = get_guest_remaining_seconds()
                if rem_sec is not None:
                    time_str = format_guest_timer(rem_sec)
                    print(theme.orange(f"    ⏱ Guest Timer: {time_str} remaining (auto-terminates after 3 hours)", bold=True))
            print(theme.dim("    Launching CAT CLI..."))
            print()
        except Exception:
            print("\n  Already authenticated. Launching CAT CLI...\n")
        return _launch_cat_terminal()

    if auth_status == "server_unreachable":
        os.environ["CAT_ALLOW_NO_AUTH"] = "1"
        try:
            from . import theme
            theme.enable_windows_ansi()
            print(theme.orange("  ⚠ Fomoji identity server is unreachable."))
            print(theme.dim("    Launching CAT CLI in standalone offline mode...\n"))
        except Exception:
            print("  ⚠ Fomoji identity server is unreachable.")
            print("    Launching CAT CLI in standalone offline mode...\n")
        return _launch_cat_terminal()

    if auth_status == "expired":
        print("\n  Your Fomoji session has expired. Re-authenticating...\n")

    # --- Device flow for non-authenticated users ---
    import threading
    import time as _time

    # Start device flow
    try:
        perms = DEFAULT_PERMISSIONS
        start = _device_start(perms)
        device_code = start["deviceCode"]
        user_code = start["userCode"]
        base_v_url = start.get("verificationUrl", "/connector.html")
        sep = "&" if "?" in base_v_url else "?"
        verification_url = f"{get_fomoji_url()}{base_v_url}{sep}code={user_code}"
        poll_interval = int(start.get("pollIntervalSeconds", 3))
    except Exception as e:
        print(f"\n  Could not initialize Fomoji device flow: {e}")
        print("  Starting CAT in standalone offline mode...\n")
        os.environ["CAT_ALLOW_NO_AUTH"] = "1"
        return _launch_cat_terminal()

    # Show code in terminal + Windows system notification + copy to clipboard
    _print_device_prompt(user_code, verification_url)

    # Shared state for background polling
    auth_result = {"identity": None, "error": None, "done": False}
    _close_requested = threading.Event()

    def _poll_for_approval():
        deadline = _time.monotonic() + 300
        while _time.monotonic() < deadline:
            try:
                local = _load_local()
                if local and local.get("token") and local.get("identity"):
                    auth_result["identity"] = local["identity"]
                    auth_result["done"] = True
                    _close_requested.set()
                    invalidate_cache()
                    return
                result = _device_poll(device_code)
                st = result.get("status")
                if st == "approved":
                    itype = str(result.get("identityType") or "PERSON").upper()
                    is_gst = bool(result.get("isGuest") or itype in ("TEMPORARY", "GUEST"))
                    now_ts = _time.time()
                    identity = {
                        "fomojiId": result.get("fomojiId"),
                        "name": result.get("name"),
                        "email": "" if is_gst else (result.get("email") or ""),
                        "identityType": itype,
                        "isGuest": is_gst,
                        "permissions": result.get("permissions", perms),
                        "applicationId": result.get("applicationId", "cat"),
                    }
                    saved = {"token": result["connectorToken"], "identity": identity}
                    if is_gst:
                        from .fomoji_auth import GUEST_SESSION_TTL_SECONDS, _parse_iso_epoch
                        exp_iso = result.get("expiresAt")
                        exp_ep = _parse_iso_epoch(exp_iso)
                        identity["expiresAt"] = exp_iso
                        saved.update({
                            "is_guest": True,
                            "issued_at": now_ts,
                            "expires_at": min(exp_ep, now_ts + GUEST_SESSION_TTL_SECONDS) if exp_ep else (now_ts + GUEST_SESSION_TTL_SECONDS),
                            "expires_at_iso": exp_iso,
                        })
                    _save_local(saved)
                    auth_result["identity"] = identity
                    auth_result["done"] = True
                    _close_requested.set()
                    invalidate_cache()
                    return
                elif st in ("denied", "expired"):
                    auth_result["error"] = f"Connection request {st}."
                    auth_result["done"] = True
                    return
            except Exception:
                pass
            _time.sleep(poll_interval)
        auth_result["error"] = "Timed out waiting for approval."
        auth_result["done"] = True

    # Interactive CAT browser selector (Sign In / Sign Up / Skip)
    fomoji_base = get_fomoji_url()
    sign_in_url = f"{fomoji_base}/index.html?redirect_uri=/connector.html&code={user_code}"
    sign_up_url = f"{fomoji_base}/signup.html?redirect_uri=/connector.html&code={user_code}"

    browser_action = "signin"
    try:
        from .ui.fomoji_auth_ui import select_browser_action, format_waiting_status, clear_waiting_line, _supports_ansi
        browser_action = select_browser_action()
    except Exception:
        format_waiting_status = None
        clear_waiting_line = None
        _supports_ansi = lambda: False
        if sys.stdin.isatty() and sys.stdout.isatty():
            try:
                answer = input("\n  Open CAT browser now? (y/n): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                answer = "n"
            browser_action = "signin" if answer == "y" else "skip"

    if browser_action == "skip":
        print("\n  Skipping CAT browser launch.")
        print("  Fomoji is accessible exclusively via CAT Browser.")
        print("  To open in CAT browser later, run: cat browse")
        print(f"  Sign In: {sign_in_url}")
        print(f"  Sign Up: {sign_up_url}")
        print(f"  Your code: {user_code}\n")
    else:
        target_url = sign_up_url if browser_action == "signup" else sign_in_url
        label = "Sign Up" if browser_action == "signup" else "Sign In"
        try:
            from .host.launcher import launch_cat_host
            print(f"\n  Opening CAT Browser ({label})...")
            launch_cat_host(start_browser_url=target_url, start_mode="browser", block=False, track_for_auth=True)
        except Exception as e:
            print(f"\n  [CAT Browser] Launch note: {e}")

    # Poll in background thread while CLI terminal displays live spinner
    poll_thread = threading.Thread(target=_poll_for_approval, daemon=True)
    poll_thread.start()

    _spin_start = _time.monotonic()
    _spin_tick = 0
    _use_spin = bool(format_waiting_status and _supports_ansi())
    try:
        while not auth_result["done"]:
            if _use_spin:
                sys.stdout.write("\r\x1b[2K" + format_waiting_status(_time.monotonic() - _spin_start, _spin_tick, ansi=True))
                sys.stdout.flush()
                _spin_tick += 1
                _time.sleep(0.15)
            else:
                _time.sleep(0.5)
    except KeyboardInterrupt:
        if _use_spin and clear_waiting_line:
            clear_waiting_line()
        print("\n  Login cancelled.\n")
        return 1
    if _use_spin and clear_waiting_line:
        clear_waiting_line()

    # After authentication, close the verification CAT Browser and launch CAT terminal
    if auth_result["identity"]:
        if browser_action != "skip":
            try:
                from .host.launcher import close_auth_browser
                _time.sleep(0.35)
                close_auth_browser()
            except Exception:
                pass
        name = auth_result["identity"].get("name", "?")
        try:
            from . import theme
            theme.enable_windows_ansi()
            print(theme.green(f"\n  ✓ Authenticated as {name}", bold=True))
            print(theme.dim("  Verifying session..."))
        except Exception:
            print(f"\n  ✓ Authenticated as {name}")

        # Verify the session is valid
        try:
            if status() == "connected":
                try:
                    from . import theme
                    theme.enable_windows_ansi()
                    print(theme.green("  ✓ Session verified!", bold=True))
                    print(theme.green("    Launching CAT CLI...\n", bold=True))
                except Exception:
                    print("  ✓ Session verified! Launching CAT CLI...\n")
                return _launch_cat_terminal()
            else:
                print("  ⚠ Session verification unconfirmed. Starting CAT in standalone offline mode...\n")
                os.environ["CAT_ALLOW_NO_AUTH"] = "1"
                return _launch_cat_terminal()
        except Exception:
            print("  Launching CAT CLI in standalone offline mode...\n")
            os.environ["CAT_ALLOW_NO_AUTH"] = "1"
            return _launch_cat_terminal()

    if auth_result["error"]:
        print(f"\n  {auth_result['error']}")
        print("  Starting CAT in standalone offline mode...\n")
        os.environ["CAT_ALLOW_NO_AUTH"] = "1"
        return _launch_cat_terminal()

    return 0


_LOG_FILE = os.path.join(os.path.expanduser("~"), ".cct_startup.log")


def _log_startup_failure(what, detail):
    """Append one clearly-marked startup-failure record to
    ~/.cct_startup.log for debugging (requirement #8: never silent)."""
    try:
        import datetime
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {what}: {detail}\n")
    except Exception:
        pass


# Back-compat alias — earlier builds called this from main(); both names
# now refer to the same centralized bootstrap.
_launch = bootstrap

if __name__ == "__main__":
    sys.exit(main())
