# 决策记录：Library 显示名称修改（改名）

> 状态：已确认（2026-08-11 用户批注“我的改名操作在哪里？”提出）。
> 关联：PRD 7.4、8.1.3、8.3.3、13.2；`docs/issues/closed/决策记录-Library同步状态细化与自动同步开关.md`。

## 背景与理由

- Library 详情页展示“显示名称”但没有修改入口，整个应用也没有 Library 改名接口；图标已有改名（`PATCH /api/icons/{id}` 仅改 `display_name`，PRD 8.3.3），Library 层缺失对应能力。
- `display_name` 在库表中与 `original_name` 分离（Git 初始等于 `original_name`），仅作展示；identity file 只记录 `original_name` 与 `source_url`，改名不涉及身份。

## 决策内容

1. **改名入口**：Library 详情页“显示名称”行提供改名操作（按钮 + 弹窗输入，模式与图标改名一致）；Libraries 卡片页不改名（进入详情即可操作）。
2. **接口**：扩展 `PATCH /api/libraries/{id}` 支持 `display_name`（与 `auto_sync_enabled` 同端点，一次请求至少提供一个字段；未知字段 400；两者可同时提交）。
3. **校验与冲突**：`display_name` 非空、去首尾空白；与其他现存 Git Library 的 `display_name`（`COLLATE NOCASE`）重复时拒绝并返回 409 `conflict_name_exists`，避免列表与筛选不可辨识。
4. **不改身份**：`display_name` 不参与 identity file、`directory_name`、`source_url`、`library_id`、同步、索引与外链身份（与图标 `display_name` 语义一致）。
5. **预配置占位条目不支持改名**：占位不是正式记录，改名入口只在详情页（占位无详情页）；下载完成成为正式 Library 后可正常改名。

## 影响与后续

- PRD：7.4 详情页清单加“显示名称修改入口”；8.1.3 补充显示名称可修改；13.2 更新 PATCH 说明。
- Schema 无变更（复用 `library.display_name`）。
