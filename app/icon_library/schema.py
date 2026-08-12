"""SQLite Schema v1 与迁移框架（PRD 11 章）。"""

import sqlite3

from . import db
from .config import AppPaths

SCHEMA_VERSION = 10

_HEX8 = "[0-9a-f]" * 8
_HEX64 = "[0-9a-f]" * 64


class SchemaError(RuntimeError):
    """Schema 版本异常，停止管理功能（PRD 11.1）。"""


V1_STATEMENTS = (
    f"""
    CREATE TABLE library (
        library_id TEXT PRIMARY KEY
            CHECK (library_id = 'upload' OR library_id GLOB 'L_{_HEX8}'),
        original_name TEXT NOT NULL CHECK (length(original_name) > 0),
        display_name TEXT NOT NULL CHECK (length(display_name) > 0),
        source_type TEXT NOT NULL CHECK (source_type IN ('upload', 'git')),
        source_url TEXT,
        directory_name TEXT,
        tracked_branch TEXT,
        last_remote_revision TEXT,
        last_sync_attempt_at INTEGER,
        last_successful_sync_at INTEGER,
        auto_sync_enabled INTEGER,
        CHECK (
            (library_id = 'upload') = (source_type = 'upload')
            AND (
                (source_type = 'upload'
                 AND original_name = 'upload' AND display_name = 'Upload'
                 AND source_url IS NULL AND directory_name IS NULL
                 AND tracked_branch IS NULL AND last_remote_revision IS NULL
                 AND last_sync_attempt_at IS NULL AND last_successful_sync_at IS NULL
                 AND auto_sync_enabled IS NULL)
                OR
                (source_type = 'git'
                 AND source_url IS NOT NULL AND directory_name IS NOT NULL
                 AND tracked_branch IS NOT NULL AND last_remote_revision IS NOT NULL
                 AND last_sync_attempt_at IS NOT NULL AND last_successful_sync_at IS NOT NULL
                 AND auto_sync_enabled IN (0, 1))
            )
        ),
        UNIQUE (source_url),
        UNIQUE (directory_name)
    )
    """,
    """
    CREATE TABLE settings (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        sync_record_retention_limit INTEGER NOT NULL DEFAULT 100
            CHECK (sync_record_retention_limit BETWEEN 10 AND 1000),
        auto_sync_interval_hours INTEGER NOT NULL DEFAULT 24
            CHECK (auto_sync_interval_hours BETWEEN 1 AND 168),
        max_concurrent_syncs INTEGER NOT NULL DEFAULT 2
            CHECK (max_concurrent_syncs >= 1),
        default_copy_link_mode TEXT NOT NULL DEFAULT 'id'
            CHECK (default_copy_link_mode IN ('id', 'path')),
        default_id_link_include_extension INTEGER NOT NULL DEFAULT 0
            CHECK (default_id_link_include_extension IN (0, 1)),
        theme_mode TEXT NOT NULL DEFAULT 'system'
            CHECK (theme_mode IN ('system', 'dark', 'light'))
    )
    """,
    "INSERT INTO settings (id) VALUES (1)",
    """
    INSERT INTO library (library_id, original_name, display_name, source_type)
    VALUES ('upload', 'upload', 'Upload', 'upload')
    """,
    f"""
    CREATE TABLE icon (
        icon_id TEXT PRIMARY KEY CHECK (icon_id GLOB 'I_{_HEX8}'),
        library_id TEXT NOT NULL
            REFERENCES library (library_id) ON DELETE CASCADE,
        original_name TEXT NOT NULL CHECK (length(original_name) > 0),
        display_name TEXT NOT NULL CHECK (length(display_name) > 0),
        content_hash TEXT NOT NULL
            CHECK (length(content_hash) = 64 AND content_hash GLOB '{_HEX64}'),
        source_status TEXT NOT NULL CHECK (source_status IN ('alive', 'deleted')),
        user_status TEXT NOT NULL CHECK (user_status IN ('alive', 'deleted')),
        CHECK (
            library_id != 'upload'
            OR (source_status = 'alive' AND user_status = 'alive' AND original_name = display_name)
        ),
        UNIQUE (icon_id, library_id)
    )
    """,
    """
    CREATE TABLE icon_location (
        library_id TEXT NOT NULL,
        local_path TEXT NOT NULL CHECK (length(local_path) > 0),
        icon_id TEXT NOT NULL,
        source_path TEXT,
        source_blob_id TEXT,
        PRIMARY KEY (library_id, local_path),
        FOREIGN KEY (icon_id, library_id)
            REFERENCES icon (icon_id, library_id) ON DELETE CASCADE,
        CHECK (
            (library_id = 'upload'
             AND source_path IS NULL AND source_blob_id IS NULL
             AND instr(local_path, '/') = 0 AND local_path NOT IN ('.', '..'))
            OR
            (library_id != 'upload'
             AND source_path IS NOT NULL AND source_blob_id IS NOT NULL)
        ),
        UNIQUE (library_id, source_path),
        UNIQUE (icon_id, library_id, source_path),
        UNIQUE (icon_id, library_id, source_path, source_blob_id)
    )
    """,
    """
    CREATE TABLE icon_ignore (
        library_id TEXT NOT NULL,
        source_path TEXT NOT NULL CHECK (length(source_path) > 0),
        source_blob_id TEXT NOT NULL CHECK (length(source_blob_id) > 0),
        icon_id TEXT NOT NULL,
        reason TEXT NOT NULL CHECK (reason IN ('user_deleted', 'preserve_source_deleted')),
        created_at INTEGER NOT NULL,
        PRIMARY KEY (library_id, source_path),
        FOREIGN KEY (icon_id, library_id, source_path)
            REFERENCES icon_location (icon_id, library_id, source_path)
            ON UPDATE CASCADE ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE icon_sync_conflict (
        id INTEGER PRIMARY KEY,
        library_id TEXT NOT NULL,
        source_path TEXT NOT NULL CHECK (length(source_path) > 0),
        existing_icon_id TEXT NOT NULL,
        existing_source_blob_id TEXT NOT NULL CHECK (length(existing_source_blob_id) > 0),
        remote_blob_id TEXT NOT NULL CHECK (length(remote_blob_id) > 0),
        kind TEXT NOT NULL CHECK (kind IN ('reused_after_user_deleted', 'reused_after_preserve')),
        remote_revision TEXT NOT NULL CHECK (length(remote_revision) > 0),
        detected_at INTEGER NOT NULL,
        last_seen_at INTEGER NOT NULL,
        UNIQUE (library_id, source_path),
        CHECK (remote_blob_id != existing_source_blob_id),
        FOREIGN KEY (existing_icon_id, library_id, source_path, existing_source_blob_id)
            REFERENCES icon_location (icon_id, library_id, source_path, source_blob_id)
            ON UPDATE CASCADE ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE sync_record (
        id INTEGER PRIMARY KEY,
        library_id TEXT NOT NULL
            REFERENCES library (library_id) ON DELETE CASCADE,
        trigger TEXT NOT NULL CHECK (trigger IN ('manual', 'auto')),
        status TEXT NOT NULL CHECK (status IN ('success', 'failed', 'cancelled', 'conflict')),
        started_at INTEGER NOT NULL,
        finished_at INTEGER NOT NULL,
        observed_remote_revision TEXT,
        added_count INTEGER NOT NULL DEFAULT 0 CHECK (added_count >= 0),
        modified_count INTEGER NOT NULL DEFAULT 0 CHECK (modified_count >= 0),
        deleted_count INTEGER NOT NULL DEFAULT 0 CHECK (deleted_count >= 0),
        error_summary TEXT,
        CHECK (status NOT IN ('success', 'conflict') OR observed_remote_revision IS NOT NULL),
        CHECK (status = 'success' OR (added_count = 0 AND modified_count = 0 AND deleted_count = 0)),
        CHECK (status != 'success' OR error_summary IS NULL)
    )
    """,
    f"""
    CREATE TABLE sync_publish_journal (
        id INTEGER PRIMARY KEY,
        phase TEXT NOT NULL CHECK (phase IN ('preparing', 'publishing')),
        operation_kind TEXT NOT NULL CHECK (operation_kind IN ('initial', 'incremental')),
        target_library_id TEXT NOT NULL CHECK (target_library_id GLOB 'L_{_HEX8}'),
        old_remote_revision TEXT,
        new_remote_revision TEXT NOT NULL CHECK (length(new_remote_revision) > 0),
        manifest_sha256 TEXT CHECK (
            manifest_sha256 IS NULL
            OR (length(manifest_sha256) = 64 AND manifest_sha256 GLOB '{_HEX64}')
        ),
        created_at INTEGER NOT NULL,
        CHECK ((operation_kind = 'incremental') = (old_remote_revision IS NOT NULL)),
        CHECK ((phase = 'publishing') = (manifest_sha256 IS NOT NULL))
    )
    """,
    """
    CREATE TRIGGER library_protect_upload_update
    BEFORE UPDATE ON library
    WHEN OLD.library_id = 'upload'
    BEGIN
        SELECT RAISE(ABORT, 'upload 行为受保护，禁止修改');
    END
    """,
    """
    CREATE TRIGGER library_protect_upload_delete
    BEFORE DELETE ON library
    WHEN OLD.library_id = 'upload'
    BEGIN
        SELECT RAISE(ABORT, 'upload 行为受保护，禁止删除');
    END
    """,
    """
    CREATE TRIGGER library_block_delete_with_publish_journal
    BEFORE DELETE ON library
    WHEN EXISTS (SELECT 1 FROM sync_publish_journal WHERE target_library_id = OLD.library_id)
    BEGIN
        SELECT RAISE(ABORT, '存在未完成发布日志，禁止删除 Library');
    END
    """,
    """
    CREATE TRIGGER settings_protect_delete
    BEFORE DELETE ON settings
    BEGIN
        SELECT RAISE(ABORT, 'settings 行受保护，禁止删除');
    END
    """,
    """
    CREATE TRIGGER settings_protect_update_id
    BEFORE UPDATE OF id ON settings
    BEGIN
        SELECT RAISE(ABORT, 'settings.id 受保护，禁止修改');
    END
    """,
    """
    CREATE TRIGGER sync_record_reject_upload
    BEFORE INSERT ON sync_record
    WHEN NEW.library_id = 'upload'
    BEGIN
        SELECT RAISE(ABORT, 'Upload 不产生同步记录');
    END
    """,
    """
    CREATE TRIGGER sync_record_protect_update
    BEFORE UPDATE ON sync_record
    BEGIN
        SELECT RAISE(ABORT, 'sync_record 终态记录禁止修改');
    END
    """,
    """
    CREATE TRIGGER sync_publish_journal_protect_update
    BEFORE UPDATE ON sync_publish_journal
    WHEN NOT (
        OLD.phase = 'preparing' AND NEW.phase = 'publishing'
        AND OLD.manifest_sha256 IS NULL AND NEW.manifest_sha256 IS NOT NULL
        AND OLD.id = NEW.id
        AND OLD.operation_kind = NEW.operation_kind
        AND OLD.target_library_id = NEW.target_library_id
        AND OLD.old_remote_revision IS NEW.old_remote_revision
        AND OLD.new_remote_revision = NEW.new_remote_revision
        AND OLD.created_at = NEW.created_at
    )
    BEGIN
        SELECT RAISE(ABORT, 'sync_publish_journal 仅允许 preparing→publishing 流转');
    END
    """,
    """
    CREATE INDEX idx_icon_library_content_hash ON icon (library_id, content_hash)
    """,
    """
    CREATE INDEX idx_sync_record_library_started_at
    ON sync_record (library_id, started_at DESC)
    """,
    """
    CREATE INDEX idx_library_auto_sync_due ON library (last_sync_attempt_at)
    WHERE source_type = 'git' AND auto_sync_enabled = 1
    """,
    """
    CREATE UNIQUE INDEX icon_location_upload_one_per_icon
    ON icon_location (icon_id) WHERE library_id = 'upload'
    """,
    """
    CREATE INDEX idx_icon_library_display_name
    ON icon (library_id, display_name COLLATE NOCASE, icon_id)
    """,
    """
    CREATE INDEX idx_icon_display_name
    ON icon (display_name COLLATE NOCASE, icon_id)
    """,
)

