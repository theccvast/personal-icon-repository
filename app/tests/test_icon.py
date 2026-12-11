"""A-003：验证 Icon 八字段、Source 外键与索引约束。"""

import sqlite3

import pytest

from icon_library import db, schema


UPLOAD_SOURCE_ID = "S_00000000"


def _insert_upload_source(conn):
    conn.execute(
        "INSERT INTO source "
        "(source_id, name, source_type, provider_type, enabled, builtin, config, "
        "identity_key, identity_locator) "
        "VALUES (?, 'Upload', 'upload', NULL, NULL, 1, NULL, 'upload', '{\"kind\":\"upload\"}')",
        (UPLOAD_SOURCE_ID,),
    )


def _insert(
    conn,
    icon_id,
    filename,
    content_hash,
    *,
    source_id=UPLOAD_SOURCE_ID,
    source_url=None,
    status="active",
    file_status="available",
    trashed_at=None,
):
    conn.execute(
        "INSERT INTO icon "
        "(icon_id, filename, content_hash, source_id, source_url, status, file_status, trashed_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            icon_id,
            filename,
            content_hash,
            source_id,
            source_url,
            status,
            file_status,
            trashed_at,
        ),
    )


@pytest.fixture
def icon_conn(app_paths):
    schema.initialize(app_paths)
    conn = db.connect(app_paths)
    try:
        _insert_upload_source(conn)
        conn.commit()
        yield conn
    finally:
        conn.close()


def test_icon_has_exact_prd_v06_eight_fields(icon_conn):
    columns = [
        row["name"]
        for row in icon_conn.execute("PRAGMA table_info(icon)")
    ]
    assert columns == [
        "icon_id",
        "filename",
        "content_hash",
        "source_id",
        "source_url",
        "status",
        "file_status",
        "trashed_at",
    ]


def test_source_id_is_required(icon_conn):
    with pytest.raises(sqlite3.IntegrityError, match="NOT NULL"):
        icon_conn.execute(
            "INSERT INTO icon "
            "(icon_id, filename, content_hash, source_url, status, file_status, trashed_at) "
            "VALUES ('I_aaaaaaaa', 'a.png', ?, NULL, 'active', 'available', NULL)",
            ("a" * 64,),
        )


def test_upload_source_id_reference_allowed(icon_conn):
    _insert(icon_conn, "I_aaaaaaaa", "a.png", "a" * 64)
    icon_conn.commit()
    row = icon_conn.execute(
        "SELECT source_id FROM icon WHERE icon_id = 'I_aaaaaaaa'"
    ).fetchone()
    assert row["source_id"] == UPLOAD_SOURCE_ID


def test_unknown_source_id_insert_rejected(icon_conn):
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        _insert(
            icon_conn,
            "I_aaaaaaaa",
            "a.png",
            "a" * 64,
            source_id="S_deadbeef",
        )


def test_unknown_source_id_update_rejected(icon_conn):
    _insert(icon_conn, "I_aaaaaaaa", "a.png", "a" * 64)
    icon_conn.commit()
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        icon_conn.execute(
            "UPDATE icon SET source_id = 'S_deadbeef' WHERE icon_id = 'I_aaaaaaaa'"
        )


def test_referenced_source_delete_rejected(icon_conn):
    _insert(icon_conn, "I_aaaaaaaa", "a.png", "a" * 64)
    icon_conn.commit()
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        icon_conn.execute(
            "DELETE FROM source WHERE source_id = ?",
            (UPLOAD_SOURCE_ID,),
        )


def test_source_id_index_exists(icon_conn):
    indexes = {
        row["name"]
        for row in icon_conn.execute("PRAGMA index_list(icon)")
    }
    assert "idx_icon_source_id" in indexes


def test_same_filename_rejected(icon_conn):
    _insert(icon_conn, "I_aaaaaaaa", "a.png", "a" * 64)
    icon_conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        _insert(icon_conn, "I_bbbbbbbb", "a.png", "b" * 64)


def test_same_hash_allowed(icon_conn):
    _insert(icon_conn, "I_aaaaaaaa", "a.png", "a" * 64)
    _insert(icon_conn, "I_bbbbbbbb", "b.png", "a" * 64)
    icon_conn.commit()
    assert icon_conn.execute("SELECT count(*) FROM icon").fetchone()[0] == 2


def test_invalid_status_rejected(icon_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(icon_conn, "I_aaaaaaaa", "a.png", "a" * 64, status="deleted")


def test_active_with_trashed_at_rejected(icon_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(icon_conn, "I_aaaaaaaa", "a.png", "a" * 64, trashed_at=123)


def test_trashed_without_trashed_at_rejected(icon_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(icon_conn, "I_aaaaaaaa", "a.png", "a" * 64, status="trashed")


def test_trashed_with_trashed_at_allowed(icon_conn):
    _insert(
        icon_conn,
        "I_aaaaaaaa",
        "a.png",
        "a" * 64,
        status="trashed",
        trashed_at=123,
    )
    icon_conn.commit()


def test_invalid_content_hash_rejected(icon_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(icon_conn, "I_aaaaaaaa", "a.png", "NotAHash" * 8)


def test_invalid_file_status_rejected(icon_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(icon_conn, "I_aaaaaaaa", "a.png", "a" * 64, file_status="corrupt")
