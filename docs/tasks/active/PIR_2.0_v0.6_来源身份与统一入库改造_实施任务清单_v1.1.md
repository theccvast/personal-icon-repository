# PIR 2.0 v0.6 来源身份与统一入库改造实施任务清单 v1.1

> 唯一产品依据：[PRD v0.6](../../PRD2.0/Personal_Icon_Repository_2.0_PRD_v0.6_正式实现基线.md)
> 决策依据：[V1.14](../../PRD2.0/决策记录/决策记录_V1.14.md)
> 代码基线：dev 当前代码。状态：待实施；只有代码、测试和验收均通过才可勾选。

## 0. 范围与硬约束

本清单只处理 v0.6 相对现有实现的来源身份、统一入库和 Candidate 投影差异。已有 Provider、Search、Materialization、Local Publish、Homepage Safe Write 尽量复用，不重新实现。

明确不做：旧数据迁移；恢复 Library/Mirror/Sync；把 Upload 做成物理目录；通过 source_url/域名/文件名/MIME 推断来源；将 Candidate 写入 SQLite；改动混合输入层、触控尺寸或 UI 视觉规格；为未来扩展增加 PRD 未要求的字段、快照表或配置平台。

实施规则：每项先核对 PRD、V1.14、代码和测试；一次实施一个任务或明确依赖小批次；补自动测试；核心阶段通过相关测试与全量 pytest；自动测试连续失败三次即停止重复尝试并转定位；一个完整工作批次的所有文件统一一个 Commit。

## 1. 已核实的代码差异

| 文件/模块 | 当前代码事实 | v0.6 差异 |
|---|---|---|
| app/icon_library/schema.py | icon 表七字段且无 source_id；source 表仅 git/api/resolver，provider_type 必填 | icon 八字段、source_id 非空；Upload 无 Provider；Identity 与运行配置生命周期分离 |
| app/icon_library/source.py | source/config/enabled 同表；delete_source 物理删除；create_source 总生成新 ID | 保留 Source Identity；配置可移除；identity_key 唯一匹配并恢复原 ID |
| app/icon_library/api/sources.py | DELETE 物理删除；POST 不做身份恢复 | 改为移除配置、恢复身份、Upload 限制 |
| app/icon_library/api/icons.py | 标签从 source_url host 推导；筛选用 URL LIKE；保留 /api/libraries 兼容端点 | source_id 精确筛选；名称来自 Registry；删除旧兼容字段 |
| app/icon_library/publish/engine.py | create/overwrite 不写 source_id | Publish 必须写来源；overwrite 更新为新内容实际来源 |
| app/icon_library/materialize.py | save_candidate 调 Publish 未传来源 | Remote Candidate 按实际 Source ID 入库 |
| app/icon_library/candidates.py | Remote Candidate 有 source_id；Local Candidate 未附来源；candidate_to_dict 泄露 source_id/icon_id/fetch_locator | 内部上下文与前端展示投影分离 |
| app/icon_library/api/search.py | Resolve 响应含 fetch_locator | locator 仅留后端；前端只获得选择/提交所需数据 |
| app/icon_library/bootstrap.py | 只确保 Resolver；没有固定 Upload Identity | 幂等初始化 Upload Identity；内置身份与配置不混淆 |
| uploads 与 Browser 链路 | 需逐入口追踪 Publish 参数 | 本地上传/直接 URL 导入归 Upload；远端候选按最终选择来源归类 |
| static/js/icons.js、sources.js | 使用旧 library 字段及 URL 推断来源 | 改为 Source Registry 投影和 source_id 筛选 |

可复用：config.py 的 objects/thumbnails/.publish 桶；Candidate Group/TTL；按需 Materialization；Local Publish 文件事务；GitHub/API/Resolver Provider；Homepage Safe Write。只改必要接线。

## 2. Phase AA — Source Identity Registry 与 Provider Configuration

### AA-001 Source Registry Schema

涉及 schema.py、test_schema.py、test_source.py。

1. Source Identity 逻辑字段：source_id、name、source_type、provider_type 可空、identity_key、identity_locator、builtin。
2. Provider Configuration 逻辑字段：source_id、enabled、config/config_ref。可同表分列或独立表，但必须独立生命周期。
3. identity_key 唯一；Source ID 永久稳定；name 可编辑且不参与身份匹配。
4. Upload 不创建 Provider Configuration，provider_type 为空。
5. 不增加历史名称快照、审计表或通用配置平台。

验收：Fresh Schema 正确；Upload 无 Provider 可存在；identity_key 唯一；移除配置不删 Identity；外键检查通过；初始化幂等。

### AA-002 固定 Upload Source Identity

涉及 source.py、ids.py、bootstrap.py 及对应测试。

