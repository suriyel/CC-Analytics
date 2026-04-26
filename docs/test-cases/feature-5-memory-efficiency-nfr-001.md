# 测试用例集: Memory efficiency (NFR-001)

**Feature ID**: 5
**关联需求**: NFR-001, FR-010
**日期**: 2026-04-26
**测试标准**: ISO/IEC/IEEE 29119-3
**模板版本**: 1.0

Specification resolutions applied from Feature Design Clarification Addendum.

## 摘要

| 类别 | 用例数 |
|------|--------|
| functional | 7 |
| boundary | 3 |
| ui | 0 |
| security | 0 |
| performance | 3 |
| **合计** | **13** |

---

### 用例编号

ST-FUNC-005-001

### 关联需求

NFR-001, §Interface Contract `BaseMessage._from_raw`

### 测试目标

验证解析有效 JSONL 文件后，所有消息对象的 `raw_json` 字段均为空字典 `{}`

### 前置条件

- Python 虚拟环境已激活（`.venv/bin/activate`）
- PYTHONPATH=src
- 存在包含多种消息类型（user/assistant/system/unknown）的有效 JSONL fixture 文件（10 行）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `from session_parser import SessionParser; parser = SessionParser()` | SessionParser 实例创建成功 |
| 2 | 生成包含 10 行混合消息类型的 JSONL 文件（user/assistant/system/unknown 循环） | 文件写入成功 |
| 3 | `result = parser.parse(file_path)` | 无异常抛出 |
| 4 | 遍历 `result.messages`，检查每个消息的 `raw_json` | 每个消息的 `raw_json == {}`（空字典） |
| 5 | 确认 `raw_json` 类型为 `dict` 且 `len(raw_json) == 0` | 全部消息通过 |

### 验证点

- 所有 10 条消息的 `raw_json` 均为空字典 `{}`
- `raw_json` 类型为 `dict`，非 `None` 或其他类型
- 每个消息的 `raw_json` 不包含任何原始 JSON 字段（如 `type`、`uuid` 等）

### 后置检查

- 无需清理（临时文件由 pytest tmp_path 管理）

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_memory_efficiency.py::TestM1RawJsonEmptyAfterParse
- **Test Type**: Real

---

### 用例编号

ST-FUNC-005-002

### 关联需求

NFR-001, §Interface Contract `_extract_common_kwargs`

### 测试目标

验证 `_extract_common_kwargs` 函数返回值中 `raw_json` 键对应空字典 `{}` 而非原始 JSON 的完整副本

### 前置条件

- Python 虚拟环境已激活
- `from session_parser.models import _extract_common_kwargs` 可导入

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 `raw = {"type": "user", "uuid": "abc-123", "parentUuid": None, "timestamp": "2026-01-01T00:00:00Z", "sessionId": "s1"}` | 字典构造成功 |
| 2 | `kwargs = _extract_common_kwargs(raw)` | 函数返回无异常 |
| 3 | 检查 `kwargs["raw_json"]` | `kwargs["raw_json"] == {}` |
| 4 | 检查其他字段提取正确 | `kwargs["uuid"] == "abc-123"`、`kwargs["session_id"] == "s1"` |
| 5 | 确认 `raw_json` 不包含原始 JSON 的任何键 | `"type" not in kwargs["raw_json"]` 为 True |

### 验证点

- `kwargs["raw_json"]` 是空字典，不是 `dict(raw)` 的完整副本
- `kwargs` 中其他字段（`uuid`、`parent_uuid`、`timestamp`、`session_id`）值正确

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_memory_efficiency.py::TestM2ExtractCommonKwargsRawJsonEmpty
- **Test Type**: Real

---

### 用例编号

ST-FUNC-005-003

### 关联需求

§Interface Contract `BaseMessage._from_raw`

### 测试目标

验证 `raw_json` 置空后，所有已提取的字段值（uuid、parent_uuid、timestamp、session_id、type、content_blocks 等）与原始 JSON 数据一致

