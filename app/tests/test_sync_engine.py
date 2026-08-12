"""同步引擎集成测试：本地 git fixture 的首次/增量/无变化/失败/取消（PRD 8.5）。"""

import threading

import pytest

from icon_library import db
from icon_library.sync import publish
from icon_library.sync import engine as _engine
from icon_library.sync.engine import SyncError, run_incremental_sync


def run_initial_sync(paths, cancel_event, *, source_url, branch,
                     auto_sync_enabled=1, started_at=None, set_phase=None,
                     sync_dirs=None, library_id=None):
    """测试包装：自动预分配 Library 行后调用引擎首次同步（PRD 8.1.1）。"""
    if started_at is None:
        started_at = start()
    if library_id is None:
        library_id = preallocate_library(
            paths, source_url, branch,
            auto_sync_enabled=auto_sync_enabled, sync_dirs=sync_dirs or [],
        )
    return _engine.run_initial_sync(
        paths, cancel_event, library_id=library_id, source_url=source_url,
        branch=branch, auto_sync_enabled=auto_sync_enabled,
        started_at=started_at, set_phase=set_phase, sync_dirs=sync_dirs,
    )
from icon_library.sync.git import SyncCancelled

from .support import (
    git_url,
    head_revision,
    make_git_source,
    make_paths,
    png_bytes,
    preallocate_library,
    remove_git_files,
    svg_bytes,
    write_git_files,
)

TEXT = b"not an icon"


def start():
    return 1700000000


def test_first_sync_success(tmp_path):
    repo = make_git_source(tmp_path, files={
        "brands/docker.png": png_bytes(),
        "a.txt": TEXT,
        "brands/skip.txt": TEXT,
    })
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    assert result["status"] == "success"
    assert result["added"] == 1 and result["changed"] is True

    conn = db.connect(paths)
    library = conn.execute(
        "SELECT * FROM library WHERE library_id=?", (result["library_id"],)
    ).fetchone()
    assert library["source_type"] == "git"
    assert library["tracked_branch"] == "main"
    assert library["auto_sync_enabled"] == 1
    assert library["last_remote_revision"] == head_revision(repo)
    icons = conn.execute(
        "SELECT i.icon_id, i.original_name, l.source_path, l.source_blob_id"
        " FROM icon i JOIN icon_location l"
        "   ON l.icon_id=i.icon_id AND l.library_id=i.library_id"
        " WHERE i.library_id=?", (result["library_id"],)
    ).fetchall()
    assert [i["original_name"] for i in icons] == ["docker.png"]
    record = conn.execute("SELECT * FROM sync_record").fetchone()
    assert record["status"] == "success"
    assert record["added_count"] == 1
    assert conn.execute(
        "SELECT COUNT(*) c FROM sync_publish_journal"
    ).fetchone()["c"] == 0
    conn.close()

    directory = paths.icons_dir / "libraries" / library["directory_name"]
    assert (directory / "brands" / "docker.png").is_file()
    assert (directory / "ICON_REPOSITORY_LIBRARY_IDENTITY.json").is_file()
    assert not (directory / "a.txt").exists()
    assert len(list(paths.thumbnails_dir.glob("*.webp"))) == 1


def test_first_sync_svg_thumbnail_generated(tmp_path, monkeypatch):
    """SVG 走正式路径栅格化生成缩略图（无扩展名临时文件不误走 PIL）。"""
    from PIL import Image

    from icon_library import thumbnails

    def fake_rasterize(source):
        return Image.new("RGBA", (8, 8), (0, 0, 0, 255))

    monkeypatch.setattr(thumbnails, "_rasterize_svg", fake_rasterize)
    repo = make_git_source(tmp_path, files={"brands/docker.svg": svg_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    assert result["status"] == "success"
    assert result["added"] == 1
    assert len(list(paths.thumbnails_dir.glob("*.webp"))) == 1


def test_first_sync_stores_passed_auto_sync_enabled(tmp_path):
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=0, started_at=start(),
    )
    conn = db.connect(paths)
    library = conn.execute(
        "SELECT auto_sync_enabled FROM library WHERE library_id=?",
        (result["library_id"],),
    ).fetchone()
    conn.close()
    assert library["auto_sync_enabled"] == 0


def test_first_sync_reports_phases(tmp_path):
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    phases = []
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
        set_phase=phases.append,
    )
    assert result["status"] == "success"
    expected = ["resolving", "cloning", "parsing", "downloading", "publishing"]
    seen = [phase for phase in expected if phase in phases]
    assert seen == expected


def test_incremental_sync_reports_phases(tmp_path):
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    first = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    write_git_files(repo, {"brands/b.png": png_bytes()})
    phases = []
    result = run_incremental_sync(
        paths, threading.Event(), library_id=first["library_id"],
        trigger="manual", started_at=start(), set_phase=phases.append,
    )
    assert result["changed"] is True
    expected = ["resolving", "cloning", "parsing", "downloading", "publishing"]
    seen = [phase for phase in expected if phase in phases]
    assert seen == expected


