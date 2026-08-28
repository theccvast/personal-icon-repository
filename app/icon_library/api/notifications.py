"""通知入口 API（PRD Notification Center、I-005）。

通知只承载已发生、不可改变的事实；除标记已读外无其他操作，保留历史。
数据模型为 `is_read = 0/1`，不使用 `read_at`。
`GET /api/notifications` 倒序分页；`POST /api/notifications/{id}/read` 逐条已读
（幂等）；`POST /api/notifications/read-all` 全部已读。
"""

from flask import jsonify, request

from .. import db, errors
from ..transactions import transaction
from . import api_bp, current_paths

MAX_PAGE_SIZE = 200
DEFAULT_PAGE_SIZE = 50


@api_bp.get("/notifications")
def list_notifications():
    paths = current_paths()
    limit, offset = _pagination()
    unread = request.args.get("unread") in ("1", "true", "yes")
    conn = db.connect(paths)
    try:
        if unread:
            total = conn.execute(
                "SELECT COUNT(*) AS count FROM notification WHERE is_read = 0"
            ).fetchone()["count"]
            rows = conn.execute(
                "SELECT * FROM notification WHERE is_read = 0"
                " ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        else:
            total = conn.execute(
                "SELECT COUNT(*) AS count FROM notification"
            ).fetchone()["count"]
            rows = conn.execute(
                "SELECT * FROM notification ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
    finally:
        conn.close()
    return jsonify({"items": [dict(row) for row in rows], "total": total})


@api_bp.post("/notifications/<int:notification_id>/read")
def mark_notification_read(notification_id):
    paths = current_paths()
    with transaction(paths) as conn:
        cursor = conn.execute(
            "UPDATE notification SET is_read = 1 WHERE id = ?",
            (notification_id,),
        )
        if cursor.rowcount == 0:
            raise errors.ApiError(404, "notification_not_found", "通知不存在")
    return "", 204


@api_bp.post("/notifications/read-all")
def mark_all_notifications_read():
    paths = current_paths()
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE notification SET is_read = 1 WHERE is_read = 0",
        )
    return "", 204


def _pagination() -> tuple[int, int]:
    args = request.args
    limit = _positive_int(args.get("limit"), DEFAULT_PAGE_SIZE, "limit")
    offset = _positive_int(args.get("offset"), 0, "offset", allow_zero=True)
    return min(limit, MAX_PAGE_SIZE), offset


def _positive_int(value, default, name, *, allow_zero=False):
    if value is None or value == "":
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise errors.ApiError(400, "invalid_pagination", "分页参数必须是整数")
    if number < 0 or (number == 0 and not allow_zero):
        raise errors.ApiError(400, "invalid_pagination", "分页参数必须为正整数")
    return number