_LIBRARY_V9_DDL = f"""
CREATE TABLE library_v9 (
    library_id TEXT PRIMARY KEY
        CHECK (library_id = 'upload' OR library_id GLOB 'L_{_HEX8}'),
    original_name TEXT NOT NULL CHECK (length(original_name) > 0),
    display_name TEXT NOT NULL CHECK (length(display_name) > 0),
    source_type TEXT NOT NULL CHECK (source_type IN ('upload', 'git')),
    source_url TEXT,
    directory_name TEXT,
    tracked_branch TEXT,
    last_remote_revision TEXT,
    last_sync_attempt_at INTEGER,
    last_successful_sync_at INTEGER,
    auto_sync_enabled INTEGER,
    sync_dirs TEXT NOT NULL DEFAULT '[]',
    last_synced_dirs TEXT NOT NULL DEFAULT '[]',
    sync_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (sync_status IN ('pending', 'ready')),
    CHECK (
        (library_id = 'upload') = (source_type = 'upload')
        AND (
            (source_type = 'upload'
             AND original_name = 'upload' AND display_name = 'Upload'
             AND source_url IS NULL AND directory_name IS NULL
             AND tracked_branch IS NULL AND last_remote_revision IS NULL
             AND last_sync_attempt_at IS NULL AND last_successful_sync_at IS NULL
             AND auto_sync_enabled IS NULL)
            OR
            (source_type = 'git'
             AND source_url IS NOT NULL
             AND auto_sync_enabled IN (0, 1)
             AND (sync_status != 'ready'
                  OR (directory_name IS NOT NULL AND tracked_branch IS NOT NULL
                      AND last_remote_revision IS NOT NULL
                      AND last_sync_attempt_at IS NOT NULL
                      AND last_successful_sync_at IS NOT NULL)))
        )
    ),
    UNIQUE (source_url),
    UNIQUE (directory_name)
)
"""


