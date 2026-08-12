# Icon Repository 实施任务清单 v1.0

> 定位：本清单是从现有代码（`hd-icons/` 旧实现）到 PRD v2.0 新架构基线的落地路线，不是验收清单。完成标准 = 逐项通过 `docs/PRD/Icon_Repository_MVP验收标准_v2.0.md`。
> 原则：新架构从零落地，不读取旧 JSON、旧目录、旧数据库或旧同步状态；旧代码仅作快速参考。每个开发批次内，若旧代码存在可直接提取复用的部分，在该批次内提取并注明来源，不重新思考或生成；不在批次内单独设立“提取代码”任务。
> 前置事项：旧代码整套归档（批次 0）后，后续批次从归档位置读取参考。

---

## 批次 0：旧代码归档与项目基线

对应 PRD：无（前置整理）

- [x] 将现有 `hd-icons/` 整套旧实现归档（默认移至 `docs/历史参考/旧代码归档/`，保留 Git 历史；归档位置以执行时确认为准，后续批次“旧代码可提取点”路径均按该默认位置引用）；
- [x] 确认归档后工作树同步规则是否需要同步更新（AGENTS.md 同步白名单涉及 `hd-icons/**`，若目录结构变化需一并明确）；
- [x] 建立新架构代码骨架：新 `app.py` 入口、`icon_library/` 模块划分（`db/`、`icons/`、`libraries/`、`sync/`、`web/`、`api/`）、`requirements.txt`、Dockerfile 与 compose（参考旧构建文件的依赖与暴露端口方式，不沿用旧目录布局）；
- [x] 明确新架构运行目录：`/app/config/`（SQLite）与 `/app/icons/{upload,libraries,thumbnails,.sync-publish}`（PRD 9 章）；
- [x] 验证：新骨架在 Docker 中可启动、健康检查通过。

旧代码可提取点：

- 无代码提取（本批为归档与骨架）；仅参考旧 `Dockerfile`、`docker-compose.yml`、`requirements.txt` 的运行依赖清单与构建方式。

---

## 批次 1：配置与基础设施

对应 PRD：9 章文件系统结构、14 章非功能需求

- [x] 配置与路径模型：定义 `/app/config`、`/app/icons` 及子目录路径，与 SQLite 位置分离；
- [x] 日志与请求过滤：访问日志静默静态/外链高频路径，核心错误写入容器日志；
- [x] 应用工厂：统一创建应用、注册蓝图/路由、初始化数据库；
- [x] SQLite 连接管理：每个连接 `PRAGMA foreign_keys = ON` 并确认返回 `1`，无法启用时停止管理功能（PRD 11.1）；
- [x] 统一业务事务入口：Icon 创建/更新/删除、Location 维护、Library 变更走统一入口，保证“每个现存 Icon 至少一条 Location”的下限（PRD 6.4）；
- [x] 验证：配置单测、启动即初始化测试。

旧代码可提取点：

- `docs/历史参考/旧代码归档/icon_library/config.py`：`AppPaths` / `build_paths` 的路径建模方式，按 PRD 9 章调整目录；
- `docs/历史参考/旧代码归档/icon_library/bootstrap.py`：`create_app` 工厂与 `SuccessfulAssetRequestFilter` 请求过滤模式；
- `docs/历史参考/旧代码归档/icon_library/libraries/registry.py`：`save_json_atomic` 的 fsync + `os.replace` 原子写模式，供后续文件/清单写入参考（新架构数据主体为 SQLite，此模式仅用于文件类写入）。

---

## 批次 2：SQLite Schema 与迁移（数据层）

对应 PRD：11 章（全部表、约束、触发器、索引、迁移）

