"""Feature #2 ST (System Test) — Message tree construction (FR-003).

Black-box acceptance tests covering all ATS categories:
- FUNC: 线性链, 分支
- FUNC+BNDRY: 孤立, 重复UUID, 边界

Design doc: docs/features/2-message-tree-construction.md
SRS: FR-003 (docs/plans/2026-04-26-session-parser-srs.md)
ATS: docs/plans/2026-04-26-session-parser-ats.md

ST Case Doc: docs/test-cases/feature-2-message-tree-construction.md
"""

from __future__ import annotations

import pytest

from session_parser.models import (
    AssistantMessage,
    BaseMessage,
    SystemMessage,
    UserMessage,
)
from session_parser.tree import MessageTree


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _msg(uuid: str | None, parent_uuid: str | None = None, **extra) -> BaseMessage:
    """Create a minimal BaseMessage for tree construction tests."""
    return BaseMessage(uuid=uuid, parent_uuid=parent_uuid, **extra)


def _user(uuid: str | None, parent_uuid: str | None = None) -> UserMessage:
    return UserMessage(uuid=uuid, parent_uuid=parent_uuid, type="user")


def _assistant(uuid: str | None, parent_uuid: str | None = None) -> AssistantMessage:
    return AssistantMessage(uuid=uuid, parent_uuid=parent_uuid, type="assistant")


def _system(uuid: str | None, parent_uuid: str | None = None) -> SystemMessage:
    return SystemMessage(uuid=uuid, parent_uuid=parent_uuid, type="system")


# ===========================================================================
# ST-FUNC-002-001 — 线性链 A->B->C (FR-003 AC-1 / ATS 线性链)
# ===========================================================================


