"""NFR-003 tests: Type annotation and documentation completeness.

Test inventory mapping (13 rows, 53.8% negative):
  A  FUNC/happy    — mypy --strict produces zero errors on src/session_parser
  B  FUNC/happy    — check_docstring_coverage reports 100% coverage on src/session_parser
  C  FUNC/error    — missing docstring detected (negative)
  D  FUNC/error    — non-existent source-dir path returns exit code 1 (negative)
  E  BNDRY/edge    — empty directory: total=0, coverage 100%, exit 0
  F  BNDRY/edge    — empty triple-quote docstring counted as missing (negative)
  G  BNDRY/edge    — dunder methods excluded from coverage report
  H  BNDRY/edge    — single item missing out of 10 gives 90% (negative)
  I  FUNC/happy    — all public classes in src/session_parser have docstrings
  J  FUNC/happy    — all public methods in src/session_parser have docstrings
  K  BNDRY/edge    — __init__.py with only imports not counted as needing docstring
  L  FUNC/error    — private symbols (_-prefixed) excluded from report
  M  FUNC/happy    — mypy.ini strict=True means mypy runs strict even without flag
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SRC_DIR = Path(__file__).resolve().parents[2] / "src" / "session_parser"
SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "check_docstring_coverage.py"
MYPY_INI = Path(__file__).resolve().parents[2] / "mypy.ini"


def _run_script(
    source_dir: str | Path,
    *,
    expect_json: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run the docstring coverage script and return the CompletedProcess."""
    cmd = [sys.executable, str(SCRIPT_PATH), "--source-dir", str(source_dir)]
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        cwd=str(SCRIPT_PATH.resolve().parent.parent),
    )


