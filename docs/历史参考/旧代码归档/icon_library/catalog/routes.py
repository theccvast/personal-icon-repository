from pathlib import Path
from urllib.parse import quote

from flask import jsonify, request, send_from_directory

from .exclusions import normalize_relative_path
from .metadata import is_image
from .query import SUPPORTED_IMAGE_TYPES, scan_images, sort_images
from .thumbnails import library_thumbnail_path


def register_routes(
    app,
    *,
    paths,
    current_libraries,
    resolve_library_path,
    find_library,
    valid_library,
    exclusions,
):
    @app.get("/images")
    def get_images():
        image_type = request.args.get("type", "all").lower()
        library_id = request.args.get("library", "").strip()
        search_query = request.args.get("search", "").lower()
        images = []

        if image_type in {"all", "upload"} and library_id in {"", "upload"}:
            for image in scan_images(paths.upload_dir, "upload", search_query):
                image.update({
                    "library_id": None,
                    "library_name": "自定义图标",
                    "original_path": "/u/" + quote(image["name"]),
                    "thumbnail_path": "/t/u/" + quote(image["name"]),
                })
                images.append(image)

        libraries = current_libraries()
        selected_libraries = [
            library
            for library in libraries
            if not library_id or library["id"] == library_id
        ]
        category = image_type if image_type in SUPPORTED_IMAGE_TYPES else None
        if image_type != "upload" and library_id != "upload":
            for library in selected_libraries:
                directory = resolve_library_path(library)
                hidden_paths = exclusions.paths(library["id"])
                category_directories = (
                    [directory / category]
                    if category
                    else sorted(
                        item
                        for item in directory.iterdir()
                        if item.is_dir() and item.name != "__pycache__"
                    )
                )
                for category_directory in category_directories:
                    if not category_directory.is_dir():
                        continue
                    for image in scan_images(
                        category_directory,
                        category_directory.name,
                        search_query,
                    ):
                        relative_path = (
                            category_directory.name + "/" + image["name"]
                        )
                        if relative_path in hidden_paths:
                            continue
                        image.update({
                            "library_id": library["id"],
                            "library_name": library["name"],
                            "relative_path": relative_path,
                            "original_path": (
                                f"/l/{library['id']}/"
                                f"{quote(category_directory.name)}/"
                                f"{quote(image['name'])}"
                            ),
                            "thumbnail_path": (
                                f"/t/l/{library['id']}/"
                                f"{quote(category_directory.name)}/"
                                f"{quote(image['name'])}"
                            ),
                        })
                        images.append(image)

        if not libraries and not library_id and image_type != "upload":
            for item_type in (
                (category,) if category else SUPPORTED_IMAGE_TYPES
            ):
                folder = paths.upstream_dir / item_type
                if not folder.exists():
                    continue
                for image in scan_images(
                    folder,
                    item_type,
                    search_query,
                    include_dimensions=False,
                ):
                    image.update({
                        "library_id": None,
                        "library_name": "HD-Icons",
                        "original_path": (
                            "/icons/HD-Icons/"
                            + quote(item_type)
                            + "/"
                            + quote(image["name"])
                        ),
                        "thumbnail_path": (
                            "/icons/thumbnails/"
                            + quote(item_type)
                            + "/"
                            + quote(image["name"])
                        ),
                    })
                    images.append(image)

        sort_images(images)
        return jsonify(images)

    def library_icon(library_id, subpath, require_file):
        library = find_library(library_id)
        if not library or not valid_library(library):
            return None, None, (jsonify({
                "success": False,
                "message": "图标库不存在",
            }), 404)
        try:
            relative_path = normalize_relative_path(subpath)
        except ValueError as error:
            return None, None, (jsonify({
                "success": False,
                "message": str(error),
            }), 400)
        root = resolve_library_path(library).resolve()
        candidate = (root / Path(relative_path)).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            return None, None, (jsonify({
                "success": False,
                "message": "图标路径无效",
            }), 400)
        if require_file and (
            not candidate.is_file() or not is_image(candidate.name)
        ):
            return None, None, (jsonify({
                "success": False,
                "message": "图标不存在",
            }), 404)
        return library, relative_path, None

    @app.get("/api/libraries/<library_id>/hidden-icons")
    def get_hidden_icons(library_id):
        library = find_library(library_id)
        if not library or not valid_library(library):
            return jsonify({
                "success": False,
                "message": "图标库不存在",
            }), 404
        hidden_icons = []
        for relative_path in sorted(exclusions.paths(library_id)):
            parts = Path(relative_path).parts
            hidden_icons.append({
                "category": parts[0],
                "name": parts[-1],
                "path": relative_path,
                "preview_path": (
                    "/api/libraries/"
                    + quote(library_id)
                    + "/hidden-icons/"
                    + quote(relative_path)
                ),
            })
        return jsonify({
            "success": True,
            "library_id": library_id,
            "library_name": library["name"],
            "hidden_count": len(hidden_icons),
            "hidden_icons": hidden_icons,
        })

    @app.get("/api/libraries/<library_id>/hidden-icons/<path:subpath>")
    def preview_hidden_icon(library_id, subpath):
        library, relative_path, error = library_icon(library_id, subpath, False)
        if error:
            return error
        if relative_path not in exclusions.paths(library_id):
            return jsonify({
                "success": False,
                "message": "隐藏记录不存在",
            }), 404
        thumbnail_root = library_thumbnail_path(
            paths.thumbnails_dir,
            library_id,
        )
        if (thumbnail_root / Path(relative_path)).is_file():
            return send_from_directory(thumbnail_root, relative_path)
        return send_from_directory(
            resolve_library_path(library),
            relative_path,
        )

    @app.put("/api/libraries/<library_id>/hidden-icons/<path:subpath>")
    def hide_library_icon(library_id, subpath):
        _, relative_path, error = library_icon(library_id, subpath, True)
        if error:
            return error
        values = exclusions.hide(library_id, relative_path)
        return jsonify({
            "success": True,
            "hidden_count": len(values),
            "path": relative_path,
            "message": "图标已隐藏",
        })

    @app.delete("/api/libraries/<library_id>/hidden-icons/<path:subpath>")
    def restore_library_icon(library_id, subpath):
        _, relative_path, error = library_icon(library_id, subpath, False)
        if error:
            return error
        restored = exclusions.restore(library_id, relative_path)
        if not restored:
            return jsonify({
                "success": False,
                "message": "隐藏记录不存在",
            }), 404
        return jsonify({
            "success": True,
            "hidden_count": len(exclusions.paths(library_id)),
            "path": relative_path,
            "message": "图标已恢复",
        })
