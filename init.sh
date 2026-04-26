#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

# ── session-parser Environment Bootstrap ──────────────────────────────
# Idempotent: safe to re-run at any time.
# Runtime : Python >=3.12  (design doc §1.4)
# Test    : pytest  >=8.0,<9.0
# Coverage: pytest-cov
# Type ck : mypy    >=1.10,<2.0
# Env mgr : venv (stdlib — zero external dependencies)

PYTHON_MIN_MAJOR=3
PYTHON_MIN_MINOR=12
VENV_DIR=".venv"

echo "=== session-parser Environment Bootstrap (venv) ==="

# ── Step 1: Detect Python >= 3.12 ────────────────────────────────────
PYTHON_BIN=""
for candidate in "python3.12" "python3.13" "python3.14" "python3" "python"; do
    if command -v "$candidate" &>/dev/null; then
        PY_VER=$("$candidate" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
        PY_MAJOR=$(echo "$PY_VER" | cut -d. -f1)
        PY_MINOR=$(echo "$PY_VER" | cut -d. -f2)
        if [ "$PY_MAJOR" -gt "$PYTHON_MIN_MAJOR" ] 2>/dev/null || \
           { [ "$PY_MAJOR" -eq "$PYTHON_MIN_MAJOR" ] && [ "$PY_MINOR" -ge "$PYTHON_MIN_MINOR" ]; } 2>/dev/null; then
            PYTHON_BIN="$candidate"
            break
        fi
    fi
done

if [ -z "$PYTHON_BIN" ]; then
    echo "ERROR: Python >= ${PYTHON_MIN_MAJOR}.${PYTHON_MIN_MINOR} not found."
    echo "Install Python 3.12+: https://www.python.org/downloads/"
    exit 1
fi

PY_VER=$($PYTHON_BIN -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "Found Python ${PY_VER} at $(command -v "$PYTHON_BIN")"

# ── Step 2: Create virtual environment (idempotent) ──────────────────
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment in ${VENV_DIR}/ ..."
    $PYTHON_BIN -m venv "$VENV_DIR"
else
    echo "Virtual environment '${VENV_DIR}' already exists — reusing."
fi

# ── Step 3: Activate ─────────────────────────────────────────────────
source "${VENV_DIR}/bin/activate"

# ── Step 4: Upgrade pip ──────────────────────────────────────────────
pip install --upgrade pip --quiet

# ── Step 5: Install project dependencies ─────────────────────────────
# session-parser has zero runtime dependencies (design doc §1.4).
# Install in editable mode if pyproject.toml / setup.py exists.
if [ -f "pyproject.toml" ]; then
    echo "Installing project in editable mode ..."
    pip install -e . --quiet
elif [ -f "requirements.txt" ]; then
    echo "Installing from requirements.txt ..."
    pip install -r requirements.txt --quiet
fi

# ── Step 6: Install dev tools (version-pinned per design doc §1.4) ───
echo "Installing dev tools ..."
pip install                              \
    "pytest>=8.0,<9.0"                   \
    "pytest-cov"                         \
    "mypy>=1.10,<2.0"                    \
    --quiet

# ── Step 7: Verify ───────────────────────────────────────────────────
echo ""
echo "=== Environment Check ==="
echo "python:   $(python --version)"
echo "pip:      $(pip --version)"
echo "pytest:   $(pytest --version 2>&1 | head -1)"
echo "pytest-cov: $(python -c 'import pytest_cov; print(pytest_cov.__version__)' 2>/dev/null || echo 'installed')"
echo "mypy:     $(mypy --version 2>&1 | head -1)"
echo ""
echo "Environment ready.  Activate with:  source ${VENV_DIR}/bin/activate"
