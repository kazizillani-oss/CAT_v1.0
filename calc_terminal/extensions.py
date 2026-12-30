"""
CCT Extension Manager — Unified Extensions, Skills, Commands & Integrations (v0.7.9.10).

Central registry for Gestures, Personalize, Skills, Custom Commands, and Integrations.
Implements the full lifecycle:

    NOT_INSTALLED -> INSTALL -> INSTALLED_ENABLED
    INSTALLED_ENABLED -> DISABLE -> INSTALLED_DISABLED
    INSTALLED_DISABLED -> ENABLE -> INSTALLED_ENABLED
    INSTALLED_* -> UNINSTALL -> NOT_INSTALLED

Features:
- Unified Component Taxonomy: "extension" | "skill" | "command" | "integration"
- Rich Metadata: Stable ID, display name, author/publisher, original publication date,
  installation date, version, latest version, source, status, dependencies, permissions, errors.
- GitHub & Package Installation: Secure inspection, manifest validation, path traversal
  protection, and automated subsystem registration.
- Subsystem Integration:
    * Skills register into SkillRegistry for Kitty discovery.
    * Commands register into CustomCommandRegistry for CLI dispatch.
- Dependency checking during uninstallation.
- Preservation of built-in extensions: Gestures and Personalize (Publisher: Kazi Zillani).
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
import threading
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

# Base directory for size calculation (calc_terminal package)
_PKG_ROOT = Path(__file__).parent

def _calc_size(paths: List[Path]) -> int:
    """Sum file sizes for given paths (files or dirs)."""
    total = 0
    for p in paths:
        try:
            if p.is_file():
                total += p.stat().st_size
            elif p.is_dir():
                for f in p.rglob("*"):
                    if f.is_file():
                        try:
                            total += f.stat().st_size
                        except Exception:
                            pass
        except Exception:
            pass
    return total

def _format_size(nbytes: int) -> str:
    if nbytes < 1024:
        return f"{nbytes} B"
    if nbytes < 1024 * 1024:
        return f"{nbytes/1024:.1f} KB"
    return f"{nbytes/1024/1024:.1f} MB"

# Built-in extensions — shipped with CAT.
BUILTIN_EXTENSIONS: Dict[str, Dict[str, Any]] = {
    "gestures": {
        "id": "gestures",
        "name": "Gestures",
        "display_name": "Gestures",
        "type": "extension",
        "description": "Advanced gesture controls for CAT — double-click, long-press, swipe and custom shortcuts.",
        "icon": "✋",
        "publisher": "Kazi Zillani",
        "publisher_type": "individual",  # individual | company | organization
        "publisher_verified": True,
        "verified": True,
        "trusted": True,
        "version": "1.0.0",
        "category": "Productivity",
        "keywords": ["gestures", "shortcuts", "productivity", "touch"],
        "size_bytes": None,  # calculated lazily
        "size_display": None,
        "action": "gestures",  # header.NAV_ITEMS action id
        "kind": "builtin",
        "published_at": "2026-01-01",
        "permissions": ["input_events"],
        "dependencies": [],
        "compatibility": ">=0.7.0",
    },
    "personalize": {
        "id": "personalize",
        "name": "Personalize",
        "display_name": "Personalize",
        "type": "extension",
        "description": "AI personality, tone, custom instructions and memory — make CAT yours.",
        "icon": "🎨",
        "publisher": "Kazi Zillani",
        "publisher_type": "individual",
        "publisher_verified": True,
        "verified": True,
        "trusted": True,
        "version": "1.0.0",
        "category": "Personalization",
        "keywords": ["personalize", "personality", "tone", "instructions", "memory"],
        "size_bytes": None,
        "size_display": None,
        "action": "customize_ai",
        "kind": "builtin",
        "published_at": "2026-01-01",
        "permissions": ["preferences", "memory"],
        "dependencies": [],
        "compatibility": ">=0.7.0",
    },
    "rea": {
        "id": "rea",
        "name": "REA",
        "display_name": "REA — Reasoning & Execution Architecture",
        "type": "skill",
        "description": "Autonomous dual-track reasoning and stepwise execution architecture for complex coding agents. Formulates hypotheses, verifies edge cases, and audits outcomes. Highly credited to Morluto (@morluto).",
        "icon": "🧠",
        "publisher": "Morluto",
        "publisher_id": "@morluto",
        "publisher_type": "individual",
        "publisher_verified": True,
        "verified": True,
        "trusted": True,
        "version": "1.2.0",
        "category": "Planning",
        "keywords": ["rea", "reasoning", "execution", "planning", "agent", "morluto"],
        "size_bytes": 1024 * 36,
        "size_display": "36.0 KB",
        "action": "skill_rea",
        "kind": "builtin",
        "published_at": "2026-03-15",
        "url": "https://github.com/morluto/rea",
        "credits": "Created by Morluto (@morluto) — https://github.com/morluto/rea. Full credit for agentic reasoning architecture.",
        "permissions": ["read_files", "write_files", "shell_commands"],
        "dependencies": [],
        "compatibility": ">=0.9.0",
    },
    "archify": {
        "id": "archify",
        "name": "Archify",
        "display_name": "Archify — Codebase Architecture & Blueprinting",
        "type": "skill",
        "description": "Comprehensive codebase architecture analysis, modular system design blueprinting, and architectural constraint enforcement. Highly credited to tt-a1i (@tt-a1i).",
        "icon": "🏛️",
        "publisher": "tt-a1i",
        "publisher_id": "@tt-a1i",
        "publisher_type": "individual",
        "publisher_verified": True,
        "verified": True,
        "trusted": True,
        "version": "1.0.4",
        "category": "Architecture",
        "keywords": ["archify", "architecture", "system-design", "blueprints", "modularity", "tt-a1i"],
        "size_bytes": 1024 * 28,
        "size_display": "28.0 KB",
        "action": "skill_archify",
        "kind": "builtin",
        "published_at": "2026-04-10",
        "url": "https://github.com/tt-a1i/archify",
        "credits": "Created by tt-a1i (@tt-a1i) — https://github.com/tt-a1i/archify. Full credit for codebase architectural mapping.",
        "permissions": ["read_files"],
        "dependencies": [],
        "compatibility": ">=0.9.0",
    },
    "remotion": {
        "id": "remotion",
        "name": "Remotion",
        "display_name": "Remotion — Programmatic Video & Motion Graphics",
        "type": "skill",
        "description": "Programmatic video creation, React motion graphics, audio synchronization, and MP4 rendering with Remotion. Highly credited to Jonny Burger & the Remotion team (@remotion-dev).",
        "icon": "🎬",
        "publisher": "Jonny Burger & Remotion Dev",
        "publisher_id": "@remotion-dev",
        "publisher_type": "organization",
        "publisher_verified": True,
        "verified": True,
        "trusted": True,
        "version": "4.0.0",
        "category": "Media",
        "keywords": ["remotion", "video", "motion-graphics", "react", "rendering", "media", "jonnyburger"],
        "size_bytes": 1024 * 52,
        "size_display": "52.0 KB",
        "action": "skill_remotion",
        "kind": "builtin",
        "published_at": "2026-02-20",
        "url": "https://github.com/remotion-dev/skills",
        "credits": "Created by Jonny Burger and Remotion team (@remotion-dev) — https://github.com/remotion-dev/skills.",
        "permissions": ["read_files", "write_files", "shell_commands"],
        "dependencies": [],
        "compatibility": ">=0.9.0",
    },
    "skillopt": {
        "id": "skillopt",
        "name": "SkillOpt",
        "display_name": "SkillOpt — Agent Skill & Context Optimizer",
        "type": "skill",
        "description": "Algorithmic skill selection, context pruning, prompt optimization, and tool execution cost minimization for AI agents. Highly credited to Microsoft Research (@microsoft).",
        "icon": "⚡",
        "publisher": "Microsoft Research",
        "publisher_id": "@microsoft",
        "publisher_type": "organization",
        "publisher_verified": True,
        "verified": True,
        "trusted": True,
        "version": "1.1.0",
        "category": "Optimization",
        "keywords": ["skillopt", "optimization", "context-pruning", "token-reduction", "microsoft", "performance"],
        "size_bytes": 1024 * 34,
        "size_display": "34.0 KB",
        "action": "skill_skillopt",
        "kind": "builtin",
        "published_at": "2026-05-01",
        "url": "https://github.com/microsoft/skillopt",
        "credits": "Created by Microsoft Research (@microsoft) — https://github.com/microsoft/skillopt. Full credit for agent context & skill optimization.",
        "permissions": ["read_files"],
        "dependencies": [],
        "compatibility": ">=0.9.0",
    },
    "page-mascot": {
        "id": "page-mascot",
        "name": "Page Mascot",
        "display_name": "Page Mascot — Interactive Cursor Companion",
        "type": "skill",
        "description": "Interactive cursor-tracking mascot, sprite animation controller, and companion reactivity widget for TUIs and web dashboards. Highly credited to nilbuild (@nilbuild).",
        "icon": "🐱",
        "publisher": "nilbuild",
        "publisher_id": "@nilbuild",
        "publisher_type": "individual",
        "publisher_verified": True,
        "verified": True,
        "trusted": True,
        "version": "1.0.2",
        "category": "Design",
        "keywords": ["page-mascot", "mascot", "companion", "cursor-tracking", "interactive", "nilbuild", "sprites"],
        "size_bytes": 1024 * 42,
        "size_display": "42.0 KB",
        "action": "skill_page_mascot",
        "kind": "builtin",
        "published_at": "2026-06-12",
        "url": "https://github.com/nilbuild/page-mascot",
        "credits": "Created by nilbuild (@nilbuild) — https://github.com/nilbuild/page-mascot. Full credit for interactive cursor companion mascots.",
        "permissions": ["read_files", "write_files"],
        "dependencies": [],
        "compatibility": ">=0.9.0",
    },
    "frontend-design": {
        "id": "frontend-design",
        "name": "Frontend Design",
        "display_name": "Frontend Design — Modern UI/UX & Responsive Systems",
        "type": "skill",
        "description": "Production-grade frontend design system: tactile 3D tall bevels, WCAG AA color science, fluid responsive layouts, and polished micro-interactions. Highly credited to Anthropic Quickstarts & Antigravity Design (@anthropic).",
        "icon": "✨",
        "publisher": "Anthropic & Antigravity Design",
        "publisher_id": "@anthropic",
        "publisher_type": "organization",
        "publisher_verified": True,
        "verified": True,
        "trusted": True,
        "version": "2.1.0",
        "category": "Design",
        "keywords": ["frontend-design", "design", "ui", "ux", "responsive", "typography", "tall-bevel", "anthropic"],
        "size_bytes": 1024 * 48,
        "size_display": "48.0 KB",
        "action": "skill_frontend_design",
        "kind": "builtin",
        "published_at": "2026-07-04",
        "url": "https://github.com/anthropics/anthropic-quickstarts",
        "credits": "Anthropic Quickstarts Standards & Antigravity Design (@anthropic). Full credit for tactile UI systems.",
        "permissions": ["read_files", "write_files"],
        "dependencies": [],
        "compatibility": ">=0.9.0",
    },
    "skill-creator": {
        "id": "skill-creator",
        "name": "Skill Creator",
        "display_name": "Skill Creator — Agent Skill Authoring & Packaging",
        "type": "skill",
        "description": "Comprehensive guidelines, validation checks, and templates for designing and packaging reusable Agent Skills with YAML frontmatter, execution constraints, and tool handoffs. Highly credited to Anthropic (@anthropic).",
        "icon": "🛠️",
        "publisher": "Anthropic",
        "publisher_id": "@anthropic",
        "publisher_type": "organization",
        "publisher_verified": True,
        "verified": True,
        "trusted": True,
        "version": "1.0.0",
        "category": "Tools",
        "keywords": ["skill-creator", "skills", "agent-skills", "anthropic", "packaging", "prompts"],
        "size_bytes": 1024 * 32,
        "size_display": "32.0 KB",
        "action": "skill_skill_creator",
        "kind": "builtin",
        "published_at": "2026-08-15",
        "url": "https://github.com/anthropics/skills/tree/main/skills/skill-creator",
        "credits": "Created by Anthropic (@anthropic) — https://github.com/anthropics/skills/tree/main/skills/skill-creator. Full credit for agent skill authoring and packaging guidelines.",
        "permissions": ["read_files", "write_files"],
        "dependencies": [],
        "compatibility": ">=0.9.0",
    },
    "find-skills": {
        "id": "find-skills",
        "name": "Find Skills",
        "display_name": "Find Skills — Agent Skills Discovery & Search",
        "type": "skill",
        "description": "Interactive search, evaluation, and safe installation of agent skills from GitHub repositories, packages, and community catalogues. Highly credited to Vercel Labs (@vercel-labs).",
        "icon": "🔍",
        "publisher": "Vercel Labs",
        "publisher_id": "@vercel-labs",
        "publisher_type": "organization",
        "publisher_verified": True,
        "verified": True,
        "trusted": True,
        "version": "1.0.0",
        "category": "Tools",
        "keywords": ["find-skills", "skill-finder", "discovery", "vercel", "vercel-labs", "registry", "catalog"],
        "size_bytes": 1024 * 30,
        "size_display": "30.0 KB",
        "action": "skill_find_skills",
        "kind": "builtin",
        "published_at": "2026-09-01",
        "url": "https://github.com/vercel-labs/skills/blob/main/skills/find-skills/SKILL.md",
        "credits": "Created by Vercel Labs (@vercel-labs) — https://github.com/vercel-labs/skills/blob/main/skills/find-skills/SKILL.md. Full credit for agent skill search and discovery.",
        "permissions": ["read_files", "network"],
        "dependencies": [],
        "compatibility": ">=0.9.0",
    },
    "vercel-skills": {
        "id": "vercel-skills",
        "name": "Vercel Skills CLI",
        "display_name": "Vercel Skills CLI — Universal Agent Skills Bridge",
        "type": "integration",
        "description": "Connects CAT Extensions directly to the Vercel Skills CLI (`npx skills`) using `.cat/skills/` / `~/.cat/skills/` and Universal `.agents/skills/` / `~/.agents/skills/` discovery with agent target `cat-cli`.",
        "icon": "▲",
        "publisher": "Vercel Labs",
        "publisher_id": "@vercel-labs",
        "publisher_type": "organization",
        "publisher_verified": True,
        "verified": True,
        "trusted": True,
        "version": "1.0.0",
        "category": "Integrations",
        "keywords": ["vercel", "vercel-skills", "skills", "cat-cli", "agents", "npx", "universal"],
        "size_bytes": 1024 * 24,
        "size_display": "24.0 KB",
        "action": "vercel_skills",
        "kind": "builtin",
        "published_at": "2026-12-26",
        "url": "https://github.com/vercel-labs/skills",
        "credits": "Universal Agent Skills standard by Vercel Labs (@vercel-labs) — https://github.com/vercel-labs/skills.",
        "permissions": ["read_files", "network", "process_spawn"],
        "dependencies": [],
        "compatibility": ">=1.0.0",
    },
}

# For size, map each builtin to its source files/dirs
_BUILTIN_PATHS = {
    "gestures": [_PKG_ROOT / "gestures", _PKG_ROOT / "ui" / "gestures_panel.py"],
    "personalize": [_PKG_ROOT / "ai_personalization.py", _PKG_ROOT / "ui" / "personalize_center.py"],
    "catx8085": [_PKG_ROOT / "skills" / "builtin" / "catx8085"],
}

# Backward compat alias (old code imported EXTENSIONS)
EXTENSIONS = BUILTIN_EXTENSIONS

# Canonical alias mapping so short builtin IDs never duplicate manifest skills
_CANONICAL_SKILL_ALIASES = {
    "rea": "rea-reverse-engineer",
    "remotion": "remotion-best-practices",
    "skillopt": "skillopt-sleep",
}
_REVERSE_SKILL_ALIASES = {v: k for k, v in _CANONICAL_SKILL_ALIASES.items()}

# Registry file (source of truth)
REGISTRY_FILE = Path.home() / ".cct_extensions_registry.json"

# Directory for custom user extensions
CUSTOM_EXTENSIONS_DIR = Path.home() / ".cct_extensions"
_LEGACY_CONFIG_KEY = "extensions"

_lock = threading.RLock()

# In-memory cache of registry state
_cached_state: Optional[Dict[str, Dict[str, Any]]] = None
_cached_mtime: float = -1.0
_cached_reg_path: str = ""


def _load_registry() -> Dict[str, Dict[str, Any]]:
    global _cached_state, _cached_mtime, _cached_reg_path
    with _lock:
        reg_str = str(REGISTRY_FILE)
        try:
            exists = REGISTRY_FILE.exists()
            mtime = REGISTRY_FILE.stat().st_mtime_ns if exists else 0
            if _cached_state is not None and _cached_reg_path == reg_str and mtime == _cached_mtime:
                return dict(_cached_state)
        except Exception:
            exists = False
            mtime = 0

        data: Dict[str, Dict[str, Any]] = {}
        if REGISTRY_FILE.exists():
            try:
                with open(REGISTRY_FILE, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                    if isinstance(raw, dict):
                        if "extensions" in raw and isinstance(raw["extensions"], dict):
                            data = raw["extensions"]
                        else:
                            data = raw
                        filtered = {}
                        for k, v in data.items():
                            if isinstance(v, dict):
                                filtered[str(k)] = {
                                    "installed": bool(v.get("installed", False)),
                                    "enabled": bool(v.get("enabled", False)),
                                    "version": str(v.get("version", "")),
                                    "install_time": float(v.get("install_time", 0) or 0),
                                    "size_bytes": int(v.get("size_bytes", 0) or 0),
                                    "type": str(v.get("type", "extension")),
                                    "published_at": v.get("published_at"),
                                    "updated_at": float(v.get("updated_at", 0) or 0),
                                    "source": str(v.get("source", "")),
                                    "permissions": list(v.get("permissions", [])),
                                    "dependencies": list(v.get("dependencies", [])),
                                    "manifest": v.get("manifest", {}),
                                    "install_error": v.get("install_error"),
                                    "runtime_error": v.get("runtime_error"),
                                }
                            elif isinstance(v, bool):
                                filtered[str(k)] = {
                                    "installed": True,
                                    "enabled": bool(v),
                                    "version": "",
                                    "install_time": 0,
                                    "size_bytes": 0,
                                    "type": "extension",
                                    "permissions": [],
                                    "dependencies": [],
                                }
                        data = filtered
            except Exception:
                data = {}

        # Migration from legacy config.extensions (simple bool dict, only within matching home/data dir)
        if not data and not REGISTRY_FILE.exists():
            try:
                from . import config as _cfg
                cfg_path = getattr(_cfg, "CONFIG_PATH", "")
                if cfg_path and Path(cfg_path).parent.resolve() == REGISTRY_FILE.parent.resolve():
                    legacy = getattr(_cfg.load_config(), "extensions", None) or {}
                    if isinstance(legacy, dict) and legacy:
                        for k, v in legacy.items():
                            if k in BUILTIN_EXTENSIONS:
                                b_meta = BUILTIN_EXTENSIONS[k]
                                if isinstance(v, bool):
                                    data[str(k)] = {
                                        "installed": True,
                                        "enabled": bool(v),
                                    "version": b_meta.get("version", "1.0.0"),
                                    "install_time": time.time(),
                                    "size_bytes": _get_size_for(k),
                                    "type": b_meta.get("type", "extension"),
                                    "published_at": b_meta.get("published_at"),
                                    "permissions": b_meta.get("permissions", []),
                                    "dependencies": b_meta.get("dependencies", []),
                                }
                            elif isinstance(v, dict):
                                data[str(k)] = {
                                    "installed": bool(v.get("installed", True)),
                                    "enabled": bool(v.get("enabled", True)),
                                    "version": str(v.get("version", b_meta.get("version", "1.0.0"))),
                                    "install_time": float(v.get("install_time", 0) or time.time()),
                                    "size_bytes": int(v.get("size_bytes", 0) or _get_size_for(k)),
                                    "type": str(v.get("type", b_meta.get("type", "extension"))),
                                    "published_at": v.get("published_at", b_meta.get("published_at")),
                                    "permissions": list(v.get("permissions", b_meta.get("permissions", []))),
                                    "dependencies": list(v.get("dependencies", b_meta.get("dependencies", []))),
                                }
            except Exception:
                pass

        _cached_state = dict(data)
        _cached_reg_path = reg_str
        try:
            _cached_mtime = REGISTRY_FILE.stat().st_mtime if REGISTRY_FILE.exists() else 0.0
        except Exception:
            _cached_mtime = 0.0
        return dict(data)


def _save_registry(data: Dict[str, Dict[str, Any]]):
    global _cached_state, _cached_mtime, _cached_reg_path
    with _lock:
        try:
            REGISTRY_FILE.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "version": 1,
                "updated": time.time(),
                "extensions": data,
            }
            with open(REGISTRY_FILE, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            _cached_state = dict(data)
            _cached_reg_path = str(REGISTRY_FILE)
            try:
                _cached_mtime = REGISTRY_FILE.stat().st_mtime_ns
            except Exception:
                _cached_mtime = 0
            # Sync to config.extensions for backward compat
            try:
                from . import config as _cfg
                cfg = _cfg.load_config()
                legacy = {}
                for k, v in data.items():
                    if v.get("installed"):
                        legacy[k] = bool(v.get("enabled", False))
                cfg.extensions = legacy
                _cfg.save_config(cfg)
            except Exception:
                pass
        except Exception:
            pass


def _get_size_for(ext_id: str) -> int:
    """Calculate size for extension from its source files."""
    meta = BUILTIN_EXTENSIONS.get(ext_id)
    if meta and meta.get("size_bytes"):
        return int(meta["size_bytes"])
    paths = _BUILTIN_PATHS.get(ext_id, [])
    nbytes = _calc_size(paths) if paths else 0
    if nbytes == 0:
        ext_dir = CUSTOM_EXTENSIONS_DIR / ext_id
        if ext_dir.exists():
            nbytes = _calc_size([ext_dir])
    if nbytes == 0:
        nbytes = 1024 * 100
    return nbytes


# --------------------------------------------------------------------------
# Public ExtensionManager API
# --------------------------------------------------------------------------

def discover() -> List[Dict[str, Any]]:
    """Discover available extensions (built-in + installed third-party)."""
    return list_extensions()

def _normalize_id(extension_id: str) -> str:
    return _CANONICAL_SKILL_ALIASES.get(extension_id, extension_id)


def _get_registry_record(data: Dict[str, Dict[str, Any]], extension_id: str) -> Optional[Dict[str, Any]]:
    cid = _normalize_id(extension_id)
    if cid in data:
        return data[cid]
    if extension_id in data:
        return data[extension_id]
    rev = _REVERSE_SKILL_ALIASES.get(cid)
    if rev and rev in data:
        return data[rev]
    return None


def is_installed(extension_id: str) -> bool:
    """Return True ONLY when the extension/skill is explicitly installed in REGISTRY_FILE."""
    data = _load_registry()
    rec = _get_registry_record(data, extension_id)
    if rec is not None:
        return bool(rec.get("installed", False))
    return False

def is_enabled(extension_id: str) -> bool:
    if not is_installed(extension_id):
        return False
    data = _load_registry()
    rec = _get_registry_record(data, extension_id)
    if rec is not None and "enabled" in rec:
        return bool(rec.get("enabled", False))
    return False

def is_disabled(extension_id: str) -> bool:
    return is_installed(extension_id) and not is_enabled(extension_id)

def get_state(extension_id: str) -> str:
    """Return state string: NOT_INSTALLED | INSTALLED_DISABLED | INSTALLED_ENABLED."""
    if not is_installed(extension_id):
        return "NOT_INSTALLED"
    if is_enabled(extension_id):
        return "INSTALLED_ENABLED"
    return "INSTALLED_DISABLED"

def _reg_flags(data: Dict[str, Dict[str, Any]], extension_id: str) -> tuple[bool, bool, str]:
    rec = _get_registry_record(data, extension_id)
    if rec is None:
        return False, False, "NOT_INSTALLED"
    inst = bool(rec.get("installed", False))
    enab = bool(rec.get("enabled", False)) if inst else False
    state = "INSTALLED_ENABLED" if enab else ("INSTALLED_DISABLED" if inst else "NOT_INSTALLED")
    return inst, enab, state


def get_metadata(extension_id: str, _registry_data: Optional[Dict[str, Dict[str, Any]]] = None, _skills_eng=None) -> Optional[Dict[str, Any]]:
    """Return full rich metadata for extension, including live size, installed/enabled."""
    cid = _CANONICAL_SKILL_ALIASES.get(extension_id, extension_id)
    base = BUILTIN_EXTENSIONS.get(extension_id) or BUILTIN_EXTENSIONS.get(_REVERSE_SKILL_ALIASES.get(cid, ""))
    data = _registry_data if _registry_data is not None else _load_registry()
    rec = _get_registry_record(data, cid) or _get_registry_record(data, extension_id) or {}

    if not base or cid != extension_id or cid in _REVERSE_SKILL_ALIASES:
        # Check SkillsEngine first for canonical manifest/personal skill metadata
        try:
            if _skills_eng is None:
                from .skills.engine import get_skills_engine
                _skills_eng = get_skills_engine()
            sk_eng = _skills_eng.get_skill(cid)
            if sk_eng:
                inst, enab, state = _reg_flags(data, cid)
                custom_manifest = {}
                custom_dir = CUSTOM_EXTENSIONS_DIR / cid
                custom_mf = custom_dir / "extension.json"
                if custom_mf.is_file():
                    try:
                        custom_manifest = json.loads(custom_mf.read_text(encoding="utf-8"))
                    except Exception:
                        custom_manifest = {}
                is_custom = bool(custom_manifest) or sk_eng.category == "personal"
                nbytes = _calc_size([custom_dir]) if custom_dir.exists() else (1024 * 32)
                src_scope = str(getattr(sk_eng, "source_scope", "") or "")
                origin_dir = str(getattr(sk_eng, "origin_dir", "") or "")
                local_path = str(getattr(sk_eng, "local_path", "") or "")
                try:
                    conflicts = _skills_eng.get_conflicts() if hasattr(_skills_eng, "get_conflicts") else []
                    has_conflict = any(str(c.get("skill_id", "")).lower() == cid.lower() for c in conflicts)
                except Exception:
                    has_conflict = False
                return {
                    "id": cid,
                    "name": custom_manifest.get("name") or sk_eng.name,
                    "display_name": custom_manifest.get("display_name") or custom_manifest.get("name") or sk_eng.name,
                    "type": "skill",
                    "description": custom_manifest.get("description") or sk_eng.description,
                    "icon": custom_manifest.get("icon") or sk_eng.icon,
                    "publisher": custom_manifest.get("publisher") or sk_eng.creator,
                    "publisher_id": sk_eng.github_username,
                    "publisher_type": "organization" if any(k in sk_eng.github_username.lower() for k in ("anthropic", "microsoft", "cloudflare", "cat", "remotion", "vercel")) else "individual",
                    "publisher_verified": not is_custom,
                    "verified": not is_custom,
                    "trusted": True,
                    "version": custom_manifest.get("version") or sk_eng.version,
                    "category": custom_manifest.get("category") or sk_eng.category.title(),
                    "keywords": custom_manifest.get("keywords") or [cid, sk_eng.category, sk_eng.creator],
                    "size_bytes": nbytes,
                    "size_display": _format_size(nbytes),
                    "installed": inst,
                    "enabled": enab,
                    "install_time": rec.get("install_time", 0) if rec else 0,
                    "updated_at": rec.get("updated_at", 0) if rec else 0,
                    "install_source": "local" if bool(custom_manifest) else ("personal" if sk_eng.category == "personal" else "builtin"),
                    "source_scope": src_scope,
                    "origin_dir": origin_dir,
                    "local_path": local_path,
                    "has_conflict": has_conflict,
                    "permissions": list(custom_manifest.get("permissions") or ["read_files"]),
                    "dependencies": [],
                    "cat_compatibility": ">=0.9.0",
                    "platform_compatibility": ["windows", "linux", "darwin"],
                    "install_error": None,
                    "runtime_error": None,
                    "state": state,
                    "kind": "custom" if bool(custom_manifest) else ("personal" if sk_eng.category == "personal" else "builtin"),
                    "action": f"skill_{cid}",
                    "repository": sk_eng.repository,
                    "license": sk_eng.license_name,
                }
        except Exception:
            pass

    if not base:
        # Check custom extension directory ~/.cct_extensions/<id>/
        ext_dir = CUSTOM_EXTENSIONS_DIR / cid
        manifest_file = ext_dir / "extension.json"
        manifest = {}
        if manifest_file.exists():
            try:
                with open(manifest_file, "r", encoding="utf-8") as f:
                    manifest = json.load(f)
            except Exception:
                pass
        if not manifest and rec and isinstance(rec.get("manifest"), dict):
            manifest = rec["manifest"]

        if manifest or rec:
            cached_sz = rec.get("size_bytes") if rec else None
            nbytes = int(cached_sz) if cached_sz else (_calc_size([ext_dir]) if ext_dir.exists() else 1024 * 64)
            display_name = manifest.get("display_name") or manifest.get("name") or extension_id.title()
            ctype = str(manifest.get("type") or rec.get("type") or "extension").lower()
            src_scope = str(manifest.get("source_scope") or rec.get("source_scope") or ("personal" if ctype == "skill" else "local"))
            local_path = str(manifest.get("local_path") or rec.get("local_path") or (str(ext_dir) if ext_dir.exists() else ""))
            return {
                "id": extension_id,
                "name": display_name,
                "display_name": display_name,
                "type": ctype,
                "description": manifest.get("description", rec.get("description", "Custom user component")),
                "icon": manifest.get("icon", "🧠" if ctype == "skill" else "🧩"),
                "publisher": manifest.get("publisher", rec.get("publisher", "Unknown")),
                "publisher_type": manifest.get("publisher_type", "individual"),
                "publisher_verified": False,
                "verified": False,
                "trusted": bool(manifest.get("trusted", rec.get("trusted", False))),
                "version": manifest.get("version", rec.get("version", "1.0.0")),
                "category": manifest.get("category", "Custom"),
                "keywords": manifest.get("keywords", ["custom", ctype, extension_id]),
                "size_bytes": nbytes,
                "size_display": _format_size(nbytes),
                "installed": bool(rec.get("installed", False)),
                "enabled": bool(rec.get("enabled", False)) if bool(rec.get("installed", False)) else False,
                "install_time": rec.get("install_time", 0),
                "published_at": manifest.get("published_at", rec.get("published_at")),
                "updated_at": rec.get("updated_at", 0),
                "install_source": rec.get("source", "local"),
                "source_scope": src_scope,
                "local_path": local_path,
                "permissions": list(manifest.get("permissions") or rec.get("permissions") or []),
                "dependencies": list(manifest.get("dependencies") or rec.get("dependencies") or []),
                "cat_compatibility": manifest.get("compatibility", ">=0.7.0"),
                "platform_compatibility": manifest.get("platforms", ["windows", "linux", "darwin"]),
                "install_error": rec.get("install_error"),
                "runtime_error": rec.get("runtime_error"),
                "state": _reg_flags(data, extension_id)[2],
                "kind": "custom",
                "action": manifest.get("action", f"skill_{extension_id}" if ctype == "skill" else f"ext_{extension_id}"),
            }
        try:
            from .skills.registry import get_skill_registry
            sk_reg = get_skill_registry().get(cid)
            if sk_reg is not None and (getattr(sk_reg, "builtin", False) or cid in data or (CUSTOM_EXTENSIONS_DIR / cid).exists()):
                inst, enab, sk_state = _reg_flags(data, cid)
                return {
                    "id": cid,
                    "name": sk_reg.name,
                    "display_name": sk_reg.name,
                    "type": "skill",
                    "description": sk_reg.description,
                    "icon": "🧩",
                    "publisher": "CAT Skills Registry",
                    "publisher_type": "official" if getattr(sk_reg, "builtin", False) else "individual",
                    "publisher_verified": bool(getattr(sk_reg, "builtin", False)),
                    "verified": bool(getattr(sk_reg, "builtin", False)),
                    "trusted": bool(getattr(sk_reg, "builtin", False)),
                    "version": getattr(sk_reg, "version", "1.0.0"),
                    "category": str(getattr(sk_reg, "category", "general")).title(),
                    "keywords": list(getattr(sk_reg, "tags", []) or [cid]),
                    "size_bytes": 1024 * 16,
                    "size_display": "16.0 KB",
                    "installed": inst,
                    "enabled": enab,
                    "install_time": rec.get("install_time", 0) if rec else 0,
                    "updated_at": rec.get("updated_at", 0) if rec else 0,
                    "install_source": "builtin" if getattr(sk_reg, "builtin", False) else "local",
                    "permissions": [k for k, v in (getattr(sk_reg, "permission_scope", {}) or {}).items() if v],
                    "dependencies": [],
                    "cat_compatibility": ">=0.9.0",
                    "platform_compatibility": ["windows", "linux", "darwin"],
                    "install_error": rec.get("install_error") if rec else None,
                    "runtime_error": rec.get("runtime_error") if rec else None,
                    "state": sk_state,
                    "kind": "builtin" if getattr(sk_reg, "builtin", False) else "custom",
                    "action": f"skill_{cid}",
                }
        except Exception:
            pass
        return None

    # Built-in extension
    installed, enabled, ext_state = _reg_flags(data, extension_id)
    nbytes = rec.get("size_bytes") if rec else None
    if not nbytes:
        nbytes = _get_size_for(extension_id)

    meta = dict(base)
    src_scope = "builtin"
    origin_dir = ""
    local_path = ""
    has_conflict = False
    if base.get("type") == "skill":
        try:
            if _skills_eng is None:
                from .skills.engine import get_skills_engine
                _skills_eng = get_skills_engine()
            sk_eng = _skills_eng.get_skill(cid) or _skills_eng.get_skill(extension_id)
            if sk_eng is not None:
                src_scope = str(getattr(sk_eng, "source_scope", "builtin") or "builtin")
                origin_dir = str(getattr(sk_eng, "origin_dir", "") or "")
                local_path = str(getattr(sk_eng, "local_path", "") or "")
                conflicts = _skills_eng.get_conflicts() if hasattr(_skills_eng, "get_conflicts") else []
                has_conflict = any(
                    str(c.get("skill_id", "")).lower() in (cid.lower(), extension_id.lower())
                    for c in conflicts
                )
        except Exception:
            pass
    meta.update({
        "size_bytes": nbytes,
        "size_display": _format_size(nbytes),
        "installed": installed,
        "enabled": enabled,
        "state": ext_state,
        "install_time": rec.get("install_time", 0) if rec else 0,
        "updated_at": rec.get("updated_at", 0) if rec else 0,
        "install_source": "builtin",
        "source_scope": src_scope,
        "origin_dir": origin_dir,
        "local_path": local_path,
        "has_conflict": has_conflict,
        "install_error": rec.get("install_error"),
        "runtime_error": rec.get("runtime_error"),
    })
    return meta

def get_size(extension_id: str) -> int:
    meta = get_metadata(extension_id)
    return int(meta["size_bytes"]) if meta else 0

def list_extensions(category: Optional[str] = None, component_type: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    List all available extensions (built-in + discovered) with live states,
    with optional filtering by category or component type (extension/skill/command/integration).
    """
    out = []
    seen = set()
    data = _load_registry()
    try:
        from .skills.engine import get_skills_engine
        _sk_eng = get_skills_engine()
    except Exception:
        _sk_eng = None
    # Built-ins first (deduplicate aliased skill entries onto canonical manifest IDs)
    for kid in BUILTIN_EXTENSIONS:
        cid = _CANONICAL_SKILL_ALIASES.get(kid, kid)
        if cid in seen:
            continue
        meta = get_metadata(cid, _registry_data=data, _skills_eng=_sk_eng) or get_metadata(kid, _registry_data=data, _skills_eng=_sk_eng)
        if meta:
            out.append(meta)
            seen.add(cid)
            seen.add(kid)
    # Discover custom extensions from ~/.cct_extensions
    if CUSTOM_EXTENSIONS_DIR.exists():
        try:
            for sub in CUSTOM_EXTENSIONS_DIR.iterdir():
                if sub.is_dir():
                    cid = _CANONICAL_SKILL_ALIASES.get(sub.name, sub.name)
                    if cid not in seen:
                        meta = get_metadata(cid, _registry_data=data, _skills_eng=_sk_eng)
                        if meta:
                            out.append(meta)
                            seen.add(cid)
        except Exception:
            pass
    # Add any custom installed extensions in registry not in directories
    for kid in data:
        cid = _CANONICAL_SKILL_ALIASES.get(kid, kid)
        if cid not in seen:
            meta = get_metadata(cid, _registry_data=data, _skills_eng=_sk_eng)
            if meta:
                out.append(meta)
                seen.add(cid)

    # Discover progressive-disclosure & personal skills directly from SkillsEngine
    try:
        if _sk_eng is not None:
            _sk_eng.load_personal_skills()
            for sk in _sk_eng.list_skills():
                sid = _CANONICAL_SKILL_ALIASES.get(sk.skill_id, sk.skill_id)
                if sid not in seen:
                    meta = get_metadata(sid, _registry_data=data, _skills_eng=_sk_eng)
                    if meta:
                        out.append(meta)
                        seen.add(sid)
    except Exception:
        pass

    # Discover additional skills registered only in SkillRegistry (deduplicated)
    try:
        from .skills.registry import get_skill_registry
        for sk in get_skill_registry().list_skills():
            sk_id = _CANONICAL_SKILL_ALIASES.get(sk.id, sk.id)
            if sk_id not in seen:
                inst, enab, state = _reg_flags(data, sk_id)
                sk_meta = {
                    "id": sk_id,
                    "name": sk.name,
                    "display_name": sk.name,
                    "type": "skill",
                    "description": sk.description,
                    "icon": "🧠",
                    "publisher": getattr(sk, "author", "CAT Skill System"),
                    "publisher_type": "organization" if getattr(sk, "builtin", False) else "individual",
                    "publisher_verified": getattr(sk, "builtin", False),
                    "verified": getattr(sk, "builtin", False),
                    "trusted": True,
                    "version": sk.version,
                    "category": sk.category.title(),
                    "keywords": sk.tags,
                    "size_bytes": 1024 * 32,
                    "size_display": "32.0 KB",
                    "installed": inst,
                    "enabled": enab,
                    "state": state,
                    "install_time": sk.created_at,
                    "updated_at": sk.updated_at,
                    "install_source": "builtin" if sk.builtin else "skill_registry",
                    "permissions": [k for k, v in sk.permission_scope.items() if v],
                    "dependencies": sk.required_tools,
                    "cat_compatibility": ">=0.9.0",
                    "kind": "builtin" if sk.builtin else "skill",
                    "action": f"skill_{sk_id}",
                }
                out.append(sk_meta)
                seen.add(sk_id)
    except Exception:
        pass

    # Discover registered MCP servers and bridge them into Extensions Panel
    try:
        from . import mcp as _mcp
        for s in _mcp.load_servers():
            sid = f"mcp_{s.get('id', '')}"
            if sid not in seen:
                st = _mcp.server_status(s)
                tools_list = s.get("tools") or []
                tools_desc = f"Tools: {', '.join(tools_list[:4])}" if tools_list else "Dynamic MCP Protocol Tools"
                mcp_enabled = bool(s.get("enabled", False))
                mcp_meta = {
                    "id": sid,
                    "name": s.get("name") or s.get("id"),
                    "display_name": f"🔌 MCP: {s.get('name') or s.get('id')}",
                    "type": "skill",
                    "description": f"MCP Protocol Server ({s.get('command') or s.get('url')}). {tools_desc}. Status: {st.get('state', 'ready')}.",
                    "icon": "🔌",
                    "publisher": s.get("creator") or s.get("publisher") or "Model Context Protocol",
                    "publisher_type": "organization",
                    "publisher_verified": True,
                    "verified": True,
                    "trusted": True,
                    "version": s.get("version") or "1.0.0",
                    "category": "MCP Server",
                    "keywords": ["mcp", "server", "tools", "protocol", s.get("id", "")],
                    "size_bytes": 1024 * 50,
                    "size_display": "50.0 KB",
                    "installed": True,
                    "enabled": mcp_enabled,
                    "state": "INSTALLED_ENABLED" if mcp_enabled else "INSTALLED_DISABLED",
                    "install_time": time.time(),
                    "updated_at": time.time(),
                    "install_source": "mcp_registry",
                    "permissions": ["mcp_tools", "network" if s.get("url") else "process_spawn"],
                    "dependencies": [],
                    "cat_compatibility": ">=0.9.0",
                    "kind": "mcp",
                    "action": f"mcp_connect_{s.get('id')}",
                }
                out.append(mcp_meta)
                seen.add(sid)
    except Exception:
        pass

    # Apply filters
    if category:
        cat_low = category.strip().lower()
        out = [m for m in out if str(m.get("category", "")).lower() == cat_low]
    if component_type:
        type_low = component_type.strip().lower()
        if type_low != "all":
            out = [m for m in out if str(m.get("type", "extension")).lower() == type_low]

    return out

