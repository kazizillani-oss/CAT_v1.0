"""
CAT CLI — Skills Management Commands.

Supports discovery, search, inspection, validation, conflict diagnostics,
enable/disable, Kitty assignment, installation, updates, and removal across
`.agents/skills/` (Vercel standard), `~/.config/agents/skills/` (XDG global),
`~/.agents/skills/`, `.cat/skills/`, and built-ins.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path


def cmd_skill(arg: str) -> str:
    """Manage Kitty skills and Agent Skills compatibility."""
    parts = (arg or "").strip().split(None, 1)
    sub = parts[0].lower() if parts else "list"
    rest = parts[1].strip() if len(parts) > 1 else ""

    from .skills.registry import get_skill_registry
    from .skills.engine import get_skills_engine
    reg = get_skill_registry()
    eng = get_skills_engine()

    if sub in ("help", "--help", "-h"):
        return (
            "🧠 **Kitty Skill Manager Commands:**\n"
            "- `/skill list` — List all registered skills (scope, status, category)\n"
            "- `/skill search <query>` — Search installed skills by name, tag, or description\n"
            "- `/skill discover [query]` — Discover skills locally (and via `npx skills find` / skills.sh when available)\n"
            "- `/skill info <skill_id>` — Inspect metadata, tools, resources, and instructions\n"
            "- `/skill install <path_or_repo>` — Install a skill from local path, Extensions, or GitHub\n"
            "- `/skill update <skill_id>` — Update a Git-backed skill or refresh discovery\n"
            "- `/skill remove <skill_id>` — Remove a custom/non-builtin skill\n"
            "- `/skill enable <skill_id>` / `/skill disable <skill_id>` — Toggle skill activation\n"
            "- `/skill assign <skill_id> <kitty>` / `/skill unassign <skill_id> <kitty>` — Bind to a Kitty\n"
            "- `/skill validate <skill_id_or_path>` — Validate SKILL.md frontmatter & resource safety\n"
            "- `/skill conflicts` — Show shadowed/duplicate skills across scopes\n"
            "- `/skill refresh` — Re-scan project & global skill directories"
        )

    if sub in ("list", "ls"):
        skills = reg.list_skills()
        if not skills:
            return "ℹ️ No skills registered yet. Try installing one with `/skill install <slug>`."
        active_cnt = sum(1 for s in skills if s.is_enabled())
        lines = [
            f"🧠 **Registered Skills ({active_cnt} active / {len(skills)} total):**\n",
            "| ID | Name | Version | Scope | Status |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ]
        for s in skills:
            scope = getattr(s, "source_scope", "builtin" if s.builtin else "custom")
            status = "✅ on" if s.is_enabled() else "⏸ off"
            lines.append(f"| `{s.id}` | {s.name} | v{s.version} | `{scope}` | {status} |")
        return "\n".join(lines)

    if sub == "search":
        if not rest:
            return "Usage: `/skill search <query>`"
        matched = reg.search(rest)
        if not matched:
            return f"🔍 No skills matching `{rest}` found."
        lines = [f"🔍 **Search Results for `{rest}` ({len(matched)}):**\n"]
        for s in matched:
            scope = getattr(s, "source_scope", "builtin" if s.builtin else "custom")
            lines.append(f"- **{s.name}** (`{s.id}` v{s.version}, `{scope}`): {s.description}")
        return "\n".join(lines)

    if sub in ("discover", "find"):
        q = rest.strip()
        lines = [f"🔎 **Skill Discovery{f' for `{q}`' if q else ''}:**\n"]
        local_hits = reg.search(q) if q else reg.list_skills()
        if local_hits:
            lines.append(f"**Local & Installed ({len(local_hits)}):**")
            for s in local_hits[:12]:
                scope = getattr(s, "source_scope", "builtin" if s.builtin else "custom")
                st_txt = "on" if s.is_enabled() else "off"
                lines.append(f"- `{s.id}` ({scope}, {st_txt}): {s.description[:110]}")
            if len(local_hits) > 12:
                lines.append(f"- …and {len(local_hits) - 12} more (narrow with `/skill search <query>`).")
        else:
            lines.append("No local skills matched this query.")

        npx_bin = shutil.which("npx")
        if q and npx_bin:
            if len(q) <= 80 and not q.startswith("-") and re.fullmatch(r"[A-Za-z0-9_.\-/@ ]+", q):
                try:
                    from .extensions import _sanitized_skill_env
                    kwargs = {
                        "capture_output": True,
                        "text": True,
                        "timeout": 15,
                        "encoding": "utf-8",
                        "errors": "replace",
                        "shell": False,
                        "env": _sanitized_skill_env(),
                    }
                    if os.name == "nt":
                        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    proc = subprocess.run([npx_bin, "--yes", "skills", "find", q], **kwargs)
                    out_txt = (proc.stdout or "").strip()
                    if proc.returncode == 0 and out_txt:
                        clean = re.sub(r"\x1b\[[0-9;]*m", "", out_txt)
                        lines.append("\n**Vercel Skills CLI (`npx skills find`):**")
                        lines.append("```text\n" + clean[:1500] + "\n```")
                    else:
                        lines.append("\nℹ️ Remote `npx skills find` returned no matches (browse https://skills.sh/).")
                except Exception as exc:
                    lines.append(f"\nℹ️ Remote discovery skipped: {exc}")
            else:
                lines.append("\n⚠️ Query contains unsupported characters for `npx skills find`; local search completed.")
        elif not npx_bin:
            lines.append("\nℹ️ Node.js/`npx` is optional — native discovery works offline. Browse https://skills.sh/ or install Node.js to query `npx skills find`.")
        else:
            lines.append("\nTip: pass a keyword (`/skill discover react`) to also query the open ecosystem via `npx skills find` (https://skills.sh/).")
        return "\n".join(lines)

    if sub == "info":
        if not rest:
            return "Usage: `/skill info <skill_id>`"
        s = reg.get(rest.strip())
        if not s:
            return f"❌ Skill `{rest}` not found."
        tools = ", ".join(getattr(s, "required_tools", []) or getattr(s, "allowed_tools", [])) or "None"
        agents = ", ".join(getattr(s, "applicable_modes", [])) or "All compatible agents"
        instr = reg.get_instructions(s.id)
        resources = eng.list_skill_resources(s.id)
        res_lines = []
        for bucket in ("references", "assets", "scripts", "other"):
            items = resources.get(bucket) or []
            if items:
                label = "scripts (manual only, never auto-run)" if bucket == "scripts" else bucket
                res_lines.append(f"{label}: {', '.join(items[:6])}")
        res_summary = " | ".join(res_lines) if res_lines else "None"
        scope = getattr(s, "source_scope", "builtin" if s.builtin else "custom")
        preview = (instr[:400] + ("..." if len(instr) > 400 else "")) if instr else "(no body)"
        return (
            f"🧠 **Skill Details: {s.name}** (`{s.id}` v{s.version})\n"
            f"- **Author**: {getattr(s, 'author', '') or 'CAT Ecosystem'}\n"
            f"- **Scope**: `{scope}` | **Enabled**: `{s.is_enabled()}`\n"
            f"- **Description**: {s.description}\n"
            f"- **Tools Declared**: `{tools}` *(advisory — never widens Kitty permissions)*\n"
            f"- **Applicable Modes**: `{agents}`\n"
            f"- **Resources**: {res_summary}\n"
            f"- **Instructions Preview**:\n"
            f"```markdown\n{preview}\n```"
        )

    if sub == "enable":
        if not rest:
            return "Usage: `/skill enable <skill_id>`"
        ok = reg.enable(rest.strip())
        return f"✅ Skill `{rest.strip()}` enabled." if ok else f"❌ Skill `{rest.strip()}` not found."

    if sub == "disable":
        if not rest:
            return "Usage: `/skill disable <skill_id>`"
        ok = reg.disable(rest.strip())
        return f"⏸ Skill `{rest.strip()}` disabled." if ok else f"❌ Skill `{rest.strip()}` not found."

    if sub == "assign":
        toks = rest.split()
        if len(toks) < 2:
            return "Usage: `/skill assign <skill_id> <kitty>`"
        ok, msg = eng.assign_skill_to_agent(toks[0], toks[1])
        return f"✅ {msg}" if ok else f"❌ {msg}"

    if sub == "unassign":
        toks = rest.split()
        if len(toks) < 2:
            return "Usage: `/skill unassign <skill_id> <kitty>`"
        ok, msg = eng.unassign_skill_from_agent(toks[0], toks[1])
        return f"✅ {msg}" if ok else f"❌ {msg}"

    if sub == "validate":
        if not rest:
            return "Usage: `/skill validate <skill_id_or_path>`"
        ok, errors, warnings = eng.validate_skill(rest.strip())
        lines = [f"{'✅ Valid' if ok else '❌ Invalid'}: `{rest.strip()}`"]
        for e in errors:
            lines.append(f"- **Error**: {e}")
        for w in warnings:
            lines.append(f"- **Warning**: {w}")
        return "\n".join(lines)

    if sub == "conflicts":
        conflicts = eng.get_conflicts()
        if not conflicts:
            return "✅ No duplicate or shadowed skill conflicts detected."
        lines = [f"⚠️ **Skill Conflicts ({len(conflicts)}):**"]
        for c in conflicts:
            lines.append(
                f"- `{c['skill_id']}`: `{c['winner_scope']}` won over `{c['shadowed_scope']}` (`{c['reason']}`)"
            )
        return "\n".join(lines)

    if sub == "refresh":
        count = reg.refresh()
        return f"✅ Refreshed skill index ({count} skills indexed)."

    if sub == "update":
        if not rest:
            count = reg.refresh()
            return f"✅ Refreshed all skill metadata ({count} skills indexed)."
        sid = rest.strip()
        meta = eng.get_skill(sid)
        if not meta:
            return f"❌ Skill `{sid}` not found."
        if meta.origin_dir and Path(meta.origin_dir, ".git").exists():
            kwargs = {"capture_output": True, "text": True, "timeout": 30, "encoding": "utf-8", "errors": "replace"}
            if os.name == "nt":
                kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            try:
                proc = subprocess.run(["git", "-C", meta.origin_dir, "pull", "--ff-only"], **kwargs)
                reg.refresh()
                if proc.returncode == 0:
                    return f"✅ Updated `{sid}`: {(proc.stdout or 'Already up to date').strip()}"
                return f"❌ Git update failed for `{sid}`: {(proc.stderr or proc.stdout).strip()}"
            except Exception as e:
                return f"❌ Failed updating `{sid}`: {e}"
        reg.refresh()
        tip = ""
        if meta.source_scope in ("project_agents", "global_agents", "global_config_agents"):
            tip = " To pull upstream updates for Vercel-managed skills, run `npx skills update`."
        return f"ℹ️ `{sid}` is not a standalone git clone; metadata and instruction cache were refreshed.{tip}"

    if sub == "install":
        if not rest:
            return "Usage: `/skill install <github_repo_slug_or_url_or_local_path>`"
        try:
            target = rest.strip()
            from . import extensions as ext_mgr
            if os.path.exists(target):
                if hasattr(ext_mgr, "install_skills_bundle"):
                    ok, msg, _items = ext_mgr.install_skills_bundle(target)
                    return msg if ok else f"❌ Skill installation failed: {msg}"
                if hasattr(ext_mgr, "import_custom_extension_package"):
                    res = ext_mgr.import_custom_extension_package(target)
                    ok, msg = res[0], res[1]
                    if ok:
                        reg.refresh()
                    return f"✅ **Skill Installed:** {msg}" if ok else f"❌ Skill installation failed: {msg}"
            if hasattr(ext_mgr, "install"):
                for item in (ext_mgr.list_extensions() or []):
                    if str(item.get("id", "")).lower() == target.lower() or str(item.get("name", "")).lower() == target.lower():
                        ok, msg = ext_mgr.install(item["id"])
                        if ok:
                            reg.refresh()
                        return f"✅ **Skill Enabled from Extensions:** `{item['id']}` — {msg}" if ok else f"❌ Failed: {msg}"
            from . import extension_installer
            insp = extension_installer.inspect_repository(target)
            if not insp.valid:
                return f"❌ Validation failed for `{target}`: {insp.error}"
            ok, msg = ext_mgr.install_from_github(target)
            if ok:
                reg.refresh()
                return f"✅ **Skill Installed Successfully:** `{insp.name}` (v{insp.version})\nRegistered in CAT component ecosystem."
            return f"❌ Skill installation failed: {msg}"
        except Exception as e:
            return f"❌ Error during installation: {e}"

    if sub == "remove":
        if not rest:
            return "Usage: `/skill remove <skill_id>`"
        sid = rest.strip()
        meta = eng.get_skill(sid)
        if meta and (meta.source_scope.startswith("project") or meta.source_scope.startswith("global")):
            reg.disable(meta.skill_id)
            scope_flag = " -g" if meta.source_scope.startswith("global") else ""
            return (
                f"⏸ Disabled directory-backed skill `{meta.skill_id}` (`{meta.source_scope}`). "
                f"CAT does not delete external/shared skill folders automatically.\n"
                f"To remove it from disk, run `npx skills remove {meta.skill_id}{scope_flag} -a cat-cli` "
                f"or delete `{meta.origin_dir}`."
            )
        ok = reg.delete(sid)
        if ok:
            eng.refresh()
            return f"✅ Skill `{sid}` removed."
        return f"❌ Could not remove skill `{sid}` (may be a protected built-in skill)."

    return f"Unknown skill subcommand `{sub}`. Type `/skill help` for options."


# Backwards-compatible alias called by calc_terminal/agent.py
handle_skill_command = cmd_skill
