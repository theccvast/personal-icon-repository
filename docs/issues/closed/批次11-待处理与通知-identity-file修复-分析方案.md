# 批次 11：待处理与通知、identity file 修复 — 分析方案

> 定位：批次 11 实施前分析方案，供用户评审；确认后据此实现并勾选任务清单复选框。
> 对应 PRD：6.8（两入口分离）、7.6（待处理入口）、7.7（通知中心）、8.8（待处理与通知、identity file 修复、启动检查）、11.10（notification 表）、13.3（pending 中间层）。
> 对应任务清单：`docs/tasks/active/Icon_Repository_实施任务清单_v1.0.md` 批次 11。
> 对应验收标准：`docs/PRD/Icon_Repository_MVP验收标准_v2.0.md` 第 10 章。
> 前提：批次 6 已实现 `resolve_remote_deleted` / `resolve_conflict` 业务函数与 `sync_conflict` 通知写入；批次 8 已搭 `/pending`、`/notifications` 框架页；批次 10 认证已完成。本批只实现业务/API/UI 联调，不新增 Schema 表（notification 表已由 v2 迁移引入）。

## 1. 现状核对

- **待处理业务函数已就绪**：`libraries/icons.py` 的 `resolve_remote_deleted(paths, library_id, icon_id, action)`（keep/delete）与 `resolve_conflict(paths, conflict_id, action, *, sync_now=None)`（ignore_new/accept，accept 需注入 `sync_now`）已实现并通过单测；本批 API 层直接包装。
- **通知写入已就绪**：`notifications.py` 的 `insert_notification(conn, kind, summary, *, library_id, ref_id)` 已存在；`sync_failed`、`sync_conflict`、`core_error` 三类通知已在同步/发布/恢复路径写入（`sync/git.py`、`sync/conflicts.py`、`sync/engine.py`、`sync/publish.py`）。
- **通知表已存在**：`notification` 表由 Schema 迁移 v2 引入（`kind`/`library_id`/`ref_id`/`summary`/`created_at`/`read_at`），无 DDL 变更。
- **页面框架已存在**：`/pending`、`/notifications` 页面路由与空态模板（批次 8）；前端 JS 尚未实现。
- **identity file 现状**：`libraries/identity.py` 只实现首次同步的原子写入；**识别扫描、修复、目录改名识别均未实现**。`registry.resolve_library_directory` 注释明确"identity 识别批次 11"。
- **启动检查现状**：`bootstrap.create_app` 已执行 `schema.initialize`（DB 可用性+迁移）与 `recover_pending_jobs`（发布日志恢复 + `core_error` 通知 + 返回 `unavailable` 字典）；但 `unavailable`（Library 发布恢复失败）**尚未真正拦截管理/外链读取**，属本批补漏。
- **Upload 不受影响**：icon 表约束保证 Upload 恒为 `alive/alive`，远端先删推导天然排除 Upload。

## 2. 待处理入口（pending 中间层，PRD 7.6、13.3）

### 2.1 事项推导

```text
远端先删   ：icon.source_status='deleted' AND user_status='alive'
             AND 该 (library_id, source_path) 无 icon_ignore 记录
             （已保留的写 preserve_source_deleted Ignore、已用户删除的 user_status='deleted'，均天然排除）
路径复用冲突：读取 icon_sync_conflict 表全部开放记录
```

- 推导实时执行，不新增持久化表（PRD 7.6"存储层不合并、不新增待处理表"）。
- 每项返回展示元数据：类型、Library 名、图标展示名、来源路径、检测/最后出现时间；冲突额外给 Blob 差异提示（不同内容哈希，不提供具体 diff）。

### 2.2 API

```text
GET /api/pending
  → 200 {"items": [
      {"id": "remote_deleted:I_xxxx", "type": "remote_deleted",
       "library_id": "L_xxxx", "library_name": "...", "icon_id": "I_xxxx",
       "display_name": "...", "source_path": "...", "detected_at": 123},
      {"id": "conflict:5", "type": "conflict",
       "library_id": "L_xxxx", "library_name": "...", "icon_id": "I_xxxx",
       "display_name": "...", "source_path": "...",
       "remote_blob_id": "...", "existing_source_blob_id": "...",
       "detected_at": 123, "last_seen_at": 456}
    ]}

POST /api/pending/<id>/resolve   body: {"action": "..."}
  remote_deleted:I_xxxx → action ∈ keep | delete → resolve_remote_deleted(...)
  conflict:5            → action ∈ ignore_new | accept → resolve_conflict(..., sync_now=current_manager().sync_now)
  → 200 {"ok": true}
```