def _run_mypy(
    extra_args: list[str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run mypy on src/session_parser."""
    cmd = [sys.executable, "-m", "mypy", "src/session_parser"]
    if extra_args:
        cmd.extend(extra_args)
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        cwd=str(SRC_DIR.resolve().parent.parent),
    )


def _make_tmp_py_file(
    tmp_path: Path,
    filename: str,
    content: str,
) -> Path:
    """Write a Python file into tmp_path and return its parent dir path."""
    (tmp_path / filename).write_text(textwrap.dedent(content), encoding="utf-8")
    return tmp_path


# ===================================================================
# Test A — FUNC/happy — mypy --strict produces zero errors
# ===================================================================


class TestMypyStrict:
    """Test inventory row A: mypy --strict on src/session_parser succeeds."""

    def test_mypy_strict_zero_errors(self) -> None:
        """Run mypy --strict on src/session_parser; expect exit code 0."""
        result = _run_mypy(["--strict"])
        assert result.returncode == 0, (
            f"mypy --strict reported errors:\n{result.stdout}\n{result.stderr}"
        )


# ===================================================================
# Test M — FUNC/happy — mypy.ini strict=True works without --strict flag
# ===================================================================


class TestMypyIniStrict:
    """Test inventory row M: mypy.ini already has strict=True."""

    def test_mypy_uses_ini_strict_config(self) -> None:
        """mypy runs strict mode from mypy.ini even without --strict flag."""
        assert MYPY_INI.exists(), "mypy.ini must exist at project root"
        ini_content = MYPY_INI.read_text(encoding="utf-8")
        assert "strict = True" in ini_content or "strict=True" in ini_content, (
            "mypy.ini must contain 'strict = True'"
        )
        # Running mypy without --strict should still use strict from ini
        result = _run_mypy()
        assert result.returncode == 0, (
            f"mypy (via ini strict) reported errors:\n{result.stdout}\n{result.stderr}"
        )


# ===================================================================
# Test B — FUNC/happy — check_docstring_coverage reports 100%
# ===================================================================


class TestDocstringCoverageHappy:
    """Test inventory row B: 100% docstring coverage on src/session_parser."""

    def test_coverage_100_pct_on_source(self) -> None:
        """check_docstring_coverage.py reports 100% on src/session_parser."""
        result = _run_script(SRC_DIR)
        assert result.returncode == 0, (
            f"Expected exit code 0 but got {result.returncode}.\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
        data = json.loads(result.stdout)
        assert data["coverage_pct"] == 100.0, (
            f"Expected 100% coverage, got {data['coverage_pct']}%. "
            f"Missing: {data.get('missing', [])}"
        )
        assert data["missing"] == []


# ===================================================================
# Test C — FUNC/error — missing docstring detected
# ===================================================================


class TestMissingDocstringDetected:
    """Test inventory row C: missing docstring on a public function detected."""

    def test_public_function_no_docstring_detected(self, tmp_path: Path) -> None:
        """A public function without docstring appears in 'missing' list."""
        _make_tmp_py_file(
            tmp_path,
            "no_doc.py",
            """\
            def missing_doc_function(x):
                pass
            """,
        )
        result = _run_script(tmp_path)
        assert result.returncode == 1, (
            f"Expected exit code 1 for missing docstring, got {result.returncode}"
        )
        data = json.loads(result.stdout)
        assert data["coverage_pct"] < 100.0
        missing_names = [item["name"] for item in data["missing"]]
        assert "missing_doc_function" in missing_names, (
            f"Expected 'missing_doc_function' in missing, got {missing_names}"
        )


# ===================================================================
# Test D — FUNC/error — non-existent source-dir returns exit code 1
# ===================================================================


class TestNonExistentSourceDir:
    """Test inventory row D: non-existent --source-dir produces exit code 1."""

    def test_nonexistent_dir_returns_1(self, tmp_path: Path) -> None:
        """Passing a non-existent path as --source-dir should exit with code 1."""
        fake_dir = tmp_path / "does_not_exist_abc123"
        result = _run_script(fake_dir)
        assert result.returncode == 1, (
            f"Expected exit code 1 for non-existent dir, got {result.returncode}"
        )


# ===================================================================
# Test E — BNDRY/edge — empty directory: total=0, 100%, exit 0
# ===================================================================


class TestEmptyDirectory:
    """Test inventory row E: empty directory yields total=0, 100%, exit 0."""

    def test_empty_dir_coverage(self, tmp_path: Path) -> None:
        """Empty directory with no .py files gives total=0, coverage 100%."""
        empty_dir = tmp_path / "empty_pkg"
        empty_dir.mkdir()
        result = _run_script(empty_dir)
        assert result.returncode == 0, (
            f"Expected exit 0 for empty dir, got {result.returncode}"
        )
        data = json.loads(result.stdout)
        assert data["total"] == 0
        assert data["coverage_pct"] == 100.0
        assert data["missing"] == []


# ===================================================================
# Test F — BNDRY/edge — empty triple-quote docstring counted as missing
# ===================================================================


class TestEmptyDocstring:
    """Test inventory row F: empty triple-quote docstring counts as missing."""

    def test_empty_triple_quote_docstring_is_missing(self, tmp_path: Path) -> None:
        """A function with only triple quotes (empty) docstring is detected as missing."""
        _make_tmp_py_file(
            tmp_path,
            "empty_doc.py",
            '''\
            def foo():
                """ """
                pass
            ''',
        )
        result = _run_script(tmp_path)
        assert result.returncode == 1, (
            f"Expected exit 1 for empty docstring, got {result.returncode}"
        )
        data = json.loads(result.stdout)
        missing_names = [item["name"] for item in data["missing"]]
        assert "foo" in missing_names, (
            f"Expected 'foo' in missing for empty docstring, got {missing_names}"
        )


# ===================================================================
# Test G — BNDRY/edge — dunder methods excluded from coverage
# ===================================================================


class TestDunderExcluded:
    """Test inventory row G: __init__, __repr__, etc. are not counted."""

    def test_dunder_methods_not_in_missing(self, tmp_path: Path) -> None:
        """Dunder methods without docstrings should not appear in missing."""
        _make_tmp_py_file(
            tmp_path,
            "dunder_mod.py",
            '''\
            class MyClass:
                """A documented class."""

                def __init__(self):
                    pass

                def __repr__(self):
                    return "MyClass()"

                def public_method(self):
                    """Documented public method."""
                    pass
            ''',
        )
        result = _run_script(tmp_path)
        assert result.returncode == 0, (
            f"Expected exit 0 (dunders excluded), got {result.returncode}.\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
        data = json.loads(result.stdout)
        missing_names = [item["name"] for item in data["missing"]]
        assert "__init__" not in missing_names
        assert "__repr__" not in missing_names


# ===================================================================
# Test H — BNDRY/edge — single item missing out of 10 → 90%
# ===================================================================


class TestSingleMissingOutOfTen:
    """Test inventory row H: 10 public items, 1 missing → 90%, exit 1."""

    def test_one_of_ten_missing(self, tmp_path: Path) -> None:
        """Exactly 1 of 10 public items missing docstring yields 90%."""
        lines = []
        for i in range(9):
            lines.append(f'def func_{i}():\n    """Doc for func_{i}."""\n    pass\n')
        # The 10th function has NO docstring
        lines.append("def func_9():\n    pass\n")
        content = "\n".join(lines)
        _make_tmp_py_file(tmp_path, "ten_funcs.py", content)
        result = _run_script(tmp_path)
        assert result.returncode == 1, (
            f"Expected exit 1 for 90% coverage, got {result.returncode}"
        )
        data = json.loads(result.stdout)
        assert data["total"] == 10, f"Expected total=10, got {data['total']}"
        assert len(data["missing"]) == 1, (
            f"Expected 1 missing item, got {len(data['missing'])}"
        )
        assert data["coverage_pct"] == 90.0, (
            f"Expected coverage_pct=90.0, got {data['coverage_pct']}"
        )
        assert data["missing"][0]["name"] == "func_9"


# ===================================================================
# Test I — FUNC/happy — all public classes have docstrings
# ===================================================================


class TestPublicClassesDocstrings:
    """Test inventory row I: all public classes in src/session_parser have docstrings."""

    def test_all_public_classes_have_docstrings(self) -> None:
        """Every public class in src/session_parser/ must have a non-empty docstring."""
        missing: list[str] = []
        for py_file in sorted(SRC_DIR.glob("*.py")):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.iter_child_nodes(tree):
                if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                    doc = ast.get_docstring(node)
                    if not doc:
                        missing.append(f"{py_file.name}:{node.name}")
        assert missing == [], (
            f"Public classes missing docstrings: {missing}"
        )


# ===================================================================
# Test J — FUNC/happy — all public methods have docstrings
# ===================================================================


class TestPublicMethodsDocstrings:
    """Test inventory row J: all public methods in src/session_parser have docstrings."""

    def test_all_public_methods_have_docstrings(self) -> None:
        """Every public method of public classes must have a non-empty docstring."""
        missing: list[str] = []
        for py_file in sorted(SRC_DIR.glob("*.py")):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.iter_child_nodes(tree):
                if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            method_name = item.name
                            # Skip dunder methods and private methods
                            if method_name.startswith("__") or method_name.startswith("_"):
                                continue
                            doc = ast.get_docstring(item)
                            if not doc:
                                missing.append(f"{py_file.name}:{node.name}.{method_name}")
        assert missing == [], (
            f"Public methods missing docstrings: {missing}"
        )


# ===================================================================
# Test K — BNDRY/edge — __init__.py with only imports not counted
# ===================================================================


class TestInitPyImportsOnly:
    """Test inventory row K: __init__.py with only imports → no items to check."""

    def test_init_only_imports_zero_total(self, tmp_path: Path) -> None:
        """An __init__.py with only import statements yields total=0."""
        pkg_dir = tmp_path / "pkg"
        pkg_dir.mkdir()
        (pkg_dir / "__init__.py").write_text(
            "from os import path\nfrom sys import version\n",
            encoding="utf-8",
        )
        result = _run_script(pkg_dir)
        assert result.returncode == 0, (
            f"Expected exit 0 for import-only __init__.py, got {result.returncode}"
        )
        data = json.loads(result.stdout)
        assert data["total"] == 0, (
            f"Expected total=0 for import-only init, got {data['total']}"
        )


# ===================================================================
# Test L — FUNC/error — private symbols excluded from report
# ===================================================================


class TestPrivateSymbolsExcluded:
    """Test inventory row L: _-prefixed symbols are not included in coverage."""

    def test_private_class_not_in_report(self, tmp_path: Path) -> None:
        """A class named _Private should not appear in the coverage report."""
        _make_tmp_py_file(
            tmp_path,
            "priv.py",
            '''\
            class _Private:
                pass

            class Public:
                """Documented public class."""
                pass
            ''',
        )
        result = _run_script(tmp_path)
        assert result.returncode == 0, (
            f"Expected exit 0 (only private has no doc), got {result.returncode}.\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
        data = json.loads(result.stdout)
        # _Private should not appear in total count or missing
        all_names = []
        if "missing" in data:
            all_names = [item["name"] for item in data["missing"]]
        assert "_Private" not in all_names, (
            f"Private class should not appear in report, but found: {all_names}"
        )
        # total should only count Public class (1 item)
        assert data["total"] >= 1


# ===================================================================
# Test (cross-cutting) — all src/session_parser modules pass mypy --strict
# ===================================================================


class TestMypyStrictAllModules:
    """Additional check: every individual module passes mypy --strict."""

    @pytest.mark.parametrize(
        "module",
        [
            "session_parser.models",
            "session_parser.parser",
            "session_parser.reader",
            "session_parser.tree",
            "session_parser.subagent",
            "session_parser.incremental",
        ],
    )
    def test_mypy_strict_per_module(self, module: str) -> None:
        """Each individual module passes mypy --strict."""
        result = subprocess.run(
            [sys.executable, "-m", "mypy", "-p", module, "--strict"],
            capture_output=True,
            text=True,
            cwd=str(SRC_DIR.resolve().parent.parent),
        )
        assert result.returncode == 0, (
            f"mypy --strict failed for {module}:\n{result.stdout}\n{result.stderr}"
        )
