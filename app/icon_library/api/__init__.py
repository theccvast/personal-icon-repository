"""管理 API（PRD 13 章）。

2.0 仅注册当前 API 模块；旧 libraries / sync / checks / duplicate-ignore
接口在 Phase W 删除旧主链前不再注册。
"""

from flask import Blueprint, current_app, jsonify

from .. import errors

api_bp = Blueprint("api", __name__, url_prefix="/api")


def current_paths():
    return current_app.extensions["icon_library"]["paths"]


from . import (  # noqa: E402  （依赖上方已定义的 api_bp）
    auth, browser, checks, extensions, icons, notifications, pending, search,
    settings, sources, uploads,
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
