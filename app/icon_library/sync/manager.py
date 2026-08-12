"""进程内同步任务器（PRD 8.5.1、8.5.4、8.5.5、8.5.6、13.4）。

队列、运行状态、任务锁和取消请求仅存在于进程内，不建立持久化运行态；
自动任务受 `max_concurrent_syncs` 并发上限约束，手动任务不等待且不占用
名额；同一 Library 始终由任务锁串行。
"""

import json
import logging
import queue
import threading
import time

from .. import db, errors
from ..config import AppPaths
from ..transactions import transaction
from . import engine
from .git import SyncCancelled

TERMINAL_RETENTION_SECONDS = 60

logger = logging.getLogger(__name__)


class SyncTask:
    def __init__(self, kind, trigger, *, source_url=None, library_id=None,
                 branch=None, auto_sync_enabled=None, sync_dirs=None):
        self.kind = kind  # 'initial' | 'incremental'
        self.trigger = trigger  # 'manual' | 'auto'
        self.source_url = source_url
        self.library_id = library_id
        self.branch = branch
        self.auto_sync_enabled = auto_sync_enabled
        self.sync_dirs = sync_dirs
        self.phase = "waiting"
        self.queued = True
        self.error = None
        self.started_at = None
        self.finished_at = None
        self.cancel_event = threading.Event()

    @property
    def key(self):
        if self.library_id is not None:
            return self.library_id
        return "initial:" + self.source_url

    def to_status(self):
        return {
            "library_id": self.library_id,
            "source_url": self.source_url if self.library_id is None else None,
            "phase": self.phase,
            "queued": self.queued,
            "error": self.error,
        }


