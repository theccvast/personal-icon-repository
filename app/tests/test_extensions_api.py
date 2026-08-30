"""Phase S 复查 9.6：Browser Extension Access 配置 API。"""

from icon_library.auth import hash_password
from icon_library.integrations.homepage import config as homepage_config


def test_get_browser_access_initial(app, app_paths):
    resp = app.test_client().get("/api/extensions/browser-access")
    assert resp.status_code == 200
    assert resp.get_json() == {"enabled": False, "has_password": False}


def test_enable_with_password(app, app_paths):
    resp = app.test_client().post(
        "/api/extensions/browser-access", json={"enabled": True, "password": "secret"}
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body == {"enabled": True, "has_password": True}
    # 不泄露明文或哈希
    assert "password" not in body and "password_hash" not in body
    config = homepage_config.read_config(app_paths)
    assert config["browser_extension_enabled"] is True
    assert config["browser_extension_password_hash"].startswith("scrypt$")


def test_enable_without_password_rejected(app, app_paths):
    resp = app.test_client().post("/api/extensions/browser-access", json={"enabled": True})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "password_required"


def test_clear_password(app, app_paths):
    homepage_config.update_config(
        app_paths,
        {
            "browser_extension_enabled": False,
            "browser_extension_password_hash": hash_password("old"),
        },
    )
    resp = app.test_client().post("/api/extensions/browser-access", json={"password": ""})
    assert resp.status_code == 200
    config = homepage_config.read_config(app_paths)
    assert config["browser_extension_password_hash"] is None


def test_invalid_enabled_type(app, app_paths):
    resp = app.test_client().post(
        "/api/extensions/browser-access", json={"enabled": "yes"}
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_enabled"
