"""Hard Filter（O-001、O-002）。"""

import json
from pathlib import Path
from urllib.parse import urlparse

from .names import is_allowed_format


def _locator_key(fetch_locator: dict | None) -> str:
    return json.dumps(fetch_locator or {}, sort_keys=True, ensure_ascii=False)


def _locator_is_supported(raw_result) -> bool:
    # D-4（决策记录 V1.12）：URL 解析器结果按契约放行——其职责即返回图标；
    # 真实内容校验由物化阶段兜底，URL 是否带扩展名不作为前提。
    if getattr(raw_result, "provider_type", None) == "url_icon_resolver":
        return True
    locator = raw_result.fetch_locator or {}
    path = locator.get("path") if isinstance(locator, dict) else None
    if not path:
        url = locator.get("url") if isinstance(locator, dict) else ""
        path = urlparse(url or "").path
    name = Path(path or "").name
    if not name and isinstance(raw_result.metadata, dict):
        format_value = raw_result.metadata.get("format")
        if format_value:
            name = f"icon.{format_value}"
    return is_allowed_format(name)


def hard_filter_remote(raw_results) -> list:
    """O-001：受支持资源、可靠 fetch locator、同 Source 确切去重（O-002）。"""
    seen = set()
    results = []
    for raw_result in raw_results:
        if not raw_result.fetch_locator:
            continue
        if not _locator_is_supported(raw_result):
            continue
        key = (raw_result.provider_type, raw_result.source_id, _locator_key(raw_result.fetch_locator))
        if key in seen:
            continue
        seen.add(key)
        results.append(raw_result)
    return results


def hard_filter_local(local_items) -> list:
    """O-001 ④：Local 对象明确不可用（file_status=missing）时过滤。"""
    return [item for item in local_items if item.get("file_status") != "missing"]
