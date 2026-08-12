"""同步计划生成（PRD 8.5.2 步骤 3-4、8.6）。

以远端目录树与 SQLite 中保存的来源路径、Blob ID、状态和 Ignore 记录
对比生成同步计划；未变更、已明确忽略或已匹配 Ignore 规则的文件不下载。
批次 6 扩展：Ignore 规则 5/6（恢复、路径复用冲突）、开放冲突实时判定、
冲突记录清理（stale / Blob 还原）。
"""

from pathlib import Path

from ..names import derived_format
from .git import GitCommandError


def build_plan(conn, library_id: str, entries: list[dict], remote_revision: str) -> dict:
    """生成同步计划。

    返回 {"create", "replace", "migrate", "remote_deleted", "conflicts",
          "conflict_stale", "ignore_restores"}。
    - create：远端新路径（无本地 Location），下载并新建 Icon Object；
    - replace：同路径新 Blob、对象双 alive 且无 Ignore，保留 icon_id 更新内容；
    - remote_deleted：本地存在、远端树缺失且双 alive 无 Ignore，置
      source_status='deleted'（保留本地文件与记录，批次 6 处理用户决定）；
    - conflicts：带 Ignore 且远端同路径不同 Blob，本次同步停止（规则 6）；
    - conflict_stale：应删除的开放冲突记录（远端路径消失、或 Blob 还原后
      当前已非冲突状态）；
    - ignore_restores：preserve_source_deleted Ignore 且远端同 Blob，
      恢复 source_status='alive' 并删除 Ignore（规则 5）；
    - migrate：一对一正确路径迁移（旧路径消失且恰有一个新路径同文件名、
      同格式、同 Blob），原地更新 Location 保留 icon_id（PRD 11.4、8.6）。
    """
    tree_by_path = {entry["source_path"]: entry for entry in entries}
    locations = conn.execute(
        """SELECT l.local_path, l.source_path, l.source_blob_id, l.icon_id,
                  i.original_name, i.source_status, i.user_status,
                  ig.reason AS ignore_reason,
                  ig.source_blob_id AS ignore_blob_id
           FROM icon_location l
           JOIN icon i ON i.icon_id = l.icon_id AND i.library_id = l.library_id
           LEFT JOIN icon_ignore ig
             ON ig.library_id = l.library_id AND ig.source_path = l.source_path
           WHERE l.library_id = ?""",
        (library_id,),
    ).fetchall()
    by_path = {row["source_path"]: row for row in locations}

    open_conflicts = {
        row["source_path"]: row
        for row in conn.execute(
            "SELECT id, source_path FROM icon_sync_conflict WHERE library_id = ?",
            (library_id,),
        ).fetchall()
    }

    create = []
    replace = []
    conflicts = []
    ignore_restores = []
    conflict_stale = []

    for entry in entries:
        row = by_path.get(entry["source_path"])
        if row is None:
            # 新路径不可能携带 Ignore（Ignore 外键要求路径已存在），直接创建
            create.append(entry)
            continue
        # 匹配 Blob：带 Ignore 时以 Ignore 记录为准（ignore_new 后两者不同）
        match_blob = (
            row["ignore_blob_id"]
            if row["ignore_reason"] is not None
            else row["source_blob_id"]
        )
        if match_blob == entry["blob_id"]:
            # 同 Blob：preserve 恢复；user_deleted 或非双 alive 一律跳过
            if row["ignore_reason"] == "preserve_source_deleted":
                ignore_restores.append(
                    {
                        "source_path": row["source_path"],
                        "icon_id": row["icon_id"],
                        "conflict_id": _open_conflict_id(open_conflicts, row["source_path"]),
                    }
                )
                if row["source_path"] in open_conflicts:
                    conflict_stale.append(row["source_path"])
            elif row["ignore_reason"] == "user_deleted" and row["source_path"] in open_conflicts:
                # 远端 Blob 还原：冲突已解除，删除冲突记录，user_deleted 仍跳过
                conflict_stale.append(row["source_path"])
            continue
        if row["ignore_reason"] is not None:
            # 带 Ignore 且不同 Blob：路径复用冲突（规则 6）
            conflicts.append(
                {
                    "source_path": row["source_path"],
                    "existing_icon_id": row["icon_id"],
                    "existing_source_blob_id": row["source_blob_id"],
                    "remote_blob_id": entry["blob_id"],
                    "kind": (
                        "reused_after_user_deleted"
                        if row["ignore_reason"] == "user_deleted"
                        else "reused_after_preserve"
                    ),
                    "remote_revision": remote_revision,
                    "conflict_id": _open_conflict_id(open_conflicts, row["source_path"]),
                }
            )
            continue
        if row["source_status"] != "alive" or row["user_status"] != "alive":
            # 非双 alive 且无 Ignore：等用户决定，不 replace、不冲突
            continue
        replace.append(
            {
                **entry,
                "icon_id": row["icon_id"],
                "original_name": row["original_name"],
                "local_path": row["local_path"],
            }
        )

    remote_deleted = []
    for source_path, row in by_path.items():
        if source_path in tree_by_path:
            continue
        if row["source_status"] != "alive" or row["user_status"] != "alive":
            continue
        if row["ignore_reason"] is not None:
            continue
        remote_deleted.append(source_path)

    # 开放冲突路径从远端消失：清理冲突记录
    for source_path in open_conflicts:
        if source_path not in tree_by_path and source_path not in conflict_stale:
            conflict_stale.append(source_path)

    # 一对一正确路径迁移（PRD 11.4、8.6）：从 create / remote_deleted 中剔除
    migrate = _match_migrations(create, remote_deleted, by_path)
    if migrate:
        migrated_old = {item["old_source_path"] for item in migrate}
        migrated_new = {item["new_source_path"] for item in migrate}
        create = [e for e in create if e["source_path"] not in migrated_new]
        remote_deleted = [p for p in remote_deleted if p not in migrated_old]

    return {
        "create": create,
        "replace": replace,
        "migrate": migrate,
        "remote_deleted": remote_deleted,
        "conflicts": conflicts,
        "conflict_stale": conflict_stale,
        "ignore_restores": ignore_restores,
    }





