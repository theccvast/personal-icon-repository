import sqlite3

import pytest

from icon_library import db, schema
from icon_library.config import build_paths

HASH64 = "a" * 64
BLOB_A = "b" * 40
BLOB_B = "c" * 40
REV = "d" * 40


@pytest.fixture()
def paths(tmp_path):
    return build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")


@pytest.fixture()
def conn(paths):
    schema.initialize(paths)
    connection = db.connect(paths)
    yield connection
    connection.close()


def insert(conn, table, row):
    columns = ", ".join(row)
    placeholders = ", ".join("?" for _ in row)
    conn.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",
        tuple(row.values()),
    )
    return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def git_library(library_id="L_00000001", **overrides):
    row = {
        "library_id": library_id,
        "original_name": "example",
        "display_name": "Example",
        "source_type": "git",
        "source_url": f"https://example.com/{library_id}.git",
        "directory_name": f"dir-{library_id}",
        "tracked_branch": "main",
        "last_remote_revision": REV,
        "last_sync_attempt_at": 1,
        "last_successful_sync_at": 1,
        "auto_sync_enabled": 0,
        "sync_status": "ready",
    }
    row.update(overrides)
    return row


def git_icon(library_id, icon_id="I_00000001", **overrides):
    row = {
        "icon_id": icon_id,
        "library_id": library_id,
        "original_name": "docker.svg",
        "display_name": "docker",
        "content_hash": HASH64,
        "source_status": "alive",
        "user_status": "alive",
    }
    row.update(overrides)
    return row


def git_location(library_id, icon_id, **overrides):
    row = {
        "library_id": library_id,
        "local_path": "brands/docker.svg",
        "icon_id": icon_id,
        "source_path": "brands/docker.svg",
        "source_blob_id": BLOB_A,
    }
    row.update(overrides)
    return row


# ---- 初始化 ----

def test_initialize_creates_full_schema(paths):
    schema.initialize(paths)
    conn = db.connect(paths)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == schema.SCHEMA_VERSION
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert {
            "library", "settings", "icon", "icon_location",
            "icon_ignore", "icon_sync_conflict", "sync_record",
            "sync_publish_journal", "duplicate_ignore", "notification",
        } <= tables
        row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        assert row["sync_record_retention_limit"] == 100
        assert row["notification_retention_limit"] == 100
        assert row["auto_sync_interval_hours"] == 24
        assert row["max_concurrent_syncs"] == 2
        assert row["default_copy_link_mode"] == "id"
        assert row["default_id_link_include_extension"] == 0
        assert row["theme_mode"] == "system"
    finally:
        conn.close()


def test_initialize_creates_upload_library_row(paths):
    schema.initialize(paths)
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT * FROM library WHERE library_id = 'upload'"
        ).fetchone()
        assert row["source_type"] == "upload"
        assert row["original_name"] == "upload"
        assert row["display_name"] == "Upload"
    finally:
        conn.close()


# ---- library ----

def test_library_id_format_rejected(conn):
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "library", git_library(library_id="L_xyz"))


def test_git_library_pending_allows_unset_fields(conn):
    """v9 预分配行（sync_status=pending）允许 directory/tracked/revision 为空。"""
    row = git_library(
        tracked_branch=None, directory_name=None, last_remote_revision=None,
        last_sync_attempt_at=None, last_successful_sync_at=None,
    )
    row["sync_status"] = "pending"
    insert(conn, "library", row)


def test_git_library_ready_requires_fields(conn):
    """ready 行仍要求全字段非空（首次同步成功后的正式形态）。"""
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "library", git_library(tracked_branch=None))
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "library", git_library(sync_status="ready", directory_name=None))


def test_upload_library_row_is_protected(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE library SET display_name='x' WHERE library_id='upload'")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM library WHERE library_id='upload'")


def test_source_url_unique(conn):
    insert(conn, "library", git_library())
    with pytest.raises(sqlite3.IntegrityError):
        insert(
            conn, "library",
            git_library(library_id="L_00000002", source_url="https://example.com/L_00000001.git"),
        )


# ---- icon ----

def test_icon_content_hash_format(conn):
    insert(conn, "library", git_library())
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "icon", git_icon("L_00000001", content_hash="X" * 64))


def test_upload_icon_requires_alive_and_equal_names(conn):
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "icon", git_icon("upload", user_status="deleted"))
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "icon", git_icon("upload", display_name="其他"))


# ---- icon_location ----

def test_upload_location_rules(conn):
    insert(conn, "icon", git_icon("upload", display_name="docker.svg"))
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "icon_location", git_location("upload", "I_00000001", source_path="x"))
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "icon_location", git_location("upload", "I_00000001", local_path="a/b.svg"))
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "icon_location", git_location("upload", "I_00000001", local_path="."))


def test_git_location_requires_source_fields(conn):
    insert(conn, "library", git_library())
    insert(conn, "icon", git_icon("L_00000001"))
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "icon_location", git_location("L_00000001", "I_00000001", source_blob_id=None))


def test_location_cannot_cross_library(conn):
    insert(conn, "library", git_library())
    insert(conn, "library", git_library(library_id="L_00000002"))
    insert(conn, "icon", git_icon("L_00000001"))
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "icon_location", git_location("L_00000002", "I_00000001"))


