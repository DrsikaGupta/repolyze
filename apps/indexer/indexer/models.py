from __future__ import annotations

import datetime as dt
from sqlalchemy import String, DateTime, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    repo_url: Mapped[str] = mapped_column(String, nullable=False)

    status: Mapped[str] = mapped_column(String, nullable=False, default="created")
    repo_dir: Mapped[str | None] = mapped_column(String, nullable=True)
    commit_sha: Mapped[str | None] = mapped_column(String, nullable=True)

    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: dt.datetime.now(dt.timezone.utc)
    )

    files: Mapped[list["File"]] = relationship(back_populates="run", cascade="all, delete-orphan")


class File(Base):
    __tablename__ = "files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), nullable=False)

    path: Mapped[str] = mapped_column(String, nullable=False)   # repo-relative
    language: Mapped[str] = mapped_column(String, nullable=False, default="unknown")
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    run: Mapped["Run"] = relationship(back_populates="files")
class GitFileStat(Base):
    __tablename__ = "git_file_stats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"))

    path: Mapped[str] = mapped_column(String)
    commits: Mapped[int] = mapped_column(Integer)
    authors: Mapped[int] = mapped_column(Integer)
    churn: Mapped[int] = mapped_column(Integer)
    last_modified_at: Mapped[str | None] = mapped_column(String, nullable=True)
class Symbol(Base):
    __tablename__ = "symbols"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), nullable=False)

    path: Mapped[str] = mapped_column(String, nullable=False)  # repo-relative
    name: Mapped[str] = mapped_column(String, nullable=False)
    kind: Mapped[str] = mapped_column(String, nullable=False)  # "function" | "class"
    start_line: Mapped[int] = mapped_column(Integer, nullable=False)
    end_line: Mapped[int] = mapped_column(Integer, nullable=False)