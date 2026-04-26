"""Unit tests for FR-002b: Auxiliary message types.

Test inventory: T11 through T19
Traces to: FR-002b AC-1 through AC-9
"""

from pathlib import Path

import pytest

from session_parser import (
    SessionParser,
    AttachmentMessage,
    CustomTitleMessage,
    PermissionModeMessage,
    FileHistorySnapshotMessage,
    QueueOperationMessage,
    AgentNameMessage,
    LastPromptMessage,
    UnknownMessage,
)


# ---------------------------------------------------------------------------
# T11 — FR-002b AC-1: attachment 消息
# ---------------------------------------------------------------------------


class TestT11AttachmentMessage:
    """AttachmentMessage with attachment dict populated."""

    def test_is_attachment_message(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, AttachmentMessage)]
        assert len(msgs) == 1

    def test_attachment_dict_populated(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, AttachmentMessage)]
        assert msgs[0].attachment is not None
        assert msgs[0].attachment["name"] == "file.pdf"


# ---------------------------------------------------------------------------
# T12 — FR-002b AC-2: custom-title 消息
# ---------------------------------------------------------------------------


class TestT12CustomTitleMessage:
    """CustomTitleMessage with custom_title populated."""

    def test_is_custom_title_message(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, CustomTitleMessage)]
        assert len(msgs) == 1

    def test_custom_title_value(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, CustomTitleMessage)]
        assert msgs[0].custom_title == "My Custom Session"


# ---------------------------------------------------------------------------
# T13 — FR-002b AC-3: permission-mode 消息
# ---------------------------------------------------------------------------


class TestT13PermissionModeMessage:
    """PermissionModeMessage with permission_mode populated."""

    def test_is_permission_mode_message(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, PermissionModeMessage)]
        assert len(msgs) == 1

    def test_permission_mode_value(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, PermissionModeMessage)]
        assert msgs[0].permission_mode == "allow"


# ---------------------------------------------------------------------------
# T14 — FR-002b AC-4: file-history-snapshot 消息
# ---------------------------------------------------------------------------


class TestT14FileHistorySnapshotMessage:
    """FileHistorySnapshotMessage with snapshot and is_snapshot_update."""

    def test_is_file_history_snapshot(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, FileHistorySnapshotMessage)]
        assert len(msgs) == 1

    def test_snapshot_dict(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, FileHistorySnapshotMessage)]
        assert msgs[0].snapshot is not None
        assert "files" in msgs[0].snapshot

    def test_is_snapshot_update_true(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, FileHistorySnapshotMessage)]
        assert msgs[0].is_snapshot_update is True


# ---------------------------------------------------------------------------
# T15 — FR-002b AC-5: queue-operation 消息
# ---------------------------------------------------------------------------


class TestT15QueueOperationMessage:
    """QueueOperationMessage with operation and content populated."""

    def test_is_queue_operation(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, QueueOperationMessage)]
        assert len(msgs) == 1

    def test_operation_value(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, QueueOperationMessage)]
        assert msgs[0].operation == "append"

    def test_content_dict(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, QueueOperationMessage)]
        assert msgs[0].content is not None
        assert msgs[0].content["data"] == "test"


# ---------------------------------------------------------------------------
# T16 — FR-002b AC-6: agent-name 消息
# ---------------------------------------------------------------------------


class TestT16AgentNameMessage:
    """AgentNameMessage with agent_name populated."""

    def test_is_agent_name_message(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, AgentNameMessage)]
        assert len(msgs) == 1

    def test_agent_name_value(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, AgentNameMessage)]
        assert msgs[0].agent_name == "Claude"


# ---------------------------------------------------------------------------
# T17 — FR-002b AC-7: last-prompt 消息
# ---------------------------------------------------------------------------


class TestT17LastPromptMessage:
    """LastPromptMessage with last_prompt populated."""

    def test_is_last_prompt_message(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, LastPromptMessage)]
        assert len(msgs) == 1

    def test_last_prompt_dict(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("auxiliary_types.jsonl"))
        msgs = [m for m in result.messages if isinstance(m, LastPromptMessage)]
        assert msgs[0].last_prompt is not None
        assert msgs[0].last_prompt["type"] == "text"


# ---------------------------------------------------------------------------
# T18 — FR-002b AC-8: 未知类型 → UnknownMessage
# ---------------------------------------------------------------------------


class TestT18UnknownType:
    """Unrecognized type → UnknownMessage with raw_type preserved."""

    def test_is_unknown_message(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("unknown_type.jsonl"))
        assert len(result.messages) == 1
        assert isinstance(result.messages[0], UnknownMessage)

    def test_raw_type_preserved(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("unknown_type.jsonl"))
        msg = result.messages[0]
        assert isinstance(msg, UnknownMessage)
        assert msg.raw_type == "some-new-type"


# ---------------------------------------------------------------------------
# T19 — FR-002b AC-9: 辅助类型缺少可选字段
# ---------------------------------------------------------------------------


class TestT19AuxMissingOptional:
    """Known auxiliary types with missing optional fields → defaults to None."""

    def test_attachment_missing_field(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("aux_missing_optional.jsonl"))
        att_msgs = [m for m in result.messages if isinstance(m, AttachmentMessage)]
        assert len(att_msgs) == 1
        assert att_msgs[0].attachment is None

    def test_custom_title_missing_field(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("aux_missing_optional.jsonl"))
        ct_msgs = [m for m in result.messages if isinstance(m, CustomTitleMessage)]
        assert len(ct_msgs) == 1
        assert ct_msgs[0].custom_title is None

    def test_permission_mode_missing_field(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("aux_missing_optional.jsonl"))
        pm_msgs = [m for m in result.messages if isinstance(m, PermissionModeMessage)]
        assert len(pm_msgs) == 1
        assert pm_msgs[0].permission_mode is None

    def test_agent_name_missing_field(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("aux_missing_optional.jsonl"))
        an_msgs = [m for m in result.messages if isinstance(m, AgentNameMessage)]
        assert len(an_msgs) == 1
        assert an_msgs[0].agent_name is None

    def test_no_errors(self, fixture_path) -> None:
        parser = SessionParser()
        result = parser.parse(fixture_path("aux_missing_optional.jsonl"))
        assert len(result.warnings) == 0