- `id` 解码：`remote_deleted:` 前缀后必须是合法 `I_` 图标 ID；`conflict:` 前缀后必须是整数；未知前缀 / 解码失败 → 404 `pending_not_found`。
- 动作非法 → 400 `invalid_action`；业务函数既有错误码原样透出（`icon_state_conflict` 409、`conflict_not_found` 404、`icon_not_found` 404）。
- `accept` 的 `sync_now` 注入：API 层从 `current_manager()` 取 `sync_now`，复用批次 6 已确认的"终态任务直接替换"语义。

### 2.3 分组与排序（展示层）

- 前端按 Library 与类型分组折叠（PRD 7.6），服务端按 `library_name, type` 排序返回，存储层不合并。

## 3. 通知入口（PRD 7.7、8.8.2）

### 3.1 通知来源

| kind | 写入方（已就绪） | 说明 |
|---|---|---|
| `sync_failed` | 同步失败终态 | 已写入 |
| `sync_conflict` | 冲突终态 | 已写入（批次 6） |
| `core_error` | 发布恢复失败 / 核心异常 | 已写入 |
| `identity_file_error` | 识别扫描（本批新增，仅不可重建：重复/目录缺失） | `library_id` 关联，`ref_id` 区分异常类型；可重建（缺失/损坏/不匹配）不写通知，改由待处理入口推导 |

### 3.2 API

```text
GET /api/notifications?limit=&offset=
  → 200 {"items": [{"id": 1, "kind": "sync_failed", "library_id": "L_xxxx",
       "ref_id": null, "summary": "...", "created_at": 123, "read_at": null}],
       "total": n}           # 按 created_at DESC, id DESC 倒序；limit 默认 50

POST /api/notifications/<int:id>/read   → 204（幂等：已读再读仍 204；不存在 404）
POST /api/notifications/read-all        → 204（决策点 1）
```

- 不提供删除/清除/重检（PRD 7.7"除标记已读外无其他操作"）；已读折叠/淡出、保留历史为前端行为。
- 分页采用简单 `limit/offset`（数据量小，不建索引，PRD 11.11 不涉及通知表）。

### 3.3 identity 异常通知的去重（决策点 2）

- 识别扫描每次执行会重复看到同一异常；通知是"已发生的事实"，同一持续异常不应反复写。
- 建议规则：写前检查该 Library 最新一条 `identity_file_error`（同 `library_id`、同 `ref_id` 异常类型）；**ref_id 与 summary 均与当前扫描结果一致 → 不写；不一致（状态变化或首次）→ 写**。
- 效果：持续缺失只写一条；缺失→损坏（状态变化）写新条；用户已读后同状态不重发；修复后复发（同状态）不再打扰（罕见场景，可接受）。
- `ref_id` 取值：`missing` / `corrupt` / `mismatch` / `duplicate` / `dir_missing`。
- 2026-08-11 用户拍板：去重规则仅对不可重建状态生效；可重建状态（缺失/损坏/不匹配）不写通知，直接进入待处理入口带「修复」按钮（见 2.1 补充与第 5 节）。

## 4. identity file 识别扫描（PRD 8.8.2、8.8.3）

新增 `libraries/identity.py` 的扫描能力（或独立模块），对每个 Git Library 计算状态并写通知：

| 状态 | 判定 | 动作 |
|---|---|---|
| `ok` | `directory_name` 目录存在，identity file 存在且与权威值一致 | 无 |
| `missing` | 目录存在，identity file 不存在 | 待处理（可重建，一键修复）；不写通知 |
| `corrupt` | identity file 存在但 JSON 解析失败或缺关键字段/类型错 | 待处理（可重建，一键修复）；不写通知 |
| `mismatch` | 字段存在但与权威值不一致 | 待处理（可重建，一键修复）；不写通知；面板展示差异对比 |
| `duplicate` | 除正目录外，`libraries/` 下另有目录的 identity file 指向同一 `library_id`（含正目录也缺失时的多目录匹配） | 写通知；不可重建，提示手动清理 |
| `dir_missing` | `directory_name` 目录不存在，且无任何目录 identity file 匹配该 `library_id` | 写通知；不可重建，提示期望路径 |

### 4.1 目录改名识别（PRD 8.8.3 第三段）

