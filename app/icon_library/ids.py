"""ID 生成与校验（PRD 12 章）。"""

import re
import secrets
from typing import Collection


_LIBRARY_ID_RE = re.compile(r"^L_[0-9a-f]{8}$")
_ICON_ID_RE = re.compile(r"^I_[0-9a-f]{8}$")
_SOURCE_ID_RE = re.compile(r"^S_[0-9a-f]{8}$")

UPLOAD_SOURCE_ID = "S_00000000"


def _generate(prefix: str, existing: Collection[str]) -> str:
    known = set(existing or ())
    while True:
        candidate = prefix + secrets.token_hex(4)
        if candidate not in known:
            return candidate


def generate_library_id(existing: Collection[str] = ()) -> str:
    return _generate("L_", existing)


def generate_icon_id(existing: Collection[str] = ()) -> str:
    return _generate("I_", existing)


def generate_source_id(existing: Collection[str] = ()) -> str:
    """生成普通 Source ID，始终保留固定 Upload Source ID。"""
    known = set(existing or ())
    known.add(UPLOAD_SOURCE_ID)
    return _generate("S_", known)


def is_valid_library_id(value) -> bool:
    return isinstance(value, str) and _LIBRARY_ID_RE.fullmatch(value) is not None


def is_valid_icon_id(value) -> bool:
    return isinstance(value, str) and _ICON_ID_RE.fullmatch(value) is not None


def is_valid_source_id(value) -> bool:
    return isinstance(value, str) and _SOURCE_ID_RE.fullmatch(value) is not None


def normalize_external_id(value) -> str | None:
    """对外 ID 路由大小写不敏感：类型前缀大写、主体小写（PRD 12）。"""
    if not isinstance(value, str):
        return None
    prefix, separator, body = value.partition("_")
    if not separator:
        return None
    candidate = prefix.upper() + "_" + body.lower()
    if is_valid_library_id(candidate) or is_valid_icon_id(candidate) or is_valid_source_id(candidate):
        return candidate
    return None
