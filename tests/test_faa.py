"""Reading FAA directives from the Federal Register payload."""

from __future__ import annotations

from datetime import date

import pytest

from adwatch.faa import parse_faa
from adwatch.models import Directive
from adwatch.sources import SourceError


def by_number(directives: list[Directive]) -> dict[str, Directive]:
    return {d.class_number: d for d in directives}


def test_parses_each_result(faa_payload: dict) -> None:
    assert len(parse_faa(faa_payload)) == 2


def test_ad_number_comes_from_docket_ids(faa_payload: dict) -> None:
    parsed = by_number(parse_faa(faa_payload))
    assert "AD2026-25-03" in parsed


def test_falls_back_to_document_number(faa_payload: dict) -> None:
    parsed = by_number(parse_faa(faa_payload))
    assert "FR-2026-25159" in parsed


def test_holder_is_read_from_the_title(faa_payload: dict) -> None:
    parsed = by_number(parse_faa(faa_payload))
    assert parsed["AD2026-25-03"].holder == "Airbus Helicopters"


def test_dates_and_link(faa_payload: dict) -> None:
    airbus = by_number(parse_faa(faa_payload))["AD2026-25-03"]
    assert airbus.issue_date == date(2026, 12, 10)
    assert airbus.effective_date == date(2027, 1, 15)
    assert airbus.documents == (
        "https://www.federalregister.gov/documents/2026/12/10/2026-25158/airworthiness-directives-airbus-helicopters",
    )


def test_models_are_extracted_from_the_abstract(faa_payload: dict) -> None:
    airbus = by_number(parse_faa(faa_payload))["AD2026-25-03"]
    assert "AS350B" in airbus.models
    assert "AS355E" in airbus.models


def test_missing_effective_date_stays_empty(faa_payload: dict) -> None:
    bell = by_number(parse_faa(faa_payload))["FR-2026-25159"]
    assert bell.effective_date is None


def test_subject_is_a_short_sentence(faa_payload: dict) -> None:
    airbus = by_number(parse_faa(faa_payload))["AD2026-25-03"]
    assert airbus.subject
    assert len(airbus.subject) <= 200


def test_rejects_payload_without_results() -> None:
    with pytest.raises(SourceError):
        parse_faa({"data": []})


def test_skips_rows_without_title_or_number() -> None:
    payload = {
        "results": [
            {"document_number": "1", "title": "", "abstract": "x"},
            {"document_number": "", "title": "Airworthiness Directives; X", "abstract": "x"},
            {"document_number": "3", "title": "Airworthiness Directives; Y", "abstract": "y"},
        ]
    }
    assert [d.class_number for d in parse_faa(payload)] == ["FR-3"]
