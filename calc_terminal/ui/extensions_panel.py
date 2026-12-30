"""
CCT UI — ExtensionsPanel (VS Code-style).

Full VS Code-inspired marketplace and component manager for Gestures, Personalize,
Agent Skills, MCP Servers, Custom Commands, and Integrations.

Features:
- 4 Top-Level Categories: Built-in, Installed, MCP Servers, Discover
- Sub-filters: All, My Extensions, Community, Imported Skills, Updates
- Progressive disclosure integration with SkillsEngine and MCP Server registry
- Cards: Tactile 3D tall-bevels, creator @handles, repository attribution, non-clipping action buttons
- GitHub Installation Modal: inspect before installing, path traversal validation
- Preservation of built-ins: Gestures & Personalize (Publisher: Kazi Zillani)
"""

if __name__ == "__main__":
    print("This is a library file and is not meant to be run directly.")
    import sys
    sys.exit(1)

import os
import time

TEXTUAL_AVAILABLE = True
try:
    from textual.screen import Screen
    from textual.containers import Vertical, Horizontal, VerticalScroll
    from textual.widgets import Static, Button, Input, LoadingIndicator, Switch
    from textual.binding import Binding
except Exception:
    TEXTUAL_AVAILABLE = False
    LoadingIndicator = None
    Switch = None

