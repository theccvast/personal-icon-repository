import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional


DEFAULT_TITLE = "HD-Icons 本地图标库"
UPSTREAM_SOURCE = "https://github.com/xushier/HD-Icons.git"


@dataclass(frozen=True)
class AppPaths:
    icons_dir: Path
    libraries_dir: Path
    libraries_file: Path
    upstream_dir: Path
    upload_dir: Path
    thumbnails_dir: Path
    settings_file: Path
    library_state_dir: Path


def build_paths(application_root=None):
    root = Path.cwd() if application_root is None else Path(application_root)
    icons_dir = root / "icons"
    libraries_dir = icons_dir / "libraries"
    return AppPaths(
        icons_dir=icons_dir,
        libraries_dir=libraries_dir,
        libraries_file=icons_dir / ".libraries.json",
        upstream_dir=libraries_dir / "hd-icons",
        upload_dir=icons_dir / "upload",
        thumbnails_dir=icons_dir / "thumbnails",
        settings_file=icons_dir / ".hd-icons-settings.json",
        library_state_dir=icons_dir / ".state" / "libraries",
    )


def application_title(environment: Optional[Mapping[str, str]] = None):
    values = os.environ if environment is None else environment
    return values.get("TITLE", "").strip() or DEFAULT_TITLE
