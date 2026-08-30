# Phase R — Management UI 复查与补齐方案报告

> 文档角色：复查报告 / 风险报告 / 后续设计方案（issues/open）
> 关联执行清单：`docs/tasks/active/Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md`（Phase R，R-001~R-011）
> 事实来源：PRD v0.5 正式实现基线 + 任务清单 v1.0 + 当前 `dev` 工作树代码
> 状态：已复查；缺口已按本方案补齐并回填完成情况（2026-08-30）

---

## 1. 结论

Phase R 的后端支撑与大部分 UI 已实现，全量 pytest 489 项通过；但按任务清单 DoD 与各任务验收描述逐条对照，R-002 / R-005 / R-008 / R-009 / R-011 存在未满足的验收点，任务清单勾选超前于实际完成度。本报告登记缺口与最小实施方案。

## 2. 逐项完成度

| 任务 | 实现 | 测试 | 结论 |
|---|---|---|---|
| R-001 保留 Jinja + 原生 JS | 全部 Jinja 模板 + 原生 JS，无 SPA 框架 | — | 完成 |
| R-002 Local Icon Gallery | 缩略图 / filename / Icon ID / format / missing 徽标、改名 / 回收 / 恢复 / 永久删除 / 复制链接 | `test_icons_api` 等 | **缺 status 展示** |
| R-003 Simple Search UI | 统一走 `/api/search`，origin 徽标、不分 Local/Remote 分区 | `test_search_api` | 完成 |
| R-004 Advanced Search UI | name / domain / keywords / description 四字段 | `test_search_api` | 完成 |
| R-005 Candidate Lazy Loading | 后端 `/api/search/next` 完整；管理端无加载更多、total 用本批长度覆盖 | `test_search_api`（API 层） | **未完成** |
| R-006 Source Management | 展示 / 启停 / 删除 / 编辑 search_dirs；builtin 不显示删除 | `test_api_surface` / `test_source_store` | 完成 |
| R-007 Git Source Add Flow | URL → preflight 远端目录 → 勾选 → 确认创建 | `test_github_source` | 完成 |
| R-008 Source Browse | 后端按 `browse` 能力门控；前端对所有非 resolver 显示按钮 | `test_source_store`（API 层） | **未完成** |
| R-009 Trash UI | 回收站筛选 / 恢复 / 永久删除 / 清空 | `test_trash_lifecycle` | **缺 trashed_at 与文案** |
| R-010 Pending UI | 按 kind 动态动作 + 候选修复交互 | `test_pending_issue` / `test_repair` | 完成 |
| R-011 Notification UI | 已读 / 全部已读 / 只看未读；无分页控件 | `test_notification_center`（API 层） | **未完成** |

---

## 3. 问题 1（R-005）：管理端候选结果无“继续加载”，总数显示错误

### 3.1 现象

- `static/js/icons.js` 的 `runSearch()` 只渲染 `/api/search` 第一批（默认 10 条），随后禁用翻页，且用 `candidates.length` 覆盖后端 `data.total`；
- 后端 `/api/search`、`/api/search/next` 的分页 / 补位完整（`api/search.py`），管理端未接线。

### 3.2 方案

- `icons.js` 保存 group_id / position / total；新增“加载更多”按钮，调用 `/api/search/next`（请求体 `{group_id, position, target: 24}`）追加渲染；position >= total 时禁用；
- 候选组过期（404 `group_not_found`）提示“候选已过期，请重新搜索”；
- 候选计数文案使用后端 `data.total`。

### 3.3 验收

- 超过 10 个候选可分两批看完，总数正确；
- `test_search_api.py` 增加管理端 batch（target=24）用例。

---

## 4. 问题 2（R-008）：Browse 按钮未按 Provider 能力门控

### 4.1 现象

- 后端 `api/sources.py` 已按 `hasattr(provider, "browse")` 拒绝不可浏览 Provider；
- 前端 `sources.js` 仅排除 `url_icon_resolver`，Iconify / Grida / Open Icon 等 Query-only Source 也显示“浏览”按钮，点击必然 400。

### 4.2 方案

- `source.py::list_sources()` 为每个 Source 增加派生字段 `browsable`（复用 `get_provider` + `hasattr browse`）；
- `sources.js` 渲染条件改为 `s.browsable`。

### 4.3 验收

- github 源显示“浏览”，iconify / grida / open_icon / resolver 不显示；
- `test_source_store.py` 增加 browsable 断言。

---

## 5. 问题 3（R-009）：Trash UI 缺 trashed_at、status 与保留期文案

### 5.1 现象

- `/api/icons` 的 `_icon_item` 不返回 `trashed_at`；`test_api_surface.py` 将列表字段精确断言为不含该字段的 7 项；
- 卡片不显示 status 文本（R-002 缺口同源）；
- 无“保留期内 / 已超过保留期”与“物理删除已完成”的文案区分。

