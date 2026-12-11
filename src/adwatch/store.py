"""SQLite mirror of published directives.

One row per publication, replaced wholesale on every sync so the local mirror
never drifts from the source archive.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from .models import Directive

SCHEMA_VERSION = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS directives (
    class_number   TEXT NOT NULL,
    ad_class       TEXT NOT NULL,
    issue_date     TEXT NOT NULL DEFAULT '',
    effective_date TEXT NOT NULL DEFAULT '',
    subject        TEXT NOT NULL,
    holder         TEXT NOT NULL,
    models         TEXT NOT NULL DEFAULT '',
    documents      TEXT NOT NULL DEFAULT '',
    origin         TEXT NOT NULL DEFAULT 'easa',
    PRIMARY KEY (class_number, origin)
);
CREATE INDEX IF NOT EXISTS directives_holder ON directives(holder);
CREATE INDEX IF NOT EXISTS directives_issue ON directives(issue_date);
CREATE INDEX IF NOT EXISTS directives_origin ON directives(origin);
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
INSERT OR IGNORE INTO meta (key, value) VALUES ('schema_version', '2');
"""

_COLUMNS = (
    "class_number",
    "ad_class",
    "issue_date",
    "effective_date",
    "subject",
    "holder",
    "models",
    "documents",
)


def default_db_path() -> Path:
    """``$ADWATCH_DB``, else ``$XDG_DATA_HOME/adwatch/adwatch.db``."""
    override = os.environ.get("ADWATCH_DB")
    if override:
        return Path(override).expanduser()
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "adwatch" / "adwatch.db"


def _migrate(connection: sqlite3.Connection) -> None:
    """Rebuild a mirror made before origin was part of the primary key.

    With a single-column key, mirroring the same number from two sources let one
    overwrite the other and carry the wrong origin. Runs before the schema is
    applied: ``SCHEMA`` indexes ``origin``, which a pre-0.2 table does not have.
    """
    tables = {
        row["name"]
        for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    if "directives" not in tables:
        return
    current = 1
    if "meta" in tables:
        row = connection.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
        current = int(row["value"]) if row else 1
    if current >= SCHEMA_VERSION:
        return
    columns = {entry["name"] for entry in connection.execute("PRAGMA table_info(directives)")}
    if "origin" not in columns:
        connection.execute("ALTER TABLE directives ADD COLUMN origin TEXT NOT NULL DEFAULT 'easa'")
    connection.execute(
        """
        CREATE TABLE directives_rebuild (
            class_number   TEXT NOT NULL,
            ad_class       TEXT NOT NULL,
            issue_date     TEXT NOT NULL DEFAULT '',
            effective_date TEXT NOT NULL DEFAULT '',
            subject        TEXT NOT NULL,
            holder         TEXT NOT NULL,
            models         TEXT NOT NULL DEFAULT '',
            documents      TEXT NOT NULL DEFAULT '',
            origin         TEXT NOT NULL DEFAULT 'easa',
            PRIMARY KEY (class_number, origin)
        )
        """
    )
    connection.execute(
        "INSERT OR IGNORE INTO directives_rebuild "
        "SELECT class_number, ad_class, issue_date, effective_date, subject, holder, "
        "models, documents, origin FROM directives"
    )
    connection.execute("DROP TABLE directives")
    connection.execute("ALTER TABLE directives_rebuild RENAME TO directives")
    connection.execute("CREATE INDEX IF NOT EXISTS directives_holder ON directives(holder)")
    connection.execute("CREATE INDEX IF NOT EXISTS directives_issue ON directives(issue_date)")
    connection.execute("CREATE INDEX IF NOT EXISTS directives_origin ON directives(origin)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
    )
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
        self._connection = connection
        return connection

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def __enter__(self) -> Store:
        self.connect()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def sync(
        self, directives: Sequence[Directive], *, origin: str = "easa", source: str = ""
    ) -> tuple[int, int, int]:
        """Replace the mirror rows belonging to ``origin`` with ``directives``.

        Sources are replaced independently, so mirroring FAA never deletes EASA
        rows and vice versa. Returns ``(inserted, removed, total)``.
        """
        incoming = {d.class_number: d for d in directives}
        present: set[str] = set()
        with self.connect() as connection:
            present = {
                row["class_number"]
                for row in connection.execute(
                    "SELECT class_number FROM directives WHERE origin = ?", (origin,)
                )
            }
            connection.executemany(
                f"INSERT OR REPLACE INTO directives ({', '.join(_COLUMNS)}, origin) "
                f"VALUES ({', '.join('?' for _ in _COLUMNS)}, ?)",
                [(*d.as_row(), origin) for d in incoming.values()],
            )
            stale = present - incoming.keys()
            if stale:
                connection.executemany(
                    "DELETE FROM directives WHERE class_number = ?",
                    [(number,) for number in stale],
                )
            now = datetime.now(UTC).isoformat(timespec="seconds")
            connection.executemany(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                [
                    (f"synced_at:{origin}", now),
                    (f"source:{origin}", source),
                    (f"total:{origin}", str(len(incoming))),
                    ("synced_at", now),
                    ("source", source),
                    ("total", str(len(incoming))),
                ],
            )
        return len(incoming.keys() - present), len(stale), len(incoming)

    def all_directives(self) -> list[Directive]:
        with self.connect() as connection:
            rows = connection.execute(f"SELECT {', '.join(_COLUMNS)} FROM directives").fetchall()
        return [Directive.from_row(tuple(row)) for row in rows]

    def get(self, class_number: str) -> Directive | None:
        with self.connect() as connection:
            row = connection.execute(
                f"SELECT {', '.join(_COLUMNS)} FROM directives "
                "WHERE class_number = ? ORDER BY origin LIMIT 1",
                (class_number,),
            ).fetchone()
        return Directive.from_row(tuple(row)) if row else None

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
