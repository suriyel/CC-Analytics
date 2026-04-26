# 测试用例集: JSONL parsing and message type modeling

**Feature ID**: 1
**关联需求**: FR-001, FR-002, FR-004, FR-009, FR-010
**日期**: 2026-04-26
**测试标准**: ISO/IEC/IEEE 29119-3
**模板版本**: 1.0

## 摘要

| 类别 | 用例数 |
|------|--------|
| functional | 16 |
| boundary | 10 |
| ui | 0 |
| security | 0 |
| performance | 2 |
| **合计** | **28** |

---

### 用例编号

ST-FUNC-001-001

### 关联需求

FR-001（JSONL 会话解析）

### 测试目标

验证解析包含 100 行有效 JSON 的 .jsonl 文件时，返回 100 个类型化消息对象且无警告

### 前置条件

- Python 虚拟环境已激活（`.venv/bin/activate`）
- PYTHONPATH 设置为 `src`
- 存在包含 100 行有效 JSON 的测试 fixture 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `from session_parser import SessionParser; parser = SessionParser()` | SessionParser 实例创建成功 |
| 2 | `result = parser.parse(fixture_path)` 其中 fixture_path 为 100 行有效 JSONL 文件 | 无异常抛出 |
| 3 | 检查 `result.messages` 长度 | `len(result.messages) == 100` |
| 4 | 检查 `result.warnings` | `len(result.warnings) == 0` |
| 5 | 检查 `result.line_count` | `result.line_count == 100` |

### 验证点

- `result.messages` 恰好包含 100 个 `BaseMessage` 子类实例
- `result.warnings` 列表为空
- `result.line_count` 等于 100

### 后置检查

- 无需清理（纯读取操作）

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A（黑盒验收测试）
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-002

### 关联需求

FR-001（JSONL 会话解析）

### 测试目标

验证 .jsonl 文件中有效 JSON 行之间的空行被跳过，不影响解析结果

### 前置条件

- Python 虚拟环境已激活
- 存在包含有效 JSON 行之间穿插空行的 fixture 文件（如 `valid_5lines_with_empty.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/valid_5lines_with_empty.jsonl")` | 无异常 |
| 3 | 检查所有有效 JSON 行均被解析为消息对象 | 消息数量等于有效 JSON 行数（不含空行） |
| 4 | 检查 `result.warnings` | 无因空行导致的警告 |

### 验证点

- 空行被自动跳过，不产生消息也不产生警告
- 有效行全部成功解析

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-003

### 关联需求

FR-001（JSONL 会话解析）

### 测试目标

验证缺少 `type` 字段的 JSON 行被解析为 UnknownMessage 并产生警告

### 前置条件

- Python 虚拟环境已激活
- 存在含有效 JSON 但无 `type` 字段的 fixture 文件（如 `no_type_field.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/no_type_field.jsonl")` | 无异常 |
| 3 | 检查 `result.messages` 中第一个消息类型 | `isinstance(result.messages[0], UnknownMessage)` 为 True |
| 4 | 检查 `result.messages[0].raw_type` | `raw_type == ""` |
| 5 | 检查 `result.warnings` | 至少包含一条关于 unknown message type 的警告 |

### 验证点

- 无 `type` 字段的 JSON 降级为 `UnknownMessage` 实例
- `raw_type` 为空字符串
- 产生包含行号的警告

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-004

### 关联需求

FR-001（JSONL 会话解析）

### 测试目标

验证传入不存在的文件路径时抛出 FileNotFoundError

### 前置条件

- Python 虚拟环境已激活
- 确认 `/nonexistent/path/file.jsonl` 不存在

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `parser.parse("/nonexistent/path/file.jsonl")` | 抛出 `FileNotFoundError` |

### 验证点

- 异常类型为 `FileNotFoundError`
- 无其他异常被抛出

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-005

### 关联需求

FR-002a（核心消息类型建模）

### 测试目标

验证 user 消息被正确解析为 UserMessage，且 uuid/parent_uuid/timestamp/session_id/cwd 字段已填充

