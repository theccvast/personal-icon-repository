"""Candidate 元数据列表与进程内 Candidate Group Store（Phase O、O-003~O-006）。

Candidate 是不进入 SQLite 的一次 Search 生命周期临时图标引用；Candidate Group
在进程内保存 group lifecycle / candidate IDs / raw result references /
materialization state，后端重启即失效。soft evaluation 做轻量相关性排序，
Local 与 Remote 不设固有优先级（O-004）。
"""

import logging
import os
import secrets
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from .ids import UPLOAD_SOURCE_ID
from . import errors, evaluation
from .providers import RawResult
from .search.context import CanonicalSearchContext
from .search.normalize import derive_domain

DEFAULT_TTL_SECONDS = 600


logger = logging.getLogger(__name__)

SWEEP_INTERVAL_SECONDS = 60


def _candidate_id() -> str:
    return "cand_" + secrets.token_hex(6)


def _group_id() -> str:
    return "grp_" + secrets.token_hex(6)


@dataclass
class Candidate:
    """一次搜索中的临时候选；来源名称只在投影时读取，不形成 Candidate 快照。"""

    candidate_id: str
    origin: str
    display_name: str
    icon_id: str | None = None
    provider_type: str | None = None
    source_id: str | None = None
    fetch_locator: dict | None = None
    metadata: dict = field(default_factory=dict)
    score: int = 0
    fetch_context: str | None = None
    page_url: str | None = None


@dataclass
class CandidateGroup:
    group_id: str
    candidates: list[Candidate]
    created_at: int
    ttl: int
    materialized: dict[str, "MaterializedAsset"] = field(default_factory=dict)
    temp_paths: list[str] = field(default_factory=list)


@dataclass
class MaterializedAsset:
    temp_original: str | None = None
    thumbnail: str | None = None
    content_hash: str | None = None
    format: str | None = None
    width: int | None = None
    height: int | None = None
    file_size: int | None = None
    final_url: str | None = None


def _candidate_domain(candidate: Candidate) -> str:
    if candidate.origin == "local":
        full, base = derive_domain(candidate.metadata.get("source_url"))
        return base or full or ""
    domain = candidate.metadata.get("domain")
    return str(domain) if domain else ""


def score_candidate(context: CanonicalSearchContext, candidate: Candidate) -> int:
    terms = context.match_terms()
    display = candidate.display_name or ""
    stem = Path(display).stem.lower()
    display_lower = display.lower()
    score = 0
    if terms and any(term == stem or term == display_lower for term in terms):
        score = max(score, 1000)
    domain = _candidate_domain(candidate)
    if domain and context.domain and domain in (context.domain, context.full_host):
        score = max(score, 900)
    if terms and any(term in display_lower for term in terms):
        score = max(score, 120)
    path = (candidate.metadata.get("path") or "").lower()
    if terms and path and any(term in path for term in terms):
        score = max(score, 80)
    url = (candidate.fetch_locator or {}).get("url", "") if candidate.fetch_locator else ""
    if terms and url and any(term in url.lower() for term in terms):
        score = max(score, 60)
    return score


def soft_evaluate(context: CanonicalSearchContext, candidates: list[Candidate]) -> list[Candidate]:
    """O-003：明显无关排除、明显相关排前、不确定保守保留；Local/Remote 不固定加分。"""
    scored = [(score_candidate(context, candidate), candidate) for candidate in candidates]
    kept = [
        (score if score > 0 else 1, candidate)
        for score, candidate in scored
        if score > 0 or candidate.fetch_context == "browser_auto_hint"
    ]
    kept.sort(key=lambda pair: (-pair[0], pair[1].display_name))
    for score, candidate in kept:
        candidate.score = score
    return [candidate for _, candidate in kept]


