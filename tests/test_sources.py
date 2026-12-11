"""Reading the published archive."""

from __future__ import annotations

from datetime import date

import pytest

from adwatch.models import Directive
from adwatch.sources import SourceError, documents_of, parse_date, parse_easa


def test_parse_date_accepts_both_layouts() -> None:
    assert parse_date("10/27/2026") == date(2026, 10, 27)
    assert parse_date("2026-10-27") == date(2026, 10, 27)


def test_parse_date_rejects_junk() -> None:
    assert parse_date(None) is None
    assert parse_date("") is None
    assert parse_date("not a date") is None


def test_documents_of_absolutises_relative_links() -> None:
    raw = '<a href="/download/x.pdf">x</a><br><a href="https://ad.easa.europa.eu/y.zip">y</a>'
    assert documents_of(raw) == (
        "https://www.easa.europa.eu/download/x.pdf",
        "https://ad.easa.europa.eu/y.zip",
    )


def test_documents_of_empty() -> None:
    assert documents_of("") == ()
    assert documents_of(None) == ()


def test_parse_easa_reads_every_row(directives: list[Directive]) -> None:
    assert len(directives) == 3
    by_number = {d.class_number: d for d in directives}

    airbus = by_number["2026-0200"]
    assert airbus.ad_class == "AD"
    assert airbus.holder == "AIRBUS S.A.S."
    assert airbus.models == ("A330", "A330-841", "A330-941")
    assert airbus.issue_date == date(2026, 10, 21)
    assert airbus.effective_date == date(2026, 11, 4)
    assert airbus.documents == (
        "https://www.easa.europa.eu/download/AD-tmp-storage/EASA_AD_2026_0200.pdf",
    )

    emb = by_number["BR-2026-10-01"]
    assert emb.models == ("EMB-505 (Phenom 300)",)
    assert emb.documents == ()


def test_parse_easa_skips_rows_without_number_or_subject() -> None:
    payload = {
        "data": [
            {"Class number": "", "Subject": "x", "Approval Holder / Type Designation": "A\nB"},
            {
                "Class number": "2026-0001",
                "Subject": "",
                "Approval Holder / Type Designation": "A\nB",
            },
            {
                "Class number": "2026-0002",
                "Subject": "ok",
                "Approval Holder / Type Designation": "A\nB",
            },
        ]
    }
    assert [d.class_number for d in parse_easa(payload)] == ["2026-0002"]


def test_parse_easa_requires_a_data_list() -> None:
    with pytest.raises(SourceError):
        parse_easa({"rows": []})


def test_row_roundtrip(directives: list[Directive]) -> None:
    for directive in directives:
        assert Directive.from_row(directive.as_row()) == directive
