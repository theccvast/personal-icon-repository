# Icon Repository MVP 验收标准 v2.0

> 本文档依据 `Icon_Repository_PRD_v2.0.md` 第 15 章 MVP 验收摘要展开，用于开发完成后的功能验收；未冻结的实现细节不列入。

---

## 1. Library 添加与首次同步（对应 PRD 15.1、15.2）

- [x] 添加时来源固定为公开 HTTPS Git 仓库地址，无需选择来源类型；不接受 `git://`、SSH URL 或 SCP 风格地址；
- [x] 分支可选：未填写时首次同步解析远端默认分支并持久化实际分支名；不支持 Tag 或固定 Commit；
- [x] 同一规范化仓库地址同时只能对应一个现存 Library，重复添加时提示已存在；
- [x] 远端仓库根目录已有保留文件名 `ICON_REPOSITORY_LIBRARY_IDENTITY.json` 时拒绝添加，不覆盖远端文件；
- [x] 首次同步在容器内部临时目录执行，使用 partial clone（`--bare --depth 1 --filter=blob:limit=1M`），只下载需要纳入 Library 的图标文件；
- [x] 不支持 partial clone filter（`blob:limit`）的公开 Git 服务返回明确的不支持错误，不退回完整 clone；
- [x] 首次同步成功后才生成正式 Library ID、identity file、数据库记录与首个 `success` `sync_record`；
- [x] 首次同步失败不留下正式 Library 记录、正式目录或脏数据；
- [x] Library 根目录直接承载远端目录结构，不建立额外 `icons/` 子目录；
- [x] Library 根目录存在 identity file，可识别 Library ID、原始名称与规范化来源地址；
- [x] 图标文件存在后才生成 Icon ID；每个图标建立 Hash、显示名称、Location 和缩略图。

## 2. Libraries 卡片页面（PRD 7.3、8.1.2）

- [x] 所有 Git Library 以卡片展示；Upload 不作为普通 Library 卡片展示；
- [x] 卡片展示显示名称、来源类型、当前同步状态、上次同步时间和自动同步开关状态；
- [x] 同步中明确显示“正在同步”，再次点击立即同步不创建第二个任务；
- [x] 自动队列中的任务被手动点击提升为手动任务并立即启动；
- [x] 卡片提供立即同步、进入详情、删除等必要操作；
- [x] identity file 异常时卡片对应条目提供修复入口；
- [x] 点击卡片可进入 Library 详情页。

## 3. Library 详情页（PRD 7.4）

- [x] 展示原始名称、显示名称与 Library ID；
- [x] 展示来源类型与完整来源地址；
- [x] 展示自动同步设置；
- [x] 展示上次同步尝试时间与上次成功时间；
- [x] 提供同步记录入口，按时间倒序展示最近 N 条 `sync_record`；
- [x] 提供立即同步与删除 Library 入口。

## 4. Upload（PRD 8.2、6.2、6.4）

- [x] 支持 7 种格式：SVG、PNG、JPG/JPEG、WebP、GIF、ICO、AVIF；格式由 `original_name` 最后一个扩展名转小写派生；
- [x] 上传执行轻量内容校验，内容与扩展名明显不符时拒绝；
- [x] 单文件最大 10 MB，超限拒绝（413）；单批最多 100 个文件，超限整批拒绝；
- [x] 批量上传以文件夹为单位，只读最外层、不递归子目录；
- [x] 服务端先做同名预检（批内同名 / 与已有图标同名，不读取文件内容），再做格式/大小校验，提交阶段保留同名终检；
- [x] 单文件与已有图标同名：返回 `409` + 同名列表，二次确认后带 `confirm_overwrite=true` 重发覆盖（保留 `icon_id`、`local_path`、`original_name`、`display_name`，更新 `content_hash` 并重建缩略图）；
- [x] 批量上传与已有图标同名：整批拒绝并返回重名文件列表（`409`），不提供批量覆盖；
- [x] 批内同名永远拒绝整批，即使带确认标记也不接受；没有确认标记的同名覆盖一律拒绝；
- [x] 成功响应返回 `[{ icon_id, display_name, overwritten }]`；
- [x] Upload 图标保存在扁平目录，拥有一个扁平 Location（`local_path` 仅为文件名，`source_path`、`source_blob_id` 为 `NULL`）；
- [x] Upload 图标使用固定 `library_id=upload`，不生成 `L_<id>`；`source_status`、`user_status` 恒为 `alive`；
- [x] 缩略图生成失败不阻止图标对象建立；
- [x] 删除 Upload 图标需二次确认；确认后物理删除文件、缩略图、Icon Object、Location 及关联记录；
- [x] 提供唯一人工“检查 Upload 目录”入口：只读扫描、报告差异、用户确认后应用可处理变更；不写 `sync_record`。
- [x] 上传入口为弹窗，提供本地上传（点击选择 / 拖拽 / 文件夹选择，维持“以文件夹为单位、只读最外层、最多 100 个”）与链接上传两种模式；
- [x] 链接上传：输入 `http`/`https` URL 可下载并登记为 Upload 图标；保存名称支持“文件名”“网站名称”快捷建议（文件名 = URL 最后一段；网站名称 = 主域名 + 扩展名）与自定义输入；
- [x] 链接上传安全边界：仅接受 `http`/`https`；DNS 解析后禁止私网/环回/链路本地/保留地址；下载超时 15 秒；大小上限 10 MB；不校验内容与扩展名是否一致；
- [x] 链接上传同名覆盖语义与本地单文件一致（`409` + `confirm_overwrite=true` 覆盖）；一次一个 URL，不批量。

