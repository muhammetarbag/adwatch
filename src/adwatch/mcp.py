"""Minimal MCP server for adwatch.

Newline-delimited JSON-RPC 2.0 over stdin/stdout, so an agent can ask the local
mirror which airworthiness directives apply without shelling out to the CLI::

    python -m adwatch.mcp

stdout carries protocol frames only, one JSON object per line; diagnostics go
to stderr. The mirror is $ADWATCH_DB, or $XDG_DATA_HOME/adwatch/adwatch.db when
unset, resolved by adwatch.store.Store.
"""

from __future__ import annotations

import contextlib
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from .match import Query, select
from .serialize import directive_dict
from .store import Store

PROTOCOL_VERSION = "2024-11-05"
DEFAULT_LIMIT = 50
CLASSES = frozenset({"AD", "EAD", "ADR", "PAD"})
SERVER_NAME = "adwatch"
SERVER_VERSION = "0.2.0"

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

CAVEAT = (
    "Model-level match only: confirm serial number, mod state and embodiment "
    "against the published directive before acting on it."
)

INSTRUCTIONS = (
    "Answers which airworthiness directives apply to an aircraft, from the "
    "mirror built by 'adwatch update'. Call 'check' with the type designation "
    "and approval holder, then 'show' for one record in full. " + CAVEAT
)

_STORE: Store | None = None


class InvalidParams(Exception):
    """Arguments the caller can fix; reported as JSON-RPC -32602."""


class ToolFailure(Exception):
    """A sound request that cannot be served; reported as an isError result."""


def _log(message: str) -> None:
    """Diagnostics never share a stream with protocol frames."""
    with contextlib.suppress(OSError, ValueError):
        print(f"adwatch-mcp: {message}", file=sys.stderr, flush=True)


def _utf8_stdout() -> None:
    """Write UTF-8 whatever locale the client launched us with.

    A stray surrogate in a directive subject goes out as a JSON escape instead
    of raising on encode. stdin is decoded strictly, in serve().
    """
    stdout = getattr(sys.stdout, "reconfigure", None)
    if stdout is not None:
        stdout(encoding="utf-8", errors="backslashreplace")


def _store() -> Store:
    """Open the mirror on first use, so initialize and ping touch nothing."""
    global _STORE
    if _STORE is None:
        _STORE = Store()
    return _STORE


def _close_store() -> None:
    global _STORE
    if _STORE is not None:
        _STORE.close()
        _STORE = None


def _optional_str(arguments: dict[str, Any], key: str) -> str | None:
    value = arguments.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise InvalidParams(f"{key} must be a string")
    return value.strip() or None


def _optional_flag(arguments: dict[str, Any], key: str) -> bool:
    value = arguments.get(key)
    if value is None:
        return False
    if not isinstance(value, bool):
        raise InvalidParams(f"{key} must be a boolean")
    return value


def _optional_date(arguments: dict[str, Any], key: str) -> date | None:
    raw = _optional_str(arguments, key)
    if raw is None:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise InvalidParams(f"{key} must be YYYY-MM-DD, got {raw!r}") from None


def _optional_limit(arguments: dict[str, Any], default: int = DEFAULT_LIMIT) -> int:
    value = arguments.get("limit")
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidParams("limit must be an integer")
    if value < 0:
        raise InvalidParams("limit must be 0 (all) or a positive integer")
    return value


def _classes(arguments: dict[str, Any]) -> frozenset[str]:
    value = arguments.get("class")
    if value is None:
        return frozenset()
    if isinstance(value, str):
        parts = value.split(",")
    elif isinstance(value, list) and all(isinstance(item, str) for item in value):
        parts = value
    else:
        raise InvalidParams("class must be a comma separated string or a list of strings")
    names = {part.strip().upper() for part in parts if part.strip()}
    if not names:
        raise InvalidParams("class needs at least one publication class (AD, EAD, ADR, PAD)")
    unknown = names - CLASSES
    if unknown:
        raise InvalidParams(f"unknown class {', '.join(sorted(unknown))} (AD, EAD, ADR, PAD)")
    return frozenset(names)


