"""Libraries 管理 API（PRD 13.2、8.8.3）。"""

from flask import jsonify, request

from .. import db, errors
from ..transactions import transaction
from ..libraries import identity as identity_mod
from ..libraries import registry
from ..sync import engine
from . import api_bp, current_manager, current_paths, current_unavailable


@api_bp.get("/libraries")
def list_libraries():
    paths = current_paths()
    manager = current_manager()
    status_map = {
        item["library_id"]: item
        for item in manager.status()
        if item["library_id"] is not None
    }
    identity_status = identity_mod.scan_identity_statuses(paths)
    return jsonify(
        registry.list_libraries(
            paths,
            status_map,
            unavailable=current_unavailable(),
            identity_status=identity_status,
        )
    )


@api_bp.post("/libraries/remote-dirs")
def remote_dirs():
    """读取远端仓库顶层目录（只读元数据，不下载文件内容），供添加/追加目录选择。"""
    body = request.get_json(silent=True) or {}
    source_url = registry.normalize_source_url(body.get("source_url"))
    branch = body.get("branch") or None
    if branch is not None:
        if not isinstance(branch, str) or not branch.strip() or branch.startswith("-"):
            raise errors.ApiError(400, "invalid_branch", "分支名称无效")
        branch = branch.strip()
    try:
        resolved_branch, directories = engine.list_remote_top_dirs(source_url, branch)
    except engine.GitCommandError as error:
        raise errors.ApiError(400, error.code, error.message) from error
    return jsonify({"directories": directories, "branch": resolved_branch})


@api_bp.post("/libraries")
def add_library():
    paths = current_paths()
    manager = current_manager()
    body = request.get_json(silent=True) or {}
    source_url = registry.normalize_source_url(body.get("source_url"))
    registry.ensure_url_unique(paths, source_url)
    branch = body.get("branch") or None
    if branch is not None:
        if not isinstance(branch, str) or not branch.strip() or branch.startswith("-"):
            raise errors.ApiError(400, "invalid_branch", "分支名称无效")
        branch = branch.strip()
    sync_dirs = _validate_sync_dirs(body.get("sync_dirs"))
    library_id = registry.preallocate_library(
        paths, source_url, branch, auto_sync_enabled=1, sync_dirs=sync_dirs,
    )
    manager.add_initial(
        source_url, branch, library_id=library_id,
        auto_sync_enabled=1, sync_dirs=sync_dirs,
    )
    return jsonify({
        "status": "starting",
        "source_url": source_url,
        "library_id": library_id,
    }), 202


@api_bp.get("/libraries/<raw_id>")
def get_library(raw_id):
    library_id = _normalize_library_id(raw_id)
    _ensure_library_available(library_id)
    manager = current_manager()
    status_map = {
        item["library_id"]: item
        for item in manager.status()
        if item["library_id"] is not None
    }
    return jsonify(registry.get_library(current_paths(), library_id, status_map))


@api_bp.delete("/libraries/<raw_id>")
def delete_library(raw_id):
    library_id = _normalize_library_id(raw_id)
    _ensure_library_available(library_id)
    manager = current_manager()
    running = [
        item for item in manager.status()
        if item["library_id"] == library_id
        and item["phase"] not in ("done", "failed", "cancelled")
    ]
    if running:
        raise errors.ApiError(409, "sync_in_progress", "Library 正在同步，请先取消或等待完成")
    paths = current_paths()
    source_url = _library_source_url(paths, library_id)
    registry.delete_library(paths, library_id)
    if source_url == registry.HD_ICONS_SOURCE_URL:
        # 系统自动预分配：删除后立即重建“未下载”占位（PRD 8.1.5）
        registry.ensure_preset_hd_icons(paths)
    return "", 204


@api_bp.patch("/libraries/<raw_id>")
def update_library(raw_id):
    """仅改 auto_sync_enabled / display_name / add_dirs（PRD 8.1.3、8.5.4、13.2）。

    写 library 行；`sync_status=pending`（含 HD-Icons 系统预分配行）不支持
    改名，`ready` 后可改。
    """
    body = request.get_json(silent=True) or {}
    unknown = set(body) - {"auto_sync_enabled", "display_name", "add_dirs"}
    if unknown:
        raise errors.ApiError(
            400, "unknown_field",
            "仅支持修改 auto_sync_enabled / display_name / add_dirs",
            details={"fields": sorted(unknown)},
        )
    if not body:
        raise errors.ApiError(400, "missing_field", "缺少可更新字段")
    enabled = body.get("auto_sync_enabled")
    if enabled is not None and not isinstance(enabled, bool):
        raise errors.ApiError(
            400, "invalid_field", "auto_sync_enabled 必须是布尔值"
        )
    display_name = body.get("display_name")
    if display_name is not None:
        if not isinstance(display_name, str) or not display_name.strip():
            raise errors.ApiError(400, "invalid_display_name", "显示名称不能为空")
        display_name = display_name.strip()
    paths = current_paths()
    add_dirs = body.get("add_dirs")
    if add_dirs is not None:
        _validate_sync_dirs(add_dirs)
    library_id = _normalize_library_id(raw_id)
    with transaction(paths) as conn:
        row = conn.execute(
            "SELECT * FROM library WHERE library_id = ?"
            " AND source_type = 'git'",
            (library_id,),
        ).fetchone()
        if row is None:
            raise errors.ApiError(404, "library_not_found", "Library 不存在")
        if display_name is not None and row["sync_status"] != "ready":
            raise errors.ApiError(
                400, "invalid_field", "未初始化完成的 Library 不支持修改显示名称"
            )
        if enabled is not None:
            conn.execute(
                "UPDATE library SET auto_sync_enabled = ? WHERE library_id = ?",
                (1 if enabled else 0, library_id),
            )
        if display_name is not None:
            duplicate = conn.execute(
                "SELECT 1 FROM library WHERE display_name = ? COLLATE NOCASE"
                " AND library_id != ? AND source_type = 'git'",
                (display_name, library_id),
            ).fetchone()
            if duplicate is not None:
                raise errors.ApiError(409, "conflict_name_exists", "存在同名 Library")
            conn.execute(
                "UPDATE library SET display_name = ? WHERE library_id = ?",
                (display_name, library_id),
            )
        if add_dirs is not None:
            row = conn.execute(
                "SELECT sync_dirs FROM library WHERE library_id = ?",
                (library_id,),
            ).fetchone()
            merged = _merge_sync_dirs(row["sync_dirs"], add_dirs)
            conn.execute(
                "UPDATE library SET sync_dirs = ? WHERE library_id = ?",
                (merged, library_id),
            )
    return "", 204

