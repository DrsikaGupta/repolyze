from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import Integer, String, ForeignKey
from sqlalchemy import Float

class Base(DeclarativeBase):
    pass


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    repo_url: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String)
    repo_dir: Mapped[str | None] = mapped_column(String, nullable=True)
    commit_sha: Mapped[str | None] = mapped_column(String, nullable=True)


class File(Base):
    __tablename__ = "files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"))
    path: Mapped[str] = mapped_column(String)
    language: Mapped[str] = mapped_column(String)
    size_bytes: Mapped[int] = mapped_column(Integer)

class GitFileStat(Base):
    __tablename__ = "git_file_stats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), nullable=False)

    path: Mapped[str] = mapped_column(String, nullable=False)

    commits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    authors: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    churn: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # added + deleted
    last_modified_at: Mapped[str | None] = mapped_column(String, nullable=True)  # ISO string
class Symbol(Base):
    __tablename__ = "symbols"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), nullable=False)

    path: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    kind: Mapped[str] = mapped_column(String, nullable=False)  # "function" | "class"
    start_line: Mapped[int] = mapped_column(Integer, nullable=False)
    end_line: Mapped[int] = mapped_column(Integer, nullable=False)