"""
CAT Genesis — Autonomous Agent & Hierarchical Organization Creation Engine.

Builds validated, non-duplicate AgentSpec definitions and hierarchical
multi-department organizations (1 to 1,000+ agents) from natural-language
instructions while reusing CAT's existing AgentSpec, AgentRegistry, and
permission ceiling rules.

Security invariants:
- Child agents inherit permission ceilings from their parent/organization;
  no generated agent can escalate permissions beyond its parent policy.
- Defining 1,000 agents creates lightweight persistent definitions only
  (never spawns 1,000 simultaneous threads or API calls).
"""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .agents.agent_model import AgentSpec

_ORGS_DIR = Path.home() / ".cat" / "organizations"

_DEFAULT_DEPARTMENTS: List[Tuple[str, str, List[str]]] = [
    ("research", "Research Department", [
        "Literature Synthesis", "Algorithm Discovery", "Theoretical Modeling",
        "Experiment Design", "Benchmark Analysis", "Evidence Verification",
        "Hypothesis Testing", "Citation Auditing", "Cross-Domain Review",
        "Data Interpretation",
    ]),
    ("engineering", "Engineering Department", [
        "Core Architecture", "Backend Systems", "Frontend Interfaces",
        "API Contracts", "CLI Runtime", "Database Schemas",
        "Build Tooling", "Refactoring", "Performance Profiling",
        "Platform Portability",
    ]),
    ("security", "Security Department", [
        "Threat Modeling", "Static Code Audit", "Secret Hygiene",
        "Sandbox Isolation", "Dependency Audit", "Access Control",
        "Network Hardening", "Injection Defense", "Crypto Review",
        "Incident Response",
    ]),
    ("testing", "Testing Department", [
        "Unit Testing", "Integration Testing", "Regression Suites",
        "Fuzz Testing", "Edge-Case Discovery", "Load Estimation",
        "Smoke Verification", "UI Pilot Checks", "Compatibility Matrix",
        "Failure Injection",
    ]),
    ("mathematics", "Mathematics Department", [
        "Linear Algebra", "Symbolic Calculus", "Differential Equations",
        "Probability & Statistics", "Optimization", "Numerical Methods",
        "Graph Theory", "Information Theory", "Complexity Proofs",
        "Formal Verification",
    ]),
    ("scientific", "Scientific Department", [
        "Quantum Circuits", "Quantum Algorithms", "Quantum ML & QNNs",
        "Molecular Modeling", "Physical Simulation", "Reproducibility",
        "LaTeX Typesetting", "Notebook Pipelines", "Experimental Validation",
        "Domain Data Curation",
    ]),
    ("data", "Data & Knowledge Department", [
        "Indexing & Search", "Memory Curation", "Knowledge Graph Modeling",
        "Deduplication", "Schema Validation", "ETL Pipelines",
        "Provenance Tracking", "Retrieval Tuning", "Context Compression",
        "Archive Management",
    ]),
    ("operations", "Operations & Reliability Department", [
        "Resource Scheduling", "Concurrency Tuning", "Watchdog Monitoring",
        "Crash Recovery", "Provider Routing", "Cost Governance",
        "Logging & Telemetry", "Health Diagnostics", "Release Packaging",
        "Rollback Planning",
    ]),
    ("product", "Design & UX Department", [
        "Information Architecture", "Terminal Layout", "Accessibility",
        "Touch Usability", "Typography & Contrast", "Error Messaging",
        "Onboarding Flows", "Documentation Style", "Interaction Design",
        "Visual Review",
    ]),
    ("review", "Independent Review Department", [
        "Architecture Critique", "Assumption Auditing", "Contradiction Detection",
        "Risk Assessment", "Policy Compliance", "Spec Traceability",
        "Quality Gatekeeping", "Final Synthesis", "Disagreement Tracking",
        "Sign-Off Verification",
    ]),
]

_SAFE_PERMISSION_ORDER = ("ask", "restricted", "full")

