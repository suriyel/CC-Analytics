# 测试用例集: Message tree construction

**Feature ID**: 2
**关联需求**: FR-003
**日期**: 2026-04-26
**测试标准**: ISO/IEC/IEEE 29119-3
**模板版本**: 1.0

## 摘要

| 类别 | 用例数 |
|------|--------|
| functional | 10 |
| boundary | 7 |
| error | 4 |
| ui | 0 |
| security | 0 |
| performance | 1 |
| **合计** | **22** |

---

### 用例编号

ST-FUNC-002-001

### 关联需求

FR-003 AC-1 / ATS 线性链

### 测试目标

验证线性链 A(uuid="a", parent=None) -> B(uuid="b", parent="a") -> C(uuid="c", parent="b") 构建树后，从 roots 出发遍历得 A -> B -> C

### 前置条件

- Python 虚拟环境已激活（`.venv/bin/activate`）
- PYTHONPATH 设置为 `src`
- Feature #1 已通过（`BaseMessage` 可用）

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `from session_parser.tree import MessageTree; from session_parser.models import BaseMessage` | 导入成功 |
| 2 | 构造消息 A(uuid="a", parent_uuid=None), B(uuid="b", parent_uuid="a"), C(uuid="c", parent_uuid="b") | 消息创建成功 |
| 3 | `tree = MessageTree.build([A, B, C])` | 无异常抛出 |
| 4 | 检查 `tree.roots` | 长度=1, roots[0].uuid=="a" |
| 5 | 检查 `tree.children["a"]` | 长度=1, children["a"][0].uuid=="b" |
| 6 | 检查 `tree.children["b"]` | 长度=1, children["b"][0].uuid=="c" |
| 7 | 检查 `tree.orphans` | 空列表 |
| 8 | 检查 `tree.by_uuid` | 包含 a:A, b:B, c:C 共 3 条 |
| 9 | 检查 `tree.warnings` | 空列表 |

### 验证点

- roots 仅含 A
- children 正确链接 A->B, B->C
- 无 orphan 和 warning

### 后置检查

- 无需清理（纯内存操作）

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: Design T01
- **Test Type**: Real

---

### 用例编号

ST-FUNC-002-002

### 关联需求

FR-003 AC-2 / ATS 分支

### 测试目标

验证分支点场景：B 和 C 的 parent_uuid 均为 A，A 有两个子节点 [B, C] 表示 sidechain 分支

### 前置条件

- Python 虚拟环境已激活
- Feature #1 已通过

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A(uuid="a", parent=None), B(uuid="b", parent="a"), C(uuid="c", parent="a") | 消息创建成功 |
| 2 | `tree = MessageTree.build([A, B, C])` | 无异常 |
| 3 | 检查 `tree.roots` | 长度=1, roots[0].uuid=="a" |
| 4 | 检查 `tree.children["a"]` | 长度=2, 子节点 uuid 集合 == {"b", "c"} |
| 5 | 检查 `tree.children["b"]` | 空列表（B 为叶子） |
| 6 | 检查 `tree.children["c"]` | 空列表（C 为叶子） |

### 验证点

- A 是唯一根节点
- A 的 children 包含 B 和 C 两个子节点
- B 和 C 无子节点

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: Design T02
- **Test Type**: Real

---

### 用例编号

ST-FUNC-002-003

### 关联需求

FR-003 AC-3 / ATS 孤立

### 测试目标

验证孤立节点检测：parent_uuid 引用不存在的 UUID 时，该消息进入 orphans 列表并产生警告

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A(uuid="a", parent=None), X(uuid="x", parent="nonexistent") | 消息创建成功 |
| 2 | `tree = MessageTree.build([A, X])` | 无异常 |
| 3 | 检查 `tree.orphans` | 长度=1, orphans[0].uuid=="x" |
| 4 | 检查 `tree.warnings` | 至少一条含 "orphan" 的警告 |
| 5 | 检查 `tree.roots` | 仅含 A，不含 X |
| 6 | 检查 `tree.children["a"]` | 空列表 |

