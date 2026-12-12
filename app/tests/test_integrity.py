"""H-001~H-004、H-012：Integrity / unknown_file Scanner 与 pending API。"""

import io

import pytest
from PIL import Image

from icon_library import db, integrity, notifications, pending, schema, uploads
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.icons.storage import formal_path
from icon_library.publish import publish_create


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def initialized(upload_source_paths):
    return upload_source_paths


def _create(initialized, tmp_path, filename="a.png"):
    src = tmp_path / "staged.png"
    src.write_bytes(_png())
    icon_id = "I_" + "a" * 8
    publish_create(
        initialized,
        icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename=filename,
        content_hash="a" * 64,
        staged_source=src,
    )
    return icon_id


def _icon(initialized, icon_id):
    conn = db.connect(initialized)
    try:
        return conn.execute(
            "SELECT * FROM icon WHERE icon_id = ?", (icon_id,)
        ).fetchone()
    finally:
        conn.close()


def _pendings(initialized):
    conn = db.connect(initialized)
    try:
        return conn.execute("SELECT * FROM pending_issue ORDER BY id").fetchall()
    finally:
        conn.close()


def test_scan_detects_missing_icon(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    summary = integrity.scan(initialized)
    notifications.flush(initialized)
    assert summary["missing"] == 1
    assert _icon(initialized, icon_id)["file_status"] == "missing"
    rows = _pendings(initialized)
    assert any(
        r["kind"] == "icon_missing" and r["issue_key"] == icon_id for r in rows
    )
    conn = db.connect(initialized)
    try:
        assert conn.execute(
            "SELECT count(*) FROM notification WHERE category='integrity'"
            " AND event_type='icon_missing'"
        ).fetchone()[0] == 1
    finally:
        conn.close()


def test_scan_recover_missing(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path)
    source = formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"})
    source.unlink()
    integrity.scan(initialized)
    assert _icon(initialized, icon_id)["file_status"] == "missing"
    source.write_bytes(_png())
    summary = integrity.scan(initialized)
    assert summary["recovered"] == 1
    assert _icon(initialized, icon_id)["file_status"] == "available"
    assert not any(r["kind"] == "icon_missing" for r in _pendings(initialized))


def test_scan_unknown_file_pending_only(initialized, tmp_path):
    _create(initialized, tmp_path)
    stray = initialized.objects_dir / "z" / "stray.png"
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_bytes(_png())
    summary = integrity.scan(initialized)
    assert summary["unknown_files"] == 1
    rows = _pendings(initialized)
    unknown = [r for r in rows if r["kind"] == "unknown_file"]
    assert len(unknown) == 1
    assert unknown[0]["issue_key"] == "z/stray.png"
    conn = db.connect(initialized)
    try:
        assert conn.execute("SELECT count(*) FROM notification").fetchone()[0] == 0
    finally:
        conn.close()


def test_scan_clears_obsolete_unknown_file(initialized, tmp_path):
    _create(initialized, tmp_path)
    stray = initialized.objects_dir / "z" / "stray.png"
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_bytes(_png())
    integrity.scan(initialized)
    stray.unlink()
    integrity.scan(initialized)
    assert not any(r["kind"] == "unknown_file" for r in _pendings(initialized))


def test_pending_api_lists_and_actions(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    resp = client.get("/api/pending")
    assert resp.status_code == 200
    items = resp.get_json()["items"]
    assert len(items) == 1
    item = items[0]
    assert item["kind"] == "icon_missing"
    assert item["issue_key"] == icon_id
    assert "restore_from_source" not in item["actions"]
    assert "upload_replace" in item["actions"]
    assert "dismiss" in item["actions"]


def test_pending_api_restore_action_when_source_url(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path)
    conn = db.connect(initialized)
    try:
        conn.execute(
            "UPDATE icon SET source_url='https://example.com/a.png'"
            " WHERE icon_id=?",
            (icon_id,),
        )
        conn.commit()
    finally:
        conn.close()
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    items = client.get("/api/pending").get_json()["items"]
    assert "restore_from_source" in items[0]["actions"]


def test_pending_api_dismiss(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    row = _pendings(initialized)[0]
    resp = client.post(f"/api/pending/{row['id']}/resolve", json={"action": "dismiss"})
    assert resp.status_code == 200
    assert _pendings(initialized) == []


def test_manual_scan_endpoint(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    resp = client.post("/api/scans")
    assert resp.status_code == 200
    assert resp.get_json()["missing"] == 1
