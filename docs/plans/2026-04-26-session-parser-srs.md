Date: 2026-04-26
Status: Approved
Standard: ISO/IEC/IEEE 29148
Template: /home/finch/.claude/plugins/cache/longtaskforagent/long-task/1.0.0/docs/templates/srs-template.md

# CC-Analytics Session Parser — 软件需求规约（Software Requirements Specification）

**日期（Date）**: 2026-04-26
**状态（Status）**: Approved
**参照标准（Standard）**: 对齐 ISO/IEC/IEEE 29148

## 1. 目的与范围（Purpose & Scope）

本系统是一个 Claude Code 会话解析库，为开发者提供结构化 API 来解析、遍历和监听 Claude Code 对话会话文件（JSONL 格式）。核心目标是让开发者将此库集成到自己的可视化或分析项目中，无需关心底层 JSONL 格式的复杂性。

### 1.1 范围内（In Scope）
- 解析 `.jsonl` 文件为类型化内存对象（FR-001）
- 为所有消息类型建立对应的类（FR-002a, FR-002b）
- 基于 `parentUuid` 构建消息树，支持 sidechain 分支（FR-003）
- 解析 assistant 消息的 content blocks（FR-004）
- 递归解析 subagents/ 子目录（FR-006）
- 文件变更时增量追加解析（FR-008）
- 截断行容错处理（FR-009）
- 支持 100K+ 行流式解析（FR-010）

### 1.2 范围外（Out of Scope）
- UI/可视化功能（EXC-001）
- 会话编辑/回放功能（EXC-002）
- 跨会话对比功能（EXC-003）
- 基于 WebSocket 等的实时流式传输（EXC-004）
- 敏感内容过滤/脱敏（EXC-005）

延期需求记录于 [deferred backlog](2026-04-26-session-parser-deferred.md)：
- FR-005: 可配置消息过滤
- FR-007: 文件变更监听

### 1.3 问题陈述（Problem Statement）

**根因（5-Whys）**:
```
Symptom: 开发者需要在自己的项目中分析 Claude Code 会话数据，但没有可用的解析库
Why 1: Claude Code 会话以 JSONL 格式存储，格式复杂且未公开文档化
Why 2: 会话包含多种消息类型、树形结构和子 Agent 嵌套，手动解析容易出错
Why 3: 缺少一个标准化的、类型安全的解析层来屏蔽格式复杂性
Root Cause: 需要一个专用解析库来抽象 JSONL 格式细节，提供结构化的会话数据访问接口
```

**Jobs-to-be-Done**: When 我在开发一个 Claude Code 会话分析或可视化工具时, I want to 通过编程接口获取结构化的会话数据（消息树、内容块、子 Agent 关系）, so I can 专注于业务逻辑而不必处理底层 JSONL 解析和错误处理。

**痛点图（Pain Map）**:
| Pain Point | Current Workaround | Frequency | Severity | Score |
|---|---|---|---|---|
| 手动解析 JSONL 格式复杂 | 逐行读取 + 自定义 JSON 解析 | 高 | 高 | 9 |
| 消息树构建困难 | 扁平处理，丢失对话结构 | 中 | 高 | 7 |
| 活跃会话增量更新 | 轮询 + 全量重新解析 | 中 | 中 | 6 |
| 子 Agent 关联缺失 | 忽略子目录 | 低 | 中 | 4 |

**对齐校验（Alignment Validation）**: 不适用 — Lite 通道

