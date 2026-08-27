"""内容真实性验证（PRD 8.2.1、C-005/C-006）。

统一被 Local Upload / URL Import / Candidate Materialization / Repair Replacement
调用；实际格式与尺寸来自真实解码，不伪造；SVG 安全解析由 C-007 负责。
"""

from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .content import sha256_file
from .names import derived_format, is_allowed_format


class ContentValidationError(Exception):
    """内容校验失败（扩展名不支持 / 非图像 / 损坏 / 无法解析）。"""


@dataclass(frozen=True)
class ContentValidation:
    actual_format: str
    width: int | None
    height: int | None
    content_hash: str


_PIL_FORMAT_MAP = {
    "PNG": "png",
    "JPEG": "jpg",
    "WEBP": "webp",
    "GIF": "gif",
    "ICO": "ico",
    "AVIF": "avif",
}


def validate_content(path, filename) -> ContentValidation:
    """验证输入文件，返回实际格式/尺寸/哈希（PRD 8.2.1、C-005/C-006）。

    扩展名不在白名单、内容无法解码（HTML/JSON/text/损坏/不支持）时抛
    `ContentValidationError`。部分格式拿不到尺寸时 `width/height = None`。
    """
    if not isinstance(filename, str) or not is_allowed_format(filename):
        raise ContentValidationError("文件名扩展名不在支持列表")
    source = Path(path)
    if not source.is_file():
        raise ContentValidationError("输入文件不存在")
    content_hash = sha256_file(source)
    if derived_format(filename) == "svg":
        return ContentValidation("svg", None, None, content_hash)
    actual_format, width, height = _decode_raster(source)
    return ContentValidation(actual_format, width, height, content_hash)


def _decode_raster(path: Path) -> tuple[str, int, int]:
    try:
        with Image.open(path) as image:
            image.load()
            actual_format = _PIL_FORMAT_MAP.get(
                image.format, (image.format or "").lower()
            )
            width, height = image.size
    except Exception as error:
        raise ContentValidationError(f"无法解析图像内容：{error}") from error
    return actual_format, width, height