### 前置条件

- Python 虚拟环境已激活
- 存在 user 消息 fixture 文件（如 `user_msg.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/user_msg.jsonl")` | 无异常 |
| 3 | 检查消息类型 | `isinstance(result.messages[0], UserMessage)` 为 True |
| 4 | 检查 `msg.uuid` | 非空字符串 |
| 5 | 检查 `msg.parent_uuid` | 值与 JSON 中 `parentUuid` 一致 |
| 6 | 检查 `msg.timestamp` | 非空字符串 |
| 7 | 检查 `msg.session_id` | 值与 JSON 中 `sessionId` 一致 |
| 8 | 检查 `msg.cwd` | 值与 JSON 中 `cwd` 一致 |

### 验证点

- 消息为 `UserMessage` 实例
- 所有 SRS 指定的字段（uuid, parentUuid, timestamp, sessionId, cwd）被正确映射

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-006

### 关联需求

FR-002a（核心消息类型建模）

### 测试目标

验证 assistant 消息被正确解析为 AssistantMessage，content blocks 已解析

### 前置条件

- Python 虚拟环境已激活
- 存在 assistant 消息 fixture 文件（如 `assistant_msg.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/assistant_msg.jsonl")` | 无异常 |
| 3 | 检查消息类型 | `isinstance(result.messages[0], AssistantMessage)` 为 True |
| 4 | 检查 `msg.request_id` | 值与 JSON 中 `requestId` 一致 |
| 5 | 检查 `msg.content_blocks` | 非空列表，包含 `ContentBlock` 子类实例 |

### 验证点

- 消息为 `AssistantMessage` 实例
- `request_id` 字段已填充
- `content_blocks` 已解析

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-007

### 关联需求

FR-002a（核心消息类型建模）

### 测试目标

验证 system 消息被正确解析为 SystemMessage，subtype/level/content 字段已填充

### 前置条件

- Python 虚拟环境已激活
- 存在 system 消息 fixture 文件（如 `system_msg.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/system_msg.jsonl")` | 无异常 |
| 3 | 检查消息类型 | `isinstance(result.messages[0], SystemMessage)` 为 True |
| 4 | 检查 `msg.subtype` | 非空字符串 |
| 5 | 检查 `msg.level` | 非空字符串 |
| 6 | 检查 `msg.content` | 非空字符串 |

### 验证点

- 消息为 `SystemMessage` 实例
- `subtype`, `level`, `content` 字段已正确填充

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-008

### 关联需求

FR-002b（辅助消息类型建模）

### 测试目标

验证所有 7 种辅助消息类型（attachment, custom-title, permission-mode, file-history-snapshot, queue-operation, agent-name, last-prompt）均可被正确实例化

### 前置条件

- Python 虚拟环境已激活
- 存在包含全部辅助类型的 fixture 文件（如 `auxiliary_types.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/auxiliary_types.jsonl")` | 无异常 |
| 3 | 遍历 `result.messages`，验证每种辅助类型 | 每种辅助类型消息均有对应专属字段已填充 |
| 4 | 检查 attachment 消息 | `isinstance(msg, AttachmentMessage)` 且 `msg.attachment` 为 dict |
| 5 | 检查 custom-title 消息 | `isinstance(msg, CustomTitleMessage)` 且 `msg.custom_title` 非空 |
| 6 | 检查 permission-mode 消息 | `isinstance(msg, PermissionModeMessage)` 且 `msg.permission_mode` 非空 |
| 7 | 检查 file-history-snapshot 消息 | `isinstance(msg, FileHistorySnapshotMessage)` 且 `msg.snapshot` 为 dict, `msg.is_snapshot_update` 为 bool |
| 8 | 检查 queue-operation 消息 | `isinstance(msg, QueueOperationMessage)` 且 `msg.operation` 非空, `msg.content` 为 dict |
| 9 | 检查 agent-name 消息 | `isinstance(msg, AgentNameMessage)` 且 `msg.agent_name` 非空 |
| 10 | 检查 last-prompt 消息 | `isinstance(msg, LastPromptMessage)` 且 `msg.last_prompt` 为 dict |

