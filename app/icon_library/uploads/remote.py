"""链接上传（URL 导入）与名称建议（G-002）。

`user URL → Remote Fetch(EXPLICIT_USER_URL) → validate → final filename →
Local Publish`；`source_url` 记录最终实际取得内容的 URL（含 redirect 后）。
"""

import ipaddress
from pathlib import Path
from urllib.parse import unquote

from .. import errors, filenames
from ..config import AppPaths
from ..ids import UPLOAD_SOURCE_ID, generate_icon_id
from ..names import is_allowed_format, normalize_filename
from ..publish import publish_create, publish_overwrite
from ..remote_fetch import DOMAIN_EXTRACTOR, FetchContext, _parse_url, fetch_remote_asset
from ..validation import ContentValidationError, validate_content
from .common import unlink_quiet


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
    paths: AppPaths, url: str, filename: str = "", force_overwrite=False
) -> dict:
    """下载链接图标并经 Local Publish 登记，一次一个 URL。

    返回 {icon_id, display_name, overwritten}；`source_url` 记录最终 URL。
    """
    url = (url or "").strip()
    if not url:
        raise errors.ApiError(400, "invalid_url", "请输入链接地址")
    _parse_url(url)

    name = normalize_filename(filename or "") or suggested_icon_filename(url, "filename")
    if not is_allowed_format(name):
        raise errors.ApiError(400, "invalid_format", f"不支持的文件格式：{name}")
    existing_icon_id = filenames.find_icon_id_by_filename(paths, name)
    if existing_icon_id is not None and not force_overwrite:
        raise errors.ApiError(
            409, "conflict_name_exists", "存在同名图标", {"names": [name]}
        )

    asset = fetch_remote_asset(url, context=FetchContext.EXPLICIT_USER_URL)
    temporary_path = Path(asset.temp_path)
    try:
        try:
            validation = validate_content(temporary_path, name)
        except ContentValidationError as error:
            raise errors.ApiError(400, "invalid_content", str(error))
        content_hash = validation.content_hash
        try:
            if existing_icon_id is not None:
                icon_id = publish_overwrite(
                    paths,
                    icon_id=existing_icon_id,
                    source_id=UPLOAD_SOURCE_ID,
                    content_hash=content_hash,
                    source_url=asset.final_url,
                    staged_source=temporary_path,
                )
                overwritten = True
            else:
                icon_id = generate_icon_id(_all_icon_ids(paths))
                icon_id = publish_create(
                    paths,
                    icon_id=icon_id,
                    source_id=UPLOAD_SOURCE_ID,
                    filename=name,
                    content_hash=content_hash,
                    source_url=asset.final_url,
                    staged_source=temporary_path,
                )
                overwritten = False
        except ValueError as error:
            raise errors.ApiError(409, "conflict_name_exists", str(error))
        _refresh_thumbnail(paths, icon_id, name)
        return {"icon_id": icon_id, "display_name": name, "overwritten": overwritten}
    finally:
        unlink_quiet(str(temporary_path))


def _all_icon_ids(paths: AppPaths) -> set[str]:
    from .. import db

    conn = db.connect(paths)
    try:
        return {row["icon_id"] for row in conn.execute("SELECT icon_id FROM icon")}
    finally:
        conn.close()


def _refresh_thumbnail(paths: AppPaths, icon_id: str, name: str) -> None:
    from .. import thumbnails
    from ..icons.storage import formal_path

    source = formal_path(paths, {"icon_id": icon_id, "filename": name})
    if source.is_file() and not thumbnails.generate_thumbnail(
        paths, icon_id, str(source)
    ):
        thumbnails.request_rebuild(paths, icon_id, str(source))
