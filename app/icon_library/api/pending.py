"""待处理入口 API（H-004、H-012）。

`GET /api/pending` 正式读取 `pending_issue` 表；`POST /api/pending/{id}/resolve`
按 id 定位并执行用户选择动作。allowed actions 由 kind + context 动态生成，
不持久化到 DB。
"""

import json

from flask import jsonify, request

from .. import db, errors
from ..transactions import transaction
from . import api_bp, current_paths

_BASE_ACTIONS = {
    "thumbnail_failed": ["regenerate_thumbnail"],
    "icon_missing": ["upload_replace", "search_candidate", "trash"],
    "unknown_file": ["import", "delete"],
}
_DISMISS = "dismiss"


@api_bp.get("/pending")
def list_pending():
    paths = current_paths()
    conn = db.connect(paths)
    try:
        rows = conn.execute(
            "SELECT * FROM pending_issue ORDER BY kind, issue_key"
        ).fetchall()
    finally:
        conn.close()
    return jsonify({"items": [_item(row) for row in rows]})


@api_bp.post("/pending/<int:row_id>/resolve")
def resolve_pending(row_id):
    paths = current_paths()
    row = _get_pending(paths, row_id)
    body = _request_body()
    action = body.get("action")
    context = _parse_context(row["context"])
    if action == _DISMISS:
        _dismiss(paths, row_id)
        return jsonify({"ok": True})
    if action not in _allowed_actions(row["kind"], context):
        raise errors.ApiError(400, "invalid_action", "动作无效")
    _dispatch(paths, row, action, context, body)
    return jsonify({"ok": True})


def _request_body() -> dict:
    """同时支持 JSON 与 multipart（H-007 upload_replace 需上传文件）。"""
    if request.content_type and request.content_type.startswith("multipart/form-data"):
        return {**request.form}
    return request.get_json(silent=True) or {}


def _truthy(value) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return value.lower() in ("1", "true", "yes", "on")
    return bool(value)


def _dispatch(paths, row, action, context, body) -> None:
    from .. import repair

    icon_id = context.get("icon_id")
    issue_key = row["issue_key"]
    if action == "search_candidate":
        candidate_id = body.get("candidate_id")
        if not candidate_id:
            raise errors.ApiError(400, "missing_candidate_id", "缺少候选 ID")
        repair.repair_from_candidate(paths, icon_id, candidate_id)
    if action == "regenerate_thumbnail":
        repair.regenerate_thumbnail(paths, icon_id)
    elif action == "restore_from_source":
        repair.restore_from_source(paths, icon_id, context.get("source_url"))
    elif action == "upload_replace":
        _upload_replace(paths, icon_id, context, body, repair)
    elif action == "trash":
        repair.trash_icon_missing(paths, icon_id)
    elif action == "import":
        repair.import_unknown_file(
            paths, issue_key, force_overwrite=_truthy(body.get("force_overwrite"))
        )
    elif action == "delete":
        repair.delete_unknown_file(paths, issue_key)


def _upload_replace(paths, icon_id, context, body, repair) -> None:
    from .. import uploads
    from ..names import normalize_filename
    from ..uploads.common import unlink_quiet

    file = request.files.get("file")
    if file is None:
        raise errors.ApiError(400, "missing_file", "未提供替换文件")
    target_name = normalize_filename(body.get("filename") or "")
    if not target_name:
        target_name = normalize_filename(file.filename or "") or context.get("filename")
    if not target_name:
        raise errors.ApiError(400, "invalid_filename", "无法识别替换文件名")
    temporary_path, content_hash = uploads.stage_upload_file(paths, target_name, file)
    try:
        repair.upload_replace(paths, icon_id, temporary_path, content_hash, target_name)
    finally:
        unlink_quiet(temporary_path)


def _item(row) -> dict:
    context = _parse_context(row["context"])
    return {
        "id": row["id"],
        "kind": row["kind"],
        "issue_key": row["issue_key"],
        "context": context,
        "attempt_count": row["attempt_count"],
        "last_error": row["last_error"],
        "created_at": row["created_at"],
        "last_attempt_at": row["last_attempt_at"],
        "actions": _allowed_actions(row["kind"], context) + [_DISMISS],
    }


def _allowed_actions(kind: str, context: dict) -> list[str]:
    actions = list(_BASE_ACTIONS.get(kind, []))
    if kind == "icon_missing" and context.get("source_url"):
        actions.insert(0, "restore_from_source")
    return actions


def _get_pending(paths, row_id):
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT * FROM pending_issue WHERE id = ?", (row_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise errors.ApiError(404, "pending_not_found", "待处理事项不存在")
    return row


def _dismiss(paths, row_id) -> None:
    with transaction(paths) as conn:
        cursor = conn.execute(
            "DELETE FROM pending_issue WHERE id = ?", (row_id,)
        )
        if cursor.rowcount == 0:
            raise errors.ApiError(404, "pending_not_found", "待处理事项不存在")


def _parse_context(value) -> dict:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, dict) else {}
    except (TypeError, ValueError):
        return {}
