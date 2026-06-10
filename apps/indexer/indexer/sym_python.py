from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExtractedSymbol:
    path: str
    name: str
    kind: str  # "function" | "class"
    start_line: int
    end_line: int


class _SymbolVisitor(ast.NodeVisitor):
    def __init__(self, rel_path: str) -> None:
        self.rel_path = rel_path
        self.symbols: list[ExtractedSymbol] = []

    def _add(self, node: ast.AST, name: str, kind: str) -> None:
        start = getattr(node, "lineno", 1)
        end = getattr(node, "end_lineno", None) or start
        self.symbols.append(
            ExtractedSymbol(
                path=self.rel_path,
                name=name,
                kind=kind,
                start_line=int(start),
                end_line=int(end),
            )
        )

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._add(node, node.name, "function")
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._add(node, node.name, "function")
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._add(node, node.name, "class")
        self.generic_visit(node)


def extract_python_symbols(repo_dir: Path, rel_path: str) -> list[ExtractedSymbol]:
    p = repo_dir / rel_path
    text = p.read_text(encoding="utf-8", errors="replace")

    # Parse as Python source
    tree = ast.parse(text, filename=rel_path)

    v = _SymbolVisitor(rel_path)
    v.visit(tree)
    return v.symbols