"""B-002：验证 2.0 Fresh Schema 初始化与旧库拒绝。"""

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
        assert {"icon", "local_publish_journal", "pending_issue", "notification", "source", "settings"} <= tables
        assert not tables & {"library", "icon_location", "sync_record", "sync_publish_journal"}
        assert conn.execute("PRAGMA user_version").fetchone()[0] == schema.SCHEMA_VERSION
    finally:
        conn.close()


def test_initialize_idempotent(app_paths):
    assert schema.initialize(app_paths) is True
    assert schema.initialize(app_paths) is False


def test_initialize_rejects_old_architecture_db(tmp_path, caplog):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    paths.config_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(paths.database)
    conn.execute("PRAGMA user_version = 10")
    conn.close()
    with caplog.at_level(logging.WARNING, logger="icon_library.schema"):
        with pytest.raises(schema.SchemaError):
            schema.initialize(paths)
    assert "删除开发期数据库" in caplog.text


def test_v2_to_v3_migration_preserves_source_and_allows_resolver(tmp_path):
    """V2 -> V3：重建 source 表保留数据，并放开 source_type 支持 resolver。"""
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    paths.config_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(paths.database)
    conn.executescript(
        """
        CREATE TABLE source (
            source_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            source_type TEXT NOT NULL CHECK (source_type IN ('git', 'api')),
            provider_type TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            builtin INTEGER NOT NULL DEFAULT 0,
            config TEXT NOT NULL DEFAULT '{}'
        );
        INSERT INTO source (source_id, name, source_type, provider_type)
            VALUES ('S_00000000', 'old-git', 'git', 'github');
        PRAGMA user_version = 2;
        """
    )
    conn.close()
    assert schema.initialize(paths) is False
    conn = db.connect(paths)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 3
        row = conn.execute("SELECT * FROM source WHERE source_id = 'S_00000000'").fetchone()
        assert row["source_type"] == "git"
        conn.execute(
            "INSERT INTO source (source_id, name, source_type, provider_type)"
            " VALUES ('S_11111111', 'resolver', 'resolver', 'url_icon_resolver')"
        )
        conn.commit()
        assert conn.execute(
            "SELECT source_type FROM source WHERE source_id = 'S_11111111'"
        ).fetchone()[0] == "resolver"
    finally:
        conn.close()


def test_initialize_rejects_nonempty_unversioned_db(tmp_path, caplog):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    paths.config_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(paths.database)
    conn.execute("CREATE TABLE whatever (id INTEGER)")
    conn.close()
    with caplog.at_level(logging.WARNING, logger="icon_library.schema"):
        with pytest.raises(schema.SchemaError):
            schema.initialize(paths)
    assert "删除开发期数据库" in caplog.text
