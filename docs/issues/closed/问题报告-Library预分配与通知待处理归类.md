# 问题报告：Library 预分配与通知/待处理归类补齐

> 状态：方案已确认（2026-08-12），决策记录见 `docs/issues/closed/决策记录-Library预分配与通知待处理归类.md`；PRD 相关章节已同步修订；实现未开始，待用户明确指令。
> 关联：PRD 8.1.1、8.1.5、8.8.2、13.2/13.3/13.4；Schema v8；`docs/issues/closed/决策记录-预配置HD-Icons占位条目.md`。
> 原则：本文仅记录分析与决策；实现（Schema、接口、持久化格式、同步状态、前端）未开始。

## 1. 背景与问题

当前「添加仓库 → 首次同步」流程存在两个系统性缺口，用户已确认修改方向：

1. **无占位、无工作流程可见**：`POST /api/libraries` 只在进程内创建同步任务，首次同步成功前不创建 Library 行（PRD 8.1.1）。卡片页看不到该仓库，用户无法确认「正在添加 / 进行到哪个阶段」；失败后任务状态仅存内存 60 秒即消失。
2. **错误出口不统一**：首次同步失败既不写 `sync_record`，也不写通知；失败原因只进容器日志。通知/待处理的归类边界此前未完整执行。

用户确认的归类原则：**通知 = 无力改变的已发生事实；待处理 = 已发生但可改变**。满足条件的都应进入对应入口。

## 2. 决定草案 A：Library 预分配

### 2.1 目标行为

- 用户在目录选择弹窗确认后，`POST /api/libraries` **立即创建 Library 行（预分配）**，其余添加/同步/索引/外链流程不变。
- 预分配行在卡片页立即可见：显示仓库名、来源 URL、同步目录、阶段徽章（未同步 / 队列中 / 解析远端 / 克隆仓库 / 下载图标 / 发布中 / 同步失败）。
- 首次同步失败：**行保留**，写 `failed` 的 `sync_record`（行存在后外键可写）与 `sync_failed` 通知（detail 含堆栈），详情页同步历史与通知中心均可查看原因。
- 失败行可直接「立即同步」重试；也可删除该行（预分配行无图标、无目录，清理轻量）。
- 首次同步成功后的落库逻辑（identity file、directory_name、图标、首个 success `sync_record`）与现状一致。

### 2.2 数据模型草案（需冻结）

- `library` 表新增状态表示。候选：
  - A1：新增列 `sync_status TEXT`（`pending` / `syncing` / `ok` / `failed`），语义最直白；
  - A2：不加列，用 `last_successful_sync_at IS NULL` + 任务状态 + failed `sync_record` 推断，避免 Schema 加列但推断复杂。
- **现有 V1 CHECK 必须放松**（schema.py:33-48）：git 行目前要求 `directory_name / tracked_branch / last_remote_revision / last_sync_attempt_at / last_successful_sync_at` 全部非空，预分配行无法满足，需 v9 迁移调整。
- `directory_name` 分配时机：预分配时立即按现有唯一化规则分配（DB 先占名，成功时建目录）；或维持成功时分配（预分配行该列为空）。需决策。
- `tracked_branch` / `last_remote_revision`：预分配时可为空，首次同步解析后写入（现状行为）。
- 唯一性：`UNIQUE(source_url)` 在添加时即生效（重复添加 409，符合现状）；`UNIQUE(directory_name)` 对空值不冲突。
- 同步任务 key 由 `initial:{source_url}` 改为预分配行的 `library_id`，`status_map` 按行 ID 直接匹配，`preset_status` 特殊透传逻辑可简化。

### 2.3 生命周期与失败边界

| 阶段 | 行状态 | 落库/记录 |
| --- | --- | --- |
| 添加（选目录后） | pending | 建行：library_id、名称、source_url、sync_dirs、auto_sync_enabled |
| 任务启动 | syncing | `last_sync_attempt_at` 更新（现有 `_touch_sync_attempt` 已按行生效） |
| 成功 | ok | directory_name、tracked_branch、revision、identity file、图标、success `sync_record`（现状） |
| 失败 | failed | 行保留 + failed `sync_record` + `sync_failed` 通知 |
| 取消 | 待定 | cancelled `sync_record`；行回到 pending 或保持待定状态（需决策） |
| 重试 | syncing | 复用「立即同步」（`sync_now`），失败/取消终态任务可直接替换重启（现状） |
| 删除 | — | 复用 `delete_library`；预分配行无图标无目录，仅删行与关联从属 |

### 2.4 HD-Icons：系统自动预分配（与手动添加同一生命周期）

- 预分配是统一机制：普通库由「用户手动添加」触发预分配；HD-Icons 由「系统」触发预分配，且**用户删除后系统自动再次预分配**，还原「未下载」占位——两者唯一区别在触发方，其余（卡片、同步、重试、删除、通知）完全一致。
- 现状改为：删除 `list_libraries` 的合成占位逻辑（registry.py:134-157），HD-Icons 在启动（bootstrap）时预分配真实行（`L_xxx`，`sync_dirs=[]`、`auto_sync_enabled=0`）；删除该行后由系统立即自动重建预分配行。
- 行为变化：预分配行存在后，`UNIQUE(source_url)` 使「手动添加 HD-Icons」返回 409（该来源已由系统预分配），用户操作对象始终是系统预分配的那张卡。
- 预分配行 `sync_dirs` 为空：点「立即同步」仍需先选目录（复用目录选择弹窗），提交时写入 `sync_dirs` 并触发同步；手动添加的预分配行 `sync_dirs` 已存在，直接同步。

