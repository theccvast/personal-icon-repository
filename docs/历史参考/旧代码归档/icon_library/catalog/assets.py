from pathlib import Path

from flask import jsonify, make_response, send_from_directory

from .thumbnails import library_thumbnail_path


def register_routes(
    app,
    *,
    paths,
    static_directory,
    find_library,
    valid_library,
    resolve_library_path,
    exclusions,
):
    @app.get("/static/<path:filename>")
    def serve_static(filename):
        return send_from_directory(static_directory, filename)

    @app.get("/icons/<path:subpath>")
    def serve_legacy_icons(subpath):
        parts = Path(subpath).parts
        if not parts or parts[0] not in {"HD-Icons", "thumbnails"}:
            return jsonify({"message": "资源不存在"}), 404
        response = make_response(
            send_from_directory(paths.icons_dir, subpath)
        )
        response.headers["Cache-Control"] = "public, max-age=15768000"
        return response

    @app.get("/u/<path:filename>")
    def serve_upload_icon(filename):
        return send_from_directory(paths.upload_dir, filename)

    @app.get("/l/<library_id>/<path:subpath>")
    def serve_library_icon(library_id, subpath):
        library = find_library(library_id)
        if not library or not valid_library(library):
            return jsonify({"message": "图标库不存在"}), 404
        try:
            if exclusions.contains(library_id, subpath):
                return jsonify({"message": "图标已隐藏"}), 404
        except ValueError:
            return jsonify({"message": "资源不存在"}), 404
        return send_from_directory(resolve_library_path(library), subpath)

    @app.get("/t/u/<path:filename>")
    def serve_upload_thumbnail(filename):
        return send_from_directory(paths.thumbnails_dir / "upload", filename)

    @app.get("/t/l/<library_id>/<path:subpath>")
    def serve_library_thumbnail(library_id, subpath):
        library = find_library(library_id)
        if not library or not valid_library(library):
            return jsonify({"message": "图标库不存在"}), 404
        try:
            if exclusions.contains(library_id, subpath):
                return jsonify({"message": "图标已隐藏"}), 404
        except ValueError:
            return jsonify({"message": "资源不存在"}), 404
        return send_from_directory(
            library_thumbnail_path(paths.thumbnails_dir, library["id"]),
            subpath,
        )
