# Feature Detailed Design：Parse Reliability (NFR-002)（Feature #6）

**Date**: 2026-04-26
**Feature**: #6 — Parse reliability (NFR-002)
**Priority**: high
**Dependencies**: #1 (JSONL parsing and message type modeling — passing)
**Design Reference**: docs/plans/2026-04-26-session-parser-design.md § 2.5 (new)
**SRS Reference**: NFR-002, FR-009

## Context

本特性验证并保障 JSONL 解析器对有效行（完整 JSON 行）的解析完成率达到 99.9% 以上。Feature #1 已通过 `JsonlReader._read_lines`（reader.py:43-63）实现了 `try/except json.JSONDecodeError` 的逐行容错机制：截断行被跳过并记录 warning，有效行正常解析。本特性在此基础上增加统计测量与验证层，通过故障注入（向测试文件注入 5% 截断行）量化解析器在异常输入下的可靠性，确保 NFR-002 被满足。

## Design Alignment

设计文档目前无 §2.5 章节。Feature #6 是一个纯非功能性需求，不需要在系统设计 §2 中新增组件。其对齐方式已在设计文档 §1.5 NFR 对齐摘要中描述：

> NFR-002 (>=99.9% 有效行): `JsonlReader` 对每行 try/except `json.JSONDecodeError`，跳过并记录警告；有效行全部解析，仅截断行被跳过

- **Key types**: 无新增生产代码类型。测试层新增 `conftest.py` 中的故障注入 fixture（`injected_truncated_file`），用于生成含截断行的测试文件。
- **Provides / Requires**: 本特性不作为 Provider 或 Consumer 出现在 §4 契约中。它是对现有 IAPI-001 契约（`SessionParser.parse(path) -> ParseResult`）的可靠性验证，不改变任何公开 API 的签名或行为。
- **Deviations**: 无。

**UML 嵌入**：本特性不引入新的类/模块协作，不满足 §2a 触发判据。验证逻辑全部在测试层，通过既有的 `SessionParser.parse()` 和 `ParseResult` 进行统计，不涉及跨类交互。

## SRS Requirement

### NFR-002: 截断行容错能力

| ID | Category (ISO 25010) | Requirement | Measurable Criterion | Measurement Method |
|----|---------------------|-------------|---------------------|--------------------|
| NFR-002 | Reliability | 截断行容错能力 | 有效行解析完成率 >= 99.9%（有效行指完整 JSON 行） | 注入截断行到测试文件，统计成功解析行数 / 总有效行数 |

### FR-009: 截断行容错 (支撑需求)

**EARS**: If the parser encounters an incomplete or truncated JSON line, the system shall skip that line, log a warning containing the line number and error description, and continue parsing subsequent lines.

**验收准则（Acceptance Criteria）**:
- Given a `.jsonl` file where line 50 contains truncated JSON (e.g., `{"type":"user","uuid":"abc`), when parsing, then line 50 is skipped, a warning is logged with line number 50, and lines 51+ are parsed normally.
- Given a `.jsonl` file where the last line is incomplete (common in active sessions), when parsing, then the last line is skipped, a warning is logged, and all preceding lines are parsed successfully.
- Given a `.jsonl` file where every line is malformed, when parsing, then zero messages are produced, a warning is logged for each line, and no exception propagates to the caller.

## Interface Contract

本特性不引入新的公开生产代码方法。它是基于现有 `SessionParser.parse()` 的验证特性，核心逻辑在测试层实现。以下定义测试层的关键接口：

| Method | Signature | Preconditions | Postconditions | Raises |
|--------|-----------|---------------|----------------|--------|
| `injected_truncated_file` (fixture) | `injected_truncated_file(total_lines: int, truncate_ratio: float, tmp_path: Path) -> tuple[Path, int, int]` | `total_lines > 0`, `0 <= truncate_ratio <= 1` | 返回 `(file_path, total_valid_lines, total_truncated_lines)` 元组；文件中有效行和截断行交替分布；截断行位置随机分布 | 无 |
| `_compute_valid_line_rate` (test helper) | `_compute_valid_line_rate(result: ParseResult, expected_valid: int) -> float` | `result` 为 `SessionParser.parse()` 的返回值；`expected_valid > 0` | 返回 `len(result.messages) / expected_valid` 的浮点比率 | 无（但 `expected_valid == 0` 时返回 0.0） |

