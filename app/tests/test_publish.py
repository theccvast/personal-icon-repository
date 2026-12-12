"""E-001~E-011：Local Icon Publish 与 Single Writer。"""

import sqlite3

import pytest

from icon_library import db, fault, notifications, schema, transactions
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.fault import CrashInjected
from icon_library.config import build_paths
from icon_library.publish import (
    begin_publish,
    publish_create,
    publish_overwrite,
    publish_permanent_delete,
    publish_rename,
    recover_pending_jobs,
)
from icon_library.publish import manifest as manifest_mod


@pytest.fixture
def indexed_paths(upload_source_paths):
    return upload_source_paths


@pytest.fixture
def icon_a(tmp_path):
    return tmp_path / "a.png"


@pytest.fixture
def icon_b(tmp_path):
    return tmp_path / "b.png"


def _icon_id(letter="a"):
    return "I_" + letter * 8


def _write(tmp_path, name, data):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def _icon_rows(app_paths):
    conn = db.connect(app_paths)
    try:
        return conn.execute(
            "SELECT icon_id, source_id, filename, content_hash, source_url, status, file_status"
            " FROM icon ORDER BY icon_id"
        ).fetchall()
    finally:
        conn.close()


def _create_secondary_source(app_paths, source_id="S_11111111"):
    """创建一个有效的非 Upload Source，供跨来源覆盖测试使用。"""
    with transactions.transaction(app_paths) as conn:
        conn.execute(
            "INSERT INTO source"
            " (source_id, name, source_type, provider_type, enabled, builtin, config,"
            " identity_key, identity_locator)"
            " VALUES (?, ?, 'git', 'github', 1, 0, '{}', ?, '{}')",
            (source_id, f"Test Source {source_id}", f"test:{source_id}"),
        )
    return source_id


def _journal_rows(app_paths):
    conn = db.connect(app_paths)
    try:
        return conn.execute("SELECT * FROM local_publish_journal ORDER BY id").fetchall()
    finally:
        conn.close()


def _set_phase(app_paths, job_id, phase, manifest_sha=None):
    with transactions.transaction(app_paths) as conn:
        conn.execute(
            "UPDATE local_publish_journal SET phase = ?, manifest_sha256 = ?"
            " WHERE id = ?",
            (phase, manifest_sha, job_id),
        )


def test_write_and_load_manifest(tmp_path):
    job_dir = tmp_path / "job"
    manifest = {"version": 1, "operation": "create", "live": "objects/a/a.png"}
    sha1 = manifest_mod.write_manifest(job_dir, manifest)
    assert manifest_mod.load_manifest(job_dir) == manifest
    assert len(sha1) == 64
    sha2 = manifest_mod.write_manifest(job_dir, {"version": 1, "other": True})
    assert sha1 != sha2


def test_cleanup_job(tmp_path):
    job_dir = tmp_path / "job"
    job_dir.mkdir()
    (job_dir / "staged").mkdir()
    manifest_mod.cleanup_job(job_dir)
    assert not job_dir.exists()


def test_begin_publish_creates_preparing(indexed_paths):
    job_id = begin_publish(
        indexed_paths, operation="create", target_icon_id=_icon_id()
    )
    rows = _journal_rows(indexed_paths)
    assert len(rows) == 1
    assert rows[0]["id"] == job_id
    assert rows[0]["phase"] == "preparing"
    assert rows[0]["manifest_sha256"] is None
    assert rows[0]["created_at"] > 1_000_000_000_000  # UTC Unix ms


def test_create_publish(indexed_paths, tmp_path):
    src = _write(tmp_path, "src.png", b"new-content")
    icon_id = _icon_id()
    publish_create(
        indexed_paths,
        icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename="a.png",
        content_hash="a" * 64,
        source_url="https://example.com/a.png",
        staged_source=src,
    )
    rows = _icon_rows(indexed_paths)
    assert len(rows) == 1
    assert rows[0]["icon_id"] == icon_id
    assert rows[0]["source_id"] == UPLOAD_SOURCE_ID
    assert rows[0]["filename"] == "a.png"
    assert rows[0]["content_hash"] == "a" * 64
    assert rows[0]["status"] == "active"
    live = indexed_paths.objects_dir / "a" / "a.png"
    assert live.read_bytes() == b"new-content"
    assert not (indexed_paths.publish_dir / "1").exists()
    assert _journal_rows(indexed_paths) == []


