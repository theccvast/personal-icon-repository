"""H-005~H-007、H-009~H-011：Pending 人工 Repair 动作。"""

import hashlib
import io

import pytest
from PIL import Image

from icon_library import candidates, db, integrity, pending, repair, schema, source
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.errors import ApiError
from icon_library.icons.storage import formal_path
from icon_library.publish import publish_create
from icon_library.thumbnails import thumbnail_path
from icon_library.transactions import transaction


@pytest.fixture
def allow_loopback(monkeypatch):
    """让 FetchContext.EXPLICIT_USER_URL 访问本机 fake_remote（A-004 约定）。"""
    import icon_library.remote_fetch as remote_fetch

    monkeypatch.setattr(
        remote_fetch,
        "_validate_remote_host",
        lambda hostname, *, context, page_url=None: {"127.0.0.1"},
    )


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def initialized(upload_source_paths):
    return upload_source_paths


@pytest.fixture
def api_source(initialized):
    return source.create_source(
        initialized, name="Repair API Source", source_type="api", provider_type="iconify"
    )


def _create(
    initialized, tmp_path, filename="a.png", icon_id=None,
    source_id=UPLOAD_SOURCE_ID, source_url=None,
):
    src = tmp_path / "staged.png"
    src.write_bytes(_png())
    icon_id = icon_id or ("I_" + "a" * 8)
    publish_create(
        initialized,
        icon_id=icon_id,
        source_id=source_id,
        filename=filename,
        content_hash="a" * 64,
        source_url=source_url,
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


def _set_pending(initialized, kind, issue_key, context=None, error="boom"):
    context = context or "{}"
    with transaction(initialized) as conn:
        pending.record_failure(
            conn, kind=kind, issue_key=issue_key, context=context, last_error=error
        )


def test_regenerate_thumbnail_clears_pending(initialized, tmp_path, api_source):
    icon_id = _create(initialized, tmp_path, source_id=api_source["source_id"], source_url="https://origin.example/a.png")
    _set_pending(initialized, pending.KIND_THUMBNAIL_FAILED, icon_id)
    repair.regenerate_thumbnail(initialized, icon_id)
    assert thumbnail_path(initialized, icon_id).is_file()
    assert _icon(initialized, icon_id)["source_id"] == api_source["source_id"]
    assert not any(
        r["kind"] == pending.KIND_THUMBNAIL_FAILED for r in _pendings(initialized)
    )


def test_restore_from_source(initialized, tmp_path, fake_remote, allow_loopback, api_source):
    icon_id = _create(initialized, tmp_path, source_id=api_source["source_id"], source_url="https://origin.example/original.png")
    source = formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"})
    source.unlink()
    integrity.scan(initialized)
    assert _icon(initialized, icon_id)["file_status"] == "missing"
    fake_remote.route("/orig.png", status=200, body=_png())
    repair.restore_from_source(initialized, icon_id, fake_remote.url("/orig.png"))
    row = _icon(initialized, icon_id)
    assert row["file_status"] == "available"
    assert source.is_file()
    assert not any(r["kind"] == pending.KIND_ICON_MISSING for r in _pendings(initialized))
    # 恢复应把 source_url 更新为下载所取得的最终链接
    assert row["source_url"] == fake_remote.url("/orig.png")
    assert row["source_id"] == api_source["source_id"]


def test_restore_from_source_refuses_missing_url(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path)
    with pytest.raises(ApiError) as exc:
        repair.restore_from_source(initialized, icon_id, None)
    assert exc.value.code == "missing_source_url"


def test_upload_replace_keeps_icon_id(initialized, tmp_path, api_source):
    icon_id = _create(initialized, tmp_path, source_id=api_source["source_id"], source_url="https://origin.example/a.png")
    replacement = tmp_path / "replacement.png"
    replacement.write_bytes(_png())
    content_hash = hashlib.sha256(replacement.read_bytes()).hexdigest()
    repair.upload_replace(initialized, icon_id, replacement, content_hash, "a.png")
    row = _icon(initialized, icon_id)
    assert row["file_status"] == "available"
    assert row["content_hash"] == content_hash
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["source_url"] is None
    assert formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).is_file()


def test_upload_replace_with_rename(initialized, tmp_path, api_source):
    icon_id = _create(initialized, tmp_path, source_id=api_source["source_id"], source_url="https://origin.example/a.png")
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    replacement = tmp_path / "replacement.png"
    replacement.write_bytes(_png())
    content_hash = hashlib.sha256(replacement.read_bytes()).hexdigest()
    repair.upload_replace(initialized, icon_id, replacement, content_hash, "b.png")
    row = _icon(initialized, icon_id)
    assert row["filename"] == "b.png"
    assert row["file_status"] == "available"
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["source_url"] is None
    assert formal_path(initialized, {"icon_id": icon_id, "filename": "b.png"}).is_file()
    assert not formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).exists()
    assert not any(r["kind"] == pending.KIND_ICON_MISSING for r in _pendings(initialized))



