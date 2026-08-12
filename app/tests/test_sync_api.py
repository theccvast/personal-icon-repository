"""同步状态轮询与手动同步/取消 API 测试（PRD 8.1.2、8.5.5、13.4）。"""

import threading

from icon_library import db
from icon_library.bootstrap import create_app
from icon_library.config import build_paths

from .support import insert_git_library


def make_app(tmp_path, monkeypatch, blocker=None):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    app = create_app(paths=paths)
    manager = app.extensions["icon_library"]["manager"]

    def fake_incremental(paths_, cancel_event, *, library_id, trigger, started_at,
                         set_phase=None):
        if blocker is not None:
            blocker.wait(timeout=30)
        return {"status": "success", "changed": False, "added": 0, "modified": 0, "deleted": 0}

    monkeypatch.setattr(
        "icon_library.sync.manager.engine.run_incremental_sync", fake_incremental
    )
    return app, manager


def test_sync_status_empty(tmp_path, monkeypatch):
    app, _manager = make_app(tmp_path, monkeypatch)
    resp = app.test_client().get("/api/sync/status")
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_sync_now_202_and_running_409(tmp_path, monkeypatch):
    app, manager = make_app(tmp_path, monkeypatch, blocker=threading.Event())
    paths = app.extensions["icon_library"]["paths"]
    insert_git_library(paths, auto_sync_enabled=0)
    client = app.test_client()

    resp = client.post("/api/libraries/L_aaaaaaaa/sync")
    assert resp.status_code == 202
    assert resp.get_json() == {"status": "starting"}

    resp = client.post("/api/libraries/L_aaaaaaaa/sync")
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "sync_already_running"

    resp = client.get("/api/sync/status")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body == [
        {
            "library_id": "L_aaaaaaaa",
            "source_url": None,
            "phase": "resolving",
            "queued": False,
            "error": None,
        }
    ]
    for task in manager._tasks.values():
        task.cancel_event.set()


def test_sync_now_missing_library_404(tmp_path, monkeypatch):
    app, _manager = make_app(tmp_path, monkeypatch)
    resp = app.test_client().post("/api/libraries/L_99999999/sync")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "library_not_found"


def test_sync_stream_sends_snapshot_then_events(tmp_path, monkeypatch):
    """SSE 端点：连接时补发当前状态快照，随后按阶段变化推送（PRD 13.4）。"""
    app, manager = make_app(tmp_path, monkeypatch, blocker=threading.Event())
    paths = app.extensions["icon_library"]["paths"]
    insert_git_library(paths, auto_sync_enabled=0)
    client = app.test_client()

    resp = client.post("/api/libraries/L_aaaaaaaa/sync")
    assert resp.status_code == 202

    stream = client.get("/api/sync/stream", buffered=False)
    assert stream.status_code == 200
    assert stream.mimetype == "text/event-stream"
    assert stream.headers.get("Cache-Control") == "no-store"

    chunks = []
    for chunk in stream.response:
        chunks.append(chunk.decode("utf-8"))
        if len(chunks) >= 2:
            break
    stream.close()
    text = "".join(chunks)
    assert "event: phase" in text
    assert '"phase": "resolving"' in text
    assert '"library_id": "L_aaaaaaaa"' in text
    for task in manager._tasks.values():
        task.cancel_event.set()


def test_sync_stream_auth_guarded(tmp_path, monkeypatch):
    """SSE 端点受现有页面认证语义保护：启用密码且未登录时返回 401。"""
    app, manager = make_app(tmp_path, monkeypatch)
    client = app.test_client()
    assert client.post(
        "/api/settings/password", json={"new_password": "secret-pass"}
    ).status_code == 200
    client = app.test_client()
    stream = client.get("/api/sync/stream", buffered=False)
    assert stream.status_code == 401
    assert stream.get_json()["error"]["code"] == "unauthorized"
    for task in manager._tasks.values():
        task.cancel_event.set()


def test_sync_cancel_204_and_not_running_409(tmp_path, monkeypatch):
    app, manager = make_app(tmp_path, monkeypatch, blocker=threading.Event())
    paths = app.extensions["icon_library"]["paths"]
    insert_git_library(paths, auto_sync_enabled=0)
    client = app.test_client()

    # 无任务时取消 → 409
    resp = client.post("/api/libraries/L_aaaaaaaa/sync/cancel")
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "sync_not_running"

    assert client.post("/api/libraries/L_aaaaaaaa/sync").status_code == 202
    assert client.post("/api/libraries/L_aaaaaaaa/sync/cancel").status_code == 204
    for task in manager._tasks.values():
        task.cancel_event.set()


def test_cancelled_task_writes_no_record(tmp_path, monkeypatch):
    app, manager = make_app(tmp_path, monkeypatch, blocker=threading.Event())
    paths = app.extensions["icon_library"]["paths"]
    insert_git_library(paths, auto_sync_enabled=0)
    client = app.test_client()
    client.post("/api/libraries/L_aaaaaaaa/sync")
    client.post("/api/libraries/L_aaaaaaaa/sync/cancel")
    for task in manager._tasks.values():
        task.cancel_event.set()
    deadline = __import__("time").time() + 10
    while __import__("time").time() < deadline:
        if all(t.finished_at is not None for t in manager._tasks.values()):
            break
        __import__("time").sleep(0.02)
    with db.connect(paths) as conn:
        assert conn.execute("SELECT COUNT(*) c FROM sync_record").fetchone()["c"] == 0
