"""链接上传（URL 导入）与名称建议（PRD 8.2.1.1）。"""

import ipaddress
from pathlib import Path
from urllib.parse import unquote

from .. import errors
from ..config import AppPaths
from ..names import is_allowed_format
from ..remote_fetch import DOMAIN_EXTRACTOR, FetchContext, _parse_url, fetch_remote_asset
from ..validation import ContentValidationError, validate_content
from .common import unlink_quiet
from .upload import check_upload_name_conflicts, commit_upload_files

def suggested_icon_filename(url: str, source: str) -> str:
    """按来源推导保存名称（PRD 8.2.1.1）。

    filename = URL 路径最后一段；site = 主域名（tldextract 主域，不含顶级域与子域；IP 时点转横线）+ 原扩展名。
    """
    parsed = _parse_url(url)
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
    _parse_url(url)

    name = Path((filename or "")).name
    if not name:
        name = suggested_icon_filename(url, "filename")
    if not is_allowed_format(name):
        raise errors.ApiError(400, "invalid_format", f"不支持的文件格式：{name}")
    check_upload_name_conflicts(paths, [name], confirm_overwrite=confirm_overwrite)

    asset = fetch_remote_asset(url, context=FetchContext.EXPLICIT_USER_URL)
    temporary_path = Path(asset.temp_path)
    staged = []
    try:
        try:
            validation = validate_content(temporary_path, name)
        except ContentValidationError as error:
            raise errors.ApiError(400, "invalid_content", str(error))
        staged = [(name, str(temporary_path), validation.content_hash)]
        results = commit_upload_files(paths, staged, confirm_overwrite=confirm_overwrite)
        return results[0]
    finally:
        unlink_quiet(str(temporary_path))
