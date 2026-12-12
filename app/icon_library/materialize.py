"""Candidate Materialization（Phase P、P-001~P-005）。

Remote Candidate：fetch → validate → Temporary Original → 临时 thumbnail →
metadata；Local Candidate：复用正式文件与 Thumbnail。物化失败静默淘汰（不进
Pending/Notification）；保存复用 Temporary Original，不再触发第二次 Remote GET。
"""

import logging
import os
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

from . import candidates, db, errors, source
from .config import AppPaths
from .filenames import find_icon_id_by_filename
from .ids import UPLOAD_SOURCE_ID, generate_icon_id
from .icons.storage import formal_path
from .names import derived_format, normalize_filename
from .publish import publish_create, publish_overwrite
from .remote_fetch import FetchContext, fetch_remote_asset
from .thumbnails import generate_thumbnail, request_rebuild, thumbnail_path
from .validation import ContentValidationError, validate_by_content, validate_content

DEFAULT_TARGET = 10

logger = logging.getLogger(__name__)


class MaterializationError(RuntimeError):
    """候选物化失败：静默淘汰，不进 Pending / Notification（P-003）。"""

    def __init__(self, message, *, code="materialization_failed"):
        super().__init__(message)
        self.code = code


class SaveError(RuntimeError):
    def __init__(self, message, *, code="save_failed"):
        super().__init__(message)
        self.code = code


def _download_url(fetch_locator: dict) -> str | None:
    if fetch_locator.get("url"):
        return fetch_locator["url"]
    owner = fetch_locator.get("owner")
    repo = fetch_locator.get("repo")
    ref = fetch_locator.get("ref")
    path = fetch_locator.get("path")
    if owner and repo and ref and path:
        return (
            "https://raw.githubusercontent.com/"
            f"{quote(owner)}/{quote(repo)}/{quote(ref, safe='')}/{quote(path, safe='/')}"
        )
    return None


def _fetch_context(candidate) -> FetchContext:
    """按候选来源选择 Remote Fetch 上下文（D-002）。

    URL Resolver 结果用 URL_RESOLVER_RESULT；用户配置的 Git Source 用
    CONFIGURED_SOURCE（允许普通 LAN）；API Provider 资产用 API_PROVIDER_ASSET。
    """
    if candidate.fetch_context == FetchContext.BROWSER_AUTO_HINT.value:
        return FetchContext.BROWSER_AUTO_HINT
    if candidate.provider_type == "url_icon_resolver":
        return FetchContext.URL_RESOLVER_RESULT
    if candidate.provider_type == "github":
        return FetchContext.CONFIGURED_SOURCE
    return FetchContext.API_PROVIDER_ASSET


def _temp_thumb_target() -> Path:
    fd, name = tempfile.mkstemp(prefix=".cand-", suffix=".webp", dir=tempfile.gettempdir())
    os.close(fd)
    return Path(name)


def _safe_unlink(path) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


def _suggested_filename(candidate, asset: candidates.MaterializedAsset) -> str | None:
    """统一生成 Remote Candidate 的建议文件名；Local 始终保留正式文件名。"""
    if candidate.origin == "local":
        return candidate.display_name

    # 已有合法扩展名时保留它，同时规范为单层文件名。
    filename = normalize_filename(candidate.display_name or "")
    if filename:
        return filename

    # 无扩展名 slug（或不支持的扩展名）只能使用已验证内容的真实格式。
    if not asset.format:
        return None
    basename = (candidate.display_name or "").replace("\\", "/").rsplit("/", 1)[-1]
    stem = Path(basename).stem or "icon"
    return normalize_filename(f"{stem}.{asset.format}")


def _projection(paths, candidate, asset: candidates.MaterializedAsset, group_id: str) -> dict:
    if not candidate.source_id:
        raise MaterializationError(
            "候选缺少来源身份", code="source_identity_missing"
        )
    try:
        # Local / Remote 均实时读取 Source Registry；不保存 name 快照，也不依赖 Provider 配置。
        source_name = source.get_source_name(paths, candidate.source_id)
    except errors.ApiError as error:
        raise MaterializationError(
            "候选来源身份不存在", code="source_identity_missing"
        ) from error

    projection = {
        "candidate_id": candidate.candidate_id,
        "display_name": _suggested_filename(candidate, asset),
        "thumbnail": (
            f"/api/icons/{candidate.icon_id}/thumbnail"
            if candidate.origin == "local" and candidate.icon_id
            else f"/api/candidates/{group_id}/{candidate.candidate_id}/thumbnail"
        ),
        "source_name": source_name,
        "format": asset.format,
        "width": asset.width,
        "height": asset.height,
        "file_size": asset.file_size,
        "origin": candidate.origin,
    }
    return projection


