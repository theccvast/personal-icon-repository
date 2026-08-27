"""G-001~G-004：Local Upload / URL Import / 统一冲突 / Force Overwrite。"""

import io

import pytest
from PIL import Image

from icon_library import db, errors, filenames, schema, uploads
from icon_library.icons.storage import formal_path
from icon_library.remote_fetch import TemporaryRemoteAsset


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
def initialized(app_paths):
    schema.initialize(app_paths)
    return app_paths


def _icon_rows(app_paths):
    conn = db.connect(app_paths)
    try:
        return conn.execute(
            "SELECT icon_id, filename, content_hash, source_url, status, file_status"
            " FROM icon ORDER BY icon_id"
        ).fetchall()
    finally:
        conn.close()


def test_process_upload_creates_via_publish(initialized):
    res = uploads.process_upload(initialized, [FakeFile("a.png", _png())])
    assert len(res) == 1
    icon_id = res[0]["icon_id"]
    assert res[0]["overwritten"] is False
    row = _icon_rows(initialized)[0]
    assert row["icon_id"] == icon_id
    assert row["filename"] == "a.png"
    assert row["source_url"] is None
    assert row["status"] == "active"
    assert row["file_status"] == "available"
    source = formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"})
    assert source.is_file()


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
    assert len(_icon_rows(initialized)) == 1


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


def test_import_remote_icon_records_final_url(initialized, monkeypatch, tmp_path):
    src = tmp_path / "remote.png"
    src.write_bytes(_png())
    asset = TemporaryRemoteAsset(src, "https://cdn.example.com/a.png", {}, len(_png()))
    monkeypatch.setattr(
        "icon_library.uploads.remote.fetch_remote_asset", lambda *a, **k: asset
    )
    res = uploads.import_remote_icon(
        initialized, "https://example.com/redirect/a.png"
    )
    row = _icon_rows(initialized)[0]
    assert res["icon_id"] == row["icon_id"]
    assert row["filename"] == "a.png"
    assert row["source_url"] == "https://cdn.example.com/a.png"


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
