"""Message tree construction module (FR-003).

Builds a tree structure from parsed messages, linking each message
to its parent via ``parent_uuid``.  Supports linear chains, sidechain
branches, orphan node detection, and duplicate UUID handling.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from session_parser.models import BaseMessage

# Type alias for the children mapping held by MessageTree.
# Kept as a plain dict[str, list] in the public interface per §4;
# internally we build with defaultdict for cleaner append logic.
_ChildrenMap = dict[str, list[BaseMessage]]


def _classify_message(
    msg: BaseMessage,
    by_uuid: dict[str, BaseMessage],
    roots: list[BaseMessage],
    children: defaultdict[str, list[BaseMessage]],
    orphans: list[BaseMessage],
    warnings: list[str],
) -> None:
    """Classify a single message into roots, children, or orphans.

    Mutates the supplied accumulator lists/dicts in place.
    """
    parent_uuid = msg.parent_uuid

    if parent_uuid is None:
        roots.append(msg)
    elif parent_uuid in by_uuid:
        children[parent_uuid].append(msg)
    else:
        orphans.append(msg)
        warnings.append(
            f"Orphan message '{msg.uuid}': "
            f"parent UUID '{parent_uuid}' not found"
        )


@dataclass(slots=True, kw_only=True)
class MessageTree:
    """Immutable snapshot of the message tree built from a list of messages.

    Attributes:
        roots: Messages that have no parent (parent_uuid is None).
        children: Mapping from parent uuid to its direct child messages.
        orphans: Messages whose parent_uuid references a non-existent UUID.
        by_uuid: Mapping from uuid to the corresponding message
                 (last wins on duplicates).
        warnings: Human-readable warnings recorded during construction.
    """

    roots: list[BaseMessage]
    children: _ChildrenMap
    orphans: list[BaseMessage]
    by_uuid: dict[str, BaseMessage]
    warnings: list[str] = field(default_factory=list)

    @classmethod
    def build(cls, messages: list[BaseMessage]) -> MessageTree:
        """Construct a MessageTree from a flat list of messages.

        Two-pass algorithm:
          1. Build ``by_uuid`` index (last occurrence wins on duplicate UUIDs).
          2. Populate ``roots``, ``children``, and ``orphans`` based on
             ``parent_uuid`` references.

        Args:
            messages: List of parsed messages (may be empty).

        Returns:
            A fully constructed MessageTree instance.
        """
        by_uuid: dict[str, BaseMessage] = {}
        warnings: list[str] = []

        # --- First pass: build uuid index ---
        for msg in messages:
            uuid = msg.uuid
            if uuid is None:
                continue
            if uuid in by_uuid:
                warnings.append(
                    f"Duplicate UUID '{uuid}': "
                    f"latter message overwrites former"
                )
            by_uuid[uuid] = msg

        # --- Second pass: classify into roots / children / orphans ---
        # Iterate over deduplicated messages (by_uuid values) plus
        # any messages with uuid=None that were skipped in the first pass.
        roots: list[BaseMessage] = []
        children: defaultdict[str, list[BaseMessage]] = defaultdict(list)
        orphans: list[BaseMessage] = []

        none_uuid_msgs = [m for m in messages if m.uuid is None]
        deduped = list(by_uuid.values()) + none_uuid_msgs

        for msg in deduped:
            _classify_message(
                msg, by_uuid, roots, children, orphans, warnings,
            )

        # Convert defaultdict to plain dict, ensuring every uuid known
        # to by_uuid has an entry (possibly empty) in children so that
        # ``tree.children["uuid"]`` never raises KeyError.
        children_dict: _ChildrenMap = {
            uuid: children.get(uuid, [])
            for uuid in by_uuid
        }

        return cls(
            roots=roots,
            children=children_dict,
            orphans=orphans,
            by_uuid=by_uuid,
            warnings=warnings,
        )
