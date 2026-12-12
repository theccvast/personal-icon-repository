"""三个 API-backed Icon Library Provider（Phase M、M-001~M-005）。

均从官方公共 API（无自建实例配置）用 `remote_json.get_json` 拉 JSON、解析为
`RawResult`；单 Provider 500 / timeout / invalid JSON / HTML / malformed item
一律返回 0 结果或跳过该项，不阻塞其他 Source，也不因 License 字段缺失而拒绝。
"""

from urllib.parse import quote

from . import remote_json
from .providers import RawResult, register_provider


def _validate_filter_config(config, allowed_fields: set[str]) -> dict:
    """只接受 Provider 明确支持的运行筛选项，不开放自定义 API 地址。"""
    if config is None:
        return {}
    if not isinstance(config, dict):
        raise ValueError("Provider 配置必须是对象")
    unknown = sorted(set(config) - allowed_fields)
    if unknown:
        raise ValueError(f"不支持的 Provider 配置字段：{', '.join(unknown)}")
    normalized = {}
    for key in sorted(allowed_fields):
        value = config.get(key)
        if value is None:
            continue
        if not isinstance(value, str):
            raise ValueError(f"{key} 必须是字符串")
        value = value.strip()
        if value:
            normalized[key] = value
    return normalized


def _query_from_context(context) -> str:
    parts = []
    if context.name:
        parts.append(context.name)
    parts.extend(context.keywords)
    seen = set()
    result = []
    for part in parts:
        text = (part or "").strip()
        if text and text not in seen:
            seen.add(text)
            result.append(text)
    return " ".join(result)


class IconifyProvider:
    provider_type = "iconify"
    catalog_url = "https://api.iconify.design"

    def validate_config(self, config):
        return _validate_filter_config(config, {"prefix", "category"})

    def identity_locator(self, config: dict) -> dict:
        return {"catalog": self.catalog_url}

    def search(self, context, source: dict) -> list[RawResult]:
        query = _query_from_context(context)
        if not query:
            return []
        url = f"https://api.iconify.design/search?query={quote(query)}&limit=50"
        try:
            data = remote_json.get_json(url)
        except Exception:
            return []
        if not isinstance(data, dict):
            return []
        icons = data.get("icons") or []
        results = []
        for icon in icons:
            if not isinstance(icon, str) or ":" not in icon:
                continue  # malformed item 跳过
            prefix, name = icon.split(":", 1)
            if not prefix or not name:
                continue
            results.append(
                RawResult(
                    provider_type="iconify",
                    source_id=source["source_id"],
                    display_name=name,
                    fetch_locator={"url": f"https://api.iconify.design/{prefix}/{name}.svg"},
                    metadata={"prefix": prefix, "icon": icon},
                )
            )
        return results


class GridaProvider:
    provider_type = "grida"
    catalog_url = "https://icons.grida.co"

    def validate_config(self, config):
        return _validate_filter_config(config, {"vendor"})

    def identity_locator(self, config: dict) -> dict:
        return {"catalog": self.catalog_url}

    def search(self, context, source: dict) -> list[RawResult]:
        query = _query_from_context(context)
        if not query:
            return []
        url = f"https://icons.grida.co/api/search?q={quote(query)}&limit=50"
        try:
            data = remote_json.get_json(url)
        except Exception:
            return []
        items = _grida_items(data)
        results = []
        for item in items:
            if not isinstance(item, dict):
                continue
            vendor = item.get("vendor")
            file = item.get("file")
            name = item.get("name") or file or ""
            if not vendor or not file:
                continue
            results.append(
                RawResult(
                    provider_type="grida",
                    source_id=source["source_id"],
                    display_name=name,
                    fetch_locator={"url": f"https://icons.grida.co/dist/{vendor}/{file}"},
                    metadata={"vendor": vendor, "file": file},
                )
            )
        return results


def _grida_items(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("items", "results", "data"):
            value = data.get(key)
            if isinstance(value, list):
                return value
    return []


class OpenIconProvider:
    provider_type = "open_icon"
    catalog_url = "https://api.open-icon.org"

    def validate_config(self, config):
        return _validate_filter_config(config, {"category"})

    def identity_locator(self, config: dict) -> dict:
        return {"catalog": self.catalog_url}

    def search(self, context, source: dict) -> list[RawResult]:
        query = _query_from_context(context)
        if not query:
            return []
        url = (
            "https://api.open-icon.org/v1/icons"
            f"?query={quote(query)}&page=1&perPage=24"
        )
        try:
            data = remote_json.get_json(url)
        except Exception:
            return []
        items = _open_icon_items(data)
        results = []
        for item in items:
            if not isinstance(item, dict):
                continue
            name = item.get("name") or item.get("slug") or ""
            if not name:
                continue
            results.append(
                RawResult(
                    provider_type="open_icon",
                    source_id=source["source_id"],
                    display_name=name,
                    fetch_locator={"url": f"https://api.open-icon.org/v1/icons/{name}.svg"},
                    metadata={"name": name},
                )
            )
        return results


def _open_icon_items(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("items", "icons", "results", "data"):
            value = data.get(key)
            if isinstance(value, list):
                return value
    return []


register_provider(IconifyProvider())
register_provider(GridaProvider())
register_provider(OpenIconProvider())
