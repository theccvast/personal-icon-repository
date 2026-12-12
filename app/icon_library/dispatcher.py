"""Search Dispatcher（K-005）。

一次 Search：Local + 所有 enabled Remote Source + applicable URL Resolver 并行，
整体 Search Deadline；单 Provider timeout / error 本轮无结果、不中断其他来源、
正常 Search 不逐来源告警。K 阶段内置 Provider/Resolver 为空，出口为聚合
`RawResults` + 本地 items + 每来源诊断，Hard Filter / Soft Evaluation 由后续
Phase O 承接。
"""

import concurrent.futures
import logging

from .config import AppPaths
from .providers import get_provider
from .search import search_local
from .search.context import CanonicalSearchContext
from .source import list_enabled_sources

logger = logging.getLogger(__name__)

DEFAULT_DEADLINE_SECONDS = 5.0


def _enabled_sources(paths: AppPaths) -> list[dict]:
    return list_enabled_sources(paths)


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
            # SourceStore 是主要筛选边界；Dispatcher 再做一次防御性校验，
            # 避免 Upload / 已移除配置 / 停用来源进入 Provider 调用。
            if (
                source.get("source_type") not in ("git", "api", "resolver")
                or source.get("configured") is not True
                or source.get("enabled") != 1
                or not isinstance(source.get("config"), dict)
            ):
                continue
            provider = get_provider(source.get("provider_type"))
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

    return {"items": local_items, "raw_results": raw_results, "diagnostics": diagnostics}
