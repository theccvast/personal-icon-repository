# 批次 6：状态、Ignore 与路径复用冲突 — 分析方案

> 定位：批次 6 实施前分析方案，供用户评审；确认后据此实现并勾选任务清单复选框。
> 对应 PRD：6.6（Ignore）、8.6（状态与删除冲突）、11.3（icon）、11.4（icon_location）、11.5（icon_ignore）、11.6（icon_sync_conflict）。
> 对应任务清单：`docs/tasks/active/Icon_Repository_实施任务清单_v1.0.md` 批次 6。
> 对应验收标准：`docs/PRD/Icon_Repository_MVP验收标准_v2.0.md` 第 8 章。
> 前提（已决策，详见决策记录《全局单 Location》）：一个 Icon Object 全局只有一条 Location；本批不实现、不依赖任何多 Location 语义。

## 1. 现状核对

- Schema（批次 2 已冻结）：`icon` 的 `source_status`/`user_status`、`icon_ignore`（唯一键 `(library_id, source_path)` + Blob 匹配）、`icon_sync_conflict`（唯一键 `(library_id, source_path)`、CHECK 远端 Blob ≠ 既有 Blob）与 PRD 11.3/11.5/11.6 一致。**本批无 DDL / Schema 迁移变更。**
- 批次 5 已实现（`sync/plan.py`）：Ignore 匹配读边界——带 Ignore 或非双 `alive` 的路径一律跳过；`remote_deleted` 仅置 `source_status='deleted'`。
- 批次 5 已实现（`sync/engine.py`）：`create`/`replace`/`remote_deleted` 的发布与单事务提交；`_write_terminal_record` 具备写 `conflict` 终态能力但尚未用于冲突；`sync_failed` 通知写入已有。
- 缺口：
  - 无 Git 图标删除业务层（`delete_upload_icon` 仅支持 Upload）；
  - 无 Ignore 写入 / 更新 / 删除逻辑；
  - 无冲突检测、写入、更新与清理；
  - 无 `preserve_source_deleted` 恢复（远端同路径同 Blob 重新出现）；
  - 用户操作与同步无串行约束（`library_lock` 目前仅发布使用）；
  - `plan_has_changes` 未覆盖新增变更类型。

## 2. 四态流转矩阵与用户决定

| source_status | user_status | 含义 | 处理 |
|---|---|---|---|
| alive | alive | 正常存在 | 常规同步更新（同路径新 Blob 保留 Icon ID） |
| deleted | alive | 远端先删，未决定 | 进待处理入口（保留 / 删除） |
| alive | deleted | 用户先删 | 同步不得自动恢复（`user_deleted` Ignore） |
| deleted | deleted | 双方均删除 | 可以彻底清理对象 |

流转路径（均不保存“谁先删除”字段）：

- **用户先删**（双 alive → `alive/deleted`）：物理清空该 Icon 的本地文件与缩略图，保留 `icon` 与 `icon_location`，为该 Icon 当前每个 Location 写一条 `user_deleted` Ignore（Blob = 该 Location 的 `source_blob_id`）。后续同步同路径同 Blob 跳过、不同 Blob 构成冲突，不自动恢复。
- **远端先删**（双 alive → `deleted/alive`）：保留本地文件与全部数据库记录，进入待处理入口。
  - 用户选择保留：写 `preserve_source_deleted` Ignore（Blob = Location 的 `source_blob_id`），后续同步不因远端缺失删除；
  - 用户选择删除：物理删除本地文件、缩略图及全部相关数据库记录（`DELETE icon` 级联 Location/Ignore/冲突）。
- **双方删除**（`deleted/deleted`）：可彻底清理；该状态由“用户删除”路径触达，同步不再改写。本批不自动清理该状态残留（被 Ignore 排除、无副作用）；“可以彻底清理”由 `DELETE icon` 级联能力满足，不引入自动清理任务。
- **先后顺序**：对象初始双 `alive`，基于最先发生的 `alive → deleted` 转换处理；同步进行中用户操作导致的状态变化，通过“发布时计划校验”（第 6 节）消解，不额外保存顺序字段。

## 3. Ignore 匹配规则在计划层的落实

PRD 8.6 规则 1–6 到 `build_plan` 输出的映射：