def test_first_sync_branch_explicit(tmp_path):
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    write_git_files(repo, {"brands/b.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch="main",
        auto_sync_enabled=1, started_at=start(),
    )
    assert result["added"] == 2


def test_first_sync_rejects_identity_file(tmp_path):
    repo = make_git_source(tmp_path, files={
        "ICON_REPOSITORY_LIBRARY_IDENTITY.json": b"{}",
        "brands/a.png": png_bytes(),
    })
    paths = make_paths(tmp_path)
    with pytest.raises(SyncError) as exc:
        run_initial_sync(
            paths, threading.Event(), source_url=git_url(repo), branch=None,
            auto_sync_enabled=1, started_at=start(),
        )
    assert exc.value.code == "library_identity_conflict"
    _assert_no_dirty_data(paths)


def test_first_sync_unsupported_partial_clone(tmp_path):
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()}, allow_filter=False)
    paths = make_paths(tmp_path)
    with pytest.raises(SyncError) as exc:
        run_initial_sync(
            paths, threading.Event(), source_url=git_url(repo), branch=None,
            auto_sync_enabled=1, started_at=start(),
        )
    assert exc.value.code == "sync_unsupported_partial_clone"
    _assert_no_dirty_data(paths)


def test_first_sync_no_icons(tmp_path):
    repo = make_git_source(tmp_path, files={"readme.txt": TEXT})
    paths = make_paths(tmp_path)
    with pytest.raises(SyncError) as exc:
        run_initial_sync(
            paths, threading.Event(), source_url=git_url(repo), branch=None,
            auto_sync_enabled=1, started_at=start(),
        )
    assert exc.value.code == "sync_no_icons"
    _assert_no_dirty_data(paths)


def test_first_sync_invalid_url_no_dirty_data(tmp_path):
    paths = make_paths(tmp_path)
    with pytest.raises(SyncError) as exc:
        run_initial_sync(
            paths, threading.Event(),
            source_url="file:///tmp/does-not-exist-repo-xyz",
            branch=None, auto_sync_enabled=1, started_at=start(),
        )
    assert exc.value.code == "sync_repository_not_found"
    _assert_no_dirty_data(paths)


def test_first_sync_failure_writes_failed_record_and_notification(tmp_path):
    """首次同步失败：预分配行保留 pending，写 failed sync_record 与 sync_failed
    通知（含堆栈 detail），供「初始化失败 · 可重试」展示（PRD 8.1.1）。"""
    repo = make_git_source(tmp_path, files={"readme.txt": TEXT})
    paths = make_paths(tmp_path)
    with pytest.raises(SyncError) as exc:
        run_initial_sync(
            paths, threading.Event(), source_url=git_url(repo), branch=None,
            auto_sync_enabled=1, started_at=start(),
        )
    assert exc.value.code == "sync_no_icons"
    conn = db.connect(paths)
    library = conn.execute(
        "SELECT * FROM library WHERE source_type='git'"
    ).fetchone()
    assert library["sync_status"] == "pending"
    assert library["directory_name"] is None
    record = conn.execute(
        "SELECT status, error_summary FROM sync_record"
        " ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert record["status"] == "failed"
    assert record["error_summary"] is not None
    notification = conn.execute(
        "SELECT kind, library_id, library_name, detail"
        " FROM notification ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert notification["kind"] == "sync_failed"
    assert notification["library_id"] == library["library_id"]
    assert notification["library_name"] == "src"
    assert "Traceback" in notification["detail"]
    conn.close()
    _assert_no_dirty_data(paths)


def test_incremental_no_change(tmp_path):
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    revision = head_revision(repo)

    result2 = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="auto",
        started_at=start(),
    )
    assert result2["changed"] is False
    conn = db.connect(paths)
    records = conn.execute(
        "SELECT trigger, status, added_count, modified_count, deleted_count"
        " FROM sync_record ORDER BY id"
    ).fetchall()
    assert [r["status"] for r in records] == ["success", "success"]
    assert records[0]["trigger"] == "manual"
    assert records[1]["trigger"] == "auto"
    assert records[1]["added_count"] == 0
    library = conn.execute(
        "SELECT last_remote_revision, last_successful_sync_at FROM library"
        " WHERE library_id=?", (library_id,)
    ).fetchone()
    assert library["last_remote_revision"] == revision
    assert library["last_successful_sync_at"] is not None
    conn.close()


def test_incremental_create_replace_remote_deleted(tmp_path):
    repo = make_git_source(tmp_path, files={
        "brands/docker.png": png_bytes(),
        "brands/a.png": png_bytes(),
    })
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    conn = db.connect(paths)
    original = {
        row["original_name"]: row["icon_id"]
        for row in conn.execute(
            "SELECT original_name, icon_id FROM icon WHERE library_id=?",
            (library_id,),
        )
    }
    conn.close()

    write_git_files(repo, {"brands/docker.png": png_bytes((4, 4), (1, 2, 3, 255)),
                           "brands/b.png": png_bytes()})
    remove_git_files(repo, ["brands/a.png"])

    result2 = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="manual",
        started_at=start(),
    )
    assert result2["added"] == 1
    assert result2["modified"] == 1
    assert result2["deleted"] == 1

    conn = db.connect(paths)
    icons = {
        row["original_name"]: row
        for row in conn.execute(
            "SELECT icon_id, original_name, content_hash, source_status"
            " FROM icon WHERE library_id=?", (library_id,)
        )
    }
    assert icons["docker.png"]["icon_id"] == original["docker.png"]  # 保留 icon_id
    assert icons["docker.png"]["source_status"] == "alive"
    assert "b.png" in icons and icons["b.png"]["source_status"] == "alive"
    assert icons["a.png"]["source_status"] == "deleted"  # 远端先删，保留记录
    records = conn.execute(
        "SELECT status, added_count, modified_count, deleted_count"
        " FROM sync_record ORDER BY id"
    ).fetchall()
    assert records[-1]["status"] == "success"
    assert (records[-1]["added_count"], records[-1]["modified_count"],
            records[-1]["deleted_count"]) == (1, 1, 1)
    conn.close()

    directory = paths.icons_dir / "libraries" / "src"
    assert (directory / "brands" / "docker.png").is_file()
    assert (directory / "brands" / "b.png").is_file()
    assert (directory / "brands" / "a.png").exists()  # 远端删除仅置状态，不物理删除（批次 6）