### 验证点

- X 进入 orphans 列表
- orphans 不出现在 roots 或 children 中
- 产生 orphan 相关警告

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: Design T03
- **Test Type**: Real

---

### 用例编号

ST-FUNC-002-004

### 关联需求

FR-003 AC-4 / ATS 边界

### 测试目标

验证空会话（零消息）构建树时返回空树且无异常

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | `tree = MessageTree.build([])` | 无异常 |
| 2 | 检查 `tree.roots` | 空列表 |
| 3 | 检查 `tree.children` | 空字典 |
| 4 | 检查 `tree.orphans` | 空列表 |
| 5 | 检查 `tree.by_uuid` | 空字典 |
| 6 | 检查 `tree.warnings` | 空列表 |
| 7 | 检查返回类型 | `isinstance(tree, MessageTree)` 为 True |

### 验证点

- 所有集合为空
- 返回 MessageTree 实例（非 None）
- 无异常抛出

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: Design T04
- **Test Type**: Real

---

### 用例编号

ST-FUNC-002-005

### 关联需求

FR-003 AC-5 / ATS 边界

### 测试目标

验证单根节点树：一条无 parent_uuid 的消息构成仅含一个根节点的树

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A(uuid="a", parent=None) | 消息创建成功 |
| 2 | `tree = MessageTree.build([A])` | 无异常 |
| 3 | 检查 `tree.roots` | 长度=1, roots[0].uuid=="a" |
| 4 | 检查 `tree.children["a"]` | 空列表 |
| 5 | 检查 `tree.orphans` | 空列表 |
| 6 | 检查 `tree.by_uuid["a"]` | 指向 A 实例 |

### 验证点

- roots 仅含 A
- children["a"] 为空（无子节点）
- 无 orphan

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: Design T05
- **Test Type**: Real

---

### 用例编号

ST-FUNC-002-006

### 关联需求

FR-003 AC-6 / ATS 重复UUID

### 测试目标

验证重复 UUID 处理：两条消息 uuid 相同时，后者覆盖前者并产生警告

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A1(uuid="dup", parent=None, session_id="first"), A2(uuid="dup", parent=None, session_id="second") | 消息创建成功 |
| 2 | `tree = MessageTree.build([A1, A2])` | 无异常 |
| 3 | 检查 `tree.by_uuid["dup"]` | 等于 A2（后者覆盖前者）, session_id=="second" |
| 4 | 检查 `tree.warnings` | 至少一条含 "duplicate" 的警告 |
| 5 | 检查 `tree.roots` | 长度=1, roots[0] is A2 |

### 验证点

- by_uuid["dup"] 指向 A2（后一条）
- 产生 duplicate 警告
- 去重后 roots 只有一个节点

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: Design T06
- **Test Type**: Real

---

### 用例编号

ST-FUNC-002-007

### 关联需求

FR-003 / IAPI-005 Schema 验证

### 测试目标

验证 MessageTree 返回对象包含全部 5 个属性（roots, children, orphans, by_uuid, warnings），类型正确

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造任意非空消息列表 | 消息创建成功 |
| 2 | `tree = MessageTree.build(messages)` | 无异常 |
| 3 | 检查 `hasattr(tree, "roots")` 且 `isinstance(tree.roots, list)` | True |
| 4 | 检查 `hasattr(tree, "children")` 且 `isinstance(tree.children, dict)` | True |
| 5 | 检查 `hasattr(tree, "orphans")` 且 `isinstance(tree.orphans, list)` | True |
| 6 | 检查 `hasattr(tree, "by_uuid")` 且 `isinstance(tree.by_uuid, dict)` | True |
| 7 | 检查 `hasattr(tree, "warnings")` 且 `isinstance(tree.warnings, list)` | True |

### 验证点

- 5 个属性均存在且类型正确

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: Design T13
- **Test Type**: Real

---

### 用例编号

ST-FUNC-002-008

### 关联需求

FR-003 / IAPI-005 双根场景