## 2. 术语与定义（Glossary & Definitions）
| 术语（Term） | 定义（Definition） | 切勿混淆于（Do NOT confuse with） |
|------|-----------|---------------------|
| Session | Claude Code 的一次对话会话，存储为 `.jsonl` 文件，每行一个 JSON 对象 | 与 HTTP Session 无关 |
| JSONL | JSON Lines 格式，每行一个独立 JSON 对象，适合流式逐行处理 | 不是 JSON Array（多行包裹在 `[]` 中） |
| parentUuid | 消息的父消息 UUID 字段，用于构建对话树中的父子关系 | 不是消息的创建者标识 |
| sidechain | 分支对话链，从主链某条消息分叉，用于工具调用结果等场景 | 不是并发线程或异步任务 |
| subagent | 主会话中派生的子 Agent 会话，存储在主会话目录的 `subagents/` 子目录中 | 不是独立的顶层顶层会话 |
| Content Block | assistant 消息中 `content` 数组的单个元素，类型包括 text、thinking、tool_use | 不是整条消息 |
| Message Type | JSONL 行中 `type` 字段的值，标识该行的消息类别（user、assistant 等） | 不是 HTTP Content-Type |
| 孤立节点 | parentUuid 引用不存在的 UUID 时，该消息在树中无法找到父节点 | 不是指数据缺失的消息 |
| 截断行 | JSON 行在写入过程中被截断，导致 JSON 不完整无法解析 | 不是指行长度超限 |
| 增量追加 | 会话文件仅追加新行，不修改已有行的写入模式 | 不是原地更新 |
| 流式解析 | 逐行读取并解析，不在内存中保留完整原始文件内容 | 不是网络流式传输 |

## 3. 干系人与用户画像（Stakeholders & User Personas）
| Persona | Technical Level | Key Needs | Access Level |
|---------|----------------|-----------|--------------|
| Developer | 高 | 将解析库集成到自己的可视化/分析项目中；需要类型安全、可扩展的 API | 完全控制 |

### 3.1 用例视图（Use Case View）

```mermaid
graph LR
    Developer((Developer))
    subgraph System Boundary
        UC1[FR-001: JSONL 会话解析]
        UC2a[FR-002a: 核心消息类型建模]
        UC2b[FR-002b: 辅助消息类型建模]
        UC3[FR-003: 消息树构建]
        UC4[FR-004: 内容块解析]
        UC6[FR-006: 子 Agent 递归解析]
        UC8[FR-008: 增量追加解析]
        UC9[FR-009: 截断行容错]
        UC10[FR-010: 大规模流式解析]
    end
    Developer --> UC1
    Developer --> UC8
    UC1 --> UC2a
    UC1 --> UC2b
    UC1 --> UC9
    UC1 --> UC10
    UC2a --> UC3
    UC2a --> UC4
    UC1 --> UC6
    UC8 --> UC9
```

## 4. 功能需求（Functional Requirements）

### FR-001: JSONL 会话解析
**优先级（Priority）**: Must
**EARS**: The system shall parse a Claude Code session `.jsonl` file, reading each line and deserializing it into a typed in-memory object corresponding to its message type.
**可视化输出（Visual output）**: N/A — backend-only
**验收准则（Acceptance Criteria）**:
- Given a valid `.jsonl` file containing 100 lines of well-formed JSON, when the parser is invoked, then all 100 lines are parsed into 100 typed message objects.
- Given a `.jsonl` file with an empty line between valid JSON lines, when parsed, then the empty line is skipped and parsing continues without error.
- Given a `.jsonl` line with valid JSON but missing `type` field, when parsed, then the line is parsed into a generic UnknownMessage and a warning is logged.
- Given a non-existent file path, when the parser is invoked, then a FileNotFoundError is raised.

### FR-002a: 核心消息类型建模
**优先级（Priority）**: Must
**EARS**: The system shall define distinct classes for user, assistant, and system message types, each preserving all JSON fields as typed attributes.
**可视化输出（Visual output）**: N/A — backend-only
**验收准则（Acceptance Criteria）**:
- Given a JSONL line with `"type": "user"`, when parsed, then the result is a UserMessage instance with `message`, `uuid`, `parentUuid`, `timestamp`, `sessionId`, `cwd` fields populated.
- Given a JSONL line with `"type": "assistant"`, when parsed, then the result is an AssistantMessage instance with `message` (containing parsed content blocks), `uuid`, `requestId` fields populated.
- Given a JSONL line with `"type": "system"`, when parsed, then the result is a SystemMessage instance with `subtype`, `level`, `content` fields populated.
- Given a user message line where the `message.content` field is a string (not list), when parsed, then the string is preserved as-is without error.
- Given an assistant message line where the `message.content` array is empty, when parsed, then AssistantMessage has zero content blocks and no error is raised.
- Given a system message line where optional fields (`durationMs`, `messageCount`) are absent, when parsed, then those fields default to None and no error is raised.

