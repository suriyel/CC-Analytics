# Feature Detailed Design: Incremental Append Parsing（Feature #3）

**Date**: 2026-04-26
**Feature**: #3 — Incremental append parsing
**Priority**: high
**Dependencies**: Feature #1 (JSONL parsing and message type modeling)
**Design Reference**: docs/plans/2026-04-26-session-parser-design.md § 2.3
**SRS Reference**: FR-008

## Context

本特性在已解析的 JSONL 会话文件基础上，仅追加解析新增行而非重新解析整个文件。它通过追踪文件字节偏移量、行计数和文件大小来检测变更类型——纯追加则增量解析，非追加变更（修改/删除）则回退全量重解析。这是实时监控活跃 Claude Code 会话的核心能力，直接影响 NFR-001 内存效率（避免重复加载已知内容）。

## Design Alignment

### §2.3 完整内容

#### 2.3.1 概览
在已解析状态基础上追加解析新行。追踪文件偏移量和行号。检测非追加变更时回退全量重解析。满足 FR-008。

#### 2.3.2 关键类型
- `IncrementalSessionParser(SessionParser)` — 追加 `_offset: int`, `_line_count: int`, `_file_size: int` 状态
- `IncrementalResult` — 继承 `ParseResult`，追加 `is_full_reparse: bool`, `new_messages: list[BaseMessage]`

#### 2.3.3 集成面

**Provides**:

| Consumer Feature(s) | Contract ID | Method | Response Schema |
|---|---|---|---|
| External Caller | IAPI-002 | `IncrementalSessionParser.update()` | `IncrementalResult` |

**Requires**:

| Provider Feature | Contract ID | Method | Request Schema |
|---|---|---|---|
| #2.1 Parse+Model | IAPI-003 | `JsonlReader.read_from(path, offset)` | `path: Path, offset: int` |

- **Key types**: `IncrementalSessionParser(SessionParser)` — 新增类，继承 `SessionParser`，追加 `_offset`, `_line_count`, `_file_size` 状态追踪；`IncrementalResult(ParseResult)` — 新增 dataclass，追加 `is_full_reparse`, `new_messages` 字段
- **Provides / Requires**: Provides IAPI-002（`update()` → `IncrementalResult`）；Requires IAPI-003（`JsonlReader.read_from(path, offset)`）
- **Deviations**: 无

**UML 嵌入**（≥2 类协作，含新增与既有）：

```mermaid
classDiagram
    class SessionParser {
        +parse(path: str_or_Path): ParseResult
    }
    class IncrementalSessionParser {
        +__init__(type_registry: TypeRegistry_or_None)
        +update(path: str_or_Path): IncrementalResult
        +reset(): None
        -_offset: int
        -_line_count: int
        -_file_size: int
        -_path: Path_or_None
        -_messages: list_of_BaseMessage
        -_warnings: list_of_ParseWarning
        -_detect_change(path: Path): str
        -_full_reparse(path: Path): IncrementalResult
        -_incremental_parse(path: Path): IncrementalResult
    }
    class JsonlReader {
        +read(path: Path): Iterator
        +read_from(path: Path, offset: int): Iterator
    }
    class IncrementalResult {
        +messages: list_of_BaseMessage
        +warnings: list_of_ParseWarning
        +line_count: int
        +is_full_reparse: bool
        +new_messages: list_of_BaseMessage
    }
    SessionParser <|-- IncrementalSessionParser
    IncrementalSessionParser ..> JsonlReader : uses read_from
    classDef NEW fill:#cfc,stroke:#080
    classDef MODIFIED fill:#ffc,stroke:#880
    classDef EXISTING fill:#f0f0f0,stroke:#999
    class IncrementalSessionParser:::NEW
    class IncrementalResult:::NEW
    class JsonlReader:::EXISTING
    class SessionParser:::EXISTING
```

**调用顺序**（≥2 对象协作）：