def list_installed(component_type: Optional[str] = None) -> List[Dict[str, Any]]:
    return [m for m in list_extensions(component_type=component_type) if m.get("installed")]

def list_enabled(component_type: Optional[str] = None) -> List[Dict[str, Any]]:
    return [m for m in list_extensions(component_type=component_type) if m.get("enabled") and m.get("installed")]

# --------------------------------------------------------------------------
# Lifecycle: INSTALL -> ENABLE -> DISABLE -> UPDATE -> UNINSTALL
# --------------------------------------------------------------------------

def install(extension_id: str) -> Tuple[bool, str]:
    """INSTALL: NOT_INSTALLED -> INSTALLED_ENABLED. Returns (ok, msg)."""
    cid = _normalize_id(extension_id)
    rev_id = _REVERSE_SKILL_ALIASES.get(cid)
    builtin_key = extension_id if extension_id in BUILTIN_EXTENSIONS else (rev_id if rev_id in BUILTIN_EXTENSIONS else (cid if cid in BUILTIN_EXTENSIONS else None))

    # 1. If it's a built-in extension (preferring SkillsEngine canonical record for canonical skills)
    is_skill_alias = bool(rev_id or (builtin_key and BUILTIN_EXTENSIONS[builtin_key].get("type") == "skill"))
    if builtin_key and not is_skill_alias:
        data = _load_registry()
        rec = _get_registry_record(data, builtin_key)
        if rec and rec.get("installed"):
            if not rec.get("enabled"):
                rec["enabled"] = True
                _save_registry(data)
                return True, f"✓ {BUILTIN_EXTENSIONS[builtin_key]['display_name']} enabled"
            return False, f"{extension_id} is already installed"

        nbytes = _get_size_for(builtin_key)
        b_meta = BUILTIN_EXTENSIONS[builtin_key]
        data[cid] = {
            "installed": True,
            "enabled": True,
            "version": b_meta.get("version", "1.0.0"),
            "install_time": time.time(),
            "published_at": b_meta.get("published_at"),
            "type": b_meta.get("type", "extension"),
            "permissions": b_meta.get("permissions", []),
            "dependencies": b_meta.get("dependencies", []),
            "size_bytes": nbytes,
            "source": "builtin",
        }
        if extension_id != cid:
            data.pop(extension_id, None)
        _save_registry(data)
        return True, f"✓ {b_meta.get('display_name', cid)} installed successfully"

    # 2. If it's a built-in skill or registered skill
    try:
        from .skills.engine import get_skills_engine
        sk_eng = get_skills_engine().get_skill(cid)
        if sk_eng:
            data = _load_registry()
            rec = _get_registry_record(data, cid)
            if rec and rec.get("installed"):
                if not rec.get("enabled"):
                    return enable(cid)
                return False, f"Skill '{sk_eng.name}' is already installed"
            data[cid] = {
                "installed": True,
                "enabled": True,
                "version": sk_eng.version,
                "install_time": time.time(),
                "type": "skill",
                "source": "personal" if sk_eng.category == "personal" else "builtin",
                "display_name": sk_eng.name,
            }
            if rev_id and rev_id in data:
                data.pop(rev_id, None)
            _save_registry(data)
            get_skills_engine().activate_skill(cid)
            try:
                from .skills.registry import get_skill_registry
                sk_obj = get_skill_registry().get(cid)
                if sk_obj:
                    sk_obj.enabled = True
            except Exception:
                pass
            return True, f"✓ Skill '{sk_eng.name}' installed successfully"
    except Exception:
        pass

    if builtin_key:
        data = _load_registry()
        rec = _get_registry_record(data, cid)
        if rec and rec.get("installed"):
            if not rec.get("enabled"):
                return enable(cid)
            return False, f"{cid} is already installed"
        nbytes = _get_size_for(builtin_key)
        b_meta = BUILTIN_EXTENSIONS[builtin_key]
        data[cid] = {
            "installed": True,
            "enabled": True,
            "version": b_meta.get("version", "1.0.0"),
            "install_time": time.time(),
            "published_at": b_meta.get("published_at"),
            "type": b_meta.get("type", "skill"),
            "permissions": b_meta.get("permissions", []),
            "dependencies": b_meta.get("dependencies", []),
            "size_bytes": nbytes,
            "source": "builtin",
        }
        _save_registry(data)
        return True, f"✓ {b_meta.get('display_name', cid)} installed successfully"

    # 3. Check custom extension on disk (~/.cct_extensions/<cid>) or SkillRegistry
    data = _load_registry()
    rec = _get_registry_record(data, cid)
    if rec and rec.get("installed"):
        if not rec.get("enabled"):
            return enable(cid)
        return False, f"Extension '{extension_id}' is already installed"

    ext_dir = CUSTOM_EXTENSIONS_DIR / cid
    manifest_file = ext_dir / "extension.json"
    if manifest_file.exists():
        try:
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        except Exception:
            manifest = {}
        data[cid] = {
            "installed": True,
            "enabled": True,
            "version": manifest.get("version", "1.0.0"),
            "install_time": time.time(),
            "type": str(manifest.get("type", "extension")).lower(),
            "source": manifest.get("source", "local"),
            "display_name": manifest.get("display_name") or manifest.get("name") or cid,
            "manifest": manifest,
        }
        _save_registry(data)
        return True, f"✓ '{data[cid]['display_name']}' installed successfully"

    # 4. Check if available in curated catalogue
    from .extension_installer import CURATED_CATALOGUE
    for item in CURATED_CATALOGUE:
        if item["id"] == cid:
            return install_from_github(item["repo_url"])

    return False, f"Extension '{extension_id}' not found in marketplace"


