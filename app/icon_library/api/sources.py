"""Source 入口 API（K-003、K-004）。

`/api/sources` 管理 2.0 Source 配置；Provider-specific config 由 Provider 校验。
"""

from flask import jsonify, request

from .. import errors, source
from .. import github_provider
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
    item = source.create_source(
        current_paths(),
        name=body.get("name"),
        source_type=body.get("source_type"),
        provider_type=body.get("provider_type"),
        config=body.get("config"),
        builtin=False,
    )
    return jsonify(item), 201


@api_bp.post("/sources/preflight")
def preflight_source():
    body = request.get_json(silent=True) or {}
    result = github_provider.preflight(body.get("repository_url"))
    return jsonify(result)


@api_bp.patch("/sources/<raw_id>")
def update_source(raw_id):
    source_id = _resolve_source_id(raw_id)
    body = request.get_json(silent=True) or {}
    item = source.update_source(
        current_paths(),
        source_id,
        enabled=body.get("enabled"),
        config=body.get("config"),
    )
    return jsonify(item)


@api_bp.delete("/sources/<raw_id>")
def delete_source(raw_id):
    source_id = _resolve_source_id(raw_id)
    source.delete_source(current_paths(), source_id)
    return "", 204
