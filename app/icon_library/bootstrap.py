import logging

from flask import Flask, jsonify

from . import db, schema
from .config import AppPaths, build_paths, read_site_name
from .publish import recover_pending_jobs
from .settings import read_settings

logger = logging.getLogger(__name__)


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
    # Source Registry 是所有正式入库路径的前置条件。先注册 Provider 并确保
    # 七个固定 Source，再启动 Recovery / Writer / Worker；初始化失败直接阻止启动。
    from . import api_providers  # noqa: F401  注册三个 API Provider
    from . import github_provider  # noqa: F401  注册 GitHub Provider
    from . import resolvers  # noqa: F401  注册 URL Resolver Provider
    from .source import ensure_builtin_sources

    ensure_builtin_sources(paths)
    try:
        recover_pending_jobs(paths)
    except Exception:
        logger.warning("启动时发布恢复扫描失败", exc_info=True)
    try:
        from .search import fts

        fts.rebuild_index(paths)
    except Exception:
        logger.warning("重建 Local Search 索引失败", exc_info=True)
    try:
        from .trash import start_trash_cleaner

        start_trash_cleaner(paths)
    except Exception:
        logger.warning("启动 Trash Cleaner 失败", exc_info=True)
    try:
        from .integrity import start_integrity_scanner

        start_integrity_scanner(paths)
    except Exception:
        logger.warning("启动 Integrity Scanner 失败", exc_info=True)

    try:
        from .candidates import start_candidate_sweeper

        start_candidate_sweeper()
    except Exception:
        logger.warning("启动 Candidate Group 清扫失败", exc_info=True)
    try:
        from .notifications import start_notification_writer

        start_notification_writer(paths)
    except Exception:
        logger.warning("启动 Notification Writer 失败", exc_info=True)

    app = Flask(__name__)
    app.logger.setLevel(logging.INFO)
    app.extensions["icon_library"] = {
        "paths": paths,
        "unavailable": {},
        "setup_guide_pending": fresh_database,
    }

    from .api import register_api
    from .assets import register_assets
    from .auth import register_auth_guard
    from .pages import register_pages

    register_api(app)
    register_assets(app)
    register_auth_guard(app)
    try:
        from .integrations.homepage.auth import register_extension_guard
        register_extension_guard(app)
    except Exception:
        logger.warning("注册 Browser Extension guard 失败", exc_info=True)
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
    app.run(host="0.0.0.0", port=50560)
