# 测试用例集: Sub-agent recursive parsing

**Feature ID**: 4
**关联需求**: FR-006
**日期**: 2026-04-27
**测试标准**: ISO/IEC/IEEE 29119-3
**模板版本**: 1.0

## 摘要

| 类别 | 用例数 |
|------|--------|
| functional | 9 |
| boundary | 8 |
| ui | 0 |
| security | 0 |
| performance | 0 |
| **合计** | **17** |

---

### 用例编号

ST-FUNC-004-001

### 关联需求

FR-006 AC-1（subagents/ 含 2 个有效 .jsonl 文件 → 2 个 SubagentSession 关联主会话）

### 测试目标

验证 resolve() 在 subagents/ 目录包含 2 个有效 .jsonl 文件时，返回 2 个 SubagentSession，每个包含完整的 messages、tree 和 meta=None

### 前置条件

- Python 虚拟环境已激活（source .venv/bin/activate）
- PYTHONPATH=src
- 临时目录中已创建 session 目录结构：session/main.jsonl（5 行有效 JSONL）+ session/subagents/agent-one.jsonl（10 行有效 JSONL）+ session/subagents/agent-two.jsonl（10 行有效 JSONL）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `from session_parser.subagent import SubagentResolver; resolver = SubagentResolver()` | SubagentResolver 实例创建成功 |
| 2 | `result = resolver.resolve(session_dir)` | 返回 list，长度为 2 |
| 3 | `assert all(isinstance(s, SubagentSession) for s in result)` | 每个元素都是 SubagentSession 实例 |
| 4 | `assert len(result[0].messages) == 10 and len(result[1].messages) == 10` | 每个 session 含 10 条消息 |
| 5 | `assert result[0].tree is not None and result[1].tree is not None` | 每个 session 都有 MessageTree |
| 6 | `assert result[0].meta is None and result[1].meta is None` | 无 .meta.json 文件时 meta 为 None |

### 验证点

- resolve() 返回恰好 2 个 SubagentSession
- 每个 SubagentSession.messages 长度为 10，元素类型为 BaseMessage 子类
- 每个 SubagentSession.tree 类型为 MessageTree，含至少 1 个根节点
- 每个 SubagentSession.meta 为 None（未提供 .meta.json）

### 后置检查

- 无需清理（tmp_path 由 pytest 自动管理）

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestAResolveTwoValidSubagents (4 tests: test_returns_two_subagent_sessions, test_each_session_has_messages, test_each_session_has_tree, test_each_session_meta_is_none_without_meta_files)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-FUNC-004-002

### 关联需求

FR-006 AC-5（.meta.json 文件 → SubagentMeta(agent_type, description) 关联）

### 测试目标

验证 resolve() 正确加载 .meta.json 文件并将 agentType 和 description 字段映射到 SubagentMeta

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录结构：session/subagents/agent1.jsonl（5 行有效 JSONL）+ session/subagents/agent1.meta.json（内容：`{"agentType": "coder", "description": "code helper"}`）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `resolver = SubagentResolver(); result = resolver.resolve(session_dir)` | 返回 list 长度为 1 |
| 2 | `meta = result[0].meta` | meta 不为 None |
| 3 | `assert isinstance(meta, SubagentMeta)` | meta 是 SubagentMeta 实例 |
| 4 | `assert meta.agent_type == "coder"` | agentType 字段正确映射为 agent_type |
| 5 | `assert meta.description == "code helper"` | description 字段正确映射 |

### 验证点

- SubagentSession.meta 不为 None
- SubagentMeta.agent_type 等于 "coder"
- SubagentMeta.description 等于 "code helper"
- meta 类型为 SubagentMeta（非原始 dict）

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestBMetaLoading (3 tests: test_meta_agent_type_parsed, test_meta_description_parsed, test_meta_is_correct_type)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-FUNC-004-003

### 关联需求

FR-006 AC-4（嵌套子 Agent 递归解析）

### 测试目标