| 场景 | 计划层行为 | 现有/新增 |
|---|---|---|
| 双 alive、无 Ignore、同路径同 Blob | 跳过（不下载） | 现有 |
| 双 alive、无 Ignore、同路径新 Blob | `replace`（保留 Icon ID） | 现有 |
| 双 alive、无 Ignore、远端路径消失 | `remote_deleted`（置 `source_status='deleted'`） | 现有 |
| 用户对远端删除选择保留 / 用户删除 Git 图标 | 业务层写 Ignore（非同步） | 新增（第 5 节） |
| 已有 Ignore、同路径同 Blob、`preserve_source_deleted` | `ignore_restores`：恢复 `source_status='alive'` 并删除 Ignore | 新增 |
| 已有 Ignore、同路径同 Blob、`user_deleted` | 跳过（不自动恢复） | 现有 |
| 已有 Ignore、同路径不同 Blob | `conflicts`：本次同步停止 | 新增 |
| 已有 Ignore、远端路径消失 | 跳过（`remote_deleted` 排除带 Ignore 路径） | 现有 |
| 开放冲突路径仍在远端树中且仍为冲突状态 | `conflicts`：更新 `last_seen_at`（Blob 变化时更新 `remote_blob_id`/`remote_revision`，保留 `detected_at`） | 新增 |
| 开放冲突路径从远端消失 | `conflict_stale`：删除对应冲突记录 | 新增 |
| 开放冲突路径的远端 Blob 还原（与 Ignore 同 Blob） | 冲突已解除：删除冲突记录，按规则 5 处理（`preserve` 恢复 / `user_deleted` 跳过） | 新增 |
| `deleted/alive`、无 Ignore、远端同路径同 Blob 重新出现 | 跳过（保持待处理，等用户决定，不自动恢复） | 现有 |

`build_plan` 返回结构扩展为：

```text
{
  "create": [...], "replace": [...], "remote_deleted": [...],
  "conflicts": [...],        # [{source_path, existing_icon_id, existing_source_blob_id, remote_blob_id, kind, remote_revision}]
  "conflict_stale": [...],   # [source_path]
  "ignore_restores": [...],  # [source_path]
}
```

`plan_has_changes` 同步覆盖 `conflicts` / `conflict_stale` / `ignore_restores`。

## 4. 冲突检测、写入、更新与清理

- **检测时机**：计划生成阶段（下载 Blob 之前），满足“在下载 Blob 和发布任何资源前停止”（PRD 8.6）。
- **实时判定**：冲突状态以“当前 Ignore + 当前远端 Blob”实时判定，`icon_sync_conflict` 仅持久化开放冲突。带 Ignore 的路径：
  - 远端同 Blob → 非冲突（`preserve` 恢复 / `user_deleted` 跳过）；
  - 远端不同 Blob → 冲突；
  - 远端路径消失 → 非冲突。
  开放冲突记录相应维护：仍为冲突 → `UPDATE`（Blob 变化时更新 `remote_blob_id`/`remote_revision`，同 Blob 仅更新 `last_seen_at`，保留 `detected_at`）；已非冲突（含 Blob 还原）→ 删除记录并按对应规则处理；路径消失 → `conflict_stale` 删除。
- **停止语义**：只要存在任一 `conflicts`，本次同步整体停止——不下载、不发布、不执行其他计划项（含 `ignore_restores`），在写锁内完成：
  1. 新冲突 `INSERT`；既有冲突按 `(library_id, source_path)` 唯一键 `UPDATE`（`remote_blob_id`、`remote_revision`、`last_seen_at`，保留 `detected_at`）；`conflict_stale` 对应记录 `DELETE`；
  2. 写 `conflict` 终态 `sync_record`（`observed_remote_revision` 非空、三个计数全 0）；
  3. 写 `notification`（`kind='sync_conflict'`，关联 `library_id`）。
  - 不更新 `last_remote_revision` / `last_successful_sync_at`；下次同步继续检测并新增终态记录（PRD 6.7“再次冲突均新增记录”）。
- **冲突记录 CHECK**（`remote_blob_id != existing_source_blob_id`）由“不同 Blob 才构成冲突”天然满足。
- **仅 stale**（远端文件消失，无其他冲突）：删除开放冲突记录，写 `success` 记录（零计数）并推进 `last_remote_revision`。
- **仅恢复**（`ignore_restores`，无冲突）：恢复 `source_status='alive'`、删除 Ignore，写 `success` 记录（零计数）并推进 `last_remote_revision`。
- 冲突终态写入 `notification` 属于 PRD 8.8.2“同步失败/冲突终态”，与批次 5 已勾选的“终态通知写入”同语义，本批补齐冲突分支。

