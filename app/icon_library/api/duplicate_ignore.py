"""重复候选“保持独立”管理 API（PRD 8.7.1）。批次 7。

- POST /api/duplicate-ignore：保持独立（写 duplicate_ignore 记录）；
- DELETE /api/duplicate-ignore/{id}：撤销保持独立。
"""

from flask import jsonify, request

from .. import errors
from ..ids import normalize_external_id
from ..libraries import duplicates
from . import api_bp, current_paths


@api_bp.post("/duplicate-ignore")
def create_duplicate_ignore():
    paths = current_paths()
    body = request.get_json(silent=True) or {}
    library_id = _normalize_library_id(body.get("library_id"))
    icon_id_a = _normalize_icon_id(body.get("icon_id_a"))
    icon_id_b = _normalize_icon_id(body.get("icon_id_b"))
    record, created = duplicates.keep_independent(
        paths, library_id, icon_id_a, icon_id_b
    )
    return jsonify(record), (201 if created else 200)


@api_bp.delete("/duplicate-ignore/<int:record_id>")
def delete_duplicate_ignore(record_id: int):
    duplicates.revoke_kept(current_paths(), record_id)
    return "", 204


def _normalize_library_id(raw_id) -> str:
    library_id = normalize_external_id(raw_id)
    if library_id is None or not library_id.startswith("L_"):
        raise errors.ApiError(400, "invalid_library_id", "Library ID 无效")
    return library_id


def _normalize_icon_id(raw_id) -> str:
    icon_id = normalize_external_id(raw_id)
    if icon_id is None or not icon_id.startswith("I_"):
        raise errors.ApiError(400, "invalid_icon_id", "图标 ID 无效")
    return icon_id
