import logging
from pathlib import Path

from PIL import Image

THUMBNAIL_EXTENSIONS = (
    ".png", ".jpg", ".jpeg", ".gif", ".webp",
    ".bmp", ".tiff", ".ico", ".tif",
)

logger = logging.getLogger(__name__)


def library_thumbnail_path(thumbnails_dir, library_id):
    return thumbnails_dir / "libraries" / library_id


def generate_thumbnail(image_path, thumbnail_path, size=(128, 128)):
    try:
        with Image.open(image_path) as image:
            image.thumbnail(size)
            image.save(thumbnail_path)
        return True
    except Exception as error:
        logger.warning("生成缩略图失败 %s: %s", image_path, error)
        return False


def generate_custom_thumbnail(image_path, thumbnails_dir):
    image_path = Path(image_path)
    if (
        not image_path.is_file()
        or not image_path.name.lower().endswith(THUMBNAIL_EXTENSIONS)
    ):
        return None
    thumbnail_dir = thumbnails_dir / "upload"
    thumbnail_dir.mkdir(parents=True, exist_ok=True)
    return generate_thumbnail(image_path, thumbnail_dir / image_path.name)


def generate_library_thumbnails(source_dir, thumbnail_root):
    for category_dir in source_dir.iterdir():
        if not category_dir.is_dir() or category_dir.name == "__pycache__":
            continue
        thumbnail_dir = thumbnail_root / category_dir.name
        thumbnail_dir.mkdir(parents=True, exist_ok=True)
        for image_path in category_dir.iterdir():
            if (
                not image_path.is_file()
                or not image_path.name.lower().endswith(THUMBNAIL_EXTENSIONS)
            ):
                continue
            thumbnail_path = thumbnail_dir / image_path.name
            if not thumbnail_path.exists():
                generate_thumbnail(image_path, thumbnail_path)
