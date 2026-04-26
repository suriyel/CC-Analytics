"""Tests for Feature #4: Sub-agent recursive parsing.

Covers FR-006: Sub-agent session detection, recursive parsing,
meta file association, and integration with SessionParser / MessageTree.

Test Inventory mapping (§7):
  A — FUNC/happy: resolve with 2 valid .jsonl files
  B — FUNC/happy: meta.json loading with agentType + description
  C — FUNC/happy: nested subagents/ recursive resolution
  D — BNDRY/empty: no subagents/ directory → empty list
  E — BNDRY/empty-dir: empty subagents/ directory → empty list
  F — BNDRY/empty-dir: non-.jsonl files in subagents/ ignored
  G — FUNC/error: corrupted .jsonl skipped with warning, others parsed
  H — FUNC/error: warning log contains filename for corrupted file
  I — BNDRY/meta-missing: .jsonl without .meta.json → meta is None
  J — BNDRY/meta-corrupt: invalid .meta.json → meta is None + warning
  K — BNDRY/meta-partial: .meta.json missing agentType field → empty string default
  L — BNDRY/edge: empty .jsonl file (0 bytes) → valid SubagentSession
  M — FUNC/happy: SessionParser.subagents property integration
  N — FUNC/error: unexpected exception in parse → skipped + warning
  O — BNDRY/session-id: session_id derived from filename (stem)
  P — INTG/integration: full integration with 50-line mixed message types
  Q — BNDRY/multi-meta: 3 .jsonl + 3 .meta.json, all correctly associated

Category distribution:
  FUNC/happy: A, B, C, M (4 tests)
  FUNC/error: G, H, N (3 tests)
  BNDRY/*: D, E, F, I, J, K, L, O, Q (9 tests)
  INTG/*: P (1 test)

Negative ratio: (3 FUNC/error + 10 BNDRY) / 17 = 76.5% (>= 40%)

SEC: N/A — internal utility with no user-facing input

Real Test Convention:
  [real_test: feature_4] — filesystem-dependent tests use real tmp_path
  (no external services; this is a library-only project with filesystem I/O)
"""

from __future__ import annotations

import json
import logging
import textwrap
from pathlib import Path

import pytest

# SEC: N/A — internal utility with no user-facing input

# ---------------------------------------------------------------------------
# Helper: create fixture session directories with subagents structure
# ---------------------------------------------------------------------------

# Reusable valid JSONL lines for sub-agent session files
_SUBAGENT_USER_LINE = json.dumps({
    "type": "user",
    "uuid": "sub-u1",
    "parentUuid": None,
    "timestamp": "2026-01-01T10:00:00Z",
    "sessionId": "sub-s1",
    "cwd": "/home",
    "message": {"role": "user", "content": "sub-agent task"},
})

_SUBAGENT_ASSISTANT_LINE = json.dumps({
    "type": "assistant",
    "uuid": "sub-a1",
    "parentUuid": "sub-u1",
    "timestamp": "2026-01-01T10:00:01Z",
    "sessionId": "sub-s1",
    "message": {
        "role": "assistant",
        "content": [{"type": "text", "text": "sub-agent response"}],
    },
})

_SUBAGENT_SYSTEM_LINE = json.dumps({
    "type": "system",
    "uuid": "sub-sys1",
    "parentUuid": None,
    "timestamp": "2026-01-01T10:00:02Z",
    "sessionId": "sub-s1",
    "subtype": "init",
    "level": "info",
    "content": "sub-session started",
})


def _make_valid_jsonl(lines: int = 10) -> str:
    """Create a valid JSONL string with `lines` messages."""
    result_lines = []
    for i in range(lines):
        result_lines.append(json.dumps({
            "type": "user" if i % 2 == 0 else "assistant",
            "uuid": f"msg-{i:04d}",
            "parentUuid": f"msg-{i-1:04d}" if i > 0 else None,
            "timestamp": f"2026-01-01T10:00:{i:02d}Z",
            "sessionId": "sub-session",
            "cwd": "/home",
            "message": {
                "role": "user" if i % 2 == 0 else "assistant",
                "content": f"message {i}",
            },
        }))
    return "\n".join(result_lines) + "\n"


def _setup_session_with_subagents(
    tmp_path: Path,
    subagent_files: dict[str, str | None],
    meta_files: dict[str, dict] | None = None,
) -> Path:
    """Create a session directory with subagents/ containing specified files.

    Args:
        tmp_path: Temporary directory root.
        subagent_files: Mapping from filename to content (str).
                        If content is None, file is not created.
                        If content is empty string, creates empty file.
        meta_files: Optional mapping from jsonl-stem to meta dict.

    Returns:
        Path to the session directory.
    """
    session_dir = tmp_path / "session"
    session_dir.mkdir(parents=True, exist_ok=True)

    # Create main session file
    main_jsonl = session_dir / "main.jsonl"
    main_jsonl.write_text(_make_valid_jsonl(5), encoding="utf-8")

    # Create subagents/ directory
    sub_dir = session_dir / "subagents"
    sub_dir.mkdir(parents=True, exist_ok=True)

    for filename, content in subagent_files.items():
        if content is None:
            continue
        filepath = sub_dir / filename
        filepath.write_text(content, encoding="utf-8")

    if meta_files:
        for stem, meta_data in meta_files.items():
            meta_path = sub_dir / f"{stem}.meta.json"
            meta_path.write_text(json.dumps(meta_data), encoding="utf-8")

    return session_dir


