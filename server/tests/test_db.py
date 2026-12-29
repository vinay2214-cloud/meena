import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.infra.db import MIGRATIONS, MigrationError, migrate
from app.infra.settings import Settings
from app.main import create_app

TABLES = {
    "callers", "calls", "turns", "events", "facts_checked", "promises",
    "traits", "feedback", "flags", "usage", "schema_migrations",
}  # fmt: skip


def _query(db: Path, sql: str) -> list[tuple[object, ...]]:
    with sqlite3.connect(db) as conn:
        return conn.execute(sql).fetchall()


def test_fresh_database_gets_every_table_and_index(tmp_path: Path) -> None:
    db = tmp_path / "meena.db"
    assert migrate(str(db)) == ["0001_initial"]
    names = _query(db, "SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")
    assert {n for t, n in names if t == "table"} == TABLES
    assert {n for t, n in names if t == "index"} == {"idx_turns_call", "idx_events_call"}
    assert _query(db, "PRAGMA journal_mode") == [("wal",)]


def test_running_again_changes_nothing(tmp_path: Path) -> None:
    db = str(tmp_path / "meena.db")
    migrate(db)
    assert migrate(db) == []
    assert len(_query(Path(db), "SELECT * FROM schema_migrations")) == 1


def test_trust_is_stored_as_real(tmp_path: Path) -> None:
    db = tmp_path / "meena.db"
    migrate(str(db))
    columns = {row[1]: row[2] for row in _query(db, "PRAGMA table_info(calls)")}
    assert columns["trust_start"] == columns["trust_end"] == "REAL"
    with sqlite3.connect(db) as conn:
        conn.execute("INSERT INTO callers VALUES ('k', '2026-12-25', NULL)")
        conn.execute(
            "INSERT INTO calls (id, caller_id, scenario_id, lang, channel, call_number,"
            " started_at, trust_start, trust_end) VALUES"
            " ('c', 'k', 'S1', 'en-IN', 'browser', 1, '2026-12-25', 30, 32.5)"
        )
        assert conn.execute("SELECT trust_start, trust_end FROM calls").fetchone() == (30.0, 32.5)


def test_failed_migration_rolls_back_and_raises(tmp_path: Path) -> None:
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "0001_ok.sql").write_text("CREATE TABLE a (x INTEGER);\n")
    (migrations / "0002_bad.sql").write_text("CREATE TABLE b (x INTEGER);\nNOT SQL;\n")
    (migrations / "._0003_mac.sql").write_text("garbage")  # macOS metadata file: ignored
    db = tmp_path / "meena.db"
    with pytest.raises(MigrationError, match="0002_bad"):
        migrate(str(db), migrations)
    tables = {n for (n,) in _query(db, "SELECT name FROM sqlite_master WHERE type='table'")}
    assert "a" in tables and "b" not in tables  # 0002 left nothing behind
    assert _query(db, "SELECT version FROM schema_migrations") == [("0001_ok",)]


def test_migration_files_are_numbered() -> None:
    files = sorted(p.name for p in MIGRATIONS.glob("*.sql") if not p.name.startswith("._"))
    assert files and all(name[:4].isdigit() and name[4] == "_" for name in files)


def test_app_startup_migrates(settings: Settings, tmp_path: Path) -> None:
    db = tmp_path / "app.db"
    with TestClient(create_app(settings.model_copy(update={"database_path": str(db)}))):
        pass
    assert _query(db, "SELECT version FROM schema_migrations") == [("0001_initial",)]


def test_failed_migration_stops_startup(settings: Settings, tmp_path: Path) -> None:
    unwritable = tmp_path / "missing-dir" / "app.db"
    app = create_app(settings.model_copy(update={"database_path": str(unwritable)}))
    with pytest.raises(sqlite3.OperationalError), TestClient(app):
        pass
