"""外链访问（PRD 8.4、G-009~G-012）。

外链 `/I_*` 与管理 API 同进程同端口、无认证，返回图标文件字节。状态解析：
- active + available → 200 / 304（`Cache-Control: public,max-age=300` + ETag）
- active + missing → 默认 SVG 200 no-cache
- trashed / not found → 404 no-store
- 核心 DB 故障 → 503 no-store

不再提供旧 `/u/*`、`/l/*` 路径；HEAD 与 GET 共用同一状态解析且 Body 为空。
"""

from pathlib import Path

from flask import Response, request, send_file

from . import db, thumbnails
from .config import AppPaths
from .icons.storage import formal_path
from .ids import normalize_external_id
from .names import derived_format


def register_assets(app) -> None:
    def current_paths() -> AppPaths:
        return app.extensions["icon_library"]["paths"]

    @app.route("/<raw_id>", methods=["GET", "HEAD"])
    def icon_id_link(raw_id):
        return _serve_icon_id(current_paths(), raw_id, None)

    @app.route("/<raw_id>.<extension>", methods=["GET", "HEAD"])
    def icon_id_link_with_extension(raw_id, extension):
        return _serve_icon_id(current_paths(), raw_id, extension)


def _serve_icon_id(paths: AppPaths, raw_id: str, extension: str | None):
    """Icon ID 链接（PRD 8.4.1、G-009）：按新对象表 + formal_path 解析。"""
    icon_id = normalize_external_id(raw_id)
    if icon_id is None or not icon_id.startswith("I_"):
        return _not_found()
    try:
        row = _query(
            paths,
            "SELECT icon_id, filename, content_hash, status, file_status"
            " FROM icon WHERE icon_id = ?",
            (icon_id,),
        )
    except Exception:
        return _core_failure()
    if row is None:
        return _not_found()
    if row["status"] != "active":
        return _not_found()
    if extension is not None and derived_format(row["filename"]) != extension.lower():
        return _default_svg()
    source = formal_path(
        paths, {"icon_id": row["icon_id"], "filename": row["filename"]}
    )
    if row["file_status"] == "missing" or not source.is_file():
        return _default_svg()
    return _serve_file(source, row["content_hash"])


def _query(paths: AppPaths, sql: str, params: tuple) -> dict | None:
    conn = db.connect(paths)
    try:
        return conn.execute(sql, params).fetchone()
    finally:
        conn.close()


def _serve_file(file_path: Path, content_hash: str):
    """G-010：正常文件带 ETag/Cache；If-None-Match → 304 并保留正确 Header。"""
    if not file_path.is_file():
        return _default_svg()
    etag = '"' + content_hash + '"'
    if request.if_none_match.contains(content_hash):
        response = Response(status=304)
    else:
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


def _not_found():
    response = Response(status=404)
    response.headers["Cache-Control"] = "no-store"
    return response


def _core_failure():
    response = Response("", status=503)
    response.headers["Cache-Control"] = "no-store"
    return response
