"""B-008：验证 Settings 清理与 trash_retention_days。"""

import pytest

from icon_library import errors, schema, settings


@pytest.fixture
def initialized_paths(app_paths):
    schema.initialize(app_paths)
    return app_paths


def test_read_settings_trash_retention_default(initialized_paths):
    row = settings.read_settings(initialized_paths)
    assert row["trash_retention_days"] == 30


def test_public_settings_excludes_password_and_id(initialized_paths):
    public = settings.public_settings(initialized_paths)
    assert "auth_password_hash" not in public
    assert "id" not in public
    assert public["trash_retention_days"] == 30
    assert public["default_id_link_include_extension"] is False


def test_trash_retention_days_roundtrip(initialized_paths):
    settings.update_settings(initialized_paths, {"trash_retention_days": 7})
    assert settings.read_settings(initialized_paths)["trash_retention_days"] == 7


def test_trash_retention_days_below_min_rejected(initialized_paths):
    with pytest.raises(errors.ApiError) as exc:
        settings.update_settings(initialized_paths, {"trash_retention_days": 0})
    assert exc.value.code == "invalid_setting"


def test_trash_retention_days_above_max_rejected(initialized_paths):
    with pytest.raises(errors.ApiError) as exc:
        settings.update_settings(initialized_paths, {"trash_retention_days": 366})
    assert exc.value.code == "invalid_setting"


@pytest.mark.parametrize("field", [
    "sync_record_retention_limit",
    "auto_sync_interval_hours",
    "max_concurrent_syncs",
    "sync_proxy_url",
])
def test_old_sync_fields_rejected(initialized_paths, field):
    with pytest.raises(errors.ApiError) as exc:
        settings.update_settings(initialized_paths, {field: 1})
    assert exc.value.code == "unknown_field"


def test_kept_fields_roundtrip(initialized_paths):
    settings.update_settings(initialized_paths, {
        "theme_mode": "dark",
        "notification_retention_limit": 50,
        "default_copy_link_mode": "path",
    })
    row = settings.read_settings(initialized_paths)
    assert row["theme_mode"] == "dark"
    assert row["notification_retention_limit"] == 50
    assert row["default_copy_link_mode"] == "path"
