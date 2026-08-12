from pathlib import Path

from icon_library.config import build_paths


def test_build_paths_defaults(monkeypatch):
    monkeypatch.delenv("ICON_REPOSITORY_CONFIG_DIR", raising=False)
    monkeypatch.delenv("ICON_REPOSITORY_ICONS_DIR", raising=False)
    paths = build_paths()
    assert paths.config_dir == Path("/app/config")
    assert paths.icons_dir == Path("/app/icons")
    assert paths.database == Path("/app/config/icon-library.sqlite3")
    assert paths.upload_dir == Path("/app/icons/upload")
    assert paths.libraries_dir == Path("/app/icons/libraries")
    assert paths.thumbnails_dir == Path("/app/icons/thumbnails")
    assert paths.sync_publish_dir == Path("/app/icons/.sync-publish")


def test_build_paths_explicit(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    assert paths.database == tmp_path / "config" / "icon-library.sqlite3"
    assert paths.upload_dir == tmp_path / "icons" / "upload"
    assert paths.icons_dir == tmp_path / "icons"


def test_ensure_dirs_creates_runtime_dirs(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    paths.ensure_dirs()
    assert paths.config_dir.is_dir()
    assert paths.upload_dir.is_dir()
    assert paths.libraries_dir.is_dir()
    assert paths.thumbnails_dir.is_dir()
    assert paths.sync_publish_dir.is_dir()
