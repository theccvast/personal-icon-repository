"""Git 来源地址规范化与派生（PRD 8.1.1）。

规范化仅消除 URL 语法等价差异（scheme/域名大小写、末尾 `/`、`.git`
后缀）；无法安全确认等价的不同地址不得自动合并。
"""

import re
from urllib.parse import urlparse

_SCP_STYLE_RE = re.compile(r"^[^@/\s]+@[^:\s]+:.+$")


class GitUrlError(ValueError):
    pass


def normalize_git_url(value) -> str:
    """校验并规范化公开 HTTPS Git 仓库地址。

    拒绝非 HTTPS scheme、SSH/SCP 风格、空路径、查询参数与片段；
    返回规范化后的 `https://host/path`（无末尾 `/` 与 `.git` 后缀）。
    """
    if not isinstance(value, str) or not value.strip():
        raise GitUrlError("来源地址不能为空")
    value = value.strip()
    if "://" not in value:
        if _SCP_STYLE_RE.fullmatch(value):
            raise GitUrlError("不接受 SSH/SCP 风格地址")
        raise GitUrlError("仅接受公开 HTTPS Git 仓库地址")
    parsed = urlparse(value)
    if parsed.scheme.lower() != "https":
        raise GitUrlError("仅接受公开 HTTPS Git 仓库地址")
    if not parsed.netloc:
        raise GitUrlError("仓库地址无效")
    if parsed.query or parsed.fragment:
        raise GitUrlError("仓库地址不能包含查询参数或片段")
    path = parsed.path.rstrip("/")
    if not path:
        raise GitUrlError("仓库地址无效")
    if path.endswith(".git"):
        path = path[: -len(".git")]
    path = path.rstrip("/")
    if not path:
        raise GitUrlError("仓库地址无效")
    return f"https://{parsed.netloc.lower()}{path}"


def repo_name(source_url: str) -> str:
    """由规范化 URL 推导仓库名（原始名称，保留大小写）。"""
    parsed = urlparse(source_url)
    segments = [segment for segment in parsed.path.split("/") if segment]
    return segments[-1] if segments else ""
