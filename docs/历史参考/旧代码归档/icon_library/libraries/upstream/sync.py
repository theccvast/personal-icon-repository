import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path


DEFAULT_STATE = {
    "in_progress": False,
    "last_message": "HD-Icons 图标库尚未下载",
    "last_success": None,
}


def git_environment():
    proxy = os.getenv("ALL_PROXY") or os.getenv("all_proxy")
    environment = os.environ.copy()
    if proxy:
        environment["ALL_PROXY"] = proxy
        environment["all_proxy"] = proxy
    return environment


def user_sync_error(message):
    normalized = message.lower()
    connection_errors = (
        "gnutls",
        "tls",
        "rpc failed",
        "early eof",
        "unexpected disconnect",
    )
    if any(text in normalized for text in connection_errors):
        return "下载图标库时连接中断，请稍后重试"
    if "could not resolve host" in normalized:
        return "无法解析图标库地址，请检查网络设置"
    if "timed out" in normalized or "timeout" in normalized:
        return "连接图标库超时，本次同步已停止，请稍后重试"
    if "repository not found" in normalized or "not found" in normalized:
        return "图标库地址无效或无法访问"
    return "HD-Icons 图标库同步失败，请查看容器日志"


def run_git_command(
    command,
    library_id,
    operation,
    started_at,
    logger,
    timeout_seconds=120,
    terminate_grace_seconds=5,
):
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=git_environment(),
        start_new_session=True,
    )
    deadline = started_at + timeout_seconds
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            logger.error(
                "图标库同步超时 id=%s operation=%s duration=%.2fs",
                library_id,
                operation,
                time.monotonic() - started_at,
            )
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=terminate_grace_seconds)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            return subprocess.CompletedProcess(
                command,
                124,
                "",
                "Git operation timed out after " + str(timeout_seconds) + " seconds",
            )
        try:
            stdout, stderr = process.communicate(timeout=min(30, remaining))
            return subprocess.CompletedProcess(
                command,
                process.returncode,
                stdout,
                stderr,
            )
        except subprocess.TimeoutExpired:
            logger.info(
                "图标库同步进行中 id=%s operation=%s duration=%.2fs",
                library_id,
                operation,
                time.monotonic() - started_at,
            )


