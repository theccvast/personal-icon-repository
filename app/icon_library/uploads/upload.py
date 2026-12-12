"""Local 生命周期上传处理（G-001~G-004）。

新流程：stream→temp→normalize→size→validate→hash→authoritative filename
conflict→Local Publish(create / overwrite)；`source_url=NULL`，不直接放 /
upload。多文件校验失败仍整批拒绝；同名冲突无 `force_overwrite` 一律 409。
"""

import logging
import os
import tempfile
from pathlib import Path

from .. import errors, filenames
from ..config import AppPaths
from ..ids import UPLOAD_SOURCE_ID, generate_icon_id
from ..names import is_allowed_format, normalize_filename
from ..publish import publish_create, publish_overwrite
from ..validation import ContentValidationError, validate_content
from .common import unlink_quiet

MAX_FILE_BYTES = 10 * 1024 * 1024  # 单文件 10 MB（PRD 8.2.1）
MAX_FILES_PER_BATCH = 100  # 单批 100 个（PRD 8.2.1）

logger = logging.getLogger(__name__)


def process_upload(paths: AppPaths, files, force_overwrite=False) -> list[dict]:
    """处理一批本地上传，走 Local Publish，返回 [{icon_id, display_name, overwritten}]。"""
    files = list(files or ())
    if not files:
        raise errors.ApiError(400, "empty_upload", "未选择文件")
    if len(files) > MAX_FILES_PER_BATCH:
        raise errors.ApiError(
            400, "too_many_files", f"单批最多 {MAX_FILES_PER_BATCH} 个文件"
        )

    staged = []
    validation_errors = []
    try:
        for source in files:
            raw_name = getattr(source, "filename", "")
            name = normalize_filename(raw_name)
            if name is None:
                improper = bool(Path(str(raw_name or "")).suffix)
                validation_errors.append(
                    {
                        "status_code": 400,
                        "code": "invalid_format" if improper else "invalid_filename",
                        "name": raw_name,
                        "message": (
                            f"不支持的文件格式：{raw_name}"
                            if improper
                            else f"无法识别的文件名：{raw_name}"
                        ),
                    }
                )
                continue
            if not is_allowed_format(name):
                validation_errors.append(
                    {
                        "status_code": 400,
                        "code": "invalid_format",
                        "name": name,
                        "message": f"不支持的文件格式：{name}",
                    }
                )
                continue
            try:
                temporary_path, content_hash = _stage_upload_file(paths, name, source)
            except errors.ApiError as error:
                validation_errors.append(
                    {
                        "status_code": error.status_code,
                        "code": error.code,
                        "name": name,
                        "message": error.message,
                    }
                )
                continue
            staged.append((name, temporary_path, content_hash))

        if validation_errors:
            if len(files) == 1 and len(validation_errors) == 1:
                item = validation_errors[0]
                raise errors.ApiError(
                    item["status_code"],
                    item["code"],
                    item["message"],
                    {"errors": validation_errors},
                )
            raise errors.ApiError(
                400,
                "upload_validation_failed",
                "部分文件未通过校验",
                {"errors": validation_errors},
            )
        results = commit_upload_files(paths, staged, force_overwrite=force_overwrite)
    finally:
        for _name, temporary_path, _content_hash in staged:
            unlink_quiet(temporary_path)

    return results


def commit_upload_files(
    paths: AppPaths, staged: list[tuple[str, str, str]], force_overwrite=False
) -> list[dict]:
    """将已通过校验的暂存文件经 Local Publish 落盘并登记。

    staged: [(name, temporary_path, content_hash)]。批内同名永远整批拒绝；
    与已有图标同名且 `force_overwrite=False` 时整批/单文件 409。
    """
    names = [item[0] for item in staged]
    if len(set(names)) != len(names):
        raise errors.ApiError(409, "duplicate_name_in_batch", "批内存在同名文件，整批拒绝")

    conflicts = [name for name in names if filenames.find_icon_id_by_filename(paths, name)]
    if conflicts and not force_overwrite:
        if len(staged) > 1:
            raise errors.ApiError(
                409,
                "conflict_name_exists",
                "批量上传与已有图标同名，整批拒绝",
                {"names": conflicts},
            )
        raise errors.ApiError(
            409,
            "conflict_name_exists",
            "存在同名图标，确认覆盖后重发",
            {"names": conflicts},
        )

    existing_ids = _all_icon_ids(paths)
    results = []
    for name, temporary_path, content_hash in staged:
        existing_icon_id = filenames.find_icon_id_by_filename(paths, name)
        try:
            if existing_icon_id is not None:
                icon_id = publish_overwrite(
                    paths,
                    icon_id=existing_icon_id,
                    source_id=UPLOAD_SOURCE_ID,
                    content_hash=content_hash,
                    source_url=None,
                    staged_source=Path(temporary_path),
                )
                overwritten = True
            else:
                icon_id = generate_icon_id(existing_ids)
                existing_ids.add(icon_id)
                icon_id = publish_create(
                    paths,
                    icon_id=icon_id,
                    source_id=UPLOAD_SOURCE_ID,
                    filename=name,
                    content_hash=content_hash,
                    source_url=None,
                    staged_source=Path(temporary_path),
                )
                overwritten = False
        except ValueError as error:
            raise errors.ApiError(409, "conflict_name_exists", str(error))
        results.append(
            {"icon_id": icon_id, "display_name": name, "overwritten": overwritten}
        )

    for item in results:
        _refresh_thumbnail(paths, item["icon_id"], item["display_name"])
    return results


