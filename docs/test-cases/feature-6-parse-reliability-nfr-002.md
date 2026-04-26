# 测试用例集: Parse reliability (NFR-002)

**Feature ID**: 6
**关联需求**: NFR-002, FR-009
**日期**: 2026-04-26
**测试标准**: ISO/IEC/IEEE 29119-3
**模板版本**: 1.0

Specification resolutions applied from Feature Design Clarification Addendum.

## 摘要

| 类别 | 用例数 |
|------|--------|
| functional | 6 |
| boundary | 5 |
| ui | 0 |
| security | 0 |
| performance | 1 |
| **合计** | **12** |

---

### 用例编号

ST-FUNC-006-001

### 关联需求

NFR-002, FR-009 AC-1

### 测试目标

验证 1000 行 JSONL 文件注入 5% 截断行（50 行截断、950 行有效）后，有效行解析率 >= 99.9%（即所有 950 条有效行全部解析）

### 前置条件

- Python 虚拟环境已激活（`.venv/bin/activate`）
- PYTHONPATH=src
- `injected_truncated_file` fixture 可用（生成含可控截断比例的 JSONL 文件）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 `injected_truncated_file(1000, 0.05)` 生成 1000 行 JSONL 文件（50 行截断、950 行有效） | 返回 `(file_path, valid_count=950, truncated_count=50)` |
| 2 | `parser = SessionParser(); result = parser.parse(file_path)` | 无异常抛出 |
| 3 | 计算 `rate = len(result.messages) / 950` | `rate >= 0.999`（有效行解析率 >= 99.9%） |
| 4 | 检查 `len(result.messages) == 950` | 精确等于 950 |
| 5 | 提取解析消息的 uuid 集合，与预期有效行 uuid 集合对比 | 两个集合完全一致（无遗漏、无多余） |

### 验证点

- 有效行解析率 >= 99.9%，实际为 100%（950/950）
- 所有 950 条有效行均被解析为 `BaseMessage` 实例
- 解析出的 uuid 集合与有效行 uuid 集合精确匹配

### 后置检查

- 无需清理（临时文件由 pytest tmp_path 管理）

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_parse_reliability.py::TestR1StandardReliability
- **Test Type**: Real

---

### 用例编号

ST-FUNC-006-002

### 关联需求

NFR-002, FR-009 AC-1

### 测试目标

验证截断行产生足够的 warning 消息，每条 warning 包含行号和 JSON 错误描述

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- `injected_truncated_file` fixture 可用

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 `injected_truncated_file(1000, 0.05)` 生成测试文件 | 返回 `(file_path, 950, 50)` |
| 2 | `result = SessionParser().parse(file_path)` | 解析完成，无异常 |
| 3 | 检查 `len(result.warnings) >= 50` | 至少 50 条 warning（每条截断行至少产生 1 条） |
| 4 | 遍历所有 warning 检查 `w.line_number > 0` | 每条 warning 的 line_number > 0 |
| 5 | 检查 warning 消息文本包含 "Line" 或 JSON 错误描述 | 至少 50 条 warning 引用了 JSON 解码错误 |

### 验证点

- Warning 数量 >= 截断行数（50）
- 每条 warning 有有效行号（> 0）
- Warning 消息文本提及 JSON 错误，便于调试

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_parse_reliability.py::TestR2TruncatedWarnings
- **Test Type**: Real

---

### 用例编号

ST-FUNC-006-003

### 关联需求

NFR-002, FR-009 AC-1

### 测试目标

验证所有成功解析的消息字段完整——uuid 非空且匹配 "u{digits}" 模式，timestamp 非空且以 "2026-" 开头

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- `injected_truncated_file` fixture 可用

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 `injected_truncated_file(1000, 0.05)` 生成测试文件 | 返回 `(file_path, 950, 50)` |
| 2 | `result = SessionParser().parse(file_path)` | 解析完成 |
| 3 | 遍历 `result.messages` 检查每个 `msg.uuid is not None` | 所有消息 uuid 非 None |
| 4 | 检查每个 uuid 匹配 `u{digits}` 模式 | 所有 uuid 以 "u" 开头且后续为纯数字 |
| 5 | 遍历检查每个 `msg.timestamp is not None` 且以 "2026-" 开头 | 全部通过 |

