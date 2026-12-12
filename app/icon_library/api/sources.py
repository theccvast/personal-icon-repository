"""Source 入口 API（K-003、K-004、L-008、F-002）。

`/api/sources` 管理 2.0 Source 配置；Provider-specific config 由 Provider 校验。
`/api/sources/{id}/browse` 将单个 Source 的结果转入共享 Candidate Group。
"""

from flask import jsonify, request

from .. import candidates, errors, github_provider, materialize, source
from ..providers import get_provider
from ..ids import normalize_external_id
from . import api_bp, current_paths


def _resolve_source_id(raw: str) -> str:
    source_id = normalize_external_id(raw)
    if source_id is None or not source_id.startswith("S_"):
        raise errors.ApiError(404, "source_not_found", "来源不存在")
    return source_id


@api_bp.get("/sources")
def list_sources():
    return jsonify({"items": source.list_sources(current_paths())})


@api_bp.post("/sources")
def create_source():
    body = request.get_json(silent=True) or {}
    item, created = source.create_source(
        current_paths(),
        name=body.get("name"),
        source_type=body.get("source_type"),
        provider_type=body.get("provider_type"),
        config=body.get("config"),
        builtin=False,
        return_created=True,
    )
    return jsonify(item), 201 if created else 200


@api_bp.post("/sources/preflight")
def preflight_source():
    body = request.get_json(silent=True) or {}
    result = github_provider.preflight(body.get("repository_url"))
    return jsonify(result)


@api_bp.get("/sources/<raw_id>/browse")
def browse_source(raw_id):
    """F-002：Source Browse 进入统一 Candidate / Materialization 流程。"""
    paths = current_paths()
    source_id = _resolve_source_id(raw_id)
    item = source.get_configured_source(paths, source_id)

    if item["enabled"] != 1:
        raise errors.ApiError(409, "source_disabled", "已停用的来源不能浏览")

    provider = get_provider(item["provider_type"])
    browse = getattr(provider, "browse", None) if provider is not None else None
    if not callable(browse):
        raise errors.ApiError(400, "provider_not_browsable", "该来源不支持浏览")

    try:
        raw_results = list(browse(item) or [])
    except Exception as error:
        raise errors.ApiError(502, "browse_failed", "来源浏览失败") from error

    store = candidates.get_store()
    group_id = candidates.build_source_browse_candidate_group(
        raw_results,
        source_id=source_id,
        provider_type=item["provider_type"],
        store=store,
    )
    group = store.get_group(group_id)
    items, position = materialize.materialize_range_until(
        paths,
        group_id,
        group.candidates,
        store,
        target=materialize.DEFAULT_TARGET,
        start=0,
    )
    return jsonify({
        "group_id": group_id,
        "items": items,
        "position": position,
        "total": len(group.candidates),
    })


@api_bp.patch("/sources/<raw_id>")
def update_source(raw_id):
    source_id = _resolve_source_id(raw_id)
    body = request.get_json(silent=True) or {}
    item = source.update_source(
        current_paths(),
        source_id,
        name=body.get("name"),
        enabled=body.get("enabled"),
        config=body.get("config"),
    )
    return jsonify(item)


@api_bp.delete("/sources/<raw_id>")
def delete_source(raw_id):
    source_id = _resolve_source_id(raw_id)
    source.remove_provider_configuration(current_paths(), source_id)
    return "", 204
