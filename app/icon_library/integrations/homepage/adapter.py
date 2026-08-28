"""Homepage Adapter 业务核心（T-004~T-009）。

职责边界：只负责 Homepage `bookmarks.yaml` 的读取、预检、最终复检与写入规则；
不参与图标检索/排序/冲突决策。写入前的安全持久化（journal/backup/manifest +
same-fs temp + atomic replace）由 ``safe_write.py`` 负责。
"""

from urllib.parse import urlparse

from ruamel.yaml.comments import CommentedMap, CommentedSeq

from . import config as homepage_config
from .yaml_io import load_document


def _bookmarks_path(paths):
    """Homepage bookmarks.yaml 绝对路径；缺失则抛 IntegrationNotReady。"""
    config_dir = homepage_config.homepage_config_dir()
    if config_dir is None:
        raise IntegrationNotReady("homepage_config_dir 未配置")
    path = config_dir / "bookmarks.yaml"
    if not path.is_file():
        raise IntegrationNotReady("bookmarks.yaml 不存在")
    return path


class IntegrationNotReady(RuntimeError):
    """T-002：config dir 存在但 bookmarks.yaml 缺失时返回的状态。"""


def _registrable_domain(value: str) -> str:
    """提取可注册域名（同主域名判断，T-005）。失败返回原 host。"""
    if not value:
        return ""
    try:
        from tldextract import extract

        ext = extract(value)
        return ext.registrable_domain or ext.domain
    except Exception:
        parsed = urlparse(value if "://" in value else "//" + value)
        return (parsed.hostname or "").lower()


def read_groups(paths) -> list[str]:
    """T-004：返回当前 Group 名称列表（按文件出现顺序）。"""
    data = load_document(_bookmarks_path(paths))
    return _groups_from(data)


def _groups_from(data) -> list[str]:
    groups = []
    for item in data or []:
        if isinstance(item, CommentedMap) and len(item) == 1:
            groups.append(next(iter(item.keys())))
    return groups


def _bookmarks_for_group(data, group: str) -> list[CommentedMap] | None:
    for item in data or []:
        if isinstance(item, CommentedMap) and group in item:
            value = item[group]
            return list(value) if isinstance(value, CommentedSeq) else []
    return None


def _group_layout(data, group: str) -> tuple[bool, CommentedMap, CommentedSeq]:
    """返回 (group_exists, group_map, group_seq)。

    group 存在时返回其单键 map 与 value 序列；不存在时返回 (False, None, None)。
    """
    for item in data or []:
        if isinstance(item, CommentedMap) and group in item:
            value = item[group]
            seq = value if isinstance(value, CommentedSeq) else CommentedSeq()
            return True, item, seq
    return False, None, None


def _iter_bookmarks(data):
    """迭代所有 (group, name, fields)。"""
    for group in _groups_from(data):
        for bookmark in (_bookmarks_for_group(data, group) or []):
            if isinstance(bookmark, CommentedMap) and len(bookmark) == 1:
                name = next(iter(bookmark.keys()))
                yield group, name, bookmark[name]


def bookmark_match_flags(data, *, url: str, group: str, name: str, href: str) -> dict:
    """T-005：Bookmark Match Preflight。

    返回三组判断：same_url（提示）、same_base_domain（weak hint）、
    exact_conflict（same group + same name + same href，block）。结果只用于 UX。
    """
    url = url or ""
    href = href or ""
    base_domain = _registrable_domain(href)
    same_url = False
    same_base_domain = False
    exact_conflict = False
    for group_name, bookmark_name, fields in _iter_bookmarks(data):
        bookmark_href = fields.get("href") if isinstance(fields, CommentedMap) else None
        if url and bookmark_href and url == bookmark_href:
            same_url = True
        if (
            base_domain
            and bookmark_href
            and _registrable_domain(bookmark_href) == base_domain
        ):
            same_base_domain = True
        if (
            group
            and group_name == group
            and name
            and bookmark_name == name
            and href
            and bookmark_href == href
        ):
            exact_conflict = True
    return {
        "same_url": same_url,
        "same_base_domain": same_base_domain,
        "exact_conflict": exact_conflict,
    }


