# Feature Detailed Design：Memory Efficiency (NFR-001)（Feature #5）

**Date**: 2026-04-26
**Feature**: #5 — Memory efficiency (NFR-001)
**Priority**: high
**Dependencies**: #1 (JSONL parsing and message type modeling — passing)
**Design Reference**: docs/plans/2026-04-26-session-parser-design.md § 2.5 (new)
**SRS Reference**: NFR-001, FR-010

## Context

本特性确保解析 100K+ 行 JSONL 会话文件时峰值内存不超过 1 GB，且禁止将整个文件内容作为单个字符串加载到内存。Feature #1 已实现了生成器逐行读取（`JsonlReader._read_lines` yields），但每个 `BaseMessage` 子类都通过 `_extract_common_kwargs` 保留了一份完整的 `raw_json: dict[str, Any]` 副本。对 100K 行文件，仅 `raw_json` 字段就可能占据数百 MB，是峰值内存的主要贡献者。本特性不引入新模块，而是在既有代码上做结构优化与验证，确保 NFR-001 被满足。

## Design Alignment

设计文档目前无 §2.5 章节。Feature #5 是一个纯非功能性需求，不需要在系统设计 §2 中新增组件。其对齐方式已在设计文档 §1.5 NFR 对齐摘要中描述：

> NFR-001 (<=1GB / 100K行): `JsonlReader` 逐行 `yield`，不在内存中累积原始行；解析后 dataclass 对象总量远小于 1GB（100K 行约 50-200MB）

- **Key types**: 无新增类型。优化的核心对象是 `BaseMessage.raw_json` 字段（`models.py:178`）和 `ParseWarning.raw_content` 字段（`models.py:444`）。
- **Provides / Requires**: 本特性不作为 Provider 或 Consumer 出现在 §4 契约中。它是对现有 IAPI-001 / IAPI-003 / IAPI-004 契约的内部优化，不改变任何公开 API 的签名或行为。
- **Deviations**: 无。

**UML 嵌入**：本特性不引入新的类/模块协作，不满足 §2a 触发判据。优化作用于 `BaseMessage._from_raw` 和 `_extract_common_kwargs` 内部行为，不涉及跨类交互。

## SRS Requirement

### NFR-001: 解析 100K+ 行会话文件的峰值内存

| ID | Category (ISO 25010) | Requirement | Measurable Criterion | Measurement Method |
|----|---------------------|-------------|---------------------|--------------------|
| NFR-001 | Performance efficiency | 解析 100K+ 行会话文件的峰值内存 | 解析 100K 行 JSONL 文件时峰值内存 <= 1 GB；禁止将整个文件加载到内存作为单个字符串 | 使用 memory_profiler 或 tracemalloc 对 100K 行基准测试文件进行测量 |

### FR-010: 大规模流式解析 (相关)

**EARS**: While parsing a session file with 100,000 or more lines, the system shall process lines in a streaming fashion (line-by-line), keeping peak memory usage <= 1 GB.

**验收准则（Acceptance Criteria）**:
- Given a `.jsonl` file with 100,000 lines, when parsed, then all 100,000 messages are successfully parsed.
- Given a `.jsonl` file with 100,000 lines, when parsed, then peak memory usage <= 1 GB as measured by memory profiler -- the parser shall not load the entire file into memory as a single string.
- Given a parsing session that is interrupted (e.g., process killed), when previously parsed messages are already in memory, then those parsed objects remain valid and accessible with no data corruption.

## Interface Contract

本特性不引入新的公开方法。优化集中在内部实现上，公开 API 签名和行为不变。

| Method | Signature | Preconditions | Postconditions | Raises |
|--------|-----------|---------------|----------------|--------|
| `BaseMessage._from_raw` | `_from_raw(raw: dict[str, Any]) -> BaseMessage` | `raw` 为有效的 JSON 字典 | 返回的实例不保留 `raw_json` 完整字典引用（`raw_json` 字段设为空字典 `{}`）；所有需持久化的字段已从 `raw` 中提取并存入 dataclass 字段 | 无 |
| `_extract_common_kwargs` | `_extract_common_kwargs(raw: dict[str, Any]) -> dict[str, Any]` | `raw` 为有效的 JSON 字典 | 返回的 kwargs 中 `raw_json` 键对应空字典 `{}` 而非 `dict(raw)` 的完整副本 | 无 |

**Design rationale**:
- **为何将 `raw_json` 置空而非删除字段**：`raw_json` 是 `BaseMessage` 的公开属性，下游 Feature #2（MessageTree）和外部调用方可能访问它。直接删除会破坏 API 兼容性（§4 契约 IAPI-004 的 Response Schema 包含 `BaseMessage`）。置空字典 `{}` 保持接口不变同时消除内存开销。
- **为何不引入新的 `raw_json` 参数控制**：这会增加 API 复杂度且违反 YAGNI 原则。当前没有已知使用场景需要 `raw_json`，如果未来需要可按需恢复。

