"""settings 读写（PRD 11.9、13.2）。"""

import re

from . import db, errors
from .config import AppPaths
from .transactions import transaction

_SERVICE_URL_PATTERN = re.compile(
    r"^https?://[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::[0-9]{1,5})?/?$"
)

_FIELDS = {
    "notification_retention_limit",
    "default_copy_link_mode",
    "default_id_link_include_extension",
    "theme_mode",
    "custom_copy_url",
    "trash_retention_days",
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
    item["default_id_link_include_extension"] = bool(
        item["default_id_link_include_extension"]
    )
    return item


def public_settings(paths: AppPaths) -> dict:
    return to_public(read_settings(paths))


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


def update_settings(paths: AppPaths, changes: dict) -> dict:
    """部分更新普通设置（单事务原子）；校验失败抛 400 不落库。

    只接受白名单六列；未知字段 400 `unknown_field`；字段值非法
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
    if "trash_retention_days" in changes:
        from .trash import wake_cleaner

        wake_cleaner()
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
    "notification_retention_limit": {
        "type": "int", "min": 10, "max": 100000, "hint": "10–100000",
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
    "trash_retention_days": {
        "type": "int", "min": 1, "max": 365, "hint": "1–365",
    },
}
