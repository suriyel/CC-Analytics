"""Unit tests for FR-010: Large-scale streaming parse.

Test inventory: T29, T30, T31
Traces to: FR-010 AC-1 through AC-3
"""

import tracemalloc
from pathlib import Path

import pytest

from session_parser import SessionParser


# ---------------------------------------------------------------------------
# T29 — FR-010 AC-1: 100K 行文件全部成功解析
# ---------------------------------------------------------------------------


class TestT29LargeScaleParsing:
    """100K line file → all 100K messages parsed successfully."""

    @pytest.fixture
    def file_100k(self, tmp_path: Path) -> Path:
        """Generate a 100K-line valid JSONL file."""
        p = tmp_path / "large_100k.jsonl"
        lines = []
        for i in range(1, 100_001):
            msg_type = "user" if i % 2 == 1 else "assistant"
            if msg_type == "user":
                lines.append(
                    f'{{"type":"user","uuid":"u{i}","parentUuid":null,'
                    f'"timestamp":"2026-01-01T00:00:{(i-1)%60:02d}Z",'
                    f'"sessionId":"s1","cwd":"/home",'
                    f'"message":{{"role":"user","content":"line {i}"}}}}'
                )
            else:
                lines.append(
                    f'{{"type":"assistant","uuid":"a{i}","parentUuid":"u{i-1}",'
                    f'"timestamp":"2026-01-01T00:00:{(i-1)%60:02d}Z",'
                    f'"sessionId":"s1","requestId":"r{i}",'
                    f'"message":{{"role":"assistant","content":['
                    f'{{"type":"text","text":"response {i}"}}]}}}}'
                )
        p.write_text("\n".join(lines))
        return p

    def test_100k_messages_parsed(self, file_100k: Path) -> None:
        """All 100,000 messages are parsed."""
        parser = SessionParser()
        result = parser.parse(file_100k)
        assert len(result.messages) == 100_000

    def test_100k_no_warnings(self, file_100k: Path) -> None:
        """No warnings for valid 100K file."""
        parser = SessionParser()
        result = parser.parse(file_100k)
        assert result.warnings == []


# ---------------------------------------------------------------------------
# T30 — FR-010 AC-2: 峰值内存 <= 1 GB
# ---------------------------------------------------------------------------


class TestT30MemoryEfficiency:
    """100K lines + tracemalloc → peak memory <= 1 GB."""

    @pytest.fixture
    def file_100k(self, tmp_path: Path) -> Path:
        """Generate a 100K-line valid JSONL file."""
        p = tmp_path / "large_100k_mem.jsonl"
        lines = []
        for i in range(1, 100_001):
            lines.append(
                f'{{"type":"user","uuid":"u{i}","parentUuid":null,'
                f'"timestamp":"2026-01-01T00:00:{(i-1)%60:02d}Z",'
                f'"sessionId":"s1","cwd":"/home",'
                f'"message":{{"role":"user","content":"line {i}"}}}}'
            )
        p.write_text("\n".join(lines))
        return p

    def test_peak_memory_under_1gb(self, file_100k: Path) -> None:
        """Peak memory usage during 100K parse is <= 1 GB."""
        tracemalloc.start()
        parser = SessionParser()
        result = parser.parse(file_100k)
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        one_gb = 1024 * 1024 * 1024  # 1 GB in bytes
        assert peak <= one_gb, (
            f"Peak memory {peak / (1024*1024):.1f} MB exceeds 1 GB limit"
        )


# ---------------------------------------------------------------------------
# T31 — FR-010 AC-3: 中途截断后已解析对象有效
# ---------------------------------------------------------------------------


class TestT31InterruptedParsing:
    """Parsing first 50K lines then stopping → parsed objects remain valid."""

    @pytest.fixture
    def file_100k(self, tmp_path: Path) -> Path:
        """Generate a 100K-line valid JSONL file."""
        p = tmp_path / "large_100k_interrupt.jsonl"
        lines = []
        for i in range(1, 100_001):
            lines.append(
                f'{{"type":"user","uuid":"u{i}","parentUuid":null,'
                f'"timestamp":"2026-01-01T00:00:{(i-1)%60:02d}Z",'
                f'"sessionId":"s1","cwd":"/home",'
                f'"message":{{"role":"user","content":"line {i}"}}}}'
            )
        p.write_text("\n".join(lines))
        return p

    def test_partial_parse_objects_valid(self, file_100k: Path) -> None:
        """Stop iterating after 50K lines; parsed objects remain valid."""
        from session_parser import JsonlReader

        reader = JsonlReader()
        messages = []
        for line_no, msg, warning in reader.read(file_100k):
            if msg is not None:
                messages.append(msg)
            if len(messages) >= 50_000:
                break

        assert len(messages) == 50_000
        # Verify objects are still accessible
        for msg in messages[:10]:
            assert msg.uuid is not None
            assert msg.timestamp is not None
