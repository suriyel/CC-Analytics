# Long-Task Worker Guide — CC-Analytics Session Parser

> **Navigation-only document.** All concrete commands live in `env-guide.md` (single source of truth).
> This guide describes the **workflow** each Worker session follows; it does NOT embed build/test/config commands.

## Project Context

- **Language**: Python >=3.12
- **Test Framework**: pytest >=8.0
- **Coverage Tool**: pytest-cov
- **Static Analysis**: mypy >=1.10 (--strict)
- **External Dependencies**: Zero — stdlib only (dataclasses, json)
- **UI Features**: None
- **Library-only project** — no servers, no ports, no network services

---

## Orient

Every Worker session begins by reading current state from disk:

1. `pwd` — confirm working directory is project root
2. Read `task-progress.md` — understand what happened in prior sessions
3. Read `feature-list.json` — find next failing feature; note root-level `constraints[]` and `assumptions[]`
4. `git log --oneline -20` — recent commit history
5. `git diff HEAD~3` (if needed) — inspect recent changes
6. Read Design document Section 1 (Architecture) for global context

### Feature Selection

The router (`scripts/phase_route.py`) selects the next feature. Do NOT manually pick features — the router ensures dependency order and phase state machine consistency.

---

## Bootstrap

Activate the project environment before any work:

- See `env-guide.md` Section 1 "Service Lifecycle" for activation commands
- Run `init.sh` / `init.ps1` if environment is not yet set up (idempotent)
- Verify environment: See `env-guide.md` Section 3 "Build & Execution Commands" for the build check command
- No services to start — this is a library-only project

---

## Config Gate

Check required configurations before starting feature work:

```bash
python scripts/check_configs.py feature-list.json --feature <id>
```

If any config is missing:
- Report the missing config name, description, and check_hint
- Prompt user to provide the value
- Re-run the check until all configs pass

**This project has zero external configurations** — the config gate is a no-op for all current features. The gate remains in place for future extensibility.

---

## TDD Red — Write Failing Tests

1. Read the feature's design document (derived via `scripts/feature_paths.py`)
2. Read the feature's `srs_trace` requirements from SRS
3. Read the feature's ATS category mapping from `docs/plans/*-ats.md`
4. Write unit tests covering the design's Test Inventory (Section 7):
   - Happy path scenarios for each requirement
   - Error/boundary scenarios (empty input, truncated input, missing fields)
   - Negative test ratio >= 40%
   - Low-value assertion ratio <= 20%
   - Apply "wrong implementation" challenge to each test
5. Run tests — See `env-guide.md` Section 3 "Build & Execution Commands" for the unit test command
6. **ALL tests must FAIL** (no implementation yet)

### Test Conventions

- **Location**: `tests/` directory
- **Naming**: `test_<module>_<scenario>.py` or `test_<module>.py` with descriptive function names
- **Markers**: `@pytest.mark.parametrize` for message type matrix tests
- **Fixtures**: JSONL test data files in `tests/fixtures/`

### Real Test Convention

- **Identification method**: All files matching `tests/test_*.py` with functions matching `test_*`
- **Real tests command**: See `env-guide.md` Section 3 for running all real tests
- **Example real test pattern**:
  ```python
  def test_parse_valid_jsonl_returns_all_messages():
      """Given a valid .jsonl file with 3 lines, parse returns 3 typed messages."""
      result = SessionParser.parse(FIXTURES / "three_messages.jsonl")
      assert len(result.messages) == 3
      assert isinstance(result.messages[0], UserMessage)
  ```

---

## TDD Green — Minimal Implementation

1. Write the minimum code required to make ALL tests pass
2. Run the full test suite — See `env-guide.md` Section 3 for test commands
3. Verify: new tests pass + no regressions in existing tests
4. Do NOT over-engineer — only implement what tests require

---

## Coverage Gate

After TDD Green, verify test coverage meets quality thresholds:

