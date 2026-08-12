import json
import os
import signal
from io import BytesIO
from pathlib import Path
from unittest import mock

from icon_library.bootstrap import initialize_app
from icon_library.catalog import thumbnails as catalog_thumbnails
from icon_library.config import UPSTREAM_SOURCE
from icon_library.custom_icons import remote_import
from icon_library.custom_icons import routes as custom_icon_routes
from icon_library.libraries import manager as library_manager
from icon_library.libraries.upstream import sync as upstream_sync_module
from tests.support import IsolatedAppTestCase


class RouteInventoryTestCase(IsolatedAppTestCase):
    EXPECTED_ROUTES = {
        "/": ("GET",),
        "/api/custom-icons/import-url": ("POST",),
        "/api/custom-icons/suggest-name": ("POST",),
        "/api/libraries": ("GET",),
        "/api/libraries/<library_id>": ("DELETE", "PUT"),
        "/api/libraries/<library_id>/hidden-icons": ("GET",),
        "/api/libraries/<library_id>/hidden-icons/<path:subpath>": ("DELETE", "GET", "PUT"),
        "/api/upstream-icons": ("DELETE",),
        "/api/upstream-icons/status": ("GET",),
        "/api/settings": ("GET",),
        "/api/settings/custom-copy-url": ("PUT",),
        "/api/settings/upstream-sync": ("PUT",),
        "/check-update": ("GET",),
        "/delete-image": ("POST",),
        "/icons/<path:subpath>": ("GET",),
        "/images": ("GET",),
        "/l/<library_id>/<path:subpath>": ("GET",),
        "/manifest.json": ("GET",),
        "/static/<path:filename>": ("GET",),
        "/t/l/<library_id>/<path:subpath>": ("GET",),
        "/t/u/<path:filename>": ("GET",),
        "/u/<path:filename>": ("GET",),
        "/upload-image": ("POST",),
    }

    def test_project_exposes_26_compatible_routes(self):
        actual = {}
        for rule in self.app.url_map.iter_rules():
            if rule.endpoint == "static":
                continue
            methods = tuple(sorted(rule.methods - {"HEAD", "OPTIONS"}))
            if rule.rule in actual:
                methods = tuple(sorted(set(actual[rule.rule]) | set(methods)))
            actual[rule.rule] = methods

        self.assertEqual(actual, self.EXPECTED_ROUTES)
        self.assertEqual(sum(len(methods) for methods in actual.values()), 26)


class ImageListTestCase(IsolatedAppTestCase):
    def add_icon(self, image_type, filename):
        self.write_icon(
            self.paths.upload_dir
            if image_type == "upload"
            else self.paths.upstream_dir / image_type,
            filename,
        )

    def test_images_are_sorted_and_grouped_after_filtering(self):
        self.add_icon("upload", "阿里云.svg")
        self.add_icon("upload", "Beta.svg")
        self.add_icon("border-radius", "apple.svg")
        self.add_icon("circle", "腾讯.svg")
        self.add_icon("svg", "123.svg")

        response = self.client.get("/images?type=all")
        images = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [image["initial"] for image in images],
            ["A", "A", "B", "T", "#"],
        )
        self.assertEqual(
            [image["name"] for image in images],
            ["阿里云.svg", "apple.svg", "Beta.svg", "腾讯.svg", "123.svg"],
        )
        self.assertTrue(all("_sort_key" not in image for image in images))

        filtered = self.client.get("/images?type=upload").get_json()
        self.assertEqual(
            [image["name"] for image in filtered],
            [image["name"] for image in images if image["type"] == "upload"],
        )


