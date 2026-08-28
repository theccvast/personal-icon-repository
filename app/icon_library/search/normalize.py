"""Simple Search Normalizer 与 domain 派生（J-002、J-005）。"""

import re
from urllib.parse import urlparse

import tldextract

from .context import CanonicalSearchContext

_DOMAIN_EXTRACTOR = tldextract.TLDExtract(suffix_list_urls=())


def derive_domain(source_url: str | None) -> tuple[str, str]:
    """返回 (full_host, base_domain)；无有效来源则返回 ("", "")。

    full_host 保留原始 host（如 docs.github.com），base_domain 为主域
    （如 github.com），不因归一化丢失 full host（PRD J-005）。
    """
    if not source_url:
        return "", ""
    parsed = urlparse(source_url)
    host = (parsed.hostname or "").lower()
    if not host:
        return "", ""
    try:
        ext = _DOMAIN_EXTRACTOR(host)
        base = ext.domain
        if ext.suffix:
            base = f"{ext.domain}.{ext.suffix}"
    except Exception:
        base = host
    return host, base


def _split_terms(raw: str) -> list[str]:
    parts = re.split(r"[\s,;|]+", raw)
    return [p for p in parts if p]


def normalize_simple(raw: str) -> CanonicalSearchContext:
    """Simple Search：raw string -> CanonicalSearchContext。

    只做确定性清洗 / URL / domain 识别 / 明显名称提取 / 关键词拆分，不做主动
    语义扩写（PRD J-002）。
    """
    raw = (raw or "").strip()
    ctx = CanonicalSearchContext(input_origin="simple_search", raw_input=raw)
    if not raw:
        return ctx

    url_like = "://" in raw
    parsed = urlparse(raw if url_like else f"//{raw}")
    host = (parsed.hostname or "").lower()
    if host and (url_like or "." in host):
        full_host, base_domain = derive_domain(raw if url_like else f"//{raw}")
        if full_host:
            ctx.url = raw if url_like else f"//{raw}"
            ctx.full_host = full_host
            ctx.domain = base_domain
            name = base_domain.split(".")[0] if base_domain else host.split(".")[0]
            if name:
                ctx.name = name
        terms = [ctx.name] if ctx.name else []
    else:
        terms = _split_terms(raw)
        if terms:
            ctx.name = terms[0]

    seen = set()
    keywords = []
    for term in terms:
        normalized = (term or "").strip().lower()
        if normalized and normalized not in seen:
            seen.add(normalized)
            keywords.append(normalized)
    ctx.keywords = keywords
    if not ctx.name and keywords:
        ctx.name = keywords[0]
    return ctx