class SyncManager:
    def __init__(
        self,
        paths: AppPaths,
        *,
        logger=logger,
        clock=time.time,
        sleep=time.sleep,
        thread_factory=threading.Thread,
        scan_interval_seconds=60,
    ):
        self.paths = paths
        self.logger = logger
        self._clock = clock
        self._sleep = sleep
        self._thread_factory = thread_factory
        self._scan_interval = scan_interval_seconds
        self._guard = threading.Lock()
        self._tasks: dict[str, SyncTask] = {}
        self._library_locks: dict[str, threading.Lock] = {}
        self._subscribers: set = set()
        self._running_auto = 0
        self._scheduler = None
        self._stop_event = threading.Event()

    # ---- 生命周期 ----

    def start(self) -> None:
        if self._scheduler is not None:
            return
        self._scheduler = self._thread_factory(
            target=self._scheduler_loop, name="sync-scheduler", daemon=True
        )
        self._scheduler.start()

    def stop(self) -> None:
        self._stop_event.set()

    # ---- 对外操作 ----

    def add_initial(
        self, source_url: str, branch, *, library_id: str,
        auto_sync_enabled: int = 1, sync_dirs=None,
    ) -> SyncTask:
        """预分配后启动首次同步任务（PRD 8.1.1）：任务 key 绑定 Library 行。

        `library_id` 为 API 层已预分配的 Library 行 ID；`sync_dirs` 为用户
        勾选的顶层目录集合（API 层强制非空）。
        """
        with self._guard:
            if library_id in self._tasks:
                raise errors.ApiError(409, "sync_already_running", "该仓库正在添加中")
            task = SyncTask(
                "initial", "manual", library_id=library_id,
                source_url=source_url, branch=branch,
                auto_sync_enabled=auto_sync_enabled, sync_dirs=sync_dirs,
            )
            task.queued = False
            self._tasks[library_id] = task
        self._publish(task)
        self._start_thread(task)
        return task

    def sync_now(self, library_id: str) -> SyncTask:
        """手动立即同步（PRD 8.1.2）。

        运行中拒绝；排队自动任务提升为手动立即启动；终态任务
        （done/failed/cancelled 保留期内）直接替换重启；`sync_status=pending`
        的预分配行按首次同步重试（PRD 8.1.1，复用行内来源与同步目录）。
        """
        with self._guard:
            task = self._tasks.get(library_id)
            if task is not None:
                if task.phase in ("done", "failed", "cancelled"):
                    del self._tasks[library_id]
                    task = None
                elif not task.queued:
                    raise errors.ApiError(409, "sync_already_running", "该 Library 正在同步")
                else:
                    task.trigger = "manual"
                    task.queued = False
            if task is None:
                library = _library_row(self.paths, library_id)
                if library is None:
                    raise errors.ApiError(404, "library_not_found", "Library 不存在")
                if library["sync_status"] == "pending":
                    task = SyncTask(
                        "initial", "manual", library_id=library_id,
                        source_url=library["source_url"],
                        branch=library["tracked_branch"],
                        auto_sync_enabled=library["auto_sync_enabled"],
                        sync_dirs=_parse_dirs(library["sync_dirs"]),
                    )
                else:
                    task = SyncTask("incremental", "manual", library_id=library_id)
                task.queued = False
                self._tasks[library_id] = task
        self._publish(task)
        self._start_thread(task)
        return task

    def cancel(self, library_id: str) -> None:
        """取消同步：排队直接移除；运行中置取消事件（PRD 8.5.5）。"""
        cancelled = None
        with self._guard:
            task = self._tasks.get(library_id)
            if task is None:
                raise errors.ApiError(409, "sync_not_running", "没有正在执行或排队的同步任务")
            if task.queued:
                del self._tasks[library_id]
                task.phase = "cancelled"
                cancelled = task
            else:
                task.cancel_event.set()
        if cancelled is not None:
            self._publish(cancelled)

    def status(self) -> list[dict]:
        """GET /api/sync/status：所有正在执行/排队/刚终态的任务（PRD 13.4）。"""
        with self._guard:
            pruned = self._prune_terminal()
            items = [task.to_status() for task in self._tasks.values()]
        for task in pruned:
            self._publish(task)
        return items

    # ---- 状态变化订阅（SSE，PRD 13.4） ----

    def subscribe(self) -> queue.Queue:
        """订阅同步状态变化事件；返回该订阅的事件队列。"""
        subscriber = queue.Queue()
        with self._guard:
            self._subscribers.add(subscriber)
        return subscriber

    def unsubscribe(self, subscriber) -> None:
        with self._guard:
            self._subscribers.discard(subscriber)

    def _publish(self, task: SyncTask) -> None:
        """向订阅端广播任务当前状态（仅在状态变化时调用）。"""
        with self._guard:
            subscribers = list(self._subscribers)
        if not subscribers:
            return
        payload = task.to_status()
        for subscriber in subscribers:
            subscriber.put(payload)

    def _advance_phase(self, task: SyncTask, phase: str) -> None:
        """阶段变化上报：仅在新旧 phase 不同时广播（PRD 13.4 变化事件）。"""
        if task.phase != phase:
            task.phase = phase
            self._publish(task)

    # ---- 内部 ----

    def _task_lock(self, key: str) -> threading.Lock:
        with self._guard:
            if key not in self._library_locks:
                self._library_locks[key] = threading.Lock()
            return self._library_locks[key]

    def _start_thread(self, task: SyncTask) -> None:
        thread = self._thread_factory(
            target=self._run_task, args=(task,), name="sync-worker", daemon=True
        )
        thread.start()

    def _run_task(self, task: SyncTask) -> None:
        lock = self._task_lock(task.key)
        lock.acquire()
        try:
            task.queued = False
            task.started_at = int(self._clock())
            self._advance_phase(task, "resolving")
            try:
                if task.kind == "initial":
                    _touch_sync_attempt(self.paths, task.library_id)
                    result = engine.run_initial_sync(
                        self.paths,
                        task.cancel_event,
                        library_id=task.library_id,
                        source_url=task.source_url,
                        branch=task.branch,
                        auto_sync_enabled=task.auto_sync_enabled,
                        started_at=task.started_at,
                        set_phase=lambda phase: self._advance_phase(task, phase),
                        sync_dirs=task.sync_dirs,
                    )
                else:
                    _touch_sync_attempt(self.paths, task.library_id)
                    result = engine.run_incremental_sync(
                        self.paths,
                        task.cancel_event,
                        library_id=task.library_id,
                        trigger=task.trigger,
                        started_at=task.started_at,
                        set_phase=lambda phase: self._advance_phase(task, phase),
                    )
                self._advance_phase(task, "done")
            except SyncCancelled:
                self._advance_phase(task, "cancelled")
                task.error = "同步已取消"
            except Exception as error:
                self._advance_phase(task, "failed")
                task.error = _error_message(error)
                self.logger.exception(
                    "同步任务失败 key=%s trigger=%s", task.key, task.trigger
                )
            finally:
                task.finished_at = int(self._clock())
                with self._guard:
                    if task.trigger == "auto":
                        self._running_auto = max(0, self._running_auto - 1)
        finally:
            lock.release()

    def _scheduler_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._scan_due()
                self._drain_queue()
            except Exception:
                self.logger.exception("自动同步调度异常")
            self._sleep(self._scan_interval)

    def _scan_due(self) -> None:
        """按 `auto_sync_interval_hours` + `last_sync_attempt_at` 扫描到期 Library（PRD 8.5.4）。"""
        from ..settings import read_settings

        interval_seconds = read_settings(self.paths)["auto_sync_interval_hours"] * 3600
        now = int(self._clock())
        conn = db.connect(self.paths)
        try:
            rows = conn.execute(
                "SELECT library_id FROM library"
                " WHERE source_type = 'git' AND auto_sync_enabled = 1"
                " AND sync_status = 'ready'"
                " AND (? - last_sync_attempt_at) >= ?",
                (now, interval_seconds),
            ).fetchall()
        finally:
            conn.close()
        with self._guard:
            added = []
            for row in rows:
                library_id = row["library_id"]
                if library_id in self._tasks:
                    continue
                task = SyncTask("incremental", "auto", library_id=library_id)
                task.queued = True
                self._tasks[library_id] = task
                added.append(task)
        for task in added:
            self._publish(task)

    def _drain_queue(self) -> None:
        from ..settings import read_settings

        max_concurrent = read_settings(self.paths)["max_concurrent_syncs"]
        with self._guard:
            to_start = []
            for task in self._tasks.values():
                if not task.queued or task.kind != "incremental" or task.trigger != "auto":
                    continue
                if self._running_auto >= max_concurrent:
                    break
                self._running_auto += 1
                task.queued = False
                to_start.append(task)
        for task in to_start:
            self._publish(task)
            self._start_thread(task)

    def _prune_terminal(self) -> list:
        now = self._clock()
        pruned = []
        for key in list(self._tasks):
            task = self._tasks[key]
            if task.finished_at is not None and now - task.finished_at > TERMINAL_RETENTION_SECONDS:
                del self._tasks[key]
                pruned.append(task)
        return pruned


def _touch_sync_attempt(paths: AppPaths, library_id) -> None:
    """任务实际启动后更新 last_sync_attempt_at（PRD 8.5.4，失败/取消同样更新）。"""
    if library_id is None:
        return
    import time as _time

    with transaction(paths) as conn:
        conn.execute(
            "UPDATE library SET last_sync_attempt_at = ? WHERE library_id = ?",
            (int(_time.time()), library_id),
        )


def _library_row(paths: AppPaths, library_id: str):
    conn = db.connect(paths)
    try:
        return conn.execute(
            "SELECT * FROM library WHERE library_id = ?", (library_id,)
        ).fetchone()
    finally:
        conn.close()


def _parse_dirs(value) -> list[str]:
    """解析 library 行 sync_dirs JSON；异常按空列表。"""
    try:
        parsed = json.loads(value or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(parsed, list):
        return []
    return [item for item in parsed if isinstance(item, str)]


def _error_message(error) -> str:
    from .git import GitCommandError
    from .engine import SyncError

    if isinstance(error, (SyncError, GitCommandError)):
        return error.message
    return f"{type(error).__name__}: {error}"
