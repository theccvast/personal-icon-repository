"""内容真实性验证（PRD 8.2.1、C-005/C-006）。

统一被 Local Upload / URL Import / Candidate Materialization / Repair Replacement
调用；实际格式与尺寸来自真实解码，不伪造；SVG 安全解析与静态检查也在本模块
（C-007）。
"""

import xml.etree.ElementTree as ET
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

_ALLOWED_SVG_ROOT = "svg"
_FORBIDDEN_SVG_ELEMENTS = {"script", "foreignobject"}
_EXTERNAL_MARKERS = ("http://", "https://", "file://", "javascript:")


def validate_content(
    path, filename, *, content_type: str | None = None
) -> ContentValidation:
    """验证输入文件，返回实际格式/尺寸/哈希（PRD 8.2.1、C-005/C-006/C-008）。

    扩展名不在白名单、内容无法解码（HTML/JSON/text/损坏/不支持）时抛
    `ContentValidationError`。部分格式拿不到尺寸时 `width/height = None`。
    `content_type` 仅用于辅助错误信息，不参与通过/拒绝判定。
    """
    if not isinstance(filename, str) or not is_allowed_format(filename):
        raise ContentValidationError("文件名扩展名不在支持列表")
    source = Path(path)
    if not source.is_file():
        raise ContentValidationError("输入文件不存在")
    try:
        if derived_format(filename) == "svg":
            _validate_svg(source)
            actual_format, width, height = "svg", None, None
        else:
            actual_format, width, height = _decode_raster(source)
    except ContentValidationError as error:
        if content_type:
            raise ContentValidationError(f"{error}（MIME：{content_type}）") from error
        raise
    content_hash = sha256_file(source)
    return ContentValidation(actual_format, width, height, content_hash)


def validate_by_content(path) -> ContentValidation:
    """物化阶段内容真实性校验：不依赖文件名扩展名（P-001）。

    PRD：真实内容才是最终真实性判断；扩展名只负责最终 Filename（正式保存入口）。
    先按二进制图像解码，失败再按静态 SVG 校验（含 C-007 安全检查）；仍失败则拒绝。
    """
    source = Path(path)
    if not source.is_file():
        raise ContentValidationError("输入文件不存在")
    try:
        actual_format, width, height = _decode_raster(source)
    except ContentValidationError:
        _validate_svg(source)
        actual_format, width, height = "svg", None, None
    content_hash = sha256_file(source)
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


def _validate_svg(path: Path) -> None:
    """校验静态 SVG：可解析 XML、根元素 svg、无主动内容/外部引用（C-007）。"""
    raw = path.read_bytes()
    upper = raw.upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        raise ContentValidationError("SVG 含 DOCTYPE/ENTITY，拒绝")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as error:
        raise ContentValidationError(f"SVG 无法解析：{error}") from error
    if _local_name(root.tag).lower() != _ALLOWED_SVG_ROOT:
        raise ContentValidationError("根元素不是 <svg>")
    for element in root.iter():
        name = _local_name(element.tag).lower()
        if name in _FORBIDDEN_SVG_ELEMENTS:
            raise ContentValidationError(
                f"SVG 含禁止元素 <{_local_name(element.tag)}>"
            )
        for attr_name, attr_value in element.attrib.items():
            local = _local_name(attr_name)
            if local.lower().startswith("on"):
                raise ContentValidationError(f"SVG 含事件属性 {local}")
            if _contains_external(attr_value):
                raise ContentValidationError(f"SVG 属性 {local} 含外部引用")


def _local_name(tag) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _contains_external(value) -> bool:
    lower = str(value).lower()
    return any(marker in lower for marker in _EXTERNAL_MARKERS)