def install_from_github(repo_url_or_slug: str, mock_data: Optional[Dict[str, Any]] = None) -> Tuple[bool, str]:
    """
    Install a Skill, Command, Integration, or Extension from a GitHub repository or catalogue item.
    Performs full pre-installation inspection, path traversal validation, managed extraction,
    and registration with Kitties and CLI subsystems.
    """
    from .extension_installer import (
        inspect_repository,
        install_from_zip,
        register_component_in_subsystems,
    )

    # 1. Inspect repository and validate manifest without executing code
    insp = inspect_repository(repo_url_or_slug, mock_data=mock_data)
    if not insp.valid:
        return False, f"Inspection failed: {insp.error}"

    if not insp.compatibility_ok:
        return False, f"Compatibility check failed: {insp.compatibility_notes}"

    cid = insp.id
    if is_installed(cid):
        return False, f"Component '{cid}' is already installed. Use update('{cid}') to upgrade."

    dest_dir = CUSTOM_EXTENSIONS_DIR / cid
    dest_dir.mkdir(parents=True, exist_ok=True)

    try:
        # 2. Extract files or write manifest
        if insp.archive_bytes:
            ok, msg = install_from_zip(insp.archive_bytes, insp, target_dir=dest_dir)
            if not ok:
                return False, msg
        else:
            # Write canonical extension.json
            with open(dest_dir / "extension.json", "w", encoding="utf-8") as f:
                json.dump(insp.manifest, f, indent=2)

            # If script code or entrypoint is provided in manifest
            if insp.manifest.get("script_code"):
                script_path = dest_dir / f"{cid}.py"
                with open(script_path, "w", encoding="utf-8") as f:
                    f.write(insp.manifest["script_code"])

        # 3. Register in appropriate subsystems (SkillRegistry, CustomCommandRegistry, etc.)
        reg_ok, reg_msg = register_component_in_subsystems(insp, dest_dir)
        if not reg_ok:
            shutil.rmtree(dest_dir, ignore_errors=True)
            return False, reg_msg

        return True, f"✓ Successfully installed {insp.component_type} '{insp.name}' (v{insp.version}) from GitHub!"
    except Exception as e:
        shutil.rmtree(dest_dir, ignore_errors=True)
        return False, f"Installation failed: {e}"


