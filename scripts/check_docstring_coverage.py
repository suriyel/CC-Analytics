"""Check docstring coverage for public Python symbols.

Scans a source directory for public functions, classes, and methods
that are missing docstrings. Outputs a JSON report to stdout.

Usage:
    python check_docstring_coverage.py --source-dir <path>

Exit codes:
    0 — 100% docstring coverage
    1 — incomplete coverage or invalid arguments
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path
from typing import TypedDict


class MissingItem(TypedDict):
    """A public symbol missing a docstring."""

    name: str
    file: str
    line: int


class CoverageReport(TypedDict):
    """Summary of docstring coverage for a source tree."""

    total: int
    missing: list[MissingItem]
    coverage_pct: float


_DocstringNode = ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef


def _collect_public_nodes(
    tree: ast.Module,
) -> list[tuple[str, int, _DocstringNode]]:
    """Return (name, line, node) for every public symbol in an AST module.

    The returned AST node is the actual ClassDef/FunctionDef/AsyncFunctionDef,
    so callers can inspect its docstring directly without re-walking the tree.
    """
    items: list[tuple[str, int, _DocstringNode]] = []
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            items.append((node.name, node.lineno, node))
            for child in node.body:
                if (
                    isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and not child.name.startswith("_")
                ):
                    items.append((child.name, child.lineno, child))
        elif (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and not node.name.startswith("_")
        ):
            items.append((node.name, node.lineno, node))
    return items


def check_docstring_coverage(source_dir: Path) -> CoverageReport:
    """Scan *source_dir* for public symbols missing docstrings.

    Args:
        source_dir: Directory containing Python source files.

    Returns:
        A CoverageReport with total count, missing list, and percentage.

    Raises:
        FileNotFoundError: If *source_dir* does not exist.
    """
    if not source_dir.exists():
        raise FileNotFoundError(f"Source directory does not exist: {source_dir}")

    missing: list[MissingItem] = []
    total = 0

    py_files = sorted(source_dir.glob("*.py"))
    for py_file in py_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        public_nodes = _collect_public_nodes(tree)
        total += len(public_nodes)

        for name, lineno, node in public_nodes:
            if not ast.get_docstring(node):
                missing.append(
                    {"name": name, "file": py_file.name, "line": lineno}
                )

    coverage_pct = 100.0 if total == 0 else round((total - len(missing)) / total * 100, 1)

    return CoverageReport(
        total=total,
        missing=missing,
        coverage_pct=coverage_pct,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point.

    Args:
        argv: Command-line arguments (defaults to sys.argv[1:]).

    Returns:
        Exit code: 0 for full coverage, 1 otherwise.
    """
    parser = argparse.ArgumentParser(
        description="Check docstring coverage for public Python symbols."
    )
    parser.add_argument(
        "--source-dir",
        required=True,
        type=Path,
        help="Directory containing Python source files to check.",
    )
    args = parser.parse_args(argv)
    source_dir: Path = args.source_dir

    if not source_dir.exists():
        print(
            json.dumps(
                {"error": f"Source directory does not exist: {source_dir}"},
            )
        )
        return 1

    report = check_docstring_coverage(source_dir)
    print(json.dumps(report))
    return 0 if report["coverage_pct"] == 100.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
