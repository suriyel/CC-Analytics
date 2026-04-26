---
version: 1.0
approved_by: Suriyel
approved_date: 2026-04-26T23:59:00+08:00
approved_sections: ["§3", "§4"]
---

# env-guide.md -- 环境契约（单一事实源）

> **用户可编辑。** Claude 在以下场景读取本文件：服务启停、构建/测试命令、存量代码库约束。
> 本文件是下游流水线（Worker / TDD / Quality / Feature-ST）的**单一事实源**，任何对 §3 或 §4 的修改都必须经过人工审批（更新本文件头的 `approved_by` / `approved_date` / `approved_sections`）。

## 目录
- §1 服务生命周期
- §2 环境配置
- §3 构建与执行命令
- §4 存量代码库约束
- §5 测试环境依赖
- §6 人工审批记录

---

## §1 服务生命周期

No server processes -- environment activation only. 本项目是一个纯 Python 解析库（library-only），无网络服务、无守护进程、无端口占用。

### Services 清单
| Service Name | Port | Start Command | Stop Command | Verify URL |
|---|---|---|---|---|
| _(none — library-only project)_ | N/A | N/A | N/A | N/A |

### 启动全部服务（输出捕获）
```bash
# Unix/macOS
# No services to start — environment activation only.
# Activate the Python virtual environment instead:
source .venv/bin/activate

# Windows alternative
cmd /c ".venv\Scripts\activate.bat"
```

### 验证服务在运行
```bash
# No health check needed — verify Python environment is active:
python -c "import sys; print(sys.version)"
```

### 停止全部服务（PID 优先，端口 fallback）
```bash
# No services to stop.
# To deactivate virtual environment:
deactivate  # Unix/macOS/Windows
```

### 验证服务已停止
```bash
# No services to verify.
```

### 重启协议（Restart Protocol，4 步）
No restart protocol needed — library-only project. Re-activate the virtual environment if it has been deactivated:
1. `source .venv/bin/activate` (Unix/macOS) 或 `.venv\Scripts\activate.bat` (Windows)
2. `python -c "import sys; print(sys.version)"` -- 验证 Python 版本正确

---

## §2 环境配置

> 环境变量清单、.env.example 关联、必需 configs。

### 环境激活命令
```bash
# Python venv（推荐）
python -m venv .venv
source .venv/bin/activate          # Unix/macOS
# .venv\Scripts\activate.bat       # Windows

# 验证
python --version                   # 期望 Python >=3.12
pip --version
```

### 必需环境变量
本项目无必需环境变量 — 零外部依赖的纯解析库。

参见 `.env.example`（若项目后续引入配置需求则创建）。

### Config 加载
参见 `scripts/check_configs.py` — 本项目当前无外部配置需求。

---

## §3 构建与执行命令

> **下游流水线消费区**。TDD Red/Green、Quality Gate、Feature-ST 通过读取本段获取命令。
> 所有命令推荐使用 **quiet execution 协议**（输出重定向到 `/tmp/*.log`，仅在失败时提取）。

### 构建命令
```bash
# Python 纯库无需构建步骤 — 确认环境可用即可
python -c "import sys; assert sys.version_info >= (3, 12), f'Python >=3.12 required, got {sys.version}'" > /tmp/build-$$.log 2>&1; echo $? > /tmp/build-$$.exit
# 成功：无输出
# 失败：读 /tmp/build-$$.log 最后 100 行 + 提取 AssertionError 行
```

### 单元测试命令
```bash
python -m pytest tests/ -v > /tmp/ut-$$.log 2>&1; echo $? > /tmp/ut-$$.exit
# 成功：无需读日志
# 失败：读最后 100 行 + 提取 FAIL/ERROR 行
```

### 覆盖率命令
```bash
python -m pytest tests/ --cov=session_parser --cov-report=term-missing --cov-branch > /tmp/cov-$$.log 2>&1; echo $? > /tmp/cov-$$.exit
# 提取 line/branch 覆盖率百分比
# 质量门：line >= 90%, branch >= 80%（参见 feature-list.json quality_gates）
```

### 静态分析命令
```bash
python -m mypy src/session_parser --strict > /tmp/static-$$.log 2>&1; echo $? > /tmp/static-$$.exit
# 成功：零错误
# 失败：读 /tmp/static-$$.log 最后 100 行 + 提取 error 行
# 注：mypy 用于 NFR-003 类型注解完整性验证
```

### Re-check 协议
- 任何命令失败 -> 修复后**仅重跑失败的测试/步骤**（by name），不整轮重跑
  - 单个测试失败：`python -m pytest tests/<test_file>::<test_func> -v`
  - 覆盖率不足：仅运行相关模块的测试
  - mypy 错误：修复后仅对修改文件重新检查 `python -m mypy <file>`
