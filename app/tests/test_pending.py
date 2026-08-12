"""待处理入口 API 测试（PRD 7.6、13.3、批次 11）。"""

from icon_library import db
from icon_library.bootstrap import create_app
from icon_library.config import build_paths
from icon_library.libraries.identity import write_identity_file
from icon_library.transactions import transaction

from .support import insert_git_library, png_bytes

HASH = "0" * 64


def make_client(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    return create_app(paths=paths).test_client(), paths


def add_git_icon(paths, library_id, *, icon_id, source_path, blob_id,
                 source_status="alive", user_status="alive"):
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
    file_path.write_bytes(png_bytes())
    write_identity_file(paths.libraries_dir / "lib", library_id,
                        "lib", "https://example.com/repo")


def add_ignore(paths, library_id, *, icon_id, source_path, blob_id, reason):
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO icon_ignore (library_id, source_path, source_blob_id,"
            " icon_id, reason, created_at) VALUES (?, ?, ?, ?, ?, 1)",
            (library_id, source_path, blob_id, icon_id, reason),
        )


def add_conflict(paths, library_id, *, source_path, icon_id, existing_blob,
                 remote_blob, kind="reused_after_user_deleted"):
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO icon_sync_conflict (library_id, source_path,"
            " existing_icon_id, existing_source_blob_id, remote_blob_id, kind,"
            " remote_revision, detected_at, last_seen_at)"
            " VALUES (?, ?, ?, ?, ?, ?, 'rev', 1, 1)",
            (library_id, source_path, icon_id, existing_blob, remote_blob, kind),
        )


def pending_ids(client):
    return [item["id"] for item in client.get("/api/pending").get_json()["items"]]


# ---- 推导 ----

def test_pending_empty(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    assert client.get("/api/pending").get_json() == {"items": []}


def test_pending_remote_deleted_derivation(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1",
                 source_status="deleted")
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000002",
                 source_path="b.png", blob_id="b2",
                 source_status="deleted", user_status="deleted")
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000003",
                 source_path="c.png", blob_id="b3",
                 source_status="deleted")
    add_ignore(paths, "L_aaaaaaaa", icon_id="I_00000003",
               source_path="c.png", blob_id="b3", reason="preserve_source_deleted")

    ids = pending_ids(client)
    assert ids == ["remote_deleted:I_00000001"]
    body = client.get("/api/pending").get_json()["items"][0]
    assert body["type"] == "remote_deleted"
    assert body["display_name"] == "a.png"
    assert body["source_path"] == "a.png"
    assert body["library_name"] == "lib"


def test_pending_conflict_derivation(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                 blob_id="b1")
    add_conflict(paths, "L_aaaaaaaa", source_path="a.png", icon_id="I_00000001",
                 existing_blob="b1", remote_blob="b2")

    ids = pending_ids(client)
    assert ids == ["conflict:1"]
    body = client.get("/api/pending").get_json()["items"][0]
    assert body["type"] == "conflict"
    assert body["remote_blob_id"] == "b2"
    assert body["existing_source_blob_id"] == "b1"


