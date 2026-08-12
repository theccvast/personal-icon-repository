import logging
import threading
from dataclasses import dataclass
from pathlib import Path

from flask import Flask

from icon_library.catalog import assets as catalog_assets
from icon_library.catalog import routes as catalog_routes
from icon_library.catalog.exclusions import IconExclusionStore
from icon_library.catalog.query import count_icons_in
from icon_library.catalog.thumbnails import (
    generate_library_thumbnails,
    library_thumbnail_path,
)
from icon_library.config import UPSTREAM_SOURCE, AppPaths, application_title, build_paths
from icon_library.custom_icons import routes as custom_icon_routes
from icon_library.libraries import manager
from icon_library.libraries import routes as library_routes
from icon_library.libraries.upstream import routes as upstream_routes
from icon_library.libraries.upstream.sync import UpstreamSync
from icon_library.libraries.registry import load_registry, save_manifest
from icon_library.settings import routes as settings_routes
from icon_library.settings.store import SettingsStore
from icon_library.web import pages


@dataclass
class ApplicationRuntime:
    paths: AppPaths
    settings: SettingsStore
    registry_lock: threading.Lock
    upstream_sync: UpstreamSync
    exclusions: IconExclusionStore


class SuccessfulAssetRequestFilter(logging.Filter):
    quiet_paths = (
        "/api/libraries",
        "/api/upstream-icons/status",
        "/icons/",
        "/l/",
        "/t/l/",
        "/t/u/",
        "/u/",
        "/static/",
    )

    def filter(self, record):
        message = record.getMessage()
        if '"GET ' not in message or not (
            " 200 " in message or " 304 " in message
        ):
            return True
        return not any(f'"GET {path}' in message for path in self.quiet_paths)


def create_app(application_root=None):
    paths = build_paths(application_root)
    package_root = Path(__file__).resolve().parent
    app = Flask(
        __name__,
        static_folder=None,
        template_folder=str(package_root / "templates"),
    )
    app.logger.setLevel(logging.INFO)

    registry_lock = threading.Lock()
    settings = SettingsStore(
        paths.icons_dir,
        paths.settings_file,
        logger=app.logger,
    )
    exclusions = IconExclusionStore(paths.library_state_dir)

    def load_libraries():
        return load_registry(paths.libraries_file)

    def resolve_library_path(library):
        return manager.library_path(paths.libraries_dir, library)

    def valid_library(library):
        return manager.valid_library(paths.libraries_dir, library)

    def find_library(library_id, libraries=None):
        return manager.find_library(
            library_id,
            libraries if libraries is not None else load_libraries(),
        )

    def upstream_library(libraries=None):
        return manager.find_upstream_library(
            libraries if libraries is not None else load_libraries(),
            UPSTREAM_SOURCE,
        )

    def current_libraries():
        with registry_lock:
            return manager.current_libraries(
                paths.libraries_file,
                paths.libraries_dir,
            )

    def ensure_upstream_library():
        with registry_lock:
            return manager.ensure_upstream_library(
                paths.libraries_file,
                paths.libraries_dir,
                UPSTREAM_SOURCE,
            )

    def upstream_library_path():
        library = upstream_library(current_libraries())
        return resolve_library_path(library) if library else paths.upstream_dir

    upstream_sync = UpstreamSync(
        libraries_dir=lambda: paths.libraries_dir,
        thumbnails_dir=lambda: paths.thumbnails_dir,
        upstream_source=UPSTREAM_SOURCE,
        is_enabled=settings.is_upstream_sync_enabled,
        ensure_library=ensure_upstream_library,
        resolve_library_path=resolve_library_path,
        upstream_library_path=upstream_library_path,
        count_icons=count_icons_in,
        thumbnail_path=library_thumbnail_path,
        generate_thumbnails=generate_library_thumbnails,
        save_manifest=save_manifest,
        logger=app.logger,
    )
    runtime = ApplicationRuntime(
        paths=paths,
        settings=settings,
        registry_lock=registry_lock,
        upstream_sync=upstream_sync,
        exclusions=exclusions,
    )
    app.extensions["icon_library"] = runtime

    pages.register_routes(app, application_title)
    catalog_assets.register_routes(
        app,
        paths=paths,
        static_directory=package_root / "static",
        find_library=find_library,
        valid_library=valid_library,
        resolve_library_path=resolve_library_path,
        exclusions=exclusions,
    )
    catalog_routes.register_routes(
        app,
        paths=paths,
        current_libraries=current_libraries,
        resolve_library_path=resolve_library_path,
        find_library=find_library,
        valid_library=valid_library,
        exclusions=exclusions,
    )
    custom_icon_routes.register_routes(app, paths=paths)
    settings_routes.register_routes(
        app,
        settings=settings,
        upstream_sync=upstream_sync,
    )
    library_routes.register_routes(
        app,
        paths=paths,
        registry_lock=registry_lock,
        upstream_source=UPSTREAM_SOURCE,
        settings=settings,
        upstream_sync=upstream_sync,
        load_libraries=load_libraries,
        current_libraries=current_libraries,
        find_library=find_library,
        valid_library=valid_library,
        resolve_library_path=resolve_library_path,
        exclusions=exclusions,
    )
    upstream_routes.register_routes(
        app,
        paths=paths,
        registry_lock=registry_lock,
        settings=settings,
        upstream_sync=upstream_sync,
        load_libraries=load_libraries,
        upstream_library=upstream_library,
        resolve_library_path=resolve_library_path,
        exclusions=exclusions,
    )
    return app


def initialize_app(app):
    runtime = app.extensions["icon_library"]
    runtime.paths.upload_dir.mkdir(parents=True, exist_ok=True)
    (runtime.paths.thumbnails_dir / "upload").mkdir(parents=True, exist_ok=True)
    runtime.paths.libraries_dir.mkdir(parents=True, exist_ok=True)
    runtime.exclusions.prune(
        library.get("id")
        for library in load_registry(runtime.paths.libraries_file)
        if isinstance(library, dict) and library.get("id")
    )


def run_app(app):
    initialize_app(app)
    runtime = app.extensions["icon_library"]
    logging.getLogger("werkzeug").addFilter(SuccessfulAssetRequestFilter())
    runtime.upstream_sync.start_background_tasks()
    app.run(host="0.0.0.0", port=50560)
