"""通知入口 API（PRD 7.7、8.8.2、批次 11）。

通知只承载已发生、不可改变的事实；除标记已读外无其他操作，保留历史。
`GET /api/notifications` 倒序分页；`POST /api/notifications/{id}/read`
逐条已读（幂等）；`POST /api/notifications/read-all` 全部已读。
"""

import time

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
                "SELECT COUNT(*) AS count FROM notification WHERE read_at IS NULL"
            ).fetchone()["count"]
            rows = conn.execute(
                "SELECT * FROM notification WHERE read_at IS NULL"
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
    items = [dict(row) for row in rows]
    _mark_deleted(paths, items)
    return jsonify({"items": items, "total": total})


def _mark_deleted(paths, items: list[dict]) -> None:
    """Library 删除后通知保留：附加 `library_deleted` 供前端显示原始名称（PRD 7.7）。"""
    ids = {item["library_id"] for item in items if item.get("library_id")}
    if not ids:
        return
    conn = db.connect(paths)
    try:
        placeholders = ", ".join("?" for _ in ids)
        existing = {
            row["library_id"]
            for row in conn.execute(
                f"SELECT library_id FROM library WHERE library_id IN ({placeholders})",
                list(ids),
            )
        }
    finally:
        conn.close()
    for item in items:
        if item.get("library_id") and item["library_id"] not in existing:
            item["library_deleted"] = True


@api_bp.post("/notifications/<int:notification_id>/read")
def mark_notification_read(notification_id):
    paths = current_paths()
    now = int(time.time())
    with transaction(paths) as conn:
        cursor = conn.execute(
            "UPDATE notification SET read_at = COALESCE(read_at, ?)"
            " WHERE id = ?",
            (now, notification_id),
        )
        if cursor.rowcount == 0:
            raise errors.ApiError(404, "notification_not_found", "通知不存在")
    return "", 204


@api_bp.post("/notifications/read-all")
def mark_all_notifications_read():
    paths = current_paths()
    now = int(time.time())
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE notification SET read_at = COALESCE(read_at, ?)"
            " WHERE read_at IS NULL",
            (now,),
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
