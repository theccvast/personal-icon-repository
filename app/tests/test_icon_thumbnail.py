"""F-004：GET /api/icons/{id}/thumbnail 在 2.0 新模型下的行为。"""

from icon_library import db, thumbnails
from icon_library.icons.storage import formal_path

ICON_ID = "I_aaaaaaaa"
FILENAME = "a.png"
CONTENT_HASH = "a" * 64


def _insert_icon(app_paths, *, status="active", file_status="available"):
    conn = db.connect(app_paths)
    try:
        conn.execute(
            "INSERT INTO icon (icon_id, filename, content_hash, status, file_status,"
            " trashed_at) VALUES (?, ?, ?, ?, ?, ?)",
            (ICON_ID, FILENAME, CONTENT_HASH, status, file_status,
             1 if status == "trashed" else None),
        )
        conn.commit()
    finally:
        conn.close()


def _write_thumbnail(app_paths):
    target = thumbnails.thumbnail_path(app_paths, ICON_ID)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"fake-webp-bytes")
    return target


def _write_source(app_paths):
    target = formal_path(app_paths, {"icon_id": ICON_ID, "filename": FILENAME})
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"source-bytes")
    return target


def test_thumbnail_serves_webp(app_paths, client):
    _insert_icon(app_paths)
    _write_thumbnail(app_paths)
    resp = client.get(f"/api/icons/{ICON_ID}/thumbnail")
    assert resp.status_code == 200
    assert resp.content_type == "image/webp"
    assert resp.data == b"fake-webp-bytes"


def test_thumbnail_missing_requests_rebuild_and_placeholder(app_paths, client, monkeypatch):
    _insert_icon(app_paths)
    _write_source(app_paths)
    rebuilt = []
    monkeypatch.setattr(
        thumbnails, "request_rebuild",
        lambda paths, icon_id, source: rebuilt.append((icon_id, source)),
    )
    resp = client.get(f"/api/icons/{ICON_ID}/thumbnail")
    assert resp.status_code == 200
    assert resp.content_type.startswith("image/svg+xml")
    assert thumbnails.PLACEHOLDER_SVG in resp.data
    assert rebuilt == [(ICON_ID, str(formal_path(app_paths, {"icon_id": ICON_ID, "filename": FILENAME})))]


def test_thumbnail_icon_not_found(app_paths, client):
    resp = client.get("/api/icons/I_bbbbbbbb/thumbnail")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "icon_not_found"


def test_thumbnail_trashed_allowed(app_paths, client):
    """管理 API 允许预览 trashed 图标；Stable Public URL 规则不受影响。"""
    _insert_icon(app_paths, status="trashed")
    _write_thumbnail(app_paths)
    resp = client.get(f"/api/icons/{ICON_ID}/thumbnail")
    assert resp.status_code == 200
    assert resp.content_type == "image/webp"


def test_thumbnail_missing_source_returns_placeholder_no_rebuild(app_paths, client, monkeypatch):
    _insert_icon(app_paths, file_status="missing")
    rebuilt = []
    monkeypatch.setattr(
        thumbnails, "request_rebuild",
        lambda paths, icon_id, source: rebuilt.append((icon_id, source)),
    )
    resp = client.get(f"/api/icons/{ICON_ID}/thumbnail")
    assert resp.status_code == 200
    assert resp.content_type.startswith("image/svg+xml")
    assert rebuilt == []
