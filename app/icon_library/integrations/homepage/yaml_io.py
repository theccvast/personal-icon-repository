"""Homepage `bookmarks.yaml` Round-trip YAML 读写（T-003）。

以 ``ruamel.yaml``（typ="rt"）为默认实现，保留注释、键序、未知字段与引号。
业务修改（追加 Bookmark / 新建 Group）在已加载的结构上进行，写回不做语义破坏。
"""

import io
from pathlib import Path

from ruamel.yaml import YAML


def _yaml() -> YAML:
    config = YAML(typ="rt")
    config.preserve_quotes = True
    return config


def load_document(path: Path):
    """读取 bookmarks.yaml，返回 ruamel CommentedSeq（顶层为 Group 列表）。"""
    with open(path, "r", encoding="utf-8") as source:
        return _yaml().load(source)


def load_text(text: str):
    """从文本读取（测试 / fixture 用），返回相同结构。"""
    return _yaml().load(io.StringIO(text))


def dump_document(data) -> str:
    """序列化为字符串；不落盘。"""
    buffer = io.StringIO()
    _yaml().dump(data, buffer)
    return buffer.getvalue()


def write_document(path: Path, data) -> None:
    """写回 bookmarks.yaml（Round-trip 保留注释/键序/未知字段）。"""
    with open(path, "w", encoding="utf-8") as target:
        _yaml().dump(data, target)
