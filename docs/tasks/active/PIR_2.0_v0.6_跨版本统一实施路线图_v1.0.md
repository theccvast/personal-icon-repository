# PIR 2.0 v0.6 跨版本统一实施路线图 v1.0

> **文档定位：** v1.0 总体实现清单与 v1.2 v0.6 专项清单之间的唯一执行顺序协调文件。
>
> **产品基线：** [PIR 2.0 PRD v0.6](../../PRD2.0/Personal_Icon_Repository_2.0_PRD_v0.6_正式实现基线.md)
>
> **决策基线：** [决策记录 V1.14](../../PRD2.0/决策记录/决策记录_V1.14.md)
>
> **专项实施清单：** [来源身份与统一入库改造 v1.2](./PIR_2.0_v0.6_来源身份与统一入库改造_实施任务清单_v1.2.md)
>
> **总体实施清单：** [PIR 2.0 详细实现任务清单 v1.0](./Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md)
>
> **相关审查报告：** Phase B、K、M、R、S、T、U 报告，详见本文第 8 节。
>
> **代码基线：** dev 分支当前代码。执行每个批次前必须重新检查分支、工作树和代码；不得依赖历史文档中固定的提交 SHA。

---

## 0. 本路线图解决什么问题

v1.0 与 v1.2 不是两套需要分别从头执行的工程：

- v1.0 是 PIR 2.0 的总体工程实现清单，记录基础模块、Search、Provider、Candidate、Management UI、Browser Extension、Homepage Adapter，以及旧架构清理和最终验收。
- v1.2 是依据 PRD v0.6 / V1.14 对来源身份、统一入库、Candidate 来源上下文和 Source UI/API 的专项改造清单。
- v1.2 会修改 v1.0 中已经实现、但仍采用 v0.5 语义的部分模块；这些模块应在现有实现上改造，不应整套重做。
- v1.0 中尚未完成且不被 v1.2 替代的任务仍然有效，必须在 v1.2 核心改造后继续完成。

本文件只统一执行顺序、任务归属、依赖和重复边界，不复制两份清单的详细任务内容，也不另建一套任务勾选状态。

**任务状态仍以两份原始实施清单为记录位置；本路线图只决定先做什么、复用什么、后做什么。**

## 1. 文档优先级与冲突处理

| 层级 | 文档 / 事实来源 | 职责 |
|---|---|---|
| 1 | PRD v0.6 与当前已冻结决策记录，尤其 V1.14 | 唯一产品和架构规则依据 |
| 2 | v1.2 专项实施清单 | 来源身份、Provider Identity、统一 Publish、Candidate 来源、Source API/UI 的具体实施与验收 |
| 3 | v1.0 总体实施清单 | v1.2 未覆盖的基础工程、后台 Worker、旧架构清理、Docker/文档和最终 E2E |
| 4 | issues/open 中的阶段审查报告 | 提供历史观察、缺口和风险；执行前必须与当前代码重新核对 |
| 5 | 更早版本任务清单与历史提交 | 仅作历史参考，不得覆盖以上规则 |

处理规则：

1. 产品行为冲突时，以 PRD v0.6 和对应冻结决策为准。
2. 来源身份与统一入库的实施细节，以 v1.2 为准；不得照搬 v1.0 的旧 Source / Library 语义。
3. v1.0 只继续管理未被 v1.2 覆盖的任务。
4. v1.0 已勾选只代表其原任务版本曾记录完成，不代表这些代码已经满足 PRD v0.6。
5. 审查报告与当前 dev 代码不一致时，以当前代码复核结果决定实际工作量；不得因报告写着“已完成”就跳过。
6. v1.1 保留为历史记录；v1.2 是当前来源身份专项清单，不再执行 v1.1。

## 2. 当前代码基线复核结果

本路线图编写时对 dev 分支的关键模块进行了抽查。以下差异说明 v1.2 不是纯文档整理，而是必须实际实施的代码改造。

