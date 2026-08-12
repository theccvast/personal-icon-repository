"""待处理入口 API（PRD 7.6、13.3、批次 11）。

`GET /api/pending` 实时推导三类事项：远端先删（source_status='deleted'
且 user_status='alive' 且无 Ignore）、路径复用冲突（icon_sync_conflict
表全量）、身份文件异常（可重建：missing / corrupt / mismatch）；
`POST /api/pending/{id}/resolve` 只带 `action`，按 id 解码后包装批次 6
的 `resolve_remote_deleted` / `resolve_conflict` 与批次 11 的
`rebuild_identity_file`。
"""

from flask import jsonify, request

from .. import db, errors
from ..ids import normalize_external_id
from ..libraries import icons, identity as identity_mod
from . import api_bp, current_manager, current_paths


@api_bp.get("/pending")
def list_pending():
    paths = current_paths()
    conn = db.connect(paths)
    try:
        remote_deleted = conn.execute(
            "SELECT i.icon_id, i.display_name, l.source_path, l.source_blob_id,"
            " lib.display_name AS library_name, lib.library_id"
            " FROM icon i"
            " JOIN icon_location l"
            "   ON l.icon_id = i.icon_id AND l.library_id = i.library_id"
            " JOIN library lib ON lib.library_id = i.library_id"
            " LEFT JOIN icon_ignore ig"
            "   ON ig.library_id = i.library_id AND ig.source_path = l.source_path"
            " WHERE i.source_status = 'deleted' AND i.user_status = 'alive'"
            " AND ig.reason IS NULL"
            " ORDER BY lib.display_name COLLATE NOCASE, i.display_name COLLATE NOCASE,"
            " i.icon_id"
        ).fetchall()
        conflicts = conn.execute(
            "SELECT c.id, c.library_id, c.source_path, c.existing_icon_id,"
            " c.existing_source_blob_id, c.remote_blob_id, c.detected_at,"
            " c.last_seen_at, i.display_name, lib.display_name AS library_name"
            " FROM icon_sync_conflict c"
            " JOIN library lib ON lib.library_id = c.library_id"
            " LEFT JOIN icon i"
            "   ON i.icon_id = c.existing_icon_id AND i.library_id = c.library_id"
            " ORDER BY lib.display_name COLLATE NOCASE, c.last_seen_at, c.id"
        ).fetchall()
        libraries = conn.execute(
            "SELECT * FROM library WHERE source_type = 'git' AND sync_status = 'ready'"
            " ORDER BY library_id"
        ).fetchall()
    finally:
        conn.close()

    identity_items = []
    for row in libraries:
        detail = identity_mod.compute_identity_status(paths, dict(row))
        if detail["status"] in identity_mod.REBUILDABLE_STATUSES:
            identity_items.append(
                {
                    "id": f"identity:{row['library_id']}",
                    "type": "identity",
                    "library_id": row["library_id"],
                    "library_name": row["display_name"],
                    "display_name": "Library 身份文件",
                    "source_path": detail["target_path"],
                    "status": detail["status"],
                    "summary": detail["summary"],
                    "detected_at": None,
                }
            )

    items = [
        {
            "id": f"remote_deleted:{row['icon_id']}",
            "type": "remote_deleted",
            "library_id": row["library_id"],
            "library_name": row["library_name"],
            "icon_id": row["icon_id"],
            "display_name": row["display_name"],
            "source_path": row["source_path"],
            "detected_at": None,
        }
        for row in remote_deleted
    ]
    items.extend(
        {
            "id": f"conflict:{row['id']}",
            "type": "conflict",
            "library_id": row["library_id"],
            "library_name": row["library_name"],
            "icon_id": row["existing_icon_id"],
            "display_name": row["display_name"],
            "source_path": row["source_path"],
            "existing_source_blob_id": row["existing_source_blob_id"],
            "remote_blob_id": row["remote_blob_id"],
            "detected_at": row["detected_at"],
            "last_seen_at": row["last_seen_at"],
        }
        for row in conflicts
    )
    items.extend(identity_items)
    return jsonify({"items": items})


@api_bp.post("/pending/<path:raw_id>/resolve")
def resolve_pending(raw_id):
    paths = current_paths()
    kind, payload = _decode_pending_id(raw_id)
    body = request.get_json(silent=True) or {}
    action = body.get("action")
    if kind == "remote_deleted":
        library_id = _icon_library_id(paths, payload)
        icons.resolve_remote_deleted(paths, library_id, payload, action)
    elif kind == "conflict":
        icons.resolve_conflict(
            paths, payload, action, sync_now=current_manager().sync_now
        )
    else:
        if action != "repair":
            raise errors.ApiError(400, "invalid_action", "动作无效")
        identity_mod.rebuild_identity_file(paths, payload)
    return jsonify({"ok": True})


def _decode_pending_id(raw_id: str) -> tuple[str, object]:
    """解码待处理 id：remote_deleted:{icon_id} / conflict:{整数} / identity:{library_id}。"""
    if raw_id.startswith("remote_deleted:"):
        icon_id = normalize_external_id(raw_id[len("remote_deleted:"):])
        if icon_id is None or not icon_id.startswith("I_"):
            raise errors.ApiError(404, "pending_not_found", "待处理事项不存在")
        return "remote_deleted", icon_id
    if raw_id.startswith("conflict:"):
        value = raw_id[len("conflict:"):]
        try:
            conflict_id = int(value)
        except (TypeError, ValueError):
            conflict_id = -1
        if conflict_id < 1:
            raise errors.ApiError(404, "pending_not_found", "待处理事项不存在")
        return "conflict", conflict_id
    if raw_id.startswith("identity:"):
        library_id = normalize_external_id(raw_id[len("identity:"):])
        if library_id is None or not library_id.startswith("L_"):
            raise errors.ApiError(404, "pending_not_found", "待处理事项不存在")
        return "identity", library_id
    raise errors.ApiError(404, "pending_not_found", "待处理事项不存在")


def _icon_library_id(paths, icon_id: str) -> str:
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT library_id FROM icon WHERE icon_id = ?", (icon_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise errors.ApiError(404, "pending_not_found", "待处理事项不存在")
    return row["library_id"]
