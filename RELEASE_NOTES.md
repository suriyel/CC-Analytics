# Release Notes — session-parser

## [Unreleased]

### Added
- Feature #1: JSONL parsing and message type modeling — core parsing pipeline with 11 message types, 5 content block types, streaming reader, fault tolerance (28 ST cases, 103 UT, 96%/85% coverage)
- Feature #2: Message tree construction — build tree from parsed messages via parentUuid, supporting linear chains, sidechain branches, orphan detection, duplicate UUID handling (22 ST cases, 63 UT, 97%/97% coverage)
- Feature #3: Incremental append parsing — parse only newly appended lines from previously parsed session files, tracking byte offset and file size, detect non-append modifications triggering full re-parse (22 ST cases, 56 test methods, 93%/93% coverage)
- Feature #5: Memory efficiency (NFR-001) — peak memory <= 1 GB when parsing 100K+ line JSONL files; raw_json field emptied to eliminate per-message dict copies (13 ST cases, 20 UT, 97.8%/86.2% coverage)
- Feature #6: Parse reliability (NFR-002) — valid line parse completion rate >= 99.9% verified via fault injection; truncated line fault tolerance with warning logging (12 ST cases, 39 UT, 97.8%/88.8% coverage)
- Feature #4: Sub-agent recursive parsing — detect and recursively parse subagents/ subdirectory, associate .meta.json metadata, nested sub-agent support, corrupted file skip with warning (17 ST cases, 53 UT, 96%/96% coverage)
- Feature #7: Type annotation and documentation completeness (NFR-003) — mypy --strict zero errors enforced, custom docstring coverage script with 100% public API coverage, CI gate automation (39 ST cases, 96%/91% coverage)
- Initial project scaffold

### Changed
- (none yet)

### Fixed
- (none yet)

### System Testing
- **ST Verdict: Conditional-Go** (2026-04-27) — 494 tests pass (0 failures), line 96% / branch ~91% coverage
  - Regression: 484 UT+ST all pass
  - Integration: 7 cross-feature boundary tests (Real)
  - E2E smoke: 3 full-pipeline scenarios (Real, no mocks)
  - Performance: NFR-001 (mem ≤1GB) PASS, NFR-002 (parse rate ≥99.9%) PASS
  - NFR-003: mypy --strict 0 errors, docstring 100%
  - Exploratory: 6 Minor/Cosmetic findings deferred, 0 Critical/Major
  - Full report: docs/plans/2026-04-27-st-report.md

### Examples
- Added `examples/` with 3 scenario-based usage examples covering Features 1-4
  - 01-quick-start.py: Parse JSONL, inspect messages, build tree
  - 02-incremental-monitoring.py: Monitor active sessions with IncrementalSessionParser
  - 03-subagent-analysis.py: Parse and inspect sub-agent sessions

---

_Format: [Keep a Changelog](https://keepachangelog.com/) — Updated after every git commit._
