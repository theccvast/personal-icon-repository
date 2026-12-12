"""S-007 / S-011 / S-012：Browser init / filename_preflight / submit。"""

import hashlib
import io

import pytest
from PIL import Image

from icon_library import candidates, db, schema
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.auth import hash_password
from icon_library.integrations.homepage import config as homepage_config
from icon_library.publish import publish_create


@pytest.fixture(autouse=True)
def _disable_builtin_remote_sources(app):
    """禁用内置 API / Resolver，避免 Browser init 访问外部服务。"""
    paths = app.extensions["icon_library"]["paths"]
    conn = db.connect(paths)
    try:
        conn.execute("UPDATE source SET enabled = 0 WHERE source_type IN ('api', 'resolver') AND builtin = 1 AND enabled IS NOT NULL")
        conn.commit()
    finally:
        conn.close()


@pytest.fixture(autouse=True)
def _enable_extension(app, app_paths):
    """启用 Browser Extension Access：/api/browser/* 只接受扩展专用密码。"""
    homepage_config.update_config(
        app_paths,
        {
            "browser_extension_enabled": True,
            "browser_extension_password_hash": hash_password("extension-secret"),
        },
    )


EXT_HEADERS = {"X-PIR-Password": "extension-secret"}


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def initialized(upload_source_paths):
    return upload_source_paths


def _create(initialized, tmp_path, filename):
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


def test_browser_init_returns_candidate_and_preflight(initialized, tmp_path, client):
    _create(initialized, tmp_path, "github.png")
    resp = client.post("/api/browser/init", headers=EXT_HEADERS, json={
        "url": "https://github.com",
        "domain": "github.com",
        "title": "GitHub",
        "icon_hints": [],
    })
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["candidate_data"]["group_id"].startswith("grp_")
    assert body["candidate_data"]["items"][0]["display_name"] == "github.png"
    assert "github.png" in body["filename_preflight"]


def test_browser_init_supersedes_previous_group(initialized, tmp_path, client):
    _create(initialized, tmp_path, "github.png")
    first = client.post("/api/browser/init", headers=EXT_HEADERS, json={
        "url": "https://github.com",
        "domain": "github.com",
        "title": "GitHub",
        "icon_hints": [],
    }).get_json()
    second = client.post("/api/browser/init", headers=EXT_HEADERS, json={
        "url": "https://github.com",
        "domain": "github.com",
        "title": "GitHub",
        "icon_hints": [],
        "supersede_group_id": first["candidate_data"]["group_id"],
    }).get_json()
    assert candidates.get_store().get_group(first["candidate_data"]["group_id"]) is None
    assert candidates.get_store().get_group(second["candidate_data"]["group_id"]) is not None


def test_browser_submit_expired_group(initialized, tmp_path, client, monkeypatch):
    import time as _time

    _create(initialized, tmp_path, "github.png")
    init_body = client.post("/api/browser/init", headers=EXT_HEADERS, json={
        "url": "https://github.com",
        "domain": "github.com",
        "title": "GitHub",
        "icon_hints": [],
    }).get_json()
    candidate_id = init_body["candidate_data"]["items"][0]["candidate_id"]
    future_seconds = _time.time() + candidates.get_store().ttl + 60
    monkeypatch.setattr("icon_library.materialize.time.time", lambda: future_seconds)
    resp = client.post("/api/browser/submit", headers=EXT_HEADERS, json={
        "bookmark": {
            "group": "dev",
            "name": "GitHub",
            "href": "https://github.com",
            "icon": candidate_id,
        },
        "overrides": {},
    })
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "group_expired"


def test_browser_submit_uses_candidate(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path, "github.png")
    init_body = client.post("/api/browser/init", headers=EXT_HEADERS, json={
        "url": "https://github.com",
        "domain": "github.com",
        "title": "GitHub",
        "icon_hints": [],
    }).get_json()
    candidate_id = init_body["candidate_data"]["items"][0]["candidate_id"]
    resp = client.post("/api/browser/submit", headers=EXT_HEADERS, json={
        "bookmark": {
            "group": "dev",
            "name": "GitHub",
            "href": "https://github.com",
            "icon": candidate_id,
        },
        "overrides": {},
    })
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["icon_id"].startswith("I_")
    assert body["icon_id"] == icon_id
