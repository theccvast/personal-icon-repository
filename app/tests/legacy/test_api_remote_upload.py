"""链接上传与名称建议测试（PRD 8.2.1.1、批次 15）。"""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from icon_library import errors
from icon_library.bootstrap import create_app
from icon_library.config import build_paths
from icon_library.uploads import remote

from .support import png_bytes, write_upload_file


def make_client(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    return create_app(paths=paths).test_client(), paths


class _IconServer(BaseHTTPRequestHandler):
    routes = {}

    def do_GET(self):
        entry = self.routes.get(self.path)
        if entry is None:
            self.send_response(404)
            self.end_headers()
            return
        body, status, content_type, headers = entry
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture()
def icon_server():
    _IconServer.routes = {}
    server = ThreadingHTTPServer(("127.0.0.1", 0), _IconServer)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        thread.join()
        _IconServer.routes = {}


def _allow_localhost(monkeypatch):
    monkeypatch.setattr(remote, "_validate_remote_host", lambda hostname: {"127.0.0.1"})


def _url(server, path):
    return f"http://127.0.0.1:{server.server_port}{path}"


# ---- 名称建议 ----

def test_suggest_name_filename(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload/suggest-name",
        json={"url": "https://example.com/icons/logo.svg", "source": "filename"},
    )
    assert resp.status_code == 200
    assert resp.get_json() == {"filename": "logo.svg"}


def test_suggest_name_site(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload/suggest-name",
        json={"url": "https://cdn.example.com/icons/logo.svg", "source": "site"},
    )
    assert resp.status_code == 200
    assert resp.get_json() == {"filename": "example.svg"}


def test_suggest_name_site_public_suffix(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload/suggest-name",
        json={"url": "https://img.example.co.uk/icons/logo.svg", "source": "site"},
    )
    assert resp.status_code == 200
    assert resp.get_json() == {"filename": "example.svg"}


def test_suggest_name_site_ip(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload/suggest-name",
        json={"url": "http://8.8.8.8/logo.png", "source": "site"},
    )
    assert resp.status_code == 200
    assert resp.get_json() == {"filename": "8-8-8-8.png"}


def test_suggest_name_invalid_url(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload/suggest-name",
        json={"url": "ftp://example.com/logo.svg", "source": "filename"},
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_url"


def test_suggest_name_without_extension_rejected(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload/suggest-name",
        json={"url": "https://example.com/download?id=42", "source": "filename"},
    )
    assert resp.status_code == 400
    assert "手动填写" in resp.get_json()["error"]["message"]


# ---- SSRF 防护 ----

@pytest.mark.parametrize("host", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.1.1", "0.0.0.0"])
def test_validate_remote_host_blocks_private(host):
    with pytest.raises(errors.ApiError) as exc:
        remote._validate_remote_host(host)
    assert exc.value.code == "blocked_url"


def test_import_remote_invalid_scheme(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload/from-url",
        json={"url": "ftp://example.com/logo.svg", "filename": "logo.svg"},
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_url"


# ---- 链接上传成功与拒绝路径 ----

def test_import_remote_icon_success(tmp_path, icon_server, monkeypatch):
    _allow_localhost(monkeypatch)
    _IconServer.routes["/logo.png"] = (png_bytes(), 200, "image/png", {})
    client, paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload/from-url",
        json={"url": _url(icon_server, "/logo.png"), "filename": "logo.png"},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["display_name"] == "logo.png"
    assert body["overwritten"] is False
    assert (paths.upload_dir / "logo.png").is_file()


def test_import_remote_icon_content_mismatch_no_longer_rejected(
    tmp_path, icon_server, monkeypatch
):
    _allow_localhost(monkeypatch)
    _IconServer.routes["/fake.png"] = (b"plain text", 200, "image/png", {})
    client, paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload/from-url",
        json={"url": _url(icon_server, "/fake.png"), "filename": "fake.png"},
    )
    assert resp.status_code == 200
    assert resp.get_json()["display_name"] == "fake.png"
    assert (paths.upload_dir / "fake.png").is_file()


def test_import_remote_icon_too_large(tmp_path, icon_server, monkeypatch):
    _allow_localhost(monkeypatch)
    _IconServer.routes["/big.png"] = (
        b"",
        200,
        "image/png",
        {"Content-Length": str(remote.MAX_FILE_BYTES + 1)},
    )
    client, _paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload/from-url",
        json={"url": _url(icon_server, "/big.png"), "filename": "big.png"},
    )
    assert resp.status_code == 413
    assert resp.get_json()["error"]["code"] == "file_too_large"


def test_import_remote_icon_invalid_format(tmp_path, icon_server, monkeypatch):
    _allow_localhost(monkeypatch)
    client, _paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload/from-url",
        json={"url": _url(icon_server, "/logo.exe"), "filename": "logo.exe"},
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_format"


def test_import_remote_icon_conflict_prechecked_before_download(
    tmp_path, icon_server, monkeypatch
):
    _allow_localhost(monkeypatch)
    _IconServer.routes["/logo.png"] = (png_bytes(), 200, "image/png", {})
    client, _paths = make_client(tmp_path)

    resp = client.post(
        "/api/upload/from-url",
        json={"url": _url(icon_server, "/logo.png"), "filename": "logo.png"},
    )
    assert resp.status_code == 200

    # 移除下载路由：若预检不生效，会先下载并得到 404/download_failed；预检应直接 409
    _IconServer.routes.pop("/logo.png", None)
    resp = client.post(
        "/api/upload/from-url",
        json={"url": _url(icon_server, "/logo.png"), "filename": "logo.png"},
    )
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "conflict_name_exists"
    assert resp.get_json()["error"]["details"] == {"names": ["logo.png"]}


def test_import_remote_icon_overwrite_flow(tmp_path, icon_server, monkeypatch):
    _allow_localhost(monkeypatch)
    _IconServer.routes["/logo.png"] = (png_bytes(), 200, "image/png", {})
    client, _paths = make_client(tmp_path)

    resp = client.post(
        "/api/upload/from-url",
        json={"url": _url(icon_server, "/logo.png"), "filename": "logo.png"},
    )
    assert resp.status_code == 200
    resp = client.post(
        "/api/upload/from-url",
        json={"url": _url(icon_server, "/logo.png"), "filename": "logo.png"},
    )
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "conflict_name_exists"

    resp = client.post(
        "/api/upload/from-url",
        json={"url": _url(icon_server, "/logo.png"), "filename": "logo.png", "overwrite": True},
    )
    assert resp.status_code == 200
    assert resp.get_json()["overwritten"] is True


def test_import_remote_icon_default_filename(tmp_path, icon_server, monkeypatch):
    _allow_localhost(monkeypatch)
    _IconServer.routes["/dir/logo.svg"] = (
        b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="8" height="8"/></svg>',
        200,
        "image/svg+xml",
        {},
    )
    client, paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload/from-url",
        json={"url": _url(icon_server, "/dir/logo.svg")},
    )
    assert resp.status_code == 200
    assert resp.get_json()["display_name"] == "logo.svg"
    assert (paths.upload_dir / "logo.svg").is_file()
