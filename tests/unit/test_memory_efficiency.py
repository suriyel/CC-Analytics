"""Unit tests for Feature #5: Memory efficiency (NFR-001).

Verifies that BaseMessage.raw_json is set to empty dict {} instead of
a full copy of the raw JSON, reducing peak memory for 100K+ line files.

Test inventory (from docs/features/5-memory-efficiency-nfr-001.md §7):
  M1  FUNC/happy       — raw_json == {} after parse
  M2  FUNC/happy       — _extract_common_kwargs returns raw_json: {}
  M3  FUNC/regression  — field values preserved (uuid, timestamp, etc.)
  M4  FUNC/regression  — MessageTree.build still works
  M5  FUNC/error       — truncated/unknown lines unaffected
  M6  BNDRY/edge       — empty JSONL file
  M7  BNDRY/edge       — blank-lines-only file
  M8  BNDRY/edge       — single-line file
  M9  PERF/memory      — 100K mixed messages peak memory <= 1 GB
  M10 PERF/memory      — 100K large-content assistant messages peak <= 1 GB
  M11 PERF/memory      — raw_json total footprint near zero
  M12 FUNC/regression  — incremental parse via IncrementalSessionParser

Category coverage:
  FUNC/happy: M1, M2
  FUNC/regression: M3, M4, M12
  FUNC/error: M5
  BNDRY/edge: M6, M7, M8
  PERF/memory: M9, M10, M11

SEC: N/A -- internal memory optimization, no user-facing input or auth surface.
INTG: N/A -- pure function optimization, no external I/O.  See §7 note.
      Incremental parser regression (M12) uses in-memory tmp files, not
      external services.

UI/render: N/A -- ui: false.
"""

# real_test — Feature #5 (NFR-001): memory optimization verified via
# tracemalloc on real 100K-line files (tmp_path), no external I/O.
# Pure-function exemption confirmed: Feature #5 has no external dependencies
# (no DB, HTTP, config, filesystem beyond tmp_path).  The core optimization
# is replacing dict(raw) with {} in _extract_common_kwargs, which is a
# pure in-memory transformation.

from __future__ import annotations

import json
import sys
import tracemalloc
from pathlib import Path
from typing import Any

import pytest

from session_parser import SessionParser
from session_parser.models import (
    AssistantMessage,
    BaseMessage,
    SystemMessage,
    UnknownMessage,
    UserMessage,
    _extract_common_kwargs,
)
from session_parser.tree import MessageTree


# ---------------------------------------------------------------------------
# Helpers — use json.dumps for correctness, f-string for large-scale perf
# ---------------------------------------------------------------------------

def _make_user_line(
    uuid: str = "u1",
    parent_uuid: str | None = None,
    session_id: str = "s1",
    content: str = "hello",
    idx: int = 0,
) -> str:
    """Build a valid user-type JSONL line using json.dumps."""
    return json.dumps({
        "type": "user",
        "uuid": uuid,
        "parentUuid": parent_uuid,
        "timestamp": f"2026-01-01T00:00:{idx % 60:02d}Z",
        "sessionId": session_id,
        "cwd": "/home",
        "message": {"role": "user", "content": content},
    })


def _make_assistant_line(
    uuid: str = "a1",
    parent_uuid: str | None = None,
    session_id: str = "s1",
    request_id: str = "r1",
    text_blocks: list[str] | None = None,
    idx: int = 0,
) -> str:
    """Build a valid assistant-type JSONL line with text content blocks."""
    if text_blocks is None:
        text_blocks = ["response text"]
    content = [{"type": "text", "text": t} for t in text_blocks]
    return json.dumps({
        "type": "assistant",
        "uuid": uuid,
        "parentUuid": parent_uuid,
        "timestamp": f"2026-01-01T00:00:{idx % 60:02d}Z",
        "sessionId": session_id,
        "requestId": request_id,
        "message": {"role": "assistant", "content": content},
    })


def _make_assistant_with_tool_line(
    uuid: str = "a1",
    parent_uuid: str | None = None,
) -> str:
    """Build assistant line with text + tool_use content blocks."""
    return json.dumps({
        "type": "assistant",
        "uuid": uuid,
        "parentUuid": parent_uuid,
        "timestamp": "2026-01-01T00:00:01Z",
        "sessionId": "s1",
        "requestId": "r1",
        "message": {
            "role": "assistant",
            "content": [
                {"type": "text", "text": "response text"},
                {"type": "tool_use", "id": "tu1", "name": "bash", "input": {"cmd": "ls"}},
            ],
        },
    })