_LIBRARY_TRIGGERS_AND_INDEX_V1 = (
    """
    CREATE TRIGGER library_protect_upload_update
    BEFORE UPDATE ON library
    WHEN OLD.library_id = 'upload'
    BEGIN
        SELECT RAISE(ABORT, 'upload 行为受保护，禁止修改');
    END
    """,
    """
    CREATE TRIGGER library_protect_upload_delete
    BEFORE DELETE ON library
    WHEN OLD.library_id = 'upload'
    BEGIN
        SELECT RAISE(ABORT, 'upload 行为受保护，禁止删除');
    END
    """,
    """
    CREATE TRIGGER library_block_delete_with_publish_journal
    BEFORE DELETE ON library
    WHEN EXISTS (SELECT 1 FROM sync_publish_journal WHERE target_library_id = OLD.library_id)
    BEGIN
        SELECT RAISE(ABORT, '存在未完成发布日志，禁止删除 Library');
    END
    """,
    """
    CREATE INDEX idx_library_auto_sync_due ON library (last_sync_attempt_at)
    WHERE source_type = 'git' AND auto_sync_enabled = 1
    """,
)


def _MIGRATE_V9(conn: sqlite3.Connection) -> None:
    """v9：通知上限与名称快照列 + library 表重建（CHECK 放松、加 sync_status）。

    library 表重建采用 SQLite 官方 12 步法（临时关闭外键，重建后恢复
    触发器与部分索引并做外键完整性校验）。预分配行（pending）允许
    directory_name/tracked_branch/last_remote_revision/last_sync_attempt_at/
    last_successful_sync_at 为空；ready 行仍要求全字段非空。
    """
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(
                "ALTER TABLE settings ADD COLUMN notification_retention_limit"
                " INTEGER NOT NULL DEFAULT 100"
                " CHECK (notification_retention_limit BETWEEN 10 AND 100000)"
            )
            conn.execute("ALTER TABLE notification ADD COLUMN library_name TEXT")
            conn.execute(_LIBRARY_V9_DDL)
            conn.execute(
                "INSERT INTO library_v9 (library_id, original_name, display_name,"
                " source_type, source_url, directory_name, tracked_branch,"
                " last_remote_revision, last_sync_attempt_at,"
                " last_successful_sync_at, auto_sync_enabled, sync_dirs,"
                " last_synced_dirs, sync_status)"
                " SELECT library_id, original_name, display_name, source_type,"
                " source_url, directory_name, tracked_branch, last_remote_revision,"
                " last_sync_attempt_at, last_successful_sync_at, auto_sync_enabled,"
                " sync_dirs, last_synced_dirs,"
                " CASE WHEN source_type = 'git' AND last_successful_sync_at IS NOT NULL"
                "      THEN 'ready' ELSE 'pending' END"
                " FROM library"
            )
            conn.execute("DROP TABLE library")
            conn.execute("ALTER TABLE library_v9 RENAME TO library")
            for statement in _LIBRARY_TRIGGERS_AND_INDEX_V1:
                conn.execute(statement)
            violations = conn.execute("PRAGMA foreign_key_check").fetchall()
            if violations:
                raise SchemaError("v9 迁移后外键完整性校验失败")
            conn.execute("PRAGMA user_version = 9")
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


