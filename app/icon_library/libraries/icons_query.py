"""Git 图标只读查询：列表、搜索与筛选（PRD 13.7）。批次 8。

提供 `GET /api/icons` 的游标分页查询：display_name NOCASE 排序、
来源/搜索词/匹配字段/格式多选筛选、游标翻页；服务端硬限
LIMIT <= 180，缺省 60，超限截断不报错。
"""

from .. import db, errors
from ..config import AppPaths
from ..names import ALLOWED_FORMATS, _FORMAT_ALIASES, derived_format

MAX_PAGE_SIZE = 180
DEFAULT_PAGE_SIZE = 60
_VALID_FIELDS = ("display_name", "original_name", "both")
_ALIAS_SUFFIXES = {
    target: [f".{alias}" for alias, mapped in _FORMAT_ALIASES.items()
             if mapped == target]
    for target in ALLOWED_FORMATS
}


def normalize_source(value: str | None) -> str:
    """规范化 source 参数：all / upload / {library_id}；非法 → 400。"""
    if not value:
        return "all"
    if value == "all" or value == "upload":
        return value
    from ..ids import normalize_external_id

    library_id = normalize_external_id(value)
    if library_id is None or not library_id.startswith("L_"):
        raise errors.ApiError(400, "invalid_source", "未知来源筛选值")
    return library_id


def normalize_fields(value: str | None) -> str:
    if not value:
        return "display_name"
    if value not in _VALID_FIELDS:
        raise errors.ApiError(400, "invalid_fields", "未知匹配字段")
    return value


def normalize_formats(value: str | None) -> list[str] | None:
    """逗号分隔多选；格式必须属于允许格式，非法 → 400。"""
    if not value:
        return None
    formats = []
    for raw in value.split(","):
        fmt = raw.strip().lower()
        if fmt not in ALLOWED_FORMATS:
            raise errors.ApiError(400, "invalid_formats", "未知格式")
        if fmt not in formats:
            formats.append(fmt)
    return formats or None


def normalize_initial(value: str | None) -> str | None:
    """规范化 initial 参数：单字母 A-Z（大小写不敏感）或 '#'（非字母开头）。"""
    if not value:
        return None
    value = value.strip()
    if value == "#":
        return "#"
    if len(value) == 1 and value.isascii() and value.isalpha():
        return value.upper()
    raise errors.ApiError(400, "invalid_initial", "首字母必须是 A-Z 或 #")


def normalize_page_size(value: str | None) -> int:
    if not value:
        return DEFAULT_PAGE_SIZE
    try:
        size = int(value)
    except (TypeError, ValueError):
        raise errors.ApiError(400, "invalid_page_size", "页大小必须是整数")
    if size < 1:
        raise errors.ApiError(400, "invalid_page_size", "页大小必须为正整数")
    return min(size, MAX_PAGE_SIZE)


def normalize_page(value: str | None) -> int | None:
    """规范化 page 参数：正整数页码；缺省 None（游标模式）；非法 → 400。"""
    if not value:
        return None
    try:
        page = int(value)
    except (TypeError, ValueError):
        raise errors.ApiError(400, "invalid_page", "页码必须是整数")
    if page < 1:
        raise errors.ApiError(400, "invalid_page", "页码必须为正整数")
    return page