def test_pending_identity_derivation(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    (paths.libraries_dir / "lib").mkdir(parents=True, exist_ok=True)

    ids = pending_ids(client)
    assert ids == ["identity:L_aaaaaaaa"]
    body = client.get("/api/pending").get_json()["items"][0]
    assert body["type"] == "identity"
    assert body["library_name"] == "lib"
    assert body["status"] == "missing"
    assert body["source_path"].endswith("ICON_REPOSITORY_LIBRARY_IDENTITY.json")


def test_pending_identity_ok_excluded(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    write_identity_file(paths.libraries_dir / "lib", "L_aaaaaaaa",
                        "lib", "https://example.com/repo")
    assert pending_ids(client) == []


def test_pending_identity_non_rebuildable_excluded(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    assert pending_ids(client) == []  # dir_missing 不可重建，不进待处理


def test_resolve_identity_repair(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    (paths.libraries_dir / "lib").mkdir(parents=True, exist_ok=True)

    resp = client.post(
        "/api/pending/identity:L_aaaaaaaa/resolve",
        json={"action": "repair"},
    )
    assert resp.status_code == 200
    assert pending_ids(client) == []
    assert (paths.libraries_dir / "lib" / "ICON_REPOSITORY_LIBRARY_IDENTITY.json").is_file()


def test_resolve_identity_invalid_action_400(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    (paths.libraries_dir / "lib").mkdir(parents=True, exist_ok=True)
    resp = client.post(
        "/api/pending/identity:L_aaaaaaaa/resolve",
        json={"action": "keep"},
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_action"


# ---- resolve ----

def test_resolve_remote_deleted_keep(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                 blob_id="b1", source_status="deleted")

    resp = client.post(
        "/api/pending/remote_deleted:I_00000001/resolve",
        json={"action": "keep"},
    )
    assert resp.status_code == 200
    assert pending_ids(client) == []
    conn = db.connect(paths)
    row = conn.execute(
        "SELECT reason FROM icon_ignore WHERE source_path = 'a.png'"
    ).fetchone()
    assert row is not None and row["reason"] == "preserve_source_deleted"
    conn.close()


def test_resolve_remote_deleted_delete(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                 blob_id="b1", source_status="deleted")

    resp = client.post(
        "/api/pending/remote_deleted:I_00000001/resolve",
        json={"action": "delete"},
    )
    assert resp.status_code == 200
    conn = db.connect(paths)
    row = conn.execute(
        "SELECT 1 FROM icon WHERE icon_id = 'I_00000001'"
    ).fetchone()
    assert row is None
    conn.close()


def test_resolve_conflict_ignore_new(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                 blob_id="b1")
    add_ignore(paths, "L_aaaaaaaa", icon_id="I_00000001",
               source_path="a.png", blob_id="b1", reason="user_deleted")
    add_conflict(paths, "L_aaaaaaaa", source_path="a.png", icon_id="I_00000001",
                 existing_blob="b1", remote_blob="b2")

    resp = client.post(
        "/api/pending/conflict:1/resolve", json={"action": "ignore_new"}
    )
    assert resp.status_code == 200
    conn = db.connect(paths)
    conflict = conn.execute(
        "SELECT 1 FROM icon_sync_conflict WHERE id = 1"
    ).fetchone()
    assert conflict is None
    ignore = conn.execute(
        "SELECT source_blob_id FROM icon_ignore WHERE source_path = 'a.png'"
    ).fetchone()
    assert ignore is not None and ignore["source_blob_id"] == "b2"
    conn.close()


def test_resolve_conflict_accept_triggers_sync(tmp_path, monkeypatch):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                 blob_id="b1")
    add_conflict(paths, "L_aaaaaaaa", source_path="a.png", icon_id="I_00000001",
                 existing_blob="b1", remote_blob="b2")

    called = {}
    app = create_app(paths=paths)
    manager = app.extensions["icon_library"]["manager"]

    def fake_sync_now(library_id):
        called["library_id"] = library_id

    monkeypatch.setattr(manager, "sync_now", fake_sync_now)
    resp = app.test_client().post(
        "/api/pending/conflict:1/resolve", json={"action": "accept"}
    )
    assert resp.status_code == 200
    assert called == {"library_id": "L_aaaaaaaa"}
    conn = db.connect(paths)
    icon = conn.execute(
        "SELECT 1 FROM icon WHERE icon_id = 'I_00000001'"
    ).fetchone()
    conflict = conn.execute(
        "SELECT 1 FROM icon_sync_conflict WHERE id = 1"
    ).fetchone()
    assert icon is None and conflict is None
    conn.close()


# ---- 错误分支 ----

def test_resolve_bad_ids_404(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    for raw in ("remote_deleted:bad", "conflict:abc", "conflict:0",
                "identity:bad", "unknown:x"):
        resp = client.post(
            f"/api/pending/{raw}/resolve", json={"action": "keep"}
        )
        assert resp.status_code == 404, raw
        assert resp.get_json()["error"]["code"] == "pending_not_found"


def test_resolve_remote_deleted_missing_icon_404(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    resp = client.post(
        "/api/pending/remote_deleted:I_99999999/resolve",
        json={"action": "keep"},
    )
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "pending_not_found"


def test_resolve_invalid_action_400(tmp_path):
    client, paths = make_client(tmp_path)
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                 blob_id="b1", source_status="deleted")
    resp = client.post(
        "/api/pending/remote_deleted:I_00000001/resolve",
        json={"action": "rename"},
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_action"