MIGRATIONS: dict[int, tuple[str, ...] | object] = {
    2: (
        f"""
        CREATE TABLE duplicate_ignore (
            id INTEGER PRIMARY KEY,
            library_id TEXT NOT NULL,
            icon_id_a TEXT NOT NULL,
            icon_id_b TEXT NOT NULL,
            content_hash TEXT NOT NULL
                CHECK (length(content_hash) = 64 AND content_hash GLOB '{_HEX64}'),
            created_at INTEGER NOT NULL,
            UNIQUE (library_id, icon_id_a, icon_id_b),
            FOREIGN KEY (icon_id_a, library_id)
                REFERENCES icon (icon_id, library_id) ON DELETE CASCADE,
            FOREIGN KEY (icon_id_b, library_id)
                REFERENCES icon (icon_id, library_id) ON DELETE CASCADE
        )
        """,
        """
        CREATE TABLE notification (
            id INTEGER PRIMARY KEY,
            kind TEXT NOT NULL CHECK (length(kind) > 0),
            library_id TEXT,
            ref_id TEXT,
            summary TEXT NOT NULL CHECK (length(summary) > 0),
            created_at INTEGER NOT NULL,
            read_at INTEGER
        )
        """,
    ),
    3: (
        "ALTER TABLE settings ADD COLUMN auth_password_hash TEXT",
    ),
    4: (
        "ALTER TABLE settings ADD COLUMN custom_copy_url TEXT",
    ),
    5: (
        "ALTER TABLE settings ADD COLUMN hd_icons_preset_auto_sync"
        " INTEGER NOT NULL DEFAULT 0"
        " CHECK (hd_icons_preset_auto_sync IN (0, 1))",
    ),
    6: (
        "ALTER TABLE library ADD COLUMN sync_dirs"
        " TEXT NOT NULL DEFAULT '[]'",
    ),
    7: (
        "ALTER TABLE library ADD COLUMN last_synced_dirs"
        " TEXT NOT NULL DEFAULT '[]'",
    ),
    8: (
        "ALTER TABLE sync_record ADD COLUMN error_detail TEXT",
        "ALTER TABLE notification ADD COLUMN detail TEXT",
    ),
    9: _MIGRATE_V9,
    10: (
        "ALTER TABLE settings ADD COLUMN sync_proxy_url TEXT",
    ),
}


