"""Local Search Core（J-007、J-008）。

以 `icon` 表为事实来源，先高置信 evidence（filename exact / domain exact），再用
FTS5 / BM25 做 partial 相关度；不冻结固定字段权重。Hash 不参与普通身份排序。
"""

import sqlite3
from pathlib import Path

from .. import db
from ..config import AppPaths
from .context import CanonicalSearchContext
from .normalize import derive_domain

_LIMIT = 50


def search_local(paths: AppPaths, context: CanonicalSearchContext, limit: int = _LIMIT) -> list[dict]:
    terms = context.match_terms()
    domain = (context.domain or "").lower()
    conn = db.connect(paths)
    try:
        icons = conn.execute(
            "SELECT icon_id, source_id, filename, content_hash, source_url, file_status"
            " FROM icon WHERE status = 'active'"
        ).fetchall()
        fts_scores = _fts_scores(conn, terms)
    finally:
        conn.close()

    results = []
    for icon in icons:
        score, matched_by = _score(icon, terms, domain)
        fts = fts_scores.get(icon["icon_id"])
        if score == 0 and fts is not None and fts > 0:
            score, matched_by = fts, "fts"
        if score > 0:
            results.append(
                {
                    "icon_id": icon["icon_id"],
                    "source_id": icon["source_id"],
                    "filename": icon["filename"],
                    "file_status": icon["file_status"],
                    "source_url": icon["source_url"],
                    "score": score,
                    "matched_by": matched_by,
                }
            )
    results.sort(key=lambda row: (-row["score"], row["filename"]))
    return results[:limit]


def _score(icon, terms: list[str], domain: str):
    filename = icon["filename"].lower()
    stem = Path(filename).stem
    full_host, base_domain = derive_domain(icon["source_url"])
    icon_domains = {d for d in (full_host.lower(), base_domain.lower()) if d}

    if terms and any(t == stem or t == filename for t in terms):
        return 1000, "filename_exact"
    if domain and domain in icon_domains:
        return 900, "domain_exact"
    if terms and (any(t in filename for t in terms) or any(t in stem for t in terms)):
        return 100, "filename_partial"
    if domain and any(domain in d or d in domain for d in icon_domains):
        return 80, "domain_partial"
    return 0, None


def _fts_scores(conn, terms: list[str]) -> dict:
    if not terms:
        return {}
    match_query = " OR ".join(f'"{t.replace(chr(34), "")}"' for t in terms)
    try:
        rows = conn.execute(
            "SELECT icon_id, bm25(icon_fts) AS s FROM icon_fts WHERE icon_fts MATCH ?",
            (match_query,),
        ).fetchall()
    except sqlite3.OperationalError:
        return {}
    return {row["icon_id"]: -row["s"] for row in rows}
