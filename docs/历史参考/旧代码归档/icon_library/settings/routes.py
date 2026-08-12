from flask import jsonify, request

from .store import normalize_copy_url


def register_routes(app, *, settings, upstream_sync):
    @app.get("/api/settings")
    def get_settings():
        return jsonify({
            "success": True,
            "settings": settings.load(),
            "docker_copy_url": settings.docker_copy_url(),
        })

    @app.put("/api/settings/custom-copy-url")
    def update_custom_copy_url():
        payload = request.get_json(silent=True) or {}
        if not isinstance(payload.get("url"), str):
            return jsonify({
                "success": False,
                "message": "url 必须是字符串",
            }), 400
        try:
            custom_copy_url = normalize_copy_url(payload["url"])
        except ValueError as error:
            return jsonify({"success": False, "message": str(error)}), 400
        saved = settings.load()
        saved["custom_copy_url"] = custom_copy_url
        settings.save(saved)
        return jsonify({
            "success": True,
            "settings": settings.load(),
            "docker_copy_url": settings.docker_copy_url(),
            "message": (
                "复制地址已保存" if custom_copy_url else "已恢复默认复制地址"
            ),
        })

    @app.put("/api/settings/upstream-sync")
    def update_upstream_sync_setting():
        if upstream_sync.state()["in_progress"]:
            return jsonify({
                "success": False,
                "message": "HD-Icons 图标库同步中，完成后再修改设置",
            }), 409
        payload = request.get_json(silent=True) or {}
        if not isinstance(payload.get("enabled"), bool):
            return jsonify({
                "success": False,
                "message": "enabled 必须为布尔值",
            }), 400
        saved = settings.load()
        saved["upstream_sync_enabled"] = payload["enabled"]
        settings.save(saved)
        if payload["enabled"]:
            return jsonify(upstream_sync.start()), 202
        return jsonify({
            "success": True,
            "enabled": payload["enabled"],
            "message": "HD-Icons 图标库同步已关闭",
        })
