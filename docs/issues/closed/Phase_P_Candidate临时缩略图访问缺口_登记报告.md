# Phase P Candidate 临时缩略图访问缺口登记报告

> 文档类型：问题 / 观察登记报告（`docs/issues/open/`）
> 登记日期：2026-08-30
> 关联任务清单：[Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md](../../tasks/active/Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md)（Phase P、Phase R、Phase S）
> 状态：已解决（2026-08-30 完成实施与全量测试），按文档流转移入 `issues/closed/`
> 术语修订：2026-08-30 复核「对内 / 对外访问」边界后，修正原标题「临时缩略图对外服务缺口」为「临时缩略图访问缺口」（见下节）

## 背景

2026-08-30 在完成 R-010（Pending 页 `search_candidate` 交互）与 P-002（`MaterializedAsset.final_url` → `source_url`）时，确认候选展示链路存在一个既有缺口：

- `/api/search`、`/api/search/next`、`/api/browser/init` 返回的候选 `thumbnail` 字段是物化时生成的**临时文件系统路径**（`tempfile` 生成，形如 `/tmp/.cand-*.webp`），不是可被客户端加载的 URL。
- 当前对外路由只有正式资产的 `/api/icons/<id>/thumbnail` 与 `/api/icons/<id>/source`，**没有路由把这些候选临时缩略图交给客户端**。

本报告只登记缺口，不改变 Phase P / R / S 已完成的结论，也不代表候选主链（物化、保存、补位）存在功能性问题。

## 对内 / 对外访问边界（本报告的核心术语）

本系统的客户端只有两类：

- **管理页（对内）**：由 PIR 自己渲染、自己同源提供，处于管理认证范围内。候选缩略图对管理页而言是**应用自身 UI 的资源**，属于对内访问；为它提供图片内容不构成对外暴露新接口。
- **Browser Extension（对外）**：独立于 PIR 的外部客户端（用户浏览器里的插件），通过配置的 PIR 管理 / API 地址访问，走 Extension Access 认证边界（T-013）。候选缩略图要交给扩展，属于**对外访问**——第一版里唯一真正“对外”的场景。

因此：

> 正确表述是「候选临时缩略图缺少可被客户端加载的 HTTP 访问路由」，其中管理页是同源对内消费，Browser Extension 才是对外消费；不能把管理页一并描述为「对外服务」。

## 问题描述

- 现状：API 契约把服务器文件路径直接返回给前端；管理页（`static/js/icons.js`）与扩展（`browser-extension/popup/popup.js`）都把该字段直接放进 `<img src>`，本次 R-010 的 Pending 面板用 `onerror` 兜底隐藏图片。
- 技术细节：即使是管理页，浏览器要显示图片也必须由 PIR 服务器返回 HTTP 内容（JS 拿到的是路径字符串，不是文件内容）；当前无路由，管理页与扩展的候选缩略图都不可加载。区别在语义与边界：**管理页是同源对内，扩展是跨域对外**。

## 影响

- 管理页（对内）：候选卡片缩略图不可加载，仅观感问题，不影响搜索 / 排序 / 保存。
- Browser Extension（对外）：候选缩略图不可加载，影响候选预览；修复时路由必须纳入 Extension Access 认证边界（T-013），不能绕过认证。
- 契约一致性：`candidate_data` 主模型（PRD：`candidate_id / display_name / thumbnail / format / width? / height? / file_size? / origin`）中 `thumbnail` 字段的语义应是可访问的展示 URL，当前返回文件系统路径属于契约未闭合。

## 约束

- 不改变 PRD 冻结语义：Candidate 不进入 SQLite；临时资源随 Candidate Group 生命周期清理（O-006）；物化失败静默淘汰（P-003）；不得把临时缩略图升级为长期资产。
- 不得开放任意文件路径读取；只能访问进程内当前 Candidate Group 已物化的临时资源。
- Group 关闭、TTL 过期或被新 Search 覆盖后，对应临时缩略图必须不可再访问（返回 404）。
- 管理页（对内）：同源、管理认证范围内服务即可，不与“对外暴露”混为一谈。
- Browser Extension（对外）：必须满足 Extension Access 认证边界（T-013），不允许通过候选缩略图路由绕过认证读取任意资源。
- 正式 Local Icon 缩略图继续走 `/api/icons/{id}/thumbnail`，不并入临时资源路由。

