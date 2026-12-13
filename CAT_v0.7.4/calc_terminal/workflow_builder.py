"""
CAT Interactive Workflow Studio & DAG Execution Engine.

Supports:
  - Persistent disk storage (~/.cat/workflows/*.json) loaded at startup
  - Topological DAG execution with pause / resume / cancel controls
  - Real step routing for command, agent, tool, condition, and script nodes
  - Execution history persistence (~/.cat/workflows/history.json)
  - JSON export and validated workflow import
"""

from __future__ import annotations

import ast
import json
import operator
import os
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Any, Optional, Callable


_SAFE_OPS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}


def _safe_eval_condition(expr: str, env_vars: Dict[str, Any]) -> bool:
    """Safely evaluate simple boolean expressions like `last_exit_code == 0` without `eval()`."""
    text = (expr or "").strip()
    if not text:
        return True
    try:
        node = ast.parse(text, mode="eval").body
        if isinstance(node, ast.Constant):
            return bool(node.value)
        if isinstance(node, ast.Name):
            return bool(env_vars.get(node.id, False))
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
            def _val(n: ast.AST) -> Any:
                if isinstance(n, ast.Constant):
                    return n.value
                if isinstance(n, ast.Name):
                    return env_vars.get(n.id)
                raise ValueError("Unsupported condition term")
            left = _val(node.left)
            right = _val(node.comparators[0])
            op_fn = _SAFE_OPS.get(type(node.ops[0]))
            if op_fn:
                return bool(op_fn(left, right))
    except Exception:
        return False
    return False


@dataclass
class WorkflowNode:
    id: str
    name: str
    node_type: str  # command, agent, tool, condition, script
    payload: str
    depends_on: List[str] = field(default_factory=list)
    timeout_seconds: float = 30.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class WorkflowDefinition:
    id: str
    name: str
    description: str
    nodes: List[WorkflowNode] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "nodes": [n.to_dict() for n in self.nodes],
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WorkflowDefinition":
        nodes = [WorkflowNode(**n) for n in (data.get("nodes") or []) if isinstance(n, dict)]
        return cls(
            id=str(data.get("id") or f"wf_{uuid.uuid4().hex[:8]}"),
            name=str(data.get("name") or "Untitled Workflow"),
            description=str(data.get("description") or ""),
            nodes=nodes,
            created_at=float(data.get("created_at") or time.time()),
        )