def _match_migrations(create, remote_deleted, by_path) -> list[dict]:
    """一对一正确路径迁移判定（PRD 11.4、8.6）。

    旧路径消失且恰有一个新路径同完整文件名、同格式、同 source_blob_id 时
    原地迁移（保留 icon_id）；多个旧路径与多个候选新路径无法唯一对应时
    不猜测，维持 remote_deleted + create 语义。
    """
    def name_and_format(source_path: str) -> tuple[str, str]:
        name = Path(source_path).name
        return name, derived_format(name)

    old_by_key: dict = {}
    for source_path in remote_deleted:
        row = by_path[source_path]
        key = (*name_and_format(row["original_name"]), row["source_blob_id"])
        old_by_key.setdefault(key, []).append((source_path, row))
    new_by_key: dict = {}
    for entry in create:
        key = (*name_and_format(entry["source_path"]), entry["blob_id"])
        new_by_key.setdefault(key, []).append(entry)

    migrations = []
    for key, old_matches in old_by_key.items():
        new_matches = new_by_key.get(key, [])
        if len(old_matches) == 1 and len(new_matches) == 1:
            old_path, row = old_matches[0]
            migrations.append(
                {
                    "old_source_path": old_path,
                    "new_source_path": new_matches[0]["source_path"],
                    "icon_id": row["icon_id"],
                    "local_path": row["local_path"],
                    "blob_id": row["source_blob_id"],
                }
            )
    return migrations


def _open_conflict_id(open_conflicts: dict, source_path: str):
    row = open_conflicts.get(source_path)
    return row["id"] if row is not None else None


def plan_has_changes(plan: dict) -> bool:
    return bool(
        plan["create"]
        or plan["replace"]
        or plan["migrate"]
        or plan["remote_deleted"]
        or plan["conflicts"]
        or plan["conflict_stale"]
        or plan["ignore_restores"]
    )
