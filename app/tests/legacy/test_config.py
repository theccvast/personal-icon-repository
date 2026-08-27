from pathlib import Path

from icon_library.config import DEFAULT_SITE_NAME, build_paths, read_site_name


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


def test_read_site_name_defaults_to_english(monkeypatch):
    monkeypatch.delenv("ICON_REPOSITORY_SITE_NAME", raising=False)
    assert read_site_name() == DEFAULT_SITE_NAME


def test_read_site_name_uses_env_and_strips_whitespace(monkeypatch):
    monkeypatch.setenv("ICON_REPOSITORY_SITE_NAME", "  个人图标库  ")
    assert read_site_name() == "个人图标库"


def test_read_site_name_blank_env_falls_back_to_default(monkeypatch):
    monkeypatch.setenv("ICON_REPOSITORY_SITE_NAME", "   ")
    assert read_site_name() == DEFAULT_SITE_NAME
