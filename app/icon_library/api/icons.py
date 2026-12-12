"""图标对象管理 API（PRD 13.2、Phase R R-002）。

2.0 新模型：`GET /api/icons` 列出 Local Icon Object（新 `icon` 表），支持
status=active/trashed/all、按 filename 搜索、分页；Rename 走 `publish_rename`；
source 从 `formal_path` 定位。Trash / Restore / Permanent Delete / Thumbnail
沿用新模型入口。
"""

from flask import Response, jsonify, request, send_file

from .. import db, errors, source, thumbnails
from ..content import content_type
from ..icons.storage import formal_path
from ..ids import normalize_external_id
from ..names import derived_format
from ..publish import publish_permanent_delete, publish_rename
from ..settings import read_settings
from ..trash import clear_trash, is_expired, restore_icon, trash_icon
from ..transactions import transaction
from . import api_bp, current_paths


def _icon_item(row, retention_days: int | None = None) -> dict:
    trashed_at = row["trashed_at"]
    return {
        "icon_id": row["icon_id"],
        "source_id": row["source_id"],
        "source_name": row["source_name"],
        # 当前图标网格仍使用 display_name / original_name；来源身份只使用 source_id。
        "display_name": row["filename"],
        "original_name": row["filename"],
        "thumbnail_url": "/api/icons/" + row["icon_id"] + "/thumbnail",
        "filename": row["filename"],
        "format": derived_format(row["filename"]),
        "status": row["status"],
        "file_status": row["file_status"],
        "content_hash": row["content_hash"],
        "source_url": row["source_url"],
        "trashed_at": trashed_at,
        "retention_expired": bool(
            row["status"] == "trashed"
            and trashed_at is not None
            and retention_days is not None
            and is_expired(trashed_at, retention_days)
        ),
    }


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


