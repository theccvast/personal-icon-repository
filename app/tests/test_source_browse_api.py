"""F-002：Source Browse → Candidate Group / Materialization / shared lifecycle."""

import io
import os
import tempfile
import time
from pathlib import Path

import pytest
from PIL import Image

from icon_library import (
    api_providers,
    candidates,
    db,
    dispatcher,
    github_provider,
    materialize,
    schema,
    source,
)
from icon_library.providers import RawResult, get_provider
from icon_library.remote_fetch import TemporaryRemoteAsset


@pytest.fixture
def initialized(app_paths):
    schema.initialize(app_paths)
    return app_paths


@pytest.fixture(autouse=True)
def _clear_candidate_groups():
    store = candidates.get_store()
    store.close_all_groups()
    yield
    store.close_all_groups()


def _png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(buffer, "PNG")
    return buffer.getvalue()


def _asset(url: str) -> TemporaryRemoteAsset:
    fd, name = tempfile.mkstemp(suffix=".png")
    with os.fdopen(fd, "wb") as writer:
        writer.write(_png())
    path = Path(name)
    return TemporaryRemoteAsset(path, url, {}, path.stat().st_size)


def _tree(count: int = 2) -> list[dict]:
    return [
        {
            "type": "blob",
            "path": f"icons/icon-{index:02d}.png",
            "sha": f"sha-{index}",
            "size": 32,
        }
        for index in range(count)
    ]


def _github_source(paths, *, name="Browse Git", repo="browse"):
    return source.create_source(
        paths,
        name=name,
        source_type="git",
        provider_type="github",
        config={
            "repository_url": f"https://github.com/owner/{repo}",
            "branch": "main",
            "search_dirs": ["icons"],
        },
    )


def _patch_fake_fetch(monkeypatch):
    calls = []

    def fake_fetch(url, **kwargs):
        calls.append(url)
        return _asset(url)

    monkeypatch.setattr(materialize, "fetch_remote_asset", fake_fetch)
    return calls


def test_browse_returns_candidate_cards_and_save_reuses_f001_api(
    initialized, client, monkeypatch
):
    item = _github_source(initialized)
    monkeypatch.setattr(github_provider, "get_tree", lambda owner, repo, ref: _tree(2))
    fetch_calls = _patch_fake_fetch(monkeypatch)

    response = client.get(f"/api/sources/{item['source_id']}/browse")

    assert response.status_code == 200
    body = response.get_json()
    assert set(body) == {"group_id", "items", "position", "total"}
    assert body["position"] == 2
    assert body["total"] == 2
    assert [card["display_name"] for card in body["items"]] == [
        "icon-00.png",
        "icon-01.png",
    ]
    for card in body["items"]:
        assert card["source_name"] == "Browse Git"
        assert card["origin"] == "remote"
        assert set(card) == {
            "candidate_id",
            "display_name",
            "thumbnail",
            "source_name",
            "format",
            "width",
            "height",
            "file_size",
            "origin",
        }
        assert not {
            "source_id",
            "provider_type",
            "fetch_locator",
            "metadata",
        }.intersection(card)

    store = candidates.get_store()
    group = store.get_group(body["group_id"])
    assert [candidate.display_name for candidate in group.candidates] == [
        "icon-00.png",
        "icon-01.png",
    ]
    assert all(candidate.source_id == item["source_id"] for candidate in group.candidates)
    assert all(candidate.provider_type == "github" for candidate in group.candidates)
    assert [candidate.fetch_locator["path"] for candidate in group.candidates] == [
        "icons/icon-00.png",
        "icons/icon-01.png",
    ]

    # Browse Candidate 直接进入 F-001 Save API；保存不再 Fetch，且来源来自 Candidate。
    saved = client.post(
        "/api/candidate/save",
        json={
            "group_id": body["group_id"],
            "candidate_id": body["items"][0]["candidate_id"],
        },
    )
    assert saved.status_code == 200
    saved_body = saved.get_json()
    assert saved_body["saved"] is True
    assert saved_body["origin"] == "remote"
    assert len(fetch_calls) == 2

    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT source_id, source_url FROM icon WHERE icon_id = ?",
            (saved_body["icon_id"],),
        ).fetchone()
    finally:
        conn.close()
    assert row["source_id"] == item["source_id"]
    assert row["source_url"] == fetch_calls[0]

    # F-003：保存返回本地仓库后，Icon Gallery 必须显示 Source Registry 的自定义名称。
    gallery = client.get("/api/icons?status=all").get_json()
    saved_card = next(card for card in gallery["items"] if card["icon_id"] == saved_body["icon_id"])
    assert saved_card["source_name"] == "Browse Git"
    assert store.get_group(body["group_id"]) is None


