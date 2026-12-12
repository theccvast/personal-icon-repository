"""G-009~G-012：Stable Icon URL / ETag / HEAD / 移除 /u| /l|。"""

import io
import time

import pytest
from PIL import Image

from icon_library import assets, db, schema
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.publish import publish_create

HASH = "a" * 64


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (12, 12), (255, 0, 0, 255)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def initialized(upload_source_paths):
    return upload_source_paths


def _create(app_paths, tmp_path, *, filename="a.png", status="active", file_status="available"):
    src = tmp_path / "staged.png"
    src.write_bytes(_png())
    icon_id = "I_" + "d" * 8
    publish_create(
        app_paths,
        icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename=filename,
        content_hash=HASH,
        staged_source=src,
    )
    if status == "trashed" or file_status == "missing":
        conn = db.connect(app_paths)
        try:
            trashed_at = int(time.time() * 1000) if status == "trashed" else None
            conn.execute(
                "UPDATE icon SET status = ?, file_status = ?, trashed_at = ?"
                " WHERE icon_id = ?",
                (status, file_status, trashed_at, icon_id),
            )
            conn.commit()
        finally:
            conn.close()
    return icon_id


def test_active_available_serves_file_with_cache(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path)
    resp = client.get(f"/{icon_id}")
    assert resp.status_code == 200
    assert resp.content_type.startswith("image/png")
    assert resp.headers.get("Cache-Control") == "public, max-age=300"
    assert resp.headers.get("ETag") == f'"{HASH}"'
    assert resp.data


def test_if_none_match_returns_304_with_headers(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path)
    resp = client.get(f"/{icon_id}", headers={"If-None-Match": f'"{HASH}"'})
    assert resp.status_code == 304
    assert resp.headers.get("Cache-Control") == "public, max-age=300"
    assert resp.headers.get("ETag") == f'"{HASH}"'
    assert resp.data == b""


def test_active_missing_returns_placeholder(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path, file_status="missing")
    resp = client.get(f"/{icon_id}")
    assert resp.status_code == 200
    assert resp.content_type.startswith("image/svg+xml")
    assert resp.headers.get("Cache-Control") == "no-cache"


def test_trashed_returns_404(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path, status="trashed")
    resp = client.get(f"/{icon_id}")
    assert resp.status_code == 404


def test_not_found_returns_404(client):
    resp = client.get("/I_ffffffff")
    assert resp.status_code == 404


def test_core_failure_returns_503(initialized, tmp_path, client, monkeypatch):
    icon_id = _create(initialized, tmp_path)
    monkeypatch.setattr(assets, "_query", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    resp = client.get(f"/{icon_id}")
    assert resp.status_code == 503
    assert resp.headers.get("Cache-Control") == "no-store"


def test_head_same_state_empty_body(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path)
    head = client.head(f"/{icon_id}")
    assert head.status_code == 200
    assert head.data == b""
    assert head.headers.get("ETag") == f'"{HASH}"'


def test_head_trashed_empty_body(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path, status="trashed")
    head = client.head(f"/{icon_id}")
    assert head.status_code == 404
    assert head.data == b""



def test_head_active_missing_empty_body(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path, file_status="missing")
    head = client.head(f"/{icon_id}")
    assert head.status_code == 200
    assert head.headers.get("Cache-Control") == "no-cache"
    assert head.data == b""


def test_head_not_found_empty_body(client):
    head = client.head("/I_ffffffff")
    assert head.status_code == 404
    assert head.data == b""


def test_head_core_failure_empty_body(initialized, tmp_path, client, monkeypatch):
    icon_id = _create(initialized, tmp_path)
    monkeypatch.setattr(
        assets, "_query", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
    )
    head = client.head(f"/{icon_id}")
    assert head.status_code == 503
    assert head.headers.get("Cache-Control") == "no-store"
    assert head.data == b""

def test_old_u_and_l_routes_removed(app):
    rules = {str(rule) for rule in app.url_map.iter_rules()}
    assert "/<raw_id>" in rules
    assert "/u/<filename>" not in rules
    assert "/l/<library_id>/<path:relative_path>" not in rules
