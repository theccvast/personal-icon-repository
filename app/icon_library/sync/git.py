"""Git 命令执行与错误摘要（提取自旧 sync.py，按 PRD 13.5 改造）。

run_git_command 保留旧实现的进程组 + 超时 SIGTERM→SIGKILL 优雅终止，
新增取消事件支持；download_blobs 用单个 `git cat-file --batch` 进程
按需下载多个 blob（partial clone promisor 自动 fetch），避免逐文件
spawn 进程（PRD 14.2 规模目标）。
"""

import logging
import os
import select
import signal
import subprocess
import time
from pathlib import Path

IDLE_TIMEOUT_SECONDS = 60
TERMINATE_GRACE_SECONDS = 5

logger = logging.getLogger(__name__)


class SyncCancelled(RuntimeError):
    """同步被用户取消（PRD 8.5.5）。"""


class GitCommandError(RuntimeError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def git_environment():
    proxy = _configured_proxy()
    if not proxy:
        proxy = os.getenv("ALL_PROXY") or os.getenv("all_proxy")
    environment = os.environ.copy()
    if proxy:
        environment["ALL_PROXY"] = proxy
        environment["all_proxy"] = proxy
    return environment


def _configured_proxy():
    """同步代理取值（决策记录第 7 节）：settings.sync_proxy_url 优先，未配置回退 None。

    仅在数据库已存在时读取，避免无库环境下连带创建空库文件；读取失败按
    “未配置”处理，不影响同步。
    """
    try:
        from ..config import build_paths
        from ..settings import read_settings

        paths = build_paths()
        if not paths.database.is_file():
            return None
        return read_settings(paths).get("sync_proxy_url")
    except Exception:
        return None


def _terminate(process, reason, logger):
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=TERMINATE_GRACE_SECONDS)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
    logger.warning("git 进程已终止 reason=%s", reason)


def run_git_command(
    command,
    *,
    logger=logger,
    idle_timeout_seconds=IDLE_TIMEOUT_SECONDS,
    cancel_event=None,
):
    """执行单次 git 命令并返回 CompletedProcess。

    不采用固定总时长超时：以“连续 idle_timeout_seconds 秒无任何进度输出”
    判定无响应并终止（PRD 8.5.2 第 7 条）；取消时同样终止并抛 SyncCancelled。
    """
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=git_environment(),
        start_new_session=True,
    )
    out_chunks = []
    err_chunks = []
    last_activity = time.monotonic()
    idle_reason = None
    while True:
        if cancel_event is not None and cancel_event.is_set():
            idle_reason = "取消"
            break
        if time.monotonic() - last_activity > idle_timeout_seconds:
            idle_reason = "无响应"
            break
        readable, _, _ = select.select(
            [process.stdout, process.stderr], [], [], 1
        )
        if not readable:
            continue
        closed = 0
        for pipe in readable:
            data = os.read(pipe.fileno(), 4096)
            if data:
                last_activity = time.monotonic()
                target = out_chunks if pipe is process.stdout else err_chunks
                target.append(data)
            else:
                closed += 1
        if closed == len(readable) and len(readable) == 2:
            # 两个管道均 EOF：进程已退出，跳出监控循环
            break
    if idle_reason is not None:
        _terminate(process, idle_reason, logger)
        if idle_reason == "取消":
            raise SyncCancelled()
        return subprocess.CompletedProcess(
            command,
            124,
            b"".join(out_chunks).decode(errors="replace"),
            b"".join(err_chunks).decode(errors="replace")
            + f"\nGit operation idle timeout after {idle_timeout_seconds}s",
        )
    rest_out, rest_err = process.communicate(timeout=10)
    return subprocess.CompletedProcess(
        command,
        process.returncode,
        (b"".join(out_chunks) + rest_out).decode(errors="replace"),
        (b"".join(err_chunks) + rest_err).decode(errors="replace"),
    )


