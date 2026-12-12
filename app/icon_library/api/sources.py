"""Source 入口 API（K-003、K-004、L-008）。

`/api/sources` 管理 2.0 Source 配置；Provider-specific config 由 Provider 校验。
`/api/sources/{id}/browse`（R-008）仅对可枚举 Provider 开放浏览。
"""

from dataclasses import asdict

from flask import jsonify, request

from .. import errors, source
from .. import github_provider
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
    paths = current_paths()
    source_id = _resolve_source_id(raw_id)
    item = source.get_configured_source(paths, source_id)
    provider = get_provider(item["provider_type"])
    if provider is None or not hasattr(provider, "browse"):
        raise errors.ApiError(400, "provider_not_browsable", "该来源不支持浏览")
    try:
        results = provider.browse(item)
    except Exception:
        raise errors.ApiError(502, "browse_failed", "来源浏览失败")
    return jsonify({"items": [asdict(result) for result in results]})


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
