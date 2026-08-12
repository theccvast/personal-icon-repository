"""发布与恢复（PRD 8.5.3、11.8）。"""

import json

import pytest

from icon_library import db
from icon_library.sync import publish
from icon_library.transactions import transaction

from .support import insert_git_library, make_paths


def manifest_ops(job_dir, ops, created_directories=()):
    manifest = {
        "version": 1,
        "library_id": "L_aaaaaaaa",
        "operation_kind": "incremental",
        "old_remote_revision": "a" * 40,
        "new_remote_revision": "b" * 40,
        "created_directories": list(created_directories),
        "operations": ops,
    }
    publish.write_manifest(job_dir, manifest)
    return manifest


def test_write_load_manifest(tmp_path):
    paths = make_paths(tmp_path)
    job_id = 1
    job_dir = paths.sync_publish_dir / str(job_id)
    manifest = {
        "version": 1,
        "library_id": "L_aaaaaaaa",
        "operation_kind": "initial",
        "old_remote_revision": None,
        "new_remote_revision": "b" * 40,
        "created_directories": ["libraries/lib"],
        "operations": [{"action": "create", "live": "libraries/lib/a.png"}],
    }
    sha = publish.write_manifest(job_dir, manifest)
    assert len(sha) == 64
    loaded = publish.load_manifest(job_dir)
    assert loaded["new_remote_revision"] == "b" * 40
    assert (job_dir / publish.MANIFEST_NAME).is_file()


def test_apply_and_recover_replace(tmp_path):
    paths = make_paths(tmp_path)
    job_dir = paths.sync_publish_dir / "1"
    live_dir = paths.icons_dir / "libraries/lib"
    live_dir.mkdir(parents=True)
    (live_dir / "a.png").write_bytes(b"old")
    (job_dir / "staged/libraries/lib").mkdir(parents=True)
    (job_dir / "staged/libraries/lib/a.png").write_bytes(b"new")

    manifest = manifest_ops(
        job_dir,
        [
            {
                "action": "replace",
                "live": "libraries/lib/a.png",
                "staged": "staged/libraries/lib/a.png",
                "backup": "backup/libraries/lib/a.png",
            }
        ],
        created_directories=["libraries/lib"],
    )
    publish.apply_manifest(paths, 1, manifest)
    assert (live_dir / "a.png").read_bytes() == b"new"
    assert (job_dir / "backup/libraries/lib/a.png").read_bytes() == b"old"

    publish.recover_manifest(paths, 1, manifest)
    assert (live_dir / "a.png").read_bytes() == b"old"


def test_apply_remove_moves_to_backup(tmp_path):
    paths = make_paths(tmp_path)
    job_dir = paths.sync_publish_dir / "1"
    live_dir = paths.icons_dir / "libraries/lib"
    live_dir.mkdir(parents=True)
    (live_dir / "a.png").write_bytes(b"old")
    manifest = manifest_ops(
        job_dir,
        [{"action": "remove", "live": "libraries/lib/a.png", "backup": "backup/libraries/lib/a.png"}],
    )
    publish.apply_manifest(paths, 1, manifest)
    assert not (live_dir / "a.png").exists()
    assert (job_dir / "backup/libraries/lib/a.png").read_bytes() == b"old"
    publish.recover_manifest(paths, 1, manifest)
    assert (live_dir / "a.png").read_bytes() == b"old"


def test_recover_initial_create_removes_files(tmp_path):
    paths = make_paths(tmp_path)
    job_dir = paths.sync_publish_dir / "1"
    live_dir = paths.icons_dir / "libraries/lib"
    live_dir.mkdir(parents=True)
    (live_dir / "a.png").write_bytes(b"new")
    manifest = manifest_ops(
        job_dir,
        [{"action": "create", "live": "libraries/lib/a.png"}],
        created_directories=["libraries/lib"],
    )
    publish.recover_manifest(paths, 1, manifest)
    assert not (live_dir / "a.png").exists()
    assert not live_dir.exists()  # created_directories 被清理


