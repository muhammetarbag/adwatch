"""Local mirror behaviour."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from adwatch.models import Directive, canonical_key
from adwatch.store import Store, default_db_path


def test_sync_creates_rows(tmp_path: Path, directives: list[Directive]) -> None:
    store = Store(tmp_path / "mirror.db")
    inserted, updated, removed, total = store.sync(directives[:2])
    assert (inserted, updated, removed, total) == (2, 0, 0, 2)
    assert len(store.all_directives()) == 2
    assert store.get("2026-0200") is not None
    assert store.get("nope") is None


def test_sync_is_a_full_mirror(tmp_path: Path, directives: list[Directive]) -> None:
    store = Store(tmp_path / "mirror.db")
    store.sync(directives)
    inserted, updated, removed, total = store.sync(directives[:1])
    assert (inserted, updated, removed, total) == (0, 0, 2, 1)
    assert [d.class_number for d in store.all_directives()] == ["2026-0200"]


def test_sync_records_meta(tmp_path: Path, directives: list[Directive]) -> None:
    store = Store(tmp_path / "mirror.db")
    store.sync(directives, source="test-source")
    meta = store.meta()
    assert meta["source"] == "test-source"
    assert meta["total"] == "3"
    assert meta["synced_at"].endswith("+00:00")


def test_class_counts(tmp_path: Path, directives: list[Directive]) -> None:
    store = Store(tmp_path / "mirror.db")
    store.sync(directives)
    assert store.class_counts() == {"AD": 2, "EAD": 1}


def test_same_number_from_two_sources_is_stored_twice(tmp_path: Path) -> None:
    store = Store(tmp_path / "mirror.db")
    shared = "SHARED-1"
    store.sync(
        [Directive(class_number=shared, ad_class="AD", subject="easa", holder="H", models=("M",))],
        origin="easa",
    )
    store.sync(
        [Directive(class_number=shared, ad_class="AD", subject="faa", holder="H", models=("M",))],
        origin="faa",
    )
    assert store.origin_counts() == {"easa": 1, "faa": 1}
    merged = store.all_directives()
    assert len(merged) == 1
    assert merged[0].subject == "easa"


def test_old_schema_is_rebuilt(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE directives (
            class_number TEXT PRIMARY KEY, ad_class TEXT NOT NULL,
            issue_date TEXT NOT NULL DEFAULT '', effective_date TEXT NOT NULL DEFAULT '',
            subject TEXT NOT NULL, holder TEXT NOT NULL,
            models TEXT NOT NULL DEFAULT '', documents TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO directives VALUES ('OLD-1', 'AD', '', '', 'subject', 'Holder', 'Model', '');
        """
    )
    connection.commit()
    connection.close()

    store = Store(path)
    assert [d.class_number for d in store.all_directives()] == ["OLD-1"]
    assert store.origin_counts() == {"easa": 1}


def test_memory_database(directives: list[Directive]) -> None:
    store = Store(Path(":memory:"))
    store.sync(directives)
    assert len(store.all_directives()) == 3