def test_publish_create_requires_source_id(indexed_paths, tmp_path):
    src = _write(tmp_path, "missing-source.png", b"content")
    with pytest.raises(TypeError, match="source_id"):
        publish_create(
            indexed_paths,
            icon_id=_icon_id(),
            filename="missing-source.png",
            content_hash="a" * 64,
            staged_source=src,
        )
    assert src.is_file()
    assert _icon_rows(indexed_paths) == []
    assert _journal_rows(indexed_paths) == []


def test_publish_create_rejects_unknown_source_and_rolls_back(indexed_paths, tmp_path):
    src = _write(tmp_path, "unknown-source.png", b"content")
    with pytest.raises(sqlite3.IntegrityError):
        publish_create(
            indexed_paths,
            icon_id=_icon_id(),
            source_id="S_ffffffff",
            filename="unknown-source.png",
            content_hash="a" * 64,
            staged_source=src,
        )

    live = indexed_paths.objects_dir / "a" / "unknown-source.png"
    assert _icon_rows(indexed_paths) == []
    assert not live.exists()
    assert _journal_rows(indexed_paths) == []
    assert not (indexed_paths.publish_dir / "1").exists()


def test_publish_create_manifest_does_not_duplicate_source_identity(
    indexed_paths, tmp_path, crash
):
    src = _write(tmp_path, "manifest.png", b"content")
    crash.at(fault.CHECKPOINT_MANIFEST_WRITTEN)
    with pytest.raises(CrashInjected):
        publish_create(
            indexed_paths,
            icon_id=_icon_id(),
            source_id=UPLOAD_SOURCE_ID,
            filename="manifest.png",
            content_hash="a" * 64,
            staged_source=src,
        )
    crash.clear()

    journal = _journal_rows(indexed_paths)[0]
    manifest = manifest_mod.load_manifest(
        indexed_paths.publish_dir / str(journal["id"])
    )
    assert not {
        "source_id",
        "source_name",
        "identity_key",
        "identity_locator",
    }.intersection(manifest)

    assert recover_pending_jobs(indexed_paths) == 0
    assert _journal_rows(indexed_paths) == []


def test_overwrite_publish(indexed_paths, tmp_path):
    icon_id = _icon_id()
    first = _write(tmp_path, "first.png", b"first")
    publish_create(
        indexed_paths, icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        source_url="https://example.com/old",
        staged_source=first,
    )
    new_source_id = _create_secondary_source(indexed_paths)
    second = _write(tmp_path, "second.png", b"second")
    publish_overwrite(
        indexed_paths,
        icon_id=icon_id,
        source_id=new_source_id,
        content_hash="b" * 64,
        source_url="https://example.com/new",
        staged_source=second,
    )
    rows = _icon_rows(indexed_paths)
    assert len(rows) == 1
    assert rows[0]["icon_id"] == icon_id
    assert rows[0]["filename"] == "a.png"
    assert rows[0]["content_hash"] == "b" * 64
    assert rows[0]["source_url"] == "https://example.com/new"
    assert rows[0]["source_id"] == new_source_id
    live = indexed_paths.objects_dir / "a" / "a.png"
    assert live.read_bytes() == b"second"
    assert _journal_rows(indexed_paths) == []


def test_overwrite_requires_source_id(indexed_paths, tmp_path):
    icon_id = _icon_id()
    old_src = _write(tmp_path, "old.png", b"old")
    publish_create(
        indexed_paths, icon_id=icon_id, source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        source_url="https://example.com/old", staged_source=old_src,
    )
    staged = _write(tmp_path, "new.png", b"new")
    with pytest.raises(TypeError, match="source_id"):
        publish_overwrite(
            indexed_paths, icon_id=icon_id, content_hash="b" * 64,
            source_url="https://example.com/new", staged_source=staged,
        )
    row = _icon_rows(indexed_paths)[0]
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["content_hash"] == "a" * 64
    assert row["source_url"] == "https://example.com/old"
    assert (indexed_paths.objects_dir / "a" / "a.png").read_bytes() == b"old"
    assert staged.read_bytes() == b"new"
    assert _journal_rows(indexed_paths) == []


