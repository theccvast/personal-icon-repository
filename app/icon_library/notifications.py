"""通知写入（PRD 7.7、8.8.2、11.10）。

通知只承载已发生、用户不可改变的事实；落库时写入 Library 显示名称快照
（`library_name`），删除后仍可展示原始名称；新增后按
`settings.notification_retention_limit` 裁剪删除最早的通知，不永久累积。
"""

import time


def insert_notification(conn, kind: str, summary: str, *, library_id=None, ref_id=None, detail=None, library_name=None) -> None:
    """在既有连接（通常为统一写事务）内写入一条通知。

    `library_name` 为落库时的显示名称快照；未提供且 `library_id` 指向
    现存 Library 时，用同一连接查询该行 `display_name` 作为快照。
    """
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
    """按 `notification_retention_limit` 裁剪：删除超过上限的最早通知（PRD 7.7）。"""
    row = conn.execute(
        "SELECT notification_retention_limit FROM settings WHERE id = 1"
    ).fetchone()
    if row is None:
        return
    limit = row["notification_retention_limit"]
    conn.execute(
        "DELETE FROM notification WHERE id IN ("
        " SELECT id FROM notification"
        " ORDER BY id DESC LIMIT -1 OFFSET ?)",
        (limit,),
    )
