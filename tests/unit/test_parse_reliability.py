"""Unit tests for NFR-002: Parse reliability — valid line parse completion rate >= 99.9%.

Test inventory: R1–R12
Traces to: NFR-002, FR-009 AC-1 through AC-3, §Interface Contract, §Implementation Summary

Uses fault injection: synthetic JSONL files with controlled ratios of truncated lines
are generated via the ``injected_truncated_file`` fixture.
Each test calls ``SessionParser.parse()`` and asserts on the parse result.

INTG: N/A — pure statistical verification logic, no external I/O.
All tests use ``tmp_path`` for temporary file generation, no external services.
SEC: N/A — internal parser validation with no user-facing input.

# [no integration test] — pure function, no external I/O
# real_test: feature #6 parse-reliability — validation tests for NFR-002
"""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from session_parser import SessionParser
from session_parser.models import ParseResult


# ---------------------------------------------------------------------------
# Test helper — compute valid-line parse rate
# Traces to: §Interface Contract `_compute_valid_line_rate`
# ---------------------------------------------------------------------------


def _compute_valid_line_rate(result: ParseResult, expected_valid: int) -> float:
    """Return the ratio of successfully parsed messages to expected valid lines.

    Returns 0.0 when ``expected_valid`` is 0 (division-by-zero guard).
    Traces to: §Interface Contract `_compute_valid_line_rate` postconditions.
    """
    if expected_valid <= 0:
        return 0.0
    return len(result.messages) / expected_valid


# ---------------------------------------------------------------------------
# Fault-injection fixture — generates a JSONL file with truncated lines
# Traces to: §Interface Contract `injected_truncated_file`
# ---------------------------------------------------------------------------


def _make_valid_json_line(index: int) -> str:
    """Return a valid JSONL line (user message) for the given index."""
    return (
        '{"type":"user","uuid":"u' + str(index)
        + '","parentUuid":null,'
        + '"timestamp":"2026-01-01T00:00:'
        + f"{(index - 1) % 60:02d}"
        + 'Z","sessionId":"s1","cwd":"/home",'
        + '"message":{"role":"user","content":"line '
        + str(index)
        + '"}}'
    )