def test_incremental_empty_plan_advances_revision(tmp_path):
    """远端仅变更非图标文件：success 零计数并推进基线，避免重复扫描。"""
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    revision = write_git_files(repo, {"readme.txt": b"update"})

    result2 = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="auto",
        started_at=start(),
    )
    assert result2["changed"] is False
    conn = db.connect(paths)
    library = conn.execute(
        "SELECT last_remote_revision FROM library WHERE library_id=?",
        (library_id,),
    ).fetchone()
    assert library["last_remote_revision"] == revision
    conn.close()


def test_incremental_failure_writes_failed_record_and_notification(tmp_path):
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    repo.rename(repo.parent / "src-moved")  # 远端不可访问

    with pytest.raises(SyncError):
        run_incremental_sync(
            paths, threading.Event(), library_id=library_id, trigger="auto",
            started_at=start(),
        )
    conn = db.connect(paths)
    record = conn.execute(
        "SELECT status, error_summary FROM sync_record ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert record["status"] == "failed"
    assert record["error_summary"]
    notification = conn.execute(
        "SELECT kind, library_id FROM notification ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert notification["kind"] == "sync_failed"
    assert notification["library_id"] == library_id
    conn.close()


def test_cancel_before_start_no_dirty_data(tmp_path):
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    event = threading.Event()
    event.set()
    with pytest.raises(SyncCancelled):
        run_initial_sync(
            paths, event, source_url=git_url(repo), branch=None,
            auto_sync_enabled=1, started_at=start(),
        )
    _assert_no_dirty_data(paths)


def test_cancel_during_publish_recovers_and_writes_cancelled(tmp_path, monkeypatch):
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    old_revision = head_revision(repo)
    write_git_files(repo, {"brands/b.png": png_bytes()})

    def fake_apply(paths, job_id, manifest, only_source_paths=None):
        raise SyncCancelled()

    monkeypatch.setattr(publish, "apply_manifest", fake_apply)
    with pytest.raises(SyncCancelled):
        run_incremental_sync(
            paths, threading.Event(), library_id=library_id, trigger="manual",
            started_at=start(),
        )
    monkeypatch.setattr(publish, "apply_manifest", publish.apply_manifest)

    conn = db.connect(paths)
    record = conn.execute(
        "SELECT status, error_summary FROM sync_record ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert record["status"] == "cancelled"
    assert conn.execute("SELECT COUNT(*) c FROM sync_publish_journal").fetchone()["c"] == 0
    assert not (paths.icons_dir / "libraries" / "src" / "brands" / "b.png").exists()
    library = conn.execute(
        "SELECT last_remote_revision FROM library WHERE library_id=?",
        (library_id,),
    ).fetchone()
    conn.close()
    assert library["last_remote_revision"] == old_revision


def test_ignore_matching_skips_download(tmp_path):
    """批次 5 Ignore 读边界：user_deleted Ignore 路径不被重新导入。"""
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    conn = db.connect(paths)
    icon = conn.execute(
        "SELECT icon_id FROM icon WHERE library_id=?", (library_id,)
    ).fetchone()
    conn.close()
    # 模拟批次 6 的用户删除：写入 user_deleted Ignore（保留 Icon/Location）
    from icon_library.transactions import transaction

    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO icon_ignore (library_id, source_path, source_blob_id,"
            " icon_id, reason, created_at)"
            " VALUES (?, 'brands/a.png',"
            " (SELECT source_blob_id FROM icon_location WHERE icon_id=?), ?,"
            " 'user_deleted', 1)",
            (library_id, icon["icon_id"], icon["icon_id"]),
        )

    # 远端内容变化但同路径已带 Ignore → 不下载、不更新（批次 6 处理冲突）
    write_git_files(repo, {"brands/a.png": png_bytes((5, 5), (9, 9, 9, 255))})
    result2 = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="manual",
        started_at=start(),
    )
    assert result2["modified"] == 0
    conn = db.connect(paths)
    row = conn.execute(
        "SELECT content_hash FROM icon WHERE icon_id=?", (icon["icon_id"],)
    ).fetchone()
    from icon_library.content import sha256_file
    import tempfile as _tempfile
    with _tempfile.NamedTemporaryFile() as f:
        f.write(png_bytes())
        f.flush()
        expected = sha256_file(f.name)
    assert row["content_hash"] == expected
    conn.close()


def _assert_no_dirty_data(paths):
    """首次同步失败/取消：无 ready 正式行、无图标、无发布日志、无磁盘图标。

    预分配行（pending）与 failed/cancelled `sync_record` 保留（PRD 8.1.1）。
    """
    conn = db.connect(paths)
    assert conn.execute(
        "SELECT COUNT(*) c FROM library"
        " WHERE source_type='git' AND sync_status='ready'"
    ).fetchone()["c"] == 0
    assert conn.execute("SELECT COUNT(*) c FROM icon").fetchone()["c"] == 0
    assert conn.execute(
        "SELECT COUNT(*) c FROM sync_publish_journal"
    ).fetchone()["c"] == 0
    conn.close()
    assert not any(paths.icons_dir.rglob("*.png"))


# ---- 批次 6：状态、Ignore 与路径复用冲突 ----

def _icon_id(paths, library_id, source_path="brands/a.png"):
    conn = db.connect(paths)
    try:
        return conn.execute(
            "SELECT icon_id FROM icon_location"
            " WHERE library_id=? AND source_path=?",
            (library_id, source_path),
        ).fetchone()["icon_id"]
    finally:
        conn.close()


def _newer_png():
    return png_bytes((4, 4), (9, 9, 9, 255))


def _make_conflict(paths, repo, library_id, icon_id):
    """构造开放冲突：用户删除图标后远端同路径内容变化并同步检测。"""
    from icon_library.libraries.icons import delete_git_icon

    delete_git_icon(paths, library_id, icon_id)
    write_git_files(repo, {"brands/a.png": _newer_png()})
    result = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="manual",
        started_at=start(),
    )
    assert result["status"] == "conflict"
    conn = db.connect(paths)
    try:
        return conn.execute(
            "SELECT * FROM icon_sync_conflict WHERE library_id=?", (library_id,)
        ).fetchone()
    finally:
        conn.close()


def test_user_delete_then_same_blob_not_restored(tmp_path):
    from icon_library.libraries.icons import delete_git_icon

    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    icon_id = _icon_id(paths, library_id)
    file_path = paths.icons_dir / "libraries" / "src" / "brands" / "a.png"
    assert file_path.is_file()

    delete_git_icon(paths, library_id, icon_id)
    assert not file_path.exists()
    conn = db.connect(paths)
    row = conn.execute(
        "SELECT user_status FROM icon WHERE icon_id=?", (icon_id,)
    ).fetchone()
    ignore = conn.execute(
        "SELECT reason FROM icon_ignore WHERE icon_id=?", (icon_id,)
    ).fetchone()
    conn.close()
    assert row["user_status"] == "deleted"
    assert ignore is not None and ignore["reason"] == "user_deleted"

    result2 = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="manual",
        started_at=start(),
    )
    assert result2["status"] == "success" and result2["changed"] is False
    conn = db.connect(paths)
    row = conn.execute(
        "SELECT user_status FROM icon WHERE icon_id=?", (icon_id,)
    ).fetchone()
    conn.close()
    assert row["user_status"] == "deleted"  # 不自动恢复
    assert not file_path.exists()


