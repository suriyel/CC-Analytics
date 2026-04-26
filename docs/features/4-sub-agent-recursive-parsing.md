# Feature Detailed Design：Sub-agent recursive parsing（Feature #4）

**Date**: 2026-04-26
**Feature**: #4 — Sub-agent recursive parsing
**Priority**: medium
**Dependencies**: Feature #1 (passing), Feature #2 (passing) — both satisfied
**Design Reference**: docs/plans/2026-04-26-session-parser-design.md § 2.4
**SRS Reference**: FR-006

## Context

本特性检测主会话目录下的 `subagents/` 子目录，递归解析每个子 Agent 的 JSONL 会话文件，读取关联的 `.meta.json` 元数据，将子会话与主会话关联。它是完整会话解析的关键补充——Claude Code 的子 Agent 会话存储在主会话目录的 `subagents/` 下，格式与主会话一致，且支持嵌套（子 Agent 自身也可拥有 `subagents/`）。

## Design Alignment

完整摘自设计文档 §2.4：

### 2.4.1 概览
检测主会话目录下的 `subagents/` 子目录，递归解析每个子 Agent 会话，关联 meta 信息。满足 FR-006。

### 2.4.2 关键类型
- `SubagentResolver` — 含 `resolve(session_dir: Path) -> list[SubagentSession]` 方法
- `SubagentSession` — dataclass，含 `session_id: str`, `messages: list[BaseMessage]`, `tree: MessageTree`, `meta: SubagentMeta | None`
- `SubagentMeta` — dataclass，含 `agent_type: str`, `description: str`

### 2.4.3 集成面

**Provides**:

| Consumer Feature(s) | Contract ID | Method | Response Schema |
|---|---|---|---|
| External Caller | IAPI-006 | `SessionParser` 的 `subagents` 属性 | `list[SubagentSession]` |

**Requires**:

| Provider Feature | Contract ID | Method | Request Schema |
|---|---|---|---|
| #2.1 Parse+Model | IAPI-001 | `SessionParser.parse(path)` | `.jsonl` 文件路径 |

- **Key types**: SubagentResolver（新增），SubagentSession（新增 dataclass），SubagentMeta（新增 dataclass）
- **Provides / Requires**: Provides IAPI-006（`SessionParser.subagents` 属性），Requires IAPI-001（`SessionParser.parse(path)`）和 IAPI-005（`MessageTree.build(messages)`）
- **Deviations**: 无

**UML 嵌入**：

```mermaid
classDiagram
    class SubagentResolver {
        +resolve(session_dir: Path): list~SubagentSession~
        -_parse_subagent(jsonl_path: Path): SubagentSession
        -_load_meta(jsonl_path: Path): SubagentMeta or None
        -_discover_subagents(session_dir: Path): list~Path~
    }
    class SessionParser {
        +parse(path): ParseResult
        +subagents: list~SubagentSession~
    }
    class MessageTree {
        +build(messages: list~BaseMessage~): MessageTree
    }
    class SubagentSession {
        +session_id: str
        +file_path: Path
        +messages: list~BaseMessage~
        +tree: MessageTree
        +meta: SubagentMeta or None
    }
    class SubagentMeta {
        +agent_type: str
        +description: str
    }
    SubagentResolver ..> SessionParser : uses parse()
    SubagentResolver ..> MessageTree : uses build()
    SubagentResolver ..> SubagentSession : creates
    SubagentResolver ..> SubagentMeta : creates
    SessionParser ..> SubagentResolver : owns
    classDef NEW fill:#cfc,stroke:#080
    classDef MODIFIED fill:#ffc,stroke:#880
    classDef EXISTING fill:#eee,stroke:#888
    class SubagentResolver:::NEW
    class SubagentSession:::NEW
    class SubagentMeta:::NEW
    class SessionParser:::MODIFIED
    class MessageTree:::EXISTING
```

