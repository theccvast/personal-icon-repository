"""名称与格式规则（PRD 6.3、8.2.1、8.3.4）。"""

from pathlib import Path


ALLOWED_FORMATS = frozenset(
    {"svg", "png", "jpg", "webp", "gif", "ico", "avif"}
)

_FORMAT_ALIASES = {"jpeg": "jpg"}


def derived_format(name) -> str | None:
    """由名称最后一个扩展名派生格式（去点小写），无扩展名返回 None。"""
    if not isinstance(name, str):
        return None
    suffix = Path(name).suffix
    if not suffix:
        return None
    fmt = suffix[1:].lower()
    return _FORMAT_ALIASES.get(fmt, fmt) or None


def is_allowed_format(name) -> bool:
    return derived_format(name) in ALLOWED_FORMATS
