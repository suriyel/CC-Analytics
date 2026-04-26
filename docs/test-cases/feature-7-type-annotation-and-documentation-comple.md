# 测试用例集: Type annotation and documentation completeness (NFR-003)

**Feature ID**: 7
**关联需求**: NFR-003
**日期**: 2026-04-27
**测试标准**: ISO/IEC/IEEE 29119-3
**模板版本**: 1.0

## 摘要

| 类别 | 用例数 |
|------|--------|
| functional (happy) | 16 |
| functional (error) | 9 |
| boundary (edge) | 10 |
| cross-scenario | 4 |
| **合计** | **39** |

---

### 用例编号

ST-FUNC-007-A-001

### 关联需求

NFR-003 AC-1, Test Inventory A (FUNC/happy)

### 测试目标

验证 `mypy --strict` 对 `src/session_parser/` 产生零错误，退出码为 0

### 前置条件

- Python 虚拟环境已激活（`.venv/bin/activate`）
- mypy 已安装（>=1.10 <2.0）
- `mypy.ini` 配置 `strict = True`

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 执行 `python -m mypy src/session_parser --strict` | 退出码 0 |
| 2 | 检查输出 | 包含 "Success: no issues found" |

### 验证点

- mypy 退出码为 0
- 输出包含成功信息

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: functional (happy)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTmypyStrictZeroErrors
- **Test Type**: Real

---

### 用例编号

ST-FUNC-007-B-001

### 关联需求

NFR-003 AC-2, Test Inventory B (FUNC/happy)

### 测试目标

验证 `check_docstring_coverage.py --source-dir src/session_parser` 报告 100% docstring 覆盖率

### 前置条件

- Python 虚拟环境已激活
- `scripts/check_docstring_coverage.py` 存在
- `src/session_parser/` 中所有公开符号已有 docstring

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 执行 `python scripts/check_docstring_coverage.py --source-dir src/session_parser` | 退出码 0 |
| 2 | 解析 stdout JSON | `coverage_pct == 100.0` |
| 3 | 检查 `missing` 列表 | `missing == []` |
| 4 | 检查 `total` | `total > 0` |
| 5 | 验证 JSON 格式 | 包含 `total`, `missing`, `coverage_pct` 字段 |

### 验证点

- 退出码 0
- JSON 输出有效且结构正确
- 覆盖率精确 100.0%
- missing 列表为空
- total 计数大于 0

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: functional (happy)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTDocstringCoverageFull
- **Test Type**: Real

---

### 用例编号

ST-FUNC-007-C-001

### 关联需求

Test Inventory C (FUNC/error), NFR-003 AC-2

### 测试目标

验证无 docstring 的公开函数被正确检测并报告

### 前置条件

- Python 虚拟环境已激活
- 临时目录含一个无 docstring 公开函数的 Python 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建临时文件 `no_doc.py`，含 `def missing_doc_function(x)` 无 docstring | 文件已创建 |
| 2 | 执行 `check_docstring_coverage.py --source-dir <tmp>` | 退出码 1 |
| 3 | 解析 JSON | `coverage_pct < 100.0` |
| 4 | 检查 `missing` 列表 | 包含 `missing_doc_function` |

### 验证点

- 退出码 1
- `coverage_pct < 100.0`
- missing 列表包含缺失函数名

### 后置检查

- 无需清理（tmp_path 自动管理）

### 元数据

- **优先级**: Medium
- **类别**: functional (error)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTMissingDocstringDetection
- **Test Type**: Real

---

### 用例编号

ST-FUNC-007-C-002

### 关联需求

Test Inventory C (FUNC/error)

### 测试目标

验证缺失项报告中包含文件名和行号

### 前置条件

- 临时目录含无 docstring 函数

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建含无 docstring 函数的临时文件 | 文件已创建 |
| 2 | 执行脚本 | 退出码 1 |
| 3 | 检查 missing 项字段 | 包含 `file`, `line` 字段 |

### 验证点

- missing 项有 `file` 和 `line` 字段
- file 值匹配文件名
- line 值为正整数

### 元数据

- **优先级**: Medium
- **类别**: functional (error)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTMissingDocstringDetection::test_missing_docstring_includes_file_and_line
- **Test Type**: Real

---

### 用例编号

ST-FUNC-007-C-003

### 关联需求

Test Inventory C (FUNC/error)

### 测试目标

验证无 docstring 的公开类被正确检测

### 前置条件

- 临时目录含无 docstring 公开类

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建含无 docstring 类的文件 | 文件已创建 |
| 2 | 执行脚本 | 退出码 1 |
| 3 | 检查 missing 列表 | 包含该类名 |

### 验证点

- 公开类缺少 docstring 被检测