### FR-002b: 辅助消息类型建模
**优先级（Priority）**: Must
**EARS**: The system shall define distinct classes for attachment, custom-title, permission-mode, file-history-snapshot, queue-operation, agent-name, and last-prompt message types, plus a generic UnknownMessage for unrecognized types.
**可视化输出（Visual output）**: N/A — backend-only
**Intentionally coarse**: 所有辅助类型共享同一实例化模式（从 JSON 字段映射到类属性）和同一降级模式（未知类型 → UnknownMessage），拆分为独立 FR 会产生无意义的冗余。
**验收准则（Acceptance Criteria）**:
- Given a JSONL line with `"type": "attachment"`, when parsed, then the result is an AttachmentMessage instance with `attachment` field (containing hook metadata) populated.
- Given a JSONL line with `"type": "custom-title"`, when parsed, then the result is a CustomTitleMessage with `customTitle` field populated.
- Given a JSONL line with `"type": "permission-mode"`, when parsed, then the result is a PermissionModeMessage with `permissionMode` field populated.
- Given a JSONL line with `"type": "file-history-snapshot"`, when parsed, then the result is a FileHistorySnapshotMessage with `snapshot` and `isSnapshotUpdate` fields populated.
- Given a JSONL line with `"type": "queue-operation"`, when parsed, then the result is a QueueOperationMessage with `operation` and `content` fields populated.
- Given a JSONL line with `"type": "agent-name"`, when parsed, then the result is an AgentNameMessage with `agentName` field populated.
- Given a JSONL line with `"type": "last-prompt"`, when parsed, then the result is a LastPromptMessage with `lastPrompt` field populated.
- Given a JSONL line with `"type": "some-new-type"` (unrecognized), when parsed, then the result is an UnknownMessage instance and the original type string is preserved in a `raw_type` field.
- Given a JSONL line where a known type has missing optional fields, when parsed, then those fields default to None and no error is raised.

### FR-003: 消息树构建
**优先级（Priority）**: Must
**EARS**: When all messages of a session have been parsed, the system shall construct a tree structure linking each message to its parent via `parentUuid`, supporting sidechain branches.
**Intentionally coarse**: 所有 AC 是同一"构建消息树"行为在不同拓扑条件下的变体。
**可视化输出（Visual output）**: N/A — backend-only
**验收准则（Acceptance Criteria）**:
- Given messages A (no parentUuid), B (parentUuid=A), C (parentUuid=B), when the tree is constructed, then traversing from A yields A → B → C.
- Given messages B and C both with parentUuid=A (branch point), when the tree is constructed, then A has two children [B, C] representing a sidechain branch.
- Given a message whose parentUuid references a non-existent UUID, when the tree is constructed, then the message is an orphan node and a warning is logged.
- Given an empty session (zero messages), when tree construction is attempted, then an empty tree is returned without error.
- Given a session with one root message (no parentUuid), when the tree is constructed, then the tree contains a single root node with no children.

### FR-004: 内容块解析
**优先级（Priority）**: Must
**EARS**: When an assistant message is parsed, the system shall parse each content block within its `content` array into a typed object: text, thinking, tool_use, or tool_result.
**可视化输出（Visual output）**: N/A — backend-only
**验收准则（Acceptance Criteria）**:
- Given an assistant message with `"type": "text"` content block, when parsed, then the block is a TextContentBlock with `text` field populated.
- Given an assistant message with `"type": "thinking"` content block, when parsed, then the block is a ThinkingContentBlock with `thinking` field populated.
- Given an assistant message with `"type": "tool_use"` content block, when parsed, then the block is a ToolUseContentBlock with `id`, `name`, and `input` fields populated.
- Given a user message with `"type": "tool_result"` content block (tool results are in user messages per Claude API convention), when parsed, then the block is a ToolResultContentBlock with `tool_use_id` and `content` fields populated, and `is_error` field preserved.
- Given an assistant message with an empty `content` array, when parsed, then the message has zero content blocks and no error is raised.
- Given an assistant message with an unrecognized content block type, when parsed, then the block is preserved as a GenericContentBlock and a warning is logged.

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