### 测试目标

验证两条独立线性链 A->B->C 和 D->E 构成双根树

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A->B->C 链和 D->E 链共 5 条消息 | 消息创建成功 |
| 2 | `tree = MessageTree.build([A, B, C, D, E])` | 无异常 |
| 3 | 检查 `tree.roots` | 2 个根, uuid 集合 == {"a", "d"} |
| 4 | 检查 `tree.children` | a:[B], b:[C], d:[E] |
| 5 | 检查 `tree.by_uuid` | 包含 5 条消息 |
| 6 | 检查 `tree.orphans` | 空列表 |

### 验证点

- 双根被正确记录
- 两条链的父子关系正确
- 无 orphan

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: Design T09
- **Test Type**: Real

---

### 用例编号

ST-FUNC-002-009

### 关联需求

FR-003 AC-3 / ATS 孤立（多孤立节点）

### 测试目标

验证多个孤立节点均被正确检测和记录

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A(uuid="a", parent=None), X(uuid="x", parent="z"), Y(uuid="y", parent="missing") | 消息创建成功 |
| 2 | `tree = MessageTree.build([A, X, Y])` | 无异常 |
| 3 | 检查 `tree.orphans` | 长度=2, uuid 集合 == {"x", "y"} |
| 4 | 检查 `tree.warnings` | 至少 2 条含 "orphan" 的警告 |

### 验证点

- 两个孤立节点均被记录
- 每个孤立节点产生一条警告

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: Design T10
- **Test Type**: Real

---

### 用例编号

ST-FUNC-002-010

### 关联需求

FR-003 / §Implementation Summary

### 测试目标

验证混合消息类型（UserMessage, AssistantMessage, SystemMessage）在树中正确构建

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 UserMessage("a", None), AssistantMessage("b", "a"), SystemMessage("c", "b") | 消息创建成功 |
| 2 | `tree = MessageTree.build([A, B, C])` | 无异常 |
| 3 | 检查 `tree.roots[0]` | isinstance UserMessage |
| 4 | 检查 `tree.children["a"][0]` | isinstance AssistantMessage |
| 5 | 检查 `tree.children["b"][0]` | isinstance SystemMessage |

### 验证点

- 不同消息类型在树中均被正确处理
- 类型信息不丢失

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: functional
- **已自动化**: Yes
- **测试引用**: Design T17
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-002-001

### 关联需求

FR-003 AC-3 + ATS ASM-002

### 测试目标

验证 parent_uuid 为 None 的消息被正确识别为根节点，而非孤立节点

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A(uuid="a", parent=None), X(uuid="x", parent=None) | 消息创建成功 |
| 2 | `tree = MessageTree.build([A, X])` | 无异常 |
| 3 | 检查 `tree.roots` | 2 个根, uuid 集合 == {"a", "x"} |
| 4 | 检查 `tree.orphans` | 空列表 |

### 验证点

- parent_uuid=None 的消息全部进入 roots
- 无任何消息被误判为 orphan

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: Design T16
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-002-002

### 关联需求

§Implementation Summary Boundary Conditions (uuid=None)

### 测试目标

验证 uuid 为 None 的消息不进入 by_uuid，但作为根节点正常存在

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A(uuid=None, parent=None) | 消息创建成功 |
| 2 | `tree = MessageTree.build([A])` | 无异常 |
| 3 | 检查 `tree.by_uuid` | 不含 None 键和 "None" 键 |
| 4 | 检查 `tree.roots` | 包含 A |

### 验证点

- None UUID 不导致 KeyError
- 消息仍出现在 roots 中

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: Design T07
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-002-003

### 关联需求

§Implementation Summary Boundary Conditions (uuid=None child)

### 测试目标

验证 uuid 为 None 但 parent_uuid 指向已存在 UUID 的消息，作为子节点正确关联

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A(uuid="a", parent=None), B(uuid=None, parent="a") | 消息创建成功 |
| 2 | `tree = MessageTree.build([A, B])` | 无异常 |
| 3 | 检查 `tree.by_uuid` | 不含 None 键 |
| 4 | 检查 `tree.children["a"]` | 包含 B, 长度=1 |

