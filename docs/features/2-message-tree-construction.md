# Feature Detailed Design：Message Tree Construction（Feature #2）

**Date**: 2026-04-26
**Feature**: #2 — Message tree construction
**Priority**: high
**Dependencies**: #1 (JSONL parsing and message type modeling) — requires `BaseMessage` with `uuid` and `parent_uuid` fields
**Design Reference**: docs/plans/2026-04-26-session-parser-design.md § 2.2
**SRS Reference**: FR-003

## Context

本特性将已解析的 `BaseMessage` 列表构建为消息树结构，通过 `parentUuid` 字段建立消息间的父子关系。消息树是后续特性（子 Agent 递归解析 #4、外部调用者遍历对话拓扑）的基础数据结构。支持线性链、分支点（sidechain）、孤立节点检测和重复 UUID 处理。

## Design Alignment

### 系统设计 §2.2 完整内容

#### 概览
基于 `parentUuid` 构建消息树，支持线性链、分支点和孤立节点检测。满足 FR-003。

#### 关键类型
- `MessageTree` — 含 `roots: list[BaseMessage]`, `children: dict[str, list[BaseMessage]]`, `orphans: list[BaseMessage]`, `by_uuid: dict[str, BaseMessage]`
- `MessageTree.build(messages: list[BaseMessage]) -> MessageTree` — 工厂方法

#### 集成面

**Provides**:

| Consumer Feature(s) | Contract ID | Method | Response Schema |
|---|---|---|---|
| #2.4 Subagent | IAPI-005 | `MessageTree.build(messages)` | `MessageTree` |
| External Caller | IAPI-005 | `MessageTree` 属性访问 | `roots`, `children`, `orphans`, `by_uuid` |

**Requires**:

| Provider Feature | Contract ID | Method | Request Schema |
|---|---|---|---|
| #2.1 Parse+Model | IAPI-004 | `BaseMessage` 类型 | 需要 `uuid`, `parent_uuid` 字段 |

- **Key types**: `MessageTree`（新增）— 含 `roots`, `children`, `orphans`, `by_uuid` 四个核心属性
- **Provides**: IAPI-005 — `MessageTree.build(messages)` 返回 `MessageTree` 实例
- **Requires**: IAPI-004 — `BaseMessage` 类型（由 Feature #1 提供），需要 `uuid: str | None` 和 `parent_uuid: str | None` 字段
- **Deviations**: 无

**UML 嵌入**：

本特性仅涉及单一新类 `MessageTree`，与 `BaseMessage` 的关系是数据消费（读 `uuid`/`parent_uuid` 属性），无需协作型 `classDiagram` 或 `sequenceDiagram`（触发信号：单类 + 单工厂方法，不满足 >=2 类协作判据）。

```mermaid
classDiagram
    class MessageTree {
        +roots: list~BaseMessage~
        +children: dict~str, list~BaseMessage~~
        +orphans: list~BaseMessage~
        +by_uuid: dict~str, BaseMessage~
        +build(messages: list~BaseMessage~) MessageTree$
    }
    class BaseMessage {
        +uuid: str | None
        +parent_uuid: str | None
    }
    MessageTree ..> BaseMessage : consumes
    classDef NEW fill:#cfc,stroke:#080
    class MessageTree:::NEW
```

## SRS Requirement

### FR-003: 消息树构建

**优先级（Priority）**: Must
**EARS**: When all messages of a session have been parsed, the system shall construct a tree structure linking each message to its parent via `parentUuid`, supporting sidechain branches.
**Intentionally coarse**: 所有 AC 是同一"构建消息树"行为在不同拓扑条件下的变体。
**可视化输出（Visual output）**: N/A — backend-only

