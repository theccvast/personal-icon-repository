import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from icon_library.custom_icons.remote_import import (
    MAX_ICON_SIZE,
    RemoteIconTooLarge,
    download_remote_icon,
    suggested_icon_filename,
)
from icon_library.custom_icons.store import save_custom_icon


class CustomIconStoreTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.upload_dir = Path(self.temporary_directory.name) / "upload"

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_save_uses_basename_and_removes_temporary_file(self):
        saved = save_custom_icon(
            BytesIO(b"icon"),
            "../custom.svg",
            self.upload_dir,
        )

        self.assertEqual(saved, self.upload_dir / "custom.svg")
        self.assertEqual(saved.read_bytes(), b"icon")
        self.assertEqual(
            [path.name for path in self.upload_dir.iterdir()],
            ["custom.svg"],
        )

    def test_save_rejects_unsupported_extension_without_creating_directory(self):
        with self.assertRaisesRegex(ValueError, "文件格式不支持"):
            save_custom_icon(
                BytesIO(b"text"),
                "notes.txt",
                self.upload_dir,
            )

        self.assertFalse(self.upload_dir.exists())

    def test_save_preserves_existing_file_when_overwrite_is_false(self):
        self.upload_dir.mkdir()
        existing = self.upload_dir / "custom.png"
        existing.write_bytes(b"existing")

        with self.assertRaises(FileExistsError):
            save_custom_icon(
                BytesIO(b"replacement"),
                "custom.png",
                self.upload_dir,
                overwrite=False,
            )

        self.assertEqual(existing.read_bytes(), b"existing")

    def test_save_atomically_replaces_existing_file_when_overwrite_is_true(self):
        self.upload_dir.mkdir()
        existing = self.upload_dir / "custom.png"
        existing.write_bytes(b"existing")

        saved = save_custom_icon(
            BytesIO(b"replacement"),
            "custom.png",
            self.upload_dir,
            overwrite=True,
        )

        self.assertEqual(saved.read_bytes(), b"replacement")
        self.assertEqual(
            [path.name for path in self.upload_dir.iterdir()],
            ["custom.png"],
        )


class RemoteImportTestCase(unittest.TestCase):
    class FakeResponse:
        def __init__(self, chunks):
            self.chunks = iter(chunks)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def read(self, size):
            self.last_read_size = size
            return next(self.chunks, b"")

    def test_suggested_name_uses_filename_or_registered_site(self):
        url = "https://cdn.example.com/assets/My%20Icon.png"

        self.assertEqual(
            suggested_icon_filename(url, "filename"),
            "My Icon.png",
        )
        self.assertEqual(
            suggested_icon_filename(url, "site"),
            "example.png",
        )

    def test_download_uses_expected_request_timeout_and_chunks(self):
        response = self.FakeResponse([b"first", b"second"])
        calls = []

        def opener(request, timeout):
            calls.append((request, timeout))
            return response

        destination = BytesIO()
        total = download_remote_icon(
            "https://cdn.example.com/icon.png",
            destination,
            opener=opener,
        )

        self.assertEqual(total, 11)
        self.assertEqual(destination.getvalue(), b"firstsecond")
        self.assertEqual(len(calls), 1)
        request, timeout = calls[0]
        self.assertEqual(request.full_url, "https://cdn.example.com/icon.png")
        self.assertEqual(
            request.get_header("User-agent"),
            "HD-Icons-Local-Docker/1.0",
        )
        self.assertEqual(timeout, 15)
        self.assertEqual(response.last_read_size, 64 * 1024)

    def test_download_rejects_invalid_url_before_opening_network(self):
        calls = []

        with self.assertRaisesRegex(
            ValueError,
            "仅支持有效的 HTTP 或 HTTPS 地址",
        ):
            download_remote_icon(
                "file:///tmp/icon.png",
                BytesIO(),
                opener=lambda *args, **kwargs: calls.append(args),
            )

        self.assertEqual(calls, [])

    def test_download_stops_when_file_exceeds_five_megabytes(self):
        response = self.FakeResponse([b"x" * MAX_ICON_SIZE, b"x"])
        destination = BytesIO()

        with self.assertRaises(RemoteIconTooLarge):
            download_remote_icon(
                "https://cdn.example.com/icon.png",
                destination,
                opener=lambda request, timeout: response,
            )

        self.assertEqual(destination.tell(), MAX_ICON_SIZE)


if __name__ == "__main__":
    unittest.main()
