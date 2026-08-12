"""首次/增量同步编排（PRD 8.5.2、8.5.3）。

流程概览：ls-remote 取 Revision → 临时目录 partial clone → 目录树与 DB
对比生成计划 → 按需下载 blob 并校验/Hash/生成缩略图 → journal+manifest
发布 → 单一 SQLite 事务提交对象与基线 → 清理。失败按 manifest 恢复。
下载校验、staged 构建、记录写入、冲突处理分别见 download/staging/
records/conflicts；发布与恢复生命周期见 publish。
"""

import json
import logging
import shutil
import tempfile
import threading
import time
import traceback
from pathlib import Path

from .. import db, thumbnails
from ..config import AppPaths
from ..libraries.git_url import repo_name
from ..libraries.identity import IDENTITY_FILE_NAME, write_identity_file
from ..libraries.registry import (
    derive_directory_name,
    unique_directory_name,
)
from ..names import is_allowed_format
from ..notifications import insert_notification
from ..transactions import transaction
from . import publish
from .conflicts import handle_conflicts, validate_plan_locked
from .download import download_and_validate
from .git import (
    GitCommandError,
    SyncCancelled,
    clone_partial,
    list_top_level_dirs,
    parse_tree,
    resolve_default_branch,
    resolve_revision,
)
from .plan import build_plan, plan_has_changes
from .records import (
    insert_icon,
    insert_sync_record,
    record_processed_no_publish,
    record_success_no_change,
    write_terminal_record,
)
from .rwlock import library_lock
from .staging import build_staged_ops, move_to_live, thumbnail_to_live


_PUBLISH_LOCK = threading.Lock()
"""进程内全局发布锁：不同 Library 的最终数据库提交事务串行（单写入秩序）。"""

logger = logging.getLogger(__name__)


