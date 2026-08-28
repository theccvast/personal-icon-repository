"""icon_fts 索引维护（J-006）。

FTS 表只是索引，不作为业务事实来源；业务事实以 `icon` 表为准，FTS 可由
`rebuild_index` 重建。
"""

from .. import db
from ..config import AppPaths
from .normalize import derive_domain


def domain_for(source_url) -> str:
    full, base = derive_domain(source_url)
    return base or full or ""


def upsert_index(conn, *, icon_id: str, filename: str, source_url) -> None:
    """在既有连接（通常为 Local Publish 事务）内 upsert 该 Icon 的索引行。"""
    conn.execute("DELETE FROM icon_fts WHERE icon_id = ?", (icon_id,))
    conn.execute(
        "INSERT INTO icon_fts (icon_id, filename, domain) VALUES (?, ?, ?)",
        (icon_id, filename, domain_for(source_url)),
    )


def remove_index(conn, icon_id: str) -> None:
    conn.execute("DELETE FROM icon_fts WHERE icon_id = ?", (icon_id,))


def rebuild_index(paths: AppPaths) -> int:
    """从 `icon` 表重建整个索引（启动兜底），返回重建条数。"""
    conn = db.connect(paths)
    try:
        conn.execute("DELETE FROM icon_fts")
        rows = conn.execute(
            "SELECT icon_id, filename, source_url FROM icon"
        ).fetchall()
        for row in rows:
            conn.execute(
                "INSERT INTO icon_fts (icon_id, filename, domain) VALUES (?, ?, ?)",
                (row["icon_id"], row["filename"], domain_for(row["source_url"])),
            )
        conn.commit()
        return len(rows)
    finally:
        conn.close()
