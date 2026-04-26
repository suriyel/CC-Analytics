# Feature Detailed Design：JSONL parsing and message type modeling（Feature #1）

**Date**: 2026-04-26
**Feature**: #1 — JSONL parsing and message type modeling
**Priority**: high
**Dependencies**: none (root feature)
**Design Reference**: docs/plans/2026-04-26-session-parser-design.md § 2.1
**SRS Reference**: FR-001, FR-002a, FR-002b, FR-004, FR-009, FR-010

## Context

Feature #1 是 session-parser 的根特性，实现核心 JSONL 解析管线：逐行读取 `.jsonl` 会话文件、容错处理截断行、将每行 JSON 反序列化为类型化的 dataclass 消息对象，并解析 assistant/user 消息内的内容块。所有下游特性（消息树构建 #2、增量解析 #3、子 Agent 递归 #4）均依赖本特性产出的 `BaseMessage` 及其子类实例。

## Design Alignment

以下内容来自设计文档 §2.1（Feature: JSONL 解析与消息类型建模）的完整复制。

### 2.1.1 概览

核心解析管线：逐行读取 JSONL → 容错 → 类型分发 → 反序列化为 dataclass → 内容块解析。满足 FR-001, FR-002a, FR-002b, FR-004, FR-009, FR-010。

### 2.1.2 关键类型

- `BaseMessage` — 所有消息的 dataclass 基类，含 `type`, `uuid`, `parent_uuid`, `timestamp`, `session_id`, `raw_json` 字段
- `UserMessage(BaseMessage)` — user 消息，`message` 字段含 content (str 或 list[ContentBlock])
- `AssistantMessage(BaseMessage)` — assistant 消息，`message` 字段含 list[ContentBlock]
- `SystemMessage(BaseMessage)` — system 消息，含 `subtype`, `level` 字段
- `AttachmentMessage(BaseMessage)` — 含 `attachment` dict
- `CustomTitleMessage(BaseMessage)` — 含 `custom_title` 字符串
- `PermissionModeMessage(BaseMessage)` — 含 `permission_mode` 字符串
- `FileHistorySnapshotMessage(BaseMessage)` — 含 `snapshot` dict, `is_snapshot_update` bool
- `QueueOperationMessage(BaseMessage)` — 含 `operation` 字符串, `content` dict
- `AgentNameMessage(BaseMessage)` — 含 `agent_name` 字符串
- `LastPromptMessage(BaseMessage)` — 含 `last_prompt` dict
- `UnknownMessage(BaseMessage)` — 含 `raw_type` 字符串
- `ContentBlock` — 内容块基类 dataclass
- `TextContentBlock(ContentBlock)` — `text` 字段
- `ThinkingContentBlock(ContentBlock)` — `thinking` 字段
- `ToolUseContentBlock(ContentBlock)` — `id`, `name`, `input` 字段
- `ToolResultContentBlock(ContentBlock)` — `tool_use_id`, `content`, `is_error` 字段
- `GenericContentBlock(ContentBlock)` — 未知类型，含 `raw_type`
- `TypeRegistry` — `dict[str, type[BaseMessage]]` 映射 + `register()` + `deserialize()` 方法
- `JsonlReader` — 生成器，`read(path) -> Iterator[tuple[int, BaseMessage | None, str | None]]`，返回 (行号, 消息或None, 警告或None)
- `ParseResult` — 解析结果容器，含 `messages: list[BaseMessage]`, `warnings: list[ParseWarning]`, `line_count: int`

### 2.1.3 集成面

**Provides**:

| Consumer Feature(s) | Contract ID | Method | Response Schema |
|---|---|---|---|
| #2.2 MessageTree | IAPI-004 | `TypeRegistry.deserialize(dict)` | `BaseMessage` |
| #2.2 MessageTree | IAPI-001 | `SessionParser.parse(path)` | `ParseResult` |
| #2.3 Incremental | IAPI-001 | `SessionParser.parse(path)` | `ParseResult` |
| #2.3 Incremental | IAPI-003 | `JsonlReader.read_from(path, offset)` | `Iterator[tuple[int, BaseMessage | None, str | None]]` |

**Requires**: Self-contained — no external integration surface.

- **Key types**: BaseMessage 及 11 种子类（UserMessage, AssistantMessage, SystemMessage, AttachmentMessage, CustomTitleMessage, PermissionModeMessage, FileHistorySnapshotMessage, QueueOperationMessage, AgentNameMessage, LastPromptMessage, UnknownMessage）；ContentBlock 及 5 种子类（TextContentBlock, ThinkingContentBlock, ToolUseContentBlock, ToolResultContentBlock, GenericContentBlock）；TypeRegistry, JsonlReader, ParseResult, ParseWarning。
- **Provides / Requires**: Provides IAPI-001 (`SessionParser.parse`), IAPI-003 (`JsonlReader.read_from`), IAPI-004 (`TypeRegistry.deserialize`)。Requires: none（自包含特性）。
- **Deviations**: 无。

**UML 嵌入** — ≥2 类/模块协作且 ≥2 对象调用顺序满足触发判据：