def test_upload_replace_rename_failure_is_atomic(initialized, tmp_path, api_source, monkeypatch):
    icon_id = _create(
        initialized, tmp_path, source_id=api_source["source_id"],
        source_url="https://origin.example/a.png",
    )
    old_path = formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"})
    old_path.unlink()
    integrity.scan(initialized)

    replacement = tmp_path / "replacement.png"
    replacement.write_bytes(_png())
    content_hash = hashlib.sha256(replacement.read_bytes()).hexdigest()

    def fail_index(*args, **kwargs):
        raise RuntimeError("injected FTS update failure")

    monkeypatch.setattr("icon_library.publish.engine.fts.upsert_index", fail_index)
    with pytest.raises(ApiError) as exc:
        repair.upload_replace(initialized, icon_id, replacement, content_hash, "b.png")
    assert exc.value.code == "replace_failed"

    row = _icon(initialized, icon_id)
    assert row["filename"] == "a.png"
    assert row["source_id"] == api_source["source_id"]
    assert row["source_url"] == "https://origin.example/a.png"
    assert row["content_hash"] == "a" * 64
    assert row["file_status"] == "missing"
    assert not old_path.exists()
    assert not formal_path(initialized, {"icon_id": icon_id, "filename": "b.png"}).exists()
    conn = db.connect(initialized)
    try:
        assert conn.execute("SELECT count(*) FROM local_publish_journal").fetchone()[0] == 0
    finally:
        conn.close()

def test_trash_icon_missing(initialized, tmp_path, api_source):
    icon_id = _create(initialized, tmp_path, source_id=api_source["source_id"], source_url="https://origin.example/a.png")
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    _set_pending(initialized, pending.KIND_ICON_MISSING, icon_id)
    repair.trash_icon_missing(initialized, icon_id)
    assert _icon(initialized, icon_id)["status"] == "trashed"
    assert _icon(initialized, icon_id)["source_id"] == api_source["source_id"]
    assert not any(r["kind"] == pending.KIND_ICON_MISSING for r in _pendings(initialized))


def test_import_unknown_file_creates_icon(initialized, tmp_path):
    stray = initialized.objects_dir / "z" / "stray.png"
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_bytes(_png())
    _set_pending(initialized, pending.KIND_UNKNOWN_FILE, "z/stray.png")
    repair.import_unknown_file(initialized, "z/stray.png")
    conn = db.connect(initialized)
    try:
        row = conn.execute("SELECT * FROM icon WHERE filename = 'stray.png'").fetchone()
    finally:
        conn.close()
    assert row is not None
    assert row["status"] == "active"
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["source_url"] is None
    assert not stray.exists()
    assert not any(r["kind"] == pending.KIND_UNKNOWN_FILE for r in _pendings(initialized))


def test_import_unknown_file_conflict_requires_force(initialized, tmp_path):
    _create(initialized, tmp_path, filename="stray.png")
    stray = initialized.objects_dir / "z" / "stray.png"
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_bytes(_png())
    _set_pending(initialized, pending.KIND_UNKNOWN_FILE, "z/stray.png")
    with pytest.raises(ApiError) as exc:
        repair.import_unknown_file(initialized, "z/stray.png", force_overwrite=False)
    assert exc.value.code == "conflict_name_exists"
    # 冲突无授权：不累加失败计数，Pending 保留
    rows = _pendings(initialized)
    unknown = [r for r in rows if r["kind"] == pending.KIND_UNKNOWN_FILE]
    assert unknown and unknown[0]["attempt_count"] == 1
    assert stray.exists()


def test_import_unknown_file_force_overwrite(initialized, tmp_path, api_source):
    existing_id = _create(initialized, tmp_path, filename="stray.png", source_id=api_source["source_id"], source_url="https://origin.example/stray.png")
    stray = initialized.objects_dir / "z" / "stray.png"
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_bytes(_png())
    _set_pending(initialized, pending.KIND_UNKNOWN_FILE, "z/stray.png")
    repair.import_unknown_file(initialized, "z/stray.png", force_overwrite=True)
    # 覆盖同名，保留原 icon_id，不创建新对象
    row = _icon(initialized, existing_id)
    assert row["filename"] == "stray.png"
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["source_url"] is None
    assert not any(r["kind"] == pending.KIND_UNKNOWN_FILE for r in _pendings(initialized))


def test_delete_unknown_file(initialized, tmp_path):
    stray = initialized.objects_dir / "z" / "stray.png"
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_bytes(_png())
    _set_pending(initialized, pending.KIND_UNKNOWN_FILE, "z/stray.png")
    repair.delete_unknown_file(initialized, "z/stray.png")
    assert not stray.exists()
    assert not any(r["kind"] == pending.KIND_UNKNOWN_FILE for r in _pendings(initialized))



def _materialized_candidate(
    store, tmp_path, *, source_id, provider_type="iconify", cid="cand_1"
):
    group_id = store.create_group()
    store.add_candidate(
        group_id,
        candidates.Candidate(
            candidate_id=cid, origin="remote", display_name="a.png",
            provider_type=provider_type, source_id=source_id,
            fetch_locator={"url": "https://x/a.png"},
        ),
    )
    temp = tmp_path / "cand-temp.png"
    temp.write_bytes(_png())
    store.set_materialized(
        group_id, cid,
        candidates.MaterializedAsset(
            temp_original=str(temp),
            content_hash="a" * 64,
            format="png",
            final_url="https://final.example/a.png",
        ),
    )
    store.add_temp_path(group_id, str(temp))
    return group_id


