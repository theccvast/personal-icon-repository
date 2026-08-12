import json
import os
import tempfile
from urllib.parse import urlsplit, urlunsplit


DEFAULT_SETTINGS = {
    "upstream_sync_enabled": False,
    "custom_copy_url": "",
}


def normalize_copy_url(value):
    if not isinstance(value, str):
        raise ValueError("复制地址必须是字符串")
    url = value.strip()
    if not url:
        return ""
    try:
        parsed = urlsplit(url)
    except ValueError as error:
        raise ValueError("复制地址格式无效") from error
    if (
        parsed.scheme.lower() not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("复制地址必须是完整服务地址，不能包含路径、参数或锚点")
    try:
        parsed.port
    except ValueError as error:
        raise ValueError("复制地址端口无效") from error
    return urlunsplit((parsed.scheme.lower(), parsed.netloc, "", "", ""))


class SettingsStore:
    def __init__(self, icons_dir, settings_file, environment=None, logger=None):
        self._icons_dir = icons_dir
        self._settings_file = settings_file
        self._environment = os.environ if environment is None else environment
        self._logger = logger

    @property
    def path(self):
        return self._settings_file

    def load(self):
        settings = DEFAULT_SETTINGS.copy()
        try:
            with self._settings_file.open("r", encoding="utf-8") as file:
                saved = json.load(file)
            if isinstance(saved, dict):
                settings.update(saved)
        except (OSError, json.JSONDecodeError):
            pass
        settings["upstream_sync_enabled"] = (
            settings.get("upstream_sync_enabled") is True
        )
        try:
            settings["custom_copy_url"] = normalize_copy_url(
                settings.get("custom_copy_url", "")
            )
        except ValueError:
            settings["custom_copy_url"] = ""
        return settings

    def save(self, settings):
        self._icons_dir.mkdir(parents=True, exist_ok=True)
        clean_settings = {
            "upstream_sync_enabled": (
                settings.get("upstream_sync_enabled") is True
            ),
            "custom_copy_url": normalize_copy_url(
                settings.get("custom_copy_url", "")
            ),
        }
        fd, temporary_path = tempfile.mkstemp(
            prefix=".hd-icons-settings-",
            suffix=".tmp",
            dir=self._icons_dir,
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(clean_settings, file, ensure_ascii=False, indent=2)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary_path, self._settings_file)
        finally:
            if os.path.exists(temporary_path):
                os.unlink(temporary_path)

    def is_upstream_sync_enabled(self):
        return self.load()["upstream_sync_enabled"]

    def docker_copy_url(self):
        try:
            return normalize_copy_url(self._environment.get("CUSTOM_URL", ""))
        except ValueError:
            if self._logger is not None:
                self._logger.warning("CUSTOM_URL 格式无效，已忽略")
            return ""
