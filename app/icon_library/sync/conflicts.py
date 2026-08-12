"""路径复用冲突写入与发布时计划校验（PRD 8.6）。批次 6。"""

import time

from ..notifications import insert_notification
from ..transactions import transaction
from .records import insert_terminal_record
from .rwlock import library_lock


def handle_conflicts(
    paths, library_id, plan, revision, started_at, trigger
) -> None:
    """冲突分支：本次同步整体停止，写冲突记录、conflict 终态与通知（PRD 8.6）。"""
    now = int(time.time())
    with library_lock(library_id).write():
        with transaction(paths) as conn:
            for conflict in plan["conflicts"]:
                if conflict["conflict_id"] is not None:
                    conn.execute(
                        "UPDATE icon_sync_conflict SET remote_blob_id = ?,"
                        " remote_revision = ?, last_seen_at = ? WHERE id = ?",
                        (conflict["remote_blob_id"], revision, now,
                         conflict["conflict_id"]),
                    )
                else:
                    conn.execute(
                        "INSERT INTO icon_sync_conflict (library_id, source_path,"
                        " existing_icon_id, existing_source_blob_id, remote_blob_id,"
                        " kind, remote_revision, detected_at, last_seen_at)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (library_id, conflict["source_path"],
                         conflict["existing_icon_id"],
                         conflict["existing_source_blob_id"],
                         conflict["remote_blob_id"], conflict["kind"],
                         revision, now, now),
                    )
            for source_path in plan["conflict_stale"]:
                conn.execute(
                    "DELETE FROM icon_sync_conflict WHERE library_id = ? AND source_path = ?",
                    (library_id, source_path),
                )
            summary = (
                f"检测到 {len(plan['conflicts'])} 条路径复用冲突，本次同步已停止"
            )
            insert_terminal_record(
                conn, library_id=library_id, status="conflict",
                started_at=started_at, finished_at=now,
                observed_remote_revision=revision, summary=summary,
                trigger=trigger,
            )
            insert_notification(conn, "sync_conflict", summary, library_id=library_id)


def validate_plan_locked(conn, library_id, plan) -> dict:
    """发布时计划校验：write 锁内逐项复核前提，返回有效项过滤后的计划。

    过期项跳过（不发布文件、不更新 DB、不计数），语义自然落入下次同步。
    """
    create, replace, migrate, remote_deleted, ignore_restores = [], [], [], [], []
    for entry in plan["create"]:
        if (
            conn.execute(
                "SELECT 1 FROM icon_location WHERE library_id = ? AND source_path = ?",
                (library_id, entry["source_path"]),
            ).fetchone()
            is None
        ):
            create.append(entry)
    for entry in plan["replace"]:
        if plan_state_ok(conn, library_id, entry["source_path"]):
            replace.append(entry)
    for source_path in plan["remote_deleted"]:
        if plan_state_ok(conn, library_id, source_path):
            remote_deleted.append(source_path)
    for item in plan["ignore_restores"]:
        if (
            conn.execute(
                "SELECT 1 FROM icon_ignore WHERE library_id = ? AND source_path = ?"
                " AND reason = 'preserve_source_deleted'",
                (library_id, item["source_path"]),
            ).fetchone()
            is not None
        ):
            ignore_restores.append(item)
    for item in plan["migrate"]:
        if _migrate_state_ok(conn, library_id, item):
            migrate.append(item)
    return {
        "create": create,
        "replace": replace,
        "migrate": migrate,
        "remote_deleted": remote_deleted,
        "ignore_restores": ignore_restores,
        "conflict_stale": list(plan["conflict_stale"]),
    }





def _migrate_state_ok(conn, library_id, item) -> bool:
    """迁移前提：旧位置仍存在、同 Blob、双 alive、无 Ignore，新路径未被占用。"""
    row = conn.execute(
        """SELECT i.source_status, i.user_status, l.source_blob_id,
                  ig.reason AS ignore_reason
           FROM icon i
           JOIN icon_location l
             ON l.icon_id = i.icon_id AND l.library_id = i.library_id
           LEFT JOIN icon_ignore ig
             ON ig.library_id = l.library_id AND ig.source_path = l.source_path
           WHERE l.library_id = ? AND l.source_path = ?""",
        (library_id, item["old_source_path"]),
    ).fetchone()
    if row is None:
        return False
    if (
        row["source_status"] != "alive"
        or row["user_status"] != "alive"
        or row["ignore_reason"] is not None
        or row["source_blob_id"] != item["blob_id"]
    ):
        return False
    return (
        conn.execute(
            "SELECT 1 FROM icon_location WHERE library_id = ? AND source_path = ?",
            (library_id, item["new_source_path"]),
        ).fetchone()
        is None
    )


def plan_state_ok(conn, library_id, source_path) -> bool:
    """replace / remote_deleted 前提：仍双 alive 且无 Ignore。"""
    row = conn.execute(
        """SELECT i.source_status, i.user_status, ig.reason AS ignore_reason
           FROM icon i
           JOIN icon_location l
             ON l.icon_id = i.icon_id AND l.library_id = i.library_id
           LEFT JOIN icon_ignore ig
             ON ig.library_id = l.library_id AND ig.source_path = l.source_path
           WHERE l.library_id = ? AND l.source_path = ?""",
        (library_id, source_path),
    ).fetchone()
    return (
        row is not None
        and row["source_status"] == "alive"
        and row["user_status"] == "alive"
        and row["ignore_reason"] is None
    )