## 5. 图标管理页面（PRD 7.5、8.3）

- [x] 提供“全部”、“Upload”与各 Git Library 筛选；Library 筛选项按显示名称排序；
- [x] 图标以网格卡片展示缩略图、展示名称（`display_name`）与所属来源；游标分页加载，缩略图进入视口后懒加载；
- [x] 卡片常驻操作只有“删除”与“放大”，其余操作归入右键菜单；
- [x] 点击卡片复制 `settings` 指定默认链接并给出成功反馈；放大为只读原图预览弹层，不建立详情页；
- [x] 右键菜单提供三种复制（无扩展名 ID 链接、带扩展名 ID 链接、路径链接）与修改显示名称；
- [x] 删除 Git 图标为逻辑删除（`user_status=deleted`），删除本地文件与缩略图，保留 Icon 与 Location，并写入 Ignore；
- [x] 远端先删（`source_status=deleted`、`user_status=alive`）图标的保留/删除处理由待处理入口承载，不出现在卡片；
- [x] 卡片不展示完整数据库字段、Hash、全部 Location 或内部调试信息；
- [x] 修改显示名称无需二次确认，但同一 `library_id` 内已存在相同 `display_name` 时拒绝生效（返回 `409`）；Upload 两个名称恒相等；
- [x] 分页：响应式页大小 `min(180, max(60, 网格列数×12))`，服务端硬性 `LIMIT <= 180`；
- [x] 游标承载上一页最后一项的 `display_name` 与 `icon_id`，不同屏幕尺寸翻页不重不漏；
- [x] 默认且唯一排序为 `display_name COLLATE NOCASE ASC, icon_id ASC`；
- [x] 顶层搜索固定在全部 Icon Object 的 `display_name` 中匹配，不因当前浏览筛选收窄；显式提交，空词点击等于清除；
- [x] 高级搜索可指定来源范围、匹配字段（`display_name` / `original_name` / `both`）与格式多选；维度之间 AND、维度内 OR；未知取值返回 `400`。

## 6. 外链访问（PRD 8.4、12 章）

- [x] `/{icon_id}` 与 `/{icon_id}.{extension}` 返回实际图标字节，不返回缩略图；
- [x] Upload 路径链接 `/u/{filename}` 直接映射扁平目录；Library 路径链接 `/l/{library_id}/{relative_path}` 按 Location 定位实际文件；
- [x] 两种路径格式不可互换；identity file 不属于可访问路径；
- [x] ID 不存在、Library 已删除、路径不存在、记录存在但文件丢失时统一返回内建默认 SVG（HTTP 200、`image/svg+xml`、`Cache-Control: no-cache`）；
- [x] 请求阶段不全盘扫描文件系统、不做路径猜测或自动修复；
- [x] SQLite 不可用或核心故障返回 HTTP 503 + `Cache-Control: no-store`，不伪装为默认图标；
- [x] 正常响应带 `Cache-Control: public, max-age=300` 与 `ETag: <content_hash>`；`If-None-Match` 匹配时返回 `304`；
- [x] 默认复制模式 `id` / `path` 与 ID 链接扩展名开关按设置生效；右键菜单始终提供三种显式选择且不继承默认模式；
- [x] 复制链接服务根地址按优先级生效：设置页“自定义复制地址” > 环境变量 `CUSTOM_URL` > 当前请求 Host；两者均只接受完整服务地址（PRD 8.4.4）；
- [x] 对外 ID 路由匹配大小写不敏感；数据库存储与系统生成链接一律规范小写。

