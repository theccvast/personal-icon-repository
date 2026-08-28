"""Homepage Adapter 独立配置（T-001，方案 B）。

配置与 PIR Global settings 分离，仅由 Homepage Adapter 这一扩展组件读写。
- Homepage config directory：目录级 mount，由环境变量提供。
- Homepage Icon Base URL override：独立配置（JSON）字段。
- Browser Extension access 启用开关与专用密码 hash：独立配置（JSON）字段。
- PIR Default Icon Base URL：环境变量，缺省为空（继承相对路径 `/I_<id>` 行为）。
"""

import json
import os
from pathlib import Path

from ...config import AppPaths

HOMEPAGE_CONFIG_DIR_ENV = "ICON_REPOSITORY_HOMEPAGE_CONFIG_DIR"
DEFAULT_ICON_BASE_URL_ENV = "ICON_REPOSITORY_BASE_URL"
CONFIG_FILENAME = "homepage_adapter.json"

_FIELDS = (
    "homepage_icon_base_url",
    "browser_extension_enabled",
    "browser_extension_password_hash",
)

_DEFAULTS = {
    "homepage_icon_base_url": "",
    "browser_extension_enabled": False,
    "browser_extension_password_hash": None,
}


def homepage_config_dir() -> Path | None:
    """解析 Homepage Config Directory 环境变量；未配置返回 None。"""
    value = os.environ.get(HOMEPAGE_CONFIG_DIR_ENV, "")
    value = value.strip() if value else ""
    return Path(value) if value else None


def default_icon_base_url() -> str:
    """PIR Default Icon Base URL；未配置返回空字符串（继承相对路径 `/I_<id>`）。"""
    value = os.environ.get(DEFAULT_ICON_BASE_URL_ENV, "")
    return value.strip() if value else ""


def _config_path(paths: AppPaths) -> Path:
    return Path(paths.config_dir) / CONFIG_FILENAME


def read_config(paths: AppPaths) -> dict:
    """读取 Homepage Adapter 独立配置；文件不存在时返回默认值。"""
    config = dict(_DEFAULTS)
    path = _config_path(paths)
    if path.is_file():
        with open(path, "r", encoding="utf-8") as source:
            raw = json.load(source)
        for field in _FIELDS:
            if field in raw:
                config[field] = raw[field]
    return config


def update_config(paths: AppPaths, changes: dict) -> dict:
    """部分更新独立配置；未知字段忽略。"""
    config = read_config(paths)
    for field in _FIELDS:
        if field in changes:
            config[field] = changes[field]
    path = _config_path(paths)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as target:
            json.dump(config, target, ensure_ascii=False, indent=2)
            target.flush()
            os.fsync(target.fileno())
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        raise
    return config