def test_conflict_detected_stops_sync(tmp_path):
    from icon_library.libraries.icons import delete_git_icon

    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    icon_id = _icon_id(paths, library_id)
    delete_git_icon(paths, library_id, icon_id)

    write_git_files(repo, {"brands/a.png": _newer_png()})
    remote_revision = head_revision(repo)
    result2 = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="manual",
        started_at=start(),
    )
    assert result2["status"] == "conflict"

    conn = db.connect(paths)
    conflict = conn.execute(
        "SELECT * FROM icon_sync_conflict WHERE library_id=?", (library_id,)
    ).fetchone()
    assert conflict is not None
    assert conflict["kind"] == "reused_after_user_deleted"
    assert conflict["source_path"] == "brands/a.png"
    assert conflict["remote_revision"] == remote_revision
    record = conn.execute(
        "SELECT * FROM sync_record ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert record["status"] == "conflict"
    assert record["observed_remote_revision"] == remote_revision
    assert (record["added_count"], record["modified_count"],
            record["deleted_count"]) == (0, 0, 0)
    note = conn.execute(
        "SELECT * FROM notification ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert note["kind"] == "sync_conflict"
    library = conn.execute(
        "SELECT last_remote_revision FROM library WHERE library_id=?", (library_id,)
    ).fetchone()
    assert library["last_remote_revision"] != remote_revision  # 冲突不推进基线
    conn.close()
    assert not (paths.icons_dir / "libraries" / "src" / "brands" / "a.png").exists()


def test_conflict_blob_changes_updates_record(tmp_path):
    from icon_library.libraries.icons import delete_git_icon

    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    icon_id = _icon_id(paths, library_id)
    conflict = _make_conflict(paths, repo, library_id, icon_id)
    detected_at = conflict["detected_at"]
    initial_remote_blob = conflict["remote_blob_id"]

    write_git_files(repo, {"brands/a.png": png_bytes((6, 6), (1, 1, 1, 255))})
    result2 = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="manual",
        started_at=start(),
    )
    assert result2["status"] == "conflict"
    conn = db.connect(paths)
    conflict = conn.execute(
        "SELECT * FROM icon_sync_conflict WHERE library_id=?", (library_id,)
    ).fetchone()
    conn.close()
    assert conflict["detected_at"] == detected_at  # 保留首次发现时间
    assert conflict["last_seen_at"] >= detected_at
    assert conflict["remote_blob_id"] != initial_remote_blob  # 继续变化时更新远端 Blob
    assert conflict["remote_revision"] == head_revision(repo)


def test_preserve_restores_alive(tmp_path):
    from icon_library.libraries.icons import resolve_remote_deleted

    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    icon_id = _icon_id(paths, library_id)

    remove_git_files(repo, ["brands/a.png"])
    run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="manual",
        started_at=start(),
    )
    conn = db.connect(paths)
    row = conn.execute(
        "SELECT source_status FROM icon WHERE icon_id=?", (icon_id,)
    ).fetchone()
    conn.close()
    assert row["source_status"] == "deleted"  # 远端先删进待处理

    resolve_remote_deleted(paths, library_id, icon_id, "keep")
    conn = db.connect(paths)
    ignore = conn.execute(
        "SELECT reason FROM icon_ignore WHERE icon_id=?", (icon_id,)
    ).fetchone()
    conn.close()
    assert ignore["reason"] == "preserve_source_deleted"

    write_git_files(repo, {"brands/a.png": png_bytes()})  # 同 Blob 恢复
    result2 = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="manual",
        started_at=start(),
    )
    assert result2["status"] == "success"
    conn = db.connect(paths)
    row = conn.execute(
        "SELECT source_status FROM icon WHERE icon_id=?", (icon_id,)
    ).fetchone()
    ignore_count = conn.execute(
        "SELECT COUNT(*) c FROM icon_ignore WHERE icon_id=?", (icon_id,)
    ).fetchone()["c"]
    conn.close()
    assert row["source_status"] == "alive"
    assert ignore_count == 0  # 恢复后删除 Ignore


