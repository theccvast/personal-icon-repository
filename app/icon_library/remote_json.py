"""通用 Remote JSON GET（Phase M、N 共用）。

复用 `fetch_remote_asset`（安全/UA/超时/大小限制）获取远端 JSON；非 200 或
内容无法解析时抛异常，由调用方（Provider）决定如何降级。不强制 content-type，
以实际 JSON 解析为准。
"""

import json
import os

from .remote_fetch import FetchContext, fetch_remote_asset


def get_json(url: str, *, context=FetchContext.CONFIGURED_SOURCE):
    asset = fetch_remote_asset(url, context=context)
    try:
        with open(asset.temp_path, "r", encoding="utf-8") as reader:
            return json.load(reader)
    finally:
        try:
            os.unlink(asset.temp_path)
        except OSError:
            pass
