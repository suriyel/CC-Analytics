"""Top-level SessionParser orchestrating JsonlReader and TypeRegistry.

Provides SessionParser.parse(path) returning ParseResult per Feature #1 design.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from session_parser.models import (
    ParseResult,
    ParseWarning,
    TypeRegistry,
    UnknownMessage,
    create_default_registry,
)
from session_parser.reader import JsonlReader

if TYPE_CHECKING:
    from session_parser.subagent import SubagentResolver, SubagentSession


class SessionParser:
    """Top-level JSONL session parser.

    Orchestrates JsonlReader for line-by-line reading and TypeRegistry
    for typed message deserialization.
    """

    def __init__(self, type_registry: TypeRegistry | None = None) -> None:
        self._registry = type_registry if type_registry is not None else create_default_registry()
        self._reader = JsonlReader(type_registry=self._registry)
        self._session_dir: Path | None = None
        self._subagent_resolver: SubagentResolver | None = None

    def parse(self, path: str | Path) -> ParseResult:
        """Parse a JSONL session file.

        Returns ParseResult with messages, warnings, and line_count.
        Raises FileNotFoundError if path does not exist.
        """
        p = Path(path)
        # Normalize empty string / "." to trigger FileNotFoundError
        if not str(path) or not p.is_file():
            if not p.exists() or p.is_dir():
                raise FileNotFoundError(f"No such file: {path}")

        # Track session_dir for subagent resolution (Feature #4, IAPI-006)
        self._session_dir = p.parent

        messages: list[Any] = []
        warnings: list[ParseWarning] = []
        line_count = 0

        for line_no, msg, warning in self._reader.read(p):
            line_count = line_no
            if msg is not None:
                messages.append(msg)
                # Collect content block warnings from AssistantMessage
                if hasattr(msg, "_content_warnings") and msg._content_warnings:
                    for w in msg._content_warnings:
                        warnings.append(
                            ParseWarning(
                                line_number=line_no,
                                message=w,
                            )
                        )
                # Warn on unknown message type
                if isinstance(msg, UnknownMessage):
                    warnings.append(
                        ParseWarning(
                            line_number=line_no,
                            message=f"Unknown message type: {msg.raw_type!r}",
                        )
                    )
            elif warning is not None:
                warnings.append(
                    ParseWarning(
                        line_number=line_no,
                        message=warning,
                    )
                )

        return ParseResult(
            messages=messages,
            warnings=warnings,
            line_count=line_count,
        )

    @property
    def subagents(self) -> list[SubagentSession]:
        """Return sub-agent sessions for the last parsed session (IAPI-006).

        Requires ``parse()`` to have been called first.  Returns an empty
        list when ``parse()`` has not been called.
        """
        if self._session_dir is None:
            return []

        from session_parser.subagent import SubagentResolver

        if self._subagent_resolver is None:
            self._subagent_resolver = SubagentResolver()
        return self._subagent_resolver.resolve(self._session_dir)
