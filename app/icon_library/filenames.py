"""Authoritative Filename 冲突服务（G-003）。

`icon.filename` 为本地 Icon Object 的正式名称唯一来源；本地上传 / URL 导入 /
重命名统一经 `find_icon_id_by_filename` 判定同名冲突，不再各自维护一套查询。
"""

from . import db
from .config import AppPaths


def find_icon_id_by_filename(
    paths: AppPaths, filename: str, *, exclude_icon_id=None
) -> str | None:
    """返回占用 `filename` 的 icon_id；无占用返回 None。

    `exclude_icon_id` 用于重命名时排除自身；结果与 `icon.filename`
    UNIQUE 约束保持一致（精确匹配）。
    """
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT icon_id FROM icon WHERE filename = ?", (filename,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    if exclude_icon_id is not None and row["icon_id"] == exclude_icon_id:
        return None
    return row["icon_id"]
