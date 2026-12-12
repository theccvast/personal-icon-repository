"""Phase U：API Surface 收口防回归（U-001 / U-002 / U-005）。"""

import hashlib
import io

import pytest
from PIL import Image

from icon_library import schema, source
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.publish import publish_create


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def initialized(upload_source_paths):
    return upload_source_paths


def _create_icon(initialized, tmp_path, filename):
    src = tmp_path / "staged.png"
    src.write_bytes(_png())
    icon_id = "I_" + hashlib.sha1(filename.encode()).hexdigest()[:8]
    publish_create(
        initialized,
        icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename=filename,
        content_hash="a" * 64,
        staged_source=src,
    )
    return icon_id


# ---- U-001：/api/icons 列表必须是 Local Icon Object 语义，不暴露旧 Library 字段 ----


def test_icons_list_uses_object_semantics_no_old_fields(initialized, tmp_path, client):
    _create_icon(initialized, tmp_path, "github.png")
    items = client.get("/api/icons?status=all").get_json()["items"]
    assert len(items) == 1
    item = items[0]
    # 2.0 Local Icon Object 字段
    # 1.0 前端兼容字段由后端补充（display_name/thumbnail_url 等），2.0 本体字段保持不变
    assert set(item) >= {
        "icon_id",
        "filename",
        "format",
        "status",
        "file_status",
        "content_hash",
        "source_url",
        "trashed_at",
        "retention_expired",
    }
    assert item["display_name"] == "github.png"
    assert item["thumbnail_url"].endswith("/thumbnail")
    # 不得暴露旧 Library 字段
    for old in ("source_status", "user_status"):
        assert old not in item, f"/api/icons 不应暴露旧字段 {old}"


# ---- U-002：/api/sources 使用 Source / Provider 语义 ----


def _create_source(initialized):
    return source.create_source(
        initialized,
        name="github",
        source_type="git",
        provider_type="github",
        config={"repository_url": "https://github.com/a/b", "branch": "main"},
    )


def test_sources_list_uses_source_provider_semantics(initialized, client):
    _create_source(initialized)
    items = client.get("/api/sources").get_json()["items"]
    github_items = [item for item in items if item["provider_type"] == "github"]
    assert len(github_items) == 1
    item = github_items[0]
    # Source/Provider 语义字段
    assert "source_id" in item
    assert "name" in item
    assert item["source_type"] == "git"
    assert item["provider_type"] == "github"
    assert "enabled" in item
    assert "builtin" in item
    assert "config" in item
    # 不得暴露旧 Library 字段（替代 /api/libraries）
    for old in ("library_id", "sync_status", "auto_sync_enabled", "sync_dirs"):
        assert old not in item, f"/api/sources 不应暴露旧 Library 字段 {old}"


def test_sources_delete_and_toggle(initialized, client):
    item = _create_source(initialized)
    sid = item["source_id"]
    # toggle disabled
    updated = client.patch(f"/api/sources/{sid}", json={"enabled": False}).get_json()
    # enabled 持久化为 0/1 整数；停用即假值
    assert not updated["enabled"]
    # delete
    resp = client.delete(f"/api/sources/{sid}")
    assert resp.status_code == 204
    remaining = client.get("/api/sources").get_json()["items"]
    retained = next(item for item in remaining if item["source_id"] == sid)
    assert retained["builtin"] == 0
    assert retained["provider_type"] == "github"
    assert retained["enabled"] is None
    assert retained["config"] is None
    assert retained["identity_key"] == item["identity_key"]


def test_legacy_libraries_get_is_read_only_source_projection(initialized, client):
    source_item = _create_source(initialized)

    response = client.get("/api/libraries")
    assert response.status_code == 200
    item = next(
        item for item in response.get_json()
        if item["library_id"] == source_item["source_id"]
    )
    assert item == {
        "library_id": source_item["source_id"],
        "display_name": source_item["name"],
        "category": "repo",
    }


# ---- U-005：统一错误契约 {error:{code,message,details}} ----


def test_api_error_contract_uniform(initialized, client):
    # 传入未知字段，触发 update_settings 的 400 + ApiError
    resp = client.patch("/api/settings", json={"bogus_field": 1})
    assert resp.status_code == 400
    body = resp.get_json()
    assert set(body.keys()) == {"error"}
    assert set(body["error"].keys()) == {"code", "message", "details"}
    assert body["error"]["code"] == "unknown_field"


# ---- Phase W 前置：旧 API 在 2.0 注册表下线前不得再注册 ----


@pytest.mark.parametrize(
    ("method", "path", "expected_status"),
    # GET /api/libraries 仅保留 Source 投影；POST 命中只读路由，返回 405。
    [
        ("post", "/api/checks", 404),
        ("post", "/api/duplicate-ignore", 404),
        ("get", "/api/sync/status", 404),
        ("get", "/api/sync/stream", 404),
        ("post", "/api/libraries", 405),
        ("post", "/api/libraries/remote-dirs", 404),
        ("get", "/api/libraries/L_aaaaaaaa", 404),
        ("patch", "/api/libraries/L_aaaaaaaa", 404),
        ("delete", "/api/libraries/L_aaaaaaaa", 404),
        ("post", "/api/libraries/L_aaaaaaaa/sync", 404),
        ("post", "/api/libraries/L_aaaaaaaa/sync/cancel", 404),
        ("get", "/api/libraries/L_aaaaaaaa/identity", 404),
        ("post", "/api/libraries/L_aaaaaaaa/identity/rebuild", 404),
    ],
)
def test_legacy_api_surface_not_registered(client, method, path, expected_status):
    response = getattr(client, method)(path)
    assert response.status_code == expected_status
