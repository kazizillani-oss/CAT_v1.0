# CAT CLI × Vercel Agent Skills Integration

**Branch:** `feature/agent-skills-vercel-integration`  
**Status:** Local implementation & verification complete (no remote push/PR without approval)

## 1. Authoritative Repository Layout

Rather than moving historical or deployment-sensitive folders blindly, the repository roles are explicitly documented and enforced in `pyproject.toml`, `MANIFEST.in`, and `.github/workflows/python-package.yml`:

| Path | Role | Shipped in PyPI Wheel/Sdist? |
| --- | --- | --- |
| `calc_terminal/` | **Production CAT CLI source** (538 `.py` files: core, agents, skills, providers, tools, commands, memory, TUI, Fomoji server, web static assets) | **Yes** (fixed from stale `CAT_v0.7.4/`) |
| `calc_terminal/agents/` | Kitty specs (`Aria`, `Dex`, `Mira`, `Sage`, `Nova`, `Qala`), registry, orchestration, handoffs | Yes |
| `calc_terminal/skills/` | Agent Skills runtime (`skill_model.py`, `engine.py`, `registry.py`, `builtin/` including `catx8085`) | Yes (including `builtin/**/*`) |
| `calc_terminal/providers/` | AI provider catalog (`providers.json`) and manager | Yes |
| `calc_terminal/tests/` | Automated regression and integration tests | Excluded from wheel |
| `packages/cat-cli/` / `cat-cli/` | npm launcher wrapper & VS Code extension | Separate distribution |
| `api/` / `public/` / `vercel.json` | Vercel web site (`catx.vercel.app`) | Separate deployment |
| `docs/` | Technical documentation & patch artifacts | Repo docs |
| `CAT_v0.7.4/` | Historical release snapshot (preserved, NOT production) | Pruned from sdist/wheel |
| `fomoji-updated/` | Legacy Fomoji copy (active server lives in `calc_terminal/fomoji_server/`) | Pruned from sdist/wheel |
| `scratch/` | Temporary experiments and probes | Pruned from sdist/wheel |

## 2. Agent Skills Standard & Precedence

`calc_terminal/skills/engine.py` discovers `SKILL.md` (case-insensitive) in deterministic precedence order:

1. `<workspace>/.cat/skills/` (`project_cat`)
2. `<workspace>/.agents/skills/` (`project_agents` — Vercel Skills CLI universal project path)
3. `<workspace>/.claude/skills/` (`project_claude`)
4. `<workspace>/skills/` (`project`)
5. `~/.cat/skills/` (`global_cat`)
6. `~/.config/agents/skills/` (`global_config_agents` — also `$XDG_CONFIG_HOME/agents/skills/` when set)
7. `~/.agents/skills/` (`global_agents` — Vercel Skills CLI universal global path)
8. `~/.claude/skills/` (`global_claude`)
9. `~/.codex/skills/` (`global_codex`)
10. `calc_terminal/skills/builtin/` (`builtin` — includes `catx8085`, `archify`, `rea-reverse-engineer`, etc.)

### Key Runtime Guarantees
- **Zero Node.js requirement for native discovery**: Scanning, frontmatter parsing, validation, progressive loading, and resource inspection run purely in Python stdlib across Windows, Linux, and macOS.
- **Stdlib YAML frontmatter parser** (`parse_skill_frontmatter`): Handles UTF-8 BOM, CRLF/LF, quoted colons, `>` / `>-` / `>+` / `|` / `|-` / `|+` block scalars, inline & block lists, and nested `metadata:` blocks with zero extra runtime dependencies.
- **Progressive disclosure + `mtime` cache invalidation**: Level-1 metadata (plus a compact on-demand catalog summary of non-loaded active skills) loads at turn start; full Markdown bodies load only when matched/assigned and reload automatically if edited on disk.
- **Safe Level-3 resources**: `list_skill_resources()` and `read_skill_resource()` (also exposed via the agent `manage_skills` tool actions `resources` and `read_resource`) strictly confine reads to the skill directory (rejecting `..`, POSIX/Windows absolute paths, drive-letter prefixes, null bytes, binary files, and symlink escapes). Missing references produce warnings in `validate_skill_frontmatter()`.
- **Untrusted third-party framing & secret hygiene**: Non-builtin skills are wrapped with an explicit untrusted-reference banner (scripts marked manual-only, never auto-executed), `load_personal_skills()` rejects symlinks whose target filename is not `SKILL.md`, and subprocess calls into `npx skills` run with `shell=False` and `_sanitized_skill_env()` (stripping `*API_KEY*`, `*SECRET*`, `*TOKEN*`, `*PASSWORD*`, and provider-prefixed vars).
- **Conflict diagnostics**: Duplicate IDs are recorded in `SkillsEngine.get_conflicts()`; protected built-in audit skills (`security-audit`, `cloudflare-security`) cannot be shadowed or auto-run.
- **Provider-independent Kitty integration & visibility**: Works across all AI providers and all Kitties (including `alex` and `nova`/`agent`). `agent.py` never widens `_kitty_allowed_tools` from a skill's declared `required_tools`, emits a `skills_loaded` event + completed Live Activity entry, and returns `meta["active_skills"]`.

