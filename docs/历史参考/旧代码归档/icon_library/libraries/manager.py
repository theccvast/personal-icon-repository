import json
import shutil
from pathlib import Path

from .registry import (
    MANIFEST_NAME,
    LibraryRegistryError,
    generate_library_id,
    library_directory,
    load_registry,
    save_manifest,
    save_registry,
    validate_directory_name,
)


class LibraryManagerError(ValueError):
    pass


class LibraryConflictError(LibraryManagerError):
    pass


def find_library(library_id, libraries):
    for library in libraries:
        if isinstance(library, dict) and library.get("id") == library_id:
            return library
    return None


def library_path(libraries_dir, library):
    return library_directory(libraries_dir, library)


def find_upstream_library(libraries, upstream_source):
    for library in libraries:
        if isinstance(library, dict) and library.get("link") == upstream_source:
            return library
    return None


def ensure_library_manifest(libraries_dir, library):
    directory = library_path(libraries_dir, library)
    directory.mkdir(parents=True, exist_ok=True)
    manifest_path = directory / MANIFEST_NAME
    if not manifest_path.exists():
        save_manifest(directory, library)


def valid_library(libraries_dir, library):
    if not isinstance(library, dict) or not library.get("id") or not library.get("name"):
        return False
    try:
        directory = library_path(libraries_dir, library)
    except LibraryRegistryError:
        return False
    manifest_path = directory / MANIFEST_NAME
    if not directory.is_dir() or not manifest_path.is_file():
        return False
    try:
        with manifest_path.open("r", encoding="utf-8") as file:
            manifest = json.load(file)
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(manifest, dict):
        return False
    return (
        manifest.get("id") == library.get("id")
        and manifest.get("name") == library.get("name")
        and manifest.get("link") == library.get("link")
    )


def manifest_library(directory):
    manifest_path = Path(directory) / MANIFEST_NAME
    if not manifest_path.is_file():
        return None
    try:
        with manifest_path.open("r", encoding="utf-8") as file:
            manifest = json.load(file)
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(manifest, dict) or not manifest.get("id"):
        return None
    return manifest


def find_library_directory_by_id(libraries_dir, library_id):
    libraries_dir = Path(libraries_dir)
    if not libraries_dir.exists():
        return None
    for directory in libraries_dir.iterdir():
        if directory.is_dir():
            manifest = manifest_library(directory)
            if manifest and manifest.get("id") == library_id:
                return directory
    return None


def current_libraries(registry_path, libraries_dir):
    libraries = load_registry(registry_path)
    changed = False
    active = []
    for library in libraries:
        if not isinstance(library, dict):
            continue
        if valid_library(libraries_dir, library):
            active.append(library)
            continue
        directory = find_library_directory_by_id(libraries_dir, library.get("id"))
        if not directory:
            continue
        library["directory"] = directory.name
        try:
            if valid_library(libraries_dir, library):
                active.append(library)
                changed = True
        except LibraryRegistryError:
            continue
    if changed:
        save_registry(registry_path, libraries)
    return active


def ensure_upstream_library(
    registry_path,
    libraries_dir,
    upstream_source,
    id_factory=generate_library_id,
):
    libraries = load_registry(registry_path)
    library = find_upstream_library(libraries, upstream_source)
    if library:
        directory = library_path(libraries_dir, library)
        if not directory.exists():
            discovered_directory = find_library_directory_by_id(libraries_dir, library["id"])
            if discovered_directory:
                library["directory"] = discovered_directory.name
                save_registry(registry_path, libraries)
        ensure_library_manifest(libraries_dir, library)
        return library

    library = {
        "id": id_factory(libraries),
        "name": "HD-Icons",
        "link": upstream_source,
        "directory": "hd-icons",
        "status": "active",
    }
    directory = library_path(libraries_dir, library)
    if directory.exists():
        library["directory"] = "hd-icons-" + library["id"]
        directory = library_path(libraries_dir, library)
    directory.mkdir(parents=True, exist_ok=True)
    save_manifest(directory, library)
    libraries.append(library)
    save_registry(registry_path, libraries)
    return library


def update_library(registry_path, libraries_dir, libraries, library, name, directory_name):
    if not isinstance(name, str) or not name.strip():
        raise LibraryManagerError("图标库名称不能为空")
    directory_name = validate_directory_name(directory_name)
    old_directory = library_path(libraries_dir, library)
    new_library = {**library, "name": name.strip(), "directory": directory_name}
    new_directory = library_path(libraries_dir, new_library)
    if new_directory != old_directory and new_directory.exists():
        raise LibraryConflictError("图标库目录名称已存在")
    if new_directory != old_directory:
        old_directory.rename(new_directory)
    library.update({"name": new_library["name"], "directory": directory_name})
    save_manifest(new_directory, library)
    save_registry(registry_path, libraries)
    return library


def delete_library(registry_path, libraries_dir, thumbnails_dir, libraries, library):
    removed = False
    directory = library_path(libraries_dir, library)
    if directory.exists():
        shutil.rmtree(directory)
        removed = True
    thumbnail_directory = Path(thumbnails_dir) / "libraries" / library["id"]
    if thumbnail_directory.exists():
        shutil.rmtree(thumbnail_directory)
        removed = True
    save_registry(
        registry_path,
        [
            item
            for item in libraries
            if not isinstance(item, dict) or item.get("id") != library["id"]
        ],
    )
    return removed
