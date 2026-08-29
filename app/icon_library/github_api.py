"""GitHub Public API 客户端（Phase L、L-002/L-004/L-006/L-008）。

复用 `fetch_remote_asset`（带 User-Agent、IP/防 DNS rebinding 校验、超时、
重定向、大小限制）获取 `api.github.com` JSON；只访问公网 GitHub，无 token。
对非 2xx 状态映射为 `GitHubApiError`，供 Provider 转成具体业务错误。
"""

import json
import os
import re
from urllib.parse import quote

from . import errors
from .remote_fetch import FetchContext, fetch_remote_asset

API_HOST = "https://api.github.com"

_STATUS_RE = re.compile(r"状态 (\d+)")


class GitHubApiError(RuntimeError):
    def __init__(self, message, *, code=None, status=None):
        super().__init__(message)
        self.code = code or "github_unavailable"
        self.status = status


def _get_json_url(url: str) -> object:
    """拉取任意 GitHub JSON URL 并解析；非 2xx 映射为 GitHubApiError。"""
    try:
        asset = fetch_remote_asset(url, context=FetchContext.CONFIGURED_SOURCE)
    except errors.ApiError as error:
        raise _map_api_error(error) from error
    try:
        with open(asset.temp_path, "r", encoding="utf-8") as reader:
            return json.load(reader)
    finally:
        try:
            os.unlink(asset.temp_path)
        except OSError:
            pass


def _github_get_json(url: str) -> dict:
    data = _get_json_url(url)
    if not isinstance(data, dict):
        raise GitHubApiError("GitHub 响应不是 JSON 对象", code="github_unavailable")
    return data


def _map_api_error(error: errors.ApiError) -> GitHubApiError:
    if error.code == "download_failed":
        match = _STATUS_RE.search(error.message)
        status = int(match.group(1)) if match else None
        if status == 404:
            return GitHubApiError("仓库或资源不存在", code="repository_not_found", status=404)
        if status in (403, 429):
            return GitHubApiError("GitHub API 访问受限", code="github_rate_limited", status=status)
    return GitHubApiError(str(error), code="github_unavailable")


def get_repository(owner: str, repo: str) -> dict:
    return _github_get_json(f"{API_HOST}/repos/{owner}/{repo}")


def get_tree(owner: str, repo: str, ref: str) -> list[dict]:
    data = _github_get_json(
        f"{API_HOST}/repos/{owner}/{repo}/git/trees/{quote(ref, safe='')}?recursive=1"
    )
    if "tree" not in data:
        raise GitHubApiError("GitHub tree 响应缺少 tree 字段", code="github_unavailable")
    return data["tree"]


def list_root_directories(owner: str, repo: str) -> list[str]:
    """读取仓库根目录一级子目录（L-002 预检）。"""
    data = _github_get_json(f"{API_HOST}/repos/{owner}/{repo}/contents/")
    if not isinstance(data, list):
        raise GitHubApiError("GitHub contents 响应不是数组", code="github_unavailable")
    return [item["name"] for item in data if item.get("type") == "dir"]


def get_file_json(owner: str, repo: str, ref: str, path: str) -> object:
    """读取仓库内 JSON 文件原文（L-007 Structured Reader 元数据）。"""
    url = (
        "https://raw.githubusercontent.com/"
        f"{quote(owner)}/{quote(repo)}/{quote(ref, safe='')}/{quote(path, safe='/')}"
    )
    return _get_json_url(url)
