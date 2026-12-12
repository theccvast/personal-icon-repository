"""K-001~K-006：Provider 注册表 / RawResult / Source Store / builtin / Dispatcher。"""

import time
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from icon_library import api_providers, candidates, db, dispatcher, errors, github_provider, schema, source  # noqa: F401
from icon_library.providers import RawResult, get_identity_locator, register_provider


class _FakeProvider:
    immutable_config_keys = frozenset({"repository_url"})

    def __init__(self, provider_type, *, results=None, sleep=0.0):
        self.provider_type = provider_type
        self.results = results or []
        self.sleep = sleep

    def validate_config(self, config):
        if config.get("bad"):
            raise ValueError("bad config")
        return {**config, "normalized": True}

    def identity_locator(self, config):
        if "repository_url" in config:
            return {"repository_url": config["repository_url"]}
        return {}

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


@pytest.mark.parametrize(
    ("provider_type", "first_config", "second_config"),
    [
        ("iconify", {"prefix": "mdi"}, {"prefix": "simple-icons", "category": "logos"}),
        ("grida", {"vendor": "simple-icons"}, {"vendor": "lucide"}),
        ("open_icon", {"category": "logos"}, {"category": "brands"}),
    ],
)
def test_api_runtime_filter_update_keeps_source_identity(
    initialized, provider_type, first_config, second_config
):
    item = source.create_source(
        initialized,
        name=provider_type,
        source_type="api",
        provider_type=provider_type,
        config=first_config,
    )
    updated = source.update_source(
        initialized, item["source_id"], config=second_config
    )
    assert updated["source_id"] == item["source_id"]
    assert updated["identity_key"] == item["identity_key"]
    assert updated["identity_locator"] == item["identity_locator"]
    assert updated["config"] == second_config


@pytest.mark.parametrize(
    ("provider_type", "first_config", "second_config"),
    [
        ("iconify", {"prefix": "mdi"}, {"prefix": "simple-icons"}),
        ("grida", {"vendor": "simple-icons"}, {"vendor": "lucide"}),
        ("open_icon", {"category": "logos"}, {"category": "brands"}),
    ],
)
def test_api_readding_same_catalog_reuses_source_id(
    initialized, provider_type, first_config, second_config
):
    first = source.create_source(
        initialized,
        name=f"{provider_type} original",
        source_type="api",
        provider_type=provider_type,
        config=first_config,
    )
    repeated = source.create_source(
        initialized,
        name=f"{provider_type} duplicate",
        source_type="api",
        provider_type=provider_type,
        config=second_config,
    )
    assert repeated["source_id"] == first["source_id"]
    assert repeated["identity_key"] == first["identity_key"]
    # 重复创建不覆盖已有名称与运行配置；筛选参数应通过 PATCH 单独调整。
    assert repeated["name"] == first["name"]
    assert repeated["config"] == first["config"]


def test_create_source_reuses_existing_identity_and_reports_created(initialized):
    provider = _FakeProvider("dedupe", results=[])
    register_provider(provider)
    first, first_created = source.create_source(
        initialized,
        name="Original",
        source_type="git",
        provider_type="dedupe",
        config={"repository_url": "https://github.com/owner/repo", "search_dirs": ["icons"]},
        return_created=True,
    )
    repeated, repeated_created = source.create_source(
        initialized,
        name="Replacement",
        source_type="git",
        provider_type="dedupe",
        config={"repository_url": "https://github.com/owner/repo", "search_dirs": ["logos"]},
        return_created=True,
    )
    assert first_created is True
    assert repeated_created is False
    assert repeated["source_id"] == first["source_id"]
    assert repeated["name"] == "Original"
    assert repeated["config"]["search_dirs"] == ["icons"]

    # 已配置但禁用的来源重复添加时，不能被隐式重新启用。
    source.update_source(initialized, first["source_id"], enabled=False)
    disabled_repeat, disabled_created = source.create_source(
        initialized,
        name="Still Not The Name",
        source_type="git",
        provider_type="dedupe",
        config={"repository_url": "https://github.com/owner/repo", "search_dirs": ["other"]},
        return_created=True,
    )
    assert disabled_created is False
    assert disabled_repeat["source_id"] == first["source_id"]
    assert disabled_repeat["name"] == "Original"
    assert disabled_repeat["enabled"] == 0
    assert disabled_repeat["config"]["search_dirs"] == ["icons"]


