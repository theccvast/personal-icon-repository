"""S-007 / S-011 / S-012：Browser init / filename_preflight / submit。"""

import hashlib
import io

import pytest
from PIL import Image

from icon_library import candidates, db, materialize, schema
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.auth import hash_password
from icon_library.integrations.homepage import config as homepage_config
from icon_library.publish import publish_create
from icon_library.remote_fetch import FetchContext, TemporaryRemoteAsset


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
            "source_id": "S_FORGED0000",
            "icon_id": "I_FORGED0000",
            "fetch_locator": {"url": "https://attacker.example/forged.png"},
        },
        "overrides": {
            "source_id": "S_FORGED0000",
            "fetch_locator": {"url": "https://attacker.example/forged.png"},
        },
    })
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["saved"] is True
    assert "icon_id" not in body
    assert "candidate_id" not in body
    assert "stable_url" not in body
    assert "source_id" not in body
    assert "fetch_locator" not in body
    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT icon_id, source_id FROM icon WHERE filename = ?",
            ("github.png",),
        ).fetchone()
    finally:
        conn.close()
    assert row["icon_id"] == icon_id
    assert row["source_id"] == UPLOAD_SOURCE_ID

def _temporary_png(url, tmp_path):
    path = tmp_path / ("hint-" + hashlib.sha1(url.encode()).hexdigest() + ".png")
    path.write_bytes(_png())
    return TemporaryRemoteAsset(path, url, {"content-type": "image/png"}, path.stat().st_size)


def test_browser_init_materializes_multiple_hint_candidates_as_upload(
    initialized, client, monkeypatch, tmp_path
):
    captured = []

    def fake_fetch(url, **kwargs):
        captured.append((url, kwargs.get("context"), kwargs.get("page_url")))
        return _temporary_png(url, tmp_path)

    monkeypatch.setattr(materialize, "fetch_remote_asset", fake_fetch)
    page_url = "https://docs.example.com/start"
    hints = [
        {
            "url": "https://docs.example.com/favicon.ico",
            "rel": "icon",
            "sizes": "32x32",
            "type": "image/x-icon",
        },
        {
            "url": "https://cdn.example.com/brand.svg",
            "rel": "apple-touch-icon",
            "sizes": "180x180",
            "type": "image/svg+xml",
        },
    ]
    resp = client.post(
        "/api/browser/init",
        headers=EXT_HEADERS,
        json={
            "url": page_url,
            "domain": "docs.example.com",
            "title": "Example Docs",
            "icon_hints": hints,
        },
    )
    assert resp.status_code == 200
    body = resp.get_json()
    items = body["candidate_data"]["items"]
    assert len(items) == 2
    assert {item["display_name"] for item in items} == {"favicon.ico", "brand.svg"}
    assert all(item["source_name"] == "Upload" for item in items)
    assert all(item["origin"] == "remote" for item in items)

    conn = db.connect(initialized)
    try:
        assert conn.execute("SELECT COUNT(*) FROM icon").fetchone()[0] == 0
    finally:
        conn.close()

    group = candidates.get_store().get_group(body["candidate_data"]["group_id"])
    assert group is not None
    assert len(group.candidates) == 2
    assert all(item.source_id == UPLOAD_SOURCE_ID for item in group.candidates)
    assert all(item.provider_type is None for item in group.candidates)
    assert all(item.fetch_context == FetchContext.BROWSER_AUTO_HINT.value for item in group.candidates)
    assert all(item.page_url == page_url for item in group.candidates)
    assert {entry[1] for entry in captured} == {FetchContext.BROWSER_AUTO_HINT}
    assert {entry[2] for entry in captured} == {page_url}


def test_browser_submit_hint_saves_under_upload_identity(
    initialized, client, monkeypatch, tmp_path
):
    monkeypatch.setattr(
        materialize,
        "fetch_remote_asset",
        lambda url, **kwargs: _temporary_png(url, tmp_path),
    )
    hint_url = "https://example.com/favicon.png"
    init = client.post(
        "/api/browser/init",
        headers=EXT_HEADERS,
        json={
            "url": "https://example.com/",
            "domain": "example.com",
            "title": "Example",
            "icon_hints": [{
                "url": hint_url,
                "rel": "icon",
                "sizes": "32x32",
                "type": "image/png",
            }],
        },
    )
    assert init.status_code == 200
    body = init.get_json()
    candidate_id = body["candidate_data"]["items"][0]["candidate_id"]
    saved = client.post(
        "/api/browser/submit",
        headers=EXT_HEADERS,
        json={
            "bookmark": {
                "group": "default",
                "name": "Example",
                "href": "https://example.com/",
                "icon": candidate_id,
            },
            "overrides": {},
        },
    )
    assert saved.status_code == 200
    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT source_id, source_url FROM icon WHERE source_url = ?",
            (hint_url,),
        ).fetchone()
    finally:
        conn.close()
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["source_url"] == hint_url

def test_browser_submit_homepage_yaml_contains_no_internal_source_or_candidate_fields(
    initialized, tmp_path, client, monkeypatch
):
    icon_id = _create(initialized, tmp_path, "example.png")
    homepage_dir = tmp_path / "homepage"
    homepage_dir.mkdir()
    bookmarks_path = homepage_dir / "bookmarks.yaml"
    bookmarks_path.write_text("- General: []\n", encoding="utf-8")
    monkeypatch.setenv("ICON_REPOSITORY_HOMEPAGE_CONFIG_DIR", str(homepage_dir))

    init_body = client.post(
        "/api/browser/init",
        headers=EXT_HEADERS,
        json={
            "url": "https://example.com/",
            "domain": "example.com",
            "title": "Example",
            "icon_hints": [],
        },
    ).get_json()
    candidate_id = init_body["candidate_data"]["items"][0]["candidate_id"]
    response = client.post(
        "/api/browser/submit",
        headers=EXT_HEADERS,
        json={
            "bookmark": {
                "group": "General",
                "name": "Example",
                "href": "https://example.com/",
                "icon": candidate_id,
                "source_id": "S_FORGED0000",
                "icon_id": "I_FORGED0000",
                "candidate_id": "cand_FORGED0000",
                "fetch_locator": {"url": "https://attacker.example/forged.png"},
            },
            "overrides": {
                "source_id": "S_FORGED0000",
                "fetch_locator": {"url": "https://attacker.example/forged.png"},
            },
        },
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["saved"] is True
    assert body["homepage"]["written"] is True

    yaml_text = bookmarks_path.read_text(encoding="utf-8")
    for internal_field in ("source_id", "candidate_id", "fetch_locator", "icon_id"):
        assert internal_field not in yaml_text
    assert "https://example.com/" in yaml_text
    assert "/"+icon_id in yaml_text