- 临时文件清理：`trap 'rm -f /tmp/*-$$.log /tmp/*-$$.exit' EXIT` 或使用 `mktemp`

### 工具/环境故障 Fallback
命令本身异常退出（如 `ModuleNotFoundError` / `pytest: command not found` / mypy 未安装）：
1. 诊断根因（测试栈未装 / env 未激活 / 服务未启动）
2. 视情况跑 `init.sh` / `init.ps1`，或按 §1 启动依赖服务
3. 重试一次仍失败 -> SubAgent 返回 `status: blocked`，evidence 前缀 `[ENV-ERROR]` 附故障摘要；**绝不跳过**测试继续推进

### 工具版本锁定
| 工具 | 最低版本 | 上限 | 来源 |
|---|---|---|---|
| Python | >=3.12 | -- | design §1.4（dataclass `kw_only` / `slots=True`） |
| pytest | >=8.0 | <9.0 | design §1.4 |
| pytest-cov | >=5.0 | -- | feature-list.json tech_stack.coverage_tool |
| mypy | >=1.10 | <2.0 | design §1.4（NFR-003 --strict 零错误） |

---

## §4 存量代码库约束

> **下游流水线消费区**（单一事实源）。Feature Design、TDD、Worker 的新代码必须遵守以下约束。
> **数据源**：`docs/rules/*.md`（由 `codebase-scanner` 扫描填充）。init 阶段直接从 `docs/rules/` 提取关键约束投影到此处；设计文档**不再**镜像这些约束。
> 本段变更必须经人工审批（见 §6）。

### §4.1 强制内部库
| 场景 | 必须使用 | 禁止重新实现 |
|---|---|---|
| _(empty -- greenfield project)_ | -- | -- |

### §4.2 禁用 API
| API / 模式 | 禁用理由 | 替代方案 |
|---|---|---|
| _(empty -- greenfield project)_ | -- | -- |

### §4.3 代码风格基线
- 命名约定：snake_case for variables/functions, PascalCase for classes（PEP 8 标准）
- 文件布局：`src/session_parser/` 为库源码根目录，`tests/` 为测试目录
- 错误处理模式：raise domain exceptions；never bare `except`
- 数据模型：使用 `@dataclass(slots=True, kw_only=True)` 标准形式
- 类型注解：所有 public 函数、类、方法均有完整类型注解和 docstring（NFR-003）
- _(empty -- greenfield project, conventions from design doc §1.4)_

### §4.4 构建系统约定
- 构建产物目录：无（纯 Python 库，无需编译）
- 忽略清单参考：`.gitignore`
- 依赖锁文件：无外部依赖（零依赖约束，仅使用 stdlib dataclasses + json）
- 包管理：`pyproject.toml`（若后续发布到 PyPI）
- _(empty -- greenfield project)_

---

## §5 测试环境依赖

> 数据库、消息队列、第三方服务的本地替身配置。

本项目为纯 Python 解析库，零外部依赖。无数据库、消息队列或第三方服务依赖。

### 数据库
无 -- 本库不使用任何数据库。

### 消息队列
无 -- 本库不使用任何消息队列。

### 第三方服务
无 -- 本库不依赖任何第三方服务。

### 替身配置
无 -- 不使用 WireMock / MockServer / testcontainers。

### 测试数据
测试数据为 JSONL fixture 文件，存放于 `tests/fixtures/` 目录：
- 有效的 `.jsonl` 会话文件（多消息类型、树形结构）
- 含截断行的损坏文件
- 含子 Agent 子目录的会话目录
- 大规模性能测试文件（100K+ 行）

---

## §6 人工审批记录

> **任何对 §3 或 §4 的修改必须经过人工审批**。Worker Step 0 读取本段 frontmatter 决定是否阻断启动。

### 审批流程
1. 开发/AI 修改 §3 或 §4
2. 用户审阅 diff
3. 用户更新本文件头 YAML frontmatter：
   ```yaml
   ---
   version: <bump>
   approved_by: <user-handle>
   approved_date: <YYYY-MM-DD>
   approved_sections: ["§3", "§4"]  # 或全部
   ---
   ```
4. `python scripts/validate_env_guide.py env-guide.md --strict` 通过 -> Worker 可启动

### 首次生成豁免
由 `long-task-init` 首次生成时，`approved_by: null` 表示豁免状态；下次修改 §3/§4 时必须审批。

### 历史记录
| 日期 | 版本 | 审批人 | 变更摘要 |
|---|---|---|---|
| 2026-04-26 | 1.0 | null | 初始生成（greenfield 项目：Python 纯库，零外部依赖） |
