"""
CAT GitHub Studio

Repository inspection, Pull Requests, Issues, GitHub Actions,
branch status, and explicitly authorized sync/CI operations using `gh` CLI or `git`.
Never returns fabricated placeholder issues or workflow runs.
"""

from __future__ import annotations

import json
import subprocess
from typing import Dict, List, Any, Optional, Tuple, Callable


class GitHubStudio:
    """Seamless GitHub & CI/CD integration within the terminal workspace."""
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def _run_gh_or_git(self, cmd: List[str], cwd: str) -> Tuple[bool, str]:
        try:
            res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=12)
            if res.returncode == 0:
                return True, res.stdout.strip()
            return False, res.stderr.strip() or res.stdout.strip()
        except Exception as e:
            return False, str(e)

    def get_repo_info(self, root_dir: str) -> Dict[str, Any]:
        """Fetch real current git repo origin, branch, and status."""
        ok_branch, branch = self._run_gh_or_git(["git", "branch", "--show-current"], root_dir)
        ok_remote, remote = self._run_gh_or_git(["git", "remote", "get-url", "origin"], root_dir)
        ok_status, status_out = self._run_gh_or_git(["git", "status", "-s"], root_dir)
        ok_gh, _ = self._run_gh_or_git(["gh", "--version"], root_dir)
        ok_auth, auth_out = self._run_gh_or_git(["gh", "auth", "status"], root_dir) if ok_gh else (False, "")

        repo_slug = None
        if ok_remote and ("github.com" in remote):
            clean = remote.replace("git@github.com:", "").replace("https://github.com/", "").replace(".git", "")
            repo_slug = clean

        return {
            "branch": branch if ok_branch else "unknown",
            "remote_url": remote if ok_remote else None,
            "repo_slug": repo_slug,
            "modified_files_count": len(status_out.splitlines()) if ok_status and status_out else 0,
            "gh_cli_installed": ok_gh,
            "gh_authenticated": ok_auth,
            "gh_auth_detail": auth_out if not ok_auth else "authenticated",
            "root_dir": root_dir,
        }

    def list_pull_requests(self, root_dir: str, limit: int = 10) -> List[Dict[str, Any]]:
        """List open pull requests via `gh`, or real remote tracking branches if `gh` unavailable."""
        ok, out = self._run_gh_or_git(
            ["gh", "pr", "list", "--limit", str(limit), "--json", "number,title,state,author,headRefName"],
            root_dir,
        )
        if ok and out:
            try:
                return json.loads(out)
            except Exception:
                pass

        ok_b, b_out = self._run_gh_or_git(["git", "branch", "-r"], root_dir)
        branches = [b.strip() for b in b_out.splitlines() if b.strip() and "HEAD" not in b] if ok_b else []
        return [
            {
                "number": i + 1,
                "title": f"Remote branch: {b}",
                "state": "BRANCH",
                "author": {"login": "git"},
                "headRefName": b,
            }
            for i, b in enumerate(branches[:limit])
        ]

    def list_issues(self, root_dir: str, limit: int = 10) -> List[Dict[str, Any]]:
        """List real repository issues via `gh`; returns empty list honestly if unavailable."""
        ok, out = self._run_gh_or_git(
            ["gh", "issue", "list", "--limit", str(limit), "--json", "number,title,state,author,labels"],
            root_dir,
        )
        if ok and out:
            try:
                return json.loads(out)
            except Exception:
                pass
        return []

    def list_recent_actions(self, root_dir: str, limit: int = 5) -> List[Dict[str, Any]]:
        """List real GitHub Actions workflow runs via `gh`; returns empty list honestly if unavailable."""
        ok, out = self._run_gh_or_git(
            ["gh", "run", "list", "--limit", str(limit), "--json", "databaseId,name,conclusion,status,headBranch"],
            root_dir,
        )
        if ok and out:
            try:
                return json.loads(out)
            except Exception:
                pass
        return []

    def _check_authorization(
        self,
        action_name: str,
        explicit_approved: bool,
        approval_cb: Optional[Callable[[str], bool]],
    ) -> Tuple[bool, str]:
        if explicit_approved:
            return True, "explicitly_approved"
        if approval_cb is not None:
            try:
                if approval_cb(action_name):
                    return True, "callback_approved"
                return False, f"Authorization denied for '{action_name}'."
            except Exception as exc:
                return False, f"Authorization callback error: {exc}"
        return False, (
            f"CI/CD & Git mutation '{action_name}' requires explicit user authorization "
            "(pass explicit_approved=True or approval callback)."
        )

    def create_pull_request(
        self,
        root_dir: str,
        title: str,
        body: str,
        base: str = "main",
        draft: bool = True,
        explicit_approved: bool = False,
        approval_cb: Optional[Callable[[str], bool]] = None,
    ) -> Dict[str, Any]:
        """Create a PR only after explicit authorization."""
        ok_auth, reason = self._check_authorization(f"gh pr create ({title})", explicit_approved, approval_cb)
        if not ok_auth:
            return {"success": False, "authorized": False, "message": reason}
        cmd = ["gh", "pr", "create", "--title", title, "--body", body, "--base", base]
        if draft:
            cmd.append("--draft")
        ok, out = self._run_gh_or_git(cmd, root_dir)
        return {"success": ok, "authorized": True, "message": out}

    def trigger_workflow(
        self,
        root_dir: str,
        workflow: str,
        ref: Optional[str] = None,
        explicit_approved: bool = False,
        approval_cb: Optional[Callable[[str], bool]] = None,
    ) -> Dict[str, Any]:
        """Dispatch a GitHub Actions workflow only after explicit authorization."""
        ok_auth, reason = self._check_authorization(f"gh workflow run {workflow}", explicit_approved, approval_cb)
        if not ok_auth:
            return {"success": False, "authorized": False, "message": reason}
        cmd = ["gh", "workflow", "run", workflow]
        if ref:
            cmd.extend(["--ref", ref])
        ok, out = self._run_gh_or_git(cmd, root_dir)
        return {"success": ok, "authorized": True, "message": out}

    def push_branch(
        self,
        root_dir: str,
        remote: str = "origin",
        branch: Optional[str] = None,
        explicit_approved: bool = False,
        approval_cb: Optional[Callable[[str], bool]] = None,
    ) -> Dict[str, Any]:
        """Push branch only after explicit authorization."""
        ok_auth, reason = self._check_authorization(f"git push {remote} {branch or 'current'}", explicit_approved, approval_cb)
        if not ok_auth:
            return {"success": False, "authorized": False, "message": reason}
        cmd = ["git", "push", remote]
        if branch:
            cmd.append(branch)
        ok, out = self._run_gh_or_git(cmd, root_dir)
        return {"success": ok, "authorized": True, "message": out}

    def sync_repo(self, root_dir: str) -> Dict[str, Any]:
        """Pull latest changes fast-forward only from remote tracking branch."""
        ok, out = self._run_gh_or_git(["git", "pull", "--ff-only"], root_dir)
        return {"success": ok, "message": out}


github_studio = GitHubStudio()


def get_github_studio() -> GitHubStudio:
    return github_studio
