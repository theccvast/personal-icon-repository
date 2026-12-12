"""M-001~M-005：Iconify / Grida / Open Icon Provider 与 Failure Isolation。"""

import pytest

from icon_library import api_providers  # noqa: F401  注册三个 API Provider
from icon_library import db, remote_json, schema, source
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
    assert results[0].source_id == "S_aaaaaaaa"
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
    assert results[0].source_id == "S_aaaaaaaa"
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
    assert results[0].source_id == "S_aaaaaaaa"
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
        assert get_provider(provider_type).validate_config({}) == {}


@pytest.mark.parametrize(
    ("provider_type", "config", "expected"),
    [
        ("iconify", {"prefix": " mdi ", "category": " logos "}, {"prefix": "mdi", "category": "logos"}),
        ("grida", {"vendor": " simple-icons "}, {"vendor": "simple-icons"}),
        ("open_icon", {"category": " logos "}, {"category": "logos"}),
    ],
)
def test_api_provider_runtime_filters_are_validated(provider_type, config, expected):
    assert get_provider(provider_type).validate_config(config) == expected


@pytest.mark.parametrize(
    "provider_type",
    ["iconify", "grida", "open_icon"],
)
def test_api_provider_identity_points_to_fixed_catalog(provider_type):
    provider = get_provider(provider_type)
    provider.validate_config({"prefix": "mdi"} if provider_type == "iconify" else {})
    assert provider.identity_locator({}) == {
        "catalog": {
            "iconify": "https://api.iconify.design",
            "grida": "https://icons.grida.co",
            "open_icon": "https://api.open-icon.org",
        }[provider_type]
    }


@pytest.mark.parametrize(
    ("provider_type", "bad_config"),
    [
        (provider_type, {"api_url": "https://attacker.example/api"})
        for provider_type in ("iconify", "grida", "open_icon")
    ] + [
        (provider_type, {"base_url": "https://attacker.example/api"})
        for provider_type in ("iconify", "grida", "open_icon")
    ],
)
def test_api_providers_reject_custom_api_urls(provider_type, bad_config):
    with pytest.raises(ValueError, match="不支持的 Provider 配置字段"):
        get_provider(provider_type).validate_config(bad_config)


def test_only_three_builtin_api_providers_are_declared():
    from icon_library.providers import BUILTIN_API_PROVIDER_TYPES

    assert BUILTIN_API_PROVIDER_TYPES == {"iconify", "grida", "open_icon"}


def test_api_provider_source_identities_are_distinct(initialized):
    expected_catalogs = {
        "iconify": "https://api.iconify.design",
        "grida": "https://icons.grida.co",
        "open_icon": "https://api.open-icon.org",
    }
    items = [
        source.create_source(
            initialized,
            name=provider_type,
            source_type="api",
            provider_type=provider_type,
        )
        for provider_type in ("iconify", "grida", "open_icon")
    ]
    assert len({item["source_id"] for item in items}) == 3
    assert len({item["identity_key"] for item in items}) == 3
    assert {
        item["provider_type"]: item["identity_locator"]["catalog"] for item in items
    } == expected_catalogs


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
    source_item = source.create_source(
        initialized,
        name="Iconify",
        source_type="api",
        provider_type="iconify",
    )
    results = provider.search(from_advanced(name="github"), source_item)
    assert results and results[0].display_name == "github"  # 无扩展名
    group = candidates.build_candidate_group(
        from_advanced(name="github"), {"raw_results": results, "items": []}
    )
    store = candidates.get_store()
    cand_list = store.get_group(group["group_id"]).candidates
    items, _pos = materialize.materialize_range_until(
        initialized, group["group_id"], cand_list, store, target=5
    )
    assert items and items[0]["display_name"] == "github.png"
    assert items[0]["source_name"] == "Iconify"
    saved = materialize.save_candidate(
        initialized, group["group_id"], items[0]["candidate_id"], store=store
    )
    assert saved["icon_id"].startswith("I_")
    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT source_id, filename FROM icon WHERE icon_id = ?", (saved["icon_id"],)
        ).fetchone()
    finally:
        conn.close()
    assert row["source_id"] == source_item["source_id"]
    assert row["filename"] == items[0]["display_name"]
    assert cand_list[0].source_id == source_item["source_id"]
    store.close_group(group["group_id"])