### 元数据

- **优先级**: Medium
- **类别**: functional (error)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTMissingDocstringDetection::test_missing_class_docstring_detected
- **Test Type**: Real

---

### 用例编号

ST-FUNC-007-D-001

### 关联需求

Test Inventory D (FUNC/error)

### 测试目标

验证传入不存在的路径作为 `--source-dir` 时返回退出码 1 和错误信息

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 执行 `check_docstring_coverage.py --source-dir <不存在的路径>` | 退出码 1 |
| 2 | 检查 stdout | 包含 "does not exist" 错误信息 |
| 3 | 解析 JSON | 包含 `error` 键 |

### 验证点

- 退出码 1
- 输出 JSON 含 error 描述
- 错误信息提及路径不存在

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: functional (error)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTNonExistentPath
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-007-E-001

### 关联需求

Test Inventory E (BNDRY/edge)

### 测试目标

验证空目录（无 .py 文件）时脚本正常工作：`total=0`, `coverage_pct=100.0`, 退出码 0

### 前置条件

- 临时空目录已创建

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建空目录 | 目录已创建 |
| 2 | 执行 `check_docstring_coverage.py --source-dir <空目录>` | 退出码 0 |
| 3 | 解析 JSON | `total == 0`, `coverage_pct == 100.0`, `missing == []` |

### 验证点

- 不产生除零错误
- 退出码 0
- 空目录被视为完全覆盖

### 元数据

- **优先级**: Medium
- **类别**: boundary (edge)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTEmptyDirectory
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-007-F-001

### 关联需求

Test Inventory F (BNDRY/edge)

### 测试目标

验证空三引号 docstring（`""" """`）被 `ast.get_docstring()` 视为缺失

### 前置条件

- 临时文件含空 docstring 函数

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建含 `def foo(): """ """` 的文件 | 文件已创建 |
| 2 | 执行脚本 | 退出码 1 |
| 3 | 检查 missing | `foo` 出现在 missing 列表中 |

### 验证点

- 空字符串 docstring 被判定为缺失
- `ast.get_docstring()` 对空字符串返回 None

### 元数据

- **优先级**: Medium
- **类别**: boundary (edge)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTEmptyDocstring
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-007-G-001

### 关联需求

Test Inventory G (BNDRY/edge)

### 测试目标

验证 dunder 方法（`__init__`, `__repr__` 等）不计入覆盖率统计

### 前置条件

- 临时文件含无 docstring 的 dunder 方法

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建含 `__init__`, `__repr__`, `__str__`, `__eq__` 无 docstring 的类 | 文件已创建 |
| 2 | 执行脚本 | 退出码 0 |
| 3 | 检查 missing 列表 | 不包含任何 dunder 方法名 |

### 验证点

- `__init__` 不在 missing 中
- `__repr__` 不在 missing 中
- `__str__` 不在 missing 中
- `__eq__` 不在 missing 中
- 类的公开方法正常计入

### 元数据

- **优先级**: Medium
- **类别**: boundary (edge)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTDunderMethodsExcluded
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-007-H-001

### 关联需求

Test Inventory H (BNDRY/edge)

### 测试目标

验证单项缺失的百分比计算精确性：10 个公开项中 1 个缺失 → `coverage_pct=90.0`

### 前置条件

- 临时文件含 9 个有 docstring 函数 + 1 个无 docstring 函数

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建 10 个公开函数文件（9 个有 docstring，1 个无） | 文件已创建 |
| 2 | 执行脚本 | 退出码 1 |
| 3 | 检查 JSON | `total == 10`, `missing` 长度 == 1, `coverage_pct == 90.0` |
| 4 | 检查缺失项名称 | `func_9` |

### 验证点

- total 精确为 10
- missing 精确为 1 项
- coverage_pct 精确为 90.0（无 off-by-one）
- 缺失项名称正确

### 元数据

- **优先级**: Medium
- **类别**: boundary (edge)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTSingleMissingPercentage
- **Test Type**: Real

---

### 用例编号

ST-FUNC-007-I-001

### 关联需求

Test Inventory I (FUNC/happy), NFR-003 AC-2

### 测试目标

验证 `src/session_parser/` 所有公开类均有 docstring

### 前置条件

- `src/session_parser/` 代码库存在

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 执行脚本 `--source-dir src/session_parser` | 退出码 0 |
| 2 | 检查 missing 中无类名 | 无公开类缺失 docstring |

### 验证点

- 所有公开类均不在 missing 列表中

### 元数据

- **优先级**: Medium
- **类别**: functional (happy)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTPublicClassesDocstring
- **Test Type**: Real

---

### 用例编号

ST-FUNC-007-J-001