### 验证点

- 所有解析出的消息 uuid 字段非空且格式正确
- 所有消息 timestamp 字段非空且以正确年份开头
- 字段提取的完整性不受截断行存在的影响

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_parse_reliability.py::TestR3FieldCompleteness
- **Test Type**: Real

---

### 用例编号

ST-FUNC-006-004

### 关联需求

FR-009 AC-3, §Interface Contract `injected_truncated_file`

### 测试目标

验证 100% 截断行（全部为截断 JSON）的文件解析后产生 0 条消息、每条截断行产生至少 1 条 warning、无异常传播

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- `injected_truncated_file` fixture 可用

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 `injected_truncated_file(100, 1.0)` 生成 100 行全截断文件 | 返回 `(file_path, valid_count=0, truncated=100)` |
| 2 | `result = SessionParser().parse(file_path)` | 无异常抛出，返回 `ParseResult` |
| 3 | 检查 `len(result.messages) == 0` | 0 条消息 |
| 4 | 检查 `len(result.warnings) >= 100` | 至少 100 条 warning |
| 5 | 检查 `result.line_count == 100` | 行数统计正确 |
| 6 | 确认 `result` 是 `ParseResult` 类型 | 类型正确 |

### 验证点

- 全截断输入不导致异常传播（满足 FR-009 AC-3）
- 产生 0 条消息（无幽灵消息）
- 每条截断行产生 warning
- line_count 正确反映文件行数

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_parse_reliability.py::TestR4AllTruncated
- **Test Type**: Real

---

### 用例编号

ST-FUNC-006-005

### 关联需求

FR-009 AC-2, §Interface Contract `injected_truncated_file`

### 测试目标

验证仅最后一行截断的文件（99 有效 + 1 截断）解析后产生 99 条消息，首尾消息 uuid 正确（u1, u99）

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 手动构造的 100 行 JSONL 文件（行 1-99 有效，行 100 截断）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 生成 100 行 JSONL 文件：前 99 行为有效 JSON，第 100 行为截断 JSON `{"type":"user","uuid":"u100","parentUuid` | 文件创建成功 |
| 2 | `result = SessionParser().parse(file_path)` | 解析完成，无异常 |
| 3 | 检查 `len(result.messages) == 99` | 精确 99 条消息 |
| 4 | 检查 `len(result.warnings) >= 1` | 至少 1 条 warning |
| 5 | 检查 `result.messages[-1].uuid == "u99"` | 最后一条消息 uuid 为 u99 |
| 6 | 检查 `result.messages[0].uuid == "u1"` | 第一条消息 uuid 为 u1 |

### 验证点

- 末尾截断行不导致前一行被吞
- 末尾截断行不导致后继行解析失败
- 99 条有效行全部解析

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_parse_reliability.py::TestR5LastLineTruncated
- **Test Type**: Real

---

### 用例编号

ST-FUNC-006-006

### 关联需求

§Interface Contract `_compute_valid_line_rate`

### 测试目标

验证 `_compute_valid_line_rate` 在 `expected_valid=0` 时返回 0.0（分母保护），正常输入返回正确比率

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- `_compute_valid_line_rate` 函数可调用

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `_compute_valid_line_rate(ParseResult([], [], 0), 0)` | 返回 `0.0`（除零保护） |
| 2 | `_compute_valid_line_rate(ParseResult([], [], 0), -5)` | 返回 `0.0`（负数保护） |
| 3 | `_compute_valid_line_rate(ParseResult(5 messages, [], 5), 5)` | 返回 `1.0` |
| 4 | `_compute_valid_line_rate(ParseResult(3 messages, [], 4), 4)` | 返回 `0.75` |

### 验证点

- 分母为 0 时不抛 ZeroDivisionError
- 分母为负数时同样返回 0.0
- 正常输入返回精确浮点比率
- 小数比率不被截断为整数

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_parse_reliability.py::TestR12DivisionByZeroGuard
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-006-001

### 关联需求

§Implementation Summary Boundary Conditions `truncate_ratio=0.0`

### 测试目标

