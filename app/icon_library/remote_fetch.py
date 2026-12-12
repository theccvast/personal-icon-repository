"""通用 Remote Fetch 执行器（PRD 8.2.1.1、Remote Fetch 安全、D-001~D-007）。

与 Upload / Local Icon Object / Upload 目录解耦，只负责安全地把 URL 下载到临时文件；
内容真实性校验与 content_hash 由统一 Validator（validation.py）处理。
"""

import enum
import http.client
import ipaddress
import os
import socket
import ssl
import tempfile
import tldextract
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

from . import errors

DOWNLOAD_TIMEOUT_SECONDS = 15
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_REDIRECTS = 5
DOMAIN_EXTRACTOR = tldextract.TLDExtract(suffix_list_urls=())

class FetchContext(enum.Enum):
    """Remote Fetch 的来源类型；底层安全策略据此决定普通 LAN 放行（D-002）。"""

    EXPLICIT_USER_URL = "explicit_user_url"
    CONFIGURED_SOURCE = "configured_source"
    BROWSER_AUTO_HINT = "browser_auto_hint"
    API_PROVIDER_ASSET = "api_provider_asset"
    URL_RESOLVER_RESULT = "url_resolver_result"


_ORDINARY_LAN_NETWORKS = (
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
)

_CLOUD_METADATA_IPS = (
    ipaddress.IPv4Address("169.254.169.254"),
    ipaddress.IPv4Address("169.254.170.2"),
    ipaddress.IPv4Address("100.100.100.200"),
)


@dataclass(frozen=True)
class TemporaryRemoteAsset:
    """Remote Fetch 的下载结果：临时文件路径与来源信息（D-001）。"""

    temp_path: Path
    final_url: str
    response_headers: dict[str, str]
    byte_size: int


def fetch_remote_asset(
    url: str,
    *,
    temp_root: Path | None = None,
    context: FetchContext = FetchContext.EXPLICIT_USER_URL,
    page_url: str | None = None,
    cancel_event=None,
    max_bytes: int | None = None,
    timeout: float | None = None,
    max_redirects: int | None = None,
) -> TemporaryRemoteAsset:
    """流式下载 URL 到临时文件并返回资产信息；任何失败均清理临时文件（D-007）。"""
    url = (url or "").strip()
    if not url:
        raise errors.ApiError(400, "invalid_url", "请输入链接地址")
    _parse_url(url)

    max_bytes = max_bytes if max_bytes is not None else MAX_FILE_BYTES
    timeout = timeout if timeout is not None else DOWNLOAD_TIMEOUT_SECONDS
    max_redirects = max_redirects if max_redirects is not None else MAX_REDIRECTS

    temp_root = temp_root or Path(tempfile.gettempdir())
    temp_root.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".remote-", suffix=".tmp", dir=temp_root)
    temp_path = Path(temporary)
    try:
        with os.fdopen(fd, "wb") as raw:
            final_url, headers, byte_size = _stream_to_file(
                url,
                raw,
                context=context,
                page_url=page_url,
                cancel_event=cancel_event,
                max_bytes=max_bytes,
                timeout=timeout,
                max_redirects=max_redirects,
            )
            raw.flush()
            os.fsync(raw.fileno())
        return TemporaryRemoteAsset(temp_path, final_url, headers, byte_size)
    except BaseException:
        _unlink_quiet(temp_path)
        raise


