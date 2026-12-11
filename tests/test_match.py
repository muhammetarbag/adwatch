"""Applicability queries."""

from __future__ import annotations

from datetime import date

from adwatch.match import Query, matches, select
from adwatch.models import Directive


def numbers(directives: list[Directive]) -> list[str]:
    return [d.class_number for d in directives]


def test_empty_query_returns_everything_newest_first(directives: list[Directive]) -> None:
    assert numbers(select(directives, Query())) == ["2026-0203", "2026-0200", "BR-2026-10-01"]


def test_model_filter(directives: list[Directive]) -> None:
    assert numbers(select(directives, Query(model="A330-841"))) == ["2026-0200"]
    assert numbers(select(directives, Query(model="A330"))) == ["2026-0200"]


def test_model_filter_rejects_unknown_type(directives: list[Directive]) -> None:
    assert select(directives, Query(model="B737-800")) == []


def test_exact_excludes_family_coverage(directives: list[Directive]) -> None:
    assert numbers(select(directives, Query(model="A330-200"))) == ["2026-0200"]
    assert select(directives, Query(model="A330-200", exact=True)) == []
    assert numbers(select(directives, Query(model="A330-841", exact=True))) == ["2026-0200"]


def test_holder_filter(directives: list[Directive]) -> None:
    assert numbers(select(directives, Query(holder="ROLLS-ROYCE"))) == ["2026-0203"]
    assert numbers(select(directives, Query(holder="AIRBUS"))) == ["2026-0200"]


def test_class_filter(directives: list[Directive]) -> None:
    assert numbers(select(directives, Query(classes=frozenset({"EAD"})))) == ["2026-0203"]
    assert numbers(select(directives, Query(classes=frozenset({"AD"})))) == [
        "2026-0200",
        "BR-2026-10-01",
    ]


def test_since_filter(directives: list[Directive]) -> None:
    assert numbers(select(directives, Query(since=date(2026, 10, 25)))) == ["2026-0203"]


def test_due_before_filter(directives: list[Directive]) -> None:
    assert numbers(select(directives, Query(due_before=date(2026, 10, 20)))) == ["BR-2026-10-01"]
    assert numbers(select(directives, Query(due_before=date(2026, 11, 4)))) == [
        "2026-0200",
        "BR-2026-10-01",
    ]


def test_due_before_drops_rows_without_effective_date() -> None:
    directive = Directive(class_number="X-1", ad_class="AD", subject="s", holder="H", models=("M",))
    assert matches(directive, Query(due_before=date(2026, 1, 1))) is False


def test_filters_combine(directives: list[Directive]) -> None:
    query = Query(holder="AIRBUS", model="A330-941", classes=frozenset({"AD"}))
    assert numbers(select(directives, query)) == ["2026-0200"]


def test_since_treats_missing_dates_as_oldest() -> None:
    directive = Directive(class_number="X-1", ad_class="AD", subject="s", holder="H", models=("M",))
    assert matches(directive, Query(since=date(2026, 1, 1))) is False


def test_query_describe() -> None:
    assert Query(model="A320").describe() == "model A320"
    assert Query().describe() == "everything"
    assert Query(due_before=date(2026, 1, 1)).describe() == "effective on or before 2026-01-01"


def test_describe_ignores_exact_without_a_model() -> None:
    """`exact` narrows a type; with no type it narrows nothing, so it is not said."""
    assert Query(exact=True).describe() == "everything"
    assert Query(model="A320", exact=True).describe() == "model A320, exact type only"