def git_error_summary(stderr_text: str) -> tuple[str, str]:
    """将 git 错误输出映射为 (code, 用户可读中文摘要)（思路参考旧 user_sync_error）。"""
    text = (stderr_text or "").lower()
    if "filtering not recognized by server" in text or "filter not supported" in text:
        return (
            "sync_unsupported_partial_clone",
            "该 Git 服务不支持 partial clone，无法同步",
        )
    if "idle timeout" in text:
        return "sync_timeout", "连接图标库超时，本次操作已停止，请稍后重试"
    if any(word in text for word in ("gnutls", "tls", "rpc failed", "early eof",
                                     "unexpected disconnect", "connection reset")):
        return "sync_connection_error", "连接图标库中断，请稍后重试"
    if "could not resolve host" in text:
        return "sync_dns_error", "无法解析图标库地址，请检查网络设置"
    if "timed out" in text or "timeout" in text:
        return "sync_timeout", "连接图标库超时，本次同步已停止，请稍后重试"
    if (
        "repository not found" in text
        or "not found" in text
        or "does not appear to be a git repository" in text
        or "could not read from remote repository" in text
        or "authentication failed" in text
    ):
        return "sync_repository_not_found", "图标库地址无效或无法访问"
    return "sync_failed", "图标库同步失败，请查看容器日志"


def resolve_revision(source_url: str, branch: str, *, logger=logger, cancel_event=None) -> str:
    """git ls-remote 查询分支最新 Commit SHA。"""
    result = run_git_command(
        ["git", "ls-remote", source_url, f"refs/heads/{branch}"],
        logger=logger,
        cancel_event=cancel_event,
    )
    if result.returncode:
        code, message = git_error_summary(result.stderr)
        raise GitCommandError(code, message)
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    if not lines:
        raise GitCommandError("sync_branch_not_found", f"远端不存在分支：{branch}")
    return lines[0].split("\t")[0]


def resolve_default_branch(source_url: str, *, logger=logger, cancel_event=None) -> str:
    """git ls-remote --symref 解析远端默认分支名。"""
    result = run_git_command(
        ["git", "ls-remote", "--symref", source_url, "HEAD"],
        logger=logger,
        cancel_event=cancel_event,
    )
    if result.returncode:
        code, message = git_error_summary(result.stderr)
        raise GitCommandError(code, message)
    for line in result.stdout.splitlines():
        if line.startswith("ref: refs/heads/"):
            branch = line[len("ref: refs/heads/"):].split("\t")[0]
            if branch:
                return branch
    raise GitCommandError("sync_default_branch_unknown", "无法解析远端默认分支")


