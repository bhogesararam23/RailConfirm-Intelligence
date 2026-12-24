"""SQLite file behind the outcome journal.

Kept apart from the prediction history: that store promises to hold a report exactly as it
was shown and nothing later, while a journal entry exists to be added to. Different
promises, different files, different switches.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from railconfirm.domain.validation import ensure_aware
from railconfirm.journal.models import ContributionState, JournalEntry
from railconfirm.storage.predictions import PredictionStorageError

SCHEMA_VERSION = 1

_CREATE_ENTRIES = """
CREATE TABLE IF NOT EXISTS journal_entries (
    entry_id       TEXT PRIMARY KEY,
    enrolled_at    TEXT NOT NULL,
    expires_at     TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    payload_json   TEXT NOT NULL
)
"""
# Counts only. A booking that left the journal before it was collected must still be
# visible as a gap in the sample, without anything about the booking being kept.
_CREATE_COUNTERS = """
CREATE TABLE IF NOT EXISTS journal_counters (
    name  TEXT PRIMARY KEY,
    value INTEGER NOT NULL
)
"""


def _instant(value: datetime) -> str:
    """Fixed-shape UTC text, so text order in SQLite is chronological order."""
    ensure_aware(value, "journal instant")
    return value.astimezone(UTC).isoformat(timespec="seconds")


class JournalStore:
    """One SQLite file of journal entries, opened for the life of the application."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Re-entrant: a read inside `transaction()` runs on the thread that holds it.
        self.lock = threading.RLock()
        # isolation_level=None leaves BEGIN and COMMIT to `transaction()`.
        self._connection = sqlite3.connect(
            str(self.path), check_same_thread=False, isolation_level=None
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA journal_mode = WAL")
        self._connection.execute("PRAGMA busy_timeout = 5000")
        self._connection.execute("PRAGMA secure_delete = ON")
        self._connection.execute(_CREATE_ENTRIES)
        self._connection.execute(_CREATE_COUNTERS)

    def close(self) -> None:
        with self.lock:
            self._connection.close()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Hold the write lock from the first read to the last write.

        IMMEDIATE takes SQLite's own write lock too, so a second process on the same file
        waits instead of overwriting what this one read.
        """
        with self.lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise
            self._connection.execute("COMMIT")

    def put(self, entry: JournalEntry) -> None:
        with self.lock:
            self._connection.execute(
                "INSERT INTO journal_entries "
                "(entry_id, enrolled_at, expires_at, schema_version, payload_json) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(entry_id) DO UPDATE SET "
                "payload_json = excluded.payload_json",
                (
                    entry.entry_id,
                    _instant(entry.enrolled_at),
                    _instant(entry.expires_at),
                    SCHEMA_VERSION,
                    entry.model_dump_json(),
                ),
            )

    def get(self, entry_id: str, *, now: datetime) -> JournalEntry | None:
        """A live entry, or None when it is absent or past retention."""
        with self.lock:
            row = self._connection.execute(
                "SELECT * FROM journal_entries WHERE entry_id = ? AND expires_at > ?",
                (entry_id, _instant(now)),
            ).fetchone()
        return None if row is None else self._hydrate(row)

    def entries(self, *, now: datetime) -> list[JournalEntry]:
        """Every live entry, newest first."""
        with self.lock:
            rows = self._connection.execute(
                "SELECT * FROM journal_entries WHERE expires_at > ? "
                "ORDER BY enrolled_at DESC, entry_id",
                (_instant(now),),
            ).fetchall()
        return [self._hydrate(row) for row in rows]

    def purge(self, *, now: datetime) -> int:
        """Delete entries past retention; return how many had consented but went uncollected."""
        cutoff = _instant(now)
        with self.lock:
            row = self._connection.execute(
                "SELECT COUNT(*) AS n FROM journal_entries WHERE expires_at <= ? "
                "AND json_extract(payload_json, '$.contribution.state') = ?",
                (cutoff, ContributionState.CONSENTED.value),
            ).fetchone()
            self._connection.execute(
                "DELETE FROM journal_entries WHERE expires_at <= ?", (cutoff,)
            )
        return int(row["n"])

    def delete(self, entry_id: str) -> None:
        with self.lock:
            self._connection.execute(
                "DELETE FROM journal_entries WHERE entry_id = ?", (entry_id,)
            )

    def increment(self, counter: str, by: int = 1) -> None:
        with self.lock:
            self._connection.execute(
                "INSERT INTO journal_counters (name, value) VALUES (?, ?) "
                "ON CONFLICT(name) DO UPDATE SET value = value + excluded.value",
                (counter, by),
            )

    def counter(self, name: str) -> int:
        with self.lock:
            row = self._connection.execute(
                "SELECT value FROM journal_counters WHERE name = ?", (name,)
            ).fetchone()
        return 0 if row is None else int(row["value"])

    @staticmethod
    def _hydrate(row: sqlite3.Row) -> JournalEntry:
        version = int(row["schema_version"])
        if version != SCHEMA_VERSION:
            raise PredictionStorageError(
                f"Journal entry uses schema v{version}; this build reads v{SCHEMA_VERSION}. "
                "Write a migration instead of guessing."
            )
        try:
            return JournalEntry.model_validate_json(str(row["payload_json"]))
        except ValidationError as exc:
            # The pydantic message quotes stored values, so only the count is repeated.
            raise PredictionStorageError(
                f"A stored journal entry failed validation ({exc.error_count()} problem(s))."
            ) from None
