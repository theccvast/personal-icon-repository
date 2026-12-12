"""N-001~N-006：URL 解析器 Provider 契约 / LAN 门控 / 主链接入 / 内置源。"""

import pytest

from icon_library import candidates, dispatcher, schema, source
from icon_library.evaluation import hard_filter_remote
from icon_library.providers import RawResult, get_provider
from icon_library.search import from_advanced, from_browser

URL_ICON_RESOLVER = "url_icon_resolver"


@pytest.fixture
def initialized(app_paths):
    schema.initialize(app_paths)
    return app_paths


def _provider():
    return get_provider(URL_ICON_RESOLVER)


def _source(config=None):
    return {
        "source_id": "S_aaaaaaaa",
        "config": config
        or {
            "endpoint_template": "https://icons.duckduckgo.com/ip3/{domain}.ico",
            "input_mode": "domain",
        },
    }


def test_provider_registered():
    assert _provider() is not None
    assert _provider().provider_type == URL_ICON_RESOLVER


def test_validate_config_rules():
    provider = _provider()
    with pytest.raises(ValueError):
        provider.validate_config({"endpoint_template": "ftp://x/{domain}", "input_mode": "domain"})
    with pytest.raises(ValueError):
        provider.validate_config({"endpoint_template": "https://x/{url}", "input_mode": "domain"})
    with pytest.raises(ValueError):
        provider.validate_config({"endpoint_template": "https://x/{domain}", "input_mode": "url"})
    with pytest.raises(ValueError):
        provider.validate_config({"endpoint_template": "https://x/{url}", "input_mode": "url", "response_type": "json"})
    cfg = provider.validate_config({"endpoint_template": "https://x/{url}", "input_mode": "url"})
    assert cfg == {"endpoint_template": "https://x/{url}", "input_mode": "url", "response_type": "direct"}


def test_resolver_identity_normalizes_endpoint_template():
    provider = _provider()
    config = provider.validate_config({
        "endpoint_template": "  HTTPS://ICONS.EXAMPLE:443/favicon?url={url}#unused  ",
        "input_mode": "url",
    })
    assert config["endpoint_template"] == "https://icons.example/favicon?url={url}"
    assert provider.identity_locator(config) == {
        "endpoint_template": "https://icons.example/favicon?url={url}"
    }
    assert provider.immutable_config_keys == frozenset({"endpoint_template"})


def test_resolver_identity_excludes_name_and_runtime_options():
    provider = _provider()
    template = "https://icons.example/resolve?url={url}&domain={domain}"
    by_url = provider.validate_config({
        "endpoint_template": template,
        "input_mode": "url",
        "response_type": "direct",
    })
    by_domain = provider.validate_config({
        "endpoint_template": template,
        "input_mode": "domain",
        "response_type": "redirect",
    })
    assert provider.identity_locator(by_url) == provider.identity_locator(by_domain)


def test_search_url_mode_builds_locator():
    ctx = from_browser(url="https://github.com", domain="github.com")
    results = _provider().search(
        ctx,
        {
            "source_id": "S_aaaaaaaa",
            "config": {"endpoint_template": "https://www.favicon.vip/get.php?url={url}", "input_mode": "url"},
        },
    )
    assert len(results) == 1
    assert results[0].source_id == "S_aaaaaaaa"
    assert results[0].fetch_locator["url"] == "https://www.favicon.vip/get.php?url=https://github.com"
    assert results[0].display_name == "github.com.ico"
    assert results[0].metadata["domain"] == "github.com"


def test_search_domain_mode_builds_locator():
    ctx = from_browser(url="https://github.com", domain="github.com")
    results = _provider().search(ctx, _source())
    assert results[0].fetch_locator["url"] == "https://icons.duckduckgo.com/ip3/github.com.ico"


def test_search_skips_private_and_local():
    provider = _provider()
    for domain in ("192.168.1.20", "myhost.local", "127.0.0.1"):
        assert provider.search(from_advanced(domain=domain), _source()) == []


def test_search_no_input_returns_empty():
    ctx = from_advanced(name="github")
    assert _provider().search(ctx, _source({"endpoint_template": "https://x/{url}", "input_mode": "url"})) == []


def test_hard_filter_accepts_resolver_locator_without_extension():
    rr = RawResult(
        provider_type=URL_ICON_RESOLVER,
        source_id="S_aaaaaaaa",
        display_name="github.com.ico",
        fetch_locator={"url": "https://www.favicon.vip/get.php?url=x"},
    )
    assert len(hard_filter_remote([rr])) == 1


def test_hard_filter_other_providers_still_extension_checked():
    rr = RawResult(
        provider_type="iconify",
        source_id="S_aaaaaaaa",
        display_name="x",
        fetch_locator={"url": "https://api.example.com/get.php?id=1"},
    )
    assert hard_filter_remote([rr]) == []


def test_resolver_source_enters_candidate_chain(initialized):
    source.create_source(
        initialized,
        name="favicon.vip",
        source_type="resolver",
        provider_type=URL_ICON_RESOLVER,
        config={"endpoint_template": "https://www.favicon.vip/get.php?url={url}", "input_mode": "url"},
    )
    ctx = from_browser(url="https://github.com", domain="github.com", title="GitHub")
    dr = dispatcher.dispatch_search(initialized, ctx)
    group = candidates.build_candidate_group(ctx, dr)
    resolver_candidate = next(
        item for item in candidates.get_store().get_group(group["group_id"]).candidates
        if item.display_name == "github.com.ico"
    )
    assert resolver_candidate.source_id is not None
    assert any(item["origin"] == "remote" and item["display_name"] == "github.com.ico" for item in group["items"])


def test_ensure_builtin_sources_seeds_three_resolvers_idempotently(initialized):
    source.ensure_builtin_sources(initialized)
    resolver_sources = [
        s for s in source.list_sources(initialized)
        if s["provider_type"] == URL_ICON_RESOLVER
    ]
    assert len(resolver_sources) == 3
    assert {s["name"] for s in resolver_sources} == {
        "DuckDuckGo Icons",
        "favicon.vip",
        "bqb.cool",
    }
    assert all(s["builtin"] == 1 and s["enabled"] == 1 for s in resolver_sources)
    assert len(source.list_sources(initialized)) == 7

    source.ensure_builtin_sources(initialized)
    assert len([
        s for s in source.list_sources(initialized)
        if s["provider_type"] == URL_ICON_RESOLVER
    ]) == 3