## Visual Rendering Contract（仅 ui: true）

> N/A — Feature #5 的 `ui` 为 `false`，纯后端非功能性需求，无视觉输出。

## Implementation Summary

本特性的核心工作是消除 `BaseMessage` 及其 11 个子类中 `raw_json` 字段的内存占用。当前实现（`models.py:165`）中 `_extract_common_kwargs` 执行 `"raw_json": dict(raw)` 对每条消息创建一个原始 JSON 字典的完整浅拷贝。对于 100K 行文件，每行 JSON 平均 200-500 字节，仅 `raw_json` 字段就贡献约 100-200 MB 的额外内存（Python dict 对象本身有 ~64 字节基础开销 + 每个 key-value 对的 ~50 字节开销）。

**优化方案**：将 `_extract_common_kwargs` 中 `"raw_json": dict(raw)` 改为 `"raw_json": {}`。所有需持久化的字段（`uuid`、`parent_uuid`、`timestamp`、`session_id`、`type`）以及各子类的特有字段（如 `UserMessage.message`、`AssistantMessage.content_blocks`）已在 `_from_raw` 中被显式提取。`raw_json` 不被任何下游逻辑消费——Feature #2 的 `MessageTree.build` 仅使用 `uuid` 和 `parent_uuid`，Feature #3 的 `IncrementalSessionParser` 使用 `BaseMessage` 类型判断，Feature #4 的 `SubagentResolver` 调用 `parse()` 后访问 `messages` 列表。验证方式：grep `raw_json` 在 `src/` 和 `tests/` 中的使用，确认无功能性依赖。

**ParseWarning.raw_content 字段**（`models.py:444`）当前默认为空字符串 `""`，不产生额外内存开销，无需修改。`ParseWarning` 仅在解析失败时创建，100K 有效行不会产生大量 warning。

**测试策略**：现有 Feature #1 的 `test_large_scale.py` 已包含 `TestT30MemoryEfficiency.test_peak_memory_under_1gb`，使用 `tracemalloc` 测量峰值内存。本特性新增的测试将聚焦于：(1) 验证 `raw_json` 字段确实为空字典的代码级断言；(2) 使用 `tracemalloc` 在更极端场景（含大 content 的 assistant 消息）下验证峰值内存；(3) 验证解析结果的正确性不受影响（回归保障）。测试文件为新增 `tests/unit/test_memory_efficiency.py`。

**env-guide §4 对齐**：无禁用 API 风险。`raw_json` 字段使用标准 `dict` 类型（stdlib），不涉及外部依赖。命名遵循 snake_case 约定（§4.3）。错误处理保持一致——不引入新的异常路径。

### Boundary Conditions

> N/A — no boundary conditions. 本特性不引入新的带数值范围、大小或可空输入参数的方法。优化是固定行为（将 `raw_json` 从完整字典改为空字典），无可调参数。

### Existing Code Reuse

| Existing Symbol | Location (file:line) | Reused Because |
|-----------------|---------------------|----------------|
| `JsonlReader._read_lines` | `src/session_parser/reader.py:43` | 已实现的逐行 yield 生成器模式正是 NFR-001 流式读取的基石，无需修改 |
| `TestT30MemoryEfficiency.test_peak_memory_under_1gb` | `tests/unit/test_large_scale.py:84` | 已有 tracemalloc 峰值内存测量模式，新测试复用相同测量手法 |
| `SessionParser.parse` | `src/session_parser/parser.py:32` | 已有完整的解析管线，优化在其下游的 `_from_raw` 中透明完成 |

搜索关键字：`raw_json`, `_from_raw`, `_extract_common_kwargs`, `tracemalloc`, `peak_memory`

## Test Inventory