1. 定义固定 Upload Source ID，不得启动时随机生成。
2. 启动时幂等确保 Upload Identity 存在，不覆盖用户改名。
3. Upload 内置、不可删除/禁用、无 Provider、不参与 Search/Browse。
4. 普通 Source API 不允许创建第二个 Upload。

验收：多次启动只有一个固定 ID；删除/禁用被拒绝；Provider Dispatcher 不会调用 Upload。

### AA-003 Provider identity_key 规范化

涉及 source.py、providers.py、github_provider.py、api_providers.py、resolvers.py 和单测。

1. Git：规范化 repository_url + branch/ref；search_dirs 不参与身份键。
2. API：使用 Provider 声明的稳定服务/Catalog 身份；固定 Catalog 使用稳定 Provider 身份。
3. Resolver：规范化 Resolver 端点。
4. name 不参与身份键；相同 identity_key 恢复原 ID 和原 name；不同身份生成新 ID。
5. Git repository/ref、Resolver endpoint 等身份字段不得原地改指向；search_dirs 等可变搜索范围不改变身份。
6. 规范化规则必须按各 Provider 真实语义测试，不得擅自合并不同来源。

验收：三类 Provider 均有 identity_key 测试；同源重复添加不重复建 ID；改名不改变 ID；search_dirs 变化不改变 Git ID；不同仓库/ref/Resolver 端点不复用 ID。

### AA-004 配置启停、移除与恢复

涉及 source.py、api/sources.py、Source API 测试及 sources.js。

1. enabled=false 只暂停 Search/Browse，配置仍存在。
2. 移除配置只删除运行配置，保留 Identity、ID、name、identity_key、identity_locator、builtin。
3. 已保存 Icon 的 source_id 不变；相同 identity_key 重新添加恢复原 ID/name 并建立新配置。
4. name 编辑是独立操作；移除配置不清空名称。
5. 内置 Git/API/Resolver 遵守 PRD 不可删除约束；Upload 不可删除/禁用。
6. Browse 只允许存在且 enabled 的可浏览 Provider Configuration。

验收：移除后身份仍可查询、旧图标仍可显示来源名、不能 Search/Browse；重新添加恢复原 ID；不同身份创建新 ID。

## 3. Phase AB — Icon 八字段与统一 Publish 来源接线

### AB-001 icon.source_id

涉及 schema.py、test_schema.py、test_icon.py。

1. icon 增加 source_id TEXT NOT NULL，外键指向 Source Identity Registry。
2. 增加 source_id 索引；八字段严格对应 PRD，不增加 created_at、source_name 快照或 rename 字段。
3. 无旧数据迁移；开发数据库按无历史数据约束重建，不得从 source_url 猜来源。

验收：缺 source_id 或不存在的 Source ID 无法写入；Upload ID 可写；索引和其余七字段约束正确。

### AB-002 Local Publish create/overwrite

涉及 publish/engine.py、publish/__init__.py、journal.py、test_publish.py、test_local_publish_journal.py。

1. publish_create 必须接收 source_id，并在最终 SQLite 事务写入。
2. publish_overwrite 必须接收新内容实际 source_id，并在原 Icon ID 上更新 source_id/content_hash/source_url。
3. Rename、Trash、Restore 保留 source_id；Permanent Delete 不删除 Source Identity。
4. Journal 不保存来源分类快照；文件 Manifest/恢复语义保持原有可靠性。
5. 全仓盘点直接写 icon 的路径，禁止绕过 Publish。

验收：create 来源准确；overwrite 保持 Icon ID 但更新来源；rename/trash/restore 不改来源；崩溃注入覆盖 DB 提交边界。

### AB-003 Local Upload → Upload

涉及 uploads/upload.py、api/uploads.py、Publish 与上传测试。

1. 所有本地文件上传固定使用 Upload ID；拒绝客户端伪造 source_id。
2. 原图仍进入 Objects Bucket，不创建 upload 物理目录或 Library。
3. source_url=NULL。
4. 覆盖其他来源图标时，最终 source_id 更新为 Upload。

验收：创建、覆盖成功后来源正确；覆盖失败原文件/hash/source_id 不变；无孤立正式文件。

### AB-004 Direct URL Import → Upload

涉及 uploads/remote.py、uploads/common.py、api/uploads.py 与 URL Import 测试。

1. 用户直接 URL 导入归 Upload，而不是 Resolver；source_id=Upload ID。
2. source_url 记录实际最终 Fetch URL，遵守现有 Redirect 安全校验。
3. Direct URL Import 与 Local Upload 共用同一 Publish 规则。
4. 通过 Resolver 搜索得到的 Candidate 不适用本规则，保存时归实际 Resolver Source ID。

验收：Direct URL Import 来源为 Upload；source_url 正确；Resolver Candidate 来源不被误归 Upload。

