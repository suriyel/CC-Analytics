"""Quick start: parse a JSONL session file and inspect messages.

Demonstrates the most common workflow:
  1. Import and initialize SessionParser
  2. Parse a .jsonl file into typed messages
  3. Inspect message types and content blocks
  4. Build and traverse the message tree

Prerequisites:
  - Python >= 3.12
  - session_parser package on sys.path (e.g. ``pip install -e .`` or
    add the ``src/`` directory to PYTHONPATH)
  - A valid Claude Code session .jsonl file

Usage:
    python examples/01-quick-start.py path/to/session.jsonl
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure src/ is importable when running from the project root.
# If session_parser is installed (e.g. pip install -e .), this line is not needed.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from session_parser import (
    AssistantMessage,
    ParseResult,
    SessionParser,
    SystemMessage,
    UserMessage,
)
from session_parser.tree import MessageTree


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python examples/01-quick-start.py <path-to-session.jsonl>")
        sys.exit(1)

    session_path = Path(sys.argv[1])

    # --- 1. Parse the session file ---
    parser = SessionParser()
    result: ParseResult = parser.parse(session_path)

    print(f"Parsed {result.line_count} lines -> {len(result.messages)} messages")
    if result.warnings:
        print(f"  Warnings: {len(result.warnings)}")
        for w in result.warnings[:3]:
            print(f"    Line {w.line_number}: {w.message}")
        if len(result.warnings) > 3:
            print(f"    ... and {len(result.warnings) - 3} more")

    # --- 2. Inspect message types ---
    type_counts: dict[str, int] = {}
    for msg in result.messages:
        type_counts[msg.type] = type_counts.get(msg.type, 0) + 1
    print("\nMessage type breakdown:")
    for msg_type, count in sorted(type_counts.items()):
        print(f"  {msg_type}: {count}")

    # --- 3. Drill into specific message types ---
    print("\n--- User messages ---")
    for msg in result.messages:
        if isinstance(msg, UserMessage):
            # UserMessage.message may have content as a string or list of blocks
            content = msg.message.get("content", "") if msg.message else ""
            preview = str(content)[:80]
            print(f"  [{msg.uuid}] {preview}")

    print("\n--- Assistant messages (content blocks) ---")
    for msg in result.messages:
        if isinstance(msg, AssistantMessage):
            print(f"  [{msg.uuid}] {len(msg.content_blocks)} content block(s)")
            for block in msg.content_blocks:
                # Each block is a typed ContentBlock subclass
                if hasattr(block, "text"):
                    print(f"    text: {block.text[:60]}...")  # type: ignore[union-attr]
                elif hasattr(block, "thinking"):
                    print(f"    thinking: {block.thinking[:60]}...")  # type: ignore[union-attr]
                elif hasattr(block, "name"):
                    print(f"    tool_use: {block.name}")  # type: ignore[union-attr]
                elif hasattr(block, "tool_use_id"):
                    err_flag = " (error)" if block.is_error else ""  # type: ignore[union-attr]
                    print(f"    tool_result: id={block.tool_use_id}{err_flag}")  # type: ignore[union-attr]

    print("\n--- System messages ---")
    for msg in result.messages:
        if isinstance(msg, SystemMessage):
            print(f"  [{msg.uuid}] subtype={msg.subtype} level={msg.level}")

    # --- 4. Build and traverse the message tree ---
    tree: MessageTree = MessageTree.build(result.messages)

    print(f"\nMessage tree:")
    print(f"  Root nodes: {len(tree.roots)}")
    print(f"  Orphan nodes: {len(tree.orphans)}")
    if tree.warnings:
        print(f"  Tree warnings: {len(tree.warnings)}")
        for w in tree.warnings[:3]:
            print(f"    {w}")

    # Walk from each root, printing the chain depth
    for root in tree.roots:
        depth = 0
        current_uuid = root.uuid
        while current_uuid is not None:
            depth += 1
            kids = tree.children.get(current_uuid, [])
            current_uuid = kids[0].uuid if kids else None  # follow first child
        print(f"  Chain from root '{root.uuid}': depth={depth}")


if __name__ == "__main__":
    main()