def test_resolve_conflict_ignore_new(tmp_path):
    from icon_library.libraries.icons import resolve_conflict

    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    icon_id = _icon_id(paths, library_id)
    conflict = _make_conflict(paths, repo, library_id, icon_id)

    resolve_conflict(paths, conflict["id"], "ignore_new")
    conn = db.connect(paths)
    assert conn.execute(
        "SELECT COUNT(*) c FROM icon_sync_conflict WHERE library_id=?",
        (library_id,),
    ).fetchone()["c"] == 0
    ignore = conn.execute(
        "SELECT source_blob_id FROM icon_ignore WHERE icon_id=?", (icon_id,)
    ).fetchone()
    conn.close()
    assert ignore["source_blob_id"] == conflict["remote_blob_id"]

    result2 = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="manual",
        started_at=start(),
    )
    assert result2["status"] == "success" and result2["changed"] is False


def test_accept_releases_path_and_next_sync_creates_new_icon(tmp_path):
    from icon_library.libraries.icons import resolve_conflict

    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    old_icon_id = _icon_id(paths, library_id)
    conflict = _make_conflict(paths, repo, library_id, old_icon_id)

    resolve_conflict(paths, conflict["id"], "accept")
    conn = db.connect(paths)
    assert conn.execute(
        "SELECT COUNT(*) c FROM icon WHERE icon_id=?", (old_icon_id,)
    ).fetchone()["c"] == 0
    assert conn.execute(
        "SELECT COUNT(*) c FROM icon_sync_conflict WHERE library_id=?",
        (library_id,),
    ).fetchone()["c"] == 0
    conn.close()

    result2 = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="manual",
        started_at=start(),
    )
    assert result2["added"] == 1
    conn = db.connect(paths)
    new_icon = conn.execute(
        "SELECT icon_id FROM icon_location WHERE library_id=? AND source_path='brands/a.png'",
        (library_id,),
    ).fetchone()
    conn.close()
    assert new_icon["icon_id"] != old_icon_id  # 新 Icon ID
    assert (paths.icons_dir / "libraries" / "src" / "brands" / "a.png").is_file()


