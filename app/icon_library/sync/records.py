"""同步记录写入与裁剪（PRD 6.7、11.7）。"""

import time
from pathlib import Path

from ..transactions import transaction


def insert_icon(conn, library_id, item) -> None:
    conn.execute(
        "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
        " content_hash, source_status, user_status)"
        " VALUES (?, ?, ?, ?, ?, 'alive', 'alive')",
        (
            item["icon_id"],
            library_id,
            Path(item["source_path"]).name,
            Path(item["source_path"]).name,
            item["content_hash"],
        ),
    )
    conn.execute(
        "INSERT INTO icon_location (library_id, local_path, icon_id, source_path,"
        " source_blob_id) VALUES (?, ?, ?, ?, ?)",
        (
            library_id,
            item["source_path"],
            item["icon_id"],
            item["source_path"],
            item["blob_id"],
        ),
    )


def insert_sync_record(
    conn, *, library_id, trigger, status, started_at, finished_at,
    observed_remote_revision, added, modified, deleted,
) -> None:
    conn.execute(
        "INSERT INTO sync_record (library_id, trigger, status, started_at,"
        " finished_at, observed_remote_revision, added_count, modified_count,"
        " deleted_count, error_summary)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)",
        (
            library_id,
            trigger,
            status,
            started_at,
            finished_at,
            observed_remote_revision,
            added,
            modified,
            deleted,
        ),
    )
    trim_sync_records(conn, library_id)


def trim_sync_records(conn, library_id) -> None:
    """按保留上限裁剪 sync_record；与通知裁剪一致，复用事务内连接读取 settings。"""
    row = conn.execute(
        "SELECT sync_record_retention_limit FROM settings WHERE id = 1"
    ).fetchone()
    if row is None:
        return
    limit = row["sync_record_retention_limit"]
    conn.execute(
        "DELETE FROM sync_record WHERE library_id = ? AND id NOT IN ("
        " SELECT id FROM sync_record WHERE library_id = ?"
        " ORDER BY started_at DESC, id DESC LIMIT ?)",
        (library_id, library_id, limit),
    )


def record_success_no_change(paths, library_id, revision, started_at, trigger) -> None:
    now = int(time.time())
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE library SET last_successful_sync_at = ? WHERE library_id = ?",
            (now, library_id),
        )
        insert_sync_record(
            conn, library_id=library_id, trigger=trigger, status="success",
            started_at=started_at, finished_at=now,
            observed_remote_revision=revision, added=0, modified=0, deleted=0,
        )


def record_processed_no_publish(
    paths, library_id, revision, started_at, trigger, sync_dirs=None
) -> None:
    """远端 Revision 变化但无实际发布变更：success 零计数并推进基线。

    `sync_dirs` 为本次扫描使用的同步目录范围；扫描完成后同步快照，
    供下次增量同步判断"范围是否变化"（PRD 8.5.2 无变化快速返回）。
    """
    now = int(time.time())
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE library SET last_remote_revision = ?, last_successful_sync_at = ?,"
            " last_synced_dirs = ?"
            " WHERE library_id = ?",
            (revision, now, _json_dirs(sync_dirs), library_id),
        )
        insert_sync_record(
            conn, library_id=library_id, trigger=trigger, status="success",
            started_at=started_at, finished_at=now,
            observed_remote_revision=revision, added=0, modified=0, deleted=0,
        )


def write_terminal_record(
    paths, library_id, status, started_at, revision, summary, trigger, detail=None
) -> None:
    now = int(time.time())
    with transaction(paths) as conn:
        insert_terminal_record(
            conn, library_id=library_id, status=status,
            started_at=started_at, finished_at=now,
            observed_remote_revision=revision, summary=summary, trigger=trigger,
            detail=detail,
        )


def insert_terminal_record(
    conn, *, library_id, status, started_at, finished_at,
    observed_remote_revision, summary, trigger, detail=None,
) -> None:
    """在既有事务内写入终态 sync_record（失败/取消/冲突共用）。"""
    conn.execute(
        "INSERT INTO sync_record (library_id, trigger, status, started_at,"
        " finished_at, observed_remote_revision, added_count, modified_count,"
        " deleted_count, error_summary, error_detail)"
        " VALUES (?, ?, ?, ?, ?, ?, 0, 0, 0, ?, ?)",
        (library_id, trigger, status, started_at, finished_at,
         observed_remote_revision, summary, detail),
    )
    trim_sync_records(conn, library_id)


def _json_dirs(sync_dirs) -> str:
    import json

    return json.dumps(sync_dirs or [])
