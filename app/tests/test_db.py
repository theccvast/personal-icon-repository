"""A-003 Characterization Test：db.py 数据库连接/健康检查。"""

import sqlite3

from icon_library import db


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