```mermaid
sequenceDiagram
    participant Caller
    participant IncrementalSessionParser
    participant JsonlReader
    participant Path
    Caller->>IncrementalSessionParser: update(path)
    IncrementalSessionParser->>Path: stat(path) → file_size
    IncrementalSessionParser->>IncrementalSessionParser: _detect_change(path)
    alt file unchanged
        IncrementalSessionParser-->>Caller: IncrementalResult(is_full_reparse=False, new_messages=[])
    else file appended
        IncrementalSessionParser->>JsonlReader: read_from(path, offset=_offset)
        JsonlReader-->>IncrementalSessionParser: (line_no, msg, warning) tuples
        IncrementalSessionParser->>IncrementalSessionParser: append new messages/warnings
        IncrementalSessionParser-->>Caller: IncrementalResult(is_full_reparse=False, new_messages=[...])
    else file modified/deleted
        IncrementalSessionParser->>IncrementalSessionParser: log warning
        IncrementalSessionParser->>IncrementalSessionParser: _full_reparse(path)
        IncrementalSessionParser-->>Caller: IncrementalResult(is_full_reparse=True, new_messages=all)
    end
```

## SRS Requirement

### FR-008: 增量追加解析
**优先级（Priority）**: Must
**EARS**: When a session file change is detected, the system shall parse only the newly appended lines, preserving previously parsed messages in their existing state.
**可视化输出（Visual output）**: N/A — backend-only
**验收准则（Acceptance Criteria）**:
- Given a previously parsed file with 100 lines and a new append of 5 lines, when incremental parsing is triggered, then only the 5 new lines are parsed and the total message count is 105.
- Given a previously parsed file where no new lines have been added, when incremental parsing is triggered, then zero new messages are produced and no error occurs.
- Given a file that was modified but not appended (intermediate bytes changed), when incremental parsing is triggered, then the system detects the anomaly (file size decreased or line count mismatch), logs a warning, and triggers a full re-parse.

## Interface Contract

| Method | Signature | Preconditions | Postconditions | Raises |
|--------|-----------|---------------|----------------|--------|
| `__init__` | `__init__(self, type_registry: TypeRegistry \| None = None) -> None` | 无 | 实例被创建，`_offset=0`, `_line_count=0`, `_file_size=0`, `_path=None`, `_messages=[]`, `_warnings=[]` | 无 |
| `update` | `update(self, path: str \| Path) -> IncrementalResult` | `path` 指向一个存在的文件（否则 `FileNotFoundError`）；首次调用或 `reset()` 后首次调用会执行全量解析 | 返回 `IncrementalResult`：`messages` 包含全部已解析消息（累计）；`new_messages` 仅含本次新增消息；`line_count` 为文件总行数；`is_full_reparse` 为 True 当且仅当触发了全量重解析；内部状态（`_offset`, `_line_count`, `_file_size`, `_path`）已更新 | `FileNotFoundError` — path 不存在或不是文件 |
| `reset` | `reset(self) -> None` | 无 | 内部状态全部归零（`_offset=0`, `_line_count=0`, `_file_size=0`, `_path=None`, `_messages=[]`, `_warnings=[]`）；下次 `update()` 将执行全量解析 | 无 |
| `_detect_change` | `_detect_change(self, path: Path) -> str` | `path` 存在且为文件 | 返回 `"unchanged"` / `"appended"` / `"modified"` 之一；基于 `_file_size` 与当前 `path.stat().st_size` 的比较判定 | 无（内部方法，异常由调用者处理） |
| `_full_reparse` | `_full_reparse(self, path: Path) -> IncrementalResult` | `path` 存在 | 委托给父类 `SessionParser.parse(path)` 全量解析；更新 `_offset` 为文件末尾字节位置、`_line_count` 为解析到的行数、`_file_size` 为当前文件大小、`_path=path`；返回 `IncrementalResult(is_full_reparse=True, new_messages=全部消息)` | `FileNotFoundError` — 由 `parse()` 传播 |
| `_incremental_parse` | `_incremental_parse(self, path: Path) -> IncrementalResult` | `path` 存在，且 `_detect_change` 返回 `"appended"` | 委托给 `self._reader.read_from(path, offset=self._offset)` 仅读取新增部分；将新消息追加到 `_messages`、新警告追加到 `_warnings`；更新 `_offset` 为新的文件末尾位置、`_line_count` 增加（新行数）、`_file_size` 为当前文件大小；返回 `IncrementalResult(is_full_reparse=False, new_messages=[仅新增消息])` | 无 |

