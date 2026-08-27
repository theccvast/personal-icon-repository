import io

from icon_library import db
from icon_library.bootstrap import create_app
from icon_library.config import build_paths

from .support import png_bytes, write_upload_file


def make_client(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    return create_app(paths=paths).test_client(), paths


def multipart(files, confirm=False):
    data = {"files": [(io.BytesIO(content), name) for name, content in files]}
    if confirm:
        data["confirm_overwrite"] = "true"
    return data


def test_upload_endpoint_creates_icons(tmp_path):
    client, paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload",
        data=multipart([("a.png", png_bytes()), ("b.png", png_bytes())]),
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert {item["display_name"] for item in body} == {"a.png", "b.png"}
    assert all(item["overwritten"] is False for item in body)
    assert all(item["icon_id"].startswith("I_") for item in body)
    assert (paths.upload_dir / "a.png").is_file()
    assert (paths.upload_dir / "b.png").is_file()


def test_upload_endpoint_aggregates_validation_errors(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload",
        data=multipart(
            [("note.txt", b"hello"), ("big.png", b"\x00" * (10 * 1024 * 1024 + 1))]
        ),
        content_type="multipart/form-data",
    )
    assert resp.status_code == 400
    body = resp.get_json()["error"]
    assert body["code"] == "upload_validation_failed"
    assert [item["code"] for item in body["details"]["errors"]] == [
        "invalid_format",
        "file_too_large",
    ]


def test_upload_endpoint_conflict_and_overwrite_flow(tmp_path):
    client, paths = make_client(tmp_path)
    first = client.post(
        "/api/upload", data=multipart([("a.png", png_bytes())]),
        content_type="multipart/form-data",
    ).get_json()[0]
    resp = client.post(
        "/api/upload", data=multipart([("a.png", png_bytes())]),
        content_type="multipart/form-data",
    )
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "conflict_name_exists"
    assert resp.get_json()["error"]["details"] == {"names": ["a.png"]}

    resp = client.post(
        "/api/upload",
        data=multipart([("a.png", png_bytes())], confirm=True),
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200
    overwritten = resp.get_json()[0]
    assert overwritten["overwritten"] is True
    assert overwritten["icon_id"] == first["icon_id"]


def test_upload_endpoint_file_too_large_413(tmp_path):
    client, paths = make_client(tmp_path)
    resp = client.post(
        "/api/upload",
        data=multipart([("big.png", b"\x00" * (10 * 1024 * 1024 + 1))]),
        content_type="multipart/form-data",
    )
    assert resp.status_code == 413
    assert resp.get_json()["error"]["code"] == "file_too_large"
    assert list(paths.upload_dir.iterdir()) == []


def test_checks_endpoint_scan_only(tmp_path):
    client, paths = make_client(tmp_path)
    write_upload_file(paths, "new.png", png_bytes())
    resp = client.post("/api/checks", json={"target": "upload"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["report"] == {
        "new": ["new.png"], "modified": [], "missing": [],
        "invalid_format": [], "subdirectories": [], "unreadable": [],
    }
    assert body["candidates"] == []
    assert body["applied"] is None
    with db.connect(paths) as conn:
        assert conn.execute("SELECT 1 FROM icon").fetchone() is None


def test_checks_endpoint_returns_upload_duplicates(tmp_path):
    client, paths = make_client(tmp_path)
    client.post(
        "/api/upload",
        data=multipart([("a.png", png_bytes()), ("b.png", png_bytes())]),
        content_type="multipart/form-data",
    )
    resp = client.post("/api/checks", json={"target": "upload"})
    assert resp.status_code == 200
    candidates = resp.get_json()["candidates"]
    assert len(candidates) == 1
    assert candidates[0]["format"] == "png"
    assert [icon["display_name"] for icon in candidates[0]["icons"]] == ["a.png", "b.png"]


def test_checks_endpoint_apply(tmp_path):
    client, paths = make_client(tmp_path)
    write_upload_file(paths, "new.png", png_bytes())
    resp = client.post("/api/checks", json={"target": "upload", "apply": True})
    assert resp.status_code == 200
    applied = resp.get_json()["applied"]
    assert len(applied["created"]) == 1
    assert applied["created"][0]["display_name"] == "new.png"
    with db.connect(paths) as conn:
        row = conn.execute(
            "SELECT 1 FROM icon_location WHERE library_id = 'upload' AND local_path = 'new.png'"
        ).fetchone()
    assert row is not None


def test_checks_endpoint_rejects_invalid_target(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.post("/api/checks", json={"target": "bogus"})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_target"


def test_thumbnail_endpoint_returns_webp(tmp_path):
    client, paths = make_client(tmp_path)
    icon_id = client.post(
        "/api/upload", data=multipart([("a.png", png_bytes(size=(64, 64)))]),
        content_type="multipart/form-data",
    ).get_json()[0]["icon_id"]
    resp = client.get(f"/api/icons/{icon_id}/thumbnail")
    assert resp.status_code == 200
    assert resp.mimetype == "image/webp"
    assert resp.data.startswith(b"RIFF")


def test_thumbnail_endpoint_placeholder_when_missing(tmp_path):
    client, paths = make_client(tmp_path)
    icon_id = client.post(
        "/api/upload", data=multipart([("a.png", png_bytes(size=(64, 64)))]),
        content_type="multipart/form-data",
    ).get_json()[0]["icon_id"]
    (paths.thumbnails_dir / f"{icon_id}.webp").unlink()
    resp = client.get(f"/api/icons/{icon_id}/thumbnail")
    assert resp.status_code == 200
    assert resp.mimetype == "image/svg+xml"


def test_thumbnail_endpoint_404_unknown_icon(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.get("/api/icons/I_deadbeef/thumbnail")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "icon_not_found"


def test_thumbnail_endpoint_invalid_id_400(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.get("/api/icons/not-an-id/thumbnail")
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_icon_id"


def test_source_endpoint_returns_original(tmp_path):
    client, paths = make_client(tmp_path)
    icon_id = client.post(
        "/api/upload", data=multipart([("a.png", png_bytes())]),
        content_type="multipart/form-data",
    ).get_json()[0]["icon_id"]
    resp = client.get(f"/api/icons/{icon_id}/source")
    assert resp.status_code == 200
    assert resp.mimetype == "image/png"
    assert resp.data == (paths.upload_dir / "a.png").read_bytes()


def test_source_endpoint_404_when_file_missing(tmp_path):
    client, paths = make_client(tmp_path)
    icon_id = client.post(
        "/api/upload", data=multipart([("a.png", png_bytes())]),
        content_type="multipart/form-data",
    ).get_json()[0]["icon_id"]
    (paths.upload_dir / "a.png").unlink()
    resp = client.get(f"/api/icons/{icon_id}/source")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "icon_file_missing"


def test_delete_endpoint_204_and_cleanup(tmp_path):
    client, paths = make_client(tmp_path)
    icon_id = client.post(
        "/api/upload", data=multipart([("a.png", png_bytes())]),
        content_type="multipart/form-data",
    ).get_json()[0]["icon_id"]
    resp = client.delete(f"/api/icons/{icon_id}")
    assert resp.status_code == 204
    assert not (paths.upload_dir / "a.png").exists()
    with db.connect(paths) as conn:
        assert conn.execute("SELECT 1 FROM icon WHERE icon_id = ?", (icon_id,)).fetchone() is None


def test_delete_endpoint_404(tmp_path):
    client, _paths = make_client(tmp_path)
    resp = client.delete("/api/icons/I_00000000")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "icon_not_found"
