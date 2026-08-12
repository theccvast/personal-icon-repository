"""路径规范化（PRD 10 章）。"""


def normalize_relative_path(value) -> str:
    """校验并规范化相对路径。

    拒绝反斜杠、连续斜杠、`./`、`..`、绝对路径、空段与尾斜杠；
    支持扁平文件名与多级相对路径。
    """
    if not isinstance(value, str) or "\\" in value:
        raise ValueError("图标路径无效")
    if value.startswith("/") or value.startswith("./"):
        raise ValueError("图标路径无效")
    segments = value.split("/")
    if any(segment in {"", ".", ".."} for segment in segments):
        raise ValueError("图标路径无效")
    return "/".join(segments)