def _current_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def _ensure_empty(conn: sqlite3.Connection) -> None:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type IN ('table', 'index', 'trigger') LIMIT 1"
    ).fetchone()
    if row is not None:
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


def _migrate(conn: sqlite3.Connection, from_version: int) -> None:
    for target in range(from_version + 1, SCHEMA_VERSION + 1):
        entry = MIGRATIONS.get(target)
        if entry is None:
            raise SchemaError(f"缺少 Schema 迁移 v{from_version}→v{target}")
        if callable(entry):
            entry(conn)
        else:
            _run_in_transaction(conn, entry + (f"PRAGMA user_version = {target}",))


def initialize(paths: AppPaths) -> bool:
    """启动时初始化或迁移 SQLite（PRD 8.8.5、11.1）；返回本次是否创建了全新数据库。"""
    conn = db.connect(paths)
    try:
        version = _current_version(conn)
        fresh = version == 0
        if version == 0:
            _ensure_empty(conn)
            _run_in_transaction(conn, V1_STATEMENTS + ("PRAGMA user_version = 1",))
            version = 1
        if version > SCHEMA_VERSION:
            raise SchemaError(
                f"数据库 Schema 版本 {version} 高于应用支持版本 {SCHEMA_VERSION}"
            )
        if version < SCHEMA_VERSION:
            # 全新初始化同样连续迁移到 SCHEMA_VERSION（PRD 11.1、11.10）
            _migrate(conn, version)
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
