"""Homepage `bookmarks.yaml` Safe Write（T-010/T-011）。

职责边界：
- journal / backup / manifest 放 PIR 自己的持久卷（paths.config_dir 下）。
- Homepage Config 目录只用 same-filesystem temp file 做 atomic replace。
- 崩溃点：before replace / after backup / after temp fsync / after replace /
  before cleanup；任何中断后 bookmarks.yaml 都不是半份文件。
"""

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from ... import fault
from .yaml_io import dump_document, load_document

JOURNAL_DIRNAME = "homepage_safe_write"
JOURNAL_FILENAME = "journal.json"
BACKUP_FILENAME = "bookmarks.yaml.bak"
MANIFEST_FILENAME = "manifest.json"


class SafeWriteError(RuntimeError):
    """Homepage Safe Write 失败（业务面向 Adapter），带 code。"""

    def __init__(self, message, *, code="safe_write_failed"):
        super().__init__(message)
        self.code = code


def _homepage_bookmarks_path(paths):
    from . import config as homepage_config

    config_dir = homepage_config.homepage_config_dir()
    if config_dir is None:
        raise SafeWriteError("homepage_config_dir 未配置", code="integration_not_ready")
    path = config_dir / "bookmarks.yaml"
    if not path.is_file():
        raise SafeWriteError("bookmarks.yaml 不存在", code="integration_not_ready")
    return path


def _job_dir(paths) -> Path:
    return Path(paths.config_dir) / JOURNAL_DIRNAME


def _load(path: Path):
    return load_document(path)


def _parse_validate(data) -> None:
    """final parse validate：重新序列化并回读，抛出即失败。"""
    text = dump_document(data)
    if not text.strip():
        raise SafeWriteError("序列化为空，拒绝写入", code="invalid_yaml")
    # 回读确认可解析（保持结构，不落盘）
    from ruamel.yaml import YAML

    reloaded = YAML(typ="rt").load(text)
    if reloaded is None:
        raise SafeWriteError("回读 YAML 为空", code="invalid_yaml")


def _fsync_file(path: Path) -> None:
    with open(path, "rb") as source:
        os.fsync(source.fileno())


def safe_write_bookmarks(paths, *, transform, operation: str = "update") -> None:
    """对当前 bookmarks.yaml 执行安全写入。

    ``transform(data)`` 在内存中修改已加载结构并返回新结构；本函数负责
    read → modify(transform) → serialize → validate → backup → same-fs temp →
    fsync → atomic replace → final validate → commit/cleanup。
    """
    live = _homepage_bookmarks_path(paths)
    job_dir = _job_dir(paths)
    job_dir.mkdir(parents=True, exist_ok=True)

    # read current
    data = _load(live)

    # modify in memory
    prepared = transform(data)

    # serialize prepared + validate YAML
    serialized = dump_document(prepared)
    _parse_validate(prepared)

    # backup（保留原文件副本到 PIR 持久卷）
    backup_path = job_dir / BACKUP_FILENAME
    shutil.copy2(live, backup_path)
    fault.crash_point(fault.CHECKPOINT_HOMEPAGE_AFTER_BACKUP)

    # journal + manifest：记录操作信息到 PIR 持久卷
    manifest = {
        "operation": operation,
        "source_sha256": _sha256_file(live),
        "backup": BACKUP_FILENAME,
    }
    with open(job_dir / MANIFEST_FILENAME, "w", encoding="utf-8") as target:
        json.dump(manifest, target, ensure_ascii=False, indent=2)
        target.flush()
        os.fsync(target.fileno())
    with open(job_dir / JOURNAL_FILENAME, "w", encoding="utf-8") as target:
        json.dump({"phase": "prepared", "operation": operation}, target, ensure_ascii=False)
        target.flush()
        os.fsync(target.fileno())

    # same-filesystem temp file
    fd, temp_name = tempfile.mkstemp(prefix=".bookmarks-", suffix=".yaml", dir=live.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as target:
            target.write(serialized)
            target.flush()
            os.fsync(target.fileno())
        fault.crash_point(fault.CHECKPOINT_HOMEPAGE_AFTER_TEMP_FSYNC)

        # atomic replace
        fault.crash_point(fault.CHECKPOINT_HOMEPAGE_BEFORE_REPLACE)
        os.replace(temp_path, live)
        fault.crash_point(fault.CHECKPOINT_HOMEPAGE_AFTER_REPLACE)
    finally:
        if temp_path.exists():
            temp_path.unlink()

    # final parse validate（重新读回正式文件）
    try:
        final_data = _load(live)
        _parse_validate(final_data)
    except Exception as error:
        raise SafeWriteError(f"最终验证失败：{error}", code="final_validate_failed") from error

    # commit/cleanup
    fault.crash_point(fault.CHECKPOINT_HOMEPAGE_BEFORE_CLEANUP)
    _mark_committed(job_dir)
    _cleanup(job_dir)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(64 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _mark_committed(job_dir: Path) -> None:
    with open(job_dir / JOURNAL_FILENAME, "w", encoding="utf-8") as target:
        json.dump({"phase": "committed"}, target, ensure_ascii=False)
        target.flush()
        os.fsync(target.fileno())


def _cleanup(job_dir: Path) -> None:
    # 保留 backup/manifest 以备审查；仅清理 journal（已完成写入）
    try:
        (job_dir / JOURNAL_FILENAME).unlink()
    except OSError:
        pass
