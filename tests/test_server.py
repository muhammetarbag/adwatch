"""The local HTTP surface, driven over real sockets."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from adwatch.models import Directive
from adwatch.server import Mirror, make_handler
from adwatch.store import Store

TIMEOUT = 10


@contextmanager
def running(db: Path) -> Iterator[str]:
    """Serve ``db`` on a free port for the duration of the block."""
    store = Store(db)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(Mirror(store)))
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=TIMEOUT)


def get(base: str, path: str, params: dict[str, str] | None = None) -> tuple[int, str]:
    url = base + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url)  # noqa: S310 - loopback in tests
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8")


@pytest.fixture
def db(tmp_path: Path, directives: list[Directive]) -> Path:
    path = tmp_path / "mirror.db"
    Store(path).sync(directives)
    return path


def test_root_serves_the_page(db: Path) -> None:
    with running(db) as base:
        status, body = get(base, "/")
    assert status == 200
    assert "<title>adwatch — airworthiness register</title>" in body
    assert 'id="register"' in body


def test_stats_reports_the_mirror(db: Path) -> None:
    with running(db) as base:
        status, body = get(base, "/api/stats")
    assert status == 200
    payload = json.loads(body)
    assert payload["directives"] == 3
    assert payload["origins"] == {"easa": 3}
    assert payload["classes"] == {"AD": 2, "EAD": 1}


def test_search_filters_by_model_and_reports_the_match_kind(db: Path) -> None:
    with running(db) as base:
        status, body = get(base, "/api/search", {"model": "A330"})
    assert status == 200
    payload = json.loads(body)
    assert payload["total"] == 1
    assert payload["summary"] == "model A330"
    row = payload["results"][0]
    assert row["class_number"] == "2026-0200"
    assert row["match"] == "exact"
    assert row["documents"]


def test_search_honours_due_before(db: Path) -> None:
    with running(db) as base:
        _, body = get(base, "/api/search", {"model": "TRENT 1000", "due_before": "2026-11-04"})
    assert json.loads(body)["total"] == 0


def test_search_pages_with_limit_and_offset(db: Path) -> None:
    with running(db) as base:
        _, body = get(base, "/api/search", {"limit": "1", "offset": "1"})
    payload = json.loads(body)
    assert payload["total"] == 3
    assert len(payload["results"]) == 1
    assert payload["offset"] == 1


def test_search_rejects_a_bad_date(db: Path) -> None:
    with running(db) as base:
        status, body = get(base, "/api/search", {"since": "11.02.2026"})
    assert status == 400
    assert "YYYY-MM-DD" in json.loads(body)["error"]


def test_search_rejects_a_bad_limit(db: Path) -> None:
    with running(db) as base:
        status, body = get(base, "/api/search", {"limit": "-3"})
    assert status == 400
    assert "negative" in json.loads(body)["error"]


def test_directive_carries_the_query_context(db: Path) -> None:
    with running(db) as base:
        status, body = get(base, "/api/directive/2026-0200", {"model": "A330-841"})
    assert status == 200
    payload = json.loads(body)
    assert payload["match"] == "exact"
    assert payload["holder"] == "AIRBUS S.A.S."


def test_unknown_directive_is_a_404(db: Path) -> None:
    with running(db) as base:
        status, body = get(base, "/api/directive/NOPE")
    assert status == 404
    assert "no directive NOPE" in json.loads(body)["error"]


def test_unknown_route_is_a_404(db: Path) -> None:
    with running(db) as base:
        status, body = get(base, "/api/nope")
    assert status == 404
    assert "no route" in json.loads(body)["error"]


def test_concurrent_requests_do_not_share_a_connection(db: Path) -> None:
    """One sqlite connection per thread: a shared one raises on the second request."""
    results: list[int] = []

    with running(db) as base:

        def hit() -> None:
            status, _ = get(base, "/api/search", {"model": "A330"})
            results.append(status)

        threads = [threading.Thread(target=hit) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=TIMEOUT)

    assert results == [200, 200, 200, 200]


def test_unknown_class_is_rejected(db: Path) -> None:
    """A typo must not read as "this aircraft has no directives"."""
    with running(db) as base:
        status, body = get(base, "/api/search", {"class": "XX"})
    assert status == 400
    assert "unknown class XX" in json.loads(body)["error"]


def test_exact_without_a_model_changes_nothing(db: Path) -> None:
    with running(db) as base:
        _, body = get(base, "/api/search", {"exact": "1", "limit": "2"})
    payload = json.loads(body)
    assert payload["total"] == 3
    assert payload["summary"] == "everything"


def test_search_finds_words_from_the_subject(db: Path) -> None:
    with running(db) as base:
        status, body = get(base, "/api/search", {"q": "landing gear"})
    payload = json.loads(body)
    assert status == 200
    assert [row["class_number"] for row in payload["results"]] == ["BR-2026-10-01"]
    assert payload["summary"].startswith("text 'landing gear'")


def test_proposed_rows_are_hidden_unless_asked(tmp_path: Path, directives: list[Directive]) -> None:
    path = tmp_path / "mirror.db"
    Store(path).sync(
        [
            *directives,
            Directive(
                class_number="26-130",
                ad_class="PAD",
                subject="Fuel pump - inspection",
                holder="AIRBUS",
                models=("A330",),
                issue_date=date(2026, 10, 26),
            ),
        ]
    )

    with running(path) as base:
        _, plain = get(base, "/api/search", {"model": "A330"})
        _, asked = get(base, "/api/search", {"model": "A330", "proposed": "1"})
    assert "26-130" not in plain
    asked_rows = json.loads(asked)["results"]
    proposed = [row for row in asked_rows if row["class_number"] == "26-130"]
    assert proposed and proposed[0]["in_force"] is False


def test_directive_carries_the_revision_state(tmp_path: Path, directives: list[Directive]) -> None:
    path = tmp_path / "mirror.db"
    Store(path).sync(
        [
            *directives,
            Directive(
                class_number="ES-01-00R1",
                ad_class="AD",
                subject="Older revision",
                holder="AIRBUS",
                models=("A330",),
                effective_date=date(2026, 11, 1),
            ),
        ]
    )

    with running(path) as base:
        status, body = get(base, "/api/directive/ES-01-00R1")
    payload = json.loads(body)
    assert status == 200
    assert payload["revision"] == 1
    assert payload["base_number"] == "ES-01-00"
    assert payload["in_force"] is True
