import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from PIL import Image

from icon_library.bootstrap import create_app
from icon_library.catalog.exclusions import IconExclusionStore
from icon_library.config import UPSTREAM_SOURCE
from icon_library.libraries.registry import save_manifest, save_registry


class IconExclusionStoreTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.store = IconExclusionStore(self.root)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_store_creates_one_sorted_checklist_per_library_on_demand(self):
        self.assertEqual(self.store.paths("a13f"), frozenset())
        self.assertFalse((self.root / "a13f").exists())

        self.store.hide("a13f", "svg/zeta.svg")
        self.store.hide("a13f", "circle/alpha.png")

        checklist = self.root / "a13f" / "excluded-icons.json"
        self.assertEqual(
            json.loads(checklist.read_text(encoding="utf-8")),
            {
                "version": 1,
                "paths": ["circle/alpha.png", "svg/zeta.svg"],
            },
        )
        self.assertEqual(
            self.store.paths("a13f"),
            frozenset({"circle/alpha.png", "svg/zeta.svg"}),
        )

    def test_restore_last_icon_and_clear_library_remove_state_directories(self):
        self.store.hide("a13f", "svg/example.svg")
        self.store.hide("b24e", "circle/other.png")

        self.assertTrue(self.store.restore("a13f", "svg/example.svg"))
        self.assertFalse((self.root / "a13f").exists())
        self.assertTrue((self.root / "b24e" / "excluded-icons.json").is_file())

        self.store.clear_library("b24e")
        self.assertFalse((self.root / "b24e").exists())

    def test_store_rejects_unsafe_library_ids_and_relative_paths(self):
        for library_id, relative_path in (
            ("../escape", "svg/example.svg"),
            ("a13f", "../example.svg"),
            ("a13f", "/absolute/example.svg"),
            ("a13f", "example.svg"),
        ):
            with self.subTest(library_id=library_id, relative_path=relative_path):
                with self.assertRaises(ValueError):
                    self.store.hide(library_id, relative_path)


class VisibilityRouteTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.app = create_app(self.root)
        self.runtime = self.app.extensions["icon_library"]
        self.paths = self.runtime.paths
        self.client = self.app.test_client()

    def tearDown(self):
        self.temporary_directory.cleanup()

    @staticmethod
    def png_bytes():
        output = BytesIO()
        Image.new("RGBA", (2, 3), (32, 96, 160, 255)).save(
            output,
            format="PNG",
        )
        return output.getvalue()

    def create_library(self, with_icon=True):
        library = {
            "id": "a13f",
            "name": "HD-Icons",
            "link": UPSTREAM_SOURCE,
            "directory": "hd-icons",
            "status": "active",
        }
        directory = self.paths.libraries_dir / library["directory"]
        directory.mkdir(parents=True)
        save_manifest(directory, library)
        save_registry(self.paths.libraries_file, [library])
        if with_icon:
            (directory / "circle").mkdir()
            (directory / "circle" / "example.png").write_bytes(
                self.png_bytes()
            )
            thumbnail = (
                self.paths.thumbnails_dir
                / "libraries"
                / library["id"]
                / "circle"
            )
            thumbnail.mkdir(parents=True)
            (thumbnail / "example.png").write_bytes(self.png_bytes())
        return library, directory

    def test_empty_registered_library_is_not_returned_as_filter(self):
        self.create_library(with_icon=False)

        response = self.client.get("/api/libraries")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"success": True, "libraries": []})
        status = self.client.get("/api/upstream-icons/status").get_json()
        self.assertEqual(status["library_id"], "a13f")
        self.assertEqual(status["count"], 0)

    def test_nonempty_library_remains_available_as_filter(self):
        self.create_library()

        libraries = self.client.get("/api/libraries").get_json()["libraries"]

        self.assertEqual([library["id"] for library in libraries], ["a13f"])
        self.assertEqual(libraries[0]["count"], 1)

    def test_hide_and_restore_preserve_source_and_control_all_public_views(self):
        library, directory = self.create_library()
        relative_path = "circle/example.png"

        hidden = self.client.put(
            "/api/libraries/a13f/hidden-icons/" + relative_path
        )

        self.assertEqual(hidden.status_code, 200)
        self.assertEqual(hidden.get_json()["hidden_count"], 1)
        self.assertTrue((directory / relative_path).is_file())
        self.assertTrue(
            (self.paths.library_state_dir / "a13f" / "excluded-icons.json").is_file()
        )
        self.assertEqual(
            self.client.get("/images?library=a13f").get_json(),
            [],
        )
        self.assertEqual(
            self.client.get("/l/a13f/" + relative_path).status_code,
            404,
        )
        self.assertEqual(
            self.client.get("/t/l/a13f/" + relative_path).status_code,
            404,
        )
        listed = self.client.get("/api/libraries/a13f/hidden-icons")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(
            listed.get_json()["hidden_icons"],
            [{
                "category": "circle",
                "name": "example.png",
                "path": relative_path,
                "preview_path": (
                    "/api/libraries/a13f/hidden-icons/" + relative_path
                ),
            }],
        )
        preview = self.client.get(
            "/api/libraries/a13f/hidden-icons/" + relative_path
        )
        self.assertEqual(preview.status_code, 200)
        preview.close()
        status = self.client.get("/api/upstream-icons/status").get_json()
        self.assertEqual(status["hidden_count"], 1)

        restored = self.client.delete(
            "/api/libraries/a13f/hidden-icons/" + relative_path
        )

        self.assertEqual(restored.status_code, 200)
        self.assertEqual(restored.get_json()["hidden_count"], 0)
        self.assertFalse((self.paths.library_state_dir / "a13f").exists())
        self.assertEqual(
            [
                image["name"]
                for image in self.client.get("/images?library=a13f").get_json()
            ],
            ["example.png"],
        )
        original = self.client.get("/l/a13f/" + relative_path)
        thumbnail = self.client.get("/t/l/a13f/" + relative_path)
        self.assertEqual(original.status_code, 200)
        self.assertEqual(thumbnail.status_code, 200)
        original.close()
        thumbnail.close()

    def test_hide_rejects_unknown_missing_and_unsafe_icons(self):
        self.create_library()

        unknown = self.client.put(
            "/api/libraries/missing/hidden-icons/circle/example.png"
        )
        missing = self.client.put(
            "/api/libraries/a13f/hidden-icons/circle/missing.png"
        )
        unsafe = self.client.put(
            "/api/libraries/a13f/hidden-icons/../outside.png"
        )

        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(unsafe.status_code, 400)

    def test_deleting_library_also_deletes_its_visibility_state(self):
        self.create_library()
        self.client.put(
            "/api/libraries/a13f/hidden-icons/circle/example.png"
        )

        response = self.client.delete("/api/libraries/a13f")

        self.assertEqual(response.status_code, 200)
        self.assertFalse((self.paths.library_state_dir / "a13f").exists())


if __name__ == "__main__":
    unittest.main()
