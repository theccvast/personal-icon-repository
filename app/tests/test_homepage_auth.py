"""Phase T：Browser Extension Access Auth（T-013）与 T-002。"""

import pytest

from icon_library import db
from icon_library.auth import hash_password


@pytest.fixture(autouse=True)
def _no_builtin_resolver(app):
    """禁用内置 URL 解析器源，避免 Browser init 对真实端点发起物化下载。"""
    paths = app.extensions["icon_library"]["paths"]
    conn = db.connect(paths)
    try:
        conn.execute("UPDATE source SET enabled = 0 WHERE provider_type = 'url_icon_resolver'")
        conn.commit()
    finally:
        conn.close()
from icon_library.integrations.homepage import config as homepage_config
from icon_library.transactions import transaction


def _set_global_password(app_paths):
    with transaction(app_paths) as conn:
        conn.execute(
            "UPDATE settings SET auth_password_hash = ? WHERE id = 1",
            (hash_password("admin-password"),),
        )


@pytest.fixture
def enabled_extension(app, app_paths):
    """启用 Browser Extension Access 并设置专用密码。"""
    homepage_config.update_config(
        app_paths,
        {
            "browser_extension_enabled": True,
            "browser_extension_password_hash": hash_password("extension-secret"),
        },
    )
    return app_paths


def test_extension_wrong_password_401(app, enabled_extension):
    resp = app.test_client().post(
        "/api/browser/init",
        json={"url": "https://github.com", "title": "GitHub"},
        headers={"X-PIR-Password": "wrong"},
    )
    assert resp.status_code == 401


def test_extension_no_password_401(app, enabled_extension):
    resp = app.test_client().post(
        "/api/browser/init",
        json={"url": "https://github.com", "title": "GitHub"},
    )
    assert resp.status_code == 401


def test_extension_correct_password_allowed_endpoint(app, enabled_extension):
    resp = app.test_client().post(
        "/api/browser/init",
        json={"url": "https://github.com", "title": "GitHub"},
        headers={"X-PIR-Password": "extension-secret"},
    )
    assert resp.status_code != 401  # Homepage 未就绪也不应 401/403
    assert resp.status_code != 403


def test_extension_cannot_delete_source_via_extension_auth(app, app_paths):
    _set_global_password(app_paths)
    homepage_config.update_config(
        app_paths,
        {
            "browser_extension_enabled": True,
            "browser_extension_password_hash": hash_password("extension-secret"),
        },
    )
    client = app.test_client()
    resp = client.delete(
        "/api/sources/S_00000000",
        headers={"X-PIR-Password": "extension-secret"},
    )
    # 管理面使用 PIR 全局密码；extension 专用密码不匹配 → 401
    assert resp.status_code == 401


def test_extension_cannot_delete_icon_via_extension_auth(app, app_paths):
    _set_global_password(app_paths)
    homepage_config.update_config(
        app_paths,
        {
            "browser_extension_enabled": True,
            "browser_extension_password_hash": hash_password("extension-secret"),
        },
    )
    client = app.test_client()
    resp = client.delete(
        "/api/icons/I_00000000",
        headers={"X-PIR-Password": "extension-secret"},
    )
    assert resp.status_code == 401


def test_extension_disabled_returns_not_intercepted(app, app_paths):
    resp = app.test_client().post(
        "/api/browser/init",
        json={"url": "https://github.com", "title": "GitHub"},
    )
    # 未启用时沿原 auth guard；未设全局密码则放行
    assert resp.status_code != 401