### FR-008: 增量追加解析
**优先级（Priority）**: Must
**EARS**: When a session file change is detected, the system shall parse only the newly appended lines, preserving previously parsed messages in their existing state.
**可视化输出（Visual output）**: N/A — backend-only
**验收准则（Acceptance Criteria）**:
- Given a previously parsed file with 100 lines and a new append of 5 lines, when incremental parsing is triggered, then only the 5 new lines are parsed and the total message count is 105.
- Given a previously parsed file where no new lines have been added, when incremental parsing is triggered, then zero new messages are produced and no error occurs.
- Given a file that was modified but not appended (intermediate bytes changed), when incremental parsing is triggered, then the system detects the anomaly (file size decreased or line count mismatch), logs a warning, and triggers a full re-parse.

### FR-009: 截断行容错
**优先级（Priority）**: Must
**EARS**: If the parser encounters an incomplete or truncated JSON line, the system shall skip that line, log a warning containing the line number and error description, and continue parsing subsequent lines.
**可视化输出（Visual output）**: N/A — backend-only
**验收准则（Acceptance Criteria）**:
- Given a `.jsonl` file where line 50 contains truncated JSON (e.g., `{"type":"user","uuid":"abc`), when parsing, then line 50 is skipped, a warning is logged with line number 50, and lines 51+ are parsed normally.
- Given a `.jsonl` file where the last line is incomplete (common in active sessions), when parsing, then the last line is skipped, a warning is logged, and all preceding lines are parsed successfully.
- Given a `.jsonl` file where every line is malformed, when parsing, then zero messages are produced, a warning is logged for each line, and no exception propagates to the caller.

### FR-010: 大规模流式解析
**优先级（Priority）**: Must
**EARS**: While parsing a session file with 100,000 or more lines, the system shall process lines in a streaming fashion (line-by-line), keeping peak memory usage ≤ 1 GB.
**可视化输出（Visual output）**: N/A — backend-only
**验收准则（Acceptance Criteria）**:
- Given a `.jsonl` file with 100,000 lines, when parsed, then all 100,000 messages are successfully parsed.
- Given a `.jsonl` file with 100,000 lines, when parsed, then peak memory usage ≤ 1 GB as measured by memory profiler — the parser shall not load the entire file into memory as a single string.
- Given a parsing session that is interrupted (e.g., process killed), when previously parsed messages are already in memory, then those parsed objects remain valid and accessible with no data corruption.

### 4.1 流程图（Process Flows）

#### Flow: 会话解析主流程

```mermaid
flowchart TD
    S([Start: 传入 .jsonl 文件路径])
    D1{文件是否存在?}
    E1[/Error: FileNotFoundError/]
    R1[打开文件, 逐行流式读取]
    D2{是否还有下一行?}
    R2[读取一行]
    D3{行是否为空?}
    D4{JSON 是否完整且有效?}
    W1[记录警告: 行号 + 截断描述]
    D5{type 字段已知?}
    R3[解析为对应类型的消息对象]
    R4[解析为 UnknownMessage, 记录警告]
    R5[将消息加入解析结果集合]
    D6{会话目录是否有 subagents/?}
    R6[递归解析子 Agent 会话]
    R7[构建 parentUuid 消息树]
    E2([End: 返回解析结果 + 消息树])

    S --> D1
    D1 -- NO --> E1
    D1 -- YES --> R1
    R1 --> D2
    D2 -- NO --> D6
    D2 -- YES --> R2
    R2 --> D3
    D3 -- YES --> D2
    D3 -- NO --> D4
    D4 -- NO --> W1
    W1 --> D2
    D4 -- YES --> D5
    D5 -- YES --> R3
    D5 -- NO --> R4
    R3 --> R5
    R4 --> R5
    R5 --> D2
    D6 -- YES --> R6
    D6 -- NO --> R7
    R6 --> R7
    R7 --> E2
```

