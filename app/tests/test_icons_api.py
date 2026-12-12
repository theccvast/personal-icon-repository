"""R-002 / R-008 后端：Local Icon Gallery / Rename / Source / Source Browse。"""

import hashlib
import io

import pytest
from PIL import Image

from icon_library import materialize, schema, source
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.providers import RawResult, register_provider
from icon_library.publish import publish_create
from icon_library.remote_fetch import TemporaryRemoteAsset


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


def test_list_icons_active_and_trashed(initialized, tmp_path, client):
    _create(initialized, tmp_path, "a.png")
    active = client.get("/api/icons?status=active").get_json()
    assert active["total"] == 1
    assert active["items"][0]["filename"] == "a.png"
    trashed = client.get("/api/icons?status=trashed").get_json()
    assert trashed["total"] == 0
    all_items = client.get("/api/icons?status=all").get_json()
    assert all_items["total"] == 1


def test_list_icons_search(initialized, tmp_path, client):
    _create(initialized, tmp_path, "github.png")
    items = client.get("/api/icons?q=github").get_json()
    assert items["total"] == 1
    assert items["items"][0]["filename"] == "github.png"


def test_rename_icon(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path, "a.png")
    resp = client.patch(f"/api/icons/{icon_id}", json={"filename": "b.png"})
    assert resp.status_code == 200
    assert resp.get_json()["filename"] == "b.png"
    listed = client.get("/api/icons?q=b.png").get_json()
    assert listed["total"] == 1


def test_icon_source(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path, "a.png")
    resp = client.get(f"/api/icons/{icon_id}/source")
    assert resp.status_code == 200
    assert resp.data == _png()


class _BrowseProvider:
    provider_type = "browsefake"

    def validate_config(self, config):
        return config or {}

    def search(self, context, source):
        return []

    def browse(self, source, cursor=None):
        return [
            RawResult(
                provider_type="browsefake",
                source_id=source["source_id"],
                display_name="x.svg",
                fetch_locator={"url": "https://example.com/x.svg"},
            )
        ]


def test_source_browse(initialized, tmp_path, monkeypatch, client):
    register_provider(_BrowseProvider())
    item = source.create_source(
        initialized, name="b", source_type="git", provider_type="browsefake"
    )
    staged = tmp_path / "browse.png"
    staged.write_bytes(_png())
    monkeypatch.setattr(
        materialize,
        "fetch_remote_asset",
        lambda url, **kwargs: TemporaryRemoteAsset(
            staged, url, {}, staged.stat().st_size
        ),
    )

    resp = client.get(f"/api/sources/{item['source_id']}/browse")
    assert resp.status_code == 200
    body = resp.get_json()
    assert set(body) == {"group_id", "items", "position", "total"}
    assert body["position"] == 1
    assert body["total"] == 1
    assert len(body["items"]) == 1
    card = body["items"][0]
    assert card["display_name"] == "x.svg"
    assert card["source_name"] == "b"
    assert "source_id" not in card
    assert "fetch_locator" not in card

    cancelled = client.post(
        "/api/search/cancel", json={"group_id": body["group_id"]}
    )
    assert cancelled.status_code == 200
