"""A-004：验证 Fake Remote HTTP Server 测试工具可构造 9 类远端响应。"""

import http.client
import io
import tempfile
from pathlib import Path

import pytest
from PIL import Image

from icon_library import errors, remote_fetch
from icon_library.remote_fetch import FetchContext


def _png():
    output = io.BytesIO()
    Image.new("RGBA", (2, 3), (32, 96, 160, 255)).save(output, format="PNG")
    return output.getvalue()


def _chunks(total_bytes, chunk_size=64 * 1024):
    remaining = total_bytes
    while remaining > 0:
        size = min(chunk_size, remaining)
        yield b"\x00" * size
        remaining -= size


def _get(server, path, read_body=True):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=2)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        headers = dict(resp.getheaders())
        body = resp.read() if read_body else b""
        return resp.status, headers, body
    finally:
        conn.close()


def _fetch(server, path, max_bytes=None, context=None, page_url=None):
    with tempfile.TemporaryDirectory() as temp_dir:
        asset = remote_fetch.fetch_remote_asset(
            server.url(path),
            temp_root=Path(temp_dir),
            context=context or FetchContext.EXPLICIT_USER_URL,
            page_url=page_url,
            max_bytes=max_bytes if max_bytes is not None else remote_fetch.MAX_FILE_BYTES,
        )
        body = Path(asset.temp_path).read_bytes()
        return body, asset.byte_size


@pytest.fixture
def allow_loopback(monkeypatch):
    monkeypatch.setattr(
        remote_fetch,
        "_validate_remote_host",
        lambda hostname, *, context, page_url=None: {"127.0.0.1"},
    )


def test_scenario_200_normal_image(fake_remote):
    png = _png()
    fake_remote.route(
        "/icon.png", status=200, headers={"Content-Type": "image/png"}, body=png
    )
    status, headers, body = _get(fake_remote, "/icon.png")
    assert status == 200
    assert headers["Content-Type"] == "image/png"
    assert body == png


def test_scenario_302_redirect_then_200(fake_remote):
    fake_remote.route("/a", status=302, headers={"Location": "/b"})
    fake_remote.route(
        "/b", status=200, headers={"Content-Type": "image/png"}, body=b"PNG"
    )
    status, headers, body = _get(fake_remote, "/a")
    assert status == 302
    assert headers["Location"] == "/b"
    assert body == b""


def test_302_followed_by_fetch_stream(fake_remote, allow_loopback):
    fake_remote.route("/a", status=302, headers={"Location": "/b"})
    fake_remote.route(
        "/b", status=200, headers={"Content-Type": "image/png"}, body=b"PNG"
    )
    assert _fetch(fake_remote, "/a")[0] == b"PNG"


def test_scenario_over_five_redirects_rejected(fake_remote, allow_loopback):
    fake_remote.route("/loop", status=302, headers={"Location": "/loop"}, body=b"")
    with pytest.raises(errors.ApiError) as exc:
        _fetch(fake_remote, "/loop")
    assert exc.value.status_code == 400
    assert exc.value.code == "download_failed"


def test_scenario_404(fake_remote, allow_loopback):
    status, _, _ = _get(fake_remote, "/missing")
    assert status == 404
    with pytest.raises(errors.ApiError) as exc:
        _fetch(fake_remote, "/missing")
    assert exc.value.status_code == 400
    assert exc.value.code == "download_failed"


def test_scenario_html_masquerading_as_image(fake_remote):
    html = b"<html><body>login</body></html>"
    fake_remote.route("/fake.png", status=200, headers={"Content-Type": "image/png"}, body=html)
    status, headers, body = _get(fake_remote, "/fake.png")
    assert status == 200
    assert headers["Content-Type"] == "image/png"
    assert body == html


def test_scenario_wrong_mime_correct_png(fake_remote):
    png = _png()
    fake_remote.route("/real.png", status=200, headers={"Content-Type": "text/html"}, body=png)
    status, headers, body = _get(fake_remote, "/real.png")
    assert status == 200
    assert headers["Content-Type"] == "text/html"
    assert body == png


def test_scenario_content_length_over_limit(fake_remote, allow_loopback):
    too_big = remote_fetch.MAX_FILE_BYTES + 1
    fake_remote.route(
        "/big.png",
        status=200,
        headers={"Content-Type": "image/png", "Content-Length": str(too_big)},
    )
    status, headers, _ = _get(fake_remote, "/big.png", read_body=False)
    assert status == 200
    assert headers["Content-Length"] == str(too_big)
    with pytest.raises(errors.ApiError) as exc:
        _fetch(fake_remote, "/big.png")
    assert exc.value.status_code == 413
    assert exc.value.code == "file_too_large"


def test_scenario_streaming_actual_over_limit_tool(fake_remote):
    total = 11 * 1024 * 1024
    fake_remote.route(
        "/stream.png",
        status=200,
        headers={"Content-Type": "image/png"},
        stream=_chunks(total),
    )
    status, headers, body = _get(fake_remote, "/stream.png")
    assert status == 200
    assert "Content-Length" not in headers
    assert len(body) == total


def test_scenario_streaming_over_limit_rejected(fake_remote, allow_loopback):
    fake_remote.route(
        "/stream.png",
        status=200,
        headers={"Content-Type": "image/png"},
        stream=_chunks(4 * 1024),
    )
    with pytest.raises(errors.ApiError) as exc:
        _fetch(fake_remote, "/stream.png", max_bytes=1024)
    assert exc.value.status_code == 413
    assert exc.value.code == "file_too_large"


def test_scenario_timeout(fake_remote, allow_loopback, monkeypatch):
    monkeypatch.setattr(remote_fetch, "DOWNLOAD_TIMEOUT_SECONDS", 0.2)
    fake_remote.route("/hang", status=200, headers={"Content-Type": "image/png"}, hang=True)
    with pytest.raises(TimeoutError):
        _fetch(fake_remote, "/hang")