class CandidateGroupStore:
    def __init__(self, ttl: int = DEFAULT_TTL_SECONDS):
        self.ttl = ttl
        self._groups: dict[str, CandidateGroup] = {}
        self._lock = threading.Lock()

    def create_group(self) -> str:
        group_id = _group_id()
        with self._lock:
            self._groups[group_id] = CandidateGroup(
                group_id, [], int(time.time() * 1000), self.ttl
            )
        return group_id

    def add_candidate(self, group_id: str, candidate: Candidate) -> None:
        with self._lock:
            group = self._groups.get(group_id)
            if group is None:
                raise KeyError(group_id)
            group.candidates.append(candidate)

    def get_group(self, group_id: str) -> CandidateGroup | None:
        with self._lock:
            return self._groups.get(group_id)

    def set_materialized(self, group_id: str, candidate_id: str, asset: MaterializedAsset) -> None:
        with self._lock:
            group = self._groups.get(group_id)
            if group is None:
                raise KeyError(group_id)
            group.materialized[candidate_id] = asset

    def get_materialized(self, group_id: str, candidate_id: str) -> MaterializedAsset | None:
        with self._lock:
            group = self._groups.get(group_id)
            if group is None:
                return None
            return group.materialized.get(candidate_id)

    def add_temp_path(self, group_id: str, path: str) -> None:
        with self._lock:
            group = self._groups.get(group_id)
            if group is None:
                raise KeyError(group_id)
            group.temp_paths.append(path)

    def locate_candidate(
        self, candidate_id: str
    ) -> tuple[str, Candidate, MaterializedAsset | None] | None:
        """按 candidate_id 反查 (group_id, candidate, materialized_asset)。"""
        with self._lock:
            for group_id, group in self._groups.items():
                candidate = next(
                    (item for item in group.candidates if item.candidate_id == candidate_id),
                    None,
                )
                if candidate is not None:
                    return group_id, candidate, group.materialized.get(candidate_id)
        return None

    def close_group(self, group_id: str) -> None:
        """O-006：用户取消 / 新 Search 覆盖 / 完成保存时清理。"""
        with self._lock:
            group = self._groups.pop(group_id, None)
        if group is not None:
            _release_group_assets(group)


    def close_all_groups(self) -> int:
        """O-006：新 Search 覆盖旧 Group——关闭全部现存组并清理临时资源。"""
        with self._lock:
            group_ids = list(self._groups)
        for group_id in group_ids:
            self.close_group(group_id)
        return len(group_ids)

    def sweep_expired(self, now_ms: int | None = None) -> int:
        now = now_ms or int(time.time() * 1000)
        expired = []
        with self._lock:
            for group_id, group in list(self._groups.items()):
                if now - group.created_at >= group.ttl * 1000:
                    expired.append(group_id)
            for group_id in expired:
                group = self._groups.pop(group_id)
                _release_group_assets(group)
        return len(expired)


def _release_group_assets(group: CandidateGroup) -> None:
    for path in group.temp_paths:
        try:
            os.unlink(path)
        except OSError:
            pass
    group.temp_paths.clear()
    group.materialized.clear()


_store = CandidateGroupStore()


def get_store() -> CandidateGroupStore:
    return _store


class CandidateSweeper:
    """O-006：后台周期清理过期 Candidate Group 与 Temporary Asset。"""

    def __init__(self, store: CandidateGroupStore | None = None):
        self._store = store or _store
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run, name="candidate-sweeper", daemon=True
        )
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.wait(SWEEP_INTERVAL_SECONDS):
            try:
                self._store.sweep_expired()
            except Exception:
                logger.exception("Candidate Group 过期清理失败")

    def stop(self) -> None:
        self._stop.set()


_sweeper: CandidateSweeper | None = None


def start_candidate_sweeper(store: CandidateGroupStore | None = None) -> CandidateSweeper:
    global _sweeper
    if _sweeper is None:
        _sweeper = CandidateSweeper(store)
    return _sweeper

def candidate_to_dict(candidate: Candidate) -> dict:
    return {
        "candidate_id": candidate.candidate_id,
        "origin": candidate.origin,
        "display_name": candidate.display_name,
        "icon_id": candidate.icon_id,
        "provider_type": candidate.provider_type,
        "source_id": candidate.source_id,
        "fetch_locator": candidate.fetch_locator,
        "metadata": candidate.metadata,
        "score": candidate.score,
    }



def build_source_browse_candidate_group(
    raw_results,
    *,
    source_id: str,
    provider_type: str,
    store: CandidateGroupStore | None = None,
) -> str:
    """将单个 Source 的 Browse RawResult 转成 Candidate Group。

    Browse 不创建 Search Context、不检索 Local、不执行 Soft Evaluation；
    只按 Provider 返回顺序执行 Remote Hard Filter，再写入共享 Candidate Store。
    """
    store = store or _store
    results = list(raw_results or [])

    # 在 Hard Filter 之前检查每一条 Provider 结果，不能让错误 Source 的结果
    # 因文件格式或 Locator 不合格而被过滤，从而掩盖 Provider 身份越界。
    for result in results:
        if not isinstance(result, RawResult):
            raise errors.ApiError(
                502, "provider_invalid_result", "Provider Browse 返回了无效结果"
            )
        if result.source_id != source_id:
            raise errors.ApiError(
                502,
                "source_identity_mismatch",
                "Provider Browse 返回了不属于当前 Source 的结果",
            )
        if result.provider_type != provider_type:
            raise errors.ApiError(
                502,
                "provider_identity_mismatch",
                "Provider Browse 返回了不匹配的 Provider 类型",
            )
        if not isinstance(result.display_name, str) or not result.display_name.strip():
            raise errors.ApiError(
                502, "provider_invalid_result", "Provider Browse 返回了无效显示名称"
            )
        if not isinstance(result.fetch_locator, dict):
            raise errors.ApiError(
                502, "provider_invalid_result", "Provider Browse 返回了无效 Fetch Locator"
            )
        if not isinstance(result.metadata, dict):
            raise errors.ApiError(
                502, "provider_invalid_result", "Provider Browse 返回了无效 Metadata"
            )

    filtered = evaluation.hard_filter_remote(results)
    group_id = store.create_group()
    for result in filtered:
        store.add_candidate(
            group_id,
            Candidate(
                candidate_id=_candidate_id(),
                origin="remote",
                display_name=result.display_name,
                provider_type=result.provider_type,
                source_id=result.source_id,
                fetch_locator=dict(result.fetch_locator),
                metadata=dict(result.metadata),
            ),
        )
    return group_id


