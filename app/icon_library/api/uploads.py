"""Upload 相关管理 API（PRD 13.2）。"""

from flask import jsonify, request

from .. import errors, uploads
from . import api_bp, current_paths


@api_bp.post("/upload")
def upload_files():
    files = request.files.getlist("files")
    confirm_overwrite = request.form.get("confirm_overwrite", "") == "true"
    results = uploads.process_upload(
        current_paths(), files, confirm_overwrite=confirm_overwrite
    )
    return jsonify(results)


@api_bp.post("/upload/suggest-name")
def upload_suggest_name():
    payload = request.get_json(silent=True) or {}
    filename = uploads.suggested_icon_filename(
        (payload.get("url") or "").strip(),
        payload.get("source") or "filename",
    )
    return jsonify({"filename": filename})


@api_bp.post("/upload/from-url")
def upload_from_url():
    payload = request.get_json(silent=True) or {}
    result = uploads.import_remote_icon(
        current_paths(),
        payload.get("url") or "",
        filename=payload.get("filename") or "",
        confirm_overwrite=payload.get("overwrite") is True,
    )
    return jsonify(result)
