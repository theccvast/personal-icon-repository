"""Git 图标重复候选业务（PRD 8.7）。批次 7。

重复候选不自动推导、不进待处理、无合并动作；由用户主动触发手动检查时
实时推导（同一 Library 内完整文件名 + content_hash 相同、user_status='alive'、
排除有效 duplicate_ignore 记录）；保持独立按整组语义：组内存在任一条
有效忽略记录即整组退出候选。
"""

import time

from .. import db, errors
from ..config import AppPaths
from ..names import derived_format
from ..sync.rwlock import library_lock
from ..transactions import transaction


def run_library_check(paths: AppPaths, library_id: str) -> dict:
    """手动检查 target=library：失效清理 + 候选推导 + 已保留列表。

    返回 {"candidates": [...], "kept": [...], "cleaned_count": n}。
    同一写事务内完成，保证清理后推导、kept 均基于一致状态。
    """
    with transaction(paths) as conn:
        cleaned_count = _cleanup_stale_records(conn, library_id)
        candidates = _derive_candidates(conn, library_id)
        kept = _list_kept(conn, library_id)
    return {
        "candidates": candidates,
        "kept": kept,
        "cleaned_count": cleaned_count,
    }


def keep_independent(
    paths: AppPaths, library_id: str, icon_id_a: str, icon_id_b: str
) -> tuple[dict, bool]:
    """保持独立：写入 duplicate_ignore（PRD 8.7.1）。

    校验两图标存在、均 alive、content_hash 一致；icon_id 按字典序规范化
    （a < b）避免 A-B 与 B-A 重复；已存在记录幂等返回。
    返回 (记录, 是否新建)。
    """
    icon_id_a, icon_id_b = sorted((icon_id_a, icon_id_b))
    with library_lock(library_id).write():
        with transaction(paths) as conn:
            rows = conn.execute(
                "SELECT icon_id, content_hash, user_status FROM icon"
                " WHERE library_id = ? AND icon_id IN (?, ?)",
                (library_id, icon_id_a, icon_id_b),
            ).fetchall()
            if len(rows) != 2:
                raise errors.ApiError(404, "icon_not_found", "图标不存在")
            by_id = {row["icon_id"]: row for row in rows}
            if (
                by_id[icon_id_a]["user_status"] != "alive"
                or by_id[icon_id_b]["user_status"] != "alive"
            ):
                raise errors.ApiError(
                    409, "icon_state_conflict", "已删除图标不能保持独立"
                )
            if (
                by_id[icon_id_a]["content_hash"]
                != by_id[icon_id_b]["content_hash"]
            ):
                raise errors.ApiError(
                    400, "content_hash_mismatch", "两个图标内容不一致，不能保持独立"
                )
            content_hash = by_id[icon_id_a]["content_hash"]
            existing = conn.execute(
                "SELECT id FROM duplicate_ignore WHERE library_id = ?"
                " AND icon_id_a = ? AND icon_id_b = ?",
                (library_id, icon_id_a, icon_id_b),
            ).fetchone()
            if existing is not None:
                return _kept_payload(conn, existing["id"]), False
            conn.execute(
                "INSERT INTO duplicate_ignore (library_id, icon_id_a, icon_id_b,"
                " content_hash, created_at) VALUES (?, ?, ?, ?, ?)",
                (library_id, icon_id_a, icon_id_b, content_hash, int(time.time())),
            )
            record_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            return _kept_payload(conn, record_id), True


def revoke_kept(paths: AppPaths, record_id: int) -> None:
    """撤销保持独立：删除记录后该组重新回到候选（PRD 8.7.1）。"""
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT library_id FROM duplicate_ignore WHERE id = ?", (record_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise errors.ApiError(
            404, "duplicate_ignore_not_found", "保持独立记录不存在"
        )
    library_id = row["library_id"]
    with library_lock(library_id).write():
        with transaction(paths) as conn:
            cursor = conn.execute(
                "DELETE FROM duplicate_ignore WHERE id = ?", (record_id,)
            )
            if cursor.rowcount == 0:
                raise errors.ApiError(
                    404, "duplicate_ignore_not_found", "保持独立记录不存在"
                )


