# CC-Analytics Session Parser — 设计文档（Design Document）

**日期（Date）**: 2026-04-26
**状态（Status）**: Approved
**SRS 参考（SRS Reference）**: docs/plans/2026-04-26-session-parser-srs.md
**Template**: /home/finch/.claude/plugins/cache/longtaskforagent/long-task/1.0.0/docs/templates/design-template.md

## 1. 架构（Architecture）

### 1.1 架构概览

本系统是一个纯 Python 解析库，分为三层：**解析层**（JSONL 逐行读取与容错）、**模型层**（消息类型 dataclass + 内容块类型）和**结构层**（消息树构建 + 子 Agent 关联）。顶层入口是 `SessionParser` 类，协调三层完成从文件到结构化会话的转换。`IncrementalSessionParser` 继承 `SessionParser`，追加文件偏移量追踪和增量解析能力。

### 1.2 逻辑视图

```mermaid
graph TB
    subgraph Public API
        SP[SessionParser]
        ISP[IncrementalSessionParser]
    end
    subgraph Parsing
        JR[JsonlReader<br/>逐行读取+容错]
        TR[TypeRegistry<br/>type→class映射]
    end
    subgraph Model
        BM[BaseMessage<br/>dataclass基类]
        UM[UserMessage<br/>AssistantMessage<br/>SystemMessage<br/>...10种]
        CB[ContentBlock<br/>text/thinking/<br/>tool_use/tool_result]
    end
    subgraph Structure
        MT[MessageTree<br/>parentUuid树]
        SA[SubagentResolver<br/>递归解析子目录]
    end

    SP --> JR
    SP --> TR
    SP --> MT
    SP --> SA
    ISP --> JR
    ISP --> TR
    ISP --> MT
    ISP --> SA
    JR --> BM
    TR --> UM
    UM --> CB
    MT --> BM
    SA --> SP
```

### 1.3 组件图

```mermaid
graph LR
    Caller["调用方<br/>(外部项目)"]
    SP["SessionParser"]
    ISP["IncrementalSessionParser"]
    JR["JsonlReader"]
    TR["TypeRegistry"]
    MT["MessageTree"]
    SR["SubagentResolver"]

    Caller -->|"parse(): ParseResult (IAPI-001)"| SP
    Caller -->|"incremental_parse(): IncrementalResult (IAPI-002)"| ISP
    SP -->|"read_lines(): Iterator (IAPI-003)"| JR
    SP -->|"deserialize(): BaseMessage (IAPI-004)"| TR
    SP -->|"build_tree(): MessageTree (IAPI-005)"| MT
    SP -->|"resolve_subagents(): list (IAPI-006)"| SR
    ISP -->|"继承"| SP
    SR -->|"parse(): ParseResult (IAPI-001)"| SP
```

### 1.4 技术栈选型与方案论证

| Layer | Choice | Version | Why (NFR/Constraint Alignment) | Rejected Alternatives |
|-------|--------|---------|--------------------------------|----------------------|
| Language | Python | >=3.12 | CON-003 无约束；dataclass `kw_only` 支持；标准库满足全部需求 | TypeScript: 调用方偏好待定，Python 更通用 |
| Data Model | dataclasses | stdlib | NFR-003 类型注解原生支持；零依赖；`slots=True` 降低内存 | Pydantic: 引入依赖，validation overhead 影响 NFR-001 |
| Streaming | Generator (yield) | stdlib | NFR-001 逐行 yield 不加载全文件到内存 | 列表收集: 违反 NFR-001 |
| File Watch | watchdog | >=4.0,<5.0 | 延期 FR-007 预留接口；跨平台 inotify/FSEvents 抽象 | pyinotify: Linux-only |
| Testing | pytest | >=8.0,<9.0 | 生态成熟，parametrize 支持消息类型矩阵测试 | unittest: 缺少 fixture/plugin |
| Type Checking | mypy | >=1.10,<2.0 | NFR-003 mypy --strict 零错误 | pyright: 可替代但不影响设计 |