```mermaid
classDiagram
    class SessionParser {
        +parse(path: str | Path) ParseResult
    }
    class JsonlReader {
        +read(path: Path) Iterator~tuple~
        +read_from(path: Path, offset: int) Iterator~tuple~
    }
    class TypeRegistry {
        +register(msg_type: str, cls: type) None
        +deserialize(raw: dict) BaseMessage
    }
    class BaseMessage {
        +type: str
        +uuid: str
        +parent_uuid: str | None
        +timestamp: str
        +session_id: str
        +raw_json: dict
    }
    class ContentBlock {
        +type: str
    }
    class ParseResult {
        +messages: list~BaseMessage~
        +warnings: list~ParseWarning~
        +line_count: int
    }
    class ParseWarning {
        +line_number: int
        +message: str
        +raw_content: str
    }
    SessionParser ..> JsonlReader : uses
    SessionParser ..> TypeRegistry : uses
    SessionParser ..> ParseResult : creates
    JsonlReader ..> BaseMessage : yields via TypeRegistry
    TypeRegistry ..> BaseMessage : creates
    BaseMessage <|-- UserMessage
    BaseMessage <|-- AssistantMessage
    BaseMessage <|-- SystemMessage
    BaseMessage <|-- UnknownMessage
    ContentBlock <|-- TextContentBlock
    ContentBlock <|-- ThinkingContentBlock
    ContentBlock <|-- ToolUseContentBlock
    ContentBlock <|-- ToolResultContentBlock
    ContentBlock <|-- GenericContentBlock
    classDef NEW fill:#cfc,stroke:#080
    class SessionParser:::NEW
    class JsonlReader:::NEW
    class TypeRegistry:::NEW
    class BaseMessage:::NEW
    class ContentBlock:::NEW
    class ParseResult:::NEW
    class ParseWarning:::NEW
```

```mermaid
sequenceDiagram
    participant Caller
    participant SessionParser
    participant JsonlReader
    participant TypeRegistry
    Caller->>SessionParser: parse(path)
    SessionParser->>JsonlReader: read(path)
    loop 每行
        JsonlReader->>JsonlReader: json.loads(line)
        alt JSON 解析成功
            JsonlReader->>TypeRegistry: deserialize(raw_dict)
            TypeRegistry-->>JsonlReader: BaseMessage 子类实例
        else JSON 解析失败（截断行）
            JsonlReader-->>JsonlReader: yield (line_no, None, warning)
        end
    end
    JsonlReader-->>SessionParser: Iterator of (line_no, msg_or_none, warning_or_none)
    SessionParser->>SessionParser: collect messages + warnings
    SessionParser-->>Caller: ParseResult(messages, warnings, line_count)
```

## SRS Requirement

### FR-001: JSONL 会话解析

**EARS**: The system shall parse a Claude Code session `.jsonl` file, reading each line and deserializing it into a typed in-memory object corresponding to its message type.

**验收准则（Acceptance Criteria）**:
- AC-1: Given a valid `.jsonl` file containing 100 lines of well-formed JSON, when the parser is invoked, then all 100 lines are parsed into 100 typed message objects.
- AC-2: Given a `.jsonl` file with an empty line between valid JSON lines, when parsed, then the empty line is skipped and parsing continues without error.
- AC-3: Given a `.jsonl` line with valid JSON but missing `type` field, when parsed, then the line is parsed into a generic UnknownMessage and a warning is logged.
- AC-4: Given a non-existent file path, when the parser is invoked, then a FileNotFoundError is raised.

### FR-002a: 核心消息类型建模

**EARS**: The system shall define distinct classes for user, assistant, and system message types, each preserving all JSON fields as typed attributes.

**验收准则（Acceptance Criteria）**:
- AC-1: Given a JSONL line with `"type": "user"`, when parsed, then the result is a UserMessage instance with `message`, `uuid`, `parentUuid`, `timestamp`, `sessionId`, `cwd` fields populated.
- AC-2: Given a JSONL line with `"type": "assistant"`, when parsed, then the result is an AssistantMessage instance with `message` (containing parsed content blocks), `uuid`, `requestId` fields populated.
- AC-3: Given a JSONL line with `"type": "system"`, when parsed, then the result is a SystemMessage instance with `subtype`, `level`, `content` fields populated.
- AC-4: Given a user message line where the `message.content` field is a string (not list), when parsed, then the string is preserved as-is without error.
- AC-5: Given an assistant message line where the `message.content` array is empty, when parsed, then AssistantMessage has zero content blocks and no error is raised.
- AC-6: Given a system message line where optional fields (`durationMs`, `messageCount`) are absent, when parsed, then those fields default to None and no error is raised.

### FR-002b: 辅助消息类型建模

**EARS**: The system shall define distinct classes for attachment, custom-title, permission-mode, file-history-snapshot, queue-operation, agent-name, and last-prompt message types, plus a generic UnknownMessage for unrecognized types.

