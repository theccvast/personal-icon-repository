"""Local Publish 崩溃注入接缝（仅测试使用，生产为恒空操作）。

Local Publish 的崩溃一致性测试需要在特定阶段人为中断。本模块提供最小接缝：

- 生产代码在对应 checkpoint 处调用 ``crash_point(name)``；
- 测试通过 ``crash`` fixture 武装某个名字，使 ``crash_point`` 抛出
  ``CrashInjected``。

没有武装任何点时 ``crash_point`` 恒为 no-op，不影响生产路径。
"""


class CrashInjected(Exception):
    """在命中的 checkpoint 上模拟进程崩溃。"""

    def __init__(self, name):
        super().__init__(f"crash injected at checkpoint: {name}")
        self.name = name


CHECKPOINT_JOURNAL_CREATED = "journal_created"
CHECKPOINT_MANIFEST_WRITTEN = "manifest_written"
CHECKPOINT_LIVE_FILE_TO_BACKUP = "live_file_moved_to_backup"
CHECKPOINT_STAGED_TO_LIVE = "staged_moved_to_live"
CHECKPOINT_SQLITE_BEFORE_COMMIT = "sqlite_before_commit"
CHECKPOINT_SQLITE_AFTER_COMMIT = "sqlite_after_commit"
CHECKPOINT_CLEANUP_BEFORE_DELETE_JOURNAL = "cleanup_before_delete_journal"
CHECKPOINT_HOMEPAGE_BEFORE_REPLACE = "homepage_before_replace"
CHECKPOINT_HOMEPAGE_AFTER_BACKUP = "homepage_after_backup"
CHECKPOINT_HOMEPAGE_AFTER_TEMP_FSYNC = "homepage_after_temp_fsync"
CHECKPOINT_HOMEPAGE_AFTER_REPLACE = "homepage_after_replace"
CHECKPOINT_HOMEPAGE_BEFORE_CLEANUP = "homepage_before_cleanup"

ALL_CRASH_POINTS = (
    CHECKPOINT_JOURNAL_CREATED,
    CHECKPOINT_MANIFEST_WRITTEN,
    CHECKPOINT_LIVE_FILE_TO_BACKUP,
    CHECKPOINT_STAGED_TO_LIVE,
    CHECKPOINT_SQLITE_BEFORE_COMMIT,
    CHECKPOINT_SQLITE_AFTER_COMMIT,
    CHECKPOINT_CLEANUP_BEFORE_DELETE_JOURNAL,
    CHECKPOINT_HOMEPAGE_BEFORE_REPLACE,
    CHECKPOINT_HOMEPAGE_AFTER_BACKUP,
    CHECKPOINT_HOMEPAGE_AFTER_TEMP_FSYNC,
    CHECKPOINT_HOMEPAGE_AFTER_REPLACE,
    CHECKPOINT_HOMEPAGE_BEFORE_CLEANUP,
)

_armed: set[str] = set()


def arm(name):
    """武装一个 checkpoint（仅测试调用）。"""
    if name not in ALL_CRASH_POINTS:
        raise ValueError(f"未知崩溃点：{name}")
    _armed.add(name)


def disarm_all():
    """解除所有 checkpoint（fixture 自动调用）。"""
    _armed.clear()


def crash_point(name):
    """在名为 name 的 checkpoint 处调用；已武装则抛 ``CrashInjected``。"""
    if name in _armed:
        raise CrashInjected(name)
