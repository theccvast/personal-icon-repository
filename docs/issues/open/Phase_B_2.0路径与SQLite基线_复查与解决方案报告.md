# Phase B — 2.0 路径与 SQLite 基线 复查与解决方案报告

> 文档角色：复查报告 / 风险报告 / 后续设计方案（issues/open）
> 关联执行清单：`docs/tasks/active/Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md`（Phase B，B-001~B-010）
> 事实来源：PRD v0.5 正式实现基线 + 任务清单 v1.0 + 当前 `dev` 工作树代码
> 状态：已审阅；B-007 已按方案 A 实施；B-006 已补业务层组合校验；问题 3 已完成短期旧路由下线，旧代码删除仍待 Phase W

---

## 1. 结论

Phase B 十项任务的功能实现与验收测试均已就位，当前 2.0 基线全量 416 项测试通过，
没有像 A-005 那样“勾了盒子但目标未落地”的硬缺口。复查中检出一处 B-007 的**实现
偏差**（Search Dispatcher 绕过 SourceStore 自行 `json.loads` config），以及两处较轻的
设计 / 遗留问题（B-006 跨字段校验未落地、旧 `insert_notification` 写旧列）。本报告
重点给出确认要修的问题 1 的解决方案。经审阅确认：问题 1 已按方案 A 实施；问题 2（B-006）
已按业务层白名单补校验；问题 3 已完成短期旧路由下线，旧代码删除仍按 Phase W 推进。

## 2. 逐项完成度

| 任务 | 实现 | 测试 | 结论 |
|---|---|---|---|
| B-001 重构 AppPaths | `config.py` 六属性 + `ensure_dirs`，无旧目录 | `test_config.py` | 完成 |
| B-002 2.0 Fresh Schema | `schema.py` 全新 V1/V2，无 library 等旧表 | `test_schema.py` | 完成 |
| B-003 icon 七字段表 | 字段 / UNIQUE / CHECK 齐全 | `test_icon.py` 8 条 | 完成 |
| B-004 local_publish_journal | 字段 / operation / phase / 无强 FK | `test_local_publish_journal.py` | 完成 |
| B-005 pending_issue | 字段 / UNIQUE(kind, issue_key) | `test_pending_issue.py` | 完成 |
| B-006 notification | 字段与约束正确，旧列未进新表 | `test_notification.py` / `test_notification_center.py` | 完成 |
| B-007 source 公共主体 | source 表 + SourceStore | `test_source.py` / `test_source_store.py` | **见问题 1** |
| B-008 Settings 清理 | 旧 sync 字段已移除、白名单校验 | `test_settings.py` | 完成 |
| B-009 Fresh Schema 启动策略 | 旧库明确失败 + 日志提示 | `test_schema.py` | 完成 |
| B-010 PRAGMA 回归 | FK / busy_timeout / WAL / 回滚 | `test_db.py` + `test_transactions.py` | 完成 |

## 3. 问题 1（核心）：B-007 config 访问绕过 SourceStore

### 3.1 现象

[dispatcher.py](app/icon_library/dispatcher.py) 的 `_enabled_sources()` 直接
`SELECT * FROM source WHERE enabled = 1`，随后自行
`item["config"] = json.loads(item["config"] or "{}")`。而 [source.py](app/icon_library/source.py)
作为 SourceStore 已提供 `list_sources()` / `get_source()`，并在 `_row_to_dict()` /
`_parse_config()` 中统一解析 config。

### 3.2 影响

- 不造成当前数据错误：provider 仍能拿到 dict，自行解析 Git / API 私有字段。
- 违反任务 B-007 的强约束：“必须通过单独的 SourceStore / ProviderConfig 访问”，以及
  “Search Core 不得 `json.loads(source['config'])`”。
- 产生 config 解析逻辑的重复实现（dispatcher 与 source.py 各一份）。
- 未来若将 config 改为 `config_ref` / 独立表，Search 层需同步改动，正是 B-007 刻意要
  避免的耦合。

### 3.3 约束

- 不改变 `Provider` 接口与 `validate_config`。
- 不在 SourceStore 之外新增第二处 config 解析。
- 保持 `enabled = 1` 过滤语义与诊断（unknown_provider / timeout / error）不变。

### 3.4 可选方案

