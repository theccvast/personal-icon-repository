"""G-005~G-008：Trash / Restore / Permanent Delete / Trash Cleaner。"""

import io
import queue
import time

import pytest
from PIL import Image

from icon_library import db, errors, publish, schema, trash, uploads
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.icons.storage import formal_path
from icon_library.publish import publish_create
from icon_library.settings import read_settings
from icon_library.thumbnails import thumbnail_path


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (10, 10), (0, 0, 255, 255)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def initialized(upload_source_paths):
    return upload_source_paths


def _create_icon(app_paths, tmp_path, filename="a.png"):
    src = tmp_path / "staged.png"
    src.write_bytes(_png())
    icon_id = "I_" + "b" * 8
    publish_create(
        app_paths,
        icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename=filename,
        content_hash="b" * 64,
        staged_source=src,
    )
    return icon_id


def _icon(app_paths, icon_id):
    conn = db.connect(app_paths)
    try:
        return conn.execute(
            "SELECT * FROM icon WHERE icon_id = ?", (icon_id,)
        ).fetchone()
    finally:
        conn.close()


def test_trash_sets_trashed_and_keeps_file(initialized, tmp_path):
    icon_id = _create_icon(initialized, tmp_path)
    source = formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"})
    assert source.is_file()
    trash.trash_icon(initialized, icon_id)
    row = _icon(initialized, icon_id)
    assert row["status"] == "trashed"
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["trashed_at"] is not None
    assert row["trashed_at"] > 1_000_000_000_000  # UTC Unix ms
    assert source.is_file()


def test_restore_reactivates_and_keeps_file(initialized, tmp_path):
    icon_id = _create_icon(initialized, tmp_path)
    trash.trash_icon(initialized, icon_id)
    source = formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"})
    assert source.is_file()
    status = trash.restore_icon(initialized, icon_id)
    assert status == "available"
    row = _icon(initialized, icon_id)
    assert row["status"] == "active"
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["trashed_at"] is None
    assert source.is_file()


def test_restore_missing_file_marks_missing(initialized, tmp_path):
    icon_id = _create_icon(initialized, tmp_path)
    trash.trash_icon(initialized, icon_id)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    status = trash.restore_icon(initialized, icon_id)
    assert status == "missing"
    row = _icon(initialized, icon_id)
    assert row["status"] == "active"
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["file_status"] == "missing"


def test_permanent_delete_removes_everything(initialized, tmp_path):
    icon_id = _create_icon(initialized, tmp_path)
    thumb = thumbnail_path(initialized, icon_id)
    thumb.parent.mkdir(parents=True, exist_ok=True)
    thumb.write_bytes(b"t")
    publish.publish_permanent_delete(initialized, icon_id=icon_id)
    assert _icon(initialized, icon_id) is None
    conn = db.connect(initialized)
    try:
        source_row = conn.execute(
            "SELECT source_id FROM source WHERE source_id = ?",
            (UPLOAD_SOURCE_ID,),
        ).fetchone()
    finally:
        conn.close()
    assert source_row is not None
    assert not formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).exists()
    assert not thumb.exists()


def test_api_delete_trashes(initialized, tmp_path, client):
    icon_id = _create_icon(initialized, tmp_path)
    resp = client.delete(f"/api/icons/{icon_id}")
    assert resp.status_code == 204
    assert _icon(initialized, icon_id)["status"] == "trashed"


def test_api_restore(initialized, tmp_path, client):
    icon_id = _create_icon(initialized, tmp_path)
    client.delete(f"/api/icons/{icon_id}")
    resp = client.post(f"/api/icons/{icon_id}/restore")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "active"


def test_api_restore_active_conflict(initialized, tmp_path, client):
    icon_id = _create_icon(initialized, tmp_path)
    resp = client.post(f"/api/icons/{icon_id}/restore")
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "icon_not_trashed"


def test_api_permanent_delete(initialized, tmp_path, client):
    icon_id = _create_icon(initialized, tmp_path)
    resp = client.post(f"/api/icons/{icon_id}/permanent-delete")
    assert resp.status_code == 204
    assert _icon(initialized, icon_id) is None


def test_api_delete_not_found(initialized, client):
    resp = client.delete("/api/icons/I_cccccccc")
    assert resp.status_code == 404



