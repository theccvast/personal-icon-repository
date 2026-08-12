"""普通设置 API（PRD 13.2、批次 12）。

`GET /api/settings` 返回普通七列（不含密码哈希）；`PATCH /api/settings`
部分更新、白名单校验、直接生效；密码属于访问认证区（见 api/auth.py）。
"""

from flask import jsonify, request

from .. import errors
from ..settings import public_settings, to_public, update_settings
from . import api_bp, current_paths


@api_bp.get("/settings")
def get_settings():
    return jsonify(public_settings(current_paths()))


@api_bp.patch("/settings")
def patch_settings():
    paths = current_paths()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise errors.ApiError(400, "invalid_body", "请求体必须是 JSON 对象")
    updated = update_settings(paths, body)
    return jsonify(to_public(updated))