class SettingsRouteTestCase(IsolatedAppTestCase):
    def test_get_settings_returns_persistent_defaults_and_docker_url(self):
        with mock.patch.dict(
            os.environ,
            {"CUSTOM_URL": "https://icons.example.com/"},
            clear=False,
        ):
            response = self.client.get("/api/settings")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "success": True,
                "settings": {
                    "upstream_sync_enabled": False,
                    "custom_copy_url": "",
                },
                "docker_copy_url": "https://icons.example.com",
            },
        )

    def test_custom_copy_url_is_validated_and_persisted(self):
        invalid = self.client.put(
            "/api/settings/custom-copy-url",
            json={"url": "https://icons.example.com/path"},
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertFalse(self.paths.settings_file.exists())

        response = self.client.put(
            "/api/settings/custom-copy-url",
            json={"url": "HTTPS://icons.example.com/"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json()["settings"]["custom_copy_url"],
            "https://icons.example.com",
        )
        with self.paths.settings_file.open("r", encoding="utf-8") as file:
            saved = json.load(file)
        self.assertEqual(
            saved,
            {
                "upstream_sync_enabled": False,
                "custom_copy_url": "https://icons.example.com",
            },
        )

    def test_enabling_upstream_sync_persists_before_starting_worker(self):
        result = {
            "success": True,
            "syncing": True,
            "message": "已开始同步HD-Icons 图标库",
        }
        with mock.patch.object(
            self.upstream_sync,
            "start",
            return_value=result,
        ) as start_sync:
            response = self.client.put(
                "/api/settings/upstream-sync",
                json={"enabled": True},
            )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.get_json(), result)
        self.assertTrue(self.settings.load()["upstream_sync_enabled"])
        start_sync.assert_called_once_with()

    def test_disabling_upstream_sync_persists_without_starting_worker(self):
        self.settings.save(
            {"upstream_sync_enabled": True, "custom_copy_url": ""}
        )
        with mock.patch.object(self.upstream_sync, "start") as start_sync:
            response = self.client.put(
                "/api/settings/upstream-sync",
                json={"enabled": False},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "success": True,
                "enabled": False,
                "message": "HD-Icons 图标库同步已关闭",
            },
        )
        self.assertFalse(self.settings.load()["upstream_sync_enabled"])
        start_sync.assert_not_called()

    def test_upstream_sync_setting_rejects_non_boolean_value(self):
        response = self.client.put(
            "/api/settings/upstream-sync",
            json={"enabled": "true"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json(),
            {"success": False, "message": "enabled 必须为布尔值"},
        )


class AssetRouteTestCase(IsolatedAppTestCase):
    def test_custom_icon_and_thumbnail_fixed_links_serve_same_bytes(self):
        content = self.png_bytes()
        self.write_icon(self.paths.upload_dir, "custom.png", content)
        self.write_icon(
            self.paths.thumbnails_dir / "upload",
            "custom.png",
            content,
        )

        original = self.client.get("/u/custom.png")
        thumbnail = self.client.get("/t/u/custom.png")

        self.assertEqual(original.status_code, 200)
        self.assertEqual(thumbnail.status_code, 200)
        self.assertEqual(original.data, content)
        self.assertEqual(thumbnail.data, content)
        original.close()
        thumbnail.close()

    def test_library_icon_and_thumbnail_fixed_links_use_library_id(self):
        library, directory = self.create_library()
        icon = self.write_icon(directory / "svg", "example.svg")
        thumbnail = self.write_icon(
            catalog_thumbnails.library_thumbnail_path(
                self.paths.thumbnails_dir,
                library["id"],
            ) / "svg",
            "example.svg",
        )

        original_response = self.client.get("/l/a13f/svg/example.svg")
        thumbnail_response = self.client.get("/t/l/a13f/svg/example.svg")

        self.assertEqual(original_response.status_code, 200)
        self.assertEqual(thumbnail_response.status_code, 200)
        self.assertEqual(original_response.data, icon.read_bytes())
        self.assertEqual(thumbnail_response.data, thumbnail.read_bytes())
        original_response.close()
        thumbnail_response.close()

    def test_unknown_library_fixed_link_returns_json_404(self):
        response = self.client.get("/l/missing/svg/example.svg")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json(), {"message": "图标库不存在"})

    def test_legacy_link_only_serves_allowed_roots_with_long_cache(self):
        content = b'<svg width="2" height="3"></svg>'
        self.write_icon(
            self.paths.icons_dir / "HD-Icons" / "svg",
            "legacy.svg",
            content,
        )

        allowed = self.client.get("/icons/HD-Icons/svg/legacy.svg")
        denied = self.client.get("/icons/upload/private.svg")

        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.data, content)
        self.assertEqual(
            allowed.headers["Cache-Control"],
            "public, max-age=15768000",
        )
        allowed.close()
        self.assertEqual(denied.status_code, 404)
        self.assertEqual(denied.get_json(), {"message": "资源不存在"})