验证子 Agent 自身包含 subagents/ 子目录时，resolve() 递归解析嵌套子 Agent

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建嵌套结构：session/main.jsonl + session/subagents/agent1/session.jsonl（2 行有效消息）+ session/subagents/agent1/subagents/nested1/session.jsonl（1 行有效消息）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `resolver = SubagentResolver(); result = resolver.resolve(session_dir)` | 返回 list 长度为 2 |
| 2 | 检查所有 result 元素的 file_path | 两个 file_path 分别指向 agent1/session.jsonl 和 nested1/session.jsonl |
| 3 | `assert all(s.file_path.exists() for s in result)` | 所有 file_path 指向真实存在的文件 |
| 4 | `assert all(len(s.messages) > 0 for s in result)` | 两个会话都包含消息 |
| 5 | `assert all(s.tree is not None for s in result)` | 两个会话都有 MessageTree |

### 验证点

- 返回 2 个 SubagentSession（agent1 + nested1）
- 两个 session 的 file_path 唯一且指向实际 .jsonl 文件
- 两个 session 都包含消息（messages 长度 > 0）
- 两个 session 都有 MessageTree

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestCNestedSubagents (3 tests: test_nested_returns_two_sessions, test_nested_session_file_paths, test_nested_sessions_both_parsed)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-FUNC-004-004

### 关联需求

FR-006 AC-2（无 subagents/ 文件夹 → 无子解析，无错误）

### 测试目标

验证 session_dir 不含 subagents/ 子目录时，resolve() 返回空列表且不抛异常

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/main.jsonl（3 行有效 JSONL），无 subagents/ 子目录

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `resolver = SubagentResolver(); result = resolver.resolve(session_dir)` | 返回 list |
| 2 | `assert result == []` | 返回空列表 |
| 3 | 无异常抛出 | resolve() 调用正常完成 |

### 验证点

- 返回值为空列表 []
- 无异常抛出
- 返回类型为 list

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestDNoSubagentsDir (2 tests: test_returns_empty_list, test_no_exception_raised)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-FUNC-004-005

### 关联需求

FR-006 AC-3（损坏文件被跳过，其余正常解析）

### 测试目标

验证 subagents/ 包含损坏 .jsonl 文件时，该文件被跳过（附带警告），其他有效文件正常解析

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/subagents/corrupted.jsonl（内容为 "this is not JSON at all {{{{\n"）+ session/subagents/valid.jsonl（5 行有效 JSONL）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `resolver = SubagentResolver(); result = resolver.resolve(session_dir)` | 返回 list 长度为 1 |
| 2 | `assert result[0].session_id == "valid"` | 仅有效文件被解析 |
| 3 | `assert len(result[0].messages) == 5` | 有效会话包含 5 条消息 |
| 4 | 检查日志记录 | logging.warning 中包含 "broken-agent" 字样 |

### 验证点

- 仅返回 1 个 SubagentSession（有效文件）
- 损坏文件的 session 不在结果中
- 有效 session.messages 长度为 5
- 日志记录中包含损坏文件的标识信息

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestGCorruptedFileSkipped (2 tests: test_valid_session_returned_despite_corrupted, test_warning_logged_for_corrupted_file)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-FUNC-004-006

### 关联需求

FR-006 AC-3（损坏文件跳过时警告日志包含文件名）

### 测试目标

验证损坏文件被跳过时，警告日志包含足够定位问题文件的信息（文件名）

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/subagents/damaged-session.jsonl（内容为 "\x00\x01\x02 binary garbage\n"）+ session/subagents/ok.jsonl（3 行有效 JSONL）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `caplog.at_level(logging.WARNING, logger="session_parser.subagent")` | 设置日志捕获级别 |
| 2 | `resolver = SubagentResolver(); resolver.resolve(session_dir)` | 执行解析 |
| 3 | 检查 caplog.records | 至少一条 warning 包含 "damaged-session" |
| 4 | 对 whitespace-only 文件（"   \n  \n"）执行相同解析 | 无崩溃 |

### 验证点

- 日志记录数量 > 0
- 警告消息中包含损坏文件名 "damaged-session"
- 非零字节但无有效 JSON 的文件不导致崩溃

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestHWarningContainsFilename (2 tests: test_warning_includes_file_identifier, test_non_zero_byte_empty_file_skipped_with_warning)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-FUNC-004-007