### 验证点

- 7 种辅助类型均可被正确实例化为对应 dataclass 子类
- 每种类型的专属字段已正确从 JSON 提取

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-009

### 关联需求

FR-002b（辅助消息类型建模）

### 测试目标

验证未知消息类型被降级为 UnknownMessage，且原始类型字符串保留在 raw_type 字段

### 前置条件

- Python 虚拟环境已激活
- 存在包含未知类型的 fixture 文件（如 `unknown_type.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/unknown_type.jsonl")` | 无异常 |
| 3 | 检查消息类型 | `isinstance(result.messages[0], UnknownMessage)` 为 True |
| 4 | 检查 `msg.raw_type` | `raw_type` 为原始 JSON 中的 type 字段值 |
| 5 | 检查 `result.warnings` | 包含关于 Unknown message type 的警告 |

### 验证点

- 未知类型降级为 `UnknownMessage`
- `raw_type` 保留原始类型字符串
- 产生警告

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-010

### 关联需求

FR-004（内容块解析）

### 测试目标

验证 text/thinking/tool_use/tool_result 四种内容块类型被正确解析为对应 ContentBlock 子类

### 前置条件

- Python 虚拟环境已激活
- 存在包含多种内容块的 fixture 文件（如 `content_blocks.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/content_blocks.jsonl")` | 无异常 |
| 3 | 找到含 text block 的 assistant 消息，检查 content_blocks | 包含 `TextContentBlock` 实例，`text` 字段已填充 |
| 4 | 找到含 thinking block 的消息，检查 content_blocks | 包含 `ThinkingContentBlock` 实例，`thinking` 字段已填充 |
| 5 | 找到含 tool_use block 的消息，检查 content_blocks | 包含 `ToolUseContentBlock` 实例，`id`/`name`/`input` 字段已填充 |
| 6 | 找到含 tool_result block 的消息（在 user 消息中），检查 content_blocks | 包含 `ToolResultContentBlock` 实例，`tool_use_id`/`content`/`is_error` 字段已填充 |

### 验证点

- 4 种内容块类型均被正确识别并实例化
- 每种内容块的专属字段正确提取

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-011

### 关联需求

FR-004（内容块解析）

### 测试目标

验证未识别的内容块类型被降级为 GenericContentBlock 并产生警告

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造含未知 content block 类型的 JSONL 数据 | 数据准备完成 |
| 2 | 写入临时文件并 `parser.parse(temp_path)` | 无异常 |
| 3 | 检查 content_blocks 中对应 block | `isinstance(block, GenericContentBlock)` 为 True |
| 4 | 检查 `block.raw_type` | 保留原始类型字符串 |
| 5 | 检查 `result.warnings` | 包含关于 unknown content block type 的警告 |

### 验证点

- 未知 block 类型降级为 `GenericContentBlock`
- `raw_type` 和 `raw_data` 保留原始数据

### 后置检查

- 删除临时文件

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-012

### 关联需求

FR-009（截断行容错）

### 测试目标

验证第 50 行为截断 JSON 时，该行被跳过并记录警告，其余行正常解析

### 前置条件

- Python 虚拟环境已激活
- 存在第 50 行为截断 JSON 的 fixture 文件（如 `truncated_at_50.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/truncated_at_50.jsonl")` | 无异常 |
| 3 | 检查 `result.warnings` 中是否包含行号 50 的警告 | 至少一条 `warning.line_number == 50` |
| 4 | 检查第 50 行之后的行是否被正常解析 | 第 51 行及之后的消息均存在于 `result.messages` 中 |

### 验证点

- 截断行不导致解析器崩溃
- 警告包含正确的行号
- 后续行正常解析

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-013

### 关联需求

FR-009（截断行容错）

### 测试目标

验证所有行均为 malformed JSON 时，返回 0 条消息、每行一个警告、无异常传播

### 前置条件