class CustomIconRouteTestCase(IsolatedAppTestCase):
    class FakeResponse:
        def __init__(self, content):
            self.content = content
            self.offset = 0

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def read(self, size):
            if self.offset >= len(self.content):
                return b""
            chunk = self.content[self.offset:self.offset + size]
            self.offset += len(chunk)
            return chunk

    def test_upload_saves_original_and_thumbnail_to_custom_directories(self):
        content = self.png_bytes()

        response = self.client.post(
            "/upload-image",
            data={"file": (BytesIO(content), "local.png")},
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"status": "success", "message": "文件上传成功"},
        )
        self.assertEqual(
            (self.paths.upload_dir / "local.png").read_bytes(),
            content,
        )
        self.assertTrue(
            (self.paths.thumbnails_dir / "upload" / "local.png").is_file()
        )

    def test_upload_rejects_missing_or_unsupported_file(self):
        missing = self.client.post(
            "/upload-image",
            data={},
            content_type="multipart/form-data",
        )
        unsupported = self.client.post(
            "/upload-image",
            data={"file": (BytesIO(b"text"), "notes.txt")},
            content_type="multipart/form-data",
        )

        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.get_json()["message"], "没有选择文件")
        self.assertEqual(unsupported.status_code, 400)
        self.assertEqual(unsupported.get_json()["message"], "文件格式不支持")

    def test_delete_removes_custom_original_and_thumbnail(self):
        self.write_icon(self.paths.upload_dir, "delete.png")
        self.write_icon(
            self.paths.thumbnails_dir / "upload",
            "delete.png",
        )

        response = self.client.post(
            "/delete-image",
            json={"image_name": "delete.png"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"status": "success"})
        self.assertFalse((self.paths.upload_dir / "delete.png").exists())
        self.assertFalse(
            (self.paths.thumbnails_dir / "upload" / "delete.png").exists()
        )

    def test_remote_name_suggestion_preserves_filename_or_uses_site(self):
        by_filename = self.client.post(
            "/api/custom-icons/suggest-name",
            json={
                "url": "https://cdn.example.com/assets/My%20Icon.png",
                "source": "filename",
            },
        )
        by_site = self.client.post(
            "/api/custom-icons/suggest-name",
            json={
                "url": "https://cdn.example.com/assets/icon.png",
                "source": "site",
            },
        )

        self.assertEqual(
            by_filename.get_json(),
            {"success": True, "filename": "My Icon.png"},
        )
        self.assertEqual(
            by_site.get_json(),
            {"success": True, "filename": "example.png"},
        )

    def test_remote_import_uses_custom_store_and_generates_thumbnail(self):
        content = self.png_bytes()
        response_object = self.FakeResponse(content)

        with mock.patch.object(
            remote_import,
            "urlopen",
            return_value=response_object,
        ):
            response = self.client.post(
                "/api/custom-icons/import-url",
                json={
                    "url": "https://cdn.example.com/icon.png",
                    "filename": "remote.png",
                    "overwrite": False,
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["filename"], "remote.png")
        self.assertEqual(
            (self.paths.upload_dir / "remote.png").read_bytes(),
            content,
        )
        self.assertTrue(
            (self.paths.thumbnails_dir / "upload" / "remote.png").is_file()
        )

    def test_remote_import_reports_conflict_without_overwrite(self):
        content = self.png_bytes()
        self.write_icon(self.paths.upload_dir, "existing.png", content)

        with mock.patch.object(
            remote_import,
            "urlopen",
            return_value=self.FakeResponse(content),
        ):
            response = self.client.post(
                "/api/custom-icons/import-url",
                json={
                    "url": "https://cdn.example.com/icon.png",
                    "filename": "existing.png",
                    "overwrite": False,
                },
            )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.get_json(),
            {
                "success": False,
                "conflict": True,
                "message": "同名图标已经存在",
            },
        )


    def test_remote_import_maps_size_limit_to_413(self):
        with mock.patch.object(
            custom_icon_routes,
            "download_remote_icon",
            side_effect=remote_import.RemoteIconTooLarge(),
        ):
            response = self.client.post(
                "/api/custom-icons/import-url",
                json={
                    "url": "https://cdn.example.com/icon.png",
                    "filename": "remote.png",
                },
            )

        self.assertEqual(response.status_code, 413)
        self.assertEqual(
            response.get_json(),
            {"success": False, "message": "远程文件超过 5 MB 限制"},
        )

    def test_remote_import_maps_download_failure_to_502(self):
        with mock.patch.object(
            custom_icon_routes,
            "download_remote_icon",
            side_effect=OSError("network unavailable"),
        ):
            response = self.client.post(
                "/api/custom-icons/import-url",
                json={
                    "url": "https://cdn.example.com/icon.png",
                    "filename": "remote.png",
                },
            )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(
            response.get_json(),
            {
                "success": False,
                "message": "远程图标下载失败：network unavailable",
            },
        )


