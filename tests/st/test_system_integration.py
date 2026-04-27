"""System-level integration and smoke tests for ST phase.

Cross-feature integration tests verifying data flows across feature boundaries,
and a full-pipeline smoke test exercising a real end-to-end data path.
"""

import json
from pathlib import Path

import pytest

from session_parser import (
    AssistantMessage,
    BaseMessage,
    SessionParser,
    TextContentBlock,
    ToolResultContentBlock,
    ToolUseContentBlock,
    UserMessage,
)
from session_parser.incremental import IncrementalResult, IncrementalSessionParser
from session_parser.models import ParseWarning
from session_parser.tree import MessageTree


# ---------------------------------------------------------------------------
# Integration: Feature 1 (Parse+Model) → Feature 2 (MessageTree) [Real]
# ---------------------------------------------------------------------------


class TestParseToTreeIntegration:
    """Verify parse() output feeds correctly into MessageTree.build()."""

    def test_parse_then_build_tree_linear_chain(self, fixture_path: Path) -> None:
        """parse() → MessageTree.build() yields correct linear chain.

        Integration: F1 → F2 (shared BaseMessage data) [Real]
        """
        parser = SessionParser()
        result = parser.parse(fixture_path("valid_3lines.jsonl"))
        tree = MessageTree.build(result.messages)

        # 3 messages with parent-child relationships from fixture
        assert len(result.messages) == 3
        assert len(tree.roots) >= 1
        assert len(tree.by_uuid) == 3

    def test_parse_tree_children_accessible(self, fixture_path: Path) -> None:
        """Messages linked via parentUuid appear as tree children."""
        parser = SessionParser()
        result = parser.parse(fixture_path("valid_3lines.jsonl"))
        tree = MessageTree.build(result.messages)

        # Root message should have children
        root = tree.roots[0]
        children = tree.children.get(root.uuid, [])
        assert len(children) >= 1, "Root should have at least one child"

    def test_parse_preserves_uuid_for_tree(self, fixture_path: Path) -> None:
        """All parsed messages have uuid set, enabling tree construction."""
        parser = SessionParser()
        result = parser.parse(fixture_path("valid_3lines.jsonl"))

        for msg in result.messages:
            assert msg.uuid is not None, f"Message missing uuid: {msg}"


# ---------------------------------------------------------------------------
# Integration: Feature 1 → Feature 3 (Incremental) [Real]
# ---------------------------------------------------------------------------


class TestParseToIncrementalIntegration:
    """Verify IncrementalSessionParser correctly integrates JsonlReader."""

    def test_incremental_append_produces_valid_messages(self, tmp_path: Path) -> None:
        """Incremental parse produces messages consumable by MessageTree.

        Integration: F1 → F3 (JsonlReader.read_from) [Real]
        """
        # Create initial file with 2 messages
        session_file = tmp_path / "session.jsonl"
        msgs = [
            {"type": "user", "uuid": "u1", "parentUuid": None,
             "timestamp": "2026-01-01T00:00:00Z", "sessionId": "s1",
             "message": {"role": "user", "content": "hello"}},
            {"type": "assistant", "uuid": "a1", "parentUuid": "u1",
             "message": {"role": "assistant", "content": []}},
        ]
        session_file.write_text(
            "\n".join(json.dumps(m) for m in msgs) + "\n",
            encoding="utf-8",
        )

        parser = IncrementalSessionParser()
        result1 = parser.update(session_file)

        assert len(result1.messages) == 2
        assert result1.is_full_reparse is True
        assert isinstance(result1.messages[0], UserMessage)

        # Append 1 more message
        with open(session_file, "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "type": "system", "uuid": "sys1", "parentUuid": "a1",
                "subtype": "result", "level": "info",
            }) + "\n")

        result2 = parser.update(session_file)

        assert len(result2.messages) == 3
        assert result2.is_full_reparse is False
        assert len(result2.new_messages) == 1

    def test_incremental_messages_build_valid_tree(self, tmp_path: Path) -> None:
        """Messages from incremental parse can build a valid MessageTree."""
        session_file = tmp_path / "session.jsonl"
        msgs = [
            {"type": "user", "uuid": "u1", "parentUuid": None,
             "timestamp": "2026-01-01T00:00:00Z", "sessionId": "s1",
             "message": {"role": "user", "content": "hello"}},
            {"type": "assistant", "uuid": "a1", "parentUuid": "u1",
             "message": {"role": "assistant", "content": []}},
        ]
        session_file.write_text(
            "\n".join(json.dumps(m) for m in msgs) + "\n",
            encoding="utf-8",
        )

        parser = IncrementalSessionParser()
        result = parser.update(session_file)
        tree = MessageTree.build(result.messages)

        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "u1"
        children_of_u1 = tree.children.get("u1", [])
        assert any(c.uuid == "a1" for c in children_of_u1)


