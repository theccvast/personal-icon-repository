# Icon Repository 产品需求文档（PRD）v2.0

> 文档状态：设计定稿（唯一事实源）
> 产品阶段：决策收束完成 / 正式编码前
> 适用范围：本地部署的轻量图标仓库容器
> 说明：本文档整合 P0/P1 全部已冻结决策，是当前唯一设计事实源。

---

## 1. 文档目的

本文档将已经冻结的产品定位、对象模型、文件结构、同步机制、管理页面、认证、数据库关系、外链规则、上传限制与 API 通信方式，整理为一份可用于后续设计、开发与验收的完整需求文档。

原则：

1. 已经冻结的设计不再重复讨论；
2. 未冻结的实现细节不伪装成既定需求；
3. 本文档与旧文档发生差异时，以本文档为准。

---

## 2. 产品背景

用户需要一个本地 Docker 部署的轻量图标仓库，用于统一管理：

- 用户自行上传的图标；
- 从远程图标库同步下来的图标；
- 对外提供的稳定图标访问链接；
- 图标库的增量同步、异常检查和重复整理。

原始需求不是建设企业级资产平台，而是解决图标来源分散、路径管理不稳定、远程库同步不方便以及外部系统引用图标困难的问题。

---

## 3. 产品定位

### 3.1 产品是什么

Icon Repository 是一个：

- 本地部署的轻量图标仓库；
- Upload 与远程 Library 的统一管理入口；
- 远程图标库同步容器；
- 图标对象索引服务；
- 对外提供 ID 链接与路径链接的图标访问服务。

### 3.2 产品不是什么

当前版本不是：

- 企业级数字资产管理系统（DAM）；
- 多用户团队协作平台；
- 文件审计系统；
- 外链引用统计系统；
- AI 图标识别或自动整理系统；
- 图像编辑、格式转换或设计工程文件管理平台；
- 回收站、版本历史和长期软删除系统。

### 3.3 核心设计原则

> 数据库记录事实，容器发现变化，用户决定所有不清楚的处理结果。

系统不猜测用户意图，不自动处理无法明确判断的文件变化。

---

## 4. 目标用户与使用环境

### 4.1 目标用户

- 本地或家庭服务器拥有者；
- 使用 Docker 部署个人服务的用户；
- 需要给 Homepage、书签页或其他自托管服务提供图标的人；
- 单一容器拥有者，而不是复杂组织中的多角色用户。

### 4.2 使用环境

- 主要运行于 Linux Docker 容器；
- 数据目录通过 Docker Volume 或目录映射持久化；
- 管理页面用于本地或用户自行配置的远程访问；
- 当前不设计管理员、普通用户、审批人等角色体系。

---

## 5. 产品目标

### 5.1 核心目标

1. 用户可以添加远程图标库并进行同步；
2. 用户可以上传和管理自己的图标；
3. 图标以 Icon Object 为核心管理，而不是只把文件当作唯一身份；
4. 每个图标能够通过稳定 ID 对外访问；
5. Library 图标同时保留来源目录结构，并支持路径链接访问；
6. 同步失败、文件缺失和结构异常能够明确展示给用户；
7. 不清楚的变化由用户决定，容器不做智能猜测；
8. 系统在数千到数万图标规模下保持轻量和可维护；
9. 管理页面受访问保护，外链保持可被外部系统直接引用。

### 5.2 非目标

当前版本不要求：

- 跨用户权限控制、多用户角色体系；
- 文件使用次数统计、外部链接引用追踪；
- 自动识别语义相同但内容不同的图标、自动跨 Library 合并重复图标；
- 在线图像编辑、图标格式自动转换；
- 私有 Git 仓库认证、非 Git 来源（WebDAV、本地目录型来源等）；
- 外部认证（本轮不实现，未来作为受支持的认证方式之一）；
- 回收站、版本历史和长期软删除。

---

## 6. 核心概念

### 6.1 Library

Library 表示一个远程 Git 图标库来源。当前第一个大版本只支持公开 HTTPS Git 仓库这一种来源；未来是否支持更多来源（如本地目录、WebDAV 等）尚未决定，待未来需要时再另行设计与开发。

每个 Git Library：

- 拥有独立 `L_<id>`：添加 Library 时预分配记录并立即生成（`sync_status=pending`，见 8.1.1）；首次同步成功转为 `ready`；首次同步失败保留预分配行（可重试或删除），不残留磁盘文件；
- 拥有原始名称（由规范化 Git URL 推导）和用户显示名称（初始等于原始名称，可独立修改）；
- 保存来源类型、规范化来源地址、追踪分支和同步基线；
- 保留远程目录结构（Library 根目录直接承载下载后的 Git 仓库目录结构，不建立额外 `icons/` 子目录）；
- 拥有自己的同步状态、同步记录和自动同步开关；
- 删除后，其全部图标对象、文件、缩略图、Ignore、冲突和相关关系一并清除。

HD-Icons 可以作为预配置的 Git Library 来源，使用同一套 Library、同步、索引和外链机制；它不是独立领域类型，不形成专用的数据模型或同步分支。预配置占位条目的生命周期见 8.1.5。

### 6.2 Upload

Upload 表示用户自行上传的图标来源，是 `library` 表中的固定、受保护特殊行。

- 使用固定 `library_id=upload`，不使用 `NULL`，也不生成 `L_<id>`；
- 是 `library` 表中的特殊来源记录，`source_type=upload`，资源根固定为 `/app/icons/upload/`；
- 不可删除、不可作为普通 Git Library 展示或编辑，且不具备来源地址、分支、远端版本或自动同步；
- 目录为扁平结构，不允许子目录；
- 当前使用统一 Location 模型：Upload 拥有一个扁平 Location，`local_path` 只能是文件名，`source_path` 与 `source_blob_id` 为 `NULL`；
- 图标的原始名称与显示名称恒相等，均保留上传文件名；
- 上传图标的 `source_status`、`user_status` 恒为 `alive`；删除即物理删除 Icon、Location、缩略图及关联规则，不存在远端同步冲突。

### 6.3 Icon Object

Icon Object 是系统真正管理的图标对象。

核心规则：

- 每个 Icon Object 拥有唯一 `I_<id>`；
- Icon ID 只在实际文件已经存在后生成；
- 一个对象只对应一种文件格式；格式由 `original_name` 的最后一个扩展名派生，不保存冗余 `format` 列；
- 不同格式视为不同 Icon Object；
- 同一文件出现在不同 Library 或 Upload 中，仍是不同 Icon Object，不得自动合并；
- 对象修改时保留 ID（内容更新只变 `content_hash`）；
- 对象被彻底删除后，该对象生命周期结束；
- 每个 Icon Object 只有一个原始名称和一个显示名称。

### 6.4 Location

`icon_location` 是所有 Icon Object 的统一位置关系，Upload 与 Git Library 都必须拥有 Location。

规则：

- Location 必须依附 Icon Object 存在，且只能归属同一 `library_id`；
- 主键为 `(library_id, local_path)`，不设独立 `location_id`；
- Upload 当前只有一个扁平 Location（`local_path` 只能是文件名）；未来支持子目录时继续复用该关系，不创建第二套 Upload Location 表；
- 一个 Icon Object 全局只有一条 Location（Upload 与 Git 一致）；
- 每个现存 Icon 至少有一条 Location，该下限不设数据库强制，由统一 Icon 事务入口保证；绕过统一入口写入导致的不一致系统不检测、不修复、不兜底。

### 6.5 Thumbnail

Thumbnail 是管理页面使用的单一规格可再生缓存，只服务管理页面展示；对外 ID 链接与路径链接始终返回实际图标文件，不返回缩略图。

规则：

- 每个 Icon Object 只生成一个缩略图；
- 输出格式统一为 WebP，路径固定推导为 `/app/icons/thumbnails/{icon_id}.webp`，不保存 `thumbnail_path` 列；
- 最大边上限 256 像素，等比缩放、不裁切，保留透明背景；
- SVG 原图栅格化、GIF 取首帧、ICO 取最大可用尺寸；
- 缩略图生成失败不阻断图标对象主发布，缺失或损坏时管理页显示占位图，由进程内低优先级重建器重试；
- 不新增缩略图状态列、失败历史表、持久化队列或自动重试设置。

### 6.6 Ignore

Ignore 不是图标状态，而是远端与用户意图不一致时的匹配记录，只适用于 Git Library。

例如：

- 远端已删除，但用户决定继续保留（`preserve_source_deleted`）；
- 用户已明确删除 Library 图标，不希望下一次同步恢复（`user_deleted`）。

Ignore 以 `(library_id, source_path)` 为唯一键，`source_blob_id` 是匹配条件；每次只允许一条针对该远端路径的当前用户意图。

### 6.7 Sync Record

每次同步都是一个明确的同步任务，到达终态后生成一条 `sync_record`。

规则：

- 只持久化已经实际开始、且已到达终态的 Git 同步摘要；排队或运行中任务不记录，也不关联 Upload；
- 状态仅为 `success`、`failed`、`cancelled` 或 `conflict`；每条记录已经结束，`finished_at` 始终非空；
- 终态记录不可修改；`success` 与 `conflict` 必须已有实际观察到的远端 Revision，`failed` 与 `cancelled` 允许在取得 Revision 前结束；
- 只有 `success` 可以有非零发布计数；冲突、失败和取消均不得产生已发布变更；
- 进程异常退出或容器重启时，不补造终态记录，通过容器日志和 `last_sync_attempt_at` 判断该次尝试；
- 每个 Git Library 默认保留最近 100 条，上限由全局设置 `sync_record_retention_limit`（10–1000）决定。

### 6.8 待处理事项与通知

系统区分两个独立入口，不设单一混合入口：

- **待处理入口**：只承载需要用户决定的可操作事项——远端先删未决定、路径复用冲突、可重建的 identity file 异常（缺失/损坏/不匹配，可一键重建修复）；用户执行处理后条目自动消失，不做已读/忽略/清除/重检/历史；
- **通知入口**：只承载已发生、用户不可改变的事实——同步失败/冲突终态、不可重建的 identity file 异常（重复/目录缺失）、核心异常；提供已读/未读管理，保留历史可回看，除标记已读外无其他操作。

---

## 7. 信息架构与访问保护

管理界面是一个受访问保护的框架页，带常驻导航；各功能页是框架下的子路由，与 API 一一对应。外链 `/I_*`、`/u/*`、`/l/*` 是无认证的文件响应，不属于管理页。

### 7.1 管理访问保护（认证）

访问保护只针对管理页（设置、Libraries 列表、待处理/通知中心、图标管理页）；外链不做认证，保持可被 Homepage、书签页等服务直接引用。

三态认证模型，本轮只实现密码认证：

- 未设置密码：管理页无认证直开，进入前有密码设置引导页；
- 已设置密码：进入管理页需密码登录；
- 外部认证：未来实现，本轮不实现，也不在设置页放置占位入口。

密码设置引导页：