def _stream_to_file(
    url: str,
    target,
    *,
    context: FetchContext,
    page_url: str | None,
    cancel_event,
    max_bytes: int,
    timeout: float,
    max_redirects: int,
) -> tuple[str, dict[str, str], int]:
    """连接已校验 IP（携带 Host 头）流式下载，处理重定向；每跳重新校验（D-006）。"""
    current = url
    redirects_left = max_redirects
    total = 0
    while True:
        _raise_if_cancelled(cancel_event)
        parsed = _parse_url(current)
        ip = _resolve_validated_ip(
            parsed.hostname or "", context=context, page_url=page_url
        )
        conn = _open_pinned_connection(parsed, ip, timeout)
        try:
            request_path = parsed.path or "/"
            if parsed.query:
                request_path += "?" + parsed.query
            conn.putrequest("GET", request_path, skip_host=True)
            conn.putheader("Host", _host_header(parsed))
            conn.putheader("User-Agent", "Personal-Icon-Repository")
            conn.putheader("Accept", "*/*")
            conn.endheaders()
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                location = response.getheader("Location")
                response.close()
                if not location or redirects_left <= 0:
                    raise errors.ApiError(
                        400, "download_failed", "链接重定向次数过多或目标无效"
                    )
                current = urljoin(current, location)
                redirects_left -= 1
                continue
            if response.status != 200:
                raise errors.ApiError(
                    400, "download_failed", f"链接返回状态 {response.status}"
                )
            content_length = response.getheader("Content-Length")
            if (
                content_length
                and content_length.isdigit()
                and int(content_length) > max_bytes
            ):
                raise errors.ApiError(413, "file_too_large", "链接文件超过 10 MB")
            headers = {key.lower(): value for key, value in response.getheaders()}
            while True:
                _raise_if_cancelled(cancel_event)
                chunk = response.read(64 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise errors.ApiError(413, "file_too_large", "链接文件超过 10 MB")
                target.write(chunk)
            return current, headers, total
        finally:
            conn.close()


def _parse_url(url: str):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise errors.ApiError(400, "invalid_url", "仅支持有效的 HTTP 或 HTTPS 地址")
    return parsed


def _resolve_validated_ip(
    hostname: str, *, context: FetchContext, page_url: str | None
) -> str:
    """解析并校验目标主机，返回用于连接的已校验 IP（优先 IPv4）。"""
    addresses = _validate_remote_host(hostname, context=context, page_url=page_url)
    if not addresses:
        raise errors.ApiError(400, "invalid_url", "无法解析链接地址")
    return next((address for address in addresses if ":" not in address), None) or min(
        addresses
    )


def _validate_remote_host(
    hostname: str, *, context: FetchContext, page_url: str | None
) -> set[str]:
    """DNS 解析并校验，返回已验证地址集合；危险地址与普通 LAN 分开判断（D-003/D-005）。"""
    addresses = _resolve_host(hostname)
    for address in addresses:
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            raise errors.ApiError(400, "invalid_url", "链接地址无效")
        if _is_dangerous_ip(ip):
            raise errors.ApiError(400, "blocked_url", "不允许访问危险地址")
        if _is_ordinary_lan(ip) and not _context_allows_ordinary_lan(
            context, target_hostname=hostname, page_url=page_url
        ):
            raise errors.ApiError(400, "blocked_url", "不允许访问内网或保留地址")
    return addresses


def _resolve_host(hostname: str) -> set[str]:
    try:
        infos = socket.getaddrinfo(hostname, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise errors.ApiError(400, "invalid_url", "无法解析链接地址")
    return {info[4][0].split("%")[0] for info in infos}


def _is_dangerous_ip(ip) -> bool:
    """Loopback / link-local / multicast / unspecified / reserved / 云 metadata（D-005）。"""
    if (
        ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_unspecified
        or ip.is_reserved
    ):
        return True
    return ip in _CLOUD_METADATA_IPS


def _is_ordinary_lan(ip) -> bool:
    """普通私有 LAN：10/8、172.16/12、192.168/16（D-003）。"""
    return any(ip in network for network in _ORDINARY_LAN_NETWORKS)


def _context_allows_ordinary_lan(
    context: FetchContext, *, target_hostname: str, page_url: str | None
) -> bool:
    """按来源类型决定普通 LAN 是否放行（D-002/D-003/D-004）。"""
    if context in (FetchContext.EXPLICIT_USER_URL, FetchContext.CONFIGURED_SOURCE):
        return True
    if context == FetchContext.BROWSER_AUTO_HINT:
        if not page_url:
            return False
        try:
            page = urlparse(page_url)
            _ = page.port
        except ValueError:
            return False
        if (
            page.scheme.lower() not in ("http", "https")
            or not page.netloc
            or not page.hostname
            or page.username is not None
            or page.password is not None
        ):
            return False
        page_host = page.hostname
        if not _host_is_ordinary_lan(page_host):
            return False
        return _is_reasonably_related(page_url, target_hostname)
    return False


def _host_is_ordinary_lan(hostname: str) -> bool:
    if not hostname:
        return False
    try:
        addresses = _resolve_host(hostname)
    except errors.ApiError:
        return False
    if not addresses:
        return False
    # 页面主机的所有解析地址都必须属于普通 LAN；混合公网 / 内网 DNS 结果不放行。
    for address in addresses:
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return False
        if _is_dangerous_ip(ip) or not _is_ordinary_lan(ip):
            return False
    return True


def _is_reasonably_related(page_url: str, target_hostname: str) -> bool:
    """保守的“合理关联”：同主机，或非 IP 且同可注册主域（D-004）。"""
    page_host = (urlparse(page_url).hostname or "").lower()
    target_host = target_hostname.lower()
    if not page_host:
        return False
    if page_host == target_host:
        return True
    page_domain = _registrable_domain(page_host)
    target_domain = _registrable_domain(target_host)
    return bool(page_domain and page_domain == target_domain)


def _registrable_domain(hostname: str) -> str:
    try:
        ipaddress.ip_address(hostname)
        return hostname.lower()
    except ValueError:
        return (DOMAIN_EXTRACTOR(hostname).domain or "").lower()


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """连接已校验 IP，同时用原主机名做 SNI 与证书校验（防 DNS rebinding）。"""

    def __init__(self, host, port, timeout, context, server_hostname):
        super().__init__(host, port, timeout=timeout, context=context)
        self._server_hostname = server_hostname

    def connect(self):
        sock = socket.create_connection(
            (self.host, self.port), self.timeout, self.source_address
        )
        self.sock = self._context.wrap_socket(
            sock, server_hostname=self._server_hostname
        )


def _host_header(parsed) -> str:
    host = parsed.hostname or ""
    port = parsed.port
    default_port = 443 if parsed.scheme == "https" else 80
    if port and port != default_port:
        host = f"{host}:{port}"
    return host


def _open_pinned_connection(parsed, ip: str, timeout: float):
    if parsed.scheme == "https":
        context = ssl.create_default_context()
        return _PinnedHTTPSConnection(
            ip, parsed.port or 443, timeout, context, parsed.hostname
        )
    return http.client.HTTPConnection(ip, parsed.port or 80, timeout=timeout)


def _raise_if_cancelled(cancel_event) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise errors.ApiError(400, "fetch_cancelled", "下载已取消")


def _unlink_quiet(path) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass
