# PIR 2.0 v0.6 来源身份与统一入库改造实施任务清单 v1.2

> **版本状态：** 执行中；A-001～A-004、B-001～B-007、C-001、D-001～D-007、E-001～E-005、F-001～F-003、G-001～G-002 已完成，下一项为 G-003。
>
> **替代关系：** v1.2 取代 v1.1 作为后续实施依据。v1.1 保留为历史审查稿，不覆盖、不删除。
>
> **跨版本执行顺序：** 本清单与 v1.0 的先后、合并和任务边界，以 [v0.6 跨版本统一实施路线图](./PIR_2.0_v0.6_跨版本统一实施路线图_v1.0.md) 为准。本清单只管理 v0.6 来源身份、统一入库、Candidate 来源与 Source API/UI 改造，不重复实施 v1.0 已有的基础模块。
>
> **产品依据：** [PRD v0.6](../../PRD2.0/Personal_Icon_Repository_2.0_PRD_v0.6_正式实现基线.md)
>
> **决策依据：** [决策记录 V1.14](../../PRD2.0/决策记录/决策记录_V1.14.md)
>
> **UI 依据：** [Web UI 统一设计与响应式适配草案 v0.1](../../issues/open/PIR_2.0_Web_UI_统一设计与响应式适配草案_v0.1.md)
>
> **代码基线：** dev 分支当前代码。文档中的历史提交 SHA 仅用于记录编写时的参考状态；每次实施前必须重新查询当前 HEAD 并复核工作树，不得将固定 SHA 当作长期代码基线。
>
> **基线测试：** 2026-12-11 GitHub Actions 全量 pytest：502 passed，19.77s。