### 5.2 方案

- `trash.py` 抽出纯函数 `is_expired(trashed_at_ms, retention_days)`，TrashCleaner 与 UI 共用同一到期语义；
- `api/icons.py::_icon_item` 增加 `trashed_at` 与派生 `retention_expired`；
- `test_api_surface.py` 字段集合断言同步更新（7 → 9 字段，属于本任务验收的有意契约变更）；
- `icons.js` 卡片增加 status 徽标、trashed_at 时间与“保留期内 / 已超过保留期”文案；页面保留“清空回收站（物理删除不可恢复）”确认文案，与“已彻底删除”toast 区分。

### 5.3 验收

- 回收站视图显示时间与保留期 / 到期文案；status 徽标显示；到期判断与 TrashCleaner 一致（`test_trash_lifecycle.py` 增加断言）。

---

## 6. 问题 4（R-011）：通知历史分页只有后端、没有 UI

### 6.1 现象

- `/api/notifications` 支持 limit / offset（默认 50），`test_notification_center.py` 已覆盖 API 层；
- `notifications.html` 的 `#notification-pager` 为空 div，`notifications.js` 从不渲染分页。

### 6.2 方案

- `notifications.js` 维护 page / offset（page_size=50），在 `#notification-pager` 渲染上一页 / 下一页与“第 x 页 · 共 y 页”；
- “只看未读”模式同样分页；已读操作后刷新当前页，offset 超出新 total 时回退到最后一页。

### 6.3 验收

- 超过 50 条通知可分页浏览；API 层测试不变。

---

## 7. 附带问题 5：app.js 旧 API 残留（openDirPicker）

### 7.1 现象

- `static/js/app.js` 的 `openDirPicker` 调用已下线 `/api/libraries/remote-dirs`（404），且无任何当前页面引用；系 08-28 迁移时被误“恢复”；
- `openBubble` / `showContextMenu` 同无引用，但与旧 API 无直接冲突，本次只登记不删除。

### 7.2 方案

- 删除 `openDirPicker` 函数及其 `window.App` 导出；其余两项留待 Phase W 统一清理。

### 7.3 验收

- `rg openDirPicker app/` 无结果；页面加载不产生 `/api/libraries/*` 请求。

---

## 8. 附带问题 6：2.0 管理 UI 无自动化验收

### 8.1 现象

- `app/tests/web-legacy/` 已归档且针对旧 1.0 UI；2.0 新 UI 无 Playwright 测试。

### 8.2 方案

- 在本机 `~/.local/share/pire-dev/`（不进仓库、不提交）建立 2.0 UI 验收脚本，覆盖本报告第 3~7 节各验收点；CI 不变。

---

## 9. 实施顺序

1. 后端契约：`trash.py`（is_expired）、`api/icons.py`（trashed_at / retention_expired）、`source.py`（browsable）；
2. 测试更新与新增：`test_api_surface` / `test_trash_lifecycle` / `test_source_store` / `test_search_api`；
3. 前端：`icons.js`（加载更多 / status / trashed_at）、`sources.js`（门控）、`notifications.js`（分页）、`app.js`（删 openDirPicker）；
4. 全量 pytest；
5. 本地 Playwright / 人工验收；
6. 回填任务清单勾选与本报告完成情况。

---

## 10. 不做的事

- 不换技术栈，不重写页面结构；
- 不新增 Settings 项或 Schema 字段（新增字段均为派生展示字段，不落库）；
- 不执行 Phase W 旧代码删除，只清理直接相关的 openDirPicker；
- 不新增产品级决策。

---

## 11. 完成情况

已按本报告第 9 节实施并回填（2026-08-30）：

- 后端：`trash.py` 新增 `is_expired` 纯函数（TrashCleaner 与列表派生共用）；`/api/icons` 返回 `trashed_at` 与派生 `retention_expired`；`source.py::list_sources` 返回派生 `browsable`。
- 前端：`icons.js` 增加候选“加载更多”（`/api/search/next`，target=24）与总数修正、status 徽标、回收站时间/保留期文案；`icons.html` 增加按钮；`sources.js` 按 `browsable` 门控浏览按钮；`notifications.js` 实现分页；`app.js` 删除 `openDirPicker` 与随之无用的 `escapeHtml`。
- 测试：`test_api_surface` 字段断言更新（7→9）；新增 `test_trash_lifecycle` / `test_source_store` / `test_search_api` 用例；全量 pytest 493 项通过；JS `node --check` 全部通过；`rg` 确认前端无 `openDirPicker` / `/api/libraries` 引用。
- 遗留：2.0 管理 UI 的 Playwright 自动化验收脚本未建立（本机目录，不进仓库）；`openBubble` / `showContextMenu` 留待 Phase W 清理。