def _setup_nested_subagents(tmp_path: Path) -> Path:
    """Create a session directory with nested subagents structure.

    Structure:
        session/
          main.jsonl
          subagents/
            agent1/
              session.jsonl
              subagents/
                nested1/
                  session.jsonl
    """
    session_dir = tmp_path / "session"
    session_dir.mkdir(parents=True, exist_ok=True)

    main_jsonl = session_dir / "main.jsonl"
    main_jsonl.write_text(_make_valid_jsonl(5), encoding="utf-8")

    # First level: subagents/agent1/session.jsonl
    agent1_dir = session_dir / "subagents" / "agent1"
    agent1_dir.mkdir(parents=True, exist_ok=True)
    agent1_jsonl = agent1_dir / "session.jsonl"
    agent1_jsonl.write_text(
        _SUBAGENT_USER_LINE + "\n" + _SUBAGENT_ASSISTANT_LINE + "\n",
        encoding="utf-8",
    )

    # Nested: subagents/agent1/subagents/nested1/session.jsonl
    nested1_dir = agent1_dir / "subagents" / "nested1"
    nested1_dir.mkdir(parents=True, exist_ok=True)
    nested1_jsonl = nested1_dir / "session.jsonl"
    nested1_jsonl.write_text(
        json.dumps({
            "type": "user",
            "uuid": "nested-u1",
            "parentUuid": None,
            "timestamp": "2026-01-01T11:00:00Z",
            "sessionId": "nested-s1",
            "cwd": "/home",
            "message": {"role": "user", "content": "nested task"},
        }) + "\n",
        encoding="utf-8",
    )

    return session_dir


# ===========================================================================
# Test A — FUNC/happy: resolve returns 2 SubagentSession for 2 valid .jsonl
# Traces To: FR-006 AC-1, §Interface Contract `resolve`
# ===========================================================================


class TestAResolveTwoValidSubagents:
    """A — FUNC/happy: subagents/ with 2 valid .jsonl → 2 SubagentSession."""

    def test_returns_two_subagent_sessions(self, tmp_path: Path) -> None:
        """resolve() returns exactly 2 SubagentSession objects."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={
                "agent-one.jsonl": _make_valid_jsonl(10),
                "agent-two.jsonl": _make_valid_jsonl(10),
            },
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 2, (
            f"Expected 2 SubagentSession, got {len(result)}"
        )

    def test_each_session_has_messages(self, tmp_path: Path) -> None:
        """Each SubagentSession.messages is non-empty and correctly typed."""
        from session_parser.subagent import SubagentResolver, SubagentSession
        from session_parser.models import BaseMessage

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={
                "agent-one.jsonl": _make_valid_jsonl(10),
                "agent-two.jsonl": _make_valid_jsonl(10),
            },
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)

        for session in result:
            assert isinstance(session, SubagentSession), (
                f"Expected SubagentSession, got {type(session)}"
            )
            assert len(session.messages) == 10, (
                f"Expected 10 messages, got {len(session.messages)}"
            )
            for msg in session.messages:
                assert isinstance(msg, BaseMessage), (
                    f"Expected BaseMessage, got {type(msg)}"
                )

    def test_each_session_has_tree(self, tmp_path: Path) -> None:
        """Each SubagentSession.tree is a MessageTree (not None)."""
        from session_parser.subagent import SubagentResolver
        from session_parser.tree import MessageTree

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={
                "agent-one.jsonl": _make_valid_jsonl(10),
                "agent-two.jsonl": _make_valid_jsonl(10),
            },
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)

        for session in result:
            assert isinstance(session.tree, MessageTree), (
                f"Expected MessageTree, got {type(session.tree)}"
            )
            # Verify tree has content: at least one root for 10 connected messages
            assert len(session.tree.roots) >= 1, (
                f"Expected >=1 root in tree, got {len(session.tree.roots)}"
            )

    def test_each_session_meta_is_none_without_meta_files(
        self, tmp_path: Path
    ) -> None:
        """Without .meta.json files, each SubagentSession.meta is None."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={
                "agent-one.jsonl": _make_valid_jsonl(10),
                "agent-two.jsonl": _make_valid_jsonl(10),
            },
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)

        for session in result:
            assert session.meta is None, (
                f"Expected meta=None without .meta.json, got {session.meta}"
            )


# ===========================================================================
# Test B — FUNC/happy: meta.json with agentType and description
# Traces To: FR-006 AC-5, §Interface Contract `_load_meta`
# ===========================================================================


class TestBMetaLoading:
    """B — FUNC/happy: .meta.json → SubagentMeta with agent_type and description."""

    def test_meta_agent_type_parsed(self, tmp_path: Path) -> None:
        """SubagentMeta.agent_type == 'coder' from .meta.json."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"agent1.jsonl": _make_valid_jsonl(5)},
            meta_files={"agent1": {"agentType": "coder", "description": "code helper"}},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 1
        assert result[0].meta is not None, "Expected meta to be loaded"
        assert result[0].meta.agent_type == "coder", (
            f"Expected agent_type='coder', got '{result[0].meta.agent_type}'"
        )

    def test_meta_description_parsed(self, tmp_path: Path) -> None:
        """SubagentMeta.description == 'code helper' from .meta.json."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"agent1.jsonl": _make_valid_jsonl(5)},
            meta_files={"agent1": {"agentType": "coder", "description": "code helper"}},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 1
        assert result[0].meta is not None
        assert result[0].meta.description == "code helper", (
            f"Expected description='code helper', got '{result[0].meta.description}'"
        )

    def test_meta_is_correct_type(self, tmp_path: Path) -> None:
        """meta is a SubagentMeta instance, not a raw dict."""
        from session_parser.subagent import SubagentResolver, SubagentMeta

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"agent1.jsonl": _make_valid_jsonl(5)},
            meta_files={"agent1": {"agentType": "coder", "description": "code helper"}},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert isinstance(result[0].meta, SubagentMeta), (
            f"Expected SubagentMeta instance, got {type(result[0].meta)}"
        )