- [x] 编写 Schema v1 DDL：`library`、`settings`、`icon`、`icon_location`、`icon_ignore`、`icon_sync_conflict`、`sync_record`、`sync_publish_journal` 全部 P0 表、外键、唯一约束、CHECK、Upload 保护触发器（PRD 11.2–11.9）；
- [x] 按固定初始化顺序建表、触发器与索引，最后写入 `user_version=1`（PRD 11.1）；
- [x] 实现迁移框架：连续整数版本、每个迁移独立单事务、缺中间版本/跳版本/版本高于支持时明确失败并停止管理功能（PRD 11.1）；
- [x] 迁移引入草案表：`duplicate_ignore`、`notification`（PRD 11.10）；
- [x] 迁移追加 `settings.auth_password_hash` 可空列（PRD 11.9）；
- [x] P0 索引与 P1 分页索引按 11.11 建立；
- [x] 验证：Schema 单测（约束、触发器、upload 行保护、`sync_record` 终态禁 UPDATE、`sync_publish_journal` phase 流转）、迁移顺序测试。

旧代码可提取点：

- 无 SQLite 逻辑可提取（旧实现为 JSON 存储，整体不沿用）；仅参考 `registry.py` 的 `secrets` 随机 ID 用法（见批次 3）。

---

## 批次 3：ID、名称与路径规则

对应 PRD：6.3、10 章、12 章

- [x] ID 生成与校验：`L_<8 位小写十六进制>` / `I_<8 位小写十六进制>`，密码学安全随机源，冲突重生成，路由大小写不敏感、存储一律规范小写（PRD 12）；
- [x] `original_name` / `display_name` 规则：格式由最后一个扩展名派生，Upload 两名称恒相等（PRD 6.3、8.3.3）；
- [x] 路径规范化：统一相对路径标准，拒绝 `./`、`//`、`\\`、`../` 与绝对路径（PRD 10.2）；
- [x] 格式白名单：仅 SVG、PNG、JPG/JPEG、WebP、GIF、ICO、AVIF 七种（PRD 8.2.1、8.3.4）；
- [x] 验证：ID/路径/格式单测。

旧代码可提取点：

- `docs/历史参考/旧代码归档/icon_library/libraries/registry.py`：`secrets` 生成随机 ID 的用法，改造为 `L_` / `I_` 格式；
- `docs/历史参考/旧代码归档/icon_library/catalog/exclusions.py`：`normalize_relative_path` 路径校验思路，按 PRD 10.2 收紧（旧实现要求至少两级路径，需调整以支持扁平文件名与 Library 根级文件）；
- `docs/历史参考/旧代码归档/icon_library/catalog/metadata.py`：`is_image` / `IMAGE_EXTENSIONS` 扩展名判断方式，按七种格式收窄。

---

## 批次 4：Upload 与图标对象

对应 PRD：6.2、6.4、6.5、8.2、8.3.4

- [x] 上传接口 `POST /api/upload`（multipart，字段 `files` + 可选 `confirm_overwrite=true`），服务端校验顺序：格式/大小/内容校验 → 批内同名 → 与已有图标同名（PRD 8.2.1、13.6）；
- [x] 限制：单文件 10 MB（413）、单批 100 个、只读最外层不递归、超限整批拒绝；
- [x] 轻量内容校验：PNG/JPEG/WebP/GIF/ICO/AVIF 魔数、SVG XML 检查；
- [x] 同名处理：单文件 409 + 二次确认后覆盖（保留 `icon_id`/`local_path`/名称，更新 `content_hash` 重建缩略图）；批量同名整批拒绝；批内同名永远拒绝（PRD 8.2.1）；
- [x] Upload 图标创建：固定 `library_id=upload`、扁平 Location、两状态恒 `alive`、名称恒等（PRD 6.2、6.4）；
- [x] 删除 Upload 图标：二次确认后物理删除文件、缩略图、Icon、Location 及关联记录（PRD 8.2.3）；
- [x] 人工“检查 Upload 目录”对账：只读扫描、差异报告、确认后应用变更，不写 `sync_record`（PRD 8.2.4、8.7.3）；
- [x] 缩略图：全局 `/app/icons/thumbnails/{icon_id}.webp`、最大边 256、SVG 栅格化、GIF 首帧、ICO 最大尺寸；失败不阻断对象、占位图 + 低优先级重建（PRD 6.5）；
- [x] SVG 栅格化依赖：引入新依赖（如 `cairosvg`）实现 SVG 栅格化；旧代码无此能力（PIL 不支持 SVG），不作为提取点；
- [x] 验证：上传/覆盖/批量/删除/对账单测与 API 测试。