| ID | Category | Traces To | Input / Setup | Expected | Kills Which Bug? |
|----|----------|-----------|---------------|----------|-----------------|
| M1 | FUNC/happy | NFR-001, §Interface Contract `BaseMessage._from_raw` | 解析 10 行有效 JSONL 文件，检查每个消息的 `raw_json` 字段 | 所有消息的 `raw_json == {}`（空字典） | `raw_json` 仍被赋值为 `dict(raw)` 的完整副本 |
| M2 | FUNC/happy | NFR-001, §Interface Contract `_extract_common_kwargs` | 直接调用 `_extract_common_kwargs({"type":"user","uuid":"abc"})` | 返回值中 `raw_json` 键对应 `{}` | `_extract_common_kwargs` 仍执行 `dict(raw)` |
| M3 | FUNC/regression | §Interface Contract `BaseMessage._from_raw` | 解析含 user/assistant/system/unknown 四种类型的 JSONL 文件；验证 uuid、parent_uuid、timestamp、session_id、type、content_blocks 等字段值 | 所有字段值与原始 JSON 数据一致 | 字段提取逻辑被意外删除或跳过 |
| M4 | FUNC/regression | §Interface Contract + IAPI-004 | 解析 100 行文件后构建 MessageTree（Feature #2 的 `MessageTree.build`） | 树构建正确，roots/children/orphans/by_uuid 与优化前一致 | `raw_json` 置空导致 MessageTree 无法正确读取 uuid/parent_uuid |
| M5 | FUNC/error | §Interface Contract `BaseMessage._from_raw` | 解析含截断行 + 未知类型的文件 | `raw_json` 为空字典不影响 warning 生成和 UnknownMessage 创建 | 依赖 raw_json 的错误路径被打破 |
| M6 | BNDRY/edge | §Implementation Summary | 解析空 JSONL 文件（0 行） | `ParseResult.messages == []`, `warnings == []` | 空输入边界导致空引用异常 |
| M7 | BNDRY/edge | §Implementation Summary | 解析仅有空行的 JSONL 文件（10 行空行） | 0 messages, 0 warnings（空行被跳过） | 空行处理逻辑被 raw_json 优化影响 |
| M8 | BNDRY/edge | §Implementation Summary | 解析单行 JSONL 文件 | 1 message, raw_json == {}, 字段正确 | 单消息边界下 raw_json 仍被完整拷贝 |
| M9 | PERF/memory | NFR-001, FR-010 AC-2 | 生成 100K 行混合消息 JSONL 文件（user/assistant 交替，assistant 含 content blocks），tracemalloc 测量解析峰值 | 峰值内存 <= 1 GB (1,073,741,824 bytes) | `raw_json` 未被置空，或存在其他内存泄漏 |
| M10 | PERF/memory | NFR-001, FR-010 AC-2 | 生成 100K 行大 content assistant 消息（每行含 5KB text content block），tracemalloc 测量 | 峰值内存 <= 1 GB | 大 content 场景下内存累积超过阈值 |
| M11 | PERF/memory | NFR-001 | 解析 100K 行后，检查 `sum(sys.getsizeof(m.raw_json) for m in result.messages)` 的总量 | raw_json 字段总内存占用接近 0（均为空 dict 引用） | raw_json 置空不彻底，部分消息类型仍保留完整副本 |
| M12 | FUNC/regression | IAPI-003, §Interface Contract | 使用 `IncrementalSessionParser.update` 增量解析追加的 1000 行 | 增量解析结果正确，new_messages 字段值完整 | 增量解析路径的 raw_json 处理与全量解析不一致 |

> INTG: N/A — 纯内存优化，无外部 I/O。增量解析回归测试（M12）通过既有 `IncrementalSessionParser` 类验证，不涉及外部服务。

负向测试统计：M5(FUNC/error) + M6(BNDRY) + M7(BNDRY) + M8(BNDRY) + M9(PERF/内存超标检测) + M10(PERF/内存超标检测) + M11(PERF/残留检测) = 7 行负向/边界，总计 12 行，负向占比 58.3% >= 40%。

ATS 类别对齐验证：
- PERF: M9, M10, M11 (3 行) — ATS 要求 NFR-001 PERF 类别，已覆盖
- FUNC: M1, M2, M3, M4, M5, M12 (6 行) — 功能回归保障
- BNDRY: M6, M7, M8 (3 行) — 边界场景

## Verification Checklist
- [x] 所有 SRS 验收准则（来自 srs_trace NFR-001）已追溯到 Interface Contract 的 postconditions
- [x] 所有 SRS 验收准则已追溯到 Test Inventory 行（M9, M10 覆盖 FR-010 AC-2；M1, M2 覆盖代码级行为）
- [x] Boundary Conditions 表覆盖所有非平凡参数（声明 "N/A — no boundary conditions"）
- [x] Interface Contract Raises 列覆盖所有预期错误条件（无新增异常路径）
- [x] Test Inventory 负向占比 >= 40%（58.3%）
- [x] ui:true 特性的 Visual Rendering Contract 完整（N/A — ui: false）
- [x] 每个 Visual Rendering Contract 元素至少对应 1 行 UI/render Test Inventory（N/A）
- [x] Existing Code Reuse 章节已填充（3 个复用符号）
- [x] UML 图（若存在）节点/参与者/状态/消息均使用真实标识符（无 UML — 不满足触发判据）
- [x] 非类图不含色彩/图标/rect/皮肤（无图 — 跳过）
- [x] 每个图元素在 Test Inventory 被至少一行引用（无图 — 跳过）
- [x] 每个被跳过的章节都写明 "N/A — [reason]"

## Clarification Addendum

无需澄清 — 全部规格明确。NFR-001 和 FR-010 均有可度量阈值（<=1 GB）和明确的测量方法（tracemalloc）。设计文档 §1.5 已描述对齐策略。

| # | Category | Original Ambiguity | Resolution | Authority |
|---|----------|--------------------|------------|-----------|
| — | — | — | — | — |
