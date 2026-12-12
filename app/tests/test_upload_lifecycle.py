"""G-001~G-004：Local Upload / URL Import / 统一冲突 / Force Overwrite。"""

import io

import pytest
from PIL import Image

from icon_library import db, errors, filenames, uploads
from icon_library.ids import UPLOAD_SOURCE_ID, generate_icon_id
from icon_library.publish import publish_create
from icon_library.icons.storage import formal_path
from icon_library.remote_fetch import FetchContext, TemporaryRemoteAsset


class FakeFile:
    def __init__(self, filename, data):
        self.filename = filename
        self.data = data

    def read(self, n=-1):
        chunk = self.data[: n if n >= 0 else len(self.data)]
        self.data = self.data[len(chunk):]
        return chunk


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (10, 10), (255, 0, 0, 128)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def initialized(upload_source_paths):
    return upload_source_paths


def _icon_rows(app_paths):
    conn = db.connect(app_paths)
    try:
        return conn.execute(
            "SELECT icon_id, source_id, filename, content_hash, source_url, status, file_status"
            " FROM icon ORDER BY icon_id"
        ).fetchall()
    finally:
        conn.close()


def _insert_remote_source(app_paths, source_id, source_type, provider_type):
    """为覆盖测试创建一个有效的非 Upload Source Identity。"""
    conn = db.connect(app_paths)
    try:
        conn.execute(
            "INSERT INTO source"
            " (source_id, name, source_type, provider_type, enabled, builtin, config,"
            " identity_key, identity_locator)"
            " VALUES (?, ?, ?, ?, 1, 0, '{}', ?, '{}')",
            (
                source_id,
                f"Test {source_type} Source",
                source_type,
                provider_type,
                f"test:{source_id}",
            ),
        )
        conn.commit()
    finally:
        conn.close()


def test_process_upload_creates_via_publish(initialized):
    res = uploads.process_upload(initialized, [FakeFile("a.png", _png())])
    assert len(res) == 1
    icon_id = res[0]["icon_id"]
    assert res[0]["overwritten"] is False
    row = _icon_rows(initialized)[0]
    assert row["icon_id"] == icon_id
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["filename"] == "a.png"
    assert row["source_url"] is None
    assert row["status"] == "active"
    assert row["file_status"] == "available"
    source = formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"})
    assert source.is_file()
    assert source.is_relative_to(initialized.objects_dir)
    assert not (initialized.icons_dir / "upload" / "a.png").exists()


def test_process_upload_batch_creates_all_as_upload(initialized):
    results = uploads.process_upload(
        initialized,
        [FakeFile("a.png", _png()), FakeFile("b.png", _png())],
    )
    rows = _icon_rows(initialized)
    assert len(results) == 2
    assert len(rows) == 2
    assert {row["filename"] for row in rows} == {"a.png", "b.png"}
    assert all(row["source_id"] == UPLOAD_SOURCE_ID for row in rows)
    assert all(row["source_url"] is None for row in rows)
    for name in ("a.png", "b.png"):
        path = formal_path(initialized, {
            "icon_id": next(row["icon_id"] for row in rows if row["filename"] == name),
            "filename": name,
        })
        assert path.is_file()
        assert path.is_relative_to(initialized.objects_dir)
        assert not (initialized.icons_dir / "upload" / name).exists()


@pytest.mark.parametrize(
    ("source_id", "source_type", "provider_type"),
    [
        ("S_11111111", "git", "github"),
        ("S_22222222", "api", "iconify"),
        ("S_33333333", "resolver", "url_icon_resolver"),
    ],
)
def test_process_upload_overwrite_reassigns_source_to_upload(
    initialized, tmp_path, source_id, source_type, provider_type
):
    _insert_remote_source(initialized, source_id, source_type, provider_type)
    icon_id = generate_icon_id()
    original = tmp_path / "original.png"
    original.write_bytes(_png())
    publish_create(
        initialized,
        icon_id=icon_id,
        source_id=source_id,
        filename="a.png",
        content_hash="a" * 64,
        source_url="https://source.example/a.png",
        staged_source=original,
    )

    new_content = _png()
    result = uploads.process_upload(
        initialized,
        [FakeFile("a.png", new_content)],
        force_overwrite=True,
    )

    row = _icon_rows(initialized)[0]
    live = formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"})
    assert result == [{
        "icon_id": icon_id,
        "display_name": "a.png",
        "overwritten": True,
    }]
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["source_url"] is None
    assert row["content_hash"] != "a" * 64
    assert live.read_bytes() == new_content


def test_api_upload_ignores_client_supplied_source_id(client, app_paths):
    with db.connect(app_paths) as conn:
        api_source_id = conn.execute(
            "SELECT source_id FROM source WHERE source_type = 'api' LIMIT 1"
        ).fetchone()["source_id"]

    response = client.post(
        "/api/upload",
        data={
            "files": (io.BytesIO(_png()), "forged.png"),
            "source_id": api_source_id,
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    with db.connect(app_paths) as conn:
        row = conn.execute(
            "SELECT source_id, source_url FROM icon WHERE filename = 'forged.png'"
        ).fetchone()
    assert row is not None
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["source_url"] is None


def test_process_upload_conflict_without_force_rejects(initialized):
    uploads.process_upload(initialized, [FakeFile("a.png", _png())])
    with pytest.raises(errors.ApiError) as exc:
        uploads.process_upload(initialized, [FakeFile("a.png", _png())])
    assert exc.value.status_code == 409
    assert exc.value.code == "conflict_name_exists"


def test_process_upload_conflict_force_overwrites(initialized):
    first = uploads.process_upload(initialized, [FakeFile("a.png", _png())])[0]
    second = uploads.process_upload(
        initialized, [FakeFile("a.png", _png())], force_overwrite=True
    )[0]
    assert second["overwritten"] is True
    assert second["icon_id"] == first["icon_id"]
    rows = _icon_rows(initialized)
    assert len(rows) == 1
    assert rows[0]["source_id"] == UPLOAD_SOURCE_ID
    assert rows[0]["source_url"] is None


def test_process_upload_batch_conflict_rejects_all(initialized):
    uploads.process_upload(initialized, [FakeFile("a.png", _png())])
    with pytest.raises(errors.ApiError) as exc:
        uploads.process_upload(
            initialized,
            [FakeFile("b.png", _png()), FakeFile("a.png", _png())],
        )
    assert exc.value.status_code == 409
    assert exc.value.code == "conflict_name_exists"


def test_process_upload_batch_duplicate_name_rejects(initialized):
    with pytest.raises(errors.ApiError) as exc:
        uploads.process_upload(
            initialized,
            [FakeFile("a.png", _png()), FakeFile("a.png", _png())],
        )
    assert exc.value.code == "duplicate_name_in_batch"


def test_process_upload_invalid_format_rejects(initialized):
    with pytest.raises(errors.ApiError) as exc:
        uploads.process_upload(initialized, [FakeFile("a.exe", b"MZ")])
    assert exc.value.status_code == 400
    assert exc.value.code in ("invalid_format", "upload_validation_failed")


def test_import_remote_icon_records_final_url(initialized, fake_remote, monkeypatch):
    body = _png()
    fake_remote.route(
        "/redirect/a.png",
        status=302,
        headers={"Location": "/cdn/a.png"},
    )
    fake_remote.route(
        "/cdn/a.png",
        status=200,
        headers={"Content-Type": "image/png"},
        body=body,
    )
    contexts = []

    def allow_fake_remote(hostname, *, context, page_url=None):
        contexts.append(context)
        return {"127.0.0.1"}

    # Only the local test server is exempted from the real SSRF guard.
    monkeypatch.setattr(
        "icon_library.remote_fetch._validate_remote_host", allow_fake_remote
    )
    res = uploads.import_remote_icon(
        initialized, fake_remote.url("/redirect/a.png")
    )
    row = _icon_rows(initialized)[0]
    assert res["icon_id"] == row["icon_id"]
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["filename"] == "a.png"
    assert row["source_url"] == fake_remote.url("/cdn/a.png")
    assert contexts == [
        FetchContext.EXPLICIT_USER_URL,
        FetchContext.EXPLICIT_USER_URL,
    ]


def test_import_remote_icon_force_overwrite_reassigns_source_to_upload(
    initialized, monkeypatch, tmp_path
):
    source_id = "S_44444444"
    _insert_remote_source(initialized, source_id, "api", "iconify")
    icon_id = generate_icon_id()
    original = tmp_path / "original.png"
    original.write_bytes(_png())
    publish_create(
        initialized,
        icon_id=icon_id,
        source_id=source_id,
        filename="a.png",
        content_hash="a" * 64,
        source_url="https://source.example/original.png",
        staged_source=original,
    )

    downloaded = tmp_path / "downloaded.png"
    new_content = _png()
    downloaded.write_bytes(new_content)
    asset = TemporaryRemoteAsset(
        downloaded,
        "https://cdn.example.com/replacement.png",
        {},
        len(new_content),
    )
    calls = []

    def fake_fetch(url, *, context):
        calls.append((url, context))
        return asset

    monkeypatch.setattr(
        "icon_library.uploads.remote.fetch_remote_asset", fake_fetch
    )
    result = uploads.import_remote_icon(
        initialized,
        "https://input.example/replacement.png",
        filename="a.png",
        force_overwrite=True,
    )

    row = _icon_rows(initialized)[0]
    live = formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"})
    assert result == {
        "icon_id": icon_id,
        "display_name": "a.png",
        "overwritten": True,
    }
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["source_url"] == "https://cdn.example.com/replacement.png"
    assert row["content_hash"] != "a" * 64
    assert live.read_bytes() == new_content
    assert calls == [
        ("https://input.example/replacement.png", FetchContext.EXPLICIT_USER_URL)
    ]
    assert not downloaded.exists()


def test_api_import_remote_icon_ignores_client_supplied_source_id(
    client, app_paths, monkeypatch, tmp_path
):
    with db.connect(app_paths) as conn:
        api_source_id = conn.execute(
            "SELECT source_id FROM source WHERE source_type = 'api' LIMIT 1"
        ).fetchone()["source_id"]

    downloaded = tmp_path / "api-download.png"
    downloaded.write_bytes(_png())
    asset = TemporaryRemoteAsset(
        downloaded,
        "https://cdn.example.com/api-icon.png",
        {},
        len(_png()),
    )
    calls = []

    def fake_fetch(url, *, context):
        calls.append((url, context))
        return asset

    monkeypatch.setattr(
        "icon_library.uploads.remote.fetch_remote_asset", fake_fetch
    )
    response = client.post(
        "/api/upload/from-url",
        json={
            "url": "https://input.example/api-icon.png",
            "source_id": api_source_id,
        },
    )

    assert response.status_code == 200
    result = response.get_json()
    row = _icon_rows(app_paths)[0]
    assert result["icon_id"] == row["icon_id"]
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["source_url"] == "https://cdn.example.com/api-icon.png"
    assert calls == [
        ("https://input.example/api-icon.png", FetchContext.EXPLICIT_USER_URL)
    ]
    assert not downloaded.exists()


def test_import_remote_icon_invalid_content_cleans_temporary_file(
    initialized, monkeypatch, tmp_path
):
    downloaded = tmp_path / "invalid-download.png"
    downloaded.write_bytes(b"not an image")
    asset = TemporaryRemoteAsset(
        downloaded,
        "https://cdn.example.com/invalid.png",
        {},
        downloaded.stat().st_size,
    )
    monkeypatch.setattr(
        "icon_library.uploads.remote.fetch_remote_asset",
        lambda *a, **k: asset,
    )

    with pytest.raises(errors.ApiError) as exc:
        uploads.import_remote_icon(
            initialized, "https://input.example/invalid.png"
        )

    assert exc.value.status_code == 400
    assert exc.value.code == "invalid_content"
    assert _icon_rows(initialized) == []
    assert not downloaded.exists()


def test_import_remote_icon_conflict_without_force_rejects(initialized, monkeypatch, tmp_path):
    src = tmp_path / "remote.png"
    src.write_bytes(_png())
    asset = TemporaryRemoteAsset(src, "https://cdn.example.com/a.png", {}, len(_png()))
    monkeypatch.setattr(
        "icon_library.uploads.remote.fetch_remote_asset", lambda *a, **k: asset
    )
    uploads.import_remote_icon(initialized, "https://example.com/a.png")
    monkeypatch.setattr(
        "icon_library.uploads.remote.fetch_remote_asset",
        lambda *a, **k: TemporaryRemoteAsset(
            src, "https://cdn.example.com/a.png", {}, len(_png())
        ),
    )
    with pytest.raises(errors.ApiError) as exc:
        uploads.import_remote_icon(initialized, "https://example.com/a.png")
    assert exc.value.status_code == 409


def test_find_icon_id_by_filename(initialized):
    res = uploads.process_upload(initialized, [FakeFile("a.png", _png())])
    icon_id = res[0]["icon_id"]
    assert filenames.find_icon_id_by_filename(initialized, "a.png") == icon_id
    assert filenames.find_icon_id_by_filename(initialized, "nope.png") is None
    assert (
        filenames.find_icon_id_by_filename(
            initialized, "a.png", exclude_icon_id=icon_id
        )
        is None
    )
