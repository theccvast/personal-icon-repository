"""认证 API（PRD 13.1）。批次 10。

login/logout/status/skip-setup 为公开端点；/api/settings/password 设置、
修改、清除密码（访问认证区，与普通设置字段分离，PRD 7.8）。
"""

import time

from flask import current_app, jsonify, request

from .. import auth, errors
from ..settings import read_settings
from ..transactions import transaction
from . import api_bp, current_paths

MIN_PASSWORD_LENGTH = 8


def _stored_hash():
    try:
        settings = read_settings(current_paths())
    except Exception as error:
        raise errors.ApiError(503, "core_unavailable", "数据库不可用") from error
    return settings["auth_password_hash"]


def _require_min_length(password):
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise errors.ApiError(
            400, "password_too_short", f"密码长度至少 {MIN_PASSWORD_LENGTH} 位"
        )


def _write_password(value):
    with transaction(current_paths()) as conn:
        conn.execute(
            "UPDATE settings SET auth_password_hash = ? WHERE id = 1", (value,)
        )


@api_bp.post("/auth/login")
def login():
    body = request.get_json(silent=True) or {}
    password = body.get("password")
    if not isinstance(password, str) or not password:
        raise errors.ApiError(400, "invalid_password", "密码不能为空")
    key = request.remote_addr or "unknown"
    if auth.login_blocked(key):
        raise errors.ApiError(
            429, "login_rate_limited", "尝试过于频繁，请稍后再试"
        )
    stored = _stored_hash()
    if stored is None or not auth.verify_password(password, stored):
        auth.record_login_failure(key)
        time.sleep(auth.LOGIN_FAIL_DELAY_SECONDS)
        raise errors.ApiError(401, "invalid_credentials", "密码错误")
    auth.clear_login_failures(key)
    response = jsonify({"ok": True})
    response.set_cookie(
        auth.SESSION_COOKIE,
        auth.create_session(),
        httponly=True,
        samesite="Lax",
        path="/",
    )
    return response


@api_bp.post("/auth/logout")
def logout():
    auth.destroy_session(request.cookies.get(auth.SESSION_COOKIE))
    response = jsonify({"ok": True})
    response.delete_cookie(auth.SESSION_COOKIE, path="/")
    return response


@api_bp.get("/auth/status")
def auth_status():
    try:
        stored = read_settings(current_paths())["auth_password_hash"]
    except Exception:
        stored = None
    return jsonify(
        {
            "auth_enabled": stored is not None,
            "authenticated": stored is not None
            and auth.session_valid(request.cookies.get(auth.SESSION_COOKIE)),
        }
    )


@api_bp.post("/auth/skip-setup")
def skip_setup():
    current_app.extensions["icon_library"]["setup_guide_pending"] = False
    return "", 204


@api_bp.post("/settings/password")
def set_password():
    body = request.get_json(silent=True) or {}
    stored = _stored_hash()
    current_password = body.get("current_password")
    new_password = body.get("new_password")
    if stored is None:
        _require_min_length(new_password)
        _write_password(auth.hash_password(new_password))
        auth.destroy_all_sessions()
        current_app.extensions["icon_library"]["setup_guide_pending"] = False
        return jsonify({"ok": True})
    # 已设置密码：会话校验由守卫完成；此处校验当前密码（决策点 4：成功后销毁全部会话）
    if not isinstance(current_password, str) or not auth.verify_password(
        current_password, stored
    ):
        raise errors.ApiError(401, "invalid_credentials", "当前密码错误")
    if new_password is None or new_password == "":
        _write_password(None)
    else:
        _require_min_length(new_password)
        _write_password(auth.hash_password(new_password))
    auth.destroy_all_sessions()
    return jsonify({"ok": True})