## 可选方案

1. **新增候选缩略图访问路由（推荐）**：如 `GET /api/candidates/<group_id>/<candidate_id>/thumbnail`，按 `group_id + candidate_id` 在进程内 Candidate Group Store 查找已物化 asset，校验 Group 未过期后 `send_file` 临时 WebP；Group 不存在 / 过期 / 未物化返回 404。`_projection` 的 `thumbnail` 字段改为返回该 URL；Local 候选可直接复用 `/api/icons/{icon_id}/thumbnail`（或统一经候选路由分发）。管理页与扩展共用该路由，扩展侧按 T-013 认证边界放行。
2. 短期签名令牌 URL：为临时缩略图生成带签名 / 令牌的 URL。复杂度高于第一版需要，不推荐。
3. 前端不回传图片，仅展示名称与格式。属于退路，不是修复，不满足候选卡片预览需求。

## 已确定设计

- 采用方案 1：候选缩略图访问端点 `GET /api/candidates/<group_id>/<candidate_id>/thumbnail`，查表走内存 `CandidateGroupStore`、不查 SQLite；Group 关闭 / 过期 / 未物化 / 临时文件已清理 → 404。
- `thumbnail` 字段统一改为可访问 URL：远程候选 → 候选端点；本地候选 → `/api/icons/{icon_id}/thumbnail`。
- 管理页（对内）已闭环：端点处于管理认证范围内，管理页与 Pending 页同源直接加载。
- Browser Extension（对外）已确定并实施方案 A（双认证）：`/api/search/next` 与 `/api/candidates/*/thumbnail` 同时接受管理会话或 `X-PIR-Password`；扩展以带密码头的 fetch 拉取字节并用 object URL 显示。

已修正的边界结论：管理页属于对内（应用自身 UI），只有 Browser Extension 属于对外；修复方案按此分别核对鉴权，不再把管理页表述为「对外服务」。

## 当前处理（2026-08-30）

- 已实施：
  - 端点 `GET /api/candidates/<group_id>/<candidate_id>/thumbnail`（[api/search.py](../../../app/icon_library/api/search.py) 内，查内存 `CandidateGroupStore`、不查 SQLite），Group 关闭 / 过期 / 未物化 / 文件已清理 → 404；
  - `_projection` 返回可访问 URL（远程 → 候选端点；本地 → `/api/icons/{icon_id}/thumbnail`），管理页与 Pending 页同源直接加载；
  - 双认证（方案 A）：`/api/search/next` 与 `/api/candidates/*/thumbnail` 同时接受管理会话或 `X-PIR-Password`（[auth.py](../../../app/icon_library/auth.py) 的 `dual_auth_guard`）；
  - 扩展 popup 以带 `X-PIR-Password` 的 fetch 拉取缩略图字节并用 object URL 显示，翻页 `/api/search/next` 一并纳入同一认证方案。
- 已测试：端点 200（image/webp）、Group 关闭 / 过期 / 不存在 / 未物化 404、投影 URL 正确、双认证（无认证 401 / 扩展密码通过 / 管理会话通过 / 错误密码 401）；全量 pytest 477 项通过。

## 验收标准（实施时）

1. 物化后的候选缩略图在管理页（同源对内）与 Browser Extension（对外）均可加载；
2. Group 关闭、TTL 过期或被新 Search 覆盖后，对应缩略图 URL 返回 404，不残留可访问资源；
3. 无法通过该路由读取任意文件路径；
4. 正式图标缩略图仍走 `/api/icons/{id}/thumbnail`；
5. Browser Extension 访问不绕过 Extension Access 认证边界（T-013）；
6. 全量 pytest 通过，并包含候选缩略图路由的自动化测试。

## 处理建议

- 缺口已按方案 1（内存查表端点）+ 方案 A（双认证）完成实施与测试；本报告随文档流转移入 `issues/closed/`。