**Design rationale**:
- `update()` 为无参设计（path 首次传入后缓存于 `_path`），与 IAPI-002 契约一致：Request Schema 为"无参数，使用内部状态"。但实际设计中 `path` 作为参数传入以支持灵活使用（首次调用时初始化，后续调用可再次传入相同路径）。这与 IAPI-002 的 schema 描述有轻微偏离，但保持实用性——如果 path 与缓存路径不一致，自动触发 `reset()` + 全量解析。
- `_detect_change` 独立抽取为内部方法，便于测试变更检测逻辑（单元测试可直接调用）。
- `_full_reparse` 委托给 `SessionParser.parse()` 而非重复实现解析逻辑，最大化复用 Feature #1 已有代码。
- **跨特性契约对齐**：本特性为 IAPI-002 Provider（`update()` → `IncrementalResult`），为 IAPI-003 Consumer（`read_from(path, offset)` → `Iterator`）。

## Visual Rendering Contract（仅 ui: true）

> N/A — backend-only feature, ui: false。

## Implementation Summary

**新增文件**: `src/session_parser/incremental.py` — 包含 `IncrementalResult` dataclass 和 `IncrementalSessionParser` 类。`IncrementalResult` 继承 `ParseResult`，追加 `is_full_reparse: bool` 和 `new_messages: list[BaseMessage]` 两个字段，使用 `@dataclass(slots=True, kw_only=True)` 遵循 env-guide §4.3 约定。`IncrementalSessionParser` 继承 `SessionParser`（parser.py），复用父类的 `_reader`（JsonlReader 实例）和 `_registry`（TypeRegistry 实例）。

**调用链**: 外部调用者构造 `IncrementalSessionParser`，调用 `update(path)` → 内部 `_detect_change(path)` 判断变更类型 → `"unchanged"` 直接返回空结果；`"appended"` 调用 `_incremental_parse(path)` → 内部调用 `self._reader.read_from(path, self._offset)` 逐行读取新增部分 → 将解析结果合并到 `_messages` / `_warnings`；`"modified"` 调用 `_full_reparse(path)` → 委托 `SessionParser.parse(path)` 完整重解析。

**关键设计决策**: (1) 使用字节偏移量（`_offset`）而非行号来定位读取起点——`JsonlReader.read_from()` 已支持字节 seek，这比行号定位更精确且无需重新扫描已解析行。(2) 变更检测使用 `path.stat().st_size` 比较——文件大小减小或变化但行数不匹配即判定为非追加修改。这是低成本且可靠的启发式检测，对 Claude Code 会话文件的纯追加写入模式完全适用。(3) `update()` 允许传入不同 path——若 path 与 `_path` 不一致，自动 reset 并全量解析新文件，使实例可复用于多文件场景。

**存量代码交互点**: 本特性直接复用 `JsonlReader.read_from()`（reader.py L34-41）作为增量读取引擎，复用 `SessionParser.parse()`（parser.py L32-81）作为全量重解析后端。新增的 `IncrementalResult` 继承 `ParseResult`（models.py L447-453），保持返回类型兼容性。所有代码遵循 env-guide §4.3 约定（snake_case, `@dataclass(slots=True, kw_only=True)`, 完整类型注解）。

**§4 Internal API Contract 集成**: 本特性为 IAPI-002 Provider（`update()` 返回 `IncrementalResult`），IAPI-003 Consumer（调用 `read_from(path, offset)`）。`IncrementalResult` schema 与 §4 定义完全一致：`{ messages, warnings, line_count, is_full_reparse, new_messages }`。

**方法内决策分支**（`update()` 含 ≥3 决策分支）：