## 7. 同步机制（PRD 8.5）

- [x] 同一个 Library 同时最多一个任务（任务锁串行）；多个 Library 受 `max_concurrent_syncs` 限制，超出进入队列；
- [x] 手动同步优先于尚未开始的自动任务，且不占用并发名额；
- [x] 增量流程：先 `git ls-remote` 查询 SHA，无变化结束任务；有变化才在临时目录建 bare + `blob:limit=1M` 仓库并生成同步计划；
- [x] 未变更、已明确忽略或匹配 Ignore 规则的文件不下载文件内容；
- [x] 正式发布通过 `/app/icons/.sync-publish/<job_id>/` 暂存/备份 + manifest 执行，数据库事务提交成功后才清理；
- [x] 文件替换或数据库提交失败时按 manifest 从 `backup/` 原位恢复；恢复失败则停止该 Library 并报告核心异常；
- [x] 容器启动先检查未清理发布日志并恢复，再开放受影响 Library 的管理或外链读取；
- [x] 发布期间受影响 Library 的读取入口与发布共用读写锁；
- [x] 自动同步按 `auto_sync_interval_hours`（1–168，默认 24）与 `last_sync_attempt_at` 到期判断；每个 Library 独立 `auto_sync_enabled` 开关；
- [x] 手动添加并首次同步成功的 Library 初始 `auto_sync_enabled=1`；预配置 HD-Icons 初始为 `0`；
- [x] 取消运行中同步需二次确认；取消后清理临时目录、不破坏上一份正式资源；队列中任务取消无需确认、不写 `sync_record`；
- [x] 前端在存在运行/排队任务时每 2 秒轮询 `GET /api/sync/status`，无运行中任务时不轮询；终态详情从 `sync_record` 读取；
- [x] `sync_record` 只持久化已到达终态的任务，终态记录不可修改；默认保留最近 100 条。

## 8. 状态、Ignore 与路径复用冲突（PRD 8.6）

- [x] Library 图标保存 `source_status` 与 `user_status`（仅 `alive` / `deleted`）；Upload 两个状态恒为 `alive`；
- [x] 远端删除但用户保留（`deleted` / `alive`）时不自动删除，进入待处理入口等待用户决定；
- [x] 用户明确删除（`alive` / `deleted`）的 Library 图标不会在下一次同步自动恢复；
- [x] 双方均删除（`deleted` / `deleted`）后可以彻底清理对象；
- [x] 用户删除 Git 图标：写 `user_deleted` Ignore，清空本地文件与缩略图，保留 Icon 与 Location；
- [x] 用户对远端删除选择保留：写 `preserve_source_deleted` Ignore；选择不保留：物理删除对象及全部关联记录；
- [x] Ignore 唯一键为 `(library_id, source_path)`，`source_blob_id` 是匹配条件；每条只记录一条当前用户意图；
- [x] 已有 Ignore 且远端同路径同 Blob：`preserve` 恢复 `source_status=alive` 并删除 Ignore；`user_deleted` 继续跳过、不自动恢复；
- [x] 已有 Ignore 且远端同路径不同 Blob：写入路径复用冲突，本次同步在下载 Blob 与发布任何资源前停止；
- [x] 开放冲突只提供两类决定：忽略新版本（更新 Ignore 为当前 `remote_blob_id`）/ 接受新版本（删除既有对象、释放路径、分配新 Icon ID）；
- [x] 冲突未解决前既有 Icon Object 不可被绕过冲突直接删除；远端同路径 Blob 继续变化时更新 `remote_blob_id` 与 `last_seen_at`，保留原 `detected_at`。

## 9. 重复检查与查重（PRD 8.7、11.4）

- [x] 重复检查严格按来源边界执行：Git Library 以单个 Library 为边界，Upload 以整个 Upload 为边界，不跨来源混合；
- [x] 候选定义：同一 Library 内完整文件名、格式、`content_hash` 三项均相同，且只针对 `user_status='alive'` 对象实时推导，不新增候选表；
- [x] Upload 候选定义：同一 Upload 内 `content_hash` 相同、格式相同、文件名不同，且 `user_status='alive'`；每组选择一个保留并删除其余，不提供“保持独立”；
- [x] 候选不自动产生，由用户主动触发“查重”时实时推导并直接返回结果，不进待处理入口；
- [x] 保持独立写入 `duplicate_ignore`（绑定共同 `content_hash`），后续检查不再提示；任一方内容变化后记录失效并清理、候选重新出现；
- [x] 已保留入口：查重结果可查看当前保持独立的组并撤销；任一图标删除后记录随外键级联自动消失；
- [x] 提供唯一“查重”入口 `POST /api/checks`，`target` 指定 `upload` 或 `library`；同步执行并直接返回结果，不创建后台任务；
- [x] Location 始终依附 Icon Object 且只能归属同一 `library_id`；主键为 `(library_id, local_path)`；
- [x] 一对一正确路径迁移（旧路径消失且恰有一个新路径完整文件名、格式、Blob 相同）原地更新 Location 并保留 `icon_id`；不满足条件的新路径作为新 Icon Object。