### 关联需求

FR-006（SessionParser.subagents 属性集成）

### 测试目标

验证通过 SessionParser 解析含 subagents/ 的会话目录后，.subagents 属性返回正确的 SubagentSession 列表

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/main.jsonl（3 行有效 JSONL）+ session/subagents/sub1.jsonl（5 行有效 JSONL）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `parser = SessionParser(); parser.parse(main_jsonl_path)` | 解析主会话文件成功 |
| 2 | `subs = parser.subagents` | 返回 list |
| 3 | `assert isinstance(subs[0], SubagentSession)` | 第一个元素是 SubagentSession |
| 4 | `assert len(subs) > 0` | 列表非空 |
| 5 | 在未调用 parse() 时访问 parser2 = SessionParser(); parser2.subagents | 返回空列表 [] |

### 验证点

- SessionParser.subagents 返回 list 类型
- 解析含 subagents/ 的会话后，subagents 列表非空
- 列表元素为 SubagentSession 实例
- 未调用 parse() 时 subagents 返回空列表

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestMSessionParserSubagentsProperty (3 tests: test_subagents_property_returns_list, test_subagents_property_non_empty, test_subagents_empty_without_parse)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-FUNC-004-008

### 关联需求

FR-006（意外异常处理 — resolve 韧性）

### 测试目标

验证 _parse_subagent 抛出意外异常时，resolve() 捕获异常、跳过该文件、记录警告，并继续处理其他文件

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/subagents/bad.jsonl + session/subagents/good.jsonl
- 使用 unittest.mock.patch 模拟 _parse_subagent 对 bad.jsonl 抛出 RuntimeError

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 使用 mock 使 _parse_subagent 对 bad.jsonl 抛出 RuntimeError | mock 配置完成 |
| 2 | `resolver.resolve(session_dir)` | 返回 list 长度为 1 |
| 3 | `assert result[0].session_id == "good"` | 仅正常文件被保留 |
| 4 | 检查 caplog.records | 包含 warning 级别日志 |

### 验证点

- 返回 1 个 SubagentSession（bad 被跳过，good 被保留）
- result[0].session_id == "good"
- 日志中有 warning 记录

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestNUnexpectedExceptionHandled (2 tests: test_unexpected_exception_skipped, test_warning_logged_for_unexpected_exception)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-BNDRY-004-001

### 关联需求

FR-006 AC-2（空 subagents/ 目录边界条件）

### 测试目标

验证空 subagents/ 目录（存在但无 .jsonl 文件）返回空列表，无异常

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/main.jsonl + session/subagents/（空目录）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `resolver = SubagentResolver(); result = resolver.resolve(session_dir)` | 返回 list |
| 2 | `assert result == []` | 空列表 |

### 验证点

- 返回值为空列表 []
- 无异常

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestEEmptySubagentsDir (1 test: test_empty_dir_returns_empty_list)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-BNDRY-004-002

### 关联需求

FR-006（非 .jsonl 文件过滤）

### 测试目标

验证 subagents/ 目录中的 .txt、.log、.png 等非 .jsonl 文件被忽略，仅 .jsonl 文件被解析

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/subagents/notes.txt + session/subagents/debug.log + session/subagents/image.png + session/subagents/agent.jsonl（3 行有效 JSONL）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 仅含非 .jsonl 文件时调用 resolve() | 返回空列表 [] |
| 2 | 混合 .jsonl 和非 .jsonl 时调用 resolve() | 返回 list 长度为 1 |
| 3 | `assert result[0].session_id == "agent"` | 仅 agent.jsonl 被解析 |

### 验证点

- 仅 .jsonl 文件被解析（非 .jsonl 文件被忽略）
- 混合文件时仅 agent.jsonl 产出 SubagentSession
- 全部为非 .jsonl 时返回空列表

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestFNonJsonlFilesIgnored (2 tests: test_non_jsonl_files_ignored, test_jsonl_alongside_non_jsonl)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-BNDRY-004-003