| 模块 | 当前代码事实 | 归属任务 |
|---|---|---|
| Schema / Source | Schema 仍为 v3；icon 没有 source_id；Source Identity 与运行配置未分离 | v1.2 A、B |
| Source Store | 创建仍生成随机 ID；删除仍物理删除；内置 Resolver 初始化仍采用“发现任意 Resolver 即跳过全部”的旧逻辑 | v1.2 B、C |
| Icon API | 仍通过 source_url Host 推导来源，筛选仍使用 Host / URL 匹配 | v1.2 G-001 |
| Library 兼容 API | api/icons.py 仍注册 /api/libraries | v1.2 G-002 |
| 图标管理页 | icons.js 仍调用 /api/libraries，仍依赖 library_id / library_name / source_path，并构造旧 /u/、/l/ 链接 | v1.2 G-002、G-003 |
| Publish | publish_create / publish_overwrite 尚未强制写入 source_id | v1.2 D |
| Upload / URL Import / Repair | 正式入库调用尚未按 Upload、Candidate 实际来源或原来源恢复规则写入 source_id | v1.2 D |
| Candidate | Local Candidate 尚未取得正式 source_id；Candidate 外部投影仍有内部字段暴露风险 | v1.2 E |
| Source Browse | API 仍直接返回 RawResult；前端仍只显示候选数量，未接入 Candidate Group / Materialization / Save 主链 | v1.2 F |
| Source 管理 | 删除仍是物理删除语义；尚无独立 Source.name 改名操作 | v1.2 B、G |
| Browser Extension | 已有 Native favicon、DOM / Manifest、name / keywords、分组选择和 filename preflight 等实现；Candidate 显示仍使用 origin，而非最终 source_name | v1.2 E |
| Notification UI | 当前 JS 仍使用旧 kind / summary / library 字段，且没有实际使用 API 的 offset 分页 | v1.0 R-011 重新核对 |
| 旧管理脚本 | icons.html 仍加载 settings.js、checks.js；这些脚本仍包含旧 Library / Sync / Checks API 调用 | v1.0 U、W |
| 旧公共脚本 | app.js 仍包含 openDirPicker 和 /api/sync/stream 相关逻辑 | v1.0 W-004 |
| Homepage Adapter | 已有 Safe Write、Final Recheck 和配置适配主链；v1.2 只调整来源接线，不重做 Homepage 主链 | 复用 v1.0 T |

### 2.1 历史审查报告的状态差异

以下报告结论不能直接替代当前代码复核：

- Phase R 报告曾记录 R-002、R-005、R-009、R-011 的补齐已完成，但当前 dev 代码仍能看到旧字段、缺少对应展示或分页接线。相关任务必须重新核对，不得直接按报告关闭。
- Phase U 报告曾记录 settings.js / checks.js 已删除、前端无旧 API 调用；当前 icons.html 仍加载这两个文件，且文件内仍有旧 API 调用。旧 UI 尚不能当作“无引用死代码”直接删除。
- Phase U 报告关于 U-003 / U-004 暂缓删除的结论仍有效：后端旧 Sync / Duplicate Ignore API 必须留到对应清理阶段。
- Phase S 报告记录 Native favicon、Manifest icons[]、页面事实字段、已有分组和 Filename Preflight 已实现；当前扩展代码可见这些实现。S-013 的 Chrome / Edge 人工验收仍未形成记录。
- Phase B 报告指出的旧 insert_notification / _trim 仍依赖旧 Sync / Library 代码；应随 Phase W 清理，不要在新通知模型中继续使用。
- Phase K、M 报告中的测试缺口按第 8 节归入相应验收，不扩大为新的产品设计。

这些状态差异只用于确定真实工作范围，不在本路线图中擅自改写历史报告或伪造任务完成记录。

## 3. 统一执行顺序

以下阶段必须按顺序推进。每个 v1.2 Batch 仍按 v1.2 的任务粒度、测试要求和单 Commit 规则执行。

### Stage 0 — 开工前基线确认

**性质：** 每个新批次开始前执行，不单独改造业务代码。

- 查询当前分支和最新 HEAD。
- 检查工作树是否干净，以及是否存在未提交的用户改动。
- 阅读 PRD v0.6、V1.14、当前批次对应的 v1.2 / v1.0 任务和相关审查报告。
- 对任务涉及的代码、测试和调用方重新搜索，不使用历史行号或旧 SHA。
- 确认当前任务没有被更新的决策或 UI 基线替代。

