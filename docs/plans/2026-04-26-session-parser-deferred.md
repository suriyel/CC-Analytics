Source: docs/plans/2026-04-26-session-parser-srs.md
Date: 2026-04-26

# Deferred Backlog — session-parser

## FR-005: 可配置消息过滤
**Priority**: Should
**Rationale**: 调用方可自行在获取全部消息后过滤，不影响核心解析能力
**EARS**: When a session is parsed, the system shall allow the caller to configure message filters that exclude specific message types or content patterns from the parsing result, returning only messages that match the configured criteria.
**Acceptance Criteria**:
- Given a session with messages of types user, assistant, and system, when a filter is configured to exclude system messages, then the parsing result contains only user and assistant messages.
- Given a session with no filter configured, when parsed, then all messages are returned (default behavior unchanged).
- Given an invalid filter expression, when parsing is attempted, then a descriptive error is raised before parsing begins.

## FR-007: 文件变更监听
**Priority**: Should
**Rationale**: 依赖运行环境支持watchdog/inotify，FR-008增量解析可通过手动触发替代
**EARS**: When a session file is modified (appended to), the system shall detect the change via filesystem watch mechanisms and automatically trigger incremental parsing (FR-008) without explicit caller action.
**Acceptance Criteria**:
- Given a session file that is being actively appended to by Claude Code, when new lines are written, then the watcher detects the change within 2 seconds and triggers incremental parsing.
- Given a session file watcher that is started, when the file is deleted, then the watcher stops gracefully and logs a warning.
- Given an environment where filesystem watching is not supported, when the watcher is initialized, then a descriptive error is raised indicating the unsupported environment.
