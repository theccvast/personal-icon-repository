"""K-001~K-006：Provider 注册表 / RawResult / Source Store / builtin / Dispatcher。"""

import time

import pytest

from icon_library import dispatcher, errors, schema, source
from icon_library.providers import RawResult, register_provider


class _FakeProvider:
    def __init__(self, provider_type, *, results=None, sleep=0.0):
        self.provider_type = provider_type
        self.results = results or []
        self.sleep = sleep

    def validate_config(self, config):
        if config.get("bad"):
            raise ValueError("bad config")
        return {**config, "normalized": True}

    def search(self, context, source):
        if self.sleep:
            time.sleep(self.sleep)
        return list(self.results)


@pytest.fixture
def initialized(app_paths):
    schema.initialize(app_paths)
    return app_paths


@pytest.fixture
def fake_provider():
    provider = _FakeProvider("fake", results=[RawResult(provider_type="fake", source_id="S_aaaaaaaa", display_name="x", fetch_locator={})])
    register_provider(provider)
    yield provider


def test_create_source_with_registered_provider(initialized, fake_provider, tmp_path):
    item = source.create_source(
        initialized, name="GitHub", source_type="git", provider_type="fake", config={"repository_url": "https://github.com/a/b"}
    )
    assert item["source_id"].startswith("S_")
    assert item["enabled"] == 1
    assert item["builtin"] == 0
    assert item["config"]["normalized"] is True


def test_create_source_unknown_provider_rejected(initialized):
    with pytest.raises(errors.ApiError) as exc:
        source.create_source(initialized, name="x", source_type="git", provider_type="nope")
    assert exc.value.code == "unknown_provider"


def test_create_source_invalid_config_rejected(initialized, fake_provider):
    with pytest.raises(errors.ApiError) as exc:
        source.create_source(
            initialized, name="x", source_type="git", provider_type="fake", config={"bad": True}
        )
    assert exc.value.code == "invalid_config"


def test_update_enabled(initialized, fake_provider):
    item = source.create_source(initialized, name="x", source_type="git", provider_type="fake")
    updated = source.update_source(initialized, item["source_id"], enabled=False)
    assert updated["enabled"] == 0


def test_update_config_requires_provider(initialized, fake_provider):
    item = source.create_source(initialized, name="x", source_type="git", provider_type="fake")
    updated = source.update_source(
        initialized, item["source_id"], config={"repository_url": "https://github.com/a/b"}
    )
    assert updated["config"]["normalized"] is True


def test_delete_builtin_rejected(initialized, fake_provider):
    item = source.create_source(
        initialized, name="x", source_type="git", provider_type="fake", builtin=True
    )
    with pytest.raises(errors.ApiError) as exc:
        source.delete_source(initialized, item["source_id"])
    assert exc.value.code == "builtin_source"


def test_delete_source(initialized, fake_provider):
    item = source.create_source(initialized, name="x", source_type="git", provider_type="fake")
    source.delete_source(initialized, item["source_id"])
    with pytest.raises(errors.ApiError) as exc:
        source.get_source(initialized, item["source_id"])
    assert exc.value.code == "source_not_found"


def test_list_enabled_sources_returns_enabled_with_parsed_config(initialized, fake_provider):
    on = source.create_source(
        initialized, name="on", source_type="git", provider_type="fake",
        config={"repository_url": "https://github.com/a/b"},
    )
    off = source.create_source(
        initialized, name="of", source_type="git", provider_type="fake",
        config={"repository_url": "https://github.com/c/d"},
    )
    source.update_source(initialized, off["source_id"], enabled=False)
    enabled = source.list_enabled_sources(initialized)
    ids = {item["source_id"] for item in enabled}
    assert on["source_id"] in ids
    assert off["source_id"] not in ids
    for item in enabled:
        assert isinstance(item["config"], dict)


def test_dispatcher_config_route_through_sourcestore(initialized):
    """B-007：dispatcher 经 SourceStore 取 config，传给 provider 的必须是 dict。"""
    seen = {}

    class _Recorder(_FakeProvider):
        def search(self, context, source):
            seen["config"] = source["config"]
            return super().search(context, source)

    register_provider(
        _Recorder(
            "rec",
            results=[
                RawResult(
                    provider_type="rec",
                    source_id="S_aaaaaaaa",
                    display_name="r",
                    fetch_locator={},
                )
            ],
        )
    )
    source.create_source(
        initialized, name="r", source_type="git", provider_type="rec",
        config={"repository_url": "https://github.com/a/b"},
    )
    from icon_library.search import from_advanced

    dispatcher.dispatch_search(initialized, from_advanced(name="nope"), deadline=1.0)
    assert isinstance(seen["config"], dict)
    assert seen["config"].get("repository_url") == "https://github.com/a/b"


def test_dispatcher_parallel_local_and_remote(initialized, fake_provider, tmp_path):
    source.create_source(initialized, name="x", source_type="git", provider_type="fake")
    from icon_library.search import from_advanced

    result = dispatcher.dispatch_search(initialized, from_advanced(name="nope"), deadline=1.0)
    assert len(result["raw_results"]) == 1
    assert result["raw_results"][0].provider_type == "fake"
    assert result["diagnostics"]