def test_create_source_restores_removed_configuration(initialized):
    provider = _FakeProvider("restore", results=[])
    register_provider(provider)
    first, first_created = source.create_source(
        initialized,
        name="Original Resolver",
        source_type="git",
        provider_type="restore",
        config={
            "repository_url": "https://github.com/owner/repo",
            "search_dirs": ["icons"],
        },
        return_created=True,
    )
    assert first_created is True

    # B-006 尚未实施；直接构造其定义的“身份保留、Provider Configuration 已移除”状态。
    conn = db.connect(initialized)
    try:
        conn.execute(
            "UPDATE source SET enabled = NULL, config = NULL WHERE source_id = ?",
            (first["source_id"],),
        )
        conn.commit()
    finally:
        conn.close()

    restored, restored_created = source.create_source(
        initialized,
        name="Replacement Name Must Be Ignored",
        source_type="git",
        provider_type="restore",
        config={
            "repository_url": "https://github.com/owner/repo",
            "search_dirs": ["logos"],
        },
        return_created=True,
    )

    assert restored_created is False
    assert restored["source_id"] == first["source_id"]
    assert restored["name"] == "Original Resolver"
    assert restored["enabled"] == 1
    assert restored["config"]["search_dirs"] == ["logos"]
    assert restored["identity_key"] == first["identity_key"]
    assert restored["identity_locator"] == first["identity_locator"]
    assert restored["builtin"] == first["builtin"]

    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT enabled, config, identity_key, identity_locator "
            "FROM source WHERE source_id = ?",
            (first["source_id"],),
        ).fetchone()
    finally:
        conn.close()
    assert row["enabled"] == 1
    assert row["config"] == '{"repository_url": "https://github.com/owner/repo", "search_dirs": ["logos"], "normalized": true}'
    assert row["identity_key"] == first["identity_key"]


def test_create_source_with_different_identity_creates_new_source(initialized):
    provider = _FakeProvider("different_identity", results=[])
    register_provider(provider)
    first = source.create_source(
        initialized,
        name="Repository A",
        source_type="git",
        provider_type="different_identity",
        config={"repository_url": "https://github.com/owner/repo-a"},
    )
    second = source.create_source(
        initialized,
        name="Repository B",
        source_type="git",
        provider_type="different_identity",
        config={"repository_url": "https://github.com/owner/repo-b"},
    )
    assert first["source_id"] != second["source_id"]
    assert first["identity_key"] != second["identity_key"]


def test_concurrent_create_same_identity_returns_one_source(initialized):
    barrier = threading.Barrier(2)

    class _ConcurrentProvider(_FakeProvider):
        def identity_locator(self, config):
            # 确保两个请求都完成配置校验，并在同一时间进入 Source Store 写入段。
            barrier.wait(timeout=5)
            return {"repository_url": config["repository_url"]}

    register_provider(_ConcurrentProvider("concurrent", results=[]))

    def create(name, search_dirs):
        return source.create_source(
            initialized,
            name=name,
            source_type="git",
            provider_type="concurrent",
            config={
                "repository_url": "https://github.com/owner/concurrent",
                "search_dirs": search_dirs,
            },
            return_created=True,
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(create, "Concurrent A", ["icons"]),
            executor.submit(create, "Concurrent B", ["logos"]),
        ]
        results = [future.result(timeout=10) for future in futures]

    first, second = results
    assert first[0]["source_id"] == second[0]["source_id"]
    assert first[0]["identity_key"] == second[0]["identity_key"]
    assert sum(1 for _, created in results if created) == 1
    assert first[0]["name"] == second[0]["name"]
    assert first[0]["config"] == second[0]["config"]

    conn = db.connect(initialized)
    try:
        count = conn.execute(
            "SELECT COUNT(*) FROM source WHERE identity_key = ?",
            (first[0]["identity_key"],),
        ).fetchone()[0]
    finally:
        conn.close()
    assert count == 1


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
    assert updated["identity_key"] == item["identity_key"]
    assert updated["identity_locator"] == item["identity_locator"]