- See `env-guide.md` Section 3 "Build & Execution Commands" for the coverage command
- **Quality gates** (from `feature-list.json`):
  - Line coverage >= 90%
  - Branch coverage >= 80%
- If below threshold: write additional tests (return to TDD Red), do NOT lower thresholds
- Coverage report output serves as evidence

---

## TDD Refactor — Clean Up

1. Refactor code while keeping ALL tests green
2. Run static analysis: See `env-guide.md` Section 3 for the static analysis command (mypy --strict)
3. Run full test suite again — confirm all still pass
4. Zero mypy errors required (NFR-003)

---

## Verification Enforcement

Before marking any feature as "passing":

1. Execute every `verification_step` in the feature's entry
2. Read the FULL output of each test run — never assume "should pass"
3. If you think "probably works" or "should pass" — STOP and re-run
4. Only mark `status: "passing"` after ALL verification steps produce green evidence
5. No shortcuts — stale evidence is invalid; all evidence must be fresh (from current session)

---

## Inline Compliance Check

After verification, run mechanical compliance checks:

- **Interface Contract (P2)**: grep implementation files to confirm method signatures match design
- **Test Inventory cross-check (T2)**: verify each test from design exists in test files
- **Static analysis**: mypy --strict zero errors
- **ATS Category coverage**: `python scripts/check_ats_coverage.py docs/plans/*-ats.md --feature-list feature-list.json --feature <id>`
- **env-guide.md Section 4 compliance**: verify naming conventions, data model patterns, error handling patterns

Fix any violations in-place before proceeding to Persist.

---

## Persist — Save State

1. `git add` relevant files (implementation + tests + docs)
2. `git commit` with descriptive message
3. Update `RELEASE_NOTES.md` — add entry under `[Unreleased]` / `### Added` (or `### Fixed` for bugfixes)
4. Append session entry to `task-progress.md`
5. Run validation: `python scripts/validate_features.py feature-list.json`
6. Commit updated progress files

---

## Config Management

This project has **no external configuration requirements** — zero environment variables, zero config files, zero third-party services.

If future features introduce configuration needs:
- Add entries to `feature-list.json` `required_configs[]` with `type: "env"` or `type: "file"`
- Update `.env.example` with new keys
- Update `scripts/check_configs.py` to validate new configs
- Follow the Config Gate workflow above

---

## ST Test Cases / Test Case Generation

During the Feature-ST phase (`long-task-work-st`), system-level acceptance test cases are generated:

1. Read the feature's SRS acceptance criteria and ATS category mapping
2. Generate ST test case document at `docs/test-cases/feature-<id>-<slug>.md` (path derived via `scripts/feature_paths.py`)
3. Each ST case covers one ATS-required category (FUNC, BNDRY, PERF)
4. ST cases are black-box — they exercise the public API, not internal implementation
5. Run `python scripts/validate_st_cases.py docs/test-cases/feature-<id>-<slug>.md` to validate completeness
6. ATS category coverage is verified: `python scripts/check_ats_coverage.py docs/plans/*-ats.md --feature-list feature-list.json --feature <id>`

This project has no UI features, so no visual/UI test cases are generated.

---

## Critical Rules

1. **One feature per session** — never attempt multiple features in a single context window
2. **TDD is mandatory** — write failing tests first, always
3. **No stale evidence** — all test results must be from the current session
4. **Never skip Coverage Gate** — 90% line / 80% branch are hard thresholds
5. **Never skip verification** — run every verification_step, read full output
6. **Commit working code only** — never leave the repo in a broken state
7. **Update RELEASE_NOTES.md** after every functional git commit
8. **feature-list.json is the single source of truth** for feature status
9. **env-guide.md is the single source of truth** for all commands
10. **mypy --strict must pass** — NFR-003 requires zero type errors
11. **No third-party dependencies** — stdlib only (dataclasses, json)
12. **All public APIs need type annotations + docstrings** — NFR-003


*by long task skill*