# ---------------------------------------------------------------------------
# Integration: Feature 1+2 → Feature 4 (Subagent) [Real]
# ---------------------------------------------------------------------------


class TestSubagentIntegration:
    """Verify SubagentResolver correctly uses SessionParser and MessageTree."""

    def test_subagent_session_has_valid_tree(self, tmp_path: Path) -> None:
        """Sub-agent parsing produces messages with a valid tree.

        Integration: F1+F2 → F4 (parse + tree → subagent) [Real]
        """
        session_dir = tmp_path / "session"
        session_dir.mkdir()
        sub_dir = session_dir / "subagents"
        sub_dir.mkdir()

        # Main session file
        main_file = session_dir / "session.jsonl"
        main_file.write_text(
            json.dumps({
                "type": "user", "uuid": "u1", "parentUuid": None,
                "timestamp": "2026-01-01T00:00:00Z", "sessionId": "s1",
                "message": {"role": "user", "content": "go"},
            }) + "\n",
            encoding="utf-8",
        )

        # Sub-agent file
        sub_file = sub_dir / "agent1.jsonl"
        sub_msgs = [
            {"type": "user", "uuid": "su1", "parentUuid": None,
             "timestamp": "2026-01-01T00:00:00Z", "sessionId": "sub1",
             "message": {"role": "user", "content": "task"}},
            {"type": "assistant", "uuid": "sa1", "parentUuid": "su1",
             "message": {"role": "assistant", "content": []}},
        ]
        sub_file.write_text(
            "\n".join(json.dumps(m) for m in sub_msgs) + "\n",
            encoding="utf-8",
        )

        parser = SessionParser()
        parser.parse(main_file)
        subs = parser.subagents

        assert len(subs) == 1
        sub = subs[0]
        assert len(sub.messages) == 2
        assert isinstance(sub.tree, MessageTree)
        assert len(sub.tree.roots) == 1
        assert sub.tree.roots[0].uuid == "su1"

    def test_subagent_with_meta_integration(self, tmp_path: Path) -> None:
        """Sub-agent .meta.json correctly associated with parsed session."""
        session_dir = tmp_path / "session"
        session_dir.mkdir()
        sub_dir = session_dir / "subagents"
        sub_dir.mkdir()

        main_file = session_dir / "session.jsonl"
        main_file.write_text(
            json.dumps({
                "type": "user", "uuid": "u1", "parentUuid": None,
                "timestamp": "2026-01-01T00:00:00Z", "sessionId": "s1",
                "message": {"role": "user", "content": "go"},
            }) + "\n",
            encoding="utf-8",
        )

        sub_file = sub_dir / "agent1.jsonl"
        sub_file.write_text(
            json.dumps({
                "type": "user", "uuid": "su1", "parentUuid": None,
                "timestamp": "2026-01-01T00:00:00Z", "sessionId": "sub1",
                "message": {"role": "user", "content": "task"},
            }) + "\n",
            encoding="utf-8",
        )

        meta_file = sub_dir / "agent1.meta.json"
        meta_file.write_text(
            json.dumps({"agentType": "code-review", "description": "Review agent"}),
            encoding="utf-8",
        )

        parser = SessionParser()
        parser.parse(main_file)
        subs = parser.subagents

        assert len(subs) == 1
        assert subs[0].meta is not None
        assert subs[0].meta.agent_type == "code-review"
        assert subs[0].meta.description == "Review agent"


# ---------------------------------------------------------------------------
# Integration: Feature 1+3 (Incremental + fault tolerance) [Real]
# ---------------------------------------------------------------------------


