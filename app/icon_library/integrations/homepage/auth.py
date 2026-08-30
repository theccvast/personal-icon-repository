"""Browser Extension Access Auth（T-013）。

专门面向 Browser Extension 的 API guard，使用与 PIR 登录密码**独立**的
``browser_extension_password_hash``（存于 Homepage Adapter 独立配置）。

范围：
- ``/api/browser/`` 前缀固定端点（见 ALLOWED_ENDPOINTS），仅允许 Extension 所需 endpoint；
- 双认证端点 ``/api/search/next`` 与 ``/api/candidates/*/thumbnail``
  （auth.EXTENSION_CAPABLE_API_*），同时接受管理会话或扩展密码；
- 不引入 role / scope / OAuth / refresh token / device flow；
- 通过 Extension 认证无法触及 PIR 管理面（删除 Source / Icon 等）。
"""

from flask import jsonify, request

from ...auth import (
    EXTENSION_CAPABLE_API_PATHS,
    EXTENSION_CAPABLE_API_PREFIXES,
    verify_password,
)
from .config import read_config

# Extension 允许调用的固定 API surface（method, path 前缀幂等判断）。
# 仅覆盖 /api/browser/*；/api/search/next 与 /api/candidates/*/thumbnail
# 属于双认证端点（auth.EXTENSION_CAPABLE_API_*），由 auth.dual_auth_guard 校验。
ALLOWED_ENDPOINTS = {
    ("POST", "/api/browser/init"),
    ("POST", "/api/browser/submit"),
}


def _extension_config(paths) -> dict:
    return read_config(paths)


def extension_enabled(paths) -> bool:
    """Browser Extension Access 是否已启用。"""
    return bool(_extension_config(paths).get("browser_extension_enabled"))


def check_extension_auth(paths) -> tuple[bool, str]:
    """校验当前请求是否为合法 Browser Extension 访问。

    返回 (ok, error_code)。仅处理 /api/browser/*；其他路径不受影响。
    """
    if not extension_enabled(paths):
        return False, "extension_disabled"
    password_hash = _extension_config(paths).get("browser_extension_password_hash")
    if not password_hash:
        return False, "extension_password_missing"
    password = request.headers.get("X-PIR-Password") or ""
    if not password:
        return False, "unauthorized"
    if not verify_password(password, password_hash):
        return False, "unauthorized"
    return True, ""


def is_allowed_endpoint() -> bool:
    key = (request.method, request.path)
    return key in ALLOWED_ENDPOINTS


def register_extension_guard(app) -> None:
    """注册 Browser Extension 专用 guard（只拦 /api/browser/*）。"""

    @app.before_request
    def extension_guard():
        path = request.path
        if not path.startswith("/api/browser/"):
            return None
        paths = app.extensions["icon_library"]["paths"]
        # 未启用 Browser Extension Access 时功能关闭，避免无认证写入口（Phase S 复查收口）。
        if not extension_enabled(paths):
            return (
                jsonify(
                    {
                        "error": {
                            "code": "extension_disabled",
                            "message": "Browser Extension Access 未启用",
                        }
                    }
                ),
                404,
            )
        if not is_allowed_endpoint():
            return (
                jsonify(
                    {
                        "error": {
                            "code": "forbidden",
                            "message": "该接口不在 Browser Extension 允许范围内",
                        }
                    }
                ),
                403,
            )
        ok, code = check_extension_auth(paths)
        if ok:
            return None
        message = {
            "extension_password_missing": "Browser Extension 密码未配置",
            "unauthorized": "未认证或密码错误",
        }.get(code, "未认证")
        return (
            jsonify({"error": {"code": code, "message": message}}),
            401 if code == "unauthorized" else 403,
        )