def test_recover_pending_jobs_new_revision_keeps_files(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, revision="b" * 40)
    job_dir = paths.sync_publish_dir / "1"
    live_dir = paths.icons_dir / "libraries/lib"
    live_dir.mkdir(parents=True)
    (live_dir / "a.png").write_bytes(b"new")
    manifest = manifest_ops(
        job_dir,
        [{"action": "create", "live": "libraries/lib/a.png"}],
        created_directories=["libraries/lib"],
    )
    with transaction(paths) as conn:
        publish.begin_journal(
            conn, operation_kind="incremental", target_library_id="L_aaaaaaaa",
            old_remote_revision="a" * 40, new_remote_revision="b" * 40,
        )
        conn.execute(
            "UPDATE sync_publish_journal SET phase='publishing', manifest_sha256=?"
            " WHERE id=1",
            (manifest_sha := publish.write_manifest(job_dir, manifest),),
        )
    failures = publish.recover_pending_jobs(paths)
    assert failures == {}
    assert (live_dir / "a.png").read_bytes() == b"new"
    assert not job_dir.exists()
    conn = db.connect(paths)
    assert conn.execute("SELECT COUNT(*) c FROM sync_publish_journal").fetchone()["c"] == 0
    conn.close()


def test_recover_pending_jobs_old_revision_restores(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, revision="a" * 40)
    job_dir = paths.sync_publish_dir / "1"
    live_dir = paths.icons_dir / "libraries/lib"
    live_dir.mkdir(parents=True)
    (job_dir / "backup/libraries/lib").mkdir(parents=True)
    (job_dir / "backup/libraries/lib/a.png").write_bytes(b"old")
    (live_dir / "a.png").write_bytes(b"new")
    manifest = manifest_ops(
        job_dir,
        [
            {
                "action": "replace",
                "live": "libraries/lib/a.png",
                "staged": "staged/libraries/lib/a.png",
                "backup": "backup/libraries/lib/a.png",
            }
        ],
        created_directories=["libraries/lib"],
    )
    with transaction(paths) as conn:
        publish.begin_journal(
            conn, operation_kind="incremental", target_library_id="L_aaaaaaaa",
            old_remote_revision="a" * 40, new_remote_revision="b" * 40,
        )
        conn.execute(
            "UPDATE sync_publish_journal SET phase='publishing', manifest_sha256=?"
            " WHERE id=1",
            (publish.write_manifest(job_dir, manifest),),
        )
    failures = publish.recover_pending_jobs(paths)
    assert failures == {}
    assert (live_dir / "a.png").read_bytes() == b"old"


def test_recover_pending_jobs_initial_interrupted_deletes(tmp_path):
    paths = make_paths(tmp_path)
    job_dir = paths.sync_publish_dir / "1"
    live_dir = paths.icons_dir / "libraries/lib"
    live_dir.mkdir(parents=True)
    (live_dir / "a.png").write_bytes(b"new")
    manifest = manifest_ops(
        job_dir,
        [{"action": "create", "live": "libraries/lib/a.png"}],
        created_directories=["libraries/lib"],
    )
    with transaction(paths) as conn:
        publish.begin_journal(
            conn, operation_kind="initial", target_library_id="L_bbbbbbbb",
            old_remote_revision=None, new_remote_revision="b" * 40,
        )
        conn.execute(
            "UPDATE sync_publish_journal SET phase='publishing', manifest_sha256=?"
            " WHERE id=1",
            (publish.write_manifest(job_dir, manifest),),
        )
    failures = publish.recover_pending_jobs(paths)
    assert failures == {}
    assert not (live_dir / "a.png").exists()
    conn = db.connect(paths)
    assert conn.execute("SELECT COUNT(*) c FROM sync_publish_journal").fetchone()["c"] == 0
    conn.close()


def test_recover_failure_reports_core_error(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths, revision="a" * 40)
    job_dir = paths.sync_publish_dir / "1"
    live_dir = paths.icons_dir / "libraries/lib"
    live_dir.mkdir(parents=True)
    (live_dir / "a.png").write_bytes(b"new")
    # backup 缺失 → 恢复失败（manifest 声称有 backup）
    manifest = manifest_ops(
        job_dir,
        [
            {
                "action": "replace",
                "live": "libraries/lib/a.png",
                "staged": "staged/libraries/lib/a.png",
                "backup": "backup/libraries/lib/a.png",
            }
        ],
    )
    with transaction(paths) as conn:
        publish.begin_journal(
            conn, operation_kind="incremental", target_library_id="L_aaaaaaaa",
            old_remote_revision="a" * 40, new_remote_revision="b" * 40,
        )
        conn.execute(
            "UPDATE sync_publish_journal SET phase='publishing', manifest_sha256=?"
            " WHERE id=1",
            (publish.write_manifest(job_dir, manifest),),
        )
    failures = publish.recover_pending_jobs(paths)
    assert "L_aaaaaaaa" in failures
    conn = db.connect(paths)
    notification = conn.execute(
        "SELECT kind, library_id FROM notification ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert notification["kind"] == "core_error"
    assert notification["library_id"] == "L_aaaaaaaa"
    conn.close()
