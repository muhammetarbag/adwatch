"""SQLite mirror of published directives.

One row per publication and source, replaced per source on every sync so the
local mirror never drifts from the source archive. Rows are deduplicated by
canonical key when read, because EASA republishes FAA directives under its own
numbering: the same rule arrives as ``US-2026-25-03`` from one source and
``AD2026-25-03`` from the other.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

from .models import Directive, base_of, canonical_key, is_proposed, revision_of

SCHEMA_VERSION = 3

SCHEMA = """
CREATE TABLE IF NOT EXISTS directives (
    class_number   TEXT NOT NULL,
    ad_class       TEXT NOT NULL,
    issue_date     TEXT NOT NULL DEFAULT '',
    effective_date TEXT NOT NULL DEFAULT '',
    subject        TEXT NOT NULL,
    subject_kind   TEXT NOT NULL DEFAULT 'title',
    summary        TEXT NOT NULL DEFAULT '',
    holder         TEXT NOT NULL,
    models         TEXT NOT NULL DEFAULT '',
    documents      TEXT NOT NULL DEFAULT '',
    origin         TEXT NOT NULL DEFAULT 'easa',
    base_number    TEXT NOT NULL DEFAULT '',
    revision       INTEGER NOT NULL DEFAULT 0,
    in_force       INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (class_number, origin)
);
CREATE INDEX IF NOT EXISTS directives_holder ON directives(holder);
CREATE INDEX IF NOT EXISTS directives_issue ON directives(issue_date);
CREATE INDEX IF NOT EXISTS directives_origin ON directives(origin);
CREATE INDEX IF NOT EXISTS directives_base ON directives(base_number);
CREATE INDEX IF NOT EXISTS directives_inforce ON directives(in_force);
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS directives_fts USING fts5(
    key,
    class_number UNINDEXED,
    subject,
    summary,
    holder,
    models,
    tokenize = 'unicode61 remove_diacritics 2'
);
INSERT OR IGNORE INTO meta (key, value) VALUES ('schema_version', '3');
"""

_COLUMNS = (
    "class_number",
    "ad_class",
    "issue_date",
    "effective_date",
    "subject",
    "subject_kind",
    "summary",
    "holder",
    "models",
    "documents",
    "origin",
    "base_number",
    "revision",
    "in_force",
)

_SELECT = f"SELECT {', '.join(_COLUMNS)} FROM directives"
_ORIGIN = _COLUMNS.index("origin")


def default_db_path() -> Path:
    """``$ADWATCH_DB``, else ``$XDG_DATA_HOME/adwatch/adwatch.db``."""
    override = os.environ.get("ADWATCH_DB")
    if override:
        return Path(override).expanduser()
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "adwatch" / "adwatch.db"


def _tables(connection: sqlite3.Connection) -> set[str]:
    return {
        row["name"]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
        )
    }


def _date_or_none(text: str) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def _columns_of(connection: sqlite3.Connection, table: str) -> set[str]:
    return {entry["name"] for entry in connection.execute(f"PRAGMA table_info({table})")}


def _backfill(connection: sqlite3.Connection) -> None:
    """Fill the derived columns of rows that predate them."""
    rows = connection.execute(
        "SELECT rowid, class_number, ad_class, effective_date, origin FROM directives"
    ).fetchall()
    updates = [
        (
            base_of(row["class_number"]),
            revision_of(row["class_number"]),
            0 if is_proposed(row["ad_class"], _date_or_none(row["effective_date"])) else 1,
            "abstract" if row["origin"] == "faa" else "title",
            row["rowid"],
        )
        for row in rows
    ]
    connection.executemany(
        "UPDATE directives SET base_number = ?, revision = ?, in_force = ?, "
        "subject_kind = ? WHERE rowid = ?",
        updates,
    )
    connection.commit()


def _migrate(connection: sqlite3.Connection) -> None:
    """Bring an older mirror up to the current schema.

    The mirror is derived data, but rebuilding costs a sync over the network, so
    rows are carried over and the new columns are filled from what the old row
    already knew: the revision suffix and the presence of an effective date.
    """
    tables = _tables(connection)
    if "directives" not in tables:
        return
    current = 1
    if "meta" in tables:
        row = connection.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
        current = int(row["value"]) if row else 1
    if current >= SCHEMA_VERSION:
        return

    columns = _columns_of(connection, "directives")
    additions = {
        "origin": "TEXT NOT NULL DEFAULT 'easa'",
        "base_number": "TEXT NOT NULL DEFAULT ''",
        "revision": "INTEGER NOT NULL DEFAULT 0",
        "summary": "TEXT NOT NULL DEFAULT ''",
        "subject_kind": "TEXT NOT NULL DEFAULT 'title'",
        "in_force": "INTEGER NOT NULL DEFAULT 1",
    }
    for name, definition in additions.items():
        if name not in columns:
            connection.execute(f"ALTER TABLE directives ADD COLUMN {name} {definition}")
    _backfill(connection)
    connection.execute(
        "INSERT OR REPLACE INTO meta (key, value) VALUES ('schema_version', ?)",
        (str(SCHEMA_VERSION),),
    )
    connection.commit()


class Store:
    """Thin wrapper around a SQLite file."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_db_path()
        self._connection: sqlite3.Connection | None = None

    def connect(self) -> sqlite3.Connection:
        """Reuse one connection: ``:memory:`` is discarded when it closes."""
        if self._connection is not None:
            return self._connection
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        _migrate(connection)
        connection.executescript(SCHEMA)
        self._ensure_fts(connection)
        self._connection = connection
        return connection

    def _ensure_fts(self, connection: sqlite3.Connection) -> None:
        """Build the search index for a mirror that was migrated, not synced.

        ``sync`` rewrites the index every time; a database carried over from an
        older schema has rows but no index, and rebuilding it is cheaper than a
        network sync.
        """
        indexed = connection.execute("SELECT COUNT(*) AS n FROM directives_fts").fetchone()
        if indexed and int(indexed["n"]):
            return
        total = connection.execute("SELECT COUNT(*) AS n FROM directives").fetchone()
        if total and int(total["n"]):
            self._rebuild_fts(connection)
            connection.commit()

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def __enter__(self) -> Store:
        self.connect()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def origin_count(self, origin: str) -> int:
        """Rows currently mirrored for one source."""
        with self.connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS n FROM directives WHERE origin = ?", (origin,)
            ).fetchone()
        return int(row["n"]) if row else 0

    def sync(
        self, directives: Sequence[Directive], *, origin: str = "easa", source: str = ""
    ) -> tuple[int, int, int, int]:
        """Replace the mirror rows belonging to ``origin`` with ``directives``.

        Sources are replaced independently, so mirroring FAA never deletes EASA
        rows and vice versa. Returns ``(inserted, updated, removed, total)``.
        """
        incoming = {d.class_number: d for d in directives}
        with self.connect() as connection:
            present = {
                row["class_number"]: tuple(row)
                for row in connection.execute(f"{_SELECT} WHERE origin = ?", (origin,))
            }
            rows = []
            for directive in incoming.values():
                row = list(directive.as_row())
                row[_ORIGIN] = origin
                rows.append(tuple(row))
            connection.executemany(
                f"INSERT OR REPLACE INTO directives ({', '.join(_COLUMNS)}) "
                f"VALUES ({', '.join('?' for _ in _COLUMNS)})",
                rows,
            )
            stale = present.keys() - incoming.keys()
            if stale:
                connection.executemany(
                    "DELETE FROM directives WHERE class_number = ? AND origin = ?",
                    [(number, origin) for number in stale],
                )
            inserted = len(incoming.keys() - present.keys())
            stored = {str(row[0]): row for row in rows}
            updated = sum(
                1 for number, row in stored.items() if number in present and present[number] != row
            )
            now = datetime.now(UTC).isoformat(timespec="seconds")
            connection.executemany(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                [
                    (f"synced_at:{origin}", now),
                    (f"source:{origin}", source),
                    (f"total:{origin}", str(len(incoming))),
                    (f"delta:{origin}", f"{inserted} new, {updated} changed, {len(stale)} gone"),
                    ("synced_at", now),
                    ("source", source),
                    ("total", str(len(incoming))),
                ],
            )
            self._rebuild_fts(connection)
        return inserted, updated, len(stale), len(incoming)

    def _rebuild_fts(self, connection: sqlite3.Connection) -> None:
        """Rewrite the search index from the rows, once per sync.

        Written from the whole table rather than the incoming source because a
        key can be held by either source; a per-source update would leave the
        index pointing at a row that no longer exists. The stored key is the
        canonical one, so a hit resolves to the merged row.
        """
        rows = connection.execute(
            "SELECT class_number, subject, summary, holder, models FROM directives"
        ).fetchall()
        connection.execute("DELETE FROM directives_fts")
        connection.executemany(
            "INSERT INTO directives_fts (key, class_number, subject, summary, holder, models) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    canonical_key(row["class_number"]),
                    row["class_number"],
                    row["subject"],
                    row["summary"],
                    row["holder"],
                    row["models"].replace("\x1f", " "),
                )
                for row in rows
            ],
        )

    @staticmethod
    def _decorate(directives: Iterable[Directive]) -> list[Directive]:
        """Merge duplicates across sources and mark superseded revisions."""
        merged: dict[str, Directive] = {}
        for directive in directives:
            current = merged.get(directive.key)
            if current is None:
                merged[directive.key] = directive
                continue
            # EASA's own listing carries a clean subject and an effective date;
            # the Federal Register row adds the abstract and its own link.
            winner, other = (
                (directive, current) if directive.origin == "easa" else (current, directive)
            )
            merged[directive.key] = replace(
                winner,
                summary=winner.summary or other.summary,
                documents=tuple(dict.fromkeys((*winner.documents, *other.documents))),
            )

        newest: dict[str, Directive] = {}
        for directive in merged.values():
            best = newest.get(directive.base_number)
            if best is None or directive.revision > best.revision:
                newest[directive.base_number] = directive
        return [
            directive
            if newest[directive.base_number] is directive
            else replace(directive, superseded_by=newest[directive.base_number].class_number)
            for directive in merged.values()
        ]

    def all_directives(self) -> list[Directive]:
        """Every directive, deduplicated across sources."""
        with self.connect() as connection:
            rows = connection.execute(_SELECT).fetchall()
        return self._decorate(Directive.from_row(tuple(row)) for row in rows)

    def get(self, class_number: str) -> Directive | None:
        with self.connect() as connection:
            row = connection.execute(
                f"{_SELECT} WHERE class_number = ? ORDER BY origin LIMIT 1",
                (class_number,),
            ).fetchone()
        return Directive.from_row(tuple(row)) if row else None

    def resolve(self, class_number: str) -> tuple[Directive | None, bool]:
        """Look up a number, falling back to the newest revision of its base.

        The archive ships only the current revision, so ``2019-0123`` is often
        absent while ``2019-0123R2`` is present.
        """
        exact = self.get(class_number)
        if exact is not None:
            return exact, False
        with self.connect() as connection:
            row = connection.execute(
                f"{_SELECT} WHERE base_number = ? ORDER BY revision DESC, issue_date DESC LIMIT 1",
                (class_number.strip(),),
            ).fetchone()
        if row is None:
            return None, False
        return Directive.from_row(tuple(row)), True

    def full_text_ids(self, text: str) -> set[str]:
        """Keys whose indexed text matches every word in ``text``."""
        words = [word for word in text.split() if word]
        if not words:
            return set()
        with self.connect() as connection:
            row = connection.execute("SELECT COUNT(*) AS n FROM directives_fts").fetchone()
            if not row or not int(row["n"]):
                return self._like_ids(connection, words)
            query = " AND ".join('"' + word.replace('"', '""') + '"*' for word in words)
            try:
                found = connection.execute(
                    "SELECT key FROM directives_fts WHERE directives_fts MATCH ? ORDER BY rank",
                    (query,),
                ).fetchall()
            except sqlite3.OperationalError:
                return self._like_ids(connection, words)
        return {row["key"] for row in found}

    @staticmethod
    def _like_ids(connection: sqlite3.Connection, words: Sequence[str]) -> set[str]:
        """Fallback for a mirror synced before the search index existed."""
        clause = " AND ".join(
            "(lower(subject || ' ' || summary || ' ' || holder || ' ' || models) LIKE ?)"
            for _ in words
        )
        params = [f"%{word.lower()}%" for word in words]
        rows = connection.execute(
            f"SELECT class_number FROM directives WHERE {clause}", params
        ).fetchall()
        return {canonical_key(row["class_number"]) for row in rows}

    def siblings(self, base_number: str) -> list[Directive]:
        """Every revision of one publication present in the mirror."""
        with self.connect() as connection:
            rows = connection.execute(
                f"{_SELECT} WHERE base_number = ? ORDER BY revision", (base_number,)
            ).fetchall()
        return self._decorate(Directive.from_row(tuple(row)) for row in rows)

    def meta(self) -> dict[str, str]:
        with self.connect() as connection:
            rows = connection.execute("SELECT key, value FROM meta").fetchall()
        return {row["key"]: row["value"] for row in rows}

    def class_counts(self) -> dict[str, int]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT ad_class, COUNT(*) AS n FROM directives GROUP BY ad_class ORDER BY n DESC"
            ).fetchall()
        return {row["ad_class"]: row["n"] for row in rows}

    def origin_counts(self) -> dict[str, int]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT origin, COUNT(*) AS n FROM directives GROUP BY origin ORDER BY n DESC"
            ).fetchall()
        return {row["origin"]: row["n"] for row in rows}
