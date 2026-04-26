"""Data models, content blocks, type registry, and parse result types.

Defines BaseMessage and 11 subclasses, ContentBlock and 5 subclasses,
TypeRegistry, ParseWarning, and ParseResult per Feature #1 design.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


# ---------------------------------------------------------------------------
# Content blocks
# ---------------------------------------------------------------------------


@dataclass(slots=True, kw_only=True)
class ContentBlock:
    """Base class for all content blocks."""

    type: str = ""


@dataclass(slots=True, kw_only=True)
class TextContentBlock(ContentBlock):
    """Text content block."""

    text: str = ""


@dataclass(slots=True, kw_only=True)
class ThinkingContentBlock(ContentBlock):
    """Thinking content block."""

    thinking: str = ""


@dataclass(slots=True, kw_only=True)
class ToolUseContentBlock(ContentBlock):
    """Tool use content block."""

    id: str = ""
    name: str = ""
    input: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True, kw_only=True)
class ToolResultContentBlock(ContentBlock):
    """Tool result content block."""

    tool_use_id: str = ""
    content: str | list[Any] = ""
    is_error: bool = False


@dataclass(slots=True, kw_only=True)
class GenericContentBlock(ContentBlock):
    """Generic content block for unrecognized types."""

    raw_type: str = ""
    raw_data: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Content block parsing (internal)
# ---------------------------------------------------------------------------

# Map of content block type string to (block_class, field_extractor).
# Each extractor receives the raw item dict and returns keyword arguments
# for the block class constructor.
_CONTENT_BLOCK_PARSERS: dict[str, tuple[type[ContentBlock], Any]] = {}


def _extract_text_block(item: dict[str, Any]) -> dict[str, Any]:
    return {"type": "text", "text": item.get("text", "")}


def _extract_thinking_block(item: dict[str, Any]) -> dict[str, Any]:
    return {"type": "thinking", "thinking": item.get("thinking", "")}


def _extract_tool_use_block(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "tool_use",
        "id": item.get("id", ""),
        "name": item.get("name", ""),
        "input": item.get("input", {}),
    }


def _extract_tool_result_block(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "tool_result",
        "tool_use_id": item.get("tool_use_id", ""),
        "content": item.get("content", ""),
        "is_error": item.get("is_error", False),
    }


# Populate the parser lookup after all classes and extractors are defined.
_CONTENT_BLOCK_PARSERS = {
    "text": (TextContentBlock, _extract_text_block),
    "thinking": (ThinkingContentBlock, _extract_thinking_block),
    "tool_use": (ToolUseContentBlock, _extract_tool_use_block),
    "tool_result": (ToolResultContentBlock, _extract_tool_result_block),
}


def _parse_content_blocks(
    content: list[dict[str, Any]] | str,
) -> tuple[list[ContentBlock], list[str]]:
    """Parse content array into typed ContentBlock instances.

    Returns a tuple of (blocks, warnings) where warnings are strings
    for unrecognized block types.
    """
    if not isinstance(content, list):
        return ([], [])

    blocks: list[ContentBlock] = []
    warnings: list[str] = []

    for item in content:
        if not isinstance(item, dict):
            continue
        block_type = item.get("type", "")
        entry = _CONTENT_BLOCK_PARSERS.get(block_type)
        if entry is not None:
            cls, extractor = entry
            blocks.append(cls(**extractor(item)))
        else:
            blocks.append(
                GenericContentBlock(
                    type=block_type,
                    raw_type=block_type,
                    raw_data=dict(item),
                )
            )
            warnings.append(f"Unknown content block type: {block_type}")

    return (blocks, warnings)


# ---------------------------------------------------------------------------
# Base message — common field extraction
# ---------------------------------------------------------------------------

# JSON key → Python attribute name for the 5 common fields shared by all messages.
_COMMON_FIELDS: dict[str, str] = {
    "uuid": "uuid",
    "parentUuid": "parent_uuid",
    "timestamp": "timestamp",
    "sessionId": "session_id",
}


def _extract_common_kwargs(raw: dict[str, Any]) -> dict[str, Any]:
    """Extract the common fields shared by all message types."""
    return {
        "uuid": raw.get("uuid"),
        "parent_uuid": raw.get("parentUuid"),
        "timestamp": raw.get("timestamp"),
        "session_id": raw.get("sessionId"),
        "raw_json": dict(raw),
    }


@dataclass(slots=True, kw_only=True)
class BaseMessage:
    """Base class for all message types."""

    type: str = ""
    uuid: str | None = None
    parent_uuid: str | None = None
    timestamp: str | None = None
    session_id: str | None = None
    raw_json: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def _from_raw(cls, raw: dict[str, Any]) -> BaseMessage:
        """Create an instance from a raw JSON dict."""
        kwargs = _extract_common_kwargs(raw)
        kwargs["type"] = raw.get("type", "")
        return cls(**kwargs)


# ---------------------------------------------------------------------------
# Core message types (FR-002a)
# ---------------------------------------------------------------------------


@dataclass(slots=True, kw_only=True)
class UserMessage(BaseMessage):
    """User message with optional content blocks."""

    message: dict[str, Any] | None = None
    cwd: str | None = None
    content_blocks: list[ContentBlock] = field(default_factory=list)

    @classmethod
    def _from_raw(cls, raw: dict[str, Any]) -> UserMessage:
        message = raw.get("message")
        blocks: list[ContentBlock] = []
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, list):
                blocks, _warnings = _parse_content_blocks(content)
        kwargs = _extract_common_kwargs(raw)
        kwargs["type"] = raw.get("type", "user")
        kwargs["message"] = message
        kwargs["cwd"] = raw.get("cwd")
        kwargs["content_blocks"] = blocks
        return cls(**kwargs)


@dataclass(slots=True, kw_only=True)
class AssistantMessage(BaseMessage):
    """Assistant message with parsed content blocks."""

    message: dict[str, Any] | None = None
    request_id: str | None = None
    content_blocks: list[ContentBlock] = field(default_factory=list)
    _content_warnings: list[str] = field(default_factory=list)

    @classmethod
    def _from_raw(cls, raw: dict[str, Any]) -> AssistantMessage:
        message = raw.get("message")
        blocks: list[ContentBlock] = []
        content_warnings: list[str] = []
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, list):
                blocks, content_warnings = _parse_content_blocks(content)
        kwargs = _extract_common_kwargs(raw)
        kwargs["type"] = raw.get("type", "assistant")
        kwargs["message"] = message
        kwargs["request_id"] = raw.get("requestId")
        kwargs["content_blocks"] = blocks
        kwargs["_content_warnings"] = content_warnings
        return cls(**kwargs)


@dataclass(slots=True, kw_only=True)
class SystemMessage(BaseMessage):
    """System message with subtype, level, content, and optional fields."""

    subtype: str | None = None
    level: str | None = None
    content: str | None = None
    duration_ms: int | None = None
    message_count: int | None = None

    @classmethod
    def _from_raw(cls, raw: dict[str, Any]) -> SystemMessage:
        kwargs = _extract_common_kwargs(raw)
        kwargs["type"] = raw.get("type", "system")
        kwargs["subtype"] = raw.get("subtype")
        kwargs["level"] = raw.get("level")
        kwargs["content"] = raw.get("content")
        kwargs["duration_ms"] = raw.get("durationMs")
        kwargs["message_count"] = raw.get("messageCount")
        return cls(**kwargs)


# ---------------------------------------------------------------------------
# Auxiliary message types (FR-002b)
# ---------------------------------------------------------------------------


@dataclass(slots=True, kw_only=True)
class AttachmentMessage(BaseMessage):
    """Attachment message with attachment dict."""

    attachment: dict[str, Any] | None = None

    @classmethod
    def _from_raw(cls, raw: dict[str, Any]) -> AttachmentMessage:
        kwargs = _extract_common_kwargs(raw)
        kwargs["type"] = raw.get("type", "attachment")
        kwargs["attachment"] = raw.get("attachment")
        return cls(**kwargs)


@dataclass(slots=True, kw_only=True)
class CustomTitleMessage(BaseMessage):
    """Custom title message."""

    custom_title: str | None = None

    @classmethod
    def _from_raw(cls, raw: dict[str, Any]) -> CustomTitleMessage:
        kwargs = _extract_common_kwargs(raw)
        kwargs["type"] = raw.get("type", "custom-title")
        kwargs["custom_title"] = raw.get("customTitle")
        return cls(**kwargs)


@dataclass(slots=True, kw_only=True)
class PermissionModeMessage(BaseMessage):
    """Permission mode message."""

    permission_mode: str | None = None

    @classmethod
    def _from_raw(cls, raw: dict[str, Any]) -> PermissionModeMessage:
        kwargs = _extract_common_kwargs(raw)
        kwargs["type"] = raw.get("type", "permission-mode")
        kwargs["permission_mode"] = raw.get("permissionMode")
        return cls(**kwargs)


@dataclass(slots=True, kw_only=True)
class FileHistorySnapshotMessage(BaseMessage):
    """File history snapshot message."""

    snapshot: dict[str, Any] | None = None
    is_snapshot_update: bool = False

    @classmethod
    def _from_raw(cls, raw: dict[str, Any]) -> FileHistorySnapshotMessage:
        kwargs = _extract_common_kwargs(raw)
        kwargs["type"] = raw.get("type", "file-history-snapshot")
        kwargs["snapshot"] = raw.get("snapshot")
        kwargs["is_snapshot_update"] = raw.get("isSnapshotUpdate", False)
        return cls(**kwargs)


@dataclass(slots=True, kw_only=True)
class QueueOperationMessage(BaseMessage):
    """Queue operation message."""

    operation: str | None = None
    content: dict[str, Any] | None = None

    @classmethod
    def _from_raw(cls, raw: dict[str, Any]) -> QueueOperationMessage:
        kwargs = _extract_common_kwargs(raw)
        kwargs["type"] = raw.get("type", "queue-operation")
        kwargs["operation"] = raw.get("operation")
        kwargs["content"] = raw.get("content")
        return cls(**kwargs)


@dataclass(slots=True, kw_only=True)
class AgentNameMessage(BaseMessage):
    """Agent name message."""

    agent_name: str | None = None

    @classmethod
    def _from_raw(cls, raw: dict[str, Any]) -> AgentNameMessage:
        kwargs = _extract_common_kwargs(raw)
        kwargs["type"] = raw.get("type", "agent-name")
        kwargs["agent_name"] = raw.get("agentName")
        return cls(**kwargs)


@dataclass(slots=True, kw_only=True)
class LastPromptMessage(BaseMessage):
    """Last prompt message."""

    last_prompt: dict[str, Any] | None = None

    @classmethod
    def _from_raw(cls, raw: dict[str, Any]) -> LastPromptMessage:
        kwargs = _extract_common_kwargs(raw)
        kwargs["type"] = raw.get("type", "last-prompt")
        kwargs["last_prompt"] = raw.get("lastPrompt")
        return cls(**kwargs)


@dataclass(slots=True, kw_only=True)
class UnknownMessage(BaseMessage):
    """Unknown/unrecognized message type."""

    raw_type: str = ""

    @classmethod
    def _from_raw(cls, raw: dict[str, Any]) -> UnknownMessage:
        kwargs = _extract_common_kwargs(raw)
        kwargs["type"] = "unknown"
        kwargs["raw_type"] = raw.get("type", "")
        return cls(**kwargs)


# ---------------------------------------------------------------------------
# Type registry
# ---------------------------------------------------------------------------

# Map from JSON type string to the message class
_BUILTIN_TYPES: dict[str, type[BaseMessage]] = {
    "user": UserMessage,
    "assistant": AssistantMessage,
    "system": SystemMessage,
    "attachment": AttachmentMessage,
    "custom-title": CustomTitleMessage,
    "permission-mode": PermissionModeMessage,
    "file-history-snapshot": FileHistorySnapshotMessage,
    "queue-operation": QueueOperationMessage,
    "agent-name": AgentNameMessage,
    "last-prompt": LastPromptMessage,
}


class TypeRegistry:
    """Registry mapping type strings to BaseMessage subclasses."""

    def __init__(self) -> None:
        self._registry: dict[str, type[BaseMessage]] = dict(_BUILTIN_TYPES)

    def register(self, msg_type: str, cls: type[BaseMessage]) -> None:
        """Register a type string to a message class."""
        self._registry[msg_type] = cls

    def deserialize(self, raw: dict[str, Any]) -> BaseMessage:
        """Deserialize a raw JSON dict into a typed message instance.

        Returns UnknownMessage if type is missing or unregistered.
        """
        msg_type = raw.get("type", "")
        cls = self._registry.get(msg_type)
        if cls is None:
            return UnknownMessage._from_raw(raw)
        return cls._from_raw(raw)


def create_default_registry() -> TypeRegistry:
    """Create a TypeRegistry with all built-in types registered."""
    return TypeRegistry()


# ---------------------------------------------------------------------------
# Parse warning and result
# ---------------------------------------------------------------------------


@dataclass(slots=True, kw_only=True)
class ParseWarning:
    """Warning produced during parsing."""

    line_number: int
    message: str
    raw_content: str = ""


@dataclass(slots=True, kw_only=True)
class ParseResult:
    """Result of parsing a JSONL session file."""

    messages: list[BaseMessage] = field(default_factory=list)
    warnings: list[ParseWarning] = field(default_factory=list)
    line_count: int = 0
