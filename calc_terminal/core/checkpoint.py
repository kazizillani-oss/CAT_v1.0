"""
CAT Checkpoint & Rollback System per §14:
- Automated snapshot of targeted files before agent modifications
- Precise git-style unified diff computation
- One-click safe rollback restoring previous workspace states
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


def _sha256_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8", errors="ignore")).hexdigest()


def _create_git_checkpoint_ref(workspace_root: Optional[str]) -> Optional[str]:
    """Create a non-destructive Git stash commit object if inside a clean/dirty git repo."""
    if not workspace_root or not os.path.isdir(workspace_root):
        return None
    try:
        sp_kwargs = {
            "cwd": workspace_root,
            "capture_output": True,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "timeout": 6,
        }
        if os.name == "nt":
            sp_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = subprocess.run(["git", "stash", "create", "cat-checkpoint"], **sp_kwargs)
        ref = (res.stdout or "").strip()
        if res.returncode == 0 and ref:
            return ref
        sp_kwargs["timeout"] = 5
        head = subprocess.run(["git", "rev-parse", "HEAD"], **sp_kwargs)
        if head.returncode == 0:
            return (head.stdout or "").strip() or None
    except Exception:
        pass
    return None


@dataclass
class FileSnapshot:
    path: str
    content: str
    existed: bool
    sha256: str = ""
    mtime_ns: int = 0
    post_sha256: str = ""
    post_mtime_ns: int = 0

    def __post_init__(self):
        if self.existed and not self.sha256:
            self.sha256 = _sha256_text(self.content)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "content": self.content,
            "existed": self.existed,
            "sha256": self.sha256,
            "mtime_ns": self.mtime_ns,
            "post_sha256": self.post_sha256,
            "post_mtime_ns": self.post_mtime_ns,
        }


@dataclass
class Checkpoint:
    id: str
    description: str
    timestamp: float = field(default_factory=time.time)
    snapshots: Dict[str, FileSnapshot] = field(default_factory=dict)
    applied: bool = True
    git_ref: Optional[str] = None
    task_state: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "timestamp": self.timestamp,
            "files": list(self.snapshots.keys()),
            "applied": self.applied,
            "git_ref": self.git_ref,
            "task_state": dict(self.task_state),
        }


class CheckpointManager:
    """Manages workspace snapshots, diffs, and rollbacks."""

    def __init__(self, storage_dir: Optional[str] = None):
        self.storage_dir = storage_dir or os.path.join(os.path.expanduser("~"), ".cct_checkpoints")
        self.checkpoints: Dict[str, Checkpoint] = {}
        os.makedirs(self.storage_dir, exist_ok=True)
        self._load_persisted_checkpoints()

    def _load_persisted_checkpoints(self) -> int:
        """Reload valid persisted checkpoints from disk; safely ignore corrupt JSON."""
        loaded = 0
        if not os.path.isdir(self.storage_dir):
            return 0
        for fname in os.listdir(self.storage_dir):
            if not fname.endswith(".json"):
                continue
            fpath = os.path.join(self.storage_dir, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as fp:
                    raw = json.load(fp)
                if not isinstance(raw, dict) or not raw.get("id"):
                    continue
                snaps: Dict[str, FileSnapshot] = {}
                for p, sdata in (raw.get("snapshots") or {}).items():
                    if not isinstance(sdata, dict):
                        continue
                    snaps[p] = FileSnapshot(
                        path=sdata.get("path") or p,
                        content=sdata.get("content") or "",
                        existed=bool(sdata.get("existed", False)),
                        sha256=sdata.get("sha256") or "",
                        mtime_ns=int(sdata.get("mtime_ns") or 0),
                        post_sha256=sdata.get("post_sha256") or "",
                        post_mtime_ns=int(sdata.get("post_mtime_ns") or 0),
                    )
                chk = Checkpoint(
                    id=str(raw["id"]),
                    description=str(raw.get("description") or ""),
                    timestamp=float(raw.get("timestamp") or time.time()),
                    snapshots=snaps,
                    applied=bool(raw.get("applied", True)),
                    git_ref=raw.get("git_ref"),
                    task_state=dict(raw.get("task_state") or {}),
                )
                self.checkpoints[chk.id] = chk
                loaded += 1
            except Exception:
                continue
        return loaded

    def create_checkpoint(
        self,
        description: str,
        files: List[str],
        task_state: Optional[Dict[str, Any]] = None,
        workspace_root: Optional[str] = None,
    ) -> Checkpoint:
        """Capture pre-modification state of specified files + optional Git fallback ref."""
        cid = f"chk_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        snapshots = {}
        for f in files:
            norm = os.path.abspath(os.path.expanduser(f))
            if os.path.exists(norm) and os.path.isfile(norm):
                try:
                    st = os.stat(norm)
                    with open(norm, "r", encoding="utf-8", errors="ignore") as fp:
                        content = fp.read()
                    snapshots[norm] = FileSnapshot(
                        path=norm,
                        content=content,
                        existed=True,
                        sha256=_sha256_text(content),
                        mtime_ns=getattr(st, "st_mtime_ns", int(st.st_mtime * 1e9)),
                    )
                except Exception:
                    pass
            else:
                snapshots[norm] = FileSnapshot(path=norm, content="", existed=False)

        git_ref = _create_git_checkpoint_ref(workspace_root)
        chk = Checkpoint(
            id=cid,
            description=description,
            snapshots=snapshots,
            git_ref=git_ref,
            task_state=dict(task_state or {}),
        )
        self.checkpoints[cid] = chk
        self._persist_checkpoint(chk)
        return chk

    def record_post_state(self, checkpoint_id: str) -> None:
        """Capture hashes/mtimes after CAT's intended mutation so external edits are detectable."""
        chk = self.checkpoints.get(checkpoint_id)
        if not chk:
            return
        for path, snap in chk.snapshots.items():
            if os.path.exists(path) and os.path.isfile(path):
                try:
                    st = os.stat(path)
                    with open(path, "r", encoding="utf-8", errors="ignore") as fp:
                        content = fp.read()
                    snap.post_sha256 = _sha256_text(content)
                    snap.post_mtime_ns = getattr(st, "st_mtime_ns", int(st.st_mtime * 1e9))
                except Exception:
                    pass
        self._persist_checkpoint(chk)

    def detect_external_conflicts(self, checkpoint_id: str) -> List[Dict[str, Any]]:
        """Detect files edited externally since CAT recorded the checkpoint/post-state."""
        chk = self.checkpoints.get(checkpoint_id)
        if not chk:
            return []
        conflicts: List[Dict[str, Any]] = []
        for path, snap in chk.snapshots.items():
            if not snap.post_sha256:
                continue
            if not os.path.exists(path):
                conflicts.append({"path": path, "reason": "file_deleted_externally"})
                continue
            try:
                cur_content = open(path, "r", encoding="utf-8", errors="ignore").read()
                cur_hash = _sha256_text(cur_content)
                if cur_hash != snap.post_sha256 and cur_hash != snap.sha256:
                    conflicts.append({
                        "path": path,
                        "reason": "modified_externally",
                        "expected_sha256": snap.post_sha256,
                        "current_sha256": cur_hash,
                    })
            except Exception:
                pass
        return conflicts

    def compare_checkpoints(self, checkpoint_id_a: str, checkpoint_id_b: str) -> Dict[str, str]:
        """Compare file contents between two stored checkpoints."""
        ca = self.checkpoints.get(checkpoint_id_a)
        cb = self.checkpoints.get(checkpoint_id_b)
        if not ca or not cb:
            return {}
        diffs: Dict[str, str] = {}
        all_paths = sorted(set(ca.snapshots.keys()) | set(cb.snapshots.keys()))
        for p in all_paths:
            sa = ca.snapshots.get(p)
            sb = cb.snapshots.get(p)
            lines_a = sa.content.splitlines(keepends=True) if (sa and sa.existed) else []
            lines_b = sb.content.splitlines(keepends=True) if (sb and sb.existed) else []
            diff = list(difflib.unified_diff(
                lines_a,
                lines_b,
                fromfile=f"a/{os.path.basename(p)} ({checkpoint_id_a})",
                tofile=f"b/{os.path.basename(p)} ({checkpoint_id_b})",
            ))
            if diff:
                diffs[p] = "".join(diff)
        return diffs

    def get_diff(self, checkpoint_id: str) -> Dict[str, str]:
        """Compute unified diff for each file in checkpoint against current workspace."""
        chk = self.checkpoints.get(checkpoint_id)
        if not chk:
            return {}

        diffs = {}
        for path, snap in chk.snapshots.items():
            orig_lines = snap.content.splitlines(keepends=True) if snap.existed else []
            curr_lines = []
            if os.path.exists(path) and os.path.isfile(path):
                try:
                    with open(path, "r", encoding="utf-8", errors="ignore") as f:
                        curr_lines = f.readlines()
                except Exception:
                    pass

            diff = list(
                difflib.unified_diff(
                    orig_lines,
                    curr_lines,
                    fromfile=f"a/{os.path.basename(path)} (checkpoint)",
                    tofile=f"b/{os.path.basename(path)} (current)",
                )
            )
            if diff:
                diffs[path] = "".join(diff)

        return diffs

    def rollback(self, checkpoint_id: str, force: bool = True) -> Tuple[bool, List[str]]:
        """Restore workspace files to their exact checkpoint state.
        When `force=False`, refuses overwrite if newer external edits conflict."""
        chk = self.checkpoints.get(checkpoint_id)
        if not chk:
            return False, ["Checkpoint not found"]

        if not force:
            conflicts = self.detect_external_conflicts(checkpoint_id)
            if conflicts:
                return False, [f"External edit conflict on {c['path']} ({c['reason']})" for c in conflicts]

        restored_files = []
        errors = []
        for path, snap in chk.snapshots.items():
            try:
                if snap.existed:
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(snap.content)
                    restored_files.append(path)
                else:
                    # File was newly created after checkpoint, so remove it
                    if os.path.exists(path):
                        os.remove(path)
                        restored_files.append(f"Deleted {path}")
            except Exception as ex:
                errors.append(f"Failed to restore {path}: {ex}")

        chk.applied = False
        return len(errors) == 0, restored_files

    def list_checkpoints(self) -> List[Checkpoint]:
        return sorted(self.checkpoints.values(), key=lambda c: c.timestamp, reverse=True)

    def _persist_checkpoint(self, chk: Checkpoint):
        try:
            path = os.path.join(self.storage_dir, f"{chk.id}.json")
            data = {
                "id": chk.id,
                "description": chk.description,
                "timestamp": chk.timestamp,
                "applied": chk.applied,
                "git_ref": chk.git_ref,
                "task_state": dict(chk.task_state),
                "snapshots": {p: s.to_dict() for p, s in chk.snapshots.items()},
            }
            tmp_path = f"{path}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp_path, path)
        except Exception:
            pass


checkpoint_manager = CheckpointManager()