- Python 虚拟环境已激活
- 存在所有行均损坏的 fixture 文件（如 `all_malformed.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/all_malformed.jsonl")` | 无异常 |
| 3 | 检查 `result.messages` | `len(result.messages) == 0` |
| 4 | 检查 `result.warnings` | 每行一条警告，行号正确 |

### 验证点

- 零消息返回
- 每行产生一条警告
- 无异常传播到调用方

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-014

### 关联需求

FR-010（大规模流式解析）

### 测试目标

验证 100K 行 JSONL 文件可被成功完整解析

### 前置条件

- Python 虚拟环境已激活
- 可生成 100K 行有效 JSONL 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 生成包含 100,000 行有效 user 消息 JSON 的临时文件 | 文件创建成功 |
| 2 | `parser = SessionParser()` | 实例创建成功 |
| 3 | `result = parser.parse(temp_path)` | 无异常 |
| 4 | 检查 `len(result.messages)` | `== 100000` |
| 5 | 检查 `result.line_count` | `== 100000` |

### 验证点

- 100K 行全部成功解析
- 消息数量等于行数

### 后置检查

- 删除临时文件

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-015

### 关联需求

FR-010（大规模流式解析）

### 测试目标

验证解析中途停止迭代后，已解析的消息对象保持有效且字段可访问

### 前置条件

- Python 虚拟环境已激活
- 可生成临时 JSONL 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 生成包含多行消息的 JSONL 临时文件 | 文件创建成功 |
| 2 | `from session_parser import JsonlReader, TypeRegistry; reader = JsonlReader()` | 实例创建成功 |
| 3 | 从生成器中仅取前 N 条消息后停止迭代 | 获取到 N 条消息 |
| 4 | 检查已获取消息的 `msg.uuid`, `msg.type` 等字段 | 所有字段可访问且值正确 |

### 验证点

- 已 yield 的消息对象在中断后仍有效
- 字段值可正常读取

### 后置检查

- 删除临时文件

### 元数据

- **优先级**: Medium
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-FUNC-001-016

### 关联需求

FR-001（JSONL 会话解析）

### 测试目标

验证 TypeRegistry 默认注册的 10 种内置类型均可通过 deserialize 正确实例化

### 前置条件

- Python 虚拟环境已激活
- 存在包含全部 10 种类型的 fixture 文件（如 `all_10_types.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/all_10_types.jsonl")` | 无异常 |
| 3 | 遍历 `result.messages`，对每种内置类型检查 `isinstance` | 每种类型均有对应的消息子类实例 |
| 4 | 检查消息总数 | 等于文件中有效行数 |

### 验证点

- 10 种内置类型全部可正确实例化
- 无遗漏类型

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-001-001

### 关联需求

FR-002a（核心消息类型建模）

### 测试目标

验证 user 消息 content 字段为字符串（非 list）时，字符串被保留不报错

### 前置条件

- Python 虚拟环境已激活
- 存在 user 字符串 content 的 fixture 文件（如 `user_string_content.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/user_string_content.jsonl")` | 无异常 |
| 3 | 检查消息类型 | `isinstance(result.messages[0], UserMessage)` 为 True |
| 4 | 检查 `msg.message["content"]` | 字符串被原样保留 |
| 5 | 检查 `msg.content_blocks` | 为空列表 `[]` |

### 验证点

- 字符串 content 不触发 TypeError
- `content_blocks` 为空列表（字符串保留在 message 层）

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-001-002

### 关联需求

FR-002a（核心消息类型建模）

### 测试目标

验证 assistant 消息 content 数组为空时，返回 0 个 content blocks 且无错误

### 前置条件

- Python 虚拟环境已激活
- 存在 assistant 空 content 的 fixture 文件（如 `assistant_empty_content.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/assistant_empty_content.jsonl")` | 无异常 |
| 3 | 检查消息类型 | `isinstance(result.messages[0], AssistantMessage)` 为 True |
| 4 | 检查 `msg.content_blocks` | `len(msg.content_blocks) == 0` |

### 验证点

- 空 content 数组不触发异常
- `content_blocks` 为空列表

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-001-003

### 关联需求

FR-002a（核心消息类型建模）

