"""A-001 / A-002 / A-003：验证 PIR 2.0 正式 Fresh Schema v4。"""

import logging
import sqlite3

import pytest

from icon_library import db, schema
from icon_library.config import build_paths


def test_fresh_schema_creates_2_0_tables(app_paths):
    schema.initialize(app_paths)
    conn = db.connect(app_paths)
    try:
        tables = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert {
            "icon",
            "icon_fts",
            "local_publish_journal",
            "pending_issue",
            "notification",
            "source",
            "settings",
        } <= tables
        assert not tables & {"library", "icon_location", "sync_record", "sync_publish_journal"}
        assert schema.SCHEMA_VERSION == 4
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 4
        source_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(source)")
        }
        assert source_columns == {
            "source_id",
            "name",
            "source_type",
            "provider_type",
            "enabled",
            "builtin",
            "config",
            "identity_key",
            "identity_locator",
        }
        icon_columns = [
            row["name"]
            for row in conn.execute("PRAGMA table_info(icon)")
        ]
        assert icon_columns == [
            "icon_id",
            "filename",
            "content_hash",
            "source_id",
            "source_url",
            "status",
            "file_status",
            "trashed_at",
        ]
        foreign_keys = conn.execute("PRAGMA foreign_key_list(icon)").fetchall()
        assert len(foreign_keys) == 1
        assert foreign_keys[0]["table"] == "source"
        assert foreign_keys[0]["from"] == "source_id"
        assert foreign_keys[0]["to"] == "source_id"
        assert foreign_keys[0]["on_delete"] == "RESTRICT"
        assert foreign_keys[0]["on_update"] == "RESTRICT"
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()


def test_initialize_idempotent(app_paths):
    assert schema.initialize(app_paths) is True
    assert schema.initialize(app_paths) is False


@pytest.mark.parametrize("version", [1, 2, 3])
def test_initialize_rejects_development_schema_without_modifying_data(tmp_path, version, caplog):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    paths.config_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(paths.database)
    conn.executescript(
        f"""
        CREATE TABLE preserved_data (id INTEGER PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO preserved_data (id, value) VALUES (1, 'keep-me');
        PRAGMA user_version = {version};
        """
    )
    conn.close()

    with caplog.at_level(logging.WARNING, logger="icon_library.schema"):
        with pytest.raises(schema.SchemaError, match="开发期 Schema"):
            schema.initialize(paths)

    conn = sqlite3.connect(paths.database)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == version
        assert conn.execute("SELECT value FROM preserved_data WHERE id = 1").fetchone()[0] == "keep-me"
        assert conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'preserved_data'"
        ).fetchone() is not None
    finally:
        conn.close()
    assert "重新初始化" in caplog.text


@pytest.mark.parametrize("version", [5, 10])
def test_initialize_rejects_schema_version_above_current_without_modifying_data(
    tmp_path, version, caplog
):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    paths.config_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(paths.database)
    conn.executescript(
        f"""
        CREATE TABLE preserved_data (id INTEGER PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO preserved_data (id, value) VALUES (1, 'keep-me');
        PRAGMA user_version = {version};
        """
    )
    conn.close()

    with caplog.at_level(logging.WARNING, logger="icon_library.schema"):
        with pytest.raises(schema.SchemaError, match="不兼容的数据库 Schema 版本"):
            schema.initialize(paths)

    conn = sqlite3.connect(paths.database)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == version
        assert conn.execute("SELECT value FROM preserved_data WHERE id = 1").fetchone()[0] == "keep-me"
    finally:
        conn.close()
    assert "重新初始化" not in caplog.text


def test_initialize_rejects_nonempty_unversioned_db_without_modifying_data(tmp_path, caplog):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    paths.config_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(paths.database)
    conn.executescript(
        """
        CREATE TABLE preserved_data (id INTEGER PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO preserved_data (id, value) VALUES (1, 'keep-me');
        """
    )
    conn.close()

    with caplog.at_level(logging.WARNING, logger="icon_library.schema"):
        with pytest.raises(schema.SchemaError, match="非空但未记录 Schema 版本"):
            schema.initialize(paths)

    conn = sqlite3.connect(paths.database)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 0
        assert conn.execute("SELECT value FROM preserved_data WHERE id = 1").fetchone()[0] == "keep-me"
    finally:
        conn.close()
    assert "删除开发期数据库" in caplog.text
