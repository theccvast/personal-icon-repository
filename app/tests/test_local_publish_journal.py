"""B-004 / D-001：验证 Local Publish Journal 约束与不冗余 Source 身份。"""

import sqlite3

import pytest

from icon_library import db, schema


def _insert(conn, *, operation="create", target_icon_id="I_aaaaaaaa",
            phase="preparing", manifest_sha256=None, created_at=1000):
    conn.execute(
        "INSERT INTO local_publish_journal"
        " (operation, target_icon_id, phase, manifest_sha256, created_at)"
        " VALUES (?, ?, ?, ?, ?)",
        (operation, target_icon_id, phase, manifest_sha256, created_at),
    )


@pytest.fixture
def journal_conn(app_paths):
    schema.initialize(app_paths)
    conn = db.connect(app_paths)
    try:
        yield conn
    finally:
        conn.close()


def test_preparing_allowed(journal_conn):
    _insert(journal_conn)
    journal_conn.commit()
    assert journal_conn.execute("SELECT count(*) FROM local_publish_journal").fetchone()[0] == 1


def test_publishing_allowed(journal_conn):
    _insert(journal_conn, phase="publishing", manifest_sha256="a" * 64)
    journal_conn.commit()


def test_committed_allowed(journal_conn):
    _insert(journal_conn, phase="committed", manifest_sha256="a" * 64)
    journal_conn.commit()


def test_invalid_operation_rejected(journal_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(journal_conn, operation="update")


def test_invalid_phase_rejected(journal_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(journal_conn, phase="done")


def test_preparing_with_manifest_rejected(journal_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(journal_conn, phase="preparing", manifest_sha256="a" * 64)


def test_publishing_without_manifest_rejected(journal_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(journal_conn, phase="publishing")


def test_committed_without_manifest_rejected(journal_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(journal_conn, phase="committed")


def test_invalid_manifest_format_rejected(journal_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(journal_conn, phase="publishing", manifest_sha256="z" * 64)


def test_invalid_target_icon_id_rejected(journal_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(journal_conn, target_icon_id="INVALID")


def test_target_icon_id_no_fk_allowed(journal_conn):
    _insert(journal_conn, target_icon_id="I_bbbbbbbb")
    journal_conn.commit()


def test_second_unfinished_rejected(journal_conn):
    _insert(journal_conn, target_icon_id="I_bbbbbbbb")
    journal_conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        _insert(journal_conn, target_icon_id="I_bbbbbbbb", phase="publishing", manifest_sha256="a" * 64)


def test_committed_does_not_block_new_preparing(journal_conn):
    _insert(journal_conn, target_icon_id="I_bbbbbbbb", phase="committed", manifest_sha256="a" * 64)
    journal_conn.commit()
    _insert(journal_conn, target_icon_id="I_bbbbbbbb", phase="preparing")
    journal_conn.commit()



def test_journal_does_not_duplicate_source_identity(journal_conn):
    columns = {
        row["name"]
        for row in journal_conn.execute("PRAGMA table_info(local_publish_journal)")
    }
    assert not {
        "source_id",
        "source_name",
        "identity_key",
        "identity_locator",
    }.intersection(columns)