### 测试目标

验证 system 消息缺少可选字段（durationMs, messageCount）时，默认为 None 无错误

### 前置条件

- Python 虚拟环境已激活
- 存在 system 消息缺少可选字段的 fixture 文件（如 `system_missing_optional.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/system_missing_optional.jsonl")` | 无异常 |
| 3 | 检查 `msg.duration_ms` | `== None` |
| 4 | 检查 `msg.message_count` | `== None` |

### 验证点

- 缺失的可选字段默认为 None
- 不抛出 KeyError

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-001-004

### 关联需求

FR-002b（辅助消息类型建模）

### 测试目标

验证已知辅助类型缺少可选字段时，字段默认为 None 且不报错

### 前置条件

- Python 虚拟环境已激活
- 存在辅助类型缺少可选字段的 fixture 文件（如 `aux_missing_optional.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/aux_missing_optional.jsonl")` | 无异常 |
| 3 | 检查辅助消息的专属字段 | 缺失字段默认为 None |

### 验证点

- 辅助类型构造不因缺失字段失败
- 缺失字段默认为 None

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-001-005

### 关联需求

FR-009（截断行容错）

### 测试目标

验证文件最后一行不完整时，该行被跳过、产生警告、前序行全部正常解析

### 前置条件

- Python 虚拟环境已激活
- 可生成临时 JSONL 文件：3 行有效 JSON + 1 行截断 JSON（最后一行）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 生成临时文件：3 行有效 user 消息 + 1 行截断 JSON `{"type":"user","uuid":"trunc` | 文件创建成功 |
| 2 | `parser = SessionParser()` | 实例创建成功 |
| 3 | `result = parser.parse(temp_path)` | 无异常 |
| 4 | 检查 `result.warnings` | 最后行号（4）对应一条警告 |
| 5 | 检查 `result.messages` 数量 | 等于 3（仅有效行） |
| 6 | 删除临时文件 | 清理完成 |

### 验证点

- 末尾截断行不导致异常
- 产生包含正确行号的警告
- 所有完整行成功解析

### 后置检查

- 删除临时文件

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-001-006

### 关联需求

FR-001（JSONL 会话解析）

### 测试目标

验证解析空文件（0 行）返回空 ParseResult 且无异常

### 前置条件

- Python 虚拟环境已激活
- 存在空文件 fixture（如 `empty.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/empty.jsonl")` | 无异常 |
| 3 | 检查 `result.messages` | `len(result.messages) == 0` |
| 4 | 检查 `result.warnings` | `len(result.warnings) == 0` |
| 5 | 检查 `result.line_count` | `== 0` |

### 验证点

- 空文件不触发异常
- 返回空的 ParseResult(messages=[], warnings=[], line_count=0)

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-001-007

### 关联需求

FR-001（JSONL 会话解析）

### 测试目标

验证 TypeRegistry.deserialize 对仅含 type 键的 dict 正确实例化，其余字段默认 None

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `from session_parser import TypeRegistry; reg = TypeRegistry()` | 实例创建成功 |
| 2 | `msg = reg.deserialize({"type": "user"})` | 无异常 |
| 3 | 检查 `isinstance(msg, UserMessage)` | True |
| 4 | 检查 `msg.uuid`, `msg.parent_uuid`, `msg.timestamp` | 均为 None |

### 验证点

- 仅含 type 键的 dict 不导致构造失败
- 必填字段默认为 None

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-001-008

### 关联需求

FR-001（JSONL 会话解析）

### 测试目标

验证 JsonlReader.read_from(path, offset=file_size) 返回空迭代器

### 前置条件

- Python 虚拟环境已激活
- 存在有效 JSONL 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 获取有效 fixture 文件的大小 `file_size` | 值为正整数 |
| 2 | `from session_parser import JsonlReader; reader = JsonlReader()` | 实例创建成功 |
| 3 | `results = list(reader.read_from(path, offset=file_size))` | 无异常 |
| 4 | 检查 `results` | 空列表 `[]` |

### 验证点

