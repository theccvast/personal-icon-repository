"""Library identity file（PRD 8.1.1、8.8.3、9 章）。

identity file 仅作为目录改名或数据库恢复时的辅助身份信息，不得覆盖
数据库事实（PRD 11 章）。首次同步时原子写入（批次 3 已有）；批次 11
扩展识别扫描（缺失/损坏/不匹配/重复/目录缺失）、目录改名识别与重建。
"""

import json
import os
import tempfile
from pathlib import Path

from .. import db, errors
from ..transactions import transaction
from ..notifications import insert_notification

IDENTITY_FILE_NAME = "ICON_REPOSITORY_LIBRARY_IDENTITY.json"
REQUIRED_FIELDS = ("version", "library_id", "original_name", "source_url")

STATUS_OK = "ok"
STATUS_MISSING = "missing"
STATUS_CORRUPT = "corrupt"
STATUS_MISMATCH = "mismatch"
STATUS_DUPLICATE = "duplicate"
STATUS_DIR_MISSING = "dir_missing"

REBUILDABLE_STATUSES = (STATUS_MISSING, STATUS_CORRUPT, STATUS_MISMATCH)

_KIND = "identity_file_error"


def build_identity_data(library_id: str, original_name: str, source_url: str) -> dict:
    return {
        "_notice": "此文件由 Icon Repository 生成，用于 Library 目录身份识别；请勿手动修改",
        "version": 1,
        "library_id": library_id,
        "original_name": original_name,
        "source_url": source_url,
    }


def write_identity_file(
    directory: Path, library_id: str, original_name: str, source_url: str
) -> Path:
    """原子写入 identity file（fsync + replace，思路参考旧 registry.py）。"""
    destination = directory / IDENTITY_FILE_NAME
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_path = tempfile.mkstemp(
        prefix=".identity-", suffix=".tmp", dir=destination.parent
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as target:
            json.dump(
                build_identity_data(library_id, original_name, source_url),
                target,
                ensure_ascii=False,
                indent=2,
            )
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary_path, destination)
    finally:
        if os.path.exists(temporary_path):
            os.unlink(temporary_path)
    return destination


def _read_identity_file(identity_path: Path) -> dict | None:
    """读取并结构校验；JSON 无效或关键字段缺失/类型错 → None（损坏）。"""
    try:
        raw = identity_path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    for field in REQUIRED_FIELDS:
        value = data.get(field)
        if field == "version":
            if not isinstance(value, int) or isinstance(value, bool):
                return None
        elif not isinstance(value, str) or not value:
            return None
    return data