旧代码可提取点：

- `docs/历史参考/旧代码归档/icon_library/custom_icons/store.py`：`save_custom_icon` 的临时文件 + fsync + `os.replace` 写入模式与覆盖拒绝逻辑；
- `docs/历史参考/旧代码归档/icon_library/catalog/thumbnails.py`：`generate_thumbnail` 的 Pillow 缩略图流程，按 PRD 6.5 调整为 WebP/256/SVG 栅格化/GIF 首帧/ICO 最大尺寸；
- `docs/历史参考/旧代码归档/icon_library/catalog/metadata.py`：SVG 的 ElementTree 解析方式，用于 SVG 内容校验与尺寸读取参考；
- `docs/历史参考/旧代码归档/tests/support.py`：`png_bytes` / `write_icon` 测试夹具的图片构造方式。

---

## 批次 5：Git Library 添加与同步

对应 PRD：6.1、6.7、8.1、8.5、11.7、11.8

- [x] 添加 Library：仅公开 HTTPS Git 仓库、URL 规范化与唯一性、分支可选（缺省解析默认分支）、拒绝覆盖远端 identity file（PRD 8.1.1）；
- [x] 首次同步：临时目录 partial clone（`--bare --depth 1 --filter=blob:limit=1M`），成功后才生成 Library ID、identity file、数据库记录与首个 `success` `sync_record`；失败不留脏数据（PRD 8.1.1、8.5.2）；
- [x] 增量同步：`ls-remote` 无变化即结束，但仍写 `success` `sync_record`（三个计数为 0）并更新 `last_sync_attempt_at`（PRD 8.5.2、11.7）；变化后读取目录树生成同步计划，未变更/已忽略/匹配 Ignore 不下载（依赖批次 6 的 Ignore 匹配实现，若需并行先完成批次 6 的 Ignore 匹配基础）（PRD 8.5.2）；
- [x] 发布与恢复：`/app/icons/.sync-publish/<job_id>/` 的 `staged/`、`backup/`、`manifest.json`，文件替换/删除按备份清单执行，SQLite 单事务提交后清理；失败按 manifest 恢复；启动时先检查未清理发布日志（PRD 8.5.3、11.8）；
- [x] 读写锁：发布独占锁，外链与管理读取共享锁（PRD 8.5.3）；
- [x] 自动同步：全局间隔 `auto_sync_interval_hours`、每 Library `auto_sync_enabled`、`last_sync_attempt_at` 到期判断、并发上限与队列、手动优先（PRD 8.5.4、8.5.1）；
- [x] 预配置 HD-Icons：随应用提供预配置的 HD-Icons Library 来源，复用同一套 Library/同步/索引/外链机制，`auto_sync_enabled` 初始为 `0`、用户可显式开启（PRD 6.1、8.5.4）；
- [x] 取消：运行中二次确认 + 清理临时目录；队列中直接移除，不写 `sync_record` 且不修改 `last_sync_attempt_at`（PRD 8.5.5）；
- [x] 同步状态展示与轮询：阶段级状态、`GET /api/sync/status`、有任务才轮询（PRD 8.5.6、13.4）；
- [x] `sync_record` 终态写入与保留裁剪（PRD 6.7、11.7）；
- [x] 删除 Library：二次确认（含图标数量、无法恢复、链接失效提示），删除前存在未完成发布日志时拒绝删除，删除后级联清理 Library 数据、目录、Icon Object、Location、缩略图、Ignore、冲突、同步数据及其他从属关系；不计算链接引用次数（PRD 8.1.4）；
- [x] 不建立独立 `sync_log` 文件：同步历史只存数据库 `sync_record`，进程级诊断依赖容器日志（PRD 9 章）；
- [x] `.sync-publish/` 排除规则：不属于 Upload、Library 或缩略图资源根，扫描、身份发现、管理列表、路径链接与外链请求必须排除（PRD 8.5.3）；
- [x] 终态通知写入：同步失败/冲突终态写入 `notification`，供通知入口读取（PRD 8.8.2）；
- [x] 验证：本地 Git 仓库 fixture 的首次/增量/无变化/失败/取消集成测试，发布恢复故障注入测试。

