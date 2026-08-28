"""A-005：验证 Crash Injection 工具能在全部 checkpoint 精确注入。"""

import pytest

from icon_library import fault
from tests.crash_injection import CrashInjected


def _publish_flow():
    """模拟 Local Publish 依次经过 7 个 checkpoint。"""
    for name in fault.ALL_CRASH_POINTS:
        fault.crash_point(name)


def test_crash_points_noop_when_not_armed():
    _publish_flow()


def test_crash_injected_at_armed_point(crash):
    crash.at(fault.CHECKPOINT_MANIFEST_WRITTEN)
    with pytest.raises(CrashInjected) as exc:
        _publish_flow()
    assert exc.value.name == fault.CHECKPOINT_MANIFEST_WRITTEN


def test_each_checkpoint_can_be_armed(crash):
    for name in fault.ALL_CRASH_POINTS:
        crash.at(name)
        with pytest.raises(CrashInjected) as exc:
            _publish_flow()
        assert exc.value.name == name
        crash.clear()


def test_known_checkpoints_complete():
    assert set(fault.ALL_CRASH_POINTS) == {
        "journal_created",
        "manifest_written",
        "live_file_moved_to_backup",
        "staged_moved_to_live",
        "sqlite_before_commit",
        "sqlite_after_commit",
        "cleanup_before_delete_journal",
        "homepage_before_replace",
        "homepage_after_backup",
        "homepage_after_temp_fsync",
        "homepage_after_replace",
        "homepage_before_cleanup",
    }


def test_arm_unknown_checkpoint_rejected():
    with pytest.raises(ValueError):
        fault.arm("bogus")
