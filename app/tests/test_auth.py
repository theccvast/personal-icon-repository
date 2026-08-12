"""认证与访问保护集成测试（PRD 7.1、13.1、批次 10）。"""

import time

import pytest

from icon_library import auth, db
from icon_library.bootstrap import create_app
from icon_library.config import build_paths
from icon_library.transactions import transaction

from .support import png_bytes, write_upload_file

PASSWORD = "secret123"
NEW_PASSWORD = "newsecret123"
HASH_64 = "a" * 64


@pytest.fixture
def paths(tmp_path):
    # 不预初始化：让 create_app 首次初始化，以验证“全新数据卷”引导逻辑
    return build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")


@pytest.fixture
def client(paths):
    return create_app(paths=paths).test_client()


def add_upload_icon(paths, filename="up.png"):
    write_upload_file(paths, filename, png_bytes())
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
            " content_hash, source_status, user_status)"
            " VALUES ('I_00000001', 'upload', ?, ?, ?, 'alive', 'alive')",
            (filename, filename, HASH_64),
        )
        conn.execute(
            "INSERT INTO icon_location (library_id, local_path, icon_id,"
            " source_path, source_blob_id) VALUES ('upload', ?, 'I_00000001',"
            " NULL, NULL)",
            (filename,),
        )


def set_password(client, password=PASSWORD):
    resp = client.post("/api/settings/password", json={"new_password": password})
    assert resp.status_code == 200


def login(client, password=PASSWORD):
    resp = client.post("/api/auth/login", json={"password": password})
    assert resp.status_code == 200


def session_token(client):
    cookie = client.get_cookie(auth.SESSION_COOKIE)
    return cookie.value if cookie else None


# ---- 引导页（全新数据卷首次启动）----


def test_fresh_database_guides_to_setup(client):
    resp = client.get("/icons")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]
    resp = client.get("/login")
    assert resp.status_code == 200
    assert "设置访问密码" in resp.get_data(as_text=True)


def test_skip_setup_clears_guide(client, paths):
    assert client.post("/api/auth/skip-setup").status_code == 204
    assert client.get("/icons").status_code == 200
    # 重启（同路径新实例）不再引导
    app2 = create_app(paths=paths)
    assert app2.test_client().get("/icons").status_code == 200


def test_login_page_redirects_when_no_guide(client):
    client.post("/api/auth/skip-setup")
    resp = client.get("/login")
    assert resp.status_code == 302
    assert resp.headers["Location"].startswith("/icons")


def test_next_rejects_external_paths(client):
    html = client.get("/login?next=https://evil.com/x").get_data(as_text=True)
    assert "https://evil.com" not in html
    assert "/icons" in html
    html = client.get("/login?next=//evil.com").get_data(as_text=True)
    assert "//evil.com" not in html


# ---- 设置密码后访问保护 ----


def test_set_password_enables_auth(client):
    set_password(client)
    resp = client.get("/icons")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]
    resp = client.get("/api/icons")
    assert resp.status_code == 401
    assert resp.get_json()["error"]["code"] == "unauthorized"
    assert client.post("/api/auth/login", json={"password": "wrong1234"}).status_code == 401
    login(client)
    assert client.get("/icons").status_code == 200
    assert client.get("/api/icons").status_code == 200
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/icons").status_code == 401


def test_login_failure_rate_limit_blocks(client, monkeypatch):
    set_password(client)
    monkeypatch.setattr(auth, "LOGIN_FAIL_MAX_ATTEMPTS", 2)
    monkeypatch.setattr(auth, "LOGIN_FAIL_DELAY_SECONDS", 0)
    auth._login_failures.clear()
    assert client.post("/api/auth/login", json={"password": "wrong1"}).status_code == 401
    assert client.post("/api/auth/login", json={"password": "wrong2"}).status_code == 401
    resp = client.post("/api/auth/login", json={"password": PASSWORD})
    assert resp.status_code == 429
    assert resp.get_json()["error"]["code"] == "login_rate_limited"


