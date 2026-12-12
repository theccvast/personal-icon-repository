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


def _create(initialized, tmp_path, filename, *, source_id=UPLOAD_SOURCE_ID, source_url=None):
    src = tmp_path / "staged.png"
    src.write_bytes(_png())
    icon_id = "I_" + hashlib.sha1(filename.encode()).hexdigest()[:8]
    publish_create(
        initialized,
        icon_id=icon_id,
        source_id=source_id,
        filename=filename,
        content_hash="a" * 64,
        source_url=source_url,
        staged_source=src,
    )
    return icon_id


class _RegistryProvider:
    provider_type = "registrytest"
    source_type = "git"
    immutable_config_keys = frozenset({"identity"})

    def validate_config(self, config):
        return {"identity": config["identity"]}

    def identity_locator(self, config):
        return {"identity": config["identity"]}

    def search(self, context, source):
        return []


def _create_registry_source(initialized, *, name, identity):
    register_provider(_RegistryProvider())
    return source.create_source(
        initialized,
        name=name,
        source_type="git",
        provider_type="registrytest",
        config={"identity": identity},
    )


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


def test_list_icons_projects_source_registry_identity_without_legacy_fields(
    initialized, tmp_path, client
):
    _create(initialized, tmp_path, "upload.png")

    response = client.get("/api/icons?status=all")
    assert response.status_code == 200
    item = response.get_json()["items"][0]

    assert item["source_id"] == UPLOAD_SOURCE_ID
    assert item["source_name"] == "Upload"
    assert item["source_url"] is None
    assert not {"library_id", "library_name", "source_path"}.intersection(item)


def test_list_icons_filters_exact_source_id_not_source_url_host(
    initialized, tmp_path, client
):
    first = _create_registry_source(
        initialized, name="Repository A", identity="repository-a"
    )
    second = _create_registry_source(
        initialized, name="Repository B", identity="repository-b"
    )

    _create(
        initialized, tmp_path, "first-a.png",
        source_id=first["source_id"],
        source_url="https://shared.example/icons/first-a.png",
    )
    _create(
        initialized, tmp_path, "second-b.png",
        source_id=second["source_id"],
        source_url="https://shared.example/icons/second-b.png",
    )
    _create(
        initialized, tmp_path, "second-host-a.png",
        source_id=first["source_id"],
        source_url="https://another.example/icons/second-host-a.png",
    )

    first_response = client.get(
        f"/api/icons?status=all&source={first['source_id']}"
    )
    second_response = client.get(
        f"/api/icons?status=all&source={second['source_id']}"
    )

    first_items = first_response.get_json()["items"]
    second_items = second_response.get_json()["items"]
    assert {item["filename"] for item in first_items} == {
        "first-a.png", "second-host-a.png"
    }
    assert {item["filename"] for item in second_items} == {"second-b.png"}
    assert {item["source_id"] for item in first_items} == {first["source_id"]}
    assert {item["source_name"] for item in first_items} == {"Repository A"}
    assert {item["source_id"] for item in second_items} == {second["source_id"]}
    assert {item["source_name"] for item in second_items} == {"Repository B"}


def test_list_icons_source_filter_uses_fixed_upload_source_id(
    initialized, tmp_path, client
):
    _create(initialized, tmp_path, "upload-filter.png")

    response = client.get(f"/api/icons?status=all&source={UPLOAD_SOURCE_ID}")
    assert response.status_code == 200
    assert response.get_json()["total"] == 1

    # "upload" 是旧字符串特判，不再是合法来源筛选值。
    legacy = client.get("/api/icons?status=all&source=upload")
    assert legacy.status_code == 400
    assert legacy.get_json()["error"]["code"] == "invalid_source_id"


def test_list_icons_keeps_registry_identity_after_provider_configuration_removed(
    initialized, tmp_path, client
):
    item = _create_registry_source(
        initialized, name="Retained Source", identity="retained-repository"
    )
    _create(
        initialized, tmp_path, "retained.png",
        source_id=item["source_id"],
        source_url="https://old-host.example/icons/retained.png",
    )

    source.remove_provider_configuration(initialized, item["source_id"])

    response = client.get(
        f"/api/icons?status=all&source={item['source_id']}"
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["total"] == 1
    assert body["items"][0]["source_id"] == item["source_id"]
    assert body["items"][0]["source_name"] == "Retained Source"
    assert body["items"][0]["source_url"] == (
        "https://old-host.example/icons/retained.png"
    )
    assert source.get_source_name(initialized, item["source_id"]) == "Retained Source"



def test_sources_list_includes_upload_and_removed_source_identity(
    initialized, client
):
    retained = _create_registry_source(
        initialized, name="Retained Source", identity="retained-source-list"
    )
    source.remove_provider_configuration(initialized, retained["source_id"])

    response = client.get("/api/sources")
    assert response.status_code == 200
    body = response.get_json()
    assert set(body) == {"items"}

    items = body["items"]
    upload = next(item for item in items if item["source_id"] == UPLOAD_SOURCE_ID)
    assert upload["name"] == "Upload"
    assert upload["source_type"] == "upload"
    assert upload["provider_type"] is None
    assert upload["enabled"] is None
    assert upload["config"] is None

    historical = next(
        item for item in items if item["source_id"] == retained["source_id"]
    )
    assert historical["name"] == "Retained Source"
    assert historical["source_type"] == "git"
    assert historical["configured"] is False
    assert historical["enabled"] is None
    assert historical["config"] is None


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
