"""认证与会话（PRD 7.1、13.1）。批次 10。

三态认证：未设密码直开 / 已设密码登录 / 外部认证不实现不占位。
会话为进程内内存 token 表 + 固定 TTL（24h），容器重启即失效；密码用
标准库 scrypt 单向哈希（随机盐、自描述存储串）。守卫按路径分流：
管理页未认证 302 /login，/api/* 未认证 401 JSON，外链与公开 API 放行。
"""

import hashlib
import secrets
import time
from urllib.parse import quote

from flask import current_app, jsonify, redirect, request

from .settings import read_settings

SESSION_COOKIE = "pire_session"
SESSION_TTL_SECONDS = 24 * 60 * 60

SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1

# 登录失败限速（进程内，重启失效）：短延时 + 短窗口锁定（决策记录 S1）
LOGIN_FAIL_WINDOW_SECONDS = 300
LOGIN_FAIL_MAX_ATTEMPTS = 10
LOGIN_FAIL_DELAY_SECONDS = 0.5

# 公开端点：健康检查与认证自身不参与访问保护（PRD 7.1、8.8.5）
PUBLIC_API_PATHS = frozenset(
    {
        "/api/health",
        "/api/auth/login",
        "/api/auth/logout",
        "/api/auth/status",
        "/api/auth/skip-setup",
    }
)

# 同时接受管理会话或 Browser Extension 密码的 API 路径（方案 A：双认证）。
# 这些路径先经 auth_guard 放行，再由 dual_auth_guard 校验任一认证通过。
# 属于 T-013 Browser Extension 固定 surface：与 ALLOWED_ENDPOINTS 共同构成完整扩展面。
EXTENSION_CAPABLE_API_PATHS = frozenset({"/api/search/next"})
EXTENSION_CAPABLE_API_PREFIXES = ("/api/candidates/",)

_sessions: dict[str, float] = {}
_login_failures: dict[str, list[float]] = {}


# ---- 会话（进程内内存，重启失效）----


def create_session() -> str:
    token = secrets.token_urlsafe(32)
    _sessions[token] = time.time() + SESSION_TTL_SECONDS
    return token


def destroy_session(token: str | None) -> None:
    _sessions.pop(token, None)


def destroy_all_sessions() -> None:
    _sessions.clear()


def login_blocked(key: str) -> bool:
    """窗口内失败次数达到上限即锁定（按来源 key 计数）。"""
    now = time.time()
    bucket = [
        timestamp for timestamp in _login_failures.get(key, [])
        if now - timestamp < LOGIN_FAIL_WINDOW_SECONDS
    ]
    return len(bucket) >= LOGIN_FAIL_MAX_ATTEMPTS


def record_login_failure(key: str) -> None:
    now = time.time()
    bucket = [
        timestamp for timestamp in _login_failures.get(key, [])
        if now - timestamp < LOGIN_FAIL_WINDOW_SECONDS
    ]
    bucket.append(now)
    _login_failures[key] = bucket


def clear_login_failures(key: str) -> None:
    _login_failures.pop(key, None)


def session_valid(token: str | None) -> bool:
    if not token:
        return False
    expires = _sessions.get(token)
    if expires is None:
        return False
    if expires <= time.time():
        _sessions.pop(token, None)
        return False
    return True


# ---- 密码哈希（stdlib scrypt）----


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P
    )
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_hex, digest_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n),
            r=int(r),
            p=int(p),
        )
    except (ValueError, TypeError):
        return False
    return secrets.compare_digest(digest.hex(), digest_hex)


# ---- 守卫 ----


def setup_guide_pending() -> bool:
    return bool(current_app.extensions["icon_library"].get("setup_guide_pending"))


def clear_setup_guide() -> None:
    current_app.extensions["icon_library"]["setup_guide_pending"] = False


def validate_next(value: str | None) -> str | None:
    """仅接受站内本地路径（/ 开头、非 //、不含反斜杠）。"""
    if (
        value
        and value.startswith("/")
        and not value.startswith("//")
        and "\\" not in value
    ):
        return value
    return None


def _management_or_extension_authorized(paths) -> bool:
    """双认证（方案 A）：未设管理密码开放；管理会话或 Browser Extension 密码任一通过。"""
    try:
        settings = read_settings(paths)
    except Exception:
        return False
    if settings["auth_password_hash"] is None:
        return True
    if session_valid(request.cookies.get(SESSION_COOKIE)):
        return True
    from .integrations.homepage.auth import check_extension_auth

    ok, _code = check_extension_auth(paths)
    return ok


def register_auth_guard(app) -> None:
    @app.before_request
    def auth_guard():
        path = request.path
        if (
            path == "/login"
            or path.startswith("/static/")
            or path.startswith("/I_")
            or path in PUBLIC_API_PATHS
            or path.startswith("/api/browser/")  # 该前缀由 Browser Extension 专用 guard 负责
            or path in EXTENSION_CAPABLE_API_PATHS
            or path.startswith(EXTENSION_CAPABLE_API_PREFIXES)  # 双认证：管理会话或扩展密码
        ):
            return None
        try:
            settings = read_settings(app.extensions["icon_library"]["paths"])
        except Exception:
            response = jsonify(
                {"error": {"code": "core_unavailable", "message": "数据库不可用"}}
            )
            response.status_code = 503
            response.headers["Cache-Control"] = "no-store"
            return response
        if settings["auth_password_hash"] is None:
            if setup_guide_pending() and not path.startswith("/api/"):
                return redirect("/login?next=" + quote(path, safe="/"))
            return None
        if session_valid(request.cookies.get(SESSION_COOKIE)):
            return None
        if path.startswith("/api/"):
            return (
                jsonify(
                    {"error": {"code": "unauthorized", "message": "未登录或会话已过期"}}
                ),
                401,
            )
        return redirect("/login?next=" + quote(path, safe="/"))

    @app.before_request
    def dual_auth_guard():
        """方案 A：扩展所需的管理面 API 同时接受管理会话或 X-PIR-Password。"""
        path = request.path
        if path not in EXTENSION_CAPABLE_API_PATHS and not path.startswith(
            EXTENSION_CAPABLE_API_PREFIXES
        ):
            return None
        paths = app.extensions["icon_library"]["paths"]
        if _management_or_extension_authorized(paths):
            return None
        return (
            jsonify(
                {"error": {"code": "unauthorized", "message": "未登录或认证失败"}}
            ),
            401,
        )
