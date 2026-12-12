"""Search 入口 API（Phase Q、Q-001~Q-004）。

Simple / Advanced / Browser 共用同一 pipeline：dispatcher → Candidate Group →
按需 Materialize。分页/补位由 `POST /api/search/next` 提供；`POST /api/candidate/resolve`
只做候选有效性验证；`POST /api/candidate/save` 复用统一的 `materialize.save_candidate`。
"""

import time
from pathlib import Path

from flask import jsonify, request, send_file

from .. import candidates, db, dispatcher, errors, materialize
from ..search import from_advanced, from_browser, normalize_simple
from . import api_bp, current_paths

DEFAULT_BATCH = 10
MAX_BATCH = 50


def _limit(value, maximum: int) -> int:
    try:
        val = int(value)
    except (TypeError, ValueError):
        val = DEFAULT_BATCH
    return max(1, min(val, maximum))


def _build_context(body):
    origin = (body.get("origin") or body.get("input_origin") or "simple").lower()
    if origin == "advanced":
        return from_advanced(
            name=body.get("name"),
            domain=body.get("domain"),
            keywords=body.get("keywords"),
            description=body.get("description"),
        )
    if origin == "browser":
        return from_browser(
            url=body.get("url"),
            domain=body.get("domain"),
            title=body.get("title"),
            description=body.get("description"),
            icon_hints=body.get("icon_hints"),
        )
    return normalize_simple(body.get("input") or body.get("raw_input") or "")


def _group_candidates(group_id: str):
    store = candidates.get_store()
    group = store.get_group(group_id)
    if group is None:
        raise errors.ApiError(404, "group_not_found", "候选组不存在或已过期")
    now_ms = int(time.time() * 1000)
    if now_ms - group.created_at >= group.ttl * 1000:
        raise errors.ApiError(404, "group_not_found", "候选组已过期")
    return store, group, group.candidates


@api_bp.post("/search")
def search():
    paths = current_paths()
    body = request.get_json(silent=True) or {}
    context = _build_context(body)
    dispatch_result = dispatcher.dispatch_search(paths, context)
    group = candidates.build_candidate_group(
        context, dispatch_result, supersede_group_id=body.get("supersede_group_id")
    )
    group_id = group["group_id"]
    store, _group, cand_list = _group_candidates(group_id)
    target = _limit(body.get("target") or DEFAULT_BATCH, MAX_BATCH)
    items, position = materialize.materialize_range_until(
        paths, group_id, cand_list, store, target=target, start=0
    )
    return jsonify({
        "group_id": group_id,
        "items": items,
        "position": position,
        "total": len(cand_list),
    })


@api_bp.post("/search/next")
def search_next():
    paths = current_paths()
    body = request.get_json(silent=True) or {}
    group_id = body.get("group_id")
    store, _group, cand_list = _group_candidates(group_id)
    try:
        start = int(body.get("position") or 0)
    except (TypeError, ValueError):
        raise errors.ApiError(400, "invalid_position", "position 必须为整数")
    if start < 0:
        raise errors.ApiError(400, "invalid_position", "position 必须为非负整数")
    target = _limit(body.get("target") or DEFAULT_BATCH, MAX_BATCH)
    items, position = materialize.materialize_range_until(
        paths, group_id, cand_list, store, target=target, start=start
    )
    return jsonify({
        "group_id": group_id,
        "items": items,
        "position": position,
        "total": len(cand_list),
    })


@api_bp.post("/candidate/resolve")
def candidate_resolve():
    paths = current_paths()
    body = request.get_json(silent=True) or {}
    group_id = body.get("group_id")
    candidate_id = body.get("candidate_id")
    store, _group, cand_list = _group_candidates(group_id)
    candidate = next((item for item in cand_list if item.candidate_id == candidate_id), None)
    if candidate is None:
        raise errors.ApiError(404, "candidate_not_found", "候选不存在")

    if candidate.origin == "local":
        conn = db.connect(paths)
        try:
            row = conn.execute(
                "SELECT status, file_status FROM icon WHERE icon_id = ?",
                (candidate.icon_id,),
            ).fetchone()
        finally:
            conn.close()
        if row is None or row["status"] != "active" or row["file_status"] != "available":
            raise errors.ApiError(400, "candidate_unavailable", "本地图标不可用")
        return jsonify({
            "resolved": True,
            "origin": "local",
            "candidate_id": candidate_id,
        })

    asset = store.get_materialized(group_id, candidate_id)
    if asset is None or not asset.temp_original:
        raise errors.ApiError(400, "candidate_not_materialized", "候选尚未物化")
    return jsonify({
        "resolved": True,
        "origin": "remote",
        "candidate_id": candidate_id,
    })