def _find_matching_directories(paths, library_id: str) -> list[Path]:
    """扫描 libraries/ 下所有目录，返回 identity file 指向该 library_id 的目录。"""
    matches = []
    for entry in sorted(paths.libraries_dir.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        data = _read_identity_file(entry / IDENTITY_FILE_NAME)
        if data is not None and data.get("library_id") == library_id:
            matches.append(entry)
    return matches


def _status_detail(
    status: str,
    *,
    library_id: str,
    directory_name: str | None,
    authoritative: dict,
    current: dict | None = None,
    diff: list[dict] | None = None,
    summary: str,
) -> dict:
    return {
        "library_id": library_id,
        "directory_name": directory_name,
        "target_path": (
            f"libraries/{directory_name}/{IDENTITY_FILE_NAME}"
            if directory_name else None
        ),
        "status": status,
        "authoritative": authoritative,
        "current": current,
        "diff": diff or [],
        "rebuildable": status in REBUILDABLE_STATUSES,
        "summary": summary,
    }


def compute_identity_status(paths, library: dict) -> dict:
    """计算单个 Library 的 identity 状态（PRD 8.8.2、8.8.3）。

    目录不存在时执行目录改名识别：唯一匹配则自动更新 `directory_name`
    （属识别机制，不属修复动作）；多匹配/零匹配分别进入 duplicate/
    dir_missing。本函数不写通知，调用方按需落库。
    """
    library_id = library["library_id"]
    directory_name = library["directory_name"]
    authoritative = build_identity_data(
        library_id, library["original_name"], library["source_url"]
    )
    directory = (
        paths.libraries_dir / directory_name if directory_name else None
    )

    if directory is None or not directory.is_dir():
        matches = _find_matching_directories(paths, library_id)
        if len(matches) == 1:
            with transaction(paths) as conn:
                conn.execute(
                    "UPDATE library SET directory_name = ? WHERE library_id = ?",
                    (matches[0].name, library_id),
                )
            directory = matches[0]
        elif len(matches) > 1:
            return _status_detail(
                STATUS_DUPLICATE, library_id=library_id,
                directory_name=directory_name, authoritative=authoritative,
                summary="多个目录匹配同一 Library 身份，请手动清理多余目录后重新识别",
            )
        else:
            return _status_detail(
                STATUS_DIR_MISSING, library_id=library_id,
                directory_name=directory_name, authoritative=authoritative,
                summary=(
                    f"Library 目录缺失，期望路径 libraries/{directory_name}"
                    if directory_name else "Library 目录缺失，无法确定期望路径"
                ),
            )

    extra = [
        entry for entry in _find_matching_directories(paths, library_id)
        if entry != directory
    ]
    identity_path = directory / IDENTITY_FILE_NAME

    if not identity_path.is_file():
        if extra:
            return _status_detail(
                STATUS_DUPLICATE, library_id=library_id,
                directory_name=directory.name, authoritative=authoritative,
                summary="多个目录匹配同一 Library 身份，请手动清理多余目录后重新识别",
            )
        return _status_detail(
            STATUS_MISSING, library_id=library_id,
            directory_name=directory.name, authoritative=authoritative,
            summary=f"身份文件缺失（libraries/{directory.name}/{IDENTITY_FILE_NAME}）",
        )

    current = _read_identity_file(identity_path)
    if current is None:
        if extra:
            return _status_detail(
                STATUS_DUPLICATE, library_id=library_id,
                directory_name=directory.name, authoritative=authoritative,
                summary="多个目录匹配同一 Library 身份，请手动清理多余目录后重新识别",
            )
        return _status_detail(
            STATUS_CORRUPT, library_id=library_id,
            directory_name=directory.name, authoritative=authoritative,
            summary=f"身份文件损坏或结构无效（libraries/{directory.name}/{IDENTITY_FILE_NAME}）",
        )

    if extra:
        return _status_detail(
            STATUS_DUPLICATE, library_id=library_id,
            directory_name=directory.name, authoritative=authoritative,
            current=current,
            summary="多个目录匹配同一 Library 身份，请手动清理多余目录后重新识别",
        )

    diff = [
        {
            "field": field,
            "current": current.get(field),
            "authoritative": authoritative[field],
        }
        for field in REQUIRED_FIELDS
        if current.get(field) != authoritative[field]
    ]
    if diff:
        return _status_detail(
            STATUS_MISMATCH, library_id=library_id,
            directory_name=directory.name, authoritative=authoritative,
            current=current, diff=diff,
            summary=f"身份文件与数据库权威值不一致（libraries/{directory.name}/{IDENTITY_FILE_NAME}）",
        )
    return _status_detail(
        STATUS_OK, library_id=library_id,
        directory_name=directory.name, authoritative=authoritative,
        current=current,
        summary="身份文件正常",
    )


def scan_one(paths, library: dict) -> dict:
    """扫描单个 Library：计算状态；可重建异常（缺失/损坏/不匹配）走待处理
    入口推导，不写通知；不可重建异常（重复/目录缺失）按去重规则写
    identity_file_error 通知（PRD 7.6、7.7、8.8）。"""
    detail = compute_identity_status(paths, library)
    if (
        detail["status"] != STATUS_OK
        and detail["status"] not in REBUILDABLE_STATUSES
    ):
        _write_error_notification(
            paths, library["library_id"], detail["status"], detail["summary"]
        )
    return detail


def scan_identity_statuses(paths) -> dict[str, dict]:
    """扫描全部 Git Library（启动检查与列表实时计算共用入口）。"""
    conn = db.connect(paths)
    try:
        rows = conn.execute(
            "SELECT * FROM library WHERE source_type = 'git' AND sync_status = 'ready'"
            " ORDER BY library_id"
        ).fetchall()
    finally:
        conn.close()
    result = {}
    for row in rows:
        detail = scan_one(paths, dict(row))
        result[detail["library_id"]] = detail
    return result


def _write_error_notification(paths, library_id: str, ref_id: str, summary: str) -> None:
    """去重写通知：最新一条同 library_id + ref_id 的摘要与当前一致则不写。"""
    conn = db.connect(paths)
    try:
        latest = conn.execute(
            "SELECT ref_id, summary FROM notification"
            " WHERE kind = ? AND library_id = ? ORDER BY id DESC LIMIT 1",
            (_KIND, library_id),
        ).fetchone()
    finally:
        conn.close()
    if latest is not None and latest["ref_id"] == ref_id and latest["summary"] == summary:
        return
    with transaction(paths) as conn:
        insert_notification(
            conn, _KIND, summary, library_id=library_id, ref_id=ref_id
        )


def rebuild_identity_file(paths, library_id: str) -> dict:
    """以数据库权威值重建 identity file（PRD 8.8.3）。返回重建后的状态详情。

    - dir_missing / duplicate 不提供重建，抛 409；
    - 成功不自动修改通知状态。
    """
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT * FROM library WHERE library_id = ?", (library_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise errors.ApiError(404, "library_not_found", "Library 不存在")
    library = dict(row)
    detail = compute_identity_status(paths, library)
    status = detail["status"]
    if status == STATUS_DIR_MISSING:
        raise errors.ApiError(
            409, "identity_path_unavailable",
            f"Library 目录缺失，期望路径 libraries/{library['directory_name']}",
        )
    if status == STATUS_DUPLICATE:
        raise errors.ApiError(
            409, "identity_duplicate",
            "多个目录匹配同一 Library 身份，请先手动清理多余目录",
        )
    if status == STATUS_OK:
        raise errors.ApiError(409, "identity_already_ok", "身份文件已正常")
    write_identity_file(
        paths.libraries_dir / detail["directory_name"],
        library_id,
        library["original_name"],
        library["source_url"],
    )
    return compute_identity_status(paths, library)
