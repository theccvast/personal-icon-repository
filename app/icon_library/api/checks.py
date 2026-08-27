"""手动检查统一入口（PRD 8.7.3）。批次 7。

target=upload 执行 Upload 目录对账（PRD 8.2.4）；target=library 实时推导
该 Library 的重复候选并返回结果（PRD 8.7.1）。两者内部各自独立，不共用
同一套检查逻辑；同步执行、直接返回结果，不建后台任务。
"""

from flask import jsonify, request

from .. import db, errors, uploads
from ..libraries import duplicates
from . import api_bp, current_paths


@api_bp.post("/checks")
def run_check():
    paths = current_paths()
    body = request.get_json(silent=True) or {}
    target = body.get("target")
    if target == "upload":
        report = uploads.scan_upload_dir(paths)
        candidates = uploads.find_upload_duplicates(paths)
        applied = None
        if body.get("apply"):
            applied = uploads.apply_upload_dir_check(paths, report)
        return jsonify(
            {"report": report, "candidates": candidates, "applied": applied}
        )
    if target == "library":
        library_id = _normalize_library_id(body.get("library_id"))
        _ensure_library_exists(paths, library_id)
        result = duplicates.run_library_check(paths, library_id)
        return jsonify({"target": "library", **result})
    raise errors.ApiError(
        400, "invalid_target", "target 必须是 upload 或 library"
    )


def _normalize_library_id(raw_id) -> str:
    from ..ids import normalize_external_id

    library_id = normalize_external_id(raw_id)
    if library_id is None or not library_id.startswith("L_"):
        raise errors.ApiError(400, "invalid_library_id", "Library ID 无效")
    return library_id


def _ensure_library_exists(paths, library_id: str) -> None:
    conn = db.connect(paths)
    try:
        existing = conn.execute(
            "SELECT 1 FROM library WHERE library_id = ?", (library_id,)
        ).fetchone()
    finally:
        conn.close()
    if existing is None:
        raise errors.ApiError(404, "library_not_found", "Library 不存在")


@api_bp.post("/scans")
def run_integrity_scan():
    """手动触发一次 Formal Asset / unknown_file 完整性扫描（H-001~H-003）。"""
    from ..integrity import scan

    result = scan(current_paths())
    return jsonify(result)
