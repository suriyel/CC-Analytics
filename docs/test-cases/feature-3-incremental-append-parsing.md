# 测试用例集: Incremental append parsing

**Feature ID**: 3
**关联需求**: FR-008
**日期**: 2026-04-26
**测试标准**: ISO/IEC/IEEE 29119-3
**模板版本**: 1.0

## 摘要

| 类别 | 用例数 |
|------|--------|
| functional | 14 |
| boundary | 7 |
| ui | 0 |
| security | 0 |
| performance | 1 |
| **合计** | **22** |

---

### 用例编号

ST-FUNC-003-001

### 关联需求

FR-008 AC-1（增量追加解析）

### 测试目标

验证已解析 100 行的文件追加 5 行后，update() 仅解析新增 5 行，总消息数为 105

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 已创建包含 100 行有效 JSONL 的文件并完成首次解析

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建 IncrementalSessionParser，对 100 行文件执行首次 update() | 返回 100 条消息，is_full_reparse=True |
| 2 | 追加 5 行有效 JSONL 到文件 | 文件包含 105 行 |
| 3 | 再次调用 update() | IncrementalResult 返回 |

### 验证点

- `len(result.messages) == 105`
- `len(result.new_messages) == 5`
- `result.is_full_reparse == False`
- 5 条新消息的 uuid 与追加行一一对应

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T01
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-002

### 关联需求

FR-008 AC-2（无新增不报错）

### 测试目标

验证文件未变更时 update() 返回 0 条新消息且无错误

### 前置条件

- 已完成首次解析 100 行文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 不修改文件，调用 update() | IncrementalResult 返回 |

### 验证点

- `result.new_messages == []`
- `result.line_count` 不变
- `result.is_full_reparse == False`
- 无异常抛出

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T02
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-003

### 关联需求

FR-008 AC-3（非追加变更检测）

### 测试目标

验证文件大小减小时触发全量重解析并记录 warning

### 前置条件

- 已完成首次解析 100 行文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 修改文件中间内容使文件大小减小 | 文件缩短 |
| 2 | 调用 update() | 触发全量重解析 |

### 验证点

- `result.is_full_reparse == True`
- `result.new_messages == result.messages`（全量）
- 日志中包含 warning 记录

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T03
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-003-004

### 关联需求

§Boundary Conditions offset

### 测试目标

验证 offset == file_size 时 update() 返回空结果

### 前置条件

- 已完成完整文件解析（offset 指向文件末尾）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 文件未变，调用 update() | IncrementalResult 返回 |

### 验证点

- `result.new_messages == []`
- `result.is_full_reparse == False`
- `_offset` 不变

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: T04
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-003-005

### 关联需求

§Interface Contract update Raises

### 测试目标

验证空路径或 None 输入抛出 FileNotFoundError

### 前置条件

- IncrementalSessionParser 实例已创建

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 update("") | FileNotFoundError |
| 2 | 调用 update(None) | FileNotFoundError |

### 验证点

- 两种输入均抛出 FileNotFoundError

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: T05
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-006

### 关联需求

§Interface Contract __init__ postcondition

### 测试目标

验证实例化后内部状态全部归零

### 前置条件