- 扫描时若 `directory_name` 目录不存在：遍历 `libraries/` 下所有目录读取 identity file；
- **唯一匹配**该 `library_id` → 自动更新 `directory_name`（写 DB），恢复正常，不写异常通知（属识别机制，不属修复动作）；
- 多个目录匹配 → `duplicate` 异常（不判定正本，提示手动清理）；
- 零匹配 → `dir_missing` 异常。
- 注意：`directory_name` 有 UNIQUE 约束，改名识别时若目标目录名与其它 Library 冲突不可能发生（每目录至多一个 identity file，且 `library_id` 全局唯一）。

### 4.2 扫描触发时机（决策点 3）

- 建议：**容器启动检查时执行一次** + **`GET /api/libraries` 时实时执行**（列表页即时反映用户手工改文件后的状态）。
- 实时执行只计算状态返回给前端；通知写入仍按 3.3 去重，仅状态变化时落库。列表响应中每条目附加 `identity_status` 与异常摘要，前端在卡片展示徽标与修复入口。

## 5. identity file 修复（重建，PRD 8.8.3）

```text
GET  /api/libraries/<id>/identity
  → 200 {
      "library_id": "L_xxxx", "directory_name": "...",
      "target_path": "libraries/<directory_name>/ICON_REPOSITORY_LIBRARY_IDENTITY.json",
      "status": "missing" | "corrupt" | "mismatch",
      "authoritative": {"_notice": "...", "version": 1, "library_id": "...",
                        "original_name": "...", "source_url": "..."},
      "current": {...} | null,          # 存在时原样返回
      "diff": [{"field": "source_url", "current": "...", "authoritative": "..."}],  # 仅 mismatch
      "rebuildable": true
    }

POST /api/libraries/<id>/identity/rebuild   → 204（幂等：已是权威值仍 204）
```

- 重建前提：`directory_name` 目录存在 + 状态为 `missing` / `corrupt` / `mismatch`；以数据库权威值原子写入（复用 `write_identity_file`）。
- 重建入口：libraries 列表对应 Library 条目，以及待处理入口（可重建异常进入 `GET /api/pending`，`POST /api/pending/identity:<library_id>/resolve` + `action=repair` 包装重建）。
- 异常分支：
  - `dir_missing` → 409 `identity_path_unavailable`，`details` 含期望目录路径 `libraries/<directory_name>`；用户恢复目录路径后重新识别。
  - `duplicate` → 409 `identity_duplicate`，提示手动清理多余目录；清理后通知可自行标记已读。
  - `ok` → 409 `identity_already_ok`（不应出现的兜底）。
- 可重建异常不写 `identity_file_error` 通知，修复后待处理条目自动消失；不可重建异常的通知保持只读 + 已读管理，由用户自行标记已读。
- 只改目录名而身份文件完好 → 不属修复范畴，由 4.1 目录改名识别处理，不在本面板出现。

## 6. 启动检查与核心异常拦截（PRD 8.8.5、8.5.3）

### 6.1 启动检查流水

现状已具备：`schema.initialize`（初始化/加载 SQLite、迁移、DB 可用性）→ `recover_pending_jobs`（发布日志恢复 + `core_error` 通知）。本批追加：

- 启动时执行一次 identity 扫描（4.2），生成 `identity_file_error` 通知（基础文件一致性检查的主要部分）；
- 扫描结果存入 `app.extensions["icon_library"]["identity_status"]`，供首个列表页请求即时展示（无需二次扫描）。

### 6.2 `unavailable`（发布恢复失败）拦截生效（决策点 4）

现状 `recover_pending_jobs` 已返回 `{library_id: 摘要}` 并写 `core_error` 通知，但未拦截读取。本批落实 PRD 8.5.3"停止该 Library 的管理与外链读取"：

- 外链：`/l/<library_id>/...` 直接 503 `no-store`；`/I_<icon_id>` 若图标属不可用 Library → 503 `no-store`（Upload 不可能受影响）。
- 管理 API：`GET /api/libraries/<id>`、同步/取消/删除动作 → 503 `core_unavailable`；`GET /api/libraries` 列表不隐藏，条目附加 `unavailable_summary`（可见但管理读取停止）；`GET /api/icons?library_id=<不可用库>` → 503 `core_unavailable`（不设该筛选时正常返回其它 Library）。
- 全局入口（pending、notifications、settings、icons 全量列表）不受影响；DB 整体不可用仍由批次 10 守卫 503 处理。
- 拦截实现：`assets.py` / 相关 API 查询前查 `app.extensions["icon_library"]["unavailable"]`（进程内只读字典）。