### 验证点

- None UUID 子消息不被索引到 by_uuid
- 但通过 parent_uuid 正确关联到父节点

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: Design T08
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-002-004

### 关联需求

§Implementation Summary Boundary Conditions (empty string uuid)

### 测试目标

验证空字符串 UUID "" 被视为有效 key

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A(uuid="", parent=None) | 消息创建成功 |
| 2 | `tree = MessageTree.build([A])` | 无异常 |
| 3 | 检查 `tree.by_uuid[""]` | 指向 A 实例 |
| 4 | 检查 `tree.roots` | 包含 A |

### 验证点

- 空字符串 UUID 不引发异常
- 被视为有效 key 进入 by_uuid 和 roots

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: Design T11
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-002-005

### 关联需求

§Interface Contract + IAPI-004

### 测试目标

验证自引用 UUID（parent_uuid == uuid）不导致无限递归或崩溃

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A(uuid="a", parent="a") | 消息创建成功 |
| 2 | `tree = MessageTree.build([A])` | 无异常，不崩溃 |
| 3 | 检查 `tree.by_uuid["a"]` | 指向 A |
| 4 | 检查 `tree.children["a"]` | 包含 A（自己是自己的子节点） |
| 5 | 检查 `tree.roots` | 不包含 A（parent_uuid 非 None） |

### 验证点

- 自引用不导致无限递归
- A 不进入 roots（因为 parent_uuid 非 None）
- A 进入 children["a"]

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: Design T14
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-002-006

### 关联需求

§Implementation Summary (children ordering)

### 测试目标

验证同一父节点下的子节点按输入顺序排列

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A(uuid="a", parent=None), B(uuid="b", parent="a"), C(uuid="c", parent="a"), D(uuid="d", parent="a") | 消息创建成功 |
| 2 | `tree = MessageTree.build([A, B, C, D])` | 无异常 |
| 3 | 检查 `tree.children["a"]` | 子节点 uuid 顺序 == ["b", "c", "d"] |

### 验证点

- 子节点顺序与输入顺序一致

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: Design Flowchart Branch
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-002-007

### 关联需求

§Implementation Summary (None uuid + nonexistent parent)

### 测试目标

验证 uuid=None 且 parent_uuid 指向不存在 UUID 的消息被归类为 orphan

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A(uuid=None, parent="nonexistent") | 消息创建成功 |
| 2 | `tree = MessageTree.build([A])` | 无异常 |
| 3 | 检查 `tree.orphans` | 包含 A |
| 4 | 检查 `tree.roots` | 不包含 A |

### 验证点

- uuid=None + parent_uuid 不存在 -> orphan
- 不进入 roots

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: boundary
- **已自动化**: Yes
- **测试引用**: Design Flowchart Branch
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-002-008

### 关联需求

FR-003 AC-6 / ATS 重复UUID（不同 parent）

### 测试目标

验证重复 UUID 且第二条消息 parent_uuid 指向不存在的 UUID 时，后者覆盖前者并成为 orphan

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A1(uuid="dup", parent=None), A2(uuid="dup", parent="other") | 消息创建成功 |
| 2 | `tree = MessageTree.build([A1, A2])` | 无异常 |
| 3 | 检查 `tree.by_uuid["dup"]` | 指向 A2（后者覆盖） |
| 4 | 检查 `tree.orphans` | 包含 A2（parent "other" 不存在） |
| 5 | 检查 `tree.roots` | 不含 uuid="dup" 的消息 |

### 验证点

- 后者覆盖前者
- 覆盖后的消息 parent 不存在 -> orphan
- 不出现在 roots

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: error
- **已自动化**: Yes
- **测试引用**: Design T12
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-002-009

### 关联需求

FR-003 AC-3 / ATS 孤立（orphan 不在 children 中）

### 测试目标

