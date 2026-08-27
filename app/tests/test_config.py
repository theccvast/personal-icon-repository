"""B-001：验证 AppPaths 2.0 目录模型。"""

from icon_library.config import build_paths


def test_2_0_paths_resolved(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    assert paths.config_dir == tmp_path / "config"
    assert paths.icons_dir == tmp_path / "icons"
    assert paths.database == tmp_path / "config" / "icon-library.sqlite3"
    assert paths.objects_dir == tmp_path / "icons" / "objects"
    assert paths.thumbnails_dir == tmp_path / "icons" / "thumbnails"
    assert paths.publish_dir == tmp_path / "icons" / ".publish"


def test_2_0_paths_drop_old_dirs(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    assert not hasattr(paths, "upload_dir")
    assert not hasattr(paths, "libraries_dir")
    assert not hasattr(paths, "sync_publish_dir")


def test_ensure_dirs_creates_2_0_persistent_dirs(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    paths.ensure_dirs()
    for directory in (
        paths.config_dir,
        paths.icons_dir,
        paths.objects_dir,
        paths.thumbnails_dir,
        paths.publish_dir,
    ):
        assert directory.is_dir()


def test_ensure_dirs_does_not_create_old_dirs(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    paths.ensure_dirs()
    assert not (paths.icons_dir / "upload").exists()
    assert not (paths.icons_dir / "libraries").exists()
    assert not (paths.icons_dir / ".sync-publish").exists()