def _make_system_line(
    uuid: str = "s1",
    parent_uuid: str | None = None,
    subtype: str = "init",
    level: str = "info",
    content: str = "system started",
    idx: int = 0,
) -> str:
    """Build a valid system-type JSONL line."""
    return json.dumps({
        "type": "system",
        "uuid": uuid,
        "parentUuid": parent_uuid,
        "timestamp": f"2026-01-01T00:00:{idx % 60:02d}Z",
        "sessionId": "s1",
        "subtype": subtype,
        "level": level,
        "content": content,
    })


def _make_unknown_line(
    msg_type: str = "future-type",
    uuid: str = "f1",
    parent_uuid: str | None = None,
) -> str:
    """Build a JSONL line with an unrecognized type."""
    return json.dumps({
        "type": msg_type,
        "uuid": uuid,
        "parentUuid": parent_uuid,
        "timestamp": "2026-01-01T00:00:03Z",
        "sessionId": "s1",
    })


_TRUNCATED_LINE = '{"type":"user","uuid":"u-trunc","parentUuid":null,'


def _write_lines(path: Path, lines: list[str]) -> Path:
    """Write lines to a JSONL file, joining with newlines."""
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _make_mixed_jsonl(path: Path, count: int = 10) -> Path:
    """Create a JSONL file with user/assistant/system/unknown lines."""
    lines: list[str] = []
    for i in range(count):
        variant = i % 4
        if variant == 0:
            lines.append(_make_user_line(
                uuid=f"u{i}", parent_uuid=None, content=f"msg {i}", idx=i,
            ))
        elif variant == 1:
            lines.append(_make_assistant_line(
                uuid=f"a{i}", parent_uuid=f"u{i-1}",
                request_id=f"r{i}", text_blocks=[f"response {i}"], idx=i,
            ))
        elif variant == 2:
            lines.append(_make_system_line(
                uuid=f"s{i}", parent_uuid=f"a{i-1}",
                content=f"system {i}", idx=i,
            ))
        else:
            lines.append(_make_unknown_line(
                msg_type=f"weird-{i}", uuid=f"w{i}", parent_uuid=f"a{i-1}",
            ))
    return _write_lines(path, lines)


# ===========================================================================
# M1 — FUNC/happy: raw_json == {} after parse
# Traces To: NFR-001, §Interface Contract BaseMessage._from_raw
# ===========================================================================


class TestM1RawJsonEmptyAfterParse:
    """All parsed messages must have raw_json == {} (empty dict)."""

    def test_user_message_raw_json_empty(self, tmp_path: Path) -> None:
        """[unit] UserMessage.raw_json is {} after parse."""
        p = _write_lines(tmp_path / "m1.jsonl", [_make_user_line()])
        result = SessionParser().parse(p)
        assert len(result.messages) == 1
        msg = result.messages[0]
        # Kill: implementation that still does dict(raw) would have non-empty raw_json
        assert msg.raw_json == {}
        assert isinstance(msg, UserMessage)

    def test_assistant_message_raw_json_empty(self, tmp_path: Path) -> None:
        """[unit] AssistantMessage.raw_json is {} after parse."""
        p = _write_lines(
            tmp_path / "m1a.jsonl", [_make_assistant_with_tool_line()]
        )
        result = SessionParser().parse(p)
        assert len(result.messages) == 1
        msg = result.messages[0]
        assert msg.raw_json == {}
        assert isinstance(msg, AssistantMessage)

    def test_ten_mixed_messages_raw_json_all_empty(self, tmp_path: Path) -> None:
        """[unit] All 10 messages from mixed types have raw_json == {}."""
        p = _make_mixed_jsonl(tmp_path / "m1mix.jsonl", count=10)
        result = SessionParser().parse(p)
        assert len(result.messages) == 10
        for i, msg in enumerate(result.messages):
            assert msg.raw_json == {}, (
                f"Message {i} (type={msg.type}) has non-empty raw_json: "
                f"keys={list(msg.raw_json.keys())}"
            )


# ===========================================================================
# M2 — FUNC/happy: _extract_common_kwargs returns raw_json: {}
# Traces To: NFR-001, §Interface Contract _extract_common_kwargs
# ===========================================================================