class SyncError(RuntimeError):
    """同步业务失败（错误码 + 用户可读摘要）。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def _in_sync_dirs(source_path: str, sync_dirs: list[str] | None) -> bool:
    """同步范围判定：顶层目录在 sync_dirs 内；空/None 表示不限范围。

    仓库根目录顶层散文件（路径不含 `/`）顶层段即文件名，不在目录集合中，
    因此一律不收录（决策记录：Library 同步目录选择）。
    """
    if not sync_dirs:
        return True
    return source_path.split("/", 1)[0] in sync_dirs


def list_remote_top_dirs(source_url: str, branch: str | None = None) -> tuple[str, list[str]]:
    """读取远端仓库顶层目录（只读元数据，不下载文件内容）。

    返回 (实际分支, 顶层目录名列表)；失败抛 GitCommandError。
    """
    temp_root = Path(tempfile.mkdtemp(prefix="icon-remote-dirs-"))
    try:
        if not branch:
            branch = resolve_default_branch(source_url)
        revision = resolve_revision(source_url, branch)
        repo_dir = temp_root / "repo.git"
        clone_partial(source_url, branch, repo_dir)
        return branch, list_top_level_dirs(repo_dir, revision)
    finally:
        _cleanup_temp(temp_root)


def run_initial_sync(
    paths: AppPaths,
    cancel_event,
    *,
    library_id: str,
    source_url: str,
    branch,
    auto_sync_enabled: int,
    started_at: int,
    set_phase=None,
    sync_dirs: list[str] | None = None,
) -> dict:
    """首次同步：成功后把预分配行更新为 ready，建立目录/图标/首个 success 记录。

    `library_id` 为添加时预分配的 Library 行（PRD 8.1.1）；`sync_dirs` 为
    用户勾选的顶层目录集合（API 层强制至少选择一个，此处仅保持引擎兼容）。
    失败保留预分配行并写 failed `sync_record` 与 `sync_failed` 通知。
    """
    temp_root = None
    job_id = None
    manifest = None
    committed = False
    try:
        temp_root = Path(tempfile.mkdtemp(prefix="icon-sync-"))
        if set_phase:
            set_phase("resolving")
        if not branch:
            branch = resolve_default_branch(source_url, cancel_event=cancel_event)
        revision = resolve_revision(source_url, branch, cancel_event=cancel_event)
        if set_phase:
            set_phase("cloning")
        repo_dir = temp_root / "repo.git"
        clone_partial(source_url, branch, repo_dir, cancel_event=cancel_event)
        if set_phase:
            set_phase("parsing")
        entries = parse_tree(repo_dir, revision, cancel_event=cancel_event)
        if any(entry["source_path"] == IDENTITY_FILE_NAME for entry in entries):
            raise SyncError(
                "library_identity_conflict",
                "远端仓库根目录已包含保留身份文件，拒绝添加",
            )
        icons = [
            entry for entry in entries
            if is_allowed_format(entry["source_path"])
            and _in_sync_dirs(entry["source_path"], sync_dirs)
        ]
        if not icons:
            raise SyncError("sync_no_icons", "仓库中未发现有效图标文件")

        if set_phase:
            set_phase("downloading")
        blob_map = download_and_validate(
            paths, repo_dir, icons, temp_root / "blobs", cancel_event
        )
        validated = [entry for entry in icons if entry["blob_id"] in blob_map]
        if not validated:
            raise SyncError("sync_no_icons", "仓库中未发现有效图标文件")

        directory_name = unique_directory_name(
            paths, derive_directory_name(repo_name(source_url))
        )
        original_name = repo_name(source_url)
        icon_ids = _generate_icon_ids(paths, len(validated))
        for entry, icon_id in zip(validated, icon_ids):
            entry["icon_id"] = icon_id
            entry["temp_path"] = blob_map[entry["blob_id"]]["temp_path"]
            entry["content_hash"] = blob_map[entry["blob_id"]]["content_hash"]

        live_root = f"libraries/{directory_name}"
        ops = []
        for item in validated:
            ops.append({"action": "create", "live": f"{live_root}/{item['source_path']}"})
        ops.append({"action": "create", "live": f"{live_root}/{IDENTITY_FILE_NAME}"})
        created_directories = _parent_directories(
            [f"{live_root}/{item['source_path']}" for item in validated]
        )

        if set_phase:
            set_phase("publishing")
        with transaction(paths) as conn:
            job_id = publish.begin_journal(
                conn,
                operation_kind="initial",
                target_library_id=library_id,
                old_remote_revision=None,
                new_remote_revision=revision,
            )
        manifest = {
            "version": 1,
            "library_id": library_id,
            "operation_kind": "initial",
            "old_remote_revision": None,
            "new_remote_revision": revision,
            "created_directories": created_directories,
            "operations": ops,
        }
        publish.activate_journal(paths, job_id, manifest)

        # 直接写入正式目录与缩略图，identity file 最后写入（PRD 8.5.3）；
        # 正式资源切换与数据库提交期间持独占锁（PRD 8.5.3）
        with library_lock(library_id).write():
            for item in validated:
                move_to_live(paths, item["temp_path"], f"{live_root}/{item['source_path']}")
            for item in validated:
                thumbnail_to_live(
                    paths, item["icon_id"], f"{live_root}/{item['source_path']}"
                )
            write_identity_file(
                paths.icons_dir / live_root, library_id, original_name, source_url
            )

            now = int(time.time())
            with _PUBLISH_LOCK, transaction(paths) as conn:
                conn.execute(
                    "UPDATE library SET directory_name = ?, tracked_branch = ?,"
                    " last_remote_revision = ?, last_sync_attempt_at = ?,"
                    " last_successful_sync_at = ?, auto_sync_enabled = ?,"
                    " sync_dirs = ?, last_synced_dirs = ?, sync_status = 'ready'"
                    " WHERE library_id = ?",
                    (
                        directory_name,
                        branch,
                        revision,
                        started_at,
                        now,
                        auto_sync_enabled,
                        json.dumps(sync_dirs or []),
                        json.dumps(sync_dirs or []),
                        library_id,
                    ),
                )
                for item in validated:
                    insert_icon(conn, library_id, item)
                insert_sync_record(
                    conn,
                    library_id=library_id,
                    trigger="manual",
                    status="success",
                    started_at=started_at,
                    finished_at=now,
                    observed_remote_revision=revision,
                    added=len(validated),
                    modified=0,
                    deleted=0,
                )

        committed = True
        publish.finish_job_quiet(paths, job_id, logger)
        job_id = None
        return {
            "status": "success",
            "library_id": library_id,
            "changed": True,
            "added": len(validated),
            "modified": 0,
            "deleted": 0,
        }
    except SyncCancelled:
        if not committed:
            publish.abort_job(paths, job_id, manifest)
            write_terminal_record(
                paths, library_id, "cancelled", started_at, None,
                "同步已取消", "manual",
            )
        _cleanup_temp(temp_root)
        raise
    except Exception as error:
        if committed:
            raise _to_sync_error(error)
        recovery_ok = publish.abort_job(paths, job_id, manifest)
        _cleanup_temp(temp_root)
        if recovery_ok:
            _code, message = _error_parts(error)
            detail = traceback.format_exc()
            write_terminal_record(
                paths, library_id, "failed", started_at, None, message,
                "manual", detail=detail,
            )
            with transaction(paths) as conn:
                insert_notification(
                    conn, "sync_failed", message,
                    library_id=library_id, detail=detail,
                )
        else:
            publish.report_core_error(paths, library_id)
        raise _to_sync_error(error)
    finally:
        _cleanup_temp(temp_root)


def run_incremental_sync(
    paths: AppPaths,
    cancel_event,
    *,
    library_id: str,
    trigger: str,
    started_at: int,
    set_phase=None,
) -> dict:
    """增量同步：ls-remote 无变化即结束，变化后按计划发布（PRD 8.5.2）。"""
    temp_root = None
    job_id = None
    manifest = None
    committed = False
    try:
        if set_phase:
            set_phase("resolving")
        library = _read_library(paths, library_id)
        if library is None:
            raise SyncError("sync_library_missing", "Library 不存在")
        revision = resolve_revision(
            library["source_url"], library["tracked_branch"], cancel_event=cancel_event
        )
        sync_dirs = _library_sync_dirs(library)
        if (
            revision == library["last_remote_revision"]
            and sync_dirs == _parse_dirs(library["last_synced_dirs"])
        ):
            record_success_no_change(
                paths, library_id, revision, started_at, trigger
            )
            return {"status": "success", "changed": False, "added": 0, "modified": 0, "deleted": 0}

        temp_root = Path(tempfile.mkdtemp(prefix="icon-sync-"))
        if set_phase:
            set_phase("cloning")
        repo_dir = temp_root / "repo.git"
        clone_partial(
            library["source_url"], library["tracked_branch"], repo_dir,
            cancel_event=cancel_event,
        )
        if set_phase:
            set_phase("parsing")
        entries = parse_tree(repo_dir, revision, cancel_event=cancel_event)
        icons = [
            entry for entry in entries
            if is_allowed_format(entry["source_path"])
            and _in_sync_dirs(entry["source_path"], sync_dirs)
        ]

        # 计划生成持 read 锁：保证与开放冲突/状态读取一致性（PRD 8.6 串行）
        with library_lock(library_id).read():
            conn = db.connect(paths)
            try:
                plan = build_plan(conn, library_id, icons, revision)
            finally:
                conn.close()

        if plan["conflicts"]:
            # 冲突分支：在下载 Blob 与发布任何资源前停止（PRD 8.6）
            handle_conflicts(paths, library_id, plan, revision, started_at, trigger)
            return {"status": "conflict", "changed": False, "added": 0, "modified": 0, "deleted": 0}

        if not plan_has_changes(plan):
            record_processed_no_publish(
                paths, library_id, revision, started_at, trigger,
                sync_dirs=sync_dirs,
            )
            return {"status": "success", "changed": False, "added": 0, "modified": 0, "deleted": 0}

        pending = plan["create"] + plan["replace"]
        if set_phase:
            set_phase("downloading")
        blob_map = download_and_validate(
            paths, repo_dir, pending, temp_root / "blobs", cancel_event
        )
        published = [entry for entry in pending if entry["blob_id"] in blob_map]
        if (
            not published
            and not plan["migrate"]
            and not plan["remote_deleted"]
            and not plan["ignore_restores"]
            and not plan["conflict_stale"]
        ):
            record_processed_no_publish(
                paths, library_id, revision, started_at, trigger,
                sync_dirs=sync_dirs,
            )
            return {"status": "success", "changed": False, "added": 0, "modified": 0, "deleted": 0}

        new_icon_ids = _generate_icon_ids(paths, len(plan["create"]))
        for entry, icon_id in zip(plan["create"], new_icon_ids):
            entry["icon_id"] = icon_id
        create_paths = {entry["source_path"] for entry in plan["create"]}

        if set_phase:
            set_phase("publishing")
        with transaction(paths) as conn:
            job_id = publish.begin_journal(
                conn,
                operation_kind="incremental",
                target_library_id=library_id,
                old_remote_revision=library["last_remote_revision"],
                new_remote_revision=revision,
            )
        job_dir = paths.sync_publish_dir / str(job_id)
        ops, staged = build_staged_ops(
            paths, job_dir, library, plan, blob_map, create_paths, cancel_event
        )
        manifest = {
            "version": 1,
            "library_id": library_id,
            "operation_kind": "incremental",
            "old_remote_revision": library["last_remote_revision"],
            "new_remote_revision": revision,
            "created_directories": _parent_directories(
                [f"libraries/{library['directory_name']}/{entry['source_path']}"
                 for entry in published]
                + [
                    f"libraries/{library['directory_name']}/{item['new_source_path']}"
                    for item in plan["migrate"]
                ]
            ),
            "operations": ops,
        }
        publish.activate_journal(paths, job_id, manifest)
        with library_lock(library_id).write():
            # 发布时计划校验：write 锁内复核前提，过期项跳过（PRD 8.6 串行）
            conn_check = db.connect(paths)
            try:
                valid = validate_plan_locked(conn_check, library_id, plan)
            finally:
                conn_check.close()
            publish_paths = {
                entry["source_path"]
                for entry in valid["create"] + valid["replace"]
                if entry["blob_id"] in blob_map
            }
            publish_paths.update(
                path
                for item in valid["migrate"]
                for path in (item["old_source_path"], item["new_source_path"])
            )
            publish.apply_manifest(
                paths, job_id, manifest, only_source_paths=publish_paths
            )

            now = int(time.time())
            with _PUBLISH_LOCK, transaction(paths) as conn:
                for entry in valid["create"]:
                    if entry["blob_id"] not in blob_map:
                        continue
                    item = {
                        **entry,
                        "content_hash": blob_map[entry["blob_id"]]["content_hash"],
                    }
                    insert_icon(conn, library_id, item)
                for entry in valid["replace"]:
                    if entry["blob_id"] not in blob_map:
                        continue
                    conn.execute(
                        "UPDATE icon SET content_hash = ? WHERE icon_id = ?",
                        (blob_map[entry["blob_id"]]["content_hash"], entry["icon_id"]),
                    )
                    conn.execute(
                        "UPDATE icon_location SET source_blob_id = ?"
                        " WHERE library_id = ? AND local_path = ?",
                        (entry["blob_id"], library_id, entry["local_path"]),
                    )
                for item in valid["migrate"]:
                    conn.execute(
                        "UPDATE icon_location SET source_path = ?, local_path = ?"
                        " WHERE library_id = ? AND icon_id = ?",
                        (item["new_source_path"], item["new_source_path"],
                         library_id, item["icon_id"]),
                    )
                for source_path in valid["remote_deleted"]:
                    conn.execute(
                        "UPDATE icon SET source_status = 'deleted' WHERE icon_id ="
                        " (SELECT icon_id FROM icon_location"
                        "  WHERE library_id = ? AND source_path = ?)",
                        (library_id, source_path),
                    )
                for item in valid["ignore_restores"]:
                    conn.execute(
                        "UPDATE icon SET source_status = 'alive' WHERE icon_id = ?",
                        (item["icon_id"],),
                    )
                    conn.execute(
                        "DELETE FROM icon_ignore WHERE library_id = ? AND source_path = ?",
                        (library_id, item["source_path"]),
                    )
                    if item["conflict_id"] is not None:
                        conn.execute(
                            "DELETE FROM icon_sync_conflict WHERE id = ?",
                            (item["conflict_id"],),
                        )
                for source_path in valid["conflict_stale"]:
                    conn.execute(
                        "DELETE FROM icon_sync_conflict WHERE library_id = ? AND source_path = ?",
                        (library_id, source_path),
                    )
                conn.execute(
                    "UPDATE library SET last_remote_revision = ?,"
                    " last_successful_sync_at = ?, last_synced_dirs = ?"
                    " WHERE library_id = ?",
                    (revision, now, json.dumps(sync_dirs or []), library_id),
                )
                insert_sync_record(
                    conn,
                    library_id=library_id,
                    trigger=trigger,
                    status="success",
                    started_at=started_at,
                    finished_at=now,
                    observed_remote_revision=revision,
                    added=len([e for e in valid["create"] if e["blob_id"] in blob_map]),
                    modified=len([e for e in valid["replace"] if e["blob_id"] in blob_map])
                             + len(valid["migrate"]),
                    deleted=len(valid["remote_deleted"]),
                )

        committed = True
        publish.finish_job_quiet(paths, job_id, logger)
        job_id = None
        for item in staged:
            if not item["thumbnail_ok"]:
                thumbnails.request_rebuild(
                    paths, item["icon_id"], item["live_icon_path"]
                )
        return {
            "status": "success",
            "changed": True,
            "added": len([e for e in valid["create"] if e["blob_id"] in blob_map]),
            "modified": len([e for e in valid["replace"] if e["blob_id"] in blob_map])
                       + len(valid["migrate"]),
            "deleted": len(valid["remote_deleted"]),
        }
    except SyncCancelled:
        if not committed:
            publish.abort_job(paths, job_id, manifest)
            if job_id is not None:
                write_terminal_record(
                    paths, library_id, "cancelled", started_at, None, "同步已取消", trigger
                )
        _cleanup_temp(temp_root)
        raise
    except Exception as error:
        if not committed:
            recovery_ok = publish.abort_job(paths, job_id, manifest)
            if recovery_ok:
                _code, message = _error_parts(error)
                detail = traceback.format_exc()
                write_terminal_record(
                    paths, library_id, "failed", started_at, None, message, trigger,
                    detail=detail,
                )
                with transaction(paths) as conn:
                    insert_notification(
                        conn, "sync_failed", message,
                        library_id=library_id, detail=detail,
                    )
            else:
                publish.report_core_error(paths, library_id)
        _cleanup_temp(temp_root)
        raise _to_sync_error(error)
    finally:
        _cleanup_temp(temp_root)


def _generate_library_id(paths) -> str:
    conn = db.connect(paths)
    try:
        existing = {
            row["library_id"]
            for row in conn.execute("SELECT library_id FROM library")
        }
    finally:
        conn.close()
    from ..ids import generate_library_id

    return generate_library_id(existing)


def _generate_icon_ids(paths, count) -> list[str]:
    conn = db.connect(paths)
    try:
        existing = {
            row["icon_id"] for row in conn.execute("SELECT icon_id FROM icon")
        }
    finally:
        conn.close()
    from ..ids import generate_icon_id

    return [generate_icon_id(existing) for _ in range(count)]


def _read_library(paths, library_id):
    conn = db.connect(paths)
    try:
        return conn.execute(
            "SELECT * FROM library WHERE library_id = ?", (library_id,)
        ).fetchone()
    finally:
        conn.close()


def _parse_dirs(value) -> list[str]:
    """解析 library 行目录 JSON（sync_dirs / last_synced_dirs）；异常按空列表。"""
    try:
        parsed = json.loads(value or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(parsed, list):
        return []
    return [item for item in parsed if isinstance(item, str) and item]


def _library_sync_dirs(library) -> list[str]:
    """读取 library 行当前同步目录范围。"""
    return _parse_dirs(library["sync_dirs"])


def _parent_directories(paths: list[str]) -> list[str]:
    directories = set()
    for relative in paths:
        parent = str(Path(relative).parent)
        while parent and parent != ".":
            directories.add(parent)
            parent = str(Path(parent).parent)
    return sorted(directories)


def _to_sync_error(error) -> SyncError:
    if isinstance(error, SyncError):
        return error
    if isinstance(error, GitCommandError):
        return SyncError(error.code, error.message)
    return SyncError("sync_failed", f"{type(error).__name__}: {error}")


def _error_parts(error) -> tuple[str, str]:
    if isinstance(error, GitCommandError):
        return error.code, error.message
    if isinstance(error, SyncError):
        return error.code, error.message
    return "sync_failed", f"{type(error).__name__}: {error}"


def _cleanup_temp(temp_root) -> None:
    if temp_root is not None:
        shutil.rmtree(temp_root, ignore_errors=True)
