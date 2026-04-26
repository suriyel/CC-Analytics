"""Integration tests for Feature #1: full pipeline verification.

Test inventory: T34
Traces to: Design Alignment sequence diagram msg#2-#4
"""

from pathlib import Path

import pytest

from session_parser import (
    SessionParser,
    ParseResult,
    UserMessage,
    AssistantMessage,
    SystemMessage,
)


# ---------------------------------------------------------------------------
# T34 — 3 行文件: user/assistant/system 各一行
# ---------------------------------------------------------------------------


class TestT34ThreeLineMixedTypes:
    """3-line file (user/assistant/system) → 3 different subclass instances in order."""

    def test_three_messages(self, fixture_path) -> None:
        """ParseResult.messages contains exactly 3 messages."""
        parser = SessionParser()
        result = parser.parse(fixture_path("valid_3lines.jsonl"))
        assert len(result.messages) == 3

    def test_types_in_order(self, fixture_path) -> None:
        """Messages are ordered user → assistant → system."""
        parser = SessionParser()
        result = parser.parse(fixture_path("valid_3lines.jsonl"))
        assert isinstance(result.messages[0], UserMessage)
        assert isinstance(result.messages[1], AssistantMessage)
        assert isinstance(result.messages[2], SystemMessage)

    def test_is_parse_result(self, fixture_path) -> None:
        """Result is a ParseResult instance."""
        parser = SessionParser()
        result = parser.parse(fixture_path("valid_3lines.jsonl"))
        assert isinstance(result, ParseResult)

    def test_no_warnings(self, fixture_path) -> None:
        """No warnings for valid input."""
        parser = SessionParser()
        result = parser.parse(fixture_path("valid_3lines.jsonl"))
        assert result.warnings == []

    def test_line_count(self, fixture_path) -> None:
        """line_count reflects total lines."""
        parser = SessionParser()
        result = parser.parse(fixture_path("valid_3lines.jsonl"))
        assert result.line_count == 3

    def test_uuid_values_preserved(self, fixture_path) -> None:
        """UUID values are preserved in order."""
        parser = SessionParser()
        result = parser.parse(fixture_path("valid_3lines.jsonl"))
        assert result.messages[0].uuid == "u1"
        assert result.messages[1].uuid == "a1"
        assert result.messages[2].uuid == "sys1"
