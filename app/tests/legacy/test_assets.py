"""外链访问集成测试（PRD 8.4、批次 9）。"""

import hashlib

import pytest

from icon_library import db, thumbnails
from icon_library.bootstrap import create_app
from icon_library.config import build_paths
from icon_library.transactions import transaction

from .support import insert_git_library, make_paths, svg_bytes

LIB = "L_aaaaaaaa"
GIT_SVG = svg_bytes(width=16, height=16, color="#123456")
UPLOAD_PNG = (
    b"\x89PNG\r\n\x1a\n" + b"0" * 32
)
GIT_HASH = hashlib.sha256(GIT_SVG).hexdigest()
UPLOAD_HASH = hashlib.sha256(UPLOAD_PNG).hexdigest()


@pytest.fixture
def paths(tmp_path):
    return make_paths(tmp_path)


@pytest.fixture
def client(paths):
    return create_app(paths=paths).test_client()


def add_git_icon(paths, *, icon_id="I_00000001", source_path="brands/a.svg",
                 content=GIT_SVG, content_hash=GIT_HASH):
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
            " content_hash, source_status, user_status)"
            " VALUES (?, ?, ?, ?, ?, 'alive', 'alive')",
            (icon_id, LIB, source_path.rsplit("/", 1)[-1],
             source_path.rsplit("/", 1)[-1], content_hash),
        )
        conn.execute(
            "INSERT INTO icon_location (library_id, local_path, icon_id,"
            " source_path, source_blob_id) VALUES (?, ?, ?, ?, ?)",
            (LIB, source_path, icon_id, source_path, "b" * 40),
        )
    file_path = paths.libraries_dir / "lib" / source_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(content)
    return file_path


def add_upload_icon(paths, *, icon_id="I_00000002", filename="up.png",
                    content=UPLOAD_PNG, content_hash=UPLOAD_HASH):
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
            " content_hash, source_status, user_status)"
            " VALUES (?, 'upload', ?, ?, ?, 'alive', 'alive')",
            (icon_id, filename, filename, content_hash),
        )
        conn.execute(
            "INSERT INTO icon_location (library_id, local_path, icon_id,"
            " source_path, source_blob_id) VALUES ('upload', ?, ?, NULL, NULL)",
            (filename, icon_id),
        )
    file_path = paths.upload_dir / filename
    file_path.write_bytes(content)
    return file_path


def assert_default_svg(response):
    assert response.status_code == 200
    assert response.content_type == "image/svg+xml"
    assert response.headers["Cache-Control"] == "no-cache"
    assert response.data == thumbnails.PLACEHOLDER_SVG


# ---- ID 链接（PRD 8.4.1） ----


def test_id_link_serves_file(client, paths):
    insert_git_library(paths)
    add_git_icon(paths)
    resp = client.get("/I_00000001")
    assert resp.status_code == 200
    assert resp.data == GIT_SVG
    assert resp.headers["Cache-Control"] == "public, max-age=300"
    assert resp.headers["ETag"] == '"' + GIT_HASH + '"'


def test_id_link_case_insensitive(client, paths):
    insert_git_library(paths)
    add_git_icon(paths)
    resp = client.get("/i_00000001")
    assert resp.status_code == 200
    assert resp.data == GIT_SVG


def test_id_link_with_extension(client, paths):
    insert_git_library(paths)
    add_git_icon(paths)
    resp = client.get("/I_00000001.svg")
    assert resp.status_code == 200
    assert resp.data == GIT_SVG
    resp = client.get("/I_00000001.png")
    assert_default_svg(resp)


def test_id_link_missing_icon(client, paths):
    insert_git_library(paths)
    add_git_icon(paths)
    assert_default_svg(client.get("/I_ffffffff"))
    resp = client.get("/not-an-icon")
    assert resp.status_code == 404


# ---- 路径链接（PRD 8.4.2） ----


def test_upload_path_link(client, paths):
    add_upload_icon(paths)
    resp = client.get("/u/up.png")
    assert resp.status_code == 200
    assert resp.data == UPLOAD_PNG
    assert_default_svg(client.get("/u/missing.png"))


def test_library_path_link(client, paths):
    insert_git_library(paths)
    add_git_icon(paths)
    resp = client.get("/l/L_aaaaaaaa/brands/a.svg")
    assert resp.status_code == 200
    assert resp.data == GIT_SVG
    assert_default_svg(client.get("/l/L_aaaaaaaa/unknown.svg"))
    assert_default_svg(client.get("/l/L_bbbbbbbb/brands/a.svg"))
    assert_default_svg(
        client.get("/l/L_aaaaaaaa/ICON_REPOSITORY_LIBRARY_IDENTITY.json")
    )


def test_path_link_case_insensitive_library_id(client, paths):
    insert_git_library(paths)
    add_git_icon(paths)
    resp = client.get("/l/l_aaaaaaaa/brands/a.svg")
    assert resp.status_code == 200
    assert resp.data == GIT_SVG


# ---- 失败与缓存（PRD 8.4.3、8.4.5） ----


def test_missing_file_returns_default_svg(client, paths):
    insert_git_library(paths)
    file_path = add_git_icon(paths)
    file_path.unlink()
    assert_default_svg(client.get("/I_00000001"))


def test_etag_conditional_requests(client, paths):
    insert_git_library(paths)
    add_git_icon(paths)
    resp = client.get("/I_00000001")
    etag = resp.headers["ETag"]
    assert etag is not None
    resp = client.get("/I_00000001", headers={"If-None-Match": etag})
    assert resp.status_code == 304
    assert resp.data == b""
    resp = client.get("/I_00000001", headers={"If-None-Match": '"deadbeef"'})
    assert resp.status_code == 200
    assert resp.data == GIT_SVG


def test_upload_id_link_serves_file(client, paths):
    add_upload_icon(paths)
    resp = client.get("/I_00000002")
    assert resp.status_code == 200
    assert resp.data == UPLOAD_PNG


def test_core_failure_returns_503(monkeypatch, client, paths):
    insert_git_library(paths)
    add_git_icon(paths)

    def broken_connect(_paths):
        raise db.DatabaseUnavailableError("core down")

    monkeypatch.setattr("icon_library.db.connect", broken_connect)
    resp = client.get("/I_00000001")
    assert resp.status_code == 503
    assert resp.headers["Cache-Control"] == "no-store"