- 仅在全新数据卷首次启动（数据库首次初始化）时，进入管理页之前显示一次；用户可选择跳过或设置密码；
- 跳过 = 本次直接进入管理页，此后（含容器重启后）不再自动出现引导页；
- 判定方式为“本次启动是否初始化了全新数据库”，进程内只提示一次，不新增持久化引导标志；
- 用户随时可在设置页补设、修改或清除密码；清除密码后回到无认证直开状态。

密码存储与会话：

- 密码经 Schema 版本迁移向 `settings` 追加可空列 `auth_password_hash`，仅存单向哈希、不存明文；`NULL` 表示未启用密码认证；
- 不引入环境变量密码通道，密码来源唯一为设置页写入；
- 会话为进程内内存 Session 带过期时间；容器重启后会话失效、需重新登录；不做多会话管理、不做“记住我”。

部署安全：

- 容器默认监听 `0.0.0.0`（compose 端口映射依赖），实际暴露范围由部署方的端口映射与网络决定；
- 部署文档写明安全提示：不建议将管理端口直接暴露公网；建议仅内网访问，或经反向代理统一加 TLS 与访问控制。

未认证行为：

- 管理页路由（HTML）：已设置密码时重定向到登录页；未设置密码时直开（首次启动先显示引导页）；
- `/api/*`：一律返回 `401` JSON，不重定向、不回跳登录页。

### 7.2 页面路由

根路径 `/` 是管理界面入口：未认证 → `/login`（全新数据卷首次启动时先显示密码设置引导页）；已认证 → 重定向到默认落地页。带后缀的管理页路径同样是可直接访问的入口，两种进入方式并存；用户日常只需记忆域名或 IP:端口。

默认落地页为 `/icons`（图标管理页），同时是导航项。

```text
/login                  登录页
/libraries              Libraries 卡片页
/libraries/{id}         Library 详情页
/icons                  图标管理页（统一查看 Upload 与所有 Library 图标）
/pending                待处理入口
/notifications          通知中心
/settings               设置页
```

- Upload 不是独立管理页面：是图标管理页内固定来源筛选（全部 / Upload / 各 Library）之一；上传入口放在 `/icons` 页面内，不设独立 `/upload` 路由；
- 管理页路由均不得占用外链 `/l/{library_id}/{path}` 空间。

页面标题由部署级环境变量 `ICON_REPOSITORY_SITE_NAME` 提供；未配置或仅空白时默认 `Personal Icon Repository`。所有管理页面的浏览器标签页标题统一为该值，不追加页面前缀；该值不进入数据库，不进入设置页。

### 7.3 Libraries 卡片页面

用于展示所有 Git Library。每个 Library 使用一张卡片展示基础信息和状态；Upload 不作为普通 Library 展示。

卡片至少展示：

- Library 显示名称；
- 来源类型；
- 当前同步状态（正在同步、队列中、上次成功时间等）；
- 上次同步时间；
- 自动同步开关（卡片可操作，见 8.5.4）；
- 立即同步、进入详情、删除等必要操作；
- identity file 异常时对应条目的修复入口（见 8.8）。

### 7.4 Library 详情页

用于展示某个 Library 的身份信息、来源、同步设置和同步记录。

必须展示：

- 原始名称、显示名称（可修改，见 8.1.3）、Library ID；
- 来源类型、来源地址；
- 自动同步设置；
- 上次同步尝试时间与上次成功时间；
- 同步记录入口：按时间倒序展示最近 N 条同步历史（来自 `sync_record`）；
- 删除 Library 的入口。

来源地址、Library ID 和同步记录都必须在详情页可见。

### 7.5 Icons 图标管理页面

用于统一查看 Upload 与所有 Library 中的图标对象，是管理界面的默认落地页。

- 页面常驻来源筛选固定为“全部”、“Upload”和每个具体 Git Library；各 Library 筛选项按显示名称排序；
- 图标以网格卡片展示缩略图、展示名称与所属来源，游标分页加载，缩略图进入视口后懒加载；
- 顶层搜索与高级搜索见 8.3.5；
- 上传入口放在本页内。

### 7.6 待处理入口

只承载需要用户决定的三类事项：

```text
远端先删未决定    保留 / 删除
路径复用冲突      忽略新版本 / 接受新版本
身份文件异常（可重建） 修复（以数据库权威值重建）
```

规则：

- 用户执行处理动作后条目自动消失；未处理则持续显示；
- 不做已读/未读、通用忽略、清除、手动重新检查按钮，也不保留已处理历史；
- 同类条目在展示层按 Library 与类型分组折叠，存储层不合并、不新增待处理表；
- 远端先删实时推导；路径复用冲突读取 `icon_sync_conflict` 表；身份文件异常按识别扫描实时推导，仅可重建状态（缺失/损坏/不匹配）进入，不可重建（重复/目录缺失）由通知入口承载。

### 7.7 通知中心

只承载已发生、用户不可改变的事实（同步失败/冲突终态、不可重建的 identity file 异常（重复/目录缺失）、核心异常），提供已读/未读管理：

- 用户可标记已读；已读通知折叠或淡出，但保留历史可回看；
- 除标记已读外不提供其他操作；
- 通知经 `notification` 表持久化（经 Schema 版本迁移引入）；
- 通知保存名称快照（`library_name`）：落库时写入当时显示名称，后端直接返回前端展示；Library 删除后通知保留并显示原始名称（如“HD-Icons（已删除）”），不依赖前端关联查找；
- 通知有保留上限（`settings.notification_retention_limit`，默认 100，可配置）：新增通知后按上限裁剪，删除最早的通知，不永久累积。

### 7.8 设置页

设置页面只提供用户真正需要调整的行为，不开放系统内部一致性规则。普通设置修改直接生效，不需要二次确认；密码设置属于访问认证区（见 7.1）。

---

## 8. 功能需求

## 8.1 Library 管理

### 8.1.1 添加 Library

当前第一个大版本只支持公开 HTTPS Git 仓库这一种来源：添加远程图标库时来源即为 Git，不需要用户选择来源类型，也不依据地址猜测协议。未来是否支持更多来源、以及以何种方式支持，尚未决定，待未来需要时再另行设计与开发。

参数：

- 来源地址：必填，仅接受公开 HTTPS Git 仓库地址；不接受 `git://`、SSH URL 或 SCP 风格地址；
- 分支：可选；未填写时首次同步解析远端默认分支并持久化实际分支名；不支持 Tag 或固定 Commit；
- 同步目录：必选。添加时先读取远端仓库顶层目录，用户必须勾选至少一个顶层目录后开始同步，只同步所选目录内的图标；仓库根目录顶层散文件不在同步范围内，一律不收录；未勾选目录及其文件不下载、不收录，增量同步也不对其产生任何变更判定；Library 保存同步目录范围，后续可在详情页追加目录（`PATCH /api/libraries/{id}` 的 `add_dirs`，见 13.2），本轮不做移除；
- 私有仓库认证：不支持 Token、用户名密码、SSH 密钥或其他认证方式。

仓库地址规范化与唯一性：

- 规范化仅消除 URL 语法等价差异（scheme 与域名大小写、末尾 `/`、`.git` 后缀）；无法安全确认等价的不同地址不得自动合并；
- 同一个规范化 Git 仓库地址在同一时刻只能对应一个现存 Library；重复添加时提示该仓库已存在；
- 添加 Git Library 时若远端仓库根目录已有保留文件名 `ICON_REPOSITORY_LIBRARY_IDENTITY.json`，必须拒绝添加，不得覆盖远端文件。

首次同步原则：

1. 添加时预分配 Library 记录：生成 `L_<id>`、`sync_status=pending`，保存来源地址、同步目录、自动同步开关与显示名称；不创建磁盘目录、不分配 `directory_name`；
2. 在容器内部临时目录获取远端内容；
3. 验证来源和图标文件；
4. 同步成功并准备正式落盘时，才分配 `directory_name`、正式建立 Library 目录与 identity file，并把记录更新为 `sync_status=ready`；
5. 为图标文件建立 Icon Object、Location 和缩略图；
6. 首次同步失败时保留预分配行（`sync_status` 仍为 `pending`），写 `failed` `sync_record` 与 `sync_failed` 通知，用户可重试或删除；失败不产生磁盘文件。

### 8.1.2 Library 卡片

当 Library 正在同步时，卡片直接显示“正在同步”。同一个 Library 同一时间不能启动第二个同步任务；用户再次点击立即同步时，只提示当前正在同步，不创建新的任务或等待任务。同一 Library 在自动队列中时，点击立即同步将既有任务提升为手动任务并立即启动。`sync_status=pending` 且最近一次 `sync_record` 为 `failed` 时，卡片显示初始化失败（可重试），并可按 8.1.4 删除该行。

### 8.1.3 Library 详情

见 7.4。显示名称（`display_name`）可修改：详情页提供改名入口，`PATCH /api/libraries/{id}` 提交（与 `auto_sync_enabled` 同端点，见 13.2）；仅改展示字段，不参与 identity file、`directory_name`、`source_url`、同步与来源匹配（与图标 `display_name` 语义一致）；与其他 Git Library 显示名称（`COLLATE NOCASE`）重复时拒绝（409 `conflict_name_exists`）；`sync_status=pending` 的 Library（含 HD-Icons 系统预分配行）不支持改名，首次同步成功转为 `ready` 后可改。

### 8.1.4 Library 删除

删除整个 Library 属于危险操作，必须二次确认。确认内容至少包括：

- 删除后无法恢复；
- Library 中所有图标都会被删除；
- 对应 ID 链接和路径链接会失效；
- 当前 Library 大致包含的图标数量。

不需要计算哪些链接正在被使用，也不维护引用次数。

删除后清理：Library 数据、Library 文件目录、Library 下的 Icon Object、Location、缩略图、Ignore、冲突、相关同步数据和其他从属关系。删除前若存在未完成的发布日志，必须拒绝删除，先完成或恢复该发布。

### 8.1.5 预配置 HD-Icons Library

HD-Icons（`https://github.com/xushier/HD-Icons`）是随应用预配置的 Git Library 来源（见 6.1）：应用启动时由系统自动预分配该来源的 Library 记录（`sync_status=pending`、`sync_dirs=[]`、`auto_sync_enabled=0`），在 Libraries 卡片页常驻显示“未下载”；用户手动同步后才产生图标文件。

- 预分配是统一机制：普通 Git Library 由“用户手动添加”触发预分配，HD-Icons 由“系统”触发预分配，且用户删除后系统自动再次预分配（还原“未下载”占位状态）——两者唯一区别在触发方，其余（卡片、详情、同步、重试、删除、通知）完全同等待遇，不形成专用数据模型或同步分支；
- 占位状态为“未下载”：无图标、无同步记录，`auto_sync_enabled=0`（用户可显式开启，见 8.5.4）；占位卡片提供可操作的自动同步开关，其值持久化于 `settings` 表（`hd_icons_preset_auto_sync`，默认 0），属于单个 Library 的定制设置而非全局设置，不进设置页；
- 用户手动添加 HD-Icons 来源时返回 `409`（该来源已由系统预分配）；
- 删除预配置 HD-Icons 执行与普通 Git Library 相同的全量删除（Library 数据、目录文件、Icon Object、Location、缩略图、Ignore、冲突、相关同步数据及其他从属关系，见 8.1.4）；通知保留（见 7.7）；完成后系统自动重新预分配，还原初始“未下载”占位状态。

