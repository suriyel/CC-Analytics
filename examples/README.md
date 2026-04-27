# Examples

Usage examples for external developers and AI Code Agents.

## Prerequisites

- **Python** >= 3.12
- **session_parser** package installed or on `PYTHONPATH`. From the project root:
  ```bash
  # Option A: editable install
  pip install -e .

  # Option B: add src/ to PYTHONPATH (no install needed)
  export PYTHONPATH=src:$PYTHONPATH
  ```
  Each example script also includes a `sys.path.insert` fallback so it can be
  run directly from the repo without any setup.
- **Session data**: a Claude Code `.jsonl` session file (or session directory
  with `subagents/` for example 03).

## Examples

| # | Scenario | File | How to run |
|---|----------|------|------------|
| 1 | Quick start — parse, inspect messages, build tree | [01-quick-start.py](01-quick-start.py) | `python examples/01-quick-start.py path/to/session.jsonl` |
| 2 | Incremental monitoring — track an actively-written session | [02-incremental-monitoring.py](02-incremental-monitoring.py) | `python examples/02-incremental-monitoring.py path/to/session.jsonl` |
| 3 | Sub-agent analysis — discover and inspect nested sub-agent sessions | [03-subagent-analysis.py](03-subagent-analysis.py) | `python examples/03-subagent-analysis.py path/to/session-dir/` |
