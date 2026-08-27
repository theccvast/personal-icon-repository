"""H-005~H-007、H-009~H-011：Pending 人工 Repair 动作。"""

import hashlib
import io

import pytest
from PIL import Image

from icon_library import db, integrity, pending, repair, schema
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
def initialized(app_paths):
    schema.initialize(app_paths)
    return app_paths


def _create(initialized, tmp_path, filename="a.png", icon_id=None):
    src = tmp_path / "staged.png"
    src.write_bytes(_png())
    icon_id = icon_id or ("I_" + "a" * 8)
    publish_create(
        initialized,
        icon_id=icon_id,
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


def _set_pending(initialized, kind, issue_key, context=None, error="boom"):
    context = context or "{}"
    with transaction(initialized) as conn:
        pending.record_failure(
            conn, kind=kind, issue_key=issue_key, context=context, last_error=error
        )


def test_regenerate_thumbnail_clears_pending(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path)
    _set_pending(initialized, pending.KIND_THUMBNAIL_FAILED, icon_id)
    repair.regenerate_thumbnail(initialized, icon_id)
    assert thumbnail_path(initialized, icon_id).is_file()
    assert not any(
        r["kind"] == pending.KIND_THUMBNAIL_FAILED for r in _pendings(initialized)
    )


def test_restore_from_source(initialized, tmp_path, fake_remote, allow_loopback):
    icon_id = _create(initialized, tmp_path)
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


def test_restore_from_source_refuses_missing_url(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path)
    with pytest.raises(ApiError) as exc:
        repair.restore_from_source(initialized, icon_id, None)
    assert exc.value.code == "missing_source_url"


def test_upload_replace_keeps_icon_id(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path)
    replacement = tmp_path / "replacement.png"
    replacement.write_bytes(_png())
    content_hash = hashlib.sha256(replacement.read_bytes()).hexdigest()
    repair.upload_replace(initialized, icon_id, replacement, content_hash, "a.png")
    row = _icon(initialized, icon_id)
    assert row["file_status"] == "available"
    assert row["content_hash"] == content_hash
    assert formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).is_file()


def test_upload_replace_with_rename(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    integrity.scan(initialized)
    replacement = tmp_path / "replacement.png"
    replacement.write_bytes(_png())
    content_hash = hashlib.sha256(replacement.read_bytes()).hexdigest()
    repair.upload_replace(initialized, icon_id, replacement, content_hash, "b.png")
    row = _icon(initialized, icon_id)
    assert row["filename"] == "b.png"
    assert row["file_status"] == "available"
    assert formal_path(initialized, {"icon_id": icon_id, "filename": "b.png"}).is_file()
    assert not formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).exists()
    assert not any(r["kind"] == pending.KIND_ICON_MISSING for r in _pendings(initialized))


def test_trash_icon_missing(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path)
    formal_path(initialized, {"icon_id": icon_id, "filename": "a.png"}).unlink()
    _set_pending(initialized, pending.KIND_ICON_MISSING, icon_id)
    repair.trash_icon_missing(initialized, icon_id)
    assert _icon(initialized, icon_id)["status"] == "trashed"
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


def test_import_unknown_file_force_overwrite(initialized, tmp_path):
    existing_id = _create(initialized, tmp_path, filename="stray.png")
    stray = initialized.objects_dir / "z" / "stray.png"
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_bytes(_png())
    _set_pending(initialized, pending.KIND_UNKNOWN_FILE, "z/stray.png")
    repair.import_unknown_file(initialized, "z/stray.png", force_overwrite=True)
    # 覆盖同名，保留原 icon_id，不创建新对象
    assert _icon(initialized, existing_id)["filename"] == "stray.png"
    assert not any(r["kind"] == pending.KIND_UNKNOWN_FILE for r in _pendings(initialized))


def test_delete_unknown_file(initialized, tmp_path):
    stray = initialized.objects_dir / "z" / "stray.png"
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_bytes(_png())
    _set_pending(initialized, pending.KIND_UNKNOWN_FILE, "z/stray.png")
    repair.delete_unknown_file(initialized, "z/stray.png")
    assert not stray.exists()
    assert not any(r["kind"] == pending.KIND_UNKNOWN_FILE for r in _pendings(initialized))
