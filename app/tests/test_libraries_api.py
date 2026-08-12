"""Libraries 管理 API 测试（PRD 8.1、13.2、13.5）。"""

import threading
import time

from icon_library import db
from icon_library.bootstrap import create_app
from icon_library.config import build_paths

from .support import (
    insert_git_library,
    png_bytes,
    preallocate_library,
    write_upload_file,
)


def make_client(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    return create_app(paths=paths).test_client(), paths


def insert_library_row(paths, **kwargs):
    insert_git_library(paths, **kwargs)


def wait_finished(manager, key, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        tasks = {t.key: t for t in manager._tasks.values()}
        task = tasks.get(key)
        if task is not None and task.finished_at is not None:
            return task
        time.sleep(0.02)
    raise AssertionError(f"任务未在 {timeout}s 内完成: {key}")


def test_add_library_invalid_url_400(tmp_path):
    client, _paths = make_client(tmp_path)
    for url in ("file:///tmp/repo", "git://github.com/x/repo", "ssh://git@github.com/x/repo",
                "https://", "", None):
        resp = client.post("/api/libraries", json={"source_url": url})
        assert resp.status_code == 400, url
        assert resp.get_json()["error"]["code"] == "library_url_invalid"


def test_add_library_starts_background_sync(tmp_path, monkeypatch):
    app, manager = create_app_under_test(tmp_path, monkeypatch, blocker=None)
    client = app.test_client()
    resp = client.post(
        "/api/libraries",
        json={"source_url": "https://github.com/example/repo.git",
              "sync_dirs": ["svg", "png"]},
    )
    assert resp.status_code == 202
    body = resp.get_json()
    assert body["status"] == "starting"
    assert body["source_url"] == "https://github.com/example/repo"
    finished = wait_finished(manager, body["library_id"])
    assert finished.phase == "done"
    assert finished.sync_dirs == ["svg", "png"]


def test_hd_icons_preset_row_auto_sync_default_and_toggle(tmp_path):
    """系统预分配 HD-Icons 行：auto_sync_enabled 默认 0，开关 PATCH 行生效。"""
    client, _paths = make_client(tmp_path)

    def preset():
        body = client.get("/api/libraries").get_json()
        return next(
            item for item in body
            if item["source_url"] == "https://github.com/xushier/HD-Icons"
        )

    item = preset()
    assert item["sync_status"] == "pending"
    assert item["auto_sync_enabled"] is False
    assert item["icon_count"] == 0
    assert client.patch(
        "/api/libraries/" + item["library_id"],
        json={"auto_sync_enabled": True},
    ).status_code == 204
    assert preset()["auto_sync_enabled"] is True


def test_add_library_duplicate_409(tmp_path, monkeypatch):
    app, manager = create_app_under_test(tmp_path, monkeypatch, blocker=None)
    client = app.test_client()
    url = "https://github.com/example/repo"
    assert client.post(
        "/api/libraries", json={"source_url": url, "sync_dirs": ["svg"]}
    ).status_code == 202
    resp = client.post(
        "/api/libraries", json={"source_url": url, "sync_dirs": ["svg"]}
    )
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "library_exists"


def test_add_library_existing_409(tmp_path, monkeypatch):
    app, _manager = create_app_under_test(tmp_path, monkeypatch, blocker=None)
    client = app.test_client()
    paths = app.extensions["icon_library"]["paths"]
    insert_library_row(
        paths, library_id="L_aaaaaaaa", source_url="https://example.com/repo",
        directory_name="repo",
    )
    resp = client.post(
        "/api/libraries",
        json={"source_url": "https://example.com/repo.git", "sync_dirs": ["svg"]},
    )
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "library_exists"


def test_list_libraries_excludes_upload(tmp_path):
    client, paths = make_client(tmp_path)
    write_upload_file(paths, "a.png", png_bytes())
    insert_library_row(
        paths, library_id="L_aaaaaaaa", source_url="https://example.com/a",
        directory_name="a",
    )
    insert_library_row(
        paths, library_id="L_bbbbbbbb", source_url="https://example.com/b",
        directory_name="b",
    )
    resp = client.get("/api/libraries")
    assert resp.status_code == 200
    body = resp.get_json()
    ids = [item["library_id"] for item in body]
    assert ids[:2] == ["L_aaaaaaaa", "L_bbbbbbbb"]
    assert len(ids) == 3
    assert any(
        item["source_url"] == "https://github.com/xushier/HD-Icons"
        for item in body
    )
    assert all(item["source_type"] == "git" for item in body)
    assert all(item["icon_count"] == 0 for item in body)
    assert all(item["sync_phase"] is None for item in body)


def test_bootstrap_preallocates_hd_icons_row(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.get("/api/libraries")
    assert resp.status_code == 200
    body = resp.get_json()
    hd = [item for item in body
          if item["source_url"] == "https://github.com/xushier/HD-Icons"]
    assert len(hd) == 1
    item = hd[0]
    assert item["display_name"] == "HD-Icons"
    assert item["sync_status"] == "pending"
    assert item["auto_sync_enabled"] is False
    assert item["icon_count"] == 0
    assert item["last_successful_sync_at"] is None


def test_hd_icons_preset_row_switch_persists(tmp_path):
    client, _paths = make_client(tmp_path)

    def preset():
        body = client.get("/api/libraries").get_json()
        return next(
            item for item in body
            if item["source_url"] == "https://github.com/xushier/HD-Icons"
        )

    assert client.patch(
        "/api/libraries/" + preset()["library_id"],
        json={"auto_sync_enabled": True},
    ).status_code == 204
    assert preset()["auto_sync_enabled"] is True


def test_patch_library_auto_sync_toggle(tmp_path):
    client, paths = make_client(tmp_path)
    insert_library_row(
        paths, library_id="L_aaaaaaaa", source_url="https://example.com/a",
        directory_name="a",
    )
    assert client.patch(
        "/api/libraries/L_aaaaaaaa", json={"auto_sync_enabled": True}
    ).status_code == 204
    with db.connect(paths) as conn:
        assert conn.execute(
            "SELECT auto_sync_enabled FROM library WHERE library_id='L_aaaaaaaa'"
        ).fetchone()[0] == 1
    assert client.patch(
        "/api/libraries/L_aaaaaaaa", json={"auto_sync_enabled": False}
    ).status_code == 204
    with db.connect(paths) as conn:
        assert conn.execute(
            "SELECT auto_sync_enabled FROM library WHERE library_id='L_aaaaaaaa'"
        ).fetchone()[0] == 0


def test_patch_library_auto_sync_validation(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.patch("/api/libraries/L_aaaaaaaa", json={})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "missing_field"
    resp = client.patch(
        "/api/libraries/L_aaaaaaaa", json={"auto_sync_enabled": "yes"}
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_field"
    resp = client.patch("/api/libraries/L_99999999", json={"auto_sync_enabled": True})
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "library_not_found"


def test_patch_library_display_name_rename(tmp_path):
    client, paths = make_client(tmp_path)
    insert_library_row(
        paths, library_id="L_aaaaaaaa", source_url="https://example.com/a",
        directory_name="a",
    )
    assert client.patch(
        "/api/libraries/L_aaaaaaaa", json={"display_name": "  我的图标库  "}
    ).status_code == 204
    body = client.get("/api/libraries/L_aaaaaaaa").get_json()
    assert body["display_name"] == "我的图标库"
    assert body["original_name"] != "我的图标库"


def test_patch_library_display_name_conflict_409(tmp_path):
    client, paths = make_client(tmp_path)
    insert_library_row(
        paths, library_id="L_aaaaaaaa", source_url="https://example.com/a",
        directory_name="a", display_name="A库",
    )
    insert_library_row(
        paths, library_id="L_bbbbbbbb", source_url="https://example.com/b",
        directory_name="b",
    )
    resp = client.patch(
        "/api/libraries/L_bbbbbbbb", json={"display_name": "a库"}
    )
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "conflict_name_exists"
    assert client.patch(
        "/api/libraries/L_bbbbbbbb", json={"display_name": "B库"}
    ).status_code == 204


def test_patch_library_display_name_validation(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.patch("/api/libraries/L_aaaaaaaa", json={"display_name": "  "})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_display_name"
    resp = client.patch(
        "/api/libraries/L_aaaaaaaa", json={"display_name": 123}
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_display_name"
    resp = client.patch(
        "/api/libraries/L_aaaaaaaa", json={"display_name": "x", "bogus": 1}
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "unknown_field"


def test_patch_pending_display_name_rejected(tmp_path):
    client, _paths = make_client(tmp_path)
    body = client.get("/api/libraries").get_json()
    hd = next(
        item for item in body
        if item["source_url"] == "https://github.com/xushier/HD-Icons"
    )
    assert hd["sync_status"] == "pending"
    resp = client.patch(
        "/api/libraries/" + hd["library_id"], json={"display_name": "My Icons"}
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_field"


def test_list_libraries_has_single_hd_icons_row(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.get("/api/libraries")
    body = resp.get_json()
    hd = [item for item in body
          if item["source_url"] == "https://github.com/xushier/HD-Icons"]
    assert len(hd) == 1
    assert all(item.get("preset") is not True for item in body)


def test_delete_hd_icons_reallocates_preset_row(tmp_path):
    client, _paths = make_client(tmp_path)
    body = client.get("/api/libraries").get_json()
    hd = next(
        item for item in body
        if item["source_url"] == "https://github.com/xushier/HD-Icons"
    )
    old_id = hd["library_id"]
    assert client.delete("/api/libraries/" + old_id).status_code == 204
    resp = client.get("/api/libraries")
    body2 = resp.get_json()
    hd2 = [item for item in body2
           if item["source_url"] == "https://github.com/xushier/HD-Icons"]
    assert len(hd2) == 1
    assert hd2[0]["library_id"] != old_id
    assert hd2[0]["sync_status"] == "pending"


def test_get_library_detail_with_records(tmp_path):
    client, paths = make_client(tmp_path)
    insert_library_row(
        paths, library_id="L_aaaaaaaa", source_url="https://example.com/a",
        directory_name="a", auto_sync_enabled=1,
    )
    with db.connect(paths) as conn:
        conn.execute(
            "INSERT INTO sync_record (library_id, trigger, status, started_at,"
            " finished_at, observed_remote_revision, added_count, modified_count,"
            " deleted_count, error_summary)"
            " VALUES ('L_aaaaaaaa', 'auto', 'success', 1, 2, 'a'*40, 0, 0, 0, NULL)"
        )
    resp = client.get("/api/libraries/L_aaaaaaaa")
    assert resp.status_code == 200
    item = resp.get_json()
    assert item["library_id"] == "L_aaaaaaaa"
    assert item["source_url"] == "https://example.com/a"
    assert item["auto_sync_enabled"] == 1
    assert item["icon_count"] == 0
    assert [r["status"] for r in item["sync_records"]] == ["success"]


def test_get_library_not_found_404(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.get("/api/libraries/L_99999999")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "library_not_found"


def test_get_library_invalid_id_400(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.get("/api/libraries/not-an-id")
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_library_id"


def test_delete_library_cleans_data_and_directory(tmp_path):
    client, paths = make_client(tmp_path)
    insert_library_row(
        paths, library_id="L_aaaaaaaa", source_url="https://example.com/a",
        directory_name="repo-a",
    )
    with db.connect(paths) as conn:
        conn.execute(
            "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
            " content_hash, source_status, user_status)"
            " VALUES ('I_11111111', 'L_aaaaaaaa', 'a.png', 'a.png',"
            " '%s', 'alive', 'alive')" % ("a" * 64)
        )
    target = paths.icons_dir / "libraries" / "repo-a" / "a.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(png_bytes())
    thumbnail = paths.thumbnails_dir / "I_11111111.webp"
    thumbnail.write_bytes(b"webp")

    resp = client.delete("/api/libraries/L_aaaaaaaa")
    assert resp.status_code == 204
    assert client.get("/api/libraries/L_aaaaaaaa").status_code == 404
    assert not (paths.icons_dir / "libraries" / "repo-a").exists()
    assert not thumbnail.exists()


def test_delete_library_running_409(tmp_path, monkeypatch):
    app, manager = create_app_under_test(tmp_path, monkeypatch, blocker=threading.Event())
    client = app.test_client()
    paths = app.extensions["icon_library"]["paths"]
    insert_library_row(
        paths, library_id="L_aaaaaaaa", source_url="https://example.com/a",
        directory_name="a",
    )
    client.post("/api/libraries/L_aaaaaaaa/sync")
    resp = client.delete("/api/libraries/L_aaaaaaaa")
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "sync_in_progress"
    for task in manager._tasks.values():
        task.cancel_event.set()


def test_delete_library_with_publish_journal_409(tmp_path):
    client, paths = make_client(tmp_path)
    insert_library_row(
        paths, library_id="L_aaaaaaaa", source_url="https://example.com/a",
        directory_name="a",
    )
    with db.connect(paths) as conn:
        conn.execute(
            "INSERT INTO sync_publish_journal (phase, operation_kind,"
            " target_library_id, old_remote_revision, new_remote_revision,"
            " created_at) VALUES ('preparing', 'incremental',"
            " 'L_aaaaaaaa', 'a'*40, 'b'*40, 1)"
        )
    resp = client.delete("/api/libraries/L_aaaaaaaa")
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "library_publish_in_progress"
    assert client.get("/api/libraries/L_aaaaaaaa").status_code == 200


def create_app_under_test(tmp_path, monkeypatch, blocker):
    """构造 app 并替换同步引擎：blocker 为 None 立即成功，否则阻塞在事件上。"""
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    app = create_app(paths=paths)
    manager = app.extensions["icon_library"]["manager"]

    def fake_initial(paths_, cancel_event, *, library_id, source_url, branch,
                     auto_sync_enabled, started_at, set_phase=None,
                     sync_dirs=None):
        if blocker is not None:
            blocker.wait(timeout=30)
        return {"status": "success", "library_id": library_id, "changed": True}

    def fake_incremental(paths_, cancel_event, *, library_id, trigger, started_at,
                         set_phase=None):
        if blocker is not None:
            blocker.wait(timeout=30)
        return {"status": "success", "changed": False, "added": 0, "modified": 0, "deleted": 0}

    monkeypatch.setattr(
        "icon_library.sync.manager.engine.run_initial_sync", fake_initial
    )
    monkeypatch.setattr(
        "icon_library.sync.manager.engine.run_incremental_sync", fake_incremental
    )
    return app, manager


def test_pending_library_retry_via_sync(tmp_path, monkeypatch):
    """pending 行重试：POST /sync 以首次同步任务重跑（PRD 8.1.1）。"""
    app, manager = create_app_under_test(tmp_path, monkeypatch, blocker=None)
    client = app.test_client()
    paths = app.extensions["icon_library"]["paths"]
    library_id = preallocate_library(
        paths, "https://github.com/example/repo", branch=None,
        auto_sync_enabled=1, sync_dirs=["svg"],
    )
    resp = client.post("/api/libraries/" + library_id + "/sync")
    assert resp.status_code == 202
    finished = wait_finished(manager, library_id)
    assert finished.phase == "done"
    assert finished.kind == "initial"
    assert finished.sync_dirs == ["svg"]


def test_pending_library_sync_without_dirs_400(tmp_path):
    """pending 行未选同步目录时 POST /sync 返回 400（HD-Icons 需先选目录）。"""
    client, _paths = make_client(tmp_path)
    body = client.get("/api/libraries").get_json()
    hd = next(
        item for item in body
        if item["source_url"] == "https://github.com/xushier/HD-Icons"
    )
    resp = client.post("/api/libraries/" + hd["library_id"] + "/sync")
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "sync_dirs_required"


def test_hd_icons_pick_dirs_then_sync(tmp_path, monkeypatch):
    """HD-Icons 预分配行：PATCH add_dirs 选目录后 POST /sync 触发首次同步。"""
    app, manager = create_app_under_test(tmp_path, monkeypatch, blocker=None)
    client = app.test_client()
    body = client.get("/api/libraries").get_json()
    hd = next(
        item for item in body
        if item["source_url"] == "https://github.com/xushier/HD-Icons"
    )
    assert client.patch(
        "/api/libraries/" + hd["library_id"], json={"add_dirs": ["svg"]}
    ).status_code == 204
    assert client.post(
        "/api/libraries/" + hd["library_id"] + "/sync"
    ).status_code == 202
    finished = wait_finished(manager, hd["library_id"])
    assert finished.kind == "initial"
    assert finished.sync_dirs == ["svg"]


def test_remote_dirs_lists_top_level_directories(tmp_path, monkeypatch):
    client, _paths = make_client(tmp_path)

    def fake_list(source_url, branch=None):
        assert source_url == "https://github.com/example/repo"
        assert branch is None
        return "main", ["brands", "docs", "svg"]

    monkeypatch.setattr(
        "icon_library.api.libraries.engine.list_remote_top_dirs", fake_list
    )
    resp = client.post(
        "/api/libraries/remote-dirs",
        json={"source_url": "https://github.com/example/repo.git"},
    )
    assert resp.status_code == 200
    assert resp.get_json() == {
        "directories": ["brands", "docs", "svg"],
        "branch": "main",
    }


def test_remote_dirs_invalid_url_400(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.post(
        "/api/libraries/remote-dirs",
        json={"source_url": "file:///tmp/repo"},
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "library_url_invalid"


def test_remote_dirs_remote_error_400(tmp_path, monkeypatch):
    from icon_library.sync import engine

    client, _paths = make_client(tmp_path)

    def fail(source_url, branch=None):
        raise engine.GitCommandError("sync_repository_not_found", "仓库不可达")

    monkeypatch.setattr(
        "icon_library.api.libraries.engine.list_remote_top_dirs", fail
    )
    resp = client.post(
        "/api/libraries/remote-dirs",
        json={"source_url": "https://github.com/example/repo"},
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "sync_repository_not_found"


def test_add_library_sync_dirs_validation(tmp_path, monkeypatch):
    app, manager = create_app_under_test(tmp_path, monkeypatch, blocker=None)
    client = app.test_client()
    url = "https://github.com/example/repo"
    for bad in (None, [], ["a/b"], [""], [123], [".", ".."]):
        resp = client.post(
            "/api/libraries", json={"source_url": url, "sync_dirs": bad}
        )
        assert resp.status_code == 400, bad
        assert resp.get_json()["error"]["code"] == "invalid_sync_dirs"
    resp = client.post(
        "/api/libraries",
        json={"source_url": url, "sync_dirs": ["svg", "svg", "png"]},
    )
    assert resp.status_code == 202
    tasks = {t.key: t for t in manager._tasks.values()}
    assert list(tasks.values())[0].sync_dirs == ["svg", "png"]


def test_patch_library_add_dirs(tmp_path):
    client, paths = make_client(tmp_path)
    insert_library_row(
        paths, library_id="L_aaaaaaaa", source_url="https://example.com/a",
        directory_name="a",
    )
    assert client.patch(
        "/api/libraries/L_aaaaaaaa", json={"add_dirs": ["svg", "svg", "png"]}
    ).status_code == 204
    body = client.get("/api/libraries/L_aaaaaaaa").get_json()
    assert body["sync_dirs"] == ["svg", "png"]
    assert client.patch(
        "/api/libraries/L_aaaaaaaa", json={"add_dirs": ["png", "brands"]}
    ).status_code == 204
    body = client.get("/api/libraries/L_aaaaaaaa").get_json()
    assert body["sync_dirs"] == ["svg", "png", "brands"]


def test_patch_library_add_dirs_validation(tmp_path):
    client, paths = make_client(tmp_path)
    insert_library_row(
        paths, library_id="L_aaaaaaaa", source_url="https://example.com/a",
        directory_name="a",
    )
    for bad in ([], ["a/b"], [""], [123]):
        resp = client.patch(
            "/api/libraries/L_aaaaaaaa", json={"add_dirs": bad}
        )
        assert resp.status_code == 400, bad
        assert resp.get_json()["error"]["code"] == "invalid_sync_dirs"
    body = client.get("/api/libraries").get_json()
    hd = next(
        item for item in body
        if item["source_url"] == "https://github.com/xushier/HD-Icons"
    )
    assert client.patch(
        "/api/libraries/" + hd["library_id"], json={"add_dirs": ["svg"]}
    ).status_code == 204