不得在基线不清楚时直接删除旧代码或修改 Schema。

### Stage 1 — Source Identity 与 Provider Identity 基础

**执行依据：v1.2 Batch 1。**

任务范围：

- v1.2 A-001 ～ A-004。
- v1.2 B-001 ～ B-007。

目标：

- Schema v4 与 Source Identity Registry 基础完成。
- Upload 固定 Source ID、无 Provider Configuration。
- Git / API / Resolver 使用稳定 identity_key。
- 相同来源重新添加恢复原 Source ID / name。
- Source.name 独立于身份键。
- Provider Configuration 可移除，但 Source Identity 保留。
- Git repository / branch/ref、Resolver endpoint 等身份字段不得被原地改指向。

与 v1.0 的关系：

- v1.0 B-007 已建立的旧 source 表和 SourceStore 是改造起点，不是 v0.6 完成证明。
- v1.0 K-003 / K-004 的 Source Store 与 builtin 行为由 v1.2 B 重新定义；复用现有实现，不重建 Provider 系统。
- v1.0 K-005 Search Dispatcher 保留，只调整它获取启用来源和配置的方式。
- v1.0 K-006 Provider Context Projection 的来源投影差异由 v1.2 E 处理。
- 已有 GitHub / API / Resolver Provider 的搜索实现继续复用。

**阶段出口：** Schema、Source Identity、Upload 固定身份、identity_key、配置移除与同源恢复均有自动测试；Source 身份字段不能被 API 原地修改。

### Stage 2 — Bootstrap 内置身份初始化与统一 Publish 入库

**执行依据：v1.2 Batch 2。**

任务范围：

- v1.2 C-001。
- v1.2 D-001 ～ D-007。

目标：

- 按 identity_key 幂等初始化 Upload、固定 API Source 和内置 Resolver。
- Publish Create / Overwrite 强制接收 source_id。
- 本地上传和用户直接 URL 导入归 Upload。
- Git / API / Resolver Candidate 保存归实际 Candidate 来源。
- Repair 四条路径分别遵循原来源恢复、Upload 替换、Candidate 修复、未知文件导入规则。
- 全仓正式 Icon 写入入口全部经过统一 Publish。

与 v1.0 的关系：

- 复用 v1.0 Phase E 的 Local Publish、Journal、Manifest、Recovery 和 Single Writer，不重写事务机制。
- 复用 v1.0 Phase G 的 Local Upload / URL Import 主链，只补来源参数和必要校验。
- 复用 v1.0 Phase H 的 Pending / Repair 主链，只修正 source_id 归属。
- 复用 v1.0 P-005 的 Temporary Original 保存复用规则，不允许 Save 再次 Fetch。
- 本阶段只完成 v1.2 要求的 Source 初始化，不提前重做 v1.0 Phase V 的完整 Worker 生命周期。

**阶段出口：** 每个正式创建 / 内容覆盖 / Repair 路径都能证明 source_id 正确；Publish 崩溃恢复语义不回退；没有绕过 Publish 的正式写入入口。

### Stage 3 — Candidate 来源上下文与 Browser Hint

**执行依据：v1.2 Batch 3。**

任务范围：

- v1.2 E-001 ～ E-005。

目标：

- Local Candidate 从正式 Icon 读取原 source_id。
- Remote Candidate 在后端保留真实 Source Identity 上下文。
- Candidate Projection 只向前端提供必要展示数据。
- Resolve 不泄露 fetch_locator、Source ID、Icon ID 或 Provider 私有配置。
- Browser Hint 仅提供发现上下文，不直接决定正式来源。
- Candidate 卡片显示实际 Source.name。
- Browser Extension 提交 candidate_id，由 PIR 后端解析来源。

与 v1.0 的关系：

- 复用 v1.0 J 的 Canonical Search Context。
- 复用 v1.0 K～N 的 Provider / Resolver 实现。
- 复用 v1.0 O 的 Hard Filter、Soft Evaluation、Candidate Store。
- 复用 v1.0 P 的 Materialization 和 Temporary Original。
- 复用 v1.0 S 的浏览器发现流程；保持已实现的 Native favicon 优先、DOM / Manifest 兜底、name / keywords / description 采集、已有分组和 Filename Preflight。
- 不重新实现 Homepage Adapter；只保证最终提交边界不泄露内部来源和 locator。

