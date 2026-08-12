# 决策记录：Library 同步状态细化与自动同步开关

> 状态：已确认（2026-08-11 用户拍板；先书面记录再实现）。
> 关联：PRD 7.3、8.1.5、8.5.4、13.2、13.4；`docs/issues/closed/决策记录-预配置HD-Icons占位条目.md`。

## 背景与理由

- Libraries 卡片页在同步期间只显示笼统的“正在下载/正在同步”，无法区分当前处于哪一步（解析远端、克隆仓库、下载图标、发布）；且任务状态从未上报 `preparing`/`publishing` 阶段，正式库卡片的“正在同步”分支是死代码，同步中实际显示“同步成功/未同步”。
- PRD 8.5.4 要求“每个 Library 拥有独立自动同步开关、用户可显式开启”，但应用至今只有“自动同步关/自动同步”文字徽章，没有任何开关控件，后端也没有更新 `auto_sync_enabled` 的接口；预配置占位卡片同样缺少可操作的开关。
- 引擎对 HD-Icons 首次同步硬编码 `auto_sync_enabled=0`（`sync/engine.py`），即便提供开关，“用户显式开启”在首次下载时也不会生效。

## 决策内容

### 1. 同步状态细化（阶段上报）

- 任务阶段改为：`waiting`（排队）→ `resolving`（解析远端版本）→ `cloning`（克隆仓库）→ `downloading`（下载并校验图标）→ `publishing`（发布落盘）→ `done` / `failed` / `cancelled`（终态）。
- 引擎在对应步骤边界调用阶段回调，`SyncTask.phase` 实时反映当前步骤；`GET /api/sync/status` 与 `GET /api/libraries` 原样透传。
- Libraries 卡片按阶段显示具体文案：`解析远端` / `克隆仓库` / `下载图标` / `发布中`；正式库同步中显示“正在同步”（按阶段细分），失败/取消分别显示“同步失败 / 已取消”。预配置占位卡片的“正在下载”同样细化为阶段文案。

### 2. 自动同步开关（卡片可操作）

- Libraries 卡片提供可操作的自动同步开关（正式库与预配置占位卡片一致）。
- 正式库：`PATCH /api/libraries/{id}`（仅改 `auto_sync_enabled`，PRD 13.2 新增端点）写入 `library.auto_sync_enabled`。
- 预配置占位卡片：开关的值持久化于 `settings` 表新增列 `hd_icons_preset_auto_sync`（默认 0）。该列属于单个 Library 的定制设置，**不是全局设置，不进设置页**：不出现于 `GET/PATCH /api/settings` 的公开字段与白名单；占位卡片首次下载（`POST /api/libraries`）时按该值作为 `auto_sync_enabled` 传入，创建出的正式 Library 按其生效（HD-Icons 默认 0，用户显式开启则 1）。
- 引擎不再按 `is_hd_icons_source` 硬编码 0：`run_initial_sync` 直接使用调用方传入的 `auto_sync_enabled`；“HD-Icons 初始为 0”规则上移到 API 层（读取 settings 标志，默认 0）。

## 影响与后续

- PRD：7.3 卡片项、8.1.5 占位生命周期、8.5.4 自动同步、13.2 API 清单、13.4 阶段说明同步更新。
- Schema：`settings` 新增 `hd_icons_preset_auto_sync`（迁移 v5，全新库连续迁移同样获得）；无其他表结构变更。
- 详情页“自动同步设置”维持文字展示，不做开关（本轮范围限定卡片页）。
