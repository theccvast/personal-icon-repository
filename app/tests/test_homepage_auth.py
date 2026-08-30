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


def _login(client):
    resp = client.post("/api/auth/login", json={"password": "admin-password"})
    assert resp.status_code == 200


def test_dual_auth_search_next_management_or_extension(app, app_paths, enabled_extension):
    _set_global_password(app_paths)
    client = app.test_client()
    # 无认证 → 401
    resp = client.post("/api/search/next", json={"group_id": "grp_x", "position": 0})
    assert resp.status_code == 401
    # 扩展密码正确 → 通过认证进入业务层（未知组 404）
    resp = client.post(
        "/api/search/next",
        json={"group_id": "grp_x", "position": 0},
        headers={"X-PIR-Password": "extension-secret"},
    )
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "group_not_found"
    # 扩展密码错误 → 401
    resp = client.post(
        "/api/search/next",
        json={"group_id": "grp_x", "position": 0},
        headers={"X-PIR-Password": "wrong"},
    )
    assert resp.status_code == 401
    # 管理会话 → 通过认证进入业务层（未知组 404）
    _login(client)
    resp = client.post("/api/search/next", json={"group_id": "grp_x", "position": 0})
    assert resp.status_code == 404


def test_dual_auth_candidate_thumbnail_management_or_extension(app, app_paths, enabled_extension):
    _set_global_password(app_paths)
    client = app.test_client()
    resp = client.get("/api/candidates/grp_x/cand_x/thumbnail")
    assert resp.status_code == 401
    resp = client.get(
        "/api/candidates/grp_x/cand_x/thumbnail",
        headers={"X-PIR-Password": "extension-secret"},
    )
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "group_not_found"
    resp = client.get(
        "/api/candidates/grp_x/cand_x/thumbnail",
        headers={"X-PIR-Password": "wrong"},
    )
    assert resp.status_code == 401
    _login(client)
    resp = client.get("/api/candidates/grp_x/cand_x/thumbnail")
    assert resp.status_code == 404


def test_extension_disabled_returns_404(app, app_paths):
    resp = app.test_client().post(
        "/api/browser/init",
        json={"url": "https://github.com", "title": "GitHub"},
    )
    # 未启用 Browser Extension Access 时功能关闭，不允许无认证访问
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "extension_disabled"


def test_extension_full_surface_documented():
    from icon_library.auth import EXTENSION_CAPABLE_API_PATHS, EXTENSION_CAPABLE_API_PREFIXES
    from icon_library.integrations.homepage.auth import ALLOWED_ENDPOINTS

    # /api/browser/* 固定端点
    assert ("POST", "/api/browser/init") in ALLOWED_ENDPOINTS
    assert ("POST", "/api/browser/submit") in ALLOWED_ENDPOINTS
    # 双认证端点（扩展实际调用的管理面 API）
    assert "/api/search/next" in EXTENSION_CAPABLE_API_PATHS
    assert EXTENSION_CAPABLE_API_PREFIXES == ("/api/candidates/",)
