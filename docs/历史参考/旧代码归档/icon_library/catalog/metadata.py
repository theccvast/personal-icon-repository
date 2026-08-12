import logging
import re
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image

IMAGE_EXTENSIONS = (
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg",
    ".bmp", ".tiff", ".apng", ".ico", ".tif",
)

logger = logging.getLogger(__name__)


def is_image(filename):
    return filename.lower().endswith(IMAGE_EXTENSIONS)


def normalize_dimension(value):
    rounded = round(value)
    return rounded if value == rounded else value


def parse_svg_length(value):
    if not value:
        return None
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(?:px)?\s*", value)
    return normalize_dimension(float(match.group(1))) if match else None


@lru_cache(maxsize=4096)
def read_image_dimensions(path_string, modified_ns, file_size):
    image_path = Path(path_string)
    try:
        if image_path.suffix.lower() == ".svg":
            root = ElementTree.parse(image_path).getroot()
            width = parse_svg_length(root.get("width"))
            height = parse_svg_length(root.get("height"))
            if width is not None and height is not None:
                return width, height
            view_box = root.get("viewBox")
            if view_box:
                values = re.split(r"[\s,]+", view_box.strip())
                if len(values) == 4:
                    return (
                        normalize_dimension(float(values[2])),
                        normalize_dimension(float(values[3])),
                    )
            return None
        with Image.open(image_path) as image:
            return image.size
    except (ElementTree.ParseError, OSError, ValueError) as error:
        logger.warning("读取图标尺寸失败 %s: %s", image_path, error)
        return None


def image_dimensions(image_path):
    try:
        stat = image_path.stat()
    except OSError as error:
        logger.warning("读取图标属性失败 %s: %s", image_path, error)
        return None
    return read_image_dimensions(str(image_path), stat.st_mtime_ns, stat.st_size)
