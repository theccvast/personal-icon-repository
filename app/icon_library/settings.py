"""settings 读写（PRD 11.9、13.2）。"""

import re
from urllib.parse import urlsplit

from . import db, errors
from .config import AppPaths
from .transactions import transaction

_SERVICE_URL_PATTERN = re.compile(
    r"^https?://[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::[0-9]{1,5})?/?$"
)

_PROXY_SCHEMES = ("http", "https", "socks5", "socks5h")

_FIELDS = {
    "sync_record_retention_limit",
    "notification_retention_limit",
    "auto_sync_interval_hours",
    "max_concurrent_syncs",
    "default_copy_link_mode",
    "default_id_link_include_extension",
    "theme_mode",
    "custom_copy_url",
    "sync_proxy_url",
}


def read_settings(paths: AppPaths) -> dict:
    """读取唯一 settings 行（id=1），返回字段字典（PRD 11.9）。"""
    conn = db.connect(paths)
    try:
        row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
    finally:
        conn.close()
    if row is None:
        raise RuntimeError("settings 行缺失")
    return dict(row)


def to_public(row: dict) -> dict:
    """普通设置视图：不含密码哈希，布尔字段转 bool（PRD 13.2）。"""
    item = dict(row)
    item.pop("id", None)
    item.pop("auth_password_hash", None)
    item.pop("hd_icons_preset_auto_sync", None)
    item["default_id_link_include_extension"] = bool(
        item["default_id_link_include_extension"]
    )
    return item


def public_settings(paths: AppPaths) -> dict:
    return to_public(read_settings(paths))


def set_preset_auto_sync(paths: AppPaths, enabled: bool) -> None:
    """预配置 HD-Icons 占位卡片的自动同步开关值（PRD 8.1.5、8.5.4）。

    属于单个 Library 的定制设置，持久化于 settings 表但不进入设置页
    （不出现在 public_settings / update_settings 白名单）。
    """
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE settings SET hd_icons_preset_auto_sync = ? WHERE id = 1",
            (1 if enabled else 0,),
        )

def normalize_service_url(value) -> str | None:
    """校验完整服务地址（PRD 8.4.4、11.9）；合法规范化（去末尾 /），
    空或非法返回 None。"""
    if value is None:
        return None
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value:
        return None
    if not _SERVICE_URL_PATTERN.fullmatch(value):
        return None
    return value.rstrip("/")


def normalize_proxy_url(value) -> str | None:
    """校验同步代理地址（决策记录第 7 节）；合法原样返回，空或非法返回 None。

    支持 http/https/socks5/socks5h，凭据内嵌 URL（user:pass@host:port）。
    """
    if value is None:
        return None
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value:
        return None
    parsed = urlsplit(value)
    if (
        parsed.scheme not in _PROXY_SCHEMES
        or not parsed.netloc
        or not parsed.hostname
    ):
        return None
    try:
        if parsed.port is not None and not (1 <= parsed.port <= 65535):
            return None
    except ValueError:
        return None
    return value


def update_settings(paths: AppPaths, changes: dict) -> dict:
    """部分更新普通设置（单事务原子）；校验失败抛 400 不落库。

    只接受白名单七列；未知字段 400 `unknown_field`；字段值非法
    400 `invalid_setting`，`details` 携带字段名与合法范围。
    """
    if not isinstance(changes, dict) or not changes:
        raise errors.ApiError(400, "unknown_field", "未提供任何设置字段")
    unknown = set(changes) - _FIELDS
    if unknown:
        raise errors.ApiError(
            400, "unknown_field", "存在未知设置字段",
            details={"fields": sorted(unknown)},
        )
    normalized = {}
    for field, value in changes.items():
        normalized[field] = _normalize_field(field, value)

    with transaction(paths) as conn:
        assignments = ", ".join(f"{field} = ?" for field in normalized)
        conn.execute(
            f"UPDATE settings SET {assignments} WHERE id = 1",
            list(normalized.values()),
        )
    return read_settings(paths)


def _normalize_field(field: str, value):
    rule = _RULES[field]
    if rule["type"] == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            _invalid(field, rule["hint"])
        if not (rule["min"] <= value <= rule["max"]):
            _invalid(field, rule["hint"])
        return value
    if rule["type"] == "enum":
        if not isinstance(value, str) or value not in rule["choices"]:
            _invalid(field, rule["hint"])
        return value
    if rule["type"] == "bool":
        if isinstance(value, bool):
            return int(value)
        if value in (0, 1):
            return value
        _invalid(field, rule["hint"])
    if rule["type"] == "proxy_url":
        normalized = normalize_proxy_url(value)
        if normalized is None and value not in (None, ""):
            _invalid(field, rule["hint"])
        return normalized
    # custom_copy_url
    normalized = normalize_service_url(value)
    if normalized is None and value not in (None, ""):
        _invalid(field, rule["hint"])
    return normalized


def _invalid(field: str, hint: str) -> None:
    raise errors.ApiError(
        400, "invalid_setting", f"设置字段 {field} 无效",
        details={"field": field, "hint": hint},
    )


_RULES = {
    "sync_record_retention_limit": {
        "type": "int", "min": 10, "max": 1000, "hint": "10–1000",
    },
    "notification_retention_limit": {
        "type": "int", "min": 10, "max": 100000, "hint": "10–100000",
    },
    "auto_sync_interval_hours": {
        "type": "int", "min": 1, "max": 168, "hint": "1–168",
    },
    "max_concurrent_syncs": {
        "type": "int", "min": 1, "max": 10 ** 9, "hint": "≥1",
    },
    "default_copy_link_mode": {
        "type": "enum", "choices": ("id", "path"), "hint": "id 或 path",
    },
    "default_id_link_include_extension": {
        "type": "bool", "hint": "0 或 1",
    },
    "theme_mode": {
        "type": "enum", "choices": ("system", "dark", "light"),
        "hint": "system、dark 或 light",
    },
    "custom_copy_url": {
        "type": "url", "hint": "完整服务地址（http/https，可含端口，不含路径）",
    },
    "sync_proxy_url": {
        "type": "proxy_url",
        "hint": "http/https/socks5/socks5h://host:port（可含 user:pass@），留空表示使用容器环境变量",
    },
}