旧代码可提取点：

- `docs/历史参考/旧代码归档/icon_library/libraries/upstream/sync.py`：`run_git_command`（subprocess + 超时 + 优雅终止）与 `git_environment`（代理环境传递）可直接提取；`user_sync_error` 的错误摘要映射思路可提取并按 PRD 13.5 错误体改造；
- `docs/历史参考/旧代码归档/icon_library/libraries/registry.py`：`generate_library_id` 的随机 ID 生成方式（并入批次 3 的 ID 工具，本批使用）；
- 旧代码没有 partial clone、发布清单、恢复机制，这些按 PRD 8.5 新写。

---

## 批次 6：状态、Ignore 与路径复用冲突

对应 PRD：8.6、11.5、11.6

> 实施前提：全局单 Location（见 `docs/issues/closed/决策记录-全局单Location.md` 与 PRD 6.4），本批不实现任何多 Location 语义。

- [x] `source_status` / `user_status` 四态组合处理与用户决定流转（PRD 8.6）；
- [x] 同一 Library 内同步与用户操作必须串行；对象初始双 `alive` 时基于最先发生的 `alive -> deleted` 转换处理，不额外保存“谁先删除”字段（PRD 8.6）；
- [x] Ignore：`(library_id, source_path)` 唯一键、`source_blob_id` 匹配条件、`user_deleted` / `preserve_source_deleted` 两原因（PRD 6.6、8.6）；
- [x] 路径复用冲突：已有 Ignore + 同路径不同 Blob 才构成冲突；同步停止、写入 `icon_sync_conflict`；两类用户决定（忽略新版本 / 接受新版本）（PRD 8.6、11.6）；
- [x] 冲突未解决前禁止绕过删除既有 Icon；远端 Blob 继续变化时更新冲突字段（PRD 11.6）；
- [x] 验证：状态流转、Ignore 匹配、冲突发现与解决的单测。

旧代码可提取点：

- 旧代码无两状态模型与 Ignore 机制，整体新写；仅参考归档后 `icon_library/catalog/exclusions.py` 的匹配/存储思路（不沿用其语义）。

---

## 批次 7：重复候选与手动检查

对应 PRD：8.7、11.10（`duplicate_ignore`）

- [x] 重复候选推导：同一 Library 内文件名 + 格式 + `content_hash` 相同、`user_status='alive'`、排除 `duplicate_ignore`；不自动推导，由用户主动触发手动检查时实时推导（PRD 8.7.1）；
- [x] 候选动作：保持独立（写 `duplicate_ignore`，绑定双方共同 `content_hash`）/ 删除一个（按 8.6 语义）；无合并动作（PRD 8.7.1）；
- [x] 已保留入口：手动检查结果同时展示保持独立的组，可撤销（删除记录后该组回到候选）；任一图标被删除后记录随外键级联自动消失；任一方内容变化后记录失效并清理、候选重新出现（PRD 8.7.1、11.10）；
- [x] 手动检查统一入口 `POST /api/checks`：`target=upload`（批次 4 对账）与 `target=library`（重复候选推导），同步执行返回结果（PRD 8.7.3）；
- [x] 验证：候选推导、保持独立、已保留入口（查看/撤销/级联消失）、失效清理单测。

