"""发布 staged 文件构建与缩略图落位（PRD 8.5.3、6.5）。"""

import shutil
from pathlib import Path

from .. import thumbnails


def build_staged_ops(
    paths, job_dir, library, plan, blob_map, create_paths, cancel_event
) -> tuple:
    """增量发布：将待发布图标与缩略图放入 staged/，生成 manifest 操作。"""
    live_root = f"libraries/{library['directory_name']}"
    ops = []
    staged = []
    for item in plan.get("migrate", []):
        # 迁移：旧文件移入 backup、新路径由 staged 落位（PRD 11.4、8.6），
        # 缩略图与内容不变，无需下载与重建。
        old_live = f"{live_root}/{item['old_source_path']}"
        new_live = f"{live_root}/{item['new_source_path']}"
        staged_rel = f"staged/{new_live}"
        target = job_dir / staged_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(paths.icons_dir / old_live, target)
        ops.append(
            {"action": "remove", "live": old_live,
             "backup": f"backup/{old_live}",
             "source_path": item["old_source_path"]}
        )
        ops.append(
            {"action": "create", "live": new_live, "staged": staged_rel,
             "source_path": item["new_source_path"]}
        )

    for entry in plan["create"] + plan["replace"]:
        if entry["blob_id"] not in blob_map:
            continue
        icon_id = entry["icon_id"]
        live_rel = f"{live_root}/{entry['source_path']}"
        staged_rel = f"staged/{live_rel}"
        target = job_dir / staged_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(blob_map[entry["blob_id"]]["temp_path"], target)
        action = "create" if entry["source_path"] in create_paths else "replace"
        op = {
            "action": action, "live": live_rel, "staged": staged_rel,
            "source_path": entry["source_path"],
        }
        if action == "replace":
            op["backup"] = f"backup/{live_rel}"
        ops.append(op)

        thumbnail_live = f"thumbnails/{icon_id}.webp"
        thumbnail_staged = f"staged/{thumbnail_live}"
        thumbnail_target = job_dir / thumbnail_staged
        thumbnail_target.parent.mkdir(parents=True, exist_ok=True)
        thumbnail_ok = thumbnails.generate_thumbnail(
            paths, icon_id, str(target), target=thumbnail_target
        )
        if thumbnail_ok:
            thumb_op = {
                "action": action, "live": thumbnail_live,
                "staged": thumbnail_staged, "source_path": entry["source_path"],
            }
            if action == "replace":
                thumb_op["backup"] = f"backup/{thumbnail_live}"
            ops.append(thumb_op)
        elif action == "replace":
            ops.append(
                {
                    "action": "remove", "live": thumbnail_live,
                    "backup": f"backup/{thumbnail_live}",
                    "source_path": entry["source_path"],
                }
            )
        staged.append(
            {
                "icon_id": icon_id,
                "live_icon_path": str(paths.icons_dir / live_rel),
                "thumbnail_ok": thumbnail_ok,
            }
        )
    return ops, staged


def thumbnail_to_live(paths, icon_id, live_rel) -> None:
    """首次同步：正式文件已写入，从其路径生成缩略图；失败由重建器重试。

    必须使用带扩展名的正式路径（而非无扩展名的 blob 临时文件），否则
    SVG 无法按格式走栅格化（PRD 6.5）。
    """
    live_path = str(paths.icons_dir / live_rel)
    if not thumbnails.generate_thumbnail(paths, icon_id, live_path):
        thumbnails.request_rebuild(paths, icon_id, live_path)


def move_to_live(paths, temp_path, live_rel) -> None:
    destination = paths.icons_dir / live_rel
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(temp_path, destination)
