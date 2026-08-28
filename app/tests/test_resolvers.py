"""N-001~N-004：Resolver Contract / 注册表 / private-local 门控。"""

import pytest

from icon_library import resolvers
from icon_library.providers import RawResult
from icon_library.search import from_advanced, from_browser


class _FakeResolver:
    def __init__(self, results=None, fail=False):
        self.resolver_type = "fake"
        self.calls = []
        self.results = results or []
        self.fail = fail

    def resolve(self, context):
        self.calls.append(context.url or context.domain)
        if self.fail:
            raise RuntimeError("boom")
        return self.results


def test_register_and_get():
    assert resolvers.resolver_types() == set()
    fake = _FakeResolver()
    resolvers.register_resolver(fake)
    assert resolvers.get_resolver("fake") is fake
    assert "fake" in resolvers.resolver_types()


def test_resolve_public_url(monkeypatch):
    fake = _FakeResolver(results=[RawResult(provider_type="fake", source_id="S_aaaaaaaa", display_name="x", fetch_locator={"url": "https://x"})])
    monkeypatch.setattr(resolvers, "_registry", {"fake": fake})
    ctx = from_browser(url="https://github.com", domain="github.com")
    results = resolvers.resolve_icon(ctx)
    assert fake.calls == ["https://github.com"]
    assert len(results) == 1


def test_resolve_skips_private_lan(monkeypatch):
    fake = _FakeResolver()
    monkeypatch.setattr(resolvers, "_registry", {"fake": fake})
    ctx = from_advanced(domain="192.168.1.20")
    assert resolvers.resolve_icon(ctx) == []
    assert fake.calls == []


def test_resolve_skips_local_domain(monkeypatch):
    fake = _FakeResolver()
    monkeypatch.setattr(resolvers, "_registry", {"fake": fake})
    ctx = from_advanced(domain="myhost.local")
    assert resolvers.resolve_icon(ctx) == []
    assert fake.calls == []


def test_resolve_skips_no_input(monkeypatch):
    fake = _FakeResolver()
    monkeypatch.setattr(resolvers, "_registry", {"fake": fake})
    ctx = from_advanced(name="github")
    assert resolvers.resolve_icon(ctx) == []
    assert fake.calls == []


def test_resolve_error_treated_as_no_result(monkeypatch):
    fake = _FakeResolver(fail=True)
    monkeypatch.setattr(resolvers, "_registry", {"fake": fake})
    ctx = from_browser(url="https://github.com", domain="github.com")
    assert resolvers.resolve_icon(ctx) == []


def test_loopback_skipped(monkeypatch):
    fake = _FakeResolver()
    monkeypatch.setattr(resolvers, "_registry", {"fake": fake})
    ctx = from_advanced(domain="127.0.0.1")
    assert resolvers.resolve_icon(ctx) == []
    assert fake.calls == []