### 1.5 NFR 对齐摘要

| NFR | 对齐方式 |
|-----|---------|
| NFR-001 (≤1GB / 100K行) | `JsonlReader` 逐行 `yield`，不在内存中累积原始行；解析后 dataclass 对象总量远小于 1GB（100K 行约 50-200MB） |
| NFR-002 (≥99.9% 有效行) | `JsonlReader` 对每行 try/except `json.JSONDecodeError`，跳过并记录警告；有效行全部解析，仅截断行被跳过 |
| NFR-003 (mypy zero + docstring) | 全 dataclass 类型注解；`--strict` 模式设计；公开 API 均带 docstring |

## 2. Feature Integration Specs

### 2.1 Feature: JSONL 解析与消息类型建模 (FR-001, FR-002a, FR-002b, FR-004, FR-009, FR-010)

#### 2.1.1 概览
核心解析管线：逐行读取 JSONL → 容错 → 类型分发 → 反序列化为 dataclass → 内容块解析。满足 FR-001, FR-002a, FR-002b, FR-004, FR-009, FR-010。

#### 2.1.2 关键类型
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

#### 2.1.3 集成面

**Provides**:

| Consumer Feature(s) | Contract ID | Method | Response Schema |
|---|---|---|---|
| #2.2 MessageTree | IAPI-004 | `TypeRegistry.deserialize(dict)` | `BaseMessage` |
| #2.2 MessageTree | IAPI-001 | `SessionParser.parse(path)` | `ParseResult` |
| #2.3 Incremental | IAPI-001 | `SessionParser.parse(path)` | `ParseResult` |

**Requires**: Self-contained — no external integration surface.

### 2.2 Feature: 消息树构建 (FR-003)

#### 2.2.1 概览
基于 `parentUuid` 构建消息树，支持线性链、分支点和孤立节点检测。满足 FR-003。

#### 2.2.2 关键类型
- `MessageTree` — 含 `roots: list[BaseMessage]`, `children: dict[str, list[BaseMessage]]`, `orphans: list[BaseMessage]`, `by_uuid: dict[str, BaseMessage]`
- `MessageTree.build(messages: list[BaseMessage]) -> MessageTree` — 工厂方法

#### 2.2.3 集成面

**Provides**:

| Consumer Feature(s) | Contract ID | Method | Response Schema |
|---|---|---|---|
| #2.4 Subagent | IAPI-005 | `MessageTree.build(messages)` | `MessageTree` |
| External Caller | IAPI-005 | `MessageTree` 属性访问 | `roots`, `children`, `orphans`, `by_uuid` |

**Requires**:

| Provider Feature | Contract ID | Method | Request Schema |
|---|---|---|---|
| #2.1 Parse+Model | IAPI-004 | `BaseMessage` 类型 | 需要 `uuid`, `parent_uuid` 字段 |

### 2.3 Feature: 增量追加解析 (FR-008)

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

### 2.4 Feature: 子 Agent 递归解析 (FR-006)

#### 2.4.1 概览
检测主会话目录下的 `subagents/` 子目录，递归解析每个子 Agent 会话，关联 meta 信息。满足 FR-006。

#### 2.4.2 关键类型
- `SubagentResolver` — 含 `resolve(session_dir: Path) -> list[SubagentSession]` 方法
- `SubagentSession` — dataclass，含 `session_id: str`, `messages: list[BaseMessage]`, `tree: MessageTree`, `meta: SubagentMeta | None`
- `SubagentMeta` — dataclass，含 `agent_type: str`, `description: str`

#### 2.4.3 集成面

**Provides**:

| Consumer Feature(s) | Contract ID | Method | Response Schema |
|---|---|---|---|
| External Caller | IAPI-006 | `SessionParser` 的 `subagents` 属性 | `list[SubagentSession]` |

**Requires**:

