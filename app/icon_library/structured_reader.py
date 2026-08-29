"""Structured Reader（L-007）。

Git Source 结构化图标元数据读取，按三级级联：

1. Known Source Mapping：只用于已知结构的预置 Source；第一版注册表为空，
   注册 / 查找机制保留（PRD：Source-specific Mapping 只用于预置 Source）。
2. Generic Field Dictionary：先确认记录确实对应一个图标（存在受支持扩展名
   证据），再读取已知字段白名单；禁止全局扫描任意 JSON 的 name/url。
3. filename/path fallback：由调用方（GitHub Provider）的 tree 匹配承担，
   本模块不重复实现。

本模块不包含 repo 上下文；产出 `StructuredIcon` 后由 Provider 组装
`RawResult`（含 fetch_locator）。
"""

from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from .names import is_allowed_format

# v1 保守 metadata 文件名集合：GitHub Provider 只把 basename 命中以下集合的
# JSON blob 当作结构化元数据读取；不扫任意 JSON。
METADATA_FILENAMES = frozenset(
    {
        "catalog.json",
        "metadata.json",
        "icons.json",
        "index.json",
    }
)

# 文档级集合键白名单：仅当整个 JSON 不是单个图标记录时，才在这些键下找列表。
_COLLECTION_KEYS = ("icons", "items", "results", "data", "entries")

_NAME_KEYS = ("name", "title", "label")
_URL_KEYS = ("url", "source", "source_url")
_PATH_KEYS = ("path", "file", "filename")
_ALIAS_KEYS = ("alias", "aliases")
_TAG_KEYS = ("tag", "tags", "keyword", "keywords")
_CATEGORY_KEYS = ("category", "categories")
_FORMAT_KEYS = ("format", "extension")
_BASE_KEY = "base"
_VARIANT_KEYS = ("variant", "variants", "light", "dark")

# Known Source Mapping 注册表：key = (provider_type, 文件路径)，value = 转换函数。
KNOWN_SOURCE_MAPPINGS: dict[tuple[str, str], callable] = {}


def register_known_mapping(provider_type: str, path: str, converter) -> None:
    """注册已知结构的 Source 专属映射（v1 无内置条目）。"""
    KNOWN_SOURCE_MAPPINGS[(provider_type, path)] = converter


def is_metadata_filename(path: str) -> bool:
    """文件名是否属于 v1 保守 metadata 集合（按 basename 判断）。"""
    return Path(path or "").name in METADATA_FILENAMES


@dataclass
class StructuredIcon:
    """Generic Field Dictionary 产出的图标记录（不含 repo 上下文）。"""

    display_name: str
    format: str | None = None
    url: str | None = None
    path: str | None = None
    aliases: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    variant: str | None = None


def _first_str(record: dict, keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _str_list(record: dict, keys: tuple[str, ...]) -> list[str]:
    values: list[str] = []
    for key in keys:
        value = record.get(key)
        if isinstance(value, str):
            if value.strip():
                values.append(value.strip())
        elif isinstance(value, list):
            values.extend(item for item in value if isinstance(item, str) and item.strip())
    seen = set()
    result = []
    for item in values:
        stripped = item.strip()
        if stripped and stripped not in seen:
            seen.add(stripped)
            result.append(stripped)
    return result


def _normalize_format(value: str | None) -> str | None:
    if not value:
        return None
    fmt = value.strip().lstrip(".").lower()
    return fmt or None


def _has_icon_evidence(record: dict) -> str | None:
    """确认记录确实是图标：返回受支持格式；无法确认返回 None。

    证据来源：format/extension 字段值，或 path/file/filename/url 值以受支持
    扩展名结尾。没有扩展名证据的记录不做语义猜测。
    """
    for key in _FORMAT_KEYS:
        fmt = _normalize_format(_first_str(record, (key,)))
        if fmt and is_allowed_format(f"x.{fmt}"):
            return fmt
    for key in _PATH_KEYS:
        value = _first_str(record, (key,))
        if value and is_allowed_format(Path(value).name):
            return _normalize_format(Path(value).suffix)
    for key in _URL_KEYS:
        value = _first_str(record, (key,))
        if value:
            path = urlparse(value).path
            if is_allowed_format(Path(path).name):
                return _normalize_format(Path(path).suffix)
    return None


def read_record(record) -> StructuredIcon | None:
    """Generic Field Dictionary：单条记录 → StructuredIcon（无证据返回 None）。"""
    if not isinstance(record, dict):
        return None
    fmt = _has_icon_evidence(record)
    if fmt is None:
        return None
    path_value = _first_str(record, _PATH_KEYS)
    url_value = _first_str(record, _URL_KEYS)
    name_value = _first_str(record, _NAME_KEYS)
    base_value = _first_str(record, (_BASE_KEY,))
    display_name = (
        name_value
        or (Path(path_value).stem if path_value else None)
        or base_value
        or (Path(urlparse(url_value).path).stem if url_value else None)
        or "icon"
    )
    return StructuredIcon(
        display_name=display_name,
        format=fmt,
        url=url_value,
        path=path_value,
        aliases=_str_list(record, _ALIAS_KEYS),
        tags=_str_list(record, _TAG_KEYS),
        categories=_str_list(record, _CATEGORY_KEYS),
        variant=_first_str(record, _VARIANT_KEYS),
    )


def read_document(document) -> list[StructuredIcon]:
    """文档 → StructuredIcon 列表。

    - list：逐项读取，非 dict / 无证据项跳过；
    - dict：先按单条记录尝试；不是单条记录时，只读取白名单集合键下的列表；
    - 其余类型：无结果。
    """
    if isinstance(document, list):
        icons = []
        for item in document:
            icon = read_record(item)
            if icon is not None:
                icons.append(icon)
        return icons
    if isinstance(document, dict):
        single = read_record(document)
        if single is not None:
            return [single]
        for key in _COLLECTION_KEYS:
            value = document.get(key)
            if isinstance(value, list):
                icons = []
                for item in value:
                    icon = read_record(item)
                    if icon is not None:
                        icons.append(icon)
                if icons:
                    return icons
        return []
    return []
