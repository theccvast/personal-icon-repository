"""管理 API（PRD 13 章）。

批次 4：POST /api/upload、POST /api/checks、DELETE /api/icons/{id}、
GET /api/icons/{id}/thumbnail、GET /api/icons/{id}/source。
批次 5：Libraries 增删查、手动同步/取消、GET /api/sync/status。
"""

from flask import Blueprint, current_app, jsonify

from .. import errors

api_bp = Blueprint("api", __name__, url_prefix="/api")


def current_paths():
    return current_app.extensions["icon_library"]["paths"]


def current_manager():
    return current_app.extensions["icon_library"]["manager"]


def current_unavailable() -> dict:
    """发布恢复失败（core_error）的 Library 摘要字典（进程内只读）。"""
    return current_app.extensions["icon_library"].get("unavailable") or {}


from . import (  # noqa: E402  （依赖上方已定义的 api_bp）
    auth, browser, checks, duplicate_ignore, icons, libraries, notifications,
    pending, search, settings, sources, sync, uploads,
)


def register_api(app) -> None:
    app.register_blueprint(api_bp)

    @app.errorhandler(errors.ApiError)
    def handle_api_error(error):
        return (
            jsonify(
                {"error": {"code": error.code, "message": error.message, "details": error.details}}
            ),
            error.status_code,
        )
