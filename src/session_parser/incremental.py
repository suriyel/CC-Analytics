"""Incremental append parsing for JSONL session files.

Tracks file byte offset, line count, and file size to detect change
type — pure-append triggers incremental parse, non-append (modify/delete)
triggers full re-parse. Satisfies FR-008.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from session_parser.models import (
    BaseMessage,
    ParseResult,
    ParseWarning,
    TypeRegistry,
    UnknownMessage,
)
from session_parser.parser import SessionParser

logger = logging.getLogger(__name__)


@dataclass(slots=True, kw_only=True)
class IncrementalResult(ParseResult):
    """Result of an incremental (or full re-) parse operation.

    Inherits messages, warnings, line_count from ParseResult.
    Adds is_full_reparse flag and new_messages list.
    """

    is_full_reparse: bool = False
    new_messages: list[BaseMessage] = field(default_factory=list)


class IncrementalSessionParser(SessionParser):
    """Session parser that incrementally parses newly appended lines.

    Tracks internal state (_offset, _line_count, _file_size, _path)
    to detect file changes and only parse new content when possible.
    """

    def __init__(self, type_registry: TypeRegistry | None = None) -> None:
        super().__init__(type_registry=type_registry)
        self._offset: int = 0
        self._line_count: int = 0
        self._file_size: int = 0
        self._path: Path | None = None
        self._messages: list[BaseMessage] = []
        self._warnings: list[ParseWarning] = []

    def update(self, path: str | Path) -> IncrementalResult:
        """Update the parse with the current file state.

        On first call (or after reset), performs a full parse.
        On subsequent calls, detects change type and either returns
        empty result (unchanged), does incremental parse (appended),
        or full re-parse (modified).

        Raises FileNotFoundError if path does not exist or is not a file.
        """
        if path is None:
            raise FileNotFoundError(f"No such file: {path}")
        p = Path(path)
        # Reject empty string, directories, and non-existent paths
        if not str(path) or not p.is_file():
            raise FileNotFoundError(f"No such file: {path}")

        # Path change detection — auto-reset if different file
        if self._path is not None and self._path != p:
            self.reset()

        # First call or after reset — full parse
        if self._file_size == 0:
            return self._full_reparse(p)

        change = self._detect_change(p)

        if change == "unchanged":
            return IncrementalResult(
                messages=list(self._messages),
                warnings=list(self._warnings),
                line_count=self._line_count,
                is_full_reparse=False,
                new_messages=[],
            )
        elif change == "appended":
            return self._incremental_parse(p)
        else:
            # "modified" — size decreased or unexpected change
            logger.warning(
                "File %s modified (non-append change detected), "
                "triggering full re-parse",
                p,
            )
            return self._full_reparse(p)

    def reset(self) -> None:
        """Reset all internal state to initial values."""
        self._offset = 0
        self._line_count = 0
        self._file_size = 0
        self._path = None
        self._messages = []
        self._warnings = []

    def _detect_change(self, path: Path) -> str:
        """Detect what kind of change occurred since last parse.

        Returns "unchanged", "appended", or "modified".
        """
        current_size = path.stat().st_size
        if current_size == self._file_size:
            return "unchanged"
        elif current_size > self._file_size:
            return "appended"
        else:
            return "modified"

    def _full_reparse(self, path: Path) -> IncrementalResult:
        """Perform a full re-parse of the file via parent SessionParser.parse().

        Updates all internal state after parsing.
        """
        result = self.parse(path)
        current_size = path.stat().st_size

        # Collect all messages and warnings
        self._messages = list(result.messages)
        self._warnings = list(result.warnings)
        self._path = path
        self._file_size = current_size
        self._line_count = result.line_count
        self._offset = current_size

        return IncrementalResult(
            messages=list(self._messages),
            warnings=list(self._warnings),
            line_count=self._line_count,
            is_full_reparse=True,
            new_messages=list(self._messages),
        )

    def _incremental_parse(self, path: Path) -> IncrementalResult:
        """Incrementally parse only the newly appended content.

        Uses self._reader.read_from(path, offset) to read from the
        current byte offset. Appends new messages/warnings to internal
        state and updates offset/line_count/file_size.
        """
        new_messages: list[BaseMessage] = []
        new_warnings: list[ParseWarning] = []
        new_line_count = 0

        for line_no, msg, warning in self._reader.read_from(
            path, offset=self._offset
        ):
            new_line_count += 1
            if isinstance(msg, BaseMessage):
                new_messages.append(msg)
                self._collect_msg_warnings(msg, line_no, new_warnings)
            elif warning is not None:
                new_warnings.append(
                    ParseWarning(line_number=line_no, message=warning)
                )

        # Update internal state
        current_size = path.stat().st_size
        self._messages.extend(new_messages)
        self._warnings.extend(new_warnings)
        self._line_count += new_line_count
        self._file_size = current_size
        self._offset = current_size
        self._path = path

        return IncrementalResult(
            messages=list(self._messages),
            warnings=list(self._warnings),
            line_count=self._line_count,
            is_full_reparse=False,
            new_messages=new_messages,
        )

    @staticmethod
    def _collect_msg_warnings(
        msg: BaseMessage,
        line_no: int,
        warnings: list[ParseWarning],
    ) -> None:
        """Collect warnings associated with a parsed message.

        Gathers content-block warnings (from AssistantMessage._content_warnings)
        and unknown-type warnings into the provided list.
        """
        if hasattr(msg, "_content_warnings") and msg._content_warnings:
            for w in msg._content_warnings:
                warnings.append(ParseWarning(line_number=line_no, message=w))
        if isinstance(msg, UnknownMessage):
            warnings.append(
                ParseWarning(
                    line_number=line_no,
                    message=f"Unknown message type: {msg.raw_type!r}",
                )
            )