def test_accept_triggers_sync_now(tmp_path):
    from icon_library.libraries.icons import resolve_conflict

    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    icon_id = _icon_id(paths, library_id)
    conflict = _make_conflict(paths, repo, library_id, icon_id)

    calls = []

    def fake_sync_now(target):
        calls.append(target)
        return None

    resolve_conflict(paths, conflict["id"], "accept", sync_now=fake_sync_now)
    assert calls == [library_id]


def test_conflict_stale_removed_when_remote_gone(tmp_path):
    from icon_library.libraries.icons import delete_git_icon

    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    icon_id = _icon_id(paths, library_id)
    _make_conflict(paths, repo, library_id, icon_id)

    remove_git_files(repo, ["brands/a.png"])
    result2 = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="manual",
        started_at=start(),
    )
    assert result2["status"] == "success"
    conn = db.connect(paths)
    assert conn.execute(
        "SELECT COUNT(*) c FROM icon_sync_conflict WHERE library_id=?",
        (library_id,),
    ).fetchone()["c"] == 0
    record = conn.execute(
        "SELECT status FROM sync_record ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    assert record["status"] == "success"


# ---- 批次 14 补充：增量同步路径迁移（PRD 11.4、8.6） ----

def test_incremental_sync_path_migration(tmp_path):
    """仓库内文件移动：同文件名、同格式、同 Blob → 原地迁移 Location、保留 icon_id。"""
    repo = make_git_source(tmp_path, files={"old/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(),
    )
    library_id = result["library_id"]
    conn = db.connect(paths)
    original_id = conn.execute(
        "SELECT icon_id FROM icon WHERE library_id=?", (library_id,)
    ).fetchone()["icon_id"]
    conn.close()

    write_git_files(repo, {"new/a.png": png_bytes()})
    remove_git_files(repo, ["old/a.png"])

    result2 = run_incremental_sync(
        paths, threading.Event(), library_id=library_id, trigger="manual",
        started_at=start(),
    )
    assert result2["added"] == 0
    assert result2["modified"] == 1
    assert result2["deleted"] == 0

    conn = db.connect(paths)
    row = conn.execute(
        "SELECT l.source_path, l.local_path, l.source_blob_id, i.icon_id,"
        " i.source_status"
        " FROM icon i JOIN icon_location l"
        "   ON l.icon_id = i.icon_id AND l.library_id = i.library_id"
        " WHERE i.library_id = ?",
        (library_id,),
    ).fetchone()
    assert row["icon_id"] == original_id  # 保留 icon_id
    assert row["source_path"] == "new/a.png"
    assert row["local_path"] == "new/a.png"
    assert row["source_status"] == "alive"
    records = conn.execute(
        "SELECT status, added_count, modified_count, deleted_count"
        " FROM sync_record ORDER BY id"
    ).fetchall()
    assert records[-1]["status"] == "success"
    assert (
        records[-1]["added_count"],
        records[-1]["modified_count"],
        records[-1]["deleted_count"],
    ) == (0, 1, 0)
    conn.close()

    directory = paths.icons_dir / "libraries" / "src"
    assert (directory / "new" / "a.png").is_file()
    assert not (directory / "old" / "a.png").exists()

def test_first_sync_respects_sync_dirs(tmp_path):
    repo = make_git_source(tmp_path, files={
        "logo.png": png_bytes(),            # 根目录散文件：不收
        "docs/guide.png": png_bytes(),      # 未选目录：不收
        "assets/logo.png": png_bytes(),     # 未选目录：不收
        "brands/docker.png": png_bytes(),   # 所选目录：收
        "brands/nginx.png": png_bytes(),    # 所选目录：收
    })
    paths = make_paths(tmp_path)
    result = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(), sync_dirs=["brands"],
    )
    assert result["status"] == "success"
    assert result["added"] == 2

    conn = db.connect(paths)
    icons = conn.execute(
        "SELECT l.source_path FROM icon i"
        " JOIN icon_location l ON l.icon_id=i.icon_id AND l.library_id=i.library_id"
        " WHERE i.library_id=?", (result["library_id"],),
    ).fetchall()
    row = conn.execute(
        "SELECT sync_dirs FROM library WHERE library_id=?",
        (result["library_id"],),
    ).fetchone()
    conn.close()
    assert {icon["source_path"] for icon in icons} == {
        "brands/docker.png", "brands/nginx.png",
    }
    assert row["sync_dirs"] == '["brands"]'


def test_incremental_sync_ignores_dirs_outside_range(tmp_path):
    repo = make_git_source(tmp_path, files={"brands/docker.png": png_bytes()})
    paths = make_paths(tmp_path)
    first = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(), sync_dirs=["brands"],
    )
    write_git_files(repo, {
        "logo.png": png_bytes(),            # 根目录散文件：不产生任何操作
        "assets/hero.png": png_bytes(),     # 范围外目录：不产生任何操作
        "docs/guide.png": png_bytes(),      # 范围外目录：不产生任何操作
        "brands/nginx.png": png_bytes(),    # 范围内新增：收录
    })
    result = run_incremental_sync(
        paths, threading.Event(), library_id=first["library_id"],
        trigger="manual", started_at=start(),
    )
    assert result["status"] == "success"
    assert result["added"] == 1
    assert result["deleted"] == 0

    conn = db.connect(paths)
    icons = conn.execute(
        "SELECT l.source_path FROM icon i"
        " JOIN icon_location l ON l.icon_id=i.icon_id AND l.library_id=i.library_id"
        " WHERE i.library_id=?", (first["library_id"],),
    ).fetchall()
    conn.close()
    assert {icon["source_path"] for icon in icons} == {
        "brands/docker.png", "brands/nginx.png",
    }


