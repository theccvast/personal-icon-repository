"""D-001~D-007：Remote Fetch 通用执行器与安全策略。"""

import ipaddress
from pathlib import Path

import pytest

from icon_library import errors, remote_fetch
from icon_library.remote_fetch import FetchContext, TemporaryRemoteAsset


@pytest.fixture
def allow_loopback(monkeypatch):
    monkeypatch.setattr(
        remote_fetch,
        "_validate_remote_host",
        lambda hostname, *, context, page_url=None: {"127.0.0.1"},
    )


def _stub_resolve(monkeypatch, mapping):
    def fake_resolve(hostname):
        if hostname not in mapping:
            raise errors.ApiError(400, "invalid_url", "无法解析链接地址")
        return mapping[hostname]

    monkeypatch.setattr(remote_fetch, "_resolve_host", fake_resolve)


def test_parse_url_valid():
    parsed = remote_fetch._parse_url("https://example.com/icon.png")
    assert parsed.scheme == "https"
    assert parsed.hostname == "example.com"


def test_parse_url_rejects_scheme():
    with pytest.raises(errors.ApiError) as exc:
        remote_fetch._parse_url("ftp://example.com/icon.png")
    assert exc.value.status_code == 400
    assert exc.value.code == "invalid_url"


def test_parse_url_rejects_blank_netloc():
    with pytest.raises(errors.ApiError) as exc:
        remote_fetch._parse_url("https://")
    assert exc.value.code == "invalid_url"


def test_host_header():
    assert remote_fetch._host_header(remote_fetch._parse_url("https://example.com/a")) == "example.com"
    assert remote_fetch._host_header(remote_fetch._parse_url("https://example.com:8080/a")) == "example.com:8080"
    assert remote_fetch._host_header(remote_fetch._parse_url("https://example.com:443/a")) == "example.com"
    assert remote_fetch._host_header(remote_fetch._parse_url("http://example.com:80/a")) == "example.com"


def test_redirect_timeout_and_max_size_constants():
    assert remote_fetch.MAX_REDIRECTS == 5
    assert remote_fetch.DOWNLOAD_TIMEOUT_SECONDS == 15
    assert remote_fetch.MAX_FILE_BYTES == 10 * 1024 * 1024


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "127.0.0.2",
        "::1",
        "169.254.1.1",
        "224.0.0.1",
        "0.0.0.0",
        "100.100.100.200",
        "240.0.0.1",
    ],
)
def test_dangerous_ip_always_blocked(address):
    assert remote_fetch._is_dangerous_ip(ipaddress.ip_address(address))


@pytest.mark.parametrize(
    "address",
    ["93.184.216.34", "8.8.8.8", "192.168.1.20", "10.0.0.1", "172.16.0.1"],
)
def test_dangerous_ip_allows_public_and_ordinary_lan(address):
    assert not remote_fetch._is_dangerous_ip(ipaddress.ip_address(address))


@pytest.mark.parametrize(
    "address",
    ["192.168.1.20", "10.0.0.1", "172.16.0.1", "172.31.255.255"],
)
def test_ordinary_lan_true(address):
    assert remote_fetch._is_ordinary_lan(ipaddress.ip_address(address))


@pytest.mark.parametrize(
    "address",
    ["172.15.0.1", "172.32.0.1", "100.64.0.1", "8.8.8.8"],
)
def test_ordinary_lan_false(address):
    assert not remote_fetch._is_ordinary_lan(ipaddress.ip_address(address))


def test_explicit_user_url_allows_ordinary_lan(monkeypatch):
    _stub_resolve(monkeypatch, {"192.168.1.20": {"192.168.1.20"}})
    assert (
        remote_fetch._validate_remote_host(
            "192.168.1.20", context=FetchContext.EXPLICIT_USER_URL, page_url=None
        )
        == {"192.168.1.20"}
    )


