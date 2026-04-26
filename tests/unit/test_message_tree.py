"""Tests for Feature #2: Message tree construction (FR-003).

Builds a tree from parsed messages, linking via parentUuid.
Covers linear chains, sidechain branches, orphan detection,
duplicate UUID handling, and edge cases.

Design doc: docs/features/2-message-tree-construction.md
SRS: FR-003 (docs/plans/2026-04-26-session-parser-srs.md)

INTG: N/A — pure in-memory computation, no external I/O.
MessageTree.build consumes list[BaseMessage] (already-parsed in-memory objects),
does not involve DB/network/filesystem.

SEC: N/A — internal utility with no user-facing input, no injection surface.
"""

import pytest

from session_parser.models import (
    AssistantMessage,
    BaseMessage,
    SystemMessage,
    UserMessage,
)

# Import target — must fail if MessageTree is not yet implemented
from session_parser.tree import MessageTree


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _msg(uuid: str | None, parent_uuid: str | None = None, **extra) -> BaseMessage:
    """Create a minimal BaseMessage for tree construction tests."""
    return BaseMessage(uuid=uuid, parent_uuid=parent_uuid, **extra)


def _user(uuid: str | None, parent_uuid: str | None = None) -> UserMessage:
    """Create a minimal UserMessage for cross-type tests."""
    return UserMessage(uuid=uuid, parent_uuid=parent_uuid, type="user")


def _assistant(uuid: str | None, parent_uuid: str | None = None) -> AssistantMessage:
    """Create a minimal AssistantMessage for cross-type tests."""
    return AssistantMessage(uuid=uuid, parent_uuid=parent_uuid, type="assistant")


def _system(uuid: str | None, parent_uuid: str | None = None) -> SystemMessage:
    """Create a minimal SystemMessage for cross-type tests."""
    return SystemMessage(uuid=uuid, parent_uuid=parent_uuid, type="system")


# ===========================================================================
# T01 — FUNC/happy — Linear chain A→B→C
# Traces To: FR-003 AC-1
# ===========================================================================


# real_test — Feature #2 (FR-003): pure in-memory tree construction, no mocks
class TestLinearChain:
    """T01: Linear chain A→B→C traverses correctly.

    Traces To: FR-003 AC-1
    Kills: Missing parent-child links (children empty or wrong).
    """

    # [unit] — uses in-memory objects

    def test_roots_contains_only_a(self) -> None:
        """Roots should contain only A (the single root)."""
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        tree = MessageTree.build([a, b, c])
        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "a"

    def test_children_a_has_b(self) -> None:
        """children['a'] should contain exactly B."""
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        tree = MessageTree.build([a, b, c])
        assert len(tree.children["a"]) == 1
        assert tree.children["a"][0].uuid == "b"

    def test_children_b_has_c(self) -> None:
        """children['b'] should contain exactly C."""
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        tree = MessageTree.build([a, b, c])
        assert len(tree.children["b"]) == 1
        assert tree.children["b"][0].uuid == "c"

    def test_no_orphans(self) -> None:
        """Linear chain should produce zero orphans."""
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        tree = MessageTree.build([a, b, c])
        assert tree.orphans == []

    def test_by_uuid_maps_all(self) -> None:
        """by_uuid should map each uuid to the correct message."""
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        tree = MessageTree.build([a, b, c])
        assert tree.by_uuid["a"] is a
        assert tree.by_uuid["b"] is b
        assert tree.by_uuid["c"] is c

    def test_no_warnings(self) -> None:
        """Linear chain should produce no warnings."""
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        tree = MessageTree.build([a, b, c])
        assert tree.warnings == []


# ===========================================================================
# T02 — FUNC/happy — Branch point (sidechain)
# Traces To: FR-003 AC-2
# ===========================================================================