## 8.2 Upload 管理

### 8.2.1 上传

上传接口为 `POST /api/upload`（multipart），字段 `files`（多个文件）+ 可选 `confirm_overwrite=true`（仅单文件覆盖场景使用）。批量上传以文件夹为单位：只读文件夹最外层（扁平结构，不递归子目录），最多读取 100 个文件，超过则警告并整批拒绝。

允许格式（7 种）：

```text
SVG、PNG、JPG/JPEG、WebP、GIF、ICO、AVIF
```

- 格式由 `original_name` 的最后一个扩展名转小写派生，MIME 不参与最终判定，仅作客户端参考；
- 上传仅按扩展名白名单校验格式，不校验文件内容与扩展名是否一致；
- 单文件最大 10 MB，超限拒绝并提示；
- 单批最多 100 个文件，超限拒绝整批并提示；上限均为硬编码常量，不做设置项；
- 上传入口只按名称处理，不做哈希重复判断；哈希参与的内容比较只在手动“检查 Upload 目录”对账时进行。

服务端校验顺序：

```text
同名预检（批内同名 / 与已有图标同名，仅按文件名，不读取文件内容）→ 格式/大小校验 → 提交阶段同名终检
```

同名处理：

- 单文件与已有图标同名 → 二次确认（`409` + 同名列表）→ 带 `confirm_overwrite=true` 重发 → 覆盖该图标（保留 `icon_id`、`local_path`、`original_name`、`display_name`，更新 `content_hash` 并重建缩略图），提示“将覆盖原图标 X”；
- 批量上传与已有图标同名 → 整批拒绝 + 返回重名文件列表（`409`），不提供批量覆盖；用户改名后重传，或改用单文件上传单独处理；
- 批内同名（跨目录手动多选时的防御）永远拒绝整批，即使带确认标记也不接受；
- 没有确认标记的同名覆盖一律拒绝，服务端不提供绕过路径。

成功响应返回本次创建/覆盖的图标摘要：`[{ icon_id, display_name, overwritten }]`（`overwritten=true` 表示覆盖）；覆盖提示只针对单文件场景的那一个图标，不使用“已覆盖 N 个”表述。

#### 8.2.1.1 链接上传（补充）

上传入口提供两种模式：本地上传与链接上传。链接上传通过 URL 引入单个图标，由服务端下载后走与本地上传一致的校验与登记链。

- 触发：管理页上传弹窗的“链接上传”区，输入 `http` / `https` URL，一次一个，不批量；
- 保存名称：默认取 URL 文件名（最后一段）；提供“文件名”“网站名称”两个快捷建议按钮（网站名称 = 主域名 + 原扩展名，主域名不含顶级域与子域，IP 地址时点转横线）；保存名称始终以输入框内容为准，快捷按钮仅在点击时填入建议值；
- 下载与安全边界（SSRF 防护）：
  - 仅接受 `http` / `https`；DNS 解析后禁止私网、环回、链路本地及保留地址；
  - 下载超时默认 15 秒；大小上限 10 MB（与本地一致），超限拒绝并提示；
  - 下载内容不校验文件内容与扩展名是否一致；
- 校验顺序与同名处理与本地一致：同名预检（与已有图标同名，仅按保存名称比对，不下载远端内容）→ 下载与格式/大小校验 → 提交阶段同名终检（单文件场景 `409` + `confirm_overwrite=true` 覆盖）；确认覆盖后才下载并走完整校验链；
- 下载失败 / 超时 / 内容不符使用现有 toast 错误提示风格。

### 8.2.2 文件结构

Upload 资源根固定为 `/app/icons/upload/`，当前为扁平目录，不建立子目录；缩略图统一存放在全局缩略图目录（见 9）。

### 8.2.3 删除

删除 Upload 图标属于危险操作，需要二次确认。确认后立即清理：缩略图、实际文件、Icon Object、Location 及关联数据。当前版本没有回收站和软删除。

### 8.2.4 检查 Upload 目录（人工对账）

Upload 不参与 Git 同步、自动调度、文件系统监听或启动自动扫描。管理页提供唯一“查重”入口，与 Git Library 重复候选推导统一为同一个入口（见 8.7.3）。操作规则：

1. 只读扫描扁平 Upload 目录，并与 Upload 的 `icon_location.local_path` 及 `icon` 记录比较，输出新增、同名内容变化、实际文件缺失、非法格式、子目录、无权限和读取失败等差异；
2. 用户确认后，才以当前目录状态为准应用可处理的数据库变更；原始 Upload 文件由用户直接维护，系统不尝试恢复、覆盖或回滚这些文件；
3. 新的有效文件经校验和 Hash 计算后创建新的 Upload Icon、Location 与缩略图；缩略图生成失败不阻断对象创建；
4. 同名文件内容变化时，保留既有 `icon_id`、`local_path`、`original_name` 与 `display_name`，更新 `content_hash` 并重建或失效缩略图，保证外链身份稳定；
5. 数据库有 Upload 记录而实际文件已不存在时，用户确认后删除对应 Icon、Location、缩略图和关联缓存；文件改名不猜测移动关系，按旧文件删除和新文件创建处理，产生新的 Icon ID；
6. 非法格式、子目录、无权限或读取失败的项不修改数据库，只作为本次检查结果与容器日志报告；
7. 该操作不写入 `sync_record`，也不使用 `last_sync_attempt_at`；
8. Upload 重复候选按 8.7.1 实时推导，与目录差异分区展示。

## 8.3 图标管理

### 8.3.1 来源筛选

筛选项固定为“全部”、“Upload”和各 Git Library；各 Library 筛选项按显示名称排序。不增加标签、智能分类和复杂多维筛选。

### 8.3.2 图标卡片

图标对象不需要独立详情页。每张图标卡片展示：图标缩略图、展示名称（`display_name`）与所属来源（Upload 或具体 Git Library）。卡片常驻操作只有“删除”与“放大”两个，其余操作全部归入右键菜单。

- 点击卡片复制 `settings` 指定的默认链接，并给出复制成功反馈；
- 放大操作弹出原图大图预览弹层：只读预览，不建立详情页；
- 删除操作需二次确认：Upload 图标为物理删除（删除 Icon、Location、缩略图及关联记录）；Git 图标为逻辑删除（`user_status=deleted`，删除本地图标文件与缩略图，保留 Icon 与 Location，并按 8.6 写入 Ignore）；
- 右键菜单提供三种复制选择（复制 ID 链接无扩展名、复制带扩展名 ID 链接、复制路径链接）与修改显示名称；
- 远端先删除（`source_status=deleted`、`user_status=alive`）的图标，其保留/删除处理不放在展示页卡片，由待处理入口承载；
- 卡片不展示完整数据库字段、Hash、全部 Location 或内部调试信息。

### 8.3.3 名称

- `original_name` 表示来源赋予对象的原始名称：Library 图标为远端原始名称，Upload 图标为上传时文件名；
- `display_name` 是用户展示名称，可修改，但不参与同步、来源匹配和对象身份判断；Upload 图标的两个名称恒相等，不适用改名；
- 每个 Icon Object 只保存一个原始名称和一个显示名称；
- 修改显示名称是普通操作，直接生效，不需要二次确认；但需做同源重名检查——同一来源（同一 `library_id`）内已存在相同 `display_name` 的其他图标时，拒绝生效并提示重名（返回 `409`）。

### 8.3.4 格式

一个 Icon Object 只对应一个实际文件格式；格式由 `original_name` 的最后一个扩展名转小写派生，不保存 `format` 列。相同图标的 SVG、PNG 或 ICO 版本属于不同 Icon Object。

允许格式为 8.2.1 的 7 种；PSD、设计工程文件和非图片资源不属于当前范围。同一允许格式列表同时约束 Git 同步导入的格式校验。

### 8.3.5 搜索与加载

列表加载：

- 使用响应式页大小的页码分页，不允许一次加载全部或持续累积旧卡片的无限滚动；
- 页大小为 `min(180, max(60, 当前网格列数 × 12))`，服务端硬性上限 `LIMIT <= 180`，用户不可调整；
- 默认且当前唯一排序为 `display_name COLLATE NOCASE ASC, icon_id ASC`；`icon_id` 仅用于同名稳定次序；
- 分页采用「页码 + 动态 offset」：`page` 页码与页大小共同决定 offset；页大小随窗口宽度变化时，由窗口 `resize` 事件触发重新定位（事件驱动，不做轮询监测），窗口宽度不变时 offset 固定、翻页位置稳定；
- 页码定位基于跳转时快照，数据增删后同一页码内容可能轻微漂移；`after_display_name` / `after_icon_id` 游标参数保留接口兼容（与 `page` 互斥），不再作为前端主翻页机制；
- 缩略图在卡片进入视口后懒加载。

名称搜索：

- 顶层搜索框在无高级条件时，固定在全部 Icon Object 的 `display_name` 中匹配，不因当前浏览筛选而收窄范围；
- 高级选项可显式指定搜索来源范围（全部、Upload 或一个具体 Library）并选择匹配字段（展示名称、原始名称或两者）；
- 名称匹配为子串包含匹配：匹配词出现在名称任意位置即命中；ASCII 大小写不敏感（`COLLATE NOCASE`），中文按字面子串匹配；ID 不参与搜索；
- 搜索为显式提交式（搜索按钮触发），无实时联想、无最小输入长度、不需要防抖；搜索框为空时点击搜索等于清除搜索条件；
- 组合语义为维度之间 AND、维度内多选 OR（格式多选内部为 OR）；
- 格式是高级选项的搜索维度，按 `original_name` 最后一个扩展名匹配，规范化为小写；
- 高级选项控件为搜索框旁的“高级搜索”开关，点击展开下拉面板；面板含来源范围、匹配字段与格式多选；
- 按 Library 名称或来源 URL 寻找 Library 本身不属于图标搜索。

## 8.4 外链访问

外链与管理 API 运行在同一进程、同一端口，通过路由空间隔离，不建立独立服务或独立端口。外链 `/I_*`、`/u/*`、`/l/*` 无认证，返回图标文件字节。

### 8.4.1 Icon ID 链接

```text
域名/{icon_id}
域名/{icon_id}.{extension}
```

系统根据 Icon ID 查询统一对象表，不按来源分流；可选扩展名与派生格式匹配校验遵循 12 章 ID 规则。数据库存储和系统生成的链接一律采用规范小写；对外 ID 路由匹配大小写不敏感。

### 8.4.2 路径链接

按来源严格区分，只有 ID 链接统一所有来源：