def build_candidate_group(
    context: CanonicalSearchContext,
    dispatch_result: dict,
    store: CandidateGroupStore | None = None,
    supersede_group_id: str | None = None,
) -> dict:
    """O 阶段对外入口：raw_results + local items → 过滤/排序后的 Candidate Group。

    O-006：新 Search 覆盖旧 Group——由调用方传入本次流程的上一个
    ``supersede_group_id``，只关闭该组；不全局作废其他入口（管理页 / 扩展）
    正在使用的组。
    """
    store = store or _store
    if supersede_group_id:
        store.close_group(supersede_group_id)
    remote = evaluation.hard_filter_remote(dispatch_result.get("raw_results", []))
    local_items = evaluation.hard_filter_local(dispatch_result.get("items", []))
    candidates: list[Candidate] = []
    for raw_result in remote:
        # Remote Candidate without a Source Identity cannot enter the save pipeline.
        if not raw_result.source_id:
            continue
        candidates.append(
            Candidate(
                candidate_id=_candidate_id(),
                origin="remote",
                display_name=raw_result.display_name,
                provider_type=raw_result.provider_type,
                source_id=raw_result.source_id,
                fetch_locator=raw_result.fetch_locator,
                metadata=dict(raw_result.metadata),
            )
        )
    # Browser Hint 是页面明确声明的临时 URL 候选：固定归 Upload Identity，
    # 但仍以 Remote Candidate 的方式物化；Fetch 安全上下文单独标记。
    page_url = context.url or ""
    try:
        page = urlsplit(page_url)
        _ = page.port
        valid_page_url = (
            page.scheme.lower() in ("http", "https")
            and bool(page.netloc)
            and bool(page.hostname)
            and page.username is None
            and page.password is None
        )
    except ValueError:
        valid_page_url = False
    if context.input_origin == "browser_extension" and valid_page_url:
        page_host = page.hostname.lower()
        hint_domain = context.domain or context.full_host or page_host
        seen_hints = set()
        for hint in context.icon_hints:
            hint_url = hint.get("url") if isinstance(hint, dict) else None
            if not hint_url or hint_url in seen_hints:
                continue
            seen_hints.add(hint_url)
            try:
                path_name = urlsplit(hint_url).path.rsplit("/", 1)[-1]
            except ValueError:
                path_name = ""
            candidates.append(
                Candidate(
                    candidate_id=_candidate_id(),
                    origin="remote",
                    display_name=path_name or "favicon",
                    source_id=UPLOAD_SOURCE_ID,
                    fetch_locator={"url": hint_url},
                    metadata={
                        "domain": hint_domain,
                        "browser_hint": {
                            "rel": hint.get("rel", ""),
                            "sizes": hint.get("sizes", ""),
                            "type": hint.get("type", ""),
                        },
                    },
                    fetch_context="browser_auto_hint",
                    page_url=page_url,
                )
            )

    for item in local_items:
        # Formal Local Icon rows must retain their persisted Source Identity.
        # Do not manufacture an Upload fallback for malformed search results.
        source_id = item.get("source_id")
        icon_id = item.get("icon_id")
        if not source_id or not icon_id:
            continue
        candidates.append(
            Candidate(
                candidate_id=_candidate_id(),
                origin="local",
                display_name=item["filename"],
                icon_id=icon_id,
                source_id=source_id,
                metadata={
                    "matched_by": item.get("matched_by"),
                    "source_url": item.get("source_url"),
                },
            )
        )
    ranked = soft_evaluate(context, candidates)
    group_id = store.create_group()
    for candidate in ranked:
        store.add_candidate(group_id, candidate)
    return {"group_id": group_id, "items": [candidate_to_dict(candidate) for candidate in ranked]}
