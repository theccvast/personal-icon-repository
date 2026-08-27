"""B-006：验证 notification 表约束。"""

import sqlite3

import pytest

from icon_library import db, schema


def _insert(conn, *, id=None, category="sync", event_type="ok", result_code=None,
            context="{}", technical_detail=None, is_read=0, created_at=1000):
    cols = ["category", "event_type", "result_code", "context",
            "technical_detail", "is_read", "created_at"]
    values = [category, event_type, result_code, context,
              technical_detail, is_read, created_at]
    if id is not None:
        cols = ["id"] + cols
        values = [id] + values
    placeholders = ", ".join("?" for _ in cols)
    conn.execute(
        f"INSERT INTO notification ({', '.join(cols)}) VALUES ({placeholders})",
        values,
    )


@pytest.fixture
def notification_conn(app_paths):
    schema.initialize(app_paths)
    conn = db.connect(app_paths)
    try:
        yield conn
    finally:
        conn.close()


def test_valid_insert_with_auto_id(notification_conn):
    _insert(notification_conn)
    _insert(notification_conn)
    notification_conn.commit()
    ids = [row["id"] for row in notification_conn.execute(
        "SELECT id FROM notification ORDER BY id"
    )]
    assert ids == [1, 2]


def test_explicit_id_allowed(notification_conn):
    _insert(notification_conn, id=42)
    notification_conn.commit()
    row = notification_conn.execute(
        "SELECT id FROM notification WHERE id = 42"
    ).fetchone()
    assert row["id"] == 42


def test_context_not_null_rejected(notification_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(notification_conn, context=None)


def test_is_read_non_01_rejected(notification_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(notification_conn, is_read=2)


def test_is_read_default_zero(notification_conn):
    _insert(notification_conn)
    notification_conn.commit()
    row = notification_conn.execute("SELECT is_read FROM notification").fetchone()
    assert row["is_read"] == 0


def test_technical_detail_nullable(notification_conn):
    _insert(notification_conn, technical_detail=None)
    _insert(notification_conn, technical_detail="trace: timeout")
    notification_conn.commit()
    assert notification_conn.execute("SELECT count(*) FROM notification").fetchone()[0] == 2


def test_empty_category_rejected(notification_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(notification_conn, category="")


def test_empty_event_type_rejected(notification_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(notification_conn, event_type="")


def test_cross_field_combination_not_checked_by_table(notification_conn):
    _insert(notification_conn, category="sync", event_type="failed", result_code=None)
    _insert(notification_conn, category="repair", event_type="ok", result_code="200")
    _insert(notification_conn, category="publish", event_type="pending", result_code="202")
    notification_conn.commit()
    assert notification_conn.execute("SELECT count(*) FROM notification").fetchone()[0] == 3