```mermaid
sequenceDiagram
    participant Caller
    participant SessionParser
    participant SubagentResolver
    participant FileSystem
    participant SessionParser_inner as SessionParser.parse()
    participant MessageTree

    Caller->>SessionParser: session_dir parsed, access .subagents
    SessionParser->>SubagentResolver: resolve(session_dir)
    SubagentResolver->>FileSystem: session_dir / "subagents" exists?
    FileSystem-->>SubagentResolver: yes/no
    alt subagents/ exists
        SubagentResolver->>FileSystem: list *.jsonl files
        FileSystem-->>SubagentResolver: [file1.jsonl, file2.jsonl, ...]
        loop for each .jsonl file
            SubagentResolver->>FileSystem: check .meta.json alongside
            FileSystem-->>SubagentResolver: meta content or None
            SubagentResolver->>SessionParser_inner: parse(jsonl_path)
            SessionParser_inner-->>SubagentResolver: ParseResult
            SubagentResolver->>MessageTree: build(messages)
            MessageTree-->>SubagentResolver: tree
            SubagentResolver->>FileSystem: jsonl_dir / "subagents" exists?
            alt nested subagents/ exists
                SubagentResolver->>SubagentResolver: resolve(nested_dir) [recursive]
            end
            SubagentResolver-->>SubagentResolver: SubagentSession
        end
    end
    SubagentResolver-->>SessionParser: list[SubagentSession]
    SessionParser-->>Caller: .subagents property
```

## SRS Requirement

完整摘自 SRS FR-006：

### FR-006: 子 Agent 递归解析
**优先级（Priority）**: Must
**EARS**: When a session directory contains a `subagents/` subdirectory, the system shall parse each sub-agent session file and associate it with the parent session.
**可视化输出（Visual output）**: N/A — backend-only
**验收准则（Acceptance Criteria）**:
- Given a session directory with `subagents/` containing 2 valid `.jsonl` files, when parsed, then 2 sub-agent sessions are parsed and linked to the main session.
- Given a session directory with no `subagents/` folder, when parsed, then no sub-agent parsing occurs and no error is raised.
- Given a `subagents/` folder containing a corrupted file, when parsed, then the corrupted file is skipped with a warning and other sub-agent files are parsed normally.
- Given a sub-agent session that itself contains a `subagents/` subdirectory (nested), when parsed, then the nested sub-agents are also recursively parsed.
- Given a `subagents/` folder containing `.meta.json` files alongside `.jsonl` files, when parsed, then the meta files are read and their `agentType` and `description` fields are associated with the corresponding sub-agent session.

## Interface Contract

| Method | Signature | Preconditions | Postconditions | Raises |
|--------|-----------|---------------|----------------|--------|
| `SubagentResolver.resolve` | `resolve(session_dir: Path) -> list[SubagentSession]` | `session_dir` 是一个存在的目录路径 | 返回所有发现的子 Agent 会话列表；无 `subagents/` 时返回空列表；损坏的子会话文件被跳过并记录警告；嵌套 `subagents/` 被递归解析 | 无（损坏子会话跳过+警告，不抛异常） |
| `SubagentResolver._discover_subagents` | `_discover_subagents(session_dir: Path) -> list[Path]` | `session_dir` 是一个存在的目录 | 返回 `subagents/` 下所有 `.jsonl` 文件的路径列表，按文件名排序；`subagents/` 不存在时返回空列表 | 无 |
| `SubagentResolver._parse_subagent` | `_parse_subagent(jsonl_path: Path) -> SubagentSession` | `jsonl_path` 指向一个有效的 `.jsonl` 文件 | 返回包含 messages、tree、meta 的 SubagentSession；session_id 从文件名派生（去掉 `.jsonl` 后缀） | 损坏文件时捕获异常并 re-raise 为 `SubagentParseError`（内部使用；`resolve` 捕获并跳过） |
| `SubagentResolver._load_meta` | `_load_meta(jsonl_path: Path) -> SubagentMeta | None` | `jsonl_path` 是子 Agent 的 `.jsonl` 路径 | 若同名 `.meta.json` 存在且有效，返回 SubagentMeta；否则返回 None；meta 解析失败时返回 None 并记录警告 | 无（meta 解析失败返回 None） |
| `SessionParser.subagents` | `subagents` 属性（property）: `list[SubagentSession]` | `parse()` 已被调用且 `session_dir` 已设置；或首次访问时触发懒加载 | 返回通过 `SubagentResolver.resolve(session_dir)` 获取的子 Agent 会话列表 | 若未调用 `parse()` 且 `session_dir` 未设置，返回空列表 |

