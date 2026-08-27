"""批次 14 API 端点全集与认证/错误语义契约测试（PRD 13.1/13.2、验收标准 14 章）。

端点全集对照 PRD 13.1/13.2 清单与设计内扩展白名单（url_map 断言，防端点漂移）；
认证语义（未认证 401 JSON、管理页 302 /login、公开放行）；错误体统一结构抽查。
与各端点单点测试互补，不重复具体业务场景。
"""

import pytest

from icon_library.bootstrap import create_app
from icon_library.transactions import transaction

from .support import make_paths, png_bytes

PASSWORD = "surface-secret"
HASH_64 = "a" * 64

# PRD 13.1 + 13.2 必需端点：(方法, Flask 路由规则)
REQUIRED_API = {
    # 13.1 认证
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/logout"),
    ("GET", "/api/auth/status"),
    ("POST", "/api/settings/password"),
    # 13.2 Libraries
    ("GET", "/api/libraries"),
    ("POST", "/api/libraries"),
    ("GET", "/api/libraries/<raw_id>"),
    ("PATCH", "/api/libraries/<raw_id>"),
    ("DELETE", "/api/libraries/<raw_id>"),
    ("POST", "/api/libraries/<raw_id>/sync"),
    ("POST", "/api/libraries/<raw_id>/sync/cancel"),
    # 13.2 Icons
    ("GET", "/api/icons"),
    ("PATCH", "/api/icons/<raw_id>"),
    ("DELETE", "/api/icons/<raw_id>"),
    ("GET", "/api/icons/<raw_id>/thumbnail"),
    ("GET", "/api/icons/<raw_id>/source"),
    # 13.2 Upload / 手动检查 / 重复候选
    ("POST", "/api/upload"),
    ("POST", "/api/checks"),
    ("POST", "/api/duplicate-ignore"),
    ("DELETE", "/api/duplicate-ignore/<int:record_id>"),
    # 13.2 待处理 / 通知 / 设置 / 同步状态
    ("GET", "/api/pending"),
    ("POST", "/api/pending/<path:raw_id>/resolve"),
    ("GET", "/api/notifications"),
    ("POST", "/api/notifications/<int:notification_id>/read"),
    ("GET", "/api/settings"),
    ("PATCH", "/api/settings"),
    ("GET", "/api/sync/status"),
    ("GET", "/api/sync/stream"),
}

# 设计内扩展端点白名单（不属于 13.1/13.2 清单，验收时一并核对）
EXTENSION_API = {
    ("POST", "/api/auth/skip-setup"),
    ("POST", "/api/libraries/remote-dirs"),
    ("GET", "/api/libraries/<raw_id>/identity"),
    ("POST", "/api/libraries/<raw_id>/identity/rebuild"),
    ("POST", "/api/notifications/read-all"),
    ("POST", "/api/upload/suggest-name"),
    ("POST", "/api/upload/from-url"),
    ("GET", "/api/health"),
}

REQUIRED_PAGES = {
    ("GET", "/"),
    ("GET", "/login"),
    ("GET", "/icons"),
}

REQUIRED_ASSETS = {
    ("GET", "/<raw_id>"),
    ("GET", "/<raw_id>.<extension>"),
    ("GET", "/u/<filename>"),
    ("GET", "/l/<library_id>/<path:relative_path>"),
}


@pytest.fixture
def paths(tmp_path):
    return make_paths(tmp_path)


@pytest.fixture
def client(paths):
    return create_app(paths=paths).test_client()


def _url_map_rules(app):
    return {
        (rule.methods & {"GET", "POST", "PATCH", "DELETE", "PUT"} and
         next(iter(rule.methods & {"GET", "POST", "PATCH", "DELETE", "PUT"})),
         rule.rule)
        for rule in app.url_map.iter_rules()
        if any(m in rule.methods for m in ("GET", "POST", "PATCH", "DELETE", "PUT"))
    }


# ---- 端点全集 ----

def test_required_api_endpoints_present(client):
    app = client.application
    rules = _url_map_rules(app)
    missing = REQUIRED_API - rules
    assert not missing, f"PRD 13.1/13.2 缺失端点: {sorted(missing)}"


def test_api_surface_whitelist_no_unknown_endpoints(client):
    """所有 /api/* 路由必须属于必需集或扩展白名单，防无登记端点漂移。"""
    app = client.application
    rules = _url_map_rules(app)
    api_rules = {r for r in rules if r[1].startswith("/api/")}
    unknown = api_rules - REQUIRED_API - EXTENSION_API
    assert not unknown, f"未登记 /api/* 端点: {sorted(unknown)}"


def test_page_and_asset_routes_present(client):
    app = client.application
    rules = _url_map_rules(app)
    missing_pages = REQUIRED_PAGES - rules
    missing_assets = REQUIRED_ASSETS - rules
    assert not missing_pages, f"缺失页面路由: {sorted(missing_pages)}"
    assert not missing_assets, f"缺失外链路由: {sorted(missing_assets)}"


# ---- 认证语义（验收标准 14 章、PRD 7.1） ----

def _set_password(client):
    resp = client.post("/api/settings/password", json={"new_password": PASSWORD})
    assert resp.status_code == 200


def _login(client):
    resp = client.post("/api/auth/login", json={"password": PASSWORD})
    assert resp.status_code == 200
    return resp.headers.get("Set-Cookie", "").split(";")[0]


