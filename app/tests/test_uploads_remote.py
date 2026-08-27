"""A-003 Characterization Test：uploads/remote.py URL/重定向/大小基础行为。"""

import pytest

from icon_library import errors
from icon_library.uploads import remote


@pytest.fixture
def public_host(monkeypatch):
    monkeypatch.setattr(remote, "_validate_remote_host", lambda host: {"93.184.216.34"})


def test_parse_remote_url_valid(public_host):
    parsed = remote._parse_remote_url("https://example.com/icon.png")
    assert parsed.scheme == "https"
    assert parsed.hostname == "example.com"


def test_parse_remote_url_rejects_scheme():
    with pytest.raises(errors.ApiError) as exc:
        remote._parse_remote_url("ftp://example.com/icon.png")
    assert exc.value.status_code == 400
    assert exc.value.code == "invalid_url"


def test_parse_remote_url_rejects_blank_netloc():
    with pytest.raises(errors.ApiError) as exc:
        remote._parse_remote_url("https://")
    assert exc.value.code == "invalid_url"


def test_host_header(public_host):
    assert remote._host_header(remote._parse_remote_url("https://example.com/a")) == "example.com"
    assert remote._host_header(remote._parse_remote_url("https://example.com:8080/a")) == "example.com:8080"
    assert remote._host_header(remote._parse_remote_url("https://example.com:443/a")) == "example.com"
    assert remote._host_header(remote._parse_remote_url("http://example.com:80/a")) == "example.com"


def test_redirect_timeout_and_max_size_constants():
    assert remote.MAX_REDIRECTS == 5
    assert remote.DOWNLOAD_TIMEOUT_SECONDS == 15
    assert remote.MAX_FILE_BYTES == 10 * 1024 * 1024


def test_suggested_icon_filename_from_path(public_host):
    name = remote.suggested_icon_filename("https://example.com/icons/favicon.png", "filename")
    assert name == "favicon.png"


def test_suggested_icon_filename_site_ip(public_host):
    name = remote.suggested_icon_filename("https://1.2.3.4/icon.svg", "site")
    assert name == "1-2-3-4.svg"