**Design rationale**:
- `_parse_subagent` 和 `_load_meta` 为内部方法，但含非平凡逻辑（meta JSON 解析、文件关联），因此列入 Interface Contract
- `resolve` 不抛异常的设计与系统设计 §4 IAPI-006 一致："损坏子会话跳过+警告"
- `SubagentResolver` 持有 `SessionParser` 实例引用以复用 `parse()` 和 `MessageTree.build()`，避免代码重复
- `session_id` 从文件名派生（去掉 `.jsonl` 后缀），因为子 Agent 会话文件名本身即唯一标识符
- **跨特性契约对齐**：本特性为 IAPI-006 Provider（`SessionParser.subagents` 属性返回 `list[SubagentSession]`），同时为 IAPI-001 Consumer（调用 `SessionParser.parse(path)`）和 IAPI-005 Consumer（调用 `MessageTree.build(messages)`）

## Visual Rendering Contract（仅 ui: true）

> N/A — 后端专用特性，无视觉输出。本特性 `ui: false`。

## Implementation Summary

本特性新增 `src/session_parser/subagent.py` 模块，包含 `SubagentResolver`、`SubagentSession`、`SubagentMeta` 和 `SubagentParseError` 四个核心类型。`SubagentResolver` 是主要入口类，它持有 `SessionParser` 实例引用以复用已有的 JSONL 解析能力和消息树构建能力。调用链为：外部调用方访问 `SessionParser.subagents` 属性 → `SubagentResolver.resolve(session_dir)` → 遍历 `subagents/` 目录下的 `.jsonl` 文件 → 对每个文件调用 `_parse_subagent(jsonl_path)` → 内部委托给 `SessionParser.parse()` 获取 messages → 委托给 `MessageTree.build()` 构建 tree → 调用 `_load_meta()` 尝试加载同名 `.meta.json` → 组装 `SubagentSession`。对于嵌套子 Agent（子 Agent 的 `.jsonl` 所在目录下有 `subagents/`），`_parse_subagent` 在构建完当前 `SubagentSession` 后检查嵌套目录并递归调用 `resolve()`，将嵌套结果附加到当前会话（以 flat 列表返回，嵌套关系通过目录层级隐含表达）。

关键设计决策包括：(1) `SubagentSession` 不持有嵌套子会话列表引用，而是将所有层级以 flat 列表返回——这简化了消费者代码，且主 Agent 可通过 `file_path` 的父目录层级推断父子关系；(2) `.meta.json` 与 `.jsonl` 的关联通过同名匹配（去掉 `.jsonl` 后缀加 `.meta.json`），这是 Claude Code 的约定命名模式（ASM-003）；(3) 损坏文件处理策略为跳过并记录 `logging.warning`，与 `incremental.py` 中已有的 `logger.warning` 模式一致，不引入新的错误处理框架。`SessionParser` 将被修改以增加 `subagents` property 和 `session_dir` 状态跟踪（在 `parse()` 调用时记录 `session_dir`，如果 `path` 参数的父目录含 `subagents/` 则设置 `session_dir` 为父目录）。

与 §4 Internal API Contract 集成方面：本特性作为 IAPI-006 Provider，在 `SessionParser` 上新增 `subagents` property，返回 `list[SubagentSession]`。`SubagentSession` 和 `SubagentMeta` 的字段定义严格遵循 §4 Schema 定义（`SubagentMeta` 含 `agent_type: str` 和 `description: str`；`SubagentSession` 含 `session_id: str`, `file_path: Path`, `messages: list[BaseMessage]`, `tree: MessageTree`, `meta: SubagentMeta | None`）。作为 IAPI-001 Consumer，直接复用 `SessionParser.parse(path)` 返回的 `ParseResult.messages`。作为 IAPI-005 Consumer，直接复用 `MessageTree.build(messages)` 返回的 `MessageTree`。

### Boundary Conditions

| Parameter | Min | Max | Empty/Null | At boundary |
|-----------|-----|-----|------------|-------------|
| `session_dir` | N/A（Path 类型） | N/A | 不存在的目录 → 返回空列表，无异常 | 目录存在但 `subagents/` 内无 `.jsonl` 文件 → 返回空列表 |
| `subagents/` 中 `.jsonl` 文件数 | 0 | 无硬上限（受文件系统限制） | 0 个文件 → 返回空列表 | 大量子会话文件，每个均需 parse + tree build |
| `.meta.json` 中 `agentType` 字段 | 空字符串 | 无上限 | 缺失字段 → SubagentMeta.agent_type 为空字符串 | 畸形 JSON → 返回 None + 警告 |
| 嵌套深度 | 0 | 受递归栈限制（实践中 ≤10） | 0 层（无嵌套） | 深层嵌套，每层都需要完整的 parse + tree + meta |
| 单个 `.jsonl` 文件行数 | 0（空文件） | 无硬上限 | 空文件 → messages 为空列表，tree 为空树 | 大文件（100K+ 行），依赖 Feature #5 内存效率 |

