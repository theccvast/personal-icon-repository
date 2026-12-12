"""Z-001 / S-007：Browser Extension name / keywords / description 字段接线。"""

import hashlib
import io

import pytest
from PIL import Image

from icon_library import db, schema
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.auth import hash_password
from icon_library.integrations.homepage import config as homepage_config
from icon_library.publish import publish_create
from icon_library.search import from_browser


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


def test_from_browser_maps_name_and_keywords():
    ctx = from_browser(name="GitHub", keywords=["git"])
    assert ctx.name == "GitHub"
    assert ctx.keywords == ["git"]
    assert ctx.input_origin == "browser_extension"


def test_from_browser_normalizes_empty():
    ctx = from_browser(name="", keywords=[])
    assert ctx.name is None
    assert ctx.keywords == []


def test_from_browser_keywords_strips_and_dedupes():
    ctx = from_browser(keywords=["", " git ", "git", "Hub"])
    assert ctx.keywords == ["git", "Hub"]


def test_match_terms_includes_name_and_keywords():
    ctx = from_browser(name="GitHub", title="Git", keywords=["git", "hub", "git"])
    terms = ctx.match_terms()
    assert "github" in terms
    assert "git" in terms
    assert "hub" in terms
    assert terms == list(dict.fromkeys(terms))


def test_browser_init_with_name_and_keywords_matches_local_candidate(initialized, tmp_path, client):
    _create(initialized, tmp_path, "github.png")
    resp = client.post(
        "/api/browser/init",
        headers=EXT_HEADERS,
        json={
            "url": "https://github.com",
            "domain": "github.com",
            "title": "",
            "name": "github",
            "keywords": ["git"],
            "icon_hints": [],
        },
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["candidate_data"]["items"][0]["display_name"] == "github.png"


def test_browser_init_without_name_keywords_ok(initialized, tmp_path, client):
    _create(initialized, tmp_path, "github.png")
    resp = client.post(
        "/api/browser/init",
        headers=EXT_HEADERS,
        json={
            "url": "https://github.com",
            "domain": "github.com",
            "title": "GitHub",
            "icon_hints": [],
        },
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["candidate_data"]["items"][0]["display_name"] == "github.png"