**验收准则（Acceptance Criteria）**:
- AC-1: Given a JSONL line with `"type": "attachment"`, when parsed, then the result is an AttachmentMessage instance with `attachment` field (containing hook metadata) populated.
- AC-2: Given a JSONL line with `"type": "custom-title"`, when parsed, then the result is a CustomTitleMessage with `customTitle` field populated.
- AC-3: Given a JSONL line with `"type": "permission-mode"`, when parsed, then the result is a PermissionModeMessage with `permissionMode` field populated.
- AC-4: Given a JSONL line with `"type": "file-history-snapshot"`, when parsed, then the result is a FileHistorySnapshotMessage with `snapshot` and `isSnapshotUpdate` fields populated.
- AC-5: Given a JSONL line with `"type": "queue-operation"`, when parsed, then the result is a QueueOperationMessage with `operation` and `content` fields populated.
- AC-6: Given a JSONL line with `"type": "agent-name"`, when parsed, then the result is an AgentNameMessage with `agentName` field populated.
- AC-7: Given a JSONL line with `"type": "last-prompt"`, when parsed, then the result is a LastPromptMessage with `lastPrompt` field populated.
- AC-8: Given a JSONL line with `"type": "some-new-type"` (unrecognized), when parsed, then the result is an UnknownMessage instance and the original type string is preserved in a `raw_type` field.
- AC-9: Given a JSONL line where a known type has missing optional fields, when parsed, then those fields default to None and no error is raised.

### FR-004: 内容块解析

**EARS**: When an assistant message is parsed, the system shall parse each content block within its `content` array into a typed object: text, thinking, tool_use, or tool_result.

**验收准则（Acceptance Criteria）**:
- AC-1: Given an assistant message with `"type": "text"` content block, when parsed, then the block is a TextContentBlock with `text` field populated.
- AC-2: Given an assistant message with `"type": "thinking"` content block, when parsed, then the block is a ThinkingContentBlock with `thinking` field populated.
- AC-3: Given an assistant message with `"type": "tool_use"` content block, when parsed, then the block is a ToolUseContentBlock with `id`, `name`, and `input` fields populated.
- AC-4: Given a user message with `"type": "tool_result"` content block, when parsed, then the block is a ToolResultContentBlock with `tool_use_id` and `content` fields populated, and `is_error` field preserved.
- AC-5: Given an assistant message with an empty `content` array, when parsed, then the message has zero content blocks and no error is raised.
- AC-6: Given an assistant message with an unrecognized content block type, when parsed, then the block is preserved as a GenericContentBlock and a warning is logged.

### FR-009: 截断行容错

**EARS**: If the parser encounters an incomplete or truncated JSON line, the system shall skip that line, log a warning containing the line number and error description, and continue parsing subsequent lines.

**验收准则（Acceptance Criteria）**:
- AC-1: Given a `.jsonl` file where line 50 contains truncated JSON, when parsing, then line 50 is skipped, a warning is logged with line number 50, and lines 51+ are parsed normally.
- AC-2: Given a `.jsonl` file where the last line is incomplete, when parsing, then the last line is skipped, a warning is logged, and all preceding lines are parsed successfully.
- AC-3: Given a `.jsonl` file where every line is malformed, when parsing, then zero messages are produced, a warning is logged for each line, and no exception propagates to the caller.

### FR-010: 大规模流式解析

**EARS**: While parsing a session file with 100,000 or more lines, the system shall process lines in a streaming fashion (line-by-line), keeping peak memory usage ≤ 1 GB.

**验收准则（Acceptance Criteria）**:
- AC-1: Given a `.jsonl` file with 100,000 lines, when parsed, then all 100,000 messages are successfully parsed.
- AC-2: Given a `.jsonl` file with 100,000 lines, when parsed, then peak memory usage ≤ 1 GB as measured by memory profiler — the parser shall not load the entire file into memory as a single string.
- AC-3: Given a parsing session that is interrupted, when previously parsed messages are already in memory, then those parsed objects remain valid and accessible with no data corruption.

## Interface Contract

### SessionParser

| Method | Signature | Preconditions | Postconditions | Raises |
|--------|-----------|---------------|----------------|--------|
| `parse` | `parse(path: str \| Path) -> ParseResult` | `path` 对应的文件存在于文件系统 | 返回 `ParseResult`，其中 `messages` 按文件行序包含所有成功解析的消息，`warnings` 包含所有被跳过行的警告（含行号+错误描述+原始行前200字符），`line_count` 为文件总行数（含空行和跳过行） | `FileNotFoundError` — 文件路径不存在时 |
| `__init__` | `__init__(type_registry: TypeRegistry \| None = None) -> None` | 无 | 若传入 `type_registry` 则使用它；否则创建默认 `TypeRegistry` 并注册所有内置消息类型 | 无 |

### JsonlReader