def _materialize_local(paths, candidate, group_id, store):
    thumb = thumbnail_path(paths, candidate.icon_id)
    formal = formal_path(paths, {"icon_id": candidate.icon_id, "filename": candidate.display_name})
    asset = candidates.MaterializedAsset(
        temp_original=None,
        thumbnail=str(thumb),
        format=derived_format(candidate.display_name),
        file_size=formal.stat().st_size if formal.is_file() else None,
    )
    store.set_materialized(group_id, candidate.candidate_id, asset)
    return _projection(paths, candidate, asset, group_id)


def _ensure_remote_source_configured(paths, candidate) -> None:
    """远端 Candidate 必须携带真实 Source Identity；Browser Hint 使用固定 Upload Identity。"""
    if not candidate.source_id:
        raise MaterializationError("远端候选缺少来源身份", code="source_identity_missing")
    if candidate.fetch_context == FetchContext.BROWSER_AUTO_HINT.value:
        if candidate.source_id != UPLOAD_SOURCE_ID:
            raise MaterializationError(
                "Browser Hint 必须归属 Upload 来源", code="invalid_source_identity"
            )
        try:
            item = source.get_source(paths, candidate.source_id)
        except errors.ApiError as error:
            raise MaterializationError(
                "Upload 来源身份不存在", code="source_identity_missing"
            ) from error
        if item["source_type"] != "upload":
            raise MaterializationError(
                "Browser Hint 来源身份无效", code="invalid_source_identity"
            )
        return
    try:
        configured = source.get_configured_source(paths, candidate.source_id)
    except errors.ApiError as error:
        raise MaterializationError(str(error), code=error.code) from error
    if candidate.provider_type and configured["provider_type"] != candidate.provider_type:
        raise MaterializationError("候选来源身份与 Provider 不匹配", code="source_identity_mismatch")


def resolve_candidate_source_id(paths, candidate) -> str:
    """保存时只使用 Candidate 自身的 Source Identity，不从 URL / Locator 推断。"""
    if not candidate.source_id:
        raise SaveError("远端候选缺少来源身份", code="source_identity_missing")
    if candidate.fetch_context == FetchContext.BROWSER_AUTO_HINT.value:
        if candidate.source_id != UPLOAD_SOURCE_ID:
            raise SaveError("Browser Hint 必须归属 Upload 来源", code="invalid_source_identity")
        try:
            item = source.get_source(paths, candidate.source_id)
        except errors.ApiError as error:
            raise SaveError("Upload 来源身份不存在", code="source_not_found") from error
        if item["source_type"] != "upload":
            raise SaveError("Browser Hint 来源身份无效", code="invalid_source_identity")
        return candidate.source_id
    try:
        item = source.get_source(paths, candidate.source_id)
    except errors.ApiError as error:
        raise SaveError("候选来源身份不存在", code="source_not_found") from error
    if item["source_type"] == "upload":
        raise SaveError("远端候选不能归入 Upload 来源", code="invalid_source_identity")
    if candidate.provider_type and item["provider_type"] != candidate.provider_type:
        raise SaveError("候选来源身份与 Provider 不匹配", code="source_identity_mismatch")
    return candidate.source_id


def _materialize_remote(paths, candidate, group_id, store):
    url = _download_url(candidate.fetch_locator)
    if not url:
        raise MaterializationError("no_fetch_locator")
    fetch_context = _fetch_context(candidate)
    remote = fetch_remote_asset(
        url,
        context=fetch_context,
        page_url=(
            candidate.page_url
            if fetch_context == FetchContext.BROWSER_AUTO_HINT
            else None
        ),
    )
    temp_orig = remote.temp_path
    thumb_target = _temp_thumb_target()
    try:
        validation = validate_by_content(temp_orig)
        if not generate_thumbnail(paths, candidate.candidate_id, temp_orig, target=thumb_target):
            raise MaterializationError("thumbnail_failed")
        file_size = os.path.getsize(temp_orig)
    except Exception:
        _safe_unlink(temp_orig)
        _safe_unlink(thumb_target)
        raise
    asset = candidates.MaterializedAsset(
        temp_original=temp_orig,
        thumbnail=str(thumb_target),
        content_hash=validation.content_hash,
        format=validation.actual_format,
        width=validation.width,
        height=validation.height,
        file_size=file_size,
        final_url=remote.final_url,
    )
    store.add_temp_path(group_id, temp_orig)
    store.add_temp_path(group_id, str(thumb_target))
    store.set_materialized(group_id, candidate.candidate_id, asset)
    return _projection(paths, candidate, asset, group_id)


def materialize_candidate(paths, candidate, group_id, store=None) -> dict:
    """P-001：物化单个 Candidate；失败抛 MaterializationError。"""
    store = store or candidates.get_store()
    if candidate.origin == "local":
        return _materialize_local(paths, candidate, group_id, store)
    _ensure_remote_source_configured(paths, candidate)
    return _materialize_remote(paths, candidate, group_id, store)