_DEFAULT_TOOLS_BY_DEPT = {
    "research": ["read_file", "search_workspace", "web_search", "fetch_web_page", "list_directory"],
    "engineering": ["read_file", "write_file", "edit_file", "search_workspace", "run_tests", "run_build", "list_directory"],
    "security": ["read_file", "search_workspace", "inspect_project", "list_directory", "run_tests"],
    "testing": ["read_file", "search_workspace", "run_tests", "run_terminal", "list_directory"],
    "mathematics": ["read_file", "calculate", "qala_solve_math", "qala_render_latex"],
    "scientific": ["read_file", "write_file", "qala_solve_math", "qala_notebook_ops", "qala_render_latex"],
    "data": ["read_file", "search_workspace", "list_directory", "inspect_project"],
    "operations": ["read_file", "inspect_project", "list_directory", "manage_providers"],
    "product": ["read_file", "search_workspace", "list_directory"],
    "review": ["read_file", "search_workspace", "inspect_project", "list_directory"],
}


def _slug(text: str, fallback: str = "agent") -> str:
    s = re.sub(r"[^a-z0-9_]+", "_", (text or "").lower()).strip("_")
    return s[:48] or fallback


def _cap_permission_level(requested: str, ceiling: str) -> str:
    req = requested if requested in _SAFE_PERMISSION_ORDER else "ask"
    ceil = ceiling if ceiling in _SAFE_PERMISSION_ORDER else "restricted"
    return req if _SAFE_PERMISSION_ORDER.index(req) <= _SAFE_PERMISSION_ORDER.index(ceil) else ceil


