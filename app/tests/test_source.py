"""B-007：验证 source 公共主体表约束。"""

import sqlite3

import pytest

from icon_library import db, schema


def _insert(conn, *, source_id="S_aaaaaaaa", name="test", source_type="git",
            provider_type="github", enabled=1, builtin=0, config="{}"):
    conn.execute(
        "INSERT INTO source (source_id, name, source_type, provider_type,"
        " enabled, builtin, config) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (source_id, name, source_type, provider_type, enabled, builtin, config),
    )


@pytest.fixture
def source_conn(app_paths):
    schema.initialize(app_paths)
    conn = db.connect(app_paths)
    try:
        yield conn
    finally:
        conn.close()


def test_valid_git_source(source_conn):
    _insert(source_conn)
    source_conn.commit()
    row = source_conn.execute("SELECT * FROM source").fetchone()
    assert row["source_type"] == "git"
    assert row["enabled"] == 1
    assert row["builtin"] == 0
    assert row["config"] == "{}"


def test_valid_api_source(source_conn):
    _insert(source_conn, source_id="S_bbbbbbbb", source_type="api", provider_type="iconify")
    source_conn.commit()
    assert source_conn.execute("SELECT count(*) FROM source").fetchone()[0] == 1


def test_duplicate_source_id_rejected(source_conn):
    _insert(source_conn)
    source_conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, name="other")


def test_invalid_source_id_rejected(source_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, source_id="invalid")


def test_invalid_source_type_rejected(source_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, source_type="file")


def test_empty_name_rejected(source_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, name="")


def test_empty_provider_type_rejected(source_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, provider_type="")


def test_enabled_non_01_rejected(source_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, enabled=2)


def test_builtin_non_01_rejected(source_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, builtin=2)


def test_config_default_empty_object(source_conn):
    source_conn.execute(
        "INSERT INTO source (source_id, name, source_type, provider_type,"
        " enabled, builtin) VALUES (?, ?, ?, ?, ?, ?)",
        ("S_cccccccc", "default", "git", "github", 1, 0),
    )
    source_conn.commit()
    row = source_conn.execute(
        "SELECT config FROM source WHERE source_id = 'S_cccccccc'"
    ).fetchone()
    assert row["config"] == "{}"


def test_config_is_opaque_text_at_schema_level(source_conn):
    _insert(source_conn, config='{"repo": "https://example.com/a.git"}')
    _insert(source_conn, source_id="S_dddddddd", config="not-json-at-all")
    source_conn.commit()
    values = {row["config"] for row in source_conn.execute("SELECT config FROM source")}
    assert values == {'{"repo": "https://example.com/a.git"}', "not-json-at-all"}