### 关联需求

FR-006（.meta.json 缺失 → meta 为 None）

### 测试目标

验证 .jsonl 文件无对应 .meta.json 时，SubagentSession.meta 为 None，无异常

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/subagents/nometa.jsonl（5 行有效 JSONL），无 .meta.json

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `resolver = SubagentResolver(); result = resolver.resolve(session_dir)` | 返回 list 长度为 1 |
| 2 | `assert result[0].meta is None` | meta 为 None |

### 验证点

- SubagentSession.meta 为 None
- 无异常抛出

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestIMetaMissing (2 tests: test_meta_none_without_meta_file, test_no_exception_without_meta_file)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-BNDRY-004-004

### 关联需求

FR-006（损坏 .meta.json → meta 为 None + 警告）

### 测试目标

验证 .meta.json 文件内容为无效 JSON 时，meta 为 None，记录警告，且子会话本身仍正常解析

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/subagents/agent1.jsonl（5 行有效 JSONL）+ session/subagents/agent1.meta.json（内容："{broken"）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `resolver = SubagentResolver(); result = resolver.resolve(session_dir)` | 返回 list 长度为 1 |
| 2 | `assert result[0].meta is None` | 损坏 meta 时 meta 为 None |
| 3 | `assert len(result[0].messages) == 5` | 消息仍正常解析 |
| 4 | 检查 caplog.records | 至少一条 warning 记录 |

### 验证点

- SubagentSession.meta 为 None
- SubagentSession.messages 长度为 5（不受损坏 meta 影响）
- 日志中有 meta 解析失败的 warning

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestJMetaCorrupt (3 tests: test_meta_none_with_corrupt_meta, test_warning_logged_for_corrupt_meta, test_subagent_session_still_valid_with_corrupt_meta)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-BNDRY-004-005

### 关联需求

FR-006（.meta.json 部分字段缺失 → 空字符串默认值）

### 测试目标

验证 .meta.json 缺少 agentType 字段时，SubagentMeta.agent_type 默认为空字符串，description 仍正常解析

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/subagents/agent1.jsonl（3 行有效 JSONL）+ session/subagents/agent1.meta.json（内容：`{"description": "partial meta"}`，缺少 agentType）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `resolver = SubagentResolver(); result = resolver.resolve(session_dir)` | 返回 list 长度为 1 |
| 2 | `assert result[0].meta is not None` | meta 不为 None |
| 3 | `assert result[0].meta.agent_type == ""` | 缺失字段默认为空字符串 |
| 4 | `assert result[0].meta.description == "partial meta"` | 存在字段正确解析 |

### 验证点

- meta 不为 None（部分字段不导致整体失败）
- agent_type 为空字符串 ""
- description 为 "partial meta"

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestKMetaPartial (2 tests: test_missing_agent_type_defaults_empty_string, test_description_still_parsed)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-BNDRY-004-006

### 关联需求

FR-006（空 .jsonl 文件边界条件 — 0 字节）

### 测试目标

验证空（0 字节）.jsonl 文件仍产出有效 SubagentSession，其中 messages 为空列表，tree.roots 为空列表

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/subagents/empty.jsonl（0 字节空文件）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `resolver = SubagentResolver(); result = resolver.resolve(session_dir)` | 返回 list 长度为 1 |
| 2 | `assert result[0].messages == []` | messages 为空列表 |
| 3 | `assert result[0].tree.roots == []` | tree.roots 为空列表 |

### 验证点

- 空文件产出 1 个 SubagentSession（不被当作损坏文件跳过）
- messages 为空列表
- tree.roots 为空列表

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestLEmptyJsonlFile (3 tests: test_empty_file_creates_session, test_empty_file_empty_messages, test_empty_file_empty_tree_roots)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-BNDRY-004-007

### 关联需求

FR-006（session_id 从文件名 stem 派生）

### 测试目标

