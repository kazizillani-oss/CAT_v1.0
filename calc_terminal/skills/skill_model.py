"""
CAT Skills — Reusable, Versioned Skill Specifications & Agent Skills Standard Parser.

Supports:
- Standard `SKILL.md` files with YAML frontmatter (scalars, quoted strings,
  block scalars `|` / `>`, inline & block lists, nested mappings such as `metadata:`).
- Pure stdlib parsing (zero external PyYAML dependency required).
- Safe frontmatter validation and provenance/scope metadata compatible with
  Vercel Skills CLI (`.agents/skills/`, `~/.agents/skills/`) and CAT (`.cat/skills/`).
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_FRONTMATTER_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9\-_.]*$")
_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+")


def _strip_quotes(val: str) -> str:
    s = val.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        inner = s[1:-1]
        if s[0] == '"':
            inner = (
                inner.replace('\\"', '"')
                .replace("\\\\", "\\")
                .replace("\\n", "\n")
                .replace("\\t", "\t")
            )
        else:
            inner = inner.replace("''", "'")
        return inner
    return s


def _parse_scalar(val: str) -> Any:
    s = val.strip()
    if not s:
        return ""
    if s[0] in ('"', "'") and len(s) >= 2 and s[-1] == s[0]:
        return _strip_quotes(s)
    # Strip unquoted inline comments preceded by whitespace
    if " #" in s:
        s = s.split(" #", 1)[0].rstrip()
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "none", "~"):
        return None
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        if not inner:
            return []
        items: List[str] = []
        buf: List[str] = []
        quote: Optional[str] = None
        for ch in inner:
            if quote:
                buf.append(ch)
                if ch == quote:
                    quote = None
            elif ch in ('"', "'"):
                quote = ch
                buf.append(ch)
            elif ch == ",":
                item = _strip_quotes("".join(buf).strip())
                if item:
                    items.append(item)
                buf = []
            else:
                buf.append(ch)
        tail = _strip_quotes("".join(buf).strip())
        if tail:
            items.append(tail)
        return items
    return s


def _split_key_value(line: str) -> Optional[Tuple[str, str]]:
    """Split `key: value` outside quotes."""
    in_quote: Optional[str] = None
    for i, ch in enumerate(line):
        if in_quote:
            if ch == in_quote and (i == 0 or line[i - 1] != "\\"):
                in_quote = None
        elif ch in ('"', "'"):
            in_quote = ch
        elif ch == ":" and (i + 1 == len(line) or line[i + 1] in (" ", "\t")):
            key = line[:i].strip().strip('"\'')
            val = line[i + 1:].strip()
            if key:
                return key, val
    return None


def parse_skill_frontmatter(raw_text: str) -> Tuple[Dict[str, Any], str]:
    """Parse Agent Skills YAML frontmatter and Markdown body without external deps.

    Returns `(frontmatter_dict, markdown_body)`. Invalid or absent frontmatter
    gracefully returns `({}, stripped_text)`.
    """
    text = raw_text or ""
    if text.startswith("\ufeff"):
        text = text[1:]
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    if not norm.startswith("---\n"):
        return {}, norm.strip()

    end_idx = norm.find("\n---", 3)
    if end_idx == -1:
        return {}, norm.strip()
    after_delim = end_idx + 4
    if after_delim < len(norm) and norm[after_delim] not in ("\n",):
        # Delimiter line had extra chars; locate next valid closing line.
        m = re.search(r"\n---[ \t]*(?:\n|$)", norm[3:])
        if not m:
            return {}, norm.strip()
        fm_block = norm[4:3 + m.start()]
        body = norm[3 + m.end():].strip()
    else:
        fm_block = norm[4:end_idx]
        body = norm[after_delim:].lstrip("\n").strip()

    lines = fm_block.split("\n")
    data: Dict[str, Any] = {}
    i = 0
    while i < len(lines):
        raw_line = lines[i]
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if indent > 0:
            i += 1
            continue
        kv = _split_key_value(stripped)
        if not kv:
            i += 1
            continue
        key, val = kv
        # Block scalar (`>`, `>-`, `>+`, `|`, `|-`, `|+`)
        if val in (">", ">-", ">+", "|", "|-", "|+"):
            fold = val.startswith(">")
            block_lines: List[str] = []
            i += 1
            base_indent: Optional[int] = None
            while i < len(lines):
                bl = lines[i]
                if not bl.strip():
                    block_lines.append("")
                    i += 1
                    continue
                bi = len(bl) - len(bl.lstrip(" "))
                if bi == 0:
                    break
                if base_indent is None:
                    base_indent = bi
                block_lines.append(bl[min(bi, base_indent):])
                i += 1
            if fold:
                paragraphs: List[str] = []
                cur: List[str] = []
                for bl in block_lines:
                    if bl == "":
                        if cur:
                            paragraphs.append(" ".join(cur))
                            cur = []
                    else:
                        cur.append(bl.strip())
                if cur:
                    paragraphs.append(" ".join(cur))
                data[key] = "\n\n".join(paragraphs).strip()
            else:
                data[key] = "\n".join(block_lines).strip()
            continue

        # Nested block list or mapping when value is empty
        if val == "":
            j = i + 1
            children: List[Tuple[int, str]] = []
            while j < len(lines):
                cl = lines[j]
                cs = cl.strip()
                if not cs or cs.startswith("#"):
                    j += 1
                    continue
                ci = len(cl) - len(cl.lstrip(" "))
                if ci == 0:
                    break
                children.append((ci, cs))
                j += 1
            if children and children[0][1].startswith("- "):
                data[key] = [_parse_scalar(cs[2:]) for _, cs in children if cs.startswith("- ")]
            elif children:
                nested: Dict[str, Any] = {}
                for _, cs in children:
                    nkv = _split_key_value(cs)
                    if nkv:
                        nk, nv = nkv
                        nested[nk] = _parse_scalar(nv)
                data[key] = nested
            else:
                data[key] = ""
            i = j
            continue

        data[key] = _parse_scalar(val)
        i += 1

    return data, body


def validate_skill_frontmatter(
    frontmatter: Dict[str, Any],
    skill_dir: Optional[Path] = None,
    body: str = "",
) -> Tuple[bool, List[str], List[str]]:
    """Validate parsed SKILL.md frontmatter against the Agent Skills standard.

    Returns `(is_valid, errors, warnings)`.
    """
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(frontmatter, dict) or not frontmatter:
        errors.append("Missing or empty YAML frontmatter.")
        return False, errors, warnings

    name = str(frontmatter.get("name") or "").strip()
    desc = str(frontmatter.get("description") or "").strip()

    if not name:
        errors.append("Frontmatter 'name' is required.")
    elif not _FRONTMATTER_NAME_RE.match(name):
        warnings.append(
            f"Skill name '{name}' should use lowercase alphanumeric characters, hyphens, underscores, or dots."
        )
    elif skill_dir is not None and skill_dir.name.lower() != name.lower():
        warnings.append(
            f"Skill name '{name}' differs from directory name '{skill_dir.name}'."
        )

    if not desc:
        errors.append("Frontmatter 'description' is required.")
    elif len(desc) > 1024:
        warnings.append(f"Description length ({len(desc)}) exceeds recommended 1024-char limit.")

    if not body.strip():
        warnings.append("SKILL.md instruction body is empty.")

    # Check symlink escape safety for standard resource subdirectories
    if skill_dir is not None and skill_dir.is_dir():
        root = skill_dir.resolve()
        for sub in ("references", "scripts", "assets"):
            sub_dir = skill_dir / sub
            if not sub_dir.exists():
                continue
            try:
                sub_resolved = sub_dir.resolve()
                sub_resolved.relative_to(root)
            except ValueError:
                errors.append(f"Resource directory '{sub}' escapes skill root via symlink.")
            except OSError:
                warnings.append(f"Could not resolve resource directory '{sub}'.")

        # Warn on missing local resource references mentioned in SKILL.md body
        if body:
            seen_refs: set[str] = set()
            for m in re.finditer(r"(?<![A-Za-z0-9_./\-:])((?:references|scripts|assets)/[A-Za-z0-9_.\-/]+)", body):
                ref_rel = m.group(1).rstrip(".,;:)'\"`]")
                if not ref_rel or ref_rel in seen_refs or "*" in ref_rel or "<" in ref_rel or ".." in ref_rel:
                    continue
                seen_refs.add(ref_rel)
                if len(seen_refs) > 25:
                    break
                try:
                    cand = (root / ref_rel).resolve()
                    cand.relative_to(root)
                    if not cand.exists():
                        warnings.append(f"Referenced resource '{ref_rel}' is missing.")
                except (ValueError, OSError):
                    warnings.append(f"Referenced resource '{ref_rel}' is unsafe or unreadable.")

    return len(errors) == 0, errors, warnings


@dataclass
class SkillDefinition:
    id: str
    name: str
    version: str = "1.0.0"
    description: str = ""
    category: str = "general"
    required_tools: List[str] = field(default_factory=list)
    allowed_tools: List[str] = field(default_factory=list)
    applicable_modes: List[str] = field(default_factory=list)
    permission_scope: Dict[str, Any] = field(default_factory=lambda: {
        "read_files": True,
        "write_files": False,
        "shell_commands": False,
        "execute_python": False,
        "network": False,
    })
    instructions: str = ""
    parameters: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    author: str = ""
    license: str = ""
    compatibility: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    source_scope: str = "custom"
    source_path: str = ""
    origin_dir: str = ""
    enabled: bool = True
    builtin: bool = False
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def __init__(
        self,
        id: str,
        name: str,
        version: str = "1.0.0",
        description: str = "",
        category: str = "general",
        required_tools: Optional[List[str]] = None,
        allowed_tools: Optional[List[str]] = None,
        applicable_modes: Optional[List[str]] = None,
        permission_scope: Optional[Dict[str, Any]] = None,
        instructions: str = "",
        prompt_instructions: str = "",
        parameters: Optional[Dict[str, Any]] = None,
        tags: Optional[List[str]] = None,
        permissions: Optional[Dict[str, Any]] = None,
        author: str = "",
        license: str = "",
        compatibility: str = "",
        metadata: Optional[Dict[str, Any]] = None,
        source_scope: str = "custom",
        source_path: str = "",
        origin_dir: str = "",
        enabled: bool = True,
        builtin: bool = False,
        created_at: Optional[float] = None,
        updated_at: Optional[float] = None,
        **_extra: Any,
    ):
        if not _SEMVER_RE.match(str(version)):
            raise ValueError(f"Invalid semantic version '{version}'. Must follow SemVer (e.g. 1.0.0).")

        self.id = str(id)
        self.name = str(name)
        self.version = str(version)
        self.description = str(description)
        self.category = str(category)
        self.required_tools = list(required_tools or [])
        self.allowed_tools = list(allowed_tools or [])
        self.applicable_modes = list(applicable_modes or [])
        self.permission_scope = dict(permission_scope or permissions or {
            "read_files": True,
            "write_files": False,
            "shell_commands": False,
            "execute_python": False,
            "network": False,
        })
        self.instructions = instructions or prompt_instructions or ""
        self.parameters = dict(parameters or {})
        self.tags = list(tags or [])
        self.author = str(author or "")
        self.license = str(license or "")
        self.compatibility = str(compatibility or "")
        self.metadata = dict(metadata or {})
        self.source_scope = str(source_scope or ("builtin" if builtin else "custom"))
        self.source_path = str(source_path or "")
        self.origin_dir = str(origin_dir or "")
        self.enabled = bool(enabled)
        self.builtin = bool(builtin)
        now = time.time()
        self.created_at = created_at if created_at is not None else now
        self.updated_at = updated_at if updated_at is not None else now

    @property
    def prompt_instructions(self) -> str:
        return self.instructions

    def is_enabled(self) -> bool:
        return self.enabled

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "category": self.category,
            "required_tools": self.required_tools,
            "allowed_tools": self.allowed_tools,
            "applicable_modes": self.applicable_modes,
            "permission_scope": self.permission_scope,
            "instructions": self.instructions,
            "parameters": self.parameters,
            "tags": self.tags,
            "author": self.author,
            "license": self.license,
            "compatibility": self.compatibility,
            "metadata": self.metadata,
            "source_scope": self.source_scope,
            "source_path": self.source_path,
            "origin_dir": self.origin_dir,
            "enabled": self.enabled,
            "builtin": self.builtin,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> SkillDefinition:
        cleaned = dict(data)
        if "id" not in cleaned or not cleaned["id"]:
            cleaned["id"] = "custom-skill"
        if "name" not in cleaned or not cleaned["name"]:
            cleaned["name"] = cleaned["id"].replace("-", " ").title()
        return cls(**cleaned)