| Method | Signature | Preconditions | Postconditions | Raises |
|--------|-----------|---------------|----------------|--------|
| `read` | `read(path: Path) -> Iterator[tuple[int, BaseMessage \| None, str \| None]]` | `path` 对应文件存在且可读 | 逐行 yield 三元组 `(line_number, message_or_none, warning_or_none)`；空行被跳过（不 yield）；有效 JSON 行经 `TypeRegistry.deserialize` 后 yield `(line_no, msg, None)`；截断行 yield `(line_no, None, warning_str)`；支持 100K+ 行流式处理，不在内存中累积全部行 | `FileNotFoundError` — 文件路径不存在时 |
| `read_from` | `read_from(path: Path, offset: int = 0) -> Iterator[tuple[int, BaseMessage \| None, str \| None]]` | `path` 对应文件存在且可读；`offset >= 0` | 从文件字节偏移 `offset` 处开始逐行读取（跳过 offset 之前的内容），其余行为与 `read` 一致 | `FileNotFoundError` — 文件路径不存在时 |

### TypeRegistry

| Method | Signature | Preconditions | Postconditions | Raises |
|--------|-----------|---------------|----------------|--------|
| `register` | `register(msg_type: str, cls: type[BaseMessage]) -> None` | `msg_type` 非空字符串；`cls` 是 `BaseMessage` 子类 | 将 `msg_type -> cls` 映射注册到内部字典中 | 无 |
| `deserialize` | `deserialize(raw: dict) -> BaseMessage` | `raw` 为非空 dict（来自 `json.loads` 的结果） | 根据 `raw["type"]` 查找注册的类并实例化；若 `type` 键不存在或值未注册，返回 `UnknownMessage`（含 `raw_type` 字段保留原始类型字符串） | 无 — 所有错误情况均通过返回 UnknownMessage 或带默认值的降级处理 |

### ContentBlock 解析（内部方法）

| Method | Signature | Preconditions | Postconditions | Raises |
|--------|-----------|---------------|----------------|--------|
| `_parse_content_blocks` | `_parse_content_blocks(content: list[dict] \| str) -> list[ContentBlock]` | `content` 为 assistant/user 消息中的 `content` 字段值 | 若 `content` 为 str，返回空列表（字符串内容保留在 message 层）；若 `content` 为 list，逐个解析每个 dict：已知类型（text/thinking/tool_use/tool_result）→对应 ContentBlock 子类；未知类型→GenericContentBlock + 产生 warning 字符串；空 list → 空列表 | 无 |

**Design rationale**:
- `TypeRegistry.deserialize` 不抛异常：SRS FR-001 AC-3 和 FR-002b AC-8 要求未知类型降级为 UnknownMessage 而非报错，所有消费方（Feature #2 MessageTree, Feature #4 SubagentResolver）依赖此不变量。
- `JsonlReader` 使用生成器模式（`yield`）：满足 NFR-001（≤1GB / 100K 行），避免全量加载。
- `_parse_content_blocks` 为内部方法：只在 `TypeRegistry.deserialize` 内部被 user/assistant 消息构造时调用，不暴露给外部消费方。
- **跨特性契约对齐**：
  - IAPI-001：`SessionParser.parse(path)` 返回 `ParseResult { messages, warnings, line_count }` — 与 §4 schema 完全对齐。
  - IAPI-003：`JsonlReader.read_from(path, offset)` 返回 `Iterator[tuple[int, BaseMessage | None, str | None]]` — 与 §4 schema 完全对齐，Consumer 为 Feature #3 Incremental。
  - IAPI-004：`TypeRegistry.deserialize(raw)` 返回 `BaseMessage` 子类实例 — 与 §4 schema 完全对齐，Consumer 为 Feature #2 MessageTree。

## Visual Rendering Contract（仅 ui: true）

> N/A — 本特性 `ui: false`，纯后端解析管线，无视觉输出。

## Implementation Summary

本特性创建三个主要模块文件，位于 `src/session_parser/` 下：`models.py`（数据模型层）、`reader.py`（JSONL 逐行读取与容错）、`parser.py`（顶层 SessionParser 编排）。另需 `src/session_parser/__init__.py` 导出公开 API。

**数据模型层**（`src/session_parser/models.py`）：定义 `BaseMessage` 基类，使用 `@dataclass(slots=True, kw_only=True)` 标准形式，含 `type: str`、`uuid: str`、`parent_uuid: str | None`、`timestamp: str`、`session_id: str`、`raw_json: dict` 六个公共字段。从 `BaseMessage` 派生 11 种消息子类：`UserMessage`（`message` 字段含原始消息 dict，其 `content` 可以是 str 或 list）、`AssistantMessage`（`message` 字段含 dict，`content_blocks: list[ContentBlock]` 为解析后的内容块列表）、`SystemMessage`（含 `subtype: str | None`、`level: str | None`、`content: str | None` 及可选字段 `duration_ms: int | None`、`message_count: int | None`）。7 种辅助消息类型各含一个专属字段（如 `AttachmentMessage.attachment: dict`），构造时从 raw JSON 提取对应键值，缺失键默认为 `None`。`UnknownMessage` 额外含 `raw_type: str` 保留原始类型字符串。`ContentBlock` 基类含 `type: str` 字段，派生 `TextContentBlock(text: str)`、`ThinkingContentBlock(thinking: str)`、`ToolUseContentBlock(id: str, name: str, input: dict)`、`ToolResultContentBlock(tool_use_id: str, content: str | list, is_error: bool)`、`GenericContentBlock(raw_type: str, raw_data: dict)`。`ParseWarning` 和 `ParseResult` 也定义在此文件中。

