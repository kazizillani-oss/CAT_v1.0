# Implementation Log

Chronological engineering log of verified changes on branch `feature/agent-skills-vercel-integration`.

## 2026-12-26 — Commit `78ac9c9`
- **Unified version alignment (`1.0.2`)**: `pyproject.toml` (SPDX `MIT`), `calc_terminal/identity.py`, `packages/cat-cli/package.json`, `cat-cli/package.json`, lockfiles.
- **Extensions × Vercel Skills**: Added `BUILTIN_EXTENSIONS["vercel-skills"]`, `vercel_skills_status()`, `install_vercel_skill()`, `#sub-vercel`, `_VercelSkillsModal`, removed `#ext-enable-all`.
- **Reliability**: `doctor.py` Section `[17]`, `core/checkpoint.py` disk reload + atomic `.tmp` write, `sandbox.py` honest `_IS_POSIX` flags.
- **BIOS & startup speed**: Enabled Windows VT processing in `terminal_host.py`, fixed frame-0 flush & error logging in `cli.py`, pushed `WelcomeModal` before autoload in `ui/app.py`, lazy-mounted `PermissionsSettingsPanel` (`217 → 172` widgets).
- **VS Code extension**: Built `release/vsix/cat-cli-1.0.2.vsix` (`22 files`, `6.08 MB`) with `cat.openFullscreen` default `true`.
- **Python packaging**: Built `dist/cct_cli-1.0.2-py3-none-any.whl` (`10,281,401` B) and `dist/cct_cli-1.0.2.tar.gz` (`9,872,055` B); `twine check dist/*` passed.

## 2026-12-26 — Commit `a1a0f38`
- **npm fix**: Reproduced `npm warn install-scripts` blocked `postinstall` on npm `12.2.2`; removed hook, switched `bin/cat.js` to `execFileSync(..., { shell: false })`, added `--user` retry. Verified local install (`0` warnings) & `catx.cmd --version` → `CAT v1.0.2`.
- **Animated SVGs & web**: Added `assets/readme/badges/install-npm.svg` and `assets/readme/code/20.svg`, updated `README.md`, rebuilt static hub (`32 pages`), mirrored to `public/`.
- **Repo cleanup**: Moved 11 loose root files into `docs/`, `assets/`, `release/windows/`, `scripts/`.

## 2026-12-26 — CI & Final Release Prep
- **GitHub Actions diagnosis (`51955978114`)**: `build (3.10/3.11)` failed `flake8` due to PEP 701 `\n` inside f-string expression at `calc_terminal/web/hub_src/templates.py:1092`; `build (3.12/3.13)` failed pytest on `ubuntu-latest` (`sandbox.py` `RLIMIT_AS=256MB` / `RLIMIT_NPROC=16` tightened risk raised to `512MB` / `64` procs).
- **SemVer verification**: Verified with npm's own `semver`: `semver.valid("1.0.a") === null` (invalid), `semver.valid("1.0.2-a") === "1.0.2-a"` (`gt("1.0.0") === true`). Set npm package version to `1.0.2-a`.
- **External auth status**: `npm whoami` returned `E401 Unauthorized` and `vercel` CLI is not installed globally in this environment.