### 前置条件

- Python 虚拟环境已激活
- 存在 user/assistant/system 三种类型各一条消息的 JSONL 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 解析含 user/assistant/system 三种类型消息的 JSONL 文件 | 3 条消息成功解析 |
| 2 | 检查 UserMessage 的 `uuid`、`parent_uuid`、`timestamp`、`session_id`、`cwd`、`message.content` | 所有字段值与原始 JSON 中的值一致 |
| 3 | 检查 AssistantMessage 的 `uuid`、`request_id`、`content_blocks` | `content_blocks` 包含 1 个 text + 1 个 tool_use 块，字段值正确 |
| 4 | 检查 SystemMessage 的 `uuid`、`subtype`、`level`、`content` | 所有字段值与原始 JSON 一致 |
| 5 | 对每个消息确认 `raw_json == {}` | 字段提取正确且 raw_json 为空 |

### 验证点

- UserMessage 的 `message.content` 等于 "hello"（非空）
- AssistantMessage 的 `content_blocks[0].text` 等于预期文本
- AssistantMessage 的 `content_blocks[1].name` 等于 "bash"
- SystemMessage 的 `subtype` 和 `level` 值正确

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_memory_efficiency.py::TestM3FieldValuesPreserved
- **Test Type**: Real

---

### 用例编号

ST-FUNC-005-004

### 关联需求

§Interface Contract + IAPI-004

### 测试目标

验证使用 raw_json 置空的消息构建 MessageTree 后，树结构（roots/children/orphans/by_uuid）正确无误

### 前置条件

- Python 虚拟环境已激活
- 存在含父子关系的 3 行 JSONL 文件（user → assistant → system 线性链）
- 存在含孤立节点的 JSONL 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 解析含 3 条链式消息的 JSONL 文件 | 3 条消息成功解析 |
| 2 | `tree = MessageTree.build(result.messages)` | 树构建无异常 |
| 3 | 检查 `tree.roots` | `len(tree.roots) == 1`，根节点 uuid 为首条消息的 uuid |
| 4 | 检查 `tree.children` | children 链正确：root → assistant → system |
| 5 | 检查 `tree.orphans` | `len(tree.orphans) == 0` |
| 6 | 检查 `tree.by_uuid` | 3 个条目，每个节点 `raw_json == {}` |
| 7 | 解析含孤立节点的文件，构建树 | `len(tree.orphans) == 1`，孤立节点 `raw_json == {}` |

### 验证点

- MessageTree 的 roots/children/orphans/by_uuid 结构正确
- 每个树节点的 `raw_json` 为空字典
- 孤立节点检测仍然正常工作

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_memory_efficiency.py::TestM4MessageTreeBuildStillWorks
- **Test Type**: Real

---

### 用例编号

ST-FUNC-005-005

### 关联需求

§Interface Contract `BaseMessage._from_raw`

### 测试目标

验证截断行和未知消息类型在 raw_json 置空优化后仍能正确产生警告和 UnknownMessage

### 前置条件

- Python 虚拟环境已激活
- 存在含 1 条有效 user 消息 + 1 条截断行 + 1 条有效 assistant 消息的 JSONL 文件
- 存在仅含未知类型消息的 JSONL 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 解析含截断行的 JSONL 文件 | 2 条有效消息（user + assistant），截断行被跳过 |
| 2 | 检查 `result.warnings` | 至少 1 条警告，提及截断行 |
| 3 | 检查有效消息的 `raw_json` | 均为 `{}` |
| 4 | 解析仅含未知类型的 JSONL 文件 | 1 条 UnknownMessage，`raw_type` 保留原始类型字符串 |
| 5 | 检查 UnknownMessage 的 `raw_json` | `raw_json == {}` |
| 6 | 检查未知类型文件的 warnings | 至少 1 条警告，包含未知类型名称 |

### 验证点

