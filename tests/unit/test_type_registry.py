"""Unit tests for TypeRegistry and boundary conditions.

Test inventory: T32, T33, T35, T36, T37, T38
Traces to: Boundary Conditions, Interface Contract, Design Alignment
"""

from pathlib import Path

import pytest

from session_parser import (
    SessionParser,
    TypeRegistry,
    JsonlReader,
    ParseResult,
    UserMessage,
)


# ---------------------------------------------------------------------------
# T32 — Boundary Conditions offset: read_from with offset=file_size
# ---------------------------------------------------------------------------


class TestT32ReadFromOffsetAtFileSize:
    """JsonlReader.read_from(path, offset=file_size) → 0 lines yielded."""

    def test_zero_lines_yielded(self, fixture_path) -> None:
        """Yields nothing when offset equals file size."""
        reader = JsonlReader()
        p = fixture_path("valid_3lines.jsonl")
        file_size = p.stat().st_size
        results = list(reader.read_from(p, offset=file_size))
        assert len(results) == 0

    def test_empty_iterator(self, fixture_path) -> None:
        """Returns empty iterator, not exception."""
        reader = JsonlReader()
        p = fixture_path("valid_3lines.jsonl")
        file_size = p.stat().st_size
        results = list(reader.read_from(p, offset=file_size))
        assert results == []


# ---------------------------------------------------------------------------
# T33 — Boundary Conditions raw dict: deserialize with minimal dict
# ---------------------------------------------------------------------------


class TestT33MinimalRawDict:
    """TypeRegistry.deserialize({"type": "user"}) — only type key → defaults None."""

    def test_user_message_created(self) -> None:
        """UserMessage is created even with only type field."""
        registry = TypeRegistry()
        msg = registry.deserialize({"type": "user"})
        assert isinstance(msg, UserMessage)

    def test_optional_fields_default_none(self) -> None:
        """All optional fields default to None."""
        registry = TypeRegistry()
        msg = registry.deserialize({"type": "user"})
        assert isinstance(msg, UserMessage)
        assert msg.uuid is None
        assert msg.parent_uuid is None
        assert msg.timestamp is None
        assert msg.session_id is None


# ---------------------------------------------------------------------------
# T35 — JsonlReader.read with non-existent file
# ---------------------------------------------------------------------------


class TestT35ReaderNonExistentFile:
    """JsonlReader.read(nonexistent path) → FileNotFoundError."""

    def test_file_not_found(self) -> None:
        reader = JsonlReader()
        with pytest.raises(FileNotFoundError):
            list(reader.read(Path("/nonexistent/path/file.jsonl")))


# ---------------------------------------------------------------------------
# T36 — JsonlReader.read_from with non-existent file
# ---------------------------------------------------------------------------


class TestT36ReadFromNonExistentFile:
    """JsonlReader.read_from(nonexistent path, offset=0) → FileNotFoundError."""

    def test_file_not_found(self) -> None:
        reader = JsonlReader()
        with pytest.raises(FileNotFoundError):
            list(reader.read_from(Path("/nonexistent/path/file.jsonl"), offset=0))


# ---------------------------------------------------------------------------
# T37 — Boundary Conditions line_count: empty file
# ---------------------------------------------------------------------------


class TestT37EmptyFile:
    """Empty file → ParseResult(messages=[], warnings=[], line_count=0)."""

    def test_empty_messages(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("empty.jsonl"))
        assert result.messages == []

    def test_empty_warnings(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("empty.jsonl"))
        assert result.warnings == []

    def test_zero_line_count(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("empty.jsonl"))
        assert result.line_count == 0

    def test_is_parse_result(self, fixture_path) -> None:
        """Returns valid ParseResult, not exception."""
        parser = SessionParser()
        result = parser.parse(fixture_path("empty.jsonl"))
        assert isinstance(result, ParseResult)


# ---------------------------------------------------------------------------
# T38 — All 10 built-in types + UnknownMessage instantiation
# ---------------------------------------------------------------------------


class TestT38AllBuiltinTypes:
    """Default TypeRegistry can deserialize all 10 built-in types."""

    def test_all_10_types_instantiated(self, fixture_path) -> None:
        """10 different built-in types all produce correct instances."""
        parser = SessionParser()
        result = parser.parse(fixture_path("all_10_types.jsonl"))
        assert len(result.messages) == 10
        # Each message should be a distinct type
        type_names = set()
        for msg in result.messages:
            type_names.add(type(msg).__name__)
        assert len(type_names) == 10

    def test_unknown_message_also_works(self, fixture_path) -> None:
        """Unknown type produces UnknownMessage via same registry."""
        parser = SessionParser()
        result = parser.parse(fixture_path("unknown_type.jsonl"))
        from session_parser import UnknownMessage

        assert isinstance(result.messages[0], UnknownMessage)
