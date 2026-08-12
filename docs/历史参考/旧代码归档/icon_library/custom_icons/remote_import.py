import ipaddress
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen

import tldextract

MAX_ICON_SIZE = 5 * 1024 * 1024
DOMAIN_EXTRACTOR = tldextract.TLDExtract(suffix_list_urls=())


class RemoteIconTooLarge(Exception):
    pass


def validate_remote_url(url):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("仅支持有效的 HTTP 或 HTTPS 地址")
    return parsed


def suggested_icon_filename(url, source):
    parsed = validate_remote_url(url)
    if source not in ("filename", "site"):
        raise ValueError("名称来源无效")

    path_filename = Path(unquote(parsed.path)).name
    if source == "filename":
        return path_filename

    hostname = parsed.hostname or ""
    try:
        ipaddress.ip_address(hostname)
        site_name = hostname.replace(".", "-")
    except ValueError:
        site_name = DOMAIN_EXTRACTOR(hostname).domain
    if not site_name:
        raise ValueError("无法从链接中识别网站名称")

    extension = Path(path_filename).suffix.lower()
    return f"{site_name}{extension}"


def download_remote_icon(url, destination, opener=None):
    validate_remote_url(url)
    request_object = Request(url, headers={"User-Agent": "HD-Icons-Local-Docker/1.0"})
    open_url = urlopen if opener is None else opener
    total = 0
    with open_url(request_object, timeout=15) as response:
        while True:
            chunk = response.read(64 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_ICON_SIZE:
                raise RemoteIconTooLarge()
            destination.write(chunk)
    return total