**阶段出口：** Local / Remote Candidate 均能在后端解析真实来源；前端投影字段白名单测试通过；Browser Hint 不越权决定正式来源。

### Stage 4 — 管理页 Candidate Save 与 Source Browse 主链

**执行依据：v1.2 Batch 4。**

任务范围：

- v1.2 F-001 ～ F-003。

目标：

- 管理页 Candidate Save API 复用统一保存服务。
- Source Browse 必须检查来源身份、运行配置和 enabled 状态。
- Browse 结果进入 Candidate Group / Materialization / Save 主链。
- Browse 不再直接把 RawResult 当成最终可保存对象。
- Browse 与 Search 复用相同 Candidate 生命周期、Temporary Original 和正式 Publish 边界。

与 v1.0 的关系：

- 复用 v1.0 P / Q 的 Candidate Materialization 和 Search API。
- 复用 v1.0 R-008 的 Provider 能力门控基础，但以 v1.2 的 Candidate Group 流程替代旧“只显示候选数量”的行为。
- 不新建第二套 Candidate Store、Save 服务或 Browse 专用正式入库路径。

**阶段出口：** 管理页 Save 和 Source Browse 都走同一个正式保存服务；重复点击、Candidate 过期、来源配置移除或禁用均有明确测试。

### Stage 5 — Icon API、Source API 与管理 UI 来源接线

**执行依据：v1.2 Batch 5。**

任务范围：

- v1.2 G-001 ～ G-004。

目标：

- Icon 来源名称通过 icon.source_id 关联 Source Registry。
- Source Filter 使用完整 source_id 精确筛选。
- 移除 Provider Configuration 后，历史 Icon 仍显示原 Source.name 并可筛选。
- Source API 支持身份恢复、名称修改、配置启停与配置移除。
- Upload 作为固定内置来源显示，不提供删除、禁用和 Browse。
- 管理 UI 不再依赖 library_id / library_name / source_path 或 URL Host 推断来源。
- /api/libraries 兼容调用迁移完成后删除该兼容端点。

与 v1.0 的关系：

- v1.0 U-001 / U-002 的旧任务曾标记完成，但其 v0.5 字段语义不能作为 v0.6 验收；本阶段以 v1.2 G 重新验收，不重复执行旧版本任务。
- v1.0 R-006 Source Management 的配置编辑基础继续复用，Source 身份与配置生命周期按 v1.2 重构。
- v1.0 R-008 的 Browse 能力门控继续保留，实际 Browse 主链按 Stage 4 改造。
- G-002 只删除 /api/libraries 兼容路由；不在这里删除整个 libraries / sync 旧业务包。
- 不改变既有 UI 布局、卡片尺寸、触控尺寸和视觉规格。

**阶段出口：** 当前活跃前端不再调用 /api/libraries；图标来源不再通过 URL 推断；Source 移除和重新添加符合永久身份规则。

### Stage 6 — v0.6 专项验收与残留扫描

**执行依据：v1.2 Batch 6。**

任务范围：

- v1.2 H-001 ～ H-006。

目标：

- Schema / Source Identity 测试。
- Publish / 所有入库路径测试。
- Candidate / Browser / Browse API 测试。
- API / UI 测试。
- 全量 pytest。
- 全仓来源身份残留扫描。

测试安排：

- 每个 Stage 先补测试，再实现；专项测试通过后运行全量 pytest。
- 全量测试失败时先定位真实失败，不得无意义重跑；自动测试连续失败三次即停止重跑并转为定位和手动验证。
- H 阶段的全量测试不替代 v1.0 Y 的综合端到端与 Crash Recovery 验收。

**阶段出口：** v1.2 Definition of Done 全部满足，所有未完成问题有明确记录。

### Stage 7 — v1.0 管理 UI 遗留项复核与补齐

**执行依据：v1.0 Phase R 未完成项及 Phase R 审查报告；必须以当前 UI 和最新正式设计为准。**

需要重新核对的项目：

