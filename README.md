# session-parser

零依赖纯 Python 库，用于解析 Claude Code 会话文件（JSONL 格式），提供结构化的类型安全 API。

将原始 JSONL 会话数据解析为带类型的 Python dataclass 对象，支持消息树构建、增量解析和递归子代理解析。

## 特性

- **11 种消息类型 + 5 种内容块类型** — 全部映射为 `@dataclass(slots=True)` 类型安全对象
- **消息树构建** — 通过 `parentUuid` 字段自动构建父子关系树，支持线性链、分支、孤立节点检测
- **增量解析** — 追踪字节偏移量，仅解析新增行，适用于监控活跃写入的会话文件
- **子代理递归解析** — 自动发现并递归解析 `subagents/` 子目录中的嵌套会话
- **容错处理** — 截断/畸形的 JSON 行生成警告而非中断，有效行继续正常解析
- **流式读取** — 逐行生成器，100K+ 行文件峰值内存 ≤ 1 GB
- **零运行时依赖** — 仅使用 Python 标准库
- **mypy --strict 零错误** — 完整的类型标注

## 要求

- Python >= 3.12

## 安装

```bash
git clone <repo-url>
cd CC-Analytics
pip install -e .
```

或手动添加到路径：

```bash
export PYTHONPATH=src:$PYTHONPATH
```

## 快速开始

```python
from pathlib import Path
from session_parser import SessionParser, ParseResult

parser = SessionParser()
result: ParseResult = parser.parse("path/to/session.jsonl")

print(f"解析了 {result.line_count} 行 → {len(result.messages)} 条消息")
for msg in result.messages:
    print(f"  [{msg.type}] uuid={msg.uuid}")
```

## 场景化示例

### 输入：Claude Code 会话文件

Claude Code 将会话存储为 JSONL 文件，每行一个独立的 JSON 对象。文件位于 `~/.claude/projects/<encoded-cwd>/<session-uuid>.jsonl`。

以下是一个包含 3 行的典型会话文件 `session.jsonl`：

```jsonl
{"type":"user","uuid":"u1","parentUuid":null,"timestamp":"2026-01-01T00:00:00Z","sessionId":"s1","cwd":"/home","message":{"role":"user","content":"hello"}}
{"type":"assistant","uuid":"a1","parentUuid":"u1","timestamp":"2026-01-01T00:00:01Z","sessionId":"s1","message":{"role":"assistant","content":[{"type":"text","text":"Hi there"}]}}
{"type":"system","uuid":"sys1","parentUuid":null,"timestamp":"2026-01-01T00:00:02Z","sessionId":"s1","subtype":"init","level":"info","content":"session started"}
```

### 解析代码

```python
from session_parser import (
    SessionParser, UserMessage, AssistantMessage, SystemMessage
)
from session_parser.tree import MessageTree

parser = SessionParser()
result = parser.parse("session.jsonl")
```

### 解析后的结构

`SessionParser.parse()` 返回一个 `ParseResult`，其中 `messages` 列表包含类型化的 dataclass 对象：

```python
result.line_count       # 3
result.warnings         # []（无警告）
result.messages[0]      # UserMessage 实例
result.messages[1]      # AssistantMessage 实例
result.messages[2]      # SystemMessage 实例
```

**第一条消息**（`UserMessage`）的字段展开：

```python
msg = result.messages[0]
msg.type               # "user"
msg.uuid               # "u1"
msg.parent_uuid        # None
msg.timestamp          # "2026-01-01T00:00:00Z"
msg.session_id         # "s1"
msg.cwd                # "/home"
msg.message            # {"role": "user", "content": "hello"}
msg.content_blocks     # []（字符串内容不产生 content block）
```

**第二条消息**（`AssistantMessage`）— 内容块被自动解析为类型化对象：

