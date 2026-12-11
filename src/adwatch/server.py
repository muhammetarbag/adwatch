"""Local HTTP surface for the register.

Standard library only: the package promises no runtime dependencies, and a
mechanic's laptop may be offline. Binds loopback, serves one HTML document and
three JSON endpoints over the same store the CLI reads.
"""

from __future__ import annotations

import json
import sys
import threading
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from .match import Query, select
from .models import Directive
from .serialize import directive_dict
from .store import Store

HOST = "127.0.0.1"
PORT = 8765
DEFAULT_LIMIT = 50
MAX_LIMIT = 200
CLASSES = frozenset({"AD", "EAD", "ADR", "PAD"})

CSP = (
    "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
    "img-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'"
)


class BadRequest(Exception):
    """A query string the surface cannot honour."""


class Mirror:
    """Parsed directives, rebuilt when the database file changes underneath us.

    Threaded server, one connection per thread: sqlite objects may only be used
    by the thread that opened them, so a shared connection would fail on the
    second concurrent request.
    """

    def __init__(self, store: Store) -> None:
        self.path = store.path
        self._local = threading.local()
        self._lock = threading.Lock()
        self._stamp: tuple[int, int] | None = None
        self._directives: list[Directive] = []

    def store(self) -> Store:
        store = getattr(self._local, "store", None)
        if store is None:
            store = Store(self.path)
            self._local.store = store
        return store

    def _fingerprint(self) -> tuple[int, int] | None:
        try:
            info = self.path.stat()
        except OSError:
            return None
        return (info.st_mtime_ns, info.st_size)

    def directives(self) -> list[Directive]:
        with self._lock:
            stamp = self._fingerprint()
            if stamp != self._stamp or not self._directives:
                self._directives = self.store().all_directives()
                self._stamp = stamp
            return self._directives


def _first(params: dict[str, list[str]], key: str) -> str | None:
    values = params.get(key)
    if not values:
        return None
    value = values[0].strip()
    return value or None


def _string(params: dict[str, list[str]], key: str) -> str | None:
    return _first(params, key)


def _flag(params: dict[str, list[str]], key: str) -> bool:
    return (_first(params, key) or "").lower() in {"1", "true", "yes", "on"}


def _date(params: dict[str, list[str]], key: str) -> date | None:
    raw = _first(params, key)
    if raw is None:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise BadRequest(f"{key} must be YYYY-MM-DD, got {raw!r}") from None


def _integer(params: dict[str, list[str]], key: str, default: int, ceiling: int) -> int:
    raw = _first(params, key)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise BadRequest(f"{key} must be an integer, got {raw!r}") from None
    if value < 0:
        raise BadRequest(f"{key} must not be negative")
    return min(value, ceiling)


def _classes(params: dict[str, list[str]]) -> frozenset[str]:
    raw = _first(params, "class")
    if raw is None:
        return frozenset()
    names = {part.strip().upper() for part in raw.split(",") if part.strip()}
    if not names:
        raise BadRequest("class needs at least one of AD, EAD, ADR, PAD")
    unknown = names - CLASSES
    if unknown:
        raise BadRequest(f"unknown class {', '.join(sorted(unknown))}: use AD, EAD, ADR or PAD")
    return frozenset(names)


def search(mirror: Mirror, params: dict[str, list[str]]) -> dict[str, Any]:
    """The register rows for one query, newest first."""
    query = Query(
        model=_string(params, "model"),
        holder=_string(params, "holder"),
        classes=_classes(params),
        since=_date(params, "since"),
        due_before=_date(params, "due_before"),
        exact=_flag(params, "exact"),
    )
    rows = mirror.directives()
    text = _string(params, "text") or _string(params, "q")
    if text:
        keys = mirror.store().full_text_ids(text)
        rows = [directive for directive in rows if directive.key in keys]
    rows = select(rows, query)
    if not _flag(params, "proposed"):
        rows = [directive for directive in rows if directive.in_force]
    limit = _integer(params, "limit", DEFAULT_LIMIT, MAX_LIMIT)
    offset = _integer(params, "offset", 0, len(rows))
    shown = rows[offset : offset + limit]
    described = query.describe()
    if text:
        described = f"text {text!r}" + ("" if described == "everything" else ", " + described)
    return {
        "total": len(rows),
        "offset": offset,
        "limit": limit,
        "summary": described,
        "results": [directive_dict(directive, query.model) for directive in shown],
    }


def stats(store: Store) -> dict[str, Any]:
    """What the mirror holds, for the title block."""
    classes = store.class_counts()
    meta = store.meta()
    origins = store.origin_counts()
    return {
        "directives": sum(classes.values()),
        "classes": classes,
        "origins": origins,
        "synced_at": meta.get("synced_at") or None,
        "source": meta.get("source") or None,
        "database": str(store.path),
    }


def make_handler(mirror: Mirror) -> type[BaseHTTPRequestHandler]:
    """A request handler bound to one mirror."""

    class Handler(BaseHTTPRequestHandler):
        server_version = "adwatch"
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:  # noqa: N802 - http.server naming
            parsed = urlparse(self.path)
            path = parsed.path
            params = parse_qs(parsed.query, keep_blank_values=False)
            try:
                if path in {"/", "/index.html"}:
                    self._html()
                elif path == "/api/stats":
                    self._json(200, stats(mirror.store()))
                elif path == "/api/search":
                    self._json(200, search(mirror, params))
                elif path.startswith("/api/directive/"):
                    self._directive(unquote(path.removeprefix("/api/directive/")), params)
                else:
                    self._json(404, {"error": f"no route {path}"})
            except BadRequest as exc:
                self._json(400, {"error": str(exc)})

        def _directive(self, class_number: str, params: dict[str, list[str]]) -> None:
            directive, _substituted = mirror.store().resolve(class_number)
            if directive is None:
                self._json(404, {"error": f"no directive {class_number} in the mirror"})
                return
            self._json(200, directive_dict(directive, _string(params, "model")))

        def _html(self) -> None:
            from .ui import PAGE

            self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")

        def _json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send(status, body, "application/json; charset=utf-8")

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:
            if _DEBUG:
                super().log_message(format, *args)

    return Handler


_DEBUG = False


def serve(
    store: Store,
    *,
    host: str = HOST,
    port: int = PORT,
    open_browser: bool = False,
) -> None:
    """Run the surface until interrupted."""
    httpd = ThreadingHTTPServer((host, port), make_handler(Mirror(store)))
    bound_port = httpd.server_address[1]
    url = f"http://{host}:{bound_port}/"
    print(f"adwatch ui on {url}", file=sys.stderr)
    print(f"mirror     {store.path}", file=sys.stderr)
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("", file=sys.stderr)
    finally:
        httpd.server_close()
