import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from icon_library.catalog import metadata, query, thumbnails


class CatalogTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        metadata.read_image_dimensions.cache_clear()

    def tearDown(self):
        metadata.read_image_dimensions.cache_clear()
        self.temporary_directory.cleanup()

    def write_svg(self, path, attributes='width="20" height="30"'):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"<svg {attributes}></svg>", encoding="utf-8")
        return path

    def write_png(self, path, size=(20, 30), color=(32, 96, 160, 255)):
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGBA", size, color).save(path, format="PNG")
        return path


class ImageMetadataTestCase(CatalogTestCase):
    def test_extension_check_preserves_existing_filename_only_behavior(self):
        self.assertTrue(metadata.is_image(".hidden.PNG"))
        self.assertTrue(metadata.is_image("not-an-image.svg"))
        self.assertFalse(metadata.is_image("icon.txt"))
        self.assertFalse(metadata.is_image("icon"))

    def test_svg_dimensions_prefer_lengths_and_fall_back_to_viewbox(self):
        lengths = self.write_svg(
            self.root / "lengths.svg",
            'width="20.5px" height="30.0" viewBox="0 0 100 200"',
        )
        viewbox = self.write_svg(
            self.root / "viewbox.svg",
            'width="100%" viewBox="0, 0, 48, 64"',
        )

        self.assertEqual(metadata.image_dimensions(lengths), (20.5, 30))
        self.assertEqual(metadata.image_dimensions(viewbox), (48, 64))

    def test_invalid_image_has_no_dimensions_but_remains_an_image_filename(self):
        broken = self.root / "broken.png"
        broken.write_bytes(b"not an image")

        self.assertTrue(metadata.is_image(broken.name))
        with self.assertLogs(metadata.logger, level="WARNING"):
            self.assertIsNone(metadata.image_dimensions(broken))

    def test_bitmap_dimensions_refresh_when_cache_key_changes(self):
        image_path = self.write_png(self.root / "icon.png", (20, 30))
        self.assertEqual(metadata.image_dimensions(image_path), (20, 30))

        self.write_png(image_path, (40, 50), color=(255, 0, 0, 255))
        stat = image_path.stat()
        os.utime(image_path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1))

        self.assertEqual(metadata.image_dimensions(image_path), (40, 50))


class ImageQueryTestCase(CatalogTestCase):
    def test_scan_filters_by_extension_and_search_but_keeps_broken_and_hidden_images(self):
        directory = self.root / "upload"
        self.write_svg(directory / "Alpha.svg")
        (directory / ".broken.PNG").write_bytes(b"broken")
        (directory / "notes.txt").write_text("notes", encoding="utf-8")
        (directory / "folder.png").mkdir()

        with self.assertLogs(metadata.logger, level="WARNING"):
            images = list(query.scan_images(directory, "upload", "p"))

        self.assertEqual([image["name"] for image in images], ["Alpha.svg", ".broken.PNG"])
        self.assertEqual(images[0]["width"], 20)
        self.assertEqual(images[0]["height"], 30)
        self.assertNotIn("width", images[1])
        self.assertEqual(
            set(images[0]),
            {"name", "type", "initial", "_sort_key", "width", "height"},
        )
        self.assertTrue(all("path" not in image and "original_path" not in image for image in images))

    def test_scan_can_preserve_legacy_behavior_without_dimensions(self):
        directory = self.root / "svg"
        self.write_svg(directory / "legacy.svg")

        image = next(query.scan_images(directory, "svg", "", include_dimensions=False))

        self.assertNotIn("width", image)
        self.assertNotIn("height", image)

    def test_sorting_groups_ascii_chinese_and_other_without_leaking_sort_key(self):
        images = []
        for name, library_name in (
            ("腾讯.svg", "B"),
            ("123.svg", "A"),
            ("Beta.svg", "A"),
            ("阿里云.svg", "B"),
            ("apple.svg", "A"),
        ):
            initial, sort_key = query.image_sorting_details(name)
            images.append(
                {
                    "name": name,
                    "initial": initial,
                    "library_name": library_name,
                    "_sort_key": sort_key,
                }
            )

        query.sort_images(images)

        self.assertEqual(
            [image["name"] for image in images],
            ["阿里云.svg", "apple.svg", "Beta.svg", "腾讯.svg", "123.svg"],
        )
        self.assertEqual([image["initial"] for image in images], ["A", "A", "B", "T", "#"])
        self.assertTrue(all("_sort_key" not in image for image in images))

    def test_fixed_and_dynamic_category_counts_preserve_directory_rules(self):
        self.write_svg(self.root / "svg" / "one.svg")
        (self.root / "svg" / ".broken.png").write_bytes(b"broken")
        self.write_png(self.root / ".private" / "two.png")
        self.write_png(self.root / "__pycache__" / "ignored.png")

        self.assertEqual(
            query.count_icon_categories(self.root),
            {"border-radius": 0, "circle": 0, "svg": 2},
        )
        self.assertEqual(query.count_icons_in(self.root), 2)
        self.assertEqual(query.count_directory_categories(self.root), {"svg": 2, ".private": 1})


