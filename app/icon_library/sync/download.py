"""同步下载与内容校验（PRD 8.5.2）。"""

import logging
from pathlib import Path

from ..config import AppPaths
from ..content import CONTENT_CHECK_BYTES, sha256_file, validate_content
from ..names import derived_format
from .git import download_blobs

logger = logging.getLogger(__name__)


def download_and_validate(
    paths: AppPaths, repo_dir, entries, blob_dir, cancel_event
) -> dict:
    """按需下载 blob、内容校验并计算 SHA-256；返回 blob_id → 信息映射。

    内容与扩展名明显不符的图标跳过（PRD 8.5.2 只纳入通过校验的文件）。
    """
    blob_ids = [entry["blob_id"] for entry in entries]
    downloaded = download_blobs(repo_dir, blob_ids, blob_dir, cancel_event=cancel_event)
    result = {}
    for entry in entries:
        path = Path(downloaded[entry["blob_id"]])
        if not content_ok(path, entry["source_path"]):
            logger.warning("跳过内容与扩展名不符的图标：%s", entry["source_path"])
            continue
        result[entry["blob_id"]] = {
            "temp_path": str(path),
            "content_hash": sha256_file(path),
        }
    return result


def content_ok(path: Path, name: str) -> bool:
    with open(path, "rb") as reader:
        head = reader.read(CONTENT_CHECK_BYTES)
    return validate_content(derived_format(name), head)
