"""SyncManager 测试：队列/并发/取消/自动调度（PRD 8.5.4、8.5.5、13.4）。"""

import threading
import time

import pytest

from icon_library import db
from icon_library.errors import ApiError
from icon_library.sync import engine
from icon_library.sync.manager import SyncManager

from .support import (
    git_url,
    insert_git_library,
    make_git_source,
    make_paths,
    png_bytes,
    preallocate_library,
)


def wait_finished(manager, key, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        tasks = {t.key: t for t in manager._tasks.values()}
        task = tasks.get(key)
        if task is not None and task.finished_at is not None:
            return task
        time.sleep(0.02)
    raise AssertionError(f"任务未在 {timeout}s 内完成: {key}")


def test_subscriber_receives_phase_change_events(tmp_path, monkeypatch):
    """阶段变化才广播（PRD 13.4）：订阅队列收到 waiting→resolving→…→done。"""
    import queue as queue_mod

    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    insert_git_library(paths, auto_sync_enabled=0)

    def recorded(paths_, cancel_event, *, library_id, trigger, started_at, set_phase=None):
        set_phase("resolving")
        set_phase("cloning")
        set_phase("parsing")
        set_phase("downloading")
        set_phase("publishing")
        return {"status": "success", "changed": False,
                "added": 0, "modified": 0, "deleted": 0}

    monkeypatch.setattr(engine, "run_incremental_sync", recorded)
    subscriber = manager.subscribe()
    manager.sync_now("L_aaaaaaaa")
    phases = []
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            phases.append(subscriber.get(timeout=0.1)["phase"])
        except queue_mod.Empty:
            continue
        if phases and phases[-1] == "done":
            break
    manager.unsubscribe(subscriber)
    assert phases == [
        "waiting", "resolving", "cloning", "parsing", "downloading", "publishing", "done",
    ]


def test_subscriber_no_duplicate_event_on_same_phase(tmp_path, monkeypatch):
    """同一阶段重复 set_phase 不重复广播。"""
    import queue as queue_mod

    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    insert_git_library(paths, auto_sync_enabled=0)
    events = []

    def recorded(paths_, cancel_event, *, library_id, trigger, started_at, set_phase=None):
        set_phase("resolving")
        set_phase("resolving")
        set_phase("resolving")
        return {"status": "success", "changed": False,
                "added": 0, "modified": 0, "deleted": 0}

    monkeypatch.setattr(engine, "run_incremental_sync", recorded)
    subscriber = manager.subscribe()
    manager.sync_now("L_aaaaaaaa")
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            events.append(subscriber.get(timeout=0.1)["phase"])
        except queue_mod.Empty:
            continue
        if events and events[-1] == "done":
            break
    manager.unsubscribe(subscriber)
    assert events.count("resolving") == 1


def test_add_initial_runs_and_creates_library(tmp_path):
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    library_id = preallocate_library(
        paths, git_url(repo), branch=None, auto_sync_enabled=1, sync_dirs=[]
    )
    task = manager.add_initial(git_url(repo), branch=None, library_id=library_id)
    assert task.key == library_id

    status = manager.status()
    assert status and status[0]["library_id"] == library_id
    assert status[0]["source_url"] is None
    assert status[0]["queued"] is False

    finished = wait_finished(manager, task.key)
    assert finished.phase == "done"
    with db.connect(paths) as conn:
        assert conn.execute(
            "SELECT COUNT(*) c FROM library WHERE source_type='git'"
            " AND sync_status='ready'"
        ).fetchone()["c"] == 1
        assert conn.execute(
            "SELECT COUNT(*) c FROM sync_record"
        ).fetchone()["c"] == 1
    # 终态任务在保留窗口内仍可见（PRD 13.4 轮询）
    assert any(t.key == task.key for t in manager._tasks.values())


def test_task_failure_surfaces_real_error_in_status(tmp_path, monkeypatch):
    """同步失败：任务与 /api/sync/status 透出真实异常文本（回归）。"""
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    insert_git_library(paths, auto_sync_enabled=0)

    def boom(*args, **kwargs):
        raise FileNotFoundError("staged/thumbnails/I_test.webp 不存在")

    monkeypatch.setattr(engine, "run_incremental_sync", boom)
    manager.sync_now("L_aaaaaaaa")
    task = wait_finished(manager, "L_aaaaaaaa")
    assert task.phase == "failed"
    assert "FileNotFoundError" in task.error

    status = next(
        t for t in manager.status() if t["library_id"] == "L_aaaaaaaa"
    )
    assert status["phase"] == "failed"
    assert "FileNotFoundError" in status["error"]


def test_add_initial_duplicate_rejected(tmp_path):
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    url = "https://github.com/xushier/HD-Icons"
    library_id = preallocate_library(
        paths, url, branch=None, auto_sync_enabled=0, sync_dirs=[]
    )
    task = manager.add_initial(url, branch=None, library_id=library_id)
    with pytest.raises(ApiError) as exc:
        manager.add_initial(url, branch=None, library_id=library_id)
    assert exc.value.status_code == 409
    assert exc.value.code == "sync_already_running"
    # 清掉未真正启动的 initial 任务，避免遗留
    manager.cancel(task.key)


def test_add_initial_honors_auto_sync_enabled(tmp_path):
    repo = make_git_source(tmp_path, files={"brands/a.png": png_bytes()})
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    library_id = preallocate_library(
        paths, git_url(repo), branch=None, auto_sync_enabled=0, sync_dirs=[]
    )
    task = manager.add_initial(
        git_url(repo), branch=None, library_id=library_id, auto_sync_enabled=0
    )
    finished = wait_finished(manager, task.key)
    assert finished.phase == "done"
    with db.connect(paths) as conn:
        row = conn.execute(
            "SELECT auto_sync_enabled FROM library WHERE source_type='git'"
        ).fetchone()
        assert row[0] == 0


def test_sync_now_running_rejected(tmp_path, monkeypatch):
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    insert_git_library(paths, auto_sync_enabled=0)
    release = threading.Event()

    def blocked(paths_, cancel_event, *, library_id, trigger, started_at, set_phase=None):
        release.wait(timeout=30)
        raise RuntimeError("not reached")

    monkeypatch.setattr(engine, "run_incremental_sync", blocked)
    task = manager.sync_now("L_aaaaaaaa")
    with pytest.raises(ApiError) as exc:
        manager.sync_now("L_aaaaaaaa")
    assert exc.value.status_code == 409
    assert exc.value.code == "sync_already_running"
    release.set()
    release.wait(timeout=10)
    finished = wait_finished(manager, task.key)
    assert finished.phase == "failed"
    # 排队取消：任务从未启动，不写 sync_record
    with db.connect(paths) as conn:
        assert conn.execute("SELECT COUNT(*) c FROM sync_record").fetchone()["c"] == 0


def test_sync_now_missing_library_404(tmp_path):
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    with pytest.raises(ApiError) as exc:
        manager.sync_now("L_bbbbbbbb")
    assert exc.value.status_code == 404
    assert exc.value.code == "library_not_found"


def test_queued_auto_promoted_to_manual(tmp_path, monkeypatch):
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    insert_git_library(paths, auto_sync_enabled=1)
    entered = threading.Event()
    seen = {}

    def recorded(paths_, cancel_event, *, library_id, trigger, started_at, set_phase=None):
        seen["trigger"] = trigger
        entered.set()

    monkeypatch.setattr(engine, "run_incremental_sync", recorded)
    # 直接构造排队自动任务（等价于自动扫描入队）
    from icon_library.sync.manager import SyncTask

    queued = SyncTask("incremental", "auto", library_id="L_aaaaaaaa")
    queued.queued = True
    manager._tasks["L_aaaaaaaa"] = queued

    promoted = manager.sync_now("L_aaaaaaaa")
    assert promoted.trigger == "manual"
    assert promoted.queued is False
    assert entered.wait(timeout=10), "提升后的任务应立即启动"
    finished = wait_finished(manager, "L_aaaaaaaa")
    assert finished.phase == "done"
    assert seen["trigger"] == "manual"


def test_cancel_queued_removes_without_record(tmp_path):
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    insert_git_library(paths, auto_sync_enabled=1)
    from icon_library.sync.manager import SyncTask

    queued = SyncTask("incremental", "auto", library_id="L_aaaaaaaa")
    queued.queued = True
    manager._tasks["L_aaaaaaaa"] = queued

    manager.cancel("L_aaaaaaaa")
    assert "L_aaaaaaaa" not in manager._tasks
    with db.connect(paths) as conn:
        assert conn.execute("SELECT COUNT(*) c FROM sync_record").fetchone()["c"] == 0


def test_cancel_running_sets_event(tmp_path, monkeypatch):
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    insert_git_library(paths, auto_sync_enabled=0)
    release = threading.Event()

    def blocked(paths_, cancel_event, *, library_id, trigger, started_at, set_phase=None):
        cancel_event.wait(timeout=30)
        from icon_library.sync.git import SyncCancelled

        raise SyncCancelled()

    monkeypatch.setattr(engine, "run_incremental_sync", blocked)
    task = manager.sync_now("L_aaaaaaaa")
    manager.cancel("L_aaaaaaaa")
    finished = wait_finished(manager, task.key)
    assert finished.phase == "cancelled"
    release.set()
    release.wait(timeout=10)


def test_cancel_not_running_409(tmp_path):
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    insert_git_library(paths)
    with pytest.raises(ApiError) as exc:
        manager.cancel("L_aaaaaaaa")
    assert exc.value.status_code == 409
    assert exc.value.code == "sync_not_running"


def test_scan_due_picks_expired_libraries(tmp_path):
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    now = int(time.time())
    insert_git_library(
        paths, library_id="L_aaaaaaaa",
        source_url="https://example.com/a", directory_name="a",
        auto_sync_enabled=1,
    )
    insert_git_library(
        paths, library_id="L_bbbbbbbb",
        source_url="https://example.com/b", directory_name="b",
        auto_sync_enabled=1,
    )
    # 把 b 的 last_sync_attempt_at 更新为最近，使其不到期
    with db.connect(paths) as conn:
        conn.execute(
            "UPDATE library SET last_sync_attempt_at = ? WHERE library_id = ?",
            (now, "L_bbbbbbbb"),
        )

    manager._scan_due()
    task = manager._tasks.get("L_aaaaaaaa")
    assert task is not None and task.trigger == "auto" and task.queued is True
    assert "L_bbbbbbbb" not in manager._tasks


def test_drain_queue_respects_concurrency_limit(tmp_path, monkeypatch):
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    with db.connect(paths) as conn:
        conn.execute(
            "UPDATE settings SET max_concurrent_syncs = 1 WHERE id = 1"
        )
    insert_git_library(
        paths, library_id="L_aaaaaaaa",
        source_url="https://example.com/a", directory_name="a",
    )
    insert_git_library(
        paths, library_id="L_bbbbbbbb",
        source_url="https://example.com/b", directory_name="b",
    )
    started = []
    release = threading.Event()
    entered = threading.Event()
    lock = threading.Lock()

    def recorded(paths_, cancel_event, *, library_id, trigger, started_at, set_phase=None):
        with lock:
            started.append(library_id)
        entered.set()
        release.wait(timeout=30)

    monkeypatch.setattr(engine, "run_incremental_sync", recorded)
    from icon_library.sync.manager import SyncTask

    for library_id in ("L_aaaaaaaa", "L_bbbbbbbb"):
        queued = SyncTask("incremental", "auto", library_id=library_id)
        queued.queued = True
        manager._tasks[library_id] = queued

    manager._drain_queue()
    assert entered.wait(timeout=10), "第一个自动任务应启动"
    assert started == ["L_aaaaaaaa"]
    assert manager._tasks["L_aaaaaaaa"].queued is False
    assert manager._tasks["L_bbbbbbbb"].queued is True
    release.set()
    time.sleep(0.1)


# ---- 批次 13 补充：队列不无限占用、手动不占名额 ----

def test_drain_queue_resumes_after_slot_frees(tmp_path, monkeypatch):
    """上限=1 时两个 auto 排队：首个占用名额，释放后再次 drain 启动剩余，
    全部完成后 _running_auto 归零（PRD 14.1）。"""
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    with db.connect(paths) as conn:
        conn.execute("UPDATE settings SET max_concurrent_syncs = 1 WHERE id = 1")
    insert_git_library(
        paths, library_id="L_aaaaaaaa",
        source_url="https://example.com/a", directory_name="a",
    )
    insert_git_library(
        paths, library_id="L_bbbbbbbb",
        source_url="https://example.com/b", directory_name="b",
    )
    started = []
    release = threading.Event()
    lock = threading.Lock()

    def recorded(paths_, cancel_event, *, library_id, trigger, started_at, set_phase=None):
        with lock:
            started.append(library_id)
        release.wait(timeout=30)

    monkeypatch.setattr(engine, "run_incremental_sync", recorded)
    from icon_library.sync.manager import SyncTask

    for library_id in ("L_aaaaaaaa", "L_bbbbbbbb"):
        queued = SyncTask("incremental", "auto", library_id=library_id)
        queued.queued = True
        manager._tasks[library_id] = queued

    manager._drain_queue()
    deadline = time.time() + 10
    while len(started) < 1 and time.time() < deadline:
        time.sleep(0.02)
    assert started == ["L_aaaaaaaa"]
    assert manager._tasks["L_aaaaaaaa"].queued is False
    assert manager._tasks["L_bbbbbbbb"].queued is True
    assert manager._running_auto == 1

    release.set()
    deadline = time.time() + 10
    while (
        manager._tasks["L_aaaaaaaa"].finished_at is None and time.time() < deadline
    ):
        time.sleep(0.02)
    manager._drain_queue()
    assert manager._tasks["L_bbbbbbbb"].queued is False
    deadline = time.time() + 10
    while (
        manager._tasks["L_bbbbbbbb"].finished_at is None and time.time() < deadline
    ):
        time.sleep(0.02)
    assert manager._running_auto == 0
    assert sorted(started) == ["L_aaaaaaaa", "L_bbbbbbbb"]


def test_manual_sync_bypasses_auto_concurrency_slot(tmp_path, monkeypatch):
    """上限=1 且 auto 任务占用名额时，手动立即同步不等待、不占名额（PRD 8.5.1）。"""
    paths = make_paths(tmp_path)
    manager = SyncManager(paths)
    with db.connect(paths) as conn:
        conn.execute("UPDATE settings SET max_concurrent_syncs = 1 WHERE id = 1")
    insert_git_library(
        paths, library_id="L_aaaaaaaa",
        source_url="https://example.com/a", directory_name="a",
    )
    insert_git_library(
        paths, library_id="L_cccccccc",
        source_url="https://example.com/c", directory_name="c",
    )
    started = []
    release = threading.Event()
    lock = threading.Lock()

    def recorded(paths_, cancel_event, *, library_id, trigger, started_at, set_phase=None):
        with lock:
            started.append((library_id, trigger))
        release.wait(timeout=30)

    monkeypatch.setattr(engine, "run_incremental_sync", recorded)
    from icon_library.sync.manager import SyncTask

    auto_a = SyncTask("incremental", "auto", library_id="L_aaaaaaaa")
    auto_a.queued = True
    manager._tasks["L_aaaaaaaa"] = auto_a
    manager._drain_queue()
    deadline = time.time() + 10
    while len(started) < 1 and time.time() < deadline:
        time.sleep(0.02)
    assert started == [("L_aaaaaaaa", "auto")]
    assert manager._running_auto == 1

    manual = manager.sync_now("L_cccccccc")
    deadline = time.time() + 10
    while len(started) < 2 and time.time() < deadline:
        time.sleep(0.02)
    assert ("L_cccccccc", "manual") in started
    assert manual.queued is False
    assert manager._running_auto == 1
    release.set()
