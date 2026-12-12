"""CanonicalSearchContext（J-001、J-003、J-004）。

Search Context 是一次 Search 请求内部的临时工作上下文，不进入 SQLite，也不跨
重启恢复。保留原始事实与规范化派生值的边界：raw_input 保留原文，domain /
full_host 为派生值。
"""

from dataclasses import dataclass, field
from urllib.parse import urlsplit


MAX_BROWSER_HINT_URL_LENGTH = 2048
_MAX_HINT_FIELD_LENGTH = 128


def _normalize_icon_hints(values) -> list[dict]:
    """校验并保留 Browser 页面明确提供的 URL / rel / sizes / type 事实。"""
    if not isinstance(values, list):
        return []
    result = []
    seen = set()
    for value in values:
        if not isinstance(value, dict):
            continue
        url = value.get("url")
        if not isinstance(url, str):
            continue
        url = url.strip()
        if not url or len(url) > MAX_BROWSER_HINT_URL_LENGTH or any(ch.isspace() for ch in url):
            continue
        try:
            parsed = urlsplit(url)
            hostname = parsed.hostname
            _ = parsed.port
        except ValueError:
            continue
        if (
            parsed.scheme.lower() not in ("http", "https")
            or not parsed.netloc
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            continue
        normalized_url = parsed._replace(fragment="").geturl()
        if normalized_url in seen:
            continue
        seen.add(normalized_url)
        hint = {"url": normalized_url}
        for key in ("rel", "sizes", "type"):
            field_value = value.get(key, "")
            if not isinstance(field_value, str):
                field_value = ""
            hint[key] = field_value.strip()[:_MAX_HINT_FIELD_LENGTH]
        result.append(hint)
    return result


@dataclass
class CanonicalSearchContext:
    """一次 Search 的结构化输入（PRD Search Context 冻结）。"""

    input_origin: str
    raw_input: str | None = None
    name: str | None = None
    domain: str | None = None
    full_host: str | None = None
    url: str | None = None
    title: str | None = None
    keywords: list[str] = field(default_factory=list)
    description: str | None = None
    icon_hints: list[dict] = field(default_factory=list)

    def match_terms(self) -> list[str]:
        """用于检索的词项：name + title + keywords（去空去重）。"""
        terms = []
        if self.name:
            terms.append(self.name)
        if self.title:
            terms.append(self.title)
        terms.extend(self.keywords)
        seen = set()
        result = []
        for term in terms:
            normalized = (term or "").strip().lower()
            if normalized and normalized not in seen:
                seen.add(normalized)
                result.append(normalized)
        return result


def from_advanced(
    *, name=None, domain=None, keywords=None, description=None
) -> CanonicalSearchContext:
    """Advanced Search：结构化字段，空字段不参与（J-003）。"""
    return CanonicalSearchContext(
        input_origin="advanced_search",
        name=name or None,
        domain=domain or None,
        keywords=list(keywords or []),
        description=description or None,
    )


def _normalize_keywords(values) -> list[str]:
    """去空、trim、大小写不敏感去重（保留首次出现形式）。"""
    seen = set()
    result = []
    for value in values or []:
        item = (value or "").strip()
        if item and item.lower() not in seen:
            seen.add(item.lower())
            result.append(item)
    return result


def from_browser(
    *,
    url=None,
    domain=None,
    title=None,
    description=None,
    name=None,
    keywords=None,
    icon_hints=None,
) -> CanonicalSearchContext:
    """Browser Extension：已知结构化字段直接提交，不压回 raw string（J-004 / Z-001）。"""
    return CanonicalSearchContext(
        input_origin="browser_extension",
        url=url or None,
        domain=domain or None,
        title=title or None,
        name=name or None,
        keywords=_normalize_keywords(keywords),
        description=description or None,
        icon_hints=_normalize_icon_hints(icon_hints),
    )