#### Flow: 增量追加解析

```mermaid
flowchart TD
    S([Start: 触发增量解析])
    R1[记录当前文件大小和已解析行数]
    E1[文件变更事件]
    D1{新文件大小 > 旧文件大小?}
    D2{行数是否增加?}
    A1[读取新增行, 逐行解析]
    W1[记录警告: 疑似非追加变更]
    A2[触发全量重新解析]
    D3{新增行解析是否有截断?}
    A3[按 FR-009 跳过截断行]
    A4[将新消息追加到已有结果集]
    A5[更新消息树]
    D4{解析成功?}
    E2([End: 返回新增消息列表])

    S --> R1
    R1 --> E1
    E1 --> D1
    D1 -- YES --> D2
    D1 -- NO --> W1
    D2 -- YES --> A1
    D2 -- NO --> W1
    W1 --> A2
    A1 --> D3
    D3 -- YES --> A3
    D3 -- NO --> A4
    A3 --> A4
    A4 --> A5
    A5 --> D4
    D4 -- YES --> E2
    D4 -- NO --> E2
```

## 5. 非功能需求（Non-Functional Requirements）
| ID | Category (ISO 25010) | Requirement | Measurable Criterion | Measurement Method |
|----|---------------------|-------------|---------------------|--------------------|
| NFR-001 | Performance efficiency | 解析 100K+ 行会话文件的峰值内存 | 解析 100K 行 JSONL 文件时峰值内存 ≤ 1 GB；禁止将整个文件加载到内存作为单个字符串 | 使用 memory_profiler 或 tracemalloc 对 100K 行基准测试文件进行测量 |
| NFR-002 | Reliability | 截断行容错能力 | 有效行解析完成率 ≥ 99.9%（有效行指完整 JSON 行） | 注入截断行到测试文件，统计成功解析行数 / 总有效行数 |
| NFR-003 | Maintainability | 类型注解和文档完整性 | 所有 public 函数、类、方法均有完整类型注解和 docstring；静态类型检查（mypy/pyright）零错误 | CI 中运行 mypy --strict + 自定义 docstring 覆盖率检查脚本 |

## 6. 接口需求（Interface Requirements）

[Not applicable] — 本库为纯后端解析层，不暴露网络、IPC 或外部系统接口。所有交互通过编程 API（import + 函数/类调用）完成。

## 7. 约束（Constraints）
| ID | Constraint | Rationale |
|----|-----------|-----------|
| CON-001 | 输入数据必须为 Claude Code 会话 JSONL 格式 | 解析器针对此特定格式设计，不保证对其他 JSONL 格式的兼容性 |
| CON-002 | 会话文件可能正在被追加写入（活跃会话），解析器不得对其加锁 | Claude Code 持续写入会话文件，加锁会导致写入失败 |
| CON-003 | 无技术栈约束 — 实现语言和框架由开发者选择 | 确保库的最大可移植性和集成灵活性 |

## 8. 假设与依赖（Assumptions & Dependencies）
| ID | Assumption | Impact if Invalid |
|----|-----------|------------------|
| ASM-001 | 会话 JSONL 文件每行为合法 JSON 或正在写入中的截断 JSON（最后一行） | 若行格式完全不符合 JSON 规范，解析器将跳过所有行并产生大量警告 |
| ASM-002 | 每条消息的 `uuid` 字段全局唯一，`parentUuid` 准确指向已存在的消息 | 若 UUID 重复或 parentUuid 指向不存在的消息，消息树将包含孤立节点 |
| ASM-003 | 子 Agent 会话文件位于主会话目录的 `subagents/` 子目录中，文件名格式与主会话一致 | 若子目录结构变化，子 Agent 递归解析将无法找到子会话文件 |
| ASM-004 | 运行环境支持文件系统变更通知机制（watchdog/inotify 或等效） | 若运行环境不支持文件监听，延期需求 FR-007 将不可用 |