def _tool_check(arguments: dict[str, Any]) -> list[dict[str, Any]]:
    model = _optional_str(arguments, "model")
    limit = _optional_limit(arguments)
    query = Query(
        holder=_optional_str(arguments, "holder"),
        model=model,
        classes=_classes(arguments),
        since=_optional_date(arguments, "since"),
        due_before=_optional_date(arguments, "due_before"),
        exact=_optional_flag(arguments, "exact"),
    )
    store = _store()
    directives = store.all_directives()
    if not directives:
        raise ToolFailure("mirror is empty: run 'adwatch update' first")
    text = _optional_str(arguments, "text")
    if text:
        keys = store.full_text_ids(text)
        directives = [directive for directive in directives if directive.key in keys]
    hits = select(directives, query)
    if not _optional_flag(arguments, "proposed"):
        hits = [directive for directive in hits if directive.in_force]
    shown = hits if limit == 0 else hits[:limit]
    return [directive_dict(directive, model) for directive in shown]


def _tool_show(arguments: dict[str, Any]) -> dict[str, Any]:
    class_number = _optional_str(arguments, "class_number")
    if class_number is None:
        raise InvalidParams("class_number is required")
    directive, _substituted = _store().resolve(class_number)
    if directive is None:
        raise ToolFailure(f"no directive {class_number} in the mirror")
    return directive_dict(directive)


def _tool_stats(_arguments: dict[str, Any]) -> dict[str, Any]:
    store = _store()
    counts = store.class_counts()
    meta = store.meta()
    return {
        "directives": sum(counts.values()),
        "classes": counts,
        "database": str(store.path),
        "last_sync": meta.get("synced_at"),
        "source": meta.get("source") or None,
    }


@dataclass(frozen=True, slots=True)
class Tool:
    """One callable tool and the schema a client needs to call it."""

    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[[dict[str, Any]], Any]

    def descriptor(self) -> dict[str, Any]:
        """This tool's tools/list entry."""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }


_CHECK_INPUT: dict[str, Any] = {
    "type": "object",
    "properties": {
        "model": {
            "type": "string",
            "description": "type designation, e.g. A320-214",
        },
        "holder": {
            "type": "string",
            "description": "approval holder, e.g. AIRBUS",
        },
        "class": {
            "description": (
                "publication classes to keep, comma separated (AD, EAD, ADR, PAD) or a list of them"
            ),
            "anyOf": [
                {"type": "string"},
                {"type": "array", "items": {"type": "string"}},
            ],
        },
        "since": {
            "type": "string",
            "format": "date",
            "description": "only directives issued on or after this date (YYYY-MM-DD)",
        },
        "due_before": {
            "type": "string",
            "format": "date",
            "description": "only directives effective on or before this date (YYYY-MM-DD)",
        },
        "exact": {
            "type": "boolean",
            "default": False,
            "description": ("only directives published for the exact type, not a covering family"),
        },
        "text": {
            "type": "string",
            "description": (
                "words that must appear in the subject, summary, holder or "
                "designations; searches the full text index"
            ),
        },
        "proposed": {
            "type": "boolean",
            "default": False,
            "description": (
                "also return proposed (PAD) and under-review (ADR) publications, "
                "which are not in force"
            ),
        },
        "limit": {
            "type": "integer",
            "minimum": 0,
            "default": DEFAULT_LIMIT,
            "description": "rows to return; 0 for all",
        },
    },
    "additionalProperties": False,
}

_SHOW_INPUT: dict[str, Any] = {
    "type": "object",
    "properties": {
        "class_number": {
            "type": "string",
            "description": "publication number, e.g. 2026-0203",
        }
    },
    "required": ["class_number"],
    "additionalProperties": False,
}

_STATS_INPUT: dict[str, Any] = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}

TOOLS: tuple[Tool, ...] = (
    Tool(
        name="check",
        description=(
            "List the airworthiness directives that apply to an aircraft, "
            "newest first. Returns at most 'limit' rows "
            f"(default {DEFAULT_LIMIT}); pass 0 for every match, since a full "
            "page can hide older applicable directives. Matches are "
            "model-level: confirm serial number, mod state and embodiment "
            "before acting on a directive."
        ),
        input_schema=_CHECK_INPUT,
        handler=_tool_check,
    ),
    Tool(
        name="show",
        description="Print one directive in full, by publication number.",
        input_schema=_SHOW_INPUT,
        handler=_tool_show,
    ),
    Tool(
        name="stats",
        description=(
            "Directive counts per publication class, database path, last sync time and source."
        ),
        input_schema=_STATS_INPUT,
        handler=_tool_stats,
    ),
)

_TOOLS: dict[str, Tool] = {tool.name: tool for tool in TOOLS}