def is_git_repository(directory):
    if not directory.exists():
        return False
    result = subprocess.run(
        ["git", "-C", str(directory), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        text=True,
        env=git_environment(),
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


class UpstreamSync:
    def __init__(
        self,
        *,
        libraries_dir,
        thumbnails_dir,
        upstream_source,
        is_enabled,
        ensure_library,
        resolve_library_path,
        upstream_library_path,
        count_icons,
        thumbnail_path,
        generate_thumbnails,
        save_manifest,
        logger,
        timeout_seconds=120,
        terminate_grace_seconds=5,
        thread_factory=None,
        sleep=None,
    ):
        self._libraries_dir = libraries_dir
        self._thumbnails_dir = thumbnails_dir
        self._upstream_source = upstream_source
        self._is_enabled = is_enabled
        self._ensure_library = ensure_library
        self._resolve_library_path = resolve_library_path
        self._upstream_library_path = upstream_library_path
        self._count_icons = count_icons
        self._thumbnail_path = thumbnail_path
        self._generate_thumbnails = generate_thumbnails
        self._save_manifest = save_manifest
        self._logger = logger
        self._timeout_seconds = timeout_seconds
        self._terminate_grace_seconds = terminate_grace_seconds
        self._thread_factory = thread_factory or threading.Thread
        self._sleep = sleep or time.sleep
        self._operation_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._state = DEFAULT_STATE.copy()

    def state(self):
        with self._state_lock:
            return self._state.copy()

    @contextmanager
    def exclusive_operation(self):
        with self._operation_lock:
            yield

    def clear_stale_sync_directories(self):
        libraries_dir = self._libraries_dir()
        if not libraries_dir.exists():
            return
        for sync_directory in libraries_dir.glob(".hd-icons-sync-*"):
            if sync_directory.is_dir():
                shutil.rmtree(sync_directory, ignore_errors=True)

    def is_repository(self):
        return is_git_repository(self._upstream_library_path())

    def sync_now(self):
        if not self._is_enabled():
            return {
                "success": False,
                "disabled": True,
                "message": "HD-Icons 图标库同步当前已关闭",
            }
        with self._operation_lock:
            if not self._is_enabled():
                return {
                    "success": False,
                    "disabled": True,
                    "message": "HD-Icons 图标库同步当前已关闭",
                }
            temporary_root = None
            try:
                started_at = time.monotonic()
                library = self._ensure_library()
                upstream_directory = self._resolve_library_path(library)
                icon_count = self._count_icons(upstream_directory)
                if self.is_repository() and icon_count:
                    operation = "pull"
                    command = ["git", "-C", str(upstream_directory), "pull"]
                else:
                    operation = "clone"
                    libraries_dir = self._libraries_dir()
                    libraries_dir.mkdir(parents=True, exist_ok=True)
                    self.clear_stale_sync_directories()
                    temporary_root = Path(
                        tempfile.mkdtemp(
                            prefix=".hd-icons-sync-",
                            dir=libraries_dir,
                        )
                    )
                    temporary_directory = temporary_root / "hd-icons"
                    command = [
                        "git",
                        "clone",
                        self._upstream_source,
                        str(temporary_directory),
                    ]
                self._logger.info(
                    "图标库同步开始 id=%s source=%s target=%s operation=%s",
                    library["id"],
                    self._upstream_source,
                    upstream_directory,
                    operation,
                )
                result = run_git_command(
                    command,
                    library["id"],
                    operation,
                    started_at,
                    self._logger,
                    self._timeout_seconds,
                    self._terminate_grace_seconds,
                )
                if result.returncode:
                    technical_message = result.stderr.strip() or "HD-Icons 图标库同步失败"
                    self._logger.error(
                        "图标库同步失败 id=%s operation=%s duration=%.2fs error=%s",
                        library["id"],
                        operation,
                        time.monotonic() - started_at,
                        technical_message,
                    )
                    return {
                        "success": False,
                        "message": user_sync_error(technical_message),
                    }
                if temporary_root is not None:
                    if self._count_icons(temporary_directory) == 0:
                        self._logger.error(
                            "图标库同步失败 id=%s operation=%s error=未发现有效图标文件",
                            library["id"],
                            operation,
                        )
                        return {
                            "success": False,
                            "message": "HD-Icons 图标库下载完成，但未发现有效图标文件",
                        }
                    if upstream_directory.exists():
                        shutil.rmtree(upstream_directory)
                    os.replace(temporary_directory, upstream_directory)
                    self._save_manifest(upstream_directory, library)
                updated = operation == "clone" or "Already up to date." not in result.stdout
                thumbnail_root = self._thumbnail_path(
                    self._thumbnails_dir(),
                    library["id"],
                )
                if updated or not thumbnail_root.exists():
                    self._logger.info(
                        "图标库缩略图生成开始 id=%s",
                        library["id"],
                    )
                    self._generate_thumbnails(upstream_directory, thumbnail_root)
                icon_count = self._count_icons(upstream_directory)
                if icon_count == 0:
                    self._logger.error(
                        "图标库同步失败 id=%s operation=%s error=同步后未发现有效图标文件",
                        library["id"],
                        operation,
                    )
                    return {
                        "success": False,
                        "message": "HD-Icons 图标库同步完成，但未发现有效图标文件",
                    }
                self._logger.info(
                    "图标库同步完成 id=%s operation=%s duration=%.2fs icons=%s",
                    library["id"],
                    operation,
                    time.monotonic() - started_at,
                    icon_count,
                )
                return {
                    "success": True,
                    "updated": updated,
                    "message": library["name"]
                    + " 图标库已同步，共 "
                    + str(icon_count)
                    + " 个图标",
                }
            except OSError as error:
                self._logger.exception("HD-Icons 图标库同步失败")
                return {
                    "success": False,
                    "message": user_sync_error(str(error)),
                }
            finally:
                if temporary_root is not None and temporary_root.exists():
                    shutil.rmtree(temporary_root, ignore_errors=True)

    def start(self):
        if not self._is_enabled():
            return {
                "success": False,
                "disabled": True,
                "message": "HD-Icons 图标库同步当前已关闭",
            }
        with self._state_lock:
            if self._state["in_progress"]:
                return {
                    "success": True,
                    "syncing": True,
                    "message": "HD-Icons 图标库正在同步",
                }
            self._state["in_progress"] = True
            self._state["last_message"] = "正在同步HD-Icons 图标库"

        def worker():
            try:
                result = self.sync_now()
            except Exception:
                self._logger.exception("HD-Icons 图标库同步 worker 异常")
                result = {
                    "success": False,
                    "message": "HD-Icons 图标库同步失败，请查看容器日志",
                }
            with self._state_lock:
                self._state["in_progress"] = False
                self._state["last_message"] = result.get(
                    "message",
                    "HD-Icons 图标库同步结束",
                )
                self._state["last_success"] = result.get("success") is True

        self._thread_factory(target=worker, daemon=True).start()
        return {
            "success": True,
            "syncing": True,
            "message": "已开始同步HD-Icons 图标库",
        }

    def auto_check_updates(self):
        while True:
            self._sleep(86400)
            if self._is_enabled():
                result = self.start()
                if result.get("success") and result.get("updated"):
                    self._logger.info("检测到HD-Icons 图标库更新")

    def start_background_tasks(self):
        self._thread_factory(
            target=self.auto_check_updates,
            daemon=True,
        ).start()
        if self._is_enabled():
            self.start()