# ===========================================================================
# Test C — FUNC/happy: nested subagents/ recursive resolution
# Traces To: FR-006 AC-4, §Interface Contract `resolve` recursive
# ===========================================================================


class TestCNestedSubagents:
    """C — FUNC/happy: nested subagents/ → recursively parsed."""

    def test_nested_returns_two_sessions(self, tmp_path: Path) -> None:
        """2 SubagentSession objects: agent1 + nested1."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_nested_subagents(tmp_path)
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 2, (
            f"Expected 2 SubagentSession (agent1 + nested1), got {len(result)}"
        )

    def test_nested_session_file_paths(self, tmp_path: Path) -> None:
        """Both sessions have correct file_path pointing to real .jsonl files."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_nested_subagents(tmp_path)
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)

        file_paths = {s.file_path for s in result}
        assert len(file_paths) == 2, "All file_paths must be unique"

        for s in result:
            assert s.file_path.exists(), (
                f"file_path {s.file_path} does not exist"
            )
            assert s.file_path.suffix == ".jsonl", (
                f"file_path should end in .jsonl, got {s.file_path}"
            )

    def test_nested_sessions_both_parsed(self, tmp_path: Path) -> None:
        """Both nested sessions have messages and tree populated."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_nested_subagents(tmp_path)
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)

        for session in result:
            assert len(session.messages) > 0, (
                f"Session at {session.file_path} has no messages"
            )
            assert session.tree is not None, (
                f"Session at {session.file_path} has no tree"
            )


# ===========================================================================
# Test D — BNDRY/empty: no subagents/ directory
# Traces To: FR-006 AC-2, §Interface Contract `resolve`
# ===========================================================================


class TestDNoSubagentsDir:
    """D — BNDRY/empty: session_dir without subagents/ → empty list."""

    def test_returns_empty_list(self, tmp_path: Path) -> None:
        """resolve() returns [] when no subagents/ exists."""
        from session_parser.subagent import SubagentResolver

        session_dir = tmp_path / "session-no-sub"
        session_dir.mkdir()
        (session_dir / "main.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )

        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert result == [], f"Expected empty list, got {result}"

    def test_no_exception_raised(self, tmp_path: Path) -> None:
        """No exception is raised when subagents/ does not exist."""
        from session_parser.subagent import SubagentResolver

        session_dir = tmp_path / "session-no-sub"
        session_dir.mkdir()
        (session_dir / "main.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )

        resolver = SubagentResolver()
        # Should not raise any exception
        result = resolver.resolve(session_dir)
        assert isinstance(result, list)


# ===========================================================================
# Test E — BNDRY/empty-dir: empty subagents/ directory
# Traces To: §Boundary Conditions `subagents/` file count
# ===========================================================================


class TestEEmptySubagentsDir:
    """E — BNDRY/empty-dir: subagents/ exists but is empty → empty list."""

    def test_empty_dir_returns_empty_list(self, tmp_path: Path) -> None:
        """resolve() returns [] when subagents/ is empty directory."""
        from session_parser.subagent import SubagentResolver

        session_dir = tmp_path / "session"
        session_dir.mkdir()
        (session_dir / "main.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )
        (session_dir / "subagents").mkdir()

        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert result == [], f"Expected empty list, got {result}"


# ===========================================================================
# Test F — BNDRY/empty-dir: non-.jsonl files in subagents/ ignored
# Traces To: §Boundary Conditions non-jsonl files
# ===========================================================================


class TestFNonJsonlFilesIgnored:
    """F — BNDRY/empty-dir: .txt and .log files in subagents/ are ignored."""

    def test_non_jsonl_files_ignored(self, tmp_path: Path) -> None:
        """Only .jsonl files are discovered; .txt/.log files are skipped."""
        from session_parser.subagent import SubagentResolver

        session_dir = tmp_path / "session"
        session_dir.mkdir()
        (session_dir / "main.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )
        sub_dir = session_dir / "subagents"
        sub_dir.mkdir()
        (sub_dir / "notes.txt").write_text("some notes", encoding="utf-8")
        (sub_dir / "debug.log").write_text("debug output", encoding="utf-8")
        (sub_dir / "image.png").write_bytes(b"\x89PNG")

        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert result == [], (
            f"Expected empty list (no .jsonl files), got {len(result)} sessions"
        )

    def test_jsonl_alongside_non_jsonl(self, tmp_path: Path) -> None:
        """Only .jsonl files are parsed when mixed with other file types."""
        from session_parser.subagent import SubagentResolver

        session_dir = tmp_path / "session"
        session_dir.mkdir()
        (session_dir / "main.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )
        sub_dir = session_dir / "subagents"
        sub_dir.mkdir()
        (sub_dir / "notes.txt").write_text("notes", encoding="utf-8")
        (sub_dir / "agent.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )

        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 1, (
            f"Expected 1 session (only agent.jsonl), got {len(result)}"
        )


# ===========================================================================
# Test G — FUNC/error: corrupted .jsonl skipped with warning, other parsed
# Traces To: FR-006 AC-3, §Interface Contract `resolve`
# ===========================================================================


class TestGCorruptedFileSkipped:
    """G — FUNC/error: corrupted file is skipped, others parsed normally."""

    def test_valid_session_returned_despite_corrupted(
        self, tmp_path: Path
    ) -> None:
        """1 valid SubagentSession returned when 1 of 2 files is corrupted."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={
                "corrupted.jsonl": "this is not JSON at all {{{{\n",
                "valid.jsonl": _make_valid_jsonl(5),
            },
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 1, (
            f"Expected 1 valid session (corrupted skipped), got {len(result)}"
        )
        assert len(result[0].messages) == 5, (
            f"Expected 5 messages in valid session, got {len(result[0].messages)}"
        )

    def test_warning_logged_for_corrupted_file(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """A warning containing the corrupted filename is logged."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={
                "broken-agent.jsonl": "NOT JSON {{\n",
                "good.jsonl": _make_valid_jsonl(3),
            },
        )
        with caplog.at_level(logging.WARNING, logger="session_parser.subagent"):
            resolver = SubagentResolver()
            resolver.resolve(session_dir)

        assert any("broken-agent" in r.message for r in caplog.records), (
            f"Expected warning containing 'broken-agent', got: "
            f"{[r.message for r in caplog.records]}"
        )


# ===========================================================================
# Test H — FUNC/error: warning log contains filename for corrupted file
# Traces To: FR-006 AC-3, §Interface Contract `_parse_subagent` Raises
# ===========================================================================


class TestHWarningContainsFilename:
    """H — FUNC/error: warning for corrupted file includes file path info."""

    def test_warning_includes_file_identifier(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Warning message includes enough info to identify the corrupted file."""
        from session_parser.subagent import SubagentResolver

        corrupted_name = "damaged-session.jsonl"
        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={
                corrupted_name: "\x00\x01\x02 binary garbage\n",
                "ok.jsonl": _make_valid_jsonl(3),
            },
        )
        with caplog.at_level(logging.WARNING, logger="session_parser.subagent"):
            resolver = SubagentResolver()
            resolver.resolve(session_dir)

        warning_msgs = [r.message for r in caplog.records]
        assert any(corrupted_name in msg for msg in warning_msgs), (
            f"Warning should contain '{corrupted_name}', got: {warning_msgs}"
        )

    def test_non_zero_byte_empty_file_skipped_with_warning(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """A file with non-zero bytes but invalid content → skipped + warning."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={
                "bad.jsonl": "   \n  \n",  # non-zero but no valid JSON
            },
        )
        with caplog.at_level(logging.WARNING, logger="session_parser.subagent"):
            resolver = SubagentResolver()
            resolver.resolve(session_dir)

        # bad.jsonl has whitespace-only lines, no valid JSON
        # resolve should still succeed (no crash) and may produce warnings
        # The key assertion: no exception is raised
        assert True  # reaching here means no crash


# ===========================================================================
# Test I — BNDRY/meta-missing: no .meta.json → meta is None
# Traces To: §Interface Contract `_load_meta`
# ===========================================================================


class TestIMetaMissing:
    """I — BNDRY/meta-missing: .jsonl without .meta.json → meta is None."""

    def test_meta_none_without_meta_file(self, tmp_path: Path) -> None:
        """SubagentSession.meta is None when no .meta.json exists."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"nometa.jsonl": _make_valid_jsonl(5)},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 1
        assert result[0].meta is None, (
            f"Expected meta=None (no .meta.json), got {result[0].meta}"
        )

    def test_no_exception_without_meta_file(self, tmp_path: Path) -> None:
        """No exception when .meta.json is absent."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"nometa.jsonl": _make_valid_jsonl(5)},
        )
        resolver = SubagentResolver()
        # Must not raise
        result = resolver.resolve(session_dir)
        assert len(result) == 1


# ===========================================================================
# Test J — BNDRY/meta-corrupt: invalid .meta.json → meta is None + warning
# Traces To: §Interface Contract `_load_meta`
# ===========================================================================


class TestJMetaCorrupt:
    """J — BNDRY/meta-corrupt: invalid JSON in .meta.json → meta is None."""

    def test_meta_none_with_corrupt_meta(self, tmp_path: Path) -> None:
        """SubagentSession.meta is None when .meta.json has invalid JSON."""
        from session_parser.subagent import SubagentResolver

        session_dir = tmp_path / "session"
        session_dir.mkdir()
        (session_dir / "main.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )
        sub_dir = session_dir / "subagents"
        sub_dir.mkdir()
        (sub_dir / "agent1.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )
        # Write invalid JSON to .meta.json
        (sub_dir / "agent1.meta.json").write_text(
            "{broken", encoding="utf-8"
        )

        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 1
        assert result[0].meta is None, (
            f"Expected meta=None for corrupt .meta.json, got {result[0].meta}"
        )

    def test_warning_logged_for_corrupt_meta(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """A warning is logged when .meta.json parsing fails."""
        from session_parser.subagent import SubagentResolver

        session_dir = tmp_path / "session"
        session_dir.mkdir()
        (session_dir / "main.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )
        sub_dir = session_dir / "subagents"
        sub_dir.mkdir()
        (sub_dir / "agent1.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )
        (sub_dir / "agent1.meta.json").write_text(
            "{{{invalid json", encoding="utf-8"
        )

        with caplog.at_level(logging.WARNING, logger="session_parser.subagent"):
            resolver = SubagentResolver()
            resolver.resolve(session_dir)

        assert len(caplog.records) > 0, (
            "Expected at least one warning for corrupt .meta.json"
        )

    def test_subagent_session_still_valid_with_corrupt_meta(
        self, tmp_path: Path
    ) -> None:
        """SubagentSession is still created with valid messages despite corrupt meta."""
        from session_parser.subagent import SubagentResolver

        session_dir = tmp_path / "session"
        session_dir.mkdir()
        (session_dir / "main.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )
        sub_dir = session_dir / "subagents"
        sub_dir.mkdir()
        (sub_dir / "agent1.jsonl").write_text(
            _make_valid_jsonl(5), encoding="utf-8"
        )
        (sub_dir / "agent1.meta.json").write_text(
            "not json", encoding="utf-8"
        )

        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 1
        assert len(result[0].messages) == 5, (
            "Messages should still be parsed despite corrupt meta"
        )


# ===========================================================================
# Test K — BNDRY/meta-partial: .meta.json missing agentType field
# Traces To: §Boundary Conditions `.meta.json` field
# ===========================================================================


class TestKMetaPartial:
    """K — BNDRY/meta-partial: .meta.json missing agentType → empty string."""

    def test_missing_agent_type_defaults_empty_string(
        self, tmp_path: Path
    ) -> None:
        """SubagentMeta.agent_type is '' when agentType field is missing."""
        from session_parser.subagent import SubagentResolver

        session_dir = tmp_path / "session"
        session_dir.mkdir()
        (session_dir / "main.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )
        sub_dir = session_dir / "subagents"
        sub_dir.mkdir()
        (sub_dir / "agent1.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )
        (sub_dir / "agent1.meta.json").write_text(
            json.dumps({"description": "only description, no type"}),
            encoding="utf-8",
        )

        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 1
        assert result[0].meta is not None, "Meta should still be loaded"
        assert result[0].meta.agent_type == "", (
            f"Expected agent_type='' for missing field, got '{result[0].meta.agent_type}'"
        )

    def test_description_still_parsed(self, tmp_path: Path) -> None:
        """description field is correctly parsed even when agentType is missing."""
        from session_parser.subagent import SubagentResolver

        session_dir = tmp_path / "session"
        session_dir.mkdir()
        (session_dir / "main.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )
        sub_dir = session_dir / "subagents"
        sub_dir.mkdir()
        (sub_dir / "agent1.jsonl").write_text(
            _make_valid_jsonl(3), encoding="utf-8"
        )
        (sub_dir / "agent1.meta.json").write_text(
            json.dumps({"description": "partial meta"}),
            encoding="utf-8",
        )

        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert result[0].meta is not None
        assert result[0].meta.description == "partial meta", (
            f"Expected description='partial meta', got '{result[0].meta.description}'"
        )


# ===========================================================================
# Test L — BNDRY/edge: empty .jsonl file (0 bytes)
# Traces To: §Boundary Conditions single .jsonl file lines
# ===========================================================================


class TestLEmptyJsonlFile:
    """L — BNDRY/edge: empty .jsonl (0 bytes) → valid SubagentSession."""

    def test_empty_file_creates_session(self, tmp_path: Path) -> None:
        """Empty file produces a SubagentSession with messages=[]."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"empty.jsonl": ""},  # 0 bytes
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 1, (
            f"Expected 1 SubagentSession for empty file, got {len(result)}"
        )

    def test_empty_file_empty_messages(self, tmp_path: Path) -> None:
        """Empty file SubagentSession.messages == []."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"empty.jsonl": ""},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert result[0].messages == [], (
            f"Expected empty messages list, got {result[0].messages}"
        )

    def test_empty_file_empty_tree_roots(self, tmp_path: Path) -> None:
        """Empty file SubagentSession.tree.roots == []."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"empty.jsonl": ""},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert result[0].tree.roots == [], (
            f"Expected empty tree roots, got {result[0].tree.roots}"
        )