**Design rationale**:
- **为何不新增生产代码类/函数**：NFR-002 的要求是"有效行全部解析"，而 Feature #1 的 `JsonlReader._read_lines`（reader.py:57-63）已经实现了完整的 `try/except json.JSONDecodeError` 逻辑——有效行（`json.loads` 成功的行）必然被解析为 `BaseMessage`，截断行必然被跳过并产生 warning。从逻辑上讲，只要 `json.loads` 不静默吞掉有效 JSON，有效行解析率必然为 100%。本特性的核心价值是**验证**这一逻辑在各种输入分布下的正确性，而非新增容错逻辑。
- **为何将 fixture 和 helper 定义在 conftest.py**：故障注入 fixture 可被多个测试文件复用（feature-level test + future regression test），定义在 `conftest.py` 中遵循 pytest 惯例。`_compute_valid_line_rate` 作为测试辅助函数不需要提升到 conftest 级别，定义在测试文件内即可。
- **跨特性契约对齐**：本特性不修改 IAPI-001 契约。`SessionParser.parse()` 的输入输出不变。

## Visual Rendering Contract（仅 ui: true）

> N/A — Feature #6 的 `ui` 为 `false`，纯后端非功能性验证需求，无视觉输出。

## Implementation Summary

本特性的核心工作是构建一套故障注入测试基础设施，通过向合成 JSONL 文件注入可控比例的截断行，量化解析器对有效行的解析完成率。由于 Feature #1 已实现了逐行 `try/except json.JSONDecodeError` 的容错机制（reader.py:57-63），本特性不修改任何生产代码，而是通过测试验证 NFR-002 的阈值（>=99.9%）被满足。

**测试基础设施**将在 `tests/conftest.py` 中新增 `injected_truncated_file` fixture。该 fixture 接受 `total_lines`（总行数）和 `truncate_ratio`（截断比例）参数，使用 `random.sample` 随机选择截断行位置，生成包含完整 JSON 有效行和截断行的混合 JSONL 文件。每行有效 JSON 包含 user/assistant 类型消息的基本字段（`type`, `uuid`, `parentUuid`, `timestamp`, `sessionId`），截断行通过对有效 JSON 字符串截取前 N 个字符生成。fixture 返回文件路径、有效行数和截断行数，供测试断言使用。

**调用链**：测试方法调用 `injected_truncated_file` fixture 生成测试文件 -> 调用 `SessionParser.parse(file_path)` 获取 `ParseResult` -> 计算 `len(result.messages) / expected_valid_count` 得到有效行解析率 -> 断言比率 >= 0.999。同时验证 `len(result.warnings) >= truncated_count`（每条截断行产生至少一条 warning），以及 `result.messages` 中的消息字段完整（uuid、type 等不为 None）。

**测试文件组织**：新增 `tests/unit/test_parse_reliability.py`。测试覆盖 ATS 要求的 FUNC、BNDRY、PERF 三个类别。FUNC 类验证 1000 行 / 5% 截断的标准场景（NFR-002 验收标准）；BNDRY 类验证极端截断比例（50% 截断、100% 截断、0% 截断）和大文件（100K 行含截断行）；PERF 类验证解析率统计在大规模输入下的稳定性。

**env-guide §4 对齐**：无 env-guide.md 存在。使用标准库 `random.sample` 和 `json.dumps` 生成测试数据，不引入外部依赖。

### Boundary Conditions

| Parameter | Min | Max | Empty/Null | At boundary |
|-----------|-----|-----|------------|-------------|
| `total_lines` (fixture) | 1 | 100,000 | N/A（测试参数） | 1 行文件含 1 条截断行 |
| `truncate_ratio` (fixture) | 0.0 | 1.0 | N/A（测试参数） | 0.0 = 全有效行；1.0 = 全截断行 |
| `expected_valid` (helper) | 0 | `total_lines` | 返回 0.0 | 0 有效行时分母保护 |

