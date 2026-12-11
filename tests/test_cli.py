"""Command line, end to end."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from adwatch.cli import main
from adwatch.models import Directive
from adwatch.store import Store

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


def _with_pad(tmp_path: Path) -> Path:
    """The fixture plus one proposed directive, which carries no effective date."""
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    payload["data"].append(
        {
            "Class number": "26-130",
            "AD class": "PAD",
            "Subject": "Fuel pump \u2013 Inspection",
            "Approval Holder / Type Designation": "AIRBUS\nA330",
            "Issue Date": "10/26/2026",
            "Effective date": "",
            "Documents": "",
        }
    )
    path = tmp_path / "with_pad.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_proposed_publications_are_hidden_by_default(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    assert main(["update", "--db", str(db), "--file", str(_with_pad(tmp_path))]) == 0
    capsys.readouterr()

    assert main(["check", "--db", str(db), "--model", "A330"]) == 0
    assert "26-130" not in capsys.readouterr().out

    assert main(["check", "--db", str(db), "--model", "A330", "--proposed"]) == 0
    out = capsys.readouterr().out
    assert "26-130" in out
    assert "not in force" in out


def test_check_searches_the_text(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    seed(db)
    capsys.readouterr()

    assert main(["check", "--db", str(db), "-q", "landing gear"]) == 0
    out = capsys.readouterr().out
    assert "BR-2026-10-01" in out
    assert "2026-0200" not in out


def test_check_writes_csv(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    seed(db)
    capsys.readouterr()

    assert main(["check", "--db", str(db), "--holder", "AIRBUS", "--format", "csv"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0].startswith("class_number,class,match,issue_date")
    assert len(lines) == 2
    assert lines[1].startswith("2026-0200,AD,")


def test_check_writes_markdown(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    seed(db)
    capsys.readouterr()

    assert main(["check", "--db", str(db), "--model", "A330-841", "--format", "md"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0].startswith("| number | match |")
    assert lines[1].startswith("| --- | --- |")
    assert "2026-0200" in lines[2]


def test_update_refuses_a_collapsed_source(tmp_path: Path, capsys) -> None:
    db = tmp_path / "mirror.db"
    seed(db)
    capsys.readouterr()

    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    payload["data"] = payload["data"][:1]
    small = tmp_path / "small.json"
    small.write_text(json.dumps(payload), encoding="utf-8")

    assert main(["update", "--db", str(db), "--file", str(small)]) == 1
    assert "refusing to replace the mirror" in capsys.readouterr().err
    assert len(Store(db).all_directives()) == 3

    assert main(["update", "--db", str(db), "--file", str(small), "--force"]) == 0
    assert len(Store(db).all_directives()) == 1


def test_stats_reports_the_deduplicated_count(tmp_path: Path, capsys) -> None:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    payload["data"].append(
        {
            "Class number": "US-2026-10-01",
            "AD class": "AD",
            "Subject": "Landing Gear \u2013 Inspection",
            "Approval Holder / Type Designation": "EMBRAER\nEMB-505",
            "Issue Date": "10/02/2026",
            "Effective date": "10/16/2026",
            "Documents": "",
        }
    )
    source = tmp_path / "dedup.json"
    source.write_text(json.dumps(payload), encoding="utf-8")

    db = tmp_path / "mirror.db"
    assert main(["update", "--db", str(db), "--file", str(source)]) == 0
    Store(db).sync(
        [
            Directive(
                class_number="AD2026-10-01",
                ad_class="AD",
                subject="The FAA is adopting",
                holder="Embraer",
                summary="The FAA is adopting a new airworthiness directive.",
                origin="faa",
            )
        ],
        origin="faa",
    )
    capsys.readouterr()

    assert main(["stats", "--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert "directives : 5" in out
    assert "unique     : 4 (1 republished by both sources)" in out