def test_overwrite_rejects_unknown_source_and_rolls_back(indexed_paths, tmp_path):
    icon_id = _icon_id()
    old_src = _write(tmp_path, "old.png", b"old")
    publish_create(
        indexed_paths, icon_id=icon_id, source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        source_url="https://example.com/old", staged_source=old_src,
    )
    staged = _write(tmp_path, "new.png", b"new")
    with pytest.raises(sqlite3.IntegrityError):
        publish_overwrite(
            indexed_paths, icon_id=icon_id, source_id="S_ffffffff",
            content_hash="b" * 64, source_url="https://example.com/new",
            staged_source=staged,
        )
    row = _icon_rows(indexed_paths)[0]
    live = indexed_paths.objects_dir / "a" / "a.png"
    assert row["icon_id"] == icon_id
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["content_hash"] == "a" * 64
    assert row["source_url"] == "https://example.com/old"
    assert live.read_bytes() == b"old"
    assert _journal_rows(indexed_paths) == []
    assert not (indexed_paths.publish_dir / "1").exists()


def test_overwrite_rolls_back_all_metadata_when_fts_update_fails(
    indexed_paths, tmp_path, monkeypatch
):
    icon_id = _icon_id()
    old_src = _write(tmp_path, "old.png", b"old")
    publish_create(
        indexed_paths, icon_id=icon_id, source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        source_url="https://example.com/old", staged_source=old_src,
    )
    new_source_id = _create_secondary_source(indexed_paths)
    staged = _write(tmp_path, "new.png", b"new")

    def fail_index(*args, **kwargs):
        raise RuntimeError("injected FTS update failure")
    monkeypatch.setattr("icon_library.publish.engine.fts.upsert_index", fail_index)
    with pytest.raises(RuntimeError, match="injected FTS update failure"):
        publish_overwrite(
            indexed_paths, icon_id=icon_id, source_id=new_source_id,
            content_hash="b" * 64, source_url="https://example.com/new",
            staged_source=staged,
        )
    row = _icon_rows(indexed_paths)[0]
    live = indexed_paths.objects_dir / "a" / "a.png"
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["content_hash"] == "a" * 64
    assert row["source_url"] == "https://example.com/old"
    assert live.read_bytes() == b"old"
    assert _journal_rows(indexed_paths) == []
    assert not (indexed_paths.publish_dir / "1").exists()


def test_permanent_delete_publish(indexed_paths, tmp_path):
    icon_id = _icon_id()
    src = _write(tmp_path, "src.png", b"dead")
    publish_create(
        indexed_paths, icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        staged_source=src,
    )
    thumbnail = indexed_paths.thumbnails_dir / f"{icon_id}.webp"
    thumbnail.parent.mkdir(parents=True, exist_ok=True)
    thumbnail.write_bytes(b"thumb")
    publish_permanent_delete(indexed_paths, icon_id=icon_id)
    assert _icon_rows(indexed_paths) == []
    conn = db.connect(indexed_paths)
    try:
        source_row = conn.execute(
            "SELECT source_id FROM source WHERE source_id = ?",
            (UPLOAD_SOURCE_ID,),
        ).fetchone()
    finally:
        conn.close()
    assert source_row is not None
    assert not (indexed_paths.objects_dir / "a" / "a.png").exists()
    assert not thumbnail.exists()
    assert _journal_rows(indexed_paths) == []


def test_permanent_delete_ignores_missing_live(indexed_paths, tmp_path):
    icon_id = _icon_id()
    src = _write(tmp_path, "src.png", b"x")
    publish_create(
        indexed_paths, icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        staged_source=src,
    )
    (indexed_paths.objects_dir / "a" / "a.png").unlink()
    publish_permanent_delete(indexed_paths, icon_id=icon_id)
    assert _icon_rows(indexed_paths) == []