**验收准则（Acceptance Criteria）**:
- AC-1: Given messages A (no parentUuid), B (parentUuid=A), C (parentUuid=B), when the tree is constructed, then traversing from A yields A -> B -> C.
- AC-2: Given messages B and C both with parentUuid=A (branch point), when the tree is constructed, then A has two children [B, C] representing a sidechain branch.
- AC-3: Given a message whose parentUuid references a non-existent UUID, when the tree is constructed, then the message is an orphan node and a warning is logged.
- AC-4: Given an empty session (zero messages), when tree construction is attempted, then an empty tree is returned without error.
- AC-5: Given a session with one root message (no parentUuid), when the tree is constructed, then the tree contains a single root node with no children.
- AC-6 (from verification_steps, ATS FR-003): Given two messages with the same uuid, when the tree is constructed, then the second message overwrites the first and a warning is logged.

## Interface Contract

| Method | Signature | Preconditions | Postconditions | Raises |
|--------|-----------|---------------|----------------|--------|
| `MessageTree.build` | `build(messages: list[BaseMessage]) -> MessageTree` | `messages` 为列表（可为空）；每个元素的 `uuid` 和 `parent_uuid` 已由 Feature #1 解析填充（可能为 `None`） | 返回 `MessageTree`：`roots` 含所有无父节点或父节点不在集合中的消息；`children[msg.uuid]` 含该消息的所有直接子节点；`orphans` 含 `parent_uuid` 非空但引用不存在的 UUID 的消息；`by_uuid` 映射每个唯一 UUID 到对应消息；重复 UUID 时后一条覆盖前一条并记录 warning | 无显式异常 — 所有异常情况（orphan、duplicate）通过 warning 列表报告 |
| `MessageTree.__init__` | `__init__(roots, children, orphans, by_uuid, warnings)` | 参数类型正确 | 持有构建结果的不可变快照 | 无 |

**Design rationale**:
- `build` 设计为工厂方法（`@classmethod`）而非实例方法，因为构建过程是一次性的 — 树一旦构建完成就是只读数据结构
- warning 通过返回值中的 `warnings: list[str]` 报告，而非 logging 模块，以便 TDD 断言和上层调用者聚合
- `children` 使用 `dict[str, list[BaseMessage]]` 而非嵌套节点对象，因为 BaseMessage 已经是完整的数据对象，不需要包装层
- **跨特性契约对齐**：IAPI-005 规定 `MessageTree.build(messages)` 返回 `MessageTree { roots, children, orphans, by_uuid }`，本契约完全对齐

## Visual Rendering Contract（仅 ui: true）

> N/A — backend-only feature, ui is false

## Implementation Summary

本特性在 `src/session_parser/` 下新增 `tree.py` 模块，定义 `MessageTree` dataclass 及其 `build` 类方法。`MessageTree` 使用 `@dataclass(slots=True, kw_only=True)` 标准形式，包含四个核心属性 `roots`、`children`、`orphans`、`by_uuid`，以及一个 `warnings: list[str]` 用于记录构建过程中的异常情况（orphan 节点、重复 UUID）。

**调用链**：`SessionParser.parse()` 返回 `ParseResult(messages=...)` → 调用者将 `messages` 传入 `MessageTree.build(messages)` → 返回 `MessageTree` 实例。`build` 方法内部流程：首先遍历 `messages` 建立 `by_uuid` 索引（处理重复 UUID），然后二次遍历根据 `parent_uuid` 填充 `children`、`roots`、`orphans`。

**关键设计决策**：(1) 两遍遍历而非单遍 — 第一遍建立 UUID 索引，第二遍才能确定某个 parent_uuid 是否存在，避免对已处理消息的回溯修改。(2) `children` 中 UUID 为 `None` 的消息不作为任何消息的子节点 — 它们成为 `roots` 的候选（若无 parent_uuid）或 `orphans`（若 parent_uuid 非空但不存在）(3) 重复 UUID 后者覆盖前者 — 与 ATS FR-003 验收场景一致，警告通过 `warnings` 列表报告而非 `logging` 模块，保持纯函数语义。