| v1.0 项目 | 当前复核重点 | 处理规则 |
|---|---|---|
| R-002 Local Icon Gallery | 当前卡片仍依赖旧 library 字段，缺少报告要求的 status 展示 | 来源字段先由 v1.2 G 接线；status 展示单独补齐 |
| R-005 Candidate Lazy Loading | 当前 icons.js 未见完整的管理页 Candidate Search / next 接线 | 先对照最新管理 UI 正式设计确认该功能是否仍属于管理页；仍需要才实现，不得照搬过时 UI |
| R-009 Trash UI | 后端已有 trashed_at / retention_expired 数据，但当前回收站 UI 未显示时间和保留期信息 | 补齐既定信息展示，不新增 Schema 字段 |
| R-011 Notification UI | 当前 JS 使用旧通知字段且没有 offset 分页，后端 API 已提供新通知 DTO 和 limit / offset | 按当前 notification 表和 API 契约重接 UI，并实现历史分页 |

附加验收：

- S-013：在 Stage 3～5 的 Browser Extension 来源接线完成后，分别用 Chrome / Edge Load Unpacked 完成人工验收，并将真实结果回填 Phase S 报告。
- 保留当前扩展已实现的 Native favicon、Manifest icons[]、页面事实字段、已有分组和 Filename Preflight；本阶段不得重复造轮子。
- 管理 UI 的改动只处理当前正式设计要求的数据接线与功能缺口，不借机重做视觉或布局。

**阶段出口：** R 类遗留 UI 项有真实代码、测试或人工验收证据；S-013 有 Chrome 和 Edge 两端验收记录。未确认是否仍属于正式 UI 的功能，先完成设计状态核对，不得擅自实现。

### Stage 8 — v1.0 API Surface 剩余收口

**执行依据：v1.0 Phase U。**

任务范围：

