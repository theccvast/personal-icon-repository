"""Git 图标业务：删除与两类用户决定（PRD 8.6）。批次 6。

用户操作持 `library_lock(library_id).write()` 全程，与同步发布串行；
DB 变更经 `transactions.transaction` 统一入口，文件清理在事务提交后、
锁内执行。
"""

import logging
import time

from .. import db, errors, thumbnails
from ..config import AppPaths
from ..sync.rwlock import library_lock
from ..transactions import transaction

logger = logging.getLogger(__name__)


def delete_git_icon(paths: AppPaths, library_id: str, icon_id: str) -> None:
    """用户删除 Git 图标（PRD 8.6 用户先删）。

    - 双 alive：逻辑删除——清文件与缩略图，写 `user_deleted` Ignore，
      保留 icon 与 icon_location；
    - 远端先删未决定（deleted/alive）或已带 `preserve_source_deleted`
      Ignore（反悔保留）：彻底删除（`DELETE icon` 级联清理）；
    - 已带 `user_deleted` Ignore：幂等成功；
    - 开放冲突未解决：409。
    """
    file_path = None
    with library_lock(library_id).write():
        with transaction(paths) as conn:
            row = _icon_row(conn, library_id, icon_id)
            if row is None:
                raise errors.ApiError(404, "icon_not_found", "图标不存在")
            if library_id == "upload":
                raise errors.ApiError(
                    400, "unsupported_icon_source", "仅支持删除 Git 图标"
                )
            if _has_open_conflict(conn, library_id, icon_id):
                raise errors.ApiError(
                    409, "conflict_pending",
                    "该图标存在路径复用冲突，请先在待处理中解决",
                )
            if row["ignore_reason"] == "user_deleted":
                return
            if (
                row["ignore_reason"] == "preserve_source_deleted"
                or row["source_status"] == "deleted"
            ):
                # 反悔保留或远端先删未决定：彻底删除（级联清理 Location/Ignore/冲突）
                conn.execute("DELETE FROM icon WHERE icon_id = ?", (icon_id,))
            else:
                # 双 alive：逻辑删除
                conn.execute(
                    "UPDATE icon SET user_status = 'deleted' WHERE icon_id = ?",
                    (icon_id,),
                )
                conn.execute(
                    "INSERT INTO icon_ignore (library_id, source_path,"
                    " source_blob_id, icon_id, reason, created_at)"
                    " VALUES (?, ?, ?, ?, 'user_deleted', ?)",
                    (library_id, row["source_path"], row["source_blob_id"], icon_id,
                     int(time.time())),
                )
            file_path = _icon_file_path(paths, row)
        if file_path is not None:
            _unlink_quiet(file_path)
            thumbnails.remove_thumbnail(paths, icon_id)


def rename_icon(
    paths: AppPaths, library_id: str, icon_id: str, display_name: str
) -> dict:
    """修改展示名称（PRD 8.3.3）。同源重名（COLLATE NOCASE）拒绝 409。

    仅改展示字段，不参与同步/来源匹配；不持 library_lock（发布不读取
    display_name，无竞争资源）。
    """
    with transaction(paths) as conn:
        row = conn.execute(
            "SELECT 1 FROM icon WHERE icon_id = ? AND library_id = ?",
            (icon_id, library_id),
        ).fetchone()
        if row is None:
            raise errors.ApiError(404, "icon_not_found", "图标不存在")
        duplicate = conn.execute(
            "SELECT 1 FROM icon WHERE library_id = ?"
            " AND display_name = ? COLLATE NOCASE AND icon_id != ?",
            (library_id, display_name, icon_id),
        ).fetchone()
        if duplicate is not None:
            raise errors.ApiError(409, "conflict_name_exists", "存在同名图标")
        conn.execute(
            "UPDATE icon SET display_name = ? WHERE icon_id = ?",
            (display_name, icon_id),
        )
    return {"icon_id": icon_id, "display_name": display_name}