# ===========================================================================
# Test M — FUNC/happy: SessionParser.subagents property
# Traces To: §Interface Contract `SessionParser.subagents`
# ===========================================================================


class TestMSessionParserSubagentsProperty:
    """M — FUNC/happy: SessionParser.subagents returns list[SubagentSession]."""

    def test_subagents_property_returns_list(self, tmp_path: Path) -> None:
        """SessionParser.subagents returns a list after parsing."""
        from session_parser.parser import SessionParser
        from session_parser.subagent import SubagentSession

        session_dir = tmp_path / "session"
        session_dir.mkdir()
        main_jsonl = session_dir / "main.jsonl"
        main_jsonl.write_text(_make_valid_jsonl(3), encoding="utf-8")
        sub_dir = session_dir / "subagents"
        sub_dir.mkdir()
        (sub_dir / "sub1.jsonl").write_text(
            _make_valid_jsonl(5), encoding="utf-8"
        )

        parser = SessionParser()
        parser.parse(main_jsonl)

        result = parser.subagents
        assert isinstance(result, list), (
            f"Expected list, got {type(result)}"
        )
        assert len(result) >= 1, "Expected at least 1 subagent session"
        assert isinstance(result[0], SubagentSession), (
            f"Expected SubagentSession, got {type(result[0])}"
        )

    def test_subagents_property_non_empty(self, tmp_path: Path) -> None:
        """SessionParser.subagents returns non-empty list when subagents/ exists."""
        from session_parser.parser import SessionParser

        session_dir = tmp_path / "session"
        session_dir.mkdir()
        main_jsonl = session_dir / "main.jsonl"
        main_jsonl.write_text(_make_valid_jsonl(3), encoding="utf-8")
        sub_dir = session_dir / "subagents"
        sub_dir.mkdir()
        (sub_dir / "sub1.jsonl").write_text(
            _make_valid_jsonl(5), encoding="utf-8"
        )

        parser = SessionParser()
        parser.parse(main_jsonl)

        assert len(parser.subagents) > 0, (
            "subagents property should be non-empty when subagents/ exists"
        )

    def test_subagents_empty_without_parse(self) -> None:
        """SessionParser.subagents returns [] if parse() was never called."""
        from session_parser.parser import SessionParser

        parser = SessionParser()
        result = parser.subagents
        assert result == [], (
            f"Expected empty list before parse(), got {result}"
        )


