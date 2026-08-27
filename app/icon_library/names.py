"""名称与格式规则（PRD 6.3、8.2.1、8.3.4）。"""

from pathlib import Path


ALLOWED_FORMATS = frozenset(
    {"svg", "png", "jpg", "jpeg", "webp", "gif", "ico", "avif"}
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


def normalize_filename(name) -> str | None:
    """清洗候选文件名为单一合法文件名（PRD 6.3、8.2.1、8.3.4）。

    去除路径只保留 basename；拒绝空值、`.`/`..` 与不支持扩展名；
    保留原扩展名（jpeg/jpg 视为同一家族，但不强制改名）。
    """
    if not isinstance(name, str):
        return None
    base = name.replace("\\", "/").split("/")[-1]
    if base == "" or base in (".", ".."):
        return None
    if not is_allowed_format(base):
        return None
    return base
