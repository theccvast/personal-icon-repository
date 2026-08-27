"""B-003：验证 icon 七字段表约束。"""

import sqlite3

import pytest

from icon_library import db, schema


def _insert(conn, icon_id, filename, content_hash, *, source_url=None,
            status="active", file_status="available", trashed_at=None):
    conn.execute(
        "INSERT INTO icon (icon_id, filename, content_hash, source_url,"
        " status, file_status, trashed_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (icon_id, filename, content_hash, source_url, status, file_status, trashed_at),
    )


@pytest.fixture
def icon_conn(app_paths):
    schema.initialize(app_paths)
    conn = db.connect(app_paths)
    try:
        yield conn
    finally:
        conn.close()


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
    _insert(icon_conn, "I_aaaaaaaa", "a.png", "a" * 64, status="trashed", trashed_at=123)
    icon_conn.commit()


def test_invalid_content_hash_rejected(icon_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(icon_conn, "I_aaaaaaaa", "a.png", "NotAHash" * 8)


def test_invalid_file_status_rejected(icon_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(icon_conn, "I_aaaaaaaa", "a.png", "a" * 64, file_status="corrupt")