def test_rename_publish(indexed_paths, tmp_path):
    icon_id = _icon_id()
    src = _write(tmp_path, "src.png", b"rename-me")
    publish_create(
        indexed_paths, icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        staged_source=src,
    )
    publish_rename(indexed_paths, icon_id=icon_id, new_filename="b.png")
    rows = _icon_rows(indexed_paths)
    assert rows[0]["filename"] == "b.png"
    assert rows[0]["source_id"] == UPLOAD_SOURCE_ID
    assert not (indexed_paths.objects_dir / "a" / "a.png").exists()
    assert (indexed_paths.objects_dir / "a" / "b.png").read_bytes() == b"rename-me"


def test_rename_conflict_raises_without_moving(indexed_paths, tmp_path):
    icon_a = _icon_id()
    icon_b = "I_" + "b" * 8
    first = _write(tmp_path, "f1.png", b"one")
    publish_create(
        indexed_paths, icon_id=icon_a,
        source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        staged_source=first,
    )
    second = _write(tmp_path, "f2.png", b"two")
    publish_create(
        indexed_paths, icon_id=icon_b,
        source_id=UPLOAD_SOURCE_ID,
        filename="b.png", content_hash="b" * 64,
        staged_source=second,
    )
    with pytest.raises(ValueError):
        publish_rename(indexed_paths, icon_id=icon_a, new_filename="b.png")
    rows = _icon_rows(indexed_paths)
    assert rows[0]["filename"] == "a.png"
    assert (indexed_paths.objects_dir / "a" / "a.png").read_bytes() == b"one"


def test_create_conflict_raises(indexed_paths, tmp_path):
    icon_a = _icon_id()
    first = _write(tmp_path, "f1.png", b"one")
    publish_create(
        indexed_paths, icon_id=icon_a,
        source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        staged_source=first,
    )
    icon_b = "I_" + "b" * 8
    second = _write(tmp_path, "f2.png", b"two")
    with pytest.raises(ValueError):
        publish_create(
            indexed_paths, icon_id=icon_b,
            source_id=UPLOAD_SOURCE_ID,
            filename="a.png", content_hash="b" * 64,
            staged_source=second,
        )


def test_recovery_discards_preparing(indexed_paths):
    job_id = begin_publish(indexed_paths, operation="create", target_icon_id=_icon_id())
    job_dir = indexed_paths.publish_dir / str(job_id)
    (job_dir / "staged").mkdir(parents=True)
    (job_dir / "staged" / "a.png").write_bytes(b"x")
    recover_pending_jobs(indexed_paths)
    assert not job_dir.exists()
    assert _journal_rows(indexed_paths) == []


def test_recovery_restores_publishing_overwrite(indexed_paths, tmp_path):
    icon_id = _icon_id()
    src = _write(tmp_path, "src.png", b"old")
    publish_create(
        indexed_paths, icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        staged_source=src,
    )
    # 模拟中断：journal 停在 publishing，live 已是新内容，backup 存旧内容
    job_id = begin_publish(indexed_paths, operation="overwrite", target_icon_id=icon_id)
    job_dir = indexed_paths.publish_dir / str(job_id)
    (job_dir / "backup").mkdir(parents=True)
    live = indexed_paths.objects_dir / "a" / "a.png"
    (job_dir / "backup" / "a.png").write_bytes(b"old")
    live.write_bytes(b"new")
    manifest = {
        "version": 1,
        "operation": "overwrite",
        "target_icon_id": icon_id,
        "filename": "a.png",
        "live": "objects/a/a.png",
        "backup": "backup/a.png",
    }
    sha = manifest_mod.write_manifest(job_dir, manifest)
    _set_phase(indexed_paths, job_id, "publishing", sha)
    recover_pending_jobs(indexed_paths)
    assert live.read_bytes() == b"old"
    row = _icon_rows(indexed_paths)[0]
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert row["content_hash"] == "a" * 64
    assert _journal_rows(indexed_paths) == []


