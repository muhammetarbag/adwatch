"""Local mirror behaviour."""

from __future__ import annotations

from pathlib import Path

from adwatch.models import Directive
from adwatch.store import Store, default_db_path


def test_sync_creates_rows(tmp_path: Path, directives: list[Directive]) -> None:
    store = Store(tmp_path / "mirror.db")
    inserted, removed, total = store.sync(directives[:2])
    assert (inserted, removed, total) == (2, 0, 2)
    assert len(store.all_directives()) == 2
    assert store.get("2026-0200") is not None
    assert store.get("nope") is None


def test_sync_is_a_full_mirror(tmp_path: Path, directives: list[Directive]) -> None:
    store = Store(tmp_path / "mirror.db")
    store.sync(directives)
    inserted, removed, total = store.sync(directives[:1])
    assert (inserted, removed, total) == (0, 2, 1)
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