class WorkflowBuilder:
    """Creates, persists, validates, exports/imports, and executes DAG workflow pipelines."""
    _instance = None

    def __new__(cls, storage_dir: Optional[str] = None):
        if storage_dir is not None:
            inst = super().__new__(cls)
            inst._init_store(storage_dir)
            return inst
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init_store(None)
        return cls._instance

    def _init_store(self, storage_dir: Optional[str]) -> None:
        self._lock = threading.RLock()
        self._workflows: Dict[str, WorkflowDefinition] = {}
        self._run_states: Dict[str, Dict[str, Any]] = {}
        self._history: List[Dict[str, Any]] = []
        self._storage_dir = storage_dir or os.path.expanduser("~/.cat/workflows")
        os.makedirs(self._storage_dir, exist_ok=True)
        self._history_file = os.path.join(self._storage_dir, "history.json")
        self._bootstrap_templates()
        self._load_persisted()

    def _bootstrap_templates(self) -> None:
        templates = [
            WorkflowDefinition(
                id="wf_workspace_health",
                name="Workspace Security & Structure Scan",
                description="Scans workspace structure and audits source files for hardcoded secrets.",
                nodes=[
                    WorkflowNode(id="step_index", name="Index Project Symbols", node_type="tool", payload="inspect_project"),
                    WorkflowNode(id="step_sec", name="Scan Workspace Secrets", node_type="tool", payload="security_scan", depends_on=["step_index"]),
                    WorkflowNode(id="step_gate", name="Verify Clean Exit", node_type="condition", payload="last_exit_code == 0", depends_on=["step_sec"]),
                ],
            ),
            WorkflowDefinition(
                id="wf_code_review",
                name="Automated Code Review Pipeline",
                description="Extracts git diff, scans security hazards, and audits changes via Dex.",
                nodes=[
                    WorkflowNode(id="step_git", name="Extract Git Diff", node_type="command", payload="git diff HEAD~1"),
                    WorkflowNode(id="step_sec", name="Scan Workspace Secrets", node_type="tool", payload="security_scan", depends_on=["step_git"]),
                    WorkflowNode(id="step_review", name="Dexter Code Audit", node_type="agent", payload="Review diff and flag bugs, performance risks, or style issues.", depends_on=["step_sec"]),
                ],
            ),
            WorkflowDefinition(
                id="wf_test_and_deploy",
                name="Test & Verify Pipeline",
                description="Executes project test suite and verifies repository health.",
                nodes=[
                    WorkflowNode(id="step_test", name="Run Test Suite", node_type="command", payload="python -m pytest -q"),
                    WorkflowNode(id="step_gate", name="Verify Exit 0", node_type="condition", payload="last_exit_code == 0", depends_on=["step_test"]),
                ],
            ),
            WorkflowDefinition(
                id="wf_doc_generator",
                name="Project Documentation Generator",
                description="Indexes workspace symbols and generates markdown documentation.",
                nodes=[
                    WorkflowNode(id="step_index", name="Index Project Symbols", node_type="tool", payload="inspect_project", depends_on=[]),
                    WorkflowNode(id="step_doc", name="Author Project Summary", node_type="agent", payload="Summarize project modules and document key classes.", depends_on=["step_index"]),
                ],
            ),
        ]
        for t in templates:
            self._workflows[t.id] = t

    def _workflow_file(self, wf_id: str) -> str:
        safe = "".join(c for c in wf_id if c.isalnum() or c in "-_")
        return os.path.join(self._storage_dir, f"{safe}.json")

    def _save_workflow(self, wf: WorkflowDefinition) -> None:
        try:
            with open(self._workflow_file(wf.id), "w", encoding="utf-8") as f:
                json.dump(wf.to_dict(), f, indent=2)
        except Exception:
            pass

    def _load_persisted(self) -> None:
        try:
            for fn in os.listdir(self._storage_dir):
                if fn.endswith(".json") and fn != "history.json":
                    p = os.path.join(self._storage_dir, fn)
                    try:
                        data = json.loads(open(p, "r", encoding="utf-8").read())
                        if isinstance(data, dict) and data.get("id"):
                            wf = WorkflowDefinition.from_dict(data)
                            self._workflows[wf.id] = wf
                    except Exception:
                        continue
            if os.path.isfile(self._history_file):
                raw_h = json.loads(open(self._history_file, "r", encoding="utf-8").read())
                if isinstance(raw_h, list):
                    self._history = raw_h[-200:]
        except Exception:
            pass

    def _save_history(self) -> None:
        try:
            with open(self._history_file, "w", encoding="utf-8") as f:
                json.dump(self._history[-200:], f, indent=2)
        except Exception:
            pass

    def list_workflows(self) -> List[Dict[str, Any]]:
        return [w.to_dict() for w in self._workflows.values()]

    def get_workflow(self, wf_id: str) -> Optional[WorkflowDefinition]:
        return self._workflows.get(wf_id)

    def create_workflow(self, name: str, description: str, nodes: List[Dict[str, Any]], wf_id: Optional[str] = None) -> WorkflowDefinition:
        cid = wf_id or f"wf_{uuid.uuid4().hex[:8]}"
        node_objs = [WorkflowNode(**n) for n in nodes]
        wf = WorkflowDefinition(id=cid, name=name, description=description, nodes=node_objs)
        with self._lock:
            self._workflows[cid] = wf
            self._save_workflow(wf)
        return wf

    def delete_workflow(self, wf_id: str) -> bool:
        with self._lock:
            removed = self._workflows.pop(wf_id, None) is not None
            fpath = self._workflow_file(wf_id)
            if os.path.isfile(fpath):
                try:
                    os.remove(fpath)
                except OSError:
                    pass
            return removed

    def export_workflow(self, wf_id: str) -> Optional[str]:
        wf = self.get_workflow(wf_id)
        if not wf:
            return None
        return json.dumps(wf.to_dict(), indent=2)

    def import_workflow(self, payload: str | Dict[str, Any]) -> WorkflowDefinition:
        data = json.loads(payload) if isinstance(payload, str) else dict(payload)
        if not isinstance(data, dict) or not data.get("nodes"):
            raise ValueError("Workflow JSON must contain 'name' and non-empty 'nodes'")
        wf = WorkflowDefinition.from_dict(data)
        with self._lock:
            self._workflows[wf.id] = wf
            self._save_workflow(wf)
        return wf

    def pause_run(self, run_id: str) -> bool:
        with self._lock:
            st = self._run_states.get(run_id)
            if st and st["status"] == "running":
                st["paused"] = True
                st["status"] = "paused"
                return True
            return False

    def resume_run(self, run_id: str) -> bool:
        with self._lock:
            st = self._run_states.get(run_id)
            if st and st["status"] == "paused":
                st["paused"] = False
                st["status"] = "running"
                return True
            return False

    def cancel_run(self, run_id: str) -> bool:
        with self._lock:
            st = self._run_states.get(run_id)
            if st:
                st["cancelled"] = True
                st["paused"] = False
                st["status"] = "cancelled"
                return True
            return False

    def get_run_history(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            return list(reversed(self._history[-limit:]))

    def _default_execute_node(
        self,
        node: WorkflowNode,
        env_vars: Dict[str, Any],
        workspace_root: Optional[str],
    ) -> tuple[bool, str, int]:
        nt = (node.node_type or "command").lower()
        cwd = workspace_root or os.getcwd()

        if nt == "condition":
            ok = _safe_eval_condition(node.payload, env_vars)
            return ok, f"Condition '{node.payload}' -> {ok}", 0 if ok else 1

        if nt == "command":
            from . import permissions as perm
            import sys as _sys
            if not perm.manager.allowed("shell_commands") or perm.manager.mode == "restricted":
                return False, "Blocked: `shell_commands` disabled or restricted permission mode active.", 1
            cmd_str = node.payload
            if isinstance(cmd_str, str) and (cmd_str.startswith("python ") or cmd_str.startswith("python3 ")):
                tail = cmd_str.split(" ", 1)[1]
                cmd_str = f'"{_sys.executable}" {tail}'
            proc = subprocess.run(
                cmd_str,
                shell=True,
                cwd=cwd if os.path.isdir(cwd) else None,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=max(1.0, float(node.timeout_seconds)),
            )
            out = (proc.stdout or "") + (("\n" + proc.stderr) if proc.stderr else "")
            return proc.returncode == 0, out.strip()[:4000], proc.returncode

        if nt == "tool":
            if node.payload == "security_scan":
                from . import security_scanner
                findings = []
                scanned = 0
                skip_dirs = {".git", "node_modules", "__pycache__", ".vscode-test", ".cat_worktrees", "dist", "build", "coverage"}
                for dp, dirs, fns in os.walk(cwd):
                    dirs[:] = [
                        d for d in dirs
                        if d not in skip_dirs and not d.startswith(".venv") and not d.startswith("venv") and not d.startswith(".")
                    ]
                    for fn in fns:
                        if fn.endswith((".py", ".js", ".ts", ".jsx", ".tsx")):
                            findings.extend(security_scanner.scan_file(os.path.join(dp, fn)))
                            scanned += 1
                            if len(findings) >= 50 or scanned >= 400:
                                break
                    if len(findings) >= 50 or scanned >= 400:
                        break
                return True, f"Security scan complete ({scanned} files): {security_scanner.summarize(findings)}", 0
            from . import agent as _agent_mod
            spec = _agent_mod.TOOLS.get(node.payload)
            if spec:
                res = spec["run"]({"path": cwd} if node.payload == "inspect_project" else {})
                return True, str(res)[:4000], 0
            return False, f"Unknown tool '{node.payload}'", 1

        if nt == "agent":
            from . import agent as _agent_mod, aicore as _aicore_mod, workspace as _ws_mod
            dep_notes = []
            prev_map = env_vars.get("node_outputs") or {}
            for dep in node.depends_on:
                if dep in prev_map:
                    dep_notes.append(f"[{dep} output]: {str(prev_map[dep])[:1200]}")
            prompt_txt = node.payload
            if cwd:
                prompt_txt = f"Active Workspace: {cwd}\n{prompt_txt}"
            if dep_notes:
                prompt_txt = prompt_txt + "\n\nUpstream workflow step results:\n" + "\n".join(dep_notes)
            prev_proj = _ws_mod.active_project() if hasattr(_ws_mod, "active_project") else None
            switched_ws = False
            try:
                if cwd and os.path.isdir(cwd) and hasattr(_ws_mod, "set_active_project"):
                    if not prev_proj or os.path.normcase(os.path.abspath(cwd)) != os.path.normcase(os.path.abspath(prev_proj)):
                        _ws_mod.set_active_project(cwd)
                        switched_ws = True
                text_out, _steps, _meta = _agent_mod.run_agent(prompt_txt, max_steps=8, verbose=False)
            finally:
                if switched_ws and hasattr(_ws_mod, "set_active_project"):
                    try:
                        _ws_mod.set_active_project(prev_proj)
                    except Exception:
                        pass
            ok_ai = bool(text_out and text_out.strip()) and not _aicore_mod.is_error_response(text_out)
            return ok_ai, str(text_out or "Agent produced no output.")[:4000], (0 if ok_ai else 1)

        if nt == "script":
            proc = subprocess.run(
                node.payload,
                shell=True,
                cwd=cwd if os.path.isdir(cwd) else None,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=max(1.0, float(node.timeout_seconds)),
            )
            out = (proc.stdout or "") + (("\n" + proc.stderr) if proc.stderr else "")
            return proc.returncode == 0, out.strip()[:4000], proc.returncode

        return False, f"Unsupported node_type: {node.node_type}", 1

    def run_workflow(
        self,
        wf_id: str,
        executor_fn: Optional[Callable[[str], Any]] = None,
        workspace_root: Optional[str] = None,
        run_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute all nodes in topological order with pause/cancel controls and persisted history."""
        wf = self._workflows.get(wf_id)
        if not wf:
            return {"success": False, "error": f"Workflow '{wf_id}' not found."}

        rid = run_id or f"run-{uuid.uuid4().hex[:8]}"
        with self._lock:
            self._run_states[rid] = {"status": "running", "paused": False, "cancelled": False}

        start_t = time.time()
        node_results: Dict[str, Any] = {}
        executed_nodes: set[str] = set()
        pending = list(wf.nodes)
        env_vars: Dict[str, Any] = {"last_exit_code": 0, "last_status": "success"}

        while pending:
            progressed = False
            for idx, node in enumerate(list(pending)):
                if any(dep not in executed_nodes for dep in node.depends_on):
                    continue

                while self._run_states[rid].get("paused") and not self._run_states[rid].get("cancelled"):
                    time.sleep(0.05)

                if self._run_states[rid].get("cancelled"):
                    res_obj = {
                        "success": False,
                        "cancelled": True,
                        "run_id": rid,
                        "workflow_id": wf.id,
                        "name": wf.name,
                        "total_duration_ms": round((time.time() - start_t) * 1000, 2),
                        "steps": node_results,
                    }
                    with self._lock:
                        self._history.append(res_obj)
                        self._save_history()
                    return res_obj

                step_start = time.time()
                ok = True
                output = ""
                exit_code = 0
                try:
                    if executor_fn is not None:
                        output = str(executor_fn(node.payload))
                    else:
                        ok, output, exit_code = self._default_execute_node(node, env_vars, workspace_root)
                except Exception as exc:
                    ok = False
                    exit_code = 1
                    output = str(exc)

                env_vars["last_exit_code"] = exit_code
                env_vars["last_status"] = "success" if ok else "failed"
                env_vars.setdefault("node_outputs", {})[node.id] = output
                step_dur = (time.time() - step_start) * 1000.0
                node_results[node.id] = {
                    "name": node.name,
                    "type": node.node_type,
                    "status": "success" if ok else "failed",
                    "duration_ms": round(step_dur, 2),
                    "output": output,
                }
                executed_nodes.add(node.id)
                pending.remove(node)
                progressed = True

                if not ok:
                    res_obj = {
                        "success": False,
                        "run_id": rid,
                        "workflow_id": wf.id,
                        "name": wf.name,
                        "failed_step": node.name,
                        "total_duration_ms": round((time.time() - start_t) * 1000, 2),
                        "steps": node_results,
                    }
                    with self._lock:
                        self._run_states[rid]["status"] = "failed"
                        self._history.append(res_obj)
                        self._save_history()
                    return res_obj
                break

            if not progressed:
                res_obj = {
                    "success": False,
                    "run_id": rid,
                    "workflow_id": wf.id,
                    "name": wf.name,
                    "error": f"Unsatisfied or cyclic dependencies in workflow '{wf.id}'",
                    "steps": node_results,
                }
                with self._lock:
                    self._run_states[rid]["status"] = "failed"
                    self._history.append(res_obj)
                    self._save_history()
                return res_obj

        res_obj = {
            "success": True,
            "run_id": rid,
            "workflow_id": wf.id,
            "name": wf.name,
            "timestamp": time.time(),
            "total_duration_ms": round((time.time() - start_t) * 1000, 2),
            "steps": node_results,
        }
        with self._lock:
            self._run_states[rid]["status"] = "completed"
            self._history.append(res_obj)
            self._save_history()
        return res_obj


workflow_builder = WorkflowBuilder()


def get_workflow_builder() -> WorkflowBuilder:
    return workflow_builder
