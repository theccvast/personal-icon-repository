"""M-001~M-005：Iconify / Grida / Open Icon Provider 与 Failure Isolation。"""

import pytest

from icon_library import api_providers  # noqa: F401  注册三个 API Provider
from icon_library import remote_json, schema
from icon_library.providers import get_provider
from icon_library.search import from_advanced


@pytest.fixture
def initialized(app_paths):
    schema.initialize(app_paths)
    return app_paths


@pytest.mark.parametrize("provider_type", ["iconify", "grida", "open_icon"])
def test_api_providers_registered(provider_type):
    assert get_provider(provider_type) is not None


def test_iconify_search_parses_icons(monkeypatch):
    monkeypatch.setattr(
        remote_json, "get_json", lambda url: {"icons": ["mdi:github", "simple-icons:gitlab"]}
    )
    provider = get_provider("iconify")
    results = provider.search(from_advanced(name="github"), {"source_id": "S_aaaaaaaa"})
    assert len(results) == 2
    assert results[0].display_name == "github"
    assert results[0].fetch_locator["url"] == "https://api.iconify.design/mdi/github.svg"
    assert results[0].metadata["icon"] == "mdi:github"


def test_iconify_skips_malformed_item(monkeypatch):
    monkeypatch.setattr(remote_json, "get_json", lambda url: {"icons": ["bad", "mdi:github"]})
    provider = get_provider("iconify")
    results = provider.search(from_advanced(name="github"), {"source_id": "S_aaaaaaaa"})
    assert [r.display_name for r in results] == ["github"]


def test_iconify_no_license_does_not_block(monkeypatch):
    # 无 collections / license 字段仍正常返回
    monkeypatch.setattr(remote_json, "get_json", lambda url: {"icons": ["mdi:github"]})
    provider = get_provider("iconify")
    assert len(provider.search(from_advanced(name="github"), {"source_id": "S_aaaaaaaa"})) == 1


def test_grida_search_parses_list(monkeypatch):
    monkeypatch.setattr(
        remote_json,
        "get_json",
        lambda url: [{"vendor": "simple", "file": "github.svg", "name": "GitHub"}],
    )
    provider = get_provider("grida")
    results = provider.search(from_advanced(name="github"), {"source_id": "S_aaaaaaaa"})
    assert len(results) == 1
    assert results[0].display_name == "GitHub"
    assert results[0].fetch_locator["url"] == "https://icons.grida.co/dist/simple/github.svg"


def test_grida_skips_malformed_item(monkeypatch):
    monkeypatch.setattr(
        remote_json,
        "get_json",
        lambda url: [{"vendor": "simple"}, {"vendor": "x", "file": "ok.svg", "name": "Ok"}],
    )
    provider = get_provider("grida")
    results = provider.search(from_advanced(name="x"), {"source_id": "S_aaaaaaaa"})
    assert [r.display_name for r in results] == ["Ok"]


def test_open_icon_search_parses_items(monkeypatch):
    monkeypatch.setattr(
        remote_json,
        "get_json",
        lambda url: {"items": [{"name": "github"}, {"name": "gitlab"}]},
    )
    provider = get_provider("open_icon")
    results = provider.search(from_advanced(name="github"), {"source_id": "S_aaaaaaaa"})
    assert len(results) == 2
    assert results[0].fetch_locator["url"] == "https://api.open-icon.org/v1/icons/github.svg"


def test_failure_isolation_returns_zero(monkeypatch):
    # 500 / timeout / invalid JSON 都归为 get_json 抛异常 -> 0 results
    def _boom(_url):
        raise RuntimeError("boom")

    monkeypatch.setattr(remote_json, "get_json", _boom)
    for provider_type in ("iconify", "grida", "open_icon"):
        provider = get_provider(provider_type)
        assert provider.search(from_advanced(name="github"), {"source_id": "S_aaaaaaaa"}) == []


def test_non_dict_response_returns_zero(monkeypatch):
    monkeypatch.setattr(remote_json, "get_json", lambda url: "html-no-json")
    provider = get_provider("iconify")
    assert provider.search(from_advanced(name="github"), {"source_id": "S_aaaaaaaa"}) == []


def test_api_validate_config_accepts_empty():
    for provider_type in ("iconify", "grida", "open_icon"):
        assert get_provider(provider_type).validate_config({}) in ({}, {"prefix": None, "category": None})


def test_iconify_candidate_materializes_and_saves(initialized, monkeypatch):
    """M-001 验收链路：Iconify 无扩展名 display_name 候选可物化、可保存（P-001/P-005）。"""
    import io
    import os
    import tempfile
    from pathlib import Path

    from PIL import Image

    from icon_library import candidates, materialize
    from icon_library.remote_fetch import TemporaryRemoteAsset

    buf = io.BytesIO()
    Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(buf, "PNG")
    png = buf.getvalue()

    def fake_fetch(url, **kw):
        fd, name = tempfile.mkstemp(suffix=".png")
        with os.fdopen(fd, "wb") as writer:
            writer.write(png)
        return TemporaryRemoteAsset(Path(name), url, {}, len(png))

    monkeypatch.setattr(materialize, "fetch_remote_asset", fake_fetch)
    provider = get_provider("iconify")
    results = provider.search(from_advanced(name="github"), {"source_id": "S_aaaaaaaa"})
    assert results and results[0].display_name == "github"  # 无扩展名
    group = candidates.build_candidate_group(
        from_advanced(name="github"), {"raw_results": results, "items": []}
    )
    store = candidates.get_store()
    cand_list = store.get_group(group["group_id"]).candidates
    items, _pos = materialize.materialize_range_until(
        initialized, group["group_id"], cand_list, store, target=5
    )
    assert items and items[0]["display_name"] == "github"
    saved = materialize.save_candidate(
        initialized, group["group_id"], items[0]["candidate_id"], store=store
    )
    assert saved["icon_id"].startswith("I_")
    store.close_group(group["group_id"])