def check_for_dependencies(extension_id: str) -> List[str]:
    """Check if any currently installed extension depends on extension_id."""
    dependents = []
    for ext in list_installed():
        if ext["id"] == extension_id:
            continue
        deps = ext.get("dependencies", [])
        if extension_id in deps:
            dependents.append(ext["id"])
    return dependents


def _sanitized_skill_env() -> Dict[str, str]:
    """Return a minimal subprocess environment stripping API keys and secrets."""
    secret_tokens = ("API_KEY", "SECRET", "TOKEN", "PASSWORD", "CREDENTIAL", "PRIVATE_KEY")
    secret_prefixes = ("OPENAI_", "ANTHROPIC_", "GEMINI_", "GOOGLE_API", "AZURE_OPENAI", "HF_", "AWS_", "DEEPSEEK_", "GROQ_", "MISTRAL_", "KILO_")
    out: Dict[str, str] = {}
    for k, v in os.environ.items():
        ku = k.upper()
        if any(tok in ku for tok in secret_tokens) or ku.startswith(secret_prefixes):
            continue
        out[k] = v
    return out


def vercel_skills_status(workspace_root: Optional[str] = None) -> Dict[str, Any]:
    """Inspect live Vercel Skills CLI (`cat-cli`) and Universal Agent Skills integration state."""
    ws = Path(workspace_root) if workspace_root else Path.cwd()
    home = Path.home()
    skill_dirs = {
        "project_agents": ws / ".agents" / "skills",
        "global_config_agents": home / ".config" / "agents" / "skills",
        "global_agents": home / ".agents" / "skills",
        "project_cat": ws / ".cat" / "skills",
        "global_cat": home / ".cat" / "skills",
    }
    xdg_raw = os.environ.get("XDG_CONFIG_HOME", "").strip()
    if xdg_raw and os.path.isabs(xdg_raw):
        xdg_dir = Path(xdg_raw) / "agents" / "skills"
        try:
            if xdg_dir.resolve() != skill_dirs["global_config_agents"].resolve():
                skill_dirs["xdg_config_agents"] = xdg_dir
        except OSError:
            pass
    counts: Dict[str, int] = {}
    for key, dpath in skill_dirs.items():
        cnt = 0
        try:
            if dpath.is_dir():
                for child in dpath.iterdir():
                    if child.is_dir() and any((child / nm).is_file() for nm in ("SKILL.md", "skill.md")):
                        cnt += 1
        except Exception:
            cnt = 0
        counts[key] = cnt

    total_indexed = 0
    active_count = 0
    conflicts_count = 0
    try:
        from .skills.engine import get_skills_engine
        eng = get_skills_engine()
        all_sk = eng.list_skills()
        total_indexed = len(all_sk)
        active_count = sum(1 for s in all_sk if s.active)
        conflicts_count = len(eng.get_conflicts())
    except Exception:
        pass

    node_bin = shutil.which("node")
    npx_bin = shutil.which("npx")
    return {
        "agent_id": "cat-cli",
        "node_available": bool(node_bin),
        "npx_available": bool(npx_bin),
        "node_path": node_bin or "",
        "npx_path": npx_bin or "",
        "dirs": {k: str(v) for k, v in skill_dirs.items()},
        "counts": counts,
        "total_indexed_skills": total_indexed,
        "active_skills_count": active_count,
        "conflicts_count": conflicts_count,
    }