### Existing Code Reuse

| Existing Symbol | Location (file:line) | Reused Because |
|-----------------|---------------------|----------------|
| `SessionParser.parse` | `src/session_parser/parser.py:32` | 已有的完整解析管线，直接调用验证可靠性 |
| `JsonlReader._read_lines` | `src/session_parser/reader.py:43` | 已有 try/except json.JSONDecodeError 容错逻辑，是 NFR-002 的核心被测对象 |
| `ParseResult` | `src/session_parser/models.py:438` | 已有的解析结果容器，通过 `len(result.messages)` 和 `len(result.warnings)` 进行统计 |
| `TestT29LargeScaleParsing.file_100k` fixture 模式 | `tests/unit/test_large_scale.py:24` | 已有的大规模 JSONL 文件生成模式，故障注入 fixture 参考此模式扩展 |

搜索关键字：`parse`, `truncat`, `fault`, `reliability`, `json.JSONDecodeError`, `ParseResult`, `warnings`, `file_100k`, `tracemalloc`

## Test Inventory

| ID | Category | Traces To | Input / Setup | Expected | Kills Which Bug? |
|----|----------|-----------|---------------|----------|-----------------|
| R1 | FUNC/happy | NFR-002, FR-009 AC-1 | 1000 行文件，5% 截断（50 行截断、950 行有效） | `len(result.messages) / 950 >= 0.999`，即所有 950 条有效行全部解析（解析率 = 100%） | 有效行被错误跳过或 `json.loads` 抛出非预期异常 |
| R2 | FUNC/happy | NFR-002, FR-009 AC-1 | 1000 行文件，5% 截断 | `len(result.warnings) >= 50`（每条截断行产生至少一条 warning） | 截断行未产生 warning（容错逻辑被跳过） |
| R3 | FUNC/happy | NFR-002, FR-009 AC-1 | 1000 行文件，5% 截断，检查 `result.messages` 中每条消息的 `uuid` 字段 | 所有解析出的消息的 `uuid is not None` 且格式为 `"u{i}"` | 消息被解析但字段提取不完整 |
| R4 | FUNC/error | §Interface Contract `injected_truncated_file`, FR-009 AC-3 | 100 行文件，100% 截断（全部为截断行） | `len(result.messages) == 0`；`len(result.warnings) >= 100`；无异常抛出 | 解析器在全部截断输入时抛出异常或产生幽灵消息 |
| R5 | FUNC/error | §Interface Contract `injected_truncated_file`, FR-009 AC-2 | 100 行文件，仅最后一行截断（99 有效 + 1 截断） | `len(result.messages) == 99`；至少 1 条 warning；最后一条消息的 uuid 格式正确 | 末尾截断行导致前一行被吞或后继行解析失败 |
| R6 | BNDRY/edge | §Implementation Summary Boundary Conditions `truncate_ratio=0.0` | 100 行文件，0% 截断（全有效行） | `len(result.messages) == 100`；`len(result.warnings) == 0` | 容错逻辑误判有效行为截断行 |
| R7 | BNDRY/edge | §Implementation Summary Boundary Conditions `truncate_ratio=0.5` | 1000 行文件，50% 截断（500 有效 + 500 截断） | `len(result.messages) / 500 >= 0.999`；`len(result.warnings) >= 500` | 高截断比例下有效行解析率下降 |
| R8 | BNDRY/edge | §Implementation Summary Boundary Conditions `total_lines=1` | 1 行文件，1 行截断 | `len(result.messages) == 0`；`len(result.warnings) >= 1` | 单行截断边界导致 IndexError 或空 warning |
| R9 | BNDRY/edge | §Implementation Summary Boundary Conditions `total_lines=1` | 1 行文件，0 行截断 | `len(result.messages) == 1`；`len(result.warnings) == 0` | 单行有效边界解析失败 |
| R10 | BNDRY/edge | §Implementation Summary Boundary Conditions `truncate_ratio` | 10 行文件，1 行截断（10% 截断） | `len(result.messages) == 9`；至少 1 条 warning | 小文件下截断行位置偏差导致误跳有效行 |
| R11 | PERF/reliability | NFR-002, ATS NFR-002 PERF 类别 | 100,000 行文件，5% 截断（95,000 有效 + 5,000 截断） | `len(result.messages) / 95,000 >= 0.999`；解析完成无 OOM | 大规模截断输入下解析率不达标或内存溢出 |
| R12 | FUNC/happy | NFR-002, §Interface Contract `_compute_valid_line_rate` | `_compute_valid_line_rate(result, 0)` where `expected_valid=0` | 返回 `0.0`（分母保护） | 除零异常 |

