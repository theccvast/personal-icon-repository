"""同步下载与内容校验（PRD 8.5.2）。"""

import logging
from pathlib import Path

from ..config import AppPaths
from ..content import sha256_file
from .git import download_blobs

logger = logging.getLogger(__name__)


def download_and_validate(
    paths: AppPaths, repo_dir, entries, blob_dir, cancel_event
) -> dict:
    """按需下载 blob 并计算 SHA-256；返回 blob_id → 信息映射。"""
    blob_ids = [entry["blob_id"] for entry in entries]
    downloaded = download_blobs(repo_dir, blob_ids, blob_dir, cancel_event=cancel_event)
    result = {}
    for entry in entries:
        path = Path(downloaded[entry["blob_id"]])
        result[entry["blob_id"]] = {
            "temp_path": str(path),
            "content_hash": sha256_file(path),
        }
    return result
