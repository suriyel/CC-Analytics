"""Sub-agent recursive parsing module (FR-006, Feature #4).

Detects and recursively parses sub-agent sessions found in ``subagents/``
subdirectories beneath a main session directory.  Each sub-agent session
file is a ``.jsonl`` file parsed using the existing ``SessionParser.parse()``
and ``MessageTree.build()`` infrastructure.  Optional ``.meta.json`` files
alongside each ``.jsonl`` provide metadata (agent type, description).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from session_parser.models import BaseMessage
from session_parser.parser import SessionParser
from session_parser.tree import MessageTree

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Domain exception
# ---------------------------------------------------------------------------


class SubagentParseError(Exception):
    """Raised internally when a sub-agent .jsonl file cannot be parsed."""


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass(slots=True, kw_only=True)
class SubagentMeta:
    """Metadata for a sub-agent session, loaded from a .meta.json file."""

    agent_type: str = ""
    description: str = ""


@dataclass(slots=True, kw_only=True)
class SubagentSession:
    """A parsed sub-agent session."""

    session_id: str
    file_path: Path
    messages: list[BaseMessage] = field(default_factory=list)
    tree: MessageTree = field(default_factory=lambda: MessageTree.build([]))  # noqa: B008
    meta: SubagentMeta | None = None


# ---------------------------------------------------------------------------
# Resolver
# ---------------------------------------------------------------------------


class SubagentResolver:
    """Discover and recursively parse sub-agent sessions.

    Holds a ``SessionParser`` instance to reuse the existing JSONL parsing
    capability and ``MessageTree.build()`` for tree construction.
    """

    def __init__(self) -> None:
        self._parser = SessionParser()

    # -- public entry point --------------------------------------------------

    def resolve(self, session_dir: Path) -> list[SubagentSession]:
        """Resolve all sub-agent sessions under *session_dir*/subagents/.

        Returns an empty list when no ``subagents/`` directory exists.
        Corrupted sub-agent files are skipped with a warning; other valid
        files continue to be processed.
        """
        jsonl_paths = self._discover_subagents(session_dir)
        results: list[SubagentSession] = []

        for jsonl_path in jsonl_paths:
            try:
                session = self._parse_subagent(jsonl_path)
            except Exception as exc:
                logger.warning(
                    "Skipping sub-agent file %s: %s", jsonl_path, exc,
                )
                continue

            results.append(session)

            # Recursive: check for nested subagents/ alongside this .jsonl
            jsonl_dir = jsonl_path.parent
            nested_dir = jsonl_dir / "subagents"
            if nested_dir.is_dir():
                nested = self.resolve(jsonl_dir)
                results.extend(nested)

        return results

    # -- internal helpers ----------------------------------------------------

    def _discover_subagents(self, session_dir: Path) -> list[Path]:
        """Return sorted list of ``.jsonl`` files in ``subagents/`` directory.

        Searches immediate children and one level of sub-directories so that
        both ``subagents/agent.jsonl`` and ``subagents/agent-dir/session.jsonl``
        patterns are discovered.

        Returns an empty list when ``subagents/`` does not exist or contains
        no ``.jsonl`` files.
        """
        sub_dir = session_dir / "subagents"
        if not sub_dir.is_dir():
            return []

        jsonl_files: list[Path] = []
        for entry in sorted(sub_dir.iterdir()):
            if entry.is_file() and entry.suffix == ".jsonl":
                jsonl_files.append(entry)
            elif entry.is_dir():
                # Discover .jsonl files inside sub-directories (one level)
                for child in sorted(entry.iterdir()):
                    if child.is_file() and child.suffix == ".jsonl":
                        jsonl_files.append(child)

        return jsonl_files

    def _parse_subagent(self, jsonl_path: Path) -> SubagentSession:
        """Parse a single sub-agent ``.jsonl`` file into a SubagentSession.

        Raises ``SubagentParseError`` on any failure so that ``resolve()``
        can catch and skip the file.  A file that contains non-empty lines
        but produces zero valid messages (all lines are corrupt) is also
        treated as a parse failure.
        """
        try:
            parse_result = self._parser.parse(jsonl_path)
        except Exception as exc:
            raise SubagentParseError(
                f"Failed to parse {jsonl_path}: {exc}"
            ) from exc

        # If the file had content but all lines were corrupt (produced
        # warnings but zero messages), treat it as a parse failure.
        if not parse_result.messages and parse_result.warnings:
            raise SubagentParseError(
                f"All lines in {jsonl_path} failed to parse "
                f"({len(parse_result.warnings)} warnings)"
            )

        messages = parse_result.messages
        tree = MessageTree.build(messages)
        meta = self._load_meta(jsonl_path)

        session_id = jsonl_path.stem

        return SubagentSession(
            session_id=session_id,
            file_path=jsonl_path,
            messages=messages,
            tree=tree,
            meta=meta,
        )

    def _load_meta(self, jsonl_path: Path) -> SubagentMeta | None:
        """Load ``.meta.json`` alongside *jsonl_path* if it exists.

        Returns ``None`` when the meta file is absent or contains invalid
        JSON.  A warning is logged for corrupt meta files.
        """
        meta_path = jsonl_path.with_suffix(".meta.json")
        if not meta_path.is_file():
            return None

        try:
            raw = json.loads(meta_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning(
                "Failed to load meta file %s: %s", meta_path, exc,
            )
            return None

        if not isinstance(raw, dict):
            logger.warning(
                "Meta file %s is not a JSON object", meta_path,
            )
            return None

        return SubagentMeta(
            agent_type=raw.get("agentType", ""),
            description=raw.get("description", ""),
        )
