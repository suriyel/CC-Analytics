# CC-Analytics Session Parser — 验收测试策略（Acceptance Test Strategy）

**日期（Date）**: 2026-04-26
**状态（Status）**: Approved
**SRS 参考（SRS Reference）**: docs/plans/2026-04-26-session-parser-srs.md
**Design 参考（Design Reference）**: docs/plans/2026-04-26-session-parser-design.md

## 1. 范围

9 FR (FR-001, FR-002a, FR-002b, FR-003, FR-004, FR-006, FR-008, FR-009, FR-010) + 3 NFR (NFR-001, NFR-002, NFR-003)。无 IFR。4 个特性（P0: 解析+类型建模, P1: 消息树, P1: 增量解析, P2: 子Agent）。

延期需求 FR-005（可配置消息过滤）、FR-007（文件变更监听）不在本 ATS 映射范围内，参见 SRS §1.2 deferred backlog。

## 2. 需求→验收场景映射表

| Req ID | Requirement Summary | Acceptance Scenarios | Required Categories | Priority | Notes |
|--------|---------------------|----------------------|---------------------|----------|-------|
| FR-001 | JSONL 会话解析 | ① 100行全量解析为typed对象 ② 空行跳过继续 ③ 缺type→UnknownMessage+warn ④ 路径不存在→FileNotFoundError | FUNC, BNDRY | Critical | — |
| FR-002a | 核心消息类型-user | ① user→UserMessage(uuid,parentUuid,timestamp,sessionId,cwd) ② content为string时保留 ③ content为list[ContentBlock]时解析 | FUNC, BNDRY | Critical | @parametrize |
| FR-002a | 核心消息类型-assistant | ① assistant→AssistantMessage(uuid,requestId,content blocks) ② 空content数组→0 blocks | FUNC, BNDRY | Critical | — |
| FR-002a | 核心消息类型-system | ① system→SystemMessage(subtype,level,content) ② 可选字段durationMs/messageCount缺失→None | FUNC, BNDRY | Critical | — |
| FR-002b | 辅助类型-attachment | attachment→AttachmentMessage(attachment dict含hook metadata) | FUNC | Critical | @parametrize |
| FR-002b | 辅助类型-custom-title | custom-title→CustomTitleMessage(custom_title str) | FUNC | Critical | @parametrize |
| FR-002b | 辅助类型-permission-mode | permission-mode→PermissionModeMessage(permission_mode str) | FUNC | Critical | @parametrize |
| FR-002b | 辅助类型-file-history | file-history-snapshot→FileHistorySnapshotMessage(snapshot, is_snapshot_update) | FUNC | Critical | @parametrize |
| FR-002b | 辅助类型-queue-op | queue-operation→QueueOperationMessage(operation, content) | FUNC | Critical | @parametrize |
| FR-002b | 辅助类型-agent-name | agent-name→AgentNameMessage(agent_name) | FUNC | Critical | @parametrize |
| FR-002b | 辅助类型-last-prompt | last-prompt→LastPromptMessage(last_prompt dict) | FUNC | Critical | @parametrize |
| FR-002b | 辅助类型-unknown | 未知type→UnknownMessage(raw_type保留原始字符串) | FUNC, BNDRY | Critical | — |
| FR-002b | 辅助类型-缺失字段 | 已知type缺少可选字段→None，不报错 | FUNC, BNDRY | Critical | — |
| FR-003 | 消息树-线性链 | A(无parent)→B(parent=A)→C(parent=B)：遍历A得A→B→C | FUNC | High | — |
| FR-003 | 消息树-分支 | B和C都parent=A：A.children=[B,C] sidechain分支 | FUNC | High | — |
| FR-003 | 消息树-孤立 | parentUuid指向不存在UUID：orphan节点+warn | FUNC, BNDRY | High | ASM-002 violation |
| FR-003 | 消息树-重复UUID | 两条消息uuid相同：后一条覆盖前一条+warn | FUNC, BNDRY | High | ASM-002 violation |
| FR-003 | 消息树-边界 | 空会话→空树；单根→单节点无children | FUNC, BNDRY | High | — |
| FR-004 | 内容块-text | text→TextContentBlock(text字段) | FUNC | Critical | @parametrize |
| FR-004 | 内容块-thinking | thinking→ThinkingContentBlock(thinking字段) | FUNC | Critical | @parametrize |
| FR-004 | 内容块-tool_use | tool_use→ToolUseContentBlock(id,name,input) | FUNC | Critical | @parametrize |
| FR-004 | 内容块-tool_result | user消息中tool_result→ToolResultContentBlock(tool_use_id,content,is_error) | FUNC | Critical | — |
| FR-004 | 内容块-边界 | 空content数组→0 blocks无报错；未知类型→GenericContentBlock+warn | FUNC, BNDRY | Critical | — |
| FR-006 | 子Agent-正常 | subagents/含2个.jsonl→2个SubagentSession关联主会话 | FUNC | High | — |
| FR-006 | 子Agent-无目录 | 无subagents/→无子解析无报错 | FUNC, BNDRY | High | — |
| FR-006 | 子Agent-损坏 | subagents/含损坏文件→跳过+warn，其余正常 | FUNC, BNDRY | High | — |
| FR-006 | 子Agent-嵌套 | 子Agent自身含subagents/→递归解析 | FUNC | High | — |
| FR-006 | 子Agent-meta | .meta.json→SubagentMeta(agent_type,description)关联 | FUNC | High | — |
| FR-008 | 增量-追加 | 已解析100行+追加5行→105行，仅解析后5行 | FUNC, PERF | High | — |
| FR-008 | 增量-无新增 | 触发update但文件未变→0 new messages无报错 | FUNC, BNDRY | High | — |
| FR-008 | 增量-非追加 | 文件大小减小或行数不匹配→warn+全量重解析 | FUNC, BNDRY | High | — |
| FR-009 | 容错-中间截断 | 第50行截断JSON→跳过+warn(行号50)+51行后正常 | FUNC, BNDRY | Critical | — |
| FR-009 | 容错-末尾截断 | 最后一行不完整→跳过+warn+前序行正常 | FUNC, BNDRY | Critical | — |
| FR-009 | 容错-全部损坏 | 每行都malformed→0 messages+逐行warn+无异常 | FUNC, BNDRY | Critical | — |
| FR-010 | 流式-100K行 | 100K行全部成功解析 | FUNC | High | 基准文件 |
| FR-010 | 流式-内存 | 100K行峰值内存≤1GB(tracemalloc测量) | PERF | High | NFR-001验证 |
| FR-010 | 流式-中断 | 解析中断后已解析对象保持有效可访问 | FUNC | High | — |
| NFR-001 | 内存≤1GB | tracemalloc测量100K行解析峰值内存≤1GB | PERF | High | 100K行基准文件 |
| NFR-002 | 解析率≥99.9% | pytest+故障注入fixture：注入5%截断行到1000行文件，有效行解析率≥99.9% | FUNC, BNDRY, PERF | High | SRS阈值≥99.9% |
| NFR-003 | mypy+docstring | ① mypy --strict零错误 ② 所有public函数/类/方法docstring覆盖100% | FUNC, BNDRY | Medium | — |
| INT-001 | 集成：解析→树 | parse()产出messages→MessageTree.build()正确构建树结构 | FUNC | High | IAPI-004→005 |
| INT-002 | 集成：增量+容错 | IncrementalParser追加行含截断→FR-009跳过→FR-008增量结果正确 | FUNC, BNDRY | High | IAPI-003 |
| INT-003 | 集成：子Agent递归 | SubagentResolver调用parse()→MessageTree→嵌套递归→meta关联 | FUNC | High | IAPI-001→005→006 |