def _validate_vercel_skill_spec(spec: str) -> Tuple[bool, str]:
    """Validate package spec for `npx skills add <spec>` against injection and path traversal."""
    import re as _re
    s = (spec or "").strip()
    if not s:
        return False, "Package spec cannot be empty (use e.g. owner/repo or owner/repo@skill)."
    if len(s) > 200:
        return False, "Package spec is too long (max 200 chars)."
    if s.startswith("-"):
        return False, "Package spec cannot start with '-'."
    if any(bad in s for bad in (";", "&", "|", "$", "`", "\n", "\r", "\x00", "..", "\\", " ")):
        return False, "Package spec contains unsafe characters or path traversal."
    if _re.fullmatch(r"[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+(@[A-Za-z0-9_.\-]+)?", s):
        return True, s
    if _re.fullmatch(r"https://github\.com/[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+(\.git)?", s):
        return True, s
    return False, "Unsupported spec format. Use owner/repo, owner/repo@skill, or https://github.com/owner/repo."


def install_vercel_skill(
    spec: str,
    scope: str = "project",
    workspace_root: Optional[str] = None,
    _runner=None,
) -> Tuple[bool, str]:
    """Install a skill via Vercel Skills CLI (`npx skills add <spec> --agent cat-cli`).

    Uses strict input validation, `shell=False`, no-window flags on Windows,
    a 90s timeout, and refreshes CAT's skill registry on success.
    """
    import subprocess as _sp

    ok_spec, clean_or_err = _validate_vercel_skill_spec(spec)
    if not ok_spec:
        return False, clean_or_err
    clean_spec = clean_or_err

    scope_norm = (scope or "project").strip().lower()
    if scope_norm not in ("project", "global"):
        return False, "Scope must be 'project' or 'global'."

    npx_bin = shutil.which("npx") if _runner is None else "npx"
    if not npx_bin:
        return False, "npx / Node.js is not installed. Install Node.js 18+ to use Vercel Skills CLI."

    cmd = [npx_bin, "--yes", "skills", "add", clean_spec, "--agent", "cat-cli", "--yes"]
    if scope_norm == "global":
        cmd.append("--global")

    cwd = str(Path(workspace_root)) if workspace_root else os.getcwd()
    run_kwargs: Dict[str, Any] = {
        "cwd": cwd,
        "env": _sanitized_skill_env(),
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "timeout": 90,
        "shell": False,
    }
    if os.name == "nt":
        run_kwargs["creationflags"] = getattr(_sp, "CREATE_NO_WINDOW", 0)

    try:
        runner = _runner or _sp.run
        proc = runner(cmd, **run_kwargs)
    except _sp.TimeoutExpired:
        return False, "Vercel Skills CLI timed out after 90s."
    except Exception as exc:
        return False, f"Failed to run Vercel Skills CLI: {exc}"

    out = ((getattr(proc, "stdout", "") or "") + "\n" + (getattr(proc, "stderr", "") or "")).strip()
    if getattr(proc, "returncode", 1) != 0:
        low = out.lower()
        if "unknown agent" in low or "invalid agent" in low or "cat-cli" in low and "not found" in low:
            return (
                False,
                "The published npm `skills` package does not yet include the `cat-cli` agent target "
                "(fork patch prepared locally at docs/patches/vercel-skills-cat-cli.patch). "
                "You can install into `.agents/skills/` directly and CAT will auto-discover it.",
            )
        snippet = (out[-360:] if out else f"exit code {getattr(proc, 'returncode', 1)}").replace("\r", " ")
        return False, f"Vercel Skills CLI failed: {snippet}"

    try:
        from .skills.engine import get_skills_engine
        from .skills.registry import get_skill_registry
        get_skills_engine().load_personal_skills(workspace_root=cwd)
        get_skill_registry().refresh()
    except Exception:
        pass
    return True, f"✓ Installed '{clean_spec}' via Vercel Skills CLI ({scope_norm}) and refreshed CAT skills."


def uninstall(extension_id: str, force: bool = False) -> Tuple[bool, str]:
    """UNINSTALL: Removes registered capabilities and managed files safely."""
    cid = _normalize_id(extension_id)
    if not is_installed(cid):
        return False, f"'{extension_id}' is not installed"

    # Dependency check: warn if other extensions rely on this one
    dependents = check_for_dependencies(cid)
    if dependents and not force:
        return False, (
            f"Cannot uninstall '{extension_id}': Required as a dependency by {dependents}. "
            f"Disable or uninstall them first."
        )

    meta = get_metadata(cid) or {}
    ctype = meta.get("type", "extension")
    display_name = meta.get("display_name") or meta.get("name") or cid

    # 1. Unregister from Kitty Skills if it's a Skill
    try:
        from .skills.registry import get_skill_registry
        get_skill_registry().unregister(cid)
    except Exception:
        pass
    try:
        from .skills.engine import get_skills_engine
        get_skills_engine().deactivate_skill(cid)
    except Exception:
        pass

    # 2. Unregister from Custom Commands if it's a Command
    if ctype == "command" or cid:
        try:
            from .commands_registry import get_command_registry
            get_command_registry().unregister_by_extension(cid)
        except Exception:
            pass

    # 2b. Sync MCP server removal if this extension is an MCP entry
    if ctype == "mcp" or cid.startswith("mcp_"):
        try:
            from . import mcp as _mcp_mod
            sid = cid[4:] if cid.startswith("mcp_") else cid
            _mcp_mod.remove_server(sid)
            _mcp_mod.remove_server(cid)
            from . import tools_registry as _treg
            _treg.sync_mcp_tools()
        except Exception:
            pass

    # 3. Mark uninstalled in source-of-truth registry
    data = _load_registry()
    rev = _REVERSE_SKILL_ALIASES.get(cid)
    if rev and rev in data:
        data.pop(rev, None)
    if extension_id != cid:
        data.pop(extension_id, None)
    data[cid] = {
        "installed": False,
        "enabled": False,
        "uninstalled_at": time.time(),
        "type": ctype,
        "display_name": display_name,
    }
    _save_registry(data)

    # 4. Safely remove ONLY the extension's managed directory
    try:
        ext_dir = CUSTOM_EXTENSIONS_DIR / cid
        if ext_dir.exists() and ext_dir.is_dir():
            shutil.rmtree(ext_dir, ignore_errors=True)
    except Exception:
        pass

    return True, f"✓ '{display_name}' uninstalled successfully"


def enable(extension_id: str) -> Tuple[bool, str]:
    """ENABLE: INSTALLED_DISABLED -> INSTALLED_ENABLED."""
    cid = _normalize_id(extension_id)
    data = _load_registry()
    rec = _get_registry_record(data, cid)
    if not rec or not rec.get("installed"):
        return False, f"'{extension_id}' is not installed — install first"
    if rec.get("enabled"):
        return False, f"'{extension_id}' is already enabled"

    rec["enabled"] = True
    rec["updated_at"] = time.time()
    data[cid] = rec
    rev = _REVERSE_SKILL_ALIASES.get(cid)
    if rev and rev != cid:
        data.pop(rev, None)
    _save_registry(data)

    meta = get_metadata(cid) or {}
    ctype = meta.get("type", "extension")

    # Re-enable in subsystem
    try:
        from .skills.registry import get_skill_registry
        sk = get_skill_registry().get(cid)
        if sk:
            sk.enabled = True
    except Exception:
        pass
    try:
        from .skills.engine import get_skills_engine
        get_skills_engine().activate_skill(cid)
    except Exception:
        pass

    if ctype == "command":
        try:
            from .commands_registry import get_command_registry
            get_command_registry().set_extension_enabled(cid, True)
        except Exception:
            pass

    if ctype == "mcp" or cid.startswith("mcp_"):
        try:
            from . import mcp as _mcp_mod
            servers = _mcp_mod.load_servers()
            sid = cid[4:] if cid.startswith("mcp_") else cid
            changed = False
            for s in servers:
                if str(s.get("id", "")).lower() in (cid.lower(), sid.lower()):
                    if not s.get("enabled", True):
                        s["enabled"] = True
                        changed = True
            if changed:
                _mcp_mod.save_servers(servers)
            from . import tools_registry as _treg
            _treg.sync_mcp_tools()
        except Exception:
            pass

    return True, f"✓ {meta.get('display_name', cid)} enabled"


def disable(extension_id: str) -> Tuple[bool, str]:
    """DISABLE: INSTALLED_ENABLED -> INSTALLED_DISABLED."""
    cid = _normalize_id(extension_id)
    data = _load_registry()
    rec = _get_registry_record(data, cid)
    if not rec or not rec.get("installed"):
        return False, f"'{extension_id}' is not installed"
    if not rec.get("enabled"):
        return False, f"'{extension_id}' is already disabled"

    rec["enabled"] = False
    rec["updated_at"] = time.time()
    data[cid] = rec
    rev = _REVERSE_SKILL_ALIASES.get(cid)
    if rev and rev != cid:
        data.pop(rev, None)
    _save_registry(data)

    meta = get_metadata(cid) or {}
    ctype = meta.get("type", "extension")

    # Deactivate in subsystem
    try:
        from .skills.registry import get_skill_registry
        sk = get_skill_registry().get(cid)
        if sk:
            sk.enabled = False
    except Exception:
        pass
    try:
        from .skills.engine import get_skills_engine
        get_skills_engine().deactivate_skill(cid)
    except Exception:
        pass

    if ctype == "command":
        try:
            from .commands_registry import get_command_registry
            get_command_registry().set_extension_enabled(cid, False)
        except Exception:
            pass

    if ctype == "mcp" or cid.startswith("mcp_"):
        try:
            from . import mcp as _mcp_mod
            servers = _mcp_mod.load_servers()
            sid = cid[4:] if cid.startswith("mcp_") else cid
            changed = False
            for s in servers:
                if str(s.get("id", "")).lower() in (cid.lower(), sid.lower()):
                    if s.get("enabled", True):
                        s["enabled"] = False
                        changed = True
                    try:
                        _mcp_mod.disconnect_server(s.get("id", ""))
                    except Exception:
                        pass
            if changed:
                _mcp_mod.save_servers(servers)
            from . import tools_registry as _treg
            _treg.sync_mcp_tools()
        except Exception:
            pass

    return True, f"✓ {meta.get('display_name', cid)} disabled"


def toggle(extension_id: str) -> Tuple[bool, str]:
    if is_enabled(extension_id):
        return disable(extension_id)
    if is_installed(extension_id):
        return enable(extension_id)
    return install(extension_id)


def check_for_updates(extension_id: str) -> Tuple[bool, str, str, Dict[str, Any]]:
    """Check for component updates without executing code."""
    from .extension_installer import check_for_updates as _check_installer
    return _check_installer(extension_id)