- 无

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = IncrementalSessionParser()` | 实例创建 |
| 2 | 检查内部状态 | 全部为初始值 |

### 验证点

- `_offset == 0`
- `_line_count == 0`
- `_file_size == 0`
- `_path is None`
- `_messages == []`
- `_warnings == []`

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T06
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-007

### 关联需求

§Interface Contract reset postcondition

### 测试目标

验证 reset() 后全部状态归零

### 前置条件

- 已执行至少一次 update()

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 执行 update(file) | 状态已更新 |
| 2 | 调用 reset() | 无返回值 |
| 3 | 检查内部状态 | 全部归零 |

### 验证点

- 所有 6 个内部状态字段恢复到 __init__ 后的值

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T07
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-008

### 关联需求

§Interface Contract _detect_change

### 测试目标

验证文件大小不变时 _detect_change 返回 "unchanged"

### 前置条件

- 已完成首次解析

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 不修改文件，调用 _detect_change | 返回 "unchanged" |

### 验证点

- 返回值为 `"unchanged"`

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T08
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-009

### 关联需求

§Interface Contract _detect_change

### 测试目标

验证文件追加内容后 _detect_change 返回 "appended"

### 前置条件

- 已完成首次解析

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 追加内容到文件 | 文件大小增大 |
| 2 | 调用 _detect_change | 返回 "appended" |

### 验证点

- 返回值为 `"appended"`

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T09
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-010

### 关联需求

§Interface Contract _detect_change

### 测试目标

验证文件大小减小时 _detect_change 返回 "modified"

### 前置条件

- 已完成首次解析

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 截短文件 | 文件大小减小 |
| 2 | 调用 _detect_change | 返回 "modified" |

### 验证点

- 返回值为 `"modified"`

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T10
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-011

### 关联需求

§Interface Contract update Raises

### 测试目标

验证不存在的路径抛出 FileNotFoundError

### 前置条件

- IncrementalSessionParser 实例已创建

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 update("/nonexistent/path/file.jsonl") | FileNotFoundError |

### 验证点

- 抛出 FileNotFoundError

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T11
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-003-012

### 关联需求

§Implementation Summary flow branch#path-change

### 测试目标

验证 path 切换时自动 reset 并全量解析新文件

### 前置条件

- 已对文件 A 完成解析

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 update("file_b.jsonl") | 自动 reset + 全量解析 |

### 验证点

- `result.is_full_reparse == True`
- `result.messages` 为 file_b 的完整解析结果
- 内部状态反映 file_b

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: T12
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-013

### 关联需求

§Interface Contract _full_reparse

### 测试目标

验证全量重解析后 offset 更新到文件末尾

### 前置条件

- 已完成部分文件解析

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 触发全量重解析 | 委托 SessionParser.parse() |
| 2 | 检查 _offset | 等于文件大小 |

### 验证点

- `_offset == file_size`
- `result.messages` 为完整文件解析结果

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T13
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-003-014

### 关联需求

§Boundary Conditions _file_size

### 测试目标

验证首次 update()（_file_size=0）执行全量解析

### 前置条件

- 新创建的 IncrementalSessionParser 实例

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 update(file) | 返回全量解析结果 |

### 验证点

- `result.is_full_reparse == True`
- `result.new_messages == result.messages`
- `_offset > 0`

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: T14
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-015

### 关联需求

FR-008 AC-1 + INT-002（增量 + 容错集成）

### 测试目标

验证追加行含截断 JSON 时 FR-009 容错机制生效

### 前置条件

- 已解析 100 行文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 追加 5 行（含 1 行截断 JSON） | 文件增大 |
| 2 | 调用 update() | 触发增量解析 |

### 验证点

- 有效行被正确解析
- 截断行产生 ParseWarning
- `result.is_full_reparse == False`

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T15
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-016

### 关联需求

§Interface Contract _incremental_parse

### 测试目标

验证增量解析后内部状态正确更新

### 前置条件

- 已解析 100 行文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 追加 5 行有效 JSONL | 文件增大 |
| 2 | 调用 update() | 触发增量解析 |
| 3 | 检查 _offset, _line_count, _file_size | 全部更新 |

### 验证点

- `_offset` 更新到新文件末尾
- `_line_count` 增加 5
- `_file_size` 更新为当前文件大小

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T16
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-003-017

### 关联需求

§Boundary Conditions _line_count

### 测试目标

验证空文件解析后追加内容的边界处理

### 前置条件

- 空文件（0 行 0 消息）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | update(空文件) | 0 消息，is_full_reparse=True |
| 2 | 追加 3 行有效 JSONL | 文件增大 |
| 3 | 再次 update() | 3 条新消息 |

### 验证点

- 首次解析空文件：0 消息
- 追加后：3 条新消息

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: T17
- **Test Type**: Real

---

### 用例编号

ST-PERF-003-018

### 关联需求

FR-008 ATS PERF 类别

### 测试目标

验证 100K 行文件增量追加 100 行的性能显著优于全量重解析

### 前置条件

- 已解析 10K 行文件（含 10000 条消息）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 追加 100 行有效 JSONL | 文件增大 |
| 2 | 调用 update() 并测量时间 | 增量解析时间 |
| 3 | 对同一文件执行全量重解析并测量时间 | 全量时间 |
| 4 | 比较两次时间 | 增量 << 全量 |

### 验证点

- 增量解析时间显著少于全量重解析（量级差异）
- `new_messages` 长度为 100

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: performance
- **已自动化**: Yes
- **测试引用**: T18
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-019

### 关联需求

§Interface Contract update + §Implementation flow branch#modified

### 测试目标

验证文件中间行被修改（文件大小变化）时触发全量重解析

### 前置条件

- 已完成首次解析

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 修改文件中间行内容（使文件大小变化） | 文件内容变更 |
| 2 | 调用 update() | 触发全量重解析 |

### 验证点

- `result.is_full_reparse == True`
- warning 被记录
- `result.messages` 为全量重解析结果

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T19
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-003-020

### 关联需求

§Boundary Conditions path

### 测试目标

验证目录路径输入抛出 FileNotFoundError

### 前置条件

- IncrementalSessionParser 实例已创建

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 update("/tmp/") | FileNotFoundError |

### 验证点

- 目录路径抛出 FileNotFoundError

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: T20
- **Test Type**: Real

---

### 用例编号

ST-FUNC-003-021

### 关联需求

§Interface Contract _incremental_parse + §Implementation flow

### 测试目标

验证追加后又截短回原大小的时序边界处理

### 前置条件

- 已完成首次解析

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 追加内容到文件 | 文件增大 |
| 2 | 将文件截短回原大小 | 文件恢复 |
| 3 | 调用 update() | 检测为 modified |

### 验证点

- `_detect_change` 返回 `"modified"`（大小减小）
- 触发全量重解析
- `result.is_full_reparse == True`

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: T21
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-003-022

### 关联需求

§Interface Contract update postcondition

### 测试目标

验证连续 3 次 update（每次追加 2 行）的状态累积正确

### 前置条件

- 已解析包含 10 行的文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 追加 2 行，update() | 12 条消息，2 新增 |
| 2 | 追加 2 行，update() | 14 条消息，2 新增 |
| 3 | 追加 2 行，update() | 16 条消息，2 新增 |

### 验证点

- 累计 messages 正确递增：10 → 12 → 14 → 16
- 每次新增恰好 2 条
- 所有 uuid 正确
- 全部 is_full_reparse == False

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: T22
- **Test Type**: Real