def test_repair_from_candidate(initialized, tmp_path, api_source, monkeypatch):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    assert _icon(initialized, icon_id)["file_status"] == "missing"

    store = candidates.CandidateGroupStore()
    group_id = _materialized_candidate(store, tmp_path, source_id=api_source["source_id"])
    monkeypatch.setattr(repair, "fetch_remote_asset", lambda *args, **kwargs: pytest.fail("Repair 不得二次 Fetch"))
    repair.repair_from_candidate(initialized, icon_id, "cand_1", store=store)
    row = _icon(initialized, icon_id)
    assert row["icon_id"] == icon_id
    assert row["file_status"] == "available"
    assert row["source_url"] == "https://final.example/a.png"
    assert row["source_id"] == api_source["source_id"]
    assert formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).read_bytes() == _png()
    assert not any(r["kind"] == pending.KIND_ICON_MISSING for r in _pendings(initialized))
    assert store.get_group(group_id) is None  # 修复后组关闭（O-006）



def test_repair_from_candidate_without_source_identity_rejects(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    store = candidates.CandidateGroupStore()
    group_id = _materialized_candidate(store, tmp_path, source_id=None)
    with pytest.raises(ApiError) as exc:
        repair.repair_from_candidate(initialized, icon_id, "cand_1", store=store)
    assert exc.value.code == "source_identity_missing"
    row = _icon(initialized, icon_id)
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["content_hash"] == "a" * 64
    assert row["source_url"] is None
    assert row["filename"] == "a.png"
    assert row["file_status"] == "missing"
    assert store.get_group(group_id) is not None


def test_repair_from_candidate_publish_failure_keeps_old_source_identity(
    initialized, tmp_path, api_source, monkeypatch
):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    store = candidates.CandidateGroupStore()
    group_id = _materialized_candidate(store, tmp_path, source_id=api_source["source_id"])

    def fail_index(*args, **kwargs):
        raise RuntimeError("injected FTS update failure")

    monkeypatch.setattr("icon_library.publish.engine.fts.upsert_index", fail_index)
    with pytest.raises(ApiError) as exc:
        repair.repair_from_candidate(initialized, icon_id, "cand_1", store=store)
    assert exc.value.code == "repair_failed"
    row = _icon(initialized, icon_id)
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["content_hash"] == "a" * 64
    assert row["source_url"] is None
    assert row["filename"] == "a.png"
    assert row["file_status"] == "missing"
    assert store.get_group(group_id) is not None

def test_repair_from_candidate_not_materialized(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    store.add_candidate(
        group_id,
        candidates.Candidate(candidate_id="cand_1", origin="remote", display_name="a.png", fetch_locator={"url": "https://x/a.png"}),
    )
    with pytest.raises(ApiError) as exc:
        repair.repair_from_candidate(initialized, icon_id, "cand_1", store=store)
    assert exc.value.code == "candidate_not_materialized"
    assert any(r["kind"] == pending.KIND_ICON_MISSING for r in _pendings(initialized))


def test_repair_from_candidate_not_found(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    store = candidates.CandidateGroupStore()
    with pytest.raises(ApiError) as exc:
        repair.repair_from_candidate(initialized, icon_id, "cand_nope", store=store)
    assert exc.value.code == "candidate_not_found"


def test_pending_api_search_candidate_action(initialized, tmp_path, client, monkeypatch):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    row = _pendings(initialized)[0]
    called = []
    monkeypatch.setattr(
        repair, "repair_from_candidate",
        lambda paths, iid, cid: called.append((iid, cid)),
    )
    resp = client.post(
        f"/api/pending/{row['id']}/resolve",
        json={"action": "search_candidate", "candidate_id": "cand_1"},
    )
    assert resp.status_code == 200
    assert called == [(icon_id, "cand_1")]


def test_pending_api_search_candidate_full_flow(initialized, tmp_path, client, api_source):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    row = _pendings(initialized)[0]
    _materialized_candidate(candidates.get_store(), tmp_path, source_id=api_source["source_id"])
    resp = client.post(
        f"/api/pending/{row['id']}/resolve",
        json={"action": "search_candidate", "candidate_id": "cand_1"},
    )
    assert resp.status_code == 200
    assert _icon(initialized, icon_id)["file_status"] == "available"
    assert _icon(initialized, icon_id)["source_id"] == api_source["source_id"]
    assert formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).is_file()
    assert not any(r["kind"] == pending.KIND_ICON_MISSING for r in _pendings(initialized))


def test_pending_api_search_candidate_missing_id(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    row = _pendings(initialized)[0]
    resp = client.post(
        f"/api/pending/{row['id']}/resolve",
        json={"action": "search_candidate"},
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "missing_candidate_id"