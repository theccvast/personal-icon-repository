import json
import tempfile
import unittest
from pathlib import Path

from icon_library.libraries import manager, registry


class LibraryRegistryTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_registry_and_manifest_round_trip_preserve_existing_formats(self):
        registry_path = self.root / ".libraries.json"
        library = {
            "id": "a13f",
            "name": "个人图标库",
            "link": "https://example.com/icons.git",
            "directory": "personal",
            "status": "active",
        }
        library_directory = self.root / "libraries" / "personal"
        library_directory.mkdir(parents=True)

        registry.save_registry(registry_path, [library])
        registry.save_manifest(library_directory, library)

        self.assertEqual(registry.load_registry(registry_path), [library])
        self.assertEqual(
            json.loads((library_directory / ".library.json").read_text(encoding="utf-8")),
            {
                "id": "a13f",
                "name": "个人图标库",
                "link": "https://example.com/icons.git",
            },
        )
        self.assertEqual(list(self.root.rglob("*.tmp")), [])

    def test_invalid_registry_shapes_and_json_return_empty_list(self):
        registry_path = self.root / ".libraries.json"
        for content in ("not-json", "[]", '{"libraries": {}}'):
            with self.subTest(content=content):
                registry_path.write_text(content, encoding="utf-8")
                self.assertEqual(registry.load_registry(registry_path), [])

    def test_registry_ignores_non_dictionary_library_entries(self):
        registry_path = self.root / ".libraries.json"
        valid = {"id": "a13f", "name": "个人图标库"}
        registry_path.write_text(
            json.dumps({"libraries": [None, "broken", valid]}),
            encoding="utf-8",
        )

        self.assertEqual(registry.load_registry(registry_path), [valid])

    def test_directory_validation_and_resolution_reject_escape_paths(self):
        libraries_dir = self.root / "libraries"
        libraries_dir.mkdir()
        outside = self.root / "outside"
        outside.mkdir()
        (libraries_dir / "linked").symlink_to(outside, target_is_directory=True)

        self.assertEqual(registry.validate_directory_name("icons_2.0-beta"), "icons_2.0-beta")
        for name in ("", ".hidden", "../escape", "a/b", "含中文"):
            with self.subTest(name=name):
                with self.assertRaises(registry.LibraryRegistryError):
                    registry.validate_directory_name(name)
        with self.assertRaises(registry.LibraryRegistryError):
            registry.library_directory(libraries_dir, {"directory": "linked"})

    def test_generated_id_skips_existing_collision(self):
        values = iter(("a13f", "b24e"))
        self.assertEqual(
            registry.generate_library_id([{"id": "a13f"}], lambda length: next(values)),
            "b24e",
        )


class LibraryManagerTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.libraries_dir = self.root / "libraries"
        self.libraries_dir.mkdir()
        self.registry_path = self.root / ".libraries.json"
        self.thumbnail_root = self.root / "thumbnails"

    def tearDown(self):
        self.temporary_directory.cleanup()

    def create_library(self, directory="personal", **overrides):
        library = {
            "id": "a13f",
            "name": "个人图标库",
            "link": "https://example.com/icons.git",
            "directory": directory,
            "status": "active",
            **overrides,
        }
        path = self.libraries_dir / directory
        path.mkdir(parents=True)
        registry.save_manifest(path, library)
        registry.save_registry(self.registry_path, [library])
        return library, path

    def test_current_libraries_repairs_moved_directory_and_keeps_registry_identity(self):
        library, old_path = self.create_library()
        moved_path = self.libraries_dir / "renamed-on-disk"
        old_path.rename(moved_path)

        active = manager.current_libraries(self.registry_path, self.libraries_dir)

        self.assertEqual(active[0]["directory"], "renamed-on-disk")
        self.assertEqual(
            registry.load_registry(self.registry_path)[0]["directory"],
            "renamed-on-disk",
        )
        self.assertTrue(manager.valid_library(self.libraries_dir, active[0]))

    def test_current_libraries_excludes_missing_or_mismatched_manifest(self):
        missing = {
            "id": "missing",
            "name": "Missing",
            "link": "",
            "directory": "missing",
        }
        mismatched, mismatched_path = self.create_library(
            directory="wrong",
            id="expected",
            name="Expected",
        )
        registry.save_manifest(
            mismatched_path,
            {**mismatched, "id": "different"},
        )
        registry.save_registry(self.registry_path, [missing, mismatched])

        self.assertEqual(
            manager.current_libraries(self.registry_path, self.libraries_dir),
            [],
        )

    def test_current_libraries_ignores_non_dictionary_registry_entries(self):
        library, _ = self.create_library()
        registry.save_json_atomic(
            self.registry_path,
            {"libraries": [None, "broken", library]},
            ".libraries-",
        )

        self.assertEqual(
            manager.current_libraries(self.registry_path, self.libraries_dir),
            [library],
        )

    def test_invalid_manifest_root_is_not_a_valid_library(self):
        library, directory = self.create_library()
        (directory / registry.MANIFEST_NAME).write_text("[]", encoding="utf-8")

        self.assertFalse(manager.valid_library(self.libraries_dir, library))

    def test_ensure_upstream_library_restores_moved_record(self):
        source = "https://github.com/xushier/HD-Icons.git"
        library, old_path = self.create_library(
            directory="hd-icons-old",
            name="HD-Icons",
            link=source,
        )
        moved_path = self.libraries_dir / "hd-icons-restored"
        old_path.rename(moved_path)

        restored = manager.ensure_upstream_library(
            self.registry_path,
            self.libraries_dir,
            source,
        )

        self.assertEqual(restored["id"], library["id"])
        self.assertEqual(restored["directory"], "hd-icons-restored")
        self.assertEqual(registry.load_registry(self.registry_path), [restored])

    def test_ensure_upstream_library_avoids_existing_legacy_directory(self):
        source = "https://github.com/xushier/HD-Icons.git"
        (self.libraries_dir / "hd-icons").mkdir()

        library = manager.ensure_upstream_library(
            self.registry_path,
            self.libraries_dir,
            source,
            id_factory=lambda libraries: "b24e",
        )

        self.assertEqual(library["directory"], "hd-icons-b24e")
        self.assertTrue(manager.valid_library(self.libraries_dir, library))
        self.assertEqual(registry.load_registry(self.registry_path), [library])

    def test_update_library_renames_directory_manifest_and_registry(self):
        library, old_path = self.create_library()
        libraries = registry.load_registry(self.registry_path)

        updated = manager.update_library(
            self.registry_path,
            self.libraries_dir,
            libraries,
            libraries[0],
            "  新名称  ",
            "new-directory",
        )

        new_path = self.libraries_dir / "new-directory"
        self.assertFalse(old_path.exists())
        self.assertTrue(new_path.is_dir())
        self.assertEqual(updated["name"], "新名称")
        self.assertEqual(updated["directory"], "new-directory")
        self.assertEqual(manager.manifest_library(new_path)["name"], "新名称")
        self.assertEqual(registry.load_registry(self.registry_path), libraries)

    def test_update_library_rejects_empty_name_and_existing_directory(self):
        library, _ = self.create_library()
        libraries = registry.load_registry(self.registry_path)
        (self.libraries_dir / "occupied").mkdir()

        with self.assertRaisesRegex(manager.LibraryManagerError, "图标库名称不能为空"):
            manager.update_library(
                self.registry_path,
                self.libraries_dir,
                libraries,
                libraries[0],
                "  ",
                library["directory"],
            )
        with self.assertRaisesRegex(manager.LibraryConflictError, "图标库目录名称已存在"):
            manager.update_library(
                self.registry_path,
                self.libraries_dir,
                libraries,
                libraries[0],
                library["name"],
                "occupied",
            )

    def test_delete_library_removes_source_thumbnail_and_registry_entry(self):
        library, library_path = self.create_library()
        libraries = registry.load_registry(self.registry_path)
        thumbnail_path = self.thumbnail_root / "libraries" / library["id"]
        thumbnail_path.mkdir(parents=True)
        (thumbnail_path / "icon.png").write_bytes(b"thumbnail")
        sibling_thumbnail = self.thumbnail_root / "libraries" / "b24e"
        sibling_thumbnail.mkdir()
        (sibling_thumbnail / "other.png").write_bytes(b"other")

        removed = manager.delete_library(
            self.registry_path,
            self.libraries_dir,
            self.thumbnail_root,
            libraries,
            libraries[0],
        )

        self.assertTrue(removed)
        self.assertFalse(library_path.exists())
        self.assertFalse(thumbnail_path.exists())
        self.assertTrue((sibling_thumbnail / "other.png").is_file())
        self.assertEqual(registry.load_registry(self.registry_path), [])


    def test_delete_library_ignores_non_dictionary_registry_entries(self):
        library, _ = self.create_library()

        self.assertTrue(
            manager.delete_library(
                self.registry_path,
                self.libraries_dir,
                self.thumbnail_root,
                [None, "broken", library],
                library,
            )
        )
        self.assertEqual(registry.load_registry(self.registry_path), [])

if __name__ == "__main__":
    unittest.main()