def _inherit_permissions(requested: Dict[str, Any], parent_ceiling: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(requested or {})
    out["level"] = _cap_permission_level(str(out.get("level", "ask")), str(parent_ceiling.get("level", "restricted")))
    for cap in ("read_files", "write_files", "shell_commands", "execute_python", "network", "mcp", "spawn_subagents"):
        if cap in parent_ceiling and not parent_ceiling.get(cap, False):
            out[cap] = False
        elif cap not in out:
            out[cap] = bool(parent_ceiling.get(cap, cap == "read_files"))
    return out


def _extract_count(prompt: str, default: int = 10, max_count: int = 5000) -> int:
    m = re.search(r"\b(\d{1,3}(?:,\d{3})+|\d+)\s+(?:ai\s+)?(?:specialized\s+)?agents?\b", prompt or "", re.I)
    if not m:
        return default
    raw = int(m.group(1).replace(",", ""))
    return max(1, min(max_count, raw))


def _extract_dept_count(prompt: str, total_agents: int) -> int:
    m = re.search(r"\b(\d{1,2})\s+departments?\b", prompt or "", re.I)
    if m:
        return max(1, min(len(_DEFAULT_DEPARTMENTS), int(m.group(1)), total_agents))
    if total_agents >= 100:
        return min(10, len(_DEFAULT_DEPARTMENTS))
    if total_agents >= 20:
        return 5
    if total_agents >= 6:
        return 3
    return 1


def _detect_topic(prompt: str) -> str:
    clean = re.sub(r"\s+", " ", (prompt or "").strip())
    for marker in ("research and develop", "develop", "build", "research", "about", "for", "specialized in"):
        idx = clean.lower().find(marker)
        if idx != -1:
            tail = clean[idx + len(marker):].strip(" .,:;")
            if len(tail) >= 4:
                return tail[:120]
    return clean[:120] or "General Engineering & Research"


@dataclass
class AgentNode:
    id: str
    name: str
    role: str
    department: str
    specialty: str
    tier: str  # coordinator | manager | lead | specialist
    parent_id: Optional[str]
    depth: int
    system_instructions: str
    tools: List[str]
    permissions: Dict[str, Any]
    memory_scope: str = "department"
    model_hint: str = "default"
    can_spawn_subagents: bool = False
    max_subagents: int = 0
    children: List[str] = field(default_factory=list)

    def to_agent_spec(self) -> AgentSpec:
        return AgentSpec(
            id=self.id,
            name=self.name,
            description=f"{self.department} · {self.role} — {self.specialty}",
            icon={"coordinator": "👑", "manager": "🧭", "lead": "🧩"}.get(self.tier, "🤖"),
            provider="default",
            model="" if self.model_hint == "default" else self.model_hint,
            system_instructions=self.system_instructions,
            primary_mode="agent" if self.tier in ("coordinator", "manager") else "build",
            allowed_modes=["agent", "nova", "build", "alex", "research", "plan", "debugger", "notebook"],
            tools=list(self.tools),
            permissions=dict(self.permissions),
            memory_scope=self.memory_scope,
            tags=["genesis", self.department.lower().replace(" ", "-"), self.tier],
            builtin=False,
        )


@dataclass
class OrganizationSpec:
    org_id: str
    name: str
    objective: str
    total_agents: int
    departments: List[str]
    max_concurrent: int
    max_depth: int
    permission_ceiling: Dict[str, Any]
    created_at: float
    agents: Dict[str, AgentNode] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "org_id": self.org_id,
            "name": self.name,
            "objective": self.objective,
            "total_agents": self.total_agents,
            "departments": list(self.departments),
            "max_concurrent": self.max_concurrent,
            "max_depth": self.max_depth,
            "permission_ceiling": dict(self.permission_ceiling),
            "created_at": self.created_at,
            "agents": {k: asdict(v) for k, v in self.agents.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OrganizationSpec":
        agents = {k: AgentNode(**v) for k, v in (data.get("agents") or {}).items()}
        return cls(
            org_id=data["org_id"],
            name=data["name"],
            objective=data["objective"],
            total_agents=int(data.get("total_agents", len(agents))),
            departments=list(data.get("departments") or []),
            max_concurrent=int(data.get("max_concurrent", 50)),
            max_depth=int(data.get("max_depth", 4)),
            permission_ceiling=dict(data.get("permission_ceiling") or {}),
            created_at=float(data.get("created_at", time.time())),
            agents=agents,
        )


def estimate_organization_resources(org: OrganizationSpec) -> Dict[str, Any]:
    """Honest analytical resource estimate for CAT Arena pre-flight checks.
    Clearly marked as an estimate, never reported as measured runtime output."""
    n = max(1, len(org.agents))
    active = min(max(1, org.max_concurrent), n)
    # Conservative estimates: ~12 KB definition footprint per agent, ~1.2 MB active runtime buffer
    est_def_ram_mb = round((n * 12) / 1024.0, 2)
    est_active_ram_mb = round(est_def_ram_mb + active * 1.2, 2)
    est_tokens_per_wave = active * 2500
    return {
        "is_estimate": True,
        "defined_agents": n,
        "max_concurrent_active": active,
        "suspended_by_default": max(0, n - active),
        "departments": len(org.departments),
        "max_hierarchy_depth": max((a.depth for a in org.agents.values()), default=0),
        "estimated_definition_ram_mb": est_def_ram_mb,
        "estimated_active_wave_ram_mb": est_active_ram_mb,
        "estimated_tokens_per_wave": est_tokens_per_wave,
        "estimated_waves_for_single_pass": (n + active - 1) // active,
        "note": "Estimate only — actual memory, tokens, and cost depend on provider, context length, and live concurrency.",
    }


def _select_departments(prompt: str, dept_count: int) -> List[Tuple[str, str, List[str]]]:
    low = (prompt or "").lower()
    scored = []
    for idx, dept in enumerate(_DEFAULT_DEPARTMENTS):
        key, label, specs = dept
        hit = 1 if (key in low or label.lower().split()[0] in low or any(s.lower().split()[0] in low for s in specs)) else 0
        scored.append((-hit, idx, dept))
    scored.sort()
    return [d for _, _, d in scored[:dept_count]]


def create_agent_from_prompt(
    prompt: str,
    *,
    parent_id: Optional[str] = None,
    department: str = "engineering",
    tier: str = "specialist",
    depth: int = 1,
    permission_ceiling: Optional[Dict[str, Any]] = None,
    register: bool = False,
) -> AgentNode:
    """Create a validated single specialized agent definition from natural language."""
    topic = _detect_topic(prompt)
    allow_spawn = bool(re.search(r"\b(sub[- ]?agents?|create\s+agents?|spawn|delegate|manager|coordinator)\b", prompt or "", re.I))
    ceiling = permission_ceiling or {
        "level": "restricted",
        "read_files": True,
        "write_files": True,
        "shell_commands": True,
        "execute_python": True,
        "network": True,
        "mcp": True,
        "spawn_subagents": allow_spawn,
    }
    want_write = any(w in (prompt or "").lower() for w in ("code", "build", "implement", "engineer", "write", "develop"))
    want_math = any(w in (prompt or "").lower() for w in ("quantum", "math", "physics", "chemistry", "qiskit", "sympy", "scientific"))
    want_research = any(w in (prompt or "").lower() for w in ("research", "paper", "literature", "analyze", "investigate"))

    tools = list(_DEFAULT_TOOLS_BY_DEPT.get(department, ["read_file", "search_workspace"]))
    if want_math:
        for t in ("qala_solve_math", "qala_notebook_ops", "qala_render_latex"):
            if t not in tools:
                tools.append(t)
    if want_research:
        for t in ("web_search", "fetch_web_page"):
            if t not in tools:
                tools.append(t)
    if want_write:
        for t in ("write_file", "edit_file", "run_tests"):
            if t not in tools:
                tools.append(t)

    perms = _inherit_permissions(
        {
            "level": "restricted" if want_write else "ask",
            "read_files": True,
            "write_files": want_write,
            "shell_commands": want_write,
            "execute_python": want_write or want_math,
            "network": want_research,
            "mcp": True,
            "spawn_subagents": allow_spawn,
        },
        ceiling,
    )
    short_id = uuid.uuid4().hex[:6]
    aid = f"gen_{_slug(topic, 'specialist')[:24]}_{short_id}"
    name = f"{topic[:28].title()} Specialist"
    model_hint = "default"
    sys_prompt = (
        f"You are {name}, a CAT Genesis agent in the {department.title()} department.\n"
        f"Objective: {topic}\n"
        "Return structured, evidence-backed outputs. Do not claim unverified execution. "
        "Respect inherited permission boundaries and escalate blocked tasks to your parent agent."
    )
    node = AgentNode(
        id=aid,
        name=name,
        role=f"{department.title()} {tier.title()}",
        department=department.title(),
        specialty=topic,
        tier=tier,
        parent_id=parent_id,
        depth=depth,
        system_instructions=sys_prompt,
        tools=tools,
        permissions=perms,
        memory_scope="project" if allow_spawn else "department",
        model_hint=model_hint,
        can_spawn_subagents=bool(perms.get("spawn_subagents")),
        max_subagents=8 if perms.get("spawn_subagents") else 0,
    )
    if register:
        from .agents.registry import get_agent_registry
        get_agent_registry().register(node.to_agent_spec())
    return node


def design_organization(
    prompt: str,
    *,
    total_agents: Optional[int] = None,
    department_count: Optional[int] = None,
    max_concurrent: int = 50,
    max_depth: int = 4,
    permission_ceiling: Optional[Dict[str, Any]] = None,
    org_name: Optional[str] = None,
) -> OrganizationSpec:
    """Design a hierarchical, non-duplicate organization (1..5,000 agents) from natural language."""
    n = max(1, min(5000, int(total_agents if total_agents is not None else _extract_count(prompt, default=10))))
    d_count = max(1, min(len(_DEFAULT_DEPARTMENTS), int(department_count if department_count is not None else _extract_dept_count(prompt, n)), n))
    chosen_depts = _select_departments(prompt, d_count)
    topic = _detect_topic(prompt)

    ceiling = dict(permission_ceiling or {
        "level": "restricted",
        "read_files": True,
        "write_files": True,
        "shell_commands": False,
        "execute_python": True,
        "network": True,
        "mcp": True,
        "spawn_subagents": True,
    })

    org_id = f"org_{_slug(org_name or topic, 'cat_org')[:20]}_{uuid.uuid4().hex[:6]}"
    org = OrganizationSpec(
        org_id=org_id,
        name=org_name or f"CAT Organization — {topic[:42]}",
        objective=topic,
        total_agents=n,
        departments=[label for _, label, _ in chosen_depts],
        max_concurrent=max(1, min(200, int(max_concurrent))),
        max_depth=max(1, min(6, int(max_depth))),
        permission_ceiling=ceiling,
        created_at=time.time(),
    )

    # Tier 0: Organization Coordinator (NOVA)
    coord_id = f"{org_id}_coordinator"
    coord_perms = _inherit_permissions(
        {"level": "restricted", "read_files": True, "write_files": False, "execute_python": True, "network": True, "spawn_subagents": True},
        ceiling,
    )
    coord = AgentNode(
        id=coord_id,
        name="Organization Coordinator",
        role="Chief Coordinator",
        department="Executive",
        specialty=f"Coordinate {n} agents executing: {topic}",
        tier="coordinator",
        parent_id=None,
        depth=0,
        system_instructions=(
            f"You are the Chief Coordinator for '{org.name}' ({n} agents across {d_count} departments). "
            f"Objective: {topic}. Delegate cleanly to department managers, synthesize structured results, "
            "track disagreements, and respect resource/concurrency limits."
        ),
        tools=["read_file", "search_workspace", "inspect_project", "delegate_task_to_kitty"],
        permissions=coord_perms,
        memory_scope="organization",
        can_spawn_subagents=bool(coord_perms.get("spawn_subagents")),
        max_subagents=d_count * 2,
    )
    org.agents[coord_id] = coord
    remaining = n - 1
    if remaining <= 0:
        return org

    # Distribute remaining agents across chosen departments evenly
    base_per_dept, extra = divmod(remaining, d_count)
    for d_idx, (dept_key, dept_label, specialties) in enumerate(chosen_depts):
        quota = base_per_dept + (1 if d_idx < extra else 0)
        if quota <= 0:
            continue
        mgr_id = f"{org_id}_{dept_key}_mgr"
        mgr_perms = _inherit_permissions(
            {
                "level": ceiling.get("level", "restricted"),
                "read_files": True,
                "write_files": dept_key in ("engineering", "testing", "scientific"),
                "execute_python": dept_key in ("engineering", "testing", "mathematics", "scientific", "data"),
                "network": dept_key in ("research", "scientific", "security"),
                "spawn_subagents": quota >= 2,
            },
            ceiling,
        )
        dept_tools = list(_DEFAULT_TOOLS_BY_DEPT.get(dept_key, ["read_file", "search_workspace"]))
        mgr = AgentNode(
            id=mgr_id,
            name=f"{dept_label} Manager",
            role="Department Manager",
            department=dept_label,
            specialty=f"Lead {dept_label} for: {topic}",
            tier="manager",
            parent_id=coord_id,
            depth=1,
            system_instructions=(
                f"You manage {dept_label} inside '{org.name}'. Coordinate team leads and specialists on: {topic}. "
                "Require evidence-based outputs and escalate cross-department conflicts to the Chief Coordinator."
            ),
            tools=dept_tools,
            permissions=mgr_perms,
            memory_scope="department",
            can_spawn_subagents=bool(mgr_perms.get("spawn_subagents")),
            max_subagents=min(20, max(2, quota)),
        )
        org.agents[mgr_id] = mgr
        coord.children.append(mgr_id)
        dept_left = quota - 1
        if dept_left <= 0:
            continue

        # Build distinct team leads & specialists (zero duplicate names or responsibilities)
        num_teams = min(len(specialties), max(1, dept_left if dept_left <= 4 else min(10, (dept_left + 7) // 8)))
        lead_ids: List[str] = []
        for t_idx in range(num_teams):
            if dept_left <= 0:
                break
            spec_name = specialties[t_idx % len(specialties)]
            lead_id = f"{org_id}_{dept_key}_lead_{t_idx + 1:02d}"
            lead_perms = _inherit_permissions(
                {**mgr_perms, "spawn_subagents": dept_left > num_teams},
                mgr_perms,
            )
            lead = AgentNode(
                id=lead_id,
                name=f"{dept_key.title()} {spec_name} Lead",
                role="Team Lead",
                department=dept_label,
                specialty=f"{spec_name} lead for {topic}",
                tier="lead",
                parent_id=mgr_id,
                depth=2,
                system_instructions=(
                    f"You lead the {spec_name} team in {dept_label} for '{org.name}'. "
                    f"Break down {spec_name} tasks related to '{topic}', review specialist work, and return concise summaries."
                ),
                tools=dept_tools,
                permissions=lead_perms,
                memory_scope="department",
                can_spawn_subagents=bool(lead_perms.get("spawn_subagents")),
                max_subagents=16 if lead_perms.get("spawn_subagents") else 0,
            )
            org.agents[lead_id] = lead
            mgr.children.append(lead_id)
            lead_ids.append(lead_id)
            dept_left -= 1

        # Remaining specialists distributed round-robin across leads with unique focus tags
        focus_facets = [
            "Analysis", "Design", "Implementation", "Verification",
            "Edge Cases", "Benchmarking", "Documentation", "Audit",
            "Optimization", "Integration", "Validation", "Synthesis",
        ]
        s_num = 0
        while dept_left > 0:
            lead_idx = s_num % len(lead_ids)
            lead_id = lead_ids[lead_idx]
            lead_node = org.agents[lead_id]
            spec_name = specialties[lead_idx % len(specialties)]
            facet = focus_facets[(s_num // len(lead_ids)) % len(focus_facets)]
            tier_seq = (s_num // (len(lead_ids) * len(focus_facets))) + 1
            sid = f"{org_id}_{dept_key}_sp_{s_num + 1:03d}"
            spec_perms = _inherit_permissions({**lead_node.permissions, "spawn_subagents": False}, lead_node.permissions)
            unit_label = f"{spec_name} — {facet}" + (f" (Shard {tier_seq})" if tier_seq > 1 else "")
            specialist = AgentNode(
                id=sid,
                name=f"{dept_key.title()} {facet} Specialist #{s_num + 1:03d}",
                role=f"{spec_name} Specialist",
                department=dept_label,
                specialty=f"{unit_label} for {topic}",
                tier="specialist",
                parent_id=lead_id,
                depth=min(3, org.max_depth),
                system_instructions=(
                    f"You are a specialist assigned to {unit_label} inside {dept_label} for '{org.name}'. "
                    f"Objective: {topic}. Produce crisp, verifiable outputs scoped strictly to {unit_label}."
                ),
                tools=dept_tools,
                permissions=spec_perms,
                memory_scope="personal",
                can_spawn_subagents=False,
                max_subagents=0,
            )
            org.agents[sid] = specialist
            lead_node.children.append(sid)
            s_num += 1
            dept_left -= 1

    org.total_agents = len(org.agents)
    return org


def save_organization(org: OrganizationSpec, base_dir: Optional[Path] = None) -> Path:
    """Persist an organization definition atomically to disk."""
    target_dir = Path(base_dir) if base_dir else _ORGS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / f"{org.org_id}.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(org.to_dict(), indent=2), encoding="utf-8")
    os.replace(tmp, path)
    return path


def load_organization(org_id: str, base_dir: Optional[Path] = None) -> Optional[OrganizationSpec]:
    target_dir = Path(base_dir) if base_dir else _ORGS_DIR
    path = target_dir / f"{org_id}.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return OrganizationSpec.from_dict(data)


def list_organizations(base_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    target_dir = Path(base_dir) if base_dir else _ORGS_DIR
    if not target_dir.is_dir():
        return []
    out = []
    for p in sorted(target_dir.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            out.append({
                "org_id": data.get("org_id", p.stem),
                "name": data.get("name", p.stem),
                "total_agents": int(data.get("total_agents", len(data.get("agents") or {}))),
                "departments": len(data.get("departments") or []),
                "created_at": data.get("created_at"),
                "path": str(p),
            })
        except Exception:
            continue
    return out