| Provider Feature | Contract ID | Method | Request Schema |
|---|---|---|---|
| #2.1 Parse+Model | IAPI-001 | `SessionParser.parse(path)` | `.jsonl` 文件路径 |

## 3. 数据模型

[Not applicable — no persistent storage. 全部为内存中的 dataclass 对象。]

## 4. 内部 API 契约（Internal API Contracts）

| Contract ID | Provider Feature | Consumer Feature(s) | Method | Request Schema | Response Schema | Error Codes |
|---|---|---|---|---|---|---|
| IAPI-001 | #2.1 Parse+Model | #2.4 Subagent, External Caller | `SessionParser.parse(path)` | `path: str或Path` | `ParseResult { messages, warnings, line_count }` | `FileNotFoundError` |
| IAPI-002 | #2.3 Incremental | External Caller | `IncrementalSessionParser.update()` | (无参数，使用内部状态) | `IncrementalResult { messages, warnings, line_count, is_full_reparse, new_messages }` | — |
| IAPI-003 | #2.1 Parse+Model | #2.3 Incremental | `JsonlReader.read_from(path, offset)` | `path: Path, offset: int` | `Iterator[tuple[int, BaseMessage或None, str或None]]` | `FileNotFoundError` |
| IAPI-004 | #2.1 Parse+Model | #2.2 MessageTree | `TypeRegistry.deserialize(raw)` | `raw: dict (JSON行)` | `BaseMessage` 子类实例 | — (未知类型返回 UnknownMessage) |
| IAPI-005 | #2.2 MessageTree | #2.4 Subagent, External Caller | `MessageTree.build(messages)` | `messages: list[BaseMessage]` | `MessageTree { roots, children, orphans, by_uuid }` | — |
| IAPI-006 | #2.4 Subagent | External Caller | `SubagentResolver.resolve(session_dir)` | `session_dir: Path` | `list[SubagentSession]` | — (损坏子会话跳过+警告) |

**Schema 定义**:

```python
@dataclass(slots=True)
class ParseWarning:
    line_number: int
    message: str
    raw_content: str  # 截断的原始行（前200字符）

@dataclass(slots=True)
class ParseResult:
    messages: list[BaseMessage]
    warnings: list[ParseWarning]
    line_count: int

@dataclass(slots=True)
class IncrementalResult(ParseResult):
    is_full_reparse: bool
    new_messages: list[BaseMessage]  # 仅本次新增的消息

@dataclass(slots=True)
class SubagentMeta:
    agent_type: str
    description: str

@dataclass(slots=True)
class SubagentSession:
    session_id: str
    file_path: Path
    messages: list[BaseMessage]
    tree: MessageTree
    meta: SubagentMeta | None
```

## 5. 外部接口

[Not applicable — no external interfaces. SRS 无 IFR-xxx。]

## 6. 任务分解与依赖链

### 6.1 任务分解

| Priority | Feature | Mapped FRs | Dependencies | Rationale |
|---|---|---|---|---|
| P0 | JSONL 解析与消息类型建模 | FR-001, FR-002a, FR-002b, FR-004, FR-009, FR-010 | None | 所有其他特性的基础：模型定义 + 解析管线 + 容错 |
| P1 | 消息树构建 | FR-003 | #P0 | 需要 BaseMessage 的 uuid/parent_uuid 字段 |
| P1 | 增量追加解析 | FR-008 | #P0 | 需要 JsonlReader 的 offset 读取能力 |
| P2 | 子 Agent 递归解析 | FR-006 | #P0, #P1 | 需要 parse() 和 MessageTree |

### 6.2 依赖链

```mermaid
graph LR
    P0["P0: 解析+类型建模<br/>(FR-001,002a,002b,004,009,010)"]
    P1a["P1: 消息树<br/>(FR-003)"]
    P1b["P1: 增量解析<br/>(FR-008)"]
    P2["P2: 子Agent<br/>(FR-006)"]

    P0 --> P1a
    P0 --> P1b
    P1a --> P2
```
