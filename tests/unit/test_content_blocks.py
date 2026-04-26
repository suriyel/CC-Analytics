"""Unit tests for FR-004: Content block parsing.

Test inventory: T20 through T25
Traces to: FR-004 AC-1 through AC-6
"""

from pathlib import Path

import pytest

from session_parser import (
    SessionParser,
    AssistantMessage,
    UserMessage,
    TextContentBlock,
    ThinkingContentBlock,
    ToolUseContentBlock,
    ToolResultContentBlock,
    GenericContentBlock,
)


# ---------------------------------------------------------------------------
# T20 — FR-004 AC-1: text content block
# ---------------------------------------------------------------------------


class TestT20TextContentBlock:
    """Assistant message with text content block → TextContentBlock."""

    def test_text_block_type(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("content_blocks.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        text_blocks = [b for b in msg.content_blocks if isinstance(b, TextContentBlock)]
        assert len(text_blocks) == 1

    def test_text_block_content(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("content_blocks.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        text_blocks = [b for b in msg.content_blocks if isinstance(b, TextContentBlock)]
        assert text_blocks[0].text == "Hello"


# ---------------------------------------------------------------------------
# T21 — FR-004 AC-2: thinking content block
# ---------------------------------------------------------------------------


class TestT21ThinkingContentBlock:
    """Assistant message with thinking content block → ThinkingContentBlock."""

    def test_thinking_block_type(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("content_blocks.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        think_blocks = [
            b for b in msg.content_blocks if isinstance(b, ThinkingContentBlock)
        ]
        assert len(think_blocks) == 1

    def test_thinking_block_content(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("content_blocks.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        think_blocks = [
            b for b in msg.content_blocks if isinstance(b, ThinkingContentBlock)
        ]
        assert think_blocks[0].thinking == "I need to..."


# ---------------------------------------------------------------------------
# T22 — FR-004 AC-3: tool_use content block
# ---------------------------------------------------------------------------


class TestT22ToolUseContentBlock:
    """Assistant message with tool_use block → ToolUseContentBlock."""

    def test_tool_use_block_type(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("content_blocks.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        tu_blocks = [b for b in msg.content_blocks if isinstance(b, ToolUseContentBlock)]
        assert len(tu_blocks) == 1

    def test_tool_use_id(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("content_blocks.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        tu_blocks = [b for b in msg.content_blocks if isinstance(b, ToolUseContentBlock)]
        assert tu_blocks[0].id == "tool-1"

    def test_tool_use_name(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("content_blocks.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        tu_blocks = [b for b in msg.content_blocks if isinstance(b, ToolUseContentBlock)]
        assert tu_blocks[0].name == "bash"

    def test_tool_use_input(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("content_blocks.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        tu_blocks = [b for b in msg.content_blocks if isinstance(b, ToolUseContentBlock)]
        assert tu_blocks[0].input == {"command": "echo hi"}


# ---------------------------------------------------------------------------
# T23 — FR-004 AC-4: tool_result content block
# ---------------------------------------------------------------------------


class TestT23ToolResultContentBlock:
    """User message with tool_result block → ToolResultContentBlock."""

    def test_tool_result_block_type(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("tool_result_user.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        tr_blocks = [
            b for b in msg.content_blocks if isinstance(b, ToolResultContentBlock)
        ]
        assert len(tr_blocks) == 1

    def test_tool_use_id(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("tool_result_user.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        tr_blocks = [
            b for b in msg.content_blocks if isinstance(b, ToolResultContentBlock)
        ]
        assert tr_blocks[0].tool_use_id == "tu-1"

    def test_content_field(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("tool_result_user.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        tr_blocks = [
            b for b in msg.content_blocks if isinstance(b, ToolResultContentBlock)
        ]
        assert tr_blocks[0].content == "command output"

    def test_is_error_field(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("tool_result_user.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        tr_blocks = [
            b for b in msg.content_blocks if isinstance(b, ToolResultContentBlock)
        ]
        assert tr_blocks[0].is_error is False


# ---------------------------------------------------------------------------
# T24 — FR-004 AC-5: 空 content 数组
# ---------------------------------------------------------------------------


class TestT24EmptyContentArray:
    """Assistant message with empty content array → 0 blocks, no error."""

    def test_zero_blocks(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("assistant_empty_content.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        assert len(msg.content_blocks) == 0

    def test_no_error(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("assistant_empty_content.jsonl"))
        assert len(result.warnings) == 0


# ---------------------------------------------------------------------------
# T25 — FR-004 AC-6: 未识别 content block 类型
# ---------------------------------------------------------------------------


class TestT25UnknownContentBlock:
    """Unrecognized content block type → GenericContentBlock + warning."""

    def test_generic_block_created(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("content_blocks.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        gen_blocks = [
            b for b in msg.content_blocks if isinstance(b, GenericContentBlock)
        ]
        assert len(gen_blocks) == 1

    def test_raw_type_preserved(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("content_blocks.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        gen_blocks = [
            b for b in msg.content_blocks if isinstance(b, GenericContentBlock)
        ]
        assert gen_blocks[0].raw_type == "unknown_block_type"

    def test_warning_produced(self, fixture_path) -> None:
        """A warning is logged for the unknown block type."""
        parser = SessionParser()
        result = parser.parse(fixture_path("content_blocks.jsonl"))
        assert len(result.warnings) >= 1
