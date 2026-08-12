from flask import jsonify, request

from icon_library.catalog.query import count_directory_categories

from .manager import (
    LibraryConflictError,
    LibraryManagerError,
    delete_library as delete_managed_library,
    update_library as update_managed_library,
)
from .registry import LibraryRegistryError


def register_routes(
    app,
    *,
    paths,
    registry_lock,
    upstream_source,
    settings,
    upstream_sync,
    load_libraries,
    current_libraries,
    find_library,
    valid_library,
    resolve_library_path,
    exclusions,
):
    def library_summary(library):
        categories = count_directory_categories(
            resolve_library_path(library)
        )
        return {
            "id": library["id"],
            "name": library["name"],
            "link": library.get("link", ""),
            "directory": library.get("directory", ""),
            "status": library.get("status", "active"),
            "count": sum(categories.values()),
            "categories": categories,
            "sync_enabled": (
                library.get("link") == upstream_source
                and settings.is_upstream_sync_enabled()
            ),
            "syncing": (
                library.get("link") == upstream_source
                and upstream_sync.state()["in_progress"]
            ),
        }

    @app.get("/api/libraries")
    def get_libraries():
        summaries = [
            library_summary(library)
            for library in current_libraries()
        ]
        return jsonify({
            "success": True,
            "libraries": [
                library for library in summaries if library["count"] > 0
            ],
        })

    @app.put("/api/libraries/<library_id>")
    def update_library(library_id):
        payload = request.get_json(silent=True) or {}
        with registry_lock:
            libraries = load_libraries()
            library = find_library(library_id, libraries)
            if not library or not valid_library(library):
                return jsonify({
                    "success": False,
                    "message": "图标库不存在",
                }), 404
            if (
                library.get("link") == upstream_source
                and upstream_sync.state()["in_progress"]
            ):
                return jsonify({
                    "success": False,
                    "message": "图标库同步中，完成后再修改",
                }), 409
            try:
                library = update_managed_library(
                    paths.libraries_file,
                    paths.libraries_dir,
                    libraries,
                    library,
                    payload.get("name", library["name"]),
                    payload.get("directory", library.get("directory", "")),
                )
            except LibraryConflictError as error:
                return jsonify({
                    "success": False,
                    "message": str(error),
                }), 409
            except (LibraryManagerError, LibraryRegistryError) as error:
                return jsonify({
                    "success": False,
                    "message": str(error),
                }), 400
        return jsonify({
            "success": True,
            "library": library_summary(library),
        })

    @app.delete("/api/libraries/<library_id>")
    def delete_library(library_id):
        with registry_lock:
            libraries = load_libraries()
            library = find_library(library_id, libraries)
            if not library or not valid_library(library):
                return jsonify({
                    "success": False,
                    "message": "图标库不存在",
                }), 404
            if library.get("link") == upstream_source:
                if upstream_sync.state()["in_progress"]:
                    return jsonify({
                        "success": False,
                        "message": "图标库同步中，完成后再删除",
                    }), 409
                if settings.is_upstream_sync_enabled():
                    return jsonify({
                        "success": False,
                        "message": "请先关闭 HD-Icons 图标库同步",
                    }), 409
            delete_managed_library(
                paths.libraries_file,
                paths.libraries_dir,
                paths.thumbnails_dir,
                libraries,
                library,
            )
            exclusions.clear_library(library["id"])
        return jsonify({
            "success": True,
            "message": "已删除" + library["name"] + "图标库",
        })
