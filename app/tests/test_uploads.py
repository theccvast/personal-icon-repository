import io

import pytest
from werkzeug.datastructures import FileStorage

from icon_library import db, errors, schema, thumbnails, uploads
from icon_library.config import build_paths

from .support import gif_bytes, png_bytes, svg_bytes, write_upload_file


def make_paths(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    schema.initialize(paths)
    return paths


def storage(content, filename):
    return FileStorage(stream=io.BytesIO(content), filename=filename)


def upload_row(conn, name):
    return conn.execute(
        "SELECT i.icon_id, i.original_name, i.display_name, i.content_hash,"
        " i.source_status, i.user_status, l.local_path"
        " FROM icon i JOIN icon_location l"
        "   ON l.icon_id = i.icon_id AND l.library_id = i.library_id"
        " WHERE l.library_id = 'upload' AND l.local_path = ?",
        (name,),
    ).fetchone()


def test_create_upload_icon(tmp_path):
    paths = make_paths(tmp_path)
    results = uploads.process_upload(paths, [storage(png_bytes(), "docker.png")])
    assert results == [{"icon_id": results[0]["icon_id"], "display_name": "docker.png", "overwritten": False}]
    icon_id = results[0]["icon_id"]
    assert icon_id.startswith("I_")
    assert (paths.upload_dir / "docker.png").is_file()
    assert thumbnails.thumbnail_path(paths, icon_id).is_file()
    with db.connect(paths) as conn:
        row = upload_row(conn, "docker.png")
    assert row["icon_id"] == icon_id
    assert row["original_name"] == row["display_name"] == "docker.png"
    assert row["source_status"] == row["user_status"] == "alive"
    assert len(row["content_hash"]) == 64


def test_upload_keeps_flat_filename(tmp_path):
    paths = make_paths(tmp_path)
    results = uploads.process_upload(
        paths, [FileStorage(stream=io.BytesIO(png_bytes()), filename="sub/dir/docker.png")]
    )
    assert results[0]["display_name"] == "docker.png"
    assert (paths.upload_dir / "docker.png").is_file()
    assert not (paths.upload_dir / "sub").exists()


def test_single_overwrite_requires_confirmation(tmp_path):
    paths = make_paths(tmp_path)
    uploads.process_upload(paths, [storage(png_bytes(color=(1, 1, 1, 255)), "a.png")])
    with pytest.raises(errors.ApiError) as excinfo:
        uploads.process_upload(paths, [storage(png_bytes(color=(2, 2, 2, 255)), "a.png")])
    assert excinfo.value.status_code == 409
    assert excinfo.value.code == "conflict_name_exists"
    assert excinfo.value.details == {"names": ["a.png"]}


def test_single_overwrite_keeps_icon_id_and_updates_hash(tmp_path):
    paths = make_paths(tmp_path)
    first = uploads.process_upload(paths, [storage(png_bytes(color=(1, 1, 1, 255)), "a.png")])
    with db.connect(paths) as conn:
        before_hash = upload_row(conn, "a.png")["content_hash"]
    second = uploads.process_upload(
        paths, [storage(png_bytes(color=(2, 2, 2, 255)), "a.png")], confirm_overwrite=True
    )
    assert second[0]["overwritten"] is True
    assert second[0]["icon_id"] == first[0]["icon_id"]
    assert second[0]["display_name"] == "a.png"
    with db.connect(paths) as conn:
        row = upload_row(conn, "a.png")
    assert row["icon_id"] == first[0]["icon_id"]
    assert row["original_name"] == row["display_name"] == "a.png"
    assert row["content_hash"] != before_hash
    assert thumbnails.thumbnail_path(paths, row["icon_id"]).is_file()


def test_batch_conflict_rejects_whole_batch(tmp_path):
    paths = make_paths(tmp_path)
    uploads.process_upload(paths, [storage(png_bytes(), "a.png")])
    with pytest.raises(errors.ApiError) as excinfo:
        uploads.process_upload(
            paths,
            [storage(png_bytes(), "a.png"), storage(png_bytes(), "b.png")],
            confirm_overwrite=True,
        )
    assert excinfo.value.status_code == 409
    assert excinfo.value.code == "conflict_name_exists"
    assert not (paths.upload_dir / "b.png").exists()


def test_batch_internal_duplicate_always_rejected(tmp_path):
    paths = make_paths(tmp_path)
    with pytest.raises(errors.ApiError) as excinfo:
        uploads.process_upload(
            paths,
            [storage(png_bytes(), "a.png"), storage(png_bytes(), "a.png")],
            confirm_overwrite=True,
        )
    assert excinfo.value.status_code == 409
    assert excinfo.value.code == "duplicate_name_in_batch"
    assert not paths.upload_dir.exists() or list(paths.upload_dir.iterdir()) == []


def test_batch_too_many_files_rejected(tmp_path):
    paths = make_paths(tmp_path)
    files = [storage(png_bytes(), f"{index}.png") for index in range(101)]
    with pytest.raises(errors.ApiError) as excinfo:
        uploads.process_upload(paths, files)
    assert excinfo.value.status_code == 400
    assert excinfo.value.code == "too_many_files"


def test_file_too_large_rejected_413(tmp_path):
    paths = make_paths(tmp_path)
    with pytest.raises(errors.ApiError) as excinfo:
        uploads.process_upload(
            paths, [storage(b"\x00" * (10 * 1024 * 1024 + 1), "big.png")]
        )
    assert excinfo.value.status_code == 413
    assert excinfo.value.code == "file_too_large"
    assert list(paths.upload_dir.iterdir()) == []


def test_invalid_format_rejected(tmp_path):
    paths = make_paths(tmp_path)
    with pytest.raises(errors.ApiError) as excinfo:
        uploads.process_upload(paths, [storage(b"hello", "note.txt")])
    assert excinfo.value.status_code == 400
    assert excinfo.value.code == "invalid_format"


def test_content_mismatch_no_longer_rejected(tmp_path):
    paths = make_paths(tmp_path)
    results = uploads.process_upload(paths, [storage(b"plain text", "fake.png")])
    assert results == [{"icon_id": results[0]["icon_id"], "display_name": "fake.png", "overwritten": False}]
    assert (paths.upload_dir / "fake.png").is_file()


def test_batch_validation_errors_are_aggregated(tmp_path):
    paths = make_paths(tmp_path)
    oversized = storage(b"\x00" * (10 * 1024 * 1024 + 1), "big.png")
    with pytest.raises(errors.ApiError) as excinfo:
        uploads.process_upload(
            paths,
            [storage(b"hello", "note.txt"), oversized, storage(png_bytes(), "ok.png")],
        )
    assert excinfo.value.status_code == 400
    assert excinfo.value.code == "upload_validation_failed"
    assert [item["code"] for item in excinfo.value.details["errors"]] == [
        "invalid_format",
        "file_too_large",
    ]
    assert list(paths.upload_dir.iterdir()) == []


def test_name_conflict_prechecked_before_content(tmp_path):
    paths = make_paths(tmp_path)
    uploads.process_upload(paths, [storage(png_bytes(), "a.png")])
    with pytest.raises(errors.ApiError) as excinfo:
        uploads.process_upload(paths, [storage(b"plain text", "a.png")])
    assert excinfo.value.status_code == 409
    assert excinfo.value.code == "conflict_name_exists"


def test_batch_internal_duplicate_prechecked_before_content(tmp_path):
    paths = make_paths(tmp_path)
    with pytest.raises(errors.ApiError) as excinfo:
        uploads.process_upload(
            paths,
            [storage(b"plain text", "a.png"), storage(b"plain text", "a.png")],
        )
    assert excinfo.value.status_code == 409
    assert excinfo.value.code == "duplicate_name_in_batch"
    assert not paths.upload_dir.exists() or list(paths.upload_dir.iterdir()) == []


def test_empty_upload_rejected(tmp_path):
    paths = make_paths(tmp_path)
    with pytest.raises(errors.ApiError) as excinfo:
        uploads.process_upload(paths, [])
    assert excinfo.value.status_code == 400
    assert excinfo.value.code == "empty_upload"


def test_multiple_formats_accepted(tmp_path):
    paths = make_paths(tmp_path)
    results = uploads.process_upload(
        paths,
        [
            storage(png_bytes(), "a.png"),
            storage(gif_bytes(), "b.gif"),
            storage(svg_bytes(), "c.svg"),
        ],
    )
    assert len(results) == 3
    assert {item["display_name"] for item in results} == {"a.png", "b.gif", "c.svg"}


def test_delete_upload_icon_removes_everything(tmp_path):
    paths = make_paths(tmp_path)
    icon_id = uploads.process_upload(paths, [storage(png_bytes(), "a.png")])[0]["icon_id"]
    assert (paths.upload_dir / "a.png").is_file()
    assert thumbnails.thumbnail_path(paths, icon_id).is_file()
    uploads.delete_upload_icon(paths, icon_id)
    assert not (paths.upload_dir / "a.png").exists()
    assert not thumbnails.thumbnail_path(paths, icon_id).exists()
    with db.connect(paths) as conn:
        assert conn.execute("SELECT 1 FROM icon WHERE icon_id = ?", (icon_id,)).fetchone() is None
        assert conn.execute("SELECT 1 FROM icon_location WHERE icon_id = ?", (icon_id,)).fetchone() is None


def test_delete_unknown_icon_404(tmp_path):
    paths = make_paths(tmp_path)
    with pytest.raises(errors.ApiError) as excinfo:
        uploads.delete_upload_icon(paths, "I_00000000")
    assert excinfo.value.status_code == 404
    assert excinfo.value.code == "icon_not_found"


def test_scan_reports_differences(tmp_path):
    paths = make_paths(tmp_path)
    uploads.process_upload(paths, [storage(png_bytes(color=(1, 1, 1, 255)), "keep.png")])
    uploads.process_upload(paths, [storage(png_bytes(color=(2, 2, 2, 255)), "old.png")])
    write_upload_file(paths, "old.png", png_bytes(color=(3, 3, 3, 255)))
    write_upload_file(paths, "new.png", png_bytes())
    write_upload_file(paths, "bad.txt", b"not an icon")
    write_upload_file(paths, "fake.png", b"plain text")
    (paths.upload_dir / "subdir").mkdir()
    secret = paths.upload_dir / "secret.png"
    secret.write_bytes(b"\x00" * 16)
    secret.chmod(0)

    report = uploads.scan_upload_dir(paths)
    assert report["modified"] == ["old.png"]
    assert report["missing"] == []
    assert report["invalid_format"] == ["bad.txt"]
    assert report["new"] == ["fake.png", "new.png"]
    assert report["subdirectories"] == ["subdir"]
    assert report["unreadable"] == ["secret.png"]


def test_scan_reports_missing_file(tmp_path):
    paths = make_paths(tmp_path)
    icon_id = uploads.process_upload(paths, [storage(png_bytes(), "gone.png")])[0]["icon_id"]
    (paths.upload_dir / "gone.png").unlink()
    report = uploads.scan_upload_dir(paths)
    assert report["missing"] == ["gone.png"]
    assert report["new"] == []
    assert uploads.get_icon(paths, icon_id) is not None


def test_find_upload_duplicates_groups_hash_and_format(tmp_path):
    paths = make_paths(tmp_path)
    uploads.process_upload(
        paths, [storage(png_bytes(), "a.png"), storage(png_bytes(), "b.png")]
    )
    candidates = uploads.find_upload_duplicates(paths)
    assert len(candidates) == 1
    assert candidates[0]["format"] == "png"
    assert [icon["display_name"] for icon in candidates[0]["icons"]] == ["a.png", "b.png"]


def test_find_upload_duplicates_requires_same_hash_and_format(tmp_path):
    paths = make_paths(tmp_path)
    uploads.process_upload(
        paths,
        [
            storage(png_bytes(color=(1, 1, 1, 255)), "a.png"),
            storage(png_bytes(color=(2, 2, 2, 255)), "b.png"),
            storage(svg_bytes(), "c.svg"),
        ],
    )
    assert uploads.find_upload_duplicates(paths) == []


def test_apply_creates_modifies_deletes(tmp_path):
    paths = make_paths(tmp_path)
    uploads.process_upload(paths, [storage(png_bytes(color=(1, 1, 1, 255)), "old.png")])
    gone_icon_id = uploads.process_upload(
        paths, [storage(png_bytes(color=(2, 2, 2, 255)), "gone.png")]
    )[0]["icon_id"]
    write_upload_file(paths, "old.png", png_bytes(color=(3, 3, 3, 255)))
    write_upload_file(paths, "new.png", png_bytes(color=(4, 4, 4, 255)))
    (paths.upload_dir / "gone.png").unlink()

    report = uploads.scan_upload_dir(paths)
    applied = uploads.apply_upload_dir_check(paths, report)
    assert applied["created"] == [{"icon_id": applied["created"][0]["icon_id"], "display_name": "new.png"}]
    assert applied["modified"] == [{"icon_id": applied["modified"][0]["icon_id"], "display_name": "old.png"}]
    assert applied["deleted"] == [{"icon_id": gone_icon_id, "display_name": "gone.png"}]

    with db.connect(paths) as conn:
        assert upload_row(conn, "new.png") is not None
        old_row = upload_row(conn, "old.png")
        assert upload_row(conn, "gone.png") is None
    assert thumbnails.thumbnail_path(paths, applied["created"][0]["icon_id"]).is_file()
    assert thumbnails.thumbnail_path(paths, old_row["icon_id"]).is_file()
    assert not thumbnails.thumbnail_path(paths, gone_icon_id).exists()
    assert not (paths.upload_dir / "gone.png").exists()


def test_check_does_not_write_sync_record(tmp_path):
    paths = make_paths(tmp_path)
    write_upload_file(paths, "new.png", png_bytes())
    report = uploads.scan_upload_dir(paths)
    uploads.apply_upload_dir_check(paths, report)
    with db.connect(paths) as conn:
        assert conn.execute("SELECT 1 FROM sync_record").fetchone() is None
        upload_row_value = conn.execute(
            "SELECT last_sync_attempt_at FROM library WHERE library_id = 'upload'"
        ).fetchone()[0]
    assert upload_row_value is None