@api_bp.post("/candidate/save")
def candidate_save():
    """F-001：管理页统一保存入口；来源信息只从后端 Candidate 读取。"""
    paths = current_paths()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise errors.ApiError(400, "invalid_request", "请求体必须为 JSON 对象")

    allowed_fields = {"group_id", "candidate_id", "filename", "force_overwrite"}
    unexpected_fields = sorted(set(body) - allowed_fields)
    if unexpected_fields:
        raise errors.ApiError(
            400,
            "unexpected_fields",
            "请求包含不支持的字段",
            details={"fields": unexpected_fields},
        )

    group_id = body.get("group_id")
    if not isinstance(group_id, str) or not group_id.strip():
        raise errors.ApiError(400, "missing_group_id", "缺少有效的 group_id")

    candidate_id = body.get("candidate_id")
    if not isinstance(candidate_id, str) or not candidate_id.strip():
        raise errors.ApiError(400, "missing_candidate_id", "缺少有效的 candidate_id")

    filename = body.get("filename")
    if filename is not None and not isinstance(filename, str):
        raise errors.ApiError(400, "invalid_filename", "filename 必须为字符串")

    force_overwrite = body.get("force_overwrite", False)
    if not isinstance(force_overwrite, bool):
        raise errors.ApiError(
            400, "invalid_force_overwrite", "force_overwrite 必须为布尔值"
        )

    store, _group, candidate_list = _group_candidates(group_id)
    candidate = next(
        (item for item in candidate_list if item.candidate_id == candidate_id),
        None,
    )
    if candidate is None:
        raise errors.ApiError(404, "candidate_not_found", "候选不存在")

    try:
        saved = materialize.save_candidate(
            paths,
            group_id,
            candidate_id,
            filename=filename,
            force_overwrite=force_overwrite,
            store=store,
        )
    except materialize.SaveError as error:
        raise errors.ApiError(400, error.code, str(error)) from error

    return jsonify({
        "saved": True,
        "icon_id": saved["icon_id"],
        "overwritten": saved["overwritten"],
        "origin": saved["origin"],
    })


@api_bp.get("/candidates/<group_id>/<candidate_id>/thumbnail")
def candidate_thumbnail(group_id, candidate_id):
    """候选临时缩略图访问：查内存 CandidateGroupStore，不查 SQLite。

    Group 关闭 / 过期 / 候选未物化 / 临时缩略图已清理时返回 404。
    """
    store = candidates.get_store()
    group = store.get_group(group_id)
    if group is None:
        raise errors.ApiError(404, "group_not_found", "候选组不存在或已过期")
    now_ms = int(time.time() * 1000)
    if now_ms - group.created_at >= group.ttl * 1000:
        raise errors.ApiError(404, "group_not_found", "候选组已过期")
    asset = store.get_materialized(group_id, candidate_id)
    if asset is None or not asset.thumbnail:
        raise errors.ApiError(404, "candidate_not_materialized", "候选尚未物化或临时缩略图已失效")
    thumb = Path(asset.thumbnail)
    if not thumb.is_file():
        raise errors.ApiError(404, "candidate_not_materialized", "临时缩略图已失效")
    return send_file(thumb, mimetype="image/webp")


@api_bp.post("/search/cancel")
def search_cancel():
    """O-006：用户取消——关闭候选组并清理 Temporary Asset。"""
    body = request.get_json(silent=True) or {}
    group_id = body.get("group_id")
    if not group_id:
        raise errors.ApiError(400, "missing_group_id", "缺少候选组 ID")
    store = candidates.get_store()
    if store.get_group(group_id) is None:
        raise errors.ApiError(404, "group_not_found", "候选组不存在或已过期")
    store.close_group(group_id)
    return jsonify({"ok": True})