def test_browse_pagination_reuses_search_next_without_search_or_soft_evaluation(
    initialized, client, monkeypatch
):
    item = _github_source(initialized, name="Browse Pagination", repo="pagination")
    monkeypatch.setattr(github_provider, "get_tree", lambda owner, repo, ref: _tree(12))
    fetch_calls = _patch_fake_fetch(monkeypatch)

    def unexpected_search(*args, **kwargs):
        pytest.fail("Source Browse 不得调用 Search Dispatcher / Local Search")

    def unexpected_soft_evaluation(*args, **kwargs):
        pytest.fail("Source Browse 不得执行 Soft Evaluation")

    monkeypatch.setattr(dispatcher, "dispatch_search", unexpected_search)
    monkeypatch.setattr(candidates, "soft_evaluate", unexpected_soft_evaluation)

    first = client.get(f"/api/sources/{item['source_id']}/browse")
    assert first.status_code == 200
    first_body = first.get_json()
    assert len(first_body["items"]) == 10
    assert first_body["position"] == 10
    assert first_body["total"] == 12

    second = client.post(
        "/api/search/next",
        json={
            "group_id": first_body["group_id"],
            "position": first_body["position"],
        },
    )
    assert second.status_code == 200
    second_body = second.get_json()
    assert len(second_body["items"]) == 2
    assert second_body["position"] == 12
    assert second_body["total"] == 12
    assert [
        card["display_name"]
        for card in first_body["items"] + second_body["items"]
    ] == [f"icon-{index:02d}.png" for index in range(12)]
    assert len(fetch_calls) == 12


def test_browse_cancel_reuses_search_cancel_and_releases_temporary_assets(
    initialized, client, monkeypatch
):
    item = _github_source(initialized, name="Browse Cancel", repo="cancel")
    monkeypatch.setattr(github_provider, "get_tree", lambda owner, repo, ref: _tree(1))
    _patch_fake_fetch(monkeypatch)

    response = client.get(f"/api/sources/{item['source_id']}/browse")
    body = response.get_json()
    store = candidates.get_store()
    group = store.get_group(body["group_id"])
    temp_paths = list(group.temp_paths)
    assert temp_paths
    assert all(Path(path).is_file() for path in temp_paths)

    cancelled = client.post(
        "/api/search/cancel",
        json={"group_id": body["group_id"]},
    )
    assert cancelled.status_code == 200
    assert cancelled.get_json() == {"ok": True}
    assert store.get_group(body["group_id"]) is None
    assert all(not Path(path).exists() for path in temp_paths)


def test_browse_group_expiry_uses_shared_pagination_and_sweeper_cleanup(
    initialized, client, monkeypatch
):
    item = _github_source(initialized, name="Browse Expiry", repo="expiry")
    monkeypatch.setattr(github_provider, "get_tree", lambda owner, repo, ref: _tree(1))
    _patch_fake_fetch(monkeypatch)

    response = client.get(f"/api/sources/{item['source_id']}/browse")
    body = response.get_json()
    store = candidates.get_store()
    group = store.get_group(body["group_id"])
    temp_paths = list(group.temp_paths)
    group.created_at = int(time.time() * 1000) - group.ttl * 1000 - 1

    next_page = client.post(
        "/api/search/next",
        json={"group_id": body["group_id"], "position": body["position"]},
    )
    assert next_page.status_code == 404
    assert next_page.get_json()["error"]["code"] == "group_not_found"

    removed = store.sweep_expired(
        now_ms=group.created_at + group.ttl * 1000
    )
    assert removed == 1
    assert store.get_group(body["group_id"]) is None
    assert all(not Path(path).exists() for path in temp_paths)


def test_browse_requires_existing_enabled_configured_source_and_provider_capability(
    initialized, client
):
    disabled = _github_source(
        initialized, name="Disabled Browse", repo="disabled"
    )
    source.update_source(initialized, disabled["source_id"], enabled=False)
    disabled_response = client.get(
        f"/api/sources/{disabled['source_id']}/browse"
    )
    assert disabled_response.status_code == 409
    assert disabled_response.get_json()["error"]["code"] == "source_disabled"

    removed = _github_source(
        initialized, name="Removed Config Browse", repo="removed"
    )
    source.remove_provider_configuration(initialized, removed["source_id"])
    removed_response = client.get(
        f"/api/sources/{removed['source_id']}/browse"
    )
    assert removed_response.status_code == 409
    assert removed_response.get_json()["error"]["code"] == "source_configuration_removed"

    search_only = source.create_source(
        initialized,
        name="Iconify Search Only",
        source_type="api",
        provider_type="iconify",
    )
    unsupported_response = client.get(
        f"/api/sources/{search_only['source_id']}/browse"
    )
    assert unsupported_response.status_code == 400
    assert unsupported_response.get_json()["error"]["code"] == "provider_not_browsable"

    missing_response = client.get("/api/sources/S_deadbeef/browse")
    assert missing_response.status_code == 404
    assert missing_response.get_json()["error"]["code"] == "source_not_found"


def test_browse_rejects_provider_result_from_another_source(
    initialized, client, monkeypatch
):
    item = _github_source(
        initialized, name="Browse Identity Guard", repo="identity-guard"
    )
    provider = get_provider("github")
    monkeypatch.setattr(
        provider,
        "browse",
        lambda configured_source: [
            RawResult(
                provider_type="github",
                source_id="S_bbbbbbbb",
                display_name="forged.txt",
                fetch_locator={},
            )
        ],
    )

    response = client.get(f"/api/sources/{item['source_id']}/browse")

    assert response.status_code == 502
    assert response.get_json()["error"]["code"] == "source_identity_mismatch"
    assert not candidates.get_store()._groups
