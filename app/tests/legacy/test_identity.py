"""Library identity file（PRD 8.1.1、8.8.3、批次 3/11）。"""

import json

from icon_library import db
from icon_library.bootstrap import create_app
from icon_library.config import build_paths
from icon_library.libraries.identity import (
    IDENTITY_FILE_NAME,
    STATUS_DIR_MISSING,
    STATUS_MISMATCH,
    STATUS_MISSING,
    STATUS_OK,
    build_identity_data,
    scan_identity_statuses,
    write_identity_file,
)
from icon_library.transactions import transaction

from .support import insert_git_library


def make_paths(tmp_path):
    from icon_library import schema

    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    paths.ensure_dirs()
    schema.initialize(paths)
    return paths


def write_library_identity(paths, directory_name, *, library_id="L_aaaaaaaa",
                           original_name="lib", source_url="https://example.com/repo"):
    write_identity_file(
        paths.libraries_dir / directory_name,
        library_id, original_name, source_url,
    )


# ---- 批次 3：写入 ----

def test_write_identity_file(tmp_path):
    paths = make_paths(tmp_path)
    directory = paths.libraries_dir / "lib"
    target = write_identity_file(
        directory,
        "L_abcdef12",
        "HD-Icons",
        "https://github.com/xushier/HD-Icons",
    )
    assert target.name == IDENTITY_FILE_NAME
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["version"] == 1
    assert data["library_id"] == "L_abcdef12"
    assert data["original_name"] == "HD-Icons"
    assert data["source_url"] == "https://github.com/xushier/HD-Icons"
    assert "_notice" in data


def test_build_identity_data():
    data = build_identity_data("L_12345678", "repo", "https://example.com/repo")
    assert data["library_id"] == "L_12345678"


# ---- 批次 11：识别扫描 ----

def scan_one(paths, library_id="L_aaaaaaaa"):
    """与 scan_identity_statuses 同一入口：计算状态并写通知。"""
    from icon_library.libraries import identity as identity_mod

    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT * FROM library WHERE library_id = ?", (library_id,)
        ).fetchone()
    finally:
        conn.close()
    return identity_mod.scan_one(paths, dict(row))


def notifications(paths):
    conn = db.connect(paths)
    try:
        return [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM notification ORDER BY id"
            ).fetchall()
        ]
    finally:
        conn.close()


