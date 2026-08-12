"""轻量内容校验、哈希与内容类型（PRD 8.2.1、14.3）。"""

import hashlib
from pathlib import Path

CONTENT_CHECK_BYTES = 8192

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"
GIF_MAGICS = (b"GIF87a", b"GIF89a")
ICO_MAGIC = b"\x00\x00\x01\x00"
AVIF_BRANDS = (b"avif", b"avis")

CONTENT_TYPES = {
    "svg": "image/svg+xml",
    "png": "image/png",
    "jpg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
    "ico": "image/x-icon",
    "avif": "image/avif",
}


def validate_content(format_name, head: bytes) -> bool:
    """按派生格式做轻量内容校验，明显不符返回 False（PRD 8.2.1）。"""
    if not isinstance(head, bytes) or not head:
        return False
    if format_name == "svg":
        return _looks_like_svg(head)
    if format_name == "png":
        return head.startswith(PNG_MAGIC)
    if format_name == "jpg":
        return head.startswith(JPEG_MAGIC)
    if format_name == "webp":
        return head.startswith(b"RIFF") and head[8:12] == b"WEBP"
    if format_name == "gif":
        return head.startswith(GIF_MAGICS)
    if format_name == "ico":
        return head.startswith(ICO_MAGIC)
    if format_name == "avif":
        return head[4:8] == b"ftyp" and any(
            brand in head[:64] for brand in AVIF_BRANDS
        )
    return False


def _looks_like_svg(head: bytes) -> bool:
    text = head.decode("utf-8", errors="replace").lstrip("\ufeff \t\r\n")
    return text.startswith("<") and "<svg" in text[:4096].lower()


def sha256_file(path) -> str:
    """流式计算文件 SHA-256（64 位小写十六进制）。"""
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        while True:
            chunk = source.read(64 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def content_type(format_name) -> str:
    return CONTENT_TYPES.get(format_name, "application/octet-stream")
