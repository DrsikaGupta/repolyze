from __future__ import annotations

import sys
from pathlib import Path

from .db import Base, engine, SessionLocal
from .models import Run
from .repo import clone_repo, get_head_sha
from .filescan import iter_files
from .models import Run, File
from .gitstats import compute_git_file_stats
from .models import GitFileStat
from .sym_python import extract_python_symbols
from .models import Symbol

def usage() -> None:
    print("Usage:")
    print("  python -m apps.indexer.indexer init-db")
    print("  python -m apps.indexer.indexer create-run <repo_url>")
    print("  python -m apps.indexer.indexer clone-run <run_id>")
    print("  python -m apps.indexer.indexer index-files <run_id>")
    print("  python -m apps.indexer.indexer git-stats <run_id>")
    print("  python -m apps.indexer.indexer extract-symbols <run_id>")

def main() -> int:
    if len(sys.argv) < 2:
        usage()
        return 2

    cmd = sys.argv[1]

    if cmd == "init-db":
        Base.metadata.create_all(bind=engine)
        print("Initialized DB.")
        return 0

    if cmd == "create-run":
        if len(sys.argv) < 3:
            usage()
            return 2
        repo_url = sys.argv[2]

        Base.metadata.create_all(bind=engine)
        with SessionLocal() as session:
            run = Run(repo_url=repo_url, status="created")
            session.add(run)
            session.commit()
            session.refresh(run)
            print(f"Created run id={run.id} repo_url={run.repo_url}")
        return 0

    if cmd == "clone-run":
        if len(sys.argv) < 3:
            usage()
            return 2
        run_id = int(sys.argv[2])

        Base.metadata.create_all(bind=engine)
        with SessionLocal() as session:
            run = session.get(Run, run_id)
            if run is None:
                print(f"Run {run_id} not found")
                return 1

            project_root = Path(__file__).resolve().parents[3]
            repo_dir = project_root / "data" / "repos" / str(run.id)

            clone_repo(run.repo_url, repo_dir)
            sha = get_head_sha(repo_dir)

            run.repo_dir = str(repo_dir)
            run.commit_sha = sha
            run.status = "cloned"
            session.commit()

            print(f"Cloned run id={run.id}")
            print(f"  repo_dir={run.repo_dir}")
            print(f"  commit_sha={run.commit_sha}")
        return 0
    if cmd == "index-files":
        if len(sys.argv) < 3:
            usage()
            return 2
        run_id = int(sys.argv[2])

        Base.metadata.create_all(bind=engine)
        with SessionLocal() as session:
            run = session.get(Run, run_id)
            if run is None:
                print(f"Run {run_id} not found")
                return 1
            if not run.repo_dir:
                print("Run has no repo_dir. Did you run clone-run?")
                return 1

            
            repo_dir = Path(run.repo_dir)

            infos = iter_files(repo_dir)

            # clear existing files for this run (idempotent)
            session.query(File).filter(File.run_id == run.id).delete()

            session.add_all(
                File(
                    run_id=run.id,
                    path=i.rel_path,
                    language=i.language,
                    size_bytes=i.size_bytes,
                )
                for i in infos
            )

            run.status = "files_indexed"
            session.commit()

            print(f"Indexed {len(infos)} files for run id={run.id}")
        return 0
    if cmd == "git-stats":
        if len(sys.argv) < 3:
            usage()
            return 2
        run_id = int(sys.argv[2])

        Base.metadata.create_all(bind=engine)
        with SessionLocal() as session:
            run = session.get(Run, run_id)
            if run is None:
                print(f"Run {run_id} not found")
                return 1
            if not run.repo_dir:
                print("Run has no repo_dir. Did you run clone-run?")
                return 1

            repo_dir = Path(run.repo_dir)

            stats = compute_git_file_stats(repo_dir)

            # clear existing stats for idempotency
            session.query(GitFileStat).filter(GitFileStat.run_id == run.id).delete()

            rows = []
            for path, agg in stats.items():
                rows.append(
                    GitFileStat(
                        run_id=run.id,
                        path=path,
                        commits=agg.commits,
                        authors=len(agg.authors or set()),
                        churn=agg.churn,
                        last_modified_at=agg.last_modified_at,
                    )
                )

            session.add_all(rows)
            run.status = "git_stats_indexed"
            session.commit()

            print(f"Indexed git stats for {len(rows)} files (run id={run.id})")
        return 0
    if cmd == "extract-symbols":
        if len(sys.argv) < 3:
            usage()
            return 2
        run_id = int(sys.argv[2])

        Base.metadata.create_all(bind=engine)
        with SessionLocal() as session:
            run = session.get(Run, run_id)
            if run is None:
                print(f"Run {run_id} not found")
                return 1
            if not run.repo_dir:
                print("Run has no repo_dir. Did you run clone-run?")
                return 1

            repo_dir = Path(run.repo_dir)

            py_files = (
                session.query(File)
                .filter(File.run_id == run_id)
                .filter(File.language == "python")
                .all()
            )
            print(f"Python files found: {len(py_files)}")
            session.query(Symbol).filter(Symbol.run_id == run_id).delete()
            """
            total = 0
            for f in py_files:
                try:
                    syms = extract_python_symbols(repo_dir, f.path)
                except Exception:
                    continue

                for s in syms:
                    session.add(
                        Symbol(
                            run_id=run_id,
                            path=s.path,
                            name=s.name,
                            kind=s.kind,
                            start_line=s.start_line,
                            end_line=s.end_line,
                        )
                    )
                total += len(syms)
            """
            failed = 0
            total = 0
            for f in py_files:
                try:
                    syms = extract_python_symbols(repo_dir, f.path)
                except Exception as e:
                    failed += 1
                    if failed <= 3:
                        print(f"Failed to parse {f.path}: {type(e).__name__}: {e}")
                    continue

                for s in syms:
                    session.add(
                        Symbol(
                            run_id=run_id,
                            path=s.path,
                            name=s.name,
                            kind=s.kind,
                            start_line=s.start_line,
                            end_line=s.end_line,
                        )
                    )
                
                total += len(syms)

            print(f"Parse failures: {failed}/{len(py_files)}")
            run.status = "symbols_extracted"
            session.commit()
            print(f"Extracted {total} python symbols (run id={run_id})")
        return 0

    usage()
    return 2

if __name__ == "__main__":
    raise SystemExit(main())