import sqlite3

import pytest

from icon_library import db, schema
from icon_library.config import build_paths


@pytest.fixture()
def paths(tmp_path):
    return build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")


def set_version(paths, version):
    conn = db.connect(paths)
    try:
        conn.execute(f"PRAGMA user_version = {version}")
        conn.commit()
    finally:
        conn.close()


def make_v1_db(paths):
    """手工构造 v1 数据库，模拟旧版本升级场景。"""
    conn = db.connect(paths)
    conn.execute("BEGIN")
    for statement in schema.V1_STATEMENTS:
        conn.execute(statement)
    conn.execute("PRAGMA user_version = 1")
    conn.commit()
    conn.close()


def test_fresh_initialize_reaches_latest(paths):
    schema.initialize(paths)
    conn = db.connect(paths)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == schema.SCHEMA_VERSION
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert {"duplicate_ignore", "notification"} <= tables
        columns = {row[1] for row in conn.execute("PRAGMA table_info(settings)")}
        assert {"auth_password_hash", "custom_copy_url",
                "hd_icons_preset_auto_sync",
                "notification_retention_limit",
                "sync_proxy_url"} <= columns
        library_columns = {row[1] for row in conn.execute("PRAGMA table_info(library)")}
        assert "sync_dirs" in library_columns
        assert "last_synced_dirs" in library_columns
        assert "sync_status" in library_columns
        sync_record_columns = {row[1] for row in conn.execute("PRAGMA table_info(sync_record)")}
        assert "error_detail" in sync_record_columns
        notification_columns = {row[1] for row in conn.execute("PRAGMA table_info(notification)")}
        assert {"detail", "library_name"} <= notification_columns
        settings = dict(conn.execute("SELECT * FROM settings WHERE id=1").fetchone())
        assert settings["notification_retention_limit"] == 100
        upload = dict(conn.execute(
            "SELECT * FROM library WHERE library_id='upload'"
        ).fetchone())
        assert upload["sync_status"] == "pending"
    finally:
        conn.close()


def test_migrate_v1_to_latest(paths):
    make_v1_db(paths)
    schema.initialize(paths)
    conn = db.connect(paths)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == schema.SCHEMA_VERSION
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert {"duplicate_ignore", "notification"} <= tables
        columns = {row[1] for row in conn.execute("PRAGMA table_info(settings)")}
        assert {"auth_password_hash", "custom_copy_url",
                "hd_icons_preset_auto_sync",
                "sync_proxy_url"} <= columns
        library_columns = {row[1] for row in conn.execute("PRAGMA table_info(library)")}
        assert "sync_dirs" in library_columns
        assert "last_synced_dirs" in library_columns
        sync_record_columns = {row[1] for row in conn.execute("PRAGMA table_info(sync_record)")}
        assert "error_detail" in sync_record_columns
        notification_columns = {row[1] for row in conn.execute("PRAGMA table_info(notification)")}
        assert "detail" in notification_columns
    finally:
        conn.close()


def test_version_above_supported_fails(paths):
    schema.initialize(paths)
    set_version(paths, 99)
    with pytest.raises(schema.SchemaError):
        schema.initialize(paths)


def test_missing_migration_fails(paths, monkeypatch):
    make_v1_db(paths)
    migrations = dict(schema.MIGRATIONS)
    del migrations[2]
    monkeypatch.setattr(schema, "MIGRATIONS", migrations)
    with pytest.raises(schema.SchemaError):
        schema.initialize(paths)


def test_migration_failure_rolls_back(paths, monkeypatch):
    make_v1_db(paths)
    monkeypatch.setattr(
        schema, "MIGRATIONS",
        {**schema.MIGRATIONS, 2: ("CREATE TABLE broken (",)},
    )
    with pytest.raises(sqlite3.OperationalError):
        schema.initialize(paths)

    conn = db.connect(paths)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
    finally:
        conn.close()

    monkeypatch.undo()
    schema.initialize(paths)
    conn = db.connect(paths)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == schema.SCHEMA_VERSION
    finally:
        conn.close()


def test_nonempty_database_without_version_fails(paths):
    conn = db.connect(paths)
    try:
        conn.execute("CREATE TABLE stray (id INTEGER PRIMARY KEY)")
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(schema.SchemaError):
        schema.initialize(paths)