def resolve_remote_deleted(
    paths: AppPaths, library_id: str, icon_id: str, action: str
) -> None:
    """远端先删的用户决定（PRD 8.6）。action: keep | delete。"""
    file_path = None
    with library_lock(library_id).write():
        with transaction(paths) as conn:
            row = _icon_row(conn, library_id, icon_id)
            if row is None:
                raise errors.ApiError(404, "icon_not_found", "图标不存在")
            if not (row["source_status"] == "deleted" and row["user_status"] == "alive"):
                raise errors.ApiError(
                    409, "icon_state_conflict", "图标当前状态不允许该操作"
                )
            if action == "keep":
                existing = conn.execute(
                    "SELECT 1 FROM icon_ignore WHERE library_id = ? AND source_path = ?",
                    (library_id, row["source_path"]),
                ).fetchone()
                if existing is None:
                    conn.execute(
                        "INSERT INTO icon_ignore (library_id, source_path,"
                        " source_blob_id, icon_id, reason, created_at)"
                        " VALUES (?, ?, ?, ?, 'preserve_source_deleted', ?)",
                        (library_id, row["source_path"], row["source_blob_id"],
                         icon_id, int(time.time())),
                    )
            elif action == "delete":
                conn.execute("DELETE FROM icon WHERE icon_id = ?", (icon_id,))
                file_path = _icon_file_path(paths, row)
            else:
                raise errors.ApiError(400, "invalid_action", "动作无效")
        if file_path is not None:
            _unlink_quiet(file_path)
            thumbnails.remove_thumbnail(paths, icon_id)


def resolve_conflict(
    paths: AppPaths, conflict_id: int, action: str, *, sync_now=None
) -> str:
    """路径复用冲突的用户决定（PRD 8.6）。action: ignore_new | accept。

    - ignore_new：将 Ignore 的 `source_blob_id` 更新为当前远端 Blob，
      删除冲突记录，后续同步同 Blob 跳过；
    - accept：彻底删除既有 Icon（级联清理 Location/Ignore/冲突）释放路径，
      随后触发一次该 Library 同步，将该路径作为新 Icon Object 导入。
    返回 Library ID。
    """
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT library_id FROM icon_sync_conflict WHERE id = ?", (conflict_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise errors.ApiError(404, "conflict_not_found", "冲突记录不存在")
    library_id = row["library_id"]

    file_path = None
    removed_icon_id = None
    with library_lock(library_id).write():
        with transaction(paths) as conn:
            conflict = conn.execute(
                "SELECT * FROM icon_sync_conflict WHERE id = ?", (conflict_id,)
            ).fetchone()
            if conflict is None:
                raise errors.ApiError(404, "conflict_not_found", "冲突记录不存在")
            if action == "ignore_new":
                conn.execute(
                    "UPDATE icon_ignore SET source_blob_id = ?"
                    " WHERE library_id = ? AND source_path = ?",
                    (conflict["remote_blob_id"], library_id,
                     conflict["source_path"]),
                )
                conn.execute(
                    "DELETE FROM icon_sync_conflict WHERE id = ?", (conflict_id,)
                )
            elif action == "accept":
                icon_row = _icon_row(conn, library_id, conflict["existing_icon_id"])
                if icon_row is not None:
                    file_path = _icon_file_path(paths, icon_row)
                    removed_icon_id = conflict["existing_icon_id"]
                    conn.execute(
                        "DELETE FROM icon WHERE icon_id = ?",
                        (conflict["existing_icon_id"],),
                    )
            else:
                raise errors.ApiError(400, "invalid_action", "动作无效")
        if file_path is not None:
            _unlink_quiet(file_path)
            thumbnails.remove_thumbnail(paths, removed_icon_id)

    if action == "accept" and sync_now is not None:
        try:
            sync_now(library_id)
        except errors.ApiError as error:
            logger.warning(
                "accept 后触发同步失败 library=%s: %s", library_id, error.message
            )
    return library_id


def _icon_row(conn, library_id: str, icon_id: str):
    return conn.execute(
        """SELECT i.icon_id, i.library_id, i.source_status, i.user_status,
                  l.local_path, l.source_path, l.source_blob_id,
                  lib.directory_name, ig.reason AS ignore_reason
           FROM icon i
           JOIN icon_location l
             ON l.icon_id = i.icon_id AND l.library_id = i.library_id
           JOIN library lib ON lib.library_id = i.library_id
           LEFT JOIN icon_ignore ig
             ON ig.library_id = l.library_id AND ig.source_path = l.source_path
           WHERE i.icon_id = ? AND i.library_id = ?""",
        (icon_id, library_id),
    ).fetchone()


def _has_open_conflict(conn, library_id: str, icon_id: str) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM icon_sync_conflict"
            " WHERE library_id = ? AND existing_icon_id = ?",
            (library_id, icon_id),
        ).fetchone()
        is not None
    )


def _icon_file_path(paths: AppPaths, row):
    from ..uploads import common as uploads_common

    return uploads_common.resolve_icon_source_file(paths, row)


def _unlink_quiet(path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError as error:
        logger.warning("删除文件失败 %s: %s", path, error)
