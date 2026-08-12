import json
import os
import re
import secrets
import tempfile
from pathlib import Path


MANIFEST_NAME = ".library.json"
DIRECTORY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class LibraryRegistryError(ValueError):
    pass


def load_registry(path):
    try:
        with Path(path).open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError):
        return []
    libraries = data.get("libraries") if isinstance(data, dict) else None
    if not isinstance(libraries, list):
        return []
    return [library for library in libraries if isinstance(library, dict)]


def save_json_atomic(path, data, prefix):
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_path = tempfile.mkstemp(prefix=prefix, suffix=".tmp", dir=destination.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary_path, destination)
    finally:
        if os.path.exists(temporary_path):
            os.unlink(temporary_path)


def save_registry(path, libraries):
    save_json_atomic(path, {"libraries": libraries}, ".libraries-")


def save_manifest(directory, library):
    save_json_atomic(Path(directory) / MANIFEST_NAME, {
        "id": library["id"],
        "name": library["name"],
        "link": library["link"],
    }, ".library-")


def validate_directory_name(name):
    if not isinstance(name, str) or not DIRECTORY_PATTERN.fullmatch(name):
        raise LibraryRegistryError("图标库目录名称只能包含字母、数字、点、短横线和下划线")
    if name in {".", ".."} or name.startswith("."):
        raise LibraryRegistryError("图标库目录名称无效")
    return name


def library_ids(libraries):
    return {item.get("id") for item in libraries if isinstance(item, dict)}


def generate_library_id(libraries, token_factory=secrets.token_hex):
    existing_ids = library_ids(libraries)
    while True:
        library_id = token_factory(2)
        if library_id not in existing_ids:
            return library_id


def library_directory(libraries_dir, library):
    directory = Path(library.get("directory", ""))
    root = Path(libraries_dir).resolve()
    candidate = (root / directory).resolve()
    if candidate.parent != root or not candidate.name:
        raise LibraryRegistryError("图标库目录位置无效")
    return candidate