```text
ID 链接：        /I_82bd10ef
                /I_82bd10ef.svg
Upload 路径链接：  /u/docker.svg
Library 路径链接： /l/L_a13f9c42/brands/docker.svg
```

- Upload 路径链接固定为 `/u/{filename}`，直接映射到 `/app/icons/upload/{filename}`；Upload 不使用 `/l/upload/...`；
- Library 路径链接固定为 `/l/{library_id}/{relative_path}`，`relative_path` 是相对该 Library 根目录的标准相对路径；Library 根目录中的 identity file 不属于可访问图标路径；
- 路径链接按来源记录和位置关系定位实际文件；两种路径格式不可互换。

外链 URL 只经复制功能产生，不存在用户记忆或手动推导输入场景。

### 8.4.3 请求失败

当以下情况发生时：

- Icon ID 不存在；
- Library 已删除；
- 路径不存在；
- 数据库记录存在但文件丢失；
- 请求无法匹配到有效图标对象；

系统统一返回内建默认 SVG（HTTP 200、`Content-Type: image/svg+xml`、`Cache-Control: no-cache`）。不执行文件系统全盘搜索、路径猜测、历史链接恢复或自动修复。

SQLite 不可用或损坏、服务初始化失败、未分类内部异常等核心服务故障，不得伪装为默认图标，返回 HTTP 503、`Cache-Control: no-store`。

### 8.4.4 复制链接与默认模式

默认复制模式仅有 `id` 与 `path`，默认值为 `id`：

- 默认模式为 `id` 时，`default_id_link_include_extension = 0` 复制 `/{icon_id}`，值为 `1` 时复制 `/{icon_id}.{extension}`；
- 默认模式为 `path` 时，Upload 复制 `/u/{filename}`；Git Library 复制 `/l/{library_id}/{relative_path}`；
- `default_id_link_include_extension` 是 ID 链接模式专属的持久化设置；settings UI 仅在默认模式为 `id` 时显示该开关，切换至 `path` 时隐藏但不清空该值；
- 右键菜单始终提供三种显式临时选择，且不继承默认模式或扩展名开关。

服务根地址来源（复制完整 URL 时使用）：

- 复制功能生成完整 URL 时，服务根地址按以下优先级取：设置页“自定义复制地址”（`settings.custom_copy_url`）> 环境变量 `CUSTOM_URL` > 当前请求 Host；
- “自定义复制地址”与 `CUSTOM_URL` 均只接受完整服务地址（http/https、可含端口，不含路径、参数或锚点），规范化后用于拼接路径链接或 ID 链接；
- 该机制沿用旧版 HD-Icons 的既有实现决策，作为新架构冻结行为；`custom_copy_url` 经 Schema 版本迁移追加为 `settings` 可空列（见 11.9），`CUSTOM_URL` 是部署级环境变量，不进入数据库；
- 两项均未配置时使用当前请求 Host，保证本地直接访问即可复制可用链接。

### 8.4.5 缓存策略

正常 Icon 响应（ID 链接与路径链接统一）使用：

```text
Cache-Control: public, max-age=300
ETag: <content_hash>
```

- 支持条件请求：`If-None-Match` 与当前 `content_hash` 匹配时返回 `304`；
- 覆盖或同步更新内容后 `content_hash` 变化，`max-age` 过期后客户端回源校验并获取新内容；
- 对象已删除或缺失时回源返回默认 SVG（HTTP 200、`no-cache`）；
- 不引入版本化 URL、墓碑记录或主动缓存清理机制；核心故障返回 `503` 与 `Cache-Control: no-store`。

## 8.5 同步机制

### 8.5.1 基础原则

- 同步在后台执行；
- 每个 Library 使用独立临时目录（容器内部，不映射给用户）；
- 正式目录只接收已经完成基本验证的同步结果；
- 同一个 Library 同一时间只允许一个任务（任务锁串行）；
- 多个 Library 可以受最大并发数限制并行同步；超出并发上限的自动任务进入队列；
- 手动同步优先于尚未开始的自动同步任务；
- 队列、运行状态、任务锁和取消请求仅存在于进程内，不建立持久化运行态。

### 8.5.2 增量同步流程

1. 使用 `git ls-remote` 查询追踪分支的最新 Commit SHA；SHA 未变化时结束任务，不 clone、不扫描、不写入；
2. SHA 变化时，在容器内部临时目录创建 `--bare --depth 1 --filter=blob:limit=1M` 的 Git 临时仓库：≤1MB 的文件随 clone 一次打包获取，超过 1MB 的文件按需 lazy fetch，只取得当前提交和目录树元数据；
3. 读取仓库目录树，获得路径、格式与 Git Blob ID（目录树随克隆已全量在本地，纯本地读取，不触发文件内容下载）；与 SQLite 中保存的来源路径、Blob ID、内容 Hash、状态和 Ignore 记录生成同步计划；
4. 对未变更、已明确忽略或已匹配 Ignore 规则的文件不下载文件内容；
5. 仅按 Blob 获取计划中需要保留的新增或变化图标，计算应用内容 Hash，并尽力生成缩略图；
6. 图标原文件与数据库主关系成功发布后，才写入新的 `last_remote_revision`；
7. Git 命令执行不采用固定总时长超时：以“连续 60 秒无任何进度输出”判定任务无响应并终止；持续传输中的大仓库下载不会被固定秒数强行中断，取消与终止统一走进程组优雅终止与清理。

初次同步同样不完整 clone 仓库：只取得当前提交和目录树，只下载需要纳入 Library 的图标文件（≤1MB 随 clone 打包获取，超大文件按需获取）。README、源码、构建产物、Git 历史和 `.git` 工作目录都不进入正式图标库。
图标收集范围由 Library 保存的同步目录列表（`sync_dirs`，顶层目录名集合）决定：只收集所选顶层目录内扩展名合法的文件；仓库根目录顶层散文件一律不在范围内；未勾选目录的文件不下载、不收录，增量同步也不对其产生新增/变更/远端删除判定。该范围同时作用于首次同步与增量同步。

若公开 Git 服务不支持 partial clone filter（`blob:limit`），MVP 返回明确的不支持错误，不得退回为完整 clone。

### 8.5.3 发布与恢复（原子性）

容器内部临时目录只能用于下载、目录树读取、校验、Hash、缩略图生成和 Sync Plan 预处理；即将发布的文件、被替换或删除的旧资源及其恢复清单必须位于已映射的 `/app/icons/` 卷内。系统保留私有目录：

```text
/app/icons/.sync-publish/<job_id>/
  staged/       # 已校验、待发布的新图标和缩略图
  backup/       # 被替换或删除的旧图标和缩略图
  manifest.json # 本次发布的精确文件操作清单
```

- `.sync-publish/` 不属于 Upload、Library 或缩略图资源根；扫描、身份发现、管理列表、路径链接和外链请求必须排除它；
- 增量发布的每个文件替换按“旧文件移入 `backup/`，再将 `staged/` 新文件移入正式路径”执行；删除按“正式文件移入 `backup/`”执行，不直接删除；
- 正式文件切换完成后，使用单一 SQLite 事务提交 `icon`、`icon_location`、`icon_ignore`、`icon_sync_conflict`、`library` 同步基线及终态 `sync_record` 的本次变化；数据库提交成功后才清理 Job 目录与发布日志；
- 文件替换失败或数据库提交失败时，依据 `manifest.json` 删除新文件并从 `backup/` 原位恢复旧文件；恢复失败则停止该 Library 的管理与外链读取并报告核心异常；
- 容器启动时，必须先检查未清理的发布日志及其对应目录，再开放受影响 Library 的管理或外链读取；数据库仍为旧 Revision 时恢复旧资源，已是新 Revision 时保留新资源并只清理残留，两者均不匹配时停止该 Library 并报告核心异常，不猜测修复；
- 发布期间，受影响 Library 的读取入口与发布共用读写锁：外链和管理读取持共享锁，发布持独占锁；
- 首次同步不使用 `backup/` 或持久化 `staged/`：在临时目录完成全部验证后，先持久化发布日志，再直接写入正式目录与缩略图，identity file 最后写入，随后 SQLite 事务创建 `library`、`icon`、`icon_location` 与首次 `success` `sync_record`；
- 该机制只恢复本系统有精确发布日志和备份的未完成操作，不扫描或推测用户手工移动、修改或删除的普通资源。

### 8.5.4 自动同步

- 全局同步间隔 `auto_sync_interval_hours`（1–168，默认 24）对所有 Library 生效；
- 每个 Library 拥有独立自动同步开关 `auto_sync_enabled`，Libraries 卡片提供开关控件（`PATCH /api/libraries/{id}` 更新，见 13.2）：用户手动添加的 Library 在预分配时初始为 `1`；系统预分配的 HD-Icons Library 初始为 `0`（用户可在占位卡片显式开启，该值持久化于 `settings` 表且不进设置页，见 8.1.5）；
- 自动同步按 `当前时间 - last_sync_attempt_at >= 配置间隔` 判断是否到期；同步任务一旦实际启动，无论成功、远端无变化、失败或取消，都更新 `last_sync_attempt_at`，避免失败后被反复触发；
- `max_concurrent_syncs`（默认 2）是全部 Git Library 共享的自动同步并发上限；手动“立即同步”不等待且不占用此名额；
- 手动同步可以绕过自动同步等待，但同一 Library 仍由任务锁串行。

### 8.5.5 取消同步

取消正在执行的同步属于危险操作，需要二次确认。确认后：终止当前同步进程、删除本次临时目录、不破坏上一份正式可用目录、记录同步被取消的结果。

队列中的任务尚未实际启动：用户取消时立即移出队列，无需二次确认、不写入 `sync_record`，也不修改 `last_sync_attempt_at`。

进程被强制终止、容器被强制关闭或断电时，不保证写入终态记录，重启后也不补造；`last_sync_attempt_at` 保留本次启动时间，成功基线保留上一次成功值，自动同步严格按间隔判断，不因缺少终态记录立即重试。

### 8.5.6 同步状态展示

前端展示阶段级状态，至少包括：

```text
等待中 / 获取远端内容 / 分析变化 / 应用变化 / 生成缩略图 / 完成 / 失败 / 已取消
```

前端仅在存在正在执行或排队的同步任务时，每 2 秒调用一次同步状态接口；无运行中任务时不轮询，任务全部到达终态后停止。终态详情从 `sync_record` 读取（Libraries 列表展示当前状态、Library 详情页展示历史倒序）。

## 8.6 状态与删除冲突

全局单 Location：每个 Icon Object 只有一条 Location，状态与删除语义均以该唯一来源路径为对象。

Library 图标使用两个状态字段：

```text
source_status: alive | deleted
user_status:   alive | deleted
```

- `source_status`：远端是否保留该图标；
- `user_status`：本地用户是否保留该图标；
- Upload 图标两个状态恒为 `alive`，不参与远端状态对比。

状态组合：

