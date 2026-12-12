"""C-001：统一内置 Source 初始化与启动失败边界。"""

import pytest

from icon_library import (
    api_providers,  # noqa: F401
    bootstrap,
    candidates,
    github_provider,  # noqa: F401
    integrity,
    notifications,
    resolvers,  # noqa: F401
    schema,
    source,
    trash,
)
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.search import fts


@pytest.fixture
def initialized(app_paths):
    schema.initialize(app_paths)
    return app_paths


def _source_snapshot(paths):
    fields = (
        "source_id",
        "name",
        "source_type",
        "provider_type",
        "enabled",
        "builtin",
        "config",
        "identity_key",
        "identity_locator",
    )
    return {
        item["source_id"]: {field: item[field] for field in fields}
        for item in source.list_sources(paths)
    }


def test_create_app_seeds_upload_three_api_and_three_resolver_sources(
    initialized, monkeypatch
):
    calls = []

    real_ensure = source.ensure_builtin_sources

    def track_ensure(paths):
        calls.append("sources")
        real_ensure(paths)

    monkeypatch.setattr(source, "ensure_builtin_sources", track_ensure)
    monkeypatch.setattr(
        bootstrap, "recover_pending_jobs", lambda paths: calls.append("recovery")
    )
    monkeypatch.setattr(fts, "rebuild_index", lambda paths: calls.append("fts"))
    monkeypatch.setattr(
        trash, "start_trash_cleaner", lambda paths: calls.append("trash")
    )
    monkeypatch.setattr(
        integrity, "start_integrity_scanner", lambda paths: calls.append("integrity")
    )
    monkeypatch.setattr(
        candidates, "start_candidate_sweeper", lambda: calls.append("candidate")
    )
    monkeypatch.setattr(
        notifications,
        "start_notification_writer",
        lambda paths: calls.append("notification"),
    )

    app = bootstrap.create_app(paths=initialized)

    assert app.extensions["icon_library"]["paths"] == initialized
    assert calls == [
        "sources",
        "recovery",
        "fts",
        "trash",
        "integrity",
        "candidate",
        "notification",
    ]

    items = source.list_sources(initialized)
    assert len(items) == 7

    upload = next(item for item in items if item["source_type"] == "upload")
    assert upload["source_id"] == UPLOAD_SOURCE_ID
    assert upload["name"] == "Upload"
    assert upload["provider_type"] is None
    assert upload["enabled"] is None
    assert upload["config"] is None
    assert upload["builtin"] == 1

    api_sources = {
        item["provider_type"]: item
        for item in items
        if item["source_type"] == "api"
    }
    assert set(api_sources) == {"iconify", "grida", "open_icon"}
    assert api_sources["iconify"]["name"] == "Iconify"
    assert api_sources["grida"]["name"] == "Grida Icons"
    assert api_sources["open_icon"]["name"] == "Open Icon"

    resolver_sources = [
        item for item in items if item["source_type"] == "resolver"
    ]
    assert {item["name"] for item in resolver_sources} == {
        "DuckDuckGo Icons",
        "favicon.vip",
        "bqb.cool",
    }
    assert all(item["builtin"] == 1 for item in items)
    assert all(
        item["enabled"] == 1 and item["config"] is not None
        for item in items
        if item["source_type"] in ("api", "resolver")
    )
    assert not any(item["source_type"] == "git" for item in items)


def test_builtin_source_initialization_is_idempotent(initialized):
    source.ensure_builtin_sources(initialized)
    first = _source_snapshot(initialized)

    source.ensure_builtin_sources(initialized)
    second = _source_snapshot(initialized)

    assert second == first
    assert len(second) == 7