## 3. CLI Commands (`/skill`)

- `/skill list` — List skills with active count, version, scope, and enabled status
- `/skill search <query>` — Search installed skills by ID, name, description, category, scope, or tag
- `/skill discover [query]` (alias `find`) — Discover skills locally (offline) and optionally query `npx skills find` / https://skills.sh/ when Node.js is available
- `/skill info <skill_id>` — Inspect metadata, provenance, declared tools, resources (scripts flagged manual-only), and instructions preview
- `/skill install <path_or_repo>` — Install from local path/zip, Extensions registry, or GitHub
- `/skill update <skill_id>` — Fast-forward update Git-backed skills or refresh local metadata/cache (prints `npx skills update` tip for Vercel-managed dirs)
- `/skill remove <skill_id>` — Remove local custom skills, or safely disable directory-backed skills without deleting shared folders
- `/skill enable <skill_id>` / `/skill disable <skill_id>` — Toggle persisted activation state
- `/skill assign <skill_id> <kitty>` / `/skill unassign <skill_id> <kitty>` — Bind/unbind skills per Kitty
- `/skill validate <skill_id_or_path>` — Validate frontmatter & symlink safety
- `/skill conflicts` — Inspect shadowed/duplicate skills across scopes
- `/skill refresh` — Re-scan all skill directories

## 4. Extensions UI × Vercel Skills CLI Bridge

`calc_terminal/extensions.py` and `calc_terminal/ui/extensions_panel.py` integrate directly with the Universal Agent Skills runtime:
- Built-in integration card: `vercel-skills` (`Vercel Skills CLI`, publisher `Vercel Labs`, type `integration`).
- Card metadata displays live `source_scope` tags (`[.agents]`, `[~/.config/agents]`, `[~/.agents]`, `[.cat]`, `[~/.cat]`, etc.) in amber/gold and `⚠ conflict` badges on shadowed skills (preserved across in-place `refresh_card()` updates), alongside a lightweight 1-line `#ext-skills-status` active/sync bar.
- `▲ Vercel Skills` sub-filter (`#sub-vercel`) and modal launcher (`#ext-vercel-btn` → `_VercelSkillsModal`) show live `cat-cli` / `npx` / directory counts (including `~/.config/agents/skills/`), active skill totals, and conflict totals, with Project/Global scope toggle and Discovery refresh.
- `install_vercel_skill()` validates package specs strictly (allowing only `owner/repo`, `owner/repo@skill`, or `https://github.com/owner/repo`), executes `npx --yes skills add <spec> --agent cat-cli --yes` with `shell=False`, sanitized env (stripping API keys/secrets), `CREATE_NO_WINDOW` on Windows, and a 90s timeout, and refreshes both `SkillsEngine` and `SkillRegistry`. When the published npm `skills` package does not yet recognize `cat-cli`, it reports that clearly and points to the local patch.

## 5. Diagnostics, Checkpoints & Sandbox Honesty

- `cat doctor` Section `[17]` checks core dependencies (`textual`, `rich`, `requests`, `fastapi`, `uvicorn`, `pydantic`, `watchdog`), active provider/model and `api_key=SET|MISSING/NO-KEY` (never printing secret values), `node`/`npx`/`cat-cli` availability, `.agents`/`~/.config/agents`/`~/.agents`/`.cat`/`~/.cat` skill counts, conflict count, and Extensions registry JSON validity.
- `calc_terminal/core/checkpoint.py` reloads persisted checkpoints on startup (gracefully skipping corrupt JSON), writes atomically via `.tmp` + `os.replace()`, and persists `git_ref` and `task_state`.
- `calc_terminal/sandbox.py` reports `sandboxed` and `os_rlimits` honestly (`True` only on POSIX where `setrlimit` applies; `False` on Windows, while keeping `isolated_mode=True` (`-I`), `isolated_env=True`, timeout, and temp working directory isolation).

## 6. Vercel Skills CLI Fork Contribution

Prepared locally on branch `feat/add-cat-cli` from `https://github.com/vercel-labs/skills` (UTF-8 patch saved to `docs/patches/vercel-skills-cat-cli.patch`):
- Agent ID: `cat-cli`
- Display Name: `CAT CLI`
- `skillsDir`: `.agents/skills` (Universal — zero duplicate installs)
- `globalSkillsDir`: `.agents/skills` (Universal — zero duplicate installs)
- `legacySkillsDirs` / `legacyGlobalSkillsDirs`: `[".cat/skills"]`
- Detection: checks `~/.cat`, `~/.cct_data`, or `~/.cct_welcome_seen`
- Verified via `node scripts/validate-agents.ts` (`All agents valid.`), `node scripts/sync-agents.ts`, and clean POSIX-slash `docs/agents.md` diff.
- Upstream PR prerequisites not executable in this environment: `pnpm` test/type-check/format checks, GPG-signed commits, and `gh` CLI PR creation.
