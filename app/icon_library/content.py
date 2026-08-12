"""内容哈希与内容类型（PRD 8.2.1、14.3）。"""

import hashlib

CONTENT_TYPES = {
    "svg": "image/svg+xml",
    "png": "image/png",
    "jpg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
    "ico": "image/x-icon",
    "avif": "image/avif",
}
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
