import shutil

from flask import jsonify

from icon_library.catalog.query import count_icon_categories
from icon_library.libraries.manager import delete_library as delete_managed_library


def register_routes(
    app,
    *,
    paths,
    registry_lock,
    settings,
    upstream_sync,
    load_libraries,
    upstream_library,
    resolve_library_path,
    exclusions,
):
    @app.get("/api/upstream-icons/status")
    def upstream_icons_status():
        sync_state = upstream_sync.state()
        library = upstream_library()
        upstream_directory = (
            resolve_library_path(library)
            if library
            else paths.upstream_dir
        )
        library_name = library["name"] if library else "HD-Icons"
        categories = count_icon_categories(upstream_directory)
        icon_count = sum(categories.values())
        exists = upstream_directory.exists()
        if sync_state["in_progress"]:
            state = "syncing"
        elif sync_state["last_success"] is False:
            state = "failed"
        elif not exists:
            state = "missing"
        elif not upstream_sync.is_repository() or icon_count == 0:
            state = "incomplete"
        else:
            state = "ready"
        message = sync_state["last_message"]
        if state == "missing":
            message = library_name + " 图标库尚未下载"
        elif state == "incomplete":
            message = library_name + " 图标库不完整或为空，可删除后重新同步"
        elif state == "ready":
            message = (
                library_name
                + " 图标库已下载，共 "
                + str(icon_count)
                + " 个图标"
            )
        return jsonify({
            "success": True,
            "exists": exists,
            "library_id": library["id"] if library else None,
            "library_name": library_name,
            "directory": library.get("directory") if library else None,
            "sync_enabled": settings.is_upstream_sync_enabled(),
            "syncing": sync_state["in_progress"],
            "state": state,
            "count": icon_count,
            "categories": categories,
            "has_upstream_icons": icon_count > 0,
            "hidden_count": (
                len(exclusions.paths(library["id"])) if library else 0
            ),
            "message": message,
        })

    @app.delete("/api/upstream-icons")
    def delete_upstream_icons():
        if upstream_sync.state()["in_progress"]:
            return jsonify({
                "success": False,
                "message": "HD-Icons 图标库同步中，完成后再删除",
            }), 409
        if settings.is_upstream_sync_enabled():
            return jsonify({
                "success": False,
                "message": "请先关闭 HD-Icons 图标库同步",
            }), 409
        with upstream_sync.exclusive_operation(), registry_lock:
            if settings.is_upstream_sync_enabled():
                return jsonify({
                    "success": False,
                    "message": "请先关闭 HD-Icons 图标库同步",
                }), 409
            libraries = load_libraries()
            library = upstream_library(libraries)
            removed = False
            if library:
                removed = delete_managed_library(
                    paths.libraries_file,
                    paths.libraries_dir,
                    paths.thumbnails_dir,
                    libraries,
                    library,
                )
                exclusions.clear_library(library["id"])
            elif paths.upstream_dir.exists():
                shutil.rmtree(paths.upstream_dir)
                removed = True
        return jsonify({
            "success": True,
            "removed": removed,
            "message": (
                "已删除 HD-Icons 图标库"
                if removed
                else "HD-Icons 图标库不存在"
            ),
        })

    @app.get("/check-update")
    def check_update():
        result = upstream_sync.start()
        status = (
            409
            if result.get("disabled")
            else (202 if result.get("success") else 502)
        )
        return jsonify(result), status
