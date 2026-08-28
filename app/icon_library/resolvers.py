"""URL Icon Resolver（Phase N、N-001~N-004）。

Resolver 是 PIR Search 侧能力（非 Source）：输入只接受 URL / Domain；无输入
不调用；输出 Remote Raw Result 或 No Result。第一版内置 Resolver 注册表为空，
不擅自扩展任何第三方 favicon 服务；private / local 主机一律 skip，不猜测服务名。
"""

import ipaddress
from typing import Protocol, runtime_checkable
from urllib.parse import urlparse

from .providers import RawResult
from .search.context import CanonicalSearchContext

_CLOUD_METADATA_IPS = (
    ipaddress.IPv4Address("169.254.169.254"),
    ipaddress.IPv4Address("169.254.170.2"),
    ipaddress.IPv4Address("100.100.100.200"),
)


@runtime_checkable
class Resolver(Protocol):
    """Resolver 最小接口（N-001）。"""

    resolver_type: str

    def resolve(self, context: CanonicalSearchContext) -> list[RawResult]:
        ...


_registry: dict[str, Resolver] = {}


def register_resolver(resolver: Resolver) -> None:
    _registry[resolver.resolver_type] = resolver


def get_resolver(resolver_type: str) -> Resolver | None:
    return _registry.get(resolver_type)


def resolver_types() -> set[str]:
    return set(_registry)


def applicable_input(context: CanonicalSearchContext) -> str | None:
    """"N-001：Resolver 只接受 URL / Domain；无输入返回 None，不调用。"""
    if context.url:
        return context.url
    return context.domain or context.full_host or None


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


def resolve_icon(context: CanonicalSearchContext) -> list[RawResult]:
    """对所有适用 Resolver 解析；private/local skip；异常按 No Result 处理。"""
    target = applicable_input(context)
    if not target:
        return []
    host = _host_of(target)
    if _is_private_or_local(host):
        return []
    results = []
    for resolver in list(_registry.values()):
        try:
            results.extend(resolver.resolve(context) or [])
        except Exception:
            continue
    return results
