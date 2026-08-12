import sqlite3

from .config import AppPaths


class DatabaseUnavailableError(RuntimeError):
    """核心数据库不可用，管理功能停止（PRD 8.4.3、8.8.5）。"""


def connect(paths: AppPaths) -> sqlite3.Connection:
    paths.config_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(paths.database)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    enabled = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    if enabled != 1:
        conn.close()
        raise DatabaseUnavailableError("无法启用 SQLite 外键约束")
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA wal_autocheckpoint = 1000")
    return conn


def check(paths: AppPaths) -> None:
    conn = connect(paths)
    try:
        conn.execute("SELECT 1")
    finally:
        conn.close()