验证 0% 截断（全有效行）的 100 行文件解析后产生 100 条消息、0 条 warning、所有 uuid 唯一

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- `injected_truncated_file` fixture 可用

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 `injected_truncated_file(100, 0.0)` 生成全有效行文件 | 返回 `(file_path, valid_count=100, truncated=0)` |
| 2 | `result = SessionParser().parse(file_path)` | 解析完成 |
| 3 | 检查 `len(result.messages) == 100` | 精确 100 条消息 |
| 4 | 检查 `len(result.warnings) == 0` | 0 条 warning |
| 5 | 检查所有 uuid 唯一（`len(uuids) == len(set(uuids))`） | 无重复 uuid |

### 验证点

- 无截断行时所有有效行全部解析（100/100）
- 容错逻辑不误判有效行为截断行
- 无重复消息产生

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_parse_reliability.py::TestR6ZeroTruncation
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-006-002

### 关联需求

§Implementation Summary Boundary Conditions `truncate_ratio=0.5`

### 测试目标

验证 50% 截断比例下（1000 行，500 有效 + 500 截断）有效行解析率仍 >= 99.9%

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- `injected_truncated_file` fixture 可用

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 `injected_truncated_file(1000, 0.5)` 生成 500 有效 + 500 截断文件 | 返回 `(file_path, valid_count=500, truncated=500)` |
| 2 | `result = SessionParser().parse(file_path)` | 解析完成 |
| 3 | 计算 `rate = len(result.messages) / 500` | `rate >= 0.999` |
| 4 | 检查 `len(result.warnings) >= 500` | 至少 500 条 warning |
| 5 | 检查 `len(result.messages) == 500` | 精确 500 条消息（无有效行被跳过） |

### 验证点

- 高截断比例下有效行解析率不下降
- 每条截断行都产生 warning
- 无有效行被误跳（"skip mode" 传播 bug）

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_parse_reliability.py::TestR7HighTruncationRate
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-006-003

### 关联需求

§Implementation Summary Boundary Conditions `total_lines=1`

### 测试目标

验证单行截断文件（1 行、100% 截断）解析后产生 0 条消息、至少 1 条 warning、warning 引用行号 1

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- `injected_truncated_file` fixture 可用

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 `injected_truncated_file(1, 1.0)` 生成单行截断文件 | 返回 `(file_path, valid_count=0, truncated=1)` |
| 2 | `result = SessionParser().parse(file_path)` | 解析完成 |
| 3 | 检查 `len(result.messages) == 0` | 0 条消息 |
| 4 | 检查 `len(result.warnings) >= 1` | 至少 1 条 warning |
| 5 | 检查存在 `w.line_number == 1` 的 warning | 行号引用正确 |

### 验证点

- 单行截断边界不导致 IndexError
- Warning 行号正确（1-based）
- 无消息产生

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_parse_reliability.py::TestR8SingleTruncatedLine
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-006-004

### 关联需求

§Implementation Summary Boundary Conditions `total_lines=1`

### 测试目标

验证单行有效文件（1 行、0% 截断）解析后产生 1 条消息（uuid="u1"）、0 条 warning

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- `injected_truncated_file` fixture 可用

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 调用 `injected_truncated_file(1, 0.0)` 生成单行有效文件 | 返回 `(file_path, valid_count=1, truncated=0)` |
| 2 | `result = SessionParser().parse(file_path)` | 解析完成 |
| 3 | 检查 `len(result.messages) == 1` | 1 条消息 |
| 4 | 检查 `len(result.warnings) == 0` | 0 条 warning |
| 5 | 检查 `result.messages[0].uuid == "u1"` | uuid 为 u1 |

### 验证点

- 单行有效边界解析成功
- 无多余 warning
- uuid 正确（1-based 索引，从 u1 开始）

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_parse_reliability.py::TestR9SingleValidLine
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-006-005

### 关联需求

§Implementation Summary Boundary Conditions `truncate_ratio`

### 测试目标

