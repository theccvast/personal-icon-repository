"""复制链接配置（PRD 8.4.4）。批次 9、12。

服务根地址优先级：`settings.custom_copy_url` > 环境变量 `CUSTOM_URL` >
当前请求 Host；两者只接受完整服务地址（http/https、可含端口、不含
路径/参数/锚点），非法或缺失时回退下一优先级。地址校验与规范化统一
由 `settings.normalize_service_url` 提供。
"""

import os

from flask import request

from .settings import normalize_service_url, read_settings


def copy_config(paths):
    settings = read_settings(paths)
    return {
        "root_url": _resolve_root_url(settings),
        "default_mode": settings["default_copy_link_mode"],
        "id_include_extension": bool(settings["default_id_link_include_extension"]),
    }


def _resolve_root_url(settings: dict) -> str:
    custom = normalize_service_url(settings.get("custom_copy_url"))
    if custom:
        return custom
    env_url = normalize_service_url(os.environ.get("CUSTOM_URL"))
    if env_url:
        return env_url
    return request.host_url.rstrip("/")
