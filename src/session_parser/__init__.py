"""session_parser — JSONL session parsing library.

Public API exports for Feature #1: JSONL parsing and message type modeling.
"""

from session_parser.models import (
    AgentNameMessage,
    AssistantMessage,
    AttachmentMessage,
    BaseMessage,
    ContentBlock,
    CustomTitleMessage,
    FileHistorySnapshotMessage,
    GenericContentBlock,
    LastPromptMessage,
    ParseResult,
    ParseWarning,
    PermissionModeMessage,
    QueueOperationMessage,
    SystemMessage,
    TextContentBlock,
    ThinkingContentBlock,
    ToolResultContentBlock,
    ToolUseContentBlock,
    TypeRegistry,
    UnknownMessage,
    UserMessage,
)
from session_parser.parser import SessionParser
from session_parser.reader import JsonlReader

__all__ = [
    # Messages
    "BaseMessage",
    "UserMessage",
    "AssistantMessage",
    "SystemMessage",
    "AttachmentMessage",
    "CustomTitleMessage",
    "PermissionModeMessage",
    "FileHistorySnapshotMessage",
    "QueueOperationMessage",
    "AgentNameMessage",
    "LastPromptMessage",
    "UnknownMessage",
    # Content blocks
    "ContentBlock",
    "TextContentBlock",
    "ThinkingContentBlock",
    "ToolUseContentBlock",
    "ToolResultContentBlock",
    "GenericContentBlock",
    # Core classes
    "TypeRegistry",
    "JsonlReader",
    "SessionParser",
    "ParseResult",
    "ParseWarning",
]