### 2.5 前端影响

- 卡片页：`GET /api/libraries` 返回预分配行后，阶段/失败徽章按现有 `statusBadge`/`presetStatusBadge` 渲染（需确认 `statusBadge` 的 failed 分支完整）。
- 添加弹窗提交后 `load()` 立即可见占位卡，toast 可保留。
- 详情页：预分配行可进入（同步目录、自动同步开关、同步历史、删除）。

## 3. 决定草案 B：通知/待处理归类补齐

### 3.1 现状盘点

| 事件 | 现状 | 应属 | 缺口 |
| --- | --- | --- | --- |
| 增量同步失败 | `sync_failed` 通知 + failed `sync_record`（engine.py:522-527） | 通知 | 无 |
| 首次同步失败 | 无通知、无记录，仅容器日志（engine.py:255-264） | 通知 | **有，随预分配补齐** |
| 同步冲突 | `sync_conflict` 通知 + 待处理 conflict 项（双轨） | 通知（终态事实）+ 待处理（可 resolve） | 需决策是否保留双轨 |
| 身份文件可重建（missing/corrupt/mismatch） | 待处理 identity 项（批次 11） | 待处理 | 无 |
| 身份文件不可重建（duplicate/dir_missing） | `identity_file_error` 通知（去重） | 通知 | 无 |
| 发布恢复失败（启动扫描/运行时 abort） | `core_error` 通知 | 通知 | 无 |
| 调度循环异常（_scheduler_loop） | 仅 `logger.exception` | 进程级问题，建议容器日志 | 需决策（建议不通知） |
| 上传失败 / API 校验错误 | 前端即时错误提示 | 用户可改变（重试/改输入），不进通知 | 无 |

### 3.2 本次补齐项

1. **首次同步失败通知**：预分配后行存在，engine 首次失败路径补写 `failed` `sync_record`（`write_terminal_record`）与 `sync_failed` 通知（`insert_notification`，detail 含堆栈）。通知中心现有「日志」弹窗直接可用。
2. 失败后卡片/详情页的错误摘要展示：`sync_error` 来自任务状态（60 秒保留期），长期依据为 failed `sync_record.error_summary` 与通知；需明确卡片失败徽章在任务被清理后的数据来源。
3. **通知保留上限**：现状通知表无任何裁剪逻辑（只有 `sync_record` 有 `sync_record_retention_limit`）。按用户确认，通知达到上限后删除最早的通知，不永久累积；上限值可固定或进 settings（复用 retention 配置模式），需冻结。
4. **通知显示原始名称**：通知落库时保存名称快照（`library_name` / `source_url`，可用现有 `ref_id` 列承载或新增列），API 直接返回名称文本给前端显示（如「HD-Icons 仓库（已删除）」），前端不自行关联查找；Library 删除后通知仍可显示原始名称。

## 4. 影响面

- 后端：`schema.py`（v9 迁移与 CHECK 调整）、`api/libraries.py`（添加即建行）、`sync/manager.py`（任务 key 与预分配行绑定）、`sync/engine.py`（首次失败写记录与通知）、`libraries/registry.py`（列表/详情对预分配行的渲染）。
- 前端：`static/js/settings.js`（卡片/详情对预分配行的阶段与失败展示）、`static/js/app.js`（如需消费 SSE error）。
- 测试：引擎首次失败落库用例、API 预分配/重试/删除用例、通知覆盖用例、Playwright 交互用例。
- 文档：PRD 8.1.1（改为「添加时预分配 Library 记录」）、8.1.5、8.8.2/13.3（通知/待处理边界说明）、决策记录、前情提要。

## 5. 已确认与待冻结的决策点

已确认（2026-08-12 用户拍板）：
1. 首次同步失败落库：补写 failed `sync_record` + `sync_failed` 通知（含堆栈 detail）。
2. 同步任务 key 绑定预分配行 `library_id`，删除 `preset_status` 特殊透传逻辑。
3. HD-Icons 为系统自动预分配条目：统一预分配生命周期，删除后系统自动重建；非「合成占位让位」。
4. 通知保留但不永久累积：达到保留上限后删除最早的通知。
5. 通知显示原始名称快照：后端落库名称、直接返回前端，不做前端关联查找。

待冻结：
1. 预分配行状态表示：`pending/ready` 用 `last_successful_sync_at` 推导（不加列），还是显式加 `sync_status` 列？
2. `directory_name` 分配时机：预分配时立即分配，还是发布时分配？（倾向发布时，与现状一致）
3. 删除确认文案：按「从未初始化成功 / 正常库」差异化提示，操作统一为「删除 Library」。
4. 通知保留上限取值：固定值还是进 settings 可配置？（`sync_record_retention_limit` 为可配置先例，默认 100）
5. 名称快照承载：现有 `ref_id` 列存 `source_url`（最小改动），还是新增 `library_name` 列？
6. 同步冲突「通知 + 待处理」双轨：保留（通知=冲突已发生的事实，待处理=可 resolve 项）。
7. 调度循环异常：不进通知，容器日志足够。
8. 同步取消时预分配行状态：保持 pending（+ cancelled `sync_record`）。