旧代码可提取点：

- 无直接对应；归档后 `icon_library/catalog/query.py` 的图标计数/检索思路可作参考（新架构以 SQLite 查询实现）。

---

## 批次 8：管理页面

对应 PRD：7 章、8.3、13 章

> 批次 8 补充（图标管理页联调前提）：`GET /api/icons` 列表与 `PATCH /api/icons/{id}` 改名（PRD 8.3.3、13.7）。

- [x] 图标列表 API `GET /api/icons`：游标分页 + 搜索 + 筛选（PRD 13.7）；
- [x] 改名 API `PATCH /api/icons/{id}`：仅改 `display_name`，同源重名 409（PRD 8.3.3）；
- [x] 框架页与常驻导航、子路由（`/login`、`/libraries`、`/libraries/{id}`、`/icons`、`/pending`、`/notifications`、`/settings`），根路径重定向（PRD 7.1、7.2）；
- [x] Libraries 卡片页与详情页：卡片信息、立即同步/进入详情/删除、identity file 修复入口、同步历史倒序（PRD 7.3、7.4）；
- [x] 图标管理页：来源筛选（全部/Upload/各 Library，各 Library 筛选项按显示名称排序）、上传入口放在本页内、网格卡片（缩略图 + `display_name` + 来源）、游标分页、懒加载、右键菜单（三种复制 + 改名）、放大预览、删除（PRD 7.2、7.5、8.3）；
- [x] 改名：同源重名检查，存在相同 `display_name` 时拒绝生效（409）（PRD 8.3.3）；
- [x] 搜索：顶层固定 `display_name` 子串、显式提交；ID 不参与搜索；高级搜索来源/字段/格式多选，维度 AND、维度内 OR（PRD 8.3.5、13.7）；
- [x] 待处理页与通知页 UI：本批仅搭框架，行为与联调验证后置至批次 11 的 API 完成后执行；
- [x] 手动检查/重复候选与已保留入口 UI：对应页面提供触发入口与结果/已保留组展示（依赖批次 7 的 `POST /api/checks` 与 `duplicate_ignore` 读写），联调后置；
- [x] 设置页与主题快捷切换 UI（依赖批次 12）；卡片复制链接行为依赖批次 9 外链与批次 12 默认复制模式设置，联调后置；
- [x] 管理页访问保护在批次 10 接入：本批页面按未认证直开形态开发，登录跳转与 `/api/*` 401 处理后置；
- [x] 验证：Playwright 布局测试（宽屏布局）与关键交互测试。

旧代码可提取点：

- `docs/历史参考/旧代码归档/icon_library/templates/index.html`：旧单页布局与静态资源仅作视觉参考，不直接复用（新页面结构按 PRD 7 章重写）；
- `docs/历史参考/旧代码归档/tests/web/test_layout.cjs`：Playwright 布局测试基建可直接提取复用（沿用 AGENTS.md 指定的本机 Playwright 环境，不安装仓库内依赖）；
- `docs/历史参考/旧代码归档/tests/web/test_routes.py` / `test_visibility.py`：路由与可见性测试的组织方式可参考。

---

## 批次 9：外链访问

对应 PRD：8.4、12 章

- [x] ID 链接 `/{icon_id}` 与 `/{icon_id}.{extension}`、Upload 路径链接 `/u/{filename}`、Library 路径链接 `/l/{library_id}/{relative_path}`；identity file 不属于可访问图标路径（PRD 8.4.1、8.4.2）；
- [x] 内置默认 SVG 资产：创建并打包默认 SVG，供失败场景返回（HTTP 200、`image/svg+xml`、`Cache-Control: no-cache`）（PRD 8.4.3）；
- [x] 失败统一返回内建默认 SVG（200、`image/svg+xml`、`no-cache`）；核心故障 503 + `no-store`，不伪装默认图标（PRD 8.4.3）；
- [x] 缓存策略：`public, max-age=300`、`ETag: <content_hash>`、`If-None-Match` 304（PRD 8.4.5）；
- [x] 默认复制模式 `id` / `path` 与扩展名开关生效，右键菜单三种显式选择（PRD 8.4.4）；
- [x] 复制链接服务根地址来源：设置页“自定义复制地址”（`settings.custom_copy_url`）> 环境变量 `CUSTOM_URL` > 当前请求 Host；两者均只接受完整服务地址（PRD 8.4.4、11.9）；
- [x] 验证：外链路由、条件请求、默认 SVG、503 的集成测试。