def test_recovery_keeps_committed_and_cleans(indexed_paths, tmp_path):
    icon_id = _icon_id()
    src = _write(tmp_path, "src.png", b"keep")
    publish_create(
        indexed_paths, icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        staged_source=src,
    )
    job_id = begin_publish(indexed_paths, operation="overwrite", target_icon_id=icon_id)
    job_dir = indexed_paths.publish_dir / str(job_id)
    (job_dir / "staged").mkdir(parents=True)
    (job_dir / "staged" / "a.png").write_bytes(b"junk")
    sha = "a" * 64
    _set_phase(indexed_paths, job_id, "committed", sha)
    recover_pending_jobs(indexed_paths)
    assert not job_dir.exists()
    assert _journal_rows(indexed_paths) == []
    rows = _icon_rows(indexed_paths)
    assert rows[0]["filename"] == "a.png"
    assert (indexed_paths.objects_dir / "a" / "a.png").read_bytes() == b"keep"


def test_recovery_records_core_failure_on_missing_manifest(indexed_paths):
    job_id = begin_publish(indexed_paths, operation="create", target_icon_id=_icon_id())
    _set_phase(indexed_paths, job_id, "publishing", "a" * 64)
    recover_pending_jobs(indexed_paths)
    notifications.flush(indexed_paths)
    rows = _journal_rows(indexed_paths)
    assert len(rows) == 1
    assert rows[0]["phase"] == "publishing"
    conn = db.connect(indexed_paths)
    try:
        count = conn.execute(
            "SELECT count(*) FROM notification WHERE event_type = 'publish_recovery_failed'"
        ).fetchone()[0]
    finally:
        conn.close()
    assert count == 1