```python
msg = result.messages[1]
msg.type               # "assistant"
msg.uuid               # "a1"
msg.parent_uuid        # "u1"（指向 UserMessage）
msg.request_id         # None
msg.content_blocks     # [TextContentBlock(text="Hi there")]
msg.content_blocks[0].type   # "text"
msg.content_blocks[0].text   # "Hi there"
```

**第三条消息**（`SystemMessage`）：

```python
msg = result.messages[2]
msg.type               # "system"
msg.uuid               # "sys1"
msg.subtype            # "init"
msg.level              # "info"
msg.content            # "session started"
msg.duration_ms        # None
msg.message_count      # None
```

### 消息树构建

通过 `parentUuid` 字段自动重建对话链：

```python
tree = MessageTree.build(result.messages)

tree.roots             # [UserMessage(u1), SystemMessage(sys1)]
tree.children          # {"u1": [AssistantMessage(a1)], "sys1": []}
tree.orphans           # []
tree.by_uuid           # {"u1": UserMessage, "a1": AssistantMessage, "sys1": SystemMessage}
```

树结构可视化：

```
u1 (user: "hello")
└── a1 (assistant: "Hi there")

sys1 (system: init)
```

### 更复杂的场景：工具调用

当 assistant 调用工具时，`content_blocks` 包含多种类型。输入行：

```jsonl
{"type":"assistant","uuid":"a-blocks","parentUuid":null,"timestamp":"2026-01-01T00:00:00Z","sessionId":"s1","requestId":"req-blocks","message":{"role":"assistant","content":[{"type":"text","text":"Let me check."},{"type":"thinking","thinking":"User wants to verify..."},{"type":"tool_use","id":"tool-1","name":"bash","input":{"command":"echo hi"}},{"type":"tool_result","tool_use_id":"tool-1","content":"hi","is_error":false},{"type":"unknown_block_type","some":"data"}]}}
```

解析后的 `content_blocks`：

```python
msg.content_blocks
# [
#   TextContentBlock(type="text", text="Let me check."),
#   ThinkingContentBlock(type="thinking", thinking="User wants to verify..."),
#   ToolUseContentBlock(type="tool_use", id="tool-1", name="bash", input={"command": "echo hi"}),
#   ToolResultContentBlock(type="tool_result", tool_use_id="tool-1", content="hi", is_error=False),
#   GenericContentBlock(type="unknown_block_type", raw_type="unknown_block_type", raw_data={"some": "data"})
# ]
```

未识别的内容块类型会被安全捕获为 `GenericContentBlock`，并生成一条 `ParseWarning`。

## 支持的消息类型

| type 字段 | Python 类型 | 说明 |
|---|---|---|
| `user` | `UserMessage` | 用户消息 |
| `assistant` | `AssistantMessage` | 助手回复，含解析后的 `content_blocks` |
| `system` | `SystemMessage` | 系统事件（subtype、level、durationMs） |
| `attachment` | `AttachmentMessage` | 文件附件 |
| `custom-title` | `CustomTitleMessage` | 自定义会话标题 |
| `permission-mode` | `PermissionModeMessage` | 权限模式变更 |
| `file-history-snapshot` | `FileHistorySnapshotMessage` | 文件状态快照 |
| `queue-operation` | `QueueOperationMessage` | 队列操作 |
| `agent-name` | `AgentNameMessage` | 代理名称分配 |
| `last-prompt` | `LastPromptMessage` | 最后提示记录 |
| *(其他)* | `UnknownMessage` | 未识别类型的兜底 |

## 内容块类型（assistant/user 的 content 数组）

| type 字段 | Python 类型 | 关键字段 |
|---|---|---|
| `text` | `TextContentBlock` | `text` |
| `thinking` | `ThinkingContentBlock` | `thinking` |
| `tool_use` | `ToolUseContentBlock` | `id`, `name`, `input` |
| `tool_result` | `ToolResultContentBlock` | `tool_use_id`, `content`, `is_error` |
| *(其他)* | `GenericContentBlock` | `raw_type`, `raw_data` |

