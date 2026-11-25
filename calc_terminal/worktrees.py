"""
CAT Git Worktrees Manager.

Manages isolated Git worktrees per specialist Kitty so parallel coding/debugging
tasks never stomp on each other's working tree or uncommitted user changes.
"""

from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _run_git(args: List[str], cwd: str, timeout: float = 20.0) -> Tuple[bool, str]:
    try:
        proc = subprocess.run(
            ["git"] + args,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        out = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        return proc.returncode == 0, out if proc.returncode == 0 else (err or out or f"exit {proc.returncode}")
    except Exception as exc:
        return False, str(exc)


@dataclass
class WorktreeRecord:
    path: str
    branch: str
    head: str = ""
    kitty_id: str = ""
    created_at: float = field(default_factory=time.time)
    is_main: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class WorktreeManager:
    """Create, assign, inspect, diff, merge, and safely clean Git worktrees."""

    def __init__(self):
        self._assignments: Dict[str, str] = {}  # norm_path -> kitty_id

    def is_git_repo(self, repo_root: str) -> bool:
        ok, _ = _run_git(["rev-parse", "--is-inside-work-tree"], repo_root)
        return ok

    def list_worktrees(self, repo_root: str) -> List[Dict[str, Any]]:
        ok, out = _run_git(["worktree", "list", "--porcelain"], repo_root)
        if not ok or not out:
            return []

        records: List[WorktreeRecord] = []
        cur: Dict[str, str] = {}
        for line in out.splitlines() + [""]:
            line = line.strip()
            if not line:
                if "worktree" in cur:
                    wp = os.path.abspath(cur["worktree"])
                    norm = os.path.normcase(wp)
                    records.append(WorktreeRecord(
                        path=wp,
                        branch=cur.get("branch", "").replace("refs/heads/", ""),
                        head=cur.get("HEAD", ""),
                        kitty_id=self._assignments.get(norm, ""),
                        is_main=(len(records) == 0),
                    ))
                cur = {}
                continue
            if " " in line:
                k, v = line.split(" ", 1)
                cur[k] = v
            else:
                cur[line] = "1"
        return [r.to_dict() for r in records]

    def has_uncommitted_changes(self, target_dir: str) -> bool:
        ok, out = _run_git(["status", "--porcelain"], target_dir)
        return bool(ok and out.strip())

    def create_worktree(
        self,
        repo_root: str,
        kitty_id: str = "aria",
        branch_name: Optional[str] = None,
        base_ref: str = "HEAD",
        worktree_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create an isolated worktree without modifying uncommitted changes on main tree."""
        if not self.is_git_repo(repo_root):
            return {"success": False, "error": f"'{repo_root}' is not a Git repository."}

        ok_root, top = _run_git(["rev-parse", "--show-toplevel"], repo_root)
        root = top if ok_root else os.path.abspath(repo_root)

        safe_kitty = "".join(c for c in kitty_id.lower() if c.isalnum() or c in "-_") or "kitty"
        branch = branch_name or f"cat/{safe_kitty}-{int(time.time())}"
        if worktree_dir:
            wt_path = os.path.abspath(worktree_dir)
        else:
            parent_base = Path(root) / ".cat_worktrees"
            parent_base.mkdir(parents=True, exist_ok=True)
            # Keep main repo git status clean by excluding .cat_worktrees in local git info/exclude
            exclude_file = Path(root) / ".git" / "info" / "exclude"
            try:
                if exclude_file.parent.is_dir():
                    cur_excl = exclude_file.read_text(encoding="utf-8", errors="ignore") if exclude_file.exists() else ""
                    if ".cat_worktrees" not in cur_excl:
                        with open(exclude_file, "a", encoding="utf-8") as ef:
                            if cur_excl and not cur_excl.endswith("\n"):
                                ef.write("\n")
                            ef.write(".cat_worktrees/\n")
            except OSError:
                pass
            wt_path = str((parent_base / branch.replace("/", "_")).resolve())

        ok_add, msg = _run_git(["worktree", "add", "-b", branch, wt_path, base_ref], root)
        if not ok_add:
            # Retry without -b if branch already exists
            ok_add, msg = _run_git(["worktree", "add", wt_path, branch], root)
        if not ok_add:
            return {"success": False, "error": msg}

        self._assignments[os.path.normcase(wt_path)] = kitty_id
        return {
            "success": True,
            "path": wt_path,
            "branch": branch,
            "kitty_id": kitty_id,
            "base_ref": base_ref,
        }

    def assign_kitty(self, worktree_path: str, kitty_id: str) -> None:
        self._assignments[os.path.normcase(os.path.abspath(worktree_path))] = kitty_id

    def diff_worktree(self, repo_root: str, branch: str, base_branch: str = "HEAD") -> Dict[str, Any]:
        ok, diff_out = _run_git(["diff", f"{base_branch}...{branch}"], repo_root)
        ok_stat, stat_out = _run_git(["diff", "--stat", f"{base_branch}...{branch}"], repo_root)
        return {
            "success": ok,
            "branch": branch,
            "base": base_branch,
            "stat": stat_out if ok_stat else "",
            "diff": diff_out if ok else "",
            "error": "" if ok else diff_out,
        }

    def merge_worktree(self, repo_root: str, branch: str, no_ff: bool = True) -> Dict[str, Any]:
        if self.has_uncommitted_changes(repo_root):
            return {
                "success": False,
                "error": "Target repository has uncommitted changes; commit or stash before merging.",
            }
        args = ["merge"] + (["--no-ff"] if no_ff else []) + [branch]
        ok, out = _run_git(args, repo_root)
        return {"success": ok, "branch": branch, "message": out}

    def remove_worktree(
        self,
        repo_root: str,
        worktree_path: str,
        force: bool = False,
        delete_branch: Optional[str] = None,
    ) -> Dict[str, Any]:
        abs_wt = os.path.abspath(worktree_path)
        if os.path.isdir(abs_wt) and self.has_uncommitted_changes(abs_wt) and not force:
            return {
                "success": False,
                "dirty": True,
                "error": f"Worktree '{abs_wt}' has uncommitted changes. Refusing destructive cleanup without force=True.",
            }
        args = ["worktree", "remove"] + (["--force"] if force else []) + [abs_wt]
        ok, out = _run_git(args, repo_root)
        if not ok:
            return {"success": False, "error": out}
        self._assignments.pop(os.path.normcase(abs_wt), None)
        _run_git(["worktree", "prune"], repo_root)
        if delete_branch:
            _run_git(["branch", "-D" if force else "-d", delete_branch], repo_root)
        return {"success": True, "removed": abs_wt}


_worktree_manager = WorktreeManager()


def get_worktree_manager() -> WorktreeManager:
    return _worktree_manager
