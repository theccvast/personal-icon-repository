"""内容哈希与内容类型（PRD 8.2.1、14.3、C-009）。"""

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
def sha256_stream(source, *, buffer_size: int = 64 * 1024) -> str:
    """流式计算二进制流的 SHA-256（64 位小写十六进制）。"""
    digest = hashlib.sha256()
    while True:
        chunk = source.read(buffer_size)
        if not chunk:
            break
        digest.update(chunk)
    return digest.hexdigest()


def sha256_file(path) -> str:
    """读取文件并计算 SHA-256（64 位小写十六进制）。"""
    with open(path, "rb") as source:
        return sha256_stream(source)


class HashingWriter:
    """包装写目标，边写边累计 SHA-256；用于流式落盘时产生 content_hash。"""

    def __init__(self, target):
        self._target = target
        self._digest = hashlib.sha256()

    def write(self, chunk):
        if chunk:
            self._digest.update(chunk)
        return self._target.write(chunk)

    def flush(self):
        return self._target.flush()

    def fileno(self):
        return self._target.fileno()

    def hexdigest(self):
        return self._digest.hexdigest()


def content_type(format_name) -> str:
    return CONTENT_TYPES.get(format_name, "application/octet-stream")