class TestBranchPoint:
    """T02: Two children both point to same parent (sidechain).

    Traces To: FR-003 AC-2
    Kills: Branch point only records one child.
    """

    # [unit] — uses in-memory objects

    def test_root_is_a(self) -> None:
        """A is the single root."""
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "a")
        tree = MessageTree.build([a, b, c])
        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "a"

    def test_a_has_two_children(self) -> None:
        """A should have exactly two children [B, C]."""
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "a")
        tree = MessageTree.build([a, b, c])
        children_uuids = {ch.uuid for ch in tree.children["a"]}
        assert children_uuids == {"b", "c"}
        assert len(tree.children["a"]) == 2

    def test_b_and_c_no_children(self) -> None:
        """B and C are leaves — no children."""
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "a")
        tree = MessageTree.build([a, b, c])
        assert tree.children.get("b", []) == []
        assert tree.children.get("c", []) == []


# ===========================================================================
# T03 — FUNC/boundary — Orphan node
# Traces To: FR-003 AC-3
# ===========================================================================


class TestOrphanNode:
    """T03: Message whose parentUuid references non-existent UUID → orphan + warning.

    Traces To: FR-003 AC-3
    Kills: Orphan silently discarded or misplaced into roots.
    """

    # [unit] — uses in-memory objects

    def test_orphan_in_orphans_list(self) -> None:
        """X with parent_uuid='nonexistent' should be in orphans."""
        a = _msg("a", None)
        x = _msg("x", "nonexistent")
        tree = MessageTree.build([a, x])
        assert len(tree.orphans) == 1
        assert tree.orphans[0].uuid == "x"

    def test_orphan_not_in_roots(self) -> None:
        """Orphan should not appear in roots."""
        a = _msg("a", None)
        x = _msg("x", "nonexistent")
        tree = MessageTree.build([a, x])
        root_uuids = [m.uuid for m in tree.roots]
        assert "x" not in root_uuids

    def test_orphan_warning_recorded(self) -> None:
        """A warning mentioning 'orphan' should be recorded."""
        a = _msg("a", None)
        x = _msg("x", "nonexistent")
        tree = MessageTree.build([a, x])
        assert any("orphan" in w.lower() for w in tree.warnings)

    def test_root_a_still_correct(self) -> None:
        """A should still be the root even with orphan present."""
        a = _msg("a", None)
        x = _msg("x", "nonexistent")
        tree = MessageTree.build([a, x])
        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "a"

    def test_children_a_empty(self) -> None:
        """A has no children since X is orphaned."""
        a = _msg("a", None)
        x = _msg("x", "nonexistent")
        tree = MessageTree.build([a, x])
        assert tree.children.get("a", []) == []


# ===========================================================================
# T04 — FUNC/boundary — Empty session
# Traces To: FR-003 AC-4
# ===========================================================================


class TestEmptySession:
    """T04: Zero messages → empty tree without error.

    Traces To: FR-003 AC-4
    Kills: Empty input raises exception or returns None.
    """

    # [unit] — uses in-memory objects

    def test_empty_roots(self) -> None:
        tree = MessageTree.build([])
        assert tree.roots == []

    def test_empty_children(self) -> None:
        tree = MessageTree.build([])
        assert tree.children == {}

    def test_empty_orphans(self) -> None:
        tree = MessageTree.build([])
        assert tree.orphans == []

    def test_empty_by_uuid(self) -> None:
        tree = MessageTree.build([])
        assert tree.by_uuid == {}

    def test_empty_warnings(self) -> None:
        tree = MessageTree.build([])
        assert tree.warnings == []

    def test_returns_message_tree_instance(self) -> None:
        """build([]) should return a MessageTree, not None."""
        tree = MessageTree.build([])
        assert isinstance(tree, MessageTree)
        # Verify the returned object has all required attributes (not just type)
        assert tree.roots == []
        assert tree.children == {}


# ===========================================================================
# T05 — FUNC/boundary — Single root message
# Traces To: FR-003 AC-5
# ===========================================================================


