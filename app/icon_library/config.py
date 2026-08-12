import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppPaths:
    """新架构运行目录模型（PRD 9 章）。"""

    config_dir: Path
    icons_dir: Path

    @property
    def database(self) -> Path:
        return self.config_dir / "icon-library.sqlite3"

    @property
    def upload_dir(self) -> Path:
        return self.icons_dir / "upload"

    @property
    def libraries_dir(self) -> Path:
        return self.icons_dir / "libraries"

    @property
    def thumbnails_dir(self) -> Path:
        return self.icons_dir / "thumbnails"

    @property
    def sync_publish_dir(self) -> Path:
        return self.icons_dir / ".sync-publish"

    def ensure_dirs(self) -> None:
        for directory in (
            self.config_dir,
            self.upload_dir,
            self.libraries_dir,
            self.thumbnails_dir,
            self.sync_publish_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)


def build_paths(config_dir=None, icons_dir=None) -> AppPaths:
    resolved_config = Path(
        config_dir or os.environ.get("ICON_REPOSITORY_CONFIG_DIR", "/app/config")
    )
    resolved_icons = Path(
        icons_dir or os.environ.get("ICON_REPOSITORY_ICONS_DIR", "/app/icons")
    )
    return AppPaths(config_dir=resolved_config, icons_dir=resolved_icons)


SITE_NAME_ENV = "ICON_REPOSITORY_SITE_NAME"
DEFAULT_SITE_NAME = "Personal Icon Repository"


def read_site_name() -> str:
    """读取站点名称环境变量；未配置或仅空白时返回默认英文名。"""
    value = os.environ.get(SITE_NAME_ENV, "")
    value = value.strip() if value else ""
    return value or DEFAULT_SITE_NAME
