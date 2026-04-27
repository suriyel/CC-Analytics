"""Incremental parsing: monitor an actively-written session file.

Demonstrates IncrementalSessionParser for tracking live Claude Code
sessions that are being appended to in real time.

Use case: a dashboard or analytics tool that periodically checks a
session file for new content without re-parsing the entire file each
time.

Prerequisites:
  - Python >= 3.12
  - session_parser package on sys.path (e.g. ``pip install -e .`` or
    add the ``src/`` directory to PYTHONPATH)
  - A valid Claude Code session .jsonl file (can be actively written to)

Usage:
    python examples/02-incremental-monitoring.py path/to/session.jsonl

How it works:
  1. First call to update() performs a full parse and records file state.
  2. Subsequent calls detect whether the file was appended, unchanged,
     or modified in place.
  3. For appends, only the new lines are parsed (efficient).
  4. For non-append changes, a full re-parse is triggered automatically.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from session_parser.incremental import (
    IncrementalResult,
    IncrementalSessionParser,
)


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python examples/02-incremental-monitoring.py <path-to-session.jsonl>")
        sys.exit(1)

    session_path = sys.argv[1]

    # --- 1. Initialize incremental parser ---
    parser = IncrementalSessionParser()

    # --- 2. First update: full parse ---
    print("=== Initial parse ===")
    result: IncrementalResult = parser.update(session_path)
    print(f"  Total messages: {len(result.messages)}")
    print(f"  Full re-parse:  {result.is_full_reparse}")
    print(f"  Line count:     {result.line_count}")
    if result.warnings:
        print(f"  Warnings:       {len(result.warnings)}")

    # --- 3. Poll for changes ---
    # In a real application this would be a loop driven by file-watch
    # events (e.g. watchdog) or a periodic timer.
    poll_count = 3
    interval = 2  # seconds

    for i in range(1, poll_count + 1):
        time.sleep(interval)
        print(f"\n=== Poll #{i} (after {interval}s) ===")

        result = parser.update(session_path)

        if not result.new_messages:
            print("  No new messages.")
        else:
            print(f"  New messages:   {len(result.new_messages)}")
            print(f"  Total messages: {len(result.messages)}")
            print(f"  Full re-parse:  {result.is_full_reparse}")

            # Show a brief summary of each new message
            for msg in result.new_messages:
                preview = f"type={msg.type}, uuid={msg.uuid}"
                print(f"    + {preview}")

    # --- 4. Reset (optional) ---
    # Calling reset() clears internal state; the next update() will
    # perform a full re-parse from scratch.
    print("\n=== Resetting parser ===")
    parser.reset()
    result = parser.update(session_path)
    print(f"  After reset: {len(result.messages)} messages (full re-parse={result.is_full_reparse})")


if __name__ == "__main__":
    main()