def test_single_writer_serializes_overwrite(indexed_paths, tmp_path):
    icon_id = _icon_id()
    first = _write(tmp_path, "first.png", b"first")
    publish_create(
        indexed_paths, icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        staged_source=first,
    )
    second = _write(tmp_path, "second.png", b"second")
    third = _write(tmp_path, "third.png", b"third")

    import threading

    errors = []

    def run(source, content_hash):
        try:
            publish_overwrite(
                indexed_paths, icon_id=icon_id, source_id=UPLOAD_SOURCE_ID,
                content_hash=content_hash, staged_source=source,
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [
        threading.Thread(target=run, args=(second, "b" * 64)),
        threading.Thread(target=run, args=(third, "c" * 64)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    rows = _icon_rows(indexed_paths)
    assert len(rows) == 1
    live = indexed_paths.objects_dir / "a" / "a.png"
    assert live.exists()
    assert _journal_rows(indexed_paths) == []
    # 最终内容为二者之一，不允许同时出现两份 live 文件
    assert live.read_bytes() in (b"second", b"third")


def test_transactions_retain_wal(indexed_paths):
    conn = db.connect(indexed_paths)
    try:
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    finally:
        conn.close()
    assert mode == "wal"
    assert transactions._WAL_CHECKPOINT_THRESHOLD == 64 * 1024 * 1024


# ---- A-005：在真实 Local Publish 各崩溃点注入，验证恢复收敛 ----

_CREATE_CRASH_POINTS = [
    fault.CHECKPOINT_JOURNAL_CREATED,
    fault.CHECKPOINT_MANIFEST_WRITTEN,
    fault.CHECKPOINT_STAGED_TO_LIVE,
    fault.CHECKPOINT_SQLITE_BEFORE_COMMIT,
    fault.CHECKPOINT_SQLITE_AFTER_COMMIT,
    fault.CHECKPOINT_CLEANUP_BEFORE_DELETE_JOURNAL,
]

_PUBLISH_COMMITTED_POINTS = {
    fault.CHECKPOINT_SQLITE_AFTER_COMMIT,
    fault.CHECKPOINT_CLEANUP_BEFORE_DELETE_JOURNAL,
}


@pytest.mark.parametrize("point", _CREATE_CRASH_POINTS)
def test_publish_create_crash_recovery(indexed_paths, tmp_path, crash, point):
    """A-005：在真实 publish_create 的各可达崩溃点注入，recover 后收敛。"""
    icon_id = _icon_id()
    src = _write(tmp_path, "src.png", b"new-content")
    crash.at(point)
    with pytest.raises(CrashInjected):
        publish_create(
            indexed_paths,
            icon_id=icon_id,
            source_id=UPLOAD_SOURCE_ID,
            filename="a.png",
            content_hash="a" * 64,
            staged_source=src,
        )
    crash.clear()
    assert recover_pending_jobs(indexed_paths) == 0
    assert _journal_rows(indexed_paths) == []
    rows = _icon_rows(indexed_paths)
    live = indexed_paths.objects_dir / "a" / "a.png"
    if point in _PUBLISH_COMMITTED_POINTS:
        assert len(rows) == 1
        assert rows[0]["icon_id"] == icon_id
        assert rows[0]["filename"] == "a.png"
        assert rows[0]["content_hash"] == "a" * 64
        assert rows[0]["source_id"] == UPLOAD_SOURCE_ID
        assert live.read_bytes() == b"new-content"
    else:
        assert rows == []
        assert not live.exists()


def test_publish_overwrite_crash_after_backup(indexed_paths, tmp_path, crash):
    """A-005：overwrite 在 live→backup 之后注入，恢复后回到旧内容。"""
    icon_id = _icon_id()
    old_src = _write(tmp_path, "old.png", b"old")
    publish_create(
        indexed_paths,
        icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename="a.png",
        content_hash="a" * 64,
        source_url="https://example.com/old",
        staged_source=old_src,
    )
    old_source_id = UPLOAD_SOURCE_ID
    old_source_url = "https://example.com/old"
    new_source_id = _create_secondary_source(indexed_paths)
    new_src = _write(tmp_path, "new.png", b"new")
    crash.at(fault.CHECKPOINT_LIVE_FILE_TO_BACKUP)
    with pytest.raises(CrashInjected):
        publish_overwrite(
            indexed_paths, icon_id=icon_id, source_id=new_source_id,
            content_hash="b" * 64, source_url="https://example.com/new",
            staged_source=new_src,
        )
    crash.clear()
    assert recover_pending_jobs(indexed_paths) == 0
    assert _journal_rows(indexed_paths) == []
    rows = _icon_rows(indexed_paths)
    assert len(rows) == 1
    assert rows[0]["source_id"] == old_source_id
    assert rows[0]["content_hash"] == "a" * 64
    assert rows[0]["source_url"] == old_source_url
    assert (indexed_paths.objects_dir / "a" / "a.png").read_bytes() == b"old"


@pytest.mark.parametrize(
    "point,committed",
    [
        (fault.CHECKPOINT_LIVE_FILE_TO_BACKUP, False),
        (fault.CHECKPOINT_STAGED_TO_LIVE, False),
        (fault.CHECKPOINT_SQLITE_BEFORE_COMMIT, False),
        (fault.CHECKPOINT_SQLITE_AFTER_COMMIT, True),
    ],
)
def test_publish_overwrite_rename_crash_recovery(
    indexed_paths, tmp_path, crash, point, committed
):
    """D-006：文件名、内容、hash、source_url、source_id 同属一次可恢复 Publish。"""
    icon_id = _icon_id()
    old_src = _write(tmp_path, "rename-old.png", b"old-content")
    publish_create(
        indexed_paths, icon_id=icon_id, source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        source_url="https://old.example/a.png", staged_source=old_src,
    )
    new_source_id = _create_secondary_source(indexed_paths)
    new_src = _write(tmp_path, "rename-new.png", b"new-content")
    old_live = indexed_paths.objects_dir / "a" / "a.png"
    new_live = indexed_paths.objects_dir / "a" / "b.png"

    crash.at(point)
    with pytest.raises(CrashInjected):
        publish_overwrite(
            indexed_paths, icon_id=icon_id, source_id=new_source_id,
            new_filename="b.png", content_hash="b" * 64,
            source_url="https://new.example/b.png", staged_source=new_src,
        )
    crash.clear()
    assert recover_pending_jobs(indexed_paths) == 0
    assert _journal_rows(indexed_paths) == []
    rows = _icon_rows(indexed_paths)
    assert len(rows) == 1
    if committed:
        assert rows[0]["filename"] == "b.png"
        assert rows[0]["source_id"] == new_source_id
        assert rows[0]["content_hash"] == "b" * 64
        assert rows[0]["source_url"] == "https://new.example/b.png"
        assert not old_live.exists()
        assert new_live.read_bytes() == b"new-content"
    else:
        assert rows[0]["filename"] == "a.png"
        assert rows[0]["source_id"] == UPLOAD_SOURCE_ID
        assert rows[0]["content_hash"] == "a" * 64
        assert rows[0]["source_url"] == "https://old.example/a.png"
        assert old_live.read_bytes() == b"old-content"
        assert not new_live.exists()


@pytest.mark.parametrize(
    "point",
    [fault.CHECKPOINT_STAGED_TO_LIVE, fault.CHECKPOINT_SQLITE_BEFORE_COMMIT],
)
def test_publish_overwrite_rename_recovery_when_original_is_missing(
    indexed_paths, tmp_path, crash, point
):
    """D-006：原图已丢失时，重命名替换失败不得留下新文件或提前改数据库。"""
    icon_id = _icon_id()
    old_src = _write(tmp_path, "missing-old.png", b"old-content")
    publish_create(
        indexed_paths, icon_id=icon_id, source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        source_url="https://old.example/a.png", staged_source=old_src,
    )
    old_live = indexed_paths.objects_dir / "a" / "a.png"
    old_live.unlink()
    new_live = indexed_paths.objects_dir / "a" / "b.png"
    new_source_id = _create_secondary_source(indexed_paths)
    new_src = _write(tmp_path, "missing-new.png", b"new-content")

    crash.at(point)
    with pytest.raises(CrashInjected):
        publish_overwrite(
            indexed_paths, icon_id=icon_id, source_id=new_source_id,
            new_filename="b.png", content_hash="b" * 64,
            source_url="https://new.example/b.png", staged_source=new_src,
        )
    crash.clear()
    assert recover_pending_jobs(indexed_paths) == 0
    assert _journal_rows(indexed_paths) == []
    rows = _icon_rows(indexed_paths)
    assert len(rows) == 1
    assert rows[0]["filename"] == "a.png"
    assert rows[0]["source_id"] == UPLOAD_SOURCE_ID
    assert rows[0]["content_hash"] == "a" * 64
    assert rows[0]["source_url"] == "https://old.example/a.png"
    assert not old_live.exists()
    assert not new_live.exists()


def test_publish_overwrite_rename_rejects_unknown_target_file(
    indexed_paths, tmp_path
):
    """D-006：目标路径存在未登记文件时拒绝替换，不覆盖未知数据。"""
    icon_id = _icon_id()
    old_src = _write(tmp_path, "collision-old.png", b"old-content")
    publish_create(
        indexed_paths, icon_id=icon_id, source_id=UPLOAD_SOURCE_ID,
        filename="a.png", content_hash="a" * 64,
        staged_source=old_src,
    )
    target = indexed_paths.objects_dir / "a" / "b.png"
    target.write_bytes(b"unknown-data")
    staged = _write(tmp_path, "collision-new.png", b"new-content")
    with pytest.raises(ValueError, match="目标文件已存在"):
        publish_overwrite(
            indexed_paths, icon_id=icon_id, source_id=UPLOAD_SOURCE_ID,
            new_filename="b.png", content_hash="b" * 64,
            staged_source=staged,
        )
    row = _icon_rows(indexed_paths)[0]
    assert row["filename"] == "a.png"
    assert row["source_id"] == UPLOAD_SOURCE_ID
    assert (indexed_paths.objects_dir / "a" / "a.png").read_bytes() == b"old-content"
    assert target.read_bytes() == b"unknown-data"
    assert staged.read_bytes() == b"new-content"
    assert _journal_rows(indexed_paths) == []