def final_recheck(paths, *, group: str, name: str, href: str) -> bool:
    """T-006：正式写入前重新读取当前 bookmarks.yaml，判断确定性冲突。

    返回 True 表示存在 same group + same name + same href（必须阻止写入）。
    必须使用当前文件内容，不能使用初始化快照。
    """
    data = load_document(_bookmarks_path(paths))
    return bookmark_match_flags(data, url=href, group=group, name=name, href=href)[
        "exact_conflict"
    ]


def effective_icon_base_url(paths) -> str:
    """T-009：Effective = Homepage Adapter override，否则 PIR Default Icon Base URL。"""
    override = homepage_config.read_config(paths).get("homepage_icon_base_url")
    if override:
        return override.rstrip("/")
    return homepage_config.default_icon_base_url().rstrip("/")


def build_bookmark(paths, bookmark: dict, *, icon_id: str, description=None) -> CommentedMap:
    """构成一条可写入的 Bookmark 字段 map（T-008/T-009）。

    - ``icon`` = effective_base + stable icon route（/I_<icon_id>）。
    - ``description``：有内容才写；无内容字段完全不出现，不写空字符串。
    """
    fields = CommentedMap()
    if bookmark.get("abbr"):
        fields["abbr"] = bookmark["abbr"]
    base = effective_icon_base_url(paths)
    fields["icon"] = base + "/" + icon_id
    fields["href"] = bookmark["href"]
    desc = description if description is not None else bookmark.get("description")
    if desc:
        fields["description"] = desc
    return fields


def write_bookmark(paths, *, group: str, name: str, href: str, icon_id: str,
                   description=None, abbr=None) -> None:
    """T-006/T-007/T-008/T-009：将一条 Bookmark 安全写入 bookmarks.yaml。

    - T-006：写入前重新读取当前文件做 Final Recheck；冲突则不进入安全写入。
    - T-007：group 存在→追加到组尾；不存在→在文件底部建组并插入第一条。
    - T-008：description 有内容才出现，无内容不写空串。
    - T-009：icon = effective_base + /I_<icon_id>（由 build_bookmark 统一决定）。
    """
    from .safe_write import SafeWriteError, safe_write_bookmarks

    try:
        conflict = final_recheck(paths, group=group, name=name, href=href)
    except IntegrationNotReady as error:
        raise SafeWriteError(str(error), code="integration_not_ready") from error
    if conflict:
        raise SafeWriteError("配置已发生变化，请刷新后重试", code="conflict_exists")

    bookmark_fields = build_bookmark(
        paths,
        {"abbr": abbr, "href": href},
        icon_id=icon_id,
        description=description,
    )

    def transform(data):
        data = data if data is not None else CommentedSeq()
        exists, _group_map, group_seq = _group_layout(data, group)
        entry = CommentedMap()
        entry[name] = bookmark_fields
        if exists:
            group_seq.append(entry)
        else:
            new_group = CommentedMap()
            new_group[group] = CommentedSeq([entry])
            data.append(new_group)
        return data

    safe_write_bookmarks(paths, transform=transform, operation="upsert_bookmark")


def homepage_init_data(paths, *, url=None, group=None, name=None, href=None) -> dict:
    """Browser Extension init 所需的一次性读取（T-004/T-005）。
+
    返回 ``{"ready", "groups", "bookmark_matches"}``；Homepage 未就绪时
    ready=False，不抛异常（由调用方决定 UX）。
    """
    try:
        data = load_document(_bookmarks_path(paths))
    except IntegrationNotReady:
        return {"ready": False, "groups": [], "bookmark_matches": {}}
    return {
        "ready": True,
        "groups": _groups_from(data),
        "bookmark_matches": bookmark_match_flags(
            data, url=url, group=group, name=name, href=href
        ),
    }
