import os
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError

from flask import jsonify, request

from icon_library.catalog.metadata import is_image
from icon_library.catalog.thumbnails import generate_custom_thumbnail

from .remote_import import (
    RemoteIconTooLarge,
    download_remote_icon,
    suggested_icon_filename,
    validate_remote_url,
)
from .store import save_custom_icon


def ensure_custom_directories(paths):
    paths.upload_dir.mkdir(parents=True, exist_ok=True)
    (paths.thumbnails_dir / "upload").mkdir(parents=True, exist_ok=True)


def register_routes(app, *, paths):
    @app.post("/delete-image")
    def delete_image():
        data = request.get_json(silent=True) or {}
        image_name = Path(data.get("image_name", "")).name
        if not image_name or image_name != data.get("image_name"):
            return jsonify({"status": "error", "message": "文件名无效"}), 400
        deleted = False
        for path in (
            paths.upload_dir / image_name,
            paths.thumbnails_dir / "upload" / image_name,
        ):
            if path.exists():
                path.unlink()
                deleted = True
        if not deleted:
            return jsonify({"status": "error", "message": "文件不存在"}), 404
        return jsonify({"status": "success"})

    @app.post("/upload-image")
    def upload_image():
        files = request.files.getlist("file")
        if not files:
            return jsonify({"status": "error", "message": "没有选择文件"}), 400
        ensure_custom_directories(paths)
        for file in files:
            filename = Path(file.filename or "").name
            if not filename or not is_image(filename):
                return jsonify({"status": "error", "message": "文件格式不支持"}), 400
            saved_icon = save_custom_icon(
                file.stream,
                filename,
                paths.upload_dir,
                overwrite=True,
            )
            generate_custom_thumbnail(saved_icon, paths.thumbnails_dir)
        return jsonify({"status": "success", "message": "文件上传成功"})

    @app.post("/api/custom-icons/suggest-name")
    def suggest_name():
        payload = request.get_json(silent=True) or {}
        try:
            filename = suggested_icon_filename(
                (payload.get("url") or "").strip(),
                payload.get("source") or "filename",
            )
            return jsonify({"success": True, "filename": filename})
        except ValueError as error:
            return jsonify({"success": False, "message": str(error)}), 400

    @app.post("/api/custom-icons/import-url")
    def import_url():
        payload = request.get_json(silent=True) or {}
        url = (payload.get("url") or "").strip()
        filename = Path(payload.get("filename") or "").name
        overwrite = payload.get("overwrite") is True
        temporary_path = None
        try:
            validate_remote_url(url)
            if not filename:
                return jsonify({
                    "success": False,
                    "message": "保存名称不能为空",
                }), 400

            fd, temporary_path = tempfile.mkstemp(
                prefix="hd-icon-download-",
                suffix=".tmp",
            )
            with os.fdopen(fd, "wb") as target:
                download_remote_icon(url, target)
            with open(temporary_path, "rb") as source:
                saved_icon = save_custom_icon(
                    source,
                    filename,
                    paths.upload_dir,
                    overwrite,
                )
            generate_custom_thumbnail(saved_icon, paths.thumbnails_dir)
            return jsonify({
                "success": True,
                "filename": filename,
                "message": "图标下载并保存成功",
            })
        except FileExistsError:
            return jsonify({
                "success": False,
                "conflict": True,
                "message": "同名图标已经存在",
            }), 409
        except RemoteIconTooLarge:
            return jsonify({
                "success": False,
                "message": "远程文件超过 5 MB 限制",
            }), 413
        except ValueError as error:
            return jsonify({"success": False, "message": str(error)}), 400
        except (HTTPError, URLError, OSError) as error:
            return jsonify({
                "success": False,
                "message": f"远程图标下载失败：{error}",
            }), 502
        finally:
            if temporary_path and os.path.exists(temporary_path):
                os.unlink(temporary_path)