def test_login_success_clears_failure_count(client, monkeypatch):
    set_password(client)
    monkeypatch.setattr(auth, "LOGIN_FAIL_MAX_ATTEMPTS", 2)
    monkeypatch.setattr(auth, "LOGIN_FAIL_DELAY_SECONDS", 0)
    auth._login_failures.clear()
    assert client.post("/api/auth/login", json={"password": "wrong1"}).status_code == 401
    assert client.post("/api/auth/login", json={"password": PASSWORD}).status_code == 200
    # 成功登录清空计数：再次失败不会立刻触发锁定
    assert client.post("/api/auth/login", json={"password": "wrong2"}).status_code == 401


def test_password_stored_as_scrypt_hash(client, paths):
    set_password(client)
    with transaction(paths) as conn:
        row = conn.execute(
            "SELECT auth_password_hash FROM settings WHERE id = 1"
        ).fetchone()
    stored = row["auth_password_hash"]
    assert stored.startswith("scrypt$")
    assert auth.verify_password(PASSWORD, stored)
    assert not auth.verify_password("wrong1234", stored)


def test_password_min_length(client):
    resp = client.post("/api/settings/password", json={"new_password": "short"})
    assert resp.status_code == 400
    resp = client.post("/api/settings/password", json={"new_password": "12345678"})
    assert resp.status_code == 200


# ---- 会话过期与重启失效 ----


def test_session_expiry(client):
    set_password(client)
    login(client)
    assert client.get("/api/icons").status_code == 200
    token = session_token(client)
    assert token is not None
    auth._sessions[token] = time.time() - 1
    assert client.get("/api/icons").status_code == 401


def test_restart_loses_sessions(paths):
    app1 = create_app(paths=paths)
    c1 = app1.test_client()
    set_password(c1)
    login(c1)
    assert c1.get("/api/icons").status_code == 200
    # 新实例（模拟容器重启）→ 内存会话全部失效
    app2 = create_app(paths=paths)
    assert app2.test_client().get("/api/icons").status_code == 401


# ---- 修改 / 清除密码 ----


def test_change_password_requires_current_and_invalidates_sessions(client):
    set_password(client)
    login(client)
    assert client.get("/api/icons").status_code == 200
    resp = client.post(
        "/api/settings/password",
        json={"current_password": "wrong1234", "new_password": NEW_PASSWORD},
    )
    assert resp.status_code == 401
    resp = client.post(
        "/api/settings/password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert resp.status_code == 200
    assert client.get("/api/icons").status_code == 401
    assert client.post("/api/auth/login", json={"password": PASSWORD}).status_code == 401
    login(client, NEW_PASSWORD)
    assert client.get("/api/icons").status_code == 200


def test_clear_password_returns_open(client, paths):
    set_password(client)
    login(client)
    resp = client.post(
        "/api/settings/password", json={"current_password": PASSWORD}
    )
    assert resp.status_code == 200
    assert client.get("/icons").status_code == 200
    assert client.get("/api/icons").status_code == 200
    with transaction(paths) as conn:
        row = conn.execute(
            "SELECT auth_password_hash FROM settings WHERE id = 1"
        ).fetchone()
    assert row["auth_password_hash"] is None


# ---- 外链与公开端点不受影响 ----


def test_external_links_and_public_endpoints_open_when_auth_enabled(client, paths):
    add_upload_icon(paths)
    set_password(client)
    assert client.get("/u/up.png").status_code == 200
    assert client.get("/I_00000001").status_code == 200
    assert client.get("/api/health").status_code == 200
    status = client.get("/api/auth/status").get_json()
    assert status == {"auth_enabled": True, "authenticated": False}
    login(client)
    status = client.get("/api/auth/status").get_json()
    assert status == {"auth_enabled": True, "authenticated": True}


def test_guard_returns_503_when_database_unavailable(monkeypatch, client):
    def broken_connect(_paths):
        raise db.DatabaseUnavailableError("core down")

    monkeypatch.setattr("icon_library.db.connect", broken_connect)
    assert client.get("/icons").status_code == 503
    assert client.get("/api/icons").status_code == 503
    assert client.get("/api/health").status_code == 503
