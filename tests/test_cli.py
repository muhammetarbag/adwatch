"""Command line, end to end."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from adwatch.cli import main

FIXTURE = Path(__file__).parent / "fixtures" / "sample_easa.json"


def seed(db: Path) -> None:
    assert main(["update", "--db", str(db), "--file", str(FIXTURE)]) == 0


def test_update_then_check(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    seed(db)
    captured = capsys.readouterr()
    assert "easa 3 directives" in captured.out

    assert main(["check", "--db", str(db), "--model", "A330-841"]) == 0
    out = capsys.readouterr().out
    assert "2026-0200" in out
    assert "2026-0203" not in out
    assert "Model-level match only" in out


def test_check_without_mirror(tmp_path: Path, capsys) -> None:
    assert main(["check", "--db", str(tmp_path / "none.db"), "--model", "A330"]) == 1
    assert "run `adwatch update` first" in capsys.readouterr().err


def test_check_json(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    seed(db)
    capsys.readouterr()

    assert (
        main(["check", "--db", str(db), "--holder", "AIRBUS", "--model", "A330-841", "--json"]) == 0
    )
    rows = json.loads(capsys.readouterr().out)
    assert [row["class_number"] for row in rows] == ["2026-0200"]
    assert rows[0]["models"] == ["A330", "A330-841", "A330-941"]
    assert rows[0]["match"] == "exact"
    assert rows[0]["issue_date"] == "2026-10-21"


def test_check_no_match_is_not_an_error(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    seed(db)
    capsys.readouterr()

    assert main(["check", "--db", str(db), "--model", "B737-800"]) == 0
    out = capsys.readouterr().out
    assert "0 directive(s) match" in out


def test_check_limit(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    seed(db)
    capsys.readouterr()

    assert main(["check", "--db", str(db), "--limit", "1"]) == 0
    assert "... 2 more" in capsys.readouterr().out


def test_negative_limit_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(["check", "--db", str(tmp_path / "m.db"), "--limit", "-5"])


def test_check_due_before(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    seed(db)
    capsys.readouterr()

    assert main(["check", "--db", str(db), "--due-before", "2026-10-20"]) == 0
    out = capsys.readouterr().out
    assert "BR-2026-10-01" in out
    assert "2026-0200" not in out


def test_check_exact_drops_family_coverage(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    seed(db)
    capsys.readouterr()

    assert main(["check", "--db", str(db), "--model", "A330-200"]) == 0
    out = capsys.readouterr().out
    assert "2026-0200" in out
    assert "~" in out

    assert main(["check", "--db", str(db), "--model", "A330-200", "--exact"]) == 0
    out = capsys.readouterr().out
    assert "0 directive(s) match" in out


def test_show(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    seed(db)
    capsys.readouterr()

    assert main(["show", "--db", str(db), "2026-0203"]) == 0
    out = capsys.readouterr().out
    assert "ROLLS-ROYCE" in out
    assert "Trent 1000-AE3" in out
    assert "2026-10-27" in out


def test_show_missing(tmp_path: Path, capsys) -> None:
    assert main(["show", "--db", str(tmp_path / "none.db"), "9999-0000"]) == 1
    assert "no directive" in capsys.readouterr().err


def test_stats(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    seed(db)
    capsys.readouterr()

    assert main(["stats", "--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert "directives : 3" in out
    assert "EAD" in out


def test_update_file_wins_over_source(tmp_path: Path, capsys) -> None:
    db = tmp_path / "m.db"
    assert main(["update", "--db", str(db), "--file", str(FIXTURE), "--source", "all"]) == 0
    out = capsys.readouterr().out
    assert "easa 3 directives" in out
    assert "faa " not in out


def test_sources_do_not_erase_each_other(tmp_path: Path, capsys) -> None:
    db = tmp_path / "m.db"
    seed(db)
    capsys.readouterr()

    from adwatch.models import Directive
    from adwatch.store import Store

    faa_rows = [
        Directive(
            class_number="AD2026-25-03",
            ad_class="AD",
            subject="Rotor pitch rod inspection",
            holder="Airbus Helicopters",
            models=("AS350B",),
        )
    ]
    store = Store(db)
    store.sync(faa_rows, origin="faa", source="test")

    assert len(store.all_directives()) == 4
    assert store.origin_counts() == {"easa": 3, "faa": 1}


def test_serve_refuses_an_empty_mirror(tmp_path: Path, capsys) -> None:
    """No mirror, no page: the message says which command builds one."""
    assert main(["serve", "--db", str(tmp_path / "empty.db")]) == 1
    captured = capsys.readouterr()
    assert "the mirror is empty" in captured.err
    assert "adwatch update" in captured.err
