"""Search Dispatcher（K-005）。

一次 Search：Local + 所有 enabled Remote Source + applicable URL Resolver 并行，
整体 Search Deadline；单 Provider timeout / error 本轮无结果、不中断其他来源、
正常 Search 不逐来源告警。K 阶段内置 Provider/Resolver 为空，出口为聚合
`RawResults` + 本地 items + 每来源诊断，Hard Filter / Soft Evaluation 由后续
Phase O 承接。
"""

import concurrent.futures
import json
import logging

from . import db
from . import resolvers
from .config import AppPaths
from .providers import get_provider
from .search import search_local
from .search.context import CanonicalSearchContext

logger = logging.getLogger(__name__)

DEFAULT_DEADLINE_SECONDS = 5.0


def _enabled_sources(paths: AppPaths) -> list[dict]:
    conn = db.connect(paths)
    try:
        rows = conn.execute("SELECT * FROM source WHERE enabled = 1").fetchall()
        result = []
        for row in rows:
            item = dict(row)
            try:
                item["config"] = json.loads(item["config"] or "{}")
            except (TypeError, ValueError):
                item["config"] = {}
            result.append(item)
        return result
    finally:
        conn.close()


def _run_provider(provider, context: CanonicalSearchContext, source: dict):
    return list(provider.search(context, source) or [])


def dispatch_search(
    paths: AppPaths, context: CanonicalSearchContext, deadline: float = DEFAULT_DEADLINE_SECONDS
) -> dict:
    local_items = search_local(paths, context)
    sources = _enabled_sources(paths)
    raw_results = []
    diagnostics: dict[str, str] = {}

    executor = concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(sources)))
    futures = {}
    try:
        for source in sources:
            provider = get_provider(source["provider_type"])
            if provider is None:
                diagnostics[source["source_id"]] = "unknown_provider"
                continue
            futures[executor.submit(_run_provider, provider, context, source)] = source["source_id"]

        try:
            for future in concurrent.futures.as_completed(futures, timeout=deadline):
                source_id = futures[future]
                try:
                    raw_results.extend(future.result())
                    diagnostics[source_id] = "ok"
                except Exception:
                    logger.exception("Provider 检索失败 source=%s", source_id)
                    diagnostics[source_id] = "error"
        except concurrent.futures.TimeoutError:
            for future, source_id in futures.items():
                if not future.done():
                    diagnostics[source_id] = "timeout"
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    # Resolver 结果（第一版注册表为空；无内置 resolver 时为 []; N-002 并入 raw_results）
    raw_results.extend(resolvers.resolve_icon(context))

    return {"items": local_items, "raw_results": raw_results, "diagnostics": diagnostics}
