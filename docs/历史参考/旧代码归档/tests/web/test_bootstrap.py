import tempfile
import unittest
from pathlib import Path

from icon_library.bootstrap import create_app


class BootstrapTestCase(unittest.TestCase):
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

    def test_create_app_exposes_compatible_routes_without_creating_storage(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)

            app = create_app(root)

            actual = {}
            for rule in app.url_map.iter_rules():
                methods = tuple(sorted(rule.methods - {"HEAD", "OPTIONS"}))
                actual[rule.rule] = tuple(sorted(set(actual.get(rule.rule, ())) | set(methods)))
            self.assertEqual(actual, self.EXPECTED_ROUTES)
            self.assertFalse((root / "icons").exists())

    def test_create_app_uses_package_templates_and_static_files(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            app = create_app(Path(temporary_directory))
            client = app.test_client()

            page = client.get("/")
            manifest = client.get("/manifest.json")
            stylesheet = client.get("/static/css/xdtx.css")
            hidden_stylesheet = client.get("/static/css/hidden-icons.css")
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"manage-hidden-icons", page.data)
            self.assertIn(b"hidden-icons-list", page.data)
            self.assertIn(b"undo-hidden-icon", page.data)
            self.assertEqual(manifest.status_code, 200)
            self.assertEqual(stylesheet.status_code, 200)
            self.assertEqual(hidden_stylesheet.status_code, 200)
            page.close()
            manifest.close()
            stylesheet.close()
            hidden_stylesheet.close()

    def test_create_app_exposes_runtime_dependencies_for_process_startup(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)

            app = create_app(root)
            runtime = app.extensions["icon_library"]

            self.assertEqual(runtime.paths.icons_dir, root / "icons")
            self.assertFalse(runtime.settings.is_upstream_sync_enabled())
            self.assertFalse(runtime.upstream_sync.state()["in_progress"])
            self.assertEqual(runtime.exclusions.paths("a13f"), frozenset())


if __name__ == "__main__":
    unittest.main()