def materialize_range(paths, group_id, candidate_list, store=None, target: int = DEFAULT_TARGET) -> list[dict]:
    """P-004：物化当前展示范围；已物化复用；失败跳过补位直到达标或耗尽。"""
    store = store or candidates.get_store()
    results = []
    for candidate in candidate_list:
        if len(results) >= target:
            break
        asset = store.get_materialized(group_id, candidate.candidate_id)
        if asset is not None:
            try:
                if candidate.origin != "local":
                    _ensure_remote_source_configured(paths, candidate)
                results.append(_projection(paths, candidate, asset, group_id))
            except Exception:
                logger.warning("候选来源配置已不可用 candidate=%s", candidate.candidate_id)
            continue
        try:
            results.append(materialize_candidate(paths, candidate, group_id, store))
        except Exception:
            logger.warning("候选物化失败 candidate=%s", candidate.candidate_id, exc_info=True)
            continue
    return results


def materialize_range_until(
    paths,
    group_id,
    candidate_list,
    store=None,
    target: int = DEFAULT_TARGET,
    start: int = 0,
) -> tuple[list[dict], int]:
    """Q-003：从 `start` 开始物化，返回 `(projections, next_position)`；
    已物化复用，失败跳过补位直到达标或列表耗尽。"""
    store = store or candidates.get_store()
    results = []
    index = start
    while index < len(candidate_list) and len(results) < target:
        candidate = candidate_list[index]
        asset = store.get_materialized(group_id, candidate.candidate_id)
        if asset is not None:
            try:
                if candidate.origin != "local":
                    _ensure_remote_source_configured(paths, candidate)
                results.append(_projection(paths, candidate, asset, group_id))
            except Exception:
                logger.warning("候选来源配置已不可用 candidate=%s", candidate.candidate_id)
        else:
            try:
                results.append(materialize_candidate(paths, candidate, group_id, store))
            except Exception:
                logger.warning("候选物化失败 candidate=%s", candidate.candidate_id, exc_info=True)
        index += 1
    return results, index


def _all_icon_ids(paths):
    conn = db.connect(paths)
    try:
        return {row["icon_id"] for row in conn.execute("SELECT icon_id FROM icon")}
    finally:
        conn.close()


def _refresh_thumbnail(paths, icon_id, filename) -> None:
    source = formal_path(paths, {"icon_id": icon_id, "filename": filename})
    if source.is_file() and not generate_thumbnail(paths, icon_id, source):
        request_rebuild(paths, icon_id, source)


def save_candidate(
    paths,
    group_id,
    candidate_id,
    *,
    filename=None,
    force_overwrite=False,
    store=None,
) -> dict:
    """P-005：用 Temporary Original 保存，不触发第二次 Remote GET。"""
    store = store or candidates.get_store()
    group = store.get_group(group_id)
    if group is None:
        raise SaveError("group_not_found", code="group_not_found")
    now_ms = int(time.time() * 1000)
    if now_ms - group.created_at >= group.ttl * 1000:
        raise SaveError("候选组已过期，请重新搜索", code="group_expired")
    candidate = next((item for item in group.candidates if item.candidate_id == candidate_id), None)
    if candidate is None:
        raise SaveError("candidate_not_found", code="candidate_not_found")
    if candidate.origin == "local":
        if not candidate.source_id:
            raise SaveError("本地候选缺少来源身份", code="source_identity_missing")
        store.close_group(group_id)
        return {"icon_id": candidate.icon_id, "overwritten": False, "origin": "local"}
    asset = store.get_materialized(group_id, candidate_id)
    if asset is None or not asset.temp_original:
        raise SaveError("candidate_not_materialized", code="candidate_not_materialized")
    source_id = resolve_candidate_source_id(paths, candidate)
    override = normalize_filename(filename or "")
    name = override or _suggested_filename(candidate, asset)
    if not name:
        raise SaveError("invalid_filename", code="invalid_filename")
    try:
        validation = validate_content(asset.temp_original, name)
    except ContentValidationError as error:
        raise SaveError(str(error), code="invalid_content") from error
    existing = find_icon_id_by_filename(paths, name)
    if existing is not None and not force_overwrite:
        raise SaveError("存在同名图标，如需覆盖请携带 force_overwrite", code="conflict_name_exists")
    if existing is not None:
        icon_id = publish_overwrite(
            paths,
            icon_id=existing,
            source_id=source_id,
            content_hash=validation.content_hash,
            source_url=asset.final_url,
            staged_source=Path(asset.temp_original),
        )
        overwritten = True
    else:
        icon_id = generate_icon_id(_all_icon_ids(paths))
        icon_id = publish_create(
            paths,
            icon_id=icon_id,
            source_id=source_id,
            filename=name,
            content_hash=validation.content_hash,
            source_url=asset.final_url,
            staged_source=Path(asset.temp_original),
        )
        overwritten = False
    _refresh_thumbnail(paths, icon_id, name)
    store.close_group(group_id)
    return {"icon_id": icon_id, "overwritten": overwritten, "origin": "remote"}