class TestIncrementalFaultToleranceIntegration:
    """Verify incremental parser handles truncated lines correctly (FR-009)."""

    def test_incremental_with_truncated_new_line(self, tmp_path: Path) -> None:
        """Appended truncated line is skipped, valid lines still parsed."""
        session_file = tmp_path / "session.jsonl"
        session_file.write_text(
            json.dumps({
                "type": "user", "uuid": "u1", "parentUuid": None,
                "timestamp": "2026-01-01T00:00:00Z", "sessionId": "s1",
                "message": {"role": "user", "content": "hello"},
            }) + "\n",
            encoding="utf-8",
        )

        parser = IncrementalSessionParser()
        result1 = parser.update(session_file)
        assert len(result1.messages) == 1

        # Append a truncated line followed by a valid line
        with open(session_file, "a", encoding="utf-8") as f:
            f.write('{"type":"user","uuid":"trunc')  # truncated
            f.write("\n")
            f.write(json.dumps({
                "type": "assistant", "uuid": "a1", "parentUuid": "u1",
                "message": {"role": "assistant", "content": []},
            }) + "\n")

        result2 = parser.update(session_file)

        # Truncated line skipped, valid line parsed
        assert len(result2.new_messages) == 1
        assert isinstance(result2.new_messages[0], AssistantMessage)
        assert len(result2.warnings) > 0


# ---------------------------------------------------------------------------
# Step 4b: Full-pipeline smoke test [Real — no mocks]
# ---------------------------------------------------------------------------


