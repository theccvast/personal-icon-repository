"""pending_issue 业务入口（PRD 9、6 thumbnail_failed）。

失败时以 `(kind, issue_key)` 去重：已存在则累加 attempt_count 并更新
last_error / last_attempt_at / context，不重复 INSERT；解决后按同一键清除。
"""

import time

KIND_THUMBNAIL_FAILED = "thumbnail_failed"
KIND_ICON_MISSING = "icon_missing"
KIND_UNKNOWN_FILE = "unknown_file"


def report_detection(
    conn, *, kind: str, issue_key: str, context=None, last_error=None
) -> None:
    """确保 Pending 存在（Scanner 检测发现），不累加 attempt_count。

    首次写入 attempt_count=0；重复发现只刷新 context/last_error，
    保留既有 attempt_count 与 last_attempt_at。
    """
    # created_at / last_attempt_at 统一 UTC Unix 毫秒（PRD 时间字段冻结规则）
    now = int(time.time() * 1000)
    conn.execute(
        "INSERT INTO pending_issue"
        " (kind, issue_key, context, attempt_count, last_error, created_at, last_attempt_at)"
        " VALUES (?, ?, ?, 0, ?, ?, NULL)"
        " ON CONFLICT (kind, issue_key) DO UPDATE SET"
        "   context = excluded.context,"
        "   last_error = excluded.last_error",
        (kind, issue_key, context, last_error, now),
    )


def record_failure(conn, *, kind: str, issue_key: str, context=None, last_error=None) -> None:
    """记录/去重一次处理失败。

    同一 `(kind, issue_key)` 首次写入 attempt_count=1；再次失败走
    `ON CONFLICT` 累加计数并刷新上下文与错误。
    """
    # created_at / last_attempt_at 统一 UTC Unix 毫秒（PRD 时间字段冻结规则）
    now = int(time.time() * 1000)
    conn.execute(
        "INSERT INTO pending_issue"
        " (kind, issue_key, context, attempt_count, last_error, created_at, last_attempt_at)"
        " VALUES (?, ?, ?, 1, ?, ?, ?)"
        " ON CONFLICT (kind, issue_key) DO UPDATE SET"
        "   context = excluded.context,"
        "   attempt_count = pending_issue.attempt_count + 1,"
        "   last_error = excluded.last_error,"
        "   last_attempt_at = excluded.last_attempt_at",
        (kind, issue_key, context, last_error, now, now),
    )


def clear(conn, *, kind: str, issue_key: str) -> None:
    """失败已解决（重新生成成功）时清除对应待处理项。"""
    conn.execute(
        "DELETE FROM pending_issue WHERE kind = ? AND issue_key = ?",
        (kind, issue_key),
    )
