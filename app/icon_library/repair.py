"""人工 Repair 动作业务层（H-005~H-009、H-010~H-011）。

`/api/pending/{id}/resolve` 按 action 分发到本模块。成功关闭 Pending 并恢复
事实状态；执行异常累加 `attempt_count / last_error / last_attempt_at`；
前置条件不满足（找不到对象 / 文件不存在 / 同名冲突无授权）直接抛 `ApiError`，
不累积失败计数。仅依赖新模型 `publish/trash/thumbnails/validation`，不碰旧模型残留列。

`H-008` 依赖 `O-005` / `P-002` 的 Candidate Temporary Original，暂缓；本模块不实现。
"""

import logging
import time
from pathlib import Path

from . import db, errors, pending
from .config import AppPaths
from .filenames import find_icon_id_by_filename
from .icons.storage import formal_path
from .ids import UPLOAD_SOURCE_ID, generate_icon_id
from .names import is_allowed_format, normalize_filename
from .publish import publish_create, publish_overwrite
from .remote_fetch import FetchContext, fetch_remote_asset
from .thumbnails import generate_thumbnail, request_rebuild
from .transactions import transaction
from .trash import trash_icon
from .uploads.common import unlink_quiet
from .validation import ContentValidationError, validate_content

logger = logging.getLogger(__name__)