## 7. 页面与 UI 联调

- **待处理页**（`pending.html` + 新 `pending.js`）：`GET /api/pending` 加载，按 Library + 类型分组折叠；每项展示名称/来源路径/时间；动作按钮（保留/删除；忽略新版本/接受新版本；身份异常「修复」）；resolve 成功后移除该项（整组为空时折叠消失）；`accept` 后显示"已触发同步"提示、身份修复后显示"身份文件已重建"。
- **通知页**（`notifications.html` + 新 `notifications.js`）：`GET /api/notifications` 加载倒序；未读高亮；标记已读后折叠/淡出但保留在列表底部（可回看）；提供"全部标记已读"；按 kind 分组展示图标与颜色（sync_failed/sync_conflict/identity_file_error/core_error）。
- **Libraries 列表**（`libraries.js` 扩展）：卡片展示 identity 异常徽标（缺失/损坏/不匹配/重复/目录丢失）；点击"修复"打开 modal——只读展示目标路径 + 权威值 + 差异对比（mismatch）+ 确认重建按钮；`duplicate`/`dir_missing` 不显示重建按钮，仅展示提示文案。
- 样式复用 `app.css` 既有 modal/toast/徽标体系，少量增补。

## 8. 验证

- 后端 pytest（新增 `tests/test_pending.py`、`tests/test_notifications.py`、`tests/test_identity.py`，沿用引擎级夹具）：
  - pending：远端先删推导（含已保留/已删除排除）、冲突推导、resolve 四动作全路径、`id` 解码错误（404）、动作非法（400）、accept 触发同步（monkeypatch `sync_now` 断言调用）；
  - notifications：倒序列表、标记已读幂等、不存在 404、全部已读、identity 通知去重（同状态不重写、状态变化重写）；
  - identity：五状态判定、目录改名识别（唯一匹配自动更新 `directory_name`、多匹配 duplicate、零匹配 dir_missing）、重建成功/目录不存在 409/重复 409；可重建不写通知、不可重建写通知及去重；
  - pending：新增身份异常推导（仅可重建）与 `action=repair` 重建路径；
  - 启动检查：`recover_pending_jobs` 失败后外链 503、`GET /api/libraries/<id>` 503、列表条目标记 `unavailable_summary`。
- Playwright：待处理页操作流程、通知已读/全部已读、identity 修复面板（构建缺失→徽标→修复→重建成功）；四套件全量 + 认证套件回归。
- 全量 `pytest tests/ -q`、Playwright 各套件、`git diff --check`。

## 9. 文档同步

- 任务清单批次 11 复选框实现确认后勾选；
- PRD 6.8/7.6/7.7/8.8 的「可重建身份异常」归属按 2026-08-11 用户拍板回写（可重建 → 待处理带修复按钮；不可重建 → 通知）；其余细节调整（如通知 API 端点形状）回写 PRD 13 章对应句；
- 当日收尾统一回写前情提要。

## 10. 决策点确认（2026-08-10 用户拍板，全部按建议值）

1. **通知"全部已读"**：提供 `POST /api/notifications/read-all`。
2. **identity 异常通知去重**：最新一条同 `library_id`+`ref_id` 的 ref_id/summary 与当前扫描结果一致则不写；状态变化或首次必写。
3. **识别扫描触发**：启动检查一次 + `GET /api/libraries` 实时计算（状态实时反映、通知按 3.3 去重）。
4. **unavailable 拦截范围**：外链 503 no-store + 详情/同步/删除 503 + 列表标记可见。

## 11. 补充决策（2026-08-11 用户拍板）

1. **可重建身份异常归属待处理**：`missing` / `corrupt` / `mismatch` 不写 `identity_file_error` 通知，改由 `GET /api/pending` 实时推导并展示「修复」按钮（`action=repair`，包装 `rebuild_identity_file`）；修复成功后条目自动消失。
2. **不可重建身份异常留在通知**：`duplicate` / `dir_missing` 仍写 `identity_file_error` 通知（按 3.3 去重），通知中心不提供修复按钮，提示用户手动处理。
3. **存量清理**：实现时删除此前已写入的 `identity_file_error` 通知（可重建状态不应出现在通知历史）。