def test_incremental_sync_adds_new_dirs_without_remote_change(tmp_path):
    """详情页追加目录后，即使远端无新提交（revision 不变），增量同步也收录新目录图标。"""
    repo = make_git_source(tmp_path, files={
        "brands/docker.png": png_bytes(),
        "assets/hero.png": png_bytes(),
    })
    paths = make_paths(tmp_path)
    first = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(), sync_dirs=["brands"],
    )
    assert first["added"] == 1
    # 模拟详情页 PATCH add_dirs 更新同步范围；远端无任何新提交
    conn = db.connect(paths)
    conn.execute(
        "UPDATE library SET sync_dirs = ? WHERE library_id = ?",
        ('["brands", "assets"]', first["library_id"]),
    )
    conn.commit()
    conn.close()

    result = run_incremental_sync(
        paths, threading.Event(), library_id=first["library_id"],
        trigger="manual", started_at=start(),
    )
    assert result["status"] == "success"
    assert result["added"] == 1

    conn = db.connect(paths)
    icons = conn.execute(
        "SELECT l.source_path FROM icon i"
        " JOIN icon_location l ON l.icon_id=i.icon_id AND l.library_id=i.library_id"
        " WHERE i.library_id=?", (first["library_id"],),
    ).fetchall()
    row = conn.execute(
        "SELECT last_synced_dirs FROM library WHERE library_id=?",
        (first["library_id"],),
    ).fetchone()
    conn.close()
    assert {icon["source_path"] for icon in icons} == {
        "brands/docker.png", "assets/hero.png",
    }
    assert row["last_synced_dirs"] == '["brands", "assets"]'


def test_incremental_sync_duplicate_content_gets_distinct_icon_ids(tmp_path):
    """同批新建的文件内容相同（同 git blob）：各自独立 icon_id 与缩略图，不合并（回归）。

    修复前 create_map 按 blob_id 合并会把两个文件指向同一 icon_id，导致
    缩略图 staged 路径重复、发布阶段 FileNotFoundError 同步中止。
    """
    repo = make_git_source(tmp_path, files={
        "brands/a.png": png_bytes(),
    })
    paths = make_paths(tmp_path)
    first = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(), sync_dirs=["brands"],
    )
    write_git_files(repo, {
        "svg/x.png": png_bytes(),
        "svg/y.png": png_bytes(),
    })
    conn = db.connect(paths)
    conn.execute(
        "UPDATE library SET sync_dirs = ? WHERE library_id = ?",
        ('["brands", "svg"]', first["library_id"]),
    )
    conn.commit()
    conn.close()

    result = run_incremental_sync(
        paths, threading.Event(), library_id=first["library_id"],
        trigger="manual", started_at=start(),
    )
    assert result["status"] == "success"
    assert result["added"] == 2

    conn = db.connect(paths)
    icons = conn.execute(
        "SELECT i.icon_id, l.source_path FROM icon i"
        " JOIN icon_location l ON l.icon_id=i.icon_id AND l.library_id=i.library_id"
        " WHERE i.library_id=?", (first["library_id"],),
    ).fetchall()
    conn.close()
    by_path = {row["source_path"]: row["icon_id"] for row in icons}
    assert by_path["svg/x.png"] != by_path["svg/y.png"]
    assert len({row["icon_id"] for row in icons}) == 3
    assert len(list(paths.thumbnails_dir.glob("*.webp"))) == 3


