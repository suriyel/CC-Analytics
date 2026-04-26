"""Unit tests for FR-001: JSONL session parsing.

Test inventory: T01, T02, T03, T04
Traces to: FR-001 AC-1 through AC-4
"""

from pathlib import Path

import pytest

from session_parser import SessionParser, ParseResult, ParseWarning


# ---------------------------------------------------------------------------
# T01 — FR-001 AC-1: 有效 .jsonl 文件含 100 行完整 JSON
# ---------------------------------------------------------------------------


class TestT01ValidHundredLines:
    """Parse a valid .jsonl file with 100 lines — all 100 typed message objects returned."""

    @pytest.fixture
    def file_100_lines(self, tmp_path: Path) -> Path:
        """Generate a 100-line valid JSONL file."""
        p = tmp_path / "valid_100.jsonl"
        lines = []
        for i in range(1, 101):
            lines.append(
                f'{{"type":"user","uuid":"u{i}","parentUuid":null,'
                f'"timestamp":"2026-01-01T00:00:{(i-1)%60:02d}Z",'
                f'"sessionId":"s1","cwd":"/home",'
                f'"message":{{"role":"user","content":"line {i}"}}}}'
            )
        p.write_text("\n".join(lines))
        return p

    def test_returns_100_messages(self, file_100_lines: Path) -> None:
        """ParseResult.messages contains exactly 100 typed message objects."""
        parser = SessionParser()
        result = parser.parse(file_100_lines)
        assert isinstance(result, ParseResult)
        assert len(result.messages) == 100

    def test_no_warnings(self, file_100_lines: Path) -> None:
        """No warnings produced for a fully valid file."""
        parser = SessionParser()
        result = parser.parse(file_100_lines)
        assert result.warnings == []

    def test_line_count_is_100(self, file_100_lines: Path) -> None:
        """line_count reflects the total number of lines."""
        parser = SessionParser()
        result = parser.parse(file_100_lines)
        assert result.line_count == 100


# ---------------------------------------------------------------------------
# T02 — FR-001 AC-2: 空行穿插在有效 JSON 行之间
# ---------------------------------------------------------------------------


class TestT02EmptyLinesSkipped:
    """Empty lines between valid JSON are skipped without error."""

    def test_empty_lines_skipped(self, fixture_path) -> None:
        """Empty lines are skipped; valid lines parsed; line_count includes empty lines."""
        parser = SessionParser()
        result = parser.parse(fixture_path("valid_5lines_with_empty.jsonl"))
        assert len(result.messages) == 3
        assert result.warnings == []

    def test_line_count_includes_empty_lines(self, fixture_path) -> None:
        """line_count includes the empty lines."""
        parser = SessionParser()
        result = parser.parse(fixture_path("valid_5lines_with_empty.jsonl"))
        assert result.line_count == 5


# ---------------------------------------------------------------------------
# T03 — FR-001 AC-3: 有效 JSON 但缺少 type 字段
# ---------------------------------------------------------------------------


class TestT03MissingTypeField:
    """Valid JSON without type field → UnknownMessage with warning."""

    def test_unknown_message_returned(self, fixture_path) -> None:
        """Line without 'type' field yields UnknownMessage."""
        parser = SessionParser()
        result = parser.parse(fixture_path("no_type_field.jsonl"))
        assert len(result.messages) == 1
        from session_parser import UnknownMessage

        msg = result.messages[0]
        assert isinstance(msg, UnknownMessage)

    def test_raw_type_empty(self, fixture_path) -> None:
        """UnknownMessage.raw_type is empty string when type key is absent."""
        parser = SessionParser()
        result = parser.parse(fixture_path("no_type_field.jsonl"))
        from session_parser import UnknownMessage

        msg = result.messages[0]
        assert isinstance(msg, UnknownMessage)
        assert msg.raw_type == ""

    def test_warning_logged(self, fixture_path) -> None:
        """A warning is produced for the missing type field."""
        parser = SessionParser()
        result = parser.parse(fixture_path("no_type_field.jsonl"))
        assert len(result.warnings) == 1


# ---------------------------------------------------------------------------
# T04 — FR-001 AC-4: 不存在的文件路径
# ---------------------------------------------------------------------------


class TestT04NonExistentFile:
    """Non-existent file path raises FileNotFoundError."""

    def test_file_not_found_error(self) -> None:
        """Parsing a non-existent path raises FileNotFoundError."""
        parser = SessionParser()
        with pytest.raises(FileNotFoundError):
            parser.parse("/nonexistent/path/to/file.jsonl")

    def test_empty_string_path(self) -> None:
        """Empty string path raises FileNotFoundError."""
        parser = SessionParser()
        with pytest.raises(FileNotFoundError):
            parser.parse("")
