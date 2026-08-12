import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from icon_library.config import application_title, build_paths


class AppPathsTestCase(unittest.TestCase):
    def test_app_root_maps_to_existing_container_paths(self):
        paths = build_paths(Path("/app"))

        self.assertEqual(paths.icons_dir, Path("/app/icons"))
        self.assertEqual(paths.libraries_dir, Path("/app/icons/libraries"))
        self.assertEqual(
            paths.libraries_file,
            Path("/app/icons/.libraries.json"),
        )
        self.assertEqual(
            paths.upstream_dir,
            Path("/app/icons/libraries/hd-icons"),
        )
        self.assertEqual(paths.upload_dir, Path("/app/icons/upload"))
        self.assertEqual(
            paths.thumbnails_dir,
            Path("/app/icons/thumbnails"),
        )
        self.assertEqual(
            paths.settings_file,
            Path("/app/icons/.hd-icons-settings.json"),
        )
        self.assertEqual(
            paths.library_state_dir,
            Path("/app/icons/.state/libraries"),
        )

    def test_temporary_root_can_be_injected_without_creating_directories(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)

            paths = build_paths(root)

            self.assertEqual(paths.icons_dir, root / "icons")
            self.assertFalse(paths.icons_dir.exists())

    def test_paths_are_immutable_after_construction(self):
        paths = build_paths(Path("/app"))

        with self.assertRaises(FrozenInstanceError):
            paths.icons_dir = Path("/other")


class ApplicationTitleTestCase(unittest.TestCase):
    def test_title_uses_trimmed_environment_value(self):
        self.assertEqual(
            application_title({"TITLE": "  Personal Icons  "}),
            "Personal Icons",
        )

    def test_title_uses_existing_default_when_environment_is_empty(self):
        self.assertEqual(application_title({}), "HD-Icons 本地图标库")
        self.assertEqual(
            application_title({"TITLE": "   "}),
            "HD-Icons 本地图标库",
        )


if __name__ == "__main__":
    unittest.main()
