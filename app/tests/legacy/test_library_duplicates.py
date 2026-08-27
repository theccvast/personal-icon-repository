"""Git 图标重复候选与手动检查单测（PRD 8.7、批次 7）。"""

import pytest

from icon_library import db, errors
from icon_library.bootstrap import create_app
from icon_library.config import build_paths
from icon_library.libraries.duplicates import (
    keep_independent,
    revoke_kept,
    run_library_check,
)
from icon_library.transactions import transaction

from .support import insert_git_library, make_paths

HASH_A = "1" * 64
HASH_B = "2" * 64

LIB = "L_aaaaaaaa"


@pytest.fixture
def paths(tmp_path):
    return make_paths(tmp_path)


@pytest.fixture
def client(paths):
    return create_app(paths=paths).test_client()


def add_git_icon(paths, library_id, *, icon_id, source_path,
                 content_hash=HASH_A, user_status="alive"):
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
            " content_hash, source_status, user_status)"
            " VALUES (?, ?, ?, ?, ?, 'alive', ?)",
            (icon_id, library_id, source_path.rsplit("/", 1)[-1],
             source_path.rsplit("/", 1)[-1], content_hash, user_status),
        )
        conn.execute(
            "INSERT INTO icon_location (library_id, local_path, icon_id,"
            " source_path, source_blob_id) VALUES (?, ?, ?, ?, ?)",
            (library_id, source_path, icon_id, source_path, "b" * 40),
        )


def set_icon_hash(paths, icon_id, content_hash):
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE icon SET content_hash = ? WHERE icon_id = ?",
            (content_hash, icon_id),
        )


def set_user_status(paths, icon_id, user_status):
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE icon SET user_status = ? WHERE icon_id = ?",
            (user_status, icon_id),
        )


def delete_icon_row(paths, icon_id):
    with transaction(paths) as conn:
        conn.execute("DELETE FROM icon WHERE icon_id = ?", (icon_id,))


def count_records(paths, library_id):
    with db.connect(paths) as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM duplicate_ignore WHERE library_id = ?",
            (library_id,),
        ).fetchone()[0]


# ---- 候选推导 ----


