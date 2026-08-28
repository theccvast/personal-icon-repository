"""PIR Search 子包（PRD Search 主线、Phase J）。

J 阶段提供 CanonicalSearchContext、Simple Search Normalizer、Advanced /
Browser 上下文构造、icon_fts 索引维护与 Local Search Core。
Remote Source / Provider / Candidate 由后续 Phase K 接入。
"""

from .context import CanonicalSearchContext, from_advanced, from_browser
from .fts import rebuild_index, remove_index, upsert_index
from .local import search_local
from .normalize import derive_domain, normalize_simple

__all__ = [
    "CanonicalSearchContext",
    "derive_domain",
    "from_advanced",
    "from_browser",
    "normalize_simple",
    "rebuild_index",
    "remove_index",
    "search_local",
    "upsert_index",
]
