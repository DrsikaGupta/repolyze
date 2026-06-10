from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import subprocess


@dataclass
class FileAgg:
    commits: int = 0
    churn: int = 0
    authors: set[str] | None = None
    last_modified_at: str | None = None


def _run_git(repo_dir: Path, args: list[str]) -> str:
    return subprocess.check_output(["git", "-C", str(repo_dir), *args], text=True, errors="replace")


def compute_git_file_stats(repo_dir: Path, max_commits: int = 5000) -> dict[str, FileAgg]:
    """
    Uses `git log --numstat` and aggregates per file:
      - commits count
      - unique authors
      - churn (added+deleted)
      - last_modified_at (most recent commit date seen for that file)
    """
    out = _run_git(
        repo_dir,
        [
            "log",
            f"-n{max_commits}",
            "--date=iso-strict",
            "--pretty=format:--%H|%ad|%an",
            "--numstat",
        ],
    )

    stats: dict[str, FileAgg] = defaultdict(FileAgg)
    current_date: str | None = None
    current_author: str | None = None

    for line in out.splitlines():
        line = line.rstrip("\n")

        if line.startswith("--"):
            # new commit header
            # --<sha>|<date>|<author>
            parts = line[2:].split("|", 2)
            if len(parts) == 3:
                _, current_date, current_author = parts
            else:
                current_date, current_author = None, None
            continue

        if not line.strip():
            continue

        # numstat line: "<added>\t<deleted>\t<path>"
        cols = line.split("\t")
        if len(cols) != 3:
            continue

        added_s, deleted_s, path = cols

        # binary changes show as '-'
        try:
            added = int(added_s) if added_s != "-" else 0
            deleted = int(deleted_s) if deleted_s != "-" else 0
        except ValueError:
            continue

        agg = stats[path]
        agg.commits += 1
        agg.churn += added + deleted
        if agg.authors is None:
            agg.authors = set()
        if current_author:
            agg.authors.add(current_author)

        # first time we see the file is the most recent (git log is newest-first)
        if agg.last_modified_at is None and current_date:
            agg.last_modified_at = current_date

    return stats