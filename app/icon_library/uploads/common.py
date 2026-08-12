"""Upload 只读查询与共享辅助（PRD 6.2、8.2）。"""

import logging
import os
from pathlib import Path

from .. import db, thumbnails
from ..config import AppPaths

logger = logging.getLogger(__name__)


def resolve_icon_source_file(paths: AppPaths, row) -> Path:
    """图标资源文件唯一解析入口。

    `local_path` 按 PRD 语义相对“所属资源根”存储：Upload 根为 `upload/`，
    Git 根为 `libraries/{directory_name}/`。两处根映射只允许存在于本函数，
    放大原图、外链访问、删除等图标对象操作统一经此解析，不再按来源分流。
    """
    if row["library_id"] == "upload":
        return paths.upload_dir / row["local_path"]
    return paths.libraries_dir / row["directory_name"] / row["local_path"]


def get_icon(paths: AppPaths, icon_id: str):
    conn = db.connect(paths)
    try:
        return conn.execute(
            "SELECT icon_id, library_id, original_name, display_name, content_hash"
            " FROM icon WHERE icon_id = ?",
            (icon_id,),
        ).fetchone()
    finally:
        conn.close()


def get_location(paths: AppPaths, icon_id: str):
    conn = db.connect(paths)
    try:
        return conn.execute(
            "SELECT library_id, local_path, source_path, source_blob_id"
            " FROM icon_location WHERE icon_id = ?",
            (icon_id,),
        ).fetchone()
    finally:
        conn.close()


def read_upload_path_hashes(paths: AppPaths) -> dict[str, str]:
    conn = db.connect(paths)
    try:
        return {
            row["local_path"]: row["content_hash"]
            for row in conn.execute(
                "SELECT l.local_path, i.content_hash"
                " FROM icon_location l JOIN icon i"
                "   ON i.icon_id = l.icon_id AND i.library_id = l.library_id"
                " WHERE l.library_id = 'upload'"
            )
        }
    finally:
        conn.close()


def refresh_thumbnail(paths: AppPaths, icon_id: str, source_path) -> None:
    if not thumbnails.generate_thumbnail(paths, icon_id, source_path):
        thumbnails.request_rebuild(paths, icon_id, source_path)


def unlink_quiet(path) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass
