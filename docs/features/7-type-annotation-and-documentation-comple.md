# Feature Detailed Design：Type annotation and documentation completeness (NFR-003)（Feature #7）

**Date**: 2026-04-27
**Feature**: #7 — Type annotation and documentation completeness (NFR-003)
**Priority**: medium
**Dependencies**: [1, 2, 3, 4] — all passing
**Design Reference**: docs/plans/2026-04-26-session-parser-design.md § 1.5 (NFR-003 alignment)
**SRS Reference**: NFR-003

## Context

本特性是一个横切非功能需求，确保 `src/session_parser/` 下所有公开函数、类、方法具备完整的 Python 类型注解和 docstring 覆盖，且 `mypy --strict` 零错误。它不引入新的业务逻辑，而是对特性 #1–#4 已实现的代码库进行静态分析和文档完整性验证，并在 CI 中提供自动化守门脚本。当前代码库已通过 `mypy --strict`，docstring 覆盖率已达 100%（41 个公开项均已有 docstring），因此本特性聚焦于**自动化验证机制**：编写断言脚本 + 测试，确保未来变更不会回退。

## Design Alignment

设计文档 §1.5 NFR 对齐摘要中明确声明：

> NFR-003 (mypy zero + docstring) | 全 dataclass 类型注解；`--strict` 模式设计；公开 API 均带 docstring

本特性对齐方式：
- **Key types**: 不引入新数据类型；复用 `mypy`（>=1.10 <2.0）作为外部工具，编写 `scripts/check_docstring_coverage.py` 作为自定义 docstring 覆盖率检查脚本
- **Provides / Requires**: 本特性不作为 §4 Internal API Contract 的 Provider 或 Consumer；它是对所有模块的横切验证层
- **Deviations**: 无

**UML 嵌入**: N/A — 本特性不引入 ≥2 类/模块协作。`check_docstring_coverage.py` 是独立脚本，`mypy` 是外部工具，无内部调用链需要建模。

## SRS Requirement

**NFR-003**（§5 非功能需求）:

| ID | Category (ISO 25010) | Requirement | Measurable Criterion | Measurement Method |
|----|---------------------|-------------|---------------------|--------------------|
| NFR-003 | Maintainability | 类型注解和文档完整性 | 所有 public 函数、类、方法均有完整类型注解和 docstring；静态类型检查（mypy/pyright）零错误 | CI 中运行 mypy --strict + 自定义 docstring 覆盖率检查脚本 |

**验收准则**（来自 feature-list.json verification_steps）:
1. `mypy --strict` on `src/session_parser/` produces zero errors
2. 所有 public 函数、类、方法 docstring 覆盖率 100%

**ATS 映射**（NFR-003 行）:
> mypy+docstring | ① mypy --strict零错误 ② 所有public函数/类/方法docstring覆盖100% | FUNC, BNDRY | Medium

## Interface Contract

本特性引入一个公开的命令行脚本 `scripts/check_docstring_coverage.py`，供 CI 调用。

| Method | Signature | Preconditions | Postconditions | Raises |
|--------|-----------|---------------|----------------|--------|
| `check_docstring_coverage` | `check_docstring_coverage(source_dir: Path) -> CoverageReport` | `source_dir` 是一个存在的目录路径，包含 `.py` 文件 | 返回 `CoverageReport`，其中 `total` 等于扫描到的公开项数量，`missing` 为空列表（全部覆盖时），`coverage_pct` 为 100.0 | 若 `source_dir` 不存在则 `FileNotFoundError` |
| `main` (CLI entry) | `main(argv: list[str] \| None = None) -> int` | 从命令行接收 `--source-dir` 参数 | 退出码 0 = 全部覆盖（100%），退出码 1 = 存在未覆盖项 | 无（错误条件通过退出码表达） |

**Design rationale**:
- 脚本使用 `ast` 模块静态解析 Python 源文件（不导入），避免执行用户代码的安全风险
- "public" 定义：不以 `_` 开头的函数、类、方法（dunder 方法 `__init__` 等不计入）
- 脚本输出结构化 JSON 报告，方便 CI 解析和测试断言
- mypy 验证直接调用 `python -m mypy src/session_parser --strict`，不封装到脚本中（mypy 自身已是 CLI 工具）

## Visual Rendering Contract（仅 ui: true）

> N/A — 后端专用非功能特性，无视觉输出。`ui: false`。

## Implementation Summary

本特性将创建 `scripts/check_docstring_coverage.py` 脚本和 `tests/unit/test_nfr003_type_doc.py` 测试文件。不修改任何既有 `src/session_parser/` 源文件。