def test_unset_password_admin_open(client):
    resp = client.get("/api/icons")
    assert resp.status_code == 200
    assert client.get("/icons").status_code == 200


def test_protected_api_returns_401_json(client):
    _set_password(client)
    resp = client.get("/api/libraries")
    assert resp.status_code == 401
    body = resp.get_json()
    assert body["error"]["code"] == "unauthorized"
    assert resp.headers["Content-Type"].startswith("application/json")
    assert "login" not in resp.headers.get("Location", "")


def test_protected_pages_redirect_to_login(client):
    _set_password(client)
    for path in ("/libraries", "/icons", "/pending", "/notifications", "/settings"):
        resp = client.get(path)
        assert resp.status_code == 302
        assert resp.headers["Location"].startswith("/login?next=")


def test_root_redirects_by_session(client):
    _set_password(client)
    resp = client.get("/")
    assert resp.status_code == 302
    assert resp.headers["Location"].startswith("/login")
    cookie = _login(client)
    resp = client.get("/", headers={"Cookie": cookie})
    assert resp.status_code == 302
    assert resp.headers["Location"].startswith("/icons")


def test_public_endpoints_open_without_auth(client):
    _set_password(client)
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/auth/status").status_code == 200
    resp = client.get("/I_deadbeef")
    assert resp.status_code == 200  # 外链无认证，未命中返回默认 SVG
    assert client.get("/static/css/app.css").status_code == 200


# ---- 错误体统一结构（验收标准 14 章、PRD 13.5） ----

def _assert_error_body(resp, status_code, code):
    assert resp.status_code == status_code
    body = resp.get_json()
    assert set(body.keys()) == {"error"}
    assert set(body["error"].keys()) == {"code", "message", "details"}
    assert body["error"]["code"] == code
    text = resp.get_data(as_text=True)
    assert "Traceback" not in text and "sqlite3" not in text


def test_error_400_structure(client):
    resp = client.get("/api/icons", query_string={"page_size": 0})
    _assert_error_body(resp, 400, "invalid_page_size")


def test_icon_source_serves_git_icon(client, paths):
    """放大预览端点对 Git 图标同样返回原图字节（PRD 13.2）。"""
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO library (library_id, original_name, display_name,"
            " source_type, source_url, directory_name, tracked_branch,"
            " last_remote_revision, last_sync_attempt_at, last_successful_sync_at,"
            " auto_sync_enabled)"
            " VALUES ('L_aaaaaaaa', 'Demo', 'Demo', 'git',"
            " 'https://example.com/repo', 'lib', 'main', ?, 0, 0, 0)",
            (HASH_64,),
        )
        conn.execute(
            "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
            " content_hash, source_status, user_status)"
            " VALUES ('I_00000001', 'L_aaaaaaaa', 'a.png', 'a.png', ?,"
            " 'alive', 'alive')",
            (HASH_64,),
        )
        conn.execute(
            "INSERT INTO icon_location (library_id, local_path, icon_id,"
            " source_path, source_blob_id)"
            " VALUES ('L_aaaaaaaa', 'icons/a.png', 'I_00000001',"
            " 'icons/a.png', 'b' * 40)",
        )
    target = paths.libraries_dir / "lib" / "icons" / "a.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(png_bytes())
    resp = client.get("/api/icons/I_00000001/source")
    assert resp.status_code == 200
    assert resp.mimetype == "image/png"
    assert resp.data == png_bytes()


def test_error_404_structure(client):
    resp = client.get("/api/icons/I_00000000/thumbnail")
    _assert_error_body(resp, 404, "icon_not_found")


def test_error_409_structure(client, paths):
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO library (library_id, original_name, display_name,"
            " source_type, source_url, directory_name, tracked_branch,"
            " last_remote_revision, last_sync_attempt_at,"
            " last_successful_sync_at, auto_sync_enabled)"
            " VALUES ('L_aaaaaaaa', 'repo', 'repo', 'git',"
            " 'https://example.com/repo.git', 'repo', 'main', 'a' * 40,"
            " 0, 0, 1)"
        )

    def add_git_icon(icon_id, display_name):
        with transaction(paths) as conn:
            conn.execute(
                "INSERT INTO icon (icon_id, library_id, original_name,"
                " display_name, content_hash, source_status, user_status)"
                " VALUES (?, 'L_aaaaaaaa', ?, ?, ?, 'alive', 'alive')",
                (icon_id, display_name, display_name, HASH_64),
            )
            conn.execute(
                "INSERT INTO icon_location (library_id, local_path, icon_id,"
                " source_path, source_blob_id) VALUES ('L_aaaaaaaa', ?, ?, ?, 'b' * 40)",
                (f"path/{icon_id}.svg", icon_id, f"path/{icon_id}.svg"),
            )

    add_git_icon("I_00000001", "Icon One")
    add_git_icon("I_00000002", "icon one")  # 同源同显示名（NOCASE）
    resp = client.patch("/api/icons/I_00000002", json={"display_name": "ICON ONE"})
    _assert_error_body(resp, 409, "conflict_name_exists")


def test_error_413_structure(client):
    import io

    data = {
        "files": [(io.BytesIO(b"\x00" * (10 * 1024 * 1024 + 1)), "big.png")]
    }
    resp = client.post(
        "/api/upload", data=data, content_type="multipart/form-data"
    )
    _assert_error_body(resp, 413, "file_too_large")
