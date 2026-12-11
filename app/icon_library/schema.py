"""SQLite 2.0 Fresh Schema（PRD 11 章、B-002）。

不再继承旧 v10 Library/Sync Schema；新数据目录直接初始化为 2.0 表，
检测到旧架构数据库时明确失败并提示使用全新的 2.0 数据目录。
"""

import logging
import sqlite3

from . import db
from .config import AppPaths

SCHEMA_VERSION = 4

logger = logging.getLogger(__name__)

_HEX8 = "[0-9a-f]" * 8
_HEX64 = "[0-9a-f]" * 64


class SchemaError(RuntimeError):
    """Schema 版本异常，停止管理功能（PRD 11.1）。"""


FRESH_SCHEMA_STATEMENTS = (
    f"""
    CREATE TABLE icon (
        icon_id TEXT PRIMARY KEY CHECK (icon_id GLOB 'I_{_HEX8}'),
        filename TEXT NOT NULL UNIQUE
            CHECK (length(filename) > 0 AND filename NOT IN ('.', '..') AND instr(filename, '/') = 0),
        content_hash TEXT NOT NULL
            CHECK (length(content_hash) = 64 AND content_hash GLOB '{_HEX64}'),
        source_id TEXT NOT NULL
            REFERENCES source (source_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
        source_url TEXT,
        status TEXT NOT NULL CHECK (status IN ('active', 'trashed')),
        file_status TEXT NOT NULL CHECK (file_status IN ('available', 'missing')),
        trashed_at INTEGER,
        CHECK (
            (status = 'active' AND trashed_at IS NULL)
            OR (status = 'trashed' AND trashed_at IS NOT NULL)
        )
    )
    """,
    "CREATE INDEX idx_icon_content_hash ON icon (content_hash)",
    "CREATE INDEX idx_icon_source_id ON icon (source_id)",
    "CREATE INDEX idx_icon_trashed_at ON icon (trashed_at) WHERE status = 'trashed'",
    f"""
    CREATE TABLE local_publish_journal (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        operation TEXT NOT NULL CHECK (operation IN ('create', 'overwrite', 'permanent_delete', 'rename')),
        target_icon_id TEXT NOT NULL CHECK (target_icon_id GLOB 'I_{_HEX8}'),
        phase TEXT NOT NULL CHECK (phase IN ('preparing', 'publishing', 'committed')),
        manifest_sha256 TEXT CHECK (
            manifest_sha256 IS NULL
            OR (length(manifest_sha256) = 64 AND manifest_sha256 GLOB '{_HEX64}')
        ),
        created_at INTEGER NOT NULL,
        CHECK (
            (phase = 'preparing' AND manifest_sha256 IS NULL)
            OR (phase IN ('publishing', 'committed') AND manifest_sha256 IS NOT NULL)
        )
    )
    """,
    """
    CREATE UNIQUE INDEX idx_local_publish_journal_unfinished
        ON local_publish_journal (target_icon_id)
        WHERE phase IN ('preparing', 'publishing')
    """,
    """
    CREATE TABLE pending_issue (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL CHECK (kind IN ('thumbnail_failed', 'icon_missing', 'unknown_file')),
        issue_key TEXT NOT NULL CHECK (length(issue_key) > 0),
        context TEXT,
        attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
        last_error TEXT,
        created_at INTEGER NOT NULL,
        last_attempt_at INTEGER,
        UNIQUE (kind, issue_key)
    )
    """,
    """
    CREATE TABLE notification (
        id INTEGER PRIMARY KEY,
        category TEXT NOT NULL CHECK (length(category) > 0),
        event_type TEXT NOT NULL CHECK (length(event_type) > 0),
        result_code TEXT,
        context TEXT NOT NULL,
        technical_detail TEXT,
        is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
        created_at INTEGER NOT NULL
    )
    """,
    f"""
    CREATE TABLE source (
        source_id TEXT PRIMARY KEY CHECK (source_id GLOB 'S_{_HEX8}'),
        name TEXT NOT NULL CHECK (length(name) > 0),
        source_type TEXT NOT NULL CHECK (source_type IN ('upload', 'git', 'api', 'resolver')),
        provider_type TEXT CHECK (provider_type IS NULL OR length(provider_type) > 0),
        enabled INTEGER DEFAULT 1 CHECK (enabled IS NULL OR enabled IN (0, 1)),
        builtin INTEGER NOT NULL DEFAULT 0 CHECK (builtin IN (0, 1)),
        config TEXT DEFAULT '{{}}',
        identity_key TEXT NOT NULL UNIQUE CHECK (length(trim(identity_key)) > 0),
        identity_locator TEXT NOT NULL CHECK (
            CASE
                WHEN json_valid(identity_locator) THEN json_type(identity_locator) = 'object'
                ELSE 0
            END
        ),
        CHECK (
            (
                source_type = 'upload'
                AND provider_type IS NULL
                AND enabled IS NULL
                AND config IS NULL
                AND builtin = 1
            )
            OR
            (
                source_type IN ('git', 'api', 'resolver')
                AND provider_type IS NOT NULL
                AND length(provider_type) > 0
                AND enabled IS NOT NULL
                AND config IS NOT NULL
            )
            OR
            (
                source_type IN ('git', 'api', 'resolver')
                AND provider_type IS NOT NULL
                AND length(provider_type) > 0
                AND enabled IS NULL
                AND config IS NULL
            )
        )
    )
    """,
    """
    CREATE TABLE settings (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        auth_password_hash TEXT,
        theme_mode TEXT NOT NULL DEFAULT 'system' CHECK (theme_mode IN ('system', 'dark', 'light')),
        default_copy_link_mode TEXT NOT NULL DEFAULT 'id' CHECK (default_copy_link_mode IN ('id', 'path')),
        default_id_link_include_extension INTEGER NOT NULL DEFAULT 0
            CHECK (default_id_link_include_extension IN (0, 1)),
        trash_retention_days INTEGER NOT NULL DEFAULT 30
            CHECK (trash_retention_days BETWEEN 1 AND 365),
        custom_copy_url TEXT,
        notification_retention_limit INTEGER NOT NULL DEFAULT 100
            CHECK (notification_retention_limit BETWEEN 10 AND 100000)
    )
    """,
    "INSERT INTO settings (id) VALUES (1)",
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS icon_fts USING fts5(
        icon_id UNINDEXED,
        filename,
        domain
    )
    """,
)


def _current_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def _ensure_empty(conn: sqlite3.Connection) -> None:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type IN ('table', 'index', 'trigger') LIMIT 1"
    ).fetchone()
    if row is not None:
        logger.warning(
            "检测到非空的未版本化数据库（可能为旧版 Library Schema）；"
            "2.0 需要全新数据目录，请删除开发期数据库后重新初始化"
        )
        raise SchemaError("数据库非空但未记录 Schema 版本，拒绝初始化")


def _run_in_transaction(conn: sqlite3.Connection, statements: tuple[str, ...]) -> None:
    conn.execute("BEGIN IMMEDIATE")
    try:
        for statement in statements:
            conn.execute(statement)
    except Exception:
        conn.rollback()
        raise
    else:
        conn.commit()


def _reject_incompatible_version(version: int) -> None:
    if version in (1, 2, 3):
        guidance = (
            "该版本属于开发期 Schema，不提供自动迁移；"
            "请备份需要的数据，并使用全新的数据目录重新初始化"
        )
    elif version > SCHEMA_VERSION:
        guidance = "数据库由更新版本创建，请使用匹配版本的程序"
    else:
        guidance = "数据库版本不受支持，请使用全新的数据目录重新初始化"

    message = (
        f"检测到不兼容的数据库 Schema 版本 {version}；"
        f"当前 PIR 2.0 正式 Schema 为 v{SCHEMA_VERSION}。{guidance}"
    )
    logger.warning("%s", message)
    raise SchemaError(message)


def initialize(paths: AppPaths) -> bool:
    """仅初始化当前正式 Fresh Schema v4；不执行开发期 Schema 自动迁移。"""
    conn = db.connect(paths)
    try:
        version = _current_version(conn)
        fresh = version == 0
        if fresh:
            _ensure_empty(conn)
            _run_in_transaction(
                conn,
                FRESH_SCHEMA_STATEMENTS + (f"PRAGMA user_version = {SCHEMA_VERSION}",),
            )
        elif version != SCHEMA_VERSION:
            _reject_incompatible_version(version)

        # 启用 WAL（库文件持久属性）：大发布提交不再阻塞前端读取；切换需在事务外执行
        conn.execute("PRAGMA journal_mode = WAL").fetchone()
        # 启动兜底：回收上次运行残留的 WAL，保证每次启动从干净状态开始（容忍 busy）
        # 用新连接执行：迁移流程在同一连接上留有未消费的 PRAGMA statement，
        # 会挡住需要独占锁的 TRUNCATE checkpoint
        conn.close()
        conn = db.connect(paths)
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        return fresh
    finally:
        conn.close()
