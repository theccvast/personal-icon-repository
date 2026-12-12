"""Browser Extension API（Phase S、S-007/S-011/S-012）。

`POST /api/browser/init`：提交 Page Context 与已校验的 Browser Hint，返回 candidate_data（第一页已物化）
+ homepage_data（Phase T 前为占位）+ filename_preflight（scoped occupied filenames）。
`POST /api/browser/submit`：bookmark + overrides → candidate resolve 保存 icon；
Homepage Adapter 写入留待 Phase T。
"""

from flask import jsonify, request

from .. import candidates, db, dispatcher, errors, materialize
from ..search import from_browser
from ..integrations.homepage import adapter as homepage_adapter
from ..integrations.homepage.safe_write import SafeWriteError
from . import api_bp, current_paths


def _filename_preflight(paths, context) -> list[str]:
    """S-011：返回与当前 Search Context 相关的已占用 filename（scoped，不返回 Icon ID）。"""
    terms = context.match_terms()
    conn = db.connect(paths)
    try:
        rows = conn.execute("SELECT filename FROM icon WHERE status = 'active'").fetchall()
    finally:
        conn.close()
    name = (context.name or "").lower()
    occupied = []
    for row in rows:
        lower = row["filename"].lower()
        if (name and name in lower) or any(term in lower for term in terms):
            occupied.append(row["filename"])
    return occupied[:20]


@api_bp.post("/browser/init")
def browser_init():
    paths = current_paths()
    body = request.get_json(silent=True) or {}
    context = from_browser(
        url=body.get("url"),
        domain=body.get("domain"),
        title=body.get("title"),
        description=body.get("description"),
        name=body.get("name"),
        keywords=body.get("keywords"),
        icon_hints=body.get("icon_hints"),
    )
    dispatch_result = dispatcher.dispatch_search(paths, context)
    group = candidates.build_candidate_group(
        context, dispatch_result, supersede_group_id=body.get("supersede_group_id")
    )
    group_id = group["group_id"]
    store = candidates.get_store()
    group_obj = store.get_group(group_id)
    candidate_list = group_obj.candidates if group_obj else []
    items, position = materialize.materialize_range_until(
        paths, group_id, candidate_list, store, target=10, start=0
    )
    return jsonify({
        "candidate_data": {
            "group_id": group_id,
            "items": items,
            "position": position,
            "total": len(candidate_list),
        },
        "homepage_data": homepage_adapter.homepage_init_data(
            paths, url=body.get("url"), name=body.get("title"), href=body.get("url")
        ),
        "filename_preflight": _filename_preflight(paths, context),
    })


@api_bp.post("/browser/submit")
def browser_submit():
    paths = current_paths()
    body = request.get_json(silent=True) or {}
    bookmark = body.get("bookmark") or {}
    overrides = body.get("overrides") or {}
    candidate_id = bookmark.get("icon")
    if not candidate_id:
        raise errors.ApiError(400, "missing_icon", "缺少 icon candidate_id")
    located = candidates.get_store().locate_candidate(candidate_id)
    if located is None:
        raise errors.ApiError(404, "candidate_not_found", "候选不存在或已过期")
    group_id, _candidate, _asset = located
    try:
        saved = materialize.save_candidate(
            paths,
            group_id,
            candidate_id,
            filename=overrides.get("filename"),
            force_overwrite=overrides.get("force_overwrite") is True,
        )
    except materialize.SaveError as error:
        raise errors.ApiError(400, error.code, str(error)) from error
    icon_id = saved["icon_id"]
    homepage_result = {"written": False}
    try:
        homepage_adapter.write_bookmark(
            paths,
            group=bookmark.get("group") or "",
            name=bookmark.get("name") or "",
            href=bookmark.get("href") or "",
            icon_id=icon_id,
            description=bookmark.get("description"),
            abbr=bookmark.get("abbr"),
        )
        homepage_result = {"written": True}
    except homepage_adapter.IntegrationNotReady:
        homepage_result = {"written": False, "code": "integration_not_ready"}
    except SafeWriteError as error:
        homepage_result = {"written": False, "code": error.code}
    return jsonify({
        "icon_id": icon_id,
        "stable_url": "/" + icon_id,
        "homepage": homepage_result,
    })