**类型注册与反序列化**（`src/session_parser/models.py` 内的 `TypeRegistry` 类）：`TypeRegistry` 维护一个 `dict[str, type[BaseMessage]]` 映射表。`register(msg_type, cls)` 方法将类型字符串注册到映射表。`deserialize(raw: dict) -> BaseMessage` 方法从 `raw["type"]` 查找映射的类，调用类的工厂方法（`_from_raw(raw)` 类方法）进行实例化。若 `type` 键不存在或值未注册，返回 `UnknownMessage` 实例。`_from_raw` 类方法内，对于 `UserMessage` 和 `AssistantMessage`，调用 `_parse_content_blocks` 解析 content 数组。默认注册表包含 `"user"→UserMessage`、`"assistant"→AssistantMessage`、`"system"→SystemMessage`、`"attachment"→AttachmentMessage`、`"custom-title"→CustomTitleMessage`、`"permission-mode"→PermissionModeMessage`、`"file-history-snapshot"→FileHistorySnapshotMessage`、`"queue-operation"→QueueOperationMessage`、`"agent-name"→AgentNameMessage`、`"last-prompt"→LastPromptMessage` 共 10 个映射。

**JSONL 读取器**（`src/session_parser/reader.py`）：`JsonlReader` 类提供 `read(path)` 和 `read_from(path, offset)` 两个生成器方法。`read` 方法打开文件后逐行 `for line in file_handle` 迭代（Python 文件迭代器内部使用缓冲，不一次性加载全部内容到内存），对每行 `strip()` 去除首尾空白，空行直接 `continue` 跳过。非空行进入 `try: raw = json.loads(line)` ；成功则 yield `(line_number, TypeRegistry.deserialize(raw), None)`；失败（捕获 `json.JSONDecodeError`）则 yield `(line_number, None, f"Line {line_number}: {e.msg}")` 。`read_from` 在 `read` 基础上先 `file_handle.seek(offset)` 跳过已解析内容。行号计数从 1 开始，每行递增。

**顶层编排**（`src/session_parser/parser.py`）：`SessionParser` 类在 `__init__` 中接受可选 `TypeRegistry` 参数（默认创建并注册所有内置类型），同时创建 `JsonlReader` 实例。`parse(path)` 方法调用 `self._reader.read(Path(path))`，遍历生成器，收集 `(msg, warning)` 元组到两个列表中，最终构造 `ParseResult(messages=list_of_messages, warnings=list_of_ParseWarning, line_count=count)` 返回。此方法不使用 `list()` 一次性收集生成器 — 而是逐个 yield 处理（避免额外的内存峰值），但 messages 列表本身会累积所有解析结果（NFR-001 分析：100K 条 dataclass 对象约 50-200MB，远低于 1GB 限制）。

**env-guide §4 约束对齐**：§4.1 无强制内部库（greenfield）；§4.2 无禁用 API；§4.3 命名约定遵循 snake_case（函数/变量）和 PascalCase（类）；文件布局为 `src/session_parser/`；数据模型使用 `@dataclass(slots=True, kw_only=True)`；错误处理使用 `raise FileNotFoundError`（domain exception），不使用 bare `except`。§4.4 无构建产物，零外部依赖。

**方法内决策分支** — `_parse_content_blocks` 包含 ≥3 决策分支：

```mermaid
flowchart TD
    Start(["_parse_content_blocks called"]) --> CheckType{"content is str?"}
    CheckType -->|yes| ReturnEmpty(["return empty list — string preserved at message level"])
    CheckType -->|no| CheckList{"content is list?"}
    CheckList -->|no| ReturnEmpty2(["return empty list — unexpected type"])
    CheckList -->|yes| Iterate(["iterate over content items"])
    Iterate --> CheckBlockType{"block type known?"}
    CheckBlockType -->|"text"| MakeText(["TextContentBlock(text=block_text)"])
    CheckBlockType -->|"thinking"| MakeThinking(["ThinkingContentBlock(thinking=block_thinking)"])
    CheckBlockType -->|"tool_use"| MakeToolUse(["ToolUseContentBlock(id, name, input)"])
    CheckBlockType -->|"tool_result"| MakeToolResult(["ToolResultContentBlock(tool_use_id, content, is_error)"])
    CheckBlockType -->|unknown| MakeGeneric(["GenericContentBlock(raw_type, raw_data) + warning"])
    MakeText --> Collect(["collect to blocks list"])
    MakeThinking --> Collect
    MakeToolUse --> Collect
    MakeToolResult --> Collect
    MakeGeneric --> Collect
    Collect --> CheckMore{"more items?"}
    CheckMore -->|yes| Iterate
    CheckMore -->|no| ReturnBlocks(["return blocks list"])
```

### Boundary Conditions

