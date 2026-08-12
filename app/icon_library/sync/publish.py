"""发布与恢复（PRD 8.5.3、11.8）。

容器内部临时目录只能用于下载、校验、Hash、缩略图与计划预处理；即将
发布的文件、被替换或删除的旧资源及其恢复清单位于已映射的
`/app/icons/.sync-publish/<job_id>/` 内。manifest 的 `live` 均相对
`/app/icons/`，`staged`/`backup` 均相对 Job 目录。
"""

import hashlib
import json
import logging
import os
import shutil
import tempfile
import time
from pathlib import Path

from .. import db
from ..config import AppPaths
from ..notifications import insert_notification
from ..transactions import transaction
from .rwlock import library_lock

MANIFEST_NAME = "manifest.json"
MANIFEST_VERSION = 1

logger = logging.getLogger(__name__)


def begin_journal(
    conn,
    *,
    operation_kind: str,
    target_library_id: str,
    old_remote_revision,
    new_remote_revision: str,
) -> int:
    """创建 `phase='preparing'` 发布日志，返回 job_id（PRD 11.8）。"""
    cursor = conn.execute(
        "INSERT INTO sync_publish_journal"
        " (phase, operation_kind, target_library_id, old_remote_revision,"
        "  new_remote_revision, created_at)"
        " VALUES ('preparing', ?, ?, ?, ?, ?)",
        (
            operation_kind,
            target_library_id,
            old_remote_revision,
            new_remote_revision,
            int(time.time()),
        ),
    )
    return cursor.lastrowid


def write_manifest(job_dir: Path, manifest: dict) -> str:
    """原子写入 manifest.json 并返回其 SHA-256（PRD 11.8 manifest_sha256）。"""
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


def apply_manifest(
    paths: AppPaths, job_id: int, manifest: dict, *, only_source_paths=None
) -> None:
    """按 manifest 执行文件发布（PRD 8.5.3）。

    replace = 旧文件移入 backup/，staged 新文件移入正式路径；
    remove = 正式文件移入 backup/；create = staged（增量）或直接已写入
    （首次）的正式路径。only_source_paths 提供时，仅发布这些 source_path
    对应的操作（发布时计划校验的过期项跳过）。
    """
    job_dir = paths.sync_publish_dir / str(job_id)
    for directory in manifest.get("created_directories", []):
        (paths.icons_dir / directory).mkdir(parents=True, exist_ok=True)
    for op in manifest["operations"]:
        if (
            only_source_paths is not None
            and op.get("source_path") is not None
            and op["source_path"] not in only_source_paths
        ):
            continue
        live = paths.icons_dir / op["live"]
        action = op["action"]
        if action == "create":
            if op.get("staged"):
                os.replace(job_dir / op["staged"], live)
        elif action == "replace":
            backup = job_dir / op["backup"]
            backup.parent.mkdir(parents=True, exist_ok=True)
            if live.exists():
                os.replace(live, backup)
            os.replace(job_dir / op["staged"], live)
        elif action == "remove":
            backup = job_dir / op["backup"]
            backup.parent.mkdir(parents=True, exist_ok=True)
            if live.exists():
                os.replace(live, backup)
        else:
            raise ValueError(f"未知发布动作：{action}")


def recover_manifest(paths: AppPaths, job_id: int, manifest: dict) -> None:
    """按 manifest 逆序恢复（PRD 8.5.3）。

    - replace/remove：backup 存在则原位还原；backup 缺失但 staged 仍在
      说明该操作尚未执行，保留现状；backup 缺失且 staged 已不存在说明
      新文件已发布但旧内容丢失，抛错作为核心异常；
    - create（含首次同步无 staged）：删除已写入的正式文件。
    任一步失败抛出，由调用方停止该 Library 读取并报告核心异常。
    """
    job_dir = paths.sync_publish_dir / str(job_id)
    for op in reversed(manifest["operations"]):
        live = paths.icons_dir / op["live"]
        action = op["action"]
        backup = job_dir / op["backup"] if op.get("backup") else None
        staged = job_dir / op["staged"] if op.get("staged") else None
        if action in ("replace", "remove"):
            if backup is not None and backup.exists():
                live.parent.mkdir(parents=True, exist_ok=True)
                os.replace(backup, live)
            elif backup is not None:
                if action == "replace" and staged is not None and staged.exists():
                    continue  # 操作尚未执行，live 仍是旧文件
                if action == "remove" and live.exists():
                    continue  # 操作尚未执行，live 未受影响
                raise RuntimeError(f"发布恢复失败：缺少备份文件 {op['live']}")
        elif action == "create":
            live.unlink(missing_ok=True)
        else:
            raise ValueError(f"未知发布动作：{action}")
    for directory in reversed(manifest.get("created_directories", [])):
        _rmdir_quiet(paths.icons_dir / directory)