def test_update_config_requires_provider(initialized, fake_provider):
    item = source.create_source(
        initialized,
        name="x",
        source_type="git",
        provider_type="fake",
        config={"repository_url": "https://github.com/a/b", "search_dirs": []},
    )
    updated = source.update_source(
        initialized, item["source_id"], config={"search_dirs": ["icons"]}
    )
    assert updated["config"]["normalized"] is True
    assert updated["config"]["repository_url"] == "https://github.com/a/b"
    assert updated["config"]["search_dirs"] == ["icons"]


def test_update_source_name_is_independent_of_identity(initialized, fake_provider):
    item = source.create_source(
        initialized, name="Original", source_type="git", provider_type="fake",
        config={"repository_url": "https://github.com/a/b"},
    )
    updated = source.update_source(initialized, item["source_id"], name="  Renamed  ")
    assert updated["name"] == "Renamed"
    assert updated["source_id"] == item["source_id"]
    assert updated["identity_key"] == item["identity_key"]
    assert updated["identity_locator"] == item["identity_locator"]
    assert updated["config"] == item["config"]


def test_remove_provider_configuration_preserves_source_and_icon_reference(initialized, fake_provider):
    item = source.create_source(
        initialized, name="Keep Identity", source_type="git", provider_type="fake",
        config={"repository_url": "https://github.com/a/b"},
    )
    conn = db.connect(initialized)
    try:
        conn.execute(
            "INSERT INTO icon "
            "(icon_id, filename, content_hash, source_id, source_url, status, file_status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                "I_aaaaaaaa", "linked.png", "a" * 64, item["source_id"],
                "https://github.com/a/b/linked.png", "active", "available",
            ),
        )
        conn.commit()
    finally:
        conn.close()

    source.remove_provider_configuration(initialized, item["source_id"])
    removed = source.get_source(initialized, item["source_id"])
    listed = {entry["source_id"]: entry for entry in source.list_sources(initialized)}
    assert removed["source_id"] == item["source_id"]
    assert removed["name"] == "Keep Identity"
    assert removed["enabled"] is None
    assert removed["config"] is None
    assert removed["identity_key"] == item["identity_key"]
    assert removed["identity_locator"] == item["identity_locator"]
    assert listed[item["source_id"]]["config"] is None
    assert listed[item["source_id"]]["configured"] is False
    assert listed[item["source_id"]]["enabled"] is None
    assert listed[item["source_id"]]["browsable"] is False

    conn = db.connect(initialized)
    try:
        icon = conn.execute(
            "SELECT source_id FROM icon WHERE icon_id = 'I_aaaaaaaa'"
        ).fetchone()
        source_count = conn.execute(
            "SELECT COUNT(*) FROM source WHERE source_id = ?", (item["source_id"],)
        ).fetchone()[0]
    finally:
        conn.close()
    assert icon["source_id"] == item["source_id"]
    assert source_count == 1

    # 对已移除配置重复执行 DELETE 是幂等的，不会删除 Source Identity。
    source.remove_provider_configuration(initialized, item["source_id"])
    assert source.get_source(initialized, item["source_id"])["identity_key"] == item["identity_key"]


def test_removed_source_allows_name_patch_but_rejects_configuration_patch(initialized, fake_provider):
    item = source.create_source(
        initialized, name="Before", source_type="git", provider_type="fake",
        config={"repository_url": "https://github.com/a/b"},
    )
    source.remove_provider_configuration(initialized, item["source_id"])

    with pytest.raises(errors.ApiError) as exc:
        source.update_source(initialized, item["source_id"], enabled=False)
    assert exc.value.code == "source_configuration_removed"

    with pytest.raises(errors.ApiError) as exc:
        source.update_source(initialized, item["source_id"], config={"search_dirs": ["icons"]})
    assert exc.value.code == "source_configuration_removed"

    renamed = source.update_source(initialized, item["source_id"], name="After")
    assert renamed["name"] == "After"
    assert renamed["enabled"] is None
    assert renamed["config"] is None
    assert renamed["source_id"] == item["source_id"]
    assert renamed["identity_key"] == item["identity_key"]