def test_configured_source_allows_ordinary_lan(monkeypatch):
    _stub_resolve(monkeypatch, {"10.0.0.5": {"10.0.0.5"}})
    assert (
        remote_fetch._validate_remote_host(
            "10.0.0.5", context=FetchContext.CONFIGURED_SOURCE, page_url=None
        )
        == {"10.0.0.5"}
    )


def test_api_provider_asset_blocks_ordinary_lan(monkeypatch):
    _stub_resolve(monkeypatch, {"192.168.1.20": {"192.168.1.20"}})
    with pytest.raises(errors.ApiError) as exc:
        remote_fetch._validate_remote_host(
            "192.168.1.20", context=FetchContext.API_PROVIDER_ASSET, page_url=None
        )
    assert exc.value.code == "blocked_url"


def test_loopback_blocked_even_for_explicit_url(monkeypatch):
    _stub_resolve(monkeypatch, {"127.0.0.1": {"127.0.0.1"}})
    with pytest.raises(errors.ApiError) as exc:
        remote_fetch._validate_remote_host(
            "127.0.0.1", context=FetchContext.EXPLICIT_USER_URL, page_url=None
        )
    assert exc.value.code == "blocked_url"


def test_browser_hint_public_page_blocks_lan():
    assert not remote_fetch._context_allows_ordinary_lan(
        FetchContext.BROWSER_AUTO_HINT,
        target_hostname="192.168.1.2",
        page_url="http://93.184.216.34/",
    )


def test_browser_hint_lan_page_same_host_allows():
    assert remote_fetch._context_allows_ordinary_lan(
        FetchContext.BROWSER_AUTO_HINT,
        target_hostname="192.168.1.10",
        page_url="http://192.168.1.10/icon.html",
    )


def test_browser_hint_lan_page_different_host_blocks():
    assert not remote_fetch._context_allows_ordinary_lan(
        FetchContext.BROWSER_AUTO_HINT,
        target_hostname="192.168.1.20",
        page_url="http://192.168.1.10/icon.html",
    )


def test_is_reasonably_related_same_host():
    assert remote_fetch._is_reasonably_related(
        "http://192.168.1.10/", "192.168.1.10"
    )


def test_is_reasonably_related_same_registrable_domain():
    assert remote_fetch._is_reasonably_related(
        "http://www.example.com/", "cdn.example.com"
    )


def test_is_reasonably_related_different_domain():
    assert not remote_fetch._is_reasonably_related(
        "http://example.com/", "other.net"
    )


def test_fetch_success_returns_temporary_remote_asset(
    fake_remote, allow_loopback, tmp_path
):
    body = b"hello world"
    fake_remote.route(
        "/a", status=200, headers={"Content-Type": "image/png"}, body=body
    )
    asset = remote_fetch.fetch_remote_asset(
        f"http://127.0.0.1:{fake_remote.port}/a", temp_root=tmp_path
    )
    assert isinstance(asset, TemporaryRemoteAsset)
    assert Path(asset.temp_path).read_bytes() == body
    assert asset.byte_size == len(body)
    assert asset.final_url == f"http://127.0.0.1:{fake_remote.port}/a"
    assert asset.response_headers["content-type"] == "image/png"
    assert list(tmp_path.glob(".remote-*")) == [asset.temp_path]


def test_fetch_failure_cleans_temp(
    fake_remote, allow_loopback, monkeypatch, tmp_path
):
    fake_remote.route("/hang", status=200, hang=True)
    monkeypatch.setattr(remote_fetch, "DOWNLOAD_TIMEOUT_SECONDS", 0.2)
    with pytest.raises(TimeoutError):
        remote_fetch.fetch_remote_asset(
            f"http://127.0.0.1:{fake_remote.port}/hang", temp_root=tmp_path
        )
    assert list(tmp_path.glob(".remote-*")) == []