### 关联需求

Test Inventory J (FUNC/happy), NFR-003 AC-2

### 测试目标

验证 `src/session_parser/` 所有公开方法均有 docstring

### 前置条件

- `src/session_parser/` 代码库存在

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 执行脚本 `--source-dir src/session_parser` | 退出码 0 |
| 2 | 检查 `missing == []` | 所有公开方法均已覆盖 |
| 3 | 检查 `total > 0` | 确认有公开符号被扫描 |

### 验证点

- missing 列表为空
- total 计数 > 0

### 元数据

- **优先级**: Medium
- **类别**: functional (happy)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTPublicMethodsDocstring
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-007-K-001

### 关联需求

Test Inventory K (BNDRY/edge)

### 测试目标

验证 `__init__.py` 仅含 import 语句时，不被计入需要 docstring 的项

### 前置条件

- 临时包目录含仅 import 语句的 `__init__.py`

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建含仅 import 的 `__init__.py` 的包目录 | 已创建 |
| 2 | 执行脚本 | 退出码 0 |
| 3 | 检查 JSON | `total == 0` |

### 验证点

- import 语句不被计为需要 docstring 的项
- total 为 0

### 元数据

- **优先级**: Medium
- **类别**: boundary (edge)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTInitPyNotCounted
- **Test Type**: Real

---

### 用例编号

ST-FUNC-007-L-001

### 关联需求

Test Inventory L (FUNC/error)

### 测试目标

验证以 `_` 开头的私有符号（类、函数、方法）不被计入覆盖率统计

### 前置条件

- 临时文件含私有类 `_Private`、私有函数 `_helper`、私有方法 `_internal`

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建含私有类、私有函数、私有方法的文件 | 已创建 |
| 2 | 执行脚本 | 退出码 0 |
| 3 | 检查 missing 和 total | 私有符号不出现在报告中 |
| 4 | 仅含私有符号的文件 → `total == 0` | 退出码 0 |

### 验证点

- `_Private` 不在 missing 中
- `_helper` 不在 missing 中
- `_internal` 不在 missing 中
- 仅私有符号文件 total=0

### 元数据

- **优先级**: Medium
- **类别**: functional (error)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTPrivateSymbolsExcluded
- **Test Type**: Real

---

### 用例编号

ST-FUNC-007-M-001

### 关联需求

Test Inventory M (FUNC/happy), NFR-003 AC-1

### 测试目标

验证 `mypy.ini` 配置 `strict = True`，使 mypy 在不加 `--strict` 标志时仍以 strict 模式运行

### 前置条件

- `mypy.ini` 存在于项目根目录

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 检查 `mypy.ini` 存在 | 文件存在 |
| 2 | 读取内容，检查 `strict = True` | 包含该配置 |
| 3 | 不加 `--strict` 标志运行 mypy | 退出码 0（等同于 strict 模式） |

### 验证点

- mypy.ini 文件存在
- 包含 `strict = True`
- mypy 无显式标志仍以 strict 模式运行

### 元数据

- **优先级**: Medium
- **类别**: functional (happy)
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTMypyIniStrictConfig
- **Test Type**: Real

---

### 用例编号

ST-CROSS-007-001

### 关联需求

NFR-003 AC-1, AC-2

### 测试目标

模拟完整 CI 流水线：mypy + docstring 覆盖率均通过

### 前置条件

- 完整代码库存在

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 运行 `mypy --strict` | 退出码 0 |
| 2 | 运行 docstring 覆盖率检查 | 退出码 0, coverage_pct=100.0 |

### 验证点

- CI 两步均通过

### 元数据

- **优先级**: Medium
- **类别**: cross-scenario
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTCrossScenario
- **Test Type**: Real

---

### 用例编号

ST-CROSS-007-002

### 关联需求

NFR-003 AC-1

### 测试目标

验证多文件目录覆盖率计算正确，JSON 输出结构完整

### 前置条件

- 临时目录含多个 .py 文件

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 创建 3 个 .py 文件（2 个有 docstring，1 个无） | 已创建 |
| 2 | 执行脚本 | 退出码 1 |
| 3 | 检查 JSON 结构 | 包含 `total=3`, `missing` 长度=1, `coverage_pct=66.7` |
| 4 | 检查缺失项的 file 字段 | 匹配无 docstring 的文件名 |

### 验证点

- 多文件正确汇总
- JSON 结构含 total/missing/coverage_pct
- 缺失项 file 字段正确

### 元数据

- **优先级**: Medium
- **类别**: cross-scenario
- **已自动化**: Yes
- **测试引用**: tests/st/test_st_feature_07.py::TestSTCrossScenario::test_multiple_files_coverage
- **Test Type**: Real