### Existing Code Reuse

| Existing Symbol | Location (file:line) | Reused Because |
|-----------------|---------------------|----------------|
| `SessionParser.parse` | `src/session_parser/parser.py:L32` | 已有完整的 JSONL 解析能力（含容错），直接复用以解析子 Agent 的 `.jsonl` 文件 |
| `MessageTree.build` | `src/session_parser/tree.py:L67` | 已有完整的消息树构建能力，直接复用以为每个子 Agent 会话构建树 |
| `ParseResult` / `ParseWarning` | `src/session_parser/models.py:L438` / `L429` | 解析结果和警告的现有类型定义，`SubagentResolver` 使用 `ParseResult.messages` 和 `ParseResult.warnings` |
| `logging.warning` 模式 | `src/session_parser/incremental.py:L93` | 已有的日志模式（`logger = logging.getLogger(__name__)`），子会话解析失败时使用相同模式记录警告 |

## Test Inventory

| ID | Category | Traces To | Input / Setup | Expected | Kills Which Bug? |
|----|----------|-----------|---------------|----------|-----------------|
| A | FUNC/happy | FR-006 AC-1, §Interface Contract `resolve` | `subagents/` 含 2 个有效 `.jsonl`（各 10 行有效消息） | `resolve()` 返回 2 个 `SubagentSession`，每个含 messages、tree、meta=None | `resolve` 返回空列表或未遍历所有 `.jsonl` 文件 |
| B | FUNC/happy | FR-006 AC-5, §Interface Contract `_load_meta` | `subagents/` 含 1 个 `.jsonl` + 同名 `.meta.json`（`{"agentType": "coder", "description": "code helper"}`） | 返回 1 个 `SubagentSession`，`.meta.agent_type == "coder"`，`.meta.description == "code helper"` | meta 加载被跳过或字段映射错误 |
| C | FUNC/happy | FR-006 AC-4, §Interface Contract `resolve` 递归 | `subagents/agent1/` 下含 `session.jsonl` + `subagents/agent1/subagents/nested1/` 下含 `session.jsonl` | 返回 2 个 `SubagentSession`（agent1 + nested1），两个均被完整解析 | 递归未被触发或嵌套目录路径计算错误 |
| D | BNDRY/empty | FR-006 AC-2, §Interface Contract `resolve` | `session_dir` 无 `subagents/` 子目录 | 返回空列表 `[]`，无异常，无警告 | `resolve` 在目录不存在时抛异常或返回 None |
| E | BNDRY/empty-dir | §Boundary Conditions `subagents/` 中文件数 | `subagents/` 目录存在但为空（无 `.jsonl` 文件） | 返回空列表 `[]`，无异常 | 空目录未正确处理 |
| F | BNDRY/empty-dir | §Boundary Conditions `subagents/` 中非 jsonl 文件 | `subagents/` 含 `.txt`、`.log` 等非 `.jsonl` 文件 | 返回空列表，非 `.jsonl` 文件被忽略 | `_discover_subagents` 未过滤文件扩展名 |
| G | FUNC/error | FR-006 AC-3, §Interface Contract `resolve` | `subagents/` 含 1 个损坏 `.jsonl`（纯乱码非 JSON） + 1 个有效 `.jsonl` | 返回 1 个有效 `SubagentSession`，损坏文件被跳过，logging.warning 被记录 | 损坏文件导致整个解析中断（异常未捕获） |
| H | FUNC/error | FR-006 AC-3, §Interface Contract `_parse_subagent` Raises | `subagents/` 含 1 个损坏 `.jsonl`（空文件但非零字节） | 损坏文件跳过 + 警告日志包含文件名信息 | 警告日志中缺少文件名，无法定位问题文件 |
| I | BNDRY/meta-missing | §Interface Contract `_load_meta` | `.jsonl` 文件无对应 `.meta.json` | `SubagentSession.meta is None` | meta 缺失时误报异常或返回错误默认值 |
| J | BNDRY/meta-corrupt | §Interface Contract `_load_meta` | `.meta.json` 存在但内容为无效 JSON（`{broken`） | `SubagentSession.meta is None` + logging.warning 记录 meta 解析失败 | 损坏 meta 导致整个子会话解析失败 |
| K | BNDRY/meta-partial | §Boundary Conditions `.meta.json` 字段 | `.meta.json` 缺少 `agentType` 字段（仅含 `description`） | `SubagentMeta.agent_type == ""`（空字符串默认），`description` 正常解析 | 缺失字段导致 meta 加载整体失败 |
| L | BNDRY/edge | §Boundary Conditions 单个 `.jsonl` 行数 | `subagents/` 含 1 个空 `.jsonl` 文件（0 字节） | 返回 1 个 `SubagentSession`，`.messages == []`，`.tree.roots == []` | 空文件被当作损坏文件跳过 |
| M | FUNC/happy | §Interface Contract `SessionParser.subagents` | 通过 `SessionParser` 解析含 `subagents/` 的会话目录中的 `.jsonl`，访问 `.subagents` property | `subagents` 返回 `list[SubagentSession]`，非空 | `SessionParser.subagents` 未正确委托给 `SubagentResolver` |
| N | FUNC/error | §Interface Contract `_parse_subagent` Raises | `subagents/` 含 1 个 `.jsonl`，解析过程中 `SessionParser.parse()` 抛出意外异常 | 异常被捕获，文件被跳过 + 警告，`resolve` 继续处理其他文件 | 意外异常未被捕获导致 `resolve` 整体失败 |
| O | BNDRY/session-id | §Interface Contract `session_id` 派生 | 文件名为 `my-agent-session.jsonl` | `SubagentSession.session_id == "my-agent-session"` | `session_id` 包含扩展名或路径分隔符 |
| P | INTG/integration | §Design Alignment seq msg#3→5, IAPI-001+005 | 完整集成：含 `subagents/` 的会话目录，子 Agent `.jsonl` 含 50 行混合消息类型 | `SubagentSession.messages` 正确包含所有消息类型；`SubagentSession.tree` 正确反映父子关系 | `parse()` 和 `MessageTree.build()` 集成断裂 |
| Q | BNDRY/multi-meta | §Interface Contract `_load_meta` | `subagents/` 含 3 个 `.jsonl` + 3 个对应 `.meta.json`（内容各不同） | 3 个 `SubagentSession` 的 `.meta` 各自正确关联，无交叉 | meta 文件与 jsonl 文件匹配逻辑错误 |