def test_upload_source_cannot_be_updated_or_removed(initialized):
    conn = db.connect(initialized)
    try:
        conn.execute(
            "INSERT INTO source "
            "(source_id, name, source_type, provider_type, enabled, builtin, config, "
            "identity_key, identity_locator) "
            "VALUES (?, ?, 'upload', NULL, NULL, 1, NULL, ?, ?)",
            ("S_00000000", "Upload", "upload", '{"kind":"upload"}'),
        )
        conn.commit()
    finally:
        conn.close()

    for kwargs in ({"enabled": False}, {"config": {}}):
        with pytest.raises(errors.ApiError) as exc:
            source.update_source(initialized, "S_00000000", **kwargs)
        assert exc.value.code == "upload_source_immutable"

    with pytest.raises(errors.ApiError) as exc:
        source.remove_provider_configuration(initialized, "S_00000000")
    assert exc.value.code == "upload_source_immutable"


def test_remove_builtin_rejected(initialized, fake_provider):
    item = source.create_source(
        initialized, name="x", source_type="git", provider_type="fake", builtin=True
    )
    with pytest.raises(errors.ApiError) as exc:
        source.remove_provider_configuration(initialized, item["source_id"])
    assert exc.value.code == "builtin_source"


def test_remove_provider_configuration_blocks_search_and_browse(initialized, client):
    class _CountingProvider(_FakeProvider):
        def __init__(self):
            super().__init__("counting_remove", results=[])
            self.search_calls = 0
            self.browse_calls = 0

        def search(self, context, source_item):
            self.search_calls += 1
            return []

        def browse(self, source_item, cursor=None):
            self.browse_calls += 1
            return []

    provider = _CountingProvider()
    from icon_library.providers import register_provider
    register_provider(provider)
    item = source.create_source(
        initialized, name="Counting", source_type="git",
        provider_type="counting_remove",
        config={"repository_url": "https://github.com/a/b"},
    )
    source.remove_provider_configuration(initialized, item["source_id"])

    from icon_library.search import from_advanced
    dispatcher.dispatch_search(initialized, from_advanced(name="anything"), deadline=1.0)
    assert provider.search_calls == 0

    response = client.get(f"/api/sources/{item['source_id']}/browse")
    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "source_configuration_removed"
    assert provider.browse_calls == 0


def test_list_enabled_sources_returns_only_configured_enabled_remote_sources(initialized, fake_provider):
    on = source.create_source(
        initialized, name="on", source_type="git", provider_type="fake",
        config={"repository_url": "https://github.com/a/b"},
    )
    off = source.create_source(
        initialized, name="off", source_type="git", provider_type="fake",
        config={"repository_url": "https://github.com/c/d"},
    )
    removed = source.create_source(
        initialized, name="removed", source_type="resolver", provider_type="fake",
        config={"repository_url": "https://github.com/e/f"},
    )
    source.update_source(initialized, off["source_id"], enabled=False)
    source.remove_provider_configuration(initialized, removed["source_id"])

    # Upload 是合法 Source Identity，但没有 Provider Configuration，不能进入 Search。
    conn = db.connect(initialized)
    try:
        conn.execute(
            "INSERT INTO source "
            "(source_id, name, source_type, provider_type, enabled, builtin, config, "
            "identity_key, identity_locator) "
            "VALUES (?, ?, 'upload', NULL, NULL, 1, NULL, ?, ?)",
            ("S_00000000", "Upload", "upload", '{"kind":"upload"}'),
        )
        conn.commit()
    finally:
        conn.close()

    enabled = source.list_enabled_sources(initialized)
    ids = {item["source_id"] for item in enabled}
    assert ids == {on["source_id"]}
    assert enabled[0]["configured"] is True
    assert enabled[0]["enabled"] == 1
    assert isinstance(enabled[0]["config"], dict)

    # Source Registry 仍保留被移除配置的历史身份，Upload 也仍然可见。
    listed = {item["source_id"]: item for item in source.list_sources(initialized)}
    assert removed["source_id"] in listed
    assert listed[removed["source_id"]]["configured"] is False
    assert listed[removed["source_id"]]["enabled"] is None
    assert listed["S_00000000"]["configured"] is False
    assert listed["S_00000000"]["enabled"] is None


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