def _cleanup_stale_records(conn, library_id: str) -> int:
    """清理失效记录：任一方 content_hash 与记录不一致或已逻辑删除。

    物理删除的图标由外键级联删除记录；逻辑删除（user_status='deleted'，
    icon 行仍在）不触发外键，在此顺带清理（PRD 8.7.1）。
    """
    cursor = conn.execute(
        """DELETE FROM duplicate_ignore
           WHERE library_id = ?
             AND (
               NOT EXISTS (
                   SELECT 1 FROM icon i
                   WHERE i.icon_id = duplicate_ignore.icon_id_a
                     AND i.content_hash = duplicate_ignore.content_hash
                     AND i.user_status = 'alive'
               )
               OR NOT EXISTS (
                   SELECT 1 FROM icon i
                   WHERE i.icon_id = duplicate_ignore.icon_id_b
                     AND i.content_hash = duplicate_ignore.content_hash
                     AND i.user_status = 'alive'
               )
             )""",
        (library_id,),
    )
    return cursor.rowcount


def _derive_candidates(conn, library_id: str) -> list:
    """候选组推导：同一 Library 内 original_name + content_hash 分组，
    user_status='alive'、组内 ≥2 图标，且组内无任何有效忽略记录（整组语义）。
    """
    groups = conn.execute(
        """SELECT i.original_name, i.content_hash
           FROM icon i
           WHERE i.library_id = ?
             AND i.user_status = 'alive'
           GROUP BY i.original_name, i.content_hash
           HAVING COUNT(*) > 1
              AND NOT EXISTS (
                  SELECT 1
                  FROM duplicate_ignore d
                  JOIN icon ia
                    ON ia.icon_id = d.icon_id_a AND ia.library_id = d.library_id
                  JOIN icon ib
                    ON ib.icon_id = d.icon_id_b AND ib.library_id = d.library_id
                  WHERE d.library_id = i.library_id
                    AND d.content_hash = i.content_hash
                    AND (ia.original_name = i.original_name
                         OR ib.original_name = i.original_name)
              )""",
        (library_id,),
    ).fetchall()
    candidates = []
    for group in groups:
        icons = conn.execute(
            """SELECT icon_id, display_name FROM icon
               WHERE library_id = ? AND user_status = 'alive'
                 AND original_name = ? AND content_hash = ?
               ORDER BY icon_id""",
            (library_id, group["original_name"], group["content_hash"]),
        ).fetchall()
        candidates.append(
            {
                "original_name": group["original_name"],
                "format": derived_format(group["original_name"]),
                "content_hash": group["content_hash"],
                "icons": [
                    {"icon_id": row["icon_id"], "display_name": row["display_name"]}
                    for row in icons
                ],
            }
        )
    return candidates


_KEPT_SELECT = (
    "SELECT d.id, d.icon_id_a, d.icon_id_b, d.content_hash, d.created_at,"
    " ia.display_name AS display_name_a, ib.display_name AS display_name_b"
    " FROM duplicate_ignore d"
    " JOIN icon ia ON ia.icon_id = d.icon_id_a AND ia.library_id = d.library_id"
    " JOIN icon ib ON ib.icon_id = d.icon_id_b AND ib.library_id = d.library_id"
)


def _list_kept(conn, library_id: str) -> list:
    """已保留列表：有效记录 + 双方图标展示信息。"""
    rows = conn.execute(
        _KEPT_SELECT + " WHERE d.library_id = ? ORDER BY d.id", (library_id,)
    ).fetchall()
    return [_kept_payload_from_row(row) for row in rows]


def _kept_payload(conn, record_id: int) -> dict:
    """单条已保留记录载荷（新建/幂等返回用）。"""
    row = conn.execute(_KEPT_SELECT + " WHERE d.id = ?", (record_id,)).fetchone()
    if row is None:
        raise errors.ApiError(
            404, "duplicate_ignore_not_found", "保持独立记录不存在"
        )
    return _kept_payload_from_row(row)


def _kept_payload_from_row(row) -> dict:
    return {
        "id": row["id"],
        "icon_id_a": row["icon_id_a"],
        "icon_id_b": row["icon_id_b"],
        "content_hash": row["content_hash"],
        "created_at": row["created_at"],
        "icon_a": {
            "icon_id": row["icon_id_a"],
            "display_name": row["display_name_a"],
        },
        "icon_b": {
            "icon_id": row["icon_id_b"],
            "display_name": row["display_name_b"],
        },
    }
