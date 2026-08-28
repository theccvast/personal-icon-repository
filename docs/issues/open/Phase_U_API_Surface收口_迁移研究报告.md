# Phase U — API Surface 收口（前端迁移）研究报告

> 文档角色：后续设计方案 / 迁移记录（issues/open）
> 关联执行清单：`docs/tasks/active/Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md`（Phase U，U-001~U-005）
> 事实来源：以 PRD v0.5 正式实现基线 + 任务清单 v1.0 为主。

---

## 1. 研究结论：前端其实早已迁到新语义

当前活跃管理页只有 4 个（`/icons`、`/sources`、`/pending`、`/notifications`，加
`/login`），全部走 2.0 API：

| 页面 | 前端 | 调用 API | 语义 |
|---|---|---|---|
| `/icons` | icons.js | `/api/icons`、`/api/search`、`/api/upload` | Local Icon Object（新） |
| `/sources` | sources.js | `/api/sources`、`/api/sources/preflight` | Source / Provider（新） |
| `/pending` | pending.js | `/api/pending` | 2.0 |
| `/notifications` | notifications.js | `/api/notifications` | 2.0 |
| `/login` | login.js | `/api/auth/*`、`/api/settings/password` | 2.0 |

导航（`base.html`）只有：图标 / 来源 / 待处理 / 通知，无旧「设置 / Library /
重复检查」入口。

## 2. 遗留死代码（本次已清理）

前端存在两个无宿主、无引用的旧 1.0 UI 残骸：

- `static/js/settings.js`（845 行）：调 `/api/libraries`、`/api/sync`、`/api/settings`。
  旧「设置 + Library 同步管理」页孤立残骸。
- `static/js/checks.js`（312 行）：调 `/api/checks`、`/api/duplicate-ignore`、
  `/api/icons`、`/api/libraries`。旧「重复检查 / 保持独立」页孤立残骸。

`app.js` 内还有两处旧依赖：

- `openDirPicker`（调 `/api/libraries/remote-dirs`）：仅被死代码 `settings.js` 调用。
- `/api/sync/stream`（SSE 事件流）：因 `notifications-button` 在全部活跃页面不存在，
  条件恒假，实际从不建立。

## 3. 本次迁移动作（A、B 都做）

### A：清理前端死链

- 删除 `static/js/settings.js`、`static/js/checks.js`（无模板/路由/JS 引用）。
- 清理 `app.js`：
  - 删除 `openDirPicker` 函数（含 `/api/libraries/remote-dirs`）。
  - 删除 `/api/sync/stream` 的 EventSource 分支。
  - 删除随之孤立无引用的 `escapeHtml` 函数。
  - 从 `window.App` 导出中移除 `openDirPicker`。

移动后前端无任何旧 API 调用；模板 JS 引用完整；`node --check` 全通过。

### B：处理过时的 Playwright 测试

- 整批归档到 `app/tests/web-legacy/`：`test_admin.cjs`、`test_auth.cjs`、
  `test_e2e.cjs`、`test_interactions.cjs`、`test_layout.cjs`、`test_perf.cjs`、
  `test_settings.cjs`，以及辅助脚本 `seed_demo.py`、`backup_instance.py`、
  `restore_instance.py`。
- 这批测试针对 2.0 前端重构前的旧 1.0 UI：引用 `.sidebar`、`.nav-item`、
  `#settings-button`、`#pending-button`、`#notifications-button`、
  `.settings-entry[data-view="libraries"]` 等在新前端已不存在的元素，以及
  `/api/libraries`、`/api/checks`、`/api/duplicate-ignore` 等旧 API；当前无法运行。
- 归档而非删除（可逆、保留历史）；`web-legacy/README.md` 记录原因与状态。

## 4. U-001 / U-002 / U-005 确认

- U-001：`/api/icons` 列表已在 `_icon_item` 中为 Local Icon Object 语义；
  新增防回归测试断言不含 `library_id/source_status/user_status/source_path`。
- U-002：`/api/sources` 已完整（list/create/preflight/browse/patch/delete），
  使用 Source / Provider 语义；新增防回归测试断言不含旧 Library 字段。
- U-005：错误契约 `{error:{code,message,details}}` 已统一；新增防回归测试断言。

## 5. 暂缓（U-003 / U-004）

按用户指示「先迁移、暂缓删除」，U-003（删除 `/api/sync/*`）与 U-004（删除
duplicate_ignore API）本次**不删除后端 API**；仅前端已不再调用。二者保留未勾选，
待后续确认后再评估后端删除。

## 6. 完成情况

- 2.0 基线全量（排除 `app/tests/legacy/`）396 项全部通过。
- Phase U 防回归测试 `test_api_surface.py` 4 项通过。
- 前端 JS `node --check` 全部通过。
- 任务清单已勾选 U-001 / U-002 / U-005；U-003 / U-004 保留未勾选。
