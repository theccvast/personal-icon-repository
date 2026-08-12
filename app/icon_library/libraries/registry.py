"""Library 业务：添加校验、预分配、目录名派生、列表/详情/删除（PRD 6.1、8.1）。

添加（选目录确认）即预分配 Library 记录（`sync_status=pending`，PRD 8.1.1）；
`directory_name` 与磁盘目录在首次同步发布时才分配/创建；HD-Icons 由系统
自动预分配，删除后自动重建（PRD 8.1.5）。
"""

import json
import logging
import re
import shutil
from pathlib import Path

from .. import db, errors, thumbnails
from ..config import AppPaths
from .git_url import GitUrlError, normalize_git_url, repo_name

DIRECTORY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

HD_ICONS_SOURCE_URL = "https://github.com/xushier/HD-Icons"
PRESET_LIBRARY_ID = "L_preset_hd_icons"

logger = logging.getLogger(__name__)


def normalize_source_url(value) -> str:
    """校验并规范化来源地址；非法时抛 400 错误体（PRD 13.5）。"""
    try:
        return normalize_git_url(value)
    except GitUrlError as error:
        raise errors.ApiError(400, "library_url_invalid", str(error)) from error


def ensure_url_unique(paths: AppPaths, source_url: str) -> None:
    """规范化地址全局唯一；重复添加返回 409（PRD 8.1.1）。"""
    conn = db.connect(paths)
    try:
        existing = conn.execute(
            "SELECT 1 FROM library WHERE source_url = ?", (source_url,)
        ).fetchone()
    finally:
        conn.close()
    if existing is not None:
        raise errors.ApiError(409, "library_exists", "该仓库已存在")


def preallocate_library(
    paths: AppPaths, source_url: str, branch, *, auto_sync_enabled: int,
    sync_dirs: list[str],
) -> str:
    """预分配 Library 记录（PRD 8.1.1）：生成 `L_<id>`、派生名称并写入行。

    不创建磁盘目录、不分配 `directory_name`；`tracked_branch` 以用户填写值
    起步（可空，首次同步解析后写入实际分支）。返回新 Library ID。
    """
    from ..ids import generate_library_id
    from ..transactions import transaction

    original_name = repo_name(source_url)
    with transaction(paths) as conn:
        existing = {
            row["library_id"]
            for row in conn.execute("SELECT library_id FROM library")
        }
        library_id = generate_library_id(existing)
        conn.execute(
            "INSERT INTO library (library_id, original_name, display_name,"
            " source_type, source_url, tracked_branch, auto_sync_enabled,"
            " sync_dirs, sync_status)"
            " VALUES (?, ?, ?, 'git', ?, ?, ?, ?, 'pending')",
            (
                library_id,
                original_name,
                original_name,
                source_url,
                branch,
                auto_sync_enabled,
                json.dumps(sync_dirs or []),
            ),
        )
    return library_id


def ensure_preset_hd_icons(paths: AppPaths) -> str | None:
    """系统自动预分配 HD-Icons（PRD 8.1.5）：无该来源行时创建，返回其 ID。

    删除后由业务入口调用本函数自动重建，还原“未下载”占位状态。
    """
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT library_id FROM library WHERE source_url = ?",
            (HD_ICONS_SOURCE_URL,),
        ).fetchone()
    finally:
        conn.close()
    if row is not None:
        return row["library_id"]
    from ..settings import read_settings

    auto_sync_enabled = int(
        read_settings(paths).get("hd_icons_preset_auto_sync", 0)
    )
    return preallocate_library(
        paths, HD_ICONS_SOURCE_URL, None,
        auto_sync_enabled=auto_sync_enabled, sync_dirs=[],
    )


def derive_directory_name(repo_name: str) -> str:
    """由仓库名派生目录名：小写化并清洗到 DIRECTORY_PATTERN 合法。"""
    candidate = (repo_name or "").lower()
    if not DIRECTORY_PATTERN.fullmatch(candidate):
        candidate = "".join(
            ch for ch in candidate if ch.isalnum() or ch in "._-"
        ).strip("._-")
    if not candidate or not DIRECTORY_PATTERN.fullmatch(candidate):
        candidate = "library"
    return candidate


def unique_directory_name(paths: AppPaths, base: str) -> str:
    """在 DB 与磁盘双重约束下唯一化目录名（PRD 9 章 directory_name 全局唯一）。"""
    conn = db.connect(paths)
    try:
        existing_db = {
            row["directory_name"]
            for row in conn.execute(
                "SELECT directory_name FROM library WHERE directory_name IS NOT NULL"
            )
        }
    finally:
        conn.close()
    existing_disk = {
        entry.name
        for entry in paths.libraries_dir.iterdir()
        if entry.is_dir()
    }
    existing = existing_db | existing_disk
    candidate = base
    index = 2
    while candidate in existing:
        candidate = f"{base}-{index}"
        index += 1
    return candidate