def test_dispatcher_timeout_isolated(initialized):
    register_provider(_FakeProvider("fast", results=[RawResult(provider_type="fast", source_id="S_aaaaaaaa", display_name="fast", fetch_locator={})]))
    register_provider(_FakeProvider("slow", sleep=0.5))
    source.create_source(initialized, name="fast", source_type="api", provider_type="fast")
    source.create_source(initialized, name="slow", source_type="api", provider_type="slow")
    from icon_library.search import from_advanced

    result = dispatcher.dispatch_search(initialized, from_advanced(name="nope"), deadline=0.1)
    fast_diag = [v for v in result["diagnostics"].values() if v == "ok"]
    slow_diag = [v for v in result["diagnostics"].values() if v == "timeout"]
    assert fast_diag
    assert slow_diag


def test_sources_api(initialized, fake_provider, client):
    resp = client.post("/api/sources", json={"name": "GitHub", "source_type": "git", "provider_type": "fake"})
    assert resp.status_code == 201
    item = resp.get_json()
    assert item["source_id"].startswith("S_")

    listed = client.get("/api/sources").get_json()["items"]
    fake_items = [item for item in listed if item["provider_type"] == "fake"]
    assert len(fake_items) == 1

    patched = client.patch(f"/api/sources/{item['source_id']}", json={"enabled": False})
    assert patched.status_code == 200
    assert patched.get_json()["enabled"] == 0

    assert client.delete(f"/api/sources/{item['source_id']}").status_code == 204
    assert client.delete(f"/api/sources/{item['source_id']}").status_code == 404
class _IdentityProvider(_FakeProvider):
    """带 immutable_config_keys 的假 Provider（L-003 通用护栏测试）。"""

    immutable_config_keys = frozenset({"repo"})

    def validate_config(self, config):
        if config.get("bad"):
            raise ValueError("bad config")
        return {**config, "normalized": True}


def test_update_immutable_identity_rejected(initialized):
    register_provider(_IdentityProvider("ident"))
    item = source.create_source(
        initialized, name="x", source_type="git", provider_type="ident",
        config={"repo": "https://repo-a"},
    )
    with pytest.raises(errors.ApiError) as exc:
        source.update_source(
            initialized, item["source_id"], config={"repo": "https://repo-b", "search_dirs": []}
        )
    assert exc.value.code == "immutable_source_identity"


def test_update_immutable_identity_same_value_allowed(initialized):
    register_provider(_IdentityProvider("ident2"))
    item = source.create_source(
        initialized, name="x", source_type="git", provider_type="ident2",
        config={"repo": "https://repo-a", "search_dirs": []},
    )
    updated = source.update_source(
        initialized, item["source_id"],
        config={"repo": "https://repo-a", "search_dirs": ["icons"]},
    )
    assert updated["config"]["repo"] == "https://repo-a"
    assert updated["config"]["search_dirs"] == ["icons"]


def test_update_config_partial_keeps_unsubmitted_keys(initialized, fake_provider):
    item = source.create_source(
        initialized, name="x", source_type="git", provider_type="fake",
        config={"a": "1", "b": "2"},
    )
    updated = source.update_source(initialized, item["source_id"], config={"b": "3"})
    assert updated["config"]["a"] == "1"
    assert updated["config"]["b"] == "3"


def test_builtin_enabled_toggle_allowed(initialized, fake_provider):
    item = source.create_source(
        initialized, name="x", source_type="git", provider_type="fake", builtin=True
    )
    updated = source.update_source(initialized, item["source_id"], enabled=False)
    assert updated["enabled"] == 0
    updated = source.update_source(initialized, item["source_id"], enabled=True)
    assert updated["enabled"] == 1


def test_browse_not_browsable_provider(initialized, fake_provider, client):
    item = source.create_source(
        initialized, name="x", source_type="api", provider_type="fake"
    )
    resp = client.get(f"/api/sources/{item['source_id']}/browse")
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "provider_not_browsable"


class _BrowsableProvider(_FakeProvider):
    """带 browse 能力的假 Provider（R-008 门控测试）。"""

    def browse(self, source, cursor=None):
        return []


def test_list_sources_browsable_flag(initialized):
    register_provider(_FakeProvider("fake_no_browse_r8"))
    register_provider(_BrowsableProvider("fake_has_browse_r8"))
    no_browse = source.create_source(initialized, name="a", source_type="api", provider_type="fake_no_browse_r8")
    has_browse = source.create_source(initialized, name="b", source_type="api", provider_type="fake_has_browse_r8")
    items = {s["source_id"]: s["browsable"] for s in source.list_sources(initialized)}
    assert items[no_browse["source_id"]] is False
    assert items[has_browse["source_id"]] is True


def test_api_sources_list_includes_browsable(initialized, fake_provider, client):
    item = source.create_source(initialized, name="x", source_type="api", provider_type="fake")
    body = client.get("/api/sources").get_json()
    entry = next(s for s in body["items"] if s["source_id"] == item["source_id"])
    assert entry["browsable"] is False