| source_status | user_status | 含义 |
|---|---|---|
| alive | alive | 正常存在 |
| deleted | alive | 远端删除，用户仍保留，等待用户决定（待处理入口） |
| alive | deleted | 用户明确删除，同步不得自动恢复 |
| deleted | deleted | 双方均删除，可以彻底清理对象 |

所有不一致情况均由用户决定，不由系统自动猜测。同一 Library 内同步与用户操作必须串行；当对象初始为双 `alive` 时，基于最先发生的 `alive -> deleted` 转换处理，不需要额外保存“谁先删除”的字段。

用户先将 `user_status` 设为 `deleted`：立即清空该对象的所有本地图标文件与缩略图，保留 `icon` 及其 `icon_location` 记录，写入该 Library 的 Ignore（`user_deleted`），防止远端仍为 `alive` 的对象在后续同步中重新下载。

远端先将 `source_status` 设为 `deleted`：保留本地文件和全部数据库记录，进入待处理入口等待用户决定。用户选择保留时写入 `preserve_source_deleted` Ignore，后续同步不得因远端缺失删除该对象；用户选择不保留时物理删除本地文件、缩略图及全部相关数据库记录。

Ignore 匹配规则（同一 Library、同一 `source_path`、同一 `source_blob_id`）：

1. 正常对象（双 `alive`、无 Ignore）：远端同路径同 Blob 不下载；同路径新 Blob 是常规同步更新，保留 Icon ID；
2. 正常对象远端路径消失：`source_status` 置为 `deleted` 并提供处理入口，不写入 `preserve_source_deleted`；
3. 用户对远端删除选择保留：写 `preserve_source_deleted`，保留旧文件、Icon 与 Location；选择不保留：按清理规则删除对象及其关联记录；
4. 用户删除 Git Icon：写 `user_deleted`，删除本地文件与缩略图，保留 Icon 与 Location；
5. 已有 Ignore 的对象在远端以相同路径、相同 Blob 出现：`preserve_source_deleted` 恢复 `source_status=alive` 并删除 Ignore；`user_deleted` 继续跳过，不自动恢复；
6. 已有 Ignore 的对象在远端以相同路径、不同 Blob 出现：写入路径复用冲突（见下）。

路径复用冲突：

- 只有既有 Icon 已带有 `user_deleted` 或 `preserve_source_deleted` Ignore 时，远端同路径不同 Blob 才构成冲突；正常双 `alive` 对象的同路径新 Blob 属于常规更新；
- 发现冲突时，本次同步在下载 Blob 和发布任何资源前停止，写入 `icon_sync_conflict`，不覆盖本地文件、不更新被保留的旧 Icon、不合并内容不同的对象、不插入第二条相同 `(library_id, local_path)` 的 Location；
- 开放冲突只提供两类用户决定：
  - 继续保留既有对象并忽略当前远端版本：将 Ignore 更新为当前 `remote_blob_id`，删除冲突记录，后续同步跳过该远端文件；
  - 接受当前远端文件：删除既有 Icon、Location、Ignore 和冲突记录，释放路径并立即触发一次该 Library 的同步，将远端文件作为新的 Icon Object 下载、校验、生成缩略图并分配新的 Icon ID；
- 不同内容 Hash 的远端文件不得复用既有 Icon ID；远端文件在后续同步中消失时删除对应开放冲突；
- 开放冲突未解决前，既有 Icon Object 不可被绕过冲突直接删除。

## 8.7 重复检查与查重

### 8.7.1 重复候选

重复候选不自动产生，由用户主动触发“查重”时实时推导（见 8.7.3）。

Git Library 候选定义：同一 Library 内完整文件名、格式、`content_hash` 三项均相同的多个 Icon Object，由数据库状态实时推导，不新增候选表或状态列；候选推导只针对 `user_status='alive'` 的未删除对象，并排除 `duplicate_ignore` 中的记录对。

Upload 候选定义：同一 Upload 内 `content_hash` 相同、格式相同、文件名不同，且 `user_status='alive'` 的多个 Icon Object。Upload 不提供“保持独立”；每组由用户选择一个保留并删除其余，未处理时下次查重继续提示。

候选不进待处理入口，由查重直接返回结果，用户自查后自行决定删留；删除按 8.6 既有删除语义执行（Git 为逻辑删除并写入 Ignore，避免远端文件仍在时被同步重新导入）。系统不提供合并动作，不自动归并内容相同的对象。

保持独立（仅 Git Library）：用户对候选组选择“保持独立”时，写入 `duplicate_ignore` 记录（绑定 `library_id`、两个 `icon_id` 与双方共同的 `content_hash`），后续查重不再提示该组；任一方内容变化（`content_hash` 与记录不一致）后记录失效并清理，该组重新作为候选出现。

已保留入口（仅 Git Library）：查重结果同时展示当前保持独立的组（`duplicate_ignore` 记录），用户可撤销（删除记录后该组重新回到候选）；任一图标被删除时记录随外键级联自动消失。

### 8.7.2 检查范围

重复检查严格按来源边界执行：Git Library 以单个 Library 为边界，不同 Library 即使 Hash 相同也不归并或跨库提示；Upload 以整个 Upload 为边界，不与任何 Git Library 混合。

### 8.7.3 查重统一入口

系统提供唯一“查重”入口（`POST /api/checks`），前端在不同页面触发同一入口，通过 `target` 指定检查目标：

```json
{ "target": "upload" }
{ "target": "library", "library_id": "L_xxx" }
```

- 指定 Git Library：立即推导该 Library 的重复候选并直接返回结果，供用户自查，不进待处理入口；
- 选择 Upload：执行 8.2.4 的 Upload 目录对账，并实时推导 Upload 重复候选，前端分区展示；
- 查重是同步执行语义：执行完检查后直接返回结果（发现的事项或“没有发现问题”摘要），前端等待返回后展示结果；不创建后台任务、不返回任务标识、不轮询；
- 统一的是“发起查重”的调用入口与任务模型；Upload 目录对账、Upload 重复候选推导与 Git 重复候选推导内部仍是各自独立的检查逻辑，不强行共用同一套代码；
- 未来若性能测试证明查重成为长耗时操作，再单独决策升级为后台任务；本轮不建设、不预留接口占位。

## 8.8 待处理与通知（告警与异常处理）

### 8.8.1 待处理入口

见 7.6。待处理事项的动作与交互：

- 远端先删：保留 / 删除；
- 路径复用冲突：忽略新版本 / 接受新版本；
- 身份文件异常（可重建：缺失/损坏/不匹配）：修复（重建身份文件）；
- 用户执行处理动作后条目自动消失；未处理则持续显示；

### 8.8.2 通知入口

见 7.7。通知内容包括：

- 同步失败/冲突终态（来自 `sync_record`，含首次同步失败：预分配行保留并写 `failed` `sync_record` 与 `sync_failed` 通知，见 8.1.1）；
- 不可重建的 identity file 异常（重复、目录缺失，`kind='identity_file_error'`，关联对应 `library_id`，`summary` 区分异常类型）；
- 核心异常（数据库不可用、恢复失败等）。

identity file 异常由识别扫描产生：可重建（缺失、损坏、不匹配）进入待处理入口（见 7.6），由用户一键重建修复；不可重建（重复、目录缺失）经通知承载，通知中心不提供修复按钮，通知内容提示用户手动处理（清理多余目录 / 恢复目录路径）。通知保存名称快照并受保留上限约束，见 7.7。

### 8.8.3 identity file 修复

- 修复入口：libraries 列表对应 Library 条目，以及待处理入口（通知中心不提供修复按钮；可重建异常进入待处理，用户可直接在待处理弹窗一键重建）；
- 重建前提：仅当数据库 `directory_name` 指向的目录存在（路径未变）且身份文件缺失、损坏或不匹配时提供重建；
- 重建形态：修复面板只读展示目标路径（`libraries/{directory_name}/ICON_REPOSITORY_LIBRARY_IDENTITY.json`）与将写入的数据库权威值（`_notice`、`version=1`、`library_id`、`original_name`、规范化 `source_url`）；不匹配场景额外展示差异对比（文件当前值 vs 数据库权威值）；用户核对确认后，系统以数据库权威值重建，用户不需要填写任何字段；
- 重建是用户显式发起的一次性例外，完成后系统仍不主动重写身份文件；
- 识别依据与路径都不可用（身份文件缺失/损坏/不匹配，且 `directory_name` 指向的目录不存在）→ 不提供重建、抛异常，异常提示中展示期望目录路径 `libraries/{directory_name}`；用户恢复目录路径后系统重新识别；
- 只改目录名而身份文件完好时，不属修复范畴：按目录改名识别机制扫描，唯一匹配后更新 `directory_name`；
- 重复异常：多个目录匹配同一 Library 身份时系统不判定正本，仅提示用户手动清理多余目录，清理后通知可标记已读；
- 可重建异常不写 `identity_file_error` 通知（由待处理推导）；不可重建异常的通知保持“只读 + 已读管理”，重建/处理完成后由用户自行标记已读。

### 8.8.4 用户直接修改文件

当用户绕过管理页面直接移动、重命名、删除、替换或复制文件时，容器无法知道用户真实意图。系统只能：

1. 比较数据库记录与实际文件状态；
2. 报告发现的异常（待处理/通知入口）；
3. 提供用户处理入口。

系统不能自动：判断这是移动还是复制、合并对象、恢复文件、删除数据库记录、为用户手动操作承担责任。

### 8.8.5 启动检查

容器启动时：

1. 初始化或加载 SQLite；
2. 检查核心数据库是否可用（含未清理发布日志的恢复）；
3. 进行基础文件一致性检查；
4. 数据库核心异常时不开放管理页面，并写入容器日志；
5. 普通文件异常生成通知，等待用户处理。

## 8.9 设置

设置页面只提供用户真正需要调整的行为，不开放系统内部一致性规则。

可调整项（`settings` 表七列，普通设置直接生效）：

```text
sync_record_retention_limit     同步记录保留上限（10–1000，默认 100）
auto_sync_interval_hours        自动同步间隔（1–168 小时，默认 24）
max_concurrent_syncs            自动同步并发上限（≥1，默认 2）
default_copy_link_mode          默认复制模式（id / path，默认 id）
default_id_link_include_extension  ID 链接带扩展名开关（默认关）
theme_mode                      主题模式（system / dark / light，默认 system）
custom_copy_url                 自定义复制地址（可空；完整服务地址，空表示未配置，见 8.4.4）
```

主题模式：

- 持久化值仅为 `system`、`dark` 或 `light`；`system` 在不存在临时覆盖时持续跟随系统颜色偏好；
- 管理页面右上角提供只在 `dark` 与 `light` 间切换的快捷入口，只改变当前页面的临时显示状态，不修改或保存 `theme_mode`；页面刷新后恢复持久化偏好；
- 设置页保存新的 `theme_mode` 时，立即清除管理页的临时覆盖并按新偏好显示。

访问认证区：密码设置（见 7.1），不属于普通设置字段。

不可调整项包括：ID 基础类型规则、数据库结构、对象生命周期规则、Library 与 Upload 的来源边界、Location 的对象关系。

