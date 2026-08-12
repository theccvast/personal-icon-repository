import json
import os
import re
import shutil
import tempfile
import threading
from pathlib import Path, PurePosixPath


LIBRARY_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def normalize_relative_path(value):
    if not isinstance(value, str) or "\\" in value:
        raise ValueError("图标路径无效")
    path = PurePosixPath(value)
    if path.is_absolute() or len(path.parts) < 2:
        raise ValueError("图标路径无效")
    if any(part in {"", ".", ".."} for part in path.parts):
        raise ValueError("图标路径无效")
    return path.as_posix()


class IconExclusionStore:
    def __init__(self, root):
        self._root = Path(root)
        self._lock = threading.Lock()
        self._cache = {}

    @staticmethod
    def _validate_library_id(library_id):
        if (
            not isinstance(library_id, str)
            or not LIBRARY_ID_PATTERN.fullmatch(library_id)
        ):
            raise ValueError("图标库 ID 无效")
        return library_id

    def _directory(self, library_id):
        return self._root / self._validate_library_id(library_id)

    def _file(self, library_id):
        return self._directory(library_id) / "excluded-icons.json"

    @staticmethod
    def _signature(path):
        try:
            stat = path.stat()
        except OSError:
            return None
        return stat.st_mtime_ns, stat.st_size

    def _load(self, library_id):
        path = self._file(library_id)
        signature = self._signature(path)
        cached = self._cache.get(library_id)
        if cached and cached[0] == signature:
            return cached[1]
        if signature is None:
            values = frozenset()
        else:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                raw_paths = data.get("paths") if isinstance(data, dict) else []
                values = frozenset(
                    normalize_relative_path(item)
                    for item in raw_paths
                    if isinstance(item, str)
                )
            except (OSError, ValueError, json.JSONDecodeError):
                values = frozenset()
        self._cache[library_id] = (signature, values)
        return values

    def paths(self, library_id):
        with self._lock:
            return self._load(library_id)

    def contains(self, library_id, relative_path):
        normalized = normalize_relative_path(relative_path)
        with self._lock:
            return normalized in self._load(library_id)

    def _write(self, library_id, values):
        directory = self._directory(library_id)
        path = directory / "excluded-icons.json"
        if not values:
            try:
                path.unlink()
            except FileNotFoundError:
                pass
            try:
                directory.rmdir()
            except OSError:
                pass
            self._cache[library_id] = (None, frozenset())
            return
        directory.mkdir(parents=True, exist_ok=True)
        fd, temporary_path = tempfile.mkstemp(
            prefix=".excluded-icons-",
            suffix=".tmp",
            dir=directory,
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(
                    {"version": 1, "paths": sorted(values)},
                    file,
                    ensure_ascii=False,
                    indent=2,
                )
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary_path, path)
        finally:
            if os.path.exists(temporary_path):
                os.unlink(temporary_path)
        stored = frozenset(values)
        self._cache[library_id] = (self._signature(path), stored)

    def hide(self, library_id, relative_path):
        normalized = normalize_relative_path(relative_path)
        with self._lock:
            values = set(self._load(library_id))
            values.add(normalized)
            self._write(library_id, values)
            return frozenset(values)

    def restore(self, library_id, relative_path):
        normalized = normalize_relative_path(relative_path)
        with self._lock:
            values = set(self._load(library_id))
            if normalized not in values:
                return False
            values.remove(normalized)
            self._write(library_id, values)
            return True

    def clear_library(self, library_id):
        with self._lock:
            directory = self._directory(library_id)
            if directory.exists():
                shutil.rmtree(directory)
            self._cache.pop(library_id, None)

    def prune(self, library_ids):
        live_ids = set(library_ids)
        if not self._root.exists():
            return
        with self._lock:
            for directory in self._root.iterdir():
                if directory.is_dir() and directory.name not in live_ids:
                    shutil.rmtree(directory)
                    self._cache.pop(directory.name, None)