## 5. 两类用户决定（业务层函数）

新模块 `icon_library/libraries/icons.py`，统一经 `transactions.transaction` 与 `library_lock(library_id).write()`：

- `delete_git_icon(paths, library_id, icon_id)`（用户先删）：
  - 前提：Icon 存在（404 `icon_not_found`）；来源为 Git（400 `unsupported_icon_source`）；
  - 拦截：该 Icon 存在开放冲突（`icon_sync_conflict.existing_icon_id`）→ 409（冲突未解决禁止绕过删除，见第 7 节）；
  - 双 `alive`：物理删除本地文件（`libraries/{directory_name}/{local_path}`）与缩略图；DB：`user_status='deleted'`，为该 Icon 的 Location 写一条 `user_deleted` Ignore（Blob = `source_blob_id`）；保留 `icon` 与 `icon_location`；
  - `source_status='deleted'`（远端先删未决定）或已带 `preserve_source_deleted` Ignore（用户反悔保留）：彻底删除——物理删除文件/缩略图 + `DELETE icon`（级联清理 Location/Ignore/冲突）；
  - 已带 `user_deleted` Ignore：幂等成功（204），不重复处理。
- `resolve_remote_deleted(paths, library_id, icon_id, action)`：
  - 前提：`source_status='deleted' AND user_status='alive'`，否则 409；
  - `keep`：写 `preserve_source_deleted` Ignore（每个 Location 一条）；`delete`：物理删除文件/缩略图 + `DELETE icon`（级联清理）。
- `resolve_conflict(paths, conflict_id, action)`：
  - `ignore_new`（忽略新版本）：将该路径 Ignore 的 `source_blob_id` 更新为当前 `remote_blob_id`（reason 保持原值），删除冲突记录；后续同步同 Blob 跳过；
  - `accept`（接受新版本）：物理删除既有 Icon 的文件与缩略图，`DELETE icon`（级联 Location/Ignore/冲突），释放路径，随后立即排队触发一次该 Library 的增量同步（复用 `sync_now`）；该次同步将该路径作为新 Icon Object `create`（下载、校验、生成缩略图、分配新 Icon ID）。
  - `accept` 不直接在 resolve 内拉取远端 Blob：resolve 上下文没有临时仓库，立即拉取会重复实现同步机制；释放路径后由立即触发的同步任务完成下载（用户感知为“接受后很快出现新图标”），满足“不同内容 Hash 不得复用既有 Icon ID、不合并内容不同的对象”。
  - `accept` 触发同步的 409 处理：`SyncManager.sync_now` 对终态任务（done/failed/cancelled 且仍在任务表保留期）会抛 `sync_already_running`；本批让 `sync_now` 支持“终态任务直接替换”，resolve 内直接调用即可，无需预检。

说明：本批只实现业务函数与单测；待处理入口 API（`GET /api/pending`、`POST /api/pending/{id}/resolve`）属批次 11，届时直接调用上述函数。

## 6. 同一 Library 内同步与用户操作串行

复用进程内 `library_lock(library_id)`（写优先）：

- **同步任务**：计划生成持 `read` 锁（保证计划与开放冲突/状态读取一致性）→ 下载/校验无锁（纯临时目录，正式资源与外链读取不受影响）→ 发布与 DB 提交持 `write` 锁（现状）。
- **用户操作**（删除、两类决定）：持 `write` 锁全程。
- **竞态窗口**：计划生成（read）与发布（write）之间，用户操作（write）可能插入，导致计划过期。消解方式——**发布时计划校验**：在 `write` 锁内、事务提交前逐项复核计划前提：
  - `create`：该 `source_path` 仍无 Location；
  - `replace`：仍双 `alive` 且无 Ignore；
  - `remote_deleted`：仍双 `alive` 且无 Ignore；
  - `ignore_restores`：仍存在对应 `preserve_source_deleted` Ignore。
  - 过期项跳过（不发布文件、不更新 DB、不计数），其语义自然落入下次同步的 Ignore / 冲突路径，无需额外状态。
  - **实现方式**：校验后过滤出有效项；文件发布只执行有效项对应的 ops（manifest 保持原样），DB 事务与计数仅处理有效项。恢复安全性已验证：`create` 项未发布时 live 不存在、`recover_manifest` 以 `unlink(missing_ok=True)` 处理；`replace` 项未执行时 backup 缺失且 staged 仍在，恢复时“保留现状”。