def test_redirect_revalidates_each_hop(fake_remote, monkeypatch, tmp_path):
    fake_remote.route(
        "/a",
        status=302,
        headers={"Location": f"http://127.0.0.1:{fake_remote.port}/b"},
    )
    calls = []

    def fake_resolve(hostname, *, context, page_url=None):
        calls.append(hostname)
        if hostname == "127.0.0.1":
            raise errors.ApiError(400, "blocked_url", "不允许访问危险地址")
        return "127.0.0.1"

    monkeypatch.setattr(remote_fetch, "_resolve_validated_ip", fake_resolve)
    with pytest.raises(errors.ApiError) as exc:
        remote_fetch.fetch_remote_asset(
            f"http://public.example.com:{fake_remote.port}/a",
            temp_root=tmp_path,
        )
    assert exc.value.code == "blocked_url"
    assert calls == ["public.example.com", "127.0.0.1"]
    assert list(tmp_path.glob(".remote-*")) == []


def test_fetch_blank_url_rejected():
    with pytest.raises(errors.ApiError) as exc:
        remote_fetch.fetch_remote_asset("")
    assert exc.value.code == "invalid_url"

def test_browser_hint_rejects_non_http_page_url_for_lan_target(monkeypatch):
    _stub_resolve(monkeypatch, {"192.168.1.20": {"192.168.1.20"}})
    with pytest.raises(errors.ApiError) as exc:
        remote_fetch._validate_remote_host(
            "192.168.1.20",
            context=FetchContext.BROWSER_AUTO_HINT,
            page_url="file:///local/page.html",
        )
    assert exc.value.code == "blocked_url"


def test_browser_hint_public_page_cannot_fetch_unrelated_private_lan(monkeypatch):
    _stub_resolve(monkeypatch, {
        "192.168.1.20": {"192.168.1.20"},
        "public.example.com": {"93.184.216.34"},
    })
    with pytest.raises(errors.ApiError) as exc:
        remote_fetch._validate_remote_host(
            "192.168.1.20",
            context=FetchContext.BROWSER_AUTO_HINT,
            page_url="https://public.example.com/",
        )
    assert exc.value.code == "blocked_url"


def test_browser_hint_lan_page_allows_same_host(monkeypatch):
    _stub_resolve(monkeypatch, {"192.168.1.20": {"192.168.1.20"}})
    assert remote_fetch._validate_remote_host(
        "192.168.1.20",
        context=FetchContext.BROWSER_AUTO_HINT,
        page_url="http://192.168.1.20/",
    ) == {"192.168.1.20"}


def test_browser_hint_lan_page_allows_related_lan_subdomain(monkeypatch):
    _stub_resolve(monkeypatch, {
        "intranet.example.com": {"192.168.1.10"},
        "cdn.example.com": {"192.168.1.20"},
    })
    assert remote_fetch._validate_remote_host(
        "cdn.example.com",
        context=FetchContext.BROWSER_AUTO_HINT,
        page_url="http://intranet.example.com/",
    ) == {"192.168.1.20"}


def test_browser_hint_lan_page_blocks_unrelated_lan_host(monkeypatch):
    _stub_resolve(monkeypatch, {
        "intranet.example.com": {"192.168.1.10"},
        "other.internal": {"192.168.1.20"},
    })
    with pytest.raises(errors.ApiError) as exc:
        remote_fetch._validate_remote_host(
            "other.internal",
            context=FetchContext.BROWSER_AUTO_HINT,
            page_url="http://intranet.example.com/",
        )
    assert exc.value.code == "blocked_url"


def test_browser_hint_lan_page_still_blocks_loopback_and_metadata(monkeypatch):
    for address in ("127.0.0.1", "169.254.169.254", "224.0.0.1", "0.0.0.0"):
        _stub_resolve(monkeypatch, {address: {address}})
        with pytest.raises(errors.ApiError) as exc:
            remote_fetch._validate_remote_host(
                address,
                context=FetchContext.BROWSER_AUTO_HINT,
                page_url="http://192.168.1.10/",
            )
        assert exc.value.code == "blocked_url"