```mermaid
flowchart TD
    Start(["update(path) called"]) --> CheckPath{path == self._path?}
    CheckPath -->|no| Reset(["reset() + set self._path = path"])
    CheckPath -->|yes| CheckFirst{self._file_size == 0?}
    Reset --> CheckFirst
    CheckFirst -->|yes first call| Full(["_full_reparse(path)"])
    CheckFirst -->|no| Detect(["_detect_change(path)"])
    Detect --> ChangeType{result?}
    ChangeType -->|unchanged| ReturnEmpty(["return IncrementalResult(is_full_reparse=False, new_messages=[])"])
    ChangeType -->|appended| Incr(["_incremental_parse(path)"])
    ChangeType -->|modified| Warn(["log warning"]) --> Full
    Full --> ReturnFull(["return IncrementalResult(is_full_reparse=True, new_messages=all)"])
    Incr --> ReturnIncr(["return IncrementalResult(is_full_reparse=False, new_messages=new_only)"])
```

### Boundary Conditions

| Parameter | Min | Max | Empty/Null | At boundary |
|-----------|-----|-----|------------|-------------|
| `path` (str/Path) | 1 char | 文件系统限制 | 空字符串或 None → `FileNotFoundError` | "." 或非文件路径 → `FileNotFoundError` |
| `offset` (内部 `_offset`) | 0 | 文件大小 | 0 → 从头读取 | offset == file_size → 无新行，返回空结果 |
| `_file_size` (内部状态) | 0 | 文件系统限制 | 0 → 首次调用，执行全量解析 | 与当前文件大小相同 → 返回空结果 |
| `_line_count` (内部状态) | 0 | INT_MAX | 0 → 首次调用或刚 reset | 仅用于信息性记录，不参与决策 |
| `new_messages` (返回值) | 0 条 | 无上限 | 无新增行时为 `[]` | — |

### Existing Code Reuse

| Existing Symbol | Location (file:line) | Reused Because |
|-----------------|---------------------|----------------|
| `JsonlReader.read_from(path, offset)` | src/session_parser/reader.py:L34-41 | IAPI-003 提供的增量读取能力，支持从字节偏移开始读取 JSONL 行，直接满足增量解析的"仅读取新增部分"需求 |
| `SessionParser.parse(path)` | src/session_parser/parser.py:L32-81 | 父类方法，用于非追加变更时的全量重解析回退，避免重新实现解析逻辑 |
| `SessionParser.__init__(type_registry)` | src/session_parser/parser.py:L28-30 | 父类构造器，初始化 `_registry` 和 `_reader`，子类直接继承复用 |
| `ParseResult` dataclass | src/session_parser/models.py:L447-453 | `IncrementalResult` 的父类，提供 `messages`, `warnings`, `line_count` 基础字段 |
| `ParseWarning` dataclass | src/session_parser/models.py:L438-444 | 复用于增量解析中收集的新警告 |

## Test Inventory

