"""通知入口 API 测试（PRD 7.7、8.8.2、11.10、批次 11）。"""

from icon_library.bootstrap import create_app
from icon_library.config import build_paths
from icon_library.notifications import insert_notification
from icon_library.transactions import transaction

from .support import insert_git_library


def make_app(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    app = create_app(paths=paths)
    return app.test_client(), paths


def add_notification(paths, kind="sync_failed", *, library_id=None, ref_id=None,
                     summary="同步失败", detail=None):
    with transaction(paths) as conn:
        insert_notification(
            conn, kind, summary, library_id=library_id, ref_id=ref_id, detail=detail
        )


def test_list_empty(tmp_path):
    client, _paths = make_app(tmp_path)
    resp = client.get("/api/notifications")
    assert resp.status_code == 200
    assert resp.get_json() == {"items": [], "total": 0}


def test_list_desc_order_and_pagination(tmp_path):
    client, paths = make_app(tmp_path)
    insert_git_library(paths)
    for index in range(5):
        add_notification(paths, summary=f"通知 {index}")

    body = client.get("/api/notifications").get_json()
    assert body["total"] == 5
    assert [item["summary"] for item in body["items"]] == [
        "通知 4", "通知 3", "通知 2", "通知 1", "通知 0",
    ]
    assert all(item["read_at"] is None for item in body["items"])

    page = client.get("/api/notifications?limit=2&offset=2").get_json()
    assert [item["summary"] for item in page["items"]] == ["通知 2", "通知 1"]
    assert page["total"] == 5


def test_list_unread_filter_and_detail(tmp_path):
    client, paths = make_app(tmp_path)
    insert_git_library(paths)
    add_notification(paths, summary="未读一条", detail="Traceback line 1\nline 2")
    with transaction(paths) as conn:
        insert_notification(conn, "sync_failed", "已读一条", detail=None)
        item_id = conn.execute(
            "SELECT id FROM notification WHERE summary = ?", ("已读一条",)
        ).fetchone()[0]
    assert client.post(f"/api/notifications/{item_id}/read").status_code == 204

    body = client.get("/api/notifications?unread=1").get_json()
    assert body["total"] == 1
    assert [item["summary"] for item in body["items"]] == ["未读一条"]
    assert body["items"][0]["detail"] == "Traceback line 1\nline 2"

    all_body = client.get("/api/notifications").get_json()
    assert all_body["total"] == 2


def test_mark_read_idempotent(tmp_path):
    client, paths = make_app(tmp_path)
    add_notification(paths, summary="同步失败")
    assert client.post("/api/notifications/1/read").status_code == 204
    assert client.post("/api/notifications/1/read").status_code == 204
    item = client.get("/api/notifications").get_json()["items"][0]
    assert item["read_at"] is not None


def test_library_name_snapshot_and_deleted_flag(tmp_path):
    """通知落库写入 library_name 快照；Library 删除后通知保留并标记已删除（PRD 7.7）。"""
    client, paths = make_app(tmp_path)
    insert_git_library(paths, display_name="我的图标库")
    add_notification(paths, library_id="L_aaaaaaaa", summary="同步失败")
    body = client.get("/api/notifications").get_json()
    item = body["items"][0]
    assert item["library_name"] == "我的图标库"
    assert item.get("library_deleted") is None

    assert client.delete("/api/libraries/L_aaaaaaaa").status_code == 204
    body = client.get("/api/notifications").get_json()
    item = body["items"][0]
    assert item["library_name"] == "我的图标库"
    assert item["library_deleted"] is True


def test_retention_limit_trims_oldest(tmp_path):
    """通知保留上限：新增后裁剪最早的通知，不永久累积（PRD 7.7）。"""
    client, paths = make_app(tmp_path)
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE settings SET notification_retention_limit = 10 WHERE id = 1"
        )
    for index in range(12):
        add_notification(paths, summary=f"通知 {index}")
    body = client.get("/api/notifications").get_json()
    assert body["total"] == 10
    assert [item["summary"] for item in body["items"]] == [
        f"通知 {index}" for index in range(11, 1, -1)
    ]


def test_mark_read_missing_404(tmp_path):
    client, _paths = make_app(tmp_path)
    resp = client.post("/api/notifications/999/read")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "notification_not_found"


def test_read_all(tmp_path):
    client, paths = make_app(tmp_path)
    add_notification(paths, summary="a")
    add_notification(paths, summary="b")
    assert client.post("/api/notifications/read-all").status_code == 204
    body = client.get("/api/notifications").get_json()
    assert all(item["read_at"] is not None for item in body["items"])


def test_pagination_invalid_400(tmp_path):
    client, _paths = make_app(tmp_path)
    assert client.get("/api/notifications?limit=abc").status_code == 400
    assert client.get("/api/notifications?offset=-1").status_code == 400