class ThumbnailTestCase(CatalogTestCase):
    def test_generate_thumbnail_preserves_ratio_and_reports_invalid_source(self):
        source = self.write_png(self.root / "wide.png", (256, 128))
        target = self.root / "thumb.png"

        self.assertTrue(thumbnails.generate_thumbnail(source, target))
        with Image.open(target) as image:
            self.assertEqual(image.size, (128, 64))

        invalid = self.root / "invalid.png"
        invalid.write_bytes(b"invalid")
        with self.assertLogs(thumbnails.logger, level="WARNING"):
            self.assertFalse(
                thumbnails.generate_thumbnail(
                    invalid,
                    self.root / "invalid-thumb.png",
                )
            )

    def test_custom_thumbnail_only_processes_requested_supported_file(self):
        selected = self.write_png(self.root / "upload" / "selected.png")
        self.write_png(self.root / "upload" / "other.png")
        self.write_svg(self.root / "upload" / "vector.svg")
        thumbnail_root = self.root / "thumbnails"

        result = thumbnails.generate_custom_thumbnail(selected, thumbnail_root)
        skipped = thumbnails.generate_custom_thumbnail(self.root / "upload" / "vector.svg", thumbnail_root)

        self.assertTrue(result)
        self.assertIsNone(skipped)
        self.assertTrue((thumbnail_root / "upload" / "selected.png").is_file())
        self.assertFalse((thumbnail_root / "upload" / "other.png").exists())
        self.assertFalse((thumbnail_root / "upload" / "vector.svg").exists())

    def test_library_thumbnails_only_scan_selected_source_and_skip_existing_targets(self):
        selected = self.root / "libraries" / "selected"
        other = self.root / "libraries" / "other"
        self.write_png(selected / "svg" / "new.png")
        self.write_png(selected / "svg" / "existing.png")
        self.write_svg(selected / "svg" / "vector.svg")
        self.write_png(selected / "__pycache__" / "ignored.png")
        self.write_png(other / "svg" / "other.png")
        thumbnail_root = self.root / "thumbnails" / "libraries" / "a13f"
        self.write_png(thumbnail_root / "svg" / "existing.png")

        with mock.patch.object(
            thumbnails,
            "generate_thumbnail",
            return_value=True,
        ) as generate:
            thumbnails.generate_library_thumbnails(selected, thumbnail_root)

        self.assertEqual(generate.call_count, 1)
        self.assertEqual(generate.call_args.args[0], selected / "svg" / "new.png")
        self.assertEqual(generate.call_args.args[1], thumbnail_root / "svg" / "new.png")

    def test_library_thumbnail_path_uses_explicit_root_and_id(self):
        self.assertEqual(
            thumbnails.library_thumbnail_path(self.root, "a13f"),
            self.root / "libraries" / "a13f",
        )


if __name__ == "__main__":
    unittest.main()