class TestSingleRoot:
    """T05: Single message with no parentUuid → single root, no children.

    Traces To: FR-003 AC-5
    Kills: Single-node tree has incorrect extra children.
    """

    # [unit] — uses in-memory objects

    def test_single_root(self) -> None:
        a = _msg("a", None)
        tree = MessageTree.build([a])
        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "a"

    def test_children_empty_list(self) -> None:
        """A should have empty children list, not missing key."""
        a = _msg("a", None)
        tree = MessageTree.build([a])
        assert tree.children.get("a", []) == []

    def test_no_orphans(self) -> None:
        a = _msg("a", None)
        tree = MessageTree.build([a])
        assert tree.orphans == []

    def test_by_uuid_has_a(self) -> None:
        a = _msg("a", None)
        tree = MessageTree.build([a])
        assert tree.by_uuid["a"] is a


# ===========================================================================
# T06 — FUNC/error — Duplicate UUID (latter overwrites former)
# Traces To: FR-003 AC-6 / §Interface Contract
# ===========================================================================


class TestDuplicateUUID:
    """T06: Two messages with same uuid → latter overwrites, warning logged.

    Traces To: FR-003 AC-6 / §Interface Contract postconditions
    Kills: Duplicate UUID unhandled or former overwrites latter.
    """

    # [unit] — uses in-memory objects

    def test_latter_wins_in_by_uuid(self) -> None:
        """by_uuid['dup'] should be A2 (the second message)."""
        a1 = _msg("dup", None, session_id="first")
        a2 = _msg("dup", None, session_id="second")
        tree = MessageTree.build([a1, a2])
        assert tree.by_uuid["dup"] is a2
        assert tree.by_uuid["dup"].session_id == "second"

    def test_duplicate_warning(self) -> None:
        """A warning mentioning 'duplicate' should be recorded."""
        a1 = _msg("dup", None)
        a2 = _msg("dup", None)
        tree = MessageTree.build([a1, a2])
        assert any("duplicate" in w.lower() for w in tree.warnings)

    def test_single_root_after_dedup(self) -> None:
        """After dedup, only one root for the duplicate uuid."""
        a1 = _msg("dup", None)
        a2 = _msg("dup", None)
        tree = MessageTree.build([a1, a2])
        assert len(tree.roots) == 1
        assert tree.roots[0] is a2


# ===========================================================================
# T07 — FUNC/boundary — None uuid
# Traces To: §Implementation Summary Boundary Conditions
# ===========================================================================


class TestNoneUuid:
    """T07: Message with uuid=None should not enter by_uuid but be a root.

    Traces To: §Implementation Summary Boundary Conditions (uuid=None)
    Kills: None UUID causes KeyError or wrong index key.
    """

    # [unit] — uses in-memory objects

    def test_none_uuid_not_in_by_uuid(self) -> None:
        """by_uuid should not contain None as a key."""
        a = _msg(None, None)
        tree = MessageTree.build([a])
        assert None not in tree.by_uuid
        # Also ensure no string "None" key snuck in
        assert "None" not in tree.by_uuid

    def test_none_uuid_is_root(self) -> None:
        """None uuid message with no parent should be a root."""
        a = _msg(None, None)
        tree = MessageTree.build([a])
        assert a in tree.roots

    def test_none_uuid_preserved_in_roots(self) -> None:
        """The actual message object should be in roots."""
        a = _msg(None, None, session_id="test-none")
        tree = MessageTree.build([a])
        assert len(tree.roots) == 1
        assert tree.roots[0].session_id == "test-none"


# ===========================================================================
# T08 — FUNC/boundary — Child with None uuid
# Traces To: §Implementation Summary Boundary Conditions
# ===========================================================================


