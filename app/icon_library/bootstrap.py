import logging

from flask import Flask, jsonify

from . import db, schema
from .config import AppPaths, build_paths, read_site_name
from .libraries import identity as identity_mod
from .libraries import registry
from .settings import read_settings
from .sync.manager import SyncManager
from .sync.publish import recover_pending_jobs


class SuccessfulAssetRequestFilter(logging.Filter):
    """静默静态资源与外链高频成功请求的访问日志（PRD 14 章）。"""

    quiet_paths = (
        "/api/sync/status",  # 同步状态轮询（PRD 13.4）
        "/I_",               # Icon ID 外链（PRD 8.4.1）
        "/u/",               # Upload 路径外链（PRD 8.4.2）
        "/l/",               # Library 路径外链（PRD 8.4.2）
        "/static/",          # 静态资源
    )

    def filter(self, record):
        message = record.getMessage()
        if '"GET ' not in message or not (" 200 " in message or " 304 " in message):
            return True
        return not any(f'"GET {path}' in message for path in self.quiet_paths)


def create_app(paths: AppPaths | None = None) -> Flask:
    paths = paths or build_paths()
    paths.ensure_dirs()
    site_name = read_site_name()
    fresh_database = schema.initialize(paths)
    # 系统自动预分配 HD-Icons（PRD 8.1.5）；删除后由 API 层重建，此处兜底
    registry.ensure_preset_hd_icons(paths)
    # 启动前先检查未清理的发布日志并恢复（PRD 8.5.3、8.8.5）
    unavailable = recover_pending_jobs(paths)
    # 基础文件一致性检查：identity 识别扫描，异常写入通知（PRD 8.8.5）
    identity_status = identity_mod.scan_identity_statuses(paths)

    app = Flask(__name__)
    app.logger.setLevel(logging.INFO)
    manager = SyncManager(paths)
    app.extensions["icon_library"] = {
        "paths": paths,
        "manager": manager,
        "unavailable": unavailable,
        "identity_status": identity_status,
        "setup_guide_pending": fresh_database,
    }

    from .api import register_api
    from .assets import register_assets
    from .auth import register_auth_guard
    from .pages import register_pages

    register_api(app)
    register_assets(app)
    register_auth_guard(app)
    register_pages(app)

    @app.context_processor
    def inject_template_context():
        # 主题持久值来自 settings.theme_mode（PRD 8.9）；DB 不可用时回退 system
        try:
            theme = read_settings(paths)["theme_mode"]
        except Exception:
            theme = "system"
        return {"theme_mode": theme, "site_name": site_name}

    @app.get("/api/health")
    def health():
        try:
            db.check(paths)
        except Exception:
            return jsonify({"status": "unavailable"}), 503
        return jsonify({"status": "ok"})

    return app


def run_app(app: Flask) -> None:
    logging.getLogger("werkzeug").addFilter(SuccessfulAssetRequestFilter())
    app.extensions["icon_library"]["manager"].start()
    app.run(host="0.0.0.0", port=50560)
