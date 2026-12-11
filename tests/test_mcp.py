"""The MCP server, driven over stdio like a real client would."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

from adwatch.models import Directive
from adwatch.store import Store

TIMEOUT = 90


def seed(db: Path, directives: list[Directive]) -> None:
    Store(db).sync(directives)


def serve(db: Path, requests: list[dict]) -> list[dict]:
    env = {**os.environ, "ADWATCH_DB": str(db)}
    payload = "".join(json.dumps(request) + "\n" for request in requests)
    completed = subprocess.run(
        [sys.executable, "-m", "adwatch.mcp"],
        input=payload,
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
        env=env,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    return [json.loads(line) for line in completed.stdout.splitlines() if line.strip()]


def handshake(request_id: int) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "initialize",
        "params": {"protocolVersion": "2024-11-05", "capabilities": {}},
    }


def test_initialize_returns_server_info(tmp_path: Path, directives: list[Directive]) -> None:
    db = tmp_path / "mirror.db"
    seed(db, directives)

    replies = serve(db, [handshake(1)])
    assert len(replies) == 1
    result = replies[0]["result"]
    assert result["protocolVersion"] == "2024-11-05"
    assert result["serverInfo"]["name"] == "adwatch"
    assert "tools" in result["capabilities"]


def test_tools_list_names_the_toolset(tmp_path: Path, directives: list[Directive]) -> None:
    db = tmp_path / "mirror.db"
    seed(db, directives)

    replies = serve(db, [handshake(1), {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}])
    listed = {tool["name"] for tool in replies[1]["result"]["tools"]}
    assert listed == {"check", "show", "stats"}


def test_tools_call_check(tmp_path: Path, directives: list[Directive]) -> None:
    db = tmp_path / "mirror.db"
    seed(db, directives)

    replies = serve(
        db,
        [
            handshake(1),
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "check", "arguments": {"model": "A330-841"}},
            },
        ],
    )
    payload = json.loads(replies[1]["result"]["content"][0]["text"])
    assert len(payload) == 1
    assert payload[0]["class_number"] == "2026-0200"


def test_check_honours_due_before(tmp_path: Path, directives: list[Directive]) -> None:
    db = tmp_path / "mirror.db"
    seed(db, directives)

    replies = serve(
        db,
        [
            handshake(1),
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "check",
                    "arguments": {"model": "A330", "due_before": "2026-11-04"},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "check",
                    "arguments": {"model": "TRENT 1000", "due_before": "2026-11-04"},
                },
            },
        ],
    )
    on_the_day = json.loads(replies[1]["result"]["content"][0]["text"])
    too_late = json.loads(replies[2]["result"]["content"][0]["text"])
    assert [row["class_number"] for row in on_the_day] == ["2026-0200"]
    assert too_late == []


def test_tools_call_show(tmp_path: Path, directives: list[Directive]) -> None:
    db = tmp_path / "mirror.db"
    seed(db, directives)

    replies = serve(
        db,
        [
            handshake(1),
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "show", "arguments": {"class_number": "2026-0203"}},
            },
        ],
    )
    payload = json.loads(replies[1]["result"]["content"][0]["text"])
    assert payload["holder"] == "ROLLS-ROYCE DEUTSCHLAND Ltd & Co KG"


def test_unknown_method_is_rejected(tmp_path: Path, directives: list[Directive]) -> None:
    db = tmp_path / "mirror.db"
    seed(db, directives)

    replies = serve(db, [{"jsonrpc": "2.0", "id": 7, "method": "no/such"}])
    assert replies[0]["error"]["code"] == -32601


def test_malformed_json_is_rejected(tmp_path: Path, directives: list[Directive]) -> None:
    db = tmp_path / "mirror.db"
    seed(db, directives)

    env = {**os.environ, "ADWATCH_DB": str(db)}
    completed = subprocess.run(
        [sys.executable, "-m", "adwatch.mcp"],
        input="{not json}\n",
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
        env=env,
        check=False,
    )
    replies = [json.loads(line) for line in completed.stdout.splitlines() if line.strip()]
    assert replies[0]["error"]["code"] == -32700


def test_ping_is_answered(tmp_path: Path, directives: list[Directive]) -> None:
    db = tmp_path / "mirror.db"
    seed(db, directives)

    replies = serve(db, [{"jsonrpc": "2.0", "id": 9, "method": "ping"}])
    assert replies[0]["result"] == {}


def test_missing_jsonrpc_field_is_rejected(tmp_path: Path, directives: list[Directive]) -> None:
    db = tmp_path / "mirror.db"
    seed(db, directives)

    replies = serve(db, [{"id": 5, "method": "ping"}])
    assert replies[0]["error"]["code"] == -32600


def test_check_can_search_the_text(tmp_path: Path, directives: list[Directive]) -> None:
    db = tmp_path / "mirror.db"
    seed(db, directives)

    replies = serve(
        db,
        [
            handshake(1),
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "check", "arguments": {"text": "landing gear"}},
            },
        ],
    )
    payload = json.loads(replies[1]["result"]["content"][0]["text"])
    assert [row["class_number"] for row in payload] == ["BR-2026-10-01"]


def test_check_hides_proposed_by_default(tmp_path: Path, directives: list[Directive]) -> None:
    db = tmp_path / "mirror.db"
    seed(
        db,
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
        ],
    )

    replies = serve(
        db,
        [
            handshake(1),
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "check", "arguments": {"model": "A330"}},
            },
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "check",
                    "arguments": {"model": "A330", "proposed": True},
                },
            },
        ],
    )
    plain = json.loads(replies[1]["result"]["content"][0]["text"])
    asked = json.loads(replies[2]["result"]["content"][0]["text"])
    assert "26-130" not in [row["class_number"] for row in plain]
    assert "26-130" in [row["class_number"] for row in asked]