旧代码可提取点：

- `docs/历史参考/旧代码归档/icon_library/catalog/assets.py`：`send_from_directory` 文件响应与响应头设置方式可参考；
- 旧代码无 ETag/304/默认 SVG 逻辑，按 PRD 8.4 新写。

---

## 批次 10：认证与访问保护

对应 PRD：7.1、13.1

- [x] 三态认证：未设置密码直开 / 已设置密码登录 / 外部认证不实现不占位（PRD 7.1）；
- [x] 密码设置引导页：仅全新数据卷首次启动显示一次、可跳过（PRD 7.1）；
- [x] 密码存储：`settings.auth_password_hash` 单向哈希、可空；设置/修改/清除 API（PRD 7.1、13.1）；
- [x] 会话：进程内内存带过期时间，重启失效；`/api/*` 未认证一律 401 JSON（PRD 7.1）；
- [x] 部署安全说明：管理端口不直接暴露公网、反代 TLS 提示写部署文档（PRD 7.1）；
- [x] 验证：认证全流程测试（引导页、登录、401、会话过期）。

旧代码可提取点：

- 旧代码无认证能力，整体新写；无提取项。

---

## 批次 11：待处理与通知、identity file 修复

对应 PRD：6.8、7.6、7.7、8.8、11.10（`notification`）

- [x] 待处理入口：两类事项（远端先删、路径复用冲突）推导与 `pending` 中间层 API（`GET /api/pending`、`POST /api/pending/{id}/resolve`）（PRD 7.6、13.3）；
- [x] 通知入口：同步失败/冲突终态、identity file 异常、核心异常；持久化 `notification`、已读管理、保留历史（PRD 7.7、8.8.2）；
- [x] identity file 修复：识别扫描、修复面板（只读目标路径 + 权威值 + 差异对比）、重建前提与异常分支、重复目录提示清理（PRD 8.8.3）；
- [x] 启动检查：数据库可用性、发布日志恢复、基础文件一致性；核心异常写入通知并停止开放管理页面（PRD 8.8.5）；
- [x] 验证：待处理动作、通知已读、identity file 修复各分支测试。

旧代码可提取点：

- 旧代码无待处理/通知机制，整体新写；identity file 概念来自 PRD，无旧实现可提取。

---

## 批次 12：设置与主题

对应 PRD：8.9、11.9

- [x] `settings` 读取/更新 API（范围与默认值校验：保留 10–1000、间隔 1–168、并发 ≥1、复制模式、扩展名开关、主题；`custom_copy_url` 可空、完整服务地址校验）（PRD 8.9、11.9、13.2）；
- [x] `custom_copy_url` 经 Schema 版本迁移追加可空列；`CUSTOM_URL` 环境变量读取与优先级处理（设置 > 环境变量 > 当前请求 Host）（PRD 8.4.4、11.9）；
- [x] 复制链接设置 UI 条件：默认复制模式为 `id` 时才显示 ID 链接扩展名开关，切换至 `path` 时隐藏但不清空该值（PRD 8.4.4）；
- [x] 主题：快捷入口仅临时切换 `dark`/`light`，设置页保存 `theme_mode` 时清除临时覆盖（PRD 8.9）；
- [x] 验证：设置 API 范围校验、主题行为测试。

旧代码可提取点：