### AB-005 Remote Candidate Save

涉及 candidates.py、materialize.py、publish/engine.py 与测试。

1. Candidate 后端上下文必须保留实际 Source Identity 关联。
2. Save 将 Candidate 实际 source_id 传入 Publish；不得按 fetch_locator host 临时推断。
3. Materialization 仍只生成临时资源，不创建正式 Icon。
4. Save 复用 Temporary Original，不二次 GET。
5. Local Candidate 保留原 Icon ID/source_id；Remote Overwrite 更新为所选 Candidate 来源。

验收：Git/API/Resolver 保存后 source_id 各自正确；Local Candidate 不复制对象；覆盖更新来源；无二次 GET。

## 4. Phase AC — Candidate 内部上下文与前端投影

### AC-001 Candidate 后端来源解析

涉及 candidates.py、dispatcher.py、providers.py、search/context.py 与测试。

1. Remote Candidate 在后端可还原真实 Source Identity；Local Candidate 从正式 Icon 读取 source_id。
2. Candidate ID 与 Source ID 完全独立；Candidate Group 不承担持久化来源登记职责。
3. Group 关闭/过期时释放临时上下文和资源。

验收：Local/Remote 均可在后端解析来源；不依赖 URL 推断；Candidate ID 不编码 Source ID。

### AC-002 Candidate Card 最小投影

涉及 candidates.py、materialize.py、api/search.py、api/browser.py 与 API 测试。

1. 卡片仅展示：图标预览、完整建议文件名、来源名称。
2. candidate_id 仅由前端内部持有，不显示为 UI 文本。
3. source_name 由后端从 Source Registry/真实候选上下文解析。
4. 卡片响应不得含 source_id、icon_id、fetch_locator、Provider 私有 config。
5. Local Candidate 保留已保存标识；不增加 Local/Remote 文本标签。
6. 建议文件名含扩展名，按物化后真实格式确定。
7. 默认卡片不增加规格/文件大小等信息。

验收：响应字段白名单测试；无内部 ID/locator 泄露；三项展示信息齐全；Local 标识正确；slug 文件名合法。

### AC-003 Resolve 与 Homepage 提交边界

涉及 api/search.py、api/browser.py、Homepage Adapter 与测试。

1. Resolve 由后端按 candidate_id 解析候选；fetch_locator 不返回扩展。
2. Remote Fetch/Save 只由 PIR 后端执行；扩展不能通过伪造 source_id 改变正式来源。
3. Homepage Adapter 只接收最终 Bookmark 数据与 Stable Icon URL。
4. candidate_id/source_id 不写入 bookmarks.yaml；既有 Final Recheck/Safe Write 不回退。

验收：扩展请求无法伪造来源；无 locator 泄露；YAML 无 Candidate/Source 内部字段；Homepage 既有测试通过。

## 5. Phase AD — Source API、图标筛选与管理 UI

### AD-001 Source API

涉及 api/sources.py、source.py、test_source.py、test_source_store.py。

1. GET 返回 Identity 展示信息及当前配置状态。
2. POST 先匹配 identity_key；相同来源恢复原 ID/name。
3. PATCH name 不改身份；PATCH enabled 只控制配置启停。
4. DELETE 移除配置而非物理删除 Identity。
5. Upload 不允许重复创建；无配置/禁用来源不得 Browse。

验收：创建、恢复、改名、禁用、移除、重加全流程 API 测试通过。

### AD-002 Local Icon API

涉及 api/icons.py、source.py、test_icons_api.py、test_search_api.py。

1. Icon 列表通过 source_id 查 Source.name。
2. 筛选直接 WHERE icon.source_id = ?。
3. 移除配置但仍被图标引用的来源仍可筛选。
4. 删除 URL host/LIKE 推断；不返回 library_id/library_name/source_path 等旧字段。
5. Upload 的本地上传与直接 URL 导入均显示 Upload 名称。

验收：相同 host 不会误混不同 Source；不同 host 但同一 Source 不会被拆分；移除配置后筛选仍有效。

### AD-003 管理 UI 接线

涉及 static/js/icons.js、sources.js、templates/icons.html、sources.html 及浏览器测试。

1. 图标卡片只展示后端 Source.name。
2. 筛选项来自 Source Registry，而不是仅来自当前 Provider Configuration。
3. Upload 显示为内置来源，不提供删除/禁用/Browse。
4. 配置移除后不显示可用 Browse/启停入口，但历史图标继续显示来源名。
5. 同源重加不产生重复来源项。
6. 只做数据接线，不改布局、卡片尺寸、触控尺寸、输入层或视觉规范。

验收：Upload 与远端来源操作不同；历史图标标签正确；筛选一致；宽窄屏既有 UI 不回退。

