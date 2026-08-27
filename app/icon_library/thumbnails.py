"""缩略图生成与低优先级重建器（PRD 6.5）。

单一规格可再生缓存：WebP、最大边 256、等比不裁切、保留透明。
SVG 栅格化依赖 cairosvg（生产镜像内置 libcairo2）；宿主缺失
libcairo 时该路径生成失败并返回 False，由重建器重试。
"""

import json
import logging
import os
import queue
import re
import tempfile
import threading
import time
from pathlib import Path

from PIL import Image

from . import pending
from .config import AppPaths
from .names import derived_format
from .transactions import transaction

THUMBNAIL_MAX_EDGE = 256
SVG_RENDER_CAP = 1024
RETRY_INTERVAL_SECONDS = 60
MAX_ATTEMPTS = 2

PLACEHOLDER_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256">'
    b'<rect width="256" height="256" fill="#e3e5e8"/></svg>'
)

logger = logging.getLogger(__name__)


def thumbnail_path(paths: AppPaths, icon_id: str) -> Path:
    return paths.thumbnails_dir / f"{icon_id}.webp"


def generate_thumbnail(
    paths: AppPaths, icon_id: str, source_path, target=None, error_sink=None
) -> bool:
    """生成缩略图到全局目录；失败返回 False，不抛出（PRD 6.5）。

    target 可选：发布阶段用于把缩略图写入 staged/ 暂存路径。
    error_sink 可选 list：失败时捕获异常文本，供重建器落 Pending。
    """
    source = Path(source_path)
    target = Path(target) if target is not None else thumbnail_path(paths, icon_id)
    if not source.is_file():
        return False
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".thumb-", suffix=".tmp", dir=target.parent)
        os.close(fd)
        temporary_path = Path(temporary)
        try:
            image = _open_rgba(source)
            image.thumbnail((THUMBNAIL_MAX_EDGE, THUMBNAIL_MAX_EDGE), Image.Resampling.LANCZOS)
            image.save(temporary_path, format="WEBP")
            os.replace(temporary_path, target)
        finally:
            if temporary_path.exists():
                temporary_path.unlink()
        return True
    except Exception as error:
        logger.warning("生成缩略图失败 %s: %s", icon_id, error)
        if error_sink is not None:
            error_sink.append(str(error))
        return False


def remove_thumbnail(paths: AppPaths, icon_id: str) -> None:
    try:
        thumbnail_path(paths, icon_id).unlink(missing_ok=True)
    except OSError as error:
        logger.warning("清理缩略图失败 %s: %s", icon_id, error)


def _open_rgba(source: Path) -> Image.Image:
    if derived_format(source.name) == "svg":
        return _rasterize_svg(source)
    with Image.open(source) as image:
        return image.convert("RGBA")


def _rasterize_svg(source: Path) -> Image.Image:
    import cairosvg  # 延迟导入，避免宿主缺少 libcairo 时影响非 SVG 路径

    dimensions = _svg_dimensions(source)
    kwargs = {}
    if dimensions is not None:
        width, height = dimensions
        if width > 0 and height > 0:
            scale = SVG_RENDER_CAP / max(width, height)
            if scale < 1:
                if width >= height:
                    kwargs["output_width"] = max(1, int(width * scale))
                else:
                    kwargs["output_height"] = max(1, int(height * scale))
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        temporary_path = Path(tmp.name)
    try:
        cairosvg.svg2png(url=str(source), write_to=str(temporary_path), **kwargs)
        with Image.open(temporary_path) as image:
            return image.convert("RGBA")
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def _svg_dimensions(source: Path):
    """读取 SVG 宽高或 viewBox，用于限制栅格化尺寸（参考旧 metadata.py）。"""
    try:
        with open(source, "rb") as reader:
            head = reader.read(64 * 1024)
    except OSError:
        return None
    text = head.decode("utf-8", errors="replace")
    width = _svg_length(re.search(r'<svg\b[^>]*\bwidth="([^"]+)"', text))
    height = _svg_length(re.search(r'<svg\b[^>]*\bheight="([^"]+)"', text))
    if width is not None and height is not None:
        return width, height
    view_box = re.search(r'<svg\b[^>]*\bviewBox="([^"]+)"', text)
    if view_box:
        values = re.split(r"[\s,]+", view_box.group(1).strip())
        if len(values) == 4:
            return float(values[2]), float(values[3])
    return None