class TestChildWithNoneUuid:
    """T08: Child message with uuid=None but valid parent_uuid.

    Traces To: §Implementation Summary Boundary Conditions
    Kills: None-uuid child incorrectly indexed in by_uuid.
    """

    # [unit] — uses in-memory objects

    def test_none_uuid_child_not_in_by_uuid(self) -> None:
        """Child with uuid=None should not appear in by_uuid."""
        a = _msg("a", None)
        b = _msg(None, "a")
        tree = MessageTree.build([a, b])
        assert None not in tree.by_uuid
        assert "None" not in tree.by_uuid

    def test_parent_a_still_has_child(self) -> None:
        """A should still list B as a child (by parent_uuid reference)."""
        a = _msg("a", None)
        b = _msg(None, "a")
        tree = MessageTree.build([a, b])
        # B should be a child of A via parent_uuid="a"
        children = tree.children.get("a", [])
        assert b in children
        assert children[0].parent_uuid == "a"
        assert len(children) == 1


# ===========================================================================
# T09 — FUNC/happy — Dual roots (two independent chains)
# Traces To: §Interface Contract postcondition + IAPI-005
# ===========================================================================


class TestDualRoots:
    """T09: Two independent linear chains → two roots.

    Traces To: §Interface Contract postcondition + IAPI-005
    Kills: Dual-root scenario only records first root.
    """

    # [unit] — uses in-memory objects

    def test_two_roots(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        d = _msg("d", None)
        e = _msg("e", "d")
        tree = MessageTree.build([a, b, c, d, e])
        root_uuids = {m.uuid for m in tree.roots}
        assert root_uuids == {"a", "d"}
        assert len(tree.roots) == 2

    def test_chain_a_b_c(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        d = _msg("d", None)
        e = _msg("e", "d")
        tree = MessageTree.build([a, b, c, d, e])
        assert tree.children["a"][0].uuid == "b"
        assert tree.children["b"][0].uuid == "c"

    def test_chain_d_e(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        d = _msg("d", None)
        e = _msg("e", "d")
        tree = MessageTree.build([a, b, c, d, e])
        assert tree.children["d"][0].uuid == "e"

    def test_all_five_in_by_uuid(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        d = _msg("d", None)
        e = _msg("e", "d")
        tree = MessageTree.build([a, b, c, d, e])
        assert len(tree.by_uuid) == 5
        assert tree.by_uuid["a"] is a
        assert tree.by_uuid["e"] is e

    def test_no_orphans(self) -> None:
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "b")
        d = _msg("d", None)
        e = _msg("e", "d")
        tree = MessageTree.build([a, b, c, d, e])
        assert tree.orphans == []


# ===========================================================================
# T10 — FUNC/error — Multiple orphans
# Traces To: FR-003 AC-3 / §Interface Contract
# ===========================================================================


class TestMultipleOrphans:
    """T10: Multiple orphan messages → all in orphans list + multiple warnings.

    Traces To: FR-003 AC-3 / §Interface Contract
    Kills: Multiple orphans — only first recorded.
    """

    # [unit] — uses in-memory objects

    def test_both_orphans_present(self) -> None:
        a = _msg("a", None)
        x = _msg("x", "z")
        y = _msg("y", "missing")
        tree = MessageTree.build([a, x, y])
        orphan_uuids = {m.uuid for m in tree.orphans}
        assert orphan_uuids == {"x", "y"}
        assert len(tree.orphans) == 2

    def test_two_orphan_warnings(self) -> None:
        """Two orphan messages should produce two warnings mentioning 'orphan'."""
        a = _msg("a", None)
        x = _msg("x", "z")
        y = _msg("y", "missing")
        tree = MessageTree.build([a, x, y])
        orphan_warnings = [w for w in tree.warnings if "orphan" in w.lower()]
        assert len(orphan_warnings) >= 2


# ===========================================================================
# T11 — FUNC/boundary — Empty string UUID
# Traces To: §Implementation Summary Boundary Conditions
# ===========================================================================


class TestEmptyStringUuid:
    """T11: Message with uuid="" (empty string) should be valid.

    Traces To: §Implementation Summary Boundary Conditions
    Kills: Empty string UUID causes skip or exception.
    """

    # [unit] — uses in-memory objects

    def test_empty_uuid_in_by_uuid(self) -> None:
        """Empty string uuid should be a valid key in by_uuid."""
        a = _msg("", None)
        tree = MessageTree.build([a])
        assert "" in tree.by_uuid
        assert tree.by_uuid[""] is a

    def test_empty_uuid_is_root(self) -> None:
        a = _msg("", None)
        tree = MessageTree.build([a])
        assert a in tree.roots


# ===========================================================================
# T12 — FUNC/error — Duplicate UUID with different parent
# Traces To: FR-003 AC-6
# ===========================================================================


class TestDuplicateUUIDDifferentParent:
    """T12: Duplicate UUID where second has different parent → complex orphan scenario.

    Traces To: FR-003 AC-6
    Kills: Duplicate UUID children reference points to stale overridden message.
    """

    # [unit] — uses in-memory objects

    def test_latter_wins_by_uuid(self) -> None:
        """A2 (second) should win in by_uuid."""
        a1 = _msg("dup", None)
        a2 = _msg("dup", "other")  # "other" doesn't exist
        tree = MessageTree.build([a1, a2])
        assert tree.by_uuid["dup"] is a2

    def test_a2_is_orphan(self) -> None:
        """A2's parent 'other' doesn't exist → A2 is orphan."""
        a1 = _msg("dup", None)
        a2 = _msg("dup", "other")
        tree = MessageTree.build([a1, a2])
        # A2 overwrote A1; A2 has parent_uuid="other" which doesn't exist
        # so A2 should be in orphans
        assert len(tree.orphans) == 1
        assert tree.orphans[0].uuid == "dup"
        assert tree.orphans[0].parent_uuid == "other"

    def test_not_in_roots(self) -> None:
        """After dedup, 'dup' should not be in roots (it's orphan now)."""
        a1 = _msg("dup", None)
        a2 = _msg("dup", "other")
        tree = MessageTree.build([a1, a2])
        root_uuids = [m.uuid for m in tree.roots]
        assert "dup" not in root_uuids


# ===========================================================================
# T13 — FUNC/happy — Schema validation (IAPI-005)
# Traces To: IAPI-005 Schema validation
# ===========================================================================


class TestSchemaValidation:
    """T13: MessageTree returned object has correct attributes with right types.

    Traces To: IAPI-005 Schema validation
    Kills: Missing attributes or wrong types.
    """

    # [unit] — uses in-memory objects

    def test_has_roots(self) -> None:
        a = _msg("a", None)
        tree = MessageTree.build([a])
        assert hasattr(tree, "roots")
        assert isinstance(tree.roots, list)

    def test_has_children(self) -> None:
        a = _msg("a", None)
        tree = MessageTree.build([a])
        assert hasattr(tree, "children")
        assert isinstance(tree.children, dict)

    def test_has_orphans(self) -> None:
        a = _msg("a", None)
        tree = MessageTree.build([a])
        assert hasattr(tree, "orphans")
        assert isinstance(tree.orphans, list)

    def test_has_by_uuid(self) -> None:
        a = _msg("a", None)
        tree = MessageTree.build([a])
        assert hasattr(tree, "by_uuid")
        assert isinstance(tree.by_uuid, dict)

    def test_has_warnings(self) -> None:
        a = _msg("a", None)
        tree = MessageTree.build([a])
        assert hasattr(tree, "warnings")
        assert isinstance(tree.warnings, list)

    def test_all_five_attributes_present(self) -> None:
        """MessageTree must expose exactly roots/children/orphans/by_uuid/warnings."""
        a = _msg("a", None)
        tree = MessageTree.build([a])
        expected_attrs = {"roots", "children", "orphans", "by_uuid", "warnings"}
        actual_attrs = {
            attr for attr in dir(tree)
            if not attr.startswith("_") and not callable(getattr(tree, attr))
        }
        # Check that all expected attrs are present (may have others from dataclass)
        assert expected_attrs.issubset(actual_attrs)


# ===========================================================================
# T14 — FUNC/boundary — Self-referencing UUID
# Traces To: §Interface Contract + IAPI-004
# ===========================================================================


class TestSelfReference:
    """T14: Message whose parent_uuid equals its own uuid (self-ref).

    Traces To: §Interface Contract + IAPI-004
    Kills: Self-referencing parentUuid causes infinite recursion or crash.
    """

    # [unit] — uses in-memory objects

    def test_no_crash(self) -> None:
        """Self-referencing uuid should not cause infinite recursion."""
        a = _msg("a", "a")
        # Should not raise — algorithm must terminate
        tree = MessageTree.build([a])

    def test_in_by_uuid(self) -> None:
        """Self-referencing message should be in by_uuid."""
        a = _msg("a", "a")
        tree = MessageTree.build([a])
        assert "a" in tree.by_uuid
        assert tree.by_uuid["a"] is a

    def test_self_is_child_of_self(self) -> None:
        """children['a'] should contain A (parent 'a' exists → child relationship)."""
        a = _msg("a", "a")
        tree = MessageTree.build([a])
        # Since parent_uuid "a" exists in by_uuid, A is a child of "a"
        assert a in tree.children.get("a", [])


# ===========================================================================
# T15 — BNDRY/edge — Large linear chain (10K messages)
# Traces To: §Implementation Summary Boundary Conditions
# ===========================================================================


class TestLargeScale:
    """T15: 10000-message linear chain should build without issue.

    Traces To: §Implementation Summary Boundary Conditions
    Kills: O(n^2) performance issue with large inputs.
    """

    # [unit] — uses in-memory objects

    def test_10k_linear_chain_builds(self) -> None:
        """10000 messages in linear chain should complete successfully."""
        n = 10_000
        messages = [_msg("0", None)]
        for i in range(1, n):
            messages.append(_msg(str(i), str(i - 1)))

        tree = MessageTree.build(messages)

        assert len(tree.by_uuid) == n
        assert len(tree.roots) == 1
        assert tree.roots[0].uuid == "0"
        assert tree.orphans == []

    def test_10k_by_uuid_last_entry(self) -> None:
        """Last message in 10K chain should be in by_uuid."""
        n = 10_000
        messages = [_msg("0", None)]
        for i in range(1, n):
            messages.append(_msg(str(i), str(i - 1)))
        tree = MessageTree.build(messages)
        assert tree.by_uuid["9999"].uuid == "9999"

    def test_10k_children_penultimate(self) -> None:
        """Message 9998 should have child 9999."""
        n = 10_000
        messages = [_msg("0", None)]
        for i in range(1, n):
            messages.append(_msg(str(i), str(i - 1)))
        tree = MessageTree.build(messages)
        children_of_9998 = tree.children["9998"]
        assert len(children_of_9998) == 1
        assert children_of_9998[0].uuid == "9999"


# ===========================================================================
# T16 — FUNC/boundary — parent_uuid=None is root, not orphan
# Traces To: FR-003 AC-3 + ATS ASM-002
# ===========================================================================


class TestNoneParentIsRoot:
    """T16: Messages with parent_uuid=None should be roots, never orphans.

    Traces To: FR-003 AC-3 + ATS ASM-002
    Kills: parent_uuid=None misclassified as orphan.
    """

    # [unit] — uses in-memory objects

    def test_two_none_parents_both_roots(self) -> None:
        a = _msg("a", None)
        x = _msg("x", None)
        tree = MessageTree.build([a, x])
        root_uuids = {m.uuid for m in tree.roots}
        assert root_uuids == {"a", "x"}
        assert tree.orphans == []


# ===========================================================================
# T17 — BNDRY/edge — Mixed message types
# Traces To: §Implementation Summary Boundary Conditions
# ===========================================================================


class TestMixedMessageTypes:
    """T17: Different message types (user/assistant/system) should all work in tree.

    Traces To: §Implementation Summary Boundary Conditions
    Kills: Only specific message types processed, others ignored.
    """

    # [unit] — uses in-memory objects

    def test_mixed_types_chain(self) -> None:
        """user→assistant→system chain should build correctly."""
        a = _user("a", None)
        b = _assistant("b", "a")
        c = _system("c", "b")
        tree = MessageTree.build([a, b, c])

        assert len(tree.roots) == 1
        assert isinstance(tree.roots[0], UserMessage)

        assert len(tree.children["a"]) == 1
        assert isinstance(tree.children["a"][0], AssistantMessage)

        assert len(tree.children["b"]) == 1
        assert isinstance(tree.children["b"][0], SystemMessage)

    def test_mixed_types_by_uuid(self) -> None:
        """by_uuid should contain all types correctly."""
        a = _user("a", None)
        b = _assistant("b", "a")
        c = _system("c", "b")
        tree = MessageTree.build([a, b, c])
        assert isinstance(tree.by_uuid["a"], UserMessage)
        assert isinstance(tree.by_uuid["b"], AssistantMessage)
        assert isinstance(tree.by_uuid["c"], SystemMessage)


# ===========================================================================
# Flowchart TD branch coverage — additional tests
# Traces To: §Implementation Summary flowchart decision branches
# ===========================================================================


class TestFlowchartBranches:
    """Additional tests covering flowchart TD decision branches.

    These cover:
    - flow branch: uuid already in by_uuid? (CheckDup) → yes path (T06/T12 cover this)
    - flow branch: msg.parent_uuid is None? (CheckParent) → yes → addRoot
    - flow branch: parent_uuid in by_uuid? (ParentExists) → yes → addChild
    - flow branch: parent_uuid non-empty but not in by_uuid? → AddOrphan
    - flow branch: uuid=None → not inserted into by_uuid (T07 covers)
    """

    # [unit] — uses in-memory objects

    def test_uuid_none_does_not_enter_by_uuid_but_with_parent(
        self,
    ) -> None:
        """§Implementation Summary: None UUID message with parent_uuid set.

        Traces To: §Implementation Summary flow branch#N (None uuid)
        A message with uuid=None and parent_uuid="a" — it should NOT
        be in by_uuid (None key), but should be a child of "a".
        """
        a = _msg("a", None)
        b = _msg(None, "a")
        tree = MessageTree.build([a, b])
        # None should never be a key in by_uuid
        assert None not in tree.by_uuid
        # B is still a child of A (matched by parent_uuid)
        assert b in tree.children.get("a", [])

    def test_none_uuid_with_nonexistent_parent_is_orphan(self) -> None:
        """uuid=None + parent_uuid=nonexistent → orphan (can't index by None).

        Traces To: §Implementation Summary flow branch — orphan path with None uuid
        """
        a = _msg(None, "nonexistent")
        tree = MessageTree.build([a])
        # Can't be in roots (has non-None parent_uuid)
        # Can't be in by_uuid (uuid is None)
        # Should be in orphans
        assert a in tree.orphans

    def test_child_ordering_preserved(self) -> None:
        """Children should be added in the order messages appear.

        Traces To: §Implementation Summary (two-pass preserves input order)
        """
        a = _msg("a", None)
        b = _msg("b", "a")
        c = _msg("c", "a")
        d = _msg("d", "a")
        tree = MessageTree.build([a, b, c, d])
        children_uuids = [ch.uuid for ch in tree.children["a"]]
        assert children_uuids == ["b", "c", "d"]

    def test_message_not_child_of_itself_in_roots(self) -> None:
        """Self-referencing message should not appear in roots.

        Traces To: §Implementation Summary flow — self-ref path
        A message with parent_uuid="a" has a non-None parent that exists
        → it goes to children, NOT roots.
        """
        a = _msg("a", "a")
        tree = MessageTree.build([a])
        # parent_uuid is not None → not a root candidate
        assert a not in tree.roots