def test_upload_one_location_per_icon(conn):
    insert(conn, "icon", git_icon("upload", display_name="docker.svg"))
    insert(conn, "icon_location", git_location("upload", "I_00000001", local_path="a.svg", source_path=None, source_blob_id=None))
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "icon_location", git_location("upload", "I_00000001", local_path="b.svg", source_path=None, source_blob_id=None))


# ---- icon_ignore / icon_sync_conflict ----

def test_ignore_fk_and_cascade(conn):
    insert(conn, "library", git_library())
    insert(conn, "icon", git_icon("L_00000001"))
    insert(conn, "icon_location", git_location("L_00000001", "I_00000001"))
    insert(conn, "icon_ignore", {
        "library_id": "L_00000001",
        "source_path": "brands/docker.svg",
        "source_blob_id": BLOB_A,
        "icon_id": "I_00000001",
        "reason": "user_deleted",
        "created_at": 1,
    })
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "icon_ignore", {
            "library_id": "L_00000001",
            "source_path": "brands/other.svg",
            "source_blob_id": BLOB_A,
            "icon_id": "I_00000001",
            "reason": "unknown_reason",
            "created_at": 1,
        })
    conn.execute("DELETE FROM library WHERE library_id='L_00000001'")
    assert conn.execute(
        "SELECT COUNT(*) FROM icon_ignore WHERE library_id='L_00000001'"
    ).fetchone()[0] == 0


def test_conflict_requires_different_blobs(conn):
    insert(conn, "library", git_library())
    insert(conn, "icon", git_icon("L_00000001"))
    insert(conn, "icon_location", git_location("L_00000001", "I_00000001"))
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "icon_sync_conflict", {
            "library_id": "L_00000001",
            "source_path": "brands/docker.svg",
            "existing_icon_id": "I_00000001",
            "existing_source_blob_id": BLOB_A,
            "remote_blob_id": BLOB_A,
            "kind": "reused_after_preserve",
            "remote_revision": REV,
            "detected_at": 1,
            "last_seen_at": 1,
        })


# ---- sync_record ----

def test_sync_record_rejects_upload(conn):
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "sync_record", {
            "library_id": "upload", "trigger": "manual", "status": "failed",
            "started_at": 1, "finished_at": 2, "error_summary": "x",
        })


def test_sync_record_update_forbidden(conn):
    insert(conn, "library", git_library())
    insert(conn, "sync_record", {
        "library_id": "L_00000001", "trigger": "manual", "status": "success",
        "started_at": 1, "finished_at": 2, "observed_remote_revision": REV,
    })
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE sync_record SET status='failed' WHERE id=1")


def test_sync_record_success_requires_revision(conn):
    insert(conn, "library", git_library())
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "sync_record", {
            "library_id": "L_00000001", "trigger": "manual", "status": "success",
            "started_at": 1, "finished_at": 2,
        })


def test_sync_record_non_success_requires_zero_counts(conn):
    insert(conn, "library", git_library())
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "sync_record", {
            "library_id": "L_00000001", "trigger": "manual", "status": "failed",
            "started_at": 1, "finished_at": 2, "error_summary": "x",
            "added_count": 1,
        })


# ---- sync_publish_journal ----

def test_journal_phase_transition(conn):
    insert(conn, "library", git_library())
    insert(conn, "sync_publish_journal", {
        "phase": "preparing", "operation_kind": "initial",
        "target_library_id": "L_00000001", "new_remote_revision": REV,
        "created_at": 1,
    })
    conn.execute(
        "UPDATE sync_publish_journal SET phase='publishing', manifest_sha256=?"
        " WHERE id=1",
        (HASH64,),
    )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "UPDATE sync_publish_journal SET phase='preparing' WHERE id=1"
        )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "UPDATE sync_publish_journal SET new_remote_revision='x' WHERE id=1"
        )


def test_journal_incremental_requires_old_revision(conn):
    with pytest.raises(sqlite3.IntegrityError):
        insert(conn, "sync_publish_journal", {
            "phase": "preparing", "operation_kind": "incremental",
            "target_library_id": "L_00000001", "new_remote_revision": REV,
            "created_at": 1,
        })


def test_library_delete_blocked_by_journal(conn):
    insert(conn, "library", git_library())
    insert(conn, "sync_publish_journal", {
        "phase": "preparing", "operation_kind": "initial",
        "target_library_id": "L_00000001", "new_remote_revision": REV,
        "created_at": 1,
    })
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM library WHERE library_id='L_00000001'")
    conn.execute("DELETE FROM sync_publish_journal WHERE id=1")
    conn.execute("DELETE FROM library WHERE library_id='L_00000001'")


# ---- settings ----

def test_settings_row_protected(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM settings WHERE id=1")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE settings SET id=2 WHERE id=1")


# ---- 索引 ----

def test_indexes_exist(conn):
    names = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index'"
        )
    }
    assert {
        "idx_icon_library_content_hash",
        "idx_sync_record_library_started_at",
        "idx_library_auto_sync_due",
        "icon_location_upload_one_per_icon",
        "idx_icon_library_display_name",
        "idx_icon_display_name",
    } <= names