def _svg_length(match) -> float | None:
    if match is None:
        return None
    parsed = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(?:px)?\s*", match.group(1))
    return float(parsed.group(1)) if parsed else None


def cairosvg_available() -> bool:
    """探测宿主能否实际执行 SVG 栅格化（生产镜像内置 libcairo2）。"""
    try:
        import cairosvg

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            temporary_path = tmp.name
        try:
            cairosvg.svg2png(
                bytestring=b'<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"/>',
                write_to=temporary_path,
            )
            return True
        finally:
            if os.path.exists(temporary_path):
                os.unlink(temporary_path)
    except Exception:
        return False


class ThumbnailWorker:
    """低优先级缩略图重建线程：首次失败后仅额外重试 1 次（PRD 6.5）。

    仍失败则写入 thumbnail_failed Pending 并产生通知，不再长时间后台重试。
    """

    def __init__(self, paths: AppPaths):
        self.paths = paths
        self._jobs: "queue.Queue[tuple[str, str, int]]" = queue.Queue()
        self._thread = threading.Thread(
            target=self._run, name="thumbnail-worker", daemon=True
        )
        self._thread.start()

    def submit(self, icon_id: str, source_path) -> None:
        self._jobs.put((icon_id, source_path, 1))

    def _run(self) -> None:
        while True:
            icon_id, source_path, attempt = self._jobs.get()
            try:
                self._process(icon_id, source_path, attempt)
            except Exception:
                logger.exception("缩略图重建任务异常 icon=%s", icon_id)

    def _process(self, icon_id: str, source_path, attempt: int) -> None:
        errors = []
        try:
            ok = generate_thumbnail(
                self.paths, icon_id, source_path, error_sink=errors
            )
        except Exception as error:
            errors.append(str(error))
            ok = False
        if ok:
            _clear_pending(self.paths, icon_id)
            return
        if attempt < MAX_ATTEMPTS:
            time.sleep(RETRY_INTERVAL_SECONDS)
            self._jobs.put((icon_id, source_path, attempt + 1))
            return
        _record_thumbnail_failure(
            self.paths, icon_id, errors[-1] if errors else None
        )


def _clear_pending(paths: AppPaths, icon_id: str) -> None:
    """缩略图重建成功：清除对应 thumbnail_failed Pending（PRD 6）。"""
    try:
        with transaction(paths) as conn:
            pending.clear(
                conn, kind=pending.KIND_THUMBNAIL_FAILED, issue_key=icon_id
            )
    except Exception:
        logger.exception("清除缩略图失败 Pending 失败 icon=%s", icon_id)


def _record_thumbnail_failure(
    paths: AppPaths, icon_id: str, error: str | None
) -> None:
    """尽力重试仍失败：写入 thumbnail_failed Pending 并产生通知（PRD 6.5、9）。"""
    now = int(time.time())
    context = json.dumps({"icon_id": icon_id})
    try:
        with transaction(paths) as conn:
            pending.record_failure(
                conn,
                kind=pending.KIND_THUMBNAIL_FAILED,
                issue_key=icon_id,
                context=context,
                last_error=error,
            )
            conn.execute(
                "INSERT INTO notification"
                " (category, event_type, result_code, context, technical_detail,"
                "  is_read, created_at)"
                " VALUES ('thumbnail', 'generate_failed', 'error', ?, ?, 0, ?)",
                (context, error, now),
            )
    except Exception:
        logger.exception("记录缩略图失败 Pending/通知失败 icon=%s", icon_id)


_rebuild_worker: ThumbnailWorker | None = None


def request_rebuild(paths: AppPaths, icon_id: str, source_path) -> None:
    """缩略图缺失或生成失败时请求进程内低优先级重建（PRD 6.5）。"""
    global _rebuild_worker
    if _rebuild_worker is None or _rebuild_worker.paths != paths:
        _rebuild_worker = ThumbnailWorker(paths)
    _rebuild_worker.submit(icon_id, source_path)
