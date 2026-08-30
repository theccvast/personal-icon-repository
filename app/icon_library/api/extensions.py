"""Extension 相关配置（PRD 13.2；Phase S 复查 9.6 收口）。

Browser Extension Access 是「PIR → Extensions → Homepage Adapter → Browser
Extension Access」下的独立配置，与 PIR 全局管理密码相互独立。密码以明文提交，
服务端哈希后凭哈希存储，接口永不回传明文或哈希。
"""

from flask import jsonify, request

from .. import errors
from ..auth import hash_password
from ..integrations.homepage import config as homepage_config
from . import api_bp, current_paths


def _status(paths) -> dict:
    config = homepage_config.read_config(paths)
    return {
        "enabled": bool(config.get("browser_extension_enabled")),
        "has_password": bool(config.get("browser_extension_password_hash")),
    }


@api_bp.get("/extensions/browser-access")
def get_browser_access():
    return jsonify(_status(current_paths()))


@api_bp.post("/extensions/browser-access")
def update_browser_access():
    paths = current_paths()
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        raise errors.ApiError(400, "invalid_body", "请求体必须是 JSON 对象")

    changes = {}
    if "enabled" in body:
        if not isinstance(body["enabled"], bool):
            raise errors.ApiError(400, "invalid_enabled", "enabled 必须是布尔值")
        changes["browser_extension_enabled"] = body["enabled"]
    password = body.get("password")
    if password is not None:
        if not isinstance(password, str):
            raise errors.ApiError(400, "invalid_password", "password 必须是字符串")
        # 空字符串表示清除已保存密码
        changes["browser_extension_password_hash"] = hash_password(password) if password else None

    if changes:
        homepage_config.update_config(paths, changes)

    status = _status(paths)
    if status["enabled"] and not status["has_password"]:
        raise errors.ApiError(
            400, "password_required", "启用扩展访问需要设置扩展专用密码"
        )
    return jsonify(status)
