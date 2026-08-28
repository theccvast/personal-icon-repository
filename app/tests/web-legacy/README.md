# web-legacy（已归档的 1.0 前端 Playwright 测试）

这批 Playwright 测试针对 **2.0 前端重构之前的旧 1.0 管理 UI**。随着前端迁移到
新的 Local Icon Object / Source 语义，旧页面骨架（侧边栏 `.sidebar`、`.nav-item`、
`#settings-button`、`#notifications-button`、`#pending-button`、`.settings-entry`
等）与旧 API（`/api/libraries`、`/api/checks`、`/api/duplicate-ignore`、
`/api/sync/*`）已不再存在或被替代，因此这些测试在当前代码库下**无法运行**，也不再
代表 2.0 前端行为。

## 归档原因

- 前端已收敛为 4 个页面：`/icons`、`/sources`、`/pending`、`/notifications`（加
  `/login`），无旧的「设置 / Library / Checks」入口。
- 死代码前端 `static/js/settings.js`、`static/js/checks.js` 已移除；`app.js` 中
  `openDirPicker`（`/api/libraries/remote-dirs`）与 `/api/sync/stream` 事件流分支
  已清理。
- 测试引用的大量选择器与端点在新前端中不存在，无法通过。

## 状态

- **不参与当前 2.0 前端基线**；也不影响 pytest 基线（`.cjs` 不被 pytest 收集）。
- 保留仅作历史证据。若后续要为 2.0 前端重建自动化，应新建针对
  `/icons`、`/sources`、`/pending`、`/notifications`、`/login` 的 Playwright 测试，
  而不是修复本目录旧测试去适配新页面。

## 运行方式（已失效，仅记录）

```
node app/tests/web-legacy/test_<name>.cjs
```