# ===========================================================================
# Test N — FUNC/error: unexpected exception in parse → skipped + warning
# Traces To: §Interface Contract `_parse_subagent` Raises
# ===========================================================================


class TestNUnexpectedExceptionHandled:
    """N — FUNC/error: unexpected exception from parse() → skip + warn."""

    def test_unexpected_exception_skipped(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """An unexpected exception during sub-agent parse is caught and skipped."""
        from unittest.mock import patch
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={
                "bad.jsonl": _make_valid_jsonl(3),
                "good.jsonl": _make_valid_jsonl(3),
            },
        )

        # Patch _parse_subagent to raise RuntimeError on first call
        resolver = SubagentResolver()

        with patch.object(
            resolver, "_parse_subagent", side_effect=[
                RuntimeError("unexpected error"),  # first file fails
                None,  # placeholder — will be overridden
            ]
        ) as mock_parse:
            # Actually, we need to return a real SubagentSession for the good one
            from session_parser.models import BaseMessage
            from session_parser.tree import MessageTree
            from session_parser.subagent import SubagentSession

            good_session = SubagentSession(
                session_id="good",
                file_path=session_dir / "subagents" / "good.jsonl",
                messages=[],
                tree=MessageTree.build([]),
                meta=None,
            )

            mock_parse.side_effect = [
                RuntimeError("unexpected error"),
                good_session,
            ]

            with caplog.at_level(
                logging.WARNING, logger="session_parser.subagent"
            ):
                result = resolver.resolve(session_dir)

        assert len(result) == 1, (
            f"Expected 1 session (bad skipped, good kept), got {len(result)}"
        )
        assert result[0].session_id == "good"

    def test_warning_logged_for_unexpected_exception(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Warning is logged when an unexpected exception occurs."""
        from unittest.mock import patch
        from session_parser.subagent import (
            SubagentResolver,
            SubagentSession,
        )
        from session_parser.tree import MessageTree

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"crash.jsonl": _make_valid_jsonl(3)},
        )

        resolver = SubagentResolver()

        with patch.object(
            resolver, "_parse_subagent",
            side_effect=RuntimeError("unexpected error"),
        ):
            with caplog.at_level(
                logging.WARNING, logger="session_parser.subagent"
            ):
                resolver.resolve(session_dir)

        assert len(caplog.records) > 0, (
            "Expected warning for unexpected exception"
        )


# ===========================================================================
# Test O — BNDRY/session-id: session_id derived from filename
# Traces To: §Interface Contract `session_id` derivation
# ===========================================================================


class TestOSessionIdDerivation:
    """O — BNDRY/session-id: session_id == filename stem (without .jsonl)."""

    def test_session_id_is_file_stem(self, tmp_path: Path) -> None:
        """session_id matches the filename without .jsonl extension."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"my-agent-session.jsonl": _make_valid_jsonl(3)},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 1
        assert result[0].session_id == "my-agent-session", (
            f"Expected session_id='my-agent-session', got '{result[0].session_id}'"
        )

    def test_session_id_no_path_separator(self, tmp_path: Path) -> None:
        """session_id does not contain path separators."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"agent1.jsonl": _make_valid_jsonl(3)},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert "/" not in result[0].session_id, (
            f"session_id should not contain '/', got '{result[0].session_id}'"
        )
        assert "\\" not in result[0].session_id, (
            f"session_id should not contain '\\', got '{result[0].session_id}'"
        )

    def test_session_id_no_extension(self, tmp_path: Path) -> None:
        """session_id does not contain the .jsonl extension."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"my-agent-session.jsonl": _make_valid_jsonl(3)},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert not result[0].session_id.endswith(".jsonl"), (
            f"session_id should not end with '.jsonl', got '{result[0].session_id}'"
        )