def query_icons(
    paths: AppPaths,
    *,
    page_size: int = DEFAULT_PAGE_SIZE,
    page: int | None = None,
    source: str = "all",
    q: str = "",
    fields: str = "display_name",
    formats: list[str] | None = None,
    initial: str | None = None,
    after_display_name: str | None = None,
    after_icon_id: str | None = None,
    exclude_libraries: frozenset[str] | None = None,
) -> dict:
    """按 PRD 13.7 执行分页查询，返回 {"items", "next_cursor", "total_count"}。

    `exclude_libraries`：发布恢复失败（core_error）的 Library 图标不参与
    管理列表展示（PRD 8.5.3“停止该 Library 的管理读取”）。
    `page` 与 `after_*` 游标互斥：传 `page` 时按「页码 + 动态 offset」定位
    （决策记录：图标列表页码跳转与动态 Offset 分页）；缺省走游标模式。
    """
    if page is not None and (
        after_display_name is not None or after_icon_id is not None
    ):
        raise errors.ApiError(
            400, "conflicting_pagination", "page 与游标参数不能同时使用"
        )
    conditions = ["i.user_status = 'alive' AND i.source_status = 'alive'"]
    params: list = []

    if exclude_libraries:
        conditions.append(
            "i.library_id NOT IN ("
            + ",".join("?" for _ in exclude_libraries)
            + ")"
        )
        params.extend(sorted(exclude_libraries))

    if source == "upload":
        conditions.append("i.library_id = 'upload'")
    elif source != "all":
        conditions.append("i.library_id = ?")
        params.append(source)

    if q:
        escaped = (
            q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        pattern = f"%{escaped}%"
        if fields == "display_name":
            conditions.append("i.display_name LIKE ? ESCAPE '\\' COLLATE NOCASE")
            params.append(pattern)
        elif fields == "original_name":
            conditions.append("i.original_name LIKE ? ESCAPE '\\' COLLATE NOCASE")
            params.append(pattern)
        else:
            conditions.append(
                "(i.display_name LIKE ? ESCAPE '\\' COLLATE NOCASE"
                " OR i.original_name LIKE ? ESCAPE '\\' COLLATE NOCASE)"
            )
            params.extend([pattern, pattern])

    if formats:
        like_clauses = []
        for fmt in formats:
            suffixes = [f".{fmt}"] + _ALIAS_SUFFIXES.get(fmt, [])
            for suffix in suffixes:
                like_clauses.append("i.original_name LIKE ? COLLATE NOCASE")
                params.append("%" + suffix)
        conditions.append("(" + " OR ".join(like_clauses) + ")")

    if initial == "#":
        conditions.append("i.display_name NOT GLOB '[A-Za-z]*'")
    elif initial:
        conditions.append("i.display_name LIKE ? COLLATE NOCASE")
        params.append(initial + "%")

    if after_display_name is not None and after_icon_id is not None:
        conditions.append(
            "(i.display_name COLLATE NOCASE > ?"
            " OR (i.display_name COLLATE NOCASE = ? AND i.icon_id > ?))"
        )
        params.extend([after_display_name, after_display_name, after_icon_id])

    limit = min(page_size, MAX_PAGE_SIZE)
    where_sql = " AND ".join(conditions)
    base_sql = (
        "SELECT i.icon_id, i.library_id, i.original_name, i.display_name,"
        " i.content_hash, i.source_status, i.user_status, l.source_path,"
        " lib.display_name AS library_name"
        " FROM icon i"
        " JOIN icon_location l"
        "   ON l.icon_id = i.icon_id AND l.library_id = i.library_id"
        " LEFT JOIN library lib ON lib.library_id = i.library_id"
        " WHERE " + where_sql
        + " ORDER BY i.display_name COLLATE NOCASE ASC, i.icon_id ASC"
    )

    conn = db.connect(paths)
    try:
        total = conn.execute(
            "SELECT COUNT(*) FROM icon i WHERE " + where_sql, params
        ).fetchone()[0]
        if page is not None:
            offset = (page - 1) * limit
            rows = conn.execute(
                base_sql + " LIMIT ? OFFSET ?", params + [limit + 1, offset]
            ).fetchall()
        else:
            rows = conn.execute(
                base_sql + " LIMIT ?", params + [limit + 1]
            ).fetchall()
    finally:
        conn.close()

    items = [
        {
            "icon_id": row["icon_id"],
            "display_name": row["display_name"],
            "original_name": row["original_name"],
            "library_id": row["library_id"],
            "library_name": (
                "Upload" if row["library_id"] == "upload"
                else (row["library_name"] or "")
            ),
            "format": derived_format(row["original_name"]),
            "thumbnail_url": f"/api/icons/{row['icon_id']}/thumbnail",
            "source_status": row["source_status"],
            "user_status": row["user_status"],
            "source_path": row["source_path"],
        }
        for row in rows[:limit]
    ]
    next_cursor = None
    if len(rows) > limit:
        last = rows[limit - 1]
        next_cursor = {
            "after_display_name": last["display_name"],
            "after_icon_id": last["icon_id"],
        }
    return {"items": items, "next_cursor": next_cursor, "total_count": total}