def clone_partial(source_url: str, branch: str, destination: Path, *, logger=logger, cancel_event=None) -> None:
    """临时目录创建 `--bare --depth 1 --filter=blob:limit=1M` partial clone（PRD 8.5.2）。

    ≤1MB 文件随 clone 一次打包获取，超过 1MB 的文件按需 lazy fetch；
    服务端不支持 partial clone filter 时返回明确错误，不回退完整 clone。
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "git", "clone", "--bare", "--depth", "1",
        "--filter=blob:limit=1M", "--single-branch", "--branch", branch,
        "--progress", source_url, str(destination),
    ]
    result = run_git_command(command, logger=logger, cancel_event=cancel_event)
    if result.returncode:
        code, message = git_error_summary(result.stderr)
        raise GitCommandError(code, message)
    if "filtering not recognized by server" in (result.stderr or "").lower():
        raise GitCommandError(
            "sync_unsupported_partial_clone",
            "该 Git 服务不支持 partial clone，无法同步",
        )


def parse_tree(repo: Path, revision: str, *, logger=logger, cancel_event=None) -> list[dict]:
    """读取目录树：`git ls-tree -r` → [{source_path, blob_id}]。

    仅保留 blob 条目，跳过符号链接与子模块；不按格式过滤（过滤在计划层）。
    目录树随克隆已全量在本地，本步骤为纯本地读取；不带 `-l`，避免为读取
    blob 大小触发 promisor lazy fetch（决策记录：Git 同步网络模型修正）。
    """
    result = run_git_command(
        ["git", "-C", str(repo), "ls-tree", "-r", revision],
        logger=logger,
        cancel_event=cancel_event,
    )
    if result.returncode:
        code, message = git_error_summary(result.stderr)
        raise GitCommandError(code, message)
    entries = []
    for line in result.stdout.splitlines():
        metadata, separator, path = line.partition("\t")
        if not separator:
            continue
        parts = metadata.split()
        if len(parts) < 3:
            continue
        mode, kind, blob_id = parts[0], parts[1], parts[2]
        if kind != "blob" or mode == "120000":
            continue
        entries.append(
            {
                "source_path": path,
                "blob_id": blob_id,
            }
        )
    return entries


def list_top_level_dirs(
    repo: Path, revision: str, *, logger=logger, cancel_event=None
) -> list[str]:
    """读取仓库顶层目录名列表（`git ls-tree` 顶层 tree 条目，不下载文件内容）。"""
    result = run_git_command(
        ["git", "-C", str(repo), "ls-tree", revision],
        logger=logger,
        cancel_event=cancel_event,
    )
    if result.returncode:
        code, message = git_error_summary(result.stderr)
        raise GitCommandError(code, message)
    directories = []
    for line in result.stdout.splitlines():
        metadata, separator, name = line.partition("\t")
        if not separator:
            continue
        parts = metadata.split()
        if len(parts) >= 2 and parts[1] == "tree":
            directories.append(name)
    return sorted(directories)


def download_blobs(
    repo: Path,
    blob_ids: list[str],
    output_dir: Path,
    *,
    logger=logger,
    idle_timeout_seconds=IDLE_TIMEOUT_SECONDS,
    cancel_event=None,
):
    """用单个 `git cat-file --batch` 进程按需下载 blob 到 output_dir/<blob_id>。

    不采用固定总时长超时：连续 idle_timeout_seconds 秒无任何数据到达判定
    无响应并终止（PRD 8.5.2 第 7 条）；持续传输中的大仓库下载不会被
    固定秒数强行中断。缺失对象（partial clone promisor 自动 fetch 失败）
    抛 GitCommandError。
    """
    if not blob_ids:
        return {}
    output_dir.mkdir(parents=True, exist_ok=True)
    process = subprocess.Popen(
        ["git", "-C", str(repo), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=git_environment(),
        start_new_session=True,
    )
    last_activity = [time.monotonic()]
    downloaded = {}
    try:
        for blob_id in blob_ids:
            if cancel_event is not None and cancel_event.is_set():
                raise SyncCancelled()
            process.stdin.write(blob_id.encode() + b"\n")
            process.stdin.flush()
            header = _read_line(
                process.stdout, idle_timeout_seconds, cancel_event, last_activity
            )
            parts = header.decode(errors="replace").strip().split()
            if len(parts) != 3 or parts[1] != "blob":
                raise GitCommandError(
                    "sync_blob_missing",
                    f"远端图标对象不可用：{blob_id}",
                )
            size = int(parts[2])
            target = output_dir / blob_id
            remaining = size
            with open(target, "wb") as output:
                while remaining > 0:
                    chunk = _read_chunk(
                        process.stdout, min(65536, remaining),
                        idle_timeout_seconds, cancel_event, last_activity,
                    )
                    if not chunk:
                        raise GitCommandError(
                            "sync_blob_missing", f"读取远端图标对象失败：{blob_id}"
                        )
                    remaining -= len(chunk)
                    output.write(chunk)
            process.stdout.read(1)  # 对象内容后的换行
            downloaded[blob_id] = str(target)
        process.stdin.close()
        process.wait(timeout=10)
    except SyncCancelled:
        _terminate(process, "取消", logger)
        raise
    except TimeoutError:
        _terminate(process, "无响应", logger)
        raise GitCommandError("sync_connection_error", "读取远端图标内容中断")
    except (OSError, subprocess.TimeoutExpired):
        _terminate(process, "异常", logger)
        raise GitCommandError("sync_connection_error", "读取远端图标内容中断")
    return downloaded


def _read_chunk(pipe, size, idle_timeout_seconds, cancel_event, last_activity):
    while True:
        if cancel_event is not None and cancel_event.is_set():
            raise SyncCancelled()
        readable, _, _ = select.select([pipe], [], [], 1)
        if readable:
            data = os.read(pipe.fileno(), size)
            if data:
                last_activity[0] = time.monotonic()
            return data
        if time.monotonic() - last_activity[0] > idle_timeout_seconds:
            raise TimeoutError


def _read_line(pipe, idle_timeout_seconds, cancel_event, last_activity):
    chunks = []
    while True:
        if cancel_event is not None and cancel_event.is_set():
            raise SyncCancelled()
        chunk = _read_chunk(
            pipe, 1, idle_timeout_seconds, cancel_event, last_activity
        )
        if not chunk:
            raise GitCommandError("sync_blob_missing", "读取远端图标对象失败")
        if chunk == b"\n":
            return b"".join(chunks)
        chunks.append(chunk)