def test_existing_single_resolver_does_not_skip_other_builtin_resolvers(initialized):
    first_spec = source.BUILTIN_RESOLVER_SOURCES[0]
    existing_config = {**first_spec["config"], "response_type": "redirect"}
    first = source.create_source(
        initialized,
        name="My DuckDuckGo",
        source_type="resolver",
        provider_type=source.RESOLVER_PROVIDER_TYPE,
        config=existing_config,
        builtin=False,
    )
    source.update_source(initialized, first["source_id"], enabled=False)

    source.ensure_builtin_sources(initialized)

    resolver_sources = [
        item for item in source.list_sources(initialized)
        if item["source_type"] == "resolver"
    ]
    assert len(resolver_sources) == 3
    assert {
        item["config"]["endpoint_template"] for item in resolver_sources
    } == {
        spec["config"]["endpoint_template"]
        for spec in source.BUILTIN_RESOLVER_SOURCES
    }
    retained = next(
        item for item in resolver_sources if item["source_id"] == first["source_id"]
    )
    assert retained["identity_key"] == first["identity_key"]
    assert retained["name"] == "My DuckDuckGo"
    assert retained["enabled"] == 0
    assert retained["config"]["response_type"] == "redirect"
    assert retained["builtin"] == 1


def test_existing_api_catalog_is_promoted_without_resetting_user_settings(initialized):
    existing = source.create_source(
        initialized,
        name="My Iconify",
        source_type="api",
        provider_type="iconify",
        config={"prefix": "mdi"},
        builtin=False,
    )
    source.update_source(initialized, existing["source_id"], enabled=False)

    source.ensure_builtin_sources(initialized)

    retained = source.get_source(initialized, existing["source_id"])
    assert retained["builtin"] == 1
    assert retained["name"] == "My Iconify"
    assert retained["enabled"] == 0
    assert retained["config"] == {"prefix": "mdi"}
    assert retained["identity_key"] == existing["identity_key"]


def test_bootstrap_does_not_reset_existing_source_name_enabled_or_config(initialized):
    source.ensure_builtin_sources(initialized)

    iconify = next(
        item for item in source.list_sources(initialized)
        if item["provider_type"] == "iconify"
    )
    updated_iconify = source.update_source(
        initialized,
        iconify["source_id"],
        name="My Iconify",
        enabled=False,
        config={"prefix": "mdi"},
    )

    resolver = next(
        item for item in source.list_sources(initialized)
        if item["name"] == "DuckDuckGo Icons"
    )
    updated_resolver = source.update_source(
        initialized,
        resolver["source_id"],
        name="My Resolver",
        enabled=False,
        config={"response_type": "redirect"},
    )

    upload = next(
        item for item in source.list_sources(initialized)
        if item["source_type"] == "upload"
    )
    source.update_source(initialized, upload["source_id"], name="My Upload")

    source.ensure_builtin_sources(initialized)

    after = {item["source_id"]: item for item in source.list_sources(initialized)}
    assert after[iconify["source_id"]]["name"] == "My Iconify"
    assert after[iconify["source_id"]]["enabled"] == 0
    assert after[iconify["source_id"]]["config"] == {"prefix": "mdi"}
    assert after[iconify["source_id"]]["identity_key"] == updated_iconify["identity_key"]

    assert after[resolver["source_id"]]["name"] == "My Resolver"
    assert after[resolver["source_id"]]["enabled"] == 0
    assert after[resolver["source_id"]]["config"]["response_type"] == "redirect"
    assert after[resolver["source_id"]]["identity_key"] == updated_resolver["identity_key"]

    assert after[UPLOAD_SOURCE_ID]["name"] == "My Upload"


def test_upload_source_initialization_failure_aborts_app_before_recovery(
    initialized, monkeypatch
):
    calls = []

    def fail_upload(paths):
        calls.append("upload")
        raise RuntimeError("Upload Source 初始化失败")

    monkeypatch.setattr(source, "_ensure_upload_source", fail_upload)
    monkeypatch.setattr(
        bootstrap, "recover_pending_jobs", lambda paths: calls.append("recovery")
    )

    with pytest.raises(RuntimeError, match="Upload Source 初始化失败"):
        bootstrap.create_app(paths=initialized)

    assert calls == ["upload"]