> **当前阶段测试状态：** G-002 最新全量 CI 为 687 passed / 6 failed（[Run 48995502677](https://github.com/theccvast/personal-icon-repository/actions/runs/48995502677)）。与 G-001 的 685 passed / 6 failed 比较，G-002 新增的 2 项 Source Registry / 前端残留扫描测试全部通过，失败数量未增加。剩余 6 项仍为既有 Thumbnail 4 项、Notification 1 项与 Search 1 项，未由 G-002 引入；最终清理仍由 H-005 负责。
>
> **本清单性质：** 精确实施任务，不修改 PRD / V1.14 的产品规则；任务勾选必须以代码、测试和验收证据为准。

---

## 0. 实施总则

### 0.1 本次目标

本次只解决以下相互关联的问题：

1. Source Identity 成为长期存在、可被正式 Icon 引用的来源身份。
2. Provider Configuration 可以独立启停、移除和重新建立，不再决定 Source Identity 的生死。
3. 每个正式 Icon 必须引用一个真实 Source Identity。
4. 所有正式创建、覆盖和修复入口都把正确的 source_id 交给 Local Publish。
5. Candidate 在后端保留真实来源上下文，前端只获得 PRD 规定的最小展示投影。
6. Source Browse、Management UI、Browser Extension 使用相同 Candidate Materialization / Save 主链，不再各自保存 RawResult。
7. Browser Native / DOM / Manifest 图标线索按用户最终选择的资源路径正确归类。
8. 来源筛选和来源名称全部来自 Source Registry，不再从 source_url 推测。

### 0.2 明确不做

- 不迁移旧版 PIR 1.x 数据。
- 不为现有开发期 2.0 数据建立来源回填或猜测映射。
- 不创建 Unclassified Source，不允许正式 Icon 使用 NULL source_id。
- 不从 source_url、域名、文件名、MIME、Candidate ID 或显示名称推断 Source ID。
- 不新增 acquisition_method、source_name 快照、历史名称表、来源审计表。
- 第一版不拆出独立 Provider Configuration 数据表；采用现有 source 表承载逻辑分离。
- 不建设万能 Provider 配置平台，不开放任意 API Endpoint / Header / JSONPath / Script。
- 不让所有 Provider 都实现 Browse；只开放实际具备枚举能力的 Provider。
- 不把 Candidate / Candidate Group 写入 SQLite。
- 不重做 Search Engine、Soft Evaluation、Candidate TTL、Materialization、Bucket、Stable URL、Homepage Safe Write。
- 不重做 UI 视觉、布局、卡片尺寸、触控尺寸或响应式规格。
- 不删除旧 Sync / Library 包，不在本任务中清理 v1.0 Phase U / V / W 的全部遗留模块。
- 不把 Source Identity 改造成图标所有权或资产生命周期控制对象。

### 0.3 实施和提交规则

1. 实施前再次确认 dev HEAD；若 HEAD 已变化，先比较新增提交，不得直接覆盖他人改动。
2. 按下方依赖关系推进；允许同一阶段内明确标记的独立任务并行。
3. 一个完整、可审查的实施批次统一一个 Commit；禁止按文件、单个函数或单个操作拆成零散提交。
4. 每批先补测试，再实现；先运行对应专项测试，通过后再运行全量 pytest。
5. 自动测试连续失败三次，立即停止重复运行，转为定位失败原因、检查测试前提并手动验证；不得无意义地反复重跑。
6. 不因测试旧断言失败而保留违反 PRD v0.6 / V1.14 的旧行为；应更新过时测试并保留其原本要验证的业务边界。
7. 每个任务完成时记录实际修改文件、专项测试、全量测试和人工验收结果；未完成下游任务不得提前勾选。
8. 本清单未授权的架构重写、依赖替换和 UI 视觉改动一律不做。

---

## 1. 代码现状与本次改造边界

以下为 dev 基线已核实的代码事实。实施时如代码已变化，以最新代码重新核对，不得照抄旧行号。

| 模块 | 当前实现 | 本次必须改变的部分 |
|---|---|---|
| app/icon_library/schema.py | SCHEMA_VERSION=4；icon.source_id 为 NOT NULL 外键并建立索引；source 支持 upload / git / api / resolver，含 identity_key / identity_locator 与 Provider Configuration 状态约束 | 当前 Schema 已具备固定 Upload 身份、永久 Source Identity、可移除 Provider Configuration 与 Icon 来源外键；本批不修改 Schema |
| app/icon_library/source.py | Source Store 支持 identity_key 去重、身份恢复、名称独立修改、Provider Configuration 移除，并提供 ensure_builtin_sources 统一初始化入口 | C-001 已完成：逐条确保固定 Upload、三个 API 与三个 Resolver；保留既有 name / enabled / config，并将固定来源标记为 builtin |
| app/icon_library/ids.py | 普通 Source ID 使用 S_ + 8 位十六进制随机生成；UPLOAD_SOURCE_ID 固定为 S_00000000，随机生成器显式排除保留值 | 本批使用既有固定 Upload ID，不修改 ID 格式或生成策略 |
| app/icon_library/providers.py | Provider 已有 validate_config / identity_locator / search 契约，Browse 与 Materialize Locator 按能力可选；Source Store 统一计算身份键 | 本批直接复用既有 Provider 身份契约，不新增通用配置框架 |
| app/icon_library/github_provider.py | GitHub Provider 已使用规范化 repository_url + 明确 branch/ref 作为身份；search_dirs 为可变运行配置 | 本批不改 GitHub Provider 身份规则 |
| app/icon_library/api_providers.py | Iconify / Grida / Open Icon 已注册并声明各自固定 Catalog identity_locator；C-001 为三者分别创建内置 Source Identity | 本批只接入固定 Catalog，不开放任意 API Endpoint |
| app/icon_library/resolvers.py | Resolver 已将规范化 endpoint_template 作为身份定位字段，并禁止原地改变端点身份 | 本批复用现有 Resolver 身份规则，逐条初始化三个内置端点 |
| app/icon_library/bootstrap.py | C-001 后在 Schema 与 Provider 注册完成后调用 ensure_builtin_sources；在 Recovery / Writer / Worker 启动前完成 | 初始化失败直接阻止应用启动；不再吞掉 Upload Source 初始化错误 |
| app/icon_library/publish/engine.py | publish_create / publish_overwrite 不接收 source_id；SQL 不写来源身份 | D-001 / D-002 已完成：create 与 overwrite 均必填 source_id，并分别在正式事务写入；Repair 调用方接线留待 D-006，其他生产调用方按 D-003～D-005 处理 |
| app/icon_library/uploads/upload.py | 本地上传走 Publish，但未提供来源身份 | D-003 已完成：create / overwrite 均由服务端固定传入 UPLOAD_SOURCE_ID；source_url=NULL；Objects Bucket 不变；Git / API / Resolver 覆盖测试通过 |
| app/icon_library/uploads/remote.py | 用户直接 URL 导入走 Publish，记录实际最终 URL，但没有来源身份 | D-004 已完成：create / overwrite 固定传入 UPLOAD_SOURCE_ID；source_url 保留 asset.final_url；FetchContext 保持 EXPLICIT_USER_URL；重定向、覆盖及 API 归属测试通过 |
| app/icon_library/materialize.py | Remote Candidate 保存不传来源；投影没有 source_name；无扩展名 slug 的完整文件名主要在 Save 阶段推导 | D-005 已实施：Save 校验并使用 Candidate.source_id 传入 Publish；覆盖更新为新 Candidate 来源；source_name 投影仍待后续任务 |
| app/icon_library/search/local.py | Local Search 未查询 source_id | D-005 已实施：Local Search 从 icon.source_id 读取来源并传入 Candidate Group |
| app/icon_library/candidates.py | Remote Candidate 有 source_id；Local Candidate 未附来源；内部 Candidate 序列化含内部字段 | D-005 已实施：Remote Candidate 无 source_id 时跳过；Local Candidate 保留 icon.source_id；外部 API 仍只返回物化安全投影 |
| app/icon_library/api/search.py | candidate resolve 响应包含 fetch_locator；没有管理页 Candidate Save API | Resolve 不泄露内部定位；增加管理页 Save API 并复用现有保存函数 |
| app/icon_library/api/sources.py | Browse 直接返回 RawResult；没有检查来源配置是否存在、是否启用 | Browse 转入 Candidate Group / Materialization / Save 主链 |
| app/icon_library/api/browser.py | Browser Submit 已调用 materialize.save_candidate，再写 Homepage | 保持既有 Bookmark / Homepage 边界；补齐来源与 Browser Hint 归属 |
| app/icon_library/repair.py | 原来源恢复、上传替换、Candidate 修复、未知文件导入均调用 Publish，但未传来源 | 四条路径分别保留原来源、归 Upload 或归 Candidate 实际来源 |
| app/icon_library/api/icons.py | source label 由 source_url host 推导；筛选使用 source_url LIKE；仍注册 /api/libraries 兼容端点 | 使用 icon.source_id 精确筛选并关联 Source.name；迁移前端后删除该兼容端点 |
| app/icon_library/static/js/icons.js | 调用 /api/libraries；使用 library_id / library_name / source_path；生成旧 /u/、/l/ 链接 | 改用 Source Registry 与 Stable Icon ID；不再构造不存在的旧路径 |
| app/icon_library/static/js/sources.js | 来源删除按钮表达物理删除；没有 Source.name 改名；Browse 仅弹候选数量 | 改为配置移除语义、名称独立编辑、真实 Candidate Browse |
| browser-extension/popup/popup.js | 已收集 Browser Native / DOM / Manifest hints；Candidate 卡片显示 origin 而非 source_name | 让 Hint 真正进入可选择候选；显示 source_name；保持原有轻量发现规则 |
| app/icon_library/remote_fetch.py | 已有 BROWSER_AUTO_HINT 和 page_url 安全判断 | Materialization 必须正确传入该上下文与页面 URL |

### 1.1 继续保留的既有能力

- Local Publish Journal、Manifest、Crash Recovery、Single Writer。
- Candidate Group Store、TTL、分页、Materialization、Temporary Original 清理。
- GitHub / Iconify / Grida / Open Icon / URL Resolver Provider 的检索实现。
- source_url 在 Local Search 中用于域名相关性判断的现有用途。
- source_url 作为正式内容实际获取 URL 的事实记录。
- Homepage Adapter、Bookmark Preflight、Final Recheck、Safe Write。
- Browser Extension 现有 Browser Native 优先、DOM / Manifest 兜底和 URL 去重规则。

---

## 2. 固定实现决策

本节是 v1.2 为避免实现时反复选择而固定的工程约束；不得借此改变 PRD / V1.14 业务语义。

### 2.1 Source Identity 与 Provider Configuration 的物理结构

第一版继续使用一张 source 表，不新增 provider_configuration 表。

Source Identity 字段：

| 字段 | 约束与职责 |
|---|---|
| source_id | 永久主键；创建后不因改名、禁用、移除配置或重新添加而变化 |
| name | 当前显示名称；可独立修改，不参与 identity_key |
| source_type | upload / git / api / resolver |
| provider_type | Upload 为 NULL；远端来源保存具体 Provider 类型 |
| identity_key | NOT NULL、唯一；由规范化身份数据确定 |
| identity_locator | NOT NULL；保存可读、可恢复的规范化身份定位 JSON |
| builtin | 标记系统内置来源及其保护规则 |

Provider Configuration 字段：

| 字段 | 约束与职责 |
|---|---|
| enabled | 仅存在运行配置时为 0 / 1；配置移除后为 NULL |
| config | 仅存在运行配置时为 JSON；配置移除后为 NULL |

三种合法状态：

1. Upload：provider_type=NULL、enabled=NULL、config=NULL、builtin=1。
2. 已配置远端 Source：provider_type 非空、enabled 为 0/1、config 为有效 JSON（允许空对象）。
3. 已移除配置的远端 Source：provider_type 保留、enabled=NULL、config=NULL；Identity 其余字段完整保留。

不允许只把 enabled 改成 NULL 却留下运行 config，也不允许 config=NULL 但 enabled 仍为 0/1。

### 2.2 Source ID 与 identity_key

- Upload 固定 Source ID 使用 S_00000000。
- S_00000000 为保留值，随机 Source ID 生成器必须显式排除。
- 其他 Source ID 继续使用现有 S_ + 8 位十六进制随机格式。
- identity_key 使用规范化身份数据生成；建议由 source_type、provider_type、Provider 返回的规范化 identity_locator 组成 canonical JSON，再计算 SHA-256。
- identity_locator 保存规范化、可读的身份字段；不得只保存无法还原来源的摘要。
- name、enabled、builtin、search_dirs、普通运行参数不参与身份键。
- identity_key 唯一约束必须在 SQLite 层和 Source Store 层同时生效。
- 相同 identity_key 不得创建第二条 Source Identity。

### 2.3 Provider 身份字段

| 来源 | identity_locator 的核心内容 | 不参与身份匹配 |
|---|---|---|
| Upload | 固定系统身份 | URL、文件名、导入次数 |
| GitHub | 规范化 repository_url + 明确 branch/ref | search_dirs、name |
| Iconify | 固定 Iconify 服务 / Catalog 身份 | name、prefix/category 等运行筛选参数 |
| Grida | 固定 Grida 服务 / Catalog 身份 | name、普通运行参数 |
| Open Icon | 固定 Open Icon 服务 / Catalog 身份 | name、普通运行参数 |
| URL Resolver | 规范化 endpoint_template | name；其他字段只有在确属身份定位字段时才可纳入 |

Provider 必须提供一个最小身份定位方法，例如 identity_locator(normalized_config)，返回规范化身份字段。Source Store 统一负责 canonical JSON、identity_key 计算、唯一查询和持久化。

现有 immutable_config_keys 必须与 Provider 身份字段一致：

- GitHub：repository_url、branch。
- URL Resolver：endpoint_template。
- 固定 API Provider：身份由固定 Provider / Catalog 决定，不允许借 config 创建任意 API 身份。

Git 创建流程必须将 preflight 返回的默认 branch 显式写入 Source。缺少 branch 时，创建接口必须先取得明确默认分支或拒绝创建；不得将 branch=NULL 当作长期稳定身份。

### 2.4 内置 Source 初始化范围

启动时按 identity_key 分别确保：

1. Upload：固定 ID S_00000000，name 默认 Upload，无 Provider Configuration。
2. Iconify：一个固定 API Source，source_type=api，provider_type=iconify，builtin=true。
3. Grida Icons：一个固定 API Source，source_type=api，provider_type=grida，builtin=true。
4. Open Icon：一个固定 API Source，source_type=api，provider_type=open_icon，builtin=true。
5. 当前三个内置 Resolver：DuckDuckGo Icons、favicon.vip、bqb.cool，各自按 endpoint_template identity_key 独立确保。

三个 API Source 使用各自 Provider 的默认空配置；初始启用。它们是固定 Provider 的 Source 实例，不代表开放任意 API 配置平台。

不创建默认 Git Source；PRD 没有指定可作为默认内置 Git Source 的固定仓库。

初始化规则：

- 每个 identity_key 单独检查，不能因为已有一个 Resolver 就跳过其他 Resolver。
- 已存在的 Source ID、用户改过的 name、enabled 和现有 config 不得被启动初始化覆盖。
- 内置 Source 只在不存在时创建。
- Upload 初始化失败属于核心启动错误，不得静默启动一个无法正确归类正式图标的应用。
- 远端 Provider 临时不可访问不得导致其他 Provider 的初始化或整个应用 Health 失败。

### 2.5 Source 配置移除与重新添加

- 普通可移除远端 Source 的 DELETE API 语义改为移除 Provider Configuration。
- 数据库中保留 source_id、name、source_type、provider_type、identity_key、identity_locator、builtin。
- 配置移除后设置 enabled=NULL、config=NULL。
- 绝不 DELETE Source Identity，绝不级联删除 Icon，绝不把 Icon 改归 Upload。
- 重新添加相同 identity_key：恢复原 source_id、原 name，重新写入 Provider Configuration。
- 若同源已存在且配置仍有效，重复 POST 返回现有来源，不创建第二个身份、不静默覆盖用户当前配置。
- name 通过独立 PATCH 操作修改；恢复同源时不使用新提交的 name 覆盖原 name。
- 内置来源沿用 builtin 保护规则；Upload 永远不可删除、不可禁用、无 Browse。
- 被移除配置的 Source 仍可供历史 Icon 显示名称和筛选使用，但不能 Search / Browse / Fetch。

### 2.6 正式 Icon 与 Candidate 的来源规则

| 实际采用的资源 | 最终 source_id | source_url |
|---|---|---|
| 本地文件上传 | Upload ID | NULL |
| 用户直接提供 URL 导入 | Upload ID | 实际取得资源的最终 URL |
| Git Candidate | 实际 Git Source ID | 实际取得原文件的 URL |
| API Candidate | 实际 API Source ID | 实际取得原文件的 URL |
| Resolver Candidate | 实际 Resolver Source ID | 实际取得的最终资源 URL |
| Browser Native / 页面显式 Hint，用户选择后直接获取 | Upload ID | 实际取得资源的最终 URL |
| Browser Extension 中用户选择的 Git / API / Resolver Candidate | 对应实际 Source ID | 实际取得原文件的 URL |
| Local Candidate | 保留原 Icon 的 source_id | 保留原值 |
| 从原来源恢复原内容 | 保留原 Icon 的 source_id | 更新为本次实际取得的最终 URL |
| 上传文件替换 | Upload ID | NULL |
| 用 Remote Candidate 修复缺失图标 | Candidate 实际 source_id | Candidate 实际取得的 URL |
| 未知文件手动导入 | Upload ID | NULL |

Candidate ID、source_url、域名、文件名、MIME 和前端提交参数均不能代替后端真实来源上下文。

---

## 3. Phase A — Schema v4 与 Source Identity 数据模型

**阶段状态：** 已完成（A-001～A-004 均已按各自范围实现并提交；全量回归仍有明确的下游集成缺口，不能标记为整体回归通过）。

### A-001 升级正式 Fresh Schema 到 v4

**执行状态：** 已完成。  
**提交：** [b6d0fb79](https://github.com/theccvast/personal-icon-repository/commit/b6d0fb79aba13ae7fb44276abce7c1b61736e406)。  
**CI：** [Run 48822365414](https://github.com/theccvast/personal-icon-repository/actions/runs/48822365414) — 502 passed，成功。

**涉及文件：**
- app/icon_library/schema.py
- app/tests/test_schema.py

**实施：**
1. SCHEMA_VERSION 从 3 升级到 4。
2. 将 v4 作为当前 PIR 2.0 正式 Fresh Schema。
3. 不为 v1 / v2 / v3 开发期 Schema 编写自动数据迁移。
4. 已存在版本 1、2、3 的数据库明确报错，提示开发期数据目录需按当前正式 Schema 重新初始化。
5. 版本高于 4 同样明确拒绝。
6. 版本 4 重复初始化保持幂等。
7. 非空且 user_version=0 的数据库继续明确拒绝。
8. 删除已经不再适用的 v1→v3、v2→v3 迁移分支和旧 Source Schema 定义，避免新旧规则并存。

**禁止：**
- 不从旧 icon.source_url 推测 source_id。
- 不把旧 Icon 批量改归 Upload。
- 不静默 DROP 旧表。
- 不保留一个“看起来能启动”但 source_id 语义不完整的兼容模式。

**验收：**
- Fresh Schema 创建成功且 user_version=4。
- v4 重复初始化成功。
- v1/v2/v3 均明确拒绝，不发生数据改写。
- 非空未版本化数据库明确拒绝。
- 全量测试夹具从 Fresh Schema 建立。

### A-002 重建 source 表字段和约束

**执行状态：** 已完成（Source Schema 字段与约束）。  
**提交：** [d54de003](https://github.com/theccvast/personal-icon-repository/commit/d54de003078bcda3dfd30a27e09bc71070ae0d1f)。  
**CI：** [Run 48823807202](https://github.com/theccvast/personal-icon-repository/actions/runs/48823807202) — 496 passed / 33 failed；失败均来自旧 Source Store INSERT 尚未写入 identity_key / identity_locator，属于后续 B-001 接线缺口。Schema 专项测试通过。

**涉及文件：**
- app/icon_library/schema.py
- app/tests/test_source.py
- app/tests/test_schema.py

**实施：**
1. source_type CHECK 增加 upload。
2. provider_type 允许 NULL，但只允许 Upload 使用 NULL。
3. 增加 identity_key TEXT NOT NULL UNIQUE。
4. 增加 identity_locator TEXT NOT NULL，内容为有效 JSON 对象。
5. enabled 与 config 允许 NULL，以表达运行配置已移除。
6. 保留 source_id、name、source_type、provider_type、builtin。
7. 增加 CHECK 约束，分别验证 Upload、已配置远端 Source、已移除配置远端 Source 三种合法组合。
8. name 仍然 NOT NULL 且非空。
9. 不给 name 增加唯一约束；不同 Source 可以使用相同显示名称。
10. 不增加 source_name 快照、rename 字段、历史配置表或额外审计字段。

**验收：**
- Upload 可以在无 Provider Configuration 的情况下合法存在。
- Git/API/Resolver 已配置时必须有 provider_type、enabled 和 config。
- Git/API/Resolver 配置移除后，provider_type 与身份字段保留，enabled/config 同时为 NULL。
- 非法混合状态被 SQLite 拒绝。
- identity_key 重复被 SQLite 拒绝。

### A-003 增加 icon.source_id 外键和索引

**执行状态：** 已完成（Icon.source_id 外键、索引及八字段约束）。  
**提交：** [f64d578a](https://github.com/theccvast/personal-icon-repository/commit/f64d578a9b880857b311780d8c9a1fa22ec62d22)。  
**CI：** [Run 48825601267](https://github.com/theccvast/personal-icon-repository/actions/runs/48825601267) — 400 passed / 136 failed；失败来自旧 Source Store / Publish 写入路径尚未提供新必填字段。新增 Icon 外键专项测试通过。

**涉及文件：**
- app/icon_library/schema.py
- app/icon_library/db.py
- app/tests/test_icon.py
- app/tests/test_schema.py

**实施：**
1. icon 增加 source_id TEXT NOT NULL。
2. source_id 外键引用 source.source_id，使用 RESTRICT / NO ACTION 语义，禁止级联删除。
3. 增加 idx_icon_source_id 索引。
4. icon 八字段必须严格对应 PRD v0.6：icon_id、filename、content_hash、source_id、source_url、status、file_status、trashed_at。
5. 确认每个 SQLite 连接都启用 foreign_keys。
6. 保持现有 filename、content_hash、status、file_status、trashed_at 约束。
7. 不增加 source_name、acquisition_method、created_at 等字段。

**验收：**
- 缺少 source_id 的 Icon INSERT 失败。
- 引用不存在 Source ID 的 INSERT / UPDATE 失败。
- 引用 Upload ID 的 INSERT 成功。
- 删除仍被 Icon 引用的 Source Identity 失败。
- source_id 索引存在。
- PRD 八字段没有额外扩张。

### A-004 固定 Upload Source ID

**执行状态：** 已完成（固定 Upload Source ID 与随机生成排除规则）。  
**提交：** [23eaa762](https://github.com/theccvast/personal-icon-repository/commit/23eaa762cf606e81458dd0633a688b8117a27ab2)。  
**CI：** [Run 48826926678](https://github.com/theccvast/personal-icon-repository/actions/runs/48826926678) — 404 passed / 136 failed；与 A-003 的 136 项失败集合完全一致，没有新增失败；A-004 新增的 4 项测试通过。

**涉及文件：**
- app/icon_library/ids.py
- app/tests/test_ids.py

**实施：**
1. 定义固定 Upload Source ID：S_00000000。
2. 随机 Source ID 生成器显式排除该值。
3. 保持其他 Source ID 的现有格式和随机生成规则。
4. 不改变 Icon ID / 其他 ID 的生成逻辑。

**验收：**
- 固定 Upload ID 满足现有 Source ID 格式校验。
- 随机生成器在空集合及普通集合下均不会生成保留 ID。
- normalize_external_id 对固定 Upload ID 正常工作。

---

## 4. Phase B — Provider 身份规范化与 Source Store

**阶段状态：** 已完成（B-001～B-007 全部完成）。

### B-001 增加最小 Provider Identity 契约

**执行状态：** 已完成。
**提交：** [B-001 实施提交](https://github.com/theccvast/personal-icon-repository/commit/5cdddaa03e4d19cdceeeeeeebdf90ad1b19d1298)。
**专项测试：** `app/tests/test_source_store.py` 共 29 项测试全部通过，其中包含 10 项新增身份契约测试。
**全量 CI：** [Run 48831314685](https://github.com/theccvast/personal-icon-repository/actions/runs/48831314685) — 447 passed / 103 failed；剩余失败均属于尚未完成的 Publish / Repair 入库接线，不是 B-001 专项测试失败。
**实现说明：** Provider Identity 契约与 Source Store 哈希计算已接入。尚未迁移到显式 identity_locator 的既有 Provider 暂按 immutable_config_keys 或规范化 config 兼容取值；其最终身份字段由 B-002、B-003、B-004 分别收敛。

**涉及文件：**
- app/icon_library/providers.py
- app/icon_library/source.py
- app/tests/test_source_store.py

**实施：**
1. Provider 增加一个统一身份定位方法，输入已校验的 config，返回规范化 identity_locator。
2. Source Store 统一组合 source_type、provider_type、identity_locator 生成 identity_key。
3. canonical JSON 使用稳定键顺序和稳定编码；identity_key 使用 SHA-256。
4. identity_locator 原样保存在 Source Identity 中，供配置移除后识别同一来源。
5. Provider 的 immutable_config_keys 必须与身份定位字段一致。
6. 不新增通用 Provider Capability Matrix，不建设独立 Provider Registry 数据表。
7. Source Type 与 Provider Type 不匹配时拒绝创建。

**验收：**
- 同样的规范化身份输入在不同运行中生成完全相同 identity_key。
- 改变 name、enabled、search_dirs 不改变 identity_key。
- 改变真实来源定位字段会生成不同 identity_key。
- 不同 provider_type 即使 endpoint/name 相同也不能意外合并。

### B-002 GitHub Source Identity

**执行状态：** 已完成。
**代码提交：** [B-002 实施提交](https://github.com/theccvast/personal-icon-repository/commit/41d5d07bcd0a00739677fc7580d720da93844312)。
**CI 验收：** [Run 48834243610](https://github.com/theccvast/personal-icon-repository/actions/runs/48834243610) — 456 passed / 103 failed；B-002 专项测试通过，103 项失败集合与 B-001 阶段完全一致，没有新增失败。
**失败归属：** 102 项为尚未完成的 icon.source_id 下游写入接线，1 项为 Repair 未知文件导入路径；均为既有阶段性集成缺口，不归属 B-002。
**实现记录：**
- GitHub identity_locator 仅包含规范化 repository_url 与明确 branch。
- branch 缺失时创建请求返回 missing_branch；Preflight 不再用 main 兜底，搜索阶段也不再动态获取默认分支。
- 同一仓库、同一 branch 重复创建复用既有 Source ID；API 对复用结果返回 200。
- search_dirs 不参与身份计算，仍可通过配置更新；重复创建不会隐式覆盖已有名称或目录配置。
- 前端仓库地址变化后清除旧 Preflight 结果，创建前确认预检仓库与当前输入一致。

### B-003 三个固定 API Provider 身份

**执行状态：** 已完成。
**代码提交：** [B-003 实施提交](https://github.com/theccvast/personal-icon-repository/commit/9e3e4c4814e6e78f09ef971ed81704e043c64ed1)。
**CI 验收：** [Run 48945891061](https://github.com/theccvast/personal-icon-repository/actions/runs/48945891061) — 476 passed / 103 failed；本项新增的身份、配置限制及 Source Store 测试全部通过。与 B-002 阶段相比，103 项失败集合完全相同，没有新增失败。
**失败归属：** 既有 103 项下游集成缺口未变化：102 项涉及 icon.source_id 写入（其中包括既有 Candidate Materialization 测试），另 1 项涉及 Repair 未知文件导入路径；不归属 B-003。
**实现记录：**
- Iconify、Grida、Open Icon 分别使用固定 Catalog URL 作为 identity_locator；三个 provider_type 保持 iconify、grida、open_icon。
- 运行筛选配置不参与身份计算：Iconify 仅接受 prefix/category，Grida 仅接受 vendor，Open Icon 仅接受 category。
- 三个 Provider 均拒绝 api_url、base_url 等任意服务地址字段，不提供用户自定义 API URL。
- 明确固定第一版 API Provider 集合为三个，不增加第四个 Provider。
- Source Store 对 Provider 配置增加对象类型校验；现有 Search、RawResult、Remote Fetch、Materialization 主链未改动。
- 新增测试覆盖固定 Catalog、身份唯一、重复添加复用 Source ID、筛选参数更新不改变身份，以及拒绝自定义 API 地址。

### B-004 URL Resolver Source Identity

**执行状态：** 已完成。
**代码提交：** [B-004 实施提交](https://github.com/theccvast/personal-icon-repository/commit/ed036c0e6f255c6eb93127aa86b40537431481fc)。
**CI 验收：** [Run 48946915924](https://github.com/theccvast/personal-icon-repository/actions/runs/48946915924) — 482 passed / 103 failed；新增 6 项 Resolver 身份测试全部通过。与 B-003 验收时相比，103 项失败集合完全相同，没有新增或扩大的失败。
**失败归属：** 既有 103 项下游集成缺口未变化：102 项涉及 icon.source_id 写入（包含既有 Candidate Materialization 测试），另 1 项涉及 Repair 未知文件导入路径；不归属 B-004。
**实现记录：**
- Resolver 的 identity_locator 仅包含规范化 endpoint_template；source_type=resolver、provider_type=url_icon_resolver 保持不变。
- endpoint_template 规范化：去除首尾空白；scheme / hostname 转小写；国际化域名转为 IDNA；移除 HTTP/HTTPS 默认端口；空路径规范为 /；移除不参与 HTTP 请求的 fragment。
- 路径与 query 的大小写、参数顺序和编码保持原样，避免把语义可能不同的端点错误合并。
- endpoint_template 纳入 immutable_config_keys；通过现有 Source Store 通用更新逻辑阻止 Source ID 原地改指向，返回 immutable_source_identity。source.py 无需增加 Resolver 专用分支。
- input_mode / response_type 继续执行原有校验，作为运行配置而非身份字段；在端点不变时允许更新，不改变 identity_key。
- Source.name 不参与身份键；相同规范化端点即使以不同名称重复提交，也复用原 Source ID 且不覆盖已有名称。独立名称 PATCH 按 B-006 实施，本项不提前扩展。
- 保留现有管理页“添加 URL 解析器”及 POST /api/sources 通用入口，用户仍可自主添加多个不同端点的自定义 Resolver。
- 新增 6 项测试，覆盖端点规范化、运行参数排除、同端点复用 ID、不同端点独立 ID、端点不可变及运行参数可变；原有 LAN / URL 输入和响应类型测试继续通过。

### B-005 Source Store 创建与同源恢复

**执行状态：** 已完成。
**代码提交：** [B-005 实施提交](https://github.com/theccvast/personal-icon-repository/commit/fdca471832817d11a5bc47ed1256a943358ddfd1)。
**CI 验收：** [Run 48947581864](https://github.com/theccvast/personal-icon-repository/actions/runs/48947581864) — 485 passed / 103 failed；本项新增的 3 项测试全部通过，原有 Source Store 专项测试无失败。
**失败归属：** 与 B-004 验收时相比，103 项失败集合完全相同，没有新增或扩大的失败。剩余 103 项仍为已知下游集成缺口：102 项涉及 icon.source_id 写入，另 1 项涉及 Repair 未知文件导入路径；不归属 B-005。
**实现记录：**
- create_source 保留 Provider validate_config → identity_locator → identity_key 的校验与计算顺序。
- 新建仍通过 SQLite identity_key 唯一约束完成原子写入；并发唯一冲突后重新读取完整 Source Identity，不生成第二条记录。
- 冲突读取后核对 source_type、provider_type、identity_locator，避免仅凭摘要复用到不一致的身份记录。
- 已配置来源重复添加：返回原 Source ID、原 name、原 config 和原 enabled 状态；即使来源已禁用，也不会因重复 POST 而自动启用或覆盖运行配置。
- 已移除 Provider Configuration 的来源重新添加：复用原 Source ID 与 name，将本次校验后的 config 写回，并在同一 SQL UPDATE 中设置 enabled=1。
- 恢复过程不修改 builtin、identity_key、identity_locator、source_type 或 provider_type；恢复不是新建，return_created=false，现有 API 因而返回 HTTP 200。
- Schema 的合法状态由 CHECK 约束保证；若遇到 enabled/config 只有一个为 NULL 的异常混合状态，拒绝猜测修复并返回 source_configuration_invalid。
- 新增 3 项测试：移除配置后恢复、不同 identity_key 创建不同 Source ID、两个并发请求创建同一身份只保留一条记录；同时扩展重复添加测试，确认 disabled 状态与原 config 均不被覆盖。
- B-006 的配置移除 API 尚未实施；恢复测试通过直接写入 Schema 已定义的配置移除状态验证 B-005，不提前修改 DELETE / PATCH API。

### B-006 Source.name 独立修改与 Provider Configuration 移除

**执行状态：** 已完成。
**代码提交：** [B-006 实施提交](https://github.com/theccvast/personal-icon-repository/commit/a8a0e4b6b3970f1c0a4b9fc5634498b1b9300a9b)。
**CI 验收：** [Run 48949076303](https://github.com/theccvast/personal-icon-repository/actions/runs/48949076303) — 490 passed / 103 failed；B-006 新增专项测试通过。与 B-005 验收 Run 48947581864 相比，103 项失败集合完全相同，没有新增或扩大的失败，本轮增加 5 项通过测试。
**失败归属：** 剩余 103 项仍为既有下游集成缺口：102 项涉及 icon.source_id 写入，另 1 项涉及 Repair 未知文件导入路径；不归属 B-006。
**涉及文件：**
- app/icon_library/source.py
- app/icon_library/api/sources.py
- app/icon_library/materialize.py（补足旧 Candidate 的 Fetch 门控）
- app/tests/test_source_store.py
- app/tests/test_materialize.py
- app/tests/test_api_surface.py（同步 DELETE 语义断言）
- app/tests/test_api_providers.py（测试候选绑定真实 Source Identity）
**实施记录：**
- update_source 新增 name 独立更新；名称去除首尾空白并拒绝空名称。名称修改与 enabled/config 修改在同一事务中完成，不改变 source_id、identity_key、identity_locator。
- enabled/config 只有在 Provider Configuration 仍存在时才能 PATCH；配置已移除时仅允许修改 name，不能通过 PATCH 重建或伪造半配置状态。
- DELETE /api/sources/{id} 改为调用 remove_provider_configuration；普通远端来源在一个事务中将 enabled/config 同时设为 NULL，不再物理删除 Source Identity。
- 配置移除保留 source_id、name、source_type、provider_type、builtin、identity_key、identity_locator，以及所有 Icon.source_id 引用；重复移除采用幂等处理。
- builtin 远端来源继续拒绝移除；Upload 来源拒绝修改 enabled/config，也拒绝移除。
- _parse_config 对数据库 NULL 返回 None，使 get_source/list_sources 能明确呈现配置已移除状态；不新增数据库字段或迁移。
- Search 沿用 list_enabled_sources 的 enabled=1 过滤，已移除配置的来源不会被调度；Browse 通过 get_configured_source 门控，移除配置后返回 source_configuration_removed。
- Remote Candidate Fetch 在 materialize 前核对 Source Configuration；旧 Candidate 即使已有临时物化缓存，也不能绕过配置移除状态继续返回或下载。
- 因 Fetch 实际发生在 materialize.py，而非 Source Store / Browse API，本项将 materialize.py 与 test_materialize.py 纳入实施范围，确保验收项完整覆盖。
- 新增/更新测试覆盖：名称独立修改、身份不变、Icon 引用保留、配置移除后仍可查询、禁止对已移除配置 PATCH、Search/Browse/Fetch 门控、Upload/builtin 保护、重复移除幂等，以及 API DELETE 新语义。
- 未修改数据库 Schema；B-005 的同源重新添加恢复机制继续复用原 Source ID 与名称。

### B-007 Source 列表与可用能力状态

**执行状态：** 已完成。
**代码提交：** [B-007 实施提交](https://github.com/theccvast/personal-icon-repository/commit/2adb1935de4a90f724ca7d9edb8ccd6e9062f77b)。
**CI 验收：** [Run 48949820175](https://github.com/theccvast/personal-icon-repository/actions/runs/48949820175) — 491 passed / 103 failed。B-007 所在的 Source Store / Dispatcher 专项测试全部通过；与 B-006 验收 Run 48949076303 相比，103 项失败集合完全相同，没有新增或扩大的失败，本轮净增加 1 项通过测试。
**失败归属：** 剩余 103 项仍为既有下游集成缺口：102 项涉及 icon.source_id 写入，另 1 项涉及 Repair 未知文件导入路径；未出现 B-007 新增失败。
**涉及文件：**
- app/icon_library/source.py
- app/icon_library/dispatcher.py
- app/tests/test_source_store.py
**实施记录：**
- _row_to_dict 统一派生 configured 状态：仅 Git / API / Resolver 且 provider_type、enabled、config 均存在时为 true；不新增数据库字段。
- Upload Source 的 configured=false、enabled=null、browsable=false；Provider Configuration 已移除的远端 Source 同样 configured=false、enabled=null、browsable=false。
- 已禁用但仍保留配置的远端 Source 为 configured=true、enabled=0；其 browsable=false。
- list_sources 继续返回全部 Source Identity，不因 Provider Configuration 移除而隐藏历史来源；GET /api/sources 因复用 list_sources 同步返回 configured。
- browsable 必须同时满足 configured=true、enabled=1、Provider 已注册且 browse 属性可调用；仅有同名但不可调用的属性不视为 Browse 能力。
- list_enabled_sources 仅查询 source_type 属于 git/api/resolver、provider_type 存在、enabled=1 且 config 非 NULL 的记录；再按派生 configured 状态进行防御性过滤。
- Dispatcher 在提交 Provider.search 前再次校验 source_type、configured、enabled 和 config 类型；Upload、已移除配置及停用来源均不会进入 Provider 调用。
- 测试覆盖 Source Registry 对启用、停用、移除配置、Upload 的状态投影；覆盖 Provider 不支持 browse、支持 browse、停用和配置移除时的 browsable 状态；覆盖 enabled Source 过滤及 Dispatcher 只调用符合条件的远端来源。
- 不修改 Schema，不新增迁移；未进入 Bootstrap、Publish 或后续 Candidate/UI 任务。

**验收结论：**
- Source Registry 返回所有历史身份并附加派生 configured 状态。
- Upload / 已移除配置来源的 enabled 均不适用（NULL），且不可 Browse。
- list_enabled_sources 只返回配置存在且启用的 Git / API / Resolver。
- Dispatcher 不调用 Upload、已移除配置或停用来源。
- B-007 专项测试通过；全量 CI 的既有 103 项失败集合未变化。

---

## 5. Phase C — Bootstrap 与内置来源初始化

### C-001 统一内置来源初始化

**涉及文件：**
- app/icon_library/source.py
- app/icon_library/bootstrap.py
- app/tests/test_source_store.py
- 新增 app/tests/test_source_bootstrap.py（如现有测试结构适合，可合并到对应测试文件）

**实施：**
1. 用统一 ensure_builtin_sources 替代只初始化 Resolver 的单一入口。
2. Schema 初始化完成、Provider 注册完成后执行 Source 初始化。
3. 先确保固定 Upload Source。
4. 再分别确保 Iconify、Grida、Open Icon 三个固定 API Source。
5. 再分别确保 DuckDuckGo Icons、favicon.vip、bqb.cool 三个 Resolver Source。
6. 每条记录按 identity_key 单独检查；禁止“发现任意一个 Resolver 就跳过全部”的逻辑。
7. 只在 Source Identity 不存在时插入。
8. 已有 Source 的 name、enabled、config 不得被 Bootstrap 重置。
9. 不自动创建默认 Git 仓库。
10. Upload Identity 初始化失败必须阻止应用进入可写业务状态；不能让正式入库在缺少 Upload Source 时继续运行。

**验收：**
- 全新数据库启动后存在一个 Upload、三个固定 API Source 和三个内置 Resolver Source。
- 连续启动多次不重复创建。
- 数据库中已有一个 Resolver 时，其他缺失 Resolver 仍会分别补齐。
- 用户改过 Source.name / enabled / config 后重启不被覆盖。
- 不生成默认 Git Source。
- Upload 固定 ID 始终为 S_00000000。

**实施结果（2026-12-12）：已完成**

- 新增 Upload Source 固定身份：source_id = `S_00000000`，identity_locator = `{"kind":"upload"}`；身份冲突或初始化失败时直接阻止 create_app 完成启动。
- 新增三个固定 API Source：Iconify、Grida Icons、Open Icon；新增三个内置 Resolver：DuckDuckGo Icons、favicon.vip、bqb.cool。
- 统一入口 ensure_builtin_sources 按 identity_key 逐条检查；缺失才插入。命中已有远端固定身份时，仅将 builtin 提升为 1，不重置 name、enabled、config。
- Source 初始化提前至 Recovery、FTS、Cleaner、Scanner、Candidate Sweeper、Notification Writer 之前。
- 更新旧 Resolver 初始化测试；Browser / Search API 测试禁用内置远端来源，避免单元测试访问真实外部服务。
- 修改文件：source.py、bootstrap.py、test_source_bootstrap.py（新增）、test_resolvers.py、test_browser_api.py、test_browser_context_fields.py、test_search_api.py。
- 验收：6 项新增初始化测试通过；全量 pytest 为 497 passed / 103 failed。与 B-006 基线失败集合完全一致，没有新增失败；剩余失败按既定计划由 Phase D 处理。

---

## 6. Phase D — Local Publish 与所有正式入库路径

### D-001 publish_create 强制写入 source_id

**涉及文件：**
- app/icon_library/publish/engine.py
- app/icon_library/publish/__init__.py
- app/tests/test_publish.py
- app/tests/test_local_publish_journal.py

**实施：**
1. publish_create 增加必填 source_id 参数，不设置默认值。
2. 正式 INSERT 将 source_id 与其他 Icon 字段写入同一 SQLite 事务。
3. source_id 不存在时由外键拒绝。
4. Publish Journal / Manifest 不增加 source_name 快照或冗余身份字段。
5. 原有文件 Staging、Manifest、Crash Recovery、FTS 更新和 Thumbnail 后续处理保持。

**验收：**
- 创建后 icon.source_id 等于调用方传入值。
- 缺少 source_id 的调用无法执行。
- 无效 source_id 写入失败且不会留下正式文件或未完成 Journal。
- 原有 create 崩溃恢复测试通过。


**实施结果（2026-12-12）：已完成**

- `publish_create(paths, *, icon_id, source_id, ...)` 增加必填 `source_id: str`，不提供默认值；缺少参数时在进入 Publish Journal / Staging 前即由 Python 参数绑定拒绝。
- 正式 Icon INSERT 将 `source_id` 与 icon_id、filename、content_hash、source_url 放入原有 SQLite 事务；FTS 更新和 Journal committed 标记仍在同一事务内。
- 不存在的 source_id 由 SQLite 外键拒绝；失败路径复用原有 Publish Recovery，恢复文件操作并清理未完成 Journal，不留下正式文件。
- Journal 与 Manifest 不增加 source_id、source_name、identity_key 或 identity_locator；来源身份只保存在 Source / Icon 正式数据中。
- 更新全部直接调用 `publish_create` 的测试辅助入口，统一使用固定 Upload Source ID；新增 Upload 测试夹具只创建 Upload 身份，不启动远端 Provider。
- 新增必填参数、无效外键回滚、Manifest 不冗余来源字段、Journal 不冗余来源字段测试；创建后验证 `icon.source_id` 与调用方一致。
- 未修改 `publish_overwrite` 及 Upload / URL / Repair / Candidate 的生产调用方；它们分别留待 D-002～D-006，避免越过清单任务边界。
- `publish/__init__.py` 仅重导出函数，没有包装层或签名副本，因此无需修改。
- 本批修改文件：`publish/engine.py`、`tests/conftest.py`、`tests/test_publish.py`、`tests/test_local_publish_journal.py`，以及直接调用 `publish_create` 的测试辅助入口：`test_api_surface.py`、`test_browser_api.py`、`test_browser_context_fields.py`、`test_icons_api.py`、`test_integrity.py`、`test_search.py`、`test_search_api.py`、`test_stable_url.py`、`test_trash_lifecycle.py`、`test_repair.py`。
- 验收以本次 dev 提交触发的 GitHub Actions 全量 pytest 为准；下游生产调用方仍由 D-003～D-006 接线。


### D-002 publish_overwrite 强制更新 source_id

**涉及文件：**
- app/icon_library/publish/engine.py
- app/icon_library/publish/__init__.py
- app/tests/test_publish.py
- app/tests/test_local_publish_journal.py
- app/tests/test_trash_lifecycle.py

**实施：**
1. publish_overwrite 增加必填 source_id 参数，不设置默认值。
2. 最终 SQLite 事务同时更新 content_hash、source_url、source_id。
3. 覆盖仍保留原 Icon ID。
4. source_id 表示新内容实际采用的来源，而不是旧 Icon 原来的来源。
5. Rename、Trash、Restore 不调用来源更新，不改变 source_id。
6. Permanent Delete 只删除 Icon，不删除 Source Identity。
7. 不为 Journal 新增 Source 名称快照。

**验收：**
- 同一 Icon ID 被不同来源覆盖后 source_id 更新为新来源。
- hash / source_url / source_id 在同一事务提交。
- 覆盖失败后旧文件、hash、source_url、source_id 保持一致。
- 原有 overwrite 崩溃恢复和 Single Writer 测试通过。
- Rename / Trash / Restore 不改变来源。


**实施结果（2026-12-12）：已完成（核心逻辑验收通过；Repair 调用方留待 D-006）**

- publish_overwrite(paths, *, icon_id, source_id, ...) 增加必填 source_id: str，不提供默认值；缺参在函数体执行前被拒绝。
- 最终 SQLite 事务使用同一条 UPDATE icon 同时写入 content_hash、source_url、source_id；FTS 更新与 Journal committed 标记继续处于同一事务。
- 有效跨来源覆盖保留原 icon_id，并将 source_id 更新为新内容实际采用的来源。
- 无效来源外键和 FTS 写入故障均新增回滚测试，验证旧文件、旧 hash、旧 source_url、旧 source_id 完整保留，且清理未完成 Journal / Publish Job。
- 原有 overwrite 崩溃恢复测试扩展为跨来源覆盖中断，恢复后验证旧文件与三项旧元数据保持一致。
- Rename、Trash、Restore 的测试增加 source_id 不变断言；Permanent Delete 测试确认只删除 Icon，不删除其引用的 Source Identity。
- Local Publish Journal 继续只保存恢复所需的操作元数据，不增加 source_id、来源名称或身份定位快照。
- publish/__init__.py 仅重导出函数，没有独立包装或签名副本，无需修改。
- Upload、Materialize、Repair 等生产调用方未在本任务提前接线；按 D-003～D-006 各自的来源规则传入 source_id，避免将不同来源错误归为同一来源。
- 本批修改文件：publish/engine.py、tests/test_publish.py、tests/test_local_publish_journal.py、tests/test_trash_lifecycle.py、本任务清单。
- CI 验收：582 passed / 25 failed（Run 48959483814）。相较 D-001 基线新增的 6 项失败均为 Repair 生产调用方未传 source_id：test_restore_from_source、test_upload_replace_keeps_icon_id、test_upload_replace_with_rename、test_repair_from_candidate、test_import_unknown_file_force_overwrite、test_pending_api_search_candidate_full_flow；根因均在 repair.py，按 D-006 接线。原有 19 项失败未变化；D-002 范围内的新增测试与既有核心测试全部通过。


### D-003 本地文件上传统一归 Upload

**涉及文件：**
- app/icon_library/uploads/upload.py
- app/icon_library/api/uploads.py
- app/tests/test_upload_lifecycle.py

**实施：**
1. commit_upload_files 的 create / overwrite 均传固定 Upload ID。
2. 不接受客户端 source_id；客户端伪造 source_id 必须被忽略或明确拒绝，绝不能影响最终来源。
3. source_url 继续为 NULL。
4. 原图仍使用 Objects Bucket，不创建 upload 物理目录。
5. 批量上传的原有整批校验、冲突和覆盖行为保持。
6. 盘点 upload.py 中旧的直接写库辅助函数；只有确认无生产调用且不被当前测试/主链依赖时，才可作为本次防旁路清理，不得顺手删除其他旧模块。

**验收：**
- 单文件、多文件创建均归 Upload。
- 覆盖 Git/API/Resolver Icon 后 source_id 更新为 Upload。
- 客户端无法伪造其他 Source ID。
- source_url 为 NULL。
- 原有批量冲突与文件校验行为不回退。


**实施结果（2026-12-12）：已完成（D-003 范围验收通过）**

- commit_upload_files 的 publish_create / publish_overwrite 均由服务端显式传入固定 UPLOAD_SOURCE_ID（S_00000000）；调用方没有 source_id 参数。
- 两条写入路径继续显式传 source_url=None；覆盖 Git / API / Resolver Icon 时，publish_overwrite 在同一正式事务中把来源更新为 Upload，同时保留原 icon_id。
- /api/upload 不读取客户端 source_id；增加明确注释与 API 回归测试，使用一个真实存在的 API Source ID 伪造提交，最终 Icon 仍归 Upload。
- 单文件、多文件创建测试验证 source_id、source_url 与 Objects Bucket 落盘路径；不在 upload 物理目录创建原图。
- 新增 Git / API / Resolver 三类既有 Icon 的强制覆盖测试，验证 source_id 统一切换为 Upload、source_url 清空、原 icon_id 与新文件内容正确保留。
- 原有批量同名拒绝、批内重复名拒绝、校验失败整批拒绝、强制覆盖行为保持；原有测试继续覆盖这些边界。
- upload.py 中的 _insert_upload_icon 未删除：它仍被 uploads/check.py 的旧目录对账实现引用；delete_upload_icon / _legacy_write_conn 也属于旧模型删除路径。本任务不顺手清理旧模块，避免越过既定边界。
- 不修改 uploads/remote.py 的 URL 导入；该入口明确留给 D-004。Materialize / Repair 也不在本任务接线。
- 本批修改文件：app/icon_library/uploads/upload.py、app/icon_library/api/uploads.py、app/tests/test_upload_lifecycle.py、本任务清单。
- CI 验收：592 passed / 20 failed（Run 48961130699）。相较 D-002 的 582 passed / 25 failed，5 项原有 Local Upload 失败全部恢复，5 项新增测试全部通过，新增失败为 0。剩余 20 项与 D-002 失败集合完全一致；其中 Direct URL Import 的 2 项留待 D-004，其余 18 项不属于 D-003 范围。


### D-004 用户直接 URL 导入统一归 Upload

**涉及文件：**
- app/icon_library/uploads/remote.py
- app/icon_library/uploads/common.py
- app/icon_library/api/uploads.py
- app/tests/test_upload_lifecycle.py
- app/tests/test_uploads_remote.py

**实施：**
1. import_remote_icon 的 create / overwrite 均传 Upload ID。
2. source_url 继续记录本次实际取得内容的最终 URL。
3. FetchContext 继续使用 EXPLICIT_USER_URL。
4. 与 Local Upload 共用 Publish 的 source_id 强制规则。
5. 不把 Direct URL Import 归入 Resolver；Resolver Candidate 仍按实际 Resolver Source 归类。

**验收：**
- URL 导入新建 Icon 归 Upload。
- URL 导入覆盖旧 Icon 后来源更新为 Upload。
- source_url 记录实际最终 URL。
- Redirect / SSRF / 内容校验现有测试通过。


**实施结果（2026-12-12）：已完成（D-004 范围验收通过）**

- import_remote_icon 的 publish_create / publish_overwrite 均由服务端显式传入固定 UPLOAD_SOURCE_ID（S_00000000）。
- source_url 仍写入 asset.final_url；不改成用户最初输入的 URL，也不因重定向推断或切换 Source Identity。
- Remote Fetch 仍使用 FetchContext.EXPLICIT_USER_URL；普通 LAN 的显式用户导入语义保持，危险地址、每跳重定向校验与下载限制不变。
- URL 导入覆盖既有 API Source Icon 时，保留原 icon_id，来源改为 Upload，source_url 更新为本次实际最终 URL。
- /api/upload/from-url 不读取客户端 source_id；增加 API 回归测试，伪造真实存在的 API Source ID 仍不能改变最终来源。
- 新增真实 HTTP Redirect 集成测试，验证最终 URL 入库且每一跳均使用 EXPLICIT_USER_URL；新增无效内容测试，验证拒绝入库并清理临时文件。
- uploads/common.py 经检查只提供共享查询、路径解析与临时文件清理辅助，不持有 Source Identity 写入逻辑；本任务不为凑文件清单而改动该模块。api/uploads.py 仅补充服务端来源归属注释。
- 不把 Direct URL Import 归入 Resolver；不修改 Resolver Candidate 的来源规则。
- 本批修改文件：app/icon_library/uploads/remote.py、app/icon_library/api/uploads.py、app/tests/test_upload_lifecycle.py、本任务清单。
- CI 验收：597 passed / 18 failed（[Run 48962206533](https://github.com/theccvast/personal-icon-repository/actions/runs/48962206533)）。相较 D-003 的 592 passed / 20 failed，Direct URL Import 的 2 项既有失败全部解决，新增测试全部通过，新增失败为 0；剩余 18 项与 D-003 失败集合完全一致，不属于 D-004 范围。


### D-005 Remote Candidate 保存使用 Candidate 实际来源

**涉及文件：**
- app/icon_library/materialize.py
- app/icon_library/candidates.py
- app/icon_library/search/local.py
- app/icon_library/publish/engine.py（复核现有强制 source_id 与 overwrite 更新逻辑；无需重复改写）
- app/tests/test_materialize.py
- app/tests/test_candidates.py
- app/tests/test_api_providers.py
- app/tests/test_github_source.py
- app/tests/test_resolvers.py
- app/tests/test_search.py

**实施：**
1. Remote Candidate 在后端保留真实 source_id。
2. materialize.save_candidate 将 Candidate.source_id 传给 publish_create / publish_overwrite。
3. 不从 fetch_locator、final_url、域名或 Provider 响应临时推断 source_id。
4. Local Candidate 不执行第二次 Publish；返回原 Icon ID 并保留原 source_id。
5. Remote Candidate Save 继续复用 Temporary Original，不进行第二次 Remote GET。
6. source_url 继续记录 Temporary Original 对应的实际最终 URL。
7. Overwrite 更新为新 Candidate 的实际 source_id。

**验收：**
- Git / Iconify / Grida / Open Icon / Resolver 各自保存到正确 source_id。
- Remote Candidate 缺少、失效或与 Provider 不匹配的 source_id 时不得物化 / 保存；不得从 URL / Locator 推断。
- Local Search 从 icon.source_id 读取来源，Candidate Group 保留该值；Local Save 不执行 Publish。
- Local Candidate 不复制对象、不改来源。
- Remote Overwrite 保留 Icon ID 但更新来源。
- Save 不触发第二次 Remote GET。
- Materialization 失败仍按现有规则静默淘汰，不进入 Pending / Notification。


**实施结果（2026-12-12）：已完成（D-005 范围验收通过）**

- Remote Candidate 从 RawResult.source_id 保留来源身份；缺少 source_id 的 RawResult 不进入 Candidate Group。
- 物化阶段拒绝缺少 Source Identity 的 Remote Candidate，并校验 Candidate.provider_type 与已配置 Source 的 Provider 一致。
- Save 阶段只使用 Candidate.source_id；检查 Source Identity 存在、不是 Upload Source，且 Provider 类型一致；不从 fetch_locator、final_url、域名或 Provider URL 推断来源。
- publish_create / publish_overwrite 均接收 Candidate.source_id；覆盖保留原 icon_id，但将 source_id 更新为本次 Candidate 的来源。
- Local Search 直接查询 icon.source_id；Local Candidate Group 保留该字段；Local Save 只返回原 icon_id，不执行第二次 Publish，不改写原来源。
- Temporary Original、asset.final_url、现有内容校验、文件名推导、缩略图刷新及 Candidate Group 清理行为保持。
- publish/engine.py 已具备必填 source_id 与 overwrite 更新 source_id 的实现，本批复核后无需重复修改。
- 新增五类 Provider 端到端保存测试（GitHub、Iconify、Grida、Open Icon、URL Resolver）、Remote Overwrite 来源切换测试、Local Candidate 不 Publish 测试、缺少来源身份禁止推断测试。
- 本批修改文件：app/icon_library/materialize.py、app/icon_library/candidates.py、app/icon_library/search/local.py、app/tests/test_materialize.py、app/tests/test_candidates.py、app/tests/test_api_providers.py、app/tests/test_github_source.py、app/tests/test_resolvers.py、app/tests/test_search.py、本任务清单。
- CI 验收：611 passed / 13 failed（[Run 48964324447](https://github.com/theccvast/personal-icon-repository/actions/runs/48964324447)）。相较 D-004 的 597 passed / 18 failed，Candidate Source Identity 相关的 5 项既有失败全部解决；五类 Provider、Remote Overwrite、Local Candidate 和缺失来源身份测试全部通过；新增失败为 0，剩余 13 项与 D-004 失败集合完全一致，不属于 D-005 范围。


### D-006 Repair 四条来源归属路径

**涉及文件：**
- app/icon_library/repair.py
- app/icon_library/materialize.py
- app/icon_library/publish/engine.py
- app/icon_library/publish/manifest.py
- app/tests/test_repair.py
- app/tests/test_publish.py

**实施：**
1. restore_from_source：读取原 Icon 行的 source_id，恢复时继续使用该 source_id；不得因 source_url 失效或重定向改变来源身份。
2. upload_replace：使用固定 Upload ID；source_url=NULL。
3. repair_from_candidate：使用所选 Remote Candidate 的实际 source_id；继续复用 Candidate Temporary Original，不二次 Fetch。
4. import_unknown_file：新建和强制覆盖均使用 Upload ID；source_url=NULL。
5. trash_icon_missing、regenerate_thumbnail 等不替换内容的操作不得修改 source_id。
6. 四条路径均必须通过 publish_overwrite / publish_create，不得直接绕过 Publish 写入正式内容。

**验收：**
- 原来源恢复保留原 source_id。
- 上传替换改归 Upload。
- Candidate 修复改归 Candidate 来源。
- 未知文件导入归 Upload。
- 修复失败不提前修改 source_id。
- Icon ID 保留规则沿用既有 Repair / Publish 语义。

**范围边界：**
当前 upload_replace 存在“先单独更新 filename，再执行 Publish”的既有实现。它的原子重命名问题不属于来源身份规则本身，不得在本任务中以补偿性二次 Rename 方式掩盖。实施 D-006 时必须增加失败场景验证；若确认该路径会留下错误正式状态，应单独扩展 Publish Journal / Manifest，确保文件名、内容、hash、source_url、source_id 在同一可恢复 Publish 操作中提交，不允许只修 source_id 而引入新的半完成状态。


**实施结果（2026-12-12）：已完成，CI 范围验收通过**

- 四条 Repair 路径已统一补入来源身份：Restore 使用原 Icon.source_id；Upload Replace 与 Unknown Import 使用固定 Upload ID；Candidate Repair 使用 Candidate.source_id。
- Candidate Repair 复用已物化 Temporary Original；不触发第二次 Fetch。缺少、失效、类型不匹配的 Candidate Source Identity 会在 Publish 前拒绝。
- Thumbnail 重建与移入 Trash 不替换图标内容，不修改 source_id。
- 已确认 upload_replace 原有“先改 filename、后 Publish”存在半完成风险。现扩展 Publish Overwrite 的 Manifest：文件名、内容、hash、source_url、source_id 在同一 Publish Journal / SQLite 提交中更新；旧文件是否存在也进入 Manifest，支持原图已丢失时失败回滚。
- 新增失败注入与崩溃恢复测试，覆盖改名替换、原图缺失、目标路径未知文件、Candidate Publish 失败及来源身份保持。
- CI 验收：628 passed / 6 failed（[Run 48968104911](https://github.com/theccvast/personal-icon-repository/actions/runs/48968104911)）。与 D-005 相比，7 项 Repair 既有失败全部解决；新增失败为 0。剩余 6 项与 D-005 的非 Repair 失败集合一致。
- D-006 修改文件：app/icon_library/repair.py、app/icon_library/materialize.py、app/icon_library/publish/engine.py、app/icon_library/publish/manifest.py、app/tests/test_repair.py、app/tests/test_publish.py、本任务清单。

### D-007 全仓正式内容写入边界扫描

**涉及文件：**
- app/icon_library/publish/
- app/icon_library/uploads/
- app/icon_library/materialize.py
- app/icon_library/repair.py
- app/icon_library/trash.py
- app/icon_library/integrity.py
- app/icon_library/api/（检查注册入口及当前写入路由）
- app/icon_library/bootstrap.py、pages.py（检查后台任务与页面可达性）
- app/icon_library/libraries/（只扫描，不在本任务删除）
- app/icon_library/sync/（只扫描，不在本任务删除）
- app/tests/test_api_surface.py 及相关测试
- app/pytest.ini（确认旧测试目录收集边界）

**实施：**
1. 全仓搜索所有 INSERT INTO icon。
2. 全仓搜索所有会改变正式内容的 UPDATE icon。
3. 将写入分为：正式创建、内容覆盖、Rename、Trash/Restore、file_status 等生命周期更新。
4. 正式创建和内容覆盖必须经 Publish 且必须提供 source_id。
5. Rename / Trash / Restore / file_status 允许保留现有受控生命周期更新，但不得改 source_id。
6. 旧 sync / libraries 包仅标记其是否属于未注册旧主链；不在本任务删除。
7. 每一个仍可从已注册 API / 当前业务流程到达的正式内容写入点都必须纳入 D-003～D-006 或明确证明不可达。

**验收：**
- 当前可达的正式 Icon 创建 / 内容覆盖没有绕过 Publish。
- 所有 publish_create / publish_overwrite 调用点都传 source_id；publish_rename / publish_permanent_delete 属于生命周期 Publish，不改 source_id。
- 仅生命周期更新的 SQL 不误改 source_id。
- 不以“搜索到 INSERT”作为删除模块的理由，必须判断可达性和业务职责。

**审计结果（2026-12-12）：已完成，CI 范围验收通过**

1. **当前正式写入主链**
   - 全仓生产代码扫描确认：当前新 Schema 的正式 Icon 创建入口集中在 `publish/engine.py::publish_create`；内容覆盖入口集中在 `publish/engine.py::publish_overwrite`。两者均强制要求 `source_id`。
   - 当前正式创建 / 覆盖调用点为 `materialize.save_candidate`、Repair 四条路径、`uploads.upload.commit_upload_files`、`uploads.remote.import_remote_icon`；均提供后端确定的 `source_id`。
   - `publish_overwrite` 在同一 Journal / Manifest / SQLite 提交中更新文件名、内容 Hash、source_url、source_id；不再存在先改名后 Publish 的旁路。
   - Rename 由 `api/icons.py` 调用 `publish_rename`，只改 filename；永久删除由 `publish_permanent_delete` 执行。二者均不改变 source_id。
2. **受控生命周期更新**
   - `repair.py` 的 missing 状态恢复、`integrity.py` 的 missing / available 扫描，只更新 file_status。
   - `trash.py` 的 Trash / Restore 只更新 status、trashed_at、file_status。
   - 上述更新均不写 source_id，不属于正式内容创建或覆盖。
   - `search/fts.py` 操作的是 icon_fts，不是正式 icon 表。
3. **旧 Upload 写入代码**
   - `uploads/check.py::apply_upload_dir_check` 仍通过旧 `_insert_upload_icon` 直接 INSERT，并直接更新 content_hash / DELETE；`uploads/upload.py::delete_upload_icon` 仍保留旧式 DELETE。
   - 这些函数虽仍由 uploads 包导出，但当前注册 API 未调用它们：`api/uploads.py` 只接入正式上传、URL 导入和名称建议；`api/pending.py` 只复用 staging / Repair；`api/checks.py` 的 `POST /api/scans` 调用的是 `integrity.scan`，不是 Upload 目录对账。当前图标删除 API 走 Trash。
   - 结论：属于保留但未接线的旧 Upload helper；标记待 Phase W 统一清理，本任务不删除、不重新接线。
4. **旧 Libraries / Sync 写入代码**
   - `sync/records.py::insert_icon` 仍直接 INSERT 旧字段；`sync/engine.py` 仍直接更新旧模型 content_hash / source_status。
   - `libraries/icons.py` 仍保留旧模型的 user_status、display_name 更新及 DELETE。
   - `api/libraries.py`、`api/sync.py`、`api/duplicate_ignore.py` 未被当前 `api/__init__.py` 注册；`bootstrap.py` 未启动旧 Sync Manager；`pages.py` 不再提供旧 Library 管理页。
   - 当前 `GET /api/libraries` 由 `api/icons.py::list_libraries_compat` 提供，只读投影 Source Registry；不是旧 Library Registry。旧管理 / 同步写接口不可达。
   - 当前 Schema v4 的 icon 表不含 library_id、original_name、display_name、source_status、user_status 等旧字段；旧 sync / libraries 写入链不适用于当前正式 Schema。
   - 结论：旧主链残留代码，按任务要求只登记、不删除。
5. **测试与回归保护**
   - `app/tests/legacy` 由 `app/pytest.ini` 的 `norecursedirs = legacy` 排除；其中旧 Schema 的直接 SQL 属于历史测试，不是当前运行链。`app/tests/web-legacy/seed_demo.py` 也保留旧 Schema 的演示数据 INSERT，但它不属于应用导入链，且文件名不符合 pytest 默认测试收集规则。
   - 当前测试中直接 SQL 写入 icon 的位置均属于测试夹具、Schema 约束或生命周期状态准备，不构成生产写入入口。现有 Thumbnail / Notification 测试夹具缺少新 Schema 必需的 source_id，属于已存在的测试失败，不是生产绕过 Publish；本任务不扩大范围修复。
   - 扩展 `test_api_surface.py`：验证旧 Library 管理 / Sync 写接口不可调用；旧路由返回 404，`POST /api/libraries` 因只读 GET 兼容路由返回 405；并验证保留的 `GET /api/libraries` 仅返回 Source 只读投影。
   - CI：638 passed / 6 failed（[Run 48970095241](https://github.com/theccvast/personal-icon-repository/actions/runs/48970095241)）。新增的 10 项 API 可达性回归测试全部通过；剩余 6 项与 D-006 失败集合完全一致，D-007 新增失败为 0。
6. **最终判断**
   - 当前可从注册 API / 当前业务流程到达的正式 Icon 创建与内容覆盖均经过 Publish，且 source_id 由后端提供。
   - 未发现当前可达的正式内容写入绕过 Publish；旧 Upload / Libraries / Sync 写入仅作为未接线遗留代码记录。
   - D-007 不删除旧模块，不改动正式写入实现；本任务只增加 API 可达性回归测试和本审计记录。


---

## 7. Phase E — Candidate 来源上下文、投影与 Browser Hint

### E-001 Local Candidate 取得正式 source_id

**涉及文件：**
- app/icon_library/search/local.py
- app/icon_library/candidates.py
- app/icon_library/materialize.py（Local Candidate 来源名称投影）
- app/tests/test_search.py
- app/tests/test_candidates.py
- app/tests/test_materialize.py

**实施：**
1. Local Search 查询 icon.source_id。
2. build_candidate_group 创建 Local Candidate 时写入原 Icon 的 source_id。
3. Local Candidate 仍使用 existing icon_id 作为后端引用。
4. Local Candidate 不生成新 Source Identity，不复制正式文件。
5. Local Candidate 来源名称通过 Source Registry 当前 name 解析，不存候选名称快照。
6. Local Candidate 投影时按 candidate.source_id 查询 Source Registry；每次重新投影都读取当前 name，Provider Configuration 移除不影响名称读取。
7. 缺少 source_id 或 icon_id 的 Local Search 结果不得构建为 Local Candidate，不得回退归入 Upload。

**验收：**
- 不同来源的 Local Candidate 分别保留正确 source_id。
- Source 改名后重新投影显示新 name。
- Source 配置移除后 Local Candidate 仍能解析来源。
- Local Candidate 投影包含 source_name，但不向前端暴露 source_id / icon_id。
- Local Candidate Save 复用原 icon_id、source_id 和正式文件，不触发第二次 Publish。

**实施结果（2026-12-12）：已完成；新增测试全部通过**

1. **Local Search 来源身份**
   - `search/local.py::search_local` 原本已从正式 `icon` 表读取 `source_id` 并返回；本次复核确认该查询无需改写。
   - 新增多 Source 测试，分别用 Iconify / Grida Source 保存图标，Local Search 返回的每条结果均保留各自真实 source_id。
2. **Candidate 身份传递**
   - `build_candidate_group` 将 Local Search 的 `source_id` 和原 `icon_id` 原样写入 Local Candidate。
   - 缺少 source_id 或 icon_id 的异常结果直接跳过；不伪造 Upload 来源、不生成新身份。
   - Candidate 对象不保存 source_name 快照。
3. **Local Candidate 来源名称**
   - Local Candidate 的物化投影每次通过 `source.get_source(paths, candidate.source_id)` 查询当前 Source.name。
   - 来源改名后，对已物化 Candidate 重新投影会显示新名称。
   - 移除 Provider Configuration 后，Source Identity 和 name 仍保留；原 Candidate 及重新搜索构建的 Candidate 都能正常解析来源名称。
   - 前端投影仅增加 `source_name`，不暴露 source_id / icon_id。
4. **Local Candidate 复用**
   - Save 返回原 icon_id；不调用 publish_create / publish_overwrite，不复制正式文件，不改变原 source_id / content_hash，也不创建新的 Source Identity。
5. **回归测试**
   - 新增 / 扩展 `test_search.py`、`test_candidates.py`、`test_materialize.py`，覆盖多来源保留、异常候选过滤、来源改名、配置移除、投影字段边界和原资产复用。
   - 全量 CI：**641 passed / 6 failed**（[Run 48971895976](https://github.com/theccvast/personal-icon-repository/actions/runs/48971895976)）。6 项失败与 D-007 前的既有基线完全一致（Thumbnail 4、Notification 1、Search 1）；E-001 新增失败为 0。
   - 首次 CI 暴露的一个旧投影测试夹具缺少 source_id，已在本任务内补齐；最终 CI 中该测试通过。
6. **最终判断**
   - Local Candidate 从 Search、Candidate Group 到物化投影始终保留原 icon_id / source_id。
   - Source.name 动态读取，不形成候选快照；Provider Configuration 移除不影响本地候选来源显示。
   - Local Candidate 不创建新正式资产、不复制文件、不重新 Publish。
   - E-001 不改变 Schema，不创建 Source Identity，不涉及 Remote Candidate 的统一来源名称投影；Remote Candidate 投影由 E-002 完成。


### E-002 统一 Candidate Projection

**涉及文件：**
- app/icon_library/materialize.py
- app/icon_library/candidates.py
- app/icon_library/source.py
- app/tests/test_materialize.py
- app/tests/test_candidates.py
- app/tests/test_api_providers.py

**实施：**
1. 将 E-001 已完成的 Local-only source_name 投影扩展为统一 Candidate Projection。
2. Local Candidate 继续通过 icon.source_id 查询 Source Registry 当前 name。
3. Remote Candidate 通过 Candidate.source_id 查询 Source Registry 当前 name。
4. source_name 不从 source_url、域名、文件名或 provider_type 的显示别名推导。
5. Candidate 展示数据至少包含 candidate_id、thumbnail、display_name、source_name、origin。
6. 现有 format / width / height / file_size 仍可作为非卡片常驻详情字段；不得增加默认卡片常驻规格。
7. candidate_id 仍为不透明临时选择凭证，不包含 Source ID。
8. display_name 必须是完整建议文件名，包含扩展名。
9. 对 Iconify / Grida / Open Icon 等无扩展名 slug，使用 Materialization 已确认的真实格式生成建议扩展名。
10. 预览和最终 Save 必须调用同一文件名推导逻辑，防止预览文件名与最终保存名称不同。
11. Local Candidate 保留正式文件名，不重新推导扩展名。

**禁止：**
- 不把 source_id、icon_id、fetch_locator、Provider 私有 config 暴露给 Candidate Card。
- 不把 Source.name 写入 Candidate 持久化快照。
- 不将 origin=local/remote 作为额外来源标签展示。

**验收：**
- Candidate Card 展示预览、完整文件名、Source.name。
- Local / Remote 均能解析来源名称。
- Candidate API 响应字段白名单通过。
- 任何候选都不泄露 source_id、icon_id、fetch_locator。
- 无扩展名 slug 在 Materialize 时即可显示正确扩展名，最终 Save 名称一致。

**实施结果（2026-12-12）：已完成**

1. **统一 Source 名称查询**
   - `source.py::get_source_name` 只读取 Source Registry 当前 `name`，不读取或要求 Provider Configuration；Source Identity 保留时即可取得当前名称。
2. **统一 Candidate Projection**
   - `materialize.py::_projection` 对 Local / Remote 一律按 `candidate.source_id` 查询 Source Registry。
   - 不从 `source_url`、域名、文件名或 `provider_type` 推导来源名称；不在 Candidate 对象中保存 `source_name` 快照。
   - 投影包含 `candidate_id / thumbnail / display_name / source_name / origin`，规格字段继续作为详情数据；不包含 `source_id / icon_id / fetch_locator / provider_type / metadata`。
3. **统一建议文件名与 Save**
   - 新增 `_suggested_filename`，Remote 已有合法扩展名时保留并规范为单层文件名；无扩展名 slug 或不支持的扩展名，按 Materialization 已验证的 `asset.format` 生成扩展名。
   - Materialize Projection 与 `save_candidate` 共用同一函数；Local Candidate 原样保留正式文件名，不重新推导。
4. **测试覆盖**
   - `test_materialize.py`：覆盖 Remote 来源名称、来源改名后的缓存重新投影、来源名不受 URL / Provider 别名影响、字段白名单、Local 文件名保留，以及无扩展名候选的预览 / Save 名称一致。
   - `test_candidates.py`：确认 Remote Candidate 保留 `source_id`，且不保存 `source_name` 快照。
   - `test_api_providers.py`：Iconify 从搜索、物化到保存的完整链路，确认投影文件名与正式入库文件名一致，来源仍为对应 Source。
5. **实际修改文件**
   - `app/icon_library/materialize.py`
   - `app/icon_library/source.py`
   - `app/icon_library/candidates.py`（仅补充 Candidate 身份契约说明；现有来源身份字段结构已符合要求）
   - `app/tests/test_materialize.py`
   - `app/tests/test_candidates.py`
   - `app/tests/test_api_providers.py`
6. **回归验收**
   - GitHub Actions 全量 pytest：**642 passed / 6 failed**，27.96s（[Run 48977082445](https://github.com/theccvast/personal-icon-repository/actions/runs/48977082445)）。
   - 相比 E-001 的 641 passed / 6 failed，新增测试通过，未增加失败；6 项仍为既有 Thumbnail / Notification / Search 失败。
   - 本任务未修改 UI，不涉及浏览器手动 UI 验收。


### E-003 Candidate Resolve 不泄露内部定位

**涉及文件：**
- app/icon_library/api/search.py
- app/tests/test_search_api.py

**实施：**
1. 检查 /api/candidate/resolve 的实际调用方。
2. 若保留该 API，只返回完成 Resolve 所必需的状态和行为属性。
3. 不返回 icon_id、source_id、fetch_locator、Provider config。
4. Remote Candidate 的内部 locator 只由 PIR 后端通过 candidate_id 在 Candidate Group Store 中读取。
5. Local Candidate 的 existing icon_id 只由 PIR 后端使用。
6. 不因 Resolve API 清理而破坏 Browser Submit 的 bookmark.icon=candidate_id 契约。

**验收：**
- Local / Remote Resolve 均可判断有效性。
- API 响应不含内部 Icon ID 或 Remote locator。
- 失效 Candidate / 过期 Group 仍按现有错误语义返回。

**实施结果（2026-12-12）：已完成**

1. **调用方核对**
   - 检查 `app/icon_library/api/browser.py`、`browser-extension/popup/popup.js` 及现有 API 测试。
   - Browser Submit 使用 `CandidateGroupStore.locate_candidate(candidate_id)` 在后端完成候选定位并调用 Save；未调用 `/api/candidate/resolve`。
   - Browser Submit 继续提交 `bookmark.icon=candidate_id`，契约未改变。
   - 当前管理页静态 JS 与浏览器插件均未发现对 Resolve API 的调用；保留该 API 以兼容现有外部调用，不删除路由。
2. **Local Resolve**
   - 后端仍使用 Candidate 内部 `icon_id` 查询图标有效性。
   - 响应仅返回 `resolved`、`origin`、`candidate_id`；移除 `icon_id` 与重复的 `display_name`。
3. **Remote Resolve**
   - 后端仍使用 Candidate Group Store 中的物化状态判断候选是否可用。
   - 响应仅返回 `resolved`、`origin`、`candidate_id`；移除 `fetch_locator` 与重复的 `display_name`。
   - `source_id`、`provider_type`、Locator 和临时文件路径均不进入 Resolve 响应。
4. **测试覆盖**
   - Local Resolve：验证成功响应精确字段白名单。
   - Remote Resolve：新增已物化成功响应测试，验证精确字段白名单。
   - Remote 未物化：继续返回原有 `candidate_not_materialized` 错误。
   - 原有候选不存在、Group 不存在、Group 过期等错误路径保持不变。
5. **实际修改文件**
   - `app/icon_library/api/search.py`
   - `app/tests/test_search_api.py`
6. **回归验收**
   - GitHub Actions 全量 pytest：**643 passed / 6 failed**，26.54s（[Run 48978936165](https://github.com/theccvast/personal-icon-repository/actions/runs/48978936165)）。
   - 相比 E-002 的 642 passed / 6 failed，新增测试通过，失败数量未增加；6 项仍为既有 Thumbnail / Notification / Search 失败。
   - 未修改 Browser Submit 与 UI，不需要新增浏览器手动验收。


### E-004 Browser Hint 进入可选择 Candidate

**涉及文件：**
- app/icon_library/search/context.py
- app/icon_library/candidates.py
- app/icon_library/materialize.py
- app/icon_library/remote_fetch.py
- app/icon_library/api/browser.py
- app/tests/test_browser_context_fields.py
- app/tests/test_browser_api.py
- app/tests/test_remote_fetch.py
- app/tests/test_materialize.py
- app/tests/test_search.py（同步更新 Browser Hint 对象契约）

**实施：**
1. 修正 icon_hints 的内部类型与校验，使其能够保留 PRD 规定的 URL、rel、sizes、type 等页面事实；当前 popup 发送的是对象列表，不得错误地按普通字符串处理。
2. Browser Native favicon 仍优先；有效时不额外扫描 DOM / Manifest。
3. Browser Native 不可用时，继续只读取页面显式声明的 DOM / Manifest Hint。
4. 所有经过确定性去重的 Hint 均提交 PIR；不新增爬虫、路径猜测或最佳图标算法。
5. 将 Hint 转成 Candidate Group 中可选择的临时候选；不注册 Browser Provider，不创建 Browser Source Type。
6. Browser Hint Candidate 的 source_id 固定为 Upload ID。
7. Browser Hint Candidate 的 Fetch 必须显式使用 FetchContext.BROWSER_AUTO_HINT，并传入当前页面 page_url。
8. 不允许 Browser Hint 因 provider_type 为空而错误落入 API_PROVIDER_ASSET。
9. 普通 LAN Hint 只有在当前页面属于 LAN 且目标与页面合理关联时才允许 Fetch。
10. 公网页面不得借 Hint 访问无关内网；Loopback、Link-local、Multicast、Unspecified、Reserved、Metadata 等危险目标仍禁止。
11. 用户选择 Git / API / Resolver Candidate 时仍归对应 Source；不能因为通过 Browser Extension 提交就统一归 Upload。
12. 用户选择 Local Candidate 时保留原 source_id。
13. 未被用户选择的 Hint / Candidate 不创建正式 Icon，随 Candidate Group 生命周期清理。

**验收：**
- Browser Native Hint 可成为可选择候选并归 Upload。
- DOM / Manifest 多 Hint 均可进入候选列表。
- 公网页面无法利用 Hint 访问无关私有 LAN。
- 合法 LAN 页面可按既有安全规则访问关联 LAN 图标。
- 特殊危险地址仍被拒绝。
- Git / API / Resolver / Local Candidate 来源映射不受影响。
- Candidate Group 关闭或过期后临时文件清理。

**实施结果（2026-12-12）：已完成**

1. **Hint 输入契约与校验**
   - `CanonicalSearchContext.icon_hints` 从字符串列表调整为结构化对象列表。
   - 保留 `url`、`rel`、`sizes`、`type`；仅接受 HTTP(S)、有效主机与有效端口，拒绝凭据 URL、非 HTTP(S)、空值、超长 URL 和错误类型。
   - 去除不参与 HTTP Fetch 的 fragment，并按规范化 URL 确定性去重；不设置任意 Hint 数量上限，所有有效去重 Hint 均可进入候选流程。
2. **Browser 发现行为核对**
   - 检查 `browser-extension/popup/popup.js` 与 `browser-extension/chromium/page-hints.js`。
   - 现有实现已满足 Native favicon 优先：Native favicon 为有效 HTTP(S) URL 时只提交该 Hint，不额外扫描 DOM / Manifest。
   - Native 不可用时，只读取页面显式声明的 DOM / Manifest 图标；URL 在浏览器侧规范化并去重。该部分已有实现符合本任务要求，无需改写。
3. **Candidate 接入**
   - Browser Extension 的有效 Hint 被转换为 Candidate Group 中的临时候选，使用普通 Remote Candidate 物化流程。
   - Candidate 内部单独标记 `fetch_context=browser_auto_hint` 与当前页面 `page_url`；不创建 Browser Provider 或 Browser Source Type。
   - Browser Hint 的 `source_id` 固定为 `UPLOAD_SOURCE_ID`；`provider_type` 保持为空，不会误走 API Provider Fetch。
4. **Fetch 与 LAN 安全**
   - Browser Hint 明确使用 `FetchContext.BROWSER_AUTO_HINT`，并把当前页面 `page_url` 传入 Remote Fetch。
   - 普通 LAN 目标仅在当前页面主机所有 DNS 解析地址均属于普通 LAN，且目标与页面同主机或同可注册主域时允许访问。
   - 公网页面不能借 Hint 访问无关私有 LAN；混合公网 / 内网 DNS 解析结果不放行。
   - Loopback、Link-local、Multicast、Unspecified、Reserved 与 Metadata 地址继续由统一危险地址规则拒绝。
5. **统一入库与生命周期**
   - Browser Hint 保存时仅允许使用固定 Upload Identity；Upload Source 不经过 Provider Configuration 校验。
   - Browser Submit 仍以 `candidate_id` 定位候选；只有用户提交后才执行正式 Publish。
   - 新增测试确认 Browser Init 只创建临时候选，不提前创建正式 Icon。
   - Candidate Group 关闭或过期时，Browser Hint 的临时原图与缩略图均由既有 Group Store 生命周期机制清理。
   - Git / API / Resolver Candidate 仍使用各自 Source Identity；Local Candidate 保留原 `source_id`，原有来源映射测试继续通过。
6. **测试覆盖与修改文件**
   - 新增结构化 Hint 字段保留、非法 Hint 过滤、重复 Hint 去重、超过 50 条仍完整接收等测试。
   - 新增多 Hint Candidate、Upload 归属、显式 FetchContext / page_url、正式入库时机、关闭 / 过期临时文件清理测试。
   - 新增公网到无关 LAN 拦截、关联 LAN 放行、无关 LAN 拦截、非法 page_url 与危险地址拦截测试。
   - 更新 `app/tests/test_search.py` 中原有 Browser Hint 字符串契约断言。
   - 实际修改：`app/icon_library/search/context.py`、`candidates.py`、`materialize.py`、`remote_fetch.py`、`api/browser.py`，以及 `app/tests/test_browser_context_fields.py`、`test_browser_api.py`、`test_remote_fetch.py`、`test_materialize.py`、`test_search.py`。
7. **全量 CI 验收**
   - GitHub Actions 全量 pytest：**658 passed / 6 failed**，21.54s（[Run 48981995258](https://github.com/theccvast/personal-icon-repository/actions/runs/48981995258)）。
   - 相比 E-003 的 643 passed / 6 failed，新增 15 项测试全部通过，失败数量未增加。
   - 剩余 6 项仍为既有 Thumbnail 4 项、Notification 1 项、Search 1 项；没有新增失败。


### E-005 Browser Extension Candidate 展示与提交

**涉及文件：**
- browser-extension/popup/popup.js
- browser-extension/popup/popup.html
- browser-extension/popup/popup.css
- app/icon_library/api/browser.py
- app/tests/test_browser_api.py

**实施：**
1. Candidate 卡片显示 thumbnail、完整 display_name、source_name。
2. 不再将 origin=local/remote 作为来源名称展示。
3. candidate_id 仅作为 radio / 内部状态保存，用户不可见。
4. 不显示 source_id、icon_id、fetch_locator。
5. Bookmark 最终提交继续使用 bookmark.icon=candidate_id。
6. overrides 继续只包含用户明确修改的 filename / force_overwrite。
7. 不向 Browser Extension 增加 source_id 或 fetch_locator 提交字段。
8. Browser Submit 继续在 PIR 后端 Resolve Candidate、执行保存，然后由 Homepage Adapter 写 Bookmark。
9. Homepage Adapter 不接收 Source ID，不承担来源判断。

**验收：**
- Browser Extension 卡片三项展示信息完整。
- 最终提交不携带 source_id / icon_id / fetch_locator。
- Browser Submit 根据 Candidate 后端上下文写入正确 source_id。
- Homepage YAML 不新增 Source / Candidate 内部字段。
- 既有 Bookmark、Preflight、Safe Write 测试通过。

**实施结果（2026-12-12）：已完成**

1. **Candidate 卡片展示**
   - 缩略图通过 Candidate Projection 的 `thumbnail` 获取。
   - 卡片主文本使用完整 `display_name`，来源副文本使用后端 Projection 提供的 `source_name`。
   - 不再把 `origin=local/remote` 当作来源名称。
   - 文件名与来源名使用 DOM `textContent` 写入，不再通过 HTML 字符串插值渲染。
   - 增加完整文件名换行样式和候选区可访问标签。
2. **Candidate ID 与内部字段**
   - `candidate_id` 只作为 radio 的 value 和前端内部选择状态；不显示在卡片或成功提示中。
   - 选择状态按 `candidate_id` 保存，不再依赖当前数组下标。
   - 前端不显示 `source_id`、正式 `icon_id` 或 `fetch_locator`。
   - Browser Submit 成功响应调整为 `saved` 与 `homepage` 状态，不再向扩展返回 `icon_id` / `stable_url`；前端成功提示不暴露内部 ID。
3. **提交字段与后端来源决策**
   - Bookmark 请求继续使用 `bookmark.icon = candidate_id`。
   - 前端只在用户实际修改文件名时提交 `overrides.filename`；不发送 `source_id`、`icon_id` 或 `fetch_locator`。
   - Browser Submit 仅用 Candidate ID 定位后端 Candidate Group，并调用既有 `materialize.save_candidate`；正式来源身份继续由后端 Candidate 上下文解析。
   - 增加伪造 `source_id`、`icon_id`、`fetch_locator` 请求字段的回归测试，确认这些客户端字段不影响实际 Upload 来源归属。
4. **Homepage Adapter 边界**
   - Browser Submit 只向 Homepage Adapter 传递 Bookmark 所需的 group、name、href、正式 Icon ID、description / abbr。
   - Homepage Adapter 不接收 Candidate ID、Source ID 或 Fetch Locator，也不承担来源判断。
   - 增加完整 Browser Submit → Homepage YAML 测试，确认 YAML 不写入 `source_id`、`candidate_id`、`fetch_locator`、`icon_id` 等内部字段。
5. **分页与选择状态**
   - 加载更多时追加候选，不覆盖已经显示的卡片；已选 Candidate 保持选中。
   - 缓存已获取的缩略图 URL，避免每次翻页重新请求之前的缩略图。
   - 修复首次搜索后“加载更多”按钮的显示条件。
6. **修改文件**
   - `browser-extension/popup/popup.js`
   - `browser-extension/popup/popup.html`
   - `browser-extension/popup/popup.css`
   - `app/icon_library/api/browser.py`
   - `app/tests/test_browser_api.py`
7. **全量 CI 验收**
   - GitHub Actions 全量 pytest：**659 passed / 6 failed**，25.06s（[Run 48983441421](https://github.com/theccvast/personal-icon-repository/actions/runs/48983441421)）。
   - 相比 E-004 的 658 passed / 6 failed，本项新增的 Homepage YAML 隔离测试通过，失败数量未增加。
   - 剩余 6 项仍为既有 Thumbnail 4 项、Notification 1 项与 Search 1 项；没有新增失败。


---

## 8. Phase F — 统一 Candidate Save 与 Source Browse

### F-001 管理页 Candidate Save API

**涉及文件：**
- app/icon_library/api/search.py
- app/icon_library/materialize.py
- app/tests/test_search_api.py

**实施：**
1. 现有 materialize.save_candidate 已经是统一后端保存服务；本次复用它，不新建重复的 save_candidate_by_id 服务。
2. 新增管理页 POST /api/candidate/save。
3. 请求只接收 group_id、candidate_id、可选 filename、可选 force_overwrite。
4. 不接受 source_id、icon_id、fetch_locator 或客户端构造的来源信息。
5. API 从 Candidate Group Store 获取真实 Candidate，再调用 materialize.save_candidate。
6. Local Candidate 仍返回既有 Icon ID，不创建第二份资产。
7. Remote Candidate 复用 Temporary Original，不第二次 Fetch。
8. Save 失败时 Candidate Group 保持现有失败语义；成功后按现有规则关闭 Group 并释放临时资源。
9. Browser Submit 继续调用同一个 materialize.save_candidate 函数，不复制保存逻辑。

**验收：**
- 管理页 API 可保存 Local / Remote Candidate。
- Local Candidate 不复制对象。
- Remote Candidate 不二次 GET。
- 来源始终由后端 Candidate 上下文决定。
- 伪造 source_id / locator 不影响结果。
- Browser Submit 与管理页 Save 的 Publish 行为一致。

**实施结果（2026-12-12）：已完成**

1. **管理页 Save API**
   - 新增 `POST /api/candidate/save`，放在既有 Search / Candidate API 模块。
   - 请求体必须为 JSON 对象，只允许 `group_id`、`candidate_id`、`filename`、`force_overwrite` 四个字段。
   - 必需 ID 做非空字符串校验；`filename` 仅允许字符串；`force_overwrite` 仅允许布尔值。
   - 额外字段直接返回 `unexpected_fields`，明确拒绝客户端传入 `source_id`、`icon_id`、`fetch_locator` 等来源信息。
2. **后端 Candidate 定位与统一保存**
   - 先从 Candidate Group Store 校验 Group 存在及未过期，再在指定 Group 内定位 Candidate。
   - 不接受客户端构造的 Candidate 或来源数据；只将 Group / Candidate ID 与用户明确的文件名、覆盖选项传给既有 `materialize.save_candidate`。
   - 不新增第二套 Save Service，也不修改 `materialize.py`：已有服务已负责 Local 复用、Remote Temporary Original 发布、来源身份校验、冲突处理和成功后的 Group 清理。
3. **Local Candidate**
   - API 返回原有 `icon_id`，不执行第二次 Publish。
   - 新增 API 集成测试，核对数据库仍只有原图标记录，且来源身份不变。
4. **Remote Candidate**
   - API 直接使用 Candidate Group 中已物化的 Temporary Original。
   - 新增测试将 `fetch_remote_asset` 设置为禁止调用，验证保存不产生第二次 Fetch。
   - 核对入库记录的 `source_id` 来自后端 Candidate，`source_url` 来自已物化资产的最终 URL。
5. **失败、重试与覆盖**
   - 文件名冲突且未授权覆盖时返回既有 Save 错误，Candidate Group 和 Temporary Original 均保留。
   - 用户显式传入 `force_overwrite=true` 后可重试成功；保留原 Icon ID，同时按本次 Candidate 的来源身份更新记录。
6. **Browser Submit 一致性**
   - Browser Submit 保持原有调用，继续使用同一个 `materialize.save_candidate`；没有复制 Publish / Save 逻辑。
   - 管理页 API 与 Browser Submit 共享相同的 Local / Remote 保存服务及其来源校验、临时资产复用、成功清理规则。
7. **修改文件**
   - `app/icon_library/api/search.py`
   - `app/tests/test_search_api.py`
   - `app/icon_library/materialize.py` 已审查并复用，未修改。
8. **全量 CI 验收**
   - GitHub Actions 全量 pytest：**667 passed / 6 failed**，31.86s（[Run 48984725457](https://github.com/theccvast/personal-icon-repository/actions/runs/48984725457)）。
   - 相比 E-005 的 659 passed / 6 failed，本项新增 8 项测试全部通过。
   - 失败仍为既有 Thumbnail 4 项、Notification 1 项、Search 1 项；失败项与 E-005 完全相同，没有引入新失败。


### F-002 Source Browse 转入 Candidate Group

**涉及文件：**
- app/icon_library/api/sources.py
- app/icon_library/candidates.py
- app/icon_library/materialize.py
- app/tests/test_source_store.py
- app/tests/test_github_source.py
- app/tests/test_icons_api.py
- app/tests/test_source_browse_api.py（新增）

**实施：**
1. 保留现有 GET /api/sources/{id}/browse 入口，但不再返回 asdict(RawResult)。
2. 必须确认 Source Identity 存在、Provider Configuration 存在且 enabled=true。
3. 必须确认 Provider 实际实现 browse；否则返回 provider_not_browsable。
4. 调用现有 Provider.browse，取得 RawResult。
5. 校验每条 RawResult 归属当前 Source；不得接受 Provider 返回的其他 Source ID。
6. RawResult 进入现有 Hard Filter 和 Candidate Group Store。
7. Browse 不调用 Local Search，不构造虚假的 Search Context，不执行与查询词无关的 Soft Evaluation；保持 Provider Browse 顺序。
8. 复用现有 Candidate ID、Candidate Group TTL、Materialization、Temporary Original、Thumbnail 和 Candidate Projection。
9. 首批只物化当前需要展示的范围；失败按现有 Materialization 规则跳过并补位。
10. 响应统一返回 group_id、items、position、total。
11. 后续分页复用 POST /api/search/next；不新增第二套 Browse 分页系统。
12. Browse 保存复用 F-001 的管理页 Save API。
13. 取消 Browse 复用 POST /api/search/cancel。

**能力边界：**
- 当前 GitHub Provider 有 browse，可提供 Source Browse。
- 当前 Iconify / Grida / Open Icon Provider 没有 browse，不因其存在 Catalog API 就强制新增 Browse。
- 当前 URL Resolver 不具备无输入 Browse，不增加空输入浏览。
- 不建设通用 Capability Matrix。

**验收：**
- Git Browse 返回可物化 Candidate Card，不再返回 RawResult。
- Browse Candidate 有正确 source_name。
- Browse Candidate 保存后 source_id 为对应 Git Source。
- Browse 只能使用启用且有配置的来源。
- Query-only API / Resolver 不显示 Browse。
- 分页、取消、Group 过期和临时资源清理通过测试。

**实施结果（2026-12-12）：已完成**

1. **保留 Browse 入口并统一响应**
   - 保留 `GET /api/sources/{id}/browse`，移除 `asdict(RawResult)` 直接返回。
   - 成功响应统一为 `group_id`、`items`、`position`、`total`。
   - 首批复用 `materialize.DEFAULT_TARGET` 物化 10 个 Candidate；`position` 表示已扫描位置，`total` 为 Hard Filter 后的 Candidate 总数。
2. **Source / Provider 能力校验**
   - 通过 `source.get_configured_source` 确认 Source Identity 存在且 Provider Configuration 尚未移除。
   - 额外要求 `enabled == 1`；停用来源返回 `source_disabled`。
   - 使用 `callable(provider.browse)` 判断 Provider 是否真正实现 Browse；不支持时返回 `provider_not_browsable`。
   - 当前 GitHub Provider 可 Browse；Iconify / Grida / Open Icon 与 URL Resolver 不因具备其他检索能力而被强制开放 Browse。
3. **独立 Browse Candidate Group 构建**
   - 在 `candidates.py` 新增 `build_source_browse_candidate_group`。
   - 每条 RawResult 在 Hard Filter 之前校验类型、Source ID、Provider Type、显示名称、Fetch Locator 和 Metadata。
   - 任何结果携带其他 Source ID 时，整次 Browse 返回 `source_identity_mismatch`，不静默改写身份，也不混入其他来源结果。
   - 只执行现有 `evaluation.hard_filter_remote`；按 Provider 原始顺序生成 Remote Candidate 并写入 Candidate Group Store。
   - 不调用 Local Search、不构造 Search Context、不执行 Soft Evaluation；不改变 Provider Browse 顺序。
4. **复用 Candidate / Materialization / Projection**
   - Candidate ID、Group TTL、Source Name 实时读取、Remote Fetch 安全上下文、Temporary Original、Thumbnail 和 Candidate Projection 均沿用现有实现。
   - 首批通过 `materialize.materialize_range_until` 按需物化；单项失败仍按现有规则跳过并补位。
   - 不修改 `materialize.py`：F-002 直接复用其既有物化服务。
5. **复用统一分页、保存与取消**
   - 后续分页直接使用 `POST /api/search/next`，没有新增 Browse 分页实现。
   - 保存直接使用 F-001 的 `POST /api/candidate/save`；集成测试确认入库 `source_id` 来自 Browse Candidate，保存不重新 Fetch。
   - 取消直接使用 `POST /api/search/cancel`；确认 Group 关闭后 Temporary Original 与 Thumbnail 均清理。
   - Group 过期后，统一分页返回 `group_not_found`；Candidate Sweeper 按现有 TTL 规则清理临时资源。
6. **测试修改**
   - `test_source_store.py`：验证来源 browsable 派生状态、Browse 顺序不经 Soft Evaluation、跨 Source 结果在 Hard Filter 前被拒绝。
   - `test_github_source.py`：验证 GitHub Browse 顺序、Source ID 与 Provider Type。
   - 新增 `test_source_browse_api.py`：覆盖 Candidate Card、F-001 保存、共享分页、Search / Soft Evaluation 不调用、取消、TTL 清理、停用 / 配置移除 / 不可 Browse Provider、跨 Source 结果拒绝。
   - `test_icons_api.py`：将旧 Browse 测试更新为新的 Candidate Projection 响应契约。
7. **修改文件**
   - `app/icon_library/api/sources.py`
   - `app/icon_library/candidates.py`
   - `app/tests/test_source_store.py`
   - `app/tests/test_github_source.py`
   - `app/tests/test_icons_api.py`
   - `app/tests/test_source_browse_api.py`（新增）
   - `app/icon_library/materialize.py` 已审查并复用，未修改。
8. **全量 CI 验收**
   - GitHub Actions 全量 pytest：**676 passed / 6 failed**，29.34s（[Run 48987247336](https://github.com/theccvast/personal-icon-repository/actions/runs/48987247336)）。
   - 与 F-001 的 667 passed / 6 failed 相比，本项新增 9 项测试全部通过，失败数量未增加。
   - 6 项失败与 F-001 完全相同：Thumbnail 4 项、Notification 1 项、Search 1 项；未由 F-002 引入。


### F-003 Source Browse 前端接线

**涉及文件：**
- app/icon_library/static/js/sources.js
- app/icon_library/templates/sources.html
- app/icon_library/static/css/app.css
- app/icon_library/templates/base.html（静态资源缓存版本）
- app/icon_library/api/icons.py（Source Registry 名称投影）
- app/icon_library/static/js/icons.js（优先显示 source_name）
- app/tests/test_source_browse_api.py
- app/tests/test_source_browse_ui.py（新增）
- Candidate 卡片使用本页最小渲染逻辑；当前没有可直接复用的管理页 Candidate 渲染器，不额外抽象通用组件。

**实施：**
1. 点击 Browse 后打开候选展示区，不再 alert 候选数量。
2. 使用 Candidate Projection 展示预览、完整文件名、来源名称。
3. 保存动作只提交 group_id、candidate_id 和用户明确的文件名 / 覆盖参数。
4. 保存成功后关闭 Candidate Group，返回本地仓库并刷新图标列表。
5. 用户取消或离开 Browse 时关闭 Group。
6. 加载更多复用 /api/search/next。
7. 只对 browsable=true 的来源显示 Browse。
8. 不为 API / Resolver 制造 Browse 入口。
9. 不改变已冻结的 UI 布局和视觉规格。

**验收：**
- Source Browse 可查看、翻页、保存和取消。
- 预览与最终文件名一致。
- Browse 页面没有 source_id / fetch_locator 等内部字段。
- 保存后本地 Icon 列表显示正确 Source.name。

**实施结果（2026-12-12）：已完成**

1. **Browse 候选展示**
   - 点击 Browse 后打开 Candidate 展示弹窗，移除原有 `alert` 候选数量提示。
   - 直接使用 F-002 Candidate Projection：显示缩略图预览、完整文件名、Source.name，以及格式 / 尺寸 / 文件大小。
   - 只在 `browsable === true` 时渲染 Browse 入口；不为 API Provider / URL Resolver 添加入口。
   - 使用现有 `modal-lg`、`icon-card`、主题色和响应式规则；没有改动来源管理页原有主体布局。
2. **文件名与保存**
   - 每张 Candidate Card 的文件名输入框默认使用 Projection 的 `display_name`。
   - 用户编辑时，同步更新卡片文件名预览和图片 alt；加载更多重新渲染时保留已编辑值。
   - 保存请求只提交 `group_id`、`candidate_id`、`filename`、`force_overwrite`；不提交 `source_id`、`fetch_locator` 或其他来源身份信息。
   - 首次保存显式使用 `force_overwrite: false`；仅在后端返回 `conflict_name_exists` 后，经用户确认才以 `force_overwrite: true` 重试。
   - 保存成功复用 F-001 Save API；后端负责关闭 Candidate Group 和清理临时资源，前端关闭弹窗并跳转 `/icons`，重新加载本地 Icon 列表。
3. **分页与 Group 生命周期**
   - 加载更多复用 `POST /api/search/next`，沿用 F-002 的 `position` / `total`，不创建 Browse 专属分页。
   - 取消按钮、关闭按钮、弹窗背景、Escape 均关闭 Browse 并调用 `POST /api/search/cancel`。
   - 页面离开时使用 `sendBeacon` 关闭已建立的 Group；普通取消请求同时使用 `keepalive`，避免导航时请求被直接中断。
   - Browse 初始请求尚未返回时若用户已关闭弹窗，响应到达后立即取消新建的 Group。
4. **Source.name 在本地图标列表中的显示**
   - `GET /api/icons` 查询通过 `icon.source_id` LEFT JOIN Source Registry，增加实时 `source_name` 字段。
   - `icons.js` 优先显示 `source_name`，旧 `library_name` 仅保留兼容回退。
   - 本次不改动旧来源筛选语义、兼容字段清理或 `/api/libraries`；这些仍由 G-001 / G-002 / G-003 完整处理。
5. **测试**
   - 扩展 `test_source_browse_api.py`：验证 Browse 保存后，`GET /api/icons` 返回 Source Registry 中的自定义 Source.name。
   - 新增 `test_source_browse_ui.py`：验证 Browse 入口能力门控、Candidate Projection 字段边界、共享分页 / 取消 / 保存 API、严格保存 payload、文件名预览同步、静态资源缓存版本。
   - UI 测试还执行 `node --check` 检查 `sources.js` 语法；本次 CI 中该检查正常通过。
6. **修改文件**
   - `app/icon_library/static/js/sources.js`
   - `app/icon_library/templates/sources.html`
   - `app/icon_library/static/css/app.css`
   - `app/icon_library/templates/base.html`
   - `app/icon_library/api/icons.py`
   - `app/icon_library/static/js/icons.js`
   - `app/tests/test_source_browse_api.py`
   - `app/tests/test_source_browse_ui.py`（新增）
7. **全量 CI 验收**
   - GitHub Actions 全量 pytest：**681 passed / 6 failed**，30.28s（[Run 48990459072](https://github.com/theccvast/personal-icon-repository/actions/runs/48990459072)）。
   - 与 F-002 的 676 passed / 6 failed 相比，本项新增的 5 项测试全部通过，失败数量未增加。
   - 6 项失败仍为既有 Thumbnail 4 项、Notification 1 项、Search 1 项；未由 F-003 引入。
8. **手动浏览器验收边界**
   - 本次 CI 覆盖 UI 静态契约与 JavaScript 语法，未执行真实浏览器手工交互验收。
   - 按总清单依赖，浏览器端 Source Browse / Save / Cancel 手动验收仍统一留在 H-005；不得将其提前记为已手动通过。


---

## 9. Phase G — Icon API、Source API 与管理 UI

### G-001 Icon API 改为 Source Registry 关联

**涉及文件：**
- app/icon_library/api/icons.py
- app/icon_library/source.py
- app/tests/test_icons_api.py

**实施：**
1. 删除 _source_label(source_url)。
2. 删除 _source_hosts(paths)。
3. Icon 列表查询通过 icon.source_id 关联 source.name。
4. 返回 source_id 和 source_name；不返回 library_id、library_name、source_path 等旧字段。
5. source_url 仍可作为资源事实字段保留，但不得用于分类或来源筛选。
6. source 筛选参数继续使用当前 API 参数名时，其值必须是完整 Source ID，并通过等值条件过滤 icon.source_id。
7. Upload 筛选使用固定 Upload Source ID，不再使用字符串 upload 特判。
8. Source 配置移除后，历史 Icon 仍能通过 Source Registry 读取来源名称并被筛选。
9. 同 host 不同 Source 必须分开；同一 Source 下不同 host 不得被拆分。
10. 不改变 status / q / initial / pagination 的既有语义。

**验收：**
- source_id 精确筛选。
- source_name 来自 Registry。
- 同 host 不会错误合并。
- 配置移除后历史 Icon 仍可显示和筛选。
- source_url 仍可用于资源详情与 Local Search 相关性，但不参与来源归属。

**实施结果（2026-12-12）：已完成**

1. **来源归属与响应投影**
   - 删除 `_source_label(source_url)`，不再从 URL host 或 NULL 值派生来源名称 / 来源类别。
   - 删除 `_source_hosts(paths)`，彻底移除按 Provider 配置 host 汇总来源的筛选路径。
   - `GET /api/icons` 通过 `icon.source_id = source.source_id` JOIN Source Registry，直接读取当前 `source.name`。
   - 每个 Icon 返回 `source_id`、`source_name`；移除 `library_id`、`library_name`、`source_path`。保留 `source_url` 作为实际资源 URL 字段。
   - 使用 INNER JOIN：正式 Icon 受 Source 外键约束，Source Identity 永久保留；Provider Configuration 移除不会移除 Registry 行。
2. **精确来源筛选**
   - 保留既有查询参数名 `source`；空值 / `all` 表示不过滤。
   - 其他非空值必须是完整 Source ID，经 `normalize_external_id` 规范化后使用 `icon.source_id = ?` 等值过滤；不再按 URL host 匹配。
   - `source=upload` 旧字符串特判被移除；Upload 使用固定 ID `S_00000000` 作为筛选值。
   - 合法格式但不存在的 Source ID 返回空结果；格式无效或非 Source 类型 ID 返回 400 `invalid_source_id`。
3. **查询语义保持**
   - `status`、`q`、`initial`、`page`、`page_size` 继续使用原有条件与分页逻辑；仅为 JOIN 查询消除字段歧义，对 Icon 列字段增加 `icon.` 限定。
   - `source_url` 不参与来源归属 / 筛选，仍作为响应资源事实字段保留，现有 FTS / Local Search 使用不变。
4. **Source Store 检查**
   - 检查 `source.py`：已有 `get_source_name()` 直接读取永久 Source Registry 的 `name`，不要求 Provider Configuration 存在；`remove_provider_configuration()` 只将配置字段置空，不删除 Source Identity。
   - 因此本任务不重复添加 Registry 查询接口；图标列表使用单条 SQL JOIN，避免逐 Icon 调用 `get_source_name()` 产生 N+1 查询。Source Store 无需修改。
5. **新增测试**
   - Upload 图标返回固定 `S_00000000` 与 Registry 名称 `Upload`，且响应不再包含三个旧来源字段。
   - 同 host 的两个 Source 按各自 Source ID 严格分离。
   - 同一个 Source 的多个不同 host 图标仍归属同一个 Source。
   - Upload 只接受固定 Source ID；旧 `source=upload` 返回 `invalid_source_id`。
   - 移除 Provider Configuration 后，历史 Icon 仍能按 Source ID 筛选、显示原 Source.name，并保留原 `source_url`。
6. **修改文件**
   - `app/icon_library/api/icons.py`
   - `app/tests/test_icons_api.py`
   - `app/icon_library/source.py` 已审查，无需修改；原因见上方 Source Store 检查。
7. **全量 CI 验收**
   - GitHub Actions 全量 pytest：**685 passed / 6 failed**，25.08s（[Run 48992476677](https://github.com/theccvast/personal-icon-repository/actions/runs/48992476677)）。
   - 相比 F-003 的 681 passed / 6 failed，本项新增的 4 项来源身份测试全部通过，失败数量未增加。
   - 6 项失败仍为既有 Thumbnail 4 项、Notification 1 项、Search 1 项；未由 G-001 引入。
8. **后续依赖**
   - 当前 `/api/libraries` 兼容路由及其前端调用尚未删除；由 G-002 迁移到 `/api/sources` 后删除。
   - 图标管理页 Source Filter 的静态 Upload 选项和旧字段依赖由 G-003 统一迁移；本任务不提前展开 UI 改造。


### G-002 迁移 /api/libraries 兼容调用并删除兼容端点

**涉及文件：**
- app/icon_library/api/icons.py
- app/icon_library/static/js/icons.js
- app/icon_library/static/js/checks.js
- app/icon_library/static/js/settings.js
- app/icon_library/static/js/app.js
- app/tests/test_icons_api.py
- app/tests/test_api_surface.py

**实施：**
1. icons.js 的 loadSources 从 /api/libraries 改为 /api/sources，读取响应中的 items。
2. 图标来源下拉选项 value 使用 source_id、label 使用 Source.name；按 Source Type 分组，不从 URL 或 Provider 配置推导身份。
3. Upload、内置 API / Resolver、普通 Git、已移除配置但仍有历史 Icon 的 Source 都从 Source Registry 读取；加载失败时只保留“全部”，不再提交旧的 upload 字符串。
4. checks.js 的 Git 来源列表改从 /api/sources 读取，选项使用 source_id / name。
5. Settings 弹窗中的旧 Libraries 管理入口改为跳转现有 /sources 页面；移除依赖未注册旧 Library API 的列表、详情、同步、目录与身份修复 UI。
6. app.js 删除只供旧 Library UI 使用的 openDirPicker 及导出。
7. 扫描全部当前静态 JavaScript，确保不再调用 /api/libraries。
8. 删除 api/icons.py 中的 list_libraries_compat 路由。
9. 不因该路由删除而顺带删除 app/icon_library/api/libraries.py、sync.py、duplicate_ignore.py 等未注册旧模块；手动检查 /api/checks 与 Duplicate Ignore 的旧业务行为不在本任务恢复范围内。

**验收：**
- 当前静态 JavaScript 不再包含 /api/libraries 调用，并由测试自动扫描防回归。
- GET /api/libraries 与 POST /api/libraries 均返回 404；路由表不再注册兼容端点。
- /api/sources 返回 Source Identity 列表，包含 Upload 与已移除配置但保留身份的 Source。
- 图标来源筛选和 Git 检查来源选择使用 Source ID 与 Source.name。
- Settings 弹窗的来源管理入口跳转 /sources，不再展示旧 Libraries 同步管理 UI。
- 旧 Sync / Duplicate Ignore 后端模块仍留给 v1.0 对应任务，不在本任务删除。

**实施结果（2026-12-12）：已完成**

1. **图标来源下拉**
   - `icons.js` 改为调用 `GET /api/sources`，读取 `response.items`。
   - `source-filter` 与 `adv-source` 在加载时先清除模板内旧的静态 Upload 选项，再从 Source Registry 动态生成选项。
   - Upload / Git / API / Resolver 按 `source_type` 分组；每个选项的 value 使用 `source_id`，显示文字使用 `name`。
   - 使用 DOM 的 `textContent` 设置名称，不把 Source.name 拼入 HTML；列表加载失败时只保留“全部”，避免继续提交旧的 `source=upload`。
2. **其他前端调用**
   - `checks.js` 的 Git 来源列表改为读取 `/api/sources`，仅列出已配置的 Git Source，选项值为 Source ID、显示名称为 Source.name。
   - `settings.js` 移除旧 Libraries 列表、详情、同步、目录与身份修复 UI；设置首页的“来源管理”入口跳转现有 `/sources` 页面。
   - `app.js` 移除仅供旧 Library 管理 UI 使用的 `openDirPicker` 函数与导出。
   - 扫描当前 `app/icon_library/static/js/*.js`，已无 `/api/libraries` 调用；新增自动化测试防止回归。
3. **兼容 API 删除**
   - 从 `api/icons.py` 删除 `list_libraries_compat` 路由及仅供该路由使用的 Source 模块导入。
   - 不修改或删除 `api/libraries.py`、`api/sync.py`、`api/duplicate_ignore.py` 及旧业务包。
4. **新增 / 更新测试**
   - `test_icons_api.py`：验证 `/api/sources` 同时返回固定 Upload Identity 与配置已移除、身份仍保留的历史 Source。
   - `test_api_surface.py`：验证 GET / POST `/api/libraries` 均为 404。
   - `test_api_surface.py`：扫描所有静态 JavaScript，禁止遗留 `/api/libraries` 请求。
5. **边界说明**
   - 手动检查 UI 的旧执行 API `POST /api/checks` 仍未注册；本任务只迁移其来源列表，不恢复旧重复检查 / Duplicate Ignore 功能。该旧功能保持现状，不影响图标管理页的 Source Filter。
6. **全量 CI 验收**
   - GitHub Actions 全量 pytest：**687 passed / 6 failed**，28.41s（[Run 48995502677](https://github.com/theccvast/personal-icon-repository/actions/runs/48995502677)）。
   - 相比 G-001 的 685 passed / 6 failed，本项新增的 2 项 Source Registry / 前端残留扫描测试全部通过，失败数量未增加。
   - 6 项失败仍为既有 Thumbnail 4 项、Notification 1 项、Search 1 项；未由 G-002 引入。
7. **提交**
   - 代码提交：`bcc712f0c189f506825f0b874599ba0a3e54a603`（文档进度随后并入同一任务提交）。
### G-003 图标管理页 Source Filter 与卡片

**涉及文件：**
- app/icon_library/static/js/icons.js
- app/icon_library/templates/icons.html
- app/icon_library/api/icons.py
- 对应 UI / API 测试

**实施：**
1. sourceFilter / advSource 的 option value 改为 source_id。
2. Upload 选项使用固定 Upload Source ID。
3. 来源名称显示 Source.name。
4. 图标卡片显示后端 source_name，不从 source_url 推导。
5. 筛选来源列表来自 Source Registry，不只来自当前 enabled Provider Configuration。
6. 已移除配置但仍被 Icon 引用的 Source 继续可筛选。
7. 移除 library_id / library_name / source_path 前端状态依赖。
8. Stable URL 继续使用 Icon ID。
9. 当前 assets.py 明确不再提供 /u/、/l/ 路径；icons.js 不得继续生成这些不存在的旧链接。
10. 不为旧路径新增兼容路由；路径复制若仍出现在设置中，必须回归到 PRD 当前支持的 Stable Icon ID 链接，不得伪造新路径。
11. 不改变图标网格、卡片视觉、分页、首字母筛选和现有操作面板。

**验收：**
- Upload、Git、API、Resolver 图标均显示正确 Source.name。
- 来源筛选使用 source_id。
- 配置移除后仍能筛选历史 Icon。
- 页面不再依赖 library_* / source_path 字段。
- 复制链接不再生成 /u/ 或 /l/。
- Stable Icon ID URL 行为不回退。

### G-004 Source 管理 UI 生命周期

**涉及文件：**
- app/icon_library/static/js/sources.js
- app/icon_library/templates/sources.html
- app/icon_library/api/sources.py
- 对应 UI / API 测试

**实施：**
1. Source 列表显示 Source Identity，不因配置移除而消失。
2. 显示 Upload 内置来源行。
3. Upload 不显示启停、删除、Browse 操作。
4. 内置 Git / API / Resolver 保留 builtin 标记和现有保护规则。
5. Source.name 提供独立改名操作，调用 PATCH name。
6. 改名成功后刷新来源管理和图标卡片名称。
7. 普通可移除来源的按钮文案使用“移除配置”或同义语义，不再写“删除来源”。
8. 确认提示必须明确：移除的是远端运行配置；历史图标、Source ID 和来源名称保留。
9. 配置移除后保留来源身份行，但隐藏启停、配置编辑和 Browse 操作。
10. 同源重新添加后恢复原身份行，不新增重复行。
11. 已禁用但仍有配置的来源可以重新启用；已移除配置的来源不能通过 Toggle 恢复，必须同源重新添加。
12. Browse 入口只显示在 configured=true、enabled=true、browsable=true 的来源上。
13. Git search_dirs 编辑继续只改运行配置，不改 Source Identity。
14. API 内置 Source 仅显示管理与启停，不开放任意 API URL 创建表单。
15. Resolver 添加继续使用现有模板表单；Git 添加继续使用 Preflight。

**验收：**
- Upload 行可见且不可删除 / 禁用 / Browse。
- Source.name 可独立修改。
- 移除配置后历史身份行和历史 Icon 名称保留。
- 同源重新添加恢复原 ID / name。
- Git search_dirs 修改不改变身份。
- UI 没有“物理删除 Source”的误导语义。

---

## 10. Phase H — 测试、验收与代码残留扫描

### H-001 Schema 与 Source Identity 测试

**涉及测试：**
- app/tests/test_schema.py
- app/tests/test_source.py
- app/tests/test_ids.py
- app/tests/test_source_store.py
- app/tests/test_source_bootstrap.py（若新增）

**必须覆盖：**
- Fresh Schema v4。
- 旧 v1 / v2 / v3 明确拒绝。
- Upload 固定 ID 与保留规则。
- Source Identity 字段唯一约束。
- Source Configuration 三种合法状态。
- identity_key 规范化。
- Git repo/branch 身份差异。
- API Provider 身份差异。
- Resolver endpoint 身份差异。
- 改名不改变身份。
- 配置移除不删除身份。
- 同源恢复原 ID / name。
- 内置来源初始化幂等且不覆盖用户修改。
- Source FK / Icon FK 行为。

### H-002 Publish 与入库路径测试

**涉及测试：**
- app/tests/test_publish.py
- app/tests/test_local_publish_journal.py
- app/tests/test_upload_lifecycle.py
- app/tests/test_uploads_remote.py
- app/tests/test_materialize.py
- app/tests/test_repair.py

**必须覆盖：**
- Publish Create 必须提供 source_id。
- Publish Overwrite 必须提供 source_id。
- 外键拒绝无效来源。
- Local Upload → Upload。
- Direct URL Import → Upload。
- Git / API / Resolver Candidate → 实际 Source。
- Local Candidate → 保留原 Source。
- Restore from source → 保留原 Source。
- Upload Replace → Upload。
- Repair from Candidate → Candidate Source。
- Unknown File Import → Upload。
- Overwrite 来源更新与 hash / source_url 同事务。
- Crash Recovery 不丢失旧来源或写入半成品。
- Rename / Trash / Restore 不改变 source_id。
- Temporary Original 不发生第二次 Remote GET。

### H-003 Candidate / Browser / Browse API 测试

**涉及测试：**
- app/tests/test_candidates.py
- app/tests/test_search_api.py
- app/tests/test_browser_api.py
- app/tests/test_browser_context_fields.py
- app/tests/test_remote_fetch.py
- app/tests/test_github_source.py
- app/tests/test_resolvers.py
- Source Browse API 专项测试

**必须覆盖：**
- Local Candidate 有 source_id。
- Remote Candidate 有真实 Source Identity。
- Candidate Projection 包含 source_name。
- display_name 包含扩展名且预览 / Save 一致。
- Candidate 响应不泄露 source_id / icon_id / fetch_locator。
- Resolve API 不泄露内部定位。
- Browser Hint 归 Upload。
- Browser Git/API/Resolver 候选归实际来源。
- Browser Local Candidate 保留原来源。
- Browser Hint LAN 安全上下文与 page_url 生效。
- 未选择候选不创建正式 Icon。
- Source Browse 只接受启用且已配置的可浏览 Provider。
- Source Browse 结果进入 Candidate Group / Materialization。
- Source Browse 保存复用统一 Save。
- Browse 分页 / 取消 / 过期清理有效。

### H-004 API / UI 测试

**涉及测试：**
- app/tests/test_icons_api.py
- app/tests/test_source_store.py
- app/tests/test_api_surface.py
- app/tests/test_browser_api.py
- app/tests/test_homepage_adapter.py

**必须覆盖：**
- /api/icons source_id 精确筛选。
- Source.name 通过 Registry 查询。
- 已移除配置的 Source 仍可显示 / 筛选历史 Icon。
- /api/libraries 前端调用清零，兼容路由删除。
- Source name PATCH。
- DELETE 只移除 Provider Configuration。
- Upload / builtin 保护规则。
- Source Browse UI 展示候选而非 alert 数量。
- 管理页 Candidate Save API。
- Browser Submit 与管理页 Save 复用同一后端保存服务。
- Homepage YAML 不出现 source_id / fetch_locator / Candidate ID。

### H-005 全量回归

**执行：**
1. 先运行本阶段专项测试。
2. 再运行 app 目录全量 pytest。
3. 对比当前基线 502 passed；新增测试数量单独记录。
4. 原有测试因旧语义被替代时，更新断言并说明原因，不允许删除测试来制造通过。
5. 自动测试连续失败三次停止重复执行，进入定位与手动验证。
6. 在浏览器中手动验证 Source 管理、改名、配置移除、同源恢复、图标来源筛选、Source Browse、Candidate Save。
7. 验证 Browser Extension Native Favicon / DOM / Manifest Hint、Git/API/Resolver Candidate 选择与最终保存来源。
8. 若浏览器内网 Hint 安全场景无法在自动测试完整覆盖，必须进行有记录的手动安全验证。

**验收：**
- 全量 pytest 通过。
- CI 通过。
- 浏览器手动验收通过。
- 没有未解释的测试删减或跳过。
- 所有未完成问题有独立记录，不得勾选为完成。

### H-006 全仓来源身份残留扫描

**扫描范围：** app/icon_library、browser-extension、app/tests。

**必须扫描：**
1. 所有 INSERT INTO icon。
2. 所有改变 content_hash / source_url 的 UPDATE icon。
3. 所有 publish_create / publish_overwrite 调用点。
4. 所有 source_url 被用于来源分类、标签或筛选的代码。
5. 所有 library_id / library_name / source_path 前端依赖。
6. 所有 /api/libraries 调用和路由。
7. 所有 /u/、/l/ 旧路径构造。
8. 所有 Candidate API 序列化入口。
9. 所有 fetch_locator 暴露入口。
10. 所有物理 DELETE Source Identity 的路径。
11. 所有 Provider Browse 入口。
12. 所有 Browser Hint Fetch 上下文。

**验收：**
- 正式 Icon 不存在 NULL source_id。
- 正式创建 / 内容覆盖均经过 Publish。
- 不存在 URL host 推断来源。
- 不存在 Candidate 前端 locator 泄露。
- 不存在 Source Identity 物理删除旁路。
- Browser Hint 使用 BROWSER_AUTO_HINT 和 page_url。
- 旧 Library API / 字段 / 路径不再被当前主链依赖。

---

## 11. 端到端来源验收矩阵

| 场景 | 正式 source_id | source_url | Icon ID |
|---|---|---|---|
| 本地文件上传 | Upload | NULL | 新建 |
| 用户直接 URL 导入 | Upload | 实际最终 URL | 新建 |
| Git Candidate 新建 | 对应 Git Source | 实际获取 URL | 新建 |
| API Candidate 新建 | 对应 API Source | 实际获取 URL | 新建 |
| Resolver Candidate 新建 | 对应 Resolver Source | 实际获取 URL | 新建 |
| Browser Native / 页面 Hint 直接导入 | Upload | 实际最终 URL | 新建 |
| Browser Extension 选择 Git/API/Resolver | 对应实际 Source | 实际获取 URL | 新建 |
| Browser Extension 选择 Local | 原 Source | 原值 | 保留 |
| Local Candidate Save | 原 Source | 原值 | 保留 |
| Rename | 不变 | 不变 | 保留 |
| Trash / Restore | 不变 | 不变 | 保留 |
| 原来源恢复 | 原 Source | 本次实际最终 URL | 保留 |
| 上传替换 | Upload | NULL | 按既有 Repair 规则保留 |
| Candidate 修复 | Candidate Source | Candidate 实际 URL | 按既有 Repair 规则保留 |
| 未知文件导入 | Upload | NULL | 新建或按覆盖规则保留 |
| 移除 Provider Configuration | 不变 | 不变 | 不变 |
| 同源重新添加 | 恢复原 Source ID | 不变 | 不变 |

---

## 12. 实施依赖与推荐批次

严格依赖：

1. A-001 → A-002 → A-003 → A-004。
2. A 完成后进入 B；B-001 是 B-002～B-006 的前置。
3. B-002 / B-003 / B-004 完成后，执行 B-005 / B-006。
4. B-005 / B-006 完成后执行 B-007。
5. D-001 / D-002 完成后，才能推进 D-003～D-006 的各个入库调用方。
6. D-003 / D-004 / D-005 / D-006 按各自入口完成；D-007 在所有可达写入路径改造后执行。
7. E-001 依赖 A-003；E-002 / E-003 依赖 E-001。
8. E-004 / E-005 依赖 Upload Identity、Candidate Projection 和 Remote Fetch 安全上下文。
9. F-001 依赖 D-001 / D-002 / E-002 / E-003。
10. F-002 依赖 B-007、E-002 和 Candidate Group Store。
11. F-003 依赖 F-001 / F-002。
12. G-001 / G-002 / G-003 / G-004 依赖 Source API 和 Candidate / Publish 主链稳定。
13. H 阶段最后执行；每个阶段仍需运行其专项测试，不得把所有测试留到最后。

推荐按以下完整工作批次提交：

| 批次 | 范围 | 结果 |
|---|---|---|
| Batch 1 | Phase A + B | Schema v4、Source Identity、Provider Identity、配置生命周期 |
| Batch 2 | Phase C + D | Publish source_id、Upload / URL / Repair / Candidate 正式入库 |
| Batch 3 | Phase E | Candidate 来源上下文、最小投影、Browser Hint |
| Batch 4 | Phase F | 管理页 Save API、Source Browse Candidate 主链 |
| Batch 5 | Phase G | Icon API、Source API、管理 UI 接线 |
| Batch 6 | Phase H | 全量测试、浏览器验收、残留扫描 |

每个 Batch 内的所有文件统一一个 Commit；不得按文件拆分提交。若某批因测试失败需要修复，修复应合并回该批次的最终提交，不制造连续失败的小提交。

---

## 13. 与 v1.0 任务清单的边界

以下工作仍由 v1.0 任务清单管理，本次不重复施工：

| v1.0 阶段 | 本次处理 |
|---|---|
| Phase U-003 删除 /api/sync/* | 保留在 v1.0；本次不删除 |
| Phase U-004 删除 duplicate_ignore API | 保留在 v1.0；本次不删除 |
| Phase V Bootstrap / Worker 生命周期 | 本次只增加 Source 初始化，不重做 Worker 生命周期 |
| Phase W 删除 sync/ / libraries/ 旧业务包 | 保留在 v1.0；本次不删除 |
| Phase Y Local Icon / Missing / Unknown File 等完整 E2E | 本次只增加来源归属专项用例；完整 E2E 仍由 v1.0 管理 |

本次唯一必须处理的旧兼容入口是 app/icon_library/api/icons.py 内仍注册、且当前 icons.js 正在使用的 /api/libraries。迁移 icons.js 到 /api/sources 后，删除该兼容路由。不得把它扩大成旧 Sync / Library 包整体清理。

---

## 14. Definition of Done

只有同时满足以下条件，才允许将本清单标记为完成：

- [ ] Schema v4 与 PRD 八字段 Icon 模型一致。
- [ ] Source Identity / Provider Configuration 生命周期分离。
- [ ] Upload 固定 Source ID 且无 Provider。
- [ ] Git / API / Resolver identity_key 规则可重复、可测试。
- [ ] 同源重新添加恢复原 Source ID / name。
- [ ] 配置移除不删除 Source Identity。
- [ ] 正式 Icon source_id 非空且有外键。
- [ ] 所有正式创建 / 内容覆盖入口都经过 Publish 并写入 source_id。
- [ ] Repair 四条来源归属正确。
- [ ] Local / Remote Candidate 均能解析真实 Source.name。
- [ ] Candidate 投影不泄露 source_id / icon_id / fetch_locator。
- [ ] Browser Hint 使用 Upload 来源及 BROWSER_AUTO_HINT 安全上下文。
- [ ] 管理页 Candidate Save 与 Browser Submit 复用同一保存服务。
- [ ] Source Browse 使用 Candidate Group / Materialization / Save 主链。
- [ ] Icon API 和来源筛选只使用 source_id。
- [ ] Source 管理 UI 使用“移除运行配置”语义。
- [ ] 当前前端不再依赖 /api/libraries、library_*、/u/、/l/。
- [ ] 502 项基线测试无无理由退化，新增测试全部通过。
- [ ] 浏览器手动验收通过。
- [ ] 全仓来源身份残留扫描通过。
- [ ] 所有未完成问题有独立记录，没有通过勾选或删除测试掩盖。

**最终完成标准：** 无论图标从本地上传、直接 URL、Git、API、Resolver、Browser Hint、Candidate 修复还是未知文件导入，正式 Icon 都只能通过统一 Publish 写入，并且 source_id 永远表达当前正式内容的真实来源；Source 配置移除不会破坏历史资产；Candidate 只作为临时选择凭证，不成为正式资产或来源身份。
