"""Git 图标业务函数单测：删除与两类用户决定（PRD 8.6、批次 6）。"""

import pytest

from icon_library import db, errors, thumbnails
from icon_library.libraries.icons import (
    delete_git_icon,
    resolve_conflict,
    resolve_remote_deleted,
)
from icon_library.transactions import transaction

from .support import insert_git_library, make_paths, png_bytes

HASH = "0" * 64


def add_git_icon(paths, library_id, *, icon_id, source_path, blob_id,
                 source_status="alive", user_status="alive", content=None):
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
            " content_hash, source_status, user_status)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (icon_id, library_id, source_path.rsplit("/", 1)[-1],
             source_path.rsplit("/", 1)[-1], HASH, source_status, user_status),
        )
        conn.execute(
            "INSERT INTO icon_location (library_id, local_path, icon_id,"
            " source_path, source_blob_id) VALUES (?, ?, ?, ?, ?)",
            (library_id, source_path, icon_id, source_path, blob_id),
        )
    file_path = paths.libraries_dir / "lib" / source_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(content if content is not None else png_bytes())
    thumbnails.request_rebuild(paths, icon_id, str(file_path))


def add_ignore(conn, library_id, *, icon_id, source_path, blob_id, reason):
    conn.execute(
        "INSERT INTO icon_ignore (library_id, source_path, source_blob_id, icon_id,"
        " reason, created_at) VALUES (?, ?, ?, ?, ?, 1)",
        (library_id, source_path, blob_id, icon_id, reason),
    )


def add_conflict(conn, library_id, *, source_path, icon_id, existing_blob,
                 remote_blob, kind="reused_after_user_deleted"):
    conn.execute(
        "INSERT INTO icon_sync_conflict (library_id, source_path,"
        " existing_icon_id, existing_source_blob_id, remote_blob_id, kind,"
        " remote_revision, detected_at, last_seen_at)"
        " VALUES (?, ?, ?, ?, ?, ?, 'rev', 1, 1)",
        (library_id, source_path, icon_id, existing_blob, remote_blob, kind),
    )


def icon_row(conn, icon_id):
    return conn.execute(
        "SELECT i.icon_id, i.source_status, i.user_status, i.library_id"
        " FROM icon i WHERE i.icon_id = ?", (icon_id,)
    ).fetchone()


def ignore_row(conn, icon_id):
    return conn.execute(
        "SELECT * FROM icon_ignore WHERE icon_id = ?", (icon_id,)
    ).fetchone()


def location_count(conn, icon_id):
    return conn.execute(
        "SELECT COUNT(*) c FROM icon_location WHERE icon_id = ?", (icon_id,)
    ).fetchone()["c"]


# ---- delete_git_icon ----

