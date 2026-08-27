"""Formal Asset + unknown_file 扫描（H-001~H-003）。

只做事实对齐：active Icon ↔ formal file 一致性、objects/ 中未被 SQLite
解释的文件。仅更新 file_status / upsert Pending / Notification，不删、
不导入、不替换、不 Trash 正式资产，也不自动从 source_url 下载。
"""

import json
import logging
import threading
import time
from pathlib import Path

from . import db, pending
from .config import AppPaths
from .icons.storage import formal_path
from .transactions import transaction

logger = logging.getLogger(__name__)

SCAN_INTERVAL_SECONDS = 60


def scan(paths: AppPaths) -> dict:
    """执行一次完整扫描，返回统计摘要。"""
    conn = db.connect(paths)
    try:
        icons = conn.execute(
            "SELECT icon_id, filename, content_hash, source_url, status, file_status"
            " FROM icon"
        ).fetchall()
    finally:
        conn.close()

    summary = {"missing": 0, "recovered": 0, "unknown_files": 0}
    for icon in icons:
        if icon["status"] != "active":
            continue
        formal = formal_path(
            paths, {"icon_id": icon["icon_id"], "filename": icon["filename"]}
        )
        if not formal.is_file() and icon["file_status"] == "available":
            _mark_missing(paths, icon)
            summary["missing"] += 1
        elif formal.is_file() and icon["file_status"] == "missing":
            _recover_missing(paths, icon)
            summary["recovered"] += 1

    explained = {
        _rel(paths, formal_path(paths, {"icon_id": i["icon_id"], "filename": i["filename"]}))
        for i in icons
    }
    on_disk = {_rel(paths, p) for p in _walk_object_files(paths.objects_dir)}
    unknown = sorted(on_disk - explained)
    if unknown:
        _report_unknown(paths, unknown)
    summary["unknown_files"] = len(unknown)
    _clear_obsolete_unknown(paths, explained, on_disk)
    return summary


def _mark_missing(paths: AppPaths, icon) -> None:
    """active 且原图丢失：file_status=missing + Pending + Notification（H-001）。"""
    now = int(time.time())
    context = json.dumps(
        {
            "icon_id": icon["icon_id"],
            "filename": icon["filename"],
            "source_url": icon["source_url"],
        }
    )
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE icon SET file_status = 'missing' WHERE icon_id = ?",
            (icon["icon_id"],),
        )
        pending.report_detection(
            conn, kind=pending.KIND_ICON_MISSING, issue_key=icon["icon_id"],
            context=context,
        )
        conn.execute(
            "INSERT INTO notification"
            " (category, event_type, result_code, context, technical_detail,"
            "  is_read, created_at)"
            " VALUES ('integrity', 'icon_missing', 'error', ?, ?, 0, ?)",
            (context, "正式原图缺失", now),
        )


def _recover_missing(paths: AppPaths, icon) -> None:
    """事实恢复：file_status=available + 关闭 icon_missing Pending。"""
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE icon SET file_status = 'available' WHERE icon_id = ?",
            (icon["icon_id"],),
        )
        pending.clear(
            conn, kind=pending.KIND_ICON_MISSING, issue_key=icon["icon_id"]
        )


def _report_unknown(paths: AppPaths, rel_paths: list[str]) -> None:
    """objects/ 中 SQLite 无法解释的文件：Pending only，不通知（H-002）。"""
    with transaction(paths) as conn:
        for rel in rel_paths:
            pending.report_detection(
                conn,
                kind=pending.KIND_UNKNOWN_FILE,
                issue_key=rel,
                context=json.dumps({"path": rel}),
            )


def _clear_obsolete_unknown(paths: AppPaths, explained: set[str], on_disk: set[str]) -> int:
    """文件不再存在或已被 SQLite 解释 → 关闭对应 unknown_file Pending。"""
    conn = db.connect(paths)
    try:
        rows = conn.execute(
            "SELECT id, issue_key FROM pending_issue WHERE kind = 'unknown_file'"
        ).fetchall()
    finally:
        conn.close()
    obsolete = [
        row["id"]
        for row in rows
        if row["issue_key"] in explained or row["issue_key"] not in on_disk
    ]
    if obsolete:
        with transaction(paths) as conn:
            conn.executemany(
                "DELETE FROM pending_issue WHERE id = ?",
                [(oid,) for oid in obsolete],
            )
    return len(obsolete)


def _walk_object_files(objects_dir: Path) -> list[Path]:
    if not objects_dir.is_dir():
        return []
    return [p for p in objects_dir.rglob("*") if p.is_file()]


def _rel(paths: AppPaths, path: Path) -> str:
    return path.relative_to(paths.objects_dir).as_posix()


class IntegrityScanner:
    """后台周期性 Formal Asset / unknown_file 扫描（H-001~H-003）。"""

    def __init__(self, paths: AppPaths):
        self.paths = paths
        self._wake = threading.Event()
        self._thread = threading.Thread(
            target=self._run, name="integrity-scanner", daemon=True
        )
        self._thread.start()

    def scan_now(self) -> None:
        self._wake.set()

    def _run(self) -> None:
        while True:
            try:
                scan(self.paths)
            except Exception:
                logger.exception("Integrity 扫描失败")
            self._wake.wait(timeout=SCAN_INTERVAL_SECONDS)
            self._wake.clear()


_scanner: IntegrityScanner | None = None


def start_integrity_scanner(paths: AppPaths) -> IntegrityScanner:
    global _scanner
    if _scanner is None or _scanner.paths != paths:
        _scanner = IntegrityScanner(paths)
    return _scanner


def scan_now() -> None:
    if _scanner is not None:
        _scanner.scan_now()