**主要组件**：`scripts/check_docstring_coverage.py` 是一个独立的 Python 脚本，使用 `ast` 模块遍历 `src/session_parser/` 下所有 `.py` 文件，收集不以 `_` 开头的函数定义（`ast.FunctionDef`）、类定义（`ast.ClassDef`）以及类中的公开方法。对每个公开项，检查 `ast.get_docstring()` 是否返回非空字符串。脚本输出 JSON 格式的 `CoverageReport`，包含 `total`（总数）、`missing`（缺失列表：文件名 + 符号名 + 行号）和 `coverage_pct`（百分比）。CLI 入口接收 `--source-dir` 参数，100% 覆盖时退出码 0，否则退出码 1。

**调用链**：CI 流水线（或本地 `make check`）并行运行两条命令：(1) `python -m mypy src/session_parser --strict` 验证类型注解正确性；(2) `python scripts/check_docstring_coverage.py --source-dir src/session_parser` 验证 docstring 覆盖率。两条命令均通过时 NFR-003 守门放行。

**关键设计决策**：选择 `ast` 而非 `inspect` 模块，因为 `ast` 不需要导入目标代码，避免副作用和安全风险。选择自定义脚本而非 `interrogate` 等第三方工具，因为需求明确要求"自定义 docstring 覆盖率检查脚本"，且脚本逻辑简单（约 80 行），引入第三方依赖不合理。dunder 方法（`__init__`、`__repr__` 等）不计入覆盖率统计，因为这些方法的行为由类 docstring 描述，单独要求 docstring 会造成冗余。

**存量代码交互点**：脚本只读取 `src/session_parser/*.py` 的源文件文本，不导入或修改任何既有模块。测试文件 `tests/unit/test_nfr003_type_doc.py` 通过 `subprocess` 调用 mypy 和 docstring 脚本，验证退出码和输出。

**§4 Internal API Contract 集成**：本特性不是 §4 中定义的任何 IAPI 的 Provider 或 Consumer。它是横切验证层，确保所有实现 §4 契约的代码满足类型安全和文档完整性要求。

### Boundary Conditions

| Parameter | Min | Max | Empty/Null | At boundary |
|-----------|-----|-----|------------|-------------|
| `source_dir` 中的 .py 文件数 | 0（空目录） | 不限 | 空目录 → `total=0`, `coverage_pct=100.0`，退出码 0 | 仅有 `__init__.py` 且无公开项 |
| 单文件公开项数 | 0 | 不限 | 所有公开项均无 docstring → `missing` = 全部，退出码 1 | 仅 1 项缺失 → 退出码 1 |
| docstring 长度 | 0（空字符串） | 不限 | `""` 三引号空 docstring → `ast.get_docstring()` 返回 `None`，计为缺失 | 单行 docstring → 正常覆盖 |

### Existing Code Reuse

| Existing Symbol | Location (file:line) | Reused Because |
|-----------------|---------------------|----------------|
| `ast.parse` + `ast.walk` + `ast.get_docstring` | Python stdlib `ast` 模块 | 标准库已提供完整的静态源码解析能力，无需引入第三方 AST 工具 |
| `mypy.ini` 中的 `strict = True` 配置 | `/mypy.ini:L4` | 既有 mypy 配置已启用 `--strict` 模式，测试直接复用该配置 |
| `from __future__ import annotations` 模式 | `src/session_parser/*.py` 所有模块 | 全部模块已使用延迟注解求值，mypy `--strict` 模式下类型注解解析无兼容性问题 |

## Test Inventory