def _make_truncated_json_line(index: int, rng: random.Random | None = None) -> str:
    """Return a truncated JSON string (incomplete JSON) for the given index.

    If *rng* is provided, uses it for deterministic truncation position;
    otherwise falls back to the module-level ``random`` (non-deterministic).
    """
    full = _make_valid_json_line(index)
    lo = max(10, len(full) // 10)
    hi = len(full) * 6 // 10
    _rand = rng if rng is not None else random
    cutoff = _rand.randint(lo, hi)
    return full[:cutoff]


@pytest.fixture()
def injected_truncated_file(tmp_path: Path):
    """Factory fixture: generate a JSONL file with controlled truncation.

    Returns a callable ``(total_lines, truncate_ratio) -> (Path, int, int)``
    where the second int is valid line count and the third is truncated count.

    Traces to: §Interface Contract `injected_truncated_file` pre/postconditions.
    The truncated positions are randomly distributed (random.sample) as required.
    """

    def _factory(total_lines: int, truncate_ratio: float) -> tuple[Path, int, int]:
        assert total_lines > 0, "total_lines must be positive"
        assert 0.0 <= truncate_ratio <= 1.0, "truncate_ratio must be in [0, 1]"

        truncated_count = int(total_lines * truncate_ratio)
        valid_count = total_lines - truncated_count

        # Select random positions for truncated lines
        rng = random.Random(42)  # Deterministic seed for reproducibility
        truncated_positions: set[int] = set()
        if truncated_count > 0:
            truncated_positions = set(
                rng.sample(range(1, total_lines + 1), min(truncated_count, total_lines))
            )

        lines: list[str] = []
        for i in range(1, total_lines + 1):
            if i in truncated_positions:
                lines.append(_make_truncated_json_line(i, rng=rng))
            else:
                lines.append(_make_valid_json_line(i))

        file_path = tmp_path / f"injected_{total_lines}_{truncate_ratio:.2f}.jsonl"
        file_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return file_path, valid_count, len(truncated_positions)

    return _factory


@pytest.fixture()
def parser() -> SessionParser:
    """Shared ``SessionParser`` instance — avoids repeated construction."""
    return SessionParser()


# ===========================================================================
# R1 — FUNC/happy: 1000 lines, 5% truncated → parse rate >= 99.9%
# Traces to: NFR-002, FR-009 AC-1
# Kills: valid lines incorrectly skipped or json.loads throwing unexpected exception
# ---------------------------------------------------------------------------


class TestR1StandardReliability:
    """1000-line file with 5% truncated lines — all 950 valid lines parsed."""

    def test_parse_rate_ge_999(self, injected_truncated_file, parser: SessionParser) -> None:
        """Valid line parse rate >= 99.9% (950 / 950 = 100%)."""
        file_path, valid_count, _truncated = injected_truncated_file(1000, 0.05)
        assert valid_count == 950  # sanity check on fixture

        result = parser.parse(file_path)

        rate = _compute_valid_line_rate(result, valid_count)
        # With 950 valid lines and robust try/except, rate must be 1.0
        assert rate >= 0.999, (
            f"Parse rate {rate:.4f} < 0.999 — "
            f"parsed {len(result.messages)}/{valid_count} valid lines"
        )

    def test_exactly_950_messages(self, injected_truncated_file, parser: SessionParser) -> None:
        """Precisely 950 messages parsed from 950 valid lines."""
        file_path, valid_count, _truncated = injected_truncated_file(1000, 0.05)

        result = parser.parse(file_path)

        assert len(result.messages) == valid_count, (
            f"Expected {valid_count} messages, got {len(result.messages)}"
        )

    def test_uuid_set_exactly_valid_lines(self, injected_truncated_file, parser: SessionParser) -> None:
        """The set of parsed uuids equals exactly the valid line uuids.

        Kills wrong implementation: parser returning duplicate messages,
        generating phantom messages, or skipping valid lines it shouldn't.
        """
        file_path, valid_count, truncated_count = injected_truncated_file(1000, 0.05)

        result = parser.parse(file_path)

        parsed_uuids = {msg.uuid for msg in result.messages}

        # Re-generate the same file with same seed to identify which lines are valid
        rng = random.Random(42)
        truncated_positions = set(
            rng.sample(range(1, 1001), truncated_count)
        )
        expected_uuids = {f"u{i}" for i in range(1, 1001) if i not in truncated_positions}

        assert parsed_uuids == expected_uuids, (
            f"UUID set mismatch: parsed {len(parsed_uuids)}, "
            f"expected {len(expected_uuids)}. "
            f"Missing: {expected_uuids - parsed_uuids}. "
            f"Extra: {parsed_uuids - expected_uuids}"
        )


# ===========================================================================
# R2 — FUNC/happy: warnings produced for truncated lines
# Traces to: NFR-002, FR-009 AC-1
# Kills: truncated lines not producing warnings (fault tolerance bypassed)
# ---------------------------------------------------------------------------


class TestR2TruncatedWarnings:
    """Each truncated line produces at least one warning."""

    def test_warning_count_ge_truncated(self, injected_truncated_file, parser: SessionParser) -> None:
        """Warning count >= number of truncated lines (50)."""
        file_path, _valid, truncated_count = injected_truncated_file(1000, 0.05)
        assert truncated_count == 50  # sanity check

        result = parser.parse(file_path)

        assert len(result.warnings) >= truncated_count, (
            f"Expected >= {truncated_count} warnings, got {len(result.warnings)}"
        )

    def test_warnings_contain_line_numbers(self, injected_truncated_file, parser: SessionParser) -> None:
        """Each warning references a specific line number from a truncated line.

        Kills wrong implementation: warnings with generic messages that don't
        identify which line failed (would make debugging impossible).
        """
        file_path, _valid, truncated_count = injected_truncated_file(1000, 0.05)

        result = parser.parse(file_path)

        # Every warning must have a line_number > 0
        for w in result.warnings:
            assert w.line_number > 0, (
                f"Warning has non-positive line_number={w.line_number}: {w.message}"
            )

    def test_warning_messages_contain_json_error(self, injected_truncated_file, parser: SessionParser) -> None:
        """Warning messages reference JSON decode errors (not empty/generic)."""
        file_path, _valid, truncated_count = injected_truncated_file(1000, 0.05)

        result = parser.parse(file_path)

        json_warnings = [w for w in result.warnings if "Line" in w.message]
        assert len(json_warnings) >= truncated_count, (
            f"Expected >= {truncated_count} JSON-related warnings, "
            f"got {len(json_warnings)}. Sample: {[w.message for w in result.warnings[:5]]}"
        )


# ===========================================================================
# R3 — FUNC/happy: parsed message field completeness
# Traces to: NFR-002, FR-009 AC-1
# Kills: messages parsed but fields extracted incompletely (uuid mismatch)
# ---------------------------------------------------------------------------


class TestR3FieldCompleteness:
    """All parsed messages have correct uuid fields."""

    def test_all_uuids_non_none(self, injected_truncated_file, parser: SessionParser) -> None:
        """Every parsed message has a non-None uuid."""
        file_path, valid_count, _truncated = injected_truncated_file(1000, 0.05)

        result = parser.parse(file_path)

        for msg in result.messages:
            assert msg.uuid is not None, (
                f"Message with type={msg.type!r} has uuid=None"
            )

    def test_all_uuids_match_u_pattern(self, injected_truncated_file, parser: SessionParser) -> None:
        """Every parsed uuid matches 'u{digits}' pattern exactly.

        Kills wrong implementation: uuid field contains wrong data
        (e.g. swapped with parentUuid, raw JSON, or None disguised as str).
        """
        file_path, valid_count, _truncated = injected_truncated_file(1000, 0.05)

        result = parser.parse(file_path)

        for msg in result.messages:
            uuid = msg.uuid
            assert uuid is not None and uuid.startswith("u") and uuid[1:].isdigit(), (
                f"UUID {uuid!r} does not match 'u{{digits}}' pattern"
            )

    def test_all_timestamps_non_none(self, injected_truncated_file, parser: SessionParser) -> None:
        """Every parsed message has a non-None timestamp (field integrity).

        Kills wrong implementation: fields like timestamp silently dropped
        during deserialization without error.
        """
        file_path, valid_count, _truncated = injected_truncated_file(1000, 0.05)

        result = parser.parse(file_path)

        for msg in result.messages:
            assert msg.timestamp is not None, (
                f"Message uuid={msg.uuid!r} has timestamp=None"
            )
            assert msg.timestamp.startswith("2026-"), (
                f"Message uuid={msg.uuid!r} has unexpected timestamp={msg.timestamp!r}"
            )


# ===========================================================================
# R4 — FUNC/error: 100% truncated lines
# Traces to: §Interface Contract, FR-009 AC-3
# Kills: parser raises exception or produces phantom messages on all-truncated input
# ---------------------------------------------------------------------------


class TestR4AllTruncated:
    """100-line file with 100% truncated lines — 0 messages, warnings for all."""

    def test_zero_messages(self, injected_truncated_file, parser: SessionParser) -> None:
        """No messages produced from a fully truncated file."""
        file_path, valid_count, truncated = injected_truncated_file(100, 1.0)
        assert valid_count == 0

        result = parser.parse(file_path)

        assert len(result.messages) == 0, (
            f"Expected 0 messages from all-truncated file, got {len(result.messages)}"
        )

    def test_warning_for_every_truncated_line(self, injected_truncated_file, parser: SessionParser) -> None:
        """At least one warning per truncated line."""
        file_path, _valid, truncated = injected_truncated_file(100, 1.0)
        assert truncated == 100

        result = parser.parse(file_path)

        assert len(result.warnings) >= truncated, (
            f"Expected >= {truncated} warnings, got {len(result.warnings)}"
        )

    def test_no_exception_propagates(self, injected_truncated_file, parser: SessionParser) -> None:
        """Parsing all-truncated file completes without raising."""
        file_path, _valid, _truncated = injected_truncated_file(100, 1.0)

        # Must not raise any exception
        result = parser.parse(file_path)
        assert result is not None
        assert isinstance(result, ParseResult)
        assert result.line_count == 100, (
            f"Expected line_count=100, got {result.line_count}"
        )


# ===========================================================================
# R5 — FUNC/error: only last line truncated
# Traces to: §Interface Contract, FR-009 AC-2
# Kills: last-line truncation swallows preceding line or causes cascade failure
# ---------------------------------------------------------------------------


class TestR5LastLineTruncated:
    """99 valid lines + 1 truncated last line — manual file generation."""

    @pytest.fixture()
    def last_line_truncated_file(self, tmp_path: Path) -> Path:
        """Generate a 100-line JSONL where only line 100 is truncated."""
        lines: list[str] = [_make_valid_json_line(i) for i in range(1, 100)]
        # Truncated last line — incomplete JSON
        lines.append('{"type":"user","uuid":"u100","parentUuid')
        p = tmp_path / "last_line_truncated.jsonl"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return p

    def test_99_messages_parsed(self, last_line_truncated_file: Path, parser: SessionParser) -> None:
        """Exactly 99 messages from 99 valid lines."""
        result = parser.parse(last_line_truncated_file)
        assert len(result.messages) == 99, (
            f"Expected 99 messages, got {len(result.messages)}"
        )

    def test_at_least_one_warning(self, last_line_truncated_file: Path, parser: SessionParser) -> None:
        """At least one warning for the truncated last line."""
        result = parser.parse(last_line_truncated_file)
        assert len(result.warnings) >= 1, "Expected >= 1 warning for truncated last line"

    def test_last_valid_uuid_is_u99(self, last_line_truncated_file: Path, parser: SessionParser) -> None:
        """Last parsed message has uuid 'u99' — line before truncation.

        Kills wrong implementation: off-by-one error where the truncated line
        causes the parser to skip the preceding valid line as well.
        """
        result = parser.parse(last_line_truncated_file)
        last_msg = result.messages[-1]
        assert last_msg.uuid == "u99", (
            f"Last message uuid={last_msg.uuid!r}, expected 'u99'"
        )

    def test_first_valid_uuid_is_u1(self, last_line_truncated_file: Path, parser: SessionParser) -> None:
        """First parsed message has uuid 'u1' — truncation at end doesn't affect start.

        Kills wrong implementation: parser re-seeks or restarts after truncation,
        causing first messages to be lost or duplicated.
        """
        result = parser.parse(last_line_truncated_file)
        first_msg = result.messages[0]
        assert first_msg.uuid == "u1", (
            f"First message uuid={first_msg.uuid!r}, expected 'u1'"
        )


# ===========================================================================
# R6 — BNDRY/edge: 0% truncated (all valid)
# Traces to: §Implementation Summary Boundary Conditions truncate_ratio=0.0
# Kills: fault tolerance logic mistakenly flagging valid lines as truncated
# ---------------------------------------------------------------------------


class TestR6ZeroTruncation:
    """100 valid lines, 0% truncated — all 100 parsed with zero warnings."""

    def test_100_messages_no_truncation(self, injected_truncated_file, parser: SessionParser) -> None:
        file_path, valid_count, truncated = injected_truncated_file(100, 0.0)
        assert valid_count == 100
        assert truncated == 0

        result = parser.parse(file_path)

        assert len(result.messages) == 100, (
            f"Expected 100 messages, got {len(result.messages)}"
        )

    def test_zero_warnings_no_truncation(self, injected_truncated_file, parser: SessionParser) -> None:
        file_path, valid_count, truncated = injected_truncated_file(100, 0.0)

        result = parser.parse(file_path)

        assert len(result.warnings) == 0, (
            f"Expected 0 warnings for all-valid file, got {len(result.warnings)}"
        )

    def test_all_100_uuids_unique(self, injected_truncated_file, parser: SessionParser) -> None:
        """No duplicate messages when no truncation present.

        Kills wrong implementation: parser yielding the same line multiple times
        or TypeRegistry producing duplicate objects.
        """
        file_path, _valid, _truncated = injected_truncated_file(100, 0.0)

        result = parser.parse(file_path)

        uuids = [msg.uuid for msg in result.messages]
        assert len(uuids) == len(set(uuids)), (
            f"Duplicate uuids found in {len(uuids)} messages"
        )


# ===========================================================================
# R7 — BNDRY/edge: 50% truncated
# Traces to: §Implementation Summary Boundary Conditions truncate_ratio=0.5
# Kills: high truncation ratio causing valid line parse rate to drop below 99.9%
# ---------------------------------------------------------------------------


class TestR7HighTruncationRate:
    """1000 lines, 50% truncated — 500 valid lines still parsed at >= 99.9%."""

    def test_parse_rate_at_50_percent_truncation(self, injected_truncated_file, parser: SessionParser) -> None:
        file_path, valid_count, truncated = injected_truncated_file(1000, 0.5)
        assert valid_count == 500
        assert truncated == 500

        result = parser.parse(file_path)

        rate = _compute_valid_line_rate(result, valid_count)
        assert rate >= 0.999, (
            f"Parse rate {rate:.4f} < 0.999 at 50% truncation — "
            f"parsed {len(result.messages)}/{valid_count}"
        )

    def test_warnings_ge_500(self, injected_truncated_file, parser: SessionParser) -> None:
        file_path, _valid, truncated = injected_truncated_file(1000, 0.5)

        result = parser.parse(file_path)

        assert len(result.warnings) >= 500, (
            f"Expected >= 500 warnings, got {len(result.warnings)}"
        )

    def test_no_valid_line_skipped_at_high_truncation(self, injected_truncated_file, parser: SessionParser) -> None:
        """Even at 50% truncation, exactly 500 messages (no valid line missed).

        Kills wrong implementation: parser's error handling is stateful and
        carries over a 'skip mode' after a truncated line, suppressing the
        next valid line as well.
        """
        file_path, valid_count, truncated = injected_truncated_file(1000, 0.5)

        result = parser.parse(file_path)

        assert len(result.messages) == valid_count, (
            f"Expected exactly {valid_count} messages at 50% truncation, "
            f"got {len(result.messages)}"
        )


# ===========================================================================
# R8 — BNDRY/edge: single line file, truncated
# Traces to: §Implementation Summary Boundary Conditions total_lines=1
# Kills: single truncated line causing IndexError or empty warning list
# ---------------------------------------------------------------------------


class TestR8SingleTruncatedLine:
    """1-line file, truncated — 0 messages, at least 1 warning."""

    def test_zero_messages(self, injected_truncated_file, parser: SessionParser) -> None:
        file_path, valid_count, truncated = injected_truncated_file(1, 1.0)
        assert valid_count == 0
        assert truncated == 1

        result = parser.parse(file_path)

        assert len(result.messages) == 0

    def test_at_least_one_warning(self, injected_truncated_file, parser: SessionParser) -> None:
        file_path, _valid, _truncated = injected_truncated_file(1, 1.0)

        result = parser.parse(file_path)

        assert len(result.warnings) >= 1, (
            "Expected >= 1 warning for single truncated line"
        )

    def test_warning_references_line_1(self, injected_truncated_file, parser: SessionParser) -> None:
        """The warning for a single-line file references line number 1.

        Kills wrong implementation: line numbering is 0-based instead of
        1-based, or line_number field is unpopulated.
        """
        file_path, _valid, _truncated = injected_truncated_file(1, 1.0)

        result = parser.parse(file_path)

        assert any(w.line_number == 1 for w in result.warnings), (
            f"No warning with line_number=1 found. Warnings: "
            f"{[(w.line_number, w.message) for w in result.warnings]}"
        )


# ===========================================================================
# R9 — BNDRY/edge: single line file, valid
# Traces to: §Implementation Summary Boundary Conditions total_lines=1
# Kills: single valid line parsing fails at boundary
# ---------------------------------------------------------------------------


class TestR9SingleValidLine:
    """1-line file, valid — 1 message, 0 warnings."""

    def test_one_message(self, injected_truncated_file, parser: SessionParser) -> None:
        file_path, valid_count, truncated = injected_truncated_file(1, 0.0)
        assert valid_count == 1
        assert truncated == 0

        result = parser.parse(file_path)

        assert len(result.messages) == 1, (
            f"Expected 1 message from single valid line, got {len(result.messages)}"
        )

    def test_zero_warnings(self, injected_truncated_file, parser: SessionParser) -> None:
        file_path, _valid, _truncated = injected_truncated_file(1, 0.0)

        result = parser.parse(file_path)

        assert len(result.warnings) == 0

    def test_message_uuid_is_u1(self, injected_truncated_file, parser: SessionParser) -> None:
        """Single valid line produces message with uuid 'u1'.

        Kills wrong implementation: off-by-one in line indexing causing
        the first message to have uuid='u0' or None.
        """
        file_path, _valid, _truncated = injected_truncated_file(1, 0.0)

        result = parser.parse(file_path)

        assert result.messages[0].uuid == "u1", (
            f"Expected uuid='u1', got {result.messages[0].uuid!r}"
        )


# ===========================================================================
# R10 — BNDRY/edge: small file, 10% truncated
# Traces to: §Implementation Summary Boundary Conditions truncate_ratio
# Kills: small file truncation position bias causing valid line mis-skip
# ---------------------------------------------------------------------------


class TestR10SmallFileTruncation:
    """10-line file, 1 truncated — 9 valid parsed."""

    @pytest.fixture()
    def small_truncated_file(self, tmp_path: Path) -> tuple[Path, int]:
        """Generate a 10-line file where line 5 is truncated."""
        _TRUNCATED_LINE_IDX = 5
        lines: list[str] = []
        for i in range(1, 11):
            if i == _TRUNCATED_LINE_IDX:
                # Hardcoded truncation for deterministic small-file test
                lines.append('{"type":"user","uuid":"u5","paren')
            else:
                lines.append(_make_valid_json_line(i))
        p = tmp_path / "small_10_truncated.jsonl"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return p, 9  # 9 valid lines

    def test_9_messages_parsed(self, small_truncated_file, parser: SessionParser) -> None:
        file_path, valid_count = small_truncated_file
        result = parser.parse(file_path)
        assert len(result.messages) == valid_count, (
            f"Expected {valid_count} messages, got {len(result.messages)}"
        )

    def test_at_least_1_warning(self, small_truncated_file, parser: SessionParser) -> None:
        file_path, _valid = small_truncated_file
        result = parser.parse(file_path)
        assert len(result.warnings) >= 1

    def test_line_5_uuid_missing(self, small_truncated_file, parser: SessionParser) -> None:
        """uuid 'u5' is NOT in parsed messages (it was the truncated line).

        Kills wrong implementation: parser sometimes successfully parses a
        truncated line that happens to look like valid JSON (false positive).
        """
        file_path, _valid = small_truncated_file
        result = parser.parse(file_path)
        uuids = {msg.uuid for msg in result.messages}
        assert "u5" not in uuids, (
            "u5 should be absent (truncated), but found in parsed uuids"
        )

    def test_lines_around_truncation_intact(self, small_truncated_file, parser: SessionParser) -> None:
        """Lines before (u4) and after (u6) the truncated line are parsed.

        Kills wrong implementation: truncation at line 5 corrupts adjacent
        line parsing (e.g., buffered read spanning lines).
        """
        file_path, _valid = small_truncated_file
        result = parser.parse(file_path)
        uuids = {msg.uuid for msg in result.messages}
        assert "u4" in uuids, "u4 (before truncation) should be parsed"
        assert "u6" in uuids, "u6 (after truncation) should be parsed"


# ===========================================================================
# R11 — PERF/reliability: 100K lines, 5% truncated
# Traces to: NFR-002, ATS NFR-002 PERF category
# Kills: large-scale truncated input causing parse rate drop or OOM
# ---------------------------------------------------------------------------


class TestR11LargeScaleReliability:
    """100,000 lines with 5% truncated — parse rate >= 99.9%, no OOM."""

    @pytest.fixture()
    def large_100k_truncated(self, tmp_path: Path) -> tuple[Path, int, int]:
        """Generate a 100K-line JSONL file with 5% truncated lines."""
        total = 100_000
        truncated_count = total // 20  # 5% = 5000
        valid_count = total - truncated_count

        rng = random.Random(123)
        truncated_positions = set(rng.sample(range(1, total + 1), truncated_count))

        lines: list[str] = []
        for i in range(1, total + 1):
            if i in truncated_positions:
                lines.append(_make_truncated_json_line(i, rng=rng))
            else:
                lines.append(_make_valid_json_line(i))

        p = tmp_path / "large_100k_truncated.jsonl"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return p, valid_count, truncated_count

    def test_100k_parse_rate(self, large_100k_truncated, parser: SessionParser) -> None:
        """95,000 valid lines parsed at rate >= 99.9%."""
        file_path, valid_count, truncated = large_100k_truncated
        assert valid_count == 95_000
        assert truncated == 5_000

        result = parser.parse(file_path)

        rate = _compute_valid_line_rate(result, valid_count)
        assert rate >= 0.999, (
            f"Parse rate {rate:.6f} < 0.999 at 100K lines — "
            f"parsed {len(result.messages)}/{valid_count}"
        )

    def test_100k_warnings_count(self, large_100k_truncated, parser: SessionParser) -> None:
        """At least 5,000 warnings for 5,000 truncated lines."""
        file_path, _valid, truncated = large_100k_truncated
        result = parser.parse(file_path)
        assert len(result.warnings) >= truncated, (
            f"Expected >= {truncated} warnings, got {len(result.warnings)}"
        )

    def test_100k_no_duplicate_uuids(self, large_100k_truncated, parser: SessionParser) -> None:
        """All 95K parsed messages have unique uuids (no duplicates from re-reading).

        Kills wrong implementation: parser re-reads sections after truncation,
        producing duplicate messages in the output.
        """
        file_path, valid_count, _truncated = large_100k_truncated
        result = parser.parse(file_path)
        uuids = [msg.uuid for msg in result.messages]
        assert len(uuids) == len(set(uuids)), (
            f"Found {len(uuids) - len(set(uuids))} duplicate uuids "
            f"among {len(uuids)} parsed messages"
        )


# ===========================================================================
# R12 — FUNC/happy: _compute_valid_line_rate division-by-zero guard
# Traces to: §Interface Contract `_compute_valid_line_rate`
# Kills: ZeroDivisionError when expected_valid=0
# ---------------------------------------------------------------------------


class TestR12DivisionByZeroGuard:
    """_compute_valid_line_rate returns 0.0 when expected_valid=0."""

    def test_returns_zero_when_no_valid_lines(self) -> None:
        """Division-by-zero protection — returns 0.0, does not raise."""
        # Use a real ParseResult with 0 messages
        result = ParseResult(messages=[], warnings=[], line_count=0)
        rate = _compute_valid_line_rate(result, 0)
        assert rate == 0.0, f"Expected 0.0, got {rate}"

    def test_returns_zero_with_negative_input(self) -> None:
        """Negative expected_valid also returns 0.0."""
        result = ParseResult(messages=[], warnings=[], line_count=0)
        rate = _compute_valid_line_rate(result, -5)
        assert rate == 0.0

    def test_returns_correct_ratio_with_messages(self) -> None:
        """With 5 messages and 5 expected, rate is 1.0 (not 0.0).

        Kills wrong implementation: guard condition <= 0 catches too many
        cases, always returning 0.0 even when there are valid inputs.
        """
        from session_parser import UserMessage

        msgs = [UserMessage(uuid=f"u{i}", type="user") for i in range(5)]
        result = ParseResult(messages=msgs, warnings=[], line_count=5)
        rate = _compute_valid_line_rate(result, 5)
        assert rate == 1.0, f"Expected 1.0, got {rate}"

    def test_returns_fractional_ratio(self) -> None:
        """With 3 messages and 4 expected, rate is 0.75.

        Kills wrong implementation: function truncates to int or rounds
        instead of returning float.
        """
        from session_parser import UserMessage

        msgs = [UserMessage(uuid=f"u{i}", type="user") for i in range(3)]
        result = ParseResult(messages=msgs, warnings=[], line_count=4)
        rate = _compute_valid_line_rate(result, 4)
        assert rate == 0.75, f"Expected 0.75, got {rate}"