验证 session_id 从文件名 stem 派生（不含路径分隔符和扩展名）

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/subagents/my-agent-session.jsonl（3 行有效 JSONL）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `resolver = SubagentResolver(); result = resolver.resolve(session_dir)` | 返回 list 长度为 1 |
| 2 | `assert result[0].session_id == "my-agent-session"` | session_id 等于文件名 stem |
| 3 | `assert "/" not in session_id and "\\" not in session_id` | session_id 不含路径分隔符 |
| 4 | `assert not session_id.endswith(".jsonl")` | session_id 不含扩展名 |

### 验证点

- session_id == "my-agent-session"（文件名 stem）
- session_id 不含 "/" 或 "\" 或 ".jsonl"

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestOSessionIdDerivation (3 tests: test_session_id_is_file_stem, test_session_id_no_path_separator, test_session_id_no_extension)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-BNDRY-004-008

### 关联需求

FR-006 AC-5（多 .meta.json 正确关联 — 无交叉）

### 测试目标

验证多个 .meta.json 与对应 .jsonl 正确一对一关联，无交叉污染

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/subagents/agent-a.jsonl + session/subagents/agent-b.jsonl + session/subagents/agent-c.jsonl，以及对应的 .meta.json（agent-a: coder/writes code, agent-b: reviewer/reviews PRs, agent-c: tester/writes tests）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `resolver = SubagentResolver(); result = resolver.resolve(session_dir)` | 返回 list 长度为 3 |
| 2 | 检查 agent-a 的 meta | meta.agent_type == "coder", description == "writes code" |
| 3 | 检查 agent-b 的 meta | meta.agent_type == "reviewer", description == "reviews PRs" |
| 4 | 检查 agent-c 的 meta | meta.agent_type == "tester", description == "writes tests" |
| 5 | 交叉验证：alpha 的 meta.agent_type 不等于 type-b | 无交叉关联 |

### 验证点

- 3 个 SubagentSession 全部返回
- 每个会话的 meta 各自正确关联（agent-a → coder, agent-b → reviewer, agent-c → tester）
- 无交叉关联（alpha 不含 beta 的 meta）

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestQMultiMetaAssociation (3 tests: test_all_three_sessions_returned, test_meta_correctly_associated, test_no_cross_contamination)
- **Test Type**: Real
- **结果**: PASS

---

### 用例编号

ST-FUNC-004-009

### 关联需求

FR-006 AC-1（完整集成 — IAPI-001 + IAPI-005 联合验证）

### 测试目标

验证含 subagents/ 的会话目录下，子 Agent .jsonl 含 50 行混合消息类型时，SubagentSession.messages 正确包含所有消息类型，SubagentSession.tree 正确反映父子关系

### 前置条件

- Python 虚拟环境已激活
- PYTHONPATH=src
- 临时目录中已创建 session 目录：session/subagents/big-agent.jsonl（50 行混合消息类型：user/assistant/system 交替）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `resolver = SubagentResolver(); result = resolver.resolve(session_dir)` | 返回 list 长度为 1 |
| 2 | 检查消息类型集合 | 包含 UserMessage, AssistantMessage, SystemMessage |
| 3 | `assert len(result[0].messages) == 50` | 全部 50 行解析为 50 条消息 |
| 4 | 检查 tree.roots | >= 1 个根节点 |
| 5 | 检查 tree.children | >= 1 个子关系 |
| 6 | 检查 tree.by_uuid | 所有消息 UUID 均在 by_uuid 中 |

### 验证点

- messages 长度 == 50
- 消息类型包含 UserMessage, AssistantMessage, SystemMessage
- tree 正确反映 parent-child 关系
- tree.by_uuid 包含所有消息 UUID

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: tests/unit/test_subagent.py::TestPFullIntegration (4 tests: test_messages_include_all_types, test_message_count_matches_lines, test_tree_reflects_parent_child, test_tree_by_uuid_accessible)
- **Test Type**: Real
- **结果**: PASS

---

## 可追溯矩阵

