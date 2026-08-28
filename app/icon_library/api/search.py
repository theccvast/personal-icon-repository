"""Search 入口 API（Phase J、PRD Search 主线）。

接受三种 input_origin：simple / advanced / browser；J 阶段只返回 Local Search
结果，Remote Source / Provider / Candidate 由后续 Phase K 接入。
"""

from flask import jsonify, request

from ..search import from_advanced, from_browser, normalize_simple, search_local
from . import api_bp, current_paths


@api_bp.post("/search")
def search():
    body = request.get_json(silent=True) or {}
    origin = (body.get("origin") or body.get("input_origin") or "simple").lower()
    if origin == "advanced":
        context = from_advanced(
            name=body.get("name"),
            domain=body.get("domain"),
            keywords=body.get("keywords"),
            description=body.get("description"),
        )
    elif origin == "browser":
        context = from_browser(
            url=body.get("url"),
            domain=body.get("domain"),
            title=body.get("title"),
            description=body.get("description"),
            icon_hints=body.get("icon_hints"),
        )
    else:
        context = normalize_simple(body.get("input") or body.get("raw_input") or "")
    items = search_local(current_paths(), context)
    return jsonify({"items": items})