## 核心 API

### SessionParser

```python
from session_parser import SessionParser

parser = SessionParser()                          # 使用默认类型注册表
result = parser.parse("session.jsonl")            # → ParseResult
subagents = parser.subagents                      # → list[SubagentSession]（需先调用 parse）
```

### IncrementalSessionParser

```python
from session_parser.incremental import IncrementalSessionParser

parser = IncrementalSessionParser()
result = parser.update("session.jsonl")           # 首次调用：全量解析
result = parser.update("session.jsonl")           # 后续调用：仅解析新增行
result.is_full_reparse                            # 是否触发了全量重解析
result.new_messages                               # 仅包含本次新增的消息
parser.reset()                                    # 重置状态，下次 update 将全量解析
```

### MessageTree

```python
from session_parser.tree import MessageTree

tree = MessageTree.build(messages)
tree.roots        # list[BaseMessage]  — 无父节点的消息
tree.children     # dict[str, list]    — uuid → 子消息列表
tree.orphans      # list[BaseMessage]  — 父节点不存在的消息
tree.by_uuid      # dict[str, BaseMessage]  — uuid → 消息（重复 UUID 后者覆盖）
tree.warnings     # list[str]          — 重复 UUID 等警告
```

### SubagentResolver

```python
from session_parser.subagent import SubagentResolver

resolver = SubagentResolver()
sessions = resolver.resolve(session_dir)          # → list[SubagentSession]
# 每个 SubagentSession 包含:
#   session_id, file_path, messages, tree, meta(SubagentMeta | None)
```

### TypeRegistry（扩展自定义类型）

```python
from session_parser import TypeRegistry, BaseMessage
from dataclasses import dataclass

@dataclass(slots=True, kw_only=True)
class MyCustomMessage(BaseMessage):
    custom_field: str = ""

    @classmethod
    def _from_raw(cls, raw):
        kwargs = cls._common_kwargs(raw)
        kwargs["custom_field"] = raw.get("customField", "")
        return cls(**kwargs)

registry = TypeRegistry()
registry.register("my-custom", MyCustomMessage)
```

### JsonlReader（低级流式 API）

```python
from session_parser import JsonlReader

reader = JsonlReader()
for line_no, msg, warning in reader.read(Path("session.jsonl")):
    if msg is not None:
        print(f"Line {line_no}: {msg.type}")
    elif warning:
        print(f"Line {line_no}: WARNING - {warning}")
```

## 容错行为

- **空行** — 自动跳过，不生成警告
- **截断的 JSON 行** — 生成 `ParseWarning`，解析继续
- **未识别的 type 字段** — 返回 `UnknownMessage`，保留原始类型名
- **未识别的内容块类型** — 返回 `GenericContentBlock`，保留原始数据
- **损坏的子代理文件** — 跳过并记录警告，其他文件继续处理

```python
result = parser.parse("truncated_session.jsonl")
for w in result.warnings:
    print(f"Line {w.line_number}: {w.message}")
    # 示例输出: Line 50: Line 50: Expecting value
```

## 示例脚本

```
examples/
├── 01-quick-start.py            # 基础解析、消息检查、树构建
├── 02-incremental-monitoring.py # 增量解析监控活跃会话
└── 03-subagent-analysis.py      # 子代理会话发现与解析
```

运行：

```bash
python examples/01-quick-start.py path/to/session.jsonl
python examples/02-incremental-monitoring.py path/to/session.jsonl
python examples/03-subagent-analysis.py path/to/session-dir/
```

## 测试

```bash
python -m pytest tests/ -v                                  # 全部测试（494 tests）
python -m pytest tests/ --cov=session_parser --cov-branch   # 覆盖率报告
python -m mypy src/session_parser --strict                   # 类型检查
```

## 许可

Private — 未经授权不得分发。
