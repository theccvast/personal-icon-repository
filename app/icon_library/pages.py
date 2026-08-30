"""管理页面路由（PRD 7.2）。批次 8。

页面路由是浏览器地址栏的 HTML；API 统一 `/api/*`。根路径重定向到
默认落地页 `/icons`；各子路由可直接访问。
"""

from flask import redirect, render_template, request


def register_pages(app) -> None:
    @app.get("/")
    def index():
        return redirect("/icons")

    @app.get("/login")
    def login_page():
        from .auth import validate_next
        from .settings import read_settings

        paths = app.extensions["icon_library"]["paths"]
        try:
            settings = read_settings(paths)
        except Exception:
            settings = {}
        auth_enabled = settings.get("auth_password_hash") is not None
        guide = bool(app.extensions["icon_library"].get("setup_guide_pending"))
        if not auth_enabled and not guide:
            return redirect("/icons")
        next_url = validate_next(request.args.get("next")) or "/icons"
        return render_template(
            "login.html",
            active="login",
            auth_enabled=auth_enabled,
            setup_guide=guide and not auth_enabled,
            next=next_url,
        )

    @app.get("/icons")
    def icons_page():
        from .copy import copy_config

        config = copy_config(app.extensions["icon_library"]["paths"])
        return render_template(
            "icons.html", active="icons", copy_config=config
        )

    @app.get("/sources")
    def sources_page():
        return render_template("sources.html", active="sources")

    @app.get("/pending")
    def pending_page():
        return render_template("pending.html", active="pending")

    @app.get("/notifications")
    def notifications_page():
        return render_template("notifications.html", active="notifications")

    @app.get("/settings")
    def settings_page():
        return render_template("settings.html", active="settings")
