import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from . import db
from .config import AppPaths

logger = logging.getLogger(__name__)

_WAL_CHECKPOINT_THRESHOLD = 64 * 1024 * 1024


def _wal_path(paths: AppPaths) -> Path:
    return Path(str(paths.database) + "-wal")


def _checkpoint_wal_if_large(paths: AppPaths) -> None:
    """写事务提交后的 WAL 兜底：超过阈值才强制 checkpoint，防长期膨胀（决策记录-数据库并发治理与WAL）。"""
    try:
        wal = _wal_path(paths)
        if not wal.is_file() or wal.stat().st_size <= _WAL_CHECKPOINT_THRESHOLD:
            return
        conn = db.connect(paths)
        try:
            row = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if row is not None and row[0] != 0:
                logger.debug("WAL checkpoint busy，留待下个写事务再试")
        finally:
            conn.close()
    except Exception:
        logger.exception("WAL 兜底 checkpoint 失败（不影响业务）")


@contextmanager
def transaction(paths: AppPaths) -> Iterator[sqlite3.Connection]:
    """统一写事务入口。

    Icon 创建/更新/删除、Location 维护与 Library 变更等业务写操作必须
    经由此入口执行，保证提交原子性与“每个现存 Icon 至少一条 Location”
    的下限（PRD 6.4）。具体业务函数随 Schema（批次 2）落地。
    """
    conn = db.connect(paths)
    try:
        yield conn
        conn.commit()
        _checkpoint_wal_if_large(paths)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