class TestSTLinearChain:
    """ST-FUNC-002-001: Linear chain A→B→C traversal.

    Traces To: FR-003 AC-1, ATS 线性链
    """

    def test_linear_chain_roots(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        tree = MessageTree.build([a, b, c])

        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "a"

    def test_linear_chain_children_links(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        tree = MessageTree.build([a, b, c])

        assert tree.children["a"][0].uuid == "b"
        assert tree.children["b"][0].uuid == "c"

    def test_linear_chain_no_orphans_no_warnings(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        tree = MessageTree.build([a, b, c])

        assert tree.orphans == []
        assert tree.warnings == []

    def test_linear_chain_by_uuid_complete(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        tree = MessageTree.build([a, b, c])

        assert len(tree.by_uuid) == 3
        assert tree.by_uuid["a"] is a
        assert tree.by_uuid["b"] is b
        assert tree.by_uuid["c"] is c


# ===========================================================================
# ST-FUNC-002-002 — 分支点 (FR-003 AC-2 / ATS 分支)
# ===========================================================================


class TestSTBranchPoint:
    """ST-FUNC-002-002: Branch point B,C both parent=A.

    Traces To: FR-003 AC-2, ATS 分支
    """

    def test_branch_a_has_two_children(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "a")
        tree = MessageTree.build([a, b, c])

        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "a"
        children_uuids = {ch.uuid for ch in tree.children["a"]}
        assert children_uuids == {"b", "c"}
        assert len(tree.children["a"]) == 2

    def test_branch_leaves_have_no_children(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "a")
        tree = MessageTree.build([a, b, c])

        assert tree.children.get("b", []) == []
        assert tree.children.get("c", []) == []


# ===========================================================================
# ST-FUNC-002-003 — 孤立节点 (FR-003 AC-3 / ATS 孤立)
# ===========================================================================


class TestSTOrphanNode:
    """ST-FUNC-002-003: Orphan node detection + warning.

    Traces To: FR-003 AC-3, ATS 孤立
    """

    def test_orphan_in_orphans_list(self) -> None:
        a = _msg("a", None)
        x = _msg("x", "nonexistent")
        tree = MessageTree.build([a, x])

        assert len(tree.orphans) == 1
        assert tree.orphans[0].uuid == "x"

    def test_orphan_not_in_roots(self) -> None:
        a = _msg("a", None)
        x = _msg("x", "nonexistent")
        tree = MessageTree.build([a, x])

        root_uuids = [m.uuid for m in tree.roots]
        assert "x" not in root_uuids

    def test_orphan_warning_recorded(self) -> None:
        a = _msg("a", None)
        x = _msg("x", "nonexistent")
        tree = MessageTree.build([a, x])

        assert any("orphan" in w.lower() for w in tree.warnings)

    def test_orphan_root_still_correct(self) -> None:
        a = _msg("a", None)
        x = _msg("x", "nonexistent")
        tree = MessageTree.build([a, x])

        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "a"
        assert tree.children.get("a", []) == []


# ===========================================================================
# ST-FUNC-002-004 — 空会话 (FR-003 AC-4 / ATS 边界)
# ===========================================================================


class TestSTEmptySession:
    """ST-FUNC-002-004: Empty session → empty tree.

    Traces To: FR-003 AC-4, ATS 边界
    """

    def test_empty_tree_all_empty(self) -> None:
        tree = MessageTree.build([])

        assert tree.roots == []
        assert tree.children == {}
        assert tree.orphans == []
        assert tree.by_uuid == {}
        assert tree.warnings == []

    def test_empty_tree_is_message_tree(self) -> None:
        tree = MessageTree.build([])
        assert isinstance(tree, MessageTree)


# ===========================================================================
# ST-FUNC-002-005 — 单根节点 (FR-003 AC-5 / ATS 边界)
# ===========================================================================


class TestSTSingleRoot:
    """ST-FUNC-002-005: Single root message → single node tree.

    Traces To: FR-003 AC-5, ATS 边界
    """

    def test_single_root_node(self) -> None:
        a = _msg("a", None)
        tree = MessageTree.build([a])

        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "a"
        assert tree.children["a"] == []
        assert tree.orphans == []
        assert tree.by_uuid["a"] is a


# ===========================================================================
# ST-FUNC-002-006 — 重复UUID (FR-003 AC-6 / ATS 重复UUID)
# ===========================================================================


class TestSTDuplicateUUID:
    """ST-FUNC-002-006: Duplicate UUID → latter overwrites + warning.

    Traces To: FR-003 AC-6, ATS 重复UUID
    """

    def test_latter_wins(self) -> None:
        a1 = _msg("dup", None, session_id="first")
        a2 = _msg("dup", None, session_id="second")
        tree = MessageTree.build([a1, a2])

        assert tree.by_uuid["dup"] is a2
        assert tree.by_uuid["dup"].session_id == "second"

    def test_duplicate_warning(self) -> None:
        a1 = _msg("dup", None)
        a2 = _msg("dup", None)
        tree = MessageTree.build([a1, a2])

        assert any("duplicate" in w.lower() for w in tree.warnings)

    def test_single_root_after_dedup(self) -> None:
        a1 = _msg("dup", None)
        a2 = _msg("dup", None)
        tree = MessageTree.build([a1, a2])

        assert len(tree.roots) == 1
        assert tree.roots[0] is a2


# ===========================================================================
# ST-FUNC-002-007 — Schema 验证 (IAPI-005)
# ===========================================================================


class TestSTSchemaValidation:
    """ST-FUNC-002-007: MessageTree has all 5 required attributes.

    Traces To: IAPI-005
    """

    def test_all_five_attributes(self) -> None:
        a = _msg("a", None)
        tree = MessageTree.build([a])

        expected_attrs = {"roots", "children", "orphans", "by_uuid", "warnings"}
        actual_attrs = {
            attr for attr in dir(tree)
            if not attr.startswith("_") and not callable(getattr(tree, attr))
        }
        assert expected_attrs.issubset(actual_attrs)

    def test_attribute_types(self) -> None:
        a = _msg("a", None)
        tree = MessageTree.build([a])

        assert isinstance(tree.roots, list)
        assert isinstance(tree.children, dict)
        assert isinstance(tree.orphans, list)
        assert isinstance(tree.by_uuid, dict)
        assert isinstance(tree.warnings, list)


# ===========================================================================
# ST-FUNC-002-008 — 双根场景 (IAPI-005)
# ===========================================================================


class TestSTDualRoots:
    """ST-FUNC-002-008: Two independent chains → dual roots.

    Traces To: IAPI-005, Design T09
    """

    def test_dual_roots(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        d = _msg("d", None)
        e = _msg("e", "d")
        tree = MessageTree.build([a, b, c, d, e])

        root_uuids = {m.uuid for m in tree.roots}
        assert root_uuids == {"a", "d"}
        assert len(tree.roots) == 2

    def test_dual_chains_correct(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        d = _msg("d", None)
        e = _msg("e", "d")
        tree = MessageTree.build([a, b, c, d, e])

        assert tree.children["a"][0].uuid == "b"
        assert tree.children["b"][0].uuid == "c"
        assert tree.children["d"][0].uuid == "e"
        assert len(tree.by_uuid) == 5
        assert tree.orphans == []


# ===========================================================================
# ST-FUNC-002-009 — 多孤立节点 (FR-003 AC-3)
# ===========================================================================


class TestSTMultipleOrphans:
    """ST-FUNC-002-009: Multiple orphans all detected.

    Traces To: FR-003 AC-3, Design T10
    """

    def test_both_orphans_present(self) -> None:
        a = _msg("a", None)
        x = _msg("x", "z")
        y = _msg("y", "missing")
        tree = MessageTree.build([a, x, y])

        orphan_uuids = {m.uuid for m in tree.orphans}
        assert orphan_uuids == {"x", "y"}
        assert len(tree.orphans) == 2

    def test_two_orphan_warnings(self) -> None:
        a = _msg("a", None)
        x = _msg("x", "z")
        y = _msg("y", "missing")
        tree = MessageTree.build([a, x, y])

        orphan_warnings = [w for w in tree.warnings if "orphan" in w.lower()]
        assert len(orphan_warnings) >= 2


# ===========================================================================
# ST-FUNC-002-010 — 混合消息类型
# ===========================================================================


class TestSTMixedTypes:
    """ST-FUNC-002-010: Different message types work in tree.

    Traces To: Design T17
    """

    def test_mixed_types_chain(self) -> None:
        a = _user("a", None)
        b = _assistant("b", "a")
        c = _system("c", "b")
        tree = MessageTree.build([a, b, c])

        assert isinstance(tree.roots[0], UserMessage)
        assert isinstance(tree.children["a"][0], AssistantMessage)
        assert isinstance(tree.children["b"][0], SystemMessage)


# ===========================================================================
# ST-BNDRY-002-001 — parent_uuid=None 是 root 非 orphan
# ===========================================================================


class TestSTNoneParentIsRoot:
    """ST-BNDRY-002-001: parent_uuid=None → root, not orphan.

    Traces To: ATS ASM-002, Design T16
    """

    def test_two_none_parents_both_roots(self) -> None:
        a = _msg("a", None)
        x = _msg("x", None)
        tree = MessageTree.build([a, x])

        root_uuids = {m.uuid for m in tree.roots}
        assert root_uuids == {"a", "x"}
        assert tree.orphans == []


# ===========================================================================
# ST-BNDRY-002-002 — uuid=None 不进 by_uuid
# ===========================================================================


class TestSTNoneUuid:
    """ST-BNDRY-002-002: uuid=None not in by_uuid, but in roots.

    Traces To: Design T07
    """

    def test_none_uuid_not_in_by_uuid(self) -> None:
        a = _msg(None, None)
        tree = MessageTree.build([a])

        assert None not in tree.by_uuid
        assert "None" not in tree.by_uuid

    def test_none_uuid_is_root(self) -> None:
        a = _msg(None, None)
        tree = MessageTree.build([a])

        assert a in tree.roots


# ===========================================================================
# ST-BNDRY-002-003 — uuid=None 子节点关联
# ===========================================================================


class TestSTNoneUuidChild:
    """ST-BNDRY-002-003: uuid=None child still linked via parent_uuid.

    Traces To: Design T08
    """

    def test_none_uuid_child_linked(self) -> None:
        a = _msg("a", None)
        b = _msg(None, "a")
        tree = MessageTree.build([a, b])

        assert None not in tree.by_uuid
        assert b in tree.children.get("a", [])


# ===========================================================================
# ST-BNDRY-002-004 — 空字符串 UUID
# ===========================================================================


class TestSTEmptyStringUuid:
    """ST-BNDRY-002-004: uuid="" is a valid key.

    Traces To: Design T11
    """

    def test_empty_uuid_valid(self) -> None:
        a = _msg("", None)
        tree = MessageTree.build([a])

        assert "" in tree.by_uuid
        assert tree.by_uuid[""] is a
        assert a in tree.roots


# ===========================================================================
# ST-BNDRY-002-005 — 自引用 UUID
# ===========================================================================


class TestSTSelfReference:
    """ST-BNDRY-002-005: Self-referencing uuid does not crash.

    Traces To: Design T14
    """

    def test_self_ref_no_crash(self) -> None:
        a = _msg("a", "a")
        tree = MessageTree.build([a])

        assert "a" in tree.by_uuid
        assert a in tree.children.get("a", [])
        assert a not in tree.roots


# ===========================================================================
# ST-BNDRY-002-006 — 子节点顺序保持
# ===========================================================================


class TestSTChildrenOrdering:
    """ST-BNDRY-002-006: Children maintain input order.

    Traces To: Design Flowchart Branch
    """

    def test_ordering_preserved(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "a")
        d = _msg("d", "a")
        tree = MessageTree.build([a, b, c, d])

        children_uuids = [ch.uuid for ch in tree.children["a"]]
        assert children_uuids == ["b", "c", "d"]


# ===========================================================================
# ST-BNDRY-002-007 — None uuid + nonexistent parent → orphan
# ===========================================================================


class TestSTNoneUuidOrphan:
    """ST-BNDRY-002-007: uuid=None + nonexistent parent → orphan.

    Traces To: Design Flowchart Branch
    """

    def test_none_uuid_nonexistent_parent_orphan(self) -> None:
        a = _msg(None, "nonexistent")
        tree = MessageTree.build([a])

        assert a in tree.orphans
        assert a not in tree.roots


# ===========================================================================
# ST-ERR-002-001 — 重复UUID 不同 parent
# ===========================================================================


class TestSTDuplicateDifferentParent:
    """ST-ERR-002-001: Duplicate UUID with different parent → orphan.

    Traces To: FR-003 AC-6, Design T12
    """

    def test_latter_wins_orphan(self) -> None:
        a1 = _msg("dup", None)
        a2 = _msg("dup", "other")
        tree = MessageTree.build([a1, a2])

        assert tree.by_uuid["dup"] is a2
        assert len(tree.orphans) == 1
        assert tree.orphans[0].uuid == "dup"
        assert tree.orphans[0].parent_uuid == "other"

    def test_not_in_roots(self) -> None:
        a1 = _msg("dup", None)
        a2 = _msg("dup", "other")
        tree = MessageTree.build([a1, a2])

        root_uuids = [m.uuid for m in tree.roots]
        assert "dup" not in root_uuids


# ===========================================================================
# ST-ERR-002-002 — Orphan 隔离性
# ===========================================================================


class TestSTOrphanIsolation:
    """ST-ERR-002-002: Orphans not in children or roots.

    Traces To: FR-003 AC-3
    """

    def test_orphans_not_in_children(self) -> None:
        a = _msg("a", None)
        x = _msg("x", "z")
        y = _msg("y", "missing")
        tree = MessageTree.build([a, x, y])

        all_children = []
        for children_list in tree.children.values():
            all_children.extend(children_list)
        assert x not in all_children
        assert y not in all_children
        assert x not in tree.roots
        assert y not in tree.roots


# ===========================================================================
# ST-ERR-002-003 — 去重后 roots 一致性
# ===========================================================================


class TestSTDedupRootsConsistency:
    """ST-ERR-002-003: After dedup, roots contain only the winner.

    Traces To: FR-003 AC-6
    """

    def test_only_winner_in_roots(self) -> None:
        a1 = _msg("dup", None, session_id="old")
        a2 = _msg("dup", None, session_id="new")
        tree = MessageTree.build([a1, a2])

        assert len(tree.roots) == 1
        assert tree.roots[0] is a2
        assert a1 not in tree.roots


# ===========================================================================
# ST-ERR-002-004 — duplicate 警告内容验证
# ===========================================================================


class TestSTDuplicateWarningContent:
    """ST-ERR-002-004: Duplicate warning contains UUID and overwrite semantics.

    Traces To: FR-003 AC-6
    """

    def test_warning_contains_uuid(self) -> None:
        a1 = _msg("dup", None)
        a2 = _msg("dup", None)
        tree = MessageTree.build([a1, a2])

        dup_warnings = [w for w in tree.warnings if "duplicate" in w.lower()]
        assert len(dup_warnings) >= 1
        assert "dup" in dup_warnings[0]
        assert "overwrite" in dup_warnings[0].lower()


# ===========================================================================
# ST-PERF-002-001 — 10K 线性链
# ===========================================================================


class TestSTLargeScale:
    """ST-PERF-002-001: 10K linear chain builds correctly.

    Traces To: Design T15
    """

    def test_10k_linear_chain(self) -> None:
        n = 10_000
        messages = [_msg("0", None)]
        for i in range(1, n):
            messages.append(_msg(str(i), str(i - 1)))

        tree = MessageTree.build(messages)

        assert len(tree.by_uuid) == n
        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "0"
        assert tree.orphans == []
        assert tree.by_uuid["9999"].uuid == "9999"
        assert tree.children["9998"][0].uuid == "9999"