| Parameter | Min | Max | Empty/Null | At boundary |
|-----------|-----|-----|------------|-------------|
| `path` (SessionParser.parse) | 1 char | OS PATH_MAX | 空字符串 → `FileNotFoundError`（操作系统层面） | 不存在的路径 → `FileNotFoundError` |
| `offset` (JsonlReader.read_from) | 0 | file size | — | offset=0 等同于 `read`；offset=file_size → 0 行 yield |
| `line` (JsonlReader 内部) | 1 byte | 单行无上限（受可用内存） | 空行（strip后为空）→ skip | 超长行（>1MB）正常 json.loads 尝试解析 |
| `content` (content_blocks) | 0 items | 无上限 | 空列表 → 返回空 list；str → 返回空 list | — |
| `raw` dict (TypeRegistry.deserialize) | 1 key | 无上限 | 无 `type` 键 → `UnknownMessage`，`raw_type=""` | 仅含 `type` 键，其余字段缺失 → 各字段默认 `None` |
| `line_count` (ParseResult) | 0 | 100,000+ | 0 → `ParseResult(messages=[], warnings=[], line_count=0)` | 100K → messages 列表含 100K 个 dataclass 实例 |

### Existing Code Reuse

> N/A — greenfield feature。搜索关键字：`BaseMessage`, `ContentBlock`, `TypeRegistry`, `JsonlReader`, `SessionParser`, `ParseResult`, `ParseWarning`, `deserialize`, `parse`, `dataclass`，在 `src/` 和 `tests/` 中均无匹配。

## Test Inventory