---

## 9. 文件系统结构

推荐持久化结构：

```text
/app/config/
  icon-library.sqlite3

/app/icons/
  .sync-publish/                    # 系统私有发布暂存/备份与清单（见 8.5.3）
    <job_id>/
      staged/
      backup/
      manifest.json
  upload/                           # Upload 资源根，扁平
  libraries/                        # 所有具体 Library 的固定父目录
    {library_directory_name}/
      ICON_REPOSITORY_LIBRARY_IDENTITY.json
      {Git 仓库的目录结构与图标文件}
  thumbnails/                       # 全局缩略图目录，扁平
    I_<icon_id>.webp
```

原则：

- `/app/config` 保存 SQLite 数据库及未来明确需要持久化的非图标配置，部署时必须独立映射；`/app/icons` 只保存与图标直接相关的实际资源和缩略图，部署时也必须独立映射；
- `libraries/` 是所有具体 Library 的固定父目录；每个 Library 代表一个完整 Git 仓库，且只能位于该目录中，其他位置不识别为 Library；
- Library 根目录直接承载下载后的 Git 仓库目录结构，不建立额外 `icons/` 子目录；
- 缩略图使用统一全局目录，文件名以全局 `I_<id>` 为基础，不按来源分层、不使用原文件名或来源路径；
- 不建立独立 `sync_log` 文件：同步历史只存数据库 `sync_record`；进程级诊断依赖容器日志；
- 临时同步目录只存在于容器内部。

---

## 10. 路径规则

### 10.1 Location 路径

`icon_location` 是统一位置关系表，至少保存：

```text
library_id
local_path
icon_id
source_path
source_blob_id
```

- `local_path`：Icon 实际资源相对所属资源根的路径；Git 为标准化相对路径，Upload 只能是扁平文件名；
- `source_path`：Git 为相对远端 Library 根目录；Upload 为 `NULL`；
- `source_blob_id`：Git 为 Git Blob ID；Upload 为 `NULL`；
- 两个路径字段都使用标准相对路径，不保存宿主机绝对路径或容器挂载根路径。

### 10.2 路径标准

系统只生成和保存统一格式的相对路径，不在正常记录中保留：

```text
./brands/docker.svg
brands//docker.svg
brands\\docker.svg
../outside.svg
```

### 10.3 大小写

完全遵循 Linux 文件系统规则：

```text
Docker.svg
docker.svg
```

视为两个不同文件，不额外进行忽略大小写或自动合并。

---

## 11. 数据模型

SQLite 是整个容器的唯一业务事实源，统一管理 Upload 与 Library 的对象、来源、同步、状态与设置。identity file 仅可作为目录改名或数据库恢复时的辅助身份信息，不得覆盖数据库事实。

### 11.1 总则

- 对外 ID、名称、路径、URL、分支名、Git Blob、Commit SHA、内容 Hash、状态与类型枚举、错误摘要一律使用 `TEXT`；内部 `sync_record.id`、UTC Unix 秒时间、计数与布尔值一律使用 `INTEGER`；
- 全部时间字段使用 `INTEGER` 保存 UTC Unix 秒；
- 全部计数使用 `INTEGER NOT NULL DEFAULT 0 CHECK (value >= 0)`；
- `content_hash` 使用 `TEXT NOT NULL`，DDL 校验为 64 位小写十六进制 SHA-256；内容计算由应用层完成；
- Git Blob ID 与 Commit SHA 使用 `TEXT NOT NULL`，不在 DDL 限制长度或哈希算法，以兼容 SHA-1 与 SHA-256 Git 仓库；
- 已规定为非空的文本字段以 `CHECK(length(field) > 0)` 拒绝空字符串；路径规范化、URL 校验、格式与内容读取由统一业务入口负责；
- 每个 SQLite 连接创建后必须立即执行 `PRAGMA foreign_keys = ON` 并确认读取结果为 `1`；无法启用外键约束时停止管理功能；
- `PRAGMA user_version` 是唯一的 Schema 版本状态；首个完整 Schema 为版本 `1`，一次性包含全部 P0 表、外键、唯一约束、索引和 Upload 保护触发器；
- 后续升级采用连续整数版本，每个迁移在独立、单一数据库事务中执行；缺少中间版本、跳版本或数据库版本高于应用支持版本时明确失败并停止管理功能；
- 空数据库初始化在单一事务内完成，最后写入 `user_version = 1`；初始化顺序固定为 `library`、`settings`（插入唯一 `id=1` 行）、`icon`、`icon_location`、`icon_ignore`、`icon_sync_conflict`、`sync_record`、`sync_publish_journal`，再创建触发器和索引。

### 11.2 library

只保存来源身份和同步基线；同步任务过程、错误摘要与增删改计数只进入 `sync_record`。

| 字段 | 约束与含义 |
|---|---|
| `library_id` | 主键，仅允许 `upload` 或 `L_<8位小写十六进制>`。 |
| `original_name` | 非空；Git 由规范化 URL 推导，Upload 固定为 `upload`。 |
| `display_name` | 非空；Git 初始等于 `original_name`，Upload 固定为 `Upload`。 |
| `source_type` | 非空，仅为 `upload` 或 `git`。 |
| `source_url` | Upload 为 `NULL`；Git 非空，保存规范化公开 HTTPS URL，全局唯一。 |
| `directory_name` | Upload 为 `NULL`；Git 非空，对应 `libraries/` 下的直接子目录，全局唯一。 |
| `tracked_branch` | Upload 为 `NULL`；Git 非空，为首次同步解析后的实际分支。 |
| `last_remote_revision` | Upload 为 `NULL`；Git 非空，为最近一次成功发布内容的 Commit SHA。 |
| `last_sync_attempt_at` | Upload 为 `NULL`；Git 非空，为最近一次实际启动同步的 UTC Unix 秒。 |
| `last_successful_sync_at` | Upload 为 `NULL`；Git 非空，为最近一次成功同步的 UTC Unix 秒。 |
| `auto_sync_enabled` | Upload 为 `NULL`；Git 非空，仅为 `0` 或 `1`，不设 SQL 默认值，创建事务显式写入。 |

关键约束：

- Git Library 只在首次同步成功后创建，故其分支、远端版本与两个同步时间均不得为 `NULL`；
- `library_id=upload` 是唯一特殊行，`CHECK` 约束强制其来源类型、名称和全部 Git 字段为固定值；`BEFORE UPDATE`、`BEFORE DELETE` 触发器拒绝修改或删除该行；
- 规范化 `source_url` 全局唯一，保证同一 Git 仓库只能存在一个现存 Library；`directory_name` 全局唯一，保证物理目录占用唯一；
- `library` 不保存任务状态、任务错误或同步计数。

### 11.3 icon

| 字段 | 约束与含义 |
|---|---|
| `icon_id` | 主键，格式为 `I_<8位小写十六进制>`。 |
| `library_id` | 非空，外键关联 `library`。 |
| `original_name` | 非空，来源文件原始名称。 |
| `display_name` | 非空，用户展示名称。 |
| `content_hash` | 非空，当前对象内容的 SHA-256。 |
| `source_status` | 非空，仅为 `alive` 或 `deleted`。 |
| `user_status` | 非空，仅为 `alive` 或 `deleted`。 |

关键约束：

- `icon` 不保存 `format`、`thumbnail_path`、本地路径、来源路径或 Git Blob ID；这些信息分别由文件名、缩略图规则及 `icon_location` 派生或保存；
- Upload Icon 的 `source_status`、`user_status` 恒为 `alive`（DDL 分支约束），`original_name = display_name`；
- 不对 `(library_id, original_name, content_hash)` 设置唯一约束；内容相同或名称相同均不能触发自动归并；
- 正常同步更新同一对象时保留 `icon_id` 并更新 `content_hash`；
- 增设 `UNIQUE(icon_id, library_id)`，供 `icon_location`、`icon_ignore` 和 `icon_sync_conflict` 的复合外键同库归属；
- 删除 Git Library 级联删除其 Icon；用户删除单个 Git Icon 仅更新 `user_status`。

### 11.4 icon_location

| 字段 | 约束与含义 |
|---|---|
| `library_id` | 非空；与 `local_path` 共同构成主键。 |
| `local_path` | 非空；Icon 实际资源相对所属资源根的路径。 |
| `icon_id` | 非空；与 `library_id` 通过复合外键关联同一 Library 的 Icon。 |
| `source_path` | Git 为非空的标准化远端相对路径；Upload 为 `NULL`。 |
| `source_blob_id` | Git 为非空的 Git Blob ID；Upload 为 `NULL`。 |

关键约束：

- 主键为 `(library_id, local_path)`；同一位置只能归属一个 Icon；
- Git Location 对 `(library_id, source_path)` 施加唯一约束；
- 另设 `UNIQUE(icon_id, library_id, source_path)` 与 `UNIQUE(icon_id, library_id, source_path, source_blob_id)`，作为 Ignore 与冲突的复合外键父键；
- Upload 分支约束：`source_path`、`source_blob_id` 为 `NULL`，`local_path` 不含 `/` 且不为 `.`、`..`；
- 部分唯一索引 `icon_location_upload_one_per_icon`（`WHERE library_id='upload'`）保证一个 Upload Icon 只有一个 Location；
- `icon_location` 以 `(icon_id, library_id)` 复合外键关联 `icon`，保证 Location 不能跨 Library 归属；
- 正常 Git 同步更新同一路径的当前对象时，更新该 Location 的 `source_blob_id`；用户保留旧版本而忽略新 Blob 时，不得覆盖旧 Location 的 Blob。
- 全局单 Location：一个 Icon Object 只有一条 Location，由业务层保证、不设数据库强制（见 6.4）。

路径迁移：

- 既有路径仍存在时，保持同一条 Location；同路径新 Blob 是常规内容更新；
- 既有路径消失，且恰有一个新路径位于同一 Library、完整文件名和格式相同、`source_blob_id` 完全相同，判定为一对一路径迁移：原地更新该 Location 的 `source_path` 与 `local_path`，保留 `icon_id`；
- 既有路径消失但新路径不满足上述条件时，旧路径按来源删除处理，新路径作为新 Icon Object；
- 存在多个旧路径与多个候选新路径无法唯一对应时，不猜测迁移关系，交由用户决定。

### 11.5 icon_ignore

只适用于 Git Library；记录用户已经确认的稳定意图。

| 字段 | 约束与含义 |
|---|---|
| `library_id` | 非空，所属 Git Library。 |
| `source_path` | 非空，标准化远端相对路径。 |
| `source_blob_id` | 非空，用户当前选择忽略的远端文件的 Git Blob ID。 |
| `icon_id` | 非空，被删除或保留的既有 Icon Object。 |
| `reason` | 非空，仅为 `user_deleted` 或 `preserve_source_deleted`。 |
| `created_at` | 非空，UTC Unix 秒级时间。 |