def cleanup_job(paths: AppPaths, job_id: int) -> None:
    shutil.rmtree(paths.sync_publish_dir / str(job_id), ignore_errors=True)


def _rmdir_quiet(directory: Path) -> None:
    try:
        directory.rmdir()
    except OSError:
        pass


def recover_pending_jobs(paths: AppPaths) -> dict:
    """容器启动时检查未清理发布日志并恢复（PRD 8.5.3、8.8.5）。

    返回 {library_id: 错误摘要}：恢复失败时停止该 Library 的管理与外链
    读取并写入核心异常通知，不猜测修复。
    """
    conn = db.connect(paths)
    try:
        journals = conn.execute(
            "SELECT * FROM sync_publish_journal ORDER BY id"
        ).fetchall()
    finally:
        conn.close()

    failures = {}
    for journal in journals:
        library_id = journal["target_library_id"]
        try:
            _recover_one(paths, journal)
        except Exception as error:
            logger.exception("恢复未完成发布失败 job=%s", journal["id"])
            summary = f"Library 发布恢复失败，已停止该 Library 的读取：{error}"
            failures[library_id] = summary
            with transaction(paths) as conn:
                insert_notification(
                    conn, "core_error", summary, library_id=library_id
                )
    return failures


def _recover_one(paths: AppPaths, journal) -> None:
    job_id = journal["id"]
    library_id = journal["target_library_id"]
    manifest = load_manifest(paths.sync_publish_dir / str(job_id))
    library = _read_library(paths, library_id)

    if library is not None and library["last_remote_revision"] == journal["new_remote_revision"]:
        # 数据库已是新 Revision：保留新资源，只清理残留
        cleanup_job(paths, job_id)
    else:
        if manifest is None:
            raise RuntimeError("发布清单缺失，无法恢复")
        if library is not None:
            # 数据库仍是旧 Revision：恢复旧资源
            recover_manifest(paths, job_id, manifest)
        else:
            # 首次同步中断（library 行尚未创建）：删除已写入文件
            recover_manifest(paths, job_id, manifest)
        cleanup_job(paths, job_id)

    with transaction(paths) as conn:
        conn.execute("DELETE FROM sync_publish_journal WHERE id = ?", (job_id,))


def _read_library(paths: AppPaths, library_id: str):
    conn = db.connect(paths)
    try:
        return conn.execute(
            "SELECT last_remote_revision FROM library WHERE library_id = ?",
            (library_id,),
        ).fetchone()
    finally:
        conn.close()


def activate_journal(paths: AppPaths, job_id: int, manifest: dict) -> None:
    """写入 manifest 并将发布日志流转为 publishing（PRD 11.8）。"""
    manifest_sha = write_manifest(paths.sync_publish_dir / str(job_id), manifest)
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE sync_publish_journal SET phase = 'publishing', manifest_sha256 = ?"
            " WHERE id = ?",
            (manifest_sha, job_id),
        )


def finish_job_quiet(paths: AppPaths, job_id: int, logger) -> None:
    """数据库提交成功后清理 Job 目录与发布日志；失败留待启动恢复（PRD 8.5.3）。"""
    try:
        cleanup_job(paths, job_id)
        with transaction(paths) as conn:
            conn.execute("DELETE FROM sync_publish_journal WHERE id = ?", (job_id,))
    except Exception:
        logger.warning("清理发布 Job 失败，留待启动恢复 job=%s", job_id)


def abort_job(paths: AppPaths, job_id, manifest) -> bool:
    """按 manifest 恢复已发布文件并删除日志；返回恢复是否成功。

    恢复期间的正式资源操作持独占锁（PRD 8.5.3）。
    """
    if job_id is None:
        return True
    try:
        target = manifest.get("library_id") if manifest else None
        if target is not None:
            with library_lock(target).write():
                return _abort_job_locked(paths, job_id, manifest)
        return _abort_job_locked(paths, job_id, manifest)
    except Exception as error:
        logger.exception("发布恢复失败 job=%s", job_id)
        return False


def _abort_job_locked(paths: AppPaths, job_id: int, manifest) -> bool:
    if manifest is not None:
        recover_manifest(paths, job_id, manifest)
    cleanup_job(paths, job_id)
    with transaction(paths) as conn:
        conn.execute("DELETE FROM sync_publish_journal WHERE id = ?", (job_id,))
    return True


def report_core_error(paths: AppPaths, library_id) -> None:
    summary = "Library 发布恢复失败，已停止该 Library 的读取"
    if library_id is not None:
        summary += f"（{library_id}）"
    with transaction(paths) as conn:
        insert_notification(conn, "core_error", summary, library_id=library_id)
