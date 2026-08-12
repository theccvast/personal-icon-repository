import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from PIL import Image

from icon_library.bootstrap import create_app
from icon_library.catalog import metadata as catalog_metadata
from icon_library.config import UPSTREAM_SOURCE
from icon_library.libraries.registry import save_manifest, save_registry


class IsolatedAppTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.app = create_app(self.root)
        self.runtime = self.app.extensions["icon_library"]
        self.paths = self.runtime.paths
        self.settings = self.runtime.settings
        self.upstream_sync = self.runtime.upstream_sync
        catalog_metadata.read_image_dimensions.cache_clear()
        self.client = self.app.test_client()

    def tearDown(self):
        catalog_metadata.read_image_dimensions.cache_clear()
        self.temporary_directory.cleanup()

    @staticmethod
    def png_bytes(color=(32, 96, 160, 255)):
        output = BytesIO()
        Image.new("RGBA", (2, 3), color).save(output, format="PNG")
        return output.getvalue()

    def write_icon(self, directory, filename, content=None):
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / filename
        if content is None and filename.lower().endswith(".svg"):
            content = b'<svg width="2" height="3"></svg>'
        path.write_bytes(content if content is not None else self.png_bytes())
        return path

    def create_library(self, library_id="a13f", name="HD-Icons", directory="hd-icons"):
        library = {
            "id": library_id,
            "name": name,
            "link": UPSTREAM_SOURCE,
            "directory": directory,
            "status": "active",
        }
        library_directory = self.paths.libraries_dir / directory
        library_directory.mkdir(parents=True, exist_ok=True)
        save_manifest(library_directory, library)
        save_registry(self.paths.libraries_file, [library])
        return library, library_directory