- 每条 Ignore 的唯一键为 `(library_id, source_path)`；`source_blob_id` 是匹配条件而不是单独唯一键；
- 以 `(icon_id, library_id, source_path)` 三字段外键指向 `icon_location` 的同名唯一键，`ON UPDATE CASCADE ON DELETE CASCADE`；
- 删除 Library 时级联清理其全部 Ignore。

### 11.6 icon_sync_conflict

只适用于 Git Library；记录尚未由用户选择的路径复用冲突。

| 字段 | 约束与含义 |
|---|---|
| `id` | SQLite 整数主键，仅供内部管理，不作为对外 ID。 |
| `library_id` | 非空，所属 Git Library。 |
| `source_path` | 非空，发生冲突的标准化远端相对路径。 |
| `existing_icon_id` | 非空，当前占用该路径的既有 Icon Object。 |
| `existing_source_blob_id` | 非空，既有 Location 的 Blob ID。 |
| `remote_blob_id` | 非空，当前远端文件的 Blob ID。 |
| `kind` | 非空，仅为 `reused_after_user_deleted` 或 `reused_after_preserve`。 |
| `remote_revision` | 非空，观察到冲突的远端 Commit SHA。 |
| `detected_at` | 非空，首次发现时间，UTC Unix 秒。 |
| `last_seen_at` | 非空，最近一次仍发现冲突的时间，UTC Unix 秒。 |

- 每个开放冲突的唯一键为 `(library_id, source_path)`，且 `remote_blob_id` 必须不同于 `existing_source_blob_id`（CHECK）；
- 以 `(existing_icon_id, library_id, source_path, existing_source_blob_id)` 四字段外键指向 `icon_location` 的同名唯一键，`ON UPDATE CASCADE ON DELETE CASCADE`；
- 冲突未解决前，既有 Icon Object 不可被绕过冲突直接删除；远端同一路径的 Blob 在未解决期间继续变化时，更新 `remote_blob_id`、`remote_revision` 与 `last_seen_at`，保留原 `detected_at`。

### 11.7 sync_record

| 字段 | 约束与含义 |
|---|---|
| `id` | SQLite 整数主键（不使用 AUTOINCREMENT），仅供内部管理。 |
| `library_id` | 非空，所属 Git Library（触发器拒绝 Upload）。 |
| `trigger` | 非空，仅为 `manual` 或 `auto`。 |
| `status` | 非空，仅为 `success`、`failed`、`cancelled` 或 `conflict`。 |
| `started_at` | 非空，UTC Unix 秒。 |
| `finished_at` | 非空，UTC Unix 秒。 |
| `observed_remote_revision` | 实际观察到的远端 Commit SHA；成功取得远端版本前失败或取消时为 `NULL`。 |
| `added_count`、`modified_count`、`deleted_count` | 非空、默认 0、不得为负；只统计本次已经成功发布的实际变更。 |
| `error_summary` | `success` 时为 `NULL`；其余终态保存用户可理解的摘要。 |

- 终态记录插入后完全禁止 `UPDATE`（含无变化更新）；重试、再次同步和再次冲突均新增记录；
- `success` 与 `conflict` 必须已有实际观察到的远端 Revision；只有 `success` 可以有非零发布计数；
- `status=success` 包含远端 SHA 未变化但 `ls-remote` 查询成功的任务，此时三个计数均为 `0`；
- 保留数量裁剪按 `started_at DESC, id DESC` 保留最新 `sync_record_retention_limit` 条；新增终态记录与裁剪在同一事务内，裁剪失败则新增回滚；
- 仅 `success` 更新 `library.last_successful_sync_at`；只有成功发布实际内容变化时才更新 `library.last_remote_revision`。

### 11.8 sync_publish_journal

一次未完成文件发布的唯一持久化协调记录，是短期恢复状态，不是 `sync_record`，不得作为用户可见同步历史。

| 字段 | 约束与含义 |
|---|---|
| `id` | 整数主键；同时是 `<job_id>`，manifest 路径固定推导为 `/app/icons/.sync-publish/<id>/manifest.json`。 |
| `phase` | 非空，仅为 `preparing` 或 `publishing`。 |
| `operation_kind` | 非空，仅为 `initial` 或 `incremental`。 |
| `target_library_id` | 非空，`L_<8位小写十六进制>`；不设外键（首次同步时父行尚不存在）。 |
| `old_remote_revision` | `initial` 为 `NULL`；`incremental` 非空。 |
| `new_remote_revision` | 非空。 |
| `manifest_sha256` | `preparing` 为 `NULL`；`publishing` 非空（64 位小写十六进制）。 |
| `created_at` | 非空，UTC Unix 秒。 |

- 创建 Job 时先插入 `phase='preparing'`；此阶段严格禁止修改正式资源；写入并校验 `manifest.json` 后再以唯一允许的 `UPDATE` 切换为 `publishing`；
- 触发器拒绝任何其他 `UPDATE`；完成清理或回滚后可 `DELETE` 日志；
- 删除既有 Library 前若存在对应发布日志，触发器拒绝删除，业务入口必须先完成或恢复该 Job；
- manifest 只保存正式文件操作（`create` / `replace` / `remove`）与 `created_directories`，`live` 均相对 `/app/icons/`；恢复顺序按 8.5.3 执行。

### 11.9 settings

| 字段 | 约束与含义 |
|---|---|
| `id` | 主键，恒为 `1`。 |
| `sync_record_retention_limit` | 非空，默认 100，范围 10–1000。 |
| `notification_retention_limit` | 非空，默认 100，范围 10–100000；通知保留上限，新增通知后按此裁剪删除最早（见 7.7）。 |
| `auto_sync_interval_hours` | 非空，默认 24，范围 1–168。 |
| `max_concurrent_syncs` | 非空，默认 2，≥1。 |
| `default_copy_link_mode` | 非空，默认 `id`，仅为 `id` 或 `path`。 |
| `default_id_link_include_extension` | 非空，默认 0，仅为 0 或 1。 |
| `theme_mode` | 非空，默认 `system`，仅为 `system`、`dark` 或 `light`。 |
| `custom_copy_url` | 可空；自定义复制链接服务根地址，仅接受完整服务地址（http/https、可含端口，不含路径、参数或锚点），规范化后保存；`NULL` 或空表示未配置。 |

- 数据库初始化创建唯一 `id=1` 行；`BEFORE DELETE`、`BEFORE UPDATE OF id` 触发器保护该行；
- P1-08 已确认经 Schema 版本迁移追加可空列 `auth_password_hash`（密码单向哈希，`NULL` 表示未启用密码认证）；
- 自定义复制地址 `custom_copy_url` 同样经 Schema 版本迁移追加可空列，`NULL` 或空表示未配置（见 8.4.4）；
- 后续已确认的管理页设置通过版本迁移追加具名列，不引入键值表。

### 11.10 迁移引入的草案表

以下表经已冻结 Schema 的版本迁移引入，不改变 P0 v1 Schema：

`duplicate_ignore`（重复候选“保持独立”）：

| 字段 | 约束与含义 |
|---|---|
| `id` | 整数主键。 |
| `library_id` | 非空，所属 Git Library。 |
| `icon_id_a`、`icon_id_b` | 非空，候选对的两个 Icon。 |
| `content_hash` | 非空，候选双方共同的当前内容 Hash。 |
| `created_at` | 非空，UTC Unix 秒。 |

- 唯一键为 `(library_id, icon_id_a, icon_id_b)`；分别以 `(icon_id, library_id)` 复合外键关联 `icon`，级联删除；
- 下一次手动检查推导候选时，当前 `content_hash` 与忽略记录一致则继续忽略；不一致则记录失效并清理，候选重新出现。

`notification`（通知入口）：

| 字段 | 约束与含义 |
|---|---|
| `id` | 整数主键。 |
| `kind` | 非空，通知类型（如 `identity_file_error`）。 |
| `library_id` | 可空，关联 Library（不设外键，Library 删除后通知保留）。 |
| `library_name` | 可空，落库时的 Library 显示名称快照；Library 删除后仍可展示原始名称（见 7.7）。 |
| `ref_id` | 可空，关联引用 ID。 |
| `summary` | 非空，用户可读摘要。 |
| `created_at` | 非空，UTC Unix 秒。 |
| `read_at` | 可空，标记已读时间。 |
| `detail` | 可空，终态错误堆栈等补充详情。 |

- 通知不随 Library 删除级联清理（通知是已发生、不可改变的事实，见 7.7）；新增通知后按 `settings.notification_retention_limit` 裁剪，删除最早的通知。

### 11.11 索引

P0 最小索引集（三条非唯一访问索引 + 一条 Upload 完整性唯一索引）：

```text
icon (library_id, content_hash)                        单个 Library 的 Hash 重复检查；覆盖按 Library 读取
sync_record (library_id, started_at DESC)              Library 详情页同步历史倒序
library (last_sync_attempt_at) WHERE source_type='git' AND auto_sync_enabled=1   自动同步到期扫描
icon_location (icon_id) WHERE library_id='upload'      Upload 单 Location 完整性（UNIQUE 部分索引）
```

P1 分页索引（实现列表后建立）：

```text
icon (library_id, display_name COLLATE NOCASE, icon_id)   Upload/单 Library 筛选分页
icon (display_name COLLATE NOCASE, icon_id)               全部筛选分页
```

不为 `display_name`、`original_name`、`content_hash`、`source_blob_id` 或状态单独建立其他索引；重复检查严格以同一 Library 为边界。

---

## 12. ID 规则

ID 使用简短、直接可访问的随机标识，不建立重定向短链服务：

```text
Library ID: L_<8位小写十六进制>
Icon ID:    I_<8位小写十六进制>
```

示例：

```text
L_a13f9c42
I_82bd10ef
```

- 使用密码学安全随机源生成八位小写十六进制主体（`secrets.token_hex(4)`）；随机性只服务于唯一性，不构成访问认证；
- SQLite 对 ID 施加唯一约束；发生冲突时重新生成后再插入；
- 数据库存储和系统生成的链接一律采用规范小写；
- 对外 ID 路由匹配大小写不敏感：服务端先规范化为大写类型前缀和小写十六进制主体后查询，以便人工输入和外部系统使用；
- ID 链接可选扩展名：按 `original_name` 派生格式校验，不合法即视为不可用对象（默认 SVG）；
- 已彻底删除的 ID 不做永久保留，理论上允许未来重新生成；
- Library ID 只在首次同步成功时正式创建；Icon ID 只在实际文件存在后创建；对象正常修改不更换 ID。

---

## 13. 管理 API 与前端通信

页面路由与 API 是两套命名空间：页面路由是浏览器地址栏的 HTML；API 由页面 JS 调用，统一以 `/api/*` 前缀返回 JSON。外链 `/I_*`、`/u/*`、`/l/*` 是无认证的文件响应，不属于 API。

### 13.1 认证

```text
POST /api/auth/login
POST /api/auth/logout
GET  /api/auth/status
POST /api/settings/password   设置/修改/清除密码（首次引导页与设置页共用；密码不暴露为普通设置字段）
```

