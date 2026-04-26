"""Shared test fixtures for Feature #1 tests."""

from pathlib import Path

import pytest


FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    """Return path to the test fixtures directory."""
    return FIXTURES_DIR


@pytest.fixture
def fixture_path():
    """Return a helper function to resolve fixture file paths."""

    def _resolve(name: str) -> Path:
        p = FIXTURES_DIR / name
        assert p.exists(), f"Fixture file not found: {p}"
        return p

    return _resolve