- 截断行不导致解析崩溃，仍产生正确警告
- UnknownMessage 的 `raw_type` 字段保留（"future-type"），不受 raw_json 置空影响
- 错误路径中的消息 `raw_json` 也为空字典

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_memory_efficiency.py::TestM5ErrorPathsUnaffected
- **Test Type**: Real

---

### 用例编号

ST-FUNC-005-006

### 关联需求

IAPI-003, §Interface Contract

### 测试目标

验证 IncrementalSessionParser 增量解析追加的消息也具有 `raw_json == {}`

### 前置条件

- Python 虚拟环境已激活
- 已创建包含 50 行有效 JSONL 的文件并完成首次解析
- 已追加 10 行新消息到该文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建 IncrementalSessionParser，对 50 行文件执行首次 `update()` | 返回 50 条消息，所有 `raw_json == {}` |
| 2 | 追加 10 行 assistant 类型消息到文件末尾 | 文件包含 60 行 |
| 3 | 再次调用 `update()` | `result.new_messages` 包含 10 条消息 |
| 4 | 检查新增消息的 `raw_json` | 全部为 `{}` |
| 5 | 检查新增消息的字段值 | `uuid`、`parent_uuid` 等字段值正确 |

### 验证点

- 增量路径（追加解析）的 raw_json 处理与全量解析一致
- `result.messages` 总数为 60，`result.new_messages` 为 10
- 新增消息的 `uuid`、`parent_uuid` 等字段正确

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_memory_efficiency.py::TestM12IncrementalParseRegression
- **Test Type**: Real

---

### 用例编号

ST-FUNC-005-007

### 关联需求

FR-010 AC-1（100K 行全部成功解析）

### 测试目标

验证解析 100K 行有效 JSONL 文件时所有 100,000 条消息成功解析，raw_json 为空字典

### 前置条件

- Python 虚拟环境已激活
- 生成的 100K 行混合类型 JSONL 文件（user/assistant 交替）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 生成 100,000 行交替 user/assistant 消息的 JSONL 文件 | 文件写入成功 |
| 2 | `result = SessionParser().parse(file_path)` | 无异常抛出 |
| 3 | 检查 `len(result.messages)` | `== 100_000` |
| 4 | 抽样检查前 100 条消息的 `raw_json` | 全部为 `{}` |

### 验证点

- 100,000 条消息全部成功解析
- 消息类型分布正确（user/assistant 交替）
- 抽样消息的 `raw_json` 为空字典

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_large_scale.py::TestT29LargeScaleParsing::test_100k_messages_parsed
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-005-001

### 关联需求

§Implementation Summary

### 测试目标

验证解析空 JSONL 文件（0 行）返回空的 ParseResult

### 前置条件

- Python 虚拟环境已激活
- 存在完全为空的文件（0 字节）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建空文件 `p.write_text("")` | 文件创建成功 |
| 2 | `result = SessionParser().parse(p)` | 无异常抛出 |
| 3 | 检查 `result.messages` | `== []` |
| 4 | 检查 `result.warnings` | `== []` |
| 5 | 检查 `result.line_count` | `== 0` |

### 验证点

- 空文件不导致解析异常
- `messages` 和 `warnings` 均为空列表
- `line_count` 为 0

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_memory_efficiency.py::TestM6EmptyFile
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-005-002

### 关联需求

§Implementation Summary

### 测试目标

验证仅含空行的 JSONL 文件（10 行空行）解析后返回 0 条消息和 0 条警告

### 前置条件

- Python 虚拟环境已激活
- 存在 10 行空行的 JSONL 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建仅含 10 个空行的文件 `[""] * 10` | 文件创建成功 |
| 2 | `result = SessionParser().parse(file_path)` | 无异常抛出 |
| 3 | 检查 `result.messages` | `== []` |
| 4 | 检查 `result.warnings` | `== []` |

### 验证点

- 空行被跳过，不产生消息也不产生警告
- 解析不崩溃

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_memory_efficiency.py::TestM7BlankLinesOnly
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-005-003

