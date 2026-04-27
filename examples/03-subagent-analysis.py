"""Sub-agent analysis: parse a session with nested sub-agent sessions.

Demonstrates the SubagentResolver API for discovering and parsing
sub-agent sessions stored in the ``subagents/`` subdirectory of a
Claude Code session directory.

Use case: analyzing tool call chains that spawn child agents,
such as when Claude Code delegates work to sub-agents via the
Task/Agent tools.

Prerequisites:
  - Python >= 3.12
  - session_parser package on sys.path (e.g. ``pip install -e .`` or
    add the ``src/`` directory to PYTHONPATH)
  - A Claude Code session directory containing:
      - A main .jsonl file
      - A subagents/ subdirectory with .jsonl files (and optional
        .meta.json sidecar files)

Expected directory layout:
    session-dir/
    ├── session.jsonl          <-- main session
    └── subagents/
        ├── sub-session-a.jsonl
        ├── sub-session-a.meta.json   <-- optional metadata
        └── sub-session-b.jsonl

Usage:
    python examples/03-subagent-analysis.py path/to/session-dir
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from session_parser import SessionParser
from session_parser.subagent import SubagentMeta, SubagentSession


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python examples/03-subagent-analysis.py <path-to-session-dir>")
        sys.exit(1)

    session_dir = Path(sys.argv[1])

    # --- 1. Find the main session file ---
    # Claude Code sessions are stored as .jsonl in the session directory.
    jsonl_files = sorted(session_dir.glob("*.jsonl"))
    if not jsonl_files:
        print(f"No .jsonl files found in {session_dir}")
        sys.exit(1)

    main_session = jsonl_files[0]
    print(f"Main session: {main_session.name}")

    # --- 2. Parse the main session ---
    parser = SessionParser()
    result = parser.parse(main_session)
    print(f"  Messages: {len(result.messages)}")
    if result.warnings:
        print(f"  Warnings: {len(result.warnings)}")

    # --- 3. Discover and parse sub-agent sessions ---
    # The subagents property uses SubagentResolver internally.
    # It returns an empty list if no subagents/ directory exists.
    subagents: list[SubagentSession] = parser.subagents

    print(f"\nSub-agent sessions: {len(subagents)}")

    for sub in subagents:
        print(f"\n  Sub-agent: {sub.session_id}")
        print(f"    File:    {sub.file_path.name}")
        print(f"    Messages: {len(sub.messages)}")

        # --- 4. Inspect sub-agent metadata (from .meta.json) ---
        meta: SubagentMeta | None = sub.meta
        if meta is not None:
            print(f"    Agent type:    {meta.agent_type}")
            print(f"    Description:   {meta.description}")
        else:
            print("    (no .meta.json sidecar)")

        # --- 5. Inspect the sub-agent's message tree ---
        tree = sub.tree
        print(f"    Tree roots:    {len(tree.roots)}")
        print(f"    Tree orphans:  {len(tree.orphans)}")

        # Show the chain depth for each root in the sub-agent tree
        for root in tree.roots:
            depth = 0
            current_uuid = root.uuid
            while current_uuid is not None:
                depth += 1
                kids = tree.children.get(current_uuid, [])
                current_uuid = kids[0].uuid if kids else None
            print(f"      Chain '{root.uuid}': depth={depth}")

        # List message types in the sub-agent
        sub_type_counts: dict[str, int] = {}
        for msg in sub.messages:
            sub_type_counts[msg.type] = sub_type_counts.get(msg.type, 0) + 1
        print(f"    Types: {dict(sorted(sub_type_counts.items()))}")


if __name__ == "__main__":
    main()