## 10. 待处理与通知、identity file 修复（PRD 7.6、7.7、8.8）

- [x] 待处理入口只承载可操作事项：远端先删未决定、路径复用冲突；处理后条目自动消失，不做已读/忽略/清除/历史；
- [x] 通知入口只承载已发生、不可改变的事实：同步失败/冲突终态、identity file 异常、核心异常；支持已读/未读管理并保留历史可回看；
- [x] 两个入口分离，不设单一混合入口；
- [x] identity file 异常（缺失、损坏、不匹配、重复）由识别扫描产生，不自动猜测修复；通知中心不提供修复按钮；
- [x] 修复入口在 libraries 列表对应条目：只读展示目标路径与将写入的数据库权威值，不匹配场景展示差异对比，用户核对确认后以权威值重建；
- [x] 识别依据与路径都不可用（目录不存在）时不提供重建并抛异常，提示期望目录路径；用户恢复目录路径后重新识别；
- [x] 重复异常：多个目录匹配同一 Library 身份时仅提示用户手动清理多余目录，不判定正本；
- [x] 修复成功后不自动修改通知状态，由用户自行标记已读；
- [x] 用户直接移动、改名或删除文件后，系统只比较、报告差异并提供处理入口，不自动合并/恢复/删除/承担责任；
- [x] 容器启动：初始化 SQLite → 检查核心可用性（含未清理发布日志恢复）→ 基础文件一致性检查；核心异常不开放管理页面并写入容器日志。

## 11. 管理访问保护（PRD 7.1、7.2）

- [x] 未设置密码：管理页无认证直开，全新数据卷首次启动进入前显示一次密码设置引导页，可跳过；跳过或重启后不再自动出现；
- [x] 已设置密码：进入管理页需登录；会话为进程内内存带过期时间，容器重启后失效；
- [x] `/api/*` 未认证一律返回 `401` JSON，不重定向、不回跳登录页；
- [x] 设置页可补设、修改或清除密码；清除后回到无认证直开状态；
- [x] 密码仅存单向哈希（`auth_password_hash` 可空列），不存明文；密码来源唯一为设置页写入；
- [x] 管理页路由（`/login`、`/libraries`、`/icons`、`/pending`、`/notifications`、`/settings`）与外链路由空间隔离；根路径未认证重定向到 `/login`，已认证重定向默认落地页 `/icons`。

## 12. 设置（PRD 8.9、11.9）

- [x] 普通设置直接生效，不弹二次确认；
- [x] 七列设置范围与默认值正确：`sync_record_retention_limit` 10–1000 默认 100；`auto_sync_interval_hours` 1–168 默认 24；`max_concurrent_syncs` ≥1 默认 2；`default_copy_link_mode` id/path 默认 id；`default_id_link_include_extension` 默认关；`theme_mode` system/dark/light 默认 system；`custom_copy_url` 可空、仅接受完整服务地址、空表示未配置；
- [x] 主题快捷入口只在 `dark` / `light` 间临时切换当前页面显示，不修改持久化 `theme_mode`；刷新后恢复持久化偏好；
- [x] 设置页保存新 `theme_mode` 时立即清除临时覆盖；
- [x] 密码认证区与普通设置分离，不暴露为普通设置字段。

## 13. 删除与安全确认（PRD 8.1.4、14.5）

- [x] 删除 Library 需二次确认，确认内容至少包括：删除后无法恢复、全部图标被删除、ID/路径链接失效、大致图标数量；
- [x] 删除 Library 前若存在未完成发布日志，必须拒绝删除，先完成或恢复该发布；
- [x] 删除 Library 后清理 Library 数据、目录、Icon Object、Location、缩略图、Ignore、冲突、相关同步数据和其他从属关系；
- [x] 不计算哪些链接正在被使用，不维护链接引用次数；
- [x] 危险操作统一二次确认：删除图标、删除 Library、取消运行中同步、同名覆盖；
- [x] 普通操作直接执行，不为简单设置增加无意义确认弹窗；
- [x] 删除后原外链访问返回默认 SVG。

