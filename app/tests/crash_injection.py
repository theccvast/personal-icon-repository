"""A-005 Crash Injection 测试辅助（方案 A）。

提供武装/解除 Local Publish 崩溃点的测试接口。未来的 ``local_publish.py``
在关键阶段调用 ``icon_library.fault.crash_point(name)``；测试通过 ``crash``
fixture 武装某点，使该调用抛出 ``CrashInjected``。
"""

from icon_library import fault

CrashInjected = fault.CrashInjected
ALL_CRASH_POINTS = fault.ALL_CRASH_POINTS
CHECKPOINT_JOURNAL_CREATED = fault.CHECKPOINT_JOURNAL_CREATED
CHECKPOINT_MANIFEST_WRITTEN = fault.CHECKPOINT_MANIFEST_WRITTEN
CHECKPOINT_LIVE_FILE_TO_BACKUP = fault.CHECKPOINT_LIVE_FILE_TO_BACKUP
CHECKPOINT_STAGED_TO_LIVE = fault.CHECKPOINT_STAGED_TO_LIVE
CHECKPOINT_SQLITE_BEFORE_COMMIT = fault.CHECKPOINT_SQLITE_BEFORE_COMMIT
CHECKPOINT_SQLITE_AFTER_COMMIT = fault.CHECKPOINT_SQLITE_AFTER_COMMIT
CHECKPOINT_CLEANUP_BEFORE_DELETE_JOURNAL = (
    fault.CHECKPOINT_CLEANUP_BEFORE_DELETE_JOURNAL
)


class CrashInjector:
    """武装/解除崩溃点的测试注入器（由 ``crash`` fixture 提供）。"""

    def __init__(self):
        self._module = fault
        self.clear()

    def at(self, name):
        """武装名为 name 的 checkpoint，命中即抛 CrashInjected。"""
        self._module.arm(name)
        return self

    def clear(self):
        """解除全部 checkpoint。"""
        self._module.disarm_all()
        return self