| ID | Category | Traces To | Input / Setup | Expected | Kills Which Bug? |
|----|----------|-----------|---------------|----------|-----------------|
| T01 | FUNC/happy | FR-001 AC-1, §Design Alignment seq msg#1-#8 | 有效 .jsonl 文件含 100 行完整 JSON | `ParseResult` 包含 100 个 typed message 对象，`warnings` 为空 | `JsonlReader.read` 提前终止或 `TypeRegistry.deserialize` 未被调用 |
| T02 | FUNC/happy | FR-001 AC-2, §Interface Contract `read` | .jsonl 文件中有效 JSON 行之间穿插空行 | 空行被跳过，其余行正常解析，`line_count` 含空行计数 | 空行触发 `json.JSONDecodeError` 导致误报 warning |
| T03 | FUNC/happy | FR-001 AC-3, §Interface Contract `TypeRegistry.deserialize` | .jsonl 行为有效 JSON 但无 `type` 字段 | 返回 `UnknownMessage`，`raw_type=""`，`warnings` 含一行警告 | 缺 `type` 键时抛异常而非降级 |
| T04 | FUNC/error | FR-001 AC-4, §Interface Contract `SessionParser.parse` Raises | 不存在的文件路径 | 抛出 `FileNotFoundError` | 路径检查缺失，返回空 `ParseResult` |
| T05 | FUNC/happy | FR-002a AC-1, §Interface Contract `TypeRegistry.deserialize` | `"type": "user"` 的 JSONL 行 | `UserMessage` 实例，`uuid`/`parent_uuid`/`timestamp`/`session_id`/`cwd` 字段已填充 | user 类型未注册或字段提取遗漏 |
| T06 | FUNC/happy | FR-002a AC-2, §Interface Contract `TypeRegistry.deserialize` | `"type": "assistant"` 的 JSONL 行 | `AssistantMessage` 实例，`content_blocks` 已解析 | assistant 类型未注册或 content 未被解析 |
| T07 | FUNC/happy | FR-002a AC-3, §Interface Contract `TypeRegistry.deserialize` | `"type": "system"` 的 JSONL 行 | `SystemMessage` 实例，`subtype`/`level`/`content` 已填充 | system 类型未注册或字段缺失 |
| T08 | BNDRY/edge | FR-002a AC-4, §Implementation Summary flow branch#1 | user 消息 `message.content` 为字符串（非 list） | 字符串被保留，`content_blocks` 为空列表，无错误 | content 为 str 时尝试迭代导致 `TypeError` |
| T09 | BNDRY/edge | FR-002a AC-5, §Implementation Summary flow branch#2 | assistant 消息 `message.content` 为空数组 `[]` | `AssistantMessage.content_blocks` 为空列表，无错误 | 空 content 数组触发越界访问 |
| T10 | BNDRY/edge | FR-002a AC-6, §Interface Contract `TypeRegistry.deserialize` | system 消息缺少 `durationMs`/`messageCount` 可选字段 | 对应字段默认为 `None`，无错误 | 缺失可选字段时抛 `KeyError` |
| T11 | FUNC/happy | FR-002b AC-1, §Interface Contract `TypeRegistry.deserialize` | `"type": "attachment"` JSONL 行 | `AttachmentMessage`，`attachment` dict 已填充 | attachment 类型未注册 |
| T12 | FUNC/happy | FR-002b AC-2, §Interface Contract `TypeRegistry.deserialize` | `"type": "custom-title"` JSONL 行 | `CustomTitleMessage`，`custom_title` 已填充 | custom-title 类型未注册 |
| T13 | FUNC/happy | FR-002b AC-3, §Interface Contract `TypeRegistry.deserialize` | `"type": "permission-mode"` JSONL 行 | `PermissionModeMessage`，`permission_mode` 已填充 | permission-mode 类型未注册 |
| T14 | FUNC/happy | FR-002b AC-4, §Interface Contract `TypeRegistry.deserialize` | `"type": "file-history-snapshot"` JSONL 行 | `FileHistorySnapshotMessage`，`snapshot` 和 `is_snapshot_update` 已填充 | file-history-snapshot 类型未注册 |
| T15 | FUNC/happy | FR-002b AC-5, §Interface Contract `TypeRegistry.deserialize` | `"type": "queue-operation"` JSONL 行 | `QueueOperationMessage`，`operation` 和 `content` 已填充 | queue-operation 类型未注册 |
| T16 | FUNC/happy | FR-002b AC-6, §Interface Contract `TypeRegistry.deserialize` | `"type": "agent-name"` JSONL 行 | `AgentNameMessage`，`agent_name` 已填充 | agent-name 类型未注册 |
| T17 | FUNC/happy | FR-002b AC-7, §Interface Contract `TypeRegistry.deserialize` | `"type": "last-prompt"` JSONL 行 | `LastPromptMessage`，`last_prompt` 已填充 | last-prompt 类型未注册 |
| T18 | FUNC/happy | FR-002b AC-8, §Interface Contract `TypeRegistry.deserialize` | `"type": "some-new-type"` 未注册类型 | `UnknownMessage`，`raw_type="some-new-type"` | 未知类型抛异常而非降级 |
| T19 | BNDRY/edge | FR-002b AC-9, §Interface Contract `TypeRegistry.deserialize` | 已知辅助类型缺少可选字段 | 缺失字段默认 `None`，无错误 | 缺失字段时构造失败 |
| T20 | FUNC/happy | FR-004 AC-1, §Implementation Summary flow branch#5 | assistant 消息含 `"type": "text"` content block | `TextContentBlock`，`text` 字段已填充 | text block 解析遗漏 |
| T21 | FUNC/happy | FR-004 AC-2, §Implementation Summary flow branch#6 | assistant 消息含 `"type": "thinking"` content block | `ThinkingContentBlock`，`thinking` 字段已填充 | thinking block 解析遗漏 |
| T22 | FUNC/happy | FR-004 AC-3, §Implementation Summary flow branch#7 | assistant 消息含 `"type": "tool_use"` content block | `ToolUseContentBlock`，`id`/`name`/`input` 已填充 | tool_use block 字段提取错误 |
| T23 | FUNC/happy | FR-004 AC-4, §Implementation Summary flow branch#8 | user 消息含 `"type": "tool_result"` content block | `ToolResultContentBlock`，`tool_use_id`/`content`/`is_error` 已填充 | tool_result block 解析遗漏或 `is_error` 字段丢失 |
| T24 | BNDRY/edge | FR-004 AC-5, §Implementation Summary flow branch#3 | assistant 消息 `content` 为空数组 | 0 个 content blocks，无错误 | 空 content 数组触发异常 |
| T25 | BNDRY/edge | FR-004 AC-6, §Implementation Summary flow branch#9 | assistant 消息含未识别 content block 类型 | `GenericContentBlock`，`raw_type` 保留，产生 warning | 未识别 block type 抛异常 |
| T26 | FUNC/error | FR-009 AC-1, §Interface Contract `JsonlReader.read` | 文件第 50 行为截断 JSON（如 `{"type":"user","uuid":"abc`） | 第 50 行跳过，`warnings` 含行号 50 的警告，第 51 行起正常解析 | 截断行导致解析器终止而非跳过 |
| T27 | BNDRY/edge | FR-009 AC-2, §Interface Contract `JsonlReader.read` | 文件最后一行为不完整 JSON | 最后一行跳过并 warning，前序行全部正常解析 | 末尾截断行导致异常传播到调用方 |
| T28 | FUNC/error | FR-009 AC-3, §Interface Contract `JsonlReader.read` | 文件每行均为 malformed JSON | 0 messages，每行一个 warning，无异常传播到调用方 | 全部损坏时抛异常或静默吞错误 |
| T29 | FUNC/happy | FR-010 AC-1, §Interface Contract `SessionParser.parse` | 100K 行有效 JSONL 文件 | 100K 个 message 对象全部成功解析 | 大文件导致行号溢出或生成器提前终止 |
| T30 | PERF/memory | FR-010 AC-2, §Interface Contract `SessionParser.parse` + NFR-001 | 100K 行 JSONL 文件 + tracemalloc | 峰值内存 ≤ 1 GB；文件内容未作为单个字符串加载到内存 | `read()` 使用 `file.read()` 而非逐行迭代 |
| T31 | FUNC/happy | FR-010 AC-3, §Interface Contract `SessionParser.parse` | 模拟解析中途截断（解析前 50K 行后停止迭代） | 已解析的 50K 个 message 对象保持有效、字段可访问 | 生成器中断导致已 yield 对象数据损坏 |
| T32 | BNDRY/edge | §Boundary Conditions `offset` | `JsonlReader.read_from(path, offset=file_size)` | 0 行 yield，空迭代器 | offset 等于文件大小时抛异常 |
| T33 | BNDRY/edge | §Boundary Conditions `raw` dict | `TypeRegistry.deserialize({"type": "user"})` — 仅含 type 键 | `UserMessage` 实例，其余字段为默认值 `None` | 必填字段缺失时构造失败 |
| T34 | FUNC/happy | §Design Alignment seq msg#2-#4 | 3 行文件：user/assistant/system 各一行 | `ParseResult.messages` 含 3 个不同子类实例，按行序排列 | `SessionParser.parse` 未按行序收集或类型混淆 |
| T35 | FUNC/error | §Interface Contract `JsonlReader.read` Raises | `JsonlReader.read(Path("/nonexistent"))` | 抛出 `FileNotFoundError` | `read` 方法吞掉文件不存在异常 |
| T36 | FUNC/error | §Interface Contract `JsonlReader.read_from` Raises | `JsonlReader.read_from(Path("/nonexistent"), offset=0)` | 抛出 `FileNotFoundError` | `read_from` 吞掉文件不存在异常 |
| T37 | BNDRY/edge | §Boundary Conditions `line_count` | 空文件（0 行） | `ParseResult(messages=[], warnings=[], line_count=0)` | 空文件触发异常 |
| T38 | FUNC/happy | §Design Alignment classDiagram | `TypeRegistry` 默认注册后 `deserialize` 每种内置类型 | 10 种内置类型 + UnknownMessage 均可正确实例化 | 默认注册表遗漏某种类型 |

