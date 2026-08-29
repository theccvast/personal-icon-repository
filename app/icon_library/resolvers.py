"""URL Icon Resolver Provider（Phase N、N-001~N-006）。

按决策记录 V1.12，URL 解析器纳入 Source/Provider 管理：第一版内置
DuckDuckGo Icons / favicon.vip / bqb.cool 三个源（由 bootstrap seeding），
用户可自行添加同模板解析器（endpoint_template / input_mode / response_type）。

Resolver 只产出 fetch locator，不在 Search 阶段下载；真实内容由物化阶段校验
（D-4）。N-004：private / local 主机不发给公网解析器。
"""

import ipaddress
from urllib.parse import urlparse

from .providers import RawResult, register_provider
from .search.context import CanonicalSearchContext
from .search.normalize import derive_domain

RESOLVER_PROVIDER_TYPE = "url_icon_resolver"

_CLOUD_METADATA_IPS = (
    ipaddress.IPv4Address("169.254.169.254"),
    ipaddress.IPv4Address("169.254.170.2"),
    ipaddress.IPv4Address("100.100.100.200"),
)


def _host_of(value: str) -> str:
    parsed = urlparse(value if "://" in value else f"//{value}")
    return (parsed.hostname or "").lower()


def _is_private_or_local(host: str) -> bool:
    """N-004：private / local 主机不得发给公网 Resolver。"""
    if not host:
        return True
    if host == "localhost" or host.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        # 域名字符串不做 DNS 解析 / 不猜服务名
        return False
    return bool(
        ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_unspecified
        or ip.is_reserved
        or ip.is_private
        or ip in _CLOUD_METADATA_IPS
    )


def _resolver_domain(context: CanonicalSearchContext) -> tuple[str, str]:
    """返回 (display_domain, base_domain)；无 URL/Domain 时 ("", "")。"""
    if context.domain:
        return context.domain, context.domain
    source = context.url or context.full_host
    if not source:
        return "", ""
    full, base = derive_domain(source if "://" in source else f"//{source}")
    return base or full, base or full


class UrlIconResolverProvider:
    """模板式 URL 图标解析器（D-3）。

    `endpoint_template` 必须包含与 input_mode 匹配的占位符：
    - input_mode=url    -> 必须包含 {url}
    - input_mode=domain -> 必须包含 {domain}
    response_type 仅 direct / redirect（v1 边界，json 暂缓）。
    """

    provider_type = RESOLVER_PROVIDER_TYPE

    immutable_config_keys = frozenset()

    def validate_config(self, config):
        config = config or {}
        template = (config.get("endpoint_template") or "").strip()
        if not template.startswith(("http://", "https://")):
            raise ValueError("endpoint_template 必须为 http/https 地址")
        input_mode = config.get("input_mode") or "domain"
        if input_mode not in ("url", "domain"):
            raise ValueError("input_mode 必须为 url 或 domain")
        placeholder = "{url}" if input_mode == "url" else "{domain}"
        if placeholder not in template:
            raise ValueError(f"endpoint_template 必须包含 {placeholder}")
        response_type = config.get("response_type") or "direct"
        if response_type not in ("direct", "redirect"):
            raise ValueError("response_type 仅支持 direct / redirect")
        return {
            "endpoint_template": template,
            "input_mode": input_mode,
            "response_type": response_type,
        }

    def search(self, context: CanonicalSearchContext, source: dict) -> list[RawResult]:
        config = source.get("config") or {}
        input_mode = config.get("input_mode") or "domain"
        if input_mode == "url":
            target = context.url
        else:
            target = context.domain or context.full_host
            if not target and context.url:
                _, base = derive_domain(context.url)
                target = base or urlparse(context.url).hostname or ""
        if not target:
            return []
        host = _host_of(target)
        if _is_private_or_local(host):
            return []
        display_domain, base_domain = _resolver_domain(context)
        if not display_domain:
            display_domain = host
        template = config.get("endpoint_template") or ""
        if input_mode == "url":
            filled = template.replace("{url}", target)
        else:
            filled = template.replace("{domain}", display_domain)
        if not filled.startswith(("http://", "https://")):
            return []
        return [RawResult(
            provider_type=RESOLVER_PROVIDER_TYPE,
            source_id=source["source_id"],
            display_name=f"{display_domain}.ico",
            fetch_locator={"url": filled},
            metadata={"domain": base_domain or display_domain},
        )]


register_provider(UrlIconResolverProvider())
