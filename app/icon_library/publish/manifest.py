"""通用 Publish Manifest 原语（E-001/E-004）。

原子写入、SHA-256、staged/backup 文件切换与逆序恢复；不携带 sync 语义
（library_id / revision / source_path / operation_kind）。
"""

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from .. import fault
from ..config import AppPaths

MANIFEST_NAME = "manifest.json"
MANIFEST_VERSION = 1


def write_manifest(job_dir: Path, manifest: dict) -> str:
    """原子写入 manifest.json，返回其 SHA-256（临时+fsync+os.replace）。"""
    job_dir.mkdir(parents=True, exist_ok=True)
    fd, temporary_path = tempfile.mkstemp(
        prefix=".manifest-", suffix=".tmp", dir=job_dir
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as target:
            json.dump(manifest, target, ensure_ascii=False, indent=2)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary_path, job_dir / MANIFEST_NAME)
    finally:
        if os.path.exists(temporary_path):
            os.unlink(temporary_path)
    digest = hashlib.sha256()
    with open(job_dir / MANIFEST_NAME, "rb") as source:
        for chunk in iter(lambda: source.read(64 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(job_dir: Path) -> dict | None:
    manifest_path = job_dir / MANIFEST_NAME
    if not manifest_path.is_file():
        return None
    with open(manifest_path, "r", encoding="utf-8") as source:
        return json.load(source)


def cleanup_job(job_dir: Path) -> None:
    shutil.rmtree(job_dir, ignore_errors=True)


def apply_file_ops(paths: AppPaths, job_dir: Path, manifest: dict) -> None:
    """按 manifest 执行文件切换（staged/backup/live）。"""
    operation = manifest["operation"]
    live = paths.icons_dir / manifest["live"]
    staged = job_dir / manifest["staged"] if manifest.get("staged") else None
    backup = job_dir / manifest["backup"] if manifest.get("backup") else None
    old_live = (
        paths.icons_dir / manifest["old_live"] if manifest.get("old_live") else None
    )

    if operation == "create":
        if staged is None:
            raise ValueError("create 需要 staged 文件")
        live.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staged, live)
        fault.crash_point(fault.CHECKPOINT_STAGED_TO_LIVE)
    elif operation == "overwrite":
        had_old_live = manifest.get("had_old_live", True)
        backup_source = old_live or live
        if old_live is not None and live.exists():
            raise ValueError("overwrite 目标文件已存在")
        if had_old_live:
            if backup is None or not backup_source.is_file():
                raise ValueError("overwrite 原文件状态与 Manifest 不一致")
            backup.parent.mkdir(parents=True, exist_ok=True)
            os.replace(backup_source, backup)
            fault.crash_point(fault.CHECKPOINT_LIVE_FILE_TO_BACKUP)
        elif backup_source.exists():
            raise ValueError("overwrite 原文件状态与 Manifest 不一致")
        if staged is None or not staged.is_file():
            raise ValueError("overwrite 需要 staged 文件")
        live.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staged, live)
        fault.crash_point(fault.CHECKPOINT_STAGED_TO_LIVE)
    elif operation == "permanent_delete":
        if backup is not None:
            backup.parent.mkdir(parents=True, exist_ok=True)
            if live.exists():
                os.replace(live, backup)
                fault.crash_point(fault.CHECKPOINT_LIVE_FILE_TO_BACKUP)
        thumbnail_live = manifest.get("thumbnail_live")
        if thumbnail_live:
            thumb = paths.thumbnails_dir / thumbnail_live
            thumb_backup = job_dir / manifest["thumbnail_backup"]
            thumb_backup.parent.mkdir(parents=True, exist_ok=True)
            if thumb.exists():
                os.replace(thumb, thumb_backup)
    elif operation == "rename":
        if old_live is None or not old_live.exists():
            raise ValueError("rename 需要存在的旧 live 文件")
        live.parent.mkdir(parents=True, exist_ok=True)
        os.replace(old_live, live)
        fault.crash_point(fault.CHECKPOINT_STAGED_TO_LIVE)
    else:
        raise ValueError(f"未知发布动作：{operation}")

def recover_file_ops(paths: AppPaths, job_dir: Path, manifest: dict) -> None:
    """按 manifest 逆序恢复文件状态（publishing 中断时使用）。"""
    operation = manifest["operation"]
    live = paths.icons_dir / manifest["live"]
    staged = job_dir / manifest["staged"] if manifest.get("staged") else None
    backup = job_dir / manifest["backup"] if manifest.get("backup") else None
    old_live = (
        paths.icons_dir / manifest["old_live"] if manifest.get("old_live") else None
    )

    if operation == "create":
        live.unlink(missing_ok=True)
        if staged is not None:
            staged.unlink(missing_ok=True)
    elif operation == "overwrite":
        had_old_live = manifest.get("had_old_live", True)
        original_live = old_live or live
        if backup is not None and backup.exists():
            if live.exists():
                live.unlink()
            if original_live != live and original_live.exists():
                raise RuntimeError("发布恢复失败：旧文件路径被占用")
            original_live.parent.mkdir(parents=True, exist_ok=True)
            os.replace(backup, original_live)
        elif had_old_live:
            if not original_live.exists():
                raise RuntimeError("发布恢复失败：缺少原文件或备份文件")
            # 未生成 backup 表示文件切换尚未开始，原文件保持原位。
        elif staged is not None and not staged.exists():
            # 原图本就缺失；若 staged 已被移入 live，回滚必须删除新文件。
            live.unlink(missing_ok=True)
    elif operation == "permanent_delete":
        if backup is not None and backup.exists():
            live.parent.mkdir(parents=True, exist_ok=True)
            os.replace(backup, live)
        elif not live.exists():
            raise RuntimeError("发布恢复失败：缺少备份文件")
        thumbnail_live = manifest.get("thumbnail_live")
        if thumbnail_live:
            thumb = paths.thumbnails_dir / thumbnail_live
            thumb_backup = job_dir / manifest["thumbnail_backup"]
            if thumb_backup.exists():
                thumb.parent.mkdir(parents=True, exist_ok=True)
                os.replace(thumb_backup, thumb)
    elif operation == "rename":
        if live.exists() and old_live is not None:
            old_live.parent.mkdir(parents=True, exist_ok=True)
            os.replace(live, old_live)
        elif old_live is not None and old_live.exists():
            pass  # 尚未切换
        else:
            raise RuntimeError("发布恢复失败：缺少重命名源文件")
    else:
        raise ValueError(f"未知发布动作：{operation}")

