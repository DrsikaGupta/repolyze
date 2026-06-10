from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

IGNORE_DIRS = {
    ".git", "__pycache__", ".venv", "venv",
    "node_modules", "dist", "build", ".next", ".cache",
}

EXT_LANG = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".md": "markdown",
    ".json": "json",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".toml": "toml",
    ".html": "html",
    ".css": "css",
}

MAX_FILE_SIZE_BYTES = 1_500_000  # 1.5MB


@dataclass(frozen=True)
class FileInfo:
    rel_path: str
    size_bytes: int
    language: str


def guess_language(p: Path) -> str:
    return EXT_LANG.get(p.suffix.lower(), "unknown")


def iter_files(repo_dir: Path) -> list[FileInfo]:
    out: list[FileInfo] = []

    for p in repo_dir.rglob("*"):
        if p.is_dir():
            continue

        # ignore dirs anywhere in path
        if any(part in IGNORE_DIRS for part in p.parts):
            continue

        try:
            size = p.stat().st_size
        except OSError:
            continue

        if size > MAX_FILE_SIZE_BYTES:
            continue

        rel = p.relative_to(repo_dir).as_posix()
        out.append(FileInfo(rel_path=rel, size_bytes=size, language=guess_language(p)))

    return out