class TestM2ExtractCommonKwargsRawJsonEmpty:
    """_extract_common_kwargs must return raw_json as empty dict."""

    def test_returns_empty_dict_for_raw_json(self) -> None:
        """[unit] raw_json key maps to {} not dict(raw)."""
        raw: dict[str, Any] = {
            "type": "user",
            "uuid": "abc-123",
            "parentUuid": None,
            "timestamp": "2026-01-01T00:00:00Z",
            "sessionId": "s1",
        }
        kwargs = _extract_common_kwargs(raw)
        # Kill: old implementation returns dict(raw) with 5 keys
        assert kwargs["raw_json"] == {}
        # Ensure other fields are still extracted correctly
        assert kwargs["uuid"] == "abc-123"
        assert kwargs["parent_uuid"] is None
        assert kwargs["timestamp"] == "2026-01-01T00:00:00Z"
        assert kwargs["session_id"] == "s1"

    def test_raw_json_empty_dict_type_confirmed(self) -> None:
        """[unit] raw_json is an empty dict (confirmed type and content)."""
        raw: dict[str, Any] = {"type": "user", "uuid": "x"}
        kwargs = _extract_common_kwargs(raw)
        assert kwargs["raw_json"] == {}
        assert isinstance(kwargs["raw_json"], dict)
        assert len(kwargs["raw_json"]) == 0
        # Kill: dict(raw) returns dict with 2 keys, not 0
        assert "type" not in kwargs["raw_json"], (
            "raw_json should be empty but contains 'type' key"
        )


# ===========================================================================
# M3 — FUNC/regression: field values preserved after raw_json optimization
# Traces To: §Interface Contract BaseMessage._from_raw
# ===========================================================================


class TestM3FieldValuesPreserved:
    """All fields (uuid, parent_uuid, timestamp, etc.) must remain correct."""

    def test_user_message_fields_correct(self, tmp_path: Path) -> None:
        """[unit] UserMessage fields match original JSON data."""
        p = _write_lines(tmp_path / "m3u.jsonl", [_make_user_line()])
        result = SessionParser().parse(p)
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        # Kill: field extraction was accidentally removed
        assert msg.uuid == "u1"
        assert msg.parent_uuid is None
        assert msg.timestamp == "2026-01-01T00:00:00Z"
        assert msg.session_id == "s1"
        assert msg.cwd == "/home"
        # message.content must be "hello"
        assert isinstance(msg.message, dict)
        assert msg.message.get("content") == "hello"

    def test_assistant_message_fields_correct(self, tmp_path: Path) -> None:
        """[unit] AssistantMessage fields + content_blocks preserved."""
        p = _write_lines(
            tmp_path / "m3a.jsonl", [_make_assistant_with_tool_line()]
        )
        result = SessionParser().parse(p)
        msg = result.messages[0]
        assert isinstance(msg, AssistantMessage)
        assert msg.uuid == "a1"
        assert msg.parent_uuid is None
        assert msg.request_id == "r1"
        # Content blocks: 1 text + 1 tool_use
        assert len(msg.content_blocks) == 2
        assert msg.content_blocks[0].type == "text"
        assert msg.content_blocks[0].text == "response text"
        assert msg.content_blocks[1].type == "tool_use"
        assert msg.content_blocks[1].name == "bash"

    def test_system_message_fields_correct(self, tmp_path: Path) -> None:
        """[unit] SystemMessage fields preserved."""
        p = _write_lines(tmp_path / "m3s.jsonl", [_make_system_line()])
        result = SessionParser().parse(p)
        msg = result.messages[0]
        assert isinstance(msg, SystemMessage)
        assert msg.uuid == "s1"
        assert msg.parent_uuid is None
        assert msg.subtype == "init"
        assert msg.level == "info"
        assert msg.content == "system started"


# ===========================================================================
# M4 — FUNC/regression: MessageTree.build still works after optimization
# Traces To: §Interface Contract + IAPI-004
# ===========================================================================