def _read_icon(paths: AppPaths, icon_id: str):
    conn = db.connect(paths)
    try:
        row = conn.execute("SELECT * FROM icon WHERE icon_id = ?", (icon_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise errors.ApiError(404, "icon_not_found", "图标不存在")
    return row


def _all_icon_ids(paths: AppPaths) -> set[str]:
    conn = db.connect(paths)
    try:
        return {row["icon_id"] for row in conn.execute("SELECT icon_id FROM icon")}
    finally:
        conn.close()


def _clear_pending_by_kind(paths: AppPaths, kind: str, issue_key: str) -> None:
    with transaction(paths) as conn:
        pending.clear(conn, kind=kind, issue_key=issue_key)


def _record_failure(paths: AppPaths, kind: str, issue_key: str, error: str | None) -> None:
    try:
        with transaction(paths) as conn:
            pending.record_failure(
                conn, kind=kind, issue_key=issue_key, last_error=error
            )
    except Exception:
        logger.exception("记录修复失败 Pending 失败 kind=%s key=%s", kind, issue_key)


def _clear_icon_missing(paths: AppPaths, icon_id: str) -> None:
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE icon SET file_status = 'available' WHERE icon_id = ?",
            (icon_id,),
        )
        pending.clear(conn, kind=pending.KIND_ICON_MISSING, issue_key=icon_id)


def _refresh_thumbnail(paths: AppPaths, icon_id: str, filename: str) -> None:
    source = formal_path(paths, {"icon_id": icon_id, "filename": filename})
    if source.is_file() and not generate_thumbnail(paths, icon_id, source):
        request_rebuild(paths, icon_id, source)


def regenerate_thumbnail(paths: AppPaths, icon_id: str) -> None:
    """H-005：缩略图重建，成功清 Pending，失败累加计数。"""
    row = _read_icon(paths, icon_id)
    source = formal_path(paths, {"icon_id": icon_id, "filename": row["filename"]})
    if not source.is_file():
        raise errors.ApiError(409, "source_missing", "原图缺失，无法重建缩略图")
    sink = []
    try:
        ok = generate_thumbnail(paths, icon_id, source, error_sink=sink)
    except Exception as error:
        ok = False
        sink.append(str(error))
    if ok:
        _clear_pending_by_kind(paths, pending.KIND_THUMBNAIL_FAILED, icon_id)
        return
    _record_failure(
        paths, pending.KIND_THUMBNAIL_FAILED, icon_id,
        sink[-1] if sink else "缩略图重建失败",
    )
    raise errors.ApiError(500, "thumbnail_regenerate_failed", "缩略图重建失败")


def restore_from_source(paths: AppPaths, icon_id: str, source_url: str | None) -> None:
    """H-006：从原来源恢复，仅 source_url 非空、用户明确选择时执行。"""
    row = _read_icon(paths, icon_id)
    if not source_url:
        raise errors.ApiError(400, "missing_source_url", "无可用来源，无法恢复")
    try:
        asset = fetch_remote_asset(source_url, context=FetchContext.EXPLICIT_USER_URL)
    except errors.ApiError:
        raise
    except Exception as error:
        _record_failure(paths, pending.KIND_ICON_MISSING, icon_id, str(error))
        raise errors.ApiError(502, "fetch_failed", "来源下载失败") from error
    temporary_path = asset.temp_path
    try:
        try:
            validation = validate_content(temporary_path, row["filename"])
        except ContentValidationError as error:
            _record_failure(paths, pending.KIND_ICON_MISSING, icon_id, str(error))
            raise errors.ApiError(400, "invalid_content", str(error))
        try:
            publish_overwrite(
                paths,
                icon_id=icon_id,
                source_id=row["source_id"],
                content_hash=validation.content_hash,
                source_url=asset.final_url,
                staged_source=temporary_path,
            )
        except ValueError as error:
            raise errors.ApiError(409, "conflict_name_exists", str(error))
        except Exception as error:
            _record_failure(paths, pending.KIND_ICON_MISSING, icon_id, str(error))
            raise errors.ApiError(500, "restore_failed", "恢复失败") from error
    finally:
        unlink_quiet(str(temporary_path))
    _clear_icon_missing(paths, icon_id)
    _refresh_thumbnail(paths, icon_id, row["filename"])


def upload_replace(
    paths: AppPaths,
    icon_id: str,
    staged_source,
    content_hash: str,
    target_name: str,
) -> None:
    """H-007：上传替换原 Icon，保留 icon_id；可选重命名（须无同名冲突）。"""
    row = _read_icon(paths, icon_id)
    target_name = target_name or row["filename"]
    if not is_allowed_format(target_name):
        raise errors.ApiError(400, "invalid_format", f"不支持的文件格式：{target_name}")
    try:
        publish_overwrite(
            paths,
            icon_id=icon_id,
            source_id=UPLOAD_SOURCE_ID,
            new_filename=target_name,
            content_hash=content_hash,
            source_url=None,
            staged_source=Path(staged_source),
        )
    except errors.ApiError:
        raise
    except ValueError as error:
        raise errors.ApiError(409, "conflict_name_exists", str(error))
    except Exception as error:
        _record_failure(paths, pending.KIND_ICON_MISSING, icon_id, str(error))
        raise errors.ApiError(500, "replace_failed", "替换失败") from error
    _clear_icon_missing(paths, icon_id)
    _refresh_thumbnail(paths, icon_id, target_name)


def repair_from_candidate(
    paths: AppPaths, icon_id: str, candidate_id: str, store=None
) -> None:
    """H-008：用已物化 Search Candidate 修复缺失图标（保留 icon_id）。

    复用 Candidate Temporary Original，不触发第二次 Remote Fetch；
    候选不存在 / 组已过期 / 未物化属于前置条件不满足，不累加失败计数。
    """
    from . import candidates

    store = store or candidates.get_store()
    row = _read_icon(paths, icon_id)
    located = store.locate_candidate(candidate_id)
    if located is None:
        raise errors.ApiError(404, "candidate_not_found", "候选不存在或已过期")
    group_id, candidate, asset = located
    if candidate.origin != "remote":
        raise errors.ApiError(400, "candidate_not_remote", "只能使用远端候选修复图标")
    group = store.get_group(group_id)
    now_ms = int(time.time() * 1000)
    if group is None or now_ms - group.created_at >= group.ttl * 1000:
        raise errors.ApiError(404, "candidate_not_found", "候选组已过期")
    if asset is None or not asset.temp_original or not Path(asset.temp_original).is_file():
        raise errors.ApiError(400, "candidate_not_materialized", "候选尚未物化或临时文件已失效")
    temporary_path = Path(asset.temp_original)
    from .materialize import SaveError, resolve_candidate_source_id

    try:
        candidate_source_id = resolve_candidate_source_id(paths, candidate)
    except SaveError as error:
        raise errors.ApiError(409, error.code, str(error)) from error
    try:
        validation = validate_content(temporary_path, row["filename"])
    except ContentValidationError as error:
        _record_failure(paths, pending.KIND_ICON_MISSING, icon_id, str(error))
        raise errors.ApiError(400, "invalid_content", str(error))
    try:
        publish_overwrite(
            paths,
            icon_id=icon_id,
            source_id=candidate_source_id,
            content_hash=validation.content_hash,
            source_url=asset.final_url,
            staged_source=temporary_path,
        )
    except ValueError as error:
        raise errors.ApiError(409, "conflict_name_exists", str(error))
    except Exception as error:
        _record_failure(paths, pending.KIND_ICON_MISSING, icon_id, str(error))
        raise errors.ApiError(500, "repair_failed", "候选修复失败") from error
    store.close_group(group_id)
    _clear_icon_missing(paths, icon_id)
    _refresh_thumbnail(paths, icon_id, row["filename"])


def trash_icon_missing(paths: AppPaths, icon_id: str) -> None:
    """H-009：移入 Trash，成功后关闭 icon_missing Pending。"""
    _read_icon(paths, icon_id)
    try:
        trash_icon(paths, icon_id)
    except Exception as error:
        _record_failure(paths, pending.KIND_ICON_MISSING, icon_id, str(error))
        raise errors.ApiError(500, "trash_failed", "移入回收站失败") from error
    _clear_pending_by_kind(paths, pending.KIND_ICON_MISSING, icon_id)


def import_unknown_file(
    paths: AppPaths, issue_key: str, *, force_overwrite: bool = False
) -> None:
    """H-010：导入 unknown 文件为新 Local Icon Object，无授权同名冲突返回 409。"""
    source = paths.objects_dir / issue_key
    if not source.is_file():
        raise errors.ApiError(404, "file_not_found", "未知文件已不存在")
    name = normalize_filename(Path(issue_key).name)
    if not name or not is_allowed_format(name):
        raise errors.ApiError(400, "invalid_format", "不支持的文件格式，无法导入")
    existing = find_icon_id_by_filename(paths, name)
    try:
        validation = validate_content(source, name)
    except ContentValidationError as error:
        _record_failure(paths, pending.KIND_UNKNOWN_FILE, issue_key, str(error))
        raise errors.ApiError(400, "invalid_content", str(error))
    try:
        if existing is not None:
            if not force_overwrite:
                raise errors.ApiError(
                    409,
                    "conflict_name_exists",
                    "存在同名图标，如需覆盖请携带 force_overwrite",
                )
            icon_id = publish_overwrite(
                paths,
                icon_id=existing,
                source_id=UPLOAD_SOURCE_ID,
                content_hash=validation.content_hash,
                source_url=None,
                staged_source=source,
            )
        else:
            icon_id = generate_icon_id(_all_icon_ids(paths))
            icon_id = publish_create(
                paths,
                icon_id=icon_id,
                source_id=UPLOAD_SOURCE_ID,
                filename=name,
                content_hash=validation.content_hash,
                source_url=None,
                staged_source=source,
            )
    except errors.ApiError:
        raise
    except ValueError as error:
        raise errors.ApiError(409, "conflict_name_exists", str(error))
    except Exception as error:
        _record_failure(paths, pending.KIND_UNKNOWN_FILE, issue_key, str(error))
        raise errors.ApiError(500, "import_failed", "导入失败") from error
    _clear_pending_by_kind(paths, pending.KIND_UNKNOWN_FILE, issue_key)
    _refresh_thumbnail(paths, icon_id, name)


def delete_unknown_file(paths: AppPaths, issue_key: str) -> None:
    """H-011：删除 unknown 物理文件并关闭 Pending；目标已不存在等于达成。"""
    source = paths.objects_dir / issue_key
    if not source.is_file():
        _clear_pending_by_kind(paths, pending.KIND_UNKNOWN_FILE, issue_key)
        return
    try:
        source.unlink()
    except OSError as error:
        _record_failure(paths, pending.KIND_UNKNOWN_FILE, issue_key, str(error))
        raise errors.ApiError(500, "delete_failed", "删除未知文件失败") from error
    _clear_pending_by_kind(paths, pending.KIND_UNKNOWN_FILE, issue_key)
