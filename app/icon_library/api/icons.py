"""图标对象管理 API（PRD 13.2）。批次 4 覆盖 Upload；批次 6 扩展 Git 删除；批次 8 增加列表与改名。"""

from flask import Response, jsonify, request, send_file

from .. import db, errors, thumbnails, uploads
from ..content import content_type
from ..ids import normalize_external_id
from ..libraries import icons, icons_query
from ..names import derived_format
from . import api_bp, current_paths, current_unavailable


@api_bp.get("/icons")
def list_icons():
    args = request.args
    paths = current_paths()
    unavailable = current_unavailable()
    source = icons_query.normalize_source(args.get("source"))
    if source in unavailable:
        raise errors.ApiError(503, "core_unavailable", unavailable[source])
    exclude = frozenset(unavailable) if source == "all" else None
    result = icons_query.query_icons(
        paths,
        page_size=icons_query.normalize_page_size(args.get("page_size")),
        page=icons_query.normalize_page(args.get("page")),
        source=source,
        q=args.get("q") or "",
        fields=icons_query.normalize_fields(args.get("fields")),
        formats=icons_query.normalize_formats(args.get("formats")),
        initial=icons_query.normalize_initial(args.get("initial")),
        after_display_name=args.get("after_display_name"),
        after_icon_id=args.get("after_icon_id"),
        exclude_libraries=exclude,
    )
    return jsonify(result)


@api_bp.patch("/icons/<raw_id>")
def rename_icon(raw_id):
    paths = current_paths()
    icon_id = _normalize_icon_id(raw_id)
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT library_id FROM icon WHERE icon_id = ?", (icon_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise errors.ApiError(404, "icon_not_found", "图标不存在")
    _ensure_icon_available(row["library_id"])
    if row["library_id"] == "upload":
        raise errors.ApiError(
            400, "unsupported_icon_source", "Upload 图标不支持改名"
        )
    body = request.get_json(silent=True) or {}
    unknown = set(body) - {"display_name"}
    if unknown:
        raise errors.ApiError(400, "unknown_field", "仅支持修改 display_name")
    display_name = body.get("display_name")
    if not isinstance(display_name, str) or not display_name.strip():
        raise errors.ApiError(400, "invalid_display_name", "显示名称不能为空")
    display_name = display_name.strip()
    return jsonify(
        icons.rename_icon(paths, row["library_id"], icon_id, display_name)
    )


@api_bp.get("/icons/<raw_id>/thumbnail")
def icon_thumbnail(raw_id):
    paths = current_paths()
    icon_id = _normalize_icon_id(raw_id)
    if uploads.get_icon(paths, icon_id) is None:
        raise errors.ApiError(404, "icon_not_found", "图标不存在")
    _ensure_icon_available_by_id(icon_id)
    thumbnail = thumbnails.thumbnail_path(paths, icon_id)
    if thumbnail.is_file():
        return send_file(thumbnail, mimetype="image/webp")
    location = uploads.get_location(paths, icon_id)
    if location is not None:
        directory_name = None
        if location["library_id"] != "upload":
            conn = db.connect(paths)
            try:
                lib = conn.execute(
                    "SELECT directory_name FROM library WHERE library_id = ?",
                    (location["library_id"],),
                ).fetchone()
            finally:
                conn.close()
            if lib is None:
                return Response(
                    thumbnails.PLACEHOLDER_SVG, mimetype="image/svg+xml"
                )
            directory_name = lib["directory_name"]
        source = uploads.resolve_icon_source_file(
            paths,
            {
                "library_id": location["library_id"],
                "local_path": location["local_path"],
                "directory_name": directory_name,
            },
        )
        if source.is_file():
            thumbnails.request_rebuild(paths, icon_id, str(source))
    return Response(thumbnails.PLACEHOLDER_SVG, mimetype="image/svg+xml")


@api_bp.get("/icons/<raw_id>/source")
def icon_source(raw_id):
    paths = current_paths()
    icon_id = _normalize_icon_id(raw_id)
    icon = uploads.get_icon(paths, icon_id)
    if icon is None:
        raise errors.ApiError(404, "icon_not_found", "图标不存在")
    _ensure_icon_available_by_id(icon_id)
    location = uploads.get_location(paths, icon_id)
    if location is None:
        raise errors.ApiError(404, "icon_file_missing", "图标文件不存在")
    conn = db.connect(paths)
    try:
        lib = conn.execute(
            "SELECT directory_name FROM library WHERE library_id = ?",
            (location["library_id"],),
        ).fetchone()
    finally:
        conn.close()
    if location["library_id"] != "upload" and lib is None:
        raise errors.ApiError(404, "icon_file_missing", "图标文件不存在")
    source = uploads.resolve_icon_source_file(
        paths,
        {
            "library_id": location["library_id"],
            "local_path": location["local_path"],
            "directory_name": lib["directory_name"] if lib else None,
        },
    )
    if not source.is_file():
        raise errors.ApiError(404, "icon_file_missing", "图标文件不存在")
    return send_file(source, mimetype=content_type(derived_format(icon["original_name"])))


@api_bp.delete("/icons/<raw_id>")
def delete_icon(raw_id):
    paths = current_paths()
    icon_id = _normalize_icon_id(raw_id)
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT library_id FROM icon WHERE icon_id = ?", (icon_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise errors.ApiError(404, "icon_not_found", "图标不存在")
    _ensure_icon_available(row["library_id"])
    if row["library_id"] == "upload":
        uploads.delete_upload_icon(paths, icon_id)
    else:
        icons.delete_git_icon(paths, row["library_id"], icon_id)
    return "", 204


def _normalize_icon_id(raw_id) -> str:
    icon_id = normalize_external_id(raw_id)
    if icon_id is None or not icon_id.startswith("I_"):
        raise errors.ApiError(400, "invalid_icon_id", "图标 ID 无效")
    return icon_id


def _ensure_icon_available_by_id(icon_id: str) -> None:
    paths = current_paths()
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT library_id FROM icon WHERE icon_id = ?", (icon_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is not None:
        _ensure_icon_available(row["library_id"])


def _ensure_icon_available(library_id: str) -> None:
    summary = current_unavailable().get(library_id)
    if summary is not None:
        raise errors.ApiError(503, "core_unavailable", summary)