- offset 等于文件大小不抛异常
- 返回空迭代器

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-001-009

### 关联需求

FR-001（JSONL 会话解析）

### 测试目标

验证 JsonlReader.read 对不存在文件抛出 FileNotFoundError

### 前置条件

- Python 虚拟环境已激活
- 确认测试路径不存在

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `from pathlib import Path; from session_parser import JsonlReader; reader = JsonlReader()` | 实例创建成功 |
| 2 | `list(reader.read(Path("/nonexistent/file.jsonl")))` | 抛出 `FileNotFoundError` |

### 验证点

- FileNotFoundError 被正确抛出

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-001-010

### 关联需求

FR-004（内容块解析）

### 测试目标

验证 user 消息中的 tool_result 内容块被正确解析（tool_result 出现在 user 消息中，遵循 Claude API 约定）

### 前置条件

- Python 虚拟环境已激活
- 存在含 tool_result 的 user 消息 fixture 文件（如 `tool_result_user.jsonl`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser()` | 实例创建成功 |
| 2 | `result = parser.parse("tests/fixtures/tool_result_user.jsonl")` | 无异常 |
| 3 | 检查消息类型 | `isinstance(result.messages[0], UserMessage)` 为 True |
| 4 | 检查 `msg.content_blocks[0]` | `isinstance(block, ToolResultContentBlock)` 为 True |
| 5 | 检查 `block.tool_use_id`, `block.content`, `block.is_error` | 字段已正确填充 |

### 验证点

- tool_result 在 user 消息中被正确解析
- `tool_use_id`, `content`, `is_error` 字段均已填充

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-PERF-001-001

### 关联需求

FR-010（大规模流式解析）、NFR-001（内存效率）

### 测试目标

验证解析 100K 行 JSONL 文件时峰值内存不超过 1 GB

### 前置条件

- Python 虚拟环境已激活
- `tracemalloc` 可用
- 可生成 100K 行有效 JSONL 临时文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 生成 100,000 行 user 消息 JSONL 临时文件 | 文件创建成功 |
| 2 | 启动 `tracemalloc` | tracemalloc 启动 |
| 3 | `parser = SessionParser(); result = parser.parse(temp_path)` | 解析完成 |
| 4 | 获取 `tracemalloc.get_traced_memory()` 峰值 | `peak_mb <= 1024`（1 GB） |

### 验证点

- 峰值内存 <= 1 GB
- 文件内容未作为单个字符串加载到内存

### 后置检查

- 删除临时文件
- 停止 tracemalloc

### 元数据

- **优先级**: High
- **类别**: performance
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

### 用例编号

ST-PERF-001-002

### 关联需求

NFR-002（解析可靠性）

### 测试目标

验证注入 5% 截断行到 1000 行文件时，有效行解析完成率 >= 99.9%

### 前置条件

- Python 虚拟环境已激活
- 可生成 1000 行 JSONL 文件，其中 5% 为截断行

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 生成 1000 行 JSONL 文件，其中 50 行为截断 JSON，950 行为有效 JSON | 文件创建成功 |
| 2 | `parser = SessionParser(); result = parser.parse(temp_path)` | 无异常 |
| 3 | 计算解析率：`len(result.messages) / 950` | `>= 0.999`（即 950 行有效行中至少 949 行被成功解析） |
| 4 | 检查 `len(result.messages)` | `>= 949` |

### 验证点

- 有效行解析完成率 >= 99.9%
- 截断行被跳过并记录警告

### 后置检查

- 删除临时文件

### 元数据

- **优先级**: High
- **类别**: performance
- **已自动化**: Yes
- **测试引用**: N/A
- **Test Type**: Real

---

## 可追溯矩阵

| 用例 ID | 关联需求 | verification_step | 自动化测试 | Test Type | 结果 |
|---------|----------|-------------------|-----------|---------|------|
| ST-FUNC-001-001 | FR-001 | FR-001 AC-1: 100行全量解析 | N/A | Real | PASS |
| ST-FUNC-001-002 | FR-001 | FR-001 AC-2: 空行跳过 | N/A | Real | PASS |
| ST-FUNC-001-003 | FR-001 | FR-001 AC-3: 缺type降级Unknown | N/A | Real | PASS |
| ST-FUNC-001-004 | FR-001 | FR-001 AC-4: 路径不存在FileNotFound | N/A | Real | PASS |
| ST-FUNC-001-005 | FR-002a | FR-002a AC-1: user→UserMessage字段 | N/A | Real | PASS |
| ST-FUNC-001-006 | FR-002a | FR-002a AC-2: assistant→AssistantMessage | N/A | Real | PASS |
| ST-FUNC-001-007 | FR-002a | FR-002a AC-3: system→SystemMessage | N/A | Real | PASS |
| ST-FUNC-001-008 | FR-002b | FR-002b AC-1~7: 7种辅助类型 | N/A | Real | PASS |
| ST-FUNC-001-009 | FR-002b | FR-002b AC-8: unknown→UnknownMessage | N/A | Real | PASS |
| ST-FUNC-001-010 | FR-004 | FR-004 AC-1~4: 4种内容块 | N/A | Real | PASS |
| ST-FUNC-001-011 | FR-004 | FR-004 AC-6: GenericContentBlock | N/A | Real | PASS |
| ST-FUNC-001-012 | FR-009 | FR-009 AC-1: 中间截断跳过+警告 | N/A | Real | PASS |
| ST-FUNC-001-013 | FR-009 | FR-009 AC-3: 全部损坏0消息 | N/A | Real | PASS |
| ST-FUNC-001-014 | FR-010 | FR-010 AC-1: 100K行成功解析 | N/A | Real | PASS |
| ST-FUNC-001-015 | FR-010 | FR-010 AC-3: 中断后已解析对象有效 | N/A | Real | PASS |
| ST-FUNC-001-016 | FR-002b | FR-002b 全量: 10种内置类型 | N/A | Real | PASS |
| ST-BNDRY-001-001 | FR-002a | FR-002a AC-4: string content保留 | N/A | Real | PASS |
| ST-BNDRY-001-002 | FR-002a | FR-002a AC-5: 空content数组 | N/A | Real | PASS |
| ST-BNDRY-001-003 | FR-002a | FR-002a AC-6: system缺可选字段→None | N/A | Real | PASS |
| ST-BNDRY-001-004 | FR-002b | FR-002b AC-9: 辅助类型缺可选字段 | N/A | Real | PASS |
| ST-BNDRY-001-005 | FR-009 | FR-009 AC-2: 末尾截断跳过 | N/A | Real | PASS |
| ST-BNDRY-001-006 | FR-001 | §Boundary line_count=0: 空文件 | N/A | Real | PASS |
| ST-BNDRY-001-007 | FR-001 | §Boundary raw dict: 仅含type键 | N/A | Real | PASS |
| ST-BNDRY-001-008 | FR-001 | §Boundary offset=file_size | N/A | Real | PASS |
| ST-BNDRY-001-009 | FR-001 | §Interface read raises FileNotFoundError | N/A | Real | PASS |
| ST-BNDRY-001-010 | FR-004 | FR-004 AC-4: tool_result在user中 | N/A | Real | PASS |
| ST-PERF-001-001 | FR-010, NFR-001 | NFR-001: 峰值内存≤1GB | N/A | Real | PASS |
| ST-PERF-001-002 | NFR-002 | NFR-002: 有效行解析率≥99.9% | N/A | Real | PASS |

> 结果 valid values: `PENDING`, `PASS`, `FAIL`, `MANUAL-PASS`, `MANUAL-FAIL`, `BLOCKED`, `PENDING-MANUAL`

## Real Test Case Execution Summary

| Metric | Count |
|--------|-------|
| Total Real Test Cases | 28 |
| Passed | 28 |
| Failed | 0 |
| Pending | 0 |

> Real test cases = test cases with Test Type `Real` (executed against a real running environment, not Mock).
> Any Real test case FAIL blocks the feature from being marked `"passing"` — must be fixed and re-executed.