**存量代码交互**：本特性仅消费 Feature #1 的 `BaseMessage` 类型（`src/session_parser/models.py`），读取其 `uuid` 和 `parent_uuid` 属性。遵循 env-guide §4.3 约定：snake_case 命名、`@dataclass(slots=True, kw_only=True)` 标准形式、完整类型注解和 docstring。

**§4 Internal API Contract 集成**：本特性是 IAPI-005 的 Provider（`MessageTree.build`），Consumer 为 Feature #4（Subagent）和 External Caller。方法签名 `build(messages: list[BaseMessage]) -> MessageTree` 和返回 Schema `{ roots, children, orphans, by_uuid }` 完全对齐 §4 定义。

```mermaid
flowchart TD
    Start(["MessageTree.build called"]) --> FirstPass{"遍历 messages<br/>建立 by_uuid"}
    FirstPass --> CheckDup{"uuid 已存在于<br/>by_uuid?"}
    CheckDup -->|yes| RecordDup["记录 duplicate UUID warning<br/>覆盖旧消息"]
    CheckDup -->|no| Insert["插入 by_uuid[uuid] = msg"]
    RecordDup --> Insert
    Insert --> MoreMsg1{"还有更多<br/>messages?"}
    MoreMsg1 -->|yes| FirstPass
    MoreMsg1 -->|no| SecondPass["开始第二遍遍历"]
    SecondPass --> CheckParent{"msg.parent_uuid<br/>is None?"}
    CheckParent -->|yes| AddRoot["添加到 roots"]
    CheckParent -->|no| ParentExists{"parent_uuid<br/>在 by_uuid 中?"}
    ParentExists -->|yes| AddChild["添加到 children[parent_uuid]"]
    ParentExists -->|no| CheckOrphan{"parent_uuid<br/>非空?"}
    CheckOrphan -->|yes| AddOrphan["添加到 orphans<br/>记录 warning"]
    CheckOrphan -->|no| AddRoot2["添加到 roots"]
    AddRoot --> MoreMsg2{"还有更多<br/>messages?"}
    AddChild --> MoreMsg2
    AddOrphan --> MoreMsg2
    AddRoot2 --> MoreMsg2
    MoreMsg2 -->|yes| SecondPass
    MoreMsg2 -->|no| Done(["返回 MessageTree"])
```

### Boundary Conditions

| Parameter | Min | Max | Empty/Null | At boundary |
|-----------|-----|-----|------------|-------------|
| `messages` (list length) | 0 (empty session) | 无硬上限（受内存约束） | `[]` → 空树（roots/children/orphans/by_uuid 均为空） | 单元素列表 → 单根节点树 |
| `message.uuid` | `None`（Feature #1 解析未知格式时） | UUID 字符串 | `None` → 该消息无法作为子节点被索引，也不进入 `by_uuid`；`parent_uuid` 为 `None` 的消息进入 `roots` | 空字符串 UUID `""` — 视为有效 key（Feature #1 保证 JSON 中的 uuid 为字符串） |
| `message.parent_uuid` | `None`（根消息） | UUID 字符串 | `None` → 消息成为 root 候选 | 指向自身的 UUID — 进入 orphans（自己不在 by_uuid 中时）或 children（自己已存在时，理论上不合理但算法不会崩溃） |

### Existing Code Reuse

| Existing Symbol | Location (file:line) | Reused Because |
|-----------------|---------------------|----------------|
| `BaseMessage.uuid` | `src/session_parser/models.py:L174` | tree 构建依赖此字段作为节点唯一标识 |
| `BaseMessage.parent_uuid` | `src/session_parser/models.py:L175` | tree 构建依赖此字段建立父子关系 |
| `BaseMessage` (整体类型) | `src/session_parser/models.py:L170` | `MessageTree` 消费 `list[BaseMessage]` 作为输入 |

搜索关键词：`tree`, `message_tree`, `build_tree`, `orphans`, `children`, `by_uuid` — 仅有 models.py 中 BaseMessage 的 `parent_uuid` 字段定义，无已存在的树构建逻辑。本特性为 greenfield 新增 `MessageTree` 类。