def test_dispatcher_only_calls_configured_enabled_remote_sources(initialized):
    calls = []

    class _CountingProvider(_FakeProvider):
        def search(self, context, source_item):
            calls.append(source_item["source_id"])
            return []

    register_provider(_CountingProvider("dispatcher_b007"))
    enabled = source.create_source(
        initialized, name="enabled", source_type="git", provider_type="dispatcher_b007",
        config={"repository_url": "https://example.com/enabled"},
    )
    disabled = source.create_source(
        initialized, name="disabled", source_type="git", provider_type="dispatcher_b007",
        config={"repository_url": "https://example.com/disabled"},
    )
    removed = source.create_source(
        initialized, name="removed", source_type="resolver", provider_type="dispatcher_b007",
        config={"repository_url": "https://example.com/removed"},
    )
    source.update_source(initialized, disabled["source_id"], enabled=False)
    source.remove_provider_configuration(initialized, removed["source_id"])

    conn = db.connect(initialized)
    try:
        conn.execute(
            "INSERT INTO source "
            "(source_id, name, source_type, provider_type, enabled, builtin, config, "
            "identity_key, identity_locator) "
            "VALUES (?, ?, 'upload', NULL, NULL, 1, NULL, ?, ?)",
            ("S_00000000", "Upload", "upload", '{"kind":"upload"}'),
        )
        conn.commit()
    finally:
        conn.close()

    from icon_library.search import from_advanced

    result = dispatcher.dispatch_search(
        initialized, from_advanced(name="anything"), deadline=1.0
    )
    assert calls == [enabled["source_id"]]
    assert set(result["diagnostics"]) == {enabled["source_id"]}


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

    renamed = client.patch(f"/api/sources/{item['source_id']}", json={"name": "  Renamed GitHub  "})
    assert renamed.status_code == 200
    assert renamed.get_json()["name"] == "Renamed GitHub"
    assert renamed.get_json()["source_id"] == item["source_id"]

    patched = client.patch(f"/api/sources/{item['source_id']}", json={"enabled": False})
    assert patched.status_code == 200
    assert patched.get_json()["enabled"] == 0

    assert client.delete(f"/api/sources/{item['source_id']}").status_code == 204
    assert client.delete(f"/api/sources/{item['source_id']}").status_code == 204
    remaining = client.get("/api/sources").get_json()["items"]
    retained = next(entry for entry in remaining if entry["source_id"] == item["source_id"])
    assert retained["name"] == "Renamed GitHub"
    assert retained["enabled"] is None
    assert retained["config"] is None
class _IdentityProvider(_FakeProvider):
    """带身份定位契约的假 Provider（B-001 / L-003 测试）。"""

    immutable_config_keys = frozenset({"repo"})

    def validate_config(self, config):
        if config.get("bad"):
            raise ValueError("bad config")
        return {**config, "normalized": True}

    def identity_locator(self, config):
        return {"repo": config["repo"]}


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


def test_list_sources_browsable_requires_configured_enabled_provider(initialized):
    register_provider(_FakeProvider("fake_no_browse_b007"))
    register_provider(_BrowsableProvider("fake_has_browse_b007"))
    no_browse = source.create_source(
        initialized, name="no browse", source_type="api",
        provider_type="fake_no_browse_b007",
        config={"repository_url": "https://example.com/no-browse"},
    )
    active = source.create_source(
        initialized, name="active browse", source_type="api",
        provider_type="fake_has_browse_b007",
        config={"repository_url": "https://example.com/active"},
    )
    disabled = source.create_source(
        initialized, name="disabled browse", source_type="api",
        provider_type="fake_has_browse_b007",
        config={"repository_url": "https://example.com/disabled"},
    )
    removed = source.create_source(
        initialized, name="removed browse", source_type="api",
        provider_type="fake_has_browse_b007",
        config={"repository_url": "https://example.com/removed"},
    )
    source.update_source(initialized, disabled["source_id"], enabled=False)
    source.remove_provider_configuration(initialized, removed["source_id"])

    items = {item["source_id"]: item for item in source.list_sources(initialized)}
    assert items[no_browse["source_id"]]["configured"] is True
    assert items[no_browse["source_id"]]["enabled"] == 1
    assert items[no_browse["source_id"]]["browsable"] is False
    assert items[active["source_id"]]["configured"] is True
    assert items[active["source_id"]]["enabled"] == 1
    assert items[active["source_id"]]["browsable"] is True
    assert items[disabled["source_id"]]["configured"] is True
    assert items[disabled["source_id"]]["enabled"] == 0
    assert items[disabled["source_id"]]["browsable"] is False
    assert items[removed["source_id"]]["configured"] is False
    assert items[removed["source_id"]]["enabled"] is None
    assert items[removed["source_id"]]["browsable"] is False
    # get_source 与 list_sources 使用相同的派生 configured 语义。
    assert source.get_source(initialized, removed["source_id"])["configured"] is False