| 方案 | 说明 | 评价 |
|---|---|---|
| A（推荐） | 在 `source.py` 新增 `list_enabled_sources()`，复用 `_parse_config` / `_row_to_dict`，只返回 `enabled = 1`；`dispatcher` 改为调用它 | 消除重复、解耦 Search 与存储格式、改动最小 |
| B | `dispatcher` 改调 `list_sources()` 再按 `enabled` 过滤 | 少一个函数，但过滤逻辑仍留在 Search 层，且每次都全量读表，不如 A 干净 |
| C | 保留现状，仅在注释说明 config 由 provider 解析 | 不满足 B-007 强约束，不推荐 |

建议：**采用方案 A**。

### 3.5 改动范围与验收

- `app/icon_library/source.py`：新增 `list_enabled_sources(paths)`。
- `app/icon_library/dispatcher.py`：`_enabled_sources()` 改走 SourceStore，删除直接
  `json.loads`。
- 测试：补充断言 `list_enabled_sources` 只返回 enabled 来源且 config 为 dict；确认
  `test_source_store.py` 中 dispatcher 并行 / 超时用例仍通过。
- 验收：全量 pytest 通过；`rg "json.loads" app/icon_library` 中不再有 Search 层对
  config 的解析（仅 `source.py` 保留）。

### 3.6 实施结果（已完成）

- `app/icon_library/source.py`：新增 `list_enabled_sources()`，复用 `_row_to_dict` / `_parse_config`。
- `app/icon_library/dispatcher.py`：`_enabled_sources()` 改走 `list_enabled_sources()`，
  移除直接 `json.loads` 及随之不再使用的 `db`、`json` 导入。
- `app/tests/test_source_store.py`：新增 `list_enabled_sources` 过滤/解析断言，以及
  “dispatcher 经 SourceStore 传给 provider 的 config 是 dict” 的回归测试。
- 验证：相关 source/dispatcher/search 测试 64 项通过；全量基线 409 项通过。

## 4. 问题 2（已处理）：B-006 跨字段组合校验未落地

- 现象：`notification` 表结构正确，但 `NotificationEvent` / `enqueue`
  （[notifications.py](app/icon_library/notifications.py)）未对 category / event_type /
  result_code 做业务层组合校验，注释却声称“跨字段合法组合由业务层维护”。
- 影响：严格按 B-006 字面要求尚未落地；非法组合仍可进入 Writer。
- 处理：在 `NotificationEvent` 集中维护 `ALLOWED_NOTIFICATION_EVENTS`，由
  `__post_init__` 校验；`enqueue` 捕获异常后只记 Application Log、不阻塞业务。
- 实施结果（已完成）：
  - `notifications.py`：新增白名单及 `__post_init__` 校验。
  - `test_notification_center.py`：机制测试改用合法组合，并新增非法组合被忽略的回归测试。
  - 验证：相关通知 / 完整性 / 缩略图 / 发布测试通过。

## 5. 问题 3（部分处理，仍开放）：旧 `insert_notification` 写旧列

- 现象：`notifications.py` 保留了 `insert_notification` / `_trim`，写的是
  `kind / library_id / library_name / ref_id / summary / detail`，但新 `notification`
  表已无这些列；仍被 `libraries/identity.py`、`sync/*` 调用。
- 影响：这些属于 Phase W 待删的旧 Sync / Library 主链代码。2.0 `create_app()` 既未注入
  旧 `manager`，新 schema 也没有旧 `library` / `sync` 表，旧接口若可达会在进入
  `insert_notification` 前先失败。
- 短期处理（已完成）：`api/__init__.py` 已不再注册 `/api/libraries`、`/api/sync/*`、
  `/api/checks`、`/api/duplicate-ignore`；`api/checks.py` 仅保留新 `/api/scans`。
- 长期处理（待 Phase W）：删除旧 `sync/`、`libraries/` 主链后，再移除
  `insert_notification` / `_trim` 及对应 legacy 测试。

## 6. 待确认事项

- [x] 问题 1 方案 A（B-007 dispatcher 改走 SourceStore）——已实施并通过全量测试。
- [x] B-006 跨字段组合校验——已通过 `NotificationEvent` 白名单落地。
- [ ] 问题 3（旧 `insert_notification` 写旧列）——短期已下线旧路由；待 Phase W
  删除旧 Sync / Library 主链后再移除旧通知函数。

> 问题 3 补充：旧路由已在短期处理中下线，不再通过 HTTP 层暴露；旧
> `insert_notification` / `_trim` 保留到 Phase W 删除旧 Sync / Library 主链时一并移除。