def list_libraries(
    paths: AppPaths,
    status_map: dict,
    *,
    unavailable: dict | None = None,
    identity_status: dict | None = None,
) -> list[dict]:
    """Git Library 卡片数据（PRD 7.3）；Upload 不作为普通 Library 展示。

    `unavailable`：发布恢复失败摘要（core_error），附加 `unavailable_summary`；
    `identity_status`：识别扫描结果（批次 11），附加 identity 状态与摘要；
    `status_map`：同步任务状态（library_id → 任务），附加阶段/队列/错误；
    每行附加 `last_sync_status` / `last_sync_error`（最近 sync_record 终态，
    供失败徽章在任务被清理后仍可展示）。
    """
    unavailable = unavailable or {}
    identity_status = identity_status or {}
    conn = db.connect(paths)
    try:
        rows = conn.execute(
            "SELECT * FROM library WHERE source_type = 'git'"
            " ORDER BY display_name COLLATE NOCASE, library_id"
        ).fetchall()
        result = []
        for row in rows:
            alive = conn.execute(
                "SELECT COUNT(*) AS count FROM icon"
                " WHERE library_id = ? AND user_status = 'alive'",
                (row["library_id"],),
            ).fetchone()["count"]
            last = conn.execute(
                "SELECT status, error_summary FROM sync_record"
                " WHERE library_id = ? ORDER BY started_at DESC, id DESC LIMIT 1",
                (row["library_id"],),
            ).fetchone()
            item = dict(row)
            item["sync_dirs"] = _parse_sync_dirs(item.get("sync_dirs"))
            item["auto_sync_enabled"] = bool(item.get("auto_sync_enabled"))
            item["icon_count"] = alive
            item["last_sync_status"] = last["status"] if last else None
            item["last_sync_error"] = last["error_summary"] if last else None
            status = status_map.get(row["library_id"])
            item["sync_phase"] = status["phase"] if status else None
            item["sync_queued"] = status["queued"] if status else None
            item["sync_error"] = status["error"] if status else None
            item["unavailable_summary"] = unavailable.get(row["library_id"])
            identity = identity_status.get(row["library_id"])
            item["identity_status"] = identity["status"] if identity else None
            item["identity_summary"] = identity["summary"] if identity else None
            result.append(item)
        return result
    finally:
        conn.close()


def get_library(paths: AppPaths, library_id: str, status_map: dict) -> dict:
    """Library 详情 + 同步历史倒序（PRD 7.4、11.7）。"""
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT * FROM library WHERE library_id = ?", (library_id,)
        ).fetchone()
        if row is None:
            raise errors.ApiError(404, "library_not_found", "Library 不存在")
        alive = conn.execute(
            "SELECT COUNT(*) AS count FROM icon"
            " WHERE library_id = ? AND user_status = 'alive'",
            (library_id,),
        ).fetchone()["count"]
        records = conn.execute(
            "SELECT * FROM sync_record WHERE library_id = ?"
            " ORDER BY started_at DESC, id DESC LIMIT 50",
            (library_id,),
        ).fetchall()
        item = dict(row)
        item["sync_dirs"] = _parse_sync_dirs(item.get("sync_dirs"))
        item["icon_count"] = alive
        item["sync_records"] = [dict(record) for record in records]
        status = status_map.get(library_id)
        item["sync_phase"] = status["phase"] if status else None
        item["sync_queued"] = status["queued"] if status else None
        item["sync_error"] = status["error"] if status else None
        return item
    finally:
        conn.close()


def delete_library(paths: AppPaths, library_id: str) -> None:
    """删除整个 Library：数据级联 + 目录与缩略图清理（PRD 8.1.4）。"""
    from ..transactions import transaction

    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT directory_name FROM library WHERE library_id = ?",
            (library_id,),
        ).fetchone()
        publishing = conn.execute(
            "SELECT 1 FROM sync_publish_journal WHERE target_library_id = ?",
            (library_id,),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise errors.ApiError(404, "library_not_found", "Library 不存在")
    if publishing is not None:
        raise errors.ApiError(
            409, "library_publish_in_progress",
            "Library 存在未完成发布，请先完成或恢复该发布",
        )

    icon_ids = []
    with transaction(paths) as conn:
        icon_ids = [
            item["icon_id"]
            for item in conn.execute(
                "SELECT icon_id FROM icon WHERE library_id = ?", (library_id,)
            )
        ]
        conn.execute("DELETE FROM library WHERE library_id = ?", (library_id,))

    if row["directory_name"]:
        directory = paths.libraries_dir / row["directory_name"]
        if directory.is_dir():
            shutil.rmtree(directory, ignore_errors=True)
    for icon_id in icon_ids:
        thumbnails.remove_thumbnail(paths, icon_id)


def resolve_library_directory(paths: AppPaths, library_id: str) -> Path:
    """按 DB directory_name 解析 Library 目录；不存在返回 None（identity 识别批次 11）。"""
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT directory_name FROM library WHERE library_id = ?",
            (library_id,),
        ).fetchone()
    finally:
        conn.close()
    if row is None or row["directory_name"] is None:
        return None
    directory = paths.libraries_dir / row["directory_name"]
    return directory if directory.is_dir() else None


def _parse_sync_dirs(value) -> list[str]:
    """解析 library 行 sync_dirs JSON；异常按空列表。"""
    try:
        parsed = json.loads(value or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(parsed, list):
        return []
    return [item for item in parsed if isinstance(item, str) and item]
