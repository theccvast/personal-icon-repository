"""外链访问（PRD 8.4）。批次 9。

外链 `/I_*`、`/u/*`、`/l/*` 与管理 API 同进程同端口、无认证，返回图标
文件字节。命中且文件存在：`Cache-Control: public, max-age=300` +
`ETag: <content_hash>` + `If-None-Match` 304；无法匹配或文件丢失：内建
默认 SVG（200、`no-cache`）；核心故障：503 + `no-store`（PRD 8.4.3、8.4.5）。
"""

from pathlib import Path

from flask import Response, abort, current_app, request, send_file

from . import db, thumbnails, uploads
from .config import AppPaths
from .ids import normalize_external_id
from .names import derived_format


def register_assets(app) -> None:
    def current_paths() -> AppPaths:
        return app.extensions["icon_library"]["paths"]

    @app.get("/<raw_id>")
    def icon_id_link(raw_id):
        return _serve_icon_id(current_paths(), raw_id, None)

    @app.get("/<raw_id>.<extension>")
    def icon_id_link_with_extension(raw_id, extension):
        return _serve_icon_id(current_paths(), raw_id, extension)

    @app.get("/u/<filename>")
    def upload_path_link(filename):
        return _serve_upload_path(current_paths(), filename)

    @app.get("/l/<library_id>/<path:relative_path>")
    def library_path_link(library_id, relative_path):
        return _serve_library_path(current_paths(), library_id, relative_path)


def _serve_icon_id(paths: AppPaths, raw_id: str, extension: str | None):
    """ID 链接（PRD 8.4.1）：按统一对象表查询，不按来源分流。"""
    icon_id = normalize_external_id(raw_id)
    if icon_id is None or not icon_id.startswith("I_"):
        abort(404)
    try:
        row = _query(
            paths,
            "SELECT i.content_hash, i.original_name, i.library_id,"
            " l.local_path, lib.directory_name"
            " FROM icon i"
            " JOIN icon_location l"
            "   ON l.icon_id = i.icon_id AND l.library_id = i.library_id"
            " JOIN library lib ON lib.library_id = i.library_id"
            " WHERE i.icon_id = ?",
            (icon_id,),
        )
    except Exception:
        return _core_failure()
    if row is None:
        return _default_svg()
    if _unavailable(row["library_id"]):
        return _core_failure()
    if extension is not None:
        # 可选扩展名按 original_name 派生格式校验（PRD 12 章），不匹配即默认 SVG
        if derived_format(row["original_name"]) != extension.lower():
            return _default_svg()
    return _serve_file(
        uploads.resolve_icon_source_file(paths, row), row["content_hash"]
    )


def _serve_upload_path(paths: AppPaths, filename: str):
    """Upload 路径链接（PRD 8.4.2）：/u/{filename} 映射扁平目录。"""
    try:
        row = _query(
            paths,
            "SELECT i.content_hash, l.local_path"
            " FROM icon_location l"
            " JOIN icon i ON i.icon_id = l.icon_id AND i.library_id = l.library_id"
            " WHERE l.library_id = 'upload' AND l.local_path = ?",
            (filename,),
        )
    except Exception:
        return _core_failure()
    if row is None:
        return _default_svg()
    return _serve_file(paths.upload_dir / row["local_path"], row["content_hash"])


def _serve_library_path(paths: AppPaths, library_id: str, relative_path: str):
    """Library 路径链接（PRD 8.4.2）：/l/{library_id}/{relative_path}。

    按 icon_location 记录定位；identity file 与未入库路径不在记录中，
    自然落入默认 SVG。
    """
    normalized = normalize_external_id(library_id)
    if normalized is None or not normalized.startswith("L_"):
        return _default_svg()
    if _unavailable(normalized):
        return _core_failure()
    try:
        row = _query(
            paths,
            "SELECT i.content_hash, l.library_id, l.local_path, lib.directory_name"
            " FROM icon_location l"
            " JOIN icon i ON i.icon_id = l.icon_id AND i.library_id = l.library_id"
            " JOIN library lib ON lib.library_id = l.library_id"
            " WHERE l.library_id = ? AND l.source_path = ?",
            (normalized, relative_path),
        )
    except Exception:
        return _core_failure()
    if row is None:
        return _default_svg()
    return _serve_file(
        uploads.resolve_icon_source_file(paths, row), row["content_hash"]
    )


def _unavailable(library_id: str) -> bool:
    """发布恢复失败（core_error）的 Library：停止外链读取（PRD 8.5.3）。"""
    return library_id in (
        current_app.extensions["icon_library"].get("unavailable") or {}
    )


def _query(paths: AppPaths, sql: str, params: tuple) -> dict | None:
    conn = db.connect(paths)
    try:
        return conn.execute(sql, params).fetchone()
    finally:
        conn.close()


def _serve_file(file_path: Path, content_hash: str):
    if not file_path.is_file():
        return _default_svg()
    etag = '"' + content_hash + '"'
    if request.if_none_match.contains(content_hash):
        return Response(status=304)
    try:
        response = send_file(file_path)
    except Exception:
        return _core_failure()
    response.headers["Cache-Control"] = "public, max-age=300"
    response.headers["ETag"] = etag
    return response


def _default_svg():
    response = Response(thumbnails.PLACEHOLDER_SVG, mimetype="image/svg+xml")
    response.headers["Content-Type"] = "image/svg+xml"
    response.headers["Cache-Control"] = "no-cache"
    return response


def _core_failure():
    response = Response("", status=503)
    response.headers["Cache-Control"] = "no-store"
    return response
