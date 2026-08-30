"""Trash 生命周期后台回收（G-005~G-008）。

- Trash：仅状态变更（status=trashed, trashed_at=now），不动物理文件；
- Restore：状态还原，按正式文件是否实际存在重算 file_status，不生成文件；
- Permanent Delete：仅显式请求 / 回收器调用 publish_permanent_delete；
- Trash Cleaner：周期扫 trashed_at + retention 到期 → 内存队列，执行前重查。
"""

import logging
import queue
import threading
import time

from . import db
from .config import AppPaths
from .settings import read_settings

logger = logging.getLogger(__name__)

SCAN_INTERVAL_SECONDS = 60
MILLISECONDS_PER_DAY = 24 * 60 * 60 * 1000


def is_expired(trashed_at: int, retention_days: int) -> bool:
    """trashed_at（UTC Unix ms）是否已超过当前保留期（PRD Trash 动态 Retention）。

    TrashCleaner 与 /api/icons 派生字段共用同一到期语义。
    """
    deadline = int(time.time() * 1000) - retention_days * MILLISECONDS_PER_DAY
    return trashed_at is not None and trashed_at <= deadline


def trash_icon(paths: AppPaths, icon_id: str) -> None:
    """active → trashed + trashed_at=now；不删除物理文件（G-005）。"""
    from .transactions import transaction

    with transaction(paths) as conn:
        row = conn.execute(
            "SELECT status FROM icon WHERE icon_id = ?", (icon_id,)
        ).fetchone()
        if row is None:
            raise KeyError(icon_id)
        if row["status"] != "active":
            return
        conn.execute(
            "UPDATE icon SET status = 'trashed', trashed_at = ? WHERE icon_id = ?",
            # trashed_at 统一 UTC Unix 毫秒（PRD 时间字段冻结规则）
            (int(time.time() * 1000), icon_id),
        )


def restore_icon(paths: AppPaths, icon_id: str) -> str:
    """trashed → active + trashed_at=NULL；file_status 按正式文件事实重算（G-006）。"""
    from .icons.storage import formal_path
    from .transactions import transaction

    with transaction(paths) as conn:
        row = conn.execute(
            "SELECT status, filename FROM icon WHERE icon_id = ?", (icon_id,)
        ).fetchone()
        if row is None:
            raise KeyError(icon_id)
        if row["status"] != "trashed":
            raise ValueError("图标未处于回收站")
        source = formal_path(paths, {"icon_id": icon_id, "filename": row["filename"]})
        file_status = "available" if source.is_file() else "missing"
        conn.execute(
            "UPDATE icon SET status = 'active', trashed_at = NULL,"
            " file_status = ? WHERE icon_id = ?",
            (file_status, icon_id),
        )
    return file_status


def clear_trash(paths: AppPaths) -> dict:
    """清空回收站：逐对象走 permanent_delete（G-007 合法触发来源）。

    仅处理 status='trashed' 的 Icon；单个失败记录日志并继续，
    不因个别失败中断整批清空；已 missing 的对象按 E-007 FileNotFound 语义处理。
    """
    from .publish import publish_permanent_delete

    conn = db.connect(paths)
    try:
        rows = conn.execute(
            "SELECT icon_id FROM icon WHERE status = 'trashed' ORDER BY icon_id"
        ).fetchall()
    finally:
        conn.close()
    deleted = 0
    failed = 0
    for row in rows:
        try:
            publish_permanent_delete(paths, icon_id=row["icon_id"])
            deleted += 1
        except Exception:
            failed += 1
            logger.exception("清空回收站失败 icon=%s", row["icon_id"])
    return {"deleted": deleted, "failed": failed}


class TrashCleaner:
    """周期回收：扫描到期 trashed → 内存队列 → 执行前重查后永久删除（G-008）。"""

    def __init__(self, paths: AppPaths):
        self.paths = paths
        self._queued: "queue.Queue[str]" = queue.Queue()
        self._in_flight: set[str] = set()
        self._wake = threading.Event()
        self._thread = threading.Thread(
            target=self._run, name="trash-cleaner", daemon=True
        )
        self._thread.start()

    def notify_settings_changed(self) -> None:
        self._wake.set()

    def _run(self) -> None:
        while True:
            self._drain_and_delete()
            self._scan_enqueue()
            self._wake.wait(timeout=SCAN_INTERVAL_SECONDS)
            self._wake.clear()

    def _expired_trashed_ids(self) -> list[str]:
        retention = read_settings(self.paths)["trash_retention_days"]
        conn = db.connect(self.paths)
        try:
            rows = conn.execute(
                "SELECT icon_id, trashed_at FROM icon"
                " WHERE status = 'trashed' AND trashed_at IS NOT NULL"
            ).fetchall()
        finally:
            conn.close()
        return [row["icon_id"] for row in rows if is_expired(row["trashed_at"], retention)]

    def _is_expired(self, icon_id: str) -> bool:
        retention = read_settings(self.paths)["trash_retention_days"]
        conn = db.connect(self.paths)
        try:
            row = conn.execute(
                "SELECT status, trashed_at FROM icon WHERE icon_id = ?",
                (icon_id,),
            ).fetchone()
        finally:
            conn.close()
        if row is None or row["status"] != "trashed" or row["trashed_at"] is None:
            return False
        return is_expired(row["trashed_at"], retention)

    def _scan_enqueue(self) -> None:
        for icon_id in self._expired_trashed_ids():
            if icon_id not in self._in_flight:
                self._queued.put(icon_id)
                self._in_flight.add(icon_id)

    def _drain_and_delete(self) -> None:
        while True:
            try:
                icon_id = self._queued.get_nowait()
            except queue.Empty:
                return
            self._in_flight.discard(icon_id)
            if self._is_expired(icon_id):
                self._permanent_delete(icon_id)

    def _permanent_delete(self, icon_id: str) -> None:
        from .publish import publish_permanent_delete

        try:
            publish_permanent_delete(self.paths, icon_id=icon_id)
        except Exception:
            logger.exception("Trash Cleaner 永久删除失败 icon=%s", icon_id)


_cleaner: TrashCleaner | None = None


def start_trash_cleaner(paths: AppPaths) -> TrashCleaner:
    global _cleaner
    if _cleaner is None or _cleaner.paths != paths:
        _cleaner = TrashCleaner(paths)
    return _cleaner


def wake_cleaner() -> None:
    if _cleaner is not None:
        _cleaner.notify_settings_changed()