@api_bp.get("/icons")
def list_icons():
    paths = current_paths()
    args = request.args
    retention_days = read_settings(paths).get("trash_retention_days")
    status = args.get("status") or "active"
    if status not in ("active", "trashed", "all"):
        raise errors.ApiError(400, "invalid_status", "status 必须为 active/trashed/all")
    page_size = min(_positive_int(args.get("page_size"), 60, "page_size"), 180)
    page = max(1, _positive_int(args.get("page"), 1, "page", allow_zero=True))
    offset = (page - 1) * page_size
    q = (args.get("q") or "").strip()
    src = (args.get("source") or "").strip()
    initial = (args.get("initial") or "").strip()

    where = []
    params = []
    if status != "all":
        where.append("icon.status = ?")
        params.append(status)
    if q:
        where.append("icon.filename LIKE ? ESCAPE '\\' COLLATE NOCASE")
        params.append(f"%{q}%")
    if initial:
        where.append("icon.filename LIKE ? ESCAPE '\\' COLLATE NOCASE")
        params.append(initial[0].upper() + "%")
    if src and src != "all":
        source_id = normalize_external_id(src)
        if source_id is None or not source_id.startswith("S_"):
            raise errors.ApiError(
                400, "invalid_source_id", "source 必须为完整 Source ID"
            )
        where.append("icon.source_id = ?")
        params.append(source_id)
    where_sql = f" WHERE {' AND '.join(where)}" if where else ""

    conn = db.connect(paths)
    try:
        total = conn.execute(
            f"SELECT COUNT(*) FROM icon{where_sql}", params
        ).fetchone()[0]
        rows = conn.execute(
            f"SELECT icon.*, s.name AS source_name FROM icon "
            f"JOIN source AS s ON s.source_id = icon.source_id{where_sql}"
            " ORDER BY filename COLLATE NOCASE, icon_id"
            " LIMIT ? OFFSET ?",
            params + [page_size, offset],
        ).fetchall()
    finally:
        conn.close()
    return jsonify({
        "items": [_icon_item(row, retention_days) for row in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_count": total,
    })


@api_bp.patch("/icons/<raw_id>")
def rename_icon(raw_id):
    paths = current_paths()
    icon_id = _normalize_icon_id(raw_id)
    body = request.get_json(silent=True) or {}
    unknown = set(body) - {"filename", "display_name"}
    if unknown:
        raise errors.ApiError(400, "unknown_field", "仅支持修改 filename")
    new_filename = body.get("filename") or body.get("display_name")
    if not isinstance(new_filename, str) or not new_filename.strip():
        raise errors.ApiError(400, "invalid_filename", "文件名不能为空")
    try:
        publish_rename(paths, icon_id=icon_id, new_filename=new_filename.strip())
    except ValueError as error:
        message = str(error)
        code = "conflict_name_exists" if "已存在" in message else "invalid_filename"
        raise errors.ApiError(409, code, message) from error
    return jsonify({"icon_id": icon_id, "filename": new_filename.strip()})


@api_bp.get("/icons/<raw_id>/thumbnail")
def icon_thumbnail(raw_id):
    paths = current_paths()
    icon_id = _normalize_icon_id(raw_id)
    icon = _get_icon(paths, icon_id)
    if icon is None:
        raise errors.ApiError(404, "icon_not_found", "图标不存在")
    thumbnail = thumbnails.thumbnail_path(paths, icon_id)
    if thumbnail.is_file():
        return send_file(thumbnail, mimetype="image/webp")
    source = formal_path(paths, icon)
    if source.is_file():
        thumbnails.request_rebuild(paths, icon_id, str(source))
    return Response(thumbnails.PLACEHOLDER_SVG, mimetype="image/svg+xml")


@api_bp.get("/icons/<raw_id>/source")
def icon_source(raw_id):
    paths = current_paths()
    icon_id = _normalize_icon_id(raw_id)
    icon = _get_icon(paths, icon_id)
    if icon is None:
        raise errors.ApiError(404, "icon_not_found", "图标不存在")
    source = formal_path(paths, icon)
    if not source.is_file():
        raise errors.ApiError(404, "icon_file_missing", "图标文件不存在")
    return send_file(source, mimetype=content_type(derived_format(icon["filename"])))


@api_bp.delete("/icons/<raw_id>")
def delete_icon(raw_id):
    """默认删除改为 Trash：active → trashed + trashed_at（G-005），不删物理文件。"""
    paths = current_paths()
    icon_id = _normalize_icon_id(raw_id)
    try:
        trash_icon(paths, icon_id)
    except KeyError:
        raise errors.ApiError(404, "icon_not_found", "图标不存在")
    return "", 204


@api_bp.post("/icons/<raw_id>/restore")
def restore_icon_endpoint(raw_id):
    """Trash 恢复：trashed → active + trashed_at=NULL（G-006），不自造文件。"""
    paths = current_paths()
    icon_id = _normalize_icon_id(raw_id)
    try:
        file_status = restore_icon(paths, icon_id)
    except KeyError:
        raise errors.ApiError(404, "icon_not_found", "图标不存在")
    except ValueError as error:
        raise errors.ApiError(409, "icon_not_trashed", str(error))
    return jsonify({"icon_id": icon_id, "status": "active", "file_status": file_status})


@api_bp.post("/icons/<raw_id>/permanent-delete")
def permanent_delete_endpoint(raw_id):
    """显式永久删除（G-007）：仅此入口/回收器调用 publish_permanent_delete。"""
    paths = current_paths()
    icon_id = _normalize_icon_id(raw_id)
    with transaction(paths) as conn:
        row = conn.execute(
            "SELECT 1 FROM icon WHERE icon_id = ?", (icon_id,)
        ).fetchone()
        if row is None:
            raise errors.ApiError(404, "icon_not_found", "图标不存在")
    try:
        publish_permanent_delete(paths, icon_id=icon_id)
    except ValueError as error:
        raise errors.ApiError(404, "icon_not_found", str(error))
    return "", 204



@api_bp.post("/icons/trash/clear")
def clear_trash_endpoint():
    """清空回收站（G-007 合法触发来源）：逐对象永久删除。"""
    return jsonify(clear_trash(current_paths()))


@api_bp.get("/libraries")
def list_libraries_compat():
    """1.0 页面兼容：把 2.0 Source 以 1.0 库结构返回，并按类别分组。"""
    paths = current_paths()
    items = []
    for item in source.list_sources(paths):
        provider_type = (item.get("provider_type") or "").lower()
        if "github" in provider_type:
            category = "repo"
        elif "url_icon_resolver" in provider_type or "resolver" in provider_type:
            category = "resolver"
        else:
            category = "api"
        items.append({
            "library_id": item["source_id"],
            "display_name": item["name"],
            "category": category,
        })
    return jsonify(items)


def _normalize_icon_id(raw_id) -> str:
    icon_id = normalize_external_id(raw_id)
    if icon_id is None or not icon_id.startswith("I_"):
        raise errors.ApiError(400, "invalid_icon_id", "图标 ID 无效")
    return icon_id


def _get_icon(paths, icon_id: str):
    conn = db.connect(paths)
    try:
        return conn.execute(
            "SELECT * FROM icon WHERE icon_id = ?", (icon_id,)
        ).fetchone()
    finally:
        conn.close()