- `docs/历史参考/旧代码归档/icon_library/settings/store.py` 与 `settings/routes.py`：设置读写与路由的组织方式可参考，存储后端改为 SQLite（不沿用 JSON 文件）。

---

## 批次 13：性能与规模验证

对应 PRD：14 章、11.11

- [x] 数千至数万图标 fixture 下验证游标分页与懒加载，不一次加载全部（PRD 14.2、8.3.5）；
- [x] 验证查询走索引（Library 筛选、分页、重复候选、自动同步扫描），无全盘扫描（PRD 14.2、14.3、11.11）；
- [x] 验证同步并发上限与队列行为，不无限占用资源（PRD 14.1）；
- [x] 验证外链请求为数据库精确查询，无文件系统全盘搜索（PRD 14.3）；
- [x] 验证：规模基准测试 + 索引 `EXPLAIN QUERY PLAN` 抽查。

旧代码可提取点：

- `docs/历史参考/旧代码归档/tests/upstream_sync/test_sync.py`：同步服务可注入性（依赖注入 + FakeThread）的测试组织方式可参考；
- 无其他提取项。

---

## 批次 14：整体验收

对应 PRD：15 章

- [x] 按 `docs/PRD/Icon_Repository_MVP验收标准_v2.0.md` 16 章逐项验收；
- [x] 按 PRD 13.2 API 路径清单逐项核对全部端点（Libraries、Icons、Upload、Checks、Pending、Notifications、Settings、Sync status、Auth）与认证/错误语义；
- [x] 全量回归：单测、API 测试、布局测试、Docker 部署验证；
- [x] 更新前情提要：记录决策状态、未决事项与下一步顺序（按 AGENTS.md 规则，不写易过期状态）。

旧代码可提取点：

- 无（验收阶段仅引用验收标准与测试基建）。

---

## 批次 15：链接上传与上传弹窗

对应 PRD：8.2.1.1、MVP 验收标准第 4 章

- [x] 上传入口改为弹窗：本地上传（虚线拖拽区 + 文件/文件夹选择 + 已选文件列表 + 上传按钮）与链接上传（URL + 保存名称 + “文件名”/“网站名称”快捷建议按钮 + 覆盖开关 + 下载并保存）两种模式；
- [x] 本地批量语义维持 PRD 8.2.1：以文件夹为单位、只读最外层、最多 100 个；补 `webkitdirectory` 文件夹选择；
- [x] 后端名称建议：`POST /api/upload/suggest-name`（JSON `{url, source}`），文件名 = URL 最后一段；网站名称 = 注册主域名 + 原扩展名（IP 时点转横线）；
- [x] 后端链接上传：`POST /api/upload/from-url`（JSON `{url, filename, overwrite}`），服务端下载 → 与本地同一校验链（格式/大小/内容 → 与已有图标同名）→ 登记 Upload；一次一个 URL；
- [x] SSRF 防护：仅 `http`/`https`、DNS 解析后禁止私网/环回/链路本地/保留地址、下载超时 15s、大小上限 10 MB；
- [x] 错误提示复用现有 toast 风格（下载失败/超时/内容不符）；
- [x] 验证：链接上传成功/覆盖/拒绝（SSRF、超时、超限、内容不符）后端测试 + 上传弹窗 Playwright 交互测试。

旧代码可提取点：

- `docs/历史参考/旧代码归档/icon_library/custom_icons/remote_import.py`：`validate_remote_url` 与 `suggested_icon_filename`（名称建议规则）；
- `docs/历史参考/旧代码归档/icon_library/static/js/import-url.js`：链接导入前端交互（建议值填入、下载流程）参考。

---

## 实施期补充决策

- **Docker 基础镜像与依赖版本（已冻结）**：运行时基础镜像固定为 `python:3.14-slim`（镜像内安装 `libcairo2` 供 SVG 栅格化）；Python 依赖锁定实现时的最新稳定版本；旧架构遗留基础镜像（`python:3.9-slim` 等）不保留。详见 PRD 14.6。