def test_default_path_honours_env(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ADWATCH_DB", str(tmp_path / "custom.db"))
    assert default_db_path() == tmp_path / "custom.db"


def test_default_path_falls_back_to_xdg(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("ADWATCH_DB", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert default_db_path() == tmp_path / "adwatch" / "adwatch.db"


def test_a_rule_republished_by_easa_is_one_row(tmp_path: Path) -> None:
    store = Store(tmp_path / "mirror.db")
    store.sync(
        [
            Directive(
                class_number="US-2026-25-03",
                ad_class="AD",
                subject="Main rotor pitch rod",
                holder="AIRBUS HELICOPTERS",
                models=("AS350B",),
                effective_date=date(2026, 12, 28),
                documents=("https://easa.europa.eu/x.pdf",),
                origin="easa",
            )
        ],
        origin="easa",
    )
    store.sync(
        [
            Directive(
                class_number="AD2026-25-03",
                ad_class="AD",
                subject="The FAA is superseding Airworthiness Directive 2022-01-01",
                holder="Airbus Helicopters",
                summary="The FAA is superseding Airworthiness Directive 2022-01-01.",
                subject_kind="abstract",
                issue_date=date(2026, 12, 10),
                documents=("https://federalregister.gov/y",),
                origin="faa",
            )
        ],
        origin="faa",
    )

    merged = store.all_directives()
    assert len(merged) == 1
    assert merged[0].class_number == "US-2026-25-03"
    assert merged[0].subject == "Main rotor pitch rod"
    assert merged[0].summary.startswith("The FAA is superseding")
    assert merged[0].documents == (
        "https://easa.europa.eu/x.pdf",
        "https://federalregister.gov/y",
    )


def test_search_finds_words_from_the_subject(tmp_path: Path, directives: list[Directive]) -> None:
    store = Store(tmp_path / "mirror.db")
    store.sync(directives)

    assert len(store.full_text_ids("landing gear")) == 1
    assert store.full_text_ids("landing gear") == {canonical_key("BR-2026-10-01")}
    assert store.full_text_ids("turbine") == {canonical_key("2026-0203")}
    assert store.full_text_ids("nothing-like-this-anywhere") == set()


def test_search_falls_back_to_like_without_an_index(
    tmp_path: Path, directives: list[Directive]
) -> None:
    path = tmp_path / "mirror.db"
    store = Store(path)
    store.sync(directives)
    store.connect().execute("DELETE FROM directives_fts")

    assert store.full_text_ids("landing") == {canonical_key("BR-2026-10-01")}


def test_resolve_falls_back_to_the_newest_revision(tmp_path: Path) -> None:
    store = Store(tmp_path / "mirror.db")
    store.sync(
        [
            Directive(
                class_number="2021-0139R2",
                ad_class="AD",
                subject="Doors - cabin lateral sliding plug door",
                holder="AIRBUS",
                effective_date=date(2026, 11, 1),
            )
        ]
    )

    directive, substituted = store.resolve("2021-0139")
    assert substituted is True
    assert directive is not None
    assert directive.class_number == "2021-0139R2"
    assert directive.revision == 2
    assert directive.base_number == "2021-0139"

    exact, again = store.resolve("2021-0139R2")
    assert again is False
    assert exact is not None


def test_proposed_publications_are_marked_out_of_force(tmp_path: Path) -> None:
    store = Store(tmp_path / "mirror.db")
    store.sync(
        [
            Directive(
                class_number="26-130",
                ad_class="PAD",
                subject="Fuel pump - inspection",
                holder="AIRBUS",
            ),
            Directive(
                class_number="2026-0160",
                ad_class="ADR",
                subject="Time limits - ALS amendment",
                holder="AIRBUS",
            ),
            Directive(
                class_number="2026-0200",
                ad_class="AD",
                subject="Wing - fasteners",
                holder="AIRBUS",
                effective_date=date(2026, 11, 4),
            ),
        ]
    )

    states = {d.class_number: d.in_force for d in store.all_directives()}
    assert states == {"26-130": False, "2026-0160": False, "2026-0200": True}


def test_superseded_revision_is_marked(tmp_path: Path) -> None:
    store = Store(tmp_path / "mirror.db")
    store.sync(
        [
            Directive(class_number="ES-01-00", ad_class="AD", subject="older", holder="H"),
            Directive(class_number="ES-01-00R1", ad_class="AD", subject="newer", holder="H"),
        ]
    )

    marked = {d.class_number: d.superseded_by for d in store.all_directives()}
    assert marked == {"ES-01-00": "ES-01-00R1", "ES-01-00R1": ""}


def test_sync_counts_changed_rows(tmp_path: Path) -> None:
    store = Store(tmp_path / "mirror.db")
    first = Directive(
        class_number="X-1",
        ad_class="AD",
        subject="first subject",
        holder="H",
        effective_date=date(2026, 1, 1),
    )
    store.sync([first])

    changed = Directive(
        class_number="X-1",
        ad_class="AD",
        subject="second subject",
        holder="H",
        effective_date=date(2026, 1, 1),
    )
    inserted, updated, removed, total = store.sync([changed])
    assert (inserted, updated, removed, total) == (0, 1, 0, 1)
    assert store.all_directives()[0].subject == "second subject"