@api_bp.post("/libraries/<raw_id>/sync")
def sync_library(raw_id):
    library_id = _normalize_library_id(raw_id)
    _ensure_library_available(library_id)
    paths = current_paths()
    row = _library_row(paths, library_id)
    if row is None:
        raise errors.ApiError(404, "library_not_found", "Library 不存在")
    if row["sync_status"] == "pending":
        import json

        try:
            dirs = json.loads(row["sync_dirs"] or "[]")
        except (TypeError, ValueError):
            dirs = []
        if not isinstance(dirs, list) or not dirs:
            raise errors.ApiError(
                400, "sync_dirs_required", "该 Library 尚未选择同步目录，请先选择目录"
            )
    current_manager().sync_now(library_id)
    return jsonify({"status": "starting"}), 202


@api_bp.post("/libraries/<raw_id>/sync/cancel")
def cancel_sync(raw_id):
    library_id = _normalize_library_id(raw_id)
    _ensure_library_available(library_id)
    current_manager().cancel(library_id)
    return "", 204


@api_bp.get("/libraries/<raw_id>/identity")
def library_identity(raw_id):
    library_id = _normalize_library_id(raw_id)
    paths = current_paths()
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT * FROM library WHERE library_id = ?", (library_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise errors.ApiError(404, "library_not_found", "Library 不存在")
    return jsonify(identity_mod.compute_identity_status(paths, dict(row)))


@api_bp.post("/libraries/<raw_id>/identity/rebuild")
def library_identity_rebuild(raw_id):
    library_id = _normalize_library_id(raw_id)
    identity_mod.rebuild_identity_file(current_paths(), library_id)
    return "", 204


def _library_row(paths, library_id: str):
    conn = db.connect(paths)
    try:
        return conn.execute(
            "SELECT sync_status, sync_dirs FROM library WHERE library_id = ?",
            (library_id,),
        ).fetchone()
    finally:
        conn.close()


def _ensure_library_available(library_id: str) -> None:
    """发布恢复失败（core_error）的 Library：停止管理读取（PRD 8.5.3、8.8.5）。"""
    summary = current_unavailable().get(library_id)
    if summary is not None:
        raise errors.ApiError(503, "core_unavailable", summary)


def _library_source_url(paths, library_id: str) -> str | None:
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT source_url FROM library WHERE library_id = ?",
            (library_id,),
        ).fetchone()
    finally:
        conn.close()
    return row["source_url"] if row else None


def _normalize_library_id(raw_id) -> str:
    from ..ids import normalize_external_id

    library_id = normalize_external_id(raw_id)
    if library_id is None or not library_id.startswith("L_"):
        raise errors.ApiError(400, "invalid_library_id", "Library ID 无效")
    return library_id


def _validate_sync_dirs(value) -> list[str]:
    """校验同步目录列表：非空 list、元素为合法顶层目录名，返回去重结果。

    顶层目录名要求：非空、不含正斜杠或反斜杠、不是 `.`/`..`。
    """
    if not isinstance(value, list) or not value:
        raise errors.ApiError(400, "invalid_sync_dirs", "请至少选择一个同步目录")
    result = []
    for item in value:
        if not isinstance(item, str):
            raise errors.ApiError(400, "invalid_sync_dirs", "同步目录必须是字符串")
        name = item.strip()
        if not name or "/" in name or "\\" in name or name in (".", ".."):
            raise errors.ApiError(400, "invalid_sync_dirs", f"同步目录无效：{item}")
        if name not in result:
            result.append(name)
    return result


def _merge_sync_dirs(current: str | None, add_dirs: list[str]) -> str:
    """把 add_dirs 追加进现有 sync_dirs JSON（去重），返回新 JSON 字符串。"""
    import json

    try:
        existing = json.loads(current or "[]")
        if not isinstance(existing, list):
            existing = []
    except (TypeError, ValueError):
        existing = []
    for name in add_dirs:
        if name not in existing:
            existing.append(name)
    return json.dumps(existing)
