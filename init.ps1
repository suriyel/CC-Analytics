$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# ── session-parser Environment Bootstrap ──────────────────────────────
# Idempotent: safe to re-run at any time.
# Runtime : Python >=3.12  (design doc §1.4)
# Test    : pytest  >=8.0,<9.0
# Coverage: pytest-cov
# Type ck : mypy    >=1.10,<2.0
# Env mgr : venv (stdlib — zero external dependencies)

$PythonMinMajor = 3
$PythonMinMinor = 12
$VenvDir = ".venv"

Write-Host "=== session-parser Environment Bootstrap (venv) ==="

# ── Step 1: Detect Python >= 3.12 ────────────────────────────────────
$PythonBin = $null
$candidates = @("python3.12", "python3.13", "python3.14", "python3", "python", "py")
foreach ($candidate in $candidates) {
    if (Get-Command $candidate -ErrorAction SilentlyContinue) {
        try {
            $verOutput = & $candidate -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
            $parts = $verOutput.Trim() -split '\.'
            $major = [int]$parts[0]
            $minor = [int]$parts[1]
            if ($major -gt $PythonMinMajor -or ($major -eq $PythonMinMajor -and $minor -ge $PythonMinMinor)) {
                $PythonBin = $candidate
                break
            }
        } catch {
            continue
        }
    }
}

if (-not $PythonBin) {
    Write-Error "Python >= ${PythonMinMajor}.${PythonMinMinor} not found. Install from https://www.python.org/downloads/"
    exit 1
}

$PyVer = & $PythonBin -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
$PyPath = (Get-Command $PythonBin).Source
Write-Host "Found Python $PyVer at $PyPath"

# ── Step 2: Create virtual environment (idempotent) ──────────────────
if (-not (Test-Path $VenvDir)) {
    Write-Host "Creating virtual environment in $VenvDir/ ..."
    & $PythonBin -m venv $VenvDir
} else {
    Write-Host "Virtual environment '$VenvDir' already exists -- reusing."
}

# ── Step 3: Activate ─────────────────────────────────────────────────
& "$VenvDir\Scripts\Activate.ps1"

# ── Step 4: Upgrade pip ──────────────────────────────────────────────
pip install --upgrade pip --quiet

# ── Step 5: Install project dependencies ─────────────────────────────
# session-parser has zero runtime dependencies (design doc §1.4).
if (Test-Path "pyproject.toml") {
    Write-Host "Installing project in editable mode ..."
    pip install -e . --quiet
} elseif (Test-Path "requirements.txt") {
    Write-Host "Installing from requirements.txt ..."
    pip install -r requirements.txt --quiet
}

# ── Step 6: Install dev tools (version-pinned per design doc §1.4) ───
Write-Host "Installing dev tools ..."
pip install `
    "pytest>=8.0,<9.0" `
    "pytest-cov" `
    "mypy>=1.10,<2.0" `
    --quiet

# ── Step 7: Verify ───────────────────────────────────────────────────
Write-Host ""
Write-Host "=== Environment Check ==="
Write-Host "python:   $(python --version)"
Write-Host "pip:      $(pip --version)"
$pytestVer = (pytest --version 2>&1 | Select-Object -First 1)
Write-Host "pytest:   $pytestVer"
$pytestCovVer = (python -c "import pytest_cov; print(pytest_cov.__version__)" 2>$null)
if ($pytestCovVer) {
    Write-Host "pytest-cov: $pytestCovVer"
} else {
    Write-Host "pytest-cov: installed"
}
$mypyVer = (mypy --version 2>&1 | Select-Object -First 1)
Write-Host "mypy:     $mypyVer"
Write-Host ""
Write-Host "Environment ready.  Activate with:  & $VenvDir\Scripts\Activate.ps1"