## 6. Phase AE — Bootstrap、旧模型清理与综合验收

### AE-001 Bootstrap

涉及 bootstrap.py、source.py、test_bootstrap.py（如无则新增）、test_health.py。

1. Schema 后幂等确保 Upload Identity。
2. 按 PRD 预置清单初始化内置 Git/API/Resolver Identity 与配置，不生成重复项，不覆盖用户改名。
3. 保留 Publish Recovery、Candidate Sweeper、Notification Writer、Trash Cleaner、Integrity Scanner 等必要启动逻辑。
4. 明确 App Factory 多次创建时 Worker 不重复泄漏。
5. Health 验证 SQLite；单个远端 Provider 下线不导致整体 503。

验收：多次启动不重复 seed；Upload 固定；名称不被重置；Worker 生命周期可测试。

### AE-002 删除旧兼容主链

涉及 api/icons.py、api/libraries.py（若存在）、api/sync.py（若存在）、duplicate_ignore、bootstrap.py、assets.py、static/js/*。

1. 删除 /api/libraries、/api/sync/*、duplicate_ignore 端点及旧 UI 调用，先确认无新主链依赖。
2. 删除 _source_label/_source_hosts 等 URL 来源推断。
3. 删除 /u/、/l/ 路由和日志白名单，前提是 Stable Icon URL 已覆盖正式使用。
4. 运行代码不得继续依赖 Library/Sync 业务模型；纯工具迁移后再删除旧模块。

验收：路由表无废弃端点；前端无旧端点调用；稳定 URL/Search/Provider/Homepage 不回退。

### AE-003 来源全链路测试

覆盖文件：test_schema.py、test_publish.py、test_upload_lifecycle.py、test_uploads_remote.py、test_candidates.py、test_search_api.py、test_source.py、test_icons_api.py、test_browser_api.py、test_homepage_adapter.py。

| 场景 | source_id | source_url |
|---|---|---|
| 本地上传 | Upload ID | NULL |
| 用户直接 URL 导入 | Upload ID | 最终 Fetch URL |
| Git Candidate 保存 | 实际 Git Source ID | 实际 Fetch URL |
| API Candidate 保存 | 实际 API Source ID | 实际 Fetch URL |
| Resolver Candidate 保存 | 实际 Resolver Source ID | 实际 Fetch URL |
| Local Candidate | 保留原值 | 保留原值 |
| Rename/Trash/Restore | 保留原值 | 保留原值 |
| Overwrite | 更新为新内容来源 | 新内容 URL 或 NULL |
| 移除配置 | Icon 引用不变 | 不变 |
| 同源重加 | 恢复原 Source ID | 不变 |

验收：每条路径有自动测试；外键有效；Candidate 投影不泄露；Publish Crash Recovery 与 Homepage Safe Write 回归通过。

### AE-004 全仓残留扫描与最终回归

1. 搜索所有 INSERT INTO icon / UPDATE icon，逐项确认受控写入边界。
2. 搜索 source_url 被用于来源分类、标签或筛选的代码并清除。
3. 搜索 Candidate API 序列化，确认无内部 ID/locator 泄露。
4. 搜索物理删除 Source Identity 的路径。
5. 搜索正式 Icon 创建调用，确认全部传 source_id。
6. 运行全量 pytest 与 API 路由检查；失败原因必须具体记录。
7. 记录测试数量、失败项、人工验收和未完成事项；单元测试通过不等于浏览器验收完成。

验收：无正式 Icon 缺 source_id；无 URL 推断来源；无 Source Identity 物理删除旁路；全量测试通过或剩余问题明确登记。

## 7. 实施依赖

AA-001 → AA-002 → AA-003 → AA-004 → AB-001 → AB-002 → AB-003/AB-004 → AC-001 → AB-005 → AC-002 → AC-003 → AD-001 → AD-002 → AD-003 → AE-001 → AE-002 → AE-003 → AE-004。

AB-003 与 AB-004 可在 AB-002 后并行；AB-005 必须等待 AB-002 与 AC-001。

## 8. Definition of Done

每项任务必须满足：实现符合 v0.6/V1.14；修改范围受控；新增成功/失败/边界测试；相关测试通过；无来源推断、空 source_id、重复 Identity 或 Candidate 泄露旁路；UI 冻结内容未被改动；记录实际修改文件和测试结果；未完成下游任务不勾选。

## 9. 审查结论

本轮最高优先级不是删除旧 Sync，而是先完成：Source Identity/Provider Configuration 生命周期分离、固定 Upload Identity、icon.source_id 非空、Publish 全入口来源接线、Candidate 最小投影。以上完成前，不得宣布 v0.6 已实现，也不得先行清理仍被主链复用的旧代码。