> INTG: N/A — pure function library, no external I/O. 本特性不涉及数据库、网络、文件系统写入或第三方 SDK 集成。文件读取为 stdlib 内建操作，不构成外部依赖。

## Verification Checklist

- [x] 所有 SRS 验收准则（来自 srs_trace）已追溯到 Interface Contract 的 postconditions
  - FR-001 AC1-4 → `SessionParser.parse` postconditions + `JsonlReader.read` postconditions
  - FR-002a AC1-6 → `TypeRegistry.deserialize` postconditions（UserMessage/AssistantMessage/SystemMessage）
  - FR-002b AC1-9 → `TypeRegistry.deserialize` postconditions（7 辅助类型 + UnknownMessage + 缺失字段降级）
  - FR-004 AC1-6 → `_parse_content_blocks` postconditions（5 种 ContentBlock）
  - FR-009 AC1-3 → `JsonlReader.read` postconditions（截断行容错）
  - FR-010 AC1-3 → `SessionParser.parse` postconditions（100K 行 + 内存 + 中断恢复）
- [x] 所有 SRS 验收准则（来自 srs_trace）已追溯到 Test Inventory 行
  - FR-001: T01-T04; FR-002a: T05-T10; FR-002b: T11-T19; FR-004: T20-T25; FR-009: T26-T28; FR-010: T29-T31
- [x] Boundary Conditions 表覆盖所有非平凡参数（6 行覆盖 path/offset/line/content/raw dict/line_count）
- [x] Interface Contract Raises 列覆盖所有预期错误条件（`FileNotFoundError` for parse/read/read_from; 无异常 for deserialize/register）
- [x] Test Inventory 负向占比 >= 40%
  - Total: 38 rows; Negative (FUNC/error + BNDRY/*): T04, T08, T09, T10, T19, T24, T25, T26, T27, T28, T30, T32, T33, T35, T36, T37 = 16 rows = 42.1%
- [x] ui:true 特性的 Visual Rendering Contract 完整 — N/A (ui: false)
- [x] 每个 Visual Rendering Contract 元素至少对应 1 行 UI/render Test Inventory — N/A (ui: false)
- [x] Existing Code Reuse 章节已填充 — "N/A — greenfield feature"
- [x] UML 图节点/参与者/消息均使用真实标识符（SessionParser, JsonlReader, TypeRegistry, BaseMessage 等），无 A/B/C 代称
- [x] 非类图（sequenceDiagram, flowchart TD）不含色彩/图标/rect/皮肤装饰元素
- [x] 每个图元素在 Test Inventory "Traces To" 列被至少一行引用：
  - classDiagram: 所有类节点被 §Design Alignment classDiagram 引用（T34, T38）
  - sequenceDiagram msg#1-#8: §Design Alignment seq msg#1-#8（T01, T34）
  - flowchart branch#1-#9: §Implementation Summary flow branch#1-#9（T08, T09, T20-T25）
- [x] 每个被跳过的章节都写明 "N/A — [reason]"
  - Visual Rendering Contract: "N/A — ui: false, 纯后端解析管线"

## Clarification Addendum

> 无需澄清 — 全部规格明确。

| # | Category | Original Ambiguity | Resolution | Authority |
|---|----------|--------------------|------------|-----------|
| — | — | — | — | — |
