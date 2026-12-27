# Changelog

All notable verified changes for **CAT CLI (Coding Agent Terminal)** are recorded here.

## [1.0.2] / npm [1.0.2-a] — 2026-12-26

### Added
- **Recommended npm launcher (`@fomojiauth/catcli@1.0.2-a`)**: Valid SemVer prerelease above published `1.0.0` (literal `1.0.a` is rejected by npm SemVer validation). Added matching animated README badge (`assets/readme/badges/install-npm.svg`) and animated terminal SVG (`assets/readme/code/20.svg`).
- **Extensions × Vercel Skills CLI bridge**: Built-in `vercel-skills` card, `#sub-vercel` filter, `_VercelSkillsModal`, live `source_scope` and `⚠ conflict` badges, and `install_vercel_skill()` with strict spec validation and `shell=False`.
- **Diagnostics & persistence**: `cat doctor` Section `[17]` (never leaks API keys), atomic checkpoint reload (`core/checkpoint.py`), honest Windows sandbox reporting (`sandbox.py`).
- **VS Code Extension (`KaziZillani.cat-cli` v1.0.2)**: `cat.openFullscreen` (default `true`) opens/reuses CAT CLI in a maximized full-screen editor tab.
- **Website News, Changelog & Implementation Log**: Added latest release news card on homepage, moved npm to Recommended at `/docs/installation/`, and updated `/releases/`.
- **Docs & organization**: Added `config/README.md`, `docs/CHANGELOG.md`, and `docs/IMPLEMENTATION_LOG.md`.

### Fixed
- **npm 12+ install warning**: Removed blocking `postinstall` hook in `packages/cat-cli/package.json`; replaced unquoted `execSync` in `packages/cat-cli/bin/cat.js` with `execFileSync(..., { shell: false })` and added `--user` PEP 668 fallback.
- **Blank blue BIOS screen & UI lag**: Enabled `ENABLE_VIRTUAL_TERMINAL_PROCESSING` (`0x0004`) on Windows stdout, pushed `WelcomeModal` before heavy workspace autoload, removed `Enable All` button from `ExtensionsPanel`, and lazy-mounted `PermissionsSettingsPanel` (`217 → 172` startup widgets).
- **Attribution preservation**: Local skill overrides without `author` now preserve shadowed built-in `creator` (e.g., `Kazi Zillani` for `catx8085`).
- **CI (Python 3.10/3.11 & Linux)**: Fixed `\n` inside an f-string expression in `calc_terminal/web/hub_src/templates.py` (PEP 701 incompatibility) and raised POSIX sandbox limits (`512MB` / `64` procs) to prevent false kills on Linux CI runners.
- **Packaging**: Migrated `pyproject.toml` license metadata to SPDX `"MIT"` + `license-files = ["LICENSE"]`.

## [1.0.1] — 2026-12-14
- Published `cct-cli` `1.0.1` to PyPI.

## [1.0.0] — 2026-12-13
- Initial v1.0 release tag on GitHub (`CAT_v1.0`), PyPI `cct-cli` `1.0.0`, npm `@fomojiauth/catcli` `1.0.0`, and Windows `CAT-Setup.exe`.