| 用例 ID | 关联需求 | verification_step | 自动化测试 | Test Type | 结果 |
|---------|----------|-------------------|-----------|---------|------|
| ST-FUNC-004-001 | FR-006 AC-1 | 2 valid .jsonl -> 2 SubagentSession | TestAResolveTwoValidSubagents | Real | PASS |
| ST-FUNC-004-002 | FR-006 AC-5 | .meta.json -> SubagentMeta(agent_type, description) | TestBMetaLoading | Real | PASS |
| ST-FUNC-004-003 | FR-006 AC-4 | nested subagents/ -> recursive parsing | TestCNestedSubagents | Real | PASS |
| ST-FUNC-004-004 | FR-006 AC-2 | no subagents/ -> empty list, no error | TestDNoSubagentsDir | Real | PASS |
| ST-FUNC-004-005 | FR-006 AC-3 | corrupted file skipped, others parsed | TestGCorruptedFileSkipped | Real | PASS |
| ST-FUNC-004-006 | FR-006 AC-3 | warning log contains filename | TestHWarningContainsFilename | Real | PASS |
| ST-FUNC-004-007 | FR-006 | SessionParser.subagents property integration | TestMSessionParserSubagentsProperty | Real | PASS |
| ST-FUNC-004-008 | FR-006 | unexpected exception handled gracefully | TestNUnexpectedExceptionHandled | Real | PASS |
| ST-BNDRY-004-001 | FR-006 AC-2 | empty subagents/ dir -> empty list | TestEEmptySubagentsDir | Real | PASS |
| ST-BNDRY-004-002 | FR-006 | non-.jsonl files ignored | TestFNonJsonlFilesIgnored | Real | PASS |
| ST-BNDRY-004-003 | FR-006 | .meta.json missing -> meta is None | TestIMetaMissing | Real | PASS |
| ST-BNDRY-004-004 | FR-006 | corrupt .meta.json -> meta None + warn | TestJMetaCorrupt | Real | PASS |
| ST-BNDRY-004-005 | FR-006 | partial .meta.json -> empty string default | TestKMetaPartial | Real | PASS |
| ST-BNDRY-004-006 | FR-006 | empty .jsonl (0 bytes) -> valid session | TestLEmptyJsonlFile | Real | PASS |
| ST-BNDRY-004-007 | FR-006 | session_id derived from filename stem | TestOSessionIdDerivation | Real | PASS |
| ST-BNDRY-004-008 | FR-006 AC-5 | 3 .meta.json correctly associated, no cross | TestQMultiMetaAssociation | Real | PASS |
| ST-FUNC-004-009 | FR-006 AC-1 | full integration 50-line mixed types | TestPFullIntegration | Real | PASS |

## FR-006 Acceptance Criteria Verification

| AC | Description | Mapped Test Cases | Status |
|----|-------------|-------------------|--------|
| AC-1 | subagents/ 含 2 个有效 .jsonl → 2 个 SubagentSession | ST-FUNC-004-001, ST-FUNC-004-007, ST-FUNC-004-009 | PASS |
| AC-2 | 无 subagents/ → 无解析，无异常 | ST-FUNC-004-004, ST-BNDRY-004-001 | PASS |
| AC-3 | 损坏文件 → 跳过+警告，其余正常 | ST-FUNC-004-005, ST-FUNC-004-006, ST-FUNC-004-008 | PASS |
| AC-4 | 嵌套子 Agent → 递归解析 | ST-FUNC-004-003 | PASS |
| AC-5 | .meta.json → SubagentMeta 关联 | ST-FUNC-004-002, ST-BNDRY-004-003, ST-BNDRY-004-004, ST-BNDRY-004-005, ST-BNDRY-004-008 | PASS |

## Coverage

- Line: 96%
- Branch: 96%
- subagent.py Line: 95% (78 stmts, 4 miss at lines 142-143, 188-191)
- subagent.py Branch: 95% (22 branches, 1 BrPart)

## Real Test Case Execution Summary

| Metric | Count |
|--------|-------|
| Total Real Test Cases | 17 |
| Passed | 17 |
| Failed | 0 |
| Pending | 0 |

## Risks

- subagent.py 行 142-143（SubagentParseError re-raise 路径）和 188-191（非 dict meta 返回 None 路径）有未覆盖分支，但这些是防御性代码路径，实际使用中罕见触发