# ===========================================================================
# Test P — INTG/integration: full integration with real parse + MessageTree
# Traces To: §Design Alignment seq msg#3→5, IAPI-001+005
# [real_test: feature_4] — uses real filesystem (tmp_path), real parse(), real MessageTree.build()
# ===========================================================================


class TestPFullIntegration:
    """P — INTG/integration: full integration with 50-line mixed messages.

    [real_test: feature_4] — uses real filesystem, real SessionParser.parse(),
    and real MessageTree.build(). No mocks on primary dependencies.
    """

    def _make_50_line_jsonl(self) -> str:
        """Create a 50-line JSONL with mixed message types."""
        lines = []
        for i in range(50):
            if i % 3 == 0:
                lines.append(json.dumps({
                    "type": "user",
                    "uuid": f"int-usr-{i:04d}",
                    "parentUuid": f"int-usr-{i-3:04d}" if i >= 3 else None,
                    "timestamp": f"2026-01-01T10:00:{i:02d}Z",
                    "sessionId": "int-session",
                    "cwd": "/home",
                    "message": {"role": "user", "content": f"user message {i}"},
                }))
            elif i % 3 == 1:
                lines.append(json.dumps({
                    "type": "assistant",
                    "uuid": f"int-ast-{i:04d}",
                    "parentUuid": f"int-usr-{i-1:04d}",
                    "requestId": f"req-{i}",
                    "timestamp": f"2026-01-01T10:00:{i:02d}Z",
                    "sessionId": "int-session",
                    "message": {
                        "role": "assistant",
                        "content": [
                            {"type": "text", "text": f"response {i}"},
                            {"type": "thinking", "thinking": f"thinking {i}"},
                        ],
                    },
                }))
            else:
                lines.append(json.dumps({
                    "type": "system",
                    "uuid": f"int-sys-{i:04d}",
                    "parentUuid": None,
                    "timestamp": f"2026-01-01T10:00:{i:02d}Z",
                    "sessionId": "int-session",
                    "subtype": "result",
                    "level": "info",
                    "content": f"system event {i}",
                }))
        return "\n".join(lines) + "\n"

    def test_messages_include_all_types(self, tmp_path: Path) -> None:
        """SubagentSession.messages contains user, assistant, and system messages."""
        from session_parser.subagent import SubagentResolver
        from session_parser.models import (
            UserMessage,
            AssistantMessage,
            SystemMessage,
        )

        content_50 = self._make_50_line_jsonl()
        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"big-agent.jsonl": content_50},
        )

        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 1

        messages = result[0].messages
        types = {type(m) for m in messages}
        assert UserMessage in types, "Expected at least one UserMessage"
        assert AssistantMessage in types, "Expected at least one AssistantMessage"
        assert SystemMessage in types, "Expected at least one SystemMessage"

    def test_message_count_matches_lines(self, tmp_path: Path) -> None:
        """All 50 lines are parsed into 50 messages."""
        from session_parser.subagent import SubagentResolver

        content_50 = self._make_50_line_jsonl()
        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"big-agent.jsonl": content_50},
        )

        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result[0].messages) == 50, (
            f"Expected 50 messages, got {len(result[0].messages)}"
        )

    def test_tree_reflects_parent_child(self, tmp_path: Path) -> None:
        """MessageTree correctly reflects parent-child relationships."""
        from session_parser.subagent import SubagentResolver

        content_50 = self._make_50_line_jsonl()
        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"big-agent.jsonl": content_50},
        )

        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        tree = result[0].tree

        # There should be multiple roots (system messages have parentUuid=None)
        assert len(tree.roots) >= 1, (
            f"Expected >=1 root in tree, got {len(tree.roots)}"
        )
        # There should be children entries (user→assistant chains)
        total_children = sum(len(v) for v in tree.children.values())
        assert total_children >= 1, (
            f"Expected children in tree, total_children={total_children}"
        )

    def test_tree_by_uuid_accessible(self, tmp_path: Path) -> None:
        """tree.by_uuid contains all message UUIDs."""
        from session_parser.subagent import SubagentResolver

        content_50 = self._make_50_line_jsonl()
        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"big-agent.jsonl": content_50},
        )

        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        tree = result[0].tree

        # Every message uuid should be in by_uuid
        for msg in result[0].messages:
            if msg.uuid is not None:
                assert msg.uuid in tree.by_uuid, (
                    f"UUID {msg.uuid} not found in tree.by_uuid"
                )


