"""GitHub Source Provider（Phase L、L-001~L-008）。

复用 `git_url` 做地址规范化；通过 GitHub public API（tree/contents）只读检索，
不 clone、不建 Mirror、不建长期索引；`search` 只对 search_dirs 内文件做
filename/path 匹配，不提前下载原图。
"""

from pathlib import Path
from urllib.parse import urlparse

from . import errors
from .github_api import GitHubApiError, get_repository, get_tree, list_root_directories
from .libraries.git_url import GitUrlError, normalize_git_url
from .names import is_allowed_format
from .providers import RawResult, register_provider


def parse_owner_repo(repository_url: str) -> tuple[str, str]:
    parsed = urlparse(repository_url)
    segments = [segment for segment in parsed.path.split("/") if segment]
    if len(segments) < 2:
        raise errors.ApiError(400, "invalid_config", "repository_url 无法解析 owner/repo")
    return segments[0], segments[1]


def _validate_search_dirs(value) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("search_dirs 必须为数组")
    seen = set()
    result = []
    for item in value:
        if not isinstance(item, str):
            raise ValueError("search_dirs 项必须为字符串")
        directory = item.strip().strip("/")
        if not directory:
            raise ValueError("search_dirs 不能为空")
        if (
            "/" in directory
            or directory in (".", "..")
            or directory.startswith(".")
            or any(ch in directory for ch in "*?[]")
        ):
            raise ValueError(f"仅支持根目录一级目录：{item}")
        if directory not in seen:
            seen.add(directory)
            result.append(directory)
    return result


def _in_search_dirs(path: str, dirs: list[str]) -> bool:
    if not dirs:
        return "/" not in path
    return any(path == directory or path.startswith(directory + "/") for directory in dirs)


def _match_path(path: str, terms: list[str]) -> bool:
    lower = path.lower()
    stem = Path(path).stem.lower()
    return any(term == stem or term in stem or term in lower for term in terms)


def _display_name(path: str) -> str:
    return Path(path).name


def _map_github_error(error: GitHubApiError) -> errors.ApiError:
    if error.code == "repository_not_found":
        return errors.ApiError(404, "repository_not_found", error.message)
    if error.code == "github_rate_limited":
        return errors.ApiError(429, "github_rate_limited", error.message)
    return errors.ApiError(502, "github_unavailable", error.message)


class GitHubProvider:
    provider_type = "github"

    def __init__(self):
        self._default_branch_cache: dict[tuple[str, str], str] = {}

    def validate_config(self, config):
        config = config or {}
        repository_url = config.get("repository_url") or ""
        try:
            normalized = normalize_git_url(repository_url)
        except GitUrlError as error:
            raise ValueError(f"repository_url 无效：{error}")
        branch = config.get("branch") or ""
        if branch and branch.startswith("-"):
            raise ValueError("branch 无效")
        return {
            "repository_url": normalized,
            "branch": branch.strip() or None,
            "search_dirs": _validate_search_dirs(config.get("search_dirs")),
        }

    def _resolve_ref(self, owner: str, repo: str, config: dict) -> str:
        branch = config.get("branch")
        if branch:
            return branch
        key = (owner, repo)
        if key not in self._default_branch_cache:
            meta = get_repository(owner, repo)
            self._default_branch_cache[key] = meta.get("default_branch") or "main"
        return self._default_branch_cache[key]

    def search(self, context, source: dict) -> list[RawResult]:
        config = source["config"]
        owner, repo = parse_owner_repo(config["repository_url"])
        ref = self._resolve_ref(owner, repo, config)
        tree = get_tree(owner, repo, ref)
        terms = context.match_terms()
        results = []
        for entry in tree:
            if entry.get("type") != "blob":
                continue
            path = entry.get("path") or ""
            if not _in_search_dirs(path, config["search_dirs"]):
                continue
            if not is_allowed_format(Path(path).name):
                continue
            if terms and not _match_path(path, terms):
                continue
            results.append(self._raw_result(source, entry, owner, repo, ref))
        return results

    def browse(self, source: dict, cursor=None) -> list[RawResult]:
        config = source["config"]
        owner, repo = parse_owner_repo(config["repository_url"])
        ref = self._resolve_ref(owner, repo, config)
        tree = get_tree(owner, repo, ref)
        results = []
        for entry in tree:
            if entry.get("type") != "blob":
                continue
            path = entry.get("path") or ""
            if not _in_search_dirs(path, config["search_dirs"]):
                continue
            if not is_allowed_format(Path(path).name):
                continue
            results.append(self._raw_result(source, entry, owner, repo, ref))
        return results

    def materialize_locator(self, raw_result: RawResult):
        return raw_result.fetch_locator

    def _raw_result(self, source: dict, entry: dict, owner: str, repo: str, ref: str) -> RawResult:
        path = entry.get("path") or ""
        return RawResult(
            provider_type="github",
            source_id=source["source_id"],
            display_name=_display_name(path),
            fetch_locator={
                "owner": owner,
                "repo": repo,
                "ref": ref,
                "path": path,
                "sha": entry.get("sha"),
            },
            metadata={"path": path, "size": entry.get("size")},
        )


def preflight(repository_url: str) -> dict:
    """L-002：正式创建前读取仓库元数据 / 默认分支 / 根目录一级子目录。"""
    if not repository_url or not repository_url.strip():
        raise errors.ApiError(400, "invalid_url", "请输入仓库地址")
    try:
        normalized = normalize_git_url(repository_url)
    except GitUrlError as error:
        raise errors.ApiError(400, "library_url_invalid", str(error)) from error
    owner, repo = parse_owner_repo(normalized)
    try:
        meta = get_repository(owner, repo)
        directories = list_root_directories(owner, repo)
    except GitHubApiError as error:
        raise _map_github_error(error)
    return {
        "repository_url": normalized,
        "default_branch": meta.get("default_branch") or "main",
        "top_level_dirs": directories,
    }


register_provider(GitHubProvider())