def test_derive_candidates_same_library_same_file_same_hash(paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="brands/github.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="logos/github.svg")
    result = run_library_check(paths, LIB)
    assert len(result["candidates"]) == 1
    group = result["candidates"][0]
    assert group["original_name"] == "github.svg"
    assert group["format"] == "svg"
    assert group["content_hash"] == HASH_A
    assert [item["icon_id"] for item in group["icons"]] == [
        "I_00000001", "I_00000002"
    ]
    assert result["kept"] == []
    assert result["cleaned_count"] == 0


def test_derive_candidates_excludes_different_hash_or_name(paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg", content_hash=HASH_A)
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b/a.svg", content_hash=HASH_B)
    add_git_icon(paths, LIB, icon_id="I_00000003", source_path="b.svg", content_hash=HASH_A)
    result = run_library_check(paths, LIB)
    assert result["candidates"] == []


def test_derive_candidates_excludes_deleted(paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b/a.svg",
                 user_status="deleted")
    result = run_library_check(paths, LIB)
    assert result["candidates"] == []


def test_derive_candidates_library_scoped(paths):
    insert_git_library(paths, library_id=LIB)
    insert_git_library(paths, library_id="L_bbbbbbbb", source_url="https://x.test/r2",
                       directory_name="lib2")
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, "L_bbbbbbbb", icon_id="I_00000002", source_path="a.svg")
    result = run_library_check(paths, LIB)
    assert result["candidates"] == []


def test_derive_candidates_excludes_kept_group_entirely(paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b/a.svg")
    add_git_icon(paths, LIB, icon_id="I_00000003", source_path="c/a.svg")
    keep_independent(paths, LIB, "I_00000001", "I_00000002")
    result = run_library_check(paths, LIB)
    assert result["candidates"] == []


# ---- 保持独立 ----


def test_keep_independent_writes_and_is_idempotent(paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b/a.svg")
    record, created = keep_independent(paths, LIB, "I_00000001", "I_00000002")
    assert created is True
    assert record["icon_id_a"] == "I_00000001"
    assert record["icon_id_b"] == "I_00000002"
    assert record["content_hash"] == HASH_A
    again, created_again = keep_independent(paths, LIB, "I_00000002", "I_00000001")
    assert created_again is False
    assert again["id"] == record["id"]
    assert count_records(paths, LIB) == 1


def test_keep_independent_rejects_hash_mismatch(paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg", content_hash=HASH_A)
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b/a.svg", content_hash=HASH_B)
    with pytest.raises(errors.ApiError) as exc:
        keep_independent(paths, LIB, "I_00000001", "I_00000002")
    assert exc.value.code == "content_hash_mismatch"


def test_keep_independent_rejects_deleted_icon(paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b/a.svg",
                 user_status="deleted")
    with pytest.raises(errors.ApiError) as exc:
        keep_independent(paths, LIB, "I_00000001", "I_00000002")
    assert exc.value.code == "icon_state_conflict"


def test_keep_independent_rejects_missing_icon(paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    with pytest.raises(errors.ApiError) as exc:
        keep_independent(paths, LIB, "I_00000001", "I_00000002")
    assert exc.value.code == "icon_not_found"


# ---- 已保留入口与失效清理 ----


def test_revoke_kept_returns_group_to_candidates(paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b/a.svg")
    record, _ = keep_independent(paths, LIB, "I_00000001", "I_00000002")
    assert run_library_check(paths, LIB)["candidates"] == []
    revoke_kept(paths, record["id"])
    result = run_library_check(paths, LIB)
    assert len(result["candidates"]) == 1
    assert result["kept"] == []


def test_kept_entry_disappears_on_physical_delete(paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b/a.svg")
    keep_independent(paths, LIB, "I_00000001", "I_00000002")
    delete_icon_row(paths, "I_00000001")
    assert count_records(paths, LIB) == 0
    result = run_library_check(paths, LIB)
    assert result["kept"] == []


def test_stale_record_cleaned_on_logical_delete(paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b/a.svg")
    keep_independent(paths, LIB, "I_00000001", "I_00000002")
    set_user_status(paths, "I_00000001", "deleted")
    assert count_records(paths, LIB) == 1
    result = run_library_check(paths, LIB)
    assert result["cleaned_count"] == 1
    assert count_records(paths, LIB) == 0
    assert result["kept"] == []


def test_stale_record_cleaned_on_hash_change(paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b/a.svg")
    keep_independent(paths, LIB, "I_00000001", "I_00000002")
    set_icon_hash(paths, "I_00000002", HASH_B)
    result = run_library_check(paths, LIB)
    assert result["cleaned_count"] == 1
    assert count_records(paths, LIB) == 0
    assert result["candidates"] == []


# ---- API 层 ----


def test_checks_library_endpoint_returns_structure(client, paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b/a.svg")
    resp = client.post("/api/checks", json={"target": "library", "library_id": LIB})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["target"] == "library"
    assert len(body["candidates"]) == 1
    assert body["kept"] == []
    assert body["cleaned_count"] == 0


def test_checks_library_endpoint_requires_valid_library(client):
    resp = client.post("/api/checks", json={"target": "library"})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_library_id"
    resp = client.post("/api/checks", json={"target": "library", "library_id": "bad"})
    assert resp.status_code == 400
    resp = client.post("/api/checks", json={"target": "library", "library_id": "L_ffffffff"})
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "library_not_found"


def test_duplicate_ignore_api_create_revoke(client, paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b/a.svg")
    payload = {"library_id": LIB, "icon_id_a": "I_00000001", "icon_id_b": "I_00000002"}
    resp = client.post("/api/duplicate-ignore", json=payload)
    assert resp.status_code == 201
    record = resp.get_json()
    assert record["content_hash"] == HASH_A
    resp = client.post("/api/duplicate-ignore", json=payload)
    assert resp.status_code == 200
    assert resp.get_json()["id"] == record["id"]
    resp = client.delete(f"/api/duplicate-ignore/{record['id']}")
    assert resp.status_code == 204
    resp = client.delete(f"/api/duplicate-ignore/{record['id']}")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "duplicate_ignore_not_found"


def test_duplicate_ignore_api_validation(client, paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    resp = client.post("/api/duplicate-ignore", json={})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_library_id"
    resp = client.post("/api/duplicate-ignore", json={"library_id": LIB})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_icon_id"
    resp = client.post("/api/duplicate-ignore", json={
        "library_id": LIB,
        "icon_id_a": "I_00000001",
        "icon_id_b": "I_00000002",
    })
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "icon_not_found"