### 13.2 API 路径清单

```text
Libraries：
  GET    /api/libraries
  POST   /api/libraries/remote-dirs   读取远端仓库顶层目录（供添加/追加目录选择，见 8.1.1）
  POST   /api/libraries               预分配 Library 记录并启动首次同步；必填 sync_dirs（至少一个顶层目录，见 8.1.1）
  GET    /api/libraries/{id}
  PATCH  /api/libraries/{id}  仅改 auto_sync_enabled / display_name / add_dirs（`sync_status=pending` 不支持改名；add_dirs 追加同步目录，本轮不做移除）
  DELETE /api/libraries/{id}
  POST   /api/libraries/{id}/sync
  POST   /api/libraries/{id}/sync/cancel

Icons：
  GET    /api/icons          游标分页 + 搜索 + 筛选（参数编码见 13.7）
  PATCH  /api/icons/{id}     仅改 display_name
  DELETE /api/icons/{id}
  GET    /api/icons/{id}/thumbnail
  GET    /api/icons/{id}/source    原图字节，放大预览用

Upload：
  POST   /api/upload         multipart 批量上传（见 13.6）

查重（统一入口）：
  POST   /api/checks         { "target": "upload" } 或 { "target": "library", "library_id": "L_xxx" }

重复候选：
  POST   /api/duplicate-ignore          保持独立（写 duplicate_ignore 记录）
  DELETE /api/duplicate-ignore/{id}     撤销保持独立

待处理：
  GET    /api/pending
  POST   /api/pending/{id}/resolve

通知：
  GET    /api/notifications
  POST   /api/notifications/{id}/read

设置：
  GET    /api/settings
  PATCH  /api/settings       普通设置直接生效，不含密码

同步状态：
  GET    /api/sync/status    轮询机制见 13.4
```

### 13.3 待处理事项的标识（pending 中间层）

前端通过“事项 id + 动作”处理待处理事项，不接触业务细节：

- `GET /api/pending` 返回事项列表，每项带 `id`、`type` 与展示所需元数据；
- `POST /api/pending/{id}/resolve` 请求体只带 `action`；
- `id` 是服务端推导的稳定标识，不新增持久化表；resolve 时解码回源并校验：

```text
remote_deleted  →  id = remote_deleted:{icon_id}
conflict        →  id = conflict:{icon_sync_conflict.id}
identity        →  id = identity:{library_id}
```

- 远端先删实时推导；路径复用冲突使用既有 `icon_sync_conflict` 表；`icon_sync_conflict.id`（仅供内部管理）在此作为待处理事项的 API 动作标识是明确例外；身份文件异常（可重建）按识别扫描实时推导；
- 动作按类型限定：远端先删 = 保留 / 删除（`keep` / `delete`）；冲突 = 忽略新版本 / 接受新版本（`ignore_new` / `accept`）；身份文件异常 = 修复（`repair`，重建身份文件）；
- 新增待处理类型不改变接口形状。

### 13.4 同步状态推送

- 采用服务端推送（SSE），不使用短轮询：同步任务阶段发生“变化”时，服务端通过 `GET /api/sync/stream` 向订阅端推送一条事件，前端收到后刷新 Library 卡片；只在阶段变化时上报一次，不按固定间隔重复上报当前状态；
- 订阅建立 / 重连时，服务端先补发一次当前状态快照，之后仅推变化事件；无任务且无变化时仅发送心跳注释行，不产生周期性业务上报；
- `GET /api/sync/status` 保留，返回所有正在执行/排队的任务：`[{ library_id, phase, queued }]`；`phase` 取值：`waiting`（等待中，即排队）、`resolving`（解析远端版本）、`cloning`（克隆仓库）、`parsing`（分析变化）、`downloading`（下载并校验图标）、`publishing`（发布落盘），终态为 `done` / `failed` / `cancelled`；
- 终态不依赖推送实时性：完成 / 失败 / 取消 / 冲突详情从 `sync_record` 读取；
- 推送事件负载仅含任务键（统一为 `library_id`，预分配后所有同步任务均绑定 Library 行）、`phase`、`queued`，不含业务数据；SSE 端点按现有页面认证语义保护。

### 13.5 错误返回结构

管理 API 错误统一为 JSON 错误体：

```json
{ "error": { "code": "conflict_name_exists", "message": "存在同名图标", "details": {} } }
```

- `code` 为机器可读英文标识，前端据此分支处理；`message` 为用户可读中文提示；`details` 可选，携带可处理数据（如同名文件列表、待处理事项标识）；
- HTTP 状态码语义：
  - `400`：参数或校验错误（含未知筛选值、格式/数量超限中的校验类错误）；
  - `401`：未认证（`/api/*` 一律返回 `401` JSON，不重定向）；
  - `404`：资源不存在（Library、Icon、通知等）；
  - `409`：业务冲突（仓库已存在、同源显示名称重名、同名覆盖需确认、批内同名）；
  - `413`：单文件超 10 MB；
  - `503`：数据库不可用等核心故障；
- 不使用 `422`，校验类错误统一并入 `400`；
- 内部异常不向客户端泄露细节：错误体不含堆栈、内部路径、SQL 或实现细节；未分类内部异常返回泛化提示，细节只写容器日志；
- 外链错误行为遵循 8.4.3，不属于本错误体范围。

### 13.6 文件上传方式

见 8.2.1。要点：

- `POST /api/upload`（multipart），字段 `files`（多个文件）+ 可选 `confirm_overwrite=true`（仅单文件覆盖场景使用）；
- 批量上传以文件夹为单位，只读最外层（不递归子目录），最多 100 个文件，超过警告并整批拒绝；
- 服务端校验顺序：同名预检（批内同名 / 与已有图标同名）→ 格式/大小校验 → 提交阶段同名终检；
- 覆盖仅发生在单文件场景；批内同名永远拒绝整批；没有确认标记的同名覆盖一律拒绝，服务端不提供绕过路径；
- 成功响应返回 `[{ icon_id, display_name, overwritten }]`。

### 13.7 GET /api/icons 请求参数与分页

分页：主机制为「页码 + 动态 offset」——`page` 页码与 `page_size` 共同定位第 N 页（`LIMIT ? OFFSET (N-1)*page_size`）；页大小随窗口宽度动态计算，窗口 `resize` 时由浏览器事件触发重新定位，不做轮询监测。兼容保留游标参数 `after_display_name` + `after_icon_id`（明文标准 URL 编码，不用 base64 封装），与 `page` 互斥（同时传入返回 `400`），供既有调用使用。

请求参数：

- `page`：正整数页码，缺省 None（游标模式）；`page` 与 `after_*` 互斥；非法取值（0 / 负数 / 非整数）→ `400`；
- `page_size`：整数，前端按列数公式计算；服务端硬限 `LIMIT <= 180`，缺省 60，超限截断不报错；
- `source`：`all` / `upload` / `{library_id}`；普通搜索固定 `all`，不继承当前浏览筛选；
- `q`：搜索词，缺省或空 = 全部浏览；
- `fields`：`display_name` / `original_name` / `both`，缺省 `display_name`；仅在 `q` 非空时生效；
- `formats`：逗号分隔多选（如 `svg,png`），缺省不限；多选内部 OR；
- 未知 `source` / `fields` / `formats` 取值 → `400`。

响应结构：

```json
{
  "items": [
    {
      "icon_id": "I_82bd10ef",
      "display_name": "docker",
      "original_name": "docker.svg",
      "library_id": null,
      "format": "svg",
      "thumbnail_url": "...",
      "source_status": "alive",
      "user_status": "alive",
      "source_path": "brands/docker.svg"
    }
  ],
  "next_cursor": { "after_display_name": "...", "after_icon_id": "..." },
  "total_count": 2847
}
```

- `source_path` 为该 Location 的上游来源路径（Git 图标；路径链接 `/l/` 使用），Upload 图标为 `null`（路径链接 `/u/` 使用 `original_name`）；
- `thumbnail_url` 为受保护的管理 API 端点；
- `total_count` 为当前筛选条件下的总图标数（含全部页），前端据此计算总页数 `max(1, ceil(total_count / page_size))`；
- `next_cursor` 游标模式使用，`page` 模式同样返回（取本页最后一项），`null` 表示无更多页。

---

## 14. 非功能需求

### 14.1 轻量性

- SQLite 作为核心索引数据库；
- 不引入复杂分布式组件；
- 不为当前需求建设插件系统和工作流引擎；
- 后台任务数量受并发限制。

### 14.2 数据规模

目标支持：

- 单个 Library 数千至上万图标；
- 多 Library 累计数万图标；
- 管理页面不能依赖每次全盘扫描文件系统。

### 14.3 一致性

- 数据库作为管理索引和对象关系的主要依据；
- 外链请求使用数据库精确查询；
- 文件不存在时返回默认图标并生成异常；
- 不在请求阶段尝试自动修复文件结构。

### 14.4 可恢复性

- 同步使用临时目录 + 发布日志/备份清单，失败不得破坏上一份正式资源；
- 核心数据库失败时停止开放管理页面；
- 普通文件异常交由用户处理；
- 当前不提供回收站和对象历史版本。

### 14.5 用户体验

- 同步状态必须清晰可见；
- 错误提示应包含原因摘要与建议；
- 普通操作直接执行；
- 危险操作二次确认；
- 不为简单设置增加无意义确认弹窗；
- 管理页面受访问保护，外链保持无认证可直接引用。

### 14.6 运行时与依赖版本

- 容器基础镜像固定为 `python:3.14-slim`（官方 Python 3.14 最新稳定线），镜像内安装 `libcairo2` 供 SVG 栅格化（cairosvg）使用；
- Python 依赖锁定实现时的最新稳定版本（Flask、Pillow、cairosvg），升级随 Python/Debian 与依赖的版本周期评审后统一进行；
- 不承诺兼容旧基础镜像或旧容器；旧架构遗留的基础镜像（如 `python:3.9-slim`）不保留、不迁移。

---

## 15. MVP 验收摘要

MVP 至少满足：

1. 成功添加并首次同步一个远程 Library（含 partial clone、身份文件与首个 `sync_record`）；
2. Library 首次同步失败时不留下正式脏数据；
3. 上传与批量上传符合 8.2 限制（格式、大小、数量、同名覆盖与二次确认）；
4. 图标管理页按 8.3 完成浏览、搜索、分页、复制链接、放大与删除；
5. 管理页面访问保护符合 7.1（密码设置、登录、未认证行为）；
6. 外链 ID 链接与路径链接符合 8.4（含默认 SVG、缓存与 ETag）；
7. 同步状态展示、后台执行、取消与发布恢复符合 8.5；
8. 状态与删除冲突、Ignore 与路径复用冲突符合 8.6；
9. 重复候选与查重统一入口符合 8.7；
10. 待处理入口与通知入口符合 8.8（含 identity file 修复）；
11. 数据库 Schema 与迁移符合 11 章；
12. 在数千至数万图标规模下满足 14.2 的性能目标。
