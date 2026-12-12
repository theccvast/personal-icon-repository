"""Local Icon Publish 执行器（E-005~E-008）。

同一 Icon Asset 写边界：create / overwrite / permanent_delete / rename
共享 icon_asset_writer 锁。文件切换与 final SQLite 变更严格分离，
final SQLite 变更与 journal→committed 必须在同一事务内完成（E-005）。
"""

import shutil
from pathlib import Path

from .. import db, fault
from ..config import AppPaths
from ..filenames import find_icon_id_by_filename
from ..icons.storage import formal_path
from ..names import is_allowed_format
from ..search import fts
from ..thumbnails import thumbnail_path
from ..transactions import transaction
from .journal import activate_publish, begin_publish, delete_journal, mark_committed
from .manifest import (
    MANIFEST_VERSION,
    apply_file_ops,
    cleanup_job,
    recover_file_ops,
    write_manifest,
)
from .writer import icon_asset_writer


def _job_dir(paths: AppPaths, job_id: int) -> Path:
    return paths.publish_dir / str(job_id)


def _live_abs(paths: AppPaths, icon_id: str, filename: str) -> Path:
    return formal_path(paths, {"icon_id": icon_id, "filename": filename})


def _rel_icons_dir(paths: AppPaths, path: Path) -> str:
    return str(path.relative_to(paths.icons_dir))


def _stage_content(job_dir: Path, filename: str, source: Path) -> Path:
    staged = job_dir / "staged" / filename
    staged.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(staged))
    return staged