def delete_upload_icon(paths: AppPaths, icon_id: str) -> None:
    """旧模型删除入口（移交 G-005 Trash API 前暂保留）。"""
    with _legacy_write_conn(paths) as conn:
        row = conn.execute(
            "SELECT i.icon_id, i.library_id, l.local_path"
            " FROM icon i JOIN icon_location l"
            "   ON l.icon_id = i.icon_id AND l.library_id = i.library_id"
            " WHERE i.icon_id = ?",
            (icon_id,),
        ).fetchone()
        if row is None:
            raise errors.ApiError(404, "icon_not_found", "图标不存在")
        if row["library_id"] != "upload":
            raise errors.ApiError(400, "unsupported_icon_source", "仅支持删除 Upload 图标")
        conn.execute("DELETE FROM icon WHERE icon_id = ?", (icon_id,))

    from .. import thumbnails

    thumbnails.remove_thumbnail(paths, icon_id)
    try:
        (paths.icons_dir / "upload" / row["local_path"]).unlink(missing_ok=True)
    except OSError as error:
        logger.warning("删除 Upload 文件失败 %s: %s", row["local_path"], error)


def _all_icon_ids(paths: AppPaths) -> set[str]:
    from .. import db

    conn = db.connect(paths)
    try:
        return {row["icon_id"] for row in conn.execute("SELECT icon_id FROM icon")}
    finally:
        conn.close()


def _stage_upload_file(paths: AppPaths, name: str, source) -> tuple[str, str]:
    """流式写入临时文件并做大小校验，再经正式内容校验取得哈希（PRD 8.2.1、C-008）。"""
    temp_root = paths.publish_dir / ".upload-tmp"
    temp_root.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".upload-", suffix=".tmp", dir=temp_root)
    temporary_path = Path(temporary)
    total = 0
    try:
        with os.fdopen(fd, "wb") as raw:
            while True:
                chunk = source.read(64 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_FILE_BYTES:
                    raise errors.ApiError(
                        413, "file_too_large", f"文件超过 10 MB：{name}"
                    )
                raw.write(chunk)
            raw.flush()
            os.fsync(raw.fileno())
        try:
            validation = validate_content(temporary_path, name)
        except ContentValidationError as error:
            raise errors.ApiError(400, "invalid_content", str(error))
        return str(temporary_path), validation.content_hash
    except Exception:
        unlink_quiet(temporary_path)
        raise


def stage_upload_file(paths: AppPaths, name: str, source) -> tuple[str, str]:
    """公开 staging：流式写入 + 大小/内容校验，返回 (temporary_path, content_hash)。

    供 H-007 upload_replace 等复用，与 process_upload 共用同一校验入口。
    """
    return _stage_upload_file(paths, name, source)


def _refresh_thumbnail(paths: AppPaths, icon_id: str, display_name: str) -> None:
    from .. import thumbnails
    from ..icons.storage import formal_path

    source = formal_path(paths, {"icon_id": icon_id, "filename": display_name})
    if source.is_file() and not thumbnails.generate_thumbnail(
        paths, icon_id, str(source)
    ):
        thumbnails.request_rebuild(paths, icon_id, str(source))


def _legacy_write_conn(paths: AppPaths):
    """旧删除逻辑的写连接（G-005 替换前暂用）。"""
    from .. import db
    from ..transactions import transaction

    return transaction(paths)


def _insert_upload_icon(conn, existing_ids: set, name: str, content_hash: str) -> str:
    """旧模型占位（G 期后续清理）：被 uploads.check 旧对账代码引用。"""
    icon_id = generate_icon_id(existing_ids)
    existing_ids.add(icon_id)
    conn.execute(
        "INSERT INTO icon"
        " (icon_id, library_id, original_name, display_name, content_hash,"
        "  source_status, user_status)"
        " VALUES (?, 'upload', ?, ?, ?, 'alive', 'alive')",
        (icon_id, name, name, content_hash),
    )
    conn.execute(
        "INSERT INTO icon_location"
        " (library_id, local_path, icon_id, source_path, source_blob_id)"
        " VALUES ('upload', ?, ?, NULL, NULL)",
        (name, icon_id),
    )
    return icon_id