def test_delete_git_icon_logical_delete(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1")
    file_path = paths.libraries_dir / "lib" / "a.png"
    assert file_path.is_file()

    delete_git_icon(paths, "L_aaaaaaaa", "I_00000001")

    assert not file_path.exists()
    conn = db.connect(paths)
    row = icon_row(conn, "I_00000001")
    assert row is not None and row["user_status"] == "deleted"
    assert row["source_status"] == "alive"
    assert location_count(conn, "I_00000001") == 1  # 保留 icon 与 location
    ignore = ignore_row(conn, "I_00000001")
    assert ignore is not None and ignore["reason"] == "user_deleted"
    assert ignore["source_blob_id"] == "b1"
    conn.close()


def test_delete_git_icon_remote_deleted_purges(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1", source_status="deleted")
    file_path = paths.libraries_dir / "lib" / "a.png"

    delete_git_icon(paths, "L_aaaaaaaa", "I_00000001")

    assert not file_path.exists()
    conn = db.connect(paths)
    assert icon_row(conn, "I_00000001") is None
    assert location_count(conn, "I_00000001") == 0
    conn.close()


def test_delete_git_icon_preserve_ignore_purges(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1")
    with transaction(paths) as conn:
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001",
                   source_path="a.png", blob_id="b1",
                   reason="preserve_source_deleted")

    delete_git_icon(paths, "L_aaaaaaaa", "I_00000001")

    conn = db.connect(paths)
    assert icon_row(conn, "I_00000001") is None
    assert ignore_row(conn, "I_00000001") is None
    conn.close()


def test_delete_git_icon_user_deleted_idempotent(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1", user_status="deleted")
    with transaction(paths) as conn:
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001",
                   source_path="a.png", blob_id="b1", reason="user_deleted")

    delete_git_icon(paths, "L_aaaaaaaa", "I_00000001")  # 不抛错

    conn = db.connect(paths)
    assert icon_row(conn, "I_00000001") is not None
    conn.close()


def test_delete_git_icon_conflict_blocked(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1")
    with transaction(paths) as conn:
        add_conflict(conn, "L_aaaaaaaa", source_path="a.png",
                     icon_id="I_00000001", existing_blob="b1", remote_blob="b2")

    with pytest.raises(errors.ApiError) as exc:
        delete_git_icon(paths, "L_aaaaaaaa", "I_00000001")
    assert exc.value.code == "conflict_pending"
    assert exc.value.status_code == 409


def test_delete_git_icon_upload_rejected(tmp_path):
    paths = make_paths(tmp_path)
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
            " content_hash, source_status, user_status)"
            " VALUES ('I_00000002', 'upload', 'a.png', 'a.png', ?, 'alive', 'alive')",
            (HASH,),
        )
        conn.execute(
            "INSERT INTO icon_location (library_id, local_path, icon_id,"
            " source_path, source_blob_id) VALUES ('upload', 'a.png',"
            " 'I_00000002', NULL, NULL)"
        )
    with pytest.raises(errors.ApiError) as exc:
        delete_git_icon(paths, "upload", "I_00000002")
    assert exc.value.code == "unsupported_icon_source"


def test_delete_git_icon_missing_404(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with pytest.raises(errors.ApiError) as exc:
        delete_git_icon(paths, "L_aaaaaaaa", "I_00000001")
    assert exc.value.code == "icon_not_found"


# ---- resolve_remote_deleted ----

def test_resolve_remote_deleted_keep(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1", source_status="deleted")

    resolve_remote_deleted(paths, "L_aaaaaaaa", "I_00000001", "keep")

    conn = db.connect(paths)
    ignore = ignore_row(conn, "I_00000001")
    assert ignore is not None and ignore["reason"] == "preserve_source_deleted"
    row = icon_row(conn, "I_00000001")
    assert row["source_status"] == "deleted" and row["user_status"] == "alive"
    conn.close()


def test_resolve_remote_deleted_keep_idempotent(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1", source_status="deleted")
    resolve_remote_deleted(paths, "L_aaaaaaaa", "I_00000001", "keep")
    resolve_remote_deleted(paths, "L_aaaaaaaa", "I_00000001", "keep")  # 幂等

    conn = db.connect(paths)
    assert conn.execute(
        "SELECT COUNT(*) c FROM icon_ignore WHERE icon_id=?", ("I_00000001",)
    ).fetchone()["c"] == 1
    conn.close()


def test_resolve_remote_deleted_delete_purges(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1", source_status="deleted")
    file_path = paths.libraries_dir / "lib" / "a.png"

    resolve_remote_deleted(paths, "L_aaaaaaaa", "I_00000001", "delete")

    assert not file_path.exists()
    conn = db.connect(paths)
    assert icon_row(conn, "I_00000001") is None
    conn.close()


def test_resolve_remote_deleted_wrong_state_409(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1")  # 双 alive
    with pytest.raises(errors.ApiError) as exc:
        resolve_remote_deleted(paths, "L_aaaaaaaa", "I_00000001", "keep")
    assert exc.value.code == "icon_state_conflict"


def test_resolve_remote_deleted_invalid_action(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1", source_status="deleted")
    with pytest.raises(errors.ApiError) as exc:
        resolve_remote_deleted(paths, "L_aaaaaaaa", "I_00000001", "bogus")
    assert exc.value.code == "invalid_action"


# ---- resolve_conflict ----

def _conflict_path(paths, *, reason="user_deleted"):
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1")
    with transaction(paths) as conn:
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001",
                   source_path="a.png", blob_id="b1",
                   reason="preserve_source_deleted" if reason == "preserve" else "user_deleted")
        add_conflict(conn, "L_aaaaaaaa", source_path="a.png",
                     icon_id="I_00000001", existing_blob="b1", remote_blob="b2")
        conflict_id = conn.execute(
            "SELECT id FROM icon_sync_conflict WHERE source_path='a.png'"
        ).fetchone()["id"]
    return conflict_id


def test_resolve_conflict_ignore_new(tmp_path):
    paths = make_paths(tmp_path)
    conflict_id = _conflict_path(paths)

    resolve_conflict(paths, conflict_id, "ignore_new")

    conn = db.connect(paths)
    assert conn.execute(
        "SELECT COUNT(*) c FROM icon_sync_conflict"
    ).fetchone()["c"] == 0
    ignore = ignore_row(conn, "I_00000001")
    assert ignore["source_blob_id"] == "b2"
    assert ignore["reason"] == "user_deleted"  # reason 保持原值
    conn.close()


def test_resolve_conflict_accept_deletes_and_triggers_sync(tmp_path):
    paths = make_paths(tmp_path)
    conflict_id = _conflict_path(paths)
    file_path = paths.libraries_dir / "lib" / "a.png"
    calls = []

    def fake_sync_now(library_id):
        calls.append(library_id)
        return None

    returned = resolve_conflict(paths, conflict_id, "accept", sync_now=fake_sync_now)

    assert returned == "L_aaaaaaaa"
    assert calls == ["L_aaaaaaaa"]
    assert not file_path.exists()
    conn = db.connect(paths)
    assert icon_row(conn, "I_00000001") is None
    assert conn.execute("SELECT COUNT(*) c FROM icon_sync_conflict").fetchone()["c"] == 0
    conn.close()


def test_resolve_conflict_accept_preserve_kind(tmp_path):
    paths = make_paths(tmp_path)
    conflict_id = _conflict_path(paths, reason="preserve")

    resolve_conflict(paths, conflict_id, "accept")

    conn = db.connect(paths)
    assert icon_row(conn, "I_00000001") is None
    conn.close()


def test_resolve_conflict_missing_404(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with pytest.raises(errors.ApiError) as exc:
        resolve_conflict(paths, 999, "accept")
    assert exc.value.code == "conflict_not_found"
    assert exc.value.status_code == 404


def test_resolve_conflict_invalid_action(tmp_path):
    paths = make_paths(tmp_path)
    conflict_id = _conflict_path(paths)
    with pytest.raises(errors.ApiError) as exc:
        resolve_conflict(paths, conflict_id, "bogus")
    assert exc.value.code == "invalid_action"