def test_api_sources_list_includes_browsable(initialized, fake_provider, client):
    item = source.create_source(initialized, name="x", source_type="api", provider_type="fake")
    body = client.get("/api/sources").get_json()
    entry = next(s for s in body["items"] if s["source_id"] == item["source_id"])
    assert entry["configured"] is True
    assert entry["enabled"] == 1
    assert entry["browsable"] is False



def test_create_source_persists_canonical_identity(initialized):
    register_provider(_IdentityProvider("canonical"))
    item = source.create_source(
        initialized,
        name="Display Name",
        source_type="git",
        provider_type="canonical",
        config={"repo": "https://example.com/repo", "search_dirs": ["icons"]},
    )
    expected_locator = {"repo": "https://example.com/repo"}
    expected_key, expected_locator_json = source._build_identity(
        "git", "canonical", expected_locator
    )
    assert item["identity_key"] == expected_key
    assert item["identity_locator"] == expected_locator

    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT identity_key, identity_locator FROM source WHERE source_id = ?",
            (item["source_id"],),
        ).fetchone()
    finally:
        conn.close()
    assert row["identity_key"] == expected_key
    assert row["identity_locator"] == expected_locator_json
    assert row["identity_locator"] == '{"repo":"https://example.com/repo"}'


def test_identity_key_is_deterministic_and_canonical():
    first = {"repository_url": "https://example.com/repo", "branch": "main"}
    reordered = {"branch": "main", "repository_url": "https://example.com/repo"}
    key_a, locator_a = source._build_identity("git", "github", first)
    key_b, locator_b = source._build_identity("git", "github", reordered)
    assert key_a == key_b
    assert locator_a == locator_b
    assert len(key_a) == 64
    assert all(char in "0123456789abcdef" for char in key_a)


def test_identity_key_changes_with_source_locator():
    key_a, _ = source._build_identity(
        "git", "github", {"repository_url": "https://example.com/a", "branch": "main"}
    )
    key_b, _ = source._build_identity(
        "git", "github", {"repository_url": "https://example.com/b", "branch": "main"}
    )
    assert key_a != key_b


def test_identity_key_includes_source_and_provider_types():
    locator = {"endpoint": "https://example.com/icons"}
    key_a, _ = source._build_identity("api", "provider_a", locator)
    key_b, _ = source._build_identity("api", "provider_b", locator)
    key_c, _ = source._build_identity("resolver", "provider_a", locator)
    assert key_a != key_b
    assert key_a != key_c


def test_identity_locator_excludes_runtime_search_dirs():
    provider = _IdentityProvider("identity_runtime")
    first = {"repo": "https://example.com/repo", "search_dirs": ["icons"], "normalized": True}
    second = {"repo": "https://example.com/repo", "search_dirs": ["logos"], "normalized": True}
    locator_a = get_identity_locator(provider, first)
    locator_b = get_identity_locator(provider, second)
    assert locator_a == locator_b == {"repo": "https://example.com/repo"}
    key_a, _ = source._build_identity("git", "identity_runtime", locator_a)
    key_b, _ = source._build_identity("git", "identity_runtime", locator_b)
    assert key_a == key_b


def test_identity_locator_changes_when_identity_field_changes():
    provider = _IdentityProvider("identity_change")
    first = get_identity_locator(provider, {"repo": "https://example.com/a"})
    second = get_identity_locator(provider, {"repo": "https://example.com/b"})
    key_a, _ = source._build_identity("git", "identity_change", first)
    key_b, _ = source._build_identity("git", "identity_change", second)
    assert key_a != key_b