验证孤立节点不作为任何消息的子节点出现，也不出现在 roots 中

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A(uuid="a", parent=None), X(uuid="x", parent="z"), Y(uuid="y", parent="missing") | 消息创建成功 |
| 2 | `tree = MessageTree.build([A, X, Y])` | 无异常 |
| 3 | 遍历 tree.children 的所有 value | X 和 Y 不出现在任何 children 列表中 |
| 4 | 检查 tree.roots | 仅含 A |

### 验证点

- orphan 不在 children 中
- orphan 不在 roots 中

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: error
- **已自动化**: Yes
- **测试引用**: Design T03/T10
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-002-010

### 关联需求

FR-003 AC-6 / ATS 重复UUID（覆盖后 roots 一致性）

### 测试目标

验证重复 UUID 去重后，roots 中仅包含去重后的消息，不出现被覆盖的前一条

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A1(uuid="dup", parent=None, session_id="old"), A2(uuid="dup", parent=None, session_id="new") | 消息创建成功 |
| 2 | `tree = MessageTree.build([A1, A2])` | 无异常 |
| 3 | 检查 `tree.roots` | 长度=1, roots[0] is A2 |
| 4 | 检查 A1 不在 roots 中 | `A1 not in tree.roots` |

### 验证点

- roots 中只有去重后的消息（A2）
- 被覆盖的 A1 不在任何集合中

### 后置检查

- 无需清理

### 元数据

- **优先级**: High
- **类别**: error
- **已自动化**: Yes
- **测试引用**: Design T06
- **Test Type**: Real

---

### 用例编号

ST-BNDRY-002-011

### 关联需求

FR-003 AC-6 / ATS 重复UUID（duplicate 警告内容验证）

### 测试目标

验证重复 UUID 产生的警告包含正确的 UUID 值和 "latter overwrites former" 语义

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 A1(uuid="dup", parent=None), A2(uuid="dup", parent=None) | 消息创建成功 |
| 2 | `tree = MessageTree.build([A1, A2])` | 无异常 |
| 3 | 找到 duplicate 警告 | 包含 UUID 值 "dup" |
| 4 | 检查警告语义 | 包含 "overwrites" 或 "latter" |

### 验证点

- 警告包含重复的 UUID 值
- 警告语义指示后者覆盖前者

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: error
- **已自动化**: Yes
- **测试引用**: Design T06
- **Test Type**: Real

---

### 用例编号

ST-PERF-002-001

### 关联需求

§Implementation Summary Boundary Conditions

### 测试目标

验证 10000 条线性链消息可在合理时间内构建树（无 O(n^2) 性能问题）

### 前置条件

- Python 虚拟环境已激活

### 测试步骤

| Step | 操作 | 预期结果 |
| ---- | ---- | -------- |
| 1 | 构造 10000 条线性链消息 (0->1->2->...->9999) | 消息创建成功 |
| 2 | `tree = MessageTree.build(messages)` | 无异常，5 秒内完成 |
| 3 | 检查 `len(tree.by_uuid)` | == 10000 |
| 4 | 检查 `len(tree.roots)` | == 1 |
| 5 | 检查 `tree.by_uuid["9999"]` | 存在且 uuid=="9999" |
| 6 | 检查 `tree.children["9998"]` | 子节点 uuid=="9999" |

### 验证点

- 10000 条消息正确构建
- 无性能异常
- 最后一条消息可正确索引

### 后置检查

- 无需清理

### 元数据

- **优先级**: Medium
- **类别**: performance
- **已自动化**: Yes
- **测试引用**: Design T15
- **Test Type**: Real

---

## 可追溯矩阵

