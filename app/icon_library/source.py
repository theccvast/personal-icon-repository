"""Source Store（K-003、K-004）。

管理 `source` 表：永久 Source Identity 与可移除 Provider Configuration。
Provider-specific config 由 Provider 自身 `validate_config` 校验；builtin 来源不可移除配置。
Upload Source 保持不可变。禁用不影响已保存 Local Icon。
"""

import hashlib
import json

from . import db, errors
from .config import AppPaths
from .ids import UPLOAD_SOURCE_ID, generate_source_id
from .providers import expected_source_type, get_identity_locator, get_provider
from .resolvers import RESOLVER_PROVIDER_TYPE
from .transactions import transaction


def _parse_config(value) -> dict | None:
    if value is None:
        return None
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _serialize_config(config: dict) -> str:
    return json.dumps(config or {}, ensure_ascii=False)


def _parse_identity_locator(value) -> dict:
    try:
        parsed = json.loads(value or "{}")
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _canonical_json(value) -> str:
    """用于来源身份的稳定 JSON 编码。"""
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def _build_identity(source_type: str, provider_type: str | None, identity_locator: dict) -> tuple[str, str]:
    """返回 SHA-256 identity_key 与规范化后的 identity_locator JSON。"""
    if not isinstance(identity_locator, dict):
        raise ValueError("identity_locator 必须是 JSON 对象")
    locator_json = _canonical_json(identity_locator)
    identity_payload = _canonical_json({
        "source_type": source_type,
        "provider_type": provider_type,
        "identity_locator": identity_locator,
    })
    identity_key = hashlib.sha256(identity_payload.encode("utf-8")).hexdigest()
    return identity_key, locator_json


def _validate_config(provider, provider_type: str, config):
    try:
        normalized = provider.validate_config(config or {})
        if normalized is None:
            return {}
        if not isinstance(normalized, dict):
            raise ValueError("Provider 配置必须是对象")
    except errors.ApiError:
        raise
    except Exception as error:
        raise errors.ApiError(
            400, "invalid_config", f"Provider 配置无效：{error}"
        ) from error
    return normalized


def _row_to_dict(row) -> dict:
    item = dict(row)
    item["config"] = _parse_config(item.get("config"))
    if "identity_locator" in item:
        item["identity_locator"] = _parse_identity_locator(item.get("identity_locator"))
    # configured 是 Provider Configuration 的派生状态，不单独持久化。
    # Upload 没有 Provider；已移除配置的远端 Source 同样为 False。
    item["configured"] = (
        item.get("source_type") in ("git", "api", "resolver")
        and bool(item.get("provider_type"))
        and item.get("enabled") is not None
        and item.get("config") is not None
    )
    return item


def list_sources(paths: AppPaths) -> list[dict]:
    conn = db.connect(paths)
    try:
        rows = conn.execute("SELECT * FROM source ORDER BY name, source_id").fetchall()
    finally:
        conn.close()
    items = []
    for row in rows:
        item = _row_to_dict(row)
        provider = get_provider(item.get("provider_type")) if item["configured"] else None
        item["browsable"] = (
            item["configured"]
            and item["enabled"] == 1
            and provider is not None
            and callable(getattr(provider, "browse", None))
        )
        items.append(item)
    return items


def list_enabled_sources(paths: AppPaths) -> list[dict]:
    """只返回配置存在且启用的 Git / API / Resolver 来源。"""
    conn = db.connect(paths)
    try:
        rows = conn.execute(
            "SELECT * FROM source "
            "WHERE source_type IN ('git', 'api', 'resolver') "
            "AND provider_type IS NOT NULL "
            "AND enabled = 1 "
            "AND config IS NOT NULL "
            "ORDER BY name, source_id"
        ).fetchall()
    finally:
        conn.close()
    items = [_row_to_dict(row) for row in rows]
    # 再以派生状态作一次防御性校验，绝不把半配置状态交给 Dispatcher。
    return [
        item for item in items
        if item["configured"] and item["enabled"] == 1 and isinstance(item["config"], dict)
    ]


