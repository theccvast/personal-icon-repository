"""链接上传（URL 导入）与名称建议（PRD 8.2.1.1）。"""

import hashlib
import http.client
import ipaddress
import logging
import os
import socket
import ssl
import tempfile
import tldextract
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

from .. import errors
from ..config import AppPaths
from ..content import CONTENT_CHECK_BYTES, validate_content
from ..names import derived_format, is_allowed_format
from .common import unlink_quiet
from .upload import MAX_FILE_BYTES, check_upload_name_conflicts, commit_upload_files

DOWNLOAD_TIMEOUT_SECONDS = 15
MAX_REDIRECTS = 5
DOMAIN_EXTRACTOR = tldextract.TLDExtract(suffix_list_urls=())

logger = logging.getLogger(__name__)


def suggested_icon_filename(url: str, source: str) -> str:
    """按来源推导保存名称（PRD 8.2.1.1）。

    filename = URL 路径最后一段；site = 主域名（tldextract 主域，不含顶级域与子域；IP 时点转横线）+ 原扩展名。
    """
    parsed = _parse_remote_url(url)
    if source not in ("filename", "site"):
        raise errors.ApiError(400, "invalid_source", "名称来源无效")

    path_filename = Path(unquote(parsed.path)).name
    if source == "filename":
        if not path_filename:
            raise errors.ApiError(400, "invalid_url", "无法从链接中识别文件名")
        if not Path(path_filename).suffix:
            raise errors.ApiError(
                400, "invalid_url", "无法从链接识别文件格式，请手动填写保存名称"
            )
        return path_filename

    hostname = parsed.hostname or ""
    try:
        ipaddress.ip_address(hostname)
        site_name = hostname.replace(".", "-")
    except ValueError:
        site_name = DOMAIN_EXTRACTOR(hostname).domain
    if not site_name:
        raise errors.ApiError(400, "invalid_url", "无法从链接中识别网站名称")
    extension = Path(path_filename).suffix.lower()
    if not extension:
        raise errors.ApiError(
            400, "invalid_url", "无法从链接识别文件格式，请手动填写保存名称"
        )
    return f"{site_name}{extension}"


def import_remote_icon(
    paths: AppPaths, url: str, filename: str = "", confirm_overwrite=False
) -> dict:
    """下载链接图标并登记为 Upload（校验链与本地一致，一次一个 URL）。

    返回 {icon_id, display_name, overwritten}。
    """
    url = (url or "").strip()
    if not url:
        raise errors.ApiError(400, "invalid_url", "请输入链接地址")
    _parse_remote_url(url)

    name = Path((filename or "")).name
    if not name:
        name = suggested_icon_filename(url, "filename")
    if not is_allowed_format(name):
        raise errors.ApiError(400, "invalid_format", f"不支持的文件格式：{name}")
    check_upload_name_conflicts(paths, [name], confirm_overwrite=confirm_overwrite)

    temporary_path, content_hash = _download_remote(paths, url)
    staged = []
    try:
        with open(temporary_path, "rb") as reader:
            head = reader.read(CONTENT_CHECK_BYTES)
        if not validate_content(derived_format(name), head):
            raise errors.ApiError(
                400, "content_mismatch", f"链接内容与扩展名不符：{name}"
            )
        staged = [(name, temporary_path, content_hash)]
        results = commit_upload_files(paths, staged, confirm_overwrite=confirm_overwrite)
        return results[0]
    finally:
        for _name, temp, _hash in staged:
            unlink_quiet(temp)


def _parse_remote_url(url: str):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise errors.ApiError(400, "invalid_url", "仅支持有效的 HTTP 或 HTTPS 地址")
    _validate_remote_host(parsed.hostname or "")
    return parsed


def _validate_remote_host(hostname: str) -> set[str]:
    """DNS 解析并校验，返回已校验的地址集合（SSRF 防护，PRD 8.2.1.1）。

    返回值供连接侧复用，保证“校验与连接使用同一次解析结果”，
    避免校验后二次解析被 DNS rebinding 绕过（决策记录 S3）。
    """
    try:
        infos = socket.getaddrinfo(hostname, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise errors.ApiError(400, "invalid_url", "无法解析链接地址")
    addresses = {info[4][0].split("%")[0] for info in infos}
    for address in addresses:
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            raise errors.ApiError(400, "invalid_url", "链接地址无效")
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise errors.ApiError(400, "blocked_url", "不允许访问内网或保留地址")
    return addresses


def _resolve_validated_ip(hostname: str) -> str:
    """取已校验地址中的一个（优先 IPv4）用于建立连接。"""
    addresses = _validate_remote_host(hostname)
    if not addresses:
        raise errors.ApiError(400, "invalid_url", "无法解析链接地址")
    return next(
        (address for address in addresses if ":" not in address), None
    ) or min(addresses)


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


def _open_pinned_connection(parsed, ip: str):
    if parsed.scheme == "https":
        context = ssl.create_default_context()
        return _PinnedHTTPSConnection(
            ip, parsed.port or 443, DOWNLOAD_TIMEOUT_SECONDS, context, parsed.hostname
        )
    return http.client.HTTPConnection(
        ip, parsed.port or 80, timeout=DOWNLOAD_TIMEOUT_SECONDS
    )


def _fetch_stream(url: str, target, digest, max_bytes: int) -> None:
    """连接已校验 IP（携带 Host 头）流式下载，处理重定向；超限抛 413。"""
    current = url
    redirects_left = MAX_REDIRECTS
    total = 0
    while True:
        parsed = _parse_remote_url(current)
        ip = _resolve_validated_ip(parsed.hostname or "")
        conn = _open_pinned_connection(parsed, ip)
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
            while True:
                chunk = response.read(64 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise errors.ApiError(413, "file_too_large", "链接文件超过 10 MB")
                digest.update(chunk)
                target.write(chunk)
            return
        finally:
            conn.close()


def _download_remote(paths: AppPaths, url: str) -> tuple[str, str]:
    """流式下载到临时文件，返回 (临时路径, content_hash)；超时/超限/失败均拒绝。"""
    paths.upload_dir.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".remote-", suffix=".tmp", dir=paths.upload_dir)
    temporary_path = Path(temporary)
    digest = hashlib.sha256()
    try:
        with os.fdopen(fd, "wb") as target:
            _fetch_stream(url, target, digest, MAX_FILE_BYTES)
            target.flush()
            os.fsync(target.fileno())
        return str(temporary_path), digest.hexdigest()
    except errors.ApiError:
        unlink_quiet(temporary_path)
        raise
    except Exception:
        unlink_quiet(temporary_path)
        raise errors.ApiError(400, "download_failed", "链接下载失败，请检查地址后重试")