def test_clear_trash_deletes_only_trashed(initialized, tmp_path, client):
    icon_a = _create_icon(initialized, tmp_path, filename="a.png")
    src_b = tmp_path / "staged-b.png"
    src_b.write_bytes(_png())
    icon_b = "I_" + "c" * 8
    publish_create(
        initialized, icon_id=icon_b,
        source_id=UPLOAD_SOURCE_ID,
        filename="b.png",
        content_hash="c" * 64, staged_source=src_b,
    )
    src_keep = tmp_path / "staged-keep.png"
    src_keep.write_bytes(_png())
    active = "I_" + "e" * 8
    publish_create(
        initialized, icon_id=active,
        source_id=UPLOAD_SOURCE_ID,
        filename="keep.png",
        content_hash="e" * 64, staged_source=src_keep,
    )

    client.delete(f"/api/icons/{icon_a}")
    client.delete(f"/api/icons/{icon_b}")
    resp = client.post("/api/icons/trash/clear")
    assert resp.status_code == 200
    result = resp.get_json()
    assert result["deleted"] == 2
    assert result["failed"] == 0
    assert _icon(initialized, icon_a) is None
    assert _icon(initialized, icon_b) is None
    assert not formal_path(initialized, {"icon_id": icon_a, "filename": "a.png"}).exists()
    assert _icon(initialized, active) is not None


def test_clear_trash_empty_returns_zero(initialized, client):
    resp = client.post("/api/icons/trash/clear")
    assert resp.status_code == 200
    assert resp.get_json() == {"deleted": 0, "failed": 0}

def _make_cleaner(app_paths):
    cleaner = trash.TrashCleaner.__new__(trash.TrashCleaner)
    cleaner.paths = app_paths
    cleaner._queued = queue.Queue()
    cleaner._in_flight = set()
    return cleaner


def test_trash_cleaner_scan_no_expired(initialized, tmp_path):
    icon_id = _create_icon(initialized, tmp_path)
    trash.trash_icon(initialized, icon_id)
    cleaner = _make_cleaner(initialized)
    assert cleaner._expired_trashed_ids() == []


def test_trash_cleaner_scan_expired(initialized, tmp_path):
    icon_id = _create_icon(initialized, tmp_path)
    conn = db.connect(initialized)
    try:
        expired = int(time.time() * 1000) - (30 * 24 * 60 * 60 * 1000) - 100
        conn.execute(
            "UPDATE icon SET status='trashed', trashed_at=? WHERE icon_id=?",
            (expired, icon_id),
        )
        conn.commit()
    finally:
        conn.close()
    cleaner = _make_cleaner(initialized)
    assert icon_id in cleaner._expired_trashed_ids()
    assert cleaner._is_expired(icon_id)


def test_trash_cleaner_drain_deletes(initialized, tmp_path, monkeypatch):
    icon_id = _create_icon(initialized, tmp_path)
    conn = db.connect(initialized)
    try:
        expired = int(time.time() * 1000) - (30 * 24 * 60 * 60 * 1000) - 100
        conn.execute(
            "UPDATE icon SET status='trashed', trashed_at=? WHERE icon_id=?",
            (expired, icon_id),
        )
        conn.commit()
    finally:
        conn.close()
    monkeypatch.setattr(
        trash.TrashCleaner, "_permanent_delete",
        lambda self, iid: publish.publish_permanent_delete(self.paths, icon_id=iid),
    )
    cleaner = _make_cleaner(initialized)
    cleaner._queued.put(icon_id)
    cleaner._in_flight.add(icon_id)
    cleaner._drain_and_delete()
    assert _icon(initialized, icon_id) is None


def test_api_icons_list_includes_trashed_at_and_retention_expired(initialized, tmp_path, client):
    icon_id = _create_icon(initialized, tmp_path)
    active_id = "I_" + "c" * 8
    src_active = tmp_path / "staged-active.png"
    src_active.write_bytes(_png())
    publish_create(
        initialized, icon_id=active_id,
        source_id=UPLOAD_SOURCE_ID,
        filename="active.png",
        content_hash="c" * 64, staged_source=src_active,
    )
    client.delete("/api/icons/{0}".format(icon_id))
    active = client.get("/api/icons?status=active").get_json()
    trashed = client.get("/api/icons?status=trashed").get_json()
    assert len(trashed["items"]) == 1
    item = trashed["items"][0]
    assert item["status"] == "trashed"
    assert item["trashed_at"] is not None
    assert item["retention_expired"] is False
    active_item = active["items"][0]
    assert active_item["trashed_at"] is None
    assert active_item["retention_expired"] is False
    retention = read_settings(initialized)["trash_retention_days"]
    expired = int(time.time() * 1000) - retention * 24 * 60 * 60 * 1000 - 100
    conn = db.connect(initialized)
    try:
        conn.execute("UPDATE icon SET trashed_at=? WHERE icon_id=?", (expired, icon_id))
        conn.commit()
    finally:
        conn.close()
    trashed = client.get("/api/icons?status=trashed").get_json()
    assert trashed["items"][0]["retention_expired"] is True