def update(extension_id: str) -> Tuple[bool, str]:
    """Update an installed extension if a newer version is available."""
    has_update, curr_v, latest_v, details = check_for_updates(extension_id)
    if not has_update:
        return False, f"'{extension_id}' is already at the latest version (v{curr_v})."

    source = details.get("source")
    if not source:
        return False, "Cannot update: no remote source URL recorded."

    # Backup current state and perform re-installation
    uninstall(extension_id, force=True)
    ok, msg = install_from_github(source)
    if ok:
        return True, f"✓ Successfully updated '{extension_id}' from v{curr_v} to v{latest_v}!"
    return False, f"Update failed: {msg}"


def set_enabled(key: str, enabled: bool):
    """Backward compatibility helper."""
    if enabled:
        if not is_installed(key):
            install(key)
        else:
            enable(key)
    else:
        if is_installed(key):
            disable(key)


def should_show_in_menu(action_id: str) -> bool:
    """For header.NAV_ITEMS filtering: show only if installed+enabled."""
    if action_id in ("vision", "customization"):
        return False
    if action_id.startswith("ext_"):
        key = action_id[4:]
        return is_installed(key) and is_enabled(key)
    # Map action -> extension key
    action_to_key = {v["action"]: k for k, v in BUILTIN_EXTENSIONS.items()}
    key = action_to_key.get(action_id)
    if key is None:
        return True
    return is_installed(key) and is_enabled(key)