- U-003：删除 /api/sync/*。
- U-004：删除 duplicate_ignore API。

处理边界：

- U-001 / U-002 不另起一轮旧实现；其新语义已由 Stage 5 的 v1.2 G 负责验收。
- /api/libraries 兼容路由由 v1.2 G-002 删除，不在 U-003 / U-004 中重复删除。
- U-005 错误契约保留既有实现。
- 删除旧 API 前，必须确认所有仍加载的前端脚本已迁移或正式移除。
- 当前 icons.html 仍加载 settings.js / checks.js；两者仍包含旧 API 调用，不能按历史 Phase U 报告直接认定为死代码。
- app.js 中的 openDirPicker 和 /api/sync/stream 也必须先确认所有引用与 UI 入口，再决定随旧脚本一并清理。
- 删除前端旧调用和删除后端旧路由分开验证，避免出现仍可见的按钮调用 404。

**阶段出口：** 活跃 UI 不再依赖旧 API；旧 Sync / Duplicate Ignore API 可以安全下线；保留的旧代码已明确登记到 W 阶段删除。

### Stage 9 — v1.0 Bootstrap 与后台 Worker 生命周期

**执行依据：v1.0 Phase V。**

任务范围：

- V-001：完整重构 bootstrap.py。
- V-002：Health Check。
- V-003：Worker 生命周期。

与 v1.2 的关系：

- v1.2 C-001 已负责 Source Identity 的幂等初始化。
- 本阶段重构完整启动顺序时必须保留并调用该初始化逻辑，不得再次实现一套 Source Seeder。
- 明确 Local Publish Recovery、Asset Writer、Notification Writer、Trash Cleaner、Thumbnail Worker / Retry、Integrity Scanner 的启动和关闭边界。
- App Factory 多次创建不能重复泄漏 Worker。
- Health 不因单个远端 Provider 下线而整体 503。

**阶段出口：** 启动顺序、Worker 单例、关闭策略、测试同步模式和 Health 行为均有自动测试。

### Stage 10 — v1.0 删除旧 Sync / Library 主链

**执行依据：v1.0 Phase W。**

前置条件：

- v1.2 Stage 1～6 全部通过。
- v1.0 U-003 / U-004 完成。
- v1.0 Phase V 完成。
- Local Icon、Stable URL、Search、Candidate、Source API 和 Homepage 主链通过测试。
- 已确认旧代码中有价值的 Publish Manifest / Recovery / Lock 等能力已迁入 2.0 正式模块。

按以下边界清理：

1. W-001 删除旧 sync/ 包前，确认 Local Publish、Recovery、Writer 已完整承担正式职责。
2. W-002 删除旧 libraries/ 业务模块；纯工具（如 Git URL 解析）确认仍有调用方时迁移保留，不因目录归属一并删除。
3. W-003 只删除旧 Upload Library / upload_dir / icon_location upload row 模型；必须保留当前 Local Upload API，它现在是创建 Upload Source Icon 的正式入口。
4. W-004 清理旧 API 与前端旧依赖。当前 settings.js / checks.js 仍被 icons.html 加载，因此必须先迁移或移除对应 Settings / 手动检查入口，再删除脚本；同时清理 openDirPicker、/api/sync/stream、旧 /u/ /l/ 链接和未注册旧 API 调用。已由 v1.2 G-002 删除的 /api/libraries 兼容路由不得重复处理。
5. W-005 清理旧 Schema / Trigger / 通知写入兼容函数。旧 insert_notification / _trim 必须等所有旧 Sync / Library 调用方删除后再移除；保留 v0.6 Source Registry、icon.source_id 外键、新 notification 表和正式约束。

**阶段出口：** 运行代码不再依赖旧 Sync / Library 业务模型；正式资产、Source Identity、通知和 Publish 新模型完整保留；旧路径和 API 不再被活跃前端调用。

### Stage 11 — v1.0 Docker / README / Packaging

**执行依据：v1.0 Phase X。**

任务范围：

- X-001 Docker 目录和 Volume 说明。
- X-002 依赖清理。
- X-003 THIRD_PARTY_NOTICES。
- X-004 README 更新。

必须在 W 完成后执行，确保文档、镜像和依赖描述反映最终代码，而不是同时描述新旧两套架构。

### Stage 12 — v1.0 综合 E2E / Crash Recovery 最终验收

**执行依据：v1.0 Phase Y。**

任务范围：

- Y-001 Local Icon E2E。
- Y-002 Missing E2E。
- Y-003 Unknown File E2E。
- Y-004 Crash Recovery Matrix。
- Y-005 Search E2E。
- Y-006 Candidate Materialization E2E。
- Y-007 Save No-refetch Test。
- Y-008 Browser Extension + Homepage E2E。
- Y-009 Homepage Concurrent Change Test。
- Y-010 Extension Auth Boundary。

与 v1.2 H 的边界：

- v1.2 H 验证 v0.6 来源身份、统一 Publish 和 Candidate 投影专项规则。
- v1.0 Y 验证清理旧架构后的完整产品闭环、资产生命周期、崩溃恢复、Search / Materialization 和 Homepage 集成。
- 相同测试场景应扩展或复用已有测试，不复制两套完全相同的测试。
- Y-005 同时吸收 Phase M 的 API Provider Search → Candidate → Materialize 组合测试缺口。
- Y-008 同时完成 S-013 的 Chrome / Edge 人工验收记录；不得以 API 冒烟代替浏览器实际操作。
- Y-010 必须验证扩展认证边界，尤其扩展未启用时接口不可被匿名调用。

**最终出口：** v1.2 与 v1.0 所有仍有效任务均完成；专项测试、全量 pytest、浏览器人工验收、Docker 构建和端到端验收均有证据；没有通过删除测试或放宽断言掩盖回归。

## 4. v1.0 与 v1.2 任务交叉映射

| v1.0 任务 / 阶段 | 统一后的处理方式 | v0.6 实施归属 |
|---|---|---|
| A～F：测试、路径、Schema、Validation、Remote Fetch、Local Publish | 已有底座继续复用；仅按新 source_id 契约补改和回归 | v1.2 A / D |
| B-007：旧 source 公共主体 | 旧实现作为改造起点，不代表 v0.6 身份模型完成 | v1.2 A / B |
| G：Local Icon 生命周期、Upload、URL Import、Trash、Stable URL | 保留既有业务闭环；正式创建、覆盖和 Repair 增加来源归属 | v1.2 D |
| H：Pending / Integrity / Repair | 保留现有处理流程，Repair 写入 source_id 的四条路径由 v1.2 重新验收 | v1.2 D-006 |
| I：Notification Center 后端 | 保留新通知模型；旧 insert_notification / _trim 留待 W 清理 | v1.0 W-005 |
| J～N：Search Context、Provider、GitHub、API、Resolver | 继续复用；身份键和来源上下文按 v1.2 调整 | v1.2 B / E |
| O～Q：Candidate、Materialization、Search API | 保留 Candidate Group / TTL / Temporary Original；补齐来源上下文和 Save | v1.2 E / F |
| R-006 / R-008：Source Management / Browse | 由 v1.2 的 Source 生命周期与 Candidate Browse 主链重新验收 | v1.2 F / G |
| R-002 / R-005 / R-009 / R-011 | 当前代码与历史完成报告有差异，按 Stage 7 重新核对 | v1.0 Stage 7 |
| S：Browser Extension | 保留已实现的发现、页面事实和表单逻辑；来源投影由 v1.2 调整，S-013 补人工验收 | v1.2 E + v1.0 Y-008 |
| T：Homepage Adapter | 保留现有 Adapter / Safe Write / Final Recheck，不重做 | v1.0 T；只接受 v1.2 的最终提交边界 |
| U-001 / U-002：Icon / Source API | 旧任务已勾选不代表 v0.6 契约完成；以 v1.2 G 重新验收 | v1.2 G |
| U-003 / U-004：旧 Sync / Duplicate Ignore API | 继续保留为未完成任务，待前端迁移后删除 | v1.0 U |
| V：Bootstrap / Worker | v1.2 只增加 Source 初始化；完整生命周期仍由 v1.0 V 实施 | v1.0 V |
| W：删除旧 Sync / Library 主链 | 后置，必须等待 v1.2 与 U / V 完成 | v1.0 W |
| X：Docker / README / Packaging | 旧架构删除后统一更新 | v1.0 X |
| Y：综合 E2E / Crash Recovery | v1.2 专项验收之后执行完整验收 | v1.0 Y |

## 5. 明确禁止的执行方式

1. 不得先做 v1.0 W，再回头做 v1.2；这会提前删除仍需复用或改造的旧模块。
2. 不得把 v1.2 A～H 当作重新实现 v1.0 全部模块；只改来源身份、入库、Candidate 和 Source 接线所需部分。
3. 不得把 v1.0 已勾选的 K / R / U 任务直接当作 v0.6 已验收。
4. 不得把 v1.2 H 的全量 pytest 当作 v1.0 Y 的替代。
5. 不得在 v1.2 G 之前删除 /api/libraries 兼容路由；也不得在 G-002 删除它之后，再由 W-004 重复处理。
6. 不得在 settings.js / checks.js 仍被页面加载时，将它们视为死代码直接删除。
7. 不得把 Source 配置移除实现成物理删除 Source Identity。
8. 不得让 Browser Extension 自行提交 source_id 或 fetch_locator 决定正式来源。
9. 不得让 Browse、Search、Repair、Upload 各自维护不同的正式入库实现。
10. 不得为了统一文档而复制任务正文、复制勾选状态或创建第二套并行完成记录。

## 6. 批次与提交规则

- v1.2 Batch 1～6 按专项清单的范围执行。
- 每个完整工作批次统一一个 Commit；禁止按文件、函数或单个动作拆成零散提交。
- 一个批次内发现问题，应修复后合并到该批次最终提交；不要为同一批次制造连续零散提交。
- 每批先补测试，再实现；先运行相关专项测试，再运行全量 pytest。
- 自动测试连续失败三次，停止重复运行，转为定位原因和手动验证。
- 不允许通过删除有效测试、放宽断言或保留违反 PRD v0.6 的旧行为来获得绿色结果。
- Commit 信息使用中文。
- 每批完成后回填对应原始清单；本路线图不单独维护勾选框。

## 7. 最终完成条件

PIR 2.0 v0.6 真正完成，必须同时满足：

1. v1.2 A～H 全部通过，来源身份与统一入库 DoD 满足。
2. v1.0 中仍有效的 U-003 / U-004、V、W、X、Y 全部完成。
3. Stage 7 的管理 UI 遗留项经过当前代码和正式 UI 基线复核；确认需要的功能已实现并验收，确认不再需要的功能已正式标记替代或移除。
4. S-013 Chrome / Edge 人工验收有记录。
5. Phase B / K / M / R / S / U 报告中仍与当前代码相关的未解决问题已处理或有明确非阻塞结论。
6. 旧 Sync / Library 运行代码、API、字段和路径不再被当前业务依赖。
7. Docker 构建、全量 pytest、综合 E2E、Crash Recovery 和 Homepage 集成验收通过。
8. 所有完成状态均有代码、测试或人工验收证据。

## 8. 相关审查报告

以下报告是实施前复核和阶段验收的补充证据，不替代 PRD、决策记录和任务清单。

### 8.1 需要吸收的历史观察

- **Phase B：** B-006 通知事件组合校验已处理；旧 insert_notification / _trim 仍写旧列，且只供旧 Sync / Library 代码使用。随 W-001 / W-002 删除调用方后，在 W-005 一并移除，不得让新通知流程调用旧函数。
- **Phase K：** K-004 补测 builtin Source 启停及禁用不影响 Local Icon；K-003 补测不支持 Browse 的 Provider 返回明确错误，这两项纳入 v1.2 H 的 Source / Browse 测试。K-005 的 Deadline 不覆盖 Local / Resolver 属低优先级实现观察，不是当前阻塞项；除非实际性能问题出现，不扩大调度改造范围。Source 身份字段不可原地修改的规则由 v1.2 B-002 / B-006 验收。
- **Phase M：** M-001 的 API Provider 搜索 → Candidate → Materialize 组合测试纳入 v1.0 Y-005。M-003 Grida tags / description 接线、M-004 Open Icon URL 编码属于小型 Provider 维护项，可在 Provider 回归批次顺手处理；M-005 字节级异常响应测试和 FetchContext 显式传递观察不阻塞来源身份主线，不得为此重做 Provider 架构。
- **Phase R：** R-002、R-005、R-009、R-011 的历史“已补齐”记录与当前代码不符，按 Stage 7 重新核对。R-008 的按钮能力门控已有实现，但 Browse 的实际候选流程仍由 v1.2 F 接管。openDirPicker、旧通知 UI 和旧管理脚本按 Stage 7 / Stage 10 处理。
- **Phase S：** Native favicon 优先、显式 Manifest icons[]、页面 name / keywords / description、已有分组和 Filename Preflight 在当前扩展代码中已有实现；不重新实现。S-013 Chrome / Edge Load Unpacked 人工验收仍待记录，并纳入 Y-008。
- **Phase T：** Homepage Adapter 的配置、Round-trip YAML、Final Recheck、Safe Write 和 Crash Test 主链已有实现；本轮只验证 v1.2 改动后的调用边界，不重做 T 阶段。
- **Phase U：** U-001 / U-002 由 v1.2 G 重新验收；U-003 / U-004 继续保留为未完成任务。历史报告所称 settings.js / checks.js 已删除与当前 dev 代码不符，删除前必须按 Stage 8 / Stage 10 检查真实引用。

### 8.2 报告链接

- [Phase B — 2.0 路径与 SQLite 基线复查报告](../../issues/open/Phase_B_2.0路径与SQLite基线_复查与解决方案报告.md)
- [Phase K — Source / Provider 核心审查与 Phase L 问题登记](../../issues/open/Phase_K_Source与Provider核心_审查观察与PhaseL跨阶段问题登记报告.md)
- [Phase M — 三个 API Provider 深入审查报告](../../issues/open/Phase_M_三个APIProvider_深入审查观察登记报告.md)
- [Phase R — Management UI 复查与补齐方案报告](../../issues/open/Phase_R_Management_UI_复查与补齐方案报告.md)
- [Phase S — Browser Extension 复查与补齐方案报告](../../issues/open/Phase_S_Browser_Extension_复查与补齐方案报告.md)
- [Phase T — Homepage Adapter 研究报告](../../issues/open/Phase_T_Homepage_Adapter_系列研究报告.md)
- [Phase U — API Surface 收口迁移研究报告](../../issues/open/Phase_U_API_Surface收口_迁移研究报告.md)

---

**当前推荐开工点：Stage 1 / v1.2 Batch 1（Phase A + B）。**