def test_incremental_sync_failure_records_real_error(tmp_path, monkeypatch):
    """发布阶段未知异常：SyncError、sync_record、通知均携带真实异常文本（回归）。"""
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    first = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(), sync_dirs=["brands"],
    )
    write_git_files(repo, {"brands/b.png": png_bytes()})

    def boom(*args, **kwargs):
        raise FileNotFoundError("staged/thumbnails/I_test.webp 不存在")

    monkeypatch.setattr(publish, "apply_manifest", boom)
    with pytest.raises(SyncError) as exc:
        run_incremental_sync(
            paths, threading.Event(), library_id=first["library_id"],
            trigger="manual", started_at=start(),
        )
    assert "FileNotFoundError" in exc.value.message

    conn = db.connect(paths)
    record = conn.execute(
        "SELECT * FROM sync_record ORDER BY id DESC LIMIT 1"
    ).fetchone()
    notification = conn.execute(
        "SELECT * FROM notification ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    assert record["status"] == "failed"
    assert "FileNotFoundError" in record["error_summary"]
    assert "Traceback" in record["error_detail"]
    assert "FileNotFoundError" in notification["summary"]
    assert "Traceback" in notification["detail"]


def test_incremental_sync_skips_when_revision_and_dirs_unchanged(tmp_path):
    """远端无新提交且目录范围未变：走无变化快速返回，不 clone 不扫描。"""
    repo = make_git_source(tmp_path, files={
        "brands/docker.png": png_bytes(),
        "assets/hero.png": png_bytes(),
    })
    paths = make_paths(tmp_path)
    first = run_initial_sync(
        paths, threading.Event(), source_url=git_url(repo), branch=None,
        auto_sync_enabled=1, started_at=start(), sync_dirs=["brands"],
    )
    result = run_incremental_sync(
        paths, threading.Event(), library_id=first["library_id"],
        trigger="manual", started_at=start(),
    )
    assert result["status"] == "success"
    assert result["changed"] is False
    assert result["added"] == 0

    conn = db.connect(paths)
    icons = conn.execute(
        "SELECT l.source_path FROM icon i"
        " JOIN icon_location l ON l.icon_id=i.icon_id AND l.library_id=i.library_id"
        " WHERE i.library_id=?", (first["library_id"],),
    ).fetchall()
    conn.close()
    assert {icon["source_path"] for icon in icons} == {"brands/docker.png"}


def test_trim_sync_records_reads_settings_on_same_conn(tmp_path):
    """事务内裁剪必须复用同一连接读 settings：本事务未提交的新值应立即可见。"""
    from icon_library.sync.records import insert_sync_record
    from icon_library.transactions import transaction

    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    library_id = preallocate_library(paths, git_url(repo), None,
                                     auto_sync_enabled=1, sync_dirs=[])
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE settings SET sync_record_retention_limit = 10 WHERE id = 1"
        )
        for i in range(15):
            insert_sync_record(
                conn, library_id=library_id, trigger="manual", status="success",
                started_at=1000 + i, finished_at=1000 + i,
                observed_remote_revision="a" * 40, added=0, modified=0, deleted=0,
            )
        left = conn.execute(
            "SELECT COUNT(*) AS n FROM sync_record WHERE library_id = ?",
            (library_id,),
        ).fetchone()["n"]
        assert left == 10, "同连接应读到本事务未提交的保留上限（10）并裁剪到 10 条"


def test_insert_sync_record_in_large_transaction_no_self_lock(tmp_path):
    """大提交事务（触发 cache spill）内写 sync_record 不再因第二连接读 settings 自锁。"""
    from icon_library.sync.records import insert_sync_record
    from icon_library.transactions import transaction

    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    library_id = preallocate_library(paths, git_url(repo), None,
                                     auto_sync_enabled=1, sync_dirs=[])
    h = "d" * 64
    with transaction(paths) as conn:
        conn.execute("PRAGMA cache_size = 16")
        for i in range(400):
            conn.execute(
                "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
                " content_hash, source_status, user_status)"
                " VALUES (?, ?, ?, ?, ?, 'alive', 'alive')",
                ("I_%08x" % i, library_id, "i%d.svg" % i, "i%d.svg" % i, h),
            )
            conn.execute(
                "INSERT INTO icon_location (library_id, local_path, icon_id,"
                " source_path, source_blob_id) VALUES (?, ?, ?, ?, ?)",
                (library_id, "svg/i%d.svg" % i, "I_%08x" % i,
                 "svg/i%d.svg" % i, "b%d" % i),
            )
        insert_sync_record(
            conn, library_id=library_id, trigger="manual", status="success",
            started_at=1, finished_at=2, observed_remote_revision="a" * 40,
            added=400, modified=0, deleted=0,
        )
        n = conn.execute(
            "SELECT COUNT(*) AS n FROM sync_record WHERE library_id = ?",
            (library_id,),
        ).fetchone()["n"]
        assert n == 1, "大提交事务内写 sync_record 应成功"