class TestFullPipelineSmoke:
    """End-to-end smoke test: input → parse → tree → subagents → verify.

    Exercises a real data path through the entire system without any mocks.
    """

    def test_complete_session_workflow(self, tmp_path: Path) -> None:
        """Parse session dir → build tree → resolve subagents → verify all.

        Critical path: JSONL input → ParseResult → MessageTree → SubagentSession
        All real services — no mocks.
        """
        # --- Setup: create a realistic session directory ---
        session_dir = tmp_path / "my_session"
        session_dir.mkdir()
        sub_dir = session_dir / "subagents"
        sub_dir.mkdir()

        # Main session: user → assistant(tool_use) → user(tool_result) → assistant(text)
        main_msgs = [
            {"type": "user", "uuid": "root-1", "parentUuid": None,
             "timestamp": "2026-04-27T10:00:00Z", "sessionId": "sess-1",
             "cwd": "/home/dev",
             "message": {"role": "user", "content": "Please review the code"}},
            {"type": "assistant", "uuid": "asst-1", "parentUuid": "root-1",
             "message": {"role": "assistant", "content": [
                 {"type": "tool_use", "id": "tu-1", "name": "Read",
                  "input": {"file": "src/main.py"}},
             ]}},
            {"type": "user", "uuid": "user-2", "parentUuid": "asst-1",
             "timestamp": "2026-04-27T10:00:05Z", "sessionId": "sess-1",
             "message": {"role": "user", "content": [
                 {"type": "tool_result", "tool_use_id": "tu-1",
                  "content": "file contents here", "is_error": False},
             ]}},
            {"type": "assistant", "uuid": "asst-2", "parentUuid": "user-2",
             "message": {"role": "assistant", "content": [
                 {"type": "text", "text": "Here is my review..."},
                 {"type": "thinking", "thinking": "Let me analyze this code"},
             ]}},
        ]
        main_file = session_dir / "session.jsonl"
        main_file.write_text(
            "\n".join(json.dumps(m) for m in main_msgs) + "\n",
            encoding="utf-8",
        )

        # Sub-agent session
        sub_msgs = [
            {"type": "user", "uuid": "sub-u1", "parentUuid": None,
             "timestamp": "2026-04-27T10:00:03Z", "sessionId": "sub-sess-1",
             "message": {"role": "user", "content": "Read the file"}},
            {"type": "assistant", "uuid": "sub-a1", "parentUuid": "sub-u1",
             "message": {"role": "assistant", "content": [
                 {"type": "text", "text": "File content retrieved"},
             ]}},
        ]
        sub_file = sub_dir / "reader-agent.jsonl"
        sub_file.write_text(
            "\n".join(json.dumps(m) for m in sub_msgs) + "\n",
            encoding="utf-8",
        )

        # Meta file
        meta_file = sub_dir / "reader-agent.meta.json"
        meta_file.write_text(
            json.dumps({"agentType": "file-reader", "description": "Reads files"}),
            encoding="utf-8",
        )

        # --- Execute: full pipeline ---
        parser = SessionParser()
        result = parser.parse(main_file)
        tree = MessageTree.build(result.messages)
        subs = parser.subagents

        # --- Verify: parse results ---
        assert result.line_count == 4
        assert len(result.messages) == 4
        assert len(result.warnings) == 0

        # Verify message types
        assert isinstance(result.messages[0], UserMessage)
        assert isinstance(result.messages[1], AssistantMessage)
        assert isinstance(result.messages[2], UserMessage)
        assert isinstance(result.messages[3], AssistantMessage)

        # Verify content blocks
        asst1 = result.messages[1]
        assert len(asst1.content_blocks) == 1
        assert isinstance(asst1.content_blocks[0], ToolUseContentBlock)
        assert asst1.content_blocks[0].name == "Read"

        user2 = result.messages[2]
        assert len(user2.content_blocks) == 1
        assert isinstance(user2.content_blocks[0], ToolResultContentBlock)

        asst2 = result.messages[3]
        assert len(asst2.content_blocks) == 2
        assert isinstance(asst2.content_blocks[0], TextContentBlock)
        assert asst2.content_blocks[0].text == "Here is my review..."

        # --- Verify: tree structure ---
        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "root-1"
        assert len(tree.orphans) == 0

        # Linear chain: root-1 → asst-1 → user-2 → asst-2
        assert len(tree.children.get("root-1", [])) == 1
        assert tree.children["root-1"][0].uuid == "asst-1"
        assert tree.children["asst-1"][0].uuid == "user-2"
        assert tree.children["user-2"][0].uuid == "asst-2"

        # by_uuid lookup
        assert "root-1" in tree.by_uuid
        assert "asst-2" in tree.by_uuid

        # --- Verify: subagent ---
        assert len(subs) == 1
        sub = subs[0]
        assert sub.session_id == "reader-agent"
        assert len(sub.messages) == 2
        assert isinstance(sub.tree, MessageTree)
        assert len(sub.tree.roots) == 1
        assert sub.tree.roots[0].uuid == "sub-u1"

        # Meta association
        assert sub.meta is not None
        assert sub.meta.agent_type == "file-reader"
        assert sub.meta.description == "Reads files"

    def test_incremental_full_pipeline(self, tmp_path: Path) -> None:
        """Incremental parse: initial → append → verify tree growth.

        Full-pipeline smoke: IncrementalParser.update → MessageTree.build
        """
        session_file = tmp_path / "session.jsonl"

        # Initial: 2 messages
        msgs = [
            {"type": "user", "uuid": "u1", "parentUuid": None,
             "timestamp": "2026-01-01T00:00:00Z", "sessionId": "s1",
             "message": {"role": "user", "content": "start"}},
            {"type": "assistant", "uuid": "a1", "parentUuid": "u1",
             "message": {"role": "assistant", "content": []}},
        ]
        session_file.write_text(
            "\n".join(json.dumps(m) for m in msgs) + "\n",
            encoding="utf-8",
        )

        parser = IncrementalSessionParser()

        # First parse: full
        result1 = parser.update(session_file)
        assert result1.is_full_reparse is True
        assert len(result1.messages) == 2
        tree1 = MessageTree.build(result1.messages)
        assert len(tree1.roots) == 1

        # Append 2 more messages
        with open(session_file, "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "type": "user", "uuid": "u2", "parentUuid": "a1",
                "timestamp": "2026-01-01T00:01:00Z", "sessionId": "s1",
                "message": {"role": "user", "content": "continue"},
            }) + "\n")
            f.write(json.dumps({
                "type": "assistant", "uuid": "a2", "parentUuid": "u2",
                "message": {"role": "assistant", "content": [
                    {"type": "text", "text": "response"},
                ]},
            }) + "\n")

        # Second parse: incremental
        result2 = parser.update(session_file)
        assert result2.is_full_reparse is False
        assert len(result2.messages) == 4
        assert len(result2.new_messages) == 2

        # Build tree from all messages
        tree2 = MessageTree.build(result2.messages)
        assert len(tree2.roots) == 1
        assert tree2.roots[0].uuid == "u1"

        # u1 → a1 → u2 → a2
        assert len(tree2.children.get("u1", [])) == 1
        assert tree2.children["u1"][0].uuid == "a1"
        assert tree2.children["a1"][0].uuid == "u2"
        assert tree2.children["u2"][0].uuid == "a2"

        # Verify the new assistant has content
        a2 = tree2.by_uuid["a2"]
        assert isinstance(a2, AssistantMessage)
        assert len(a2.content_blocks) == 1
        assert isinstance(a2.content_blocks[0], TextContentBlock)