class UpstreamSyncTestCase(IsolatedAppTestCase):
    def test_init_does_not_start_sync(self):
        with mock.patch.object(self.upstream_sync, "sync_now") as sync:
            initialize_app(self.app)

        sync.assert_not_called()

    def test_missing_upstream_repository_reports_disabled_missing_state(self):
        response = self.client.get("/api/upstream-icons/status")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["state"], "missing")
        self.assertFalse(payload["sync_enabled"])
        self.assertFalse(payload["syncing"])
        self.assertFalse(payload["has_upstream_icons"])
        self.assertEqual(payload["count"], 0)
        self.assertEqual(
            payload["categories"],
            {"border-radius": 0, "circle": 0, "svg": 0},
        )

    def test_manual_update_is_blocked_when_sync_is_disabled(self):
        response = self.client.get("/check-update")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.get_json(),
            {
                "success": False,
                "disabled": True,
                "message": "HD-Icons 图标库同步当前已关闭",
            },
        )

    def test_background_tasks_do_not_start_initial_sync_when_disabled(self):
        threads = []

        class FakeThread:
            def __init__(self, target, daemon):
                self.target = target
                self.daemon = daemon
                threads.append(self)

            def start(self):
                return None

        with (
            mock.patch.object(
                self.upstream_sync,
                "_thread_factory",
                FakeThread,
            ),
            mock.patch.object(
                self.upstream_sync,
                "_is_enabled",
                return_value=False,
            ),
            mock.patch.object(self.upstream_sync, "start") as start_sync,
        ):
            self.upstream_sync.start_background_tasks()

        self.assertEqual(len(threads), 1)
        self.assertIs(threads[0].target.__self__, self.upstream_sync)
        self.assertIs(
            threads[0].target.__func__,
            type(self.upstream_sync).auto_check_updates,
        )
        start_sync.assert_not_called()

    def test_update_thread_waits_before_first_sync(self):
        class StopLoop(Exception):
            pass

        with (
            mock.patch.object(
                self.upstream_sync,
                "_sleep",
                side_effect=StopLoop,
            ),
            mock.patch.object(
                self.upstream_sync,
                "_is_enabled",
                return_value=True,
            ),
            mock.patch.object(self.upstream_sync, "start") as start_sync,
        ):
            with self.assertRaises(StopLoop):
                self.upstream_sync.auto_check_updates()

        start_sync.assert_not_called()

    def test_git_environment_does_not_override_git_transport(self):
        with mock.patch.dict(upstream_sync_module.os.environ, {}, clear=True):
            environment = upstream_sync_module.git_environment()

        self.assertNotIn("GIT_HTTP_VERSION", environment)
        self.assertNotIn("GIT_TERMINAL_PROMPT", environment)

    def test_library_thumbnail_generation_only_scans_selected_library(self):
        library = {"id": "a13f", "directory": "selected"}
        selected = self.paths.libraries_dir / "selected" / "svg"
        other = self.paths.libraries_dir / "other" / "svg"
        self.write_icon(selected, "selected.png")
        self.write_icon(other, "other.png")

        with mock.patch.object(
            catalog_thumbnails,
            "generate_thumbnail",
            return_value=True,
        ) as generate:
            catalog_thumbnails.generate_library_thumbnails(
                library_manager.library_path(self.paths.libraries_dir, library),
                catalog_thumbnails.library_thumbnail_path(
                    self.paths.thumbnails_dir,
                    library["id"],
                ),
            )

        self.assertEqual(generate.call_count, 1)
        self.assertEqual(generate.call_args.args[0].name, "selected.png")

    def run_clone_sync(self):
        library = {
            "id": "a13f",
            "name": "HD-Icons",
            "link": UPSTREAM_SOURCE,
            "directory": "hd-icons",
            "status": "active",
        }
        commands = []

        def clone(command, *args, **kwargs):
            commands.append(command)
            target = Path(command[-1])
            self.write_icon(target / "svg", "example.svg")
            return upstream_sync_module.subprocess.CompletedProcess(
                command, 0, "", ""
            )

        with (
            mock.patch.object(
                self.upstream_sync,
                "_is_enabled",
                return_value=True,
            ),
            mock.patch.object(
                self.upstream_sync,
                "_ensure_library",
                return_value=library,
            ),
            mock.patch.object(
                upstream_sync_module,
                "is_git_repository",
                return_value=False,
            ),
            mock.patch.object(
                upstream_sync_module,
                "run_git_command",
                side_effect=clone,
            ),
            mock.patch.object(
                self.upstream_sync,
                "_generate_thumbnails",
            ) as generate_library,
        ):
            result = self.upstream_sync.sync_now()
        return result, commands, library, generate_library

    def test_first_sync_uses_original_clone_command(self):
        result, commands, _, _ = self.run_clone_sync()

        self.assertTrue(result["success"])
        self.assertEqual(len(commands), 1)
        self.assertEqual(
            commands[0][:3],
            ["git", "clone", UPSTREAM_SOURCE],
        )
        self.assertEqual(len(commands[0]), 4)

    def test_sync_only_generates_selected_library_thumbnails(self):
        result, _, library, generate_library = self.run_clone_sync()

        self.assertTrue(result["success"])
        generate_library.assert_called_once_with(
            library_manager.library_path(self.paths.libraries_dir, library),
            catalog_thumbnails.library_thumbnail_path(
                self.paths.thumbnails_dir,
                library["id"],
            ),
        )

    def test_stale_sync_directories_are_removed(self):
        stale = self.paths.libraries_dir / ".hd-icons-sync-stale"
        unrelated = self.paths.libraries_dir / "another-library"
        stale.mkdir(parents=True)
        unrelated.mkdir()

        self.upstream_sync.clear_stale_sync_directories()

        self.assertFalse(stale.exists())
        self.assertTrue(unrelated.exists())

    def test_os_error_is_not_exposed_to_user(self):
        library = {
            "id": "a13f",
            "name": "HD-Icons",
            "link": UPSTREAM_SOURCE,
            "directory": "hd-icons",
        }
        with (
            mock.patch.object(
                self.upstream_sync,
                "_is_enabled",
                return_value=True,
            ),
            mock.patch.object(
                self.upstream_sync,
                "_ensure_library",
                return_value=library,
            ),
            mock.patch.object(
                self.upstream_sync,
                "_resolve_library_path",
                side_effect=OSError("secret system path"),
            ),
        ):
            result = self.upstream_sync.sync_now()

        self.assertFalse(result["success"])
        self.assertNotIn("secret system path", result["message"])

    def test_background_tasks_start_one_non_blocking_initial_sync(self):
        threads = []

        class FakeThread:
            def __init__(self, target, daemon):
                self.target = target
                self.daemon = daemon
                threads.append(self)

            def start(self):
                return None

        with (
            mock.patch.object(
                self.upstream_sync,
                "_thread_factory",
                FakeThread,
            ),
            mock.patch.object(
                self.upstream_sync,
                "_is_enabled",
                return_value=True,
            ),
            mock.patch.object(self.upstream_sync, "start") as start_sync,
        ):
            self.upstream_sync.start_background_tasks()

        self.assertEqual(len(threads), 1)
        self.assertIs(threads[0].target.__self__, self.upstream_sync)
        self.assertIs(
            threads[0].target.__func__,
            type(self.upstream_sync).auto_check_updates,
        )
        start_sync.assert_called_once_with()

    def test_custom_thumbnail_generation_only_processes_saved_icon(self):
        saved_icon = self.write_icon(self.paths.upload_dir, "saved.png")
        self.write_icon(self.paths.upload_dir, "other.png")

        with mock.patch.object(
            catalog_thumbnails,
            "generate_thumbnail",
            return_value=True,
        ) as generate:
            catalog_thumbnails.generate_custom_thumbnail(
                saved_icon,
                self.paths.thumbnails_dir,
            )

        generate.assert_called_once()
        self.assertEqual(generate.call_args.args[0].name, "saved.png")

    def test_git_command_logs_heartbeat_while_running(self):
        command = ["git", "clone", UPSTREAM_SOURCE, "/tmp/library"]

        class FakeProcess:
            returncode = 0

            def __init__(self):
                self.calls = 0

            def communicate(self, timeout):
                self.calls += 1
                if self.calls == 1:
                    raise upstream_sync_module.subprocess.TimeoutExpired(
                        command, timeout
                    )
                return "complete", ""

        with (
            mock.patch.object(
                upstream_sync_module.subprocess,
                "Popen",
                return_value=FakeProcess(),
            ),
            mock.patch.object(
                upstream_sync_module.time,
                "monotonic",
                return_value=135.0,
            ),
            mock.patch.object(self.app.logger, "info") as log_info,
        ):
            result = upstream_sync_module.run_git_command(
                command,
                "a13f",
                "clone",
                100.0,
                self.app.logger,
            )

        self.assertEqual(result.returncode, 0)
        self.assertTrue(
            any(
                "图标库同步进行中" in call.args[0]
                for call in log_info.call_args_list
            )
        )

    def test_git_command_terminates_process_group_after_deadline(self):
        command = ["git", "clone", UPSTREAM_SOURCE, "/tmp/library"]

        class FakeProcess:
            pid = 4321
            returncode = 0

            def communicate(self, timeout):
                return "late result", ""

            def wait(self, timeout=None):
                return -signal.SIGTERM

        with (
            mock.patch.object(
                upstream_sync_module.subprocess,
                "Popen",
                return_value=FakeProcess(),
            ) as popen,
            mock.patch.object(
                upstream_sync_module.time,
                "monotonic",
                return_value=100.0,
            ),
            mock.patch.object(
                upstream_sync_module.os,
                "killpg",
            ) as kill_process_group,
        ):
            result = upstream_sync_module.run_git_command(
                command,
                "a13f",
                "clone",
                100.0,
                self.app.logger,
                timeout_seconds=0,
            )

        self.assertEqual(result.returncode, 124)
        self.assertIn("timed out", result.stderr)
        self.assertEqual(
            upstream_sync_module.user_sync_error(result.stderr),
            "连接图标库超时，本次同步已停止，请稍后重试",
        )
        kill_process_group.assert_called_once_with(4321, signal.SIGTERM)
        self.assertTrue(popen.call_args.kwargs["start_new_session"])


if __name__ == "__main__":
    unittest.main()