def test_create_source_rejects_provider_source_type_mismatch(initialized):
    class _GitOnlyProvider(_FakeProvider):
        source_type = "git"

    register_provider(_GitOnlyProvider("git_only"))
    with pytest.raises(errors.ApiError) as exc:
        source.create_source(
            initialized,
            name="wrong type",
            source_type="api",
            provider_type="git_only",
        )
    assert exc.value.code == "source_type_mismatch"


def test_identity_locator_must_be_object(initialized):
    class _InvalidIdentityProvider(_FakeProvider):
        def identity_locator(self, config):
            return ["not", "an", "object"]

    register_provider(_InvalidIdentityProvider("invalid_identity"))
    with pytest.raises(errors.ApiError) as exc:
        source.create_source(
            initialized,
            name="invalid identity",
            source_type="git",
            provider_type="invalid_identity",
        )
    assert exc.value.code == "invalid_identity_locator"


def test_legacy_provider_identity_fallback_uses_immutable_fields():
    class _LegacyProvider:
        provider_type = "legacy"
        immutable_config_keys = frozenset({"repo", "branch"})

    locator = get_identity_locator(
        _LegacyProvider(),
        {"repo": "https://example.com/repo", "branch": "main", "search_dirs": ["icons"]},
    )
    assert locator == {"repo": "https://example.com/repo", "branch": "main"}



def test_resolver_same_normalized_endpoint_reuses_source_identity(initialized):
    first = source.create_source(
        initialized,
        name="Custom Resolver",
        source_type="resolver",
        provider_type="url_icon_resolver",
        config={
            "endpoint_template": " HTTPS://ICONS.EXAMPLE:443/favicon?url={url}#ignored ",
            "input_mode": "url",
        },
    )
    repeated = source.create_source(
        initialized,
        name="Different Display Name",
        source_type="resolver",
        provider_type="url_icon_resolver",
        config={
            "endpoint_template": "https://icons.example/favicon?url={url}",
            "input_mode": "url",
        },
    )
    assert first["source_id"] == repeated["source_id"]
    assert first["identity_key"] == repeated["identity_key"]
    assert first["identity_locator"] == {
        "endpoint_template": "https://icons.example/favicon?url={url}"
    }
    # Source.name 是独立显示信息，不参与身份；重复添加不覆盖已有名称。
    assert repeated["name"] == "Custom Resolver"


def test_resolver_different_endpoint_templates_get_distinct_source_ids(initialized):
    first = source.create_source(
        initialized,
        name="Resolver A",
        source_type="resolver",
        provider_type="url_icon_resolver",
        config={"endpoint_template": "https://icons.example/a?url={url}", "input_mode": "url"},
    )
    second = source.create_source(
        initialized,
        name="Resolver B",
        source_type="resolver",
        provider_type="url_icon_resolver",
        config={"endpoint_template": "https://icons.example/b?url={url}", "input_mode": "url"},
    )
    assert first["source_id"] != second["source_id"]
    assert first["identity_key"] != second["identity_key"]


def test_resolver_endpoint_template_is_immutable(initialized):
    item = source.create_source(
        initialized,
        name="Custom Resolver",
        source_type="resolver",
        provider_type="url_icon_resolver",
        config={"endpoint_template": "https://icons.example/a?url={url}", "input_mode": "url"},
    )
    with pytest.raises(errors.ApiError) as exc:
        source.update_source(
            initialized,
            item["source_id"],
            config={"endpoint_template": "https://icons.example/b?url={url}"},
        )
    assert exc.value.code == "immutable_source_identity"
    unchanged = source.get_source(initialized, item["source_id"])
    assert unchanged["config"]["endpoint_template"] == "https://icons.example/a?url={url}"
    assert unchanged["identity_key"] == item["identity_key"]


def test_resolver_runtime_options_can_change_without_changing_identity(initialized):
    template = "https://icons.example/resolve?url={url}&domain={domain}"
    item = source.create_source(
        initialized,
        name="Custom Resolver",
        source_type="resolver",
        provider_type="url_icon_resolver",
        config={
            "endpoint_template": template,
            "input_mode": "url",
            "response_type": "direct",
        },
    )
    updated = source.update_source(
        initialized,
        item["source_id"],
        config={"input_mode": "domain", "response_type": "redirect"},
    )
    assert updated["source_id"] == item["source_id"]
    assert updated["identity_key"] == item["identity_key"]
    assert updated["identity_locator"] == item["identity_locator"]
    assert updated["config"]["input_mode"] == "domain"
    assert updated["config"]["response_type"] == "redirect"


