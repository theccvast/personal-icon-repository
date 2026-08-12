from icon_library.bootstrap import create_app
from icon_library.config import build_paths
from icon_library.transactions import transaction

from .support import insert_git_library, png_bytes

HASH = "0" * 64


def make_app(tmp_path, monkeypatch, unavailable=None):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")

    import icon_library.bootstrap as bootstrap

    if unavailable is not None:
        monkeypatch.setattr(
            bootstrap, "recover_pending_jobs", lambda _paths: dict(unavailable)
        )
    app = create_app(paths=paths)
    return app.test_client(), paths


def add_git_icon(paths, library_id, *, icon_id, source_path, blob_id):
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
            " content_hash, source_status, user_status)"
            " VALUES (?, ?, ?, ?, ?, 'alive', 'alive')",
            (icon_id, library_id, source_path.rsplit("/", 1)[-1],
             source_path.rsplit("/", 1)[-1], HASH),
        )
        conn.execute(
            "INSERT INTO icon_location (library_id, local_path, icon_id,"
            " source_path, source_blob_id) VALUES (?, ?, ?, ?, ?)",
            (library_id, source_path, icon_id, source_path, blob_id),
        )
    file_path = paths.libraries_dir / "lib" / source_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(png_bytes())


def test_create_app_initializes_runtime(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    app = create_app(paths=paths)

    assert paths.config_dir.is_dir()
    assert paths.database.is_file()
    assert paths.upload_dir.is_dir()
    assert paths.libraries_dir.is_dir()
    assert paths.thumbnails_dir.is_dir()
    assert paths.sync_publish_dir.is_dir()

    client = app.test_client()
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def test_health_reports_unavailable_when_database_fails(tmp_path, monkeypatch):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")

    import icon_library.db as db

    def broken_check(_paths):
        raise db.DatabaseUnavailableError("数据库不可用")

    app = create_app(paths=paths)
    monkeypatch.setattr(db, "check", broken_check)

    resp = app.test_client().get("/api/health")
    assert resp.status_code == 503
    assert resp.get_json() == {"status": "unavailable"}


# ---- 批次 11：unavailable（发布恢复失败）拦截 ----

def test_unavailable_list_marks_summary(tmp_path, monkeypatch):
    client, paths = make_app(
        tmp_path, monkeypatch, unavailable={"L_aaaaaaaa": "发布恢复失败"}
    )
    insert_git_library(paths)
    items = client.get("/api/libraries").get_json()
    item = next(i for i in items if i["library_id"] == "L_aaaaaaaa")
    assert item["unavailable_summary"] == "发布恢复失败"


def test_unavailable_management_503(tmp_path, monkeypatch):
    client, paths = make_app(
        tmp_path, monkeypatch, unavailable={"L_aaaaaaaa": "发布恢复失败"}
    )
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1")

    resp = client.get("/api/libraries/L_aaaaaaaa")
    assert resp.status_code == 503
    assert resp.get_json()["error"]["code"] == "core_unavailable"

    resp = client.post("/api/libraries/L_aaaaaaaa/sync")
    assert resp.status_code == 503

    resp = client.delete("/api/libraries/L_aaaaaaaa")
    assert resp.status_code == 503

    resp = client.get("/api/icons?source=L_aaaaaaaa")
    assert resp.status_code == 503

    resp = client.delete("/api/icons/I_00000001")
    assert resp.status_code == 503


def test_unavailable_icons_all_excludes_library(tmp_path, monkeypatch):
    client, paths = make_app(
        tmp_path, monkeypatch, unavailable={"L_aaaaaaaa": "发布恢复失败"}
    )
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1")
    items = client.get("/api/icons").get_json()["items"]
    assert items == []


def test_unavailable_assets_503(tmp_path, monkeypatch):
    client, paths = make_app(
        tmp_path, monkeypatch, unavailable={"L_aaaaaaaa": "发布恢复失败"}
    )
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="a.png", blob_id="b1")

    resp = client.get("/l/L_aaaaaaaa/a.png")
    assert resp.status_code == 503
    assert resp.headers["Cache-Control"] == "no-store"

    resp = client.get("/I_00000001")
    assert resp.status_code == 503
    assert resp.headers["Cache-Control"] == "no-store"

    resp = client.get("/api/icons/I_00000001/thumbnail")
    assert resp.status_code == 503