- 效果：任意时刻同一 Library 只有一个写者（发布或用户操作）；同步与用户操作串行；下载阶段不阻塞外链/管理读取，符合 PRD 8.5.3“发布期间独占锁”的语义。

## 7. 冲突未解决前禁止绕过删除

- DDL 层面：`icon_sync_conflict` 外键指向 `icon_location` 且 `ON DELETE CASCADE`，直接删除 Location/Icon 会**静默级联删除冲突记录**——不能依赖 DDL 兜底。
- 业务层拦截：`delete_git_icon` 入口检查该 Icon 是否带有开放冲突，有则 409 `conflict_pending`。
- 删除整个 Library（PRD 8.1.4）不受此限：整库删除级联清理包含冲突，属既有语义。

## 8. 代码接入点与模块划分

- `sync/plan.py`：`build_plan` 扩展 `conflicts` / `conflict_stale` / `ignore_restores`；`plan_has_changes` 覆盖新类型。
- `sync/engine.py`：`run_incremental_sync` 集成冲突分支（停止 + 写入 + 终态 + 通知）、恢复分支（`ignore_restores`）、stale 清理分支、发布事务内计划过期校验。
- `sync/manager.py`：`sync_now` 支持终态任务直接替换（供 `accept` 触发同步）。
- 新增 `libraries/icons.py`：`delete_git_icon`、`resolve_remote_deleted`、`resolve_conflict`。
- `api/icons.py`：`DELETE /api/icons/{id}` 扩展支持 Git 图标（调用 `delete_git_icon`）。
- 错误码建议（实现时定名）：`conflict_pending`(409)、`icon_state_conflict`(409)、`conflict_not_found`(404)。
- 本批不新增 Schema、不新增持久化表、不引入待处理 API。

## 9. 与后续批次边界

- 批次 7：重复候选已调整为“用户主动触发的手动检查”（不自动推导、不做合并，详见决策记录《全局单 Location》）；其“删除一个”仍复用 `delete_git_icon` 语义（按 8.6 逻辑删除并写 Ignore），具体设计批次 7 前另行确认。
- 批次 8：管理页 Git 图标删除走 `DELETE /api/icons/{id}`（本批扩展后可用）。
- 批次 11：待处理 API 消费 `resolve_remote_deleted` / `resolve_conflict`；通知 API 消费本批写入的 `sync_conflict` 通知。
- 本批不做：pending / notifications API、identity file 修复、UI。

## 10. 验证方案

单测：

- 扩展 `tests/test_sync_plan.py`：四态组合的计划输出、Ignore 规则 1–6、冲突检测（kind 判定、既有冲突更新、stale）、恢复检测。
- 新增 `tests/test_library_icons.py`：`delete_git_icon`（写 Ignore、清文件、冲突拦截、Upload 拒绝）、`resolve_remote_deleted`（keep/delete/前提校验）、`resolve_conflict`（ignore_new/accept）。

集成（扩展 `tests/test_sync_engine.py`，沿用本地 Git fixture）：

- 用户删除后远端同路径同 Blob → 跳过，不自动恢复；
- 用户删除后远端同路径不同 Blob → `conflict` 终态、不下载不发布、冲突记录写入、通知写入；
- preserve 恢复：远端先删 → 用户保留 → 远端同路径同 Blob 恢复 → 增量同步恢复 `alive` 并删除 Ignore；
- `resolve_conflict` 后行为：`ignore_new` 后同步跳过；`accept` 清理释放并触发一次该 Library 同步，该次同步按新 Icon ID 新建；
- 远端文件消失 → 开放冲突记录删除。

## 11. 已确认决策点（2026-08-10 用户拍板）

1. `DELETE /api/icons/{id}` 本批扩展 Git 图标支持：按来源分流（Upload → `delete_upload_icon`；Git → `delete_git_icon`），供批次 8 页面联调；
2. `accept` 语义：resolve 仅清理释放，随后立即排队触发一次该 Library 的增量同步（复用 `sync_now`），由该次同步将远端文件作为新 Icon Object 下载、校验、生成缩略图、分配新 Icon ID；resolve 本身不拉取远端 Blob；
3. 冲突通知 `kind` 命名 `sync_conflict`（与 `sync_failed` 平行）；
4. 串行方案：计划生成 read 锁 + 下载/校验无锁 + 发布 write 锁 + 发布时逐项计划校验（第 6 节）。
