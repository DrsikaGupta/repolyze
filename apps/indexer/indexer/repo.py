from __future__ import annotations

from pathlib import Path
import subprocess


def clone_repo(repo_url: str, dest_dir: Path) -> None:
    dest_dir.parent.mkdir(parents=True, exist_ok=True)

    # If dest exists and is non-empty, don't reclone (keeps it idempotent)
    if dest_dir.exists() and any(dest_dir.iterdir()):
        return

    # shallow clone for speed
    subprocess.check_call(["git", "clone", "--depth", "1", repo_url, str(dest_dir)])


def get_head_sha(repo_dir: Path) -> str:
    sha = subprocess.check_output(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        text=True,
    ).strip()
    return sha