## 14. 管理 API 与前端通信（PRD 13 章）

- [x] API 统一以 `/api/*` 前缀返回 JSON；页面路由返回 HTML；外链为无认证文件响应；
- [x] 错误体统一 `{ "error": { "code", "message", "details" } }`：`code` 机器可读、`message` 中文、`details` 可携带可处理数据；
- [x] HTTP 状态码语义正确：`400` 参数/校验、`401` 未认证、`404` 不存在、`409` 业务冲突（含同名覆盖与同源显示名称重名）、`413` 单文件超限、`503` 核心故障；不使用 `422`；
- [x] 错误体不含堆栈、内部路径、SQL 或实现细节；未分类内部异常返回泛化提示，细节只写容器日志；
- [x] 待处理事项经 pending 中间层：`GET /api/pending` 返回 `id`/`type` 与展示元数据；`POST /api/pending/{id}/resolve` 请求体只带 `action`；
- [x] `GET /api/icons` 游标参数 `after_display_name` + `after_icon_id` 明文 URL 编码；`page_size`/`source`/`q`/`fields`/`formats` 参数与取值符合 13.7，未知取值返回 `400`；
- [x] 上传为 `POST /api/upload`（multipart），字段 `files` + 可选 `confirm_overwrite=true`，仅单文件覆盖场景使用。

## 15. 数据库 Schema 与迁移（PRD 11 章）

- [x] 首个完整 Schema 为 `user_version=1`，一次性包含全部 P0 表、外键、唯一约束、索引与 Upload 保护触发器；
- [x] 初始化顺序固定：`library` → `settings`（唯一 `id=1` 行）→ `icon` → `icon_location` → `icon_ignore` → `icon_sync_conflict` → `sync_record` → `sync_publish_journal`，再创建触发器和索引，最后写入 `user_version=1`；
- [x] 每个连接创建后执行 `PRAGMA foreign_keys = ON` 并确认返回 `1`；无法启用时停止管理功能；
- [x] `library_id` 仅允许 `upload` 或 `L_<8 位小写十六进制>`；upload 特殊行受 CHECK 与 `BEFORE UPDATE` / `BEFORE DELETE` 触发器保护；
- [x] 规范化 `source_url` 与 `directory_name` 全局唯一；
- [x] `icon` 不保存 `format`、`thumbnail_path`、本地路径、来源路径或 Git Blob ID；Upload 分支约束两状态恒 `alive` 且 `original_name = display_name`；`UNIQUE(icon_id, library_id)` 供复合外键；
- [x] `icon_location` 主键 `(library_id, local_path)`；Git 对 `(library_id, source_path)` 唯一；Upload 分支约束与单 Location 部分唯一索引；
- [x] `icon_ignore` 唯一键 `(library_id, source_path)`，`source_blob_id` 为匹配条件；复合外键级联；
- [x] `icon_sync_conflict` 唯一键 `(library_id, source_path)`，CHECK `remote_blob_id != existing_source_blob_id`；
- [x] `sync_record` 终态插入后完全禁止 `UPDATE`；`success` / `conflict` 必须已有 `observed_remote_revision`；只有 `success` 可以有非零发布计数；新增终态与保留裁剪在同一事务；
- [x] `sync_publish_journal`：`phase` 仅 `preparing` / `publishing`；`manifest_sha256` 在 `publishing` 非空；唯一允许的 `UPDATE` 是 `preparing → publishing`，触发器拒绝其他更新；Library 删除前存在发布日志时触发器拒绝；
- [x] `settings` 唯一 `id=1` 行受保护；`auth_password_hash` 经 Schema 版本迁移追加可空列；
- [x] P1 草案表 `duplicate_ignore`、`notification` 经版本迁移引入，不改变 P0 v1 Schema；
- [x] 索引集符合 11.11：P0 三条非唯一访问索引 + Upload 完整性唯一索引；P1 分页索引在实现列表后建立。

## 16. 性能与规模（PRD 14 章）

- [x] 管理页面不依赖每次全盘扫描文件系统；
- [x] 数千至数万图标下页面采用游标分页与懒加载，不一次加载全部、不持续累积旧卡片；
- [x] 外链请求使用数据库精确查询，不做全盘搜索；
- [x] 缩略图与原始图标分离加载，对外链接不返回缩略图；
- [x] 同步任务受并发上限约束，不会无限占用资源。