> 负向测试统计：FUNC/error 3 行 + BNDRY/* 10 行 = 13 行负向，总计 17 行，占比 76.5%（>= 40%）

## Verification Checklist
- [x] 所有 SRS 验收准则（FR-006 AC-1 到 AC-5）已追溯到 Interface Contract 的 postconditions
- [x] 所有 SRS 验收准则（FR-006 AC-1 到 AC-5）已追溯到 Test Inventory 行（A, B, C, D, G）
- [x] Boundary Conditions 表覆盖所有非平凡参数（session_dir、文件数、meta 字段、嵌套深度、行数）
- [x] Interface Contract Raises 列覆盖所有预期错误条件（损坏文件、损坏 meta、意外异常）
- [x] Test Inventory 负向占比 >= 40%（13/17 = 76.5%）
- [x] ui:true 特性的 Visual Rendering Contract 完整 — N/A，本特性 ui: false
- [x] 每个 Visual Rendering Contract 元素至少对应 1 行 UI/render Test Inventory — N/A，ui: false
- [x] Existing Code Reuse 章节已填充（4 个复用符号：SessionParser.parse, MessageTree.build, ParseResult/ParseWarning, logging 模式）
- [x] UML 图（classDiagram + sequenceDiagram）节点 / 参与者 / 消息均使用真实标识符，无 A/B/C 代称
- [x] 非类图不含色彩 / 图标 / rect / 皮肤等装饰元素
- [x] 每个图元素在 Test Inventory "Traces To" 列被至少一行引用（classDiagram 通过 P 覆盖；sequenceDiagram msg#3→5 通过 P 覆盖）
- [x] 每个被跳过的章节都写明 "N/A — [reason]"（Visual Rendering Contract: "N/A — 后端专用特性"）

## Clarification Addendum

> 无需澄清 — 全部规格明确。

| # | Category | Original Ambiguity | Resolution | Authority |
|---|----------|--------------------|------------|-----------|
| — | — | — | — | — |
