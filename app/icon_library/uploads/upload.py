"""Upload 上传处理与删除（PRD 8.2.1、8.2.3）。"""

import hashlib
import logging
import os
import tempfile
from pathlib import Path

from .. import errors, thumbnails
from ..config import AppPaths
from ..ids import generate_icon_id
from ..names import is_allowed_format
from ..transactions import transaction
from .common import read_upload_path_hashes, refresh_thumbnail, unlink_quiet

MAX_FILE_BYTES = 10 * 1024 * 1024  # 单文件 10 MB（PRD 8.2.1）
MAX_FILES_PER_BATCH = 100  # 单批 100 个（PRD 8.2.1）

logger = logging.getLogger(__name__)


def process_upload(paths: AppPaths, files, confirm_overwrite=False) -> list[dict]:
    """处理一批上传文件，返回 [{icon_id, display_name, overwritten}]。

    校验顺序：同名预检（批内同名 / 与已有图标同名）→ 格式/大小 → 提交阶段同名终检（PRD 8.2.1）。
    格式或大小校验失败会汇总本批全部错误后整批拒绝。
    """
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
        names = [_upload_filename(source) for source in files]
        check_upload_name_conflicts(paths, names, confirm_overwrite=confirm_overwrite)
        for name, source in zip(names, files):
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
        results = commit_upload_files(paths, staged, confirm_overwrite=confirm_overwrite)
    finally:
        for _name, temporary_path, _content_hash in staged:
            unlink_quiet(temporary_path)

    return results


def commit_upload_files(
    paths: AppPaths, staged: list[tuple[str, str, str]], confirm_overwrite=False
) -> list[dict]:
    """将已通过格式/大小/内容校验的暂存文件落盘并登记（本地上传与链接上传共用）。

    staged: [(name, temporary_path, content_hash)]。校验顺序：
    批内同名 → 与已有图标同名（PRD 8.2.1）。
    """
    names = [item[0] for item in staged]
    existing_names = check_upload_name_conflicts(
        paths, names, confirm_overwrite=confirm_overwrite
    )

    # 文件先行落盘（Icon ID 只在实际文件存在后生成），再以数据库记录事实。
    committed = []
    for name, temporary_path, content_hash in staged:
        os.replace(temporary_path, paths.upload_dir / name)
        committed.append((name, content_hash))

    with transaction(paths) as conn:
        existing_ids = {
            row["icon_id"] for row in conn.execute("SELECT icon_id FROM icon")
        }
        results = []
        for name, content_hash in committed:
            overwritten = name in existing_names
            if overwritten:
                icon_id = conn.execute(
                    "SELECT icon_id FROM icon_location"
                    " WHERE library_id = 'upload' AND local_path = ?",
                    (name,),
                ).fetchone()["icon_id"]
                conn.execute(
                    "UPDATE icon SET content_hash = ? WHERE icon_id = ?",
                    (content_hash, icon_id),
                )
            else:
                icon_id = _insert_upload_icon(conn, existing_ids, name, content_hash)
            results.append(
                {"icon_id": icon_id, "display_name": name, "overwritten": overwritten}
            )

    for item in results:
        refresh_thumbnail(paths, item["icon_id"], paths.upload_dir / item["display_name"])
    return results


def read_upload_existing_names(paths: AppPaths) -> set[str]:
    """Upload 目录已存在的文件名（同名判定统一入口，PRD 8.2.1）。"""
    return set(read_upload_path_hashes(paths))


def check_upload_name_conflicts(
    paths: AppPaths, names: list[str], confirm_overwrite=False
) -> set[str]:
    """同名冲突统一判定（本地上传与链接上传共用，PRD 8.2.1）。

    批内同名永远整批拒绝；与已有图标同名时批量整批拒绝、单文件按确认标记处理。
    返回 Upload 目录已存在的文件名集合，供提交阶段判断覆盖。
    """
    if len(set(names)) != len(names):
        raise errors.ApiError(409, "duplicate_name_in_batch", "批内存在同名文件，整批拒绝")
    existing_names = read_upload_existing_names(paths)
    conflicts = [name for name in names if name in existing_names]
    if conflicts:
        if len(names) > 1:
            raise errors.ApiError(
                409,
                "conflict_name_exists",
                "批量上传与已有图标同名，整批拒绝",
                {"names": conflicts},
            )
        if not confirm_overwrite:
            raise errors.ApiError(
                409,
                "conflict_name_exists",
                "存在同名图标，确认覆盖后重发",
                {"names": conflicts},
            )
    return existing_names


def delete_upload_icon(paths: AppPaths, icon_id: str) -> None:
    """物理删除 Upload 图标：文件、缩略图、Icon、Location 及关联记录（PRD 8.2.3）。"""
    with transaction(paths) as conn:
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

    thumbnails.remove_thumbnail(paths, icon_id)
    try:
        (paths.upload_dir / row["local_path"]).unlink(missing_ok=True)
    except OSError as error:
        logger.warning("删除 Upload 文件失败 %s: %s", row["local_path"], error)


def _upload_filename(source) -> str:
    return Path((getattr(source, "filename", "") or "")).name


def _stage_upload_file(paths: AppPaths, name: str, source) -> tuple[str, str]:
    """流式写入临时文件并做大小校验（PRD 8.2.1 阶段 1）。"""
    paths.upload_dir.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".upload-", suffix=".tmp", dir=paths.upload_dir)
    temporary_path = Path(temporary)
    digest = hashlib.sha256()
    total = 0
    try:
        with os.fdopen(fd, "wb") as target:
            while True:
                chunk = source.read(64 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_FILE_BYTES:
                    raise errors.ApiError(
                        413, "file_too_large", f"文件超过 10 MB：{name}"
                    )
                digest.update(chunk)
                target.write(chunk)
            target.flush()
            os.fsync(target.fileno())
        return str(temporary_path), digest.hexdigest()
    except Exception:
        unlink_quiet(temporary_path)
        raise


def _insert_upload_icon(conn, existing_ids: set, name: str, content_hash: str) -> str:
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