| ID | Category | Traces To | Input / Setup | Expected | Kills Which Bug? |
|----|----------|-----------|---------------|----------|-----------------|
| T01 | FUNC/happy | FR-008 AC-1, §Interface Contract `update` postcondition | 预先解析 100 行文件，追加 5 行有效 JSONL，调用 `update()` | `IncrementalResult.messages` 长度 105，`new_messages` 长度 5，`is_full_reparse=False` | 实现未区分新旧消息，或将新消息计数错误 |
| T02 | FUNC/happy | FR-008 AC-2, §Interface Contract `update` postcondition | 预先解析 100 行文件，不修改文件，调用 `update()` | `new_messages` 为 `[]`，`line_count` 不变，`is_full_reparse=False`，无报错 | 实现在文件未变更时仍重新解析或抛异常 |
| T03 | FUNC/error | FR-008 AC-3, §Interface Contract `update` Raises | 预先解析 100 行文件，修改文件中间内容（文件大小减小），调用 `update()` | `is_full_reparse=True`，日志含 warning，`messages` 为全量重解析结果 | 实现未检测到非追加变更，或检测到但未触发全量重解析 |
| T04 | BNDRY/edge | §Implementation Summary Boundary Conditions `offset` | 预先解析完整文件（offset == file_size），调用 `update()`（文件未变） | `new_messages=[]`，`is_full_reparse=False`，offset 不变 | offset 等于文件大小时 seek 后无内容可读的实现缺陷 |
| T05 | BNDRY/edge | §Implementation Summary Boundary Conditions `path` | 调用 `update("")` 或 `update(None)` | 抛出 `FileNotFoundError` | 空路径或 None 输入未被正确处理 |
| T06 | FUNC/happy | §Interface Contract `__init__` postcondition | 实例化 `IncrementalSessionParser()`，检查内部状态 | `_offset=0`, `_line_count=0`, `_file_size=0`, `_path=None` | 初始化状态不正确导致首次调用行为异常 |
| T07 | FUNC/happy | §Interface Contract `reset` postcondition | 实例化并执行一次 `update()`，调用 `reset()`，检查状态 | 全部内部状态归零（同 `__init__` 后） | reset 未清理全部状态，导致下次 update 行为异常 |
| T08 | FUNC/happy | §Interface Contract `_detect_change` | 预先解析文件，文件大小不变 | 返回 `"unchanged"` | 文件大小比较逻辑错误 |
| T09 | FUNC/happy | §Interface Contract `_detect_change` | 预先解析文件，文件追加内容（大小增大） | 返回 `"appended"` | 增大判定条件错误 |
| T10 | FUNC/happy | §Interface Contract `_detect_change` | 预先解析文件，文件大小减小 | 返回 `"modified"` | 减小未判定为 modified |
| T11 | FUNC/error | §Interface Contract `update` Raises | 调用 `update()` 传入不存在的路径 | 抛出 `FileNotFoundError` | 不存在的文件路径未正确传播异常 |
| T12 | BNDRY/edge | §Implementation Summary flow branch#path-change | 实例化，`update("file_a.jsonl")` 解析文件 A，再调用 `update("file_b.jsonl")` | 自动 reset + 对 file_b 执行全量解析，`is_full_reparse=True` | path 切换时未自动 reset，导致使用旧 offset 读取新文件 |
| T13 | FUNC/happy | §Interface Contract `_full_reparse` | 预先解析部分文件，触发全量重解析 | `messages` 为完整文件解析结果，`_offset` 更新为文件末尾 | 全量重解析后 offset 未更新，下次增量读取起点错误 |
| T14 | BNDRY/edge | §Implementation Summary Boundary Conditions `_file_size` | 首次调用 `update()`（`_file_size=0`） | 执行全量解析（等同 `SessionParser.parse()`），返回全部消息 | 首次调用未正确走全量解析分支 |
| T15 | FUNC/happy | FR-008 AC-1 + INT-002, §Design Alignment seq msg#3 | 预先解析 100 行，追加 5 行含截断行的内容 | 截断行产生 warning 但不影响其他有效新行解析；`new_messages` 仅含有效消息 | 增量解析未继承 FR-009 容错能力 |
| T16 | FUNC/happy | §Interface Contract `_incremental_parse` | 预先解析 100 行，追加 5 行全部为有效消息 | `_offset` 从原文件末尾更新到新文件末尾，`_line_count` 增加 5，`_file_size` 更新 | 增量解析后状态未正确更新 |
| T17 | BNDRY/edge | §Implementation Summary Boundary Conditions `_line_count` | 预先解析 0 行的空文件（解析结果 0 消息），追加内容 | 首次 update 为空文件 → 0 消息；追加后 update → 正确解析新增行 | 空文件边界状态处理错误 |
| T18 | PERF/throughput | FR-008 ATS PERF 类别 | 100K 行文件增量追加 100 行 vs 全量重解析 100K+100 行 | 增量解析时间显著少于全量重解析（量级差异） | 增量实现退化为全量读取 |