class TestM4MessageTreeBuildStillWorks:
    """MessageTree.build must produce identical results with raw_json == {}."""

    def test_tree_structure_with_mixed_messages(self, tmp_path: Path) -> None:
        """[unit] Tree roots, children, orphans match expected structure."""
        lines = [
            _make_user_line(uuid="u0", parent_uuid=None),
            _make_assistant_line(uuid="a1", parent_uuid="u0", request_id="r1"),
            _make_system_line(uuid="s2", parent_uuid="a1", subtype="result", content="done"),
        ]
        p = _write_lines(tmp_path / "m4.jsonl", lines)
        result = SessionParser().parse(p)
        tree = MessageTree.build(result.messages)

        # Kill: if uuid/parent_uuid not extracted, tree breaks
        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "u0"
        assert len(tree.children["u0"]) == 1
        assert tree.children["u0"][0].uuid == "a1"
        assert len(tree.children["a1"]) == 1
        assert tree.children["a1"][0].uuid == "s2"
        assert len(tree.orphans) == 0
        assert len(tree.by_uuid) == 3
        # Kill: raw_json not emptied — check each node
        for node_uuid, node in tree.by_uuid.items():
            assert node.raw_json == {}, (
                f"Node {node_uuid} has non-empty raw_json: {list(node.raw_json.keys())}"
            )

    def test_tree_with_orphan(self, tmp_path: Path) -> None:
        """[unit] Orphan detection still works with raw_json == {}."""
        lines = [
            _make_user_line(uuid="u0", parent_uuid=None),
            _make_user_line(uuid="u1", parent_uuid="nonexistent", content="orphan"),
        ]
        p = _write_lines(tmp_path / "m4orphan.jsonl", lines)
        result = SessionParser().parse(p)
        tree = MessageTree.build(result.messages)

        assert len(tree.orphans) == 1
        assert tree.orphans[0].uuid == "u1"
        assert tree.orphans[0].parent_uuid == "nonexistent"
        # Kill: orphan's raw_json must also be empty
        assert tree.orphans[0].raw_json == {}


# ===========================================================================
# M5 — FUNC/error: truncated/unknown lines unaffected by optimization
# Traces To: §Interface Contract BaseMessage._from_raw
# ===========================================================================


class TestM5ErrorPathsUnaffected:
    """Truncated lines and unknown types still produce warnings correctly."""

    def test_truncated_line_produces_warning(self, tmp_path: Path) -> None:
        """[unit] Truncated JSON line yields warning, not crash."""
        lines = [_make_user_line(), _TRUNCATED_LINE, _make_assistant_line()]
        p = _write_lines(tmp_path / "m5trunc.jsonl", lines)
        result = SessionParser().parse(p)
        # Only 2 valid messages (user + assistant), truncated skipped
        assert len(result.messages) == 2
        # At least 1 warning for the truncated line
        assert len(result.warnings) >= 1
        # Kill: raw_json optimization broke the truncation path
        assert result.messages[0].raw_json == {}
        assert result.messages[1].raw_json == {}

    def test_unknown_type_creates_unknown_message(self, tmp_path: Path) -> None:
        """[unit] Unknown type → UnknownMessage with raw_type preserved."""
        lines = [_make_unknown_line()]
        p = _write_lines(tmp_path / "m5unknown.jsonl", lines)
        result = SessionParser().parse(p)
        assert len(result.messages) == 1
        msg = result.messages[0]
        assert isinstance(msg, UnknownMessage)
        # Kill: raw_json optimization broke UnknownMessage creation
        assert msg.raw_type == "future-type"
        assert msg.raw_json == {}
        assert msg.uuid == "f1"
        # Warning for unknown type must be present
        assert len(result.warnings) >= 1
        assert "future-type" in result.warnings[0].message


# ===========================================================================
# M6 — BNDRY/edge: empty JSONL file (0 lines)
# Traces To: §Implementation Summary
# ===========================================================================


class TestM6EmptyFile:
    """Empty file produces empty ParseResult."""

    def test_empty_file_zero_messages_zero_warnings(self, tmp_path: Path) -> None:
        """[unit] 0-line file → empty messages and warnings."""
        p = tmp_path / "m6empty.jsonl"
        p.write_text("", encoding="utf-8")
        result = SessionParser().parse(p)
        assert result.messages == []
        assert result.warnings == []
        assert result.line_count == 0


# ===========================================================================
# M7 — BNDRY/edge: blank-lines-only file (10 blank lines)
# Traces To: §Implementation Summary
# ===========================================================================


class TestM7BlankLinesOnly:
    """File with only blank lines produces empty ParseResult."""

    def test_ten_blank_lines_zero_messages(self, tmp_path: Path) -> None:
        """[unit] 10 blank lines → 0 messages, 0 warnings."""
        p = _write_lines(tmp_path / "m7blank.jsonl", [""] * 10)
        result = SessionParser().parse(p)
        assert result.messages == []
        assert result.warnings == []


# ===========================================================================
# M8 — BNDRY/edge: single-line file
# Traces To: §Implementation Summary
# ===========================================================================