验证小文件（10 行、1 行截断位于第 5 行）下截断行位置不导致相邻有效行被误跳

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 生成 10 行 JSONL 文件：行 1-4 有效、行 5 截断（`{"type":"user","uuid":"u5","paren`）、行 6-10 有效 | 文件创建成功 |
| 2 | `result = SessionParser().parse(file_path)` | 解析完成 |
| 3 | 检查 `len(result.messages) == 9` | 9 条消息（10 - 1 截断） |
| 4 | 检查 `len(result.warnings) >= 1` | 至少 1 条 warning |
| 5 | 检查 uuid 集合不包含 "u5" | 截断行的 uuid 不在结果中 |
| 6 | 检查 uuid 集合包含 "u4" 和 "u6" | 截断行前后有效行正常解析 |

### 验证点

- 截断行不导致前后有效行被吞
- 截断行本身不产生消息
- 小文件下行号位置精确

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_parse_reliability.py::TestR10SmallFileTruncation
- **Test Type**: Real

---

### 用例编号

ST-PERF-006-001

### 关联需求

NFR-002, ATS NFR-002 PERF 类别

### 测试目标

验证 100,000 行文件含 5% 截断（95,000 有效 + 5,000 截断）时有效行解析率 >= 99.9%，且不产生 OOM 或重复消息

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 生成的 100K 行含 5% 截断的 JSONL 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 生成 100,000 行 JSONL 文件（5,000 行截断、95,000 行有效） | 文件写入成功 |
| 2 | `result = SessionParser().parse(file_path)` | 解析完成，无 OOM |
| 3 | 计算 `rate = len(result.messages) / 95,000` | `rate >= 0.999` |
| 4 | 检查 `len(result.warnings) >= 5,000` | 至少 5,000 条 warning |
| 5 | 检查所有 uuid 唯一（`len(uuids) == len(set(uuids))`） | 无重复消息 |

### 验证点

- 大规模截断输入下解析率 >= 99.9%
- 不产生 OOM（验证内存安全）
- 不产生重复 uuid（无缓冲区重读 bug）
- Warning 数量覆盖所有截断行

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: performance
- **已自动化**: Yes
- **测试引用**: tests/unit/test_parse_reliability.py::TestR11LargeScaleReliability
- **Test Type**: Real

---

## 可追溯矩阵

| 用例 ID | 关联需求 | verification_step | 自动化测试 | Test Type | 结果 |
|---------|----------|-------------------|-----------|---------|------|
| ST-FUNC-006-001 | NFR-002, FR-009 AC-1 | verification_step[0] | TestR1StandardReliability | Real | PASS |
| ST-FUNC-006-002 | NFR-002, FR-009 AC-1 | verification_step[0] | TestR2TruncatedWarnings | Real | PASS |
| ST-FUNC-006-003 | NFR-002, FR-009 AC-1 | verification_step[0] | TestR3FieldCompleteness | Real | PASS |
| ST-FUNC-006-004 | FR-009 AC-3 | verification_step[0] | TestR4AllTruncated | Real | PASS |
| ST-FUNC-006-005 | FR-009 AC-2 | verification_step[0] | TestR5LastLineTruncated | Real | PASS |
| ST-FUNC-006-006 | §Interface Contract `_compute_valid_line_rate` | verification_step[0] | TestR12DivisionByZeroGuard | Real | PASS |
| ST-BNDRY-006-001 | §Boundary Conditions `truncate_ratio=0.0` | verification_step[0] | TestR6ZeroTruncation | Real | PASS |
| ST-BNDRY-006-002 | §Boundary Conditions `truncate_ratio=0.5` | verification_step[0] | TestR7HighTruncationRate | Real | PASS |
| ST-BNDRY-006-003 | §Boundary Conditions `total_lines=1` | verification_step[0] | TestR8SingleTruncatedLine | Real | PASS |
| ST-BNDRY-006-004 | §Boundary Conditions `total_lines=1` | verification_step[0] | TestR9SingleValidLine | Real | PASS |
| ST-BNDRY-006-005 | §Boundary Conditions `truncate_ratio` | verification_step[0] | TestR10SmallFileTruncation | Real | PASS |
| ST-PERF-006-001 | NFR-002, ATS NFR-002 PERF | verification_step[1] | TestR11LargeScaleReliability | Real | PASS |

## Real Test Case Execution Summary

| Metric | Count |
|--------|-------|
| Total Real Test Cases | 12 |
| Passed | 12 |
| Failed | 0 |
| Pending | 0 |