def test_scan_ok(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    write_library_identity(paths, "lib")
    detail = scan_one(paths)
    assert detail["status"] == STATUS_OK
    assert detail["rebuildable"] is False


def test_scan_missing_no_notification(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    (paths.libraries_dir / "lib").mkdir(parents=True, exist_ok=True)
    detail = scan_one(paths)
    assert detail["status"] == STATUS_MISSING
    assert detail["rebuildable"] is True
    assert detail["target_path"].endswith(IDENTITY_FILE_NAME)
    assert notifications(paths) == []  # 可重建走待处理，不写通知


def test_scan_corrupt(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    target = paths.libraries_dir / "lib" / IDENTITY_FILE_NAME
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("{not json", encoding="utf-8")
    detail = scan_one(paths)
    assert detail["status"] == "corrupt"
    assert notifications(paths) == []


def test_scan_mismatch_with_diff(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    write_library_identity(paths, "lib", source_url="https://example.com/other")
    detail = scan_one(paths)
    assert detail["status"] == STATUS_MISMATCH
    fields = {entry["field"] for entry in detail["diff"]}
    assert fields == {"source_url"}
    assert detail["rebuildable"] is True
    assert notifications(paths) == []


def test_scan_duplicate(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    write_library_identity(paths, "lib")
    write_library_identity(paths, "lib-copy")
    detail = scan_one(paths)
    assert detail["status"] == "duplicate"
    assert detail["rebuildable"] is False
    items = notifications(paths)
    assert len(items) == 1
    assert items[0]["kind"] == "identity_file_error"
    assert items[0]["ref_id"] == "duplicate"


def test_scan_dir_missing(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    detail = scan_one(paths)
    assert detail["status"] == STATUS_DIR_MISSING
    assert detail["summary"].find("libraries/lib") != -1
    assert detail["rebuildable"] is False
    items = notifications(paths)
    assert len(items) == 1
    assert items[0]["ref_id"] == "dir_missing"


def test_directory_rename_recognition(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    write_library_identity(paths, "renamed-dir")
    detail = scan_one(paths)
    assert detail["status"] == STATUS_OK
    conn = db.connect(paths)
    row = conn.execute(
        "SELECT directory_name FROM library WHERE library_id = 'L_aaaaaaaa'"
    ).fetchone()
    conn.close()
    assert row["directory_name"] == "renamed-dir"


def test_notification_dedupe_and_state_change(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")

    scan_identity_statuses(paths)
    scan_identity_statuses(paths)
    items = notifications(paths)
    assert len(items) == 1  # dir_missing 持续扫描不重复写
    assert items[0]["ref_id"] == "dir_missing"

    write_library_identity(paths, "lib")
    write_library_identity(paths, "lib-copy")
    scan_identity_statuses(paths)
    items = notifications(paths)
    assert len(items) == 2  # 状态变化（dir_missing → duplicate）写新条
    assert items[1]["ref_id"] == "duplicate"


# ---- 批次 11：重建 ----

def test_rebuild_success(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    (paths.libraries_dir / "lib").mkdir(parents=True, exist_ok=True)
    from icon_library.libraries.identity import rebuild_identity_file

    detail = rebuild_identity_file(paths, "L_aaaaaaaa")
    assert detail["status"] == STATUS_OK
    assert (paths.libraries_dir / "lib" / IDENTITY_FILE_NAME).is_file()


def test_rebuild_dir_missing_409(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    from icon_library import errors
    from icon_library.libraries.identity import rebuild_identity_file

    try:
        rebuild_identity_file(paths, "L_aaaaaaaa")
    except errors.ApiError as error:
        assert error.status_code == 409
        assert error.code == "identity_path_unavailable"
    else:
        raise AssertionError("应抛 identity_path_unavailable")


def test_rebuild_duplicate_409(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    write_library_identity(paths, "lib")
    write_library_identity(paths, "lib-copy")
    from icon_library import errors
    from icon_library.libraries.identity import rebuild_identity_file

    try:
        rebuild_identity_file(paths, "L_aaaaaaaa")
    except errors.ApiError as error:
        assert error.status_code == 409
        assert error.code == "identity_duplicate"
    else:
        raise AssertionError("应抛 identity_duplicate")


def test_rebuild_already_ok_409(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    write_library_identity(paths, "lib")
    from icon_library import errors
    from icon_library.libraries.identity import rebuild_identity_file

    try:
        rebuild_identity_file(paths, "L_aaaaaaaa")
    except errors.ApiError as error:
        assert error.status_code == 409
        assert error.code == "identity_already_ok"
    else:
        raise AssertionError("应抛 identity_already_ok")


# ---- 批次 11：修复 API ----

def test_identity_api_roundtrip(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    (paths.libraries_dir / "lib").mkdir(parents=True, exist_ok=True)
    client = create_app(paths=paths).test_client()

    resp = client.get("/api/libraries/L_aaaaaaaa/identity")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == STATUS_MISSING
    assert body["rebuildable"] is True
    assert body["authoritative"]["library_id"] == "L_aaaaaaaa"

    assert client.post(
        "/api/libraries/L_aaaaaaaa/identity/rebuild"
    ).status_code == 204
    assert (paths.libraries_dir / "lib" / IDENTITY_FILE_NAME).is_file()

    resp = client.get("/api/libraries/L_aaaaaaaa/identity")
    assert resp.get_json()["status"] == STATUS_OK


def test_identity_api_dir_missing_409(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, directory_name="lib")
    client = create_app(paths=paths).test_client()
    resp = client.post("/api/libraries/L_aaaaaaaa/identity/rebuild")
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "identity_path_unavailable"