| ID | Category | Traces To | Input / Setup | Expected | Kills Which Bug? |
|----|----------|-----------|---------------|----------|-----------------|
| A | FUNC/happy | NFR-003 AC-1 | 运行 `python -m mypy src/session_parser --strict` | 退出码 0，输出 "Success: no issues found" | mypy 报告类型错误但脚本忽略 |
| B | FUNC/happy | NFR-003 AC-2 | 运行 `check_docstring_coverage.py --source-dir src/session_parser` | 退出码 0，JSON 中 `coverage_pct=100.0`，`missing=[]` | docstring 脚本返回错误退出码但实际已覆盖 |
| C | FUNC/error | §Interface Contract `check_docstring_coverage` | 传入临时目录，包含一个无 docstring 的公开函数 | `coverage_pct < 100.0`，`missing` 列表含该函数，退出码 1 | 脚本将无 docstring 项误判为已覆盖 |
| D | FUNC/error | §Interface Contract `main` | 传入不存在的路径作为 `--source-dir` | 退出码 1，输出错误信息 | 脚本对不存在路径静默返回 0 |
| E | BNDRY/edge | §Boundary Conditions `source_dir` .py 文件数=0 | 传入空目录（无 .py 文件） | `total=0`，`coverage_pct=100.0`，退出码 0 | 空目录时脚本报除零错误或退出码 1 |
| F | BNDRY/edge | §Boundary Conditions 空 docstring | 临时文件含 `def foo():\n    """"""`（空三引号） | `ast.get_docstring()` 返回 None，计为缺失 | 脚本将空字符串 docstring 误判为有效覆盖 |
| G | BNDRY/edge | §Boundary Conditions dunder 方法 | 类含 `__init__`、`__repr__` 等无 docstring | dunder 方法不出现在 `missing` 列表中 | 脚本错误地将 dunder 方法计入覆盖率统计 |
| H | BNDRY/edge | §Boundary Conditions 单项缺失 | 目录中 10 个公开项，仅 1 个无 docstring | `total=10`，`missing` 含 1 项，`coverage_pct=90.0`，退出码 1 | off-by-one 错误：百分比计算或计数偏差 |
| I | FUNC/happy | NFR-003 AC-2 | 验证所有 src/session_parser/ 模块的公开类均有 docstring | `ast.get_docstring()` 对每个公开类返回非 None | 存在公开类缺少类级 docstring |
| J | FUNC/happy | NFR-003 AC-2 | 验证所有 src/session_parser/ 模块的公开方法均有 docstring | `ast.get_docstring()` 对每个公开方法返回非 None | 存在公开方法缺少 docstring |
| K | BNDRY/edge | §Boundary Conditions `__init__.py` | `__init__.py` 仅含 import 语句，无公开函数/类定义 | `total` 不将 import 语句计入，退出码 0 | 脚本将 import 行误计为需要 docstring 的项 |
| L | FUNC/error | §Interface Contract `check_docstring_coverage` | 临时文件含 `class _Private:` 无 docstring | `_Private` 不出现在报告中（私有类不计入） | 脚本错误地将私有符号计入覆盖率统计 |
| M | FUNC/happy | NFR-003 AC-1 | mypy.ini 已配置 `strict = True`，运行 mypy 不加 `--strict` 标志 | mypy 仍以 strict 模式运行，退出码 0 | mypy.ini 缺失或配置不正确时 mypy 以非 strict 模式运行 |

> INTG: N/A — 纯静态分析脚本，无外部 I/O（不连接数据库、网络服务或文件系统写入）。

## Verification Checklist
- [x] 所有 SRS 验收准则（来自 srs_trace）已追溯到 Interface Contract 的 postconditions
  - AC-1 (mypy --strict zero errors) → Method `main` CLI entry / Test Inventory A, M
  - AC-2 (docstring coverage 100%) → Method `check_docstring_coverage` / Test Inventory B, C, I, J
- [x] 所有 SRS 验收准则（来自 srs_trace）已追溯到 Test Inventory 行
- [x] Boundary Conditions 表覆盖所有非平凡参数
- [x] Interface Contract Raises 列覆盖所有预期错误条件（FileNotFoundError for bad path）
- [x] Test Inventory 负向占比 >= 40%（13 行中 7 行负向 = 53.8%）
- [x] ui:true 特性的 Visual Rendering Contract 完整 — N/A (ui: false)
- [x] 每个 Visual Rendering Contract 元素至少对应 1 行 UI/render Test Inventory — N/A (ui: false)
- [x] Existing Code Reuse 章节已填充
- [x] UML 图（若存在）节点 / 参与者 / 状态 / 消息均使用真实标识符 — N/A（无 UML 图）
- [x] 非类图不含色彩/图标/rect/皮肤装饰 — N/A（无 UML 图）
- [x] 每个图元素在 Test Inventory "Traces To" 列被至少一行引用 — N/A（无 UML 图）
- [x] 每个被跳过的章节都写明 "N/A — [reason]"
- [x] §2.N 中所有函数/方法都至少有一行 Test Inventory — 本特性无 §2.N 业务函数，Interface Contract 中 2 个方法均有 Test Inventory 覆盖

## Clarification Addendum

> 无需澄清 — 全部规格明确。

| # | Category | Original Ambiguity | Resolution | Authority |
|---|----------|--------------------|------------|-----------|
| — | — | — | — | — |