> INTG: N/A — 纯统计验证逻辑，无外部 I/O。所有测试使用 `tmp_path` 生成临时文件，不涉及外部服务。

负向测试统计：R4(FUNC/error) + R5(FUNC/error) + R6(BNDRY/edge, 0%截断验证无遗漏) + R7(BNDRY/edge) + R8(BNDRY/edge) + R10(BNDRY/edge) + R11(PERF/reliability) + R12(FUNC/happy 分母保护) = 8 行负向/边界，总计 12 行，负向占比 66.7% >= 40%。

ATS 类别对齐验证：
- FUNC: R1, R2, R3, R4, R5, R12 (6 行) — ATS 要求 NFR-002 FUNC 类别，已覆盖
- BNDRY: R6, R7, R8, R9, R10 (5 行) — ATS 要求 NFR-002 BNDRY 类别，已覆盖
- PERF: R11 (1 行) — ATS 要求 NFR-002 PERF 类别，已覆盖

Design Interface Coverage Gate 验证：
- §2.1 中 `JsonlReader._read_lines` 的 `json.loads` + `json.JSONDecodeError` 路径：R1-R12 全部间接覆盖
- §2.1 中 `SessionParser.parse` 的 warning 收集路径：R2, R4, R5 直接覆盖
- §2.1 中 `TypeRegistry.deserialize` 路径：R3 通过字段完整性检查间接覆盖

## Verification Checklist
- [x] 所有 SRS 验收准则（来自 srs_trace NFR-002）已追溯到 Interface Contract 的 postconditions
- [x] 所有 SRS 验收准则已追溯到 Test Inventory 行（R1 覆盖 NFR-002 阈值验证；R4 覆盖 FR-009 AC-3）
- [x] Boundary Conditions 表覆盖所有非平凡参数（`total_lines`, `truncate_ratio`, `expected_valid`）
- [x] Interface Contract Raises 列覆盖所有预期错误条件（无新增异常路径；分母保护返回 0.0）
- [x] Test Inventory 负向占比 >= 40%（66.7%）
- [x] ui:true 特性的 Visual Rendering Contract 完整（N/A — ui: false）
- [x] 每个 Visual Rendering Contract 元素至少对应 1 行 UI/render Test Inventory（N/A）
- [x] Existing Code Reuse 章节已填充（4 个复用符号）
- [x] UML 图（若存在）节点/参与者/状态/消息均使用真实标识符（无 UML — 不满足触发判据）
- [x] 非类图不含色彩/图标/rect/皮肤（无图 — 跳过）
- [x] 每个图元素在 Test Inventory 被至少一行引用（无图 — 跳过）
- [x] 每个被跳过的章节都写明 "N/A — [reason]"

## Clarification Addendum

无需澄清 — 全部规格明确。NFR-002 有可度量阈值（>=99.9%）和明确的测量方法（注入截断行统计解析率）。ATS 提供了具体参数（1000 行 / 5% 截断）。FR-009 的容错逻辑已在 Feature #1 中完整实现并通过测试。

| # | Category | Original Ambiguity | Resolution | Authority |
|---|----------|--------------------|------------|-----------|
| — | — | — | — | — |
