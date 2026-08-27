"""A-003 Characterization Test：db.py 数据库连接/健康检查。"""

import sqlite3

import pytest

from icon_library import db, schema


def test_connect_configures_connection(app_paths):
    conn = db.connect(app_paths)
    try:
        assert app_paths.config_dir.is_dir()
        assert app_paths.database.is_file()
        assert conn.row_factory is sqlite3.Row
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
        assert conn.execute("PRAGMA wal_autocheckpoint").fetchone()[0] == 1000
    finally:
        conn.close()


def test_check_returns_none(app_paths):
    assert db.check(app_paths) is None
    assert app_paths.database.is_file()


def test_check_idempotent(app_paths):
    db.check(app_paths)
    db.check(app_paths)


def test_database_unavailable_error_is_runtime_error():
    assert issubclass(db.DatabaseUnavailableError, RuntimeError)


def test_wal_mode_enabled_after_schema_init(app_paths):
    schema.initialize(app_paths)
    conn = db.connect(app_paths)
    try:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    finally:
        conn.close()


def test_foreign_keys_actually_enforced(app_paths):
    conn = db.connect(app_paths)
    try:
        conn.execute("CREATE TABLE parent (id INTEGER PRIMARY KEY)")
        conn.execute(
            "CREATE TABLE child (id INTEGER PRIMARY KEY,"
            " parent_id INTEGER NOT NULL REFERENCES parent(id))"
        )
        conn.execute("INSERT INTO parent (id) VALUES (1)")
        conn.execute("INSERT INTO child (id, parent_id) VALUES (1, 1)")
        conn.commit()
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO child (id, parent_id) VALUES (2, 999)")
        conn.rollback()
    finally:
        conn.close()
