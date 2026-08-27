"""Icon 正式资产存储定位（PRD 6.x、C-003、C-004）。"""

from pathlib import Path

from ..config import AppPaths

_HEX_DIGITS = frozenset("0123456789abcdef")

BUCKET_COUNT = 16


def bucket_for(icon_id: str) -> str:
    """由 Icon 稳定身份推导 `0..f` 的 Bucket（取 icon_id hex 主体首字符）。

    桶仅用于目录分片，不改变 Icon ID 身份语义；取值稳定，不随 Rename 变化。
    """
    if not isinstance(icon_id, str):
        raise ValueError("icon_id 必须为字符串")
    bucket = icon_id.partition("_")[2][:1].lower()
    if bucket not in _HEX_DIGITS:
        raise ValueError(f"无法为 icon_id 推导 Bucket：{icon_id!r}")
    return bucket


def formal_path(paths: AppPaths, icon_record) -> Path:
    """返回 Icon 正式资产绝对路径：objects/{bucket}/{filename}（PRD、C-004）。

    作为正式资产定位的唯一入口，Stable URL / Rename / Delete / Integrity 共用；
    业务代码不得自行拼接 `paths.icons_dir / ...`。
    """
    return (
        paths.objects_dir
        / bucket_for(icon_record["icon_id"])
        / icon_record["filename"]
    )