| 用例 ID | 关联需求 | verification_step | 自动化测试 | Test Type | 结果 |
|---------|----------|-------------------|-----------|---------|------|
| ST-FUNC-002-001 | FR-003 AC-1 | T01: 线性链 A->B->C 遍历 | Yes | Real | PASS |
| ST-FUNC-002-002 | FR-003 AC-2 | T02: 分支点 B,C parent=A | Yes | Real | PASS |
| ST-FUNC-002-003 | FR-003 AC-3 | T03: 孤立节点+警告 | Yes | Real | PASS |
| ST-FUNC-002-004 | FR-003 AC-4 | T04: 空会话空树 | Yes | Real | PASS |
| ST-FUNC-002-005 | FR-003 AC-5 | T05: 单根节点 | Yes | Real | PASS |
| ST-FUNC-002-006 | FR-003 AC-6 | T06: 重复UUID后者覆盖+警告 | Yes | Real | PASS |
| ST-FUNC-002-007 | IAPI-005 | T13: Schema 5属性验证 | Yes | Real | PASS |
| ST-FUNC-002-008 | IAPI-005 | T09: 双根场景 | Yes | Real | PASS |
| ST-FUNC-002-009 | FR-003 AC-3 | T10: 多孤立节点 | Yes | Real | PASS |
| ST-FUNC-002-010 | §Boundary | T17: 混合消息类型 | Yes | Real | PASS |
| ST-BNDRY-002-001 | ATS ASM-002 | T16: parent=None 是 root 非 orphan | Yes | Real | PASS |
| ST-BNDRY-002-002 | §Boundary uuid=None | T07: None UUID 不进 by_uuid | Yes | Real | PASS |
| ST-BNDRY-002-003 | §Boundary uuid=None child | T08: None UUID 子节点关联 | Yes | Real | PASS |
| ST-BNDRY-002-004 | §Boundary empty uuid | T11: 空字符串 UUID 有效 | Yes | Real | PASS |
| ST-BNDRY-002-005 | §Interface self-ref | T14: 自引用不崩溃 | Yes | Real | PASS |
| ST-BNDRY-002-006 | §Flowchart | 子节点顺序保持 | Yes | Real | PASS |
| ST-BNDRY-002-007 | §Flowchart | None uuid+不存在parent->orphan | Yes | Real | PASS |
| ST-BNDRY-002-008 | FR-003 AC-6 | T12: 重复UUID不同parent | Yes | Real | PASS |
| ST-BNDRY-002-009 | FR-003 AC-3 | T03/T10: orphan 隔离性 | Yes | Real | PASS |
| ST-BNDRY-002-010 | FR-003 AC-6 | T06: 去重后 roots 一致性 | Yes | Real | PASS |
| ST-BNDRY-002-011 | FR-003 AC-6 | T06: duplicate 警告内容 | Yes | Real | PASS |
| ST-PERF-002-001 | §Boundary 10K | T15: 10K 线性链 | Yes | Real | PASS |

> 结果 valid values: `PENDING`, `PASS`, `FAIL`, `MANUAL-PASS`, `MANUAL-FAIL`, `BLOCKED`, `PENDING-MANUAL`

## Real Test Case Execution Summary

| Metric | Count |
|--------|-------|
| Total Real Test Cases | 22 |
| Passed | 22 |
| Failed | 0 |
| Pending | 0 |

> Real test cases = test cases with Test Type `Real` (executed against a real running environment, not Mock).
> Any Real test case FAIL blocks the feature from being marked `"passing"` — must be fixed and re-executed.

## ATS Category Coverage

| ATS Category | ST Cases | AC Covered |
|-------------|----------|------------|
| FUNC: 线性链 | ST-FUNC-002-001, ST-FUNC-002-008 | AC-1 |
| FUNC: 分支 | ST-FUNC-002-002 | AC-2 |
| FUNC+BNDRY: 孤立 | ST-FUNC-002-003, ST-FUNC-002-009, ST-BNDRY-002-009 | AC-3 |
| FUNC+BNDRY: 重复UUID | ST-FUNC-002-006, ST-BNDRY-002-008, ST-BNDRY-002-010, ST-BNDRY-002-011 | AC-6 |
| FUNC+BNDRY: 边界 | ST-FUNC-002-004, ST-FUNC-002-005, ST-BNDRY-002-001~007 | AC-4, AC-5 |