## 3. 类别策略

| Category | Execution Constraint |
|----------|---------------------|
| FUNC | 每FR至少1 happy-path + 1 error/boundary场景；FR-002a/b/FR-004用@pytest.mark.parametrize覆盖消息类型矩阵 |
| BNDRY | 空输入（空文件、空目录、空content）、截断输入（末尾不完整JSON、中间截断）、超大输入（100K行）、缺失字段→None、未知类型→降级、重复UUID→覆盖+warn |
| PERF | NFR-001：tracemalloc测量100K行峰值内存≤1GB；NFR-002：pytest fixture注入截断行统计≥99.9%解析率；FR-008：增量vs全量性能对比 |
| SEC | 不适用 — 纯本地文件只读解析，无用户输入、无网络、无认证、无持久化 |

## Appendix: ATS 合规评审报告

### 评审轮次

**Cycle 1**: FAIL — 6 Major + 8 Minor + 1 CROSS-REF CONFLICT
**Cycle 2**: CONDITIONAL PASS — All Major defects fixed, user approved

### 修复的主要缺陷

1. NFR-003 补充 FUNC+BNDRY 类别
2. FR-002a/b 拆分为逐AC映射行（6→3+9→13行）
3. 新增 ASM-002 violation（重复UUID）场景
4. NFR-002 补充阈值（≥99.9%）+ 工具（pytest fixture）+ 参数（1000行/5%截断）
5. 新增 INT-001/002/003 跨特性集成场景
6. NFR-002 CROSS-REF CONFLICT 修复：ATS 补充 SRS §5 中 ≥99.9% 阈值