## 9. 验收准则汇总（Acceptance Criteria Summary）

| Requirement ID | AC Count | Key Pass/Fail Criteria |
|---------------|----------|----------------------|
| FR-001 | 4 | 全部有效行解析；空行跳过；缺 type 降级；文件不存在报错 |
| FR-002a | 6 | 3 种核心类型实例化；string content 处理；空 content 处理；缺失可选字段处理 |
| FR-002b | 9 | 7 种辅助类型实例化；未知类型降级；缺失可选字段处理 |
| FR-003 | 5 | 线性链；分支点；孤立节点；空会话；单节点 |
| FR-004 | 6 | 4 种内容块类型；空内容；未知类型 |
| FR-006 | 5 | 子目录检测与解析；无子目录正常；损坏跳过；嵌套递归；meta 文件关联 |
| FR-008 | 3 | 仅新增行；无新增不报错；非追加检测 + 全量重解析 |
| FR-009 | 3 | 中间截断跳过+警告；末尾不完整；全部损坏 |
| FR-010 | 3 | 100K 行成功解析；峰值内存 ≤ 1 GB；中断后已解析对象有效 |

## 10. 可追溯矩阵（Traceability Matrix）
| Requirement ID | Source (stakeholder need) | Pain Point Addressed | Verification Method |
|---------------|-------------------------|---------------------|--------------------|
| FR-001 | 用户叙述: 解析 .jsonl 文件 | 手动解析 JSONL 格式复杂 (Score 9) | 单元测试 |
| FR-002a | 用户叙述: 消息类型建模 | 手动解析 JSONL 格式复杂 (Score 9) | 单元测试（每种类型） |
| FR-002b | 用户叙述: 消息类型建模 | 手动解析 JSONL 格式复杂 (Score 9) | 单元测试（每种类型） |
| FR-003 | 用户叙述: 消息树构建 | 消息树构建困难 (Score 7) | 单元测试 + 属性测试 |
| FR-004 | 用户叙述: 内容块解析 | 手动解析 JSONL 格式复杂 (Score 9) | 单元测试（每种内容块） |
| FR-006 | 用户叙述: 子 Agent 递归解析 | 子 Agent 关联缺失 (Score 4) | 单元测试 + 集成测试 |
| FR-008 | 用户叙述: 增量追加解析 | 活跃会话增量更新 (Score 6) | 单元测试 + 性能测试 |
| FR-009 | 用户叙述: 截断行容错 | 手动解析 JSONL 格式复杂 (Score 9) | 单元测试（注入错误） |
| FR-010 | 用户叙述: 大规模流式解析 | 活跃会话增量更新 (Score 6) | 性能测试 + memory profiler |
| NFR-001 | 用户叙述: 100K+ 行支持 | 活跃会话增量更新 (Score 6) | memory_profiler 基准测试 |
| NFR-002 | 用户叙述: 容错需求 | 手动解析 JSONL 格式复杂 (Score 9) | 故障注入测试 |
| NFR-003 | 用户叙述: 可维护性 | — | mypy --strict + docstring 检查 |

## 11. 遗留问题（Open Questions）
1. **JSONL 格式规范稳定性**: Claude Code 的 JSONL 格式是否有公开文档？如果格式在未来版本中变化，解析器如何适应？（建议：实现时考虑 schema 版本检测机制）
2. **子 Agent 关联方式**: 子 Agent 会话与主会话之间的关联除了目录结构外，是否还有通过消息内容（如 tool_use 中的引用）建立的关联？如果是，FR-006 的关联逻辑需要扩展。