def create_extension(
    extension_id: str,
    name: str = "",
    description: str = "",
    icon: str = "🧩",
    publisher: str = "User",
    category: str = "Custom",
    version: str = "1.0.0",
    script_code: str = "",
    component_type: str = "extension",
    instructions: str = "",
    auto_install: bool = True,
    auto_enable: bool = True,
) -> Tuple[bool, str]:
    """Create a new custom extension or skill in ~/.cct_extensions/<id>/ and register it."""
    try:
        import re as _re
        clean_id = _re.sub(r"[^a-z0-9_\-]", "_", (extension_id or "").strip().lower().replace(" ", "_").replace("-", "_"))
        clean_id = clean_id.strip("_")
        if not clean_id:
            return False, "Extension ID cannot be empty."
        if clean_id in BUILTIN_EXTENSIONS or clean_id in _REVERSE_SKILL_ALIASES or clean_id in _CANONICAL_SKILL_ALIASES:
            return False, f"'{clean_id}' conflicts with a built-in extension."

        ext_dir = CUSTOM_EXTENSIONS_DIR / clean_id
        ext_dir.mkdir(parents=True, exist_ok=True)

        display_name = (name or "").strip() or clean_id.replace("_", " ").title()
        desc_text = (description or "").strip() or "Custom user-created extension"
        ctype = str(component_type or "extension").strip().lower()
        if ctype not in ("extension", "skill", "command", "integration"):
            ctype = "extension"

        manifest = {
            "id": clean_id,
            "name": display_name,
            "display_name": display_name,
            "type": ctype,
            "description": desc_text,
            "icon": (icon or "").strip() or ("🧠" if ctype == "skill" else "🧩"),
            "publisher": (publisher or "").strip() or "User",
            "publisher_type": "individual",
            "publisher_verified": False,
            "verified": False,
            "trusted": True,
            "version": (version or "").strip() or "1.0.0",
            "category": (category or "").strip() or "Custom",
            "keywords": ["custom", ctype, clean_id],
            "kind": "custom",
            "action": f"skill_{clean_id}" if ctype == "skill" else f"ext_{clean_id}",
            "published_at": time.strftime("%Y-%m-%d"),
            "permissions": ["read_files"] if ctype == "skill" else [],
            "dependencies": [],
        }
        if instructions:
            manifest["instructions"] = instructions

        manifest_file = ext_dir / "extension.json"
        with open(manifest_file, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

        if ctype == "skill" and instructions:
            skill_md_content = (
                f"---\n"
                f"name: {display_name}\n"
                f"description: {desc_text}\n"
                f"---\n\n"
                f"{instructions.strip()}\n"
            )
            with open(ext_dir / "SKILL.md", "w", encoding="utf-8") as f:
                f.write(skill_md_content)
            try:
                personal_dir = Path.home() / ".cat" / "skills" / clean_id
                personal_dir.mkdir(parents=True, exist_ok=True)
                (personal_dir / "SKILL.md").write_text(skill_md_content, encoding="utf-8")
            except Exception:
                pass

        script_file = ext_dir / f"{clean_id}.py"
        if not script_file.exists() or script_code:
            code = script_code or f'"""\nCAT Extension: {display_name}\n"""\n\ndef activate(app=None):\n    pass\n'
            with open(script_file, "w", encoding="utf-8") as f:
                f.write(code)

        data = _load_registry()
        installed_flag = bool(auto_install)
        enabled_flag = bool(auto_install and auto_enable)
        data[clean_id] = {
            "installed": installed_flag,
            "enabled": enabled_flag,
            "version": manifest["version"],
            "install_time": time.time() if installed_flag else 0,
            "published_at": manifest["published_at"],
            "type": ctype,
            "size_bytes": _calc_size([ext_dir]),
            "manifest": manifest,
            "source": "local",
            "permissions": manifest["permissions"],
            "dependencies": [],
        }
        _save_registry(data)

        if ctype == "skill":
            try:
                from .skills.registry import get_skill_registry
                from .skills.skill_model import SkillDefinition
                get_skill_registry().register(
                    SkillDefinition(
                        id=clean_id,
                        name=display_name,
                        version=manifest["version"],
                        description=desc_text,
                        category=manifest["category"].lower(),
                        instructions=instructions or desc_text,
                        tags=[clean_id, manifest["category"].lower()],
                        enabled=enabled_flag,
                        builtin=False,
                    ),
                    persist=True,
                )
            except Exception:
                pass
            try:
                from .skills.engine import get_skills_engine
                eng = get_skills_engine()
                eng.load_personal_skills()
                if enabled_flag:
                    eng.activate_skill(clean_id)
                else:
                    eng.deactivate_skill(clean_id)
            except Exception:
                pass

        if installed_flag and enabled_flag:
            return True, f"✓ Custom {ctype} '{display_name}' created and enabled successfully!"
        if installed_flag:
            return True, f"✓ Custom {ctype} '{display_name}' created and installed (disabled)."
        return True, f"✓ Custom {ctype} '{display_name}' added to Extensions (ready to install)."
    except Exception as e:
        return False, f"Failed to create extension: {e}"


def _clean_dropped_path(raw: str) -> str:
    """Clean drag-and-dropped file/folder paths from Windows Explorer, PowerShell, macOS, or Linux shells."""
    s = (raw or "").strip()
    if not s:
        return ""
    if s.startswith("& "):
        s = s[2:].strip()
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        s = s[1:-1].strip()
    return s


def _parse_markdown_skill(md_text: str, fallback_name: str = "") -> Dict[str, Any]:
    """Parse SKILL.md YAML frontmatter and markdown body safely."""
    import re as _re
    text = (md_text or "").lstrip("\ufeff")
    front: Dict[str, Any] = {}
    body = text

    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            raw_yaml, body = parts[1], parts[2].strip()
            for line in raw_yaml.splitlines():
                if ":" in line and not line.strip().startswith("#"):
                    k, v = line.split(":", 1)
                    key = k.strip().lower().replace("-", "_")
                    val = v.strip().strip('"\'')
                    if val.startswith("[") and val.endswith("]"):
                        items = [x.strip().strip('"\'') for x in val[1:-1].split(",") if x.strip()]
                        front[key] = items
                    elif val:
                        front[key] = val

    name = front.get("name") or ""
    if not name:
        for line in body.splitlines():
            s = line.strip()
            if s.startswith("# "):
                name = s[2:].strip()
                break
    if not name:
        name = fallback_name or "Custom Skill"

    raw_id = front.get("id") or front.get("slug") or name
    clean_id = _re.sub(r"[^a-z0-9_]+", "_", str(raw_id).lower().strip()).strip("_") or "custom_skill"
    desc = front.get("description") or ""
    if not desc:
        for line in body.splitlines():
            s = line.strip()
            if s and not s.startswith("#") and not s.startswith("```"):
                desc = s[:220]
                break
    if not desc:
        desc = f"Imported Markdown skill: {name}"

    perms = front.get("permissions") or front.get("allowed_tools") or ["read_files"]
    if isinstance(perms, str):
        perms = [x.strip() for x in perms.split(",") if x.strip()]

    return {
        "id": clean_id,
        "name": name,
        "display_name": name,
        "type": "skill",
        "description": desc,
        "icon": front.get("icon") or "📝",
        "publisher": front.get("author") or front.get("publisher") or "You (Custom)",
        "category": front.get("category") or "Imported Skills",
        "version": front.get("version") or "1.0.0",
        "permissions": perms,
        "instructions": text,
    }


def inspect_local_skill_package(
    source_path: Optional[str] = None,
    raw_bytes: Optional[bytes] = None,
    filename: str = "",
) -> Dict[str, Any]:
    """
    Inspect a local skill/extension (.md markdown, .zip archive, or folder) without executing code.
    Validates archive paths against traversal before reading.
    """
    import io
    import re as _re
    import zipfile
    from .extension_installer import adapt_manifest, is_safe_relpath, MANIFEST_FILENAMES

    try:
        cleaned = _clean_dropped_path(source_path or "")
        p = Path(cleaned) if cleaned else None
        fname = filename or (p.name if p else "")
        low_name = fname.lower()

        # Case A: Markdown (.md / .markdown / raw text with frontmatter)
        if raw_bytes is not None and (low_name.endswith(".md") or low_name.endswith(".markdown")):
            md_text = raw_bytes.decode("utf-8", errors="replace")
            meta = _parse_markdown_skill(md_text, fallback_name=Path(fname).stem)
            return {
                "valid": True,
                "format": "markdown",
                "file_count": 1,
                **meta,
                "instructions_preview": md_text[:300],
            }

        if p and p.is_file() and p.suffix.lower() in (".md", ".markdown"):
            md_text = p.read_text(encoding="utf-8", errors="replace")
            fb = p.parent.name if p.stem.lower() == "skill" else p.stem
            meta = _parse_markdown_skill(md_text, fallback_name=fb)
            return {
                "valid": True,
                "format": "markdown",
                "file_count": 1,
                **meta,
                "instructions_preview": md_text[:300],
            }

        # Case B: ZIP package (bytes or path)
        if raw_bytes is not None or (p and p.is_file() and p.suffix.lower() == ".zip"):
            zbytes = raw_bytes if raw_bytes is not None else p.read_bytes()
            manifest_data: Dict[str, Any] = {}
            skill_md_text = ""
            skill_md_parent = ""
            file_count = 0

            with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
                members = zf.infolist()
                for member in members:
                    parts = Path(member.filename).parts
                    if not parts:
                        continue
                    rel_check = os.path.join(*parts[1:]) if len(parts) > 1 else parts[0]
                    if not is_safe_relpath(member.filename) or not is_safe_relpath(rel_check):
                        return {
                            "valid": False,
                            "error": f"SECURITY REJECTION: Unsafe path traversal detected in ZIP member '{member.filename}'.",
                        }
                for member in members:
                    if member.is_dir():
                        continue
                    file_count += 1
                    base_name = Path(member.filename).name
                    if base_name in MANIFEST_FILENAMES and not manifest_data:
                        try:
                            raw_json = json.loads(zf.read(member.filename).decode("utf-8", errors="replace"))
                            if isinstance(raw_json, dict):
                                manifest_data = adapt_manifest(raw_json)
                        except Exception:
                            pass
                    elif base_name.lower() == "skill.md" and not skill_md_text:
                        skill_md_text = zf.read(member.filename).decode("utf-8", errors="replace")
                        skill_md_parent = Path(member.filename).parent.name
                if not skill_md_text:
                    for member in members:
                        if not member.is_dir() and member.filename.lower().endswith(".md") and Path(member.filename).name.lower() != "readme.md":
                            skill_md_text = zf.read(member.filename).decode("utf-8", errors="replace")
                            skill_md_parent = Path(member.filename).stem
                            break

            if not manifest_data and not skill_md_text:
                return {
                    "valid": False,
                    "error": "ZIP package does not contain a recognized manifest (extension.json / skill.json) or SKILL.md.",
                }

            fallback_stem = Path(fname).stem if fname else (skill_md_parent or "zip_skill")
            parsed_md = _parse_markdown_skill(skill_md_text, fallback_name=fallback_stem) if skill_md_text else {}
            merged_id = (manifest_data.get("id") or parsed_md.get("id") or _re.sub(r"[^a-z0-9_]+", "_", fallback_stem.lower())).strip("_-")
            merged_name = manifest_data.get("display_name") or parsed_md.get("name") or fallback_stem.title()
            merged_type = manifest_data.get("type") or ("skill" if skill_md_text else "extension")
            merged_desc = manifest_data.get("description") or parsed_md.get("description") or f"Imported ZIP {merged_type}: {merged_name}"
            return {
                "valid": True,
                "format": "zip",
                "file_count": file_count,
                "id": merged_id,
                "name": merged_name,
                "display_name": merged_name,
                "type": merged_type,
                "description": merged_desc,
                "icon": manifest_data.get("icon") or parsed_md.get("icon") or ("🧠" if merged_type == "skill" else "📦"),
                "publisher": manifest_data.get("publisher") or parsed_md.get("publisher") or "You (Custom)",
                "category": manifest_data.get("category") or parsed_md.get("category") or "Imported Skills",
                "version": manifest_data.get("version") or parsed_md.get("version") or "1.0.0",
                "permissions": manifest_data.get("permissions") or parsed_md.get("permissions") or ["read_files"],
                "instructions": skill_md_text or manifest_data.get("instructions", ""),
                "manifest": manifest_data,
                "instructions_preview": (skill_md_text or merged_desc)[:300],
            }

        # Case C: Local folder containing SKILL.md or manifest
        if p and p.is_dir():
            manifest_data = {}
            skill_md_text = ""
            files = [f for f in p.rglob("*") if f.is_file()]
            for mf in MANIFEST_FILENAMES:
                cand = p / mf
                if cand.is_file():
                    try:
                        manifest_data = adapt_manifest(json.loads(cand.read_text(encoding="utf-8")))
                        break
                    except Exception:
                        pass
            if (p / "SKILL.md").is_file():
                skill_md_text = (p / "SKILL.md").read_text(encoding="utf-8", errors="replace")
            if not manifest_data and not skill_md_text:
                return {"valid": False, "error": f"Folder '{p.name}' does not contain SKILL.md or extension.json."}
            parsed_md = _parse_markdown_skill(skill_md_text, fallback_name=p.name) if skill_md_text else {}
            merged_id = (manifest_data.get("id") or parsed_md.get("id") or _re.sub(r"[^a-z0-9_]+", "_", p.name.lower())).strip("_-")
            merged_name = manifest_data.get("display_name") or parsed_md.get("name") or p.name.title()
            merged_type = manifest_data.get("type") or ("skill" if skill_md_text else "extension")
            merged_desc = manifest_data.get("description") or parsed_md.get("description") or f"Imported folder {merged_type}"
            return {
                "valid": True,
                "format": "directory",
                "file_count": len(files),
                "id": merged_id,
                "name": merged_name,
                "display_name": merged_name,
                "type": merged_type,
                "description": merged_desc,
                "icon": manifest_data.get("icon") or parsed_md.get("icon") or "📁",
                "publisher": manifest_data.get("publisher") or parsed_md.get("publisher") or "You (Custom)",
                "category": manifest_data.get("category") or parsed_md.get("category") or "Imported Skills",
                "version": manifest_data.get("version") or parsed_md.get("version") or "1.0.0",
                "permissions": manifest_data.get("permissions") or parsed_md.get("permissions") or ["read_files"],
                "instructions": skill_md_text or manifest_data.get("instructions", ""),
                "manifest": manifest_data,
                "instructions_preview": (skill_md_text or merged_desc)[:300],
            }

        if cleaned:
            return {"valid": False, "error": f"Path not found or unsupported format: '{cleaned}'. Drop a .md, .zip, or skill folder."}
        return {"valid": False, "error": "No file or folder provided."}
    except zipfile.BadZipFile:
        return {"valid": False, "error": "Invalid or corrupted ZIP archive."}
    except Exception as e:
        return {"valid": False, "error": f"Failed to inspect package: {e}"}


def install_skills_bundle(
    source_path: str,
    scope: str = "global",
    workspace_root: Optional[str] = None,
    auto_enable: bool = True,
    on_progress: Optional[Any] = None,
) -> Tuple[bool, str, List[Dict[str, Any]]]:
    """Fast, safe single- or multi-skill installer for `.zip`, `.md`/`SKILL.md`, or folders.

    Installs every valid `SKILL.md` directory directly into `~/.cat/skills/<slug>/`
    (global) or `<workspace>/.cat/skills/<slug>/` (project), skips unrelated folders
    (e.g. `prompts/`, `downloads/`, `.git/`), updates Extensions registry in ONE atomic
    write, refreshes SkillsEngine/SkillRegistry ONCE, and returns a verified summary table.
    """
    import posixpath
    import re as _re
    import zipfile
    from .extension_installer import is_safe_relpath
    from .skills.skill_model import parse_skill_frontmatter, validate_skill_frontmatter

    t0 = time.perf_counter()
    cleaned = _clean_dropped_path(source_path or "")
    if not cleaned:
        return False, "No skill path provided.", []
    src = Path(cleaned)
    if not src.exists():
        return False, f"Path not found: '{cleaned}'.", []

    scope_norm = "project" if str(scope or "").lower() == "project" else "global"
    if scope_norm == "project":
        ws_root = workspace_root
        if not ws_root:
            try:
                from . import workspace as _ws
                ws_root = _ws.root_dir()
            except Exception:
                ws_root = os.getcwd()
        target_base = Path(ws_root) / ".cat" / "skills"
    else:
        target_base = Path.home() / ".cat" / "skills"
    target_base.mkdir(parents=True, exist_ok=True)

    max_file_bytes = 5 * 1024 * 1024
    max_total_bytes = 50 * 1024 * 1024
    total_written = 0
    installed: List[Dict[str, Any]] = []
    skipped_invalid: List[str] = []

    def _safe_slug(raw_name: str) -> str:
        s = _re.sub(r"[^a-zA-Z0-9_\-]+", "-", str(raw_name or "").strip().lower()).strip("-_")
        return s[:64]

    def _is_zip_symlink(info: zipfile.ZipInfo) -> bool:
        return ((info.external_attr >> 16) & 0o170000) == 0o120000

    # Case 1: single .md / SKILL.md file
    if src.is_file() and src.suffix.lower() == ".md":
        raw_bytes = src.read_bytes()[:max_file_bytes]
        text = raw_bytes.decode("utf-8", errors="replace")
        fm, body = parse_skill_frontmatter(text)
        fallback = src.parent.name if src.name.lower() == "skill.md" else src.stem
        slug = _safe_slug(fm.get("name") or fallback)
        if not slug:
            return False, f"Could not determine a valid skill id from '{src.name}'.", []
        dest_dir = target_base / slug
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_md = dest_dir / "SKILL.md"
        dest_md.write_bytes(raw_bytes)
        ok_val, errs, warns = validate_skill_frontmatter(fm, skill_dir=dest_dir, body=body)
        installed.append({
            "id": slug,
            "name": str(fm.get("name") or slug),
            "description": str(fm.get("description") or "").strip(),
            "version": str(fm.get("version") or (fm.get("metadata", {}) or {}).get("version") or "1.0.0"),
            "publisher": str(fm.get("author") or (fm.get("metadata", {}) or {}).get("author") or "Imported"),
            "category": str(fm.get("category") or "Imported Skills"),
            "support_files": [],
            "path": str(dest_dir),
            "valid": ok_val,
            "warnings": warns,
            "errors": errs,
        })

    # Case 2: ZIP archive (single skill OR multi-skill bundle like motion-graphics-skills-main.zip)
    elif src.is_file() and src.suffix.lower() == ".zip":
        try:
            with zipfile.ZipFile(src, "r") as zf:
                members = [m for m in zf.infolist() if not m.is_dir() and not _is_zip_symlink(m)]
                skill_md_entries = []
                for m in members:
                    norm_name = m.filename.replace("\\", "/")
                    parts = [p for p in posixpath.normpath(norm_name).split("/") if p and p != "."]
                    if not parts or any(p == ".." for p in parts):
                        continue
                    if any(p.lower() in (".git", "__pycache__", "node_modules") for p in parts):
                        continue
                    if parts[-1].lower() == "skill.md":
                        skill_md_entries.append((tuple(parts[:-1]), m))

                if not skill_md_entries:
                    # Fallback to legacy single-package import (manifest.json / plain .md)
                    ok, msg, meta = import_custom_extension_package(source_path=str(src), auto_install=True, auto_enable=auto_enable)
                    if not ok:
                        return False, msg, []
                    return True, msg, ([meta] if meta else [])

                # Deduplicate & sort by folder name
                skill_roots = sorted({root_parts for root_parts, _ in skill_md_entries}, key=lambda rp: "/".join(rp).lower())
                total_skills = len(skill_roots)
                for _idx, root_parts in enumerate(skill_roots, start=1):
                    prefix_len = len(root_parts)
                    raw_folder = root_parts[-1] if root_parts else src.stem
                    slug = _safe_slug(raw_folder)
                    if not slug:
                        continue
                    if on_progress:
                        try:
                            on_progress(_idx, total_skills, slug)
                        except Exception:
                            pass
                    dest_dir = target_base / slug
                    support_files: List[str] = []
                    skill_md_text = ""
                    written_for_skill = 0
                    for m in members:
                        norm_name = m.filename.replace("\\", "/")
                        parts = [p for p in posixpath.normpath(norm_name).split("/") if p and p != "."]
                        if len(parts) <= prefix_len or tuple(parts[:prefix_len]) != root_parts:
                            continue
                        rel_parts = parts[prefix_len:]
                        rel_posix = "/".join(rel_parts)
                        if not rel_parts or not is_safe_relpath(rel_posix):
                            continue
                        if any(p.lower() in (".git", "__pycache__", "node_modules") for p in rel_parts):
                            continue
                        if m.file_size > max_file_bytes or total_written + m.file_size > max_total_bytes:
                            continue
                        dest_file = (dest_dir / Path(*rel_parts)).resolve()
                        try:
                            dest_file.relative_to(dest_dir.resolve())
                        except ValueError:
                            continue
                        dest_file.parent.mkdir(parents=True, exist_ok=True)
                        data = zf.read(m)[:max_file_bytes]
                        dest_file.write_bytes(data)
                        total_written += len(data)
                        written_for_skill += 1
                        if rel_posix.lower() == "skill.md":
                            skill_md_text = data.decode("utf-8", errors="replace")
                        else:
                            support_files.append(rel_posix)

                    if not skill_md_text:
                        skipped_invalid.append(slug)
                        continue
                    fm, body = parse_skill_frontmatter(skill_md_text)
                    ok_val, errs, warns = validate_skill_frontmatter(fm, skill_dir=dest_dir, body=body)
                    meta_block = fm.get("metadata") if isinstance(fm.get("metadata"), dict) else {}
                    installed.append({
                        "id": slug,
                        "name": str(fm.get("name") or slug),
                        "description": str(fm.get("description") or "").strip(),
                        "version": str(fm.get("version") or meta_block.get("version") or "1.0.0"),
                        "publisher": str(fm.get("author") or meta_block.get("author") or "Imported"),
                        "category": str(fm.get("category") or "Imported Skills"),
                        "support_files": sorted(support_files),
                        "path": str(dest_dir),
                        "valid": ok_val,
                        "warnings": warns,
                        "errors": errs,
                    })
        except zipfile.BadZipFile:
            return False, f"Invalid or corrupted ZIP archive: '{src}'.", []
        except Exception as exc:
            return False, f"Failed extracting ZIP '{src}': {exc}", []

    # Case 3: Local directory (single skill OR multi-skill bundle directory)
    elif src.is_dir():
        found_dirs: List[Path] = []
        for dirpath, dirnames, filenames in os.walk(src):
            dirnames[:] = [d for d in dirnames if d.lower() not in (".git", "__pycache__", "node_modules")]
            if any(fn.lower() == "skill.md" for fn in filenames):
                found_dirs.append(Path(dirpath))
                dirnames[:] = []  # do not recurse inside a skill folder
        if not found_dirs:
            ok, msg, meta = import_custom_extension_package(source_path=str(src), auto_install=True, auto_enable=auto_enable)
            if not ok:
                return False, msg, []
            return True, msg, ([meta] if meta else [])

        src_root_resolved = src.resolve()
        sorted_dirs = sorted(found_dirs, key=lambda d: d.name.lower())
        total_dirs = len(sorted_dirs)
        for _idx, sdir in enumerate(sorted_dirs, start=1):
            slug = _safe_slug(sdir.name)
            if not slug:
                continue
            if on_progress:
                try:
                    on_progress(_idx, total_dirs, slug)
                except Exception:
                    pass
            dest_dir = target_base / slug
            support_files = []
            skill_md_text = ""
            for fpath in sorted(sdir.rglob("*")):
                if not fpath.is_file():
                    continue
                try:
                    f_res = fpath.resolve()
                    f_res.relative_to(src_root_resolved)
                    rel = fpath.relative_to(sdir)
                except (OSError, ValueError):
                    continue
                if any(p.lower() in (".git", "__pycache__", "node_modules") for p in rel.parts):
                    continue
                if f_res.stat().st_size > max_file_bytes or total_written + f_res.stat().st_size > max_total_bytes:
                    continue
                dest_file = dest_dir / rel
                dest_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f_res, dest_file)
                total_written += f_res.stat().st_size
                rel_posix = rel.as_posix()
                if rel_posix.lower() == "skill.md":
                    skill_md_text = dest_file.read_text(encoding="utf-8", errors="replace")
                else:
                    support_files.append(rel_posix)
            if not skill_md_text:
                skipped_invalid.append(slug)
                continue
            fm, body = parse_skill_frontmatter(skill_md_text)
            ok_val, errs, warns = validate_skill_frontmatter(fm, skill_dir=dest_dir, body=body)
            meta_block = fm.get("metadata") if isinstance(fm.get("metadata"), dict) else {}
            installed.append({
                "id": slug,
                "name": str(fm.get("name") or slug),
                "description": str(fm.get("description") or "").strip(),
                "version": str(fm.get("version") or meta_block.get("version") or "1.0.0"),
                "publisher": str(fm.get("author") or meta_block.get("author") or "Imported"),
                "category": str(fm.get("category") or "Imported Skills"),
                "support_files": sorted(support_files),
                "path": str(dest_dir),
                "valid": ok_val,
                "warnings": warns,
                "errors": errs,
            })
    else:
        return False, f"Unsupported skill package format: '{src}'. Use a .zip, .md/SKILL.md, or skill folder.", []

    if not installed:
        return False, f"No valid SKILL.md entries found in '{src}'.", []

    # Single atomic Extensions registry update (no O(N^2) disk thrashing)
    now = time.time()
    try:
        reg_state = _load_registry()
        scope_tag = "project_cat" if scope_norm == "project" else "global_cat"
        for item in installed:
            reg_state[item["id"]] = {
                "installed": True,
                "enabled": bool(auto_enable),
                "version": item["version"],
                "install_time": now,
                "size_bytes": _calc_size([Path(item["path"])]),
                "type": "skill",
                "published_at": None,
                "updated_at": now,
                "source": str(src),
                "source_scope": scope_tag,
                "local_path": item["path"],
                "permissions": ["read_files"],
                "dependencies": [],
                "manifest": {
                    "id": item["id"],
                    "name": item["name"],
                    "display_name": item["name"],
                    "description": item["description"],
                    "publisher": item["publisher"],
                    "category": item["category"],
                    "version": item["version"],
                    "type": "skill",
                    "icon": "🧠",
                    "source_scope": scope_tag,
                    "local_path": item["path"],
                },
                "install_error": None,
                "runtime_error": None,
            }
        _save_registry(reg_state)
    except Exception:
        pass

    # Single unified refresh so SkillsEngine, SkillRegistry, and Extensions see every skill immediately
    verified_ids: List[str] = []
    try:
        from .skills.engine import get_skills_engine
        from .skills.registry import get_skill_registry
        eng = get_skills_engine()
        eng.load_personal_skills(workspace_root=workspace_root)
        for item in installed:
            if auto_enable:
                eng.activate_skill(item["id"])
            else:
                eng.deactivate_skill(item["id"])
            if eng.get_skill(item["id"]) is not None and Path(item["path"], "SKILL.md").is_file():
                verified_ids.append(item["id"])
        get_skill_registry().refresh(workspace_root=workspace_root)
    except Exception:
        pass

    if on_progress:
        try:
            on_progress(len(installed), len(installed), "done")
        except Exception:
            pass

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    lines = [
        f"Installed **{len(installed)}** skill(s) in **{elapsed_ms} ms** — verified in CAT Skills & Extensions ({len(verified_ids)}/{len(installed)} indexed).\n",
        f"**Location:** `{target_base}` (`{scope_norm}`)\n",
        "| Skill | Supporting files | Status |",
        "| :--- | :--- | :--- |",
    ]
    for item in installed:
        sup = ", ".join(f"`{f}`" for f in item["support_files"][:6]) or "—"
        if len(item["support_files"]) > 6:
            sup += f" (+{len(item['support_files']) - 6} more)"
        st = "✓ ready" if item["valid"] else f"⚠ {'; '.join(item['errors'])[:60]}"
        lines.append(f"| `{item['id']}` | {sup} | {st} |")
    if skipped_invalid:
        lines.append(f"\nSkipped {len(skipped_invalid)} invalid folder(s): {', '.join(skipped_invalid)}")
    lines.append("\nSkills are active immediately in this session — inspect with `/skill info <id>` or ask directly.")
    return True, "\n".join(lines), installed