### 关联需求

§Implementation Summary

### 测试目标

验证仅含单行有效 JSONL 的文件解析后产生 1 条消息，且 `raw_json == {}`

### 前置条件

- Python 虚拟环境已激活
- 存在仅含 1 条 user 消息的 JSONL 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建含 1 条 user 消息的 JSONL 文件 | 文件创建成功 |
| 2 | `result = SessionParser().parse(file_path)` | 无异常抛出 |
| 3 | 检查 `len(result.messages)` | `== 1` |
| 4 | 检查消息的 `raw_json` | `== {}` |
| 5 | 检查消息的 `uuid` 和 `parent_uuid` | 字段值正确（uuid="u1", parent_uuid=None） |

### 验证点

- 单消息边界下 `raw_json` 仍为空字典
- 字段提取在单消息场景下正确

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_memory_efficiency.py::TestM8SingleLineFile
- **Test Type**: Real

---

### 用例编号

ST-PERF-005-001

### 关联需求

NFR-001, FR-010 AC-2

### 测试目标

验证解析 100K 行混合消息（user/assistant 交替，assistant 含 content blocks）时峰值内存不超过 1 GB（1,073,741,824 bytes），使用 tracemalloc 测量

### 前置条件

- Python 虚拟环境已激活
- 生成的 100K 行混合消息 JSONL 文件（user 含普通文本，assistant 含 text + thinking content blocks）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 生成 100,000 行交替 user/assistant 消息的 JSONL 文件（assistant 包含 text + thinking content blocks） | 文件写入成功 |
| 2 | `tracemalloc.start()` | tracemalloc 启动 |
| 3 | `result = SessionParser().parse(file_path)` | 解析完成 |
| 4 | `current, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()` | 获取峰值内存 |
| 5 | 检查 `peak <= 1_073_741_824` | 峰值内存 <= 1 GB |
| 6 | 检查 `len(result.messages) == 100_000` | 全部消息解析成功 |
| 7 | 抽样检查前 100 条消息的 `raw_json` | 全部为 `{}` |

### 验证点

- 峰值内存 <= 1,073,741,824 bytes (1 GB)
- 100,000 条消息全部成功解析
- raw_json 确实为空字典（证明内存节省来自 raw_json 置空）

### 后置检查

- tracemalloc 已停止

### 元数据

- **优先级**: High
- **类别**: performance
- **已自动化**: Yes
- **测试引用**: tests/unit/test_memory_efficiency.py::TestM9PeakMemory100KMixed
- **Test Type**: Real

---

### 用例编号

ST-PERF-005-002

### 关联需求

NFR-001, FR-010 AC-2

### 测试目标

验证解析 100K 行大 content assistant 消息（每行含 5KB text content block）时峰值内存不超过 1 GB

### 前置条件

- Python 虚拟环境已激活
- 生成的 100K 行 assistant 消息 JSONL 文件，每条消息含 ~5KB 文本内容

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 生成 100,000 行 assistant 消息的 JSONL 文件，每条含 5000 字符的 text content block | 文件写入成功（约 500 MB） |
| 2 | `tracemalloc.start()` | tracemalloc 启动 |
| 3 | `result = SessionParser().parse(file_path)` | 解析完成 |
| 4 | `current, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()` | 获取峰值内存 |
| 5 | 检查 `peak <= 1_073_741_824` | 峰值内存 <= 1 GB |
| 6 | 检查 `len(result.messages) == 100_000` | 全部消息解析成功 |
| 7 | 抽样检查前 50 条消息的 `raw_json` | 全部为 `{}` |

### 验证点

- 大 content 场景下峰值内存仍 <= 1 GB
- 若 `raw_json` 未置空，100K * 5KB 的 raw_json 副本将远超 1 GB
- 解析结果正确（100,000 条消息）

### 后置检查

- tracemalloc 已停止

### 元数据