def test_update_config_cannot_change_identity_locator_without_immutable_keys(initialized):
    class _LocatorOnlyProvider(_FakeProvider):
        immutable_config_keys = frozenset()

        def identity_locator(self, config):
            return {"endpoint": config["endpoint"]}

    register_provider(_LocatorOnlyProvider("locator_only"))
    item = source.create_source(
        initialized,
        name="resolver",
        source_type="resolver",
        provider_type="locator_only",
        config={"endpoint": "https://example.com/a"},
    )
    with pytest.raises(errors.ApiError) as exc:
        source.update_source(
            initialized,
            item["source_id"],
            config={"endpoint": "https://example.com/b"},
        )
    assert exc.value.code == "immutable_source_identity"

def test_list_sources_browsable_requires_enabled_config_and_provider_capability(initialized):
    git_source = source.create_source(
        initialized,
        name="Browsable Git",
        source_type="git",
        provider_type="github",
        config={
            "repository_url": "https://github.com/owner/browsable",
            "branch": "main",
            "search_dirs": ["icons"],
        },
    )
    api_source = source.create_source(
        initialized,
        name="Search Only API",
        source_type="api",
        provider_type="iconify",
    )

    listed = {item["source_id"]: item for item in source.list_sources(initialized)}
    assert listed[git_source["source_id"]]["browsable"] is True
    assert listed[api_source["source_id"]]["browsable"] is False

    source.update_source(initialized, git_source["source_id"], enabled=False)
    disabled = {
        item["source_id"]: item for item in source.list_sources(initialized)
    }
    assert disabled[git_source["source_id"]]["browsable"] is False

    source.update_source(initialized, git_source["source_id"], enabled=True)
    source.remove_provider_configuration(initialized, git_source["source_id"])
    removed = {
        item["source_id"]: item for item in source.list_sources(initialized)
    }
    assert removed[git_source["source_id"]]["configured"] is False
    assert removed[git_source["source_id"]]["browsable"] is False


def test_source_browse_candidate_group_preserves_provider_order_without_soft_evaluation(
    monkeypatch,
):
    store = candidates.CandidateGroupStore()
    source_id = "S_aaaaaaaa"
    results = [
        RawResult(
            provider_type="github",
            source_id=source_id,
            display_name=name,
            fetch_locator={"url": f"https://cdn.example.com/{name}"},
            metadata={"order": index},
        )
        for index, name in enumerate(("zeta.svg", "alpha.svg"))
    ]

    def unexpected_soft_evaluation(*args, **kwargs):
        pytest.fail("Source Browse 不得执行 Search Soft Evaluation")

    monkeypatch.setattr(candidates, "soft_evaluate", unexpected_soft_evaluation)
    group_id = candidates.build_source_browse_candidate_group(
        results,
        source_id=source_id,
        provider_type="github",
        store=store,
    )

    group = store.get_group(group_id)
    assert [item.display_name for item in group.candidates] == [
        "zeta.svg",
        "alpha.svg",
    ]
    assert [item.metadata["order"] for item in group.candidates] == [0, 1]
    assert all(item.source_id == source_id for item in group.candidates)
    assert all(item.provider_type == "github" for item in group.candidates)
    assert all(item.score == 0 for item in group.candidates)
    store.close_group(group_id)


def test_source_browse_candidate_group_rejects_foreign_source_before_hard_filter():
    store = candidates.CandidateGroupStore()
    result = RawResult(
        provider_type="github",
        source_id="S_bbbbbbbb",
        display_name="not-an-icon.txt",
        fetch_locator={},
    )

    with pytest.raises(errors.ApiError) as exc:
        candidates.build_source_browse_candidate_group(
            [result],
            source_id="S_aaaaaaaa",
            provider_type="github",
            store=store,
        )

    assert exc.value.status_code == 502
    assert exc.value.code == "source_identity_mismatch"
    assert not store._groups
