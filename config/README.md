# CAT CLI — Root Config & Required Files Index

Several configuration, packaging, ignore, and live-installer files **must stay at the repository root** so Git, pip/PyPI, Vercel, GitHub, and live one-line installers continue working properly. Do not move them into this folder.

| File at repo root | Why it must stay at root |
| --- | --- |
| `README.md` | GitHub repository homepage & PyPI long description |
| `LICENSE` | GitHub license detection & package metadata (`license-files`) |
| `pyproject.toml` | PEP 517/518 build configuration (`python -m build`, `pip install .`) |
| `setup.py` | Legacy setuptools compatibility shim |
| `MANIFEST.in` | Source distribution (`sdist`) include/prune manifest |
| `requirements.txt` | Dependency reference used by tools & hosts |
| `uv.lock` | Deterministic `uv` lockfile |
| `vercel.json` | Vercel deployment routing, headers & function config (`catx.vercel.app`) |
| `.vercelignore` | Vercel upload exclusions |
| `.gitignore` | Git ignore rules (protects `.env.local`, caches, build outputs, secrets) |
| `.gitattributes` | Git line-ending & binary rules |
| `.python-version` | Runtime version hint for pyenv / hosts |
| `.env.example` | Safe environment variable template |
| `.env.local` | Local gitignored environment overrides (never commit) |
| `install.ps1` | Live Windows URL: `irm https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main/install.ps1 \| iex` |
| `install.sh` | Live POSIX URL: `curl -fsSL https://raw.githubusercontent.com/kazizillani-oss/CAT_v1.0/main/install.sh \| bash` |

## Organized Folders
- `docs/` — Documentation, `CHANGELOG.md`, `IMPLEMENTATION_LOG.md`, `ATTRIBUTIONS.md`, `PYPI_PUBLISHING.md`, patches
- `assets/` — README badges & animated SVGs (`assets/readme/badges/`, `assets/readme/code/`), screenshots, styles
- `release/` — Built VS Code `.vsix` (`release/vsix/`), Windows installers (`release/windows/`), archived builds
- `scripts/` — Automation & helper scripts (`scripts/git_publish.py`, `scripts/legacy_web/`)
- `graphs/` — Generated graph HTML/images