def _read_icon(paths: AppPaths, icon_id: str):
    conn = db.connect(paths)
    try:
        row = conn.execute("SELECT * FROM icon WHERE icon_id = ?", (icon_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise ValueError(f"图标不存在:{icon_id}")
    return row


def _journal_phase(paths: AppPaths, job_id: int):
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT phase FROM local_publish_journal WHERE id = ?", (job_id,)
        ).fetchone()
        return row["phase"] if row else None
    finally:
        conn.close()


def _run_publish(paths: AppPaths, job_id: int, prepare_fn, commit_fn) -> dict:
    job_dir = _job_dir(paths, job_id)
    manifest = None
    fault.crash_point(fault.CHECKPOINT_JOURNAL_CREATED)
    try:
        manifest = prepare_fn(paths, job_dir)
        manifest_sha = write_manifest(job_dir, manifest)
        fault.crash_point(fault.CHECKPOINT_MANIFEST_WRITTEN)
        activate_publish(paths, job_id, manifest_sha)
        apply_file_ops(paths, job_dir, manifest)
        fault.crash_point(fault.CHECKPOINT_SQLITE_BEFORE_COMMIT)
        commit_fn(paths, job_id, manifest)
        fault.crash_point(fault.CHECKPOINT_SQLITE_AFTER_COMMIT)
    except fault.CrashInjected:
        raise
    except BaseException:
        _recover_publish_failure(paths, job_id, job_dir, manifest)
        raise
    _cleanup_after_commit(paths, job_id)
    return manifest


def _recover_publish_failure(paths: AppPaths, job_id: int, job_dir: Path, manifest) -> None:
    if manifest is not None and _journal_phase(paths, job_id) == "publishing":
        recover_file_ops(paths, job_dir, manifest)
    cleanup_job(job_dir)
    delete_journal(paths, job_id)


def _cleanup_after_commit(paths: AppPaths, job_id: int) -> None:
    try:
        cleanup_job(_job_dir(paths, job_id))
        fault.crash_point(fault.CHECKPOINT_CLEANUP_BEFORE_DELETE_JOURNAL)
        delete_journal(paths, job_id)
    except fault.CrashInjected:
        raise
    except Exception:
        # committed 状态：保留残留清理上下文，交由下次启动 recovery 处理
        pass


@icon_asset_writer
def publish_create(
    paths: AppPaths,
    *,
    icon_id: str,
    source_id: str,
    filename: str,
    content_hash: str,
    source_url=None,
    staged_source: Path,
) -> str:
    if find_icon_id_by_filename(paths, filename) is not None:
        raise ValueError(f"文件名已存在：{filename}")
    if not is_allowed_format(filename):
        raise ValueError(f"不支持的文件格式：{filename}")
    job_id = begin_publish(paths, operation="create", target_icon_id=icon_id)

    def prepare(paths, job_dir):
        staged = _stage_content(job_dir, filename, staged_source)
        live = _live_abs(paths, icon_id, filename)
        return {
            "version": MANIFEST_VERSION,
            "operation": "create",
            "target_icon_id": icon_id,
            "filename": filename,
            "live": _rel_icons_dir(paths, live),
            "staged": str(staged.relative_to(job_dir)),
        }

    def commit(paths, job_id, manifest):
        with transaction(paths) as conn:
            conn.execute(
                "INSERT INTO icon"
                " (icon_id, source_id, filename, content_hash, source_url, status, file_status)"
                " VALUES (?, ?, ?, ?, ?, 'active', 'available')",
                (icon_id, source_id, filename, content_hash, source_url),
            )
            fts.upsert_index(
                conn, icon_id=icon_id, filename=filename, source_url=source_url
            )
            mark_committed(conn, job_id)

    _run_publish(paths, job_id, prepare, commit)
    return icon_id


@icon_asset_writer
def publish_overwrite(
    paths: AppPaths,
    *,
    icon_id: str,
    source_id: str,
    content_hash: str,
    source_url=None,
    staged_source: Path,
    new_filename: str | None = None,
) -> str:
    """原子替换内容与来源；可选同时改名，统一纳入同一 Journal / Manifest。"""
    row = _read_icon(paths, icon_id)
    old_filename = row["filename"]
    filename = old_filename if new_filename is None else new_filename
    if not is_allowed_format(filename):
        raise ValueError(f"不支持的文件格式：{filename}")
    renaming = filename != old_filename
    if renaming:
        if find_icon_id_by_filename(paths, filename, exclude_icon_id=icon_id) is not None:
            raise ValueError(f"文件名已存在：{filename}")
        target_live = _live_abs(paths, icon_id, filename)
        if target_live.exists():
            raise ValueError(f"目标文件已存在：{filename}")

    job_id = begin_publish(paths, operation="overwrite", target_icon_id=icon_id)

    def prepare(paths, job_dir):
        old_live = _live_abs(paths, icon_id, old_filename)
        live = _live_abs(paths, icon_id, filename)
        had_old_live = old_live.is_file()
        # 重命名目标必须在 Publish 开始时不存在，避免覆盖未登记的未知文件。
        if renaming and live.exists():
            raise ValueError(f"目标文件已存在：{filename}")
        staged = _stage_content(job_dir, filename, staged_source)
        manifest = {
            "version": MANIFEST_VERSION,
            "operation": "overwrite",
            "target_icon_id": icon_id,
            "filename": filename,
            "live": _rel_icons_dir(paths, live),
            "staged": str(staged.relative_to(job_dir)),
            "backup": f"backup/{old_filename}",
            "had_old_live": had_old_live,
        }
        if renaming:
            manifest["old_live"] = _rel_icons_dir(paths, old_live)
        return manifest

    def commit(paths, job_id, manifest):
        with transaction(paths) as conn:
            conn.execute(
                "UPDATE icon SET filename = ?, content_hash = ?, source_url = ?, source_id = ? WHERE icon_id = ?",
                (filename, content_hash, source_url, source_id, icon_id),
            )
            fts.upsert_index(
                conn, icon_id=icon_id, filename=filename, source_url=source_url
            )
            mark_committed(conn, job_id)

    _run_publish(paths, job_id, prepare, commit)
    return icon_id

def publish_permanent_delete(paths: AppPaths, *, icon_id: str) -> str:
    row = _read_icon(paths, icon_id)
    filename = row["filename"]
    job_id = begin_publish(paths, operation="permanent_delete", target_icon_id=icon_id)

    def prepare(paths, job_dir):
        live = _live_abs(paths, icon_id, filename)
        manifest = {
            "version": MANIFEST_VERSION,
            "operation": "permanent_delete",
            "target_icon_id": icon_id,
            "filename": filename,
            "live": _rel_icons_dir(paths, live),
            "backup": f"backup/{filename}",
        }
        thumb = thumbnail_path(paths, icon_id)
        if thumb.exists():
            manifest["thumbnail_live"] = str(thumb.relative_to(paths.thumbnails_dir))
            manifest["thumbnail_backup"] = f"backup/{thumb.name}"
        return manifest

    def commit(paths, job_id, manifest):
        with transaction(paths) as conn:
            conn.execute("DELETE FROM icon WHERE icon_id = ?", (icon_id,))
            fts.remove_index(conn, icon_id)
            mark_committed(conn, job_id)

    _run_publish(paths, job_id, prepare, commit)
    return icon_id


@icon_asset_writer
def publish_rename(paths: AppPaths, *, icon_id: str, new_filename: str) -> str:
    row = _read_icon(paths, icon_id)
    old_filename = row["filename"]
    if old_filename == new_filename:
        return icon_id
    if not is_allowed_format(new_filename):
        raise ValueError(f"不支持的文件格式：{new_filename}")
    if find_icon_id_by_filename(paths, new_filename, exclude_icon_id=icon_id) is not None:
        raise ValueError(f"文件名已存在：{new_filename}")
    job_id = begin_publish(paths, operation="rename", target_icon_id=icon_id)

    def prepare(paths, job_dir):
        old_live = _live_abs(paths, icon_id, old_filename)
        live = _live_abs(paths, icon_id, new_filename)
        return {
            "version": MANIFEST_VERSION,
            "operation": "rename",
            "target_icon_id": icon_id,
            "filename": new_filename,
            "live": _rel_icons_dir(paths, live),
            "old_live": _rel_icons_dir(paths, old_live),
        }

    def commit(paths, job_id, manifest):
        with transaction(paths) as conn:
            conn.execute(
                "UPDATE icon SET filename = ? WHERE icon_id = ?",
                (new_filename, icon_id),
            )
            fts.upsert_index(
                conn,
                icon_id=icon_id,
                filename=new_filename,
                source_url=row["source_url"],
            )
            mark_committed(conn, job_id)

    _run_publish(paths, job_id, prepare, commit)
    return icon_id
