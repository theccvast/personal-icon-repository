"""普通设置 API 与主题注入测试（PRD 8.9、11.9、13.2、批次 12）。"""

import pytest

from icon_library.bootstrap import create_app
from icon_library.config import build_paths
from icon_library.copy import copy_config

DEFAULTS = {
    "notification_retention_limit": 100,
    "sync_record_retention_limit": 100,
    "auto_sync_interval_hours": 24,
    "max_concurrent_syncs": 2,
    "default_copy_link_mode": "id",
    "default_id_link_include_extension": False,
    "theme_mode": "system",
    "custom_copy_url": None,
    "sync_proxy_url": None,
}


@pytest.fixture
def client(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    return create_app(paths=paths).test_client(), paths


# ---- GET ----

def test_get_settings_defaults(client):
    c, _paths = client
    body = c.get("/api/settings").get_json()
    assert body == DEFAULTS
    assert "auth_password_hash" not in body
    assert "hd_icons_preset_auto_sync" not in body


def test_preset_auto_sync_not_a_global_setting(client):
    c, _paths = client
    resp = c.patch(
        "/api/settings", json={"hd_icons_preset_auto_sync": 1}
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "unknown_field"


# ---- PATCH 合法 ----

def test_patch_all_fields(client):
    c, _paths = client
    resp = c.patch(
        "/api/settings",
        json={
            "sync_record_retention_limit": 200,
            "auto_sync_interval_hours": 48,
            "max_concurrent_syncs": 4,
            "default_copy_link_mode": "path",
            "default_id_link_include_extension": True,
            "theme_mode": "dark",
            "custom_copy_url": "https://icons.example.com/",
            "sync_proxy_url": "http://proxy.example.com:8080",
        },
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["sync_record_retention_limit"] == 200
    assert body["auto_sync_interval_hours"] == 48
    assert body["max_concurrent_syncs"] == 4
    assert body["default_copy_link_mode"] == "path"
    assert body["default_id_link_include_extension"] is True
    assert body["theme_mode"] == "dark"
    assert body["custom_copy_url"] == "https://icons.example.com"  # 规范化去末尾 /
    assert body["sync_proxy_url"] == "http://proxy.example.com:8080"


def test_patch_partial_and_boolean_int(client):
    c, _paths = client
    resp = c.patch("/api/settings", json={"max_concurrent_syncs": 3})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["max_concurrent_syncs"] == 3
    assert body["sync_record_retention_limit"] == 100  # 未提交字段不变

    resp = c.patch(
        "/api/settings", json={"default_id_link_include_extension": 1}
    )
    assert resp.get_json()["default_id_link_include_extension"] is True


def test_patch_custom_url_empty_to_null(client):
    c, _paths = client
    assert c.patch(
        "/api/settings", json={"custom_copy_url": ""}
    ).get_json()["custom_copy_url"] is None
    assert c.patch(
        "/api/settings", json={"custom_copy_url": None}
    ).get_json()["custom_copy_url"] is None


@pytest.mark.parametrize(
    "url",
    [
        "http://proxy.example.com:8080",
        "https://user:pass@proxy.example.com:8443",
        "socks5://127.0.0.1:7890",
        "socks5h://proxy.example.com:1080",
    ],
)
def test_patch_sync_proxy_url_valid(client, url):
    c, _paths = client
    resp = c.patch("/api/settings", json={"sync_proxy_url": url})
    assert resp.status_code == 200
    assert resp.get_json()["sync_proxy_url"] == url


@pytest.mark.parametrize(
    "value",
    [
        "ftp://proxy.example.com:8080",
        "socks4://proxy.example.com:1080",
        "proxy.example.com:8080",
        "socks5://",
        "socks5://proxy.example.com:notaport",
    ],
)
def test_patch_sync_proxy_url_invalid_400(client, value):
    c, _paths = client
    resp = c.patch("/api/settings", json={"sync_proxy_url": value})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_setting"


def test_patch_sync_proxy_url_empty_to_null(client):
    c, _paths = client
    assert c.patch(
        "/api/settings", json={"sync_proxy_url": ""}
    ).get_json()["sync_proxy_url"] is None
    assert c.patch(
        "/api/settings", json={"sync_proxy_url": None}
    ).get_json()["sync_proxy_url"] is None


# ---- PATCH 非法 ----

@pytest.mark.parametrize(
    "field,value",
    [
        ("sync_record_retention_limit", 9),
        ("sync_record_retention_limit", 1001),
        ("sync_record_retention_limit", "100"),
        ("sync_record_retention_limit", 1.5),
        ("sync_record_retention_limit", True),
        ("auto_sync_interval_hours", 0),
        ("auto_sync_interval_hours", 169),
        ("max_concurrent_syncs", 0),
        ("max_concurrent_syncs", -1),
        ("default_copy_link_mode", "url"),
        ("theme_mode", "blue"),
        ("custom_copy_url", "example.com"),
        ("custom_copy_url", "ftp://example.com"),
        ("custom_copy_url", "https://example.com/path"),
    ],
)
def test_patch_invalid_values_400(client, field, value):
    c, _paths = client
    resp = c.patch("/api/settings", json={field: value})
    assert resp.status_code == 400, (field, value)
    error = resp.get_json()["error"]
    assert error["code"] == "invalid_setting"
    assert error["details"]["field"] == field


def test_patch_unknown_field_400(client):
    c, _paths = client
    resp = c.patch("/api/settings", json={"auth_password_hash": "x"})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "unknown_field"
    assert resp.get_json()["error"]["details"]["fields"] == ["auth_password_hash"]


def test_patch_empty_body_400(client):
    c, _paths = client
    assert c.patch("/api/settings", json={}).status_code == 400
    assert c.patch("/api/settings", json=None).status_code == 400


def test_patch_atomic_no_partial_write(client):
    c, paths = client
    resp = c.patch(
        "/api/settings",
        json={"sync_record_retention_limit": 500, "theme_mode": "blue"},
    )
    assert resp.status_code == 400
    body = c.get("/api/settings").get_json()
    assert body["sync_record_retention_limit"] == 100  # 合法字段也未落库
    assert body["theme_mode"] == "system"


# ---- copy_config 联动（PRD 8.4.4） ----

def test_copy_config_follows_settings(client, monkeypatch):
    c, paths = client
    monkeypatch.setenv("CUSTOM_URL", "https://env.example.com")
    resp = c.patch(
        "/api/settings",
        json={
            "custom_copy_url": "https://custom.example.com/",
            "default_copy_link_mode": "path",
            "default_id_link_include_extension": True,
        },
    )
    assert resp.status_code == 200
    with c.application.test_request_context():
        config = copy_config(paths)
    assert config["root_url"] == "https://custom.example.com"  # 设置优先于环境变量
    assert config["default_mode"] == "path"
    assert config["id_include_extension"] is True


def test_copy_config_env_fallback(client, monkeypatch):
    c, paths = client
    monkeypatch.setenv("CUSTOM_URL", "https://env.example.com/")
    c.patch("/api/settings", json={"custom_copy_url": None})
    with c.application.test_request_context():
        config = copy_config(paths)
    assert config["root_url"] == "https://env.example.com"


# ---- 主题注入（PRD 8.9） ----

def test_theme_mode_injected_in_pages(client):
    c, _paths = client
    c.post("/api/auth/skip-setup")  # 全新卷引导标志：跳过后再访问管理页
    html = c.get("/icons").get_data(as_text=True)
    assert 'theme: "system"' in html

    c.patch("/api/settings", json={"theme_mode": "dark"})
    html = c.get("/icons").get_data(as_text=True)
    assert 'theme: "dark"' in html


def test_site_name_env_injected_in_page_title(tmp_path, monkeypatch):
    monkeypatch.setenv("ICON_REPOSITORY_SITE_NAME", "My Icons")
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    c = create_app(paths=paths).test_client()
    c.post("/api/auth/skip-setup")
    html = c.get("/icons").get_data(as_text=True)
    assert "<title>My Icons</title>" in html


def test_site_name_defaults_to_english_in_page_title(tmp_path, monkeypatch):
    monkeypatch.delenv("ICON_REPOSITORY_SITE_NAME", raising=False)
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    c = create_app(paths=paths).test_client()
    c.post("/api/auth/skip-setup")
    html = c.get("/icons").get_data(as_text=True)
    assert "<title>Personal Icon Repository</title>" in html
