"""Upload 目录对账（PRD 8.2.4）。"""

import logging

from .. import thumbnails
from ..config import AppPaths
from ..content import CONTENT_CHECK_BYTES, sha256_file, validate_content
from ..names import derived_format, is_allowed_format
from ..transactions import transaction
from .common import read_upload_path_hashes, refresh_thumbnail
from .upload import _insert_upload_icon

logger = logging.getLogger(__name__)


def scan_upload_dir(paths: AppPaths) -> dict:
    """只读扫描扁平 Upload 目录并输出差异报告（PRD 8.2.4 步骤 1）。"""
    report = {
        "new": [],
        "modified": [],
        "missing": [],
        "invalid_format": [],
        "subdirectories": [],
        "unreadable": [],
    }
    paths.upload_dir.mkdir(parents=True, exist_ok=True)
    existing = read_upload_path_hashes(paths)
    disk_names = set()
    for entry in sorted(paths.upload_dir.iterdir(), key=lambda item: item.name):
        if entry.is_dir():
            report["subdirectories"].append(entry.name)
            continue
        name = entry.name
        disk_names.add(name)
        if not is_allowed_format(name):
            report["invalid_format"].append(name)
            continue
        try:
            if not _file_content_ok(entry, name):
                report["invalid_format"].append(name)
                continue
            content_hash = sha256_file(entry)
        except OSError:
            report["unreadable"].append(name)
            continue
        if name not in existing:
            report["new"].append(name)
        elif existing[name] != content_hash:
            report["modified"].append(name)
    report["missing"] = sorted(set(existing) - disk_names)
    return report


def apply_upload_dir_check(paths: AppPaths, report: dict) -> dict:
    """用户确认后按当前目录状态应用可处理的数据库变更（PRD 8.2.4 步骤 3-5）。"""
    applied = {"created": [], "modified": [], "deleted": []}
    with transaction(paths) as conn:
        existing_ids = {
            row["icon_id"] for row in conn.execute("SELECT icon_id FROM icon")
        }
        for name in report["new"]:
            source = paths.upload_dir / name
            try:
                if not _file_content_ok(source, name):
                    logger.warning("对账跳过非法内容文件：%s", name)
                    continue
                content_hash = sha256_file(source)
            except OSError as error:
                logger.warning("对账跳过不可读文件 %s: %s", name, error)
                continue
            icon_id = _insert_upload_icon(conn, existing_ids, name, content_hash)
            applied["created"].append({"icon_id": icon_id, "display_name": name})
        for name in report["modified"]:
            row = _upload_icon_row(conn, name)
            if row is None:
                continue
            try:
                content_hash = sha256_file(paths.upload_dir / name)
            except OSError as error:
                logger.warning("对账更新跳过不可读文件 %s: %s", name, error)
                continue
            conn.execute(
                "UPDATE icon SET content_hash = ? WHERE icon_id = ?",
                (content_hash, row["icon_id"]),
            )
            applied["modified"].append({"icon_id": row["icon_id"], "display_name": name})
        for name in report["missing"]:
            row = _upload_icon_row(conn, name)
            if row is None:
                continue
            conn.execute("DELETE FROM icon WHERE icon_id = ?", (row["icon_id"],))
            applied["deleted"].append({"icon_id": row["icon_id"], "display_name": name})

    for item in applied["created"] + applied["modified"]:
        refresh_thumbnail(paths, item["icon_id"], paths.upload_dir / item["display_name"])
    for item in applied["deleted"]:
        thumbnails.remove_thumbnail(paths, item["icon_id"])
    return applied


def _upload_icon_row(conn, name: str):
    return conn.execute(
        "SELECT i.icon_id FROM icon i JOIN icon_location l"
        "  ON l.icon_id = i.icon_id AND l.library_id = i.library_id"
        " WHERE l.library_id = 'upload' AND l.local_path = ?",
        (name,),
    ).fetchone()


def _file_content_ok(path, name: str) -> bool:
    with open(path, "rb") as reader:
        head = reader.read(CONTENT_CHECK_BYTES)
    return validate_content(derived_format(name), head)
