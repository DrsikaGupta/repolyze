from __future__ import annotations

from collections import Counter
from fastapi import FastAPI, HTTPException
from pathlib import Path

from .db import SessionLocal
from .models import Run, File
from .models import Run, File, GitFileStat, Symbol

import os
from pydantic import BaseModel
from .llm_backends import run_llm, LLMError
app = FastAPI(title="repolyze-tools", version="0.1.0")
class ExplainRepoRequest(BaseModel):
    run_id: int
    backend: str | None = None
    model: str | None = None

    top_files: int = 5              # number of hotspot files
    max_symbols_per_file: int = 12
    context_lines: int = 3
    header_lines: int = 60
    max_total_lines_per_file: int = 200

class ExplainHotspotRequest(BaseModel):
    run_id: int
    path: str

    # optional overrides
    backend: str | None = None   # default env REPOLYZE_LLM_BACKEND or "ollama"
    model: str | None = None     # default env OLLAMA_MODEL or "llama3.2:1b"

    max_symbols: int = 20
    context_lines: int = 3
    max_total_lines: int = 260
    include_header: bool = True
    header_lines: int = 80

@app.post("/tools/llm/explain-repo")
def llm_explain_repo(req: ExplainRepoRequest):
    with SessionLocal() as session:
        run = session.get(Run, req.run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run {req.run_id} not found")

        # Pull hotspot list (reuse your GitFileStat table)
        rows = (
            session.query(GitFileStat)
            .filter(GitFileStat.run_id == req.run_id)
            .order_by(GitFileStat.churn.desc())
            .limit(req.top_files)
            .all()
        )

        if not rows:
            raise HTTPException(status_code=404, detail="No hotspots found for this run")

        # Build a per-file bundle using your prompt_text (simple) or prompt_bundle (structured)
        file_prompts = []
        files_meta = []

        for r in rows:
            # build per-file prompt text (already good)
            p = prompt_text(
                run_id=req.run_id,
                path=r.path,
                max_symbols=req.max_symbols_per_file,
                context_lines=req.context_lines,
                max_total_lines=req.max_total_lines_per_file,
                include_header=True,
                header_lines=req.header_lines,
            )["prompt"]

            file_prompts.append(
                f"====================\n"
                f"HOTSPOT FILE: {r.path}\n"
                f"commits={r.commits}, authors={r.authors}, churn={r.churn}, last_modified_at={r.last_modified_at}\n"
                f"{p}\n"
            )

            files_meta.append(
                {
                    "path": r.path,
                    "commits": r.commits,
                    "authors": r.authors,
                    "churn": r.churn,
                    "last_modified_at": r.last_modified_at,
                }
            )

    # Combined repo-wide prompt
    combined_prompt = (
        "You are analyzing an entire repository.\n"
        "You are given the top hotspot files (highest churn).\n\n"
        "Tasks:\n"
        "1) Summarize what the repo is doing (based on hotspots).\n"
        "2) Identify the riskiest/most complex areas and why.\n"
        "3) Propose a prioritized refactor plan.\n"
        "4) Propose a prioritized test plan improvements.\n"
        "5) Call out any duplicated patterns across hotspot files.\n\n"
        f"Repo: {run.repo_url}\n"
        f"Commit: {run.commit_sha}\n"
        f"Run ID: {run.id}\n\n"
        "Hotspot bundles:\n\n"
        + "\n\n".join(file_prompts)
    )

    try:
        res = run_llm(combined_prompt, backend=req.backend, model=req.model)
    except LLMError as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {
        "backend": res.backend,
        "model": res.model,
        "prompt_chars": len(combined_prompt),
        "hotspot_files": files_meta,
        "analysis": res.text,
    }
@app.post("/tools/llm/explain-hotspot")
def llm_explain_hotspot(req: ExplainHotspotRequest):
    prompt_obj = prompt_text(
        run_id=req.run_id,
        path=req.path,
        max_symbols=req.max_symbols,
        context_lines=req.context_lines,
        max_total_lines=req.max_total_lines,
        include_header=req.include_header,
        header_lines=req.header_lines,
    )
    prompt = prompt_obj["prompt"]

    try:
        res = run_llm(prompt, backend=req.backend, model=req.model)
    except LLMError as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {
        "backend": res.backend,
        "model": res.model,
        "prompt_chars": len(prompt),
        "analysis": res.text,
    }

@app.get("/tools/runs")
def list_runs():
    with SessionLocal() as session:
        runs = session.query(Run).order_by(Run.id.desc()).all()
        return {
            "count": len(runs),
            "runs": [
                {
                    "id": r.id,
                    "repo_url": r.repo_url,
                    "status": r.status,
                    "commit_sha": r.commit_sha,
                }
                for r in runs
            ],
        }


@app.get("/tools/repo_overview")
def repo_overview(run_id: int):
    with SessionLocal() as session:
        run = session.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

        files = session.query(File).filter(File.run_id == run_id).all()
        if not files:
            raise HTTPException(
                status_code=400,
                detail="No files indexed for this run. Run index-files first.",
            )

        lang_counts = Counter(f.language for f in files)
        top_langs = [{"language": k, "files": v} for k, v in lang_counts.most_common(10)]

        biggest = sorted(files, key=lambda f: f.size_bytes, reverse=True)[:10]
        biggest_files = [
            {"path": f.path, "language": f.language, "size_bytes": f.size_bytes}
            for f in biggest
        ]

        return {
            "run": {
                "id": run.id,
                "repo_url": run.repo_url,
                "status": run.status,
                "commit_sha": run.commit_sha,
            },
            "stats": {
                "total_files": len(files),
                "top_languages_by_file_count": top_langs,
                "biggest_files": biggest_files,
            },
        }
@app.get("/tools/hotspots")
def hotspots(run_id: int, limit: int = 20):
    with SessionLocal() as session:
        run = session.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

        rows = (
            session.query(GitFileStat)
            .filter(GitFileStat.run_id == run_id)
            .order_by(GitFileStat.churn.desc())
            .limit(limit)
            .all()
        )

        if not rows:
            raise HTTPException(
                status_code=400,
                detail="No git stats for this run. Run: python -m apps.indexer.indexer git-stats <run_id>",
            )

        return {
            "run": {"id": run.id, "repo_url": run.repo_url, "commit_sha": run.commit_sha},
            "limit": limit,
            "hotspots": [
                {
                    "path": r.path,
                    "churn": r.churn,
                    "commits": r.commits,
                    "authors": r.authors,
                    "last_modified_at": r.last_modified_at,
                }
                for r in rows
            ],
        }
@app.get("/tools/symbols")
def symbols(run_id: int, path: str | None = None, limit: int = 200):
    with SessionLocal() as session:
        run = session.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

        q = session.query(Symbol).filter(Symbol.run_id == run_id)
        if path is not None:
            q = q.filter(Symbol.path == path)

        rows = q.order_by(Symbol.path.asc(), Symbol.start_line.asc()).limit(limit).all()

        return {
            "run": {"id": run.id, "repo_url": run.repo_url, "commit_sha": run.commit_sha},
            "path": path,
            "limit": limit,
            "count": len(rows),
            "symbols": [
                {
                    "path": r.path,
                    "name": r.name,
                    "kind": r.kind,
                    "start_line": r.start_line,
                    "end_line": r.end_line,
                }
                for r in rows
            ],
        }
@app.get("/tools/hotspot-context")
def hotspot_context(run_id: int, path: str, limit_symbols: int = 100):
    with SessionLocal() as session:
        run = session.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

        file_row = (
            session.query(File)
            .filter(File.run_id == run_id, File.path == path)
            .one_or_none()
        )
        if file_row is None:
            raise HTTPException(
                status_code=404,
                detail=f"File not found for run_id={run_id}: {path}",
            )

        stat = (
            session.query(GitFileStat)
            .filter(GitFileStat.run_id == run_id, GitFileStat.path == path)
            .one_or_none()
        )

        symbols = (
            session.query(Symbol)
            .filter(Symbol.run_id == run_id, Symbol.path == path)
            .order_by(Symbol.start_line.asc())
            .limit(limit_symbols)
            .all()
        )

        return {
            "run": {
                "id": run.id,
                "repo_url": run.repo_url,
                "commit_sha": run.commit_sha,
            },
            "file": {
                "path": file_row.path,
                "language": file_row.language,
                "size_bytes": file_row.size_bytes,
            },
            "git_stat": None
            if stat is None
            else {
                "commits": stat.commits,
                "authors": stat.authors,
                "churn": stat.churn,
                "last_modified_at": stat.last_modified_at,
            },
            "symbols": [
                {
                    "name": s.name,
                    "kind": s.kind,
                    "start_line": s.start_line,
                    "end_line": s.end_line,
                }
                for s in symbols
            ],
            "limit_symbols": limit_symbols,
            "symbol_count": len(symbols),
        }
@app.get("/tools/snippet")
def snippet(run_id: int, path: str, start_line: int, end_line: int, context: int = 0):
    """
    Returns 1-indexed line range from a file in the cloned repo for a given run.
    Use context>0 to expand around the requested range.
    """
    with SessionLocal() as session:
        run = session.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
        if not run.repo_dir:
            raise HTTPException(status_code=400, detail="Run has no repo_dir (clone-run not executed)")

        repo_dir = Path(run.repo_dir)

        if start_line < 1 or end_line < 1 or end_line < start_line:
            raise HTTPException(status_code=400, detail="Invalid start_line/end_line")

        # expand range
        start = max(1, start_line - max(0, context))
        end = end_line + max(0, context)

        p = repo_dir / path
        if not p.exists():
            raise HTTPException(status_code=404, detail=f"File not found in repo: {path}")

        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()

        if start > len(lines):
            raise HTTPException(status_code=400, detail=f"start_line {start} beyond EOF ({len(lines)} lines)")

        end = min(end, len(lines))
        chunk = lines[start - 1 : end]

        return {
            "run_id": run_id,
            "path": path,
            "start_line": start,
            "end_line": end,
            "line_count": len(chunk),
            "text": "\n".join(chunk),
        }
@app.get("/tools/prompt-bundle")
def prompt_bundle(
    run_id: int,
    path: str,
    max_symbols: int = 12,
    context_lines: int = 3,
    max_total_lines: int = 250,
    include_header: bool = True,
    header_lines: int = 60,
):
    with SessionLocal() as session:
        run = session.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
        if not run.repo_dir:
            raise HTTPException(
                status_code=400,
                detail="Run has no repo_dir (clone-run not executed)",
            )

        repo_dir = Path(run.repo_dir)

        file_row = (
            session.query(File)
            .filter(File.run_id == run_id, File.path == path)
            .one_or_none()
        )
        if file_row is None:
            raise HTTPException(
                status_code=404,
                detail=f"File not found for run_id={run_id}: {path}",
            )

        stat = (
            session.query(GitFileStat)
            .filter(GitFileStat.run_id == run_id, GitFileStat.path == path)
            .one_or_none()
        )

        symbols = (
            session.query(Symbol)
            .filter(Symbol.run_id == run_id, Symbol.path == path)
            .order_by(Symbol.start_line.asc())
            .limit(max_symbols)
            .all()
        )

        # Read file once
        p = repo_dir / path
        if not p.exists():
            raise HTTPException(status_code=404, detail=f"File not found in repo: {path}")
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()

        def get_lines(a: int, b: int) -> list[str]:
            a = max(1, a)
            b = min(len(lines), b)
            if a > b:
                return []
            return lines[a - 1 : b]

        snippets: list[dict] = []
        total_lines = 0

        # Track included snippet ranges (1-indexed inclusive): (start, end)
        included_ranges: list[tuple[int, int]] = []

        def is_contained(a: int, b: int) -> bool:
            for ia, ib in included_ranges:
                if ia <= a and b <= ib:
                    return True
            return False

        def try_add_snippet(payload: dict, a: int, b: int, chunk: list[str]) -> bool:
            nonlocal total_lines
            if not chunk:
                return False

            # de-dupe: if fully contained in any previous snippet, skip
            if is_contained(a, b):
                return False

            # enforce budget
            if total_lines + len(chunk) > max_total_lines:
                return False

            payload["snippet_start_line"] = a
            payload["snippet_end_line"] = b
            payload["text"] = "\n".join(chunk)

            snippets.append(payload)
            included_ranges.append((a, b))
            total_lines += len(chunk)
            return True

        # 1) Header snippet first
        if include_header and max_total_lines > 0 and len(lines) > 0:
            a = 1
            b = min(len(lines), max(1, header_lines))
            chunk = get_lines(a, b)
            try_add_snippet(
                payload={
                    "name": "__header__",
                    "kind": "header",
                    "start_line": 1,
                    "end_line": b,
                },
                a=a,
                b=b,
                chunk=chunk,
            )

        # 2) Symbol snippets
        for s in symbols:
            a = max(1, s.start_line - context_lines)
            b = min(len(lines), s.end_line + context_lines)
            chunk = get_lines(a, b)

            added = try_add_snippet(
                payload={
                    "name": s.name,
                    "kind": s.kind,
                    "start_line": s.start_line,
                    "end_line": s.end_line,
                },
                a=a,
                b=b,
                chunk=chunk,
            )

            # If we couldn't add due to budget, stop early (keeps behavior predictable)
            if not added and (total_lines >= max_total_lines):
                break

        return {
            "run": {"id": run.id, "repo_url": run.repo_url, "commit_sha": run.commit_sha},
            "file": {
                "path": file_row.path,
                "language": file_row.language,
                "size_bytes": file_row.size_bytes,
            },
            "git_stat": None
            if stat is None
            else {
                "commits": stat.commits,
                "authors": stat.authors,
                "churn": stat.churn,
                "last_modified_at": stat.last_modified_at,
            },
            "symbols_included": len([s for s in snippets if s.get("kind") not in ("header",)]),
            "symbols_requested": len(symbols),
            "total_snippet_lines": total_lines,
            "snippets": snippets,
            "params": {
                "max_symbols": max_symbols,
                "context_lines": context_lines,
                "max_total_lines": max_total_lines,
                "include_header": include_header,
                "header_lines": header_lines,
            },
        }
@app.get("/tools/prompt-text")
def prompt_text(
    run_id: int,
    path: str,
    max_symbols: int = 20,
    context_lines: int = 3,
    max_total_lines: int = 260,
    include_header: bool = True,
    header_lines: int = 80,
):
    with SessionLocal() as session:
        run = session.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
        if not run.repo_dir:
            raise HTTPException(status_code=400, detail="Run has no repo_dir (clone-run not executed)")

        repo_dir = Path(run.repo_dir)

        file_row = (
            session.query(File)
            .filter(File.run_id == run_id, File.path == path)
            .one_or_none()
        )
        if file_row is None:
            raise HTTPException(status_code=404, detail=f"File not found for run_id={run_id}: {path}")

        stat = (
            session.query(GitFileStat)
            .filter(GitFileStat.run_id == run_id, GitFileStat.path == path)
            .one_or_none()
        )

        symbols = (
            session.query(Symbol)
            .filter(Symbol.run_id == run_id, Symbol.path == path)
            .order_by(Symbol.start_line.asc())
            .limit(max_symbols)
            .all()
        )

        p = repo_dir / path
        if not p.exists():
            raise HTTPException(status_code=404, detail=f"File not found in repo: {path}")
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()

        def get_lines(a: int, b: int) -> list[str]:
            a = max(1, a)
            b = min(len(lines), b)
            if a > b:
                return []
            return lines[a - 1 : b]

        included_ranges: list[tuple[int, int]] = []
        total_lines = 0
        snippets: list[dict] = []

        def is_contained(a: int, b: int) -> bool:
            for ia, ib in included_ranges:
                if ia <= a and b <= ib:
                    return True
            return False

        def try_add(name: str, kind: str, start_line: int, end_line: int, a: int, b: int) -> None:
            nonlocal total_lines
            if is_contained(a, b):
                return
            chunk = get_lines(a, b)
            if not chunk:
                return
            if total_lines + len(chunk) > max_total_lines:
                return

            snippets.append(
                {
                    "name": name,
                    "kind": kind,
                    "start_line": start_line,
                    "end_line": end_line,
                    "snippet_start_line": a,
                    "snippet_end_line": b,
                    "text": "\n".join(chunk),
                }
            )
            included_ranges.append((a, b))
            total_lines += len(chunk)

        # header
        if include_header and len(lines) > 0:
            a = 1
            b = min(len(lines), max(1, header_lines))
            try_add("__header__", "header", 1, b, a, b)

        # symbols
        for s in symbols:
            a = max(1, s.start_line - context_lines)
            b = min(len(lines), s.end_line + context_lines)
            before = total_lines
            try_add(s.name, s.kind, s.start_line, s.end_line, a, b)
            # Stop early if we couldn't add due to budget
            if total_lines == before and total_lines >= max_total_lines:
                break

        # Build LLM-ready text
        git_stat_text = "none"
        if stat is not None:
            git_stat_text = (
                f"commits={stat.commits}, authors={stat.authors}, churn={stat.churn}, "
                f"last_modified_at={stat.last_modified_at}"
            )

        symbol_index_lines = []
        for s in symbols:
            symbol_index_lines.append(f"- {s.kind} {s.name} ({s.start_line}-{s.end_line})")

        snippet_blocks = []
        for sn in snippets:
            hdr = (
                f"# {sn['name']} [{sn['kind']}] "
                f"symbol_lines={sn['start_line']}-{sn['end_line']} "
                f"snippet_lines={sn['snippet_start_line']}-{sn['snippet_end_line']}"
            )
            snippet_blocks.append(hdr + "\n" + sn["text"])

        prompt = (
            "You are analyzing a code hotspot.\n"
            "Task:\n"
            "- Explain what this file is doing.\n"
            "- Identify why it might be a hotspot (churn/complexity/testing surface).\n"
            "- Summarize key behaviors.\n"
            "- Suggest refactors or test improvements.\n\n"
            f"Repo: {run.repo_url}\n"
            f"Commit: {run.commit_sha}\n"
            f"Run ID: {run.id}\n"
            f"File: {file_row.path} (language={file_row.language}, size_bytes={file_row.size_bytes})\n"
            f"Git stats: {git_stat_text}\n\n"
            "Symbol index (first N):\n"
            + "\n".join(symbol_index_lines)
            + "\n\n"
            "Snippets:\n\n"
            + "\n\n---\n\n".join(snippet_blocks)
        )

        # Return plain text (FastAPI will serialize as JSON string if not Response;
        # but it's still easy to copy. If you want true text/plain, we can return a Response.)
        return {"prompt": prompt}