## Test Inventory

| ID | Category | Traces To | Input / Setup | Expected | Kills Which Bug? |
|----|----------|-----------|---------------|----------|-----------------|
| T01 | FUNC/happy | FR-003 AC-1 | A(uuid="a", parent=None), B(uuid="b", parent="a"), C(uuid="c", parent="b") | roots=[A], children={"a":[B], "b":[C]}, orphans=[], by_uuid={a:A, b:B, c:C} | 未建立父子链接（children 为空或错误） |
| T02 | FUNC/happy | FR-003 AC-2 | A(uuid="a", parent=None), B(uuid="b", parent="a"), C(uuid="c", parent="a") | roots=[A], children={"a":[B,C]}, B 和 C 均为 A 的子节点 | 分支点只记录一个子节点 |
| T03 | FUNC/boundary | FR-003 AC-3 | A(uuid="a", parent=None), X(uuid="x", parent="nonexistent") | roots=[A], children={"a":[]}, orphans=[X], warnings 含 "orphan" | orphan 消息被静默丢弃或误放入 roots |
| T04 | FUNC/boundary | FR-003 AC-4 | messages=[] | roots=[], children={}, orphans=[], by_uuid={}, warnings=[] | 空输入抛异常或返回 None |
| T05 | FUNC/boundary | FR-003 AC-5 | A(uuid="a", parent=None) | roots=[A], children={"a":[]}, orphans=[], by_uuid={a:A} | 单节点树多出错误的子节点 |
| T06 | FUNC/error | FR-003 AC-6 / §Interface Contract | A1(uuid="dup", parent=None), A2(uuid="dup", parent=None, 不同字段) | by_uuid["dup"] == A2（后者覆盖前者），warnings 含 "duplicate" | 重复 UUID 未处理或前者覆盖后者 |
| T07 | FUNC/boundary | §Implementation Summary Boundary Conditions | A(uuid=None, parent=None) | roots=[A], by_uuid 不含 None key（None UUID 消息不进入 by_uuid） | None UUID 导致 KeyError 或错误索引 |
| T08 | FUNC/boundary | §Implementation Summary Boundary Conditions | A(uuid="a", parent=None), B(uuid=None, parent="a") | B 的 uuid 为 None，不进入 by_uuid；A 无匹配 parent 的子节点在 children 中 | None UUID 子消息被错误索引 |
| T09 | FUNC/happy | §Interface Contract postcondition + IAPI-005 | 5 条消息构成 A→B→C 线性链 + D→E 线性链（双根） | roots=[A, D], children={a:[B], b:[C], d:[E]}, orphans=[], by_uuid 含全部 5 条 | 双根场景只有第一个 root 被记录 |
| T10 | FUNC/error | FR-003 AC-3 / §Interface Contract | A(uuid="a", parent=None), X(uuid="x", parent="z"), Y(uuid="y", parent="missing") | orphans=[X, Y], warnings 含 2 条 orphan 记录 | 多个 orphan 只记录第一个 |
| T11 | FUNC/boundary | §Implementation Summary Boundary Conditions | A(uuid="", parent=None) | roots=[A], by_uuid 含 "" key 指向 A | 空字符串 UUID 被误跳或引发异常 |
| T12 | FUNC/error | FR-003 AC-6 | A1(uuid="dup", parent=None), A2(uuid="dup", parent="other") | by_uuid["dup"] == A2；children 中无 "dup" 子项（A2 的 parent "other" 不存在 → A2 也是 orphan） | 重复 UUID 时 children 引用指向已覆盖的旧消息 |
| T13 | FUNC/happy | IAPI-005 Schema 验证 | 任意非空 messages 列表 | 返回的 MessageTree 包含 roots/children/orphans/by_uuid/warnings 全部 5 个属性，类型正确 | 缺失属性或类型错误 |
| T14 | FUNC/boundary | §Interface Contract + IAPI-004 | A(uuid="a", parent="a")（自引用） | children={"a":[A]} 或视实现而定 orphan=[]；不崩溃 | 自引用 parentUuid 导致无限递归或异常 |
| T15 | BNDRY/edge | §Implementation Summary Boundary Conditions | messages 列表含 10000 条线性链消息 | 正常构建树，by_uuid 含 10000 条 | 大量消息时 O(n^2) 性能问题 |
| T16 | FUNC/boundary | FR-003 AC-3 + ATS ASM-002 | A(uuid="a", parent=None), X(uuid="x", parent=None) — X 的 parent_uuid 实际为 None 而非指向不存在 UUID | roots=[A, X], orphans=[] | parent_uuid 为 None 的消息被误判为 orphan |
| T17 | BNDRY/edge | §Implementation Summary Boundary Conditions | A(uuid="a", parent=None, type="user"), B(uuid="b", parent="a", type="assistant"), C(uuid="c", parent="b", type="system") — 不同消息类型 | roots=[A], children={a:[B], b:[C]}, 按类型正确分类 | 只处理特定消息类型而忽略其他类型 |

