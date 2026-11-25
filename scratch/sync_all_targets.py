"""Synchronize canonical `calc_terminal/` sources and assets across packaging targets."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOT = REPO_ROOT / "calc_terminal"
BUILD_ROOT_TARGET = REPO_ROOT / "CAT_v0.7.4" / "calc_terminal"

TARGET_DIRS = [
    BUILD_ROOT_TARGET,
    REPO_ROOT / "build" / "lib" / "calc_terminal",
    Path(r"C:\Users\ADMIN\AppData\Local\Programs\CAT\lib\calc_terminal"),
    Path(r"C:\Users\ADMIN\AppData\Local\Packages\PythonSoftwareFoundation.Python.3.12_qbz5n2kfra8p0\LocalCache\local-packages\Python312\site-packages\calc_terminal"),
    REPO_ROOT / ".venv-cat-test" / "Lib" / "site-packages" / "calc_terminal",
    REPO_ROOT / ".venv-package-test" / "Lib" / "site-packages" / "calc_terminal",
    REPO_ROOT / ".venv-test" / "Lib" / "site-packages" / "calc_terminal",
    REPO_ROOT / ".venv-test314" / "Lib" / "site-packages" / "calc_terminal",
]

SKIP_DIRS = {"__pycache__", "node_modules", ".pytest_cache"}
SKIP_EXTENSIONS = {".pyc", ".pyo", ".pyd", ".sqlite", ".sqlite-shm", ".sqlite-wal"}


def _iter_source_files(include_tests: bool) -> list[Path]:
    files: list[Path] = []
    for root, dirs, filenames in os.walk(SOURCE_ROOT):
        rel_dir = Path(root).relative_to(SOURCE_ROOT)
        pruned = []
        for d in dirs:
            if d in SKIP_DIRS:
                continue
            if not include_tests and (rel_dir == Path(".") and d == "tests"):
                continue
            pruned.append(d)
        dirs[:] = pruned
        for fn in filenames:
            p = Path(root) / fn
            if p.suffix.lower() in SKIP_EXTENSIONS or fn.endswith((".sqlite-shm", ".sqlite-wal")):
                continue
            files.append(p.relative_to(SOURCE_ROOT))
    return files


def sync_all() -> int:
    print("Starting comprehensive synchronization across targets...")
    total_copied = 0
    runtime_files = _iter_source_files(include_tests=False)
    all_files = _iter_source_files(include_tests=True)

    for target in TARGET_DIRS:
        if not target.exists():
            print(f"Skipping non-existent target: {target}")
            continue
        is_build_tree = target.resolve() == BUILD_ROOT_TARGET.resolve()
        file_list = all_files if is_build_tree else runtime_files
        count = 0
        for rel_path in file_list:
            src = SOURCE_ROOT / rel_path
            dst = target / rel_path
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                count += 1
                total_copied += 1
            except Exception as exc:
                print(f"  Warning copying {rel_path} -> {target}: {exc}")
        print(f"Synchronized {count} files to: {target}")

    # Mirror canonical web static assets to Vercel `public/` & `api/static/index.html`
    web_static = SOURCE_ROOT / "web" / "static"
    public_dir = REPO_ROOT / "public"
    if web_static.exists() and public_dir.exists():
        pub_count = 0
        for root, _, filenames in os.walk(web_static):
            rel_dir = Path(root).relative_to(web_static)
            for fn in filenames:
                src = Path(root) / fn
                dst = public_dir / rel_dir / fn
                try:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                    pub_count += 1
                    total_copied += 1
                except Exception as exc:
                    print(f"  Warning mirroring static {fn}: {exc}")
        idx_src = web_static / "index.html"
        api_idx_dst = REPO_ROOT / "api" / "static" / "index.html"
        if idx_src.exists():
            api_idx_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(idx_src, api_idx_dst)
            pub_count += 1
            total_copied += 1
        print(f"Synchronized {pub_count} web assets to public/ & api/static/")

    print(f"\nTotal files synchronized successfully: {total_copied}")
    return total_copied


if __name__ == "__main__":
    sync_all()