def get_source(paths: AppPaths, source_id: str) -> dict:
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT * FROM source WHERE source_id = ?", (source_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise errors.ApiError(404, "source_not_found", "来源不存在")
    return _row_to_dict(row)


def get_source_name(paths: AppPaths, source_id: str) -> str:
    """只读取 Source Registry 当前名称；不要求 Provider Configuration 存在。"""
    conn = db.connect(paths)
    try:
        row = conn.execute(
            "SELECT name FROM source WHERE source_id = ?", (source_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise errors.ApiError(404, "source_not_found", "来源不存在")
    return row["name"]


def get_configured_source(paths: AppPaths, source_id: str) -> dict:
    """读取仍保有 Provider Configuration 的远端 Source。

    enabled=0 表示配置仍存在、只是停用；只有 enabled/config 为 NULL
    才代表配置已移除。调用方可据此阻止 Browse / Fetch。
    """
    item = get_source(paths, source_id)
    if (
        item["source_type"] == "upload"
        or item["enabled"] is None
        or item["config"] is None
    ):
        raise errors.ApiError(
            409,
            "source_configuration_removed",
            "来源的 Provider Configuration 已移除，请重新添加该来源后再试",
        )
    return item


def create_source(
    paths: AppPaths,
    *,
    name: str,
    source_type: str,
    provider_type: str,
    config: dict | None = None,
    builtin: bool = False,
    return_created: bool = False,
) -> dict | tuple[dict, bool]:
    name = (name or "").strip()
    if not name:
        raise errors.ApiError(400, "invalid_name", "来源名称不能为空")
    if source_type not in ("git", "api", "resolver"):
        raise errors.ApiError(
            400, "invalid_source_type", "source_type 必须为 git / api / resolver"
        )
    provider = get_provider(provider_type)
    if provider is None:
        raise errors.ApiError(400, "unknown_provider", f"未知 Provider：{provider_type}")
    expected_type = expected_source_type(provider)
    if expected_type is not None and source_type != expected_type:
        raise errors.ApiError(
            400,
            "source_type_mismatch",
            f"Provider {provider_type} 必须使用 source_type={expected_type}",
        )
    normalized = _validate_config(provider, provider_type, config)
    try:
        identity_locator = get_identity_locator(provider, normalized)
        identity_key, identity_locator_json = _build_identity(
            source_type, provider_type, identity_locator
        )
    except Exception as error:
        raise errors.ApiError(
            400, "invalid_identity_locator", f"Provider 身份定位无效：{error}"
        ) from error
    with transaction(paths) as conn:
        existing = [row[0] for row in conn.execute("SELECT source_id FROM source")]
        source_id = generate_source_id(existing)
        cursor = conn.execute(
            "INSERT INTO source"
            " (source_id, name, source_type, provider_type, enabled, builtin, config,"
            " identity_key, identity_locator)"
            " VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?)"
            " ON CONFLICT(identity_key) DO NOTHING",
            (
                source_id,
                name,
                source_type,
                provider_type,
                int(builtin),
                _serialize_config(normalized),
                identity_key,
                identity_locator_json,
            ),
        )
        created = cursor.rowcount == 1
        if not created:
            # INSERT 的 identity_key 唯一约束是并发创建的最终仲裁点。
            # 无论是普通重复添加还是并发请求命中冲突，都重新读取完整身份记录。
            existing_row = conn.execute(
                "SELECT * FROM source WHERE identity_key = ?",
                (identity_key,),
            ).fetchone()
            if existing_row is None:
                raise errors.ApiError(
                    409, "source_identity_conflict", "来源身份冲突，请重试"
                )

            # identity_key 是摘要；再核对原始身份字段，避免摘要冲突或数据库异常
            # 导致把一个 Source ID 复用给另一个来源。
            if (
                existing_row["source_type"] != source_type
                or existing_row["provider_type"] != provider_type
                or _parse_identity_locator(existing_row["identity_locator"])
                != identity_locator
            ):
                raise errors.ApiError(
                    409, "source_identity_conflict", "来源身份数据不一致，请检查来源记录"
                )

            source_id = existing_row["source_id"]
            configuration_removed = (
                existing_row["enabled"] is None
                and existing_row["config"] is None
            )
            configuration_present = (
                existing_row["enabled"] is not None
                and existing_row["config"] is not None
            )

            if configuration_removed:
                # 恢复配置与重新启用必须在同一事务、同一条 UPDATE 中完成。
                # 不更新 name / builtin / identity 字段，保留永久来源身份。
                conn.execute(
                    "UPDATE source SET enabled = 1, config = ? "
                    "WHERE source_id = ? AND enabled IS NULL AND config IS NULL",
                    (_serialize_config(normalized), source_id),
                )
            elif not configuration_present:
                # 正式 Schema 的 CHECK 约束不允许这种状态；若数据库异常，
                # 不尝试猜测修复，以免写入半配置状态。
                raise errors.ApiError(
                    500,
                    "source_configuration_invalid",
                    "来源配置状态异常，无法安全恢复",
                )
    item = get_source(paths, source_id)
    return (item, created) if return_created else item


def update_source(
    paths: AppPaths,
    source_id: str,
    *,
    name: str | None = None,
    enabled: bool | None = None,
    config: dict | None = None,
) -> dict:
    normalized_name = None
    if name is not None:
        if not isinstance(name, str) or not name.strip():
            raise errors.ApiError(400, "invalid_name", "来源名称不能为空")
        normalized_name = name.strip()

    # 在同一写事务内读取并校验当前状态，避免配置移除与 PATCH 交错写入。
    with transaction(paths) as conn:
        row = conn.execute(
            "SELECT * FROM source WHERE source_id = ?", (source_id,)
        ).fetchone()
        if row is None:
            raise errors.ApiError(404, "source_not_found", "来源不存在")
        current = _row_to_dict(row)

        if current["source_type"] == "upload":
            if enabled is not None or config is not None:
                raise errors.ApiError(
                    403,
                    "upload_source_immutable",
                    "Upload 来源不可修改 Provider Configuration 或启用状态",
                )

        if enabled is not None and not isinstance(enabled, bool):
            raise errors.ApiError(400, "invalid_enabled", "enabled 必须为布尔值")

        if (
            (enabled is not None or config is not None)
            and (
                current["enabled"] is None
                or current["config"] is None
            )
        ):
            raise errors.ApiError(
                409,
                "source_configuration_removed",
                "来源配置已移除；请通过重新添加同一来源恢复配置",
            )

        normalized_config = None
        if config is not None:
            provider = get_provider(current["provider_type"])
            if provider is None:
                raise errors.ApiError(
                    400, "unknown_provider", f"未知 Provider：{current['provider_type']}"
                )
            # 部分更新语义：未提交的 key 沿用当前值，避免「整体替换 config」清空未提交字段。
            merged = {**current["config"], **(config or {})}
            normalized_config = _validate_config(provider, current["provider_type"], merged)
            # L-003：Provider 声明的身份字段（如 GitHub 的 repository_url/branch）不可原地修改。
            immutable_keys = getattr(provider, "immutable_config_keys", frozenset())
            for key in immutable_keys:
                if key not in config:
                    continue
                if normalized_config.get(key) != current["config"].get(key):
                    raise errors.ApiError(
                        400,
                        "immutable_source_identity",
                        f"Source 身份字段 {key} 不可修改；如需更换请重新添加来源",
                    )
            try:
                updated_identity_locator = get_identity_locator(provider, normalized_config)
            except Exception as error:
                raise errors.ApiError(
                    400, "invalid_identity_locator", f"Provider 身份定位无效：{error}"
                ) from error
            if updated_identity_locator != current.get("identity_locator"):
                raise errors.ApiError(
                    400,
                    "immutable_source_identity",
                    "配置变更会改变 Source Identity；如需更换来源定位，请重新添加来源",
                )

        if normalized_name is not None:
            conn.execute(
                "UPDATE source SET name = ? WHERE source_id = ?",
                (normalized_name, source_id),
            )
        if enabled is not None:
            conn.execute(
                "UPDATE source SET enabled = ? WHERE source_id = ?",
                (int(enabled), source_id),
            )
        if normalized_config is not None:
            conn.execute(
                "UPDATE source SET config = ? WHERE source_id = ?",
                (_serialize_config(normalized_config), source_id),
            )
    return get_source(paths, source_id)


def remove_provider_configuration(paths: AppPaths, source_id: str) -> None:
    """移除远端 Source 的 Provider Configuration，但永久保留 Source Identity。"""
    with transaction(paths) as conn:
        row = conn.execute(
            "SELECT * FROM source WHERE source_id = ?", (source_id,)
        ).fetchone()
        if row is None:
            raise errors.ApiError(404, "source_not_found", "来源不存在")
        current = _row_to_dict(row)

        if current["source_type"] == "upload":
            raise errors.ApiError(
                403, "upload_source_immutable", "Upload 来源不可删除"
            )
        if current["builtin"]:
            raise errors.ApiError(403, "builtin_source", "内置来源不可删除")

        # 已移除时重复 DELETE 是幂等操作；不删除 Source Identity。
        if current["enabled"] is None and current["config"] is None:
            return
        if current["enabled"] is None or current["config"] is None:
            raise errors.ApiError(
                500,
                "source_configuration_invalid",
                "来源配置状态异常，无法安全移除",
            )

        conn.execute(
            "UPDATE source SET enabled = NULL, config = NULL WHERE source_id = ?",
            (source_id,),
        )


BUILTIN_API_SOURCES = (
    {
        "name": "Iconify",
        "provider_type": "iconify",
        "config": {},
    },
    {
        "name": "Grida Icons",
        "provider_type": "grida",
        "config": {},
    },
    {
        "name": "Open Icon",
        "provider_type": "open_icon",
        "config": {},
    },
)

BUILTIN_RESOLVER_SOURCES = (
    {
        "name": "DuckDuckGo Icons",
        "config": {
            "endpoint_template": "https://icons.duckduckgo.com/ip3/{domain}.ico",
            "input_mode": "domain",
            "response_type": "direct",
        },
    },
    {
        "name": "favicon.vip",
        "config": {
            "endpoint_template": "https://www.favicon.vip/get.php?url={url}",
            "input_mode": "url",
            "response_type": "direct",
        },
    },
    {
        "name": "bqb.cool",
        "config": {
            "endpoint_template": "https://icon.bqb.cool/?url={url}",
            "input_mode": "url",
            "response_type": "direct",
        },
    },
)


def _ensure_upload_source(paths: AppPaths) -> None:
    """确保固定 Upload Identity 存在；身份冲突时拒绝启动。"""
    identity_locator = {"kind": "upload"}
    identity_key, identity_locator_json = _build_identity(
        "upload", None, identity_locator
    )

    with transaction(paths) as conn:
        # 启动可能由多个 Worker / WSGI 进程同时触发；先取得写锁再检查，
        # 避免两个进程同时判断“不存在”后竞争插入固定 Upload ID。
        conn.execute("BEGIN IMMEDIATE")
        by_id = conn.execute(
            "SELECT * FROM source WHERE source_id = ?", (UPLOAD_SOURCE_ID,)
        ).fetchone()
        by_key = conn.execute(
            "SELECT * FROM source WHERE identity_key = ?", (identity_key,)
        ).fetchone()

        if by_id is not None or by_key is not None:
            if (
                by_id is None
                or by_key is None
                or by_id["source_id"] != by_key["source_id"]
            ):
                raise RuntimeError("Upload Source 身份冲突，拒绝启动")

            if (
                by_id["source_type"] != "upload"
                or by_id["provider_type"] is not None
                or by_id["enabled"] is not None
                or by_id["config"] is not None
                or by_id["builtin"] != 1
                or by_id["identity_key"] != identity_key
                or _parse_identity_locator(by_id["identity_locator"])
                != identity_locator
            ):
                raise RuntimeError("固定 Upload Source 记录不符合身份约束，拒绝启动")
            # 只验证，不重置已有 name 或任何持久字段。
            return

        conn.execute(
            "INSERT INTO source "
            "(source_id, name, source_type, provider_type, enabled, builtin, config, "
            "identity_key, identity_locator) "
            "VALUES (?, 'Upload', 'upload', NULL, NULL, 1, NULL, ?, ?)",
            (UPLOAD_SOURCE_ID, identity_key, identity_locator_json),
        )


def _ensure_builtin_provider_source(
    paths: AppPaths,
    *,
    name: str,
    source_type: str,
    provider_type: str,
    config: dict,
) -> None:
    """按 Provider 的规范化身份逐条确保内置远端 Source 存在。

    这是 insert-only 初始化：命中既有 identity_key 后验证身份并确保 builtin=1；
    不恢复 Provider Configuration，也不重置 name、enabled 或 config。
    """
    provider = get_provider(provider_type)
    if provider is None:
        raise RuntimeError(f"内置 Provider 未注册：{provider_type}")

    expected_type = expected_source_type(provider)
    if expected_type is not None and expected_type != source_type:
        raise RuntimeError(
            f"内置 Provider {provider_type} 的 Source Type 不匹配：{source_type}"
        )

    normalized_config = _validate_config(provider, provider_type, config)
    identity_locator = get_identity_locator(provider, normalized_config)
    identity_key, identity_locator_json = _build_identity(
        source_type, provider_type, identity_locator
    )

    with transaction(paths) as conn:
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute(
            "SELECT * FROM source WHERE identity_key = ?", (identity_key,)
        ).fetchone()
        if existing is not None:
            if (
                existing["source_type"] != source_type
                or existing["provider_type"] != provider_type
                or existing["identity_key"] != identity_key
                or _parse_identity_locator(existing["identity_locator"])
                != identity_locator
            ):
                raise RuntimeError(
                    f"内置 Source 身份记录不一致：{provider_type}"
                )
            # 固定 Catalog / 内置 Resolver 的身份属于系统内置来源。
            # 允许把同一身份的早期手动记录升级为 builtin，但不触碰用户名称、
            # 启用状态或运行配置。
            if existing["builtin"] != 1:
                conn.execute(
                    "UPDATE source SET builtin = 1 WHERE source_id = ?",
                    (existing["source_id"],),
                )
            return

        existing_ids = [
            row[0] for row in conn.execute("SELECT source_id FROM source")
        ]
        source_id = generate_source_id(existing_ids)
        conn.execute(
            "INSERT INTO source "
            "(source_id, name, source_type, provider_type, enabled, builtin, config, "
            "identity_key, identity_locator) "
            "VALUES (?, ?, ?, ?, 1, 1, ?, ?, ?)",
            (
                source_id,
                name,
                source_type,
                provider_type,
                _serialize_config(normalized_config),
                identity_key,
                identity_locator_json,
            ),
        )


def ensure_builtin_sources(paths: AppPaths) -> None:
    """逐条确保固定 Upload、API 与 URL Resolver Source Identity 存在。

    初始化只新增缺失身份。命中已有远端固定身份时，仅确保 builtin=1；不恢复
    Provider Configuration，也不覆盖用户修改过的 name、enabled 和 config。
    Upload 是所有直接导入路径的归属，初始化失败必须向上抛出，阻止应用进入可写状态。
    """
    _ensure_upload_source(paths)

    for spec in BUILTIN_API_SOURCES:
        _ensure_builtin_provider_source(
            paths,
            name=spec["name"],
            source_type="api",
            provider_type=spec["provider_type"],
            config=spec["config"],
        )

    for spec in BUILTIN_RESOLVER_SOURCES:
        _ensure_builtin_provider_source(
            paths,
            name=spec["name"],
            source_type="resolver",
            provider_type=RESOLVER_PROVIDER_TYPE,
            config=spec["config"],
        )
