"""local_publish_journal 生命周期（E-003/E-004）。"""

import time

from ..config import AppPaths
from ..transactions import transaction

VALID_OPERATIONS = ("create", "overwrite", "permanent_delete", "rename")


def begin_publish(paths: AppPaths, *, operation: str, target_icon_id: str) -> int:
    """创建 phase='preparing' 发布日志，返回 job_id（E-003）。"""
    if operation not in VALID_OPERATIONS:
        raise ValueError(f"未知 publish operation：{operation}")
    with transaction(paths) as conn:
        cursor = conn.execute(
            "INSERT INTO local_publish_journal"
            " (operation, target_icon_id, phase, created_at)"
            " VALUES (?, ?, 'preparing', ?)",
            # 时间字段统一 UTC Unix 毫秒（PRD 时间字段冻结规则）
            (operation, target_icon_id, int(time.time() * 1000)),
        )
        return cursor.lastrowid


def activate_publish(paths: AppPaths, job_id: int, manifest_sha: str) -> None:
    """写入 manifest_sha256 并将日志流转为 publishing（E-004）。"""
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE local_publish_journal"
            " SET phase = 'publishing', manifest_sha256 = ? WHERE id = ?",
            (manifest_sha, job_id),
        )


def mark_committed(conn, job_id: int) -> None:
    """在同一写事务内把日志置为 committed（由引擎在 icon 变更事务中调用）。"""
    conn.execute(
        "UPDATE local_publish_journal SET phase = 'committed' WHERE id = ?",
        (job_id,),
    )


def delete_journal(paths: AppPaths, job_id: int) -> None:
    with transaction(paths) as conn:
        conn.execute("DELETE FROM local_publish_journal WHERE id = ?", (job_id,))