def import_custom_extension_package(
    source_path: Optional[str] = None,
    raw_bytes: Optional[bytes] = None,
    filename: str = "",
    auto_install: bool = True,
    auto_enable: bool = True,
    override_meta: Optional[Dict[str, Any]] = None,
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Import a user's .md skill, .zip package, or skill directory into CAT Extensions
    and optionally install/enable it immediately.
    """
    import io
    import zipfile
    from .extension_installer import is_safe_relpath

    insp = inspect_local_skill_package(source_path=source_path, raw_bytes=raw_bytes, filename=filename)
    if not insp.get("valid"):
        return False, insp.get("error", "Invalid package"), None

    overrides = override_meta or {}
    clean_id = (overrides.get("id") or insp["id"]).strip().lower().replace(" ", "_").replace("-", "_")
    name = (overrides.get("name") or insp["name"]).strip() or clean_id.title()
    description = (overrides.get("description") or insp["description"]).strip()
    icon = (overrides.get("icon") or insp["icon"]).strip() or "🧠"
    category = (overrides.get("category") or insp["category"]).strip() or "Imported Skills"
    publisher = (overrides.get("publisher") or insp["publisher"]).strip() or "You (Custom)"
    version = (overrides.get("version") or insp["version"]).strip() or "1.0.0"
    ctype = str(overrides.get("type") or insp["type"] or "skill").lower()
    instructions = insp.get("instructions") or ""

    ok, msg = create_extension(
        extension_id=clean_id,
        name=name,
        description=description,
        icon=icon,
        publisher=publisher,
        category=category,
        version=version,
        component_type=ctype,
        instructions=instructions,
        auto_install=auto_install,
        auto_enable=auto_enable,
    )
    if not ok:
        return False, msg, None

    ext_dir = CUSTOM_EXTENSIONS_DIR / clean_id
    cleaned = _clean_dropped_path(source_path or "")
    p = Path(cleaned) if cleaned else None

    try:
        # Copy additional bundled assets/scripts from ZIP or directory safely
        if insp["format"] == "zip":
            zbytes = raw_bytes if raw_bytes is not None else p.read_bytes()
            with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
                top_dirs = {Path(m.filename).parts[0] for m in zf.infolist() if Path(m.filename).parts}
                strip_top = len(top_dirs) == 1
                for member in zf.infolist():
                    if member.is_dir():
                        continue
                    parts = Path(member.filename).parts
                    rel_parts = parts[1:] if (strip_top and len(parts) > 1) else parts
                    if not rel_parts:
                        continue
                    rel_path = Path(*rel_parts)
                    if not is_safe_relpath(str(rel_path)):
                        continue
                    if rel_path.name == "extension.json":
                        continue
                    dest = ext_dir / rel_path
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(member) as src, open(dest, "wb") as dst:
                        shutil.copyfileobj(src, dst)
        elif insp["format"] == "directory" and p and p.is_dir():
            for item in p.rglob("*"):
                if not item.is_file():
                    continue
                rel = item.relative_to(p)
                if rel.name == "extension.json":
                    continue
                dest = ext_dir / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, dest)

        if ctype == "skill":
            personal_dir = Path.home() / ".cat" / "skills" / clean_id
            personal_dir.mkdir(parents=True, exist_ok=True)
            for item in ext_dir.rglob("*"):
                if item.is_file():
                    rel = item.relative_to(ext_dir)
                    if rel.name == "extension.json":
                        continue
                    p_dest = personal_dir / rel
                    p_dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, p_dest)
            try:
                from .skills.engine import get_skills_engine
                eng = get_skills_engine()
                eng.load_personal_skills()
                if auto_install and auto_enable:
                    eng.activate_skill(clean_id)
                else:
                    eng.deactivate_skill(clean_id)
            except Exception:
                pass
    except Exception:
        pass

    return True, msg, get_metadata(clean_id)


# --------------------------------------------------------------------------
# Feature registration (for extensions that register menu items, panels, etc.)
# --------------------------------------------------------------------------

_registered_features: Dict[str, Dict[str, Any]] = {}

def register_feature(extension_id: str, feature_type: str, feature_id: str, meta: Dict[str, Any] = None):
    """Extensions call this to register a feature (menu item, panel, command)."""
    if not is_enabled(extension_id):
        return False
    key = f"{extension_id}:{feature_type}:{feature_id}"
    _registered_features[key] = {"extension": extension_id, "type": feature_type, "id": feature_id, "meta": meta or {}}
    return True

def unregister_feature(extension_id: str, feature_type: str, feature_id: str):
    key = f"{extension_id}:{feature_type}:{feature_id}"
    _registered_features.pop(key, None)

def get_registered_features(feature_type: str = None) -> List[Dict[str, Any]]:
    if feature_type:
        return [v for v in _registered_features.values() if v["type"] == feature_type]
    return list(_registered_features.values())


# --------------------------------------------------------------------------
# Startup & Subsystem Integration
# --------------------------------------------------------------------------

def validate_all() -> List[str]:
    """Validate installed extensions; return list of errors (empty if ok)."""
    errors = []
    for ext in list_installed():
        try:
            paths = _BUILTIN_PATHS.get(ext["id"], [])
            if paths:
                for p in paths:
                    if not p.exists():
                        errors.append(f"{ext['id']}: missing {p}")
        except Exception as e:
            errors.append(f"{ext['id']}: {e}")
    return errors


def load_enabled():
    """Load and activate enabled extensions at startup into Kitty & Command subsystems."""
    for ext in list_enabled():
        eid = ext["id"]
        ctype = ext.get("type", "extension")
        try:
            # If skill, ensure registered in SkillRegistry
            if ctype == "skill":
                try:
                    from .skills.registry import get_skill_registry
                    from .skills.skill_model import SkillDefinition
                    reg = get_skill_registry()
                    if not reg.get(eid):
                        sk = SkillDefinition(
                            id=eid,
                            name=ext["name"],
                            version=ext.get("version", "1.0.0"),
                            description=ext.get("description", ""),
                            category=ext.get("category", "general").lower(),
                            required_tools=ext.get("manifest", {}).get("required_tools", []),
                            instructions=ext.get("manifest", {}).get("instructions", ""),
                            enabled=True,
                        )
                        reg.register(sk)
                except Exception:
                    pass

            # If command, ensure registered in CustomCommandRegistry
            elif ctype == "command":
                try:
                    from .commands_registry import get_command_registry, CommandSpec
                    cmd_reg = get_command_registry()
                    cmd_name = ext.get("manifest", {}).get("command_name") or eid
                    if not cmd_reg.get(cmd_name):
                        script_p = CUSTOM_EXTENSIONS_DIR / eid / f"{cmd_name}.py"
                        cmd_reg.register(
                            CommandSpec(
                                id=eid,
                                name=cmd_name,
                                description=ext.get("description", ""),
                                extension_id=eid,
                                script_path=str(script_p) if script_p.exists() else None,
                                enabled=True,
                            )
                        )
                except Exception:
                    pass
        except Exception as e:
            print(f"[extensions] Failed to activate {eid}: {e}", file=sys.stderr)


def startup():
    """Full startup sequence: discover -> validate -> load enabled."""
    try:
        discover()
        errs = validate_all()
        if errs:
            for err in errs:
                print(f"[extensions] validate: {err}", file=sys.stderr)
        load_enabled()
    except Exception as e:
        print(f"[extensions] startup failed: {e} — CAT will continue without extensions", file=sys.stderr)


def enabled_actions() -> set:
    return {v["action"] for v in BUILTIN_EXTENSIONS.values() if is_enabled(v["id"])}


def _reset_for_tests():
    """Reset registry to clean state for test suites."""
    try:
        if REGISTRY_FILE.exists():
            REGISTRY_FILE.unlink()
    except Exception:
        pass
    try:
        from . import config as _cfg
        cfg = _cfg.load_config()
        cfg.extensions = {}
        _cfg.save_config(cfg)
    except Exception:
        pass
    global _cached_state, _cached_mtime
    _cached_state = None
    _cached_mtime = 0
    _load_registry()


def _clear_all_for_test():
    _reset_for_tests()