def _result(msg_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _error(msg_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def _tool_result(payload: Any, *, is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
        "isError": is_error,
    }


def _initialize_result() -> dict[str, Any]:
    return {
        "protocolVersion": PROTOCOL_VERSION,
        "capabilities": {"tools": {}},
        "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        "instructions": INSTRUCTIONS,
    }


def _call_tool(params: dict[str, Any]) -> dict[str, Any]:
    name = params.get("name")
    if not isinstance(name, str) or not name:
        raise InvalidParams("tools/call needs a tool name")
    arguments = params.get("arguments")
    if arguments is None:
        arguments = {}
    elif not isinstance(arguments, dict):
        raise InvalidParams("tool arguments must be a JSON object")
    tool = _TOOLS.get(name)
    if tool is None:
        known = ", ".join(sorted(_TOOLS))
        raise InvalidParams(f"unknown tool {name!r}; available: {known}")
    unknown = sorted(set(arguments) - set(tool.input_schema["properties"]))
    if unknown:
        listed = ", ".join(unknown)
        raise InvalidParams(f"unknown argument(s): {listed}")
    try:
        payload = tool.handler(arguments)
    except ToolFailure as exc:
        return _tool_result({"error": str(exc)}, is_error=True)
    return _tool_result(payload)


def _dispatch(message: Any) -> dict[str, Any] | None:
    """Answer one decoded message, or return None for a notification."""
    if not isinstance(message, dict):
        return _error(None, INVALID_REQUEST, "a request must be a JSON object")
    method = message.get("method")
    if "id" not in message:
        if isinstance(method, str):
            return None  # notifications/initialized and friends get no answer
        return _error(None, INVALID_REQUEST, "a notification needs a string method")
    msg_id = message.get("id")
    if not isinstance(method, str):
        return _error(msg_id, INVALID_REQUEST, "a request needs a string method")
    params = message.get("params")
    try:
        if method == "initialize":
            return _result(msg_id, _initialize_result())
        if method == "ping":
            return _result(msg_id, {})
        if method == "tools/list":
            return _result(msg_id, {"tools": [tool.descriptor() for tool in TOOLS]})
        if method == "tools/call":
            if not isinstance(params, dict):
                raise InvalidParams("tools/call needs params")
            return _result(msg_id, _call_tool(params))
    except InvalidParams as exc:
        return _error(msg_id, INVALID_PARAMS, str(exc))
    except Exception as exc:  # an unreadable mirror must not kill the session
        _log(f"{method} failed: {type(exc).__name__}: {exc}")
        return _error(msg_id, INTERNAL_ERROR, f"{method} failed: {type(exc).__name__}")
    return _error(msg_id, METHOD_NOT_FOUND, f"unknown method {method!r}")


def _emit(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _discard_stdout() -> None:
    """Close a dead pipe here, so the final interpreter flush cannot fail."""
    with contextlib.suppress(OSError, ValueError):
        sys.stdout.close()


def _handle_line(line: str) -> dict[str, Any] | None:
    """Turn one input line into a reply, or None when nothing is to be sent."""
    line = line.strip()
    if not line:
        return None
    try:
        message = json.loads(line)
    except ValueError as exc:
        _log(f"dropped unparseable line: {exc}")
        return _error(None, PARSE_ERROR, f"invalid JSON: {exc}")
    if not isinstance(message, dict):
        return _error(None, INVALID_REQUEST, "request must be a JSON object")
    if message.get("jsonrpc") != "2.0":
        return _error(message.get("id"), INVALID_REQUEST, 'jsonrpc must be "2.0"')
    return _dispatch(message)


def serve() -> int:
    """Read one JSON-RPC message per line until stdin closes.

    stdin is decoded strictly: a byte that is not UTF-8 is a parse error, never
    a replacement character that would turn a corrupted model into a claim of
    "no applicable directive".
    """
    _utf8_stdout()
    source = getattr(sys.stdin, "buffer", None)
    if source is None:
        source = sys.stdin
    for raw in source:
        if isinstance(raw, bytes):
            try:
                reply = _handle_line(raw.decode("utf-8"))
            except UnicodeDecodeError as exc:
                _log(f"dropped undecodable line: {exc}")
                reply = _error(None, PARSE_ERROR, "line is not UTF-8")
        else:
            reply = _handle_line(raw)
        if reply is None:
            continue
        try:
            _emit(reply)
        except BrokenPipeError:
            _log("client closed stdout; exiting")
            _discard_stdout()
            return 0
    return 0


def main() -> int:
    try:
        return serve()
    except KeyboardInterrupt:
        return 0
    finally:
        _close_store()


if __name__ == "__main__":
    raise SystemExit(main())
