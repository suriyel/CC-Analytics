"""Unit tests for FR-002a: Core message types (user/assistant/system).

Test inventory: T05, T06, T07, T08, T09, T10
Traces to: FR-002a AC-1 through AC-6
"""

from pathlib import Path

import pytest

from session_parser import (
    SessionParser,
    UserMessage,
    AssistantMessage,
    SystemMessage,
)


# ---------------------------------------------------------------------------
# T05 — FR-002a AC-1: user 消息
# ---------------------------------------------------------------------------


class TestT05UserMessage:
    """UserMessage instantiation with all required fields."""

    def test_is_user_message(self, fixture_path) -> None:
        """Parsed message is UserMessage instance."""
        parser = SessionParser()
        result = parser.parse(fixture_path("user_msg.jsonl"))
        assert len(result.messages) == 1
        assert isinstance(result.messages[0], UserMessage)

    def test_uuid_populated(self, fixture_path) -> None:
        """uuid field is populated from JSON."""
        parser = SessionParser()
        result = parser.parse(fixture_path("user_msg.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        assert msg.uuid == "user-001"

    def test_parent_uuid_none(self, fixture_path) -> None:
        """parentUuid=null → parent_uuid is None."""
        parser = SessionParser()
        result = parser.parse(fixture_path("user_msg.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        assert msg.parent_uuid is None

    def test_timestamp_populated(self, fixture_path) -> None:
        """timestamp field is populated."""
        parser = SessionParser()
        result = parser.parse(fixture_path("user_msg.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        assert msg.timestamp == "2026-01-01T00:00:00Z"

    def test_session_id_populated(self, fixture_path) -> None:
        """sessionId field is populated."""
        parser = SessionParser()
        result = parser.parse(fixture_path("user_msg.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        assert msg.session_id == "sess-1"

    def test_cwd_populated(self, fixture_path) -> None:
        """cwd field is populated from message."""
        parser = SessionParser()
        result = parser.parse(fixture_path("user_msg.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        assert msg.cwd == "/home/user"

    def test_message_field_populated(self, fixture_path) -> None:
        """message field contains the original message dict."""
        parser = SessionParser()
        result = parser.parse(fixture_path("user_msg.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        assert msg.message is not None
        assert msg.message["role"] == "user"


# ---------------------------------------------------------------------------
# T06 — FR-002a AC-2: assistant 消息
# ---------------------------------------------------------------------------


class TestT06AssistantMessage:
    """AssistantMessage instantiation with content blocks."""

    def test_is_assistant_message(self, fixture_path) -> None:
        """Parsed message is AssistantMessage instance."""
        parser = SessionParser()
        result = parser.parse(fixture_path("assistant_msg.jsonl"))
        assert len(result.messages) == 1
        assert isinstance(result.messages[0], AssistantMessage)

    def test_uuid_populated(self, fixture_path) -> None:
        """uuid field populated."""
        parser = SessionParser()
        result = parser.parse(fixture_path("assistant_msg.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        assert msg.uuid == "asst-001"

    def test_content_blocks_parsed(self, fixture_path) -> None:
        """content_blocks list is populated."""
        parser = SessionParser()
        result = parser.parse(fixture_path("assistant_msg.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        assert len(msg.content_blocks) == 4


# ---------------------------------------------------------------------------
# T07 — FR-002a AC-3: system 消息
# ---------------------------------------------------------------------------


class TestT07SystemMessage:
    """SystemMessage instantiation with subtype/level/content."""

    def test_is_system_message(self, fixture_path) -> None:
        """Parsed message is SystemMessage instance."""
        parser = SessionParser()
        result = parser.parse(fixture_path("system_msg.jsonl"))
        assert len(result.messages) == 1
        assert isinstance(result.messages[0], SystemMessage)

    def test_subtype_populated(self, fixture_path) -> None:
        """subtype field populated."""
        parser = SessionParser()
        result = parser.parse(fixture_path("system_msg.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, SystemMessage)
        assert msg.subtype == "init"

    def test_level_populated(self, fixture_path) -> None:
        """level field populated."""
        parser = SessionParser()
        result = parser.parse(fixture_path("system_msg.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, SystemMessage)
        assert msg.level == "info"

    def test_content_populated(self, fixture_path) -> None:
        """content field populated."""
        parser = SessionParser()
        result = parser.parse(fixture_path("system_msg.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, SystemMessage)
        assert msg.content == "session started"


# ---------------------------------------------------------------------------
# T08 — FR-002a AC-4: user 消息 content 为字符串
# ---------------------------------------------------------------------------


class TestT08UserStringContent:
    """User message with string content preserved as-is."""

    def test_string_content_preserved(self, fixture_path) -> None:
        """String content is preserved at message level; content_blocks is empty."""
        parser = SessionParser()
        result = parser.parse(fixture_path("user_string_content.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        assert msg.message["content"] == "plain string content"

    def test_content_blocks_empty(self, fixture_path) -> None:
        """content_blocks is empty when content is string."""
        parser = SessionParser()
        result = parser.parse(fixture_path("user_string_content.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        assert msg.content_blocks == []

    def test_no_error(self, fixture_path) -> None:
        """No error or warning produced for string content."""
        parser = SessionParser()
        result = parser.parse(fixture_path("user_string_content.jsonl"))
        assert len(result.warnings) == 0


# ---------------------------------------------------------------------------
# T09 — FR-002a AC-5: assistant 消息 content 为空数组
# ---------------------------------------------------------------------------


class TestT09AssistantEmptyContent:
    """Assistant message with empty content array → 0 blocks, no error."""

    def test_zero_content_blocks(self, fixture_path) -> None:
        """content_blocks is empty list."""
        parser = SessionParser()
        result = parser.parse(fixture_path("assistant_empty_content.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        assert msg.content_blocks == []

    def test_no_error(self, fixture_path) -> None:
        """No warning produced for empty content."""
        parser = SessionParser()
        result = parser.parse(fixture_path("assistant_empty_content.jsonl"))
        assert len(result.warnings) == 0


# ---------------------------------------------------------------------------
# T10 — FR-002a AC-6: system 消息缺少可选字段
# ---------------------------------------------------------------------------


class TestT10SystemMissingOptional:
    """System message missing optional fields → defaults to None."""

    def test_duration_ms_none(self, fixture_path) -> None:
        """Missing durationMs defaults to None."""
        parser = SessionParser()
        result = parser.parse(fixture_path("system_missing_optional.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, SystemMessage)
        assert msg.duration_ms is None

    def test_message_count_none(self, fixture_path) -> None:
        """Missing messageCount defaults to None."""
        parser = SessionParser()
        result = parser.parse(fixture_path("system_missing_optional.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, SystemMessage)
        assert msg.message_count is None

    def test_no_error(self, fixture_path) -> None:
        """No warning produced for missing optional fields."""
        parser = SessionParser()
        result = parser.parse(fixture_path("system_missing_optional.jsonl"))
        assert len(result.warnings) == 0