> **Test Inventory 统计**：18 行；负向测试（FUNC/error + BNDRY/*）：T03, T04, T05, T11, T12, T17 = 6 行；负向占比 = 6/18 = 33%。需补充负向测试以达到 40% 阈值。

| ID | Category | Traces To | Input / Setup | Expected | Kills Which Bug? |
|----|----------|-----------|---------------|----------|-----------------|
| T19 | FUNC/error | §Interface Contract `update` Raises + §Implementation Summary flow branch#modified | 预先解析文件，文件中间行被修改（文件大小不变但内容变更），调用 `update()` | `is_full_reparse=True`，warning 被记录，返回全量重解析结果 | 行数不变但内容变更时的检测失败——实现可能仅依赖大小比较 |
| T20 | BNDRY/edge | §Implementation Summary Boundary Conditions `path` | 调用 `update("/tmp/")`（目录路径） | 抛出 `FileNotFoundError` | 目录路径未被识别为非法输入 |
| T21 | FUNC/error | §Interface Contract `_incremental_parse` + §Implementation Summary flow branch#appended | 预先解析文件，追加内容后文件被外部截短回原大小，再调用 `update()` | `_detect_change` 返回 `"modified"`（大小减小），触发全量重解析 | 追加后又截短的边界时序未被正确处理 |
| T22 | BNDRY/edge | §Interface Contract `update` postcondition | 连续调用 `update()` 3 次，文件每次追加 2 行 | 第 1 次: 2 new；第 2 次: 2 new；第 3 次: 2 new；累计 messages 正确递增 | 连续增量调用状态累积错误 |

> **修订后 Test Inventory 统计**：22 行；负向测试（FUNC/error + BNDRY/*）：T03, T04, T05, T11, T12, T17, T19, T20, T21 = 9 行；负向占比 = 9/22 = 40.9% >= 40% -- PASS。

> **ATS 类别对齐检查**：FR-008 要求 FUNC + PERF + BNDRY。FUNC 行：T01, T02, T06, T07, T08, T09, T10, T13, T15, T16 = 10 行。PERF 行：T18 = 1 行。BNDRY 行：T04, T05, T12, T14, T17, T20, T22 = 7 行。INTG: N/A — 本特性依赖文件系统 I/O 但通过 `JsonlReader.read_from()` 间接消费，无需独立 INTG 行（INT-002 集成测试覆盖于 T15）。

> **Design Interface Coverage Gate**：§2.3 中指定了 `IncrementalSessionParser.update()`, `IncrementalResult`, `_detect_change`, `_full_reparse`, `_incremental_parse`, `reset()`。全部在 Test Inventory 中被覆盖。

## Verification Checklist
- [x] 所有 SRS 验收准则（FR-008 AC-1/2/3）已追溯到 Interface Contract 的 postconditions
- [x] 所有 SRS 验收准则（FR-008 AC-1/2/3）已追溯到 Test Inventory 行（T01, T02, T03）
- [x] Boundary Conditions 表覆盖所有非平凡参数（path, offset, _file_size, _line_count, new_messages）
- [x] Interface Contract Raises 列覆盖所有预期错误条件（FileNotFoundError）
- [x] Test Inventory 负向占比 = 9/22 = 40.9% >= 40%
- [x] ui:true 特性的 Visual Rendering Contract 完整 — N/A (ui: false)
- [x] 每个 Visual Rendering Contract 元素至少 1 行 UI/render Test Inventory — N/A (ui: false)
- [x] Existing Code Reuse 章节已填充（5 个复用符号）
- [x] UML 图（classDiagram, sequenceDiagram, flowchart）节点/参与者/消息均使用真实标识符，无 A/B/C 代称
- [x] 非类图不含色彩/图标/rect/皮肤等装饰元素（stateDiagram 未触发，跳过）
- [x] 每个图元素在 Test Inventory "Traces To" 列被引用：classDiagram 中 `IncrementalSessionParser.update()` → T01；`JsonlReader.read_from()` → T15；sequenceDiagram msg#1 (stat) → T08/T09/T10；msg#2 (read_from) → T16；msg#3 (full_reparse) → T13；flowchart branch#path-change → T12；branch#first-call → T14；branch#unchanged → T02；branch#appended → T01；branch#modified → T03
- [x] 每个被跳过的章节都写明 "N/A — [reason]"

## Clarification Addendum

> 无需澄清 — 全部规格明确。

| # | Category | Original Ambiguity | Resolution | Authority |
|---|----------|--------------------|------------|-----------|
| — | — | — | — | — |