class TestM8SingleLineFile:
    """Single-line file has raw_json == {} and correct fields."""

    def test_single_user_message(self, tmp_path: Path) -> None:
        """[unit] Single user message has empty raw_json."""
        p = _write_lines(tmp_path / "m8single.jsonl", [_make_user_line()])
        result = SessionParser().parse(p)
        assert len(result.messages) == 1
        msg = result.messages[0]
        assert isinstance(msg, UserMessage)
        # Kill: single message boundary still copies raw_json
        assert msg.raw_json == {}
        assert msg.uuid == "u1"
        assert msg.parent_uuid is None


# ===========================================================================
# M9 — PERF/memory: 100K mixed messages peak memory <= 1 GB
# Traces To: NFR-001, FR-010 AC-2
# ===========================================================================


class TestM9PeakMemory100KMixed:
    """100K mixed user/assistant messages with tracemalloc <= 1 GB."""

    @pytest.fixture
    def file_100k_mixed(self, tmp_path: Path) -> Path:
        """Generate 100K lines alternating user/assistant with content."""
        p = tmp_path / "m9_100k_mixed.jsonl"
        lines: list[str] = []
        for i in range(1, 100_001):
            if i % 2 == 1:
                lines.append(json.dumps({
                    "type": "user",
                    "uuid": f"u{i}",
                    "parentUuid": None,
                    "timestamp": f"2026-01-01T00:00:{(i-1)%60:02d}Z",
                    "sessionId": "s1",
                    "cwd": "/home",
                    "message": {"role": "user", "content": f"line {i}"},
                }))
            else:
                lines.append(json.dumps({
                    "type": "assistant",
                    "uuid": f"a{i}",
                    "parentUuid": f"u{i-1}",
                    "timestamp": f"2026-01-01T00:00:{(i-1)%60:02d}Z",
                    "sessionId": "s1",
                    "requestId": f"r{i}",
                    "message": {
                        "role": "assistant",
                        "content": [
                            {"type": "text", "text": f"response {i}"},
                            {"type": "thinking", "thinking": f"pondering {i}"},
                        ],
                    },
                }))
        p.write_text("\n".join(lines), encoding="utf-8")
        return p

    def test_peak_memory_under_1gb_mixed(self, file_100k_mixed: Path) -> None:
        """[unit] 100K mixed messages: peak memory <= 1 GB and raw_json empty."""
        tracemalloc.start()
        parser = SessionParser()
        result = parser.parse(file_100k_mixed)
        _current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        one_gb = 1024 * 1024 * 1024  # 1,073,741,824 bytes
        # Kill: raw_json still holding full copies → peak >> 1 GB
        assert peak <= one_gb, (
            f"Peak memory {peak / (1024*1024):.1f} MB exceeds 1 GB limit"
        )
        # Also verify correctness (not just memory)
        assert len(result.messages) == 100_000
        # Kill: verify raw_json is actually empty (not just memory ok)
        for msg in result.messages[:100]:
            assert msg.raw_json == {}, (
                f"Message {msg.uuid} has non-empty raw_json: "
                f"{list(msg.raw_json.keys())}"
            )


# ===========================================================================
# M10 — PERF/memory: 100K large-content assistant messages peak <= 1 GB
# Traces To: NFR-001, FR-010 AC-2
# ===========================================================================


class TestM10PeakMemory100KLargeContent:
    """100K assistant messages with 5KB content blocks: peak <= 1 GB."""

    @pytest.fixture
    def file_100k_large(self, tmp_path: Path) -> Path:
        """Generate 100K assistant messages, each with ~5KB text content."""
        p = tmp_path / "m10_100k_large.jsonl"
        payload = "A" * 5000
        lines: list[str] = []
        for i in range(1, 100_001):
            lines.append(json.dumps({
                "type": "assistant",
                "uuid": f"a{i}",
                "parentUuid": None,
                "timestamp": f"2026-01-01T00:00:{(i-1)%60:02d}Z",
                "sessionId": "s1",
                "requestId": f"r{i}",
                "message": {
                    "role": "assistant",
                    "content": [{"type": "text", "text": payload}],
                },
            }))
        p.write_text("\n".join(lines), encoding="utf-8")
        return p

    def test_peak_memory_under_1gb_large_content(
        self, file_100k_large: Path
    ) -> None:
        """[unit] 100K large-content assistant messages: peak <= 1 GB."""
        tracemalloc.start()
        parser = SessionParser()
        result = parser.parse(file_100k_large)
        _current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        one_gb = 1024 * 1024 * 1024
        # Kill: large content in raw_json accumulates beyond 1 GB
        assert peak <= one_gb, (
            f"Peak memory {peak / (1024*1024):.1f} MB exceeds 1 GB limit"
        )
        assert len(result.messages) == 100_000
        # Kill: verify raw_json actually empty on large-content messages
        for msg in result.messages[:50]:
            assert msg.raw_json == {}


