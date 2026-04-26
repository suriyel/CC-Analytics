"""JSONL reader with fault tolerance and streaming support.

Provides JsonlReader with read() and read_from() generator methods
for line-by-line JSONL parsing per Feature #1 design.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator

if TYPE_CHECKING:
    from session_parser.models import TypeRegistry

from session_parser.models import create_default_registry


class JsonlReader:
    """Streaming JSONL reader yielding (line_number, message_or_none, warning_or_none)."""

    def __init__(self, type_registry: TypeRegistry | None = None) -> None:
        self._registry = type_registry if type_registry is not None else create_default_registry()

    def read(self, path: Path) -> Iterator[tuple[int, object | None, str | None]]:
        """Read a JSONL file line by line.

        Yields (line_number, BaseMessage | None, warning_string | None).
        Empty lines are skipped.
        Truncated/malformed JSON lines yield (line_no, None, warning).
        """
        yield from self._read_lines(path, offset=0)

    def read_from(
        self, path: Path, offset: int = 0
    ) -> Iterator[tuple[int, object | None, str | None]]:
        """Read a JSONL file starting from a byte offset.

        Seeks to offset before reading. Otherwise behaves identically to read().
        """
        yield from self._read_lines(path, offset=offset)

    def _read_lines(
        self, path: Path, offset: int
    ) -> Iterator[tuple[int, object | None, str | None]]:
        """Core line-reading loop shared by read() and read_from()."""
        # Let FileNotFoundError propagate naturally
        with path.open("r", encoding="utf-8") as f:
            if offset:
                f.seek(offset)
            line_number = 0
            for line in f:
                line_number += 1
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    raw: dict[str, Any] = json.loads(stripped)
                except json.JSONDecodeError as e:
                    yield (line_number, None, f"Line {line_number}: {e.msg}")
                    continue
                msg = self._registry.deserialize(raw)
                yield (line_number, msg, None)