- **优先级**: High
- **类别**: performance
- **已自动化**: Yes
- **测试引用**: tests/unit/test_memory_efficiency.py::TestM10PeakMemory100KLargeContent
- **Test Type**: Real

---

### 用例编号

ST-PERF-005-003

### 关联需求

NFR-001

### 测试目标

验证解析 1000 条混合消息后，所有 `raw_json` 字段的总内存占用接近零（不超过 200 KB），确认 raw_json 置空彻底

### 前置条件

- Python 虚拟环境已激活
- 生成的 1000 行混合消息 JSONL 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 生成 1000 行混合消息（user/assistant/system/unknown 循环）的 JSONL 文件 | 文件写入成功 |
| 2 | `result = SessionParser().parse(file_path)` | 解析完成 |
| 3 | `total = sum(sys.getsizeof(m.raw_json) for m in result.messages)` | 计算总占用 |
| 4 | 检查 `total <= 200 * 1024` (200 KB) | 总占用在允许范围内 |
| 5 | 遍历所有消息检查 `len(m.raw_json) == 0` | 每个消息的 raw_json 键数为 0 |

### 验证点

- 1000 个空字典的总 sys.getsizeof 不超过 200 KB
- 若 raw_json 仍保留完整副本，每个字典 500+ 字节，总计超过 500 KB
- 每个 raw_json 字典的键数为 0

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: performance
- **已自动化**: Yes
- **测试引用**: tests/unit/test_memory_efficiency.py::TestM11RawJsonTotalFootprintNearZero
- **Test Type**: Real

---

## 可追溯矩阵

| 用例 ID | 关联需求 | verification_step | 自动化测试 | Test Type | 结果 |
|---------|----------|-------------------|-----------|---------|------|
| ST-FUNC-005-001 | NFR-001, §Interface Contract `BaseMessage._from_raw` | verification_step[0] | TestM1RawJsonEmptyAfterParse | Real | PASS |
| ST-FUNC-005-002 | NFR-001, §Interface Contract `_extract_common_kwargs` | verification_step[1] | TestM2ExtractCommonKwargsRawJsonEmpty | Real | PASS |
| ST-FUNC-005-003 | §Interface Contract `BaseMessage._from_raw` | verification_step[0] | TestM3FieldValuesPreserved | Real | PASS |
| ST-FUNC-005-004 | §Interface Contract + IAPI-004 | verification_step[0] | TestM4MessageTreeBuildStillWorks | Real | PASS |
| ST-FUNC-005-005 | §Interface Contract `BaseMessage._from_raw` | verification_step[0] | TestM5ErrorPathsUnaffected | Real | PASS |
| ST-FUNC-005-006 | IAPI-003, §Interface Contract | verification_step[3] | TestM12IncrementalParseRegression | Real | PASS |
| ST-FUNC-005-007 | FR-010 AC-1 | verification_step[0] | TestT29LargeScaleParsing::test_100k_messages_parsed | Real | PASS |
| ST-BNDRY-005-001 | §Implementation Summary | verification_step[0] | TestM6EmptyFile | Real | PASS |
| ST-BNDRY-005-002 | §Implementation Summary | verification_step[0] | TestM7BlankLinesOnly | Real | PASS |
| ST-BNDRY-005-003 | §Implementation Summary | verification_step[0] | TestM8SingleLineFile | Real | PASS |
| ST-PERF-005-001 | NFR-001, FR-010 AC-2 | verification_step[1] | TestM9PeakMemory100KMixed | Real | PASS |
| ST-PERF-005-002 | NFR-001, FR-010 AC-2 | verification_step[1] | TestM10PeakMemory100KLargeContent | Real | PASS |
| ST-PERF-005-003 | NFR-001 | verification_step[0] | TestM11RawJsonTotalFootprintNearZero | Real | PASS |

## Real Test Case Execution Summary

| Metric | Count |
|--------|-------|
| Total Real Test Cases | 13 |
| Passed | 13 |
| Failed | 0 |
| Pending | 0 |