# ===========================================================================
# M11 — PERF/memory: raw_json total footprint near zero
# Traces To: NFR-001
# ===========================================================================


class TestM11RawJsonTotalFootprintNearZero:
    """Sum of sys.getsizeof(m.raw_json) for all messages must be tiny."""

    def test_raw_json_total_footprint_small(self, tmp_path: Path) -> None:
        """[unit] raw_json dicts' combined size is minimal (all empty)."""
        p = _make_mixed_jsonl(tmp_path / "m11.jsonl", count=1000)
        result = SessionParser().parse(p)
        assert len(result.messages) == 1000

        total_raw_json_size = sum(
            sys.getsizeof(m.raw_json) for m in result.messages
        )
        # An empty dict in CPython 3.12 is ~120 bytes.
        # 1000 empty dicts = ~120 KB.
        # If raw_json were still dict(raw), each would be 500+ bytes,
        # totaling 500 KB+. We check a conservative upper bound of 200 KB.
        max_allowed = 200 * 1024  # 200 KB
        # Kill: raw_json not truly emptied → total far exceeds 200 KB
        assert total_raw_json_size <= max_allowed, (
            f"raw_json total footprint {total_raw_json_size / 1024:.1f} KB "
            f"exceeds {max_allowed / 1024:.0f} KB — raw_json not emptied"
        )

    def test_raw_json_is_empty_dict_not_full_copy(self, tmp_path: Path) -> None:
        """[unit] Each message's raw_json has zero keys, confirming empty."""
        p = _make_mixed_jsonl(tmp_path / "m11b.jsonl", count=100)
        result = SessionParser().parse(p)
        for i, msg in enumerate(result.messages):
            assert len(msg.raw_json) == 0, (
                f"Message {i} (type={msg.type}) has {len(msg.raw_json)} "
                f"keys in raw_json — expected 0"
            )


# ===========================================================================
# M12 — FUNC/regression: IncrementalSessionParser still works
# Traces To: IAPI-003, §Interface Contract
# ===========================================================================


class TestM12IncrementalParseRegression:
    """IncrementalSessionParser must work correctly with raw_json == {}."""

    def test_incremental_append_raw_json_empty(self, tmp_path: Path) -> None:
        """[unit] Incrementally appended messages have raw_json == {}."""
        from session_parser.incremental import IncrementalSessionParser

        p = tmp_path / "m12_incr.jsonl"
        # Write initial 50 lines
        initial_lines: list[str] = []
        for i in range(50):
            initial_lines.append(json.dumps({
                "type": "user",
                "uuid": f"u{i}",
                "parentUuid": None,
                "timestamp": f"2026-01-01T00:00:{i%60:02d}Z",
                "sessionId": "s1",
                "cwd": "/home",
                "message": {"role": "user", "content": f"msg {i}"},
            }))
        p.write_text("\n".join(initial_lines) + "\n", encoding="utf-8")

        parser = IncrementalSessionParser()
        result1 = parser.update(p)
        assert len(result1.messages) == 50
        # All initial messages must have empty raw_json
        for msg in result1.messages:
            assert msg.raw_json == {}

        # Append 10 more lines
        appended_lines: list[str] = []
        for i in range(50, 60):
            appended_lines.append(json.dumps({
                "type": "assistant",
                "uuid": f"a{i}",
                "parentUuid": f"u{i-1}",
                "timestamp": f"2026-01-01T00:00:{i%60:02d}Z",
                "sessionId": "s1",
                "requestId": f"r{i}",
                "message": {
                    "role": "assistant",
                    "content": [{"type": "text", "text": f"reply {i}"}],
                },
            }))
        with p.open("a", encoding="utf-8") as f:
            f.write("\n".join(appended_lines) + "\n")

        result2 = parser.update(p)
        # Kill: incremental path has different raw_json handling
        assert len(result2.new_messages) == 10
        assert len(result2.messages) == 60
        for msg in result2.new_messages:
            assert msg.raw_json == {}, (
                f"Incremental message {msg.uuid} has non-empty raw_json"
            )
        # Verify fields are correct (not just empty raw_json)
        assert result2.new_messages[0].uuid == "a50"
        assert result2.new_messages[0].parent_uuid == "u49"
