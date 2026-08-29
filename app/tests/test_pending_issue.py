"""B-005：验证 pending_issue 表约束。"""

import sqlite3

import pytest

from icon_library import db, pending, schema


def _insert(conn, *, kind="icon_missing", issue_key="I_aaaaaaaa", context=None,
            attempt_count=0, last_error=None, created_at=1000, last_attempt_at=None):
    conn.execute(
        "INSERT INTO pending_issue"
        " (kind, issue_key, context, attempt_count, last_error, created_at, last_attempt_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (kind, issue_key, context, attempt_count, last_error, created_at, last_attempt_at),
    )


@pytest.fixture
def pending_conn(app_paths):
    schema.initialize(app_paths)
    conn = db.connect(app_paths)
    try:
        yield conn
    finally:
        conn.close()


def test_three_kinds_allowed(pending_conn):
    _insert(pending_conn, kind="thumbnail_failed", issue_key="1")
    _insert(pending_conn, kind="icon_missing", issue_key="2")
    _insert(pending_conn, kind="unknown_file", issue_key="3")
    pending_conn.commit()
    assert pending_conn.execute("SELECT count(*) FROM pending_issue").fetchone()[0] == 3


def test_unique_kind_issue_key_rejected(pending_conn):
    _insert(pending_conn, kind="icon_missing", issue_key="I_aaaaaaaa")
    pending_conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        _insert(pending_conn, kind="icon_missing", issue_key="I_aaaaaaaa")


def test_same_kind_different_key_allowed(pending_conn):
    _insert(pending_conn, kind="icon_missing", issue_key="I_aaaaaaaa")
    _insert(pending_conn, kind="icon_missing", issue_key="I_bbbbbbbb")
    pending_conn.commit()


def test_different_kind_same_key_allowed(pending_conn):
    _insert(pending_conn, kind="icon_missing", issue_key="a")
    _insert(pending_conn, kind="thumbnail_failed", issue_key="a")
    pending_conn.commit()


def test_invalid_kind_rejected(pending_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(pending_conn, kind="weird")


def test_attempt_count_default_zero(pending_conn):
    _insert(pending_conn, issue_key="I_aaaaaaaa")
    pending_conn.commit()
    row = pending_conn.execute(
        "SELECT attempt_count FROM pending_issue WHERE issue_key = 'I_aaaaaaaa'"
    ).fetchone()
    assert row["attempt_count"] == 0


def test_negative_attempt_count_rejected(pending_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(pending_conn, issue_key="I_aaaaaaaa", attempt_count=-1)


def test_context_and_last_attempt_at_nullable(pending_conn):
    _insert(pending_conn, issue_key="I_aaaaaaaa")
    _insert(pending_conn, issue_key="I_bbbbbbbb", context='{"x": 1}', last_attempt_at=2000)
    pending_conn.commit()


def test_id_autoincrement(pending_conn):
    _insert(pending_conn, issue_key="I_aaaaaaaa")
    _insert(pending_conn, issue_key="I_bbbbbbbb")
    pending_conn.commit()
    ids = [row["id"] for row in pending_conn.execute("SELECT id FROM pending_issue ORDER BY id")]
    assert ids == [1, 2]


def test_record_failure_inserts_once(pending_conn):
    """F-003：首次记录 thumbnail_failed，attempt_count=1。"""
    pending.record_failure(
        pending_conn, kind="thumbnail_failed", issue_key="I_aaaaaaaa",
        context='{"icon_id":"I_aaaaaaaa"}', last_error="e1",
    )
    pending_conn.commit()
    row = pending_conn.execute(
        "SELECT attempt_count, last_error, last_attempt_at, context, created_at"
        " FROM pending_issue WHERE kind='thumbnail_failed' AND issue_key='I_aaaaaaaa'"
    ).fetchone()
    assert row["attempt_count"] == 1
    assert row["last_error"] == "e1"
    assert row["last_attempt_at"] is not None
    assert row["context"] == '{"icon_id":"I_aaaaaaaa"}'
    assert row["created_at"] > 1_000_000_000_000  # UTC Unix ms


def test_record_failure_updates_existing_not_duplicate(pending_conn):
    """F-003：重复同一失败只 UPDATE，不新增行，attempt_count 累加。"""
    pending.record_failure(
        pending_conn, kind="thumbnail_failed", issue_key="I_aaaaaaaa",
        context="{}", last_error="e1",
    )
    pending_conn.commit()
    pending.record_failure(
        pending_conn, kind="thumbnail_failed", issue_key="I_aaaaaaaa",
        context='{"retry":1}', last_error="e2",
    )
    pending_conn.commit()
    rows = pending_conn.execute(
        "SELECT * FROM pending_issue WHERE kind='thumbnail_failed'"
        " AND issue_key='I_aaaaaaaa'"
    ).fetchall()
    assert len(rows) == 1
    row = rows[0]
    assert row["attempt_count"] == 2
    assert row["last_error"] == "e2"
    assert row["context"] == '{"retry":1}'


def test_record_failure_different_kind_same_key_allowed(pending_conn):
    """F-003：UNIQUE 是 (kind, issue_key)，不同 kind 同 key 允许共存。"""
    pending.record_failure(pending_conn, kind="thumbnail_failed", issue_key="I_aaaaaaaa")
    pending.record_failure(pending_conn, kind="icon_missing", issue_key="I_aaaaaaaa")
    pending_conn.commit()
    assert pending_conn.execute("SELECT count(*) FROM pending_issue").fetchone()[0] == 2


def test_clear_removes_pending(pending_conn):
    """F-003：重建成功 clear 后不再有该 pending。"""
    pending.record_failure(pending_conn, kind="thumbnail_failed", issue_key="I_aaaaaaaa")
    pending_conn.commit()
    pending.clear(pending_conn, kind="thumbnail_failed", issue_key="I_aaaaaaaa")
    pending_conn.commit()
    assert pending_conn.execute("SELECT count(*) FROM pending_issue").fetchone()[0] == 0