> INTG: N/A — pure in-memory computation, no external I/O. MessageTree.build 消费 list[BaseMessage]（已解析的内存对象），不涉及 DB/网络/文件系统。

## Verification Checklist

- [x] 所有 SRS 验收准则（来自 srs_trace）已追溯到 Interface Contract 的 postconditions — AC-1~AC-6 均映射到 build 方法的 postconditions
- [x] 所有 SRS 验收准则（来自 srs_trace）已追溯到 Test Inventory 行 — AC-1→T01, AC-2→T02, AC-3→T03/T10, AC-4→T04, AC-5→T05, AC-6→T06/T12
- [x] Boundary Conditions 表覆盖所有非平凡参数 — messages 列表长度、uuid、parent_uuid 三项
- [x] Interface Contract Raises 列覆盖所有预期错误条件 — 无显式异常，所有异常通过 warnings 报告
- [x] Test Inventory 负向占比 >= 40% — 17 行中 FUNC/error=4, BNDRY/edge=2, FUNC/boundary（含负向语义）=6，负向行=12，占比 70%
- [x] ui:true 特性的 Visual Rendering Contract 完整 — ui:false，N/A 已声明
- [x] 每个 Visual Rendering Contract 元素至少对应 1 行 UI/render Test Inventory — N/A
- [x] Existing Code Reuse 章节已填充 — 复用 BaseMessage 的 uuid/parent_uuid 字段
- [x] UML 图（若存在）节点/参与者/状态/消息均使用真实标识符，无 A/B/C 代称 — classDiagram 使用 MessageTree/BaseMessage
- [x] 非类图（sequenceDiagram/stateDiagram-v2/flowchart TD）不含色彩/图标/rect/皮肤等装饰元素 — flowchart TD 仅使用真实方法名和条件文本
- [x] 每个图元素（类节点、sequence 消息、state transition、flow 决策分支/错误终点）在 Test Inventory "Traces To" 列被至少一行引用 — flowchart 分支对应 T07/T08/T11 boundary 测试
- [x] 每个被跳过的章节都写明 "N/A — [reason]" — Visual Rendering Contract: N/A — backend-only feature
- [x] §2.N 中所有函数/方法都至少有一行 Test Inventory — build() 被 T01-T17 覆盖

## Clarification Addendum

无需澄清 — 全部规格明确。SRS FR-003 验收准则具体且可测试，Design §2.2 与 SRS 无冲突，IAPI-004/005 契约 schema 完整。Feature #1 已提供 `BaseMessage` 的 `uuid` 和 `parent_uuid` 字段。

| # | Category | Original Ambiguity | Resolution | Authority |
|---|----------|--------------------|------------|-----------|
| — | — | — | — | — |