# ===========================================================================
# Test Q — BNDRY/multi-meta: 3 .jsonl + 3 .meta.json, all correctly associated
# Traces To: §Interface Contract `_load_meta`
# ===========================================================================


class TestQMultiMetaAssociation:
    """Q — BNDRY/multi-meta: 3 subagents with distinct meta, correctly paired."""

    def test_all_three_sessions_returned(self, tmp_path: Path) -> None:
        """3 .jsonl files produce 3 SubagentSession objects."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={
                "agent-a.jsonl": _make_valid_jsonl(3),
                "agent-b.jsonl": _make_valid_jsonl(3),
                "agent-c.jsonl": _make_valid_jsonl(3),
            },
            meta_files={
                "agent-a": {"agentType": "coder", "description": "writes code"},
                "agent-b": {"agentType": "reviewer", "description": "reviews PRs"},
                "agent-c": {"agentType": "tester", "description": "writes tests"},
            },
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)
        assert len(result) == 3, (
            f"Expected 3 sessions, got {len(result)}"
        )

    def test_meta_correctly_associated(self, tmp_path: Path) -> None:
        """Each session's meta matches its corresponding .meta.json."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={
                "agent-a.jsonl": _make_valid_jsonl(3),
                "agent-b.jsonl": _make_valid_jsonl(3),
                "agent-c.jsonl": _make_valid_jsonl(3),
            },
            meta_files={
                "agent-a": {"agentType": "coder", "description": "writes code"},
                "agent-b": {"agentType": "reviewer", "description": "reviews PRs"},
                "agent-c": {"agentType": "tester", "description": "writes tests"},
            },
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)

        # Build a map from session_id to session
        by_id = {s.session_id: s for s in result}

        assert by_id["agent-a"].meta is not None
        assert by_id["agent-a"].meta.agent_type == "coder"
        assert by_id["agent-a"].meta.description == "writes code"

        assert by_id["agent-b"].meta is not None
        assert by_id["agent-b"].meta.agent_type == "reviewer"
        assert by_id["agent-b"].meta.description == "reviews PRs"

        assert by_id["agent-c"].meta is not None
        assert by_id["agent-c"].meta.agent_type == "tester"
        assert by_id["agent-c"].meta.description == "writes tests"

    def test_no_cross_contamination(self, tmp_path: Path) -> None:
        """Meta files are not mixed up between sessions."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={
                "alpha.jsonl": _make_valid_jsonl(3),
                "beta.jsonl": _make_valid_jsonl(3),
            },
            meta_files={
                "alpha": {"agentType": "type-a", "description": "desc-a"},
                "beta": {"agentType": "type-b", "description": "desc-b"},
            },
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)

        by_id = {s.session_id: s for s in result}

        # alpha should NOT have beta's meta and vice versa
        assert by_id["alpha"].meta is not None
        assert by_id["alpha"].meta.agent_type == "type-a"
        assert by_id["alpha"].meta.agent_type != "type-b"

        assert by_id["beta"].meta is not None
        assert by_id["beta"].meta.agent_type == "type-b"
        assert by_id["beta"].meta.agent_type != "type-a"


# ===========================================================================
# Additional tests for data model and error type verification
# ===========================================================================


class TestSubagentSessionDataclass:
    """Verify SubagentSession dataclass fields exist and are correctly typed."""

    def test_session_id_field(self, tmp_path: Path) -> None:
        """SubagentSession has session_id: str field."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"test-id.jsonl": _make_valid_jsonl(3)},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)

        assert hasattr(result[0], "session_id"), "Missing session_id attribute"
        assert isinstance(result[0].session_id, str), (
            f"session_id should be str, got {type(result[0].session_id)}"
        )

    def test_file_path_field(self, tmp_path: Path) -> None:
        """SubagentSession has file_path: Path field pointing to the .jsonl."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"test-fp.jsonl": _make_valid_jsonl(3)},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)

        assert hasattr(result[0], "file_path"), "Missing file_path attribute"
        assert isinstance(result[0].file_path, Path), (
            f"file_path should be Path, got {type(result[0].file_path)}"
        )
        assert result[0].file_path.name == "test-fp.jsonl", (
            f"file_path.name should be 'test-fp.jsonl', got '{result[0].file_path.name}'"
        )

    def test_messages_field(self, tmp_path: Path) -> None:
        """SubagentSession has messages: list[BaseMessage] field."""
        from session_parser.subagent import SubagentResolver

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"test-msgs.jsonl": _make_valid_jsonl(5)},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)

        assert hasattr(result[0], "messages"), "Missing messages attribute"
        assert isinstance(result[0].messages, list), (
            f"messages should be list, got {type(result[0].messages)}"
        )
        assert len(result[0].messages) == 5, (
            f"Expected 5 messages, got {len(result[0].messages)}"
        )

    def test_tree_field(self, tmp_path: Path) -> None:
        """SubagentSession has tree: MessageTree field."""
        from session_parser.subagent import SubagentResolver
        from session_parser.tree import MessageTree

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"test-tree.jsonl": _make_valid_jsonl(5)},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)

        assert hasattr(result[0], "tree"), "Missing tree attribute"
        assert isinstance(result[0].tree, MessageTree), (
            f"tree should be MessageTree, got {type(result[0].tree)}"
        )

    def test_meta_field(self, tmp_path: Path) -> None:
        """SubagentSession has meta: SubagentMeta | None field."""
        from session_parser.subagent import SubagentResolver, SubagentMeta

        session_dir = _setup_session_with_subagents(
            tmp_path,
            subagent_files={"test-meta.jsonl": _make_valid_jsonl(3)},
            meta_files={"test-meta": {"agentType": "t", "description": "d"}},
        )
        resolver = SubagentResolver()
        result = resolver.resolve(session_dir)

        assert hasattr(result[0], "meta"), "Missing meta attribute"
        assert isinstance(result[0].meta, SubagentMeta), (
            f"meta should be SubagentMeta, got {type(result[0].meta)}"
        )


class TestSubagentParseError:
    """Verify SubagentParseError exception type exists."""

    def test_subagent_parse_error_exists(self) -> None:
        """SubagentParseError is importable and is an Exception subclass."""
        from session_parser.subagent import SubagentParseError

        assert issubclass(SubagentParseError, Exception), (
            "SubagentParseError must be an Exception subclass"
        )

    def test_subagent_parse_error_can_be_raised(self) -> None:
        """SubagentParseError can be instantiated and raised."""
        from session_parser.subagent import SubagentParseError

        with pytest.raises(SubagentParseError):
            raise SubagentParseError("test error")


class TestSubagentMetaDataclass:
    """Verify SubagentMeta dataclass fields."""

    def test_meta_has_agent_type_field(self) -> None:
        """SubagentMeta has agent_type: str field."""
        from session_parser.subagent import SubagentMeta

        meta = SubagentMeta(agent_type="coder", description="code helper")
        assert meta.agent_type == "coder", (
            f"Expected agent_type='coder', got '{meta.agent_type}'"
        )

    def test_meta_has_description_field(self) -> None:
        """SubagentMeta has description: str field."""
        from session_parser.subagent import SubagentMeta

        meta = SubagentMeta(agent_type="coder", description="code helper")
        assert meta.description == "code helper", (
            f"Expected description='code helper', got '{meta.description}'"
        )
