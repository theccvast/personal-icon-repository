"""通知业务（PRD Notification Center、Business-scoped Single Writer、I-001~I-005）。

新模型统一经 `enqueue` 入内存队列，`NotificationWriter` 单线程写 SQLite；
`created_at` 为 UTC Unix 毫秒；单条失败 `retry_once`，仍失败写 Application Log，
且通知失败不回滚已成功核心业务。写库后按 `settings.notification_retention_limit`
裁剪最旧通知，不添加 `expires_at`。

旧 `insert_notification` / `_trim` 仅供旧模型 sync / identity 残留使用，新代码勿调用。
"""

import json
import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field

from . import db
from .config import AppPaths
from .transactions import transaction

logger = logging.getLogger(__name__)


ALLOWED_NOTIFICATION_EVENTS = frozenset({
    ("thumbnail", "generate_failed", "error"),
    ("integrity", "icon_missing", "error"),
    ("core", "publish_recovery_failed", "error"),
})

# 有界环形队列上限（实现参数）：满时丢弃最旧，保证内存有界且保留最新通知
QUEUE_MAX_SIZE = 200


def _now_ms() -> int:
    """UTC Unix 毫秒（PRD 时间字段统一约定）。"""
    return int(time.time() * 1000)


@dataclass(frozen=True)
class NotificationEvent:
    """业务层通知快照 DTO（I-001）。

    跨字段合法组合由 `ALLOWED_NOTIFICATION_EVENTS` 在业务层维护，
    不在表级加跨字段 CHECK。
    """

    category: str
    event_type: str
    result_code: str | None = None
    context: dict | None = None
    technical_detail: str | None = None
    created_at: int = field(default_factory=_now_ms)

    def __post_init__(self) -> None:
        if (
            self.category,
            self.event_type,
            self.result_code,
        ) not in ALLOWED_NOTIFICATION_EVENTS:
            raise ValueError(
                "非法通知事件组合 category=%r event_type=%r result_code=%r"
                % (self.category, self.event_type, self.result_code)
            )

    def as_row(self) -> tuple:
        return (
            self.category,
            self.event_type,
            self.result_code,
            json.dumps(self.context or {}, ensure_ascii=False),
            self.technical_detail,
            self.created_at,
        )


class NotificationWriter:
    """有界环形队列 + Single Writer（I-002）。

    后台线程逐条写入 SQLite；单条写入失败 retry once，仍失败仅 Application Log，
    不阻塞后续通知；每次写库后按 retention 裁剪最旧通知。队列为
    `deque(maxlen=QUEUE_MAX_SIZE)`，满时自动丢弃最旧，环形顺序、内存有界。
    """

    def __init__(self, paths: AppPaths):
        self.paths = paths
        self._queue: deque = deque(maxlen=QUEUE_MAX_SIZE)
        self._in_flight = False
        self._cond = threading.Condition()
        self._thread = threading.Thread(
            target=self._run, name="notification-writer", daemon=True
        )
        self._thread.start()

    def enqueue(self, event: NotificationEvent) -> None:
        with self._cond:
            self._queue.append(event)
            self._cond.notify()

    def flush(self, timeout: float = 5.0) -> bool:
        """阻塞直到队列清空（测试 / 有序断言用）。"""
        deadline = time.monotonic() + timeout
        with self._cond:
            while self._queue or self._in_flight:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                self._cond.wait(remaining)
        return True

    def _run(self) -> None:
        while True:
            with self._cond:
                while not self._queue:
                    self._cond.wait()
                event = self._queue.popleft()
                self._in_flight = True
            try:
                if not self._try_write(event):
                    time.sleep(0.2)
                    self._try_write(event)
            finally:
                with self._cond:
                    self._in_flight = False
                    self._cond.notify_all()

    def _try_write(self, event: NotificationEvent) -> bool:
        try:
            self._write(event)
            return True
        except Exception:
            logger.exception(
                "通知写库失败 category=%s event_type=%s",
                event.category,
                event.event_type,
            )
            return False

    def _write(self, event: NotificationEvent) -> None:
        with transaction(self.paths) as conn:
            conn.execute(
                "INSERT INTO notification"
                " (category, event_type, result_code, context, technical_detail,"
                "  is_read, created_at)"
                " VALUES (?, ?, ?, ?, ?, 0, ?)",
                event.as_row(),
            )
            row = conn.execute(
                "SELECT notification_retention_limit FROM settings WHERE id = 1"
            ).fetchone()
            limit = row["notification_retention_limit"] if row else 100
            conn.execute(
                "DELETE FROM notification WHERE id IN ("
                " SELECT id FROM notification ORDER BY id DESC LIMIT -1 OFFSET ?)",
                (limit,),
            )


_writers: dict[AppPaths, NotificationWriter] = {}
_lock = threading.Lock()


def start_notification_writer(paths: AppPaths) -> NotificationWriter:
    """按 AppPaths 缓存单例 Writer；新路径会新建（I-002）。"""
    with _lock:
        writer = _writers.get(paths)
        if writer is None:
            writer = NotificationWriter(paths)
            _writers[paths] = writer
        return writer


def enqueue(
    paths: AppPaths,
    *,
    category: str,
    event_type: str,
    result_code: str | None = None,
    context: dict | None = None,
    technical_detail: str | None = None,
) -> None:
    """业务成功后入队通知；入队不抛异常，不阻塞/回滚业务（I-001、I-003）。"""
    try:
        writer = start_notification_writer(paths)
        writer.enqueue(
            NotificationEvent(
                category=category,
                event_type=event_type,
                result_code=result_code,
                context=context,
                technical_detail=technical_detail,
            )
        )
    except Exception:
        logger.exception(
            "通知入队失败 category=%s event_type=%s", category, event_type
        )


def flush(paths: AppPaths, timeout: float = 5.0) -> bool:
    """用于测试/有序场景：等待该路径的 Writer 清空队列。"""
    writer = _writers.get(paths)
    if writer is None:
        return True
    return writer.flush(timeout)


# --- 旧模型残留（仅 sync / identity 旧代码引用，勿在新代码中使用） ---


def insert_notification(
    conn, kind: str, summary: str, *, library_id=None, ref_id=None, detail=None, library_name=None
) -> None:
    """旧模型入口：写旧列（kind/library_id/...），当前新 schema 已无这些列。"""
    if library_name is None and library_id is not None:
        row = conn.execute(
            "SELECT display_name FROM library WHERE library_id = ?",
            (library_id,),
        ).fetchone()
        if row is not None:
            library_name = row["display_name"]
    conn.execute(
        "INSERT INTO notification (kind, library_id, library_name, ref_id,"
        " summary, detail, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (kind, library_id, library_name, ref_id, summary, detail, int(time.time())),
    )
    _trim(conn)


def _trim(conn) -> None:
    row = conn.execute(
        "SELECT notification_retention_limit FROM settings WHERE id = 1"
    ).fetchone()
    if row is None:
        return
    limit = row["notification_retention_limit"]
    conn.execute(
        "DELETE FROM notification WHERE id IN ("
        " SELECT id FROM notification ORDER BY id DESC LIMIT -1 OFFSET ?)",
        (limit,),
    )


# 保证 db 被 import（供旧代码依赖）；无其它副作用
_ = db
