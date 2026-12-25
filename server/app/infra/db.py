"""SQLite schema migrations, applied once at startup before the app serves requests.

Files in migrations/ named NNNN_name.sql run in order, each in one transaction, and are
recorded in schema_migrations, so running again changes nothing. A failing file is rolled
back and stops startup.
"""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

MIGRATIONS = Path(__file__).parent / "migrations"


class MigrationError(RuntimeError):
    pass


def _statements(script: str) -> list[str]:
    statements, pending = [], ""
    for line in script.splitlines(keepends=True):
        pending += line
        if sqlite3.complete_statement(pending):
            statements.append(pending.strip())
            pending = ""
    if pending.strip() and not all(
        part.strip().startswith("--") or not part.strip() for part in pending.splitlines()
    ):
        raise MigrationError("unterminated SQL statement")
    return statements


def migrate(path: str, migrations: Path = MIGRATIONS) -> list[str]:
    """Apply pending migrations to the database at path; returns the versions applied."""
    # isolation_level=None: transactions are opened explicitly below.
    conn = sqlite3.connect(path, isolation_level=None)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations"
            " (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        done = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
        applied = []
        # The digit prefix also skips macOS "._" files.
        for file in sorted(migrations.glob("[0-9][0-9][0-9][0-9]_*.sql")):
            if file.stem in done:
                continue
            conn.execute("BEGIN")
            try:
                for statement in _statements(file.read_text()):
                    conn.execute(statement)
                conn.execute(
                    "INSERT INTO schema_migrations VALUES (?, ?)",
                    (file.stem, datetime.now(UTC).isoformat()),
                )
                conn.execute("COMMIT")
            except sqlite3.Error as exc:
                conn.execute("ROLLBACK")
                raise MigrationError(f"migration {file.stem} failed") from exc
            applied.append(file.stem)
        return applied
    finally:
        conn.close()