if TEXTUAL_AVAILABLE:
    try:
        from .. import extensions as ext_mgr
    except Exception:
        ext_mgr = None
    try:
        from .. import extension_installer
    except Exception:
        extension_installer = None
    try:
        from ..skills import engine as skills_engine_mod
    except Exception:
        skills_engine_mod = None
    try:
        from . import theme_css
    except Exception:
        theme_css = None

    _SCOPE_LABELS = {
        "project_agents": " · [.agents]",
        "global_config_agents": " · [~/.config/agents]",
        "global_agents": " · [~/.agents]",
        "project_cat": " · [.cat]",
        "global_cat": " · [~/.cat]",
        "project_claude": " · [.claude]",
        "global_claude": " · [~/.claude]",
        "global_codex": " · [~/.codex]",
    }

    def _hex(role):
        try:
            return theme_css.current_hex(role) if theme_css else "#888"
        except Exception:
            return "#888"

    class _ExtCard(Horizontal):
        """VS Code-style card: icon | info | actions with non-clipping tall bevels."""
        def __init__(self, ext):
            super().__init__(classes="ext-card")
            self.ext = ext
            self.ext_id = ext.get("id") or ext.get("key")

        def compose(self):
            ext = self.ext
            name = ext.get("display_name") or ext.get("name") or ext.get("id")
            desc = ext.get("description", "")
            icon = ext.get("icon", "▣")
            creator = ext.get("publisher") or ext.get("creator") or "Unknown"
            creator_handle = ext.get("publisher_id") or ext.get("github_username") or ""
            creator_str = f"{creator} ({creator_handle})" if creator_handle and not creator.endswith(creator_handle) else creator
            verified = bool(ext.get("publisher_verified") or ext.get("verified"))
            trusted = bool(ext.get("trusted"))
            version = ext.get("version", "1.0.0")
            category = ext.get("category", "General")
            size = ext.get("size_display") or ext.get("size", "?")
            ctype = str(ext.get("type", "ext")).upper()
            license_name = ext.get("license", "MIT")

            state = ext.get("state") or (
                "INSTALLED_ENABLED" if ext.get("enabled") and ext.get("installed")
                else "NOT_INSTALLED" if not ext.get("installed")
                else "INSTALLED_DISABLED"
            )
            if ext.get("installed") and ext.get("enabled"):
                state = "INSTALLED_ENABLED"
            elif ext.get("installed") and not ext.get("enabled"):
                state = "INSTALLED_DISABLED"
            elif not ext.get("installed"):
                state = "NOT_INSTALLED"

            busy = None
            try:
                busy = getattr(self.screen, "_busy", {}).get(self.ext_id)
            except Exception:
                busy = None
            if busy:
                _busy_map = {
                    "install": "INSTALLING",
                    "uninstall": "UNINSTALLING",
                    "enable": "ENABLING",
                    "disable": "DISABLING",
                }
                state = _busy_map.get(busy, "INSTALLING")

            # Left icon with 3D tactile box
            with Vertical(classes="ext-card-icon"):
                if state in ("INSTALLING", "UNINSTALLING"):
                    if LoadingIndicator:
                        yield LoadingIndicator(classes="ext-loading")
                    else:
                        yield Static("⟳", classes="ext-icon ext-busy")
                else:
                    yield Static(icon, classes="ext-icon")

            # Center info
            with Vertical(classes="ext-card-info"):
                if ext.get("kind") == "builtin":
                    badge_txt = "  [#5af78e b]✓ Official Skill[/]"
                elif verified and trusted:
                    badge_txt = "  [#5af78e b]✓ Verified Trusted[/]"
                elif verified:
                    badge_txt = "  [#5af78e b]✓ Verified[/]"
                elif trusted:
                    badge_txt = "  [#5af78e b]Trusted[/]"
                else:
                    badge_txt = ""
                safe_name = str(name or "").replace("[", "\\[")
                safe_type = str(ctype or "").replace("[", "\\[")
                yield Static(
                    f"[b]{safe_name}[/]  [{_hex('accent')} b]\\[{safe_type}][/]{badge_txt}",
                    classes="ext-title-row",
                    markup=True,
                )

                # Description
                yield Static(desc, classes="ext-desc")

                # Clean metadata: Creator (@handle) • vVersion • Category • License • Status
                status_map = {
                    "NOT_INSTALLED": ("○ Not Installed", "text-faint"),
                    "INSTALLED_ENABLED": ("● Enabled", "success"),
                    "INSTALLED_DISABLED": ("○ Disabled", "warning"),
                    "INSTALLING": ("⟳ Installing…", "warning"),
                    "UNINSTALLING": ("⟳ Uninstalling…", "warning"),
                    "ENABLING": ("⟳ Enabling…", "warning"),
                    "DISABLING": ("⟳ Disabling…", "warning"),
                }
                status_text, tone = status_map.get(state, ("Unknown", "text-faint"))
                scope = str(ext.get("source_scope") or "")
                scope_badge = f" [#e6b450]{_SCOPE_LABELS[scope]}[/]" if scope in _SCOPE_LABELS else ""
                conflict_badge = "  [#ff9e64 b]⚠ conflict[/]" if ext.get("has_conflict") else ""
                yield Static(
                    f"{creator_str}  •  v{version}  •  {category}  •  {license_name}{scope_badge}{conflict_badge}  •  [{_hex(tone)}]{status_text}[/]",
                    classes="ext-meta",
                    markup=True
                )

            with Horizontal(classes="ext-card-actions"):
                if state == "NOT_INSTALLED":
                    yield Button("Install", id=f"ext-install-{self.ext_id}", variant="primary", classes="cct-btn-sm")
                elif state == "INSTALLED_DISABLED":
                    yield Button("Enable", id=f"ext-enable-{self.ext_id}", variant="primary", classes="cct-btn-sm")
                    yield Button("Uninstall", id=f"ext-uninstall-{self.ext_id}", variant="error", classes="cct-btn-sm")
                elif state == "INSTALLED_ENABLED":
                    yield Button("Disable", id=f"ext-disable-{self.ext_id}", classes="cct-btn-sm")
                    yield Button("Uninstall", id=f"ext-uninstall-{self.ext_id}", variant="error", classes="cct-btn-sm")
                else:
                    yield Button("Install", id=f"ext-install-{self.ext_id}", variant="primary", classes="cct-btn-sm")

        def refresh_card(self, new_meta=None):
            """Update this card in-place with zero list rebuilds and zero blinking."""
            if new_meta is not None:
                self.ext = new_meta
            elif ext_mgr:
                m = ext_mgr.get_metadata(self.ext_id)
                if m:
                    self.ext = m
            try:
                state = self.ext.get("state", "NOT_INSTALLED")
                if self.ext.get("installed") and self.ext.get("enabled"):
                    state = "INSTALLED_ENABLED"
                elif self.ext.get("installed") and not self.ext.get("enabled"):
                    state = "INSTALLED_DISABLED"
                elif not self.ext.get("installed"):
                    state = "NOT_INSTALLED"

                status_map = {
                    "NOT_INSTALLED": ("○ Not Installed", "text-faint"),
                    "INSTALLED_ENABLED": ("● Enabled", "success"),
                    "INSTALLED_DISABLED": ("○ Disabled", "warning"),
                }
                status_text, tone = status_map.get(state, ("Unknown", "text-faint"))
                creator = self.ext.get("publisher") or self.ext.get("creator") or "Unknown"
                creator_handle = self.ext.get("publisher_id") or self.ext.get("github_username") or ""
                creator_str = f"{creator} ({creator_handle})" if creator_handle and not creator.endswith(creator_handle) else creator
                version = self.ext.get("version", "1.0.0")
                category = self.ext.get("category", "General")
                license_name = self.ext.get("license", "MIT")

                meta_lbl = self.query_one(".ext-meta", Static)
                scope = str(self.ext.get("source_scope") or "")
                scope_badge = f" [#e6b450]{_SCOPE_LABELS[scope]}[/]" if scope in _SCOPE_LABELS else ""
                conflict_badge = "  [#ff9e64 b]⚠ conflict[/]" if self.ext.get("has_conflict") else ""
                meta_lbl.update(f"{creator_str}  •  v{version}  •  {category}  •  {license_name}{scope_badge}{conflict_badge}  •  [{_hex(tone)}]{status_text}[/]")

                actions_box = self.query_one(".ext-card-actions", Horizontal)
                actions_box.remove_children()
                if state == "NOT_INSTALLED":
                    actions_box.mount(Button("Install", id=f"ext-install-{self.ext_id}", variant="primary", classes="cct-btn-sm"))
                elif state == "INSTALLED_DISABLED":
                    actions_box.mount(Button("Enable", id=f"ext-enable-{self.ext_id}", variant="primary", classes="cct-btn-sm"))
                    actions_box.mount(Button("Uninstall", id=f"ext-uninstall-{self.ext_id}", variant="error", classes="cct-btn-sm"))
                elif state == "INSTALLED_ENABLED":
                    actions_box.mount(Button("Disable", id=f"ext-disable-{self.ext_id}", classes="cct-btn-sm"))
                    actions_box.mount(Button("Uninstall", id=f"ext-uninstall-{self.ext_id}", variant="error", classes="cct-btn-sm"))
                else:
                    actions_box.mount(Button("Install", id=f"ext-install-{self.ext_id}", variant="primary", classes="cct-btn-sm"))
            except Exception:
                pass

        def on_click(self, event):
            if getattr(event, "widget", None) is self:
                try:
                    self.screen._open_details(self.ext_id)
                except Exception:
                    pass

    class _DetailsPanel(Screen):
        """Extension details page (VS Code style with rich metadata)."""
        CSS = """
        _DetailsPanel { align: center middle; background: $surface-darken-2 70%; }
        #det-box { width: 76; max-width: 96%; height: auto; max-height: 90%; background: $surface; border: tall $border; padding: 0; layout: vertical; overflow: hidden; }
        #det-titlebar { height: 3; min-height: 3; max-height: 3; padding: 0 1; border-bottom: solid $border; layout: horizontal; align-vertical: middle; background: $surface-dark; overflow: hidden; }
        #det-title { width: 1fr; text-style: bold; }
        Button.cct-modal-close-btn, Button.cct-modal-close-btn:ansi.-style-default, Button.cct-modal-close-btn:ansi.-style-flat {
            width: 4; min-width: 4; max-width: 4; height: 1; min-height: 1; max-height: 1;
            padding: 0; margin: 0; border: none; offset: 0 0;
        }
        #det-body { height: 1fr; overflow-y: auto; padding: 1 2; }
        .det-icon { width: 100%; height: 3; text-align: center; text-style: bold; }
        .det-name { width: 100%; height: 1; text-style: bold; text-align: center; }
        .det-creator { width: 100%; height: 1; color: $text-muted; text-align: center; }
        .det-verified { width: 100%; height: 1; color: $success; text-align: center; }
        .det-meta { width: 100%; height: auto; color: $text-faint; text-align: center; padding: 1 0; }
        .det-desc { width: 100%; height: auto; color: $text; padding: 1 0; }
        .det-section { width: 100%; height: 1; color: $text-faint; text-style: bold; padding-top: 1; border-top: solid $border; margin-top: 1; }
        #det-actions { height: 4; min-height: 4; max-height: 4; padding: 0 2; border-top: solid $border; layout: horizontal; align: center middle; }
        #det-actions Button { margin-right: 1; height: 3; min-height: 3; }
        """

        def __init__(self, ext_id):
            super().__init__()
            self.ext_id = ext_id
            self.ext = ext_mgr.get_metadata(ext_id) if ext_mgr else None
            self._busy = None

        def compose(self):
            ext = self.ext or {}
            name = ext.get("display_name") or ext.get("name") or self.ext_id
            icon = ext.get("icon", "▣")
            desc = ext.get("description", "")
            creator = ext.get("publisher") or ext.get("creator") or "Unknown"
            verified = bool(ext.get("publisher_verified") or ext.get("verified"))
            trusted = bool(ext.get("trusted"))
            version = ext.get("version", "1.0.0")
            size = ext.get("size_display") or ext.get("size", "?")
            category = ext.get("category", "General")
            ctype = str(ext.get("type", "extension")).upper()
            state = ext.get("state") or "NOT_INSTALLED"
            if self._busy:
                state = {"install":"INSTALLING","uninstall":"UNINSTALLING","enable":"ENABLING","disable":"DISABLING"}.get(self._busy, state)

            with Vertical(id="det-box"):
                with Horizontal(id="det-titlebar"):
                    yield Static(f"{icon}  {name}  [{ctype}]", id="det-title")
                    yield Button("✕", id="det-close", classes="cct-modal-close-btn")
                with VerticalScroll(id="det-body"):
                    if state in ("INSTALLING", "UNINSTALLING") and LoadingIndicator:
                        yield LoadingIndicator(classes="det-loading")
                    yield Static(icon, classes="det-icon")
                    yield Static(f"{name} ({self.ext_id})", classes="det-name")
                    yield Static(f"Type: {ctype}  ·  Category: {category}", classes="det-creator")
                    if verified:
                        yield Static("✓ Verified Publisher", classes="det-verified")
                    else:
                        yield Static("Community Extension", classes="det-creator")
                    if trusted:
                        yield Static("Trusted & Sandboxed", classes="det-verified")
                    yield Static(f"{size}  ·  v{version}", classes="det-meta")
                    yield Static(desc, classes="det-desc")

                    yield Static("Publisher & Attribution", classes="det-section")
                    pub_type = ext.get("publisher_type", "individual")
                    yield Static(f"Publisher: {creator} ({pub_type})", classes="det-desc")
                    if ext.get("repository") or ext.get("url"):
                        yield Static(f"Repository: {ext.get('repository') or ext.get('url')}", classes="det-desc")
                    if ext.get("credits"):
                        yield Static(f"Attribution: {ext.get('credits')}", classes="det-desc")
                    if ext.get("published_at"):
                        yield Static(f"Original Publication: {ext['published_at']}", classes="det-desc")
                    if ext.get("install_time"):
                        t_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(ext['install_time']))
                        yield Static(f"Installed on this Host: {t_str}", classes="det-desc")
                    yield Static(f"Source: {ext.get('install_source', 'local')}", classes="det-desc")

                    yield Static("Capabilities & Permissions", classes="det-section")
                    perms = ext.get("permissions", [])
                    yield Static(f"Permissions: {', '.join(perms) if perms else 'None (restricted sandbox)'}", classes="det-desc")

                    if ext.get("dependencies"):
                        yield Static("Dependencies", classes="det-section")
                        yield Static(f"Requires: {', '.join(ext['dependencies'])}", classes="det-desc")

                    yield Static("Compatibility", classes="det-section")
                    compat = ext.get("cat_compatibility", ">=0.9.0")
                    yield Static(f"CAT Version: {compat}", classes="det-desc")

                with Horizontal(id="det-actions"):
                    if self._busy:
                        yield Button("⟳ Working…", id="det-busy-btn", disabled=True)
                        yield Button("Close", id="det-close2", classes="cct-ctrl", disabled=True)
                    else:
                        if state == "NOT_INSTALLED":
                            yield Button("Install", id="det-install", variant="primary")
                        elif state == "INSTALLED_DISABLED":
                            yield Button("Enable", id="det-enable", variant="primary")
                            yield Button("Uninstall", id="det-uninstall", variant="error")
                        elif state == "INSTALLED_ENABLED":
                            yield Button("Disable", id="det-disable")
                            yield Button("Check Updates", id="det-update", classes="cct-ctrl")
                            yield Button("Uninstall", id="det-uninstall", variant="error")
                        yield Button("Close", id="det-close2", classes="cct-ctrl")

        def _finish_det(self, action: str):
            try:
                if action == "install" and ext_mgr:
                    ext_mgr.install(self.ext_id)
                    self.app._system_note(f"✓ {self.ext_id} installed")
                    self.dismiss("installed")
                elif action == "enable" and ext_mgr:
                    ext_mgr.enable(self.ext_id)
                    self.app._system_note(f"✓ {self.ext_id} enabled")
                    self.dismiss("enabled")
                elif action == "disable" and ext_mgr:
                    ext_mgr.disable(self.ext_id)
                    self.app._system_note(f"✓ {self.ext_id} disabled")
                    self.dismiss("disabled")
                elif action == "uninstall" and ext_mgr:
                    ok, msg = ext_mgr.uninstall(self.ext_id)
                    if ok:
                        self.app._system_note(f"✓ {self.ext_id} uninstalled")
                        self.dismiss("uninstalled")
                    else:
                        self.app._system_note(msg)
            except Exception:
                try:
                    self.dismiss(None)
                except Exception:
                    pass

        def on_button_pressed(self, event):
            bid = event.button.id
            if bid in ("det-close", "det-close2"):
                self.dismiss(None)
            elif bid == "det-install":
                self._finish_det("install")
            elif bid == "det-enable":
                self._finish_det("enable")
            elif bid == "det-disable":
                self._finish_det("disable")
            elif bid == "det-uninstall":
                self._finish_det("uninstall")
            elif bid == "det-update":
                if ext_mgr:
                    has_up, cur_v, new_v, det = ext_mgr.check_for_updates(self.ext_id)
                    if has_up:
                        self.app._system_note(f"Update available: v{cur_v} -> v{new_v}")
                    else:
                        self.app._system_note(f"'{self.ext_id}' is already up to date (v{cur_v})")

        def on_key(self, event):
            if event.key == "escape":
                self.dismiss(None)

    class _VercelSkillsModal(Screen):
        """Manage Vercel Skills CLI (`cat-cli`) & Universal `.agents/skills/` integration."""

        CSS = """
        _VercelSkillsModal { align: center middle; background: rgba(0, 0, 0, 0.72); }
        #vs-box {
            width: 78; max-width: 96%; height: auto; max-height: 90%;
            background: $surface; border: tall $accent; padding: 1 2; layout: vertical;
        }
        #vs-title { text-style: bold; color: $accent; height: 1; margin-bottom: 1; }
        #vs-status { height: auto; padding: 1; background: $surface-dark; border: solid $border; margin-bottom: 1; }
        #vs-input { width: 100%; height: 3; margin-bottom: 1; }
        #vs-scope-row { height: 3; layout: horizontal; margin-bottom: 1; }
        #vs-scope-row Button { margin-right: 1; height: 3; }
        #vs-msg { height: auto; min-height: 1; color: $text-muted; margin-bottom: 1; }
        #vs-actions { height: 3; layout: horizontal; align: right middle; }
        #vs-actions Button { margin-left: 1; height: 3; }
        """

        def __init__(self):
            super().__init__()
            self._scope = "project"

        def _render_status(self) -> str:
            if not ext_mgr or not hasattr(ext_mgr, "vercel_skills_status"):
                return "Vercel Skills status unavailable."
            st = ext_mgr.vercel_skills_status()
            npx_s = "[#5af78e]Ready[/]" if st["npx_available"] else "[#ff9e64]Not found (install Node.js)[/]"
            c = st["counts"]
            return (
                f"[b #e6b450]Target:[/] `cat-cli`  ·  [b]npx:[/] {npx_s}  ·  "
                f"[b]Active:[/] [#e6b450]{st.get('active_skills_count', st['total_indexed_skills'])}/{st['total_indexed_skills']}[/]  ·  "
                f"[b]Conflicts:[/] {st['conflicts_count']}\n"
                f"[b].agents:[/] {c.get('project_agents', 0)}  ·  "
                f"[b]~/.config/agents:[/] {c.get('global_config_agents', 0)}  ·  "
                f"[b]~/.agents:[/] {c.get('global_agents', 0)}  ·  "
                f"[b].cat:[/] {c.get('project_cat', 0)}  ·  "
                f"[b]~/.cat:[/] {c.get('global_cat', 0)}"
            )

        def compose(self):
            with Vertical(id="vs-box"):
                yield Static("▲  Vercel Skills CLI × CAT Extensions", id="vs-title")
                yield Static(self._render_status(), id="vs-status", markup=True)
                yield Input(
                    placeholder="owner/repo or owner/repo@skill (e.g. vercel-labs/agent-skills)",
                    id="vs-input",
                )
                with Horizontal(id="vs-scope-row"):
                    yield Button("Project (.agents/skills)", id="vs-scope-project", variant="primary")
                    yield Button("Global (~/.agents/skills)", id="vs-scope-global")
                yield Static(
                    "Installs via `npx skills add <pkg> --agent cat-cli` (shell=False). "
                    "In public `npx skills`, picking Universal (.agents/skills) auto-appears here too.",
                    id="vs-msg",
                )
                with Horizontal(id="vs-actions"):
                    yield Button("Refresh Discovery", id="vs-refresh")
                    yield Button("Install Skill", id="vs-install", variant="primary")
                    yield Button("Close", id="vs-close")

        def on_button_pressed(self, event):
            bid = event.button.id or ""
            msg = self.query_one("#vs-msg", Static)
            if bid == "vs-close":
                self.dismiss(None)
                return
            if bid == "vs-scope-project":
                self._scope = "project"
                self.query_one("#vs-scope-project", Button).variant = "primary"
                self.query_one("#vs-scope-global", Button).variant = "default"
                return
            if bid == "vs-scope-global":
                self._scope = "global"
                self.query_one("#vs-scope-global", Button).variant = "primary"
                self.query_one("#vs-scope-project", Button).variant = "default"
                return
            if bid == "vs-refresh":
                try:
                    from ..skills.registry import get_skill_registry
                    cnt = get_skill_registry().refresh()
                    self.query_one("#vs-status", Static).update(self._render_status())
                    msg.update(f"✓ Refreshed ({cnt} skills indexed).")
                except Exception as exc:
                    msg.update(f"Refresh error: {exc}")
                return
            if bid == "vs-install":
                spec = self.query_one("#vs-input", Input).value.strip()
                if not ext_mgr or not hasattr(ext_mgr, "install_vercel_skill"):
                    msg.update("Vercel Skills installer unavailable.")
                    return
                ok, out = ext_mgr.install_vercel_skill(spec, scope=self._scope)
                self.query_one("#vs-status", Static).update(self._render_status())
                msg.update(f"{'✓' if ok else '⚠'} {out}")
                if ok:
                    self.dismiss(("installed", spec, spec))

        def on_key(self, event):
            if event.key == "escape":
                self.dismiss(None)

    class _InstallGitHubModal(Screen):
        """Modal dialog to inspect and install Skills and Extensions from GitHub or Catalogue."""
        CSS = """
        _InstallGitHubModal { align: center middle; background: rgba(0, 0, 0, 0.7); }
        #gh-box {
            width: 76; max-width: 96%; height: auto; max-height: 90%;
            background: $surface; border: tall $border; padding: 0;
            layout: vertical; overflow: hidden;
        }
        #gh-titlebar { height: 3; min-height: 3; max-height: 3; padding: 0 1; border-bottom: solid $border; layout: horizontal; align-vertical: middle; background: $surface-dark; overflow: hidden; }
        #gh-title { width: 1fr; text-style: bold; color: $text; }
        Button.cct-modal-close-btn, Button.cct-modal-close-btn:ansi.-style-default, Button.cct-modal-close-btn:ansi.-style-flat {
            width: 4; min-width: 4; max-width: 4; height: 1; min-height: 1; max-height: 1;
            padding: 0; margin: 0; border: none; offset: 0 0;
        }
        #gh-body { height: 1fr; overflow-y: auto; padding: 1 2; layout: vertical; }
        .gh-label { width: 100%; height: 1; color: $text-muted; margin-top: 1; }
        .gh-label:first-child { margin-top: 0; }
        #input-gh-url { width: 100%; height: 3; border: tall $border; background: $surface; margin-bottom: 1; }
        #input-gh-url:focus { border: tall $accent; }
        #gh-cat-row { height: auto; layout: horizontal; margin-bottom: 1; }
        .gh-cat-btn { margin-right: 1; height: 3; min-width: 15; padding: 0 1; }
        #gh-preview { width: 100%; height: auto; min-height: 4; border: tall $border; background: $surface-darken-2; padding: 1; margin-top: 1; color: $text; }
        #gh-error { width: 100%; height: 1; color: $error; display: none; margin-top: 1; }
        #gh-error.show { display: block; }
        #gh-actions { height: 4; min-height: 4; padding: 0 2; border-top: solid $border; background: $surface; layout: horizontal; align: right middle; }
        #gh-actions Button { margin-left: 1; min-width: 14; height: 3; }
        """

        def __init__(self):
            super().__init__()
            self._inspected = None

        def compose(self):
            with Vertical(id="gh-box"):
                with Horizontal(id="gh-titlebar"):
                    yield Static("↓  Install from GitHub / Catalogue", id="gh-title")
                    yield Button("✕", id="gh-close", classes="cct-modal-close-btn")
                with Vertical(id="gh-body"):
                    yield Static("GitHub Repository URL or Slug *", classes="gh-label")
                    yield Input(placeholder="e.g. owner/repo or https://github.com/owner/repo", id="input-gh-url")
                    yield Static("Or select from Curated Catalogue:", classes="gh-label")
                    with Horizontal(id="gh-cat-row"):
                        yield Button("🐙 GitHub Skill", id="pick-gh-skill", classes="gh-cat-btn")
                        yield Button("🌿 Git Flow", id="pick-git-flow", classes="gh-cat-btn")
                        yield Button("📚 arXiv Assistant", id="pick-arxiv", classes="gh-cat-btn")
                    yield Static("Inspection Summary: Enter repository URL and click 'Inspect Repository'", id="gh-preview")
                    yield Static("", id="gh-error")
                with Horizontal(id="gh-actions"):
                    yield Button("Cancel", id="gh-cancel")
                    yield Button("Inspect", id="gh-inspect-btn")
                    yield Button("Install Component", id="gh-submit", variant="primary", disabled=True)

        def on_button_pressed(self, event):
            bid = event.button.id or ""
            inp = self.query_one("#input-gh-url", Input)
            err = self.query_one("#gh-error", Static)

            if bid in ("gh-close", "gh-cancel"):
                self.dismiss(None)
                return

            if bid == "pick-gh-skill":
                inp.value = "github-issue-investigator"
                self._do_inspect("github-issue-investigator")
                return

            if bid == "pick-git-flow":
                inp.value = "git-workflow-pro"
                self._do_inspect("git-workflow-pro")
                return

            if bid == "pick-arxiv":
                inp.value = "arxiv-researcher"
                self._do_inspect("arxiv-researcher")
                return

            if bid == "gh-inspect-btn":
                url = inp.value.strip()
                if not url:
                    err.update("Please enter a GitHub repository URL or slug.")
                    err.add_class("show")
                    return
                self._do_inspect(url)
                return

            if bid == "gh-submit":
                if not self._inspected:
                    return
                if ext_mgr:
                    ok, msg = ext_mgr.install_from_github(inp.value.strip())
                    if ok:
                        self.dismiss(("installed", self._inspected.id, self._inspected.name))
                    else:
                        err.update(msg)
                        err.add_class("show")

        def _do_inspect(self, target: str):
            prev = self.query_one("#gh-preview", Static)
            err = self.query_one("#gh-error", Static)
            err.remove_class("show")
            submit_btn = self.query_one("#gh-submit", Button)

            if not extension_installer:
                err.update("Installer engine unavailable.")
                err.add_class("show")
                return

            prev.update(f"Inspecting '{target}'...")
            insp = extension_installer.inspect_repository(target)
            if not insp.valid:
                err.update(insp.error or "Failed to inspect repository.")
                err.add_class("show")
                submit_btn.disabled = True
                self._inspected = None
                return

            self._inspected = insp
            summary = (
                f"✓ Valid CAT {insp.component_type.upper()}: '{insp.name}' (v{insp.version})\n"
                f"  Author: {insp.publisher}  ·  Category: {insp.category}\n"
                f"  Permissions: {', '.join(insp.permissions) if insp.permissions else 'None (sandboxed)'}\n"
                f"  Compatibility: {insp.compatibility_notes}"
            )
            prev.update(summary)
            submit_btn.disabled = False

        def on_key(self, event):
            if event.key == "escape":
                self.dismiss(None)

    class _CreateExtensionModal(Screen):
        """Modal dialog to create or drag-and-drop import a custom extension / skill (.zip / .md)."""
        CSS = """
        _CreateExtensionModal { align: center middle; background: rgba(0, 0, 0, 0.72); }
        #create-ext-box {
            width: 78; max-width: 96%; height: 90%; max-height: 34;
            background: $surface;
            border: tall $border;
            padding: 0;
            layout: vertical; overflow: hidden;
        }
        #create-ext-titlebar { height: 3; min-height: 3; max-height: 3; padding: 0 1; border-bottom: solid $border; layout: horizontal; align-vertical: middle; background: $panel; overflow: hidden; }
        #create-ext-title { width: 1fr; text-style: bold; color: $accent; }
        Button.cct-modal-close-btn, Button.cct-modal-close-btn:ansi.-style-default, Button.cct-modal-close-btn:ansi.-style-flat {
            width: 4; min-width: 4; max-width: 4; height: 1; min-height: 1; max-height: 1;
            padding: 0; margin: 0; border: none; offset: 0 0;
        }
        #create-ext-scroll { height: 1fr; max-height: 100%; padding: 0 2; overflow-y: auto; }
        #create-dropzone {
            width: 100%; height: auto;
            background: $panel;
            border: dashed $accent;
            padding: 0 1;
            margin: 1 0 0 0;
            layout: vertical;
        }
        #create-dropzone:hover { background: $boost; border: dashed #ffffff; }
        #create-dropzone-title { width: 100%; height: 1; color: $accent; text-style: bold; }
        #create-dropzone-sub { width: 100%; height: 1; color: $text-muted; margin-bottom: 0; }
        #create-dropzone-row { width: 100%; height: 3; layout: horizontal; align-vertical: middle; margin-top: 0; }
        #input-ext-drop-path { width: 1fr; height: 3; margin-right: 1; }
        #btn-ext-inspect-drop, #btn-ext-browse-drop, #btn-ext-clear-drop {
            width: auto; min-width: 7; height: 3; margin-left: 0; margin-right: 1; padding: 0 1;
        }
        #btn-ext-clear-drop { margin-right: 0; }
        #create-drop-preview {
            width: 100%; height: auto; padding: 0 1; margin-top: 0;
            color: $success; background: $surface; border-left: solid $success;
            display: none;
        }
        #create-drop-preview.show { display: block; }
        .create-field-label { width: 100%; height: 1; color: $text-muted; margin-top: 0; padding: 0; }
        #create-ext-scroll Input { width: 100%; height: 3; border: tall $border; background: $surface; margin: 0; }
        #create-ext-scroll Input:focus { border: tall $accent; }
        .create-ext-row { height: auto; layout: horizontal; margin: 0; }
        .create-ext-row > Vertical { width: 1fr; height: auto; margin-right: 1; }
        .create-ext-row > Vertical:last-child { margin-right: 0; }
        #create-install-row { width: 100%; height: 3; layout: horizontal; align-vertical: middle; margin-top: 0; padding: 0 1; background: $panel; }
        #create-install-label { width: 1fr; height: 1; color: $text; text-style: bold; }
        #create-ext-error { width: 100%; height: auto; color: $error; display: none; margin-top: 0; }
        #create-ext-error.show { display: block; }
        #create-ext-actions { height: 4; min-height: 4; max-height: 4; padding: 0 2; border-top: solid $border; background: $surface; layout: horizontal; align: right middle; }
        #create-ext-actions Button { margin-left: 1; min-width: 12; height: 3; }
        """

        _open_file_dialog_fn = None

        def __init__(self):
            super().__init__()
            self._imported_pkg = None
            self._picker_active = False

        def compose(self):
            with Vertical(id="create-ext-box"):
                with Horizontal(id="create-ext-titlebar"):
                    yield Static("⚡  Create Custom Extension / Import Skill", id="create-ext-title")
                    yield Button("✕", id="create-close", classes="cct-modal-close-btn")
                with VerticalScroll(id="create-ext-scroll"):
                    with Vertical(id="create-dropzone"):
                        yield Static("📦 Drag & Drop Skill / .zip / Markdown (.md)", id="create-dropzone-title")
                        yield Static("Click anywhere in this box to choose files, or drop/paste path below", id="create-dropzone-sub")
                        with Horizontal(id="create-dropzone-row"):
                            yield Input(placeholder="Click box to browse or drop SKILL.md / .zip / folder...", id="input-ext-drop-path")
                            yield Button("Load", id="btn-ext-inspect-drop", classes="cct-btn-sm")
                            yield Button("Browse", id="btn-ext-browse-drop", classes="cct-btn-sm")
                            yield Button("Clear", id="btn-ext-clear-drop", classes="cct-btn-sm")
                        yield Static("", id="create-drop-preview", markup=False)

                    yield Static("Extension / Skill Name *", classes="create-field-label")
                    yield Input(placeholder="e.g. Code Formatter Pro", id="input-ext-name")
                    with Horizontal(classes="create-ext-row"):
                        with Vertical():
                            yield Static("Extension ID (slug) *", classes="create-field-label")
                            yield Input(placeholder="e.g. code_formatter", id="input-ext-id")
                        with Vertical():
                            yield Static("Icon (emoji/symbol)", classes="create-field-label")
                            yield Input(value="⚡", placeholder="⚡", id="input-ext-icon")
                    yield Static("Description", classes="create-field-label")
                    yield Input(placeholder="e.g. Formats code or teaches Kitties custom workflows", id="input-ext-desc")
                    with Horizontal(classes="create-ext-row"):
                        with Vertical():
                            yield Static("Category", classes="create-field-label")
                            yield Input(value="Productivity", placeholder="Category", id="input-ext-cat")
                        with Vertical():
                            yield Static("Type (extension / skill)", classes="create-field-label")
                            yield Input(value="extension", placeholder="extension or skill", id="input-ext-type")
                    with Horizontal(id="create-install-row"):
                        yield Static("Install & enable in Extensions immediately", id="create-install-label")
                        if Switch:
                            yield Switch(value=True, id="sw-create-autoinstall")
                    yield Static("", id="create-ext-error")
                with Horizontal(id="create-ext-actions"):
                    yield Button("Cancel", id="create-cancel")
                    yield Button("Create & Add", id="create-submit", variant="primary")

        def on_input_changed(self, event):
            if getattr(event.input, "id", "") == "input-ext-drop-path":
                raw = (event.value or "").strip()
                if raw and (raw.endswith((".md", ".markdown", ".zip")) or raw.endswith(('"', "'")) or os.path.exists(raw.strip('"\''))):
                    self._inspect_dropped_path(raw)

        def on_input_submitted(self, event):
            if getattr(event.input, "id", "") == "input-ext-drop-path":
                self._inspect_dropped_path(event.value or "")

        def _clear_drop(self):
            self._imported_pkg = None
            try:
                self.query_one("#input-ext-drop-path", Input).value = ""
                prev = self.query_one("#create-drop-preview", Static)
                prev.update("")
                prev.remove_class("show")
                err = self.query_one("#create-ext-error", Static)
                err.update("")
                err.remove_class("show")
            except Exception:
                pass

        def _pick_file_os(self) -> str:
            """Open native OS file picker (Windows File Explorer / macOS Finder / Linux)."""
            fn = getattr(self, "_open_file_dialog_fn", None) or getattr(type(self), "_open_file_dialog_fn", None)
            if callable(fn):
                return fn() or ""
            if "PYTEST_CURRENT_TEST" in os.environ:
                return ""
            import sys as _sys
            try:
                import tkinter as tk
                from tkinter import filedialog
                root = tk.Tk()
                root.withdraw()
                try:
                    root.attributes("-topmost", True)
                except Exception:
                    pass
                picked = filedialog.askopenfilename(
                    title="Select Skill (.md), Extension (.zip), or Manifest",
                    filetypes=[
                        ("Skill & Extension Packages", "*.md *.markdown *.zip *.json"),
                        ("All files", "*.*"),
                    ],
                )
                root.destroy()
                return picked or ""
            except Exception:
                # Cross-platform fallback for macOS Finder / Linux Zenity if tkinter unavailable
                import subprocess
                if _sys.platform == "darwin":
                    proc = subprocess.run(
                        ["osascript", "-e", 'POSIX path of (choose file with prompt "Select Skill (.md) or Extension (.zip)")'],
                        capture_output=True, text=True, timeout=60,
                    )
                    if proc.returncode == 0:
                        return proc.stdout.strip()
                elif _sys.platform.startswith("linux"):
                    proc = subprocess.run(
                        ["zenity", "--file-selection", "--title=Select Skill or Extension"],
                        capture_output=True, text=True, timeout=60,
                    )
                    if proc.returncode == 0:
                        return proc.stdout.strip()
                raise

        def _apply_picked_file(self, picked: str):
            self._picker_active = False
            if picked:
                try:
                    self.query_one("#input-ext-drop-path", Input).value = picked
                    self._inspect_dropped_path(picked)
                except Exception:
                    pass

        def _on_picker_error(self, msg: str):
            self._picker_active = False
            try:
                err = self.query_one("#create-ext-error", Static)
                err.update(f"File picker unavailable ({msg}) — paste or drag file path directly into the box.")
                err.add_class("show")
            except Exception:
                pass

        def _browse_local_file(self):
            if self._picker_active:
                return
            fn = getattr(self, "_open_file_dialog_fn", None) or getattr(type(self), "_open_file_dialog_fn", None)
            if callable(fn):
                try:
                    picked = fn() or ""
                    self._apply_picked_file(picked)
                except Exception as e:
                    self._on_picker_error(str(e))
                return
            if "PYTEST_CURRENT_TEST" in os.environ:
                return
            self._picker_active = True
            import threading
            def _worker():
                try:
                    picked = self._pick_file_os()
                    self.app.call_from_thread(self._apply_picked_file, picked)
                except Exception as e:
                    self.app.call_from_thread(self._on_picker_error, str(e))
            threading.Thread(target=_worker, daemon=True).start()

        def on_click(self, event):
            widget = getattr(event, "widget", None)
            if widget is None:
                return
            wid = getattr(widget, "id", "") or ""
            # Ignore dedicated action buttons and explicit Clear/Load inside the dropzone
            if wid in ("btn-ext-inspect-drop", "btn-ext-clear-drop", "create-close", "create-cancel", "create-submit"):
                return
            # Clicking anywhere inside the Drag & Drop section opens Finder/File Explorer;
            # clicking the text Input opens it when empty (or focuses if already populated so path edits work)
            if wid in ("create-dropzone", "create-dropzone-title", "create-dropzone-sub", "create-dropzone-row", "create-drop-preview", "btn-ext-browse-drop"):
                self._browse_local_file()
            elif wid == "input-ext-drop-path":
                if not (getattr(widget, "value", "") or "").strip():
                    self._browse_local_file()

        def _inspect_dropped_path(self, raw_path: str):
            err = self.query_one("#create-ext-error", Static)
            prev = self.query_one("#create-drop-preview", Static)
            err.remove_class("show")
            if not ext_mgr or not hasattr(ext_mgr, "inspect_local_skill_package"):
                return
            info = ext_mgr.inspect_local_skill_package(source_path=raw_path)
            if not info.get("valid"):
                self._imported_pkg = None
                prev.remove_class("show")
                err.update(info.get("error", "Unsupported skill package."))
                err.add_class("show")
                return
            self._imported_pkg = info
            self.query_one("#input-ext-name", Input).value = info.get("name", "")
            self.query_one("#input-ext-id", Input).value = info.get("id", "")
            self.query_one("#input-ext-icon", Input).value = info.get("icon", "🧠")
            self.query_one("#input-ext-desc", Input).value = info.get("description", "")
            self.query_one("#input-ext-cat", Input).value = info.get("category", "Imported Skills")
            self.query_one("#input-ext-type", Input).value = info.get("type", "skill")
            fmt = str(info.get("format", "package")).upper()
            prev.update(
                f"✓ Ready [{fmt}] {info.get('type', 'skill').upper()}: {info.get('name')} "
                f"({info.get('file_count', 1)} file(s))"
            )
            prev.add_class("show")

        def on_button_pressed(self, event):
            bid = event.button.id or ""
            if bid in ("create-close", "create-cancel"):
                self.dismiss(None)
                return
            if bid == "btn-ext-inspect-drop":
                raw = self.query_one("#input-ext-drop-path", Input).value
                self._inspect_dropped_path(raw)
                return
            if bid == "btn-ext-browse-drop":
                self._browse_local_file()
                return
            if bid == "btn-ext-clear-drop":
                self._clear_drop()
                return
            if bid == "create-submit":
                name = self.query_one("#input-ext-name", Input).value.strip()
                raw_id = self.query_one("#input-ext-id", Input).value.strip()
                desc = self.query_one("#input-ext-desc", Input).value.strip()
                icon = self.query_one("#input-ext-icon", Input).value.strip() or "⚡"
                cat = self.query_one("#input-ext-cat", Input).value.strip() or "Productivity"
                ctype = (self.query_one("#input-ext-type", Input).value.strip().lower() or "extension")
                drop_path = self.query_one("#input-ext-drop-path", Input).value.strip()
                auto_inst = True
                try:
                    if Switch:
                        auto_inst = bool(self.query_one("#sw-create-autoinstall", Switch).value)
                except Exception:
                    pass
                err = self.query_one("#create-ext-error", Static)

                if not name and not drop_path:
                    err.update("Please drop a skill/zip/markdown file or enter an extension name.")
                    err.add_class("show")
                    return
                import re
                ext_id = raw_id.lower().replace("-", "_").replace(" ", "_") if raw_id else name.lower().replace("-", "_").replace(" ", "_")
                ext_id = re.sub(r"[^a-z0-9_]", "", ext_id)
                if not ext_id and not self._imported_pkg:
                    err.update("Please enter a valid extension ID.")
                    err.add_class("show")
                    return

                if ext_mgr:
                    if self._imported_pkg and drop_path:
                        ok, res, _ = ext_mgr.import_custom_extension_package(
                            source_path=drop_path,
                            auto_install=auto_inst,
                            auto_enable=auto_inst,
                            override_meta={
                                "id": ext_id or self._imported_pkg["id"],
                                "name": name or self._imported_pkg["name"],
                                "description": desc,
                                "icon": icon,
                                "category": cat,
                                "type": ctype or "skill",
                            },
                        )
                        final_id = ext_id or self._imported_pkg["id"]
                        final_name = name or self._imported_pkg["name"]
                    else:
                        ok, res = ext_mgr.create_extension(
                            extension_id=ext_id,
                            name=name,
                            description=desc,
                            icon=icon,
                            publisher="You (Custom)",
                            category=cat,
                            version="1.0.0",
                            component_type=ctype,
                            auto_install=auto_inst,
                            auto_enable=auto_inst,
                        )
                        final_id = ext_id
                        final_name = name
                    if ok:
                        self.dismiss(("created", final_id, final_name))
                    else:
                        err_msg = res if isinstance(res, str) else (res or {}).get("message", "Failed to create extension.")
                        err.update(err_msg)
                        err.add_class("show")
                else:
                    self.dismiss(None)

        def on_key(self, event):
            if event.key == "escape":
                self.dismiss(None)

    class ExtensionsPanel(Screen):
        """Redesigned Extensions & Component Manager with 4 categories, sub-filters, and tall bevels."""

        CSS = """
        ExtensionsPanel { align: center middle; background: rgba(0, 0, 0, 0.72); }
        #ext-box {
            width: 94; max-width: 96%; height: 86%; max-height: 90%; min-height: 14;
            background: $surface;
            border: tall;
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $surface-shadow;
            border-right: tall $surface-shadow;
            padding: 0;
            layout: vertical;
            overflow: hidden;
        }
        #ext-titlebar {
            height: 3; min-height: 3; max-height: 3;
            padding: 0 1;
            border-bottom: solid $border;
            layout: horizontal;
            align-vertical: middle;
            background: $surface-dark;
        }
        #ext-title { width: 1fr; text-style: bold; color: $accent; align-vertical: middle; }

        /* Top Category Navigation Tabs — 1fr fluid non-wrapping */
        #ext-tabs-bar {
            height: 3; min-height: 3; max-height: 3;
            width: 100%;
            padding: 0 1;
            border-bottom: solid $border;
            layout: horizontal;
            align: center middle;
            background: $surface-dark;
            overflow: hidden;
        }
        .ext-tab,
        Button.ext-tab,
        Button.ext-tab:focus,
        Button.ext-tab:hover,
        Button.ext-tab.-active {
            height: 3; min-height: 3; max-height: 3;
            width: 1fr;
            min-width: 4;
            padding: 0 1;
            margin: 0;
            border: none;
            border-bottom: tall transparent;
            offset: 0 0;
            background: transparent;
            color: $text-muted;
            text-style: bold;
            text-align: center;
            content-align: center middle;
        }
        .ext-tab:hover,
        Button.ext-tab:hover {
            color: $text;
            background: $surface-alt;
        }
        .ext-tab.active,
        Button.ext-tab.active,
        Button.ext-tab.active:hover,
        Button.ext-tab.active:focus,
        Button.ext-tab.active.-active {
            color: $accent;
            background: $surface;
            border: none;
            border-bottom: tall $accent;
            text-style: bold;
        }

        /* Search Row */
        #ext-search-row {
            height: 3; min-height: 3; max-height: 3;
            padding: 0 1;
            margin-top: 1;
            layout: horizontal;
        }
        #ext-search-input {
            width: 1fr; height: 3; min-height: 3; max-height: 3;
            border: tall;
            border-top: tall $surface-shadow;
            border-left: tall $surface-shadow;
            border-bottom: tall $surface-highlight;
            border-right: tall $surface-highlight;
            background: $surface-alt;
            color: $text;
        }
        #ext-search-input:focus {
            border: tall;
            border-top: tall $accent-dark;
            border-left: tall $accent-dark;
            border-bottom: tall $accent-highlight;
            border-right: tall $accent-highlight;
        }

        /* Sub-filter Chips Bar — fluid 4 chips */
        #ext-subfilters-bar {
            height: 3; min-height: 3; max-height: 3;
            width: 100%;
            padding: 0 1;
            margin: 1 0;
            layout: horizontal;
            align: center middle;
            overflow: hidden;
        }
        .ext-subfilter {
            height: 3; min-height: 3; max-height: 3;
            width: 1fr;
            min-width: 6;
            padding: 0 1;
            margin-right: 1;
            border: tall;
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $surface-shadow;
            border-right: tall $surface-shadow;
            background: $surface-dark;
            color: $text-faint;
            text-style: bold;
            content-align: center middle;
            text-align: center;
        }
        .ext-subfilter:last-child {
            margin-right: 0;
        }
        .ext-subfilter:hover {
            border-top: tall #ffffff;
            color: $text;
            background: $surface-alt;
        }
        .ext-subfilter.active {
            border: tall $accent;
            background: $surface-active;
            color: $accent;
            text-style: bold;
        }

        #ext-skills-status { color: #e6b450; background: $surface-dark; height: 1; padding: 0 2; }
        #ext-error { color: $error; background: $surface; height: 1; padding: 0 2; display: none; }
        #ext-error.show { display: block; }

        /* Card Scroll Container */
        #ext-list {
            height: 1fr; min-height: 4;
            overflow-y: scroll; scrollbar-gutter: stable; scrollbar-size: 1 1;
            margin: 0 1; padding: 0;
        }
        .ext-card {
            height: auto; min-height: 7; max-height: 8; padding: 1 2;
            border: tall;
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $surface-shadow;
            border-right: tall $surface-shadow;
            background: $surface-alt;
            margin: 0 0 1 0;
            layout: horizontal;
            align-vertical: middle;
            overflow: hidden;
            transition: none;
        }
        .ext-card:hover {
            border-top: tall #ffffff;
            border-left: tall $surface-highlight;
            border-bottom: tall $surface-shadow;
            border-right: tall $surface-shadow;
            background: $surface-active;
        }
        .ext-card.ext-busy { background: $surface-active; border: round $accent; }

        /* Icon Container */
        .ext-card-icon {
            width: 6; min-width: 6; height: 5; text-align: center; text-style: bold;
            content-align: center middle; align: center middle; background: $surface-dark;
            border: tall;
            border-top: tall $surface-shadow;
            border-left: tall $surface-shadow;
            border-bottom: tall $surface-highlight;
            border-right: tall $surface-highlight;
            color: $accent;
            margin-right: 2; padding: 0;
        }
        .ext-icon { width: 100%; height: 100%; text-align: center; content-align: center middle; }
        .ext-loading { width: 6; height: 3; color: $accent; content-align: center middle; }

        /* Card Info */
        .ext-card-info { width: 1fr; height: auto; min-width: 20; }
        .ext-title-row { width: 100%; height: 1; color: $text; }
        .ext-desc { width: 100%; height: auto; color: $text-muted; max-height: 2; overflow: hidden; margin-top: 0; }
        .ext-meta { width: 100%; height: 1; color: $text-faint; margin-top: 0; }

        /* Actions Container — strictly non-clipping with tall bevels */
        .ext-card-actions {
            width: auto; min-width: 14; height: 3; min-height: 3; max-height: 3;
            layout: horizontal; align: right middle; margin-left: 1;
        }
        .ext-card-actions Button {
            min-width: 12; height: 3; min-height: 3; max-height: 3; padding: 0 1; margin-left: 1;
            border: tall;
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $surface-shadow;
            border-right: tall $surface-shadow;
            background: $surface;
            color: $accent;
            text-style: bold;
        }
        .ext-card-actions Button:hover {
            border-top: tall #ffffff;
            background: $surface-active;
            color: #ffffff;
        }
        .ext-card-actions Button.-active, .ext-card-actions Button:focus {
            border-top: tall $surface-shadow;
            border-left: tall $surface-shadow;
            border-bottom: tall $surface-highlight;
            border-right: tall $surface-highlight;
            background: $surface-dark;
        }
        .ext-card-actions Button:first-child { margin-left: 0; }
        .ext-card-actions Button:disabled { opacity: 0.7; }

        /* Bottom Action Bar — docked strictly at bottom so it is NEVER clipped */
        #ext-actions {
            dock: bottom;
            height: 4; min-height: 4; max-height: 4; padding: 0 1; margin: 0;
            border-top: solid $border;
            background: $surface;
            layout: horizontal;
            align: center middle;
            overflow: hidden;
        }
        #ext-actions-left { width: 1fr; height: 3; layout: horizontal; align: left middle; }
        #ext-actions-left Button, #ext-actions Button {
            margin-right: 1; min-width: 10; height: 3; min-height: 3; max-height: 3; padding: 0 1;
            border: tall;
            border-top: tall $surface-highlight;
            border-left: tall $surface-highlight;
            border-bottom: tall $surface-shadow;
            border-right: tall $surface-shadow;
            background: $surface-alt;
            color: $text;
            text-style: bold;
        }
        #ext-actions-left Button:hover, #ext-actions Button:hover {
            border-top: tall #ffffff;
            background: $surface-active;
            color: #ffffff;
        }
        #ext-actions #ext-close2 {
            border: tall;
            border-top: tall #ffa0a0;
            border-left: tall #f38ba8;
            border-bottom: tall #7a2d3b;
            border-right: tall #7a2d3b;
            background: #4a1e27;
            color: #ff99a8;
            text-style: bold;
            min-width: 10;
            height: 3; min-height: 3; max-height: 3;
            content-align: center middle;
        }
        #ext-actions #ext-close2:hover {
            border-top: tall #ffffff;
            border-left: tall #ffc2c2;
            border-bottom: tall #9c3b4d;
            border-right: tall #9c3b4d;
            background: #6b2434;
            color: #ffffff;
        }

        /* Portrait Mode and Responsive Scaling */
        ExtensionsPanel.is-portrait #ext-box,
        ExtensionsPanel.is-floating #ext-box,
        .is-portrait #ext-box,
        .is-floating #ext-box {
            width: 96%; max-width: 98%; height: 92%; max-height: 94%; padding: 0;
        }
        ExtensionsPanel.is-portrait .ext-tab,
        .is-portrait .ext-tab {
            min-width: 4; padding: 0;
        }
        ExtensionsPanel.is-portrait .ext-subfilter,
        .is-portrait .ext-subfilter {
            min-width: 4; padding: 0;
        }
        ExtensionsPanel.is-portrait .ext-card,
        .is-portrait .ext-card {
            layout: vertical;
            height: auto;
            min-height: 9;
            padding: 1;
            align-vertical: top;
        }
        ExtensionsPanel.is-portrait .ext-card-icon,
        .is-portrait .ext-card-icon {
            display: none;
        }
        ExtensionsPanel.is-portrait .ext-card-info,
        .is-portrait .ext-card-info {
            width: 100%;
        }
        ExtensionsPanel.is-portrait .ext-card-actions,
        .is-portrait .ext-card-actions {
            width: 100%;
            layout: horizontal;
            align: center middle;
            margin-top: 1;
            margin-left: 0;
        }
        ExtensionsPanel.is-portrait .ext-card-actions Button,
        .is-portrait .ext-card-actions Button {
            width: 1fr;
            min-width: 8;
            height: 3; min-height: 3;
            margin: 0 1;
        }
        ExtensionsPanel.is-portrait #ext-actions,
        ExtensionsPanel.is-floating #ext-actions,
        .is-portrait #ext-actions,
        .is-floating #ext-actions {
            dock: bottom;
            width: 100%;
            height: 4;
            min-height: 3;
            max-height: 4;
            padding: 0 1;
            layout: horizontal;
            align: center middle;
        }
        ExtensionsPanel.is-portrait #ext-actions-left,
        ExtensionsPanel.is-floating #ext-actions-left,
        .is-portrait #ext-actions-left,
        .is-floating #ext-actions-left {
            width: 1fr;
            height: 3;
            layout: horizontal;
            align: left middle;
        }
        ExtensionsPanel.is-portrait #ext-actions-left Button,
        ExtensionsPanel.is-floating #ext-actions-left Button,
        .is-portrait #ext-actions-left Button,
        .is-floating #ext-actions-left Button {
            width: 1fr;
            min-width: 4;
            height: 3; min-height: 3;
            margin: 0 1 0 0;
            padding: 0;
            content-align: center middle;
            text-align: center;
        }
        ExtensionsPanel.is-portrait #ext-actions #ext-close2,
        ExtensionsPanel.is-floating #ext-actions #ext-close2,
        .is-portrait #ext-actions #ext-close2,
        .is-floating #ext-actions #ext-close2 {
            width: auto;
            min-width: 8;
            height: 3; min-height: 3;
            margin-left: 1;
            padding: 0 1;
            content-align: center middle;
            text-align: center;
        }
        """

        BINDINGS = [
            Binding("escape", "cancel", "Cancel"),
            Binding("pageup", "scroll_page_up", "Page Up", show=False),
            Binding("pagedown", "scroll_page_down", "Page Down", show=False),
            Binding("up", "scroll_up", "Scroll Up", show=False),
            Binding("down", "scroll_down", "Scroll Down", show=False),
        ]

        def __init__(self, initial_tab=None):
            super().__init__()
            self._busy: dict = {}
            self._spinner_index: int = 0
            self._search_query: str = ""
            if initial_tab:
                self._active_tab = initial_tab
            else:
                # Land on Installed automatically when custom/user-installed skills exist
                # so skills added via CAT AI are immediately visible.
                has_custom_installed = False
                try:
                    if ext_mgr:
                        reg = ext_mgr._load_registry()
                        has_custom_installed = any(
                            isinstance(v, dict)
                            and v.get("installed")
                            and (v.get("source_scope") in ("global_cat", "project_cat", "personal") or str(v.get("type", "")).lower() == "skill")
                            and k not in ext_mgr.BUILTIN_EXTENSIONS
                            for k, v in reg.items()
                        )
                except Exception:
                    pass
                self._active_tab = "installed" if has_custom_installed else "builtin"
            self._active_subfilter: str = "all"
            self._visible_limit: int = 20
            self._spin_timer = None

        def compose(self):
            all_list = ext_mgr.list_extensions() if ext_mgr else []
            installed_cnt = len([e for e in all_list if e.get("installed")])
            mcp_cnt = len([e for e in all_list if e.get("kind") == "mcp" or "mcp" in str(e.get("category", "")).lower()])
            builtin_cnt = len([
                e for e in all_list
                if e.get("kind") == "builtin" or e.get("install_source") == "builtin"
                or any(p in str(e.get("publisher", "")).lower() for p in ("kazi", "morluto", "tt-a1i", "remotion", "microsoft", "nilbuild", "anthropic", "vercel", "cat", "obra", "mattpocock", "nextlevelbuilder", "cloudflare", "addyosmani", "pbakaus", "blader"))
            ])

            with Vertical(id="ext-box"):
                # Titlebar (top cross button removed as requested; only bottom Close button)
                with Horizontal(id="ext-titlebar"):
                    yield Static("▣  Extensions & Component Manager", id="ext-title")

                # Top-level Tabs (4 categories, fluid non-overlapping with dynamic badge counts)
                with Horizontal(id="ext-tabs-bar"):
                    yield Button(f"⭐ Built-in ({builtin_cnt})", id="tab-builtin", classes="ext-tab active" if self._active_tab == "builtin" else "ext-tab")
                    yield Button(f"📦 Installed ({installed_cnt})", id="tab-installed", classes="ext-tab active" if self._active_tab == "installed" else "ext-tab")
                    yield Button(f"🔌 MCP Servers ({mcp_cnt})", id="tab-mcp", classes="ext-tab active" if self._active_tab == "mcp" else "ext-tab")
                    yield Button("🌐 Discover", id="tab-discover", classes="ext-tab active" if self._active_tab == "discover" else "ext-tab")

                # Search row
                with Horizontal(id="ext-search-row"):
                    yield Input(placeholder="Search extensions, skills, commands, authors...", id="ext-search-input")

                # Sub-filter chips (5 subfilters including Vercel Skills)
                with Horizontal(id="ext-subfilters-bar"):
                    yield Button("All", id="sub-all", classes="ext-subfilter active")
                    yield Button("▲ Vercel Skills", id="sub-vercel", classes="ext-subfilter")
                    yield Button("My Extensions", id="sub-my-ext", classes="ext-subfilter")
                    yield Button("Community", id="sub-community", classes="ext-subfilter")
                    yield Button("Imported Skills", id="sub-skills", classes="ext-subfilter")

                yield Static("", id="ext-skills-status", markup=True)
                yield Static("", id="ext-error")

                # List of cards (single pass + paginated mount keeps panel open instant)
                filtered = self._filtered(base_list=all_list)
                limit = 60 if self._search_query.strip() else self._visible_limit
                shown = filtered[:limit]
                remaining = len(filtered) - len(shown)
                with VerticalScroll(id="ext-list"):
                    for ext in shown:
                        yield _ExtCard(ext)
                    if remaining > 0:
                        yield Button(
                            f"Show more ({remaining} remaining)",
                            id="ext-show-more",
                            classes="cct-btn-sm",
                        )

                # Bottom actions
                with Horizontal(id="ext-actions"):
                    with Horizontal(id="ext-actions-left"):
                        yield Button("▲ Vercel Skills", id="ext-vercel-btn", classes="cct-btn-sm")
                        yield Button("↓ GitHub Install", id="ext-gh-install-btn", classes="cct-btn-sm")
                        yield Button("＋ Create Extension", id="ext-create-btn", classes="cct-btn-sm")
                    yield Button("Close", id="ext-close2", variant="primary", classes="cct-btn-sm")

        def _update_skills_status(self, syncing: bool = False):
            try:
                lbl = self.query_one("#ext-skills-status", Static)
                if not skills_engine_mod:
                    lbl.update("")
                    return
                eng = skills_engine_mod.get_skills_engine()
                skills_map = getattr(eng, "_skills", {}) or {}
                total = len(skills_map)
                active = sum(1 for m in skills_map.values() if getattr(m, "active", False))
                ext_cnt = sum(1 for m in skills_map.values() if getattr(m, "source_scope", "builtin") != "builtin")
                conf_cnt = len(getattr(eng, "_conflicts", []) or [])
                if syncing:
                    lbl.update(f"[#e6b450]⟳ Syncing skill directories…[/]  [dim]{active}/{total} active[/]")
                else:
                    conf_txt = f"  ·  [#ff9e64]{conf_cnt} conflict(s)[/]" if conf_cnt else ""
                    lbl.update(
                        f"[#e6b450]🧠 Skills:[/] {active}/{total} active  ·  "
                        f"{ext_cnt} project/global  ·  sources: .agents, ~/.config/agents, ~/.agents, .cat{conf_txt}"
                    )
            except Exception:
                pass

        def on_mount(self):
            self._update_skills_status(syncing=bool(skills_engine_mod))
            # Sync personal skills off the UI thread so modal opens instantaneously
            if skills_engine_mod:
                import threading as _th
                def _bg_sync_skills():
                    try:
                        eng = skills_engine_mod.get_skills_engine()
                        before = len(getattr(eng, "_skills", {}) or {})
                        eng.load_personal_skills()
                        after = len(getattr(eng, "_skills", {}) or {})
                        if self.is_attached:
                            if after != before:
                                self.app.call_from_thread(self._refresh)
                            else:
                                self.app.call_from_thread(self._update_skills_status, False)
                    except Exception:
                        if self.is_attached:
                            try:
                                self.app.call_from_thread(self._update_skills_status, False)
                            except Exception:
                                pass
                _th.Thread(target=_bg_sync_skills, daemon=True, name="cat-ext-skills-sync").start()
            self._check_portrait()
            try:
                self.query_one("#ext-search-input", Input).focus()
            except Exception:
                pass

        def on_screen_resume(self, event=None):
            try:
                if skills_engine_mod:
                    skills_engine_mod.get_skills_engine().load_personal_skills()
                self._refresh()
            except Exception:
                pass

        def on_resize(self, event=None):
            self._check_portrait()

        def _check_portrait(self):
            try:
                w = getattr(self.app.size, "width", 80)
                h = getattr(self.app.size, "height", 25)
                is_portrait = (w < 86) or (w < h * 1.30)
                is_floating = (h < 26) or (w < 76)
                changed = False
                if is_portrait != self.has_class("is-portrait"):
                    self.set_class(is_portrait, "is-portrait", update=False)
                    changed = True
                if is_floating != self.has_class("is-floating"):
                    self.set_class(is_floating, "is-floating", update=False)
                    changed = True
                if changed:
                    self.update_node_styles()

                # Responsive button labels to prevent overflow in narrow or portrait windows
                gh_btn = self.query_one("#ext-gh-install-btn", Button)
                create_btn = self.query_one("#ext-create-btn", Button)
                vs_btn = self.query_one("#ext-vercel-btn", Button)
                sub_vs = self.query_one("#sub-vercel", Button)
                want_gh = "↓ GitHub" if w < 76 else "↓ GitHub Install"
                want_cr = "＋ Create" if w < 76 else "＋ Create Extension"
                want_vs = "▲ Vercel" if w < 86 else "▲ Vercel Skills"
                if str(gh_btn.label) != want_gh:
                    gh_btn.label = want_gh
                if str(create_btn.label) != want_cr:
                    create_btn.label = want_cr
                if str(vs_btn.label) != want_vs:
                    vs_btn.label = want_vs
                if str(sub_vs.label) != want_vs:
                    sub_vs.label = want_vs
            except Exception:
                pass

        def on_unmount(self):
            if self._spin_timer:
                try:
                    self._spin_timer.stop()
                except Exception:
                    pass
                self._spin_timer = None

        def _filtered(self, base_list=None):
            try:
                all_exts = list(base_list) if base_list is not None else (ext_mgr.list_extensions(component_type=None) if ext_mgr else [])

                # Tab filtering
                if self._active_tab == "builtin":
                    all_exts = [
                        e for e in all_exts
                        if e.get("kind") == "builtin"
                        or e.get("install_source") == "builtin"
                        or any(p in str(e.get("publisher", "")).lower() for p in ("kazi", "morluto", "tt-a1i", "remotion", "microsoft", "nilbuild", "anthropic", "vercel", "cat", "obra", "mattpocock", "nextlevelbuilder", "cloudflare", "addyosmani", "pbakaus", "blader"))
                        or any(p in str(e.get("id", "")).lower() for p in ("skill-creator", "find-skills", "rea", "archify", "remotion", "skillopt", "page-mascot", "frontend-design", "gestures", "personalize", "superpowers", "ts-wizard", "mcp-builder", "ui-ux-pro-max", "cloudflare-security", "addy-agent-skills", "impeccable", "humanizer", "cat-", "brainstorming", "planning", "code-review", "debugging", "testing", "security-audit", "git-workflow", "documentation", "research", "browser-automation", "refactoring", "seo-optimization", "scientific-research"))
                    ]
                elif self._active_tab == "installed":
                    all_exts = [e for e in all_exts if e.get("installed")]
                elif self._active_tab == "mcp":
                    all_exts = [
                        e for e in all_exts
                        if str(e.get("type", "")).lower() in ("mcp", "mcp_component") or e.get("kind") == "mcp" or "mcp" in str(e.get("category", "")).lower()
                    ]
                # Discover tab shows all discoverable extensions

                # Sub-filter filtering
                if self._active_subfilter == "my-ext":
                    all_exts = [e for e in all_exts if e.get("kind") == "custom" or "custom" in str(e.get("category", "")).lower() or e.get("publisher") == "You (Custom)"]
                elif self._active_subfilter == "community":
                    all_exts = [e for e in all_exts if not e.get("publisher_verified") and e.get("kind") != "builtin"]
                elif self._active_subfilter == "skills":
                    all_exts = [e for e in all_exts if str(e.get("type", "")).lower() == "skill"]
                elif self._active_subfilter == "vercel":
                    all_exts = [
                        e for e in all_exts
                        if e.get("id") in ("vercel-skills", "find-skills")
                        or str(e.get("source_scope", "")) in ("project_agents", "global_config_agents", "global_agents", "project_cat", "global_cat")
                        or "vercel" in str(e.get("publisher", "")).lower()
                        or "vercel" in " ".join(str(k) for k in (e.get("keywords") or [])).lower()
                    ]
                elif self._active_subfilter == "updates":
                    all_exts = [e for e in all_exts if e.get("has_update") or e.get("update_available")]

                # Search query filtering
                query = self._search_query.strip().lower()
                if not query:
                    return all_exts

                out = []
                for ext in all_exts:
                    hay = " ".join([
                        str(ext.get("name", "")),
                        str(ext.get("display_name", "")),
                        str(ext.get("type", "")),
                        str(ext.get("publisher", "")),
                        str(ext.get("publisher_id", "")),
                        str(ext.get("github_username", "")),
                        str(ext.get("creator", "")),
                        str(ext.get("category", "")),
                        str(ext.get("description", "")),
                        " ".join(ext.get("keywords", [])),
                    ]).lower()
                    if query in hay:
                        out.append(ext)
                return out
            except Exception:
                return ext_mgr.list_extensions() if ext_mgr else []

        def _refresh(self, msg=None):
            try:
                all_list = ext_mgr.list_extensions(component_type=None) if ext_mgr else []
                lst = self.query_one("#ext-list", VerticalScroll)
                lst.remove_children()
                filtered = self._filtered(base_list=all_list)
                limit = 60 if self._search_query.strip() else self._visible_limit
                shown = filtered[:limit]
                remaining = len(filtered) - len(shown)
                cards = [_ExtCard(ext) for ext in shown]
                if remaining > 0:
                    cards.append(Button(
                        f"Show more ({remaining} remaining)",
                        id="ext-show-more",
                        classes="cct-btn-sm",
                    ))
                if cards:
                    lst.mount_all(cards)
                self._update_tab_counts(all_list=all_list)
                self._update_skills_status(syncing=False)
            except Exception:
                pass
            if msg:
                try:
                    self.app._system_note(msg)
                except Exception:
                    pass

        def _show_error(self, msg=""):
            try:
                lbl = self.query_one("#ext-error", Static)
                if msg:
                    lbl.update(msg)
                    lbl.add_class("show")
                else:
                    lbl.remove_class("show")
            except Exception:
                pass

        def _open_details(self, ext_id):
            try:
                self.app.push_screen(_DetailsPanel(ext_id), lambda res: self._refresh())
            except Exception as e:
                self._show_error(str(e))

        def _tick_spinner(self):
            if not getattr(self, "_busy", None):
                return
            self._spinner_index = (self._spinner_index + 1) % 4

        def _update_tab_counts(self, all_list=None):
            try:
                if all_list is None:
                    all_list = ext_mgr.list_extensions() if ext_mgr else []
                installed_cnt = len([e for e in all_list if e.get("installed")])
                mcp_cnt = len([e for e in all_list if e.get("kind") == "mcp" or "mcp" in str(e.get("category", "")).lower()])
                builtin_cnt = len([
                    e for e in all_list
                    if e.get("kind") == "builtin" or e.get("install_source") == "builtin"
                    or any(p in str(e.get("publisher", "")).lower() for p in ("kazi", "morluto", "tt-a1i", "remotion", "microsoft", "nilbuild", "anthropic", "vercel", "cat", "obra", "mattpocock", "nextlevelbuilder", "cloudflare", "addyosmani", "pbakaus", "blader"))
                ])
                self.query_one("#tab-builtin", Button).label = f"⭐ Built-in ({builtin_cnt})"
                self.query_one("#tab-installed", Button).label = f"📦 Installed ({installed_cnt})"
                self.query_one("#tab-mcp", Button).label = f"🔌 MCP Servers ({mcp_cnt})"
            except Exception:
                pass

        def _update_card(self, ext_id: str):
            """Update only the specific card in-place with zero list blinking."""
            try:
                meta = ext_mgr.get_metadata(ext_id) if ext_mgr else None
                if not meta:
                    return
                for card in self.query(_ExtCard):
                    if card.ext_id == ext_id:
                        if self._active_tab == "installed" and not meta.get("installed"):
                            card.remove()
                        else:
                            card.refresh_card(meta)
                        break
                self._update_tab_counts()
            except Exception:
                pass

        def _do_install(self, ext_id: str):
            try:
                if ext_mgr:
                    ok, msg = ext_mgr.install(ext_id)
                    self._update_card(ext_id)
                    if msg:
                        try:
                            self.app._system_note(msg)
                        except Exception:
                            pass
                    if not ok:
                        self._show_error(msg)
                    else:
                        self._show_error("")
            except Exception as e:
                self._show_error(str(e))

        def _do_uninstall(self, ext_id: str):
            try:
                if ext_mgr:
                    ok, msg = ext_mgr.uninstall(ext_id)
                    self._update_card(ext_id)
                    if msg:
                        try:
                            self.app._system_note(msg)
                        except Exception:
                            pass
                    if not ok:
                        self._show_error(msg)
                    else:
                        self._show_error("")
            except Exception as e:
                self._show_error(str(e))

        def _do_enable(self, ext_id: str):
            try:
                if ext_mgr:
                    ok, msg = ext_mgr.enable(ext_id)
                    self._update_card(ext_id)
                    if msg:
                        try:
                            self.app._system_note(msg)
                        except Exception:
                            pass
                    if not ok:
                        self._show_error(msg)
                    else:
                        self._show_error("")
            except Exception as e:
                self._show_error(str(e))

        def _do_disable(self, ext_id: str):
            try:
                if ext_mgr:
                    ok, msg = ext_mgr.disable(ext_id)
                    self._update_card(ext_id)
                    if msg:
                        try:
                            self.app._system_note(msg)
                        except Exception:
                            pass
                    if not ok:
                        self._show_error(msg)
                    else:
                        self._show_error("")
            except Exception as e:
                self._show_error(str(e))

        def on_input_changed(self, event):
            if getattr(event.input, "id", "") == "ext-search-input":
                self._search_query = event.value
                self._visible_limit = 20
                if getattr(self, "_search_timer", None):
                    try:
                        self._search_timer.stop()
                    except Exception:
                        pass
                self._search_timer = self.set_timer(0.12, self._refresh)

        def on_click(self, event):
            widget = getattr(event, "widget", None)
            if isinstance(widget, _ExtCard):
                self._open_details(widget.ext_id)

        def on_button_pressed(self, event):
            bid = event.button.id or ""
            if bid in ("ext-close", "ext-close2"):
                self.dismiss(None)
                return

            if bid == "ext-show-more":
                self._visible_limit += 25
                self._refresh()
                return

            # Top Tab Clicks
            if bid.startswith("tab-"):
                tab_name = bid.replace("tab-", "")
                self._active_tab = tab_name
                self._active_subfilter = "all"
                self._visible_limit = 20
                for btn in self.query(".ext-tab"):
                    if btn is not event.button and btn.has_class("active"):
                        btn.remove_class("active")
                if not event.button.has_class("active"):
                    event.button.add_class("active")
                for sub in self.query(".ext-subfilter"):
                    if sub.id != "sub-all" and sub.has_class("active"):
                        sub.remove_class("active")
                try:
                    sub_all = self.query_one("#sub-all", Button)
                    if not sub_all.has_class("active"):
                        sub_all.add_class("active")
                except Exception:
                    pass
                self._refresh()
                return

            # Sub-filter Clicks
            if bid.startswith("sub-"):
                sub_name = bid.replace("sub-", "")
                self._active_subfilter = sub_name
                self._visible_limit = 20
                if sub_name == "vercel" and self._active_tab not in ("builtin", "discover"):
                    self._active_tab = "builtin"
                    for tb in self.query(".ext-tab"):
                        if tb.id == "tab-builtin":
                            tb.add_class("active")
                        elif tb.has_class("active"):
                            tb.remove_class("active")
                for btn in self.query(".ext-subfilter"):
                    if btn is not event.button and btn.has_class("active"):
                        btn.remove_class("active")
                if not event.button.has_class("active"):
                    event.button.add_class("active")
                self._refresh()
                return

            if bid == "ext-vercel-btn":
                self.app.push_screen(_VercelSkillsModal(), self._on_installed_component)
                return

            if bid == "ext-create-btn":
                self.app.push_screen(_CreateExtensionModal(), self._on_created_extension)
                return

            if bid == "ext-gh-install-btn":
                self.app.push_screen(_InstallGitHubModal(), self._on_installed_component)
                return

            if bid.startswith("ext-install-"):
                key = bid.replace("ext-install-", "")
                self._do_install(key)
                return

            if bid.startswith("ext-enable-"):
                key = bid.replace("ext-enable-", "")
                self._do_enable(key)
                return

            if bid.startswith("ext-disable-"):
                key = bid.replace("ext-disable-", "")
                self._do_disable(key)
                return

            if bid.startswith("ext-uninstall-"):
                key = bid.replace("ext-uninstall-", "")
                self._do_uninstall(key)
                return

        def _on_created_extension(self, res):
            if res and isinstance(res, tuple) and res[0] == "created":
                self._refresh(f"✓ Extension '{res[2]}' created & added!")

        def _on_installed_component(self, res):
            if res and isinstance(res, tuple) and res[0] == "installed":
                self._refresh(f"✓ Component '{res[2]}' installed successfully!")

        def action_cancel(self):
            self.dismiss(None)

        def action_scroll_page_up(self):
            try:
                self.query_one("#ext-list", VerticalScroll).scroll_page_up()
            except Exception:
                pass

        def action_scroll_page_down(self):
            try:
                self.query_one("#ext-list", VerticalScroll).scroll_page_down()
            except Exception:
                pass

        def action_scroll_up(self):
            try:
                self.query_one("#ext-list", VerticalScroll).scroll_up()
            except Exception:
                pass

        def action_scroll_down(self):
            try:
                self.query_one("#ext-list", VerticalScroll).scroll_down()
            except Exception:
                pass

        def on_key(self, event):
            if event.key == "escape":
                self.dismiss(None)
            elif event.key in ("pageup", "pagedown"):
                try:
                    lst = self.query_one("#ext-list", VerticalScroll)
                    if event.key == "pageup":
                        lst.scroll_page_up()
                    else:
                        lst.scroll_page_down()
                except Exception:
                    pass

else:
    ExtensionsPanel = None
    _DetailsPanel = None
    _CreateExtensionModal = None
    _InstallGitHubModal = None
