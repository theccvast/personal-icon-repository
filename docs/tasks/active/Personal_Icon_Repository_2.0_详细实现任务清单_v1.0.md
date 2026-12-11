> **当前基线已更新：** 本清单原以 PRD v0.5 为依据。来源身份、Source Registry、正式 Icon 必须携带 source_id、Candidate 前后端投影等改造，以 [PRD v0.6](../../PRD2.0/Personal_Icon_Repository_2.0_PRD_v0.6_正式实现基线.md) 和 [v0.6 来源身份与统一入库改造任务清单 v1.2](./PIR_2.0_v0.6_来源身份与统一入库改造_实施任务清单_v1.2.md) 为准。本文件保留旧任务推进记录；不得将其已勾选状态直接视为 v0.6 已验收。
>
> **跨版本执行顺序：** 当前任务先后、与 v1.2 的合并及替代边界，以 [v0.6 跨版本统一实施路线图](./PIR_2.0_v0.6_跨版本统一实施路线图_v1.0.md) 为准。本文件继续管理未被 v1.2 覆盖的总体工程、旧架构清理与最终验收任务；来源身份和统一入库相关内容以 v1.2 为准。

# Personal Icon Repository 2.0 详细实现任务清单 v1.0

> 文档类型：代码实现任务清单 / 执行约束  
> 实现依据：`Personal_Icon_Repository_2.0_PRD_v0.5_正式实现基线.md`  
> 代码基线：当前工作树 `dev` 分支（容器构建/运行代码与 `main` 逐字节一致；仓库级 `dev` 另含 `main` 没有、且不进镜像的 `docs/`、`app/tests/`、`AGENTS.md`、`.gitignore` 与 Playwright 宽屏测试环境；`browser-extension/` 已列入同步白名单，随仓库发布但不进容器镜像）
> 当前技术栈：Python 3.14 + Flask 3.1 + SQLite + Pillow + CairoSVG + 原生 HTML/CSS/JavaScript  
> 使用方式：**开发者或编码模型应按任务依赖逐项完成，不允许把本清单中的大任务自行扩展成新的产品设计。**

---

# 0. 执行总原则

本任务清单的目标不是“告诉开发者大概做什么”，而是尽量约束：

```text
做什么
为什么做
改哪里
复用什么
不能做什么
什么状态才算完成
```

## 0.1 实现时唯一产品依据

代码实现以：

```text
Personal_Icon_Repository_2.0_PRD_v0.5_正式实现基线.md
```

为唯一产品与架构基线。

如果当前旧代码、README、历史决策、旧注释与正式 PRD 冲突：

```text
→ 以正式 PRD 为准
```

历史文档只用于理解背景，不得恢复已经废弃的业务模型。

## 0.2 不允许借重构顺手换技术栈

当前项目已经是：

```text
Flask
SQLite
Jinja Template
原生 JavaScript
Pillow
CairoSVG
Docker
```

第一版实现过程中：

- 不改成 FastAPI；
- 不改成 Django；
- 不引入 React / Vue / Svelte；
- 不引入 Redis；
- 不引入 Elasticsearch / Meilisearch；
- 不引入 Celery；
- 不拆微服务；
- 不引入前后端独立构建体系，除非 Browser Extension 自身确有最低限度需要。

Browser Extension 单独存在不等于管理页面需要改成 SPA。

## 0.3 不做旧数据迁移

当前项目没有正式发布后的真实旧数据迁移负担。

因此：

- 不在旧 `SCHEMA_VERSION = 10` 上继续追加 `v11/v12/...` 迁移；
- 不保留 `library / icon_location / sync_record / sync_publish_journal` 只是为了兼容开发期数据库；
- PIR 2.0 使用新的干净 Schema 基线；
- 开发阶段已有 SQLite 可以删除重建；
- 如果启动时发现明显属于旧架构的数据库，应明确失败并提示使用新的 2.0 数据目录，而不是静默转换。

## 0.4 不允许绕过正式写入边界

正式 Icon 原图和 SQLite Icon Object 同时发生变化时：

```text
→ 必须经过 Local Icon Publish
```

禁止在业务代码中直接：

```python
os.replace(...)
conn.execute("INSERT/UPDATE/DELETE icon ...")
```

拼成一个“看起来差不多”的事务。

## 0.5 Search 与 Save 必须分离

远端 Search：

```text
→ 只发现 / 排序 / 物化 Candidate
```

正式 Save：

```text
→ 只处理用户最终选中的 Candidate
```

禁止：

- Search 时保存 Local Icon；
- Search 时整库下载；
- Candidate Materialization 后 Save 再次下载同一 Remote 文件。

## 0.6 任务完成必须有自动测试

当前仓库检查结果（按 dev 基线）：

```text
app/tests/ 下存在一套针对旧模型（Sync / Library / Location、v10 Schema、旧 upload / publish / pending / notification）的测试
→ 对 2.0 按“不存在”处理：旧模型代码将被删除或重写，其测试随旧代码一起失效，不得作为 2.0 覆盖度
```

因此必须从零重新建立/再基化一套针对 2.0 核心模块的测试体系。

任何下列核心模块没有自动测试时，不得标记为完成：

- SQLite Schema；
- Local Publish；
- Validation；
- Stable URL；
- Trash / Permanent Delete；
- Pending；
- Notification；
- Search；
- Candidate Materialization；
- Remote Fetch；
- Provider；
- Homepage Safe Write。

---

# 1. 当前代码基线与处置原则

下面不是历史说明，而是为了明确“现有代码哪些能继续用”。

本表“当前状态”列针对应用容器代码（即会被打包进镜像、真正被改造的部分），该代码在 `dev` 与 `main` 逐字节一致，因此本表“当前状态”可直接沿用 `main` 基线。仓库级 `dev` 比 `main` 额外只有**非容器资产**：`docs/`、`app/tests/`、`AGENTS.md`、`.gitignore`、Playwright 宽屏测试环境。其中 `app/tests/` 为旧模型测试，按本清单目的视同不存在，不作为 2.0 覆盖度，也不进入容器镜像。

| 当前文件 / 模块 | 当前状态 | 2.0 处置 |
|---|---|---|
| `app/app.py` | 极薄 Flask 入口 | **保留** |
| `icon_library/bootstrap.py` | 启动、Schema、旧 SyncManager、恢复 | **重构**；保留 App Factory 形态，删除 SyncManager 启动 |
| `icon_library/db.py` | SQLite connect、FK、busy_timeout、WAL autocheckpoint | **保留并补测试** |
| `icon_library/transactions.py` | 通用事务 + WAL 大文件 checkpoint | **保留核心实现，删除 Library/Location 旧注释** |
| `icon_library/ids.py` | `I_ + 8 hex` 安全随机 ID | **保留 Icon ID**；Library ID 后续随旧模型清理 |
| `icon_library/names.py` | 格式派生与允许格式 | **改造**；保留思路，补完整 filename normalization |
| `icon_library/schema.py` | Library/Location/Sync 为中心，Schema v10 | **整体替换为 2.0 Schema** |
| `icon_library/config.py` | `/upload`、`/libraries`、`.sync-publish` | **重构路径模型** |
| `icon_library/assets.py` | `/I_*`、`/u/*`、`/l/*`；不存在也 Placeholder | **重写 Stable URL 状态判断** |
| `icon_library/thumbnails.py` | WebP/256/SVG/Pillow/CairoSVG | **大量复用**；把 5 次重试改为“额外 1 次后 Pending” |
| `uploads/remote.py` | 流式、10MB、15s、5 redirects、IP pinning | **抽取为通用 Remote Fetch**；改 LAN policy |
| `uploads/upload.py` | 文件先 replace、再写 DB | **重写**；必须走 Local Publish |
| `sync/publish.py` | Manifest/backup/recovery 实现成熟 | **只借鉴/抽取通用发布思想**，不要保留 Library-specific 语义 |
| `sync/*` | 完整 Library Mirror/Sync | **最终删除** |
| `libraries/*` | Library/Identity/Conflict/Query | **大部分删除**；`git_url.py` 等纯工具可复用 |
| `api/libraries.py` | 添加/同步/删除 Library | **替换为 Source API** |
| `api/sync.py` | Sync API | **删除** |
| `api/pending.py` | 实时推导旧 remote_deleted/conflict | **整体替换为 pending_issue 持久表模型** |
| `notifications.py` / `api/notifications.py` | 旧 kind/summary/read_at | **重写 Schema 与 Writer；分页/API 形态可参考** |
| `auth.py` | 管理页密码 + 内存 Session | **保留管理认证**；Browser Extension Access 另做最小认证边界 |
| `pages.py` + `templates/*` + `static/js/*` | Jinja + 原生 JS 管理 UI | **继续沿用技术栈并重构页面** |
| `Dockerfile` / `docker-compose.yml` | 单容器、两个 Volume、50560 | **保留基本部署模式** |
| Browser Extension | 不存在 | **新增** |
| Homepage Adapter | 不存在 | **新增** |

---

# 2. 建议的 2.0 模块边界

该目录只是实现约束建议；允许文件名小幅调整，但职责不得混回旧 Sync 模型。

```text
app/icon_library/
├─ db.py
├─ schema.py
├─ config.py
├─ ids.py
├─ names.py
├─ validation.py
├─ thumbnails.py
├─ remote_fetch.py
├─ local_publish.py
├─ asset_writer.py
├─ icons/
│  ├─ service.py
│  ├─ storage.py
│  ├─ trash.py
│  └─ integrity.py
├─ search/
│  ├─ context.py
│  ├─ local.py
│  ├─ pipeline.py
│  ├─ hard_filter.py
│  ├─ soft_evaluation.py
│  ├─ candidates.py
│  └─ materialize.py
├─ sources/
│  ├─ base.py
│  ├─ store.py
│  ├─ git_url.py
│  └─ providers/
│     ├─ github.py
│     ├─ iconify.py
│     ├─ grida.py
│     └─ open_icon.py
├─ resolvers/
│  └─ url_icon.py
├─ pending.py
├─ notifications.py
├─ integrations/
│  └─ homepage/
│     ├─ adapter.py
│     ├─ yaml_io.py
│     └─ auth.py
└─ api/
```

不要求机械创建所有文件，但禁止把所有逻辑继续塞回：

```text
uploads.py
libraries.py
sync/engine.py
```

这种旧职责容器。

---

# 3. Phase A — 建立测试与重构安全网

## [x] A-001 建立测试目录和 pytest 基线

**目标**

让后续底层重构可以自动验证，不依赖人工点 UI。

**修改**

- 重新建立 2.0 测试基线；`app/tests/` 现有旧模型测试按本清单视同不存在，不予沿用、不计入覆盖。
- 新增开发测试依赖；生产镜像不需要安装测试依赖也可以。
- 增加最小 `pytest.ini` 或等价配置。

**必须提供的 fixture**

```text
temporary config_dir
temporary icons_dir
fresh AppPaths
fresh SQLite
Flask test client
```

**验收**

```bash
pytest
```

至少能执行一个 `/api/health` Smoke Test。

**禁止**

- 第一批测试去复刻旧 Library Sync 行为；
- 因为“没有测试”而先继续写 2.0 主业务。

---

## [x] A-002 建立测试门槛（本地提交钩子 + GitHub Actions）

**目标**

当前仓库只有镜像发布工作流，必须增加代码测试门槛。

**触发方式（已定：本地提交触发 + 远端 push/PR 到 dev 触发）**

- 本地：安装 `scripts/install-hooks.sh` 后，每次 `git commit` 运行 `scripts/test.sh`；
  - **只提示、不阻断**，避免分步提交因中间态测试失败而被卡住。
- 远端：新增 `.github/workflows/test.yml`，push/PR 到 `dev` 分支时在 GitHub Actions 运行；
  - 测试失败时该 Job 标红，不得标绿。

**要求**

- Push / PR 到 `dev` 执行；
- 使用与生产接近的 Python 版本（`3.14`）；
- 安装 Pillow/CairoSVG 所需系统依赖（`libcairo2`）；
- 运行完整的 2.0 再基化后 pytest（不含旧模型测试）。

**验收**

- 本地：`git commit` 会运行 `scripts/test.sh` 并提示结果，不阻断提交；
- 远端：push/PR 到 `dev` 时 GitHub Actions 自动运行新基线 pytest。

---

## [x] A-003 给可复用纯工具增加 Characterization Test

**覆盖现有代码**

- `ids.py`
- `names.py`
- `db.py`
- `transactions.py`
- `thumbnails.py` 中纯缩略图行为
- `uploads/remote.py` 中 URL / redirect / max-size 基础行为

**目的**

不是保留旧业务，而是确保后面抽取时没有把真正有用的低层能力改坏。现有 `app/tests/` 中对上述工具的测试若为旧模型语境，按本清单视同不存在，需重新补/改写，不得直接计为已覆盖。

---

## [x] A-004 增加 Fake Remote HTTP Server 测试工具

**必须能构造**

```text
200 正常图片
302 → 200
连续 >5 Redirect
404
HTML 伪装 image/*
错误 MIME + 正确 PNG
Content-Length 超过 10MB
流式实际超过 10MB
超时
```

**用途**

后续 Remote Fetch、Provider Materialization、URL Import 共用。

---

## [x] A-005 增加 Crash Injection 测试辅助

**目标**

Local Publish 必须测试崩溃点，不允许只测试 Happy Path。

**需要能在测试里人为中断**

```text
journal created
manifest written
live file moved to backup
staged moved to live
SQLite before commit
SQLite after commit
cleanup before delete journal
```

---

# 4. Phase B — 2.0 路径和 SQLite 基线

## [x] B-001 重构 `AppPaths`

**当前问题**

`config.py` 当前仍定义：

```text
upload_dir
libraries_dir
sync_publish_dir
```

**2.0 必须提供**

```text
config_dir
icons_dir
database
objects_dir
thumbnails_dir
publish_dir
```

正式图标：

```text
/app/icons/objects/{bucket}/{filename}
```

Publish：

```text
/app/icons/.publish/{job_id}/
```

**允许**

Candidate Temporary Original 使用系统 temp / tmpfs，不要求加入持久 AppPaths。

**验收**

新建临时 AppPaths 后：

- 自动创建必要持久目录；
- 不再自动创建 `upload/`、`libraries/`、`.sync-publish/`。

---

## [x] B-002 替换 `schema.py` 为 2.0 Fresh Schema

**当前问题**

现有 Schema v10 仍有：

```text
library
icon_location
icon_ignore
icon_sync_conflict
sync_record
sync_publish_journal
```

**任务**

建立全新 2.0 Schema 初始化。

第一版至少包含：

```text
icon
local_publish_journal
pending_issue
notification
source
settings
```

如 Local Search 使用 FTS5，可增加：

```text
icon_fts
```

它是搜索索引，不是业务权威表。

**禁止**

- 写 v10 → v11 Migration；
- 保留 Library 表只是为了“以后可能有用”。

---

## [x] B-003 实现 `icon` 七字段表

必须包含：

```text
icon_id
filename
content_hash
source_url
status
file_status
trashed_at
```

**约束**

```text
icon_id → PRIMARY KEY
filename → UNIQUE NOT NULL
content_hash → NOT NULL / NOT UNIQUE
status → active | trashed
file_status → available | missing
active → trashed_at IS NULL
trashed → trashed_at IS NOT NULL
```

`content_hash`：

```text
SHA-256 lowercase hex
64 chars
```

**验收测试**

- 同 filename 不能插入两条；
- 同 Hash 可以插入两条；
- invalid status 拒绝；
- active + trashed_at 非空拒绝；
- trashed + trashed_at 空拒绝。

---

## [x] B-004 实现 `local_publish_journal`

至少：

```text
id
operation
target_icon_id
phase
manifest_sha256
created_at
```

允许 operation：

```text
create
overwrite
permanent_delete
rename
```

如实现希望 Rename 复用统一发布器，可以纳入；不得因此新增 icon 长期 Rename 字段。

phase：

```text
preparing
publishing
committed
```

**重点**

`target_icon_id` 不做强 FK，因为：

- create 时 Icon 可能尚未正式插入；
- permanent_delete committed 后 Icon 已不存在。

---

## [x] B-005 实现 `pending_issue`

字段：

```text
id
kind
issue_key
context
attempt_count
last_error
created_at
last_attempt_at
```

kind 第一版仅：

```text
thumbnail_failed
icon_missing
unknown_file
```

约束：

```text
UNIQUE(kind, issue_key)
```

不要添加：

```text
resolved
archived
priority
handler
actions
```

---

## [x] B-006 实现 `notification`

字段：

```text
id
category
event_type
result_code
context
technical_detail
is_read
created_at
```

**约束**

- `is_read` 0/1；
- context NOT NULL；
- technical_detail nullable；
- 时间 UTC Unix ms；
- category/event_type/result_code 跨字段组合在业务层校验。

**禁止继续沿用旧：**

```text
kind
summary
detail
read_at
library_name
```

作为正式 2.0 Schema。

---

## [x] B-007 实现 `source` 公共主体

第一版公共字段概念：

```text
source_id
name
source_type
provider_type
enabled
builtin
config
```

**关键约束**

`config` 只是 Provider 配置入口。

第一版允许用：

```text
TEXT JSON
```

作为轻量实现，但必须通过单独的 `SourceStore / ProviderConfig` 访问。

Search Core 不得：

```python
json.loads(source["config"])
```

然后自己解析 Git/API 私有字段。

未来换成 `config_ref` / 独立表时不得影响 Search Core。

---

## [x] B-008 Settings 清理

**任务**

从旧 Settings 移除与 2.0 不再有关的：

```text
auto_sync_interval_hours
max_concurrent_syncs
sync_record_retention_limit
hd_icons_preset_auto_sync
sync_proxy_url（如果只服务旧 Sync）
```

**保留/重新确认**

- 管理认证密码；
- theme；
- Stable URL / custom base URL 相关设置；
- Trash retention；
- Notification retention；
- Homepage Adapter 设置。

**要求**

不把未冻结的新设置随便加入表。

---

## [x] B-009 Fresh Schema 启动策略

**要求**

新数据目录：

```text
→ 初始化 2.0 Schema
```

发现旧 v10 Library Schema：

```text
→ 明确失败
→ 日志说明 2.0 需要新数据目录 / 删除开发期 DB
```

不要自动迁移或自动丢表。

---

## [x] B-010 SQLite PRAGMA 回归测试

复用 `db.py`：

```text
foreign_keys = ON
busy_timeout = 5000
wal_autocheckpoint
```

并增加测试确认：

- WAL mode 实际启用；
- FK 打开；
- 事务回滚有效。

如果 WAL mode 目前不是在 `connect()` 中显式设置，应在 Schema 初始化或连接初始化中补齐并测试。

---

# 5. Phase C — Filename、Storage 与内容验证

## [x] C-001 实现统一 Filename Normalizer

**输入**

任意用户/Provider 提供的候选 Filename。

**输出**

单一文件名。

**至少保证**

- 去除路径，只接受 basename；
- 非空；
- 不能为 `.` / `..`；
- 不能含 `/` 或 `\`；
- 扩展名属于支持列表；
- `jpeg` 和 `jpg` 识别同一家族，但不强行改用户文件名；
- 不自动根据内容重命名扩展名。

**禁止**

- 根据 Hash 自动命名；
- 根据 Source 自动覆盖用户最终命名。

---

## [x] C-002 完善 `names.py` 格式支持

支持：

```text
svg
png
jpg
jpeg
webp
gif
ico
avif
```

当前 `ALLOWED_FORMATS` 内没有独立 `jpeg`，必须确保：

```text
foo.jpeg
```

能够被允许并正确识别为 JPEG 家族。

---

## [x] C-003 实现 Bucket 计算函数

**要求**

给定 Icon Object / filename 所需的稳定信息，计算：

```text
0..f
```

16 个 Bucket 之一。

**必须**

- 稳定；
- 无随机变化；
- 不以 Bucket 作为对象身份；
- 同一 Icon 正常 Rename 后如果实现要求路径重新计算，必须由 Local Publish 安全切换。

**测试**

大量 Icon ID 分布不会全部落同一 Bucket。

---

## [x] C-004 实现 Formal Asset Locator

统一接口：

```text
formal_path(icon_record)
```

业务代码不得自行拼：

```python
paths.icons_dir / ...
```

这样 Stable URL、Rename、Delete、Integrity 使用同一逻辑。

---

## [x] C-005 抽取统一 Content Validator

新增独立模块，统一被：

```text
Local Upload
URL Import
Candidate Materialization
Repair Replacement
```

调用。

必须输出至少：

```text
actual_format
width?
height?
content_hash
```

如部分格式拿不到尺寸：

```text
→ width / height = None
```

不要伪造。

---

## [x] C-006 Raster Image 真实解码验证

使用 Pillow 或当前等价能力实际打开/verify。

必须拒绝：

- HTML；
- JSON；
- text；
- 损坏文件；
- 不支持图像。

MIME 只能用于辅助错误信息。

---

## [x] C-007 SVG Parser 与静态安全检查

必须：

```text
可解析 XML
根元素 svg
```

拒绝至少：

```text
script
foreignObject
on* event attributes
http:// external resource
https:// external resource
file://
其他明确外部引用
```

允许：

```text
#id
url(#gradient)
use/symbol/path/gradient
```

**禁止**

自动 sanitize 后保存修改版 SVG。

---

## [x] C-008 校验 MIME 非权威行为

自动测试：

```text
application/octet-stream + valid PNG
→ pass

image/png + HTML
→ fail
```

---

## [x] C-009 Hash 统一由 Validator / Stream 结果产生

最终写入 `content_hash`：

```text
SHA-256
```

不要同时存在：

```text
upload_hash
sync_hash
remote_hash
```

多套语义。

---

# 6. Phase D — Remote Fetch 通用化

## [x] D-001 把 `uploads/remote.py` 抽成 `remote_fetch.py`

**复用现有优点**

- HTTP/HTTPS only；
- streaming；
- 10MB；
- 15s；
- 5 redirects；
- pinned IP；
- SNI / cert 使用原 hostname；
- DNS rebinding 防护。

**删除旧耦合**

- 不依赖 `uploads.upload.commit_upload_files`；
- 不负责生成 Local Icon Object；
- 不负责 Upload 目录。

输出：

```text
TemporaryRemoteAsset
├─ temp_path
├─ final_url
├─ response_headers
└─ byte_size
```

Hash / 内容真实性继续由统一 Validator 处理。

---

## [x] D-002 设计 Fetch Context

Remote Fetch 调用必须显式告诉底层当前来源类型，例如概念：

```text
EXPLICIT_USER_URL
CONFIGURED_SOURCE
BROWSER_AUTO_HINT
API_PROVIDER_ASSET
URL_RESOLVER_RESULT
```

不要把 LAN 判断散落在调用处。

---

## [x] D-003 实现普通 LAN 放行策略

用户明确输入 URL：

```text
192.168.x.x / 10.x.x.x / 172.16-31.x.x
→ 允许
```

明确配置的 Source：

```text
→ 允许普通 LAN
```

仍禁止危险地址。

---

## [x] D-004 实现 Browser Auto Hint LAN 限制

只有：

```text
current page itself is LAN
AND
target is reasonably related
```

才允许普通 LAN。

必须有测试：

```text
public page → 192.168.1.2
→ block

192.168.1.10 page → same host icon
→ allow
```

“合理关联”实现应保守，不需要做服务识别。

---

## [x] D-005 危险 IP 阻止

继续阻止：

```text
127.0.0.0/8
::1
link-local
multicast
unspecified
reserved
cloud metadata obvious endpoints
```

普通 private LAN 与上述地址分开判断。

---

## [x] D-006 Redirect 每跳重新校验

测试：

```text
public URL
→ 302
→ loopback
→ block
```

不能只检查第一跳。

---

## [x] D-007 Remote Fetch 临时文件清理

任何：

- timeout；
- size exceeded；
- validation failed；
- caller cancel；

都必须最终删除临时文件。

测试 temp dir 不残留 `.remote-*`。

---

# 7. Phase E — Local Icon Publish 与 Single Writer

## [x] E-001 从 `sync/publish.py` 抽取通用 Manifest 思路

**可以复用**

- Atomic Manifest write；
- SHA-256 manifest；
- `staged/`；
- `backup/`；
- reverse recovery；
- committed 后 cleanup。

**必须删除的旧语义**

```text
library_id
old_remote_revision
new_remote_revision
source_path
sync operation_kind
library_lock
```

---

## [x] E-002 实现 Local Publish Job 目录

结构：

```text
/app/icons/.publish/{job_id}/
├─ manifest.json
├─ staged/
└─ backup/
```

所有能影响恢复的内容必须在持久卷。

系统 `/tmp` 只能用于尚未进入正式 Publish 的临时工作。

---

## [x] E-003 实现 `begin_publish()`

进入：

```text
phase = preparing
```

记录：

- operation；
- target_icon_id；
- created_at。

Job 尚未触碰 live 正式资产。

---

## [x] E-004 实现 Manifest 原子写入与 SHA 校验

必须：

```text
write temp
fsync
os.replace → manifest.json
计算 sha256
写 journal.manifest_sha256
```

只有成功后才能进入：

```text
publishing
```

---

## [x] E-005 实现 create Publish

流程必须严格：

```text
validate staged
↓
journal preparing
↓
manifest
↓
publishing
↓
staged → live
↓
SQLite INSERT icon
+
journal → committed
同一 DB transaction
↓
cleanup
```

**禁止**

像当前 `upload.py` 一样：

```text
live file first
→ 再另开事务 INSERT
```

---

## [x] E-006 实现 overwrite Publish

流程：

```text
new staged
↓
live old → backup
↓
staged → live
↓
UPDATE existing icon
保留 icon_id
更新 hash/source_url
+
journal committed
同一事务
↓
cleanup
```

---

## [x] E-007 实现 permanent_delete Publish

流程：

```text
live → backup
thumbnail → backup（如存在）
↓
SQLite DELETE icon
+
journal committed
↓
cleanup
```

FileNotFound：

```text
→ 视为目标已达到
```

不要因为文件不存在导致整个 Delete 失败。

---

## [x] E-008 实现 Rename Publish

Rename：

- 不改变 Icon ID；
- 不写 rename_status；
- old/new filename 信息只在 Job manifest；
- 新 filename 先做 normalization + conflict check。

提交前失败：

```text
→ live 恢复旧文件名
→ DB 仍旧 filename
```

提交后：

```text
→ 新 filename 权威
→ 只 cleanup
```

---

## [x] E-009 实现启动恢复扫描

`bootstrap.create_app()` 启动时：

```text
扫描 local_publish_journal
```

逐 Job：

```text
preparing
→ 放弃尚未发布 staged

publishing
→ 按 manifest 恢复旧状态

committed
→ 保留新业务状态，只 cleanup
```

如果 Manifest 缺失 / SHA 不匹配：

```text
→ 记录 core failure
→ 不猜测修复
```

---

## [x] E-010 实现 Icon Asset Single Writer

为：

```text
create
overwrite
rename
permanent_delete
repair replacement
```

建立同一业务写入边界。

当前单进程 Flask 可以使用：

- 单 Worker；
- Queue；
- Mutex；

任一方式。

**验收**

并发两个 overwrite 同一 filename，不会产生：

- 两个 live 文件；
- DB/文件不一致；
- 两个未完成 Journal 互相覆盖。

---

## [x] E-011 保留 WAL checkpoint 机制

`transactions.py` 的 WAL 大小兜底可以保留。

删除其旧：

```text
Icon Location / Library
```

注释和约束描述。

---

# 8. Phase F — Thumbnail

## [x] F-001 保留 WebP/256 生成核心

复用现有：

```text
Pillow
CairoSVG
RGBA
thumbnail(max 256)
WebP
```

确认：

- 等比；
- 不裁切；
- Alpha；
- SVG raster；
- GIF/animated WebP 使用首帧静态 Thumbnail。

---

## [x] F-002 修正 Thumbnail Retry

当前：

```text
MAX_ATTEMPTS = 5
60 秒间隔
```

必须改成：

```text
首次失败
→ 自动额外重试 1 次
→ 再失败
→ pending_issue(thumbnail_failed)
→ notification
```

不允许 5 次长时间后台重试继续隐藏问题。

---

## [x] F-003 Thumbnail Pending 去重

`issue_key = icon_id`

重复检测同一失败：

```text
→ UPDATE 已有 Pending
```

不能不断 INSERT。

---

## [x] F-004 Thumbnail API

`GET /api/icons/{id}/thumbnail`

行为：

- 有 Thumbnail → WebP；
- 原图存在但 Thumbnail 缺失 → 请求重建，返回 Placeholder；
- Icon 不存在 → 404；
- trashed 是否允许管理 API 访问按管理页需求明确处理，但 Stable Public URL 规则不得受影响。

---

# 9. Phase G — Local Icon 生命周期 API

## [x] G-001 重写 Local Upload

当前 `uploads/upload.py` 不得继续直接把文件放进 `/upload`。

新流程：

```text
stream to temp
↓
filename normalize
↓
size
↓
content validate
↓
hash
↓
authoritative filename check
↓
Local Publish(create / overwrite)
```

Local Upload：

```text
source_url = NULL
```

---

## [x] G-002 实现 URL Import

```text
user URL
↓
Remote Fetch(EXPLICIT_USER_URL)
↓
validate
↓
final filename
↓
Local Publish
```

保存：

```text
source_url = 最终实际取得内容的 URL
```

如果 redirect 后 final URL 有变化，记录实际最终资源 URL，而不是仅记录最初输入。

---

## [x] G-003 统一 Authoritative Filename Conflict API

Local Upload、URL Import、Candidate Save、Rename 都调用同一个服务。

禁止：

```text
upload 冲突一套
candidate save 冲突一套
rename 冲突一套
```

---

## [x] G-004 Force Overwrite

只有请求明确：

```text
force_overwrite = true
```

才允许 overwrite。

无确认：

```text
→ 409 conflict
```

不根据 Hash 自动替用户做决定。

---

## [x] G-005 Trash API

Delete 默认行为改为：

```text
active
→ status=trashed
→ trashed_at=now
```

不立即删除物理文件。

---

## [x] G-006 Restore API

```text
trashed
→ active
→ trashed_at=NULL
```

不移动文件。

如果正式文件已经 missing：

```text
→ 恢复对象状态后 file_status 仍按事实处理
```

不要凭 Restore 自动生成文件。

---

## [x] G-007 Permanent Delete API

只允许：

- 明确永久删除；
- Trash Cleaner；
- Clear Trash；

调用底层 `permanent_delete(icon_id)`。

任何 integrity scanner 不得直接删 Formal Asset。

---

## [x] G-008 Trash Cleaner

周期扫描：

```text
trashed_at + current retention
```

到期：

```text
→ enqueue memory permanent-delete job
```

Worker 执行前必须重新查询：

- Icon 仍 trashed；
- 当前 retention 下仍到期。

设置变更：

```text
→ 唤醒 scan
```

不创建 `expires_at`。

---

## [x] G-009 Stable Icon URL 重写

当前 `assets.py` 对：

```text
row missing
file missing
```

都 Placeholder 200。

必须拆开：

```text
active + available
→ file 200/304

active + missing
→ Placeholder 200 no-cache

trashed
→ 404

icon_id not found
→ 404

core DB failure
→ 503 no-store
```

---

## [x] G-010 Stable URL ETag / Cache

正常：

```text
Cache-Control: public, max-age=300
ETag: content_hash
```

`If-None-Match`：

```text
→ 304
```

304 必须保留正确 Cache/ETag Header。

---

## [x] G-011 实现 HEAD

HEAD 使用与 GET 完全同一状态解析。

测试每个状态：

```text
200 available
200 missing
404 trashed
404 not found
503 core failure
```

Body 必须为空。

---

## [x] G-012 删除旧 `/u/*`、`/l/*` 业务依赖

等新的 Stable ID route 完整通过测试后：

- 删除 `/u/{filename}`；
- 删除 `/l/{library}/{path}`；
- 更新 auth guard 的 public paths；
- 更新 README；
- 更新旧 JS 复制链接逻辑。

不要在新代码继续生成这些链接。

---

# 10. Phase H — Integrity、Pending 与 Repair

## [x] H-001 实现 Formal Asset Integrity Scanner

扫描：

```text
SQLite active Icon
↔
formal file
```

发现原图缺失：

```text
file_status = missing
pending icon_missing
notification
```

**禁止**

自动从 source_url 下载。

---

## [x] H-002 实现 unknown_file Scanner

扫描：

```text
/app/icons/objects/
```

找出 SQLite 无法解释的正式文件。

生成：

```text
pending_issue(kind=unknown_file)
```

`issue_key`：

```text
相对 objects/ 的路径
```

不产生 Notification。

---

## [x] H-003 Scanner 默认不修改正式资产

Integrity Scan 可以：

- 更新 `file_status`；
- upsert Pending；
- 记录 Notification；

不能：

- 删除 unknown file；
- 自动导入 unknown file；
- 自动替换 missing；
- 自动 Trash。

---

## [x] H-004 pending API 列表

替换当前实时推导的：

```text
remote_deleted
conflict
identity
```

正式读取：

```text
pending_issue
```

返回：

- id；
- kind；
- context；
- attempt_count；
- last_error；
- timestamps；
- 根据 kind 动态生成允许 action。

不要把 action 持久化到 DB。

---

## [x] H-005 thumbnail_failed resolve

动作：

```text
regenerate_thumbnail
```

成功：

```text
DELETE pending
```

失败：

```text
attempt_count + 1
last_error
last_attempt_at
Pending 保留
```

---

## [x] H-006 icon_missing — 原来源恢复

只有：

```text
source_url 非空
```

并且用户明确选择：

```text
restore_from_source
```

才执行 Remote Fetch。

恢复：

```text
→ 替换原 Icon Object
→ 保留 icon_id
→ 更新 hash
→ file_status=available
```

不要创建新 Icon。

---

## [x] H-007 icon_missing — 上传替换

用户上传新文件：

```text
→ repair existing Icon
→ 保留 icon_id
→ 使用原 filename 或明确允许的最终 filename 规则
```

不得绕过 Local Publish。

---

## [x] H-008 icon_missing — Search Candidate 修复

用户从正常 Search Candidate 选一个：

```text
→ 使用 Candidate Temporary Original
→ repair existing Icon
→ 保留 icon_id
```

不要执行“Candidate Save create”。

> **依赖**（O-005 / P-002 完成后已实现）：本项依赖
> `O-005 Candidate Group Store` 的 `candidate_ids / materialization state /
> temporary assets` 与 `P-002 Temporary Original`。完成前述阶段后须回到此项，
> 用 Candidate Temporary Original 修复原 Icon；不得在 Materialization 落地前
> 用「保存时再 Remote Fetch」替代（违反 PRD 冻结规则）。
> **后续遗留（2026-08-30 已解决）**：候选选择 UI（`R-010`）与 `source_url` 追溯（`P-002`）均已闭环。

---

## [x] H-009 icon_missing — Trash

用户可以：

```text
→ 把原 Icon Object 进入 Trash
```

成功后 Pending 关闭。

---

## [x] H-010 unknown_file — import

用户选择 Import：

```text
unknown file
↓
content validate
↓
filename conflict
↓
create new Icon Object
```

成功才删除 Pending。

---

## [x] H-011 unknown_file — delete

用户明确 Delete：

```text
→ 删除 unknown physical file
→ 删除 Pending
```

它不是 Local Icon Object，所以不走 `permanent_delete(icon_id)`。

但删除失败：

```text
→ Pending 保留 + error
```

---

## [x] H-012 手动移除 Pending

允许：

```text
DELETE pending issue
```

但不建立 ignore。

下一次 Scanner 再发现：

```text
→ 重新创建
```

---

# 11. Phase I — Notification Center

## [x] I-001 实现 Notification Domain DTO

业务层创建：

```text
category
event_type
result_code
context
technical_detail
```

不要让业务模块直接拼 SQL INSERT。

---

## [x] I-002 实现有限 Queue Pool + Single Writer

业务事件：

```text
→ enqueue
→ writer
→ SQLite
```

单条失败：

```text
→ retry once
```

仍失败：

```text
→ Application Log
→ 不阻塞后续通知
```

---

## [x] I-003 Notification 失败不回滚业务

自动测试：

```text
Icon repair succeeded
notification insert forced failure
→ Icon repair still committed
```

---

## [x] I-004 Retention

按 Settings 中当前上限裁剪历史通知。

不要给每条通知增加 expires_at。

---

## [x] I-005 Read / Read All API

保留现有 API 交互习惯可以，但数据模型改成：

```text
is_read = 0/1
```

不是 `read_at`。

---

# 12. Phase J — Search Context 与 Local Search

## [x] J-001 实现 `CanonicalSearchContext`

结构允许：

```text
name
domain
url
title
keywords[]
description
icon_hints[]
input_origin
```

字段必须保留原始事实和规范化派生值的边界。

---

## [x] J-002 Simple Search Normalizer

输入：

```text
raw string
```

允许：

- trim；
- URL/domain 解析；
- 明显名称提取；
- 关键词拆分。

禁止：

```text
github → developer / repository / coding
```

这类主动语义扩写。

---

## [x] J-003 Advanced Search

接受：

```text
name
domain
keywords
description
```

空字段不参与。

直接进入同一个 Search Core。

---

## [x] J-004 Browser Search Context

Browser Extension 已知：

```text
URL
domain
title
description
icon_hints
```

就直接传结构化字段。

后端不能再把它压回一个 raw string 再重新猜。

---

## [x] J-005 保留 full host / base domain

例如：

```text
docs.github.com
```

必须能同时保留：

```text
docs.github.com
github.com
```

不能为了主域名归一化丢失 full host。

---

## [x] J-006 建立 Local FTS5 Index

增加实现型 Search Index，例如：

```text
icon_fts
```

可以索引：

- filename；
- 从 source_url 可确定派生的 domain；
- 其他当前 Local Icon 可可靠派生文本。

**关键**

FTS 表：

```text
→ 只是索引
→ 不作为业务事实来源
```

---

## [x] J-007 Local Exact Match

优先处理：

```text
filename exact
domain exact
```

等高置信证据。

不要写固定：

```text
filename 永远比 domain 高 50%
```

这种产品未冻结权重。

---

## [x] J-008 BM25 / Strongest Evidence

实现：

```text
Structured Match
+
FTS5/BM25
+
strongest-evidence-first
```

具体数值通过测试调整。

必须用固定测试集验证：

- exact filename；
- exact domain；
- partial；
- unrelated。

---

# 13. Phase K — Source / Provider Core

## [x] K-001 定义 Provider 最小接口

至少表达：

```text
search(context, source)
```

可选：

```text
browse(source, cursor)
materialize_locator(raw_result)
```

不要要求所有 Provider 实现 Browse。

---

## [x] K-002 定义 Raw Result

Raw Result 至少需要后端能知道：

- Provider；
- Source；
- display name；
- fetch locator；
- 可用 metadata；
- origin=remote。

不要提前把它等同 Candidate。

---

## [x] K-003 Source Store

实现：

```text
list
get
create
update enabled
update allowed config
delete
```

Provider-specific config：

```text
→ Provider 自己 validate
```

---

## [x] K-004 builtin 行为

```text
builtin = true
→ 不能 delete
→ 可以 enabled / disabled

builtin = false
→ 可以 delete
```

禁用不影响 Local Icon。

---

## [x] K-005 Search Dispatcher

一次 Search：

```text
Local
+
all enabled Remote Source
+
applicable URL Resolver
```

并行。

实现整体 Search Deadline。

单 Provider timeout：

```text
→ 本轮无结果
→ 不中断其他来源
```

---

## [x] K-006 Provider Context Projection

每个 Provider 自己选择 Search Context。

GitHub：

```text
name/keywords/path-compatible info
```

API：

```text
按 API 支持字段
```

Resolver：

```text
url/domain
```

不要新建全局 “send all fields to third party”。

---

# 14. Phase L — GitHub Source

## [x] L-001 复用 `git_url.py`

保留：

- public HTTPS only；
- reject SSH/SCP；
- strip `.git`；
- normalize host。

移动到新的 Source/Provider 层。

---

## [x] L-002 GitHub Add Source — 远端预检

在正式创建 Source 前：

```text
repository URL
↓
读取仓库元数据
↓
解析默认 branch
↓
读取 root first-level directories
↓
返回给 UI
```

配置未完成前不 INSERT Source。

---

## [x] L-003 GitHub Source 配置

Provider config 至少表达：

```text
repository_url
branch/ref
search_dirs[]
```

创建后允许：

```text
enabled
search_dirs add/remove
```

不允许把 source 原地改成另一个 repository。

> 身份护栏（2026-08-29 补）：`update_source` 拒绝修改 Provider 声明的
> `immutable_config_keys`（GitHub 为 `repository_url` / `branch`），变更返回
> 400 `immutable_source_identity`；`search_dirs` 可增删，未提交字段沿用现值。

---

## [x] L-004 GitHub Retrieval 不做 Clone Mirror

禁止调用旧：

```text
sync/engine
sync/git clone
working tree mirror
```

作为 Search 主路。

应使用：

```text
GitHub public metadata / tree / contents API
```

或等价只读远端索引方式。

---

## [x] L-005 search_dirs 限根一级目录

UI 和后端都必须校验：

- 只能选择 root 第一层目录；
- 不接受 `../`；
- 不接受复杂 glob；
- 可以后续移除。

---

## [x] L-006 Filename / Path Search

GitHub Source 的基础检索：

```text
filename
path
```

只对 `search_dirs` 内文件。

不提前 Fetch 原图。

---

## [x] L-007 Structured Reader

实现：

```text
known source mapping
↓
generic field dictionary
↓
filename/path fallback
```

Generic Reader 必须先确定记录确实代表一个 Icon，再读取：

```text
name/title/label
url/path/file/filename
aliases/tags/category...
```

禁止全局扫描任意 JSON 的所有 `name/url`。

---

## [x] L-008 GitHub Browse

因为 Git Source 可枚举：

Management UI 可以：

```text
Source → Browse
```

只展示当前 search_dirs 下可浏览文件。

Browse Result 最终仍走 Candidate / Materialization，不直接保存。

---

# 15. Phase M — 三个 API Provider

## [x] M-001 Iconify Provider

实现：

```text
GET https://api.iconify.design/search
```

传：

```text
query
必要分页参数
```

解析：

```text
icons[] = prefix:name
```

构造：

```text
https://api.iconify.design/{prefix}/{name}.svg
```

作为 fetch locator。

**验收**

搜索 `github` 至少可以得到可 Materialize 的 Remote Candidate。

---

## [x] M-002 Iconify License Metadata 不成为阻塞

可以保存 collection metadata 作为辅助。

第一版不能因为没有统一 License 字段就拒绝正常 Search。

也不能在 UI 声称：

```text
所有 Iconify 图标都是同一种 License
```

---

## [x] M-003 Grida Provider

实现：

```text
GET https://icons.grida.co/api/search?q=...
```

支持按 API 实际字段解析：

```text
vendor
file
name
tags
description
```

构造 SVG：

```text
/dist/{vendor}/{file}
```

---

## [x] M-004 Open Icon Provider

优先：

```text
GET /v1/icons
```

搜索参数：

```text
query
category?
page
perPage
```

SVG：

```text
/v1/icons/:name.svg
```

第一版不需要为了 POST Search 再造一套 Search 逻辑，只有实际需要时复用 Provider Request Builder。

---

## [x] M-005 Provider Failure Isolation

分别模拟三个 API：

- 500；
- timeout；
- invalid JSON；
- returned HTML；
- malformed item。

结果：

```text
当前 Provider 0 results
其他 Source 正常继续
```

---

# 16. Phase N — URL Icon Resolver

## [x] N-001 实现 Resolver Contract

输入只接受：

```text
URL / Domain
```

无输入：

```text
→ 不调用
```

输出：

```text
Remote Raw Result
或
No Result
```

---

## [x] N-002 Resolver Result 不建专属 Candidate

一旦得到实际 locator：

```text
→ Remote Raw Result
→ Hard Filter
→ Soft Evaluation
→ Candidate List
```

代码中不允许出现另一套：

```text
ResolverCandidateStore
ResolverSaveFlow
```

---

## [x] N-003 Resolver Provider 列表不擅自扩展

正式 PRD 没有冻结“任意公共 favicon 服务都要接”。

实现时：

- Resolver 接口保持轻量可替换；
- 不因为在网上找到十几个 endpoint 就全部硬编码；
- 第一版仅接项目明确采用/验证过的 Resolver；
- 如果某 endpoint 当前不可用，按 No Result 处理。

---

## [x] N-004 LAN 无意义外发控制

内网 URL：

```text
192.168.x.x
```

不得直接发给明显只能访问公网的网站 Resolver。

如果 Resolver 只使用 domain，而 domain 也是 `.local` / private：

```text
→ skip
```

不要尝试猜服务名。

---

## [x] N-005 接入第一版内置 URL 图标解析端点

已接入 DuckDuckGo Icons（2026-08-29 实测 `github.com` 返回 `200 image/x-icon`）。
端点选型与多内置源决策见：[决策记录 V1.12（URL 解析器纳入 Source 管理）](../../PRD2.0/决策记录/决策记录_V1.12.md)。

---

## [x] N-006 用户自定义 URL 解析器（模板式，纳入 Source 管理）

URL 解析器作为 `source_type = 'resolver'` 纳入统一 Source/Provider 管理；内置
DuckDuckGo Icons / favicon.vip / bqb.cool 三个源；用户可在“来源管理”页自行添加
`endpoint_template / input_mode / response_type` 模板解析器；硬过滤对 Resolver 结果
不再要求 URL 扩展名，真实内容由物化校验兜底。完整决策正文见：
[决策记录 V1.12（URL 解析器纳入 Source 管理）](../../PRD2.0/决策记录/决策记录_V1.12.md)。

---

# 17. Phase O — Hard Filter / Soft Evaluation / Candidate Store

## [x] O-001 Hard Filter 四条

仅做：

```text
supported resource?
reliable fetch locator?
same-source exact duplicate?
local object explicitly unavailable?
```

不做：

- 相关性；
- Local preference；
- format preference；
- cross-source dedupe。

---

## [x] O-002 Same-source 去重

同一 Provider 明确返回同一个 locator 多次：

```text
→ 保留一条
```

不同 Provider 指向相似 URL：

```text
→ 不硬合并
```

---

## [x] O-003 Soft Evaluation

实现输入：

```text
Canonical Search Context
+
Raw Result metadata
```

只比较语义对应字段。

结果允许：

```text
drop clearly irrelevant
rank more relevant
keep uncertain
```

---

## [x] O-004 不给 Local 固定加分

测试构造：

```text
Remote exact match
Local weak partial
```

Remote 应允许排前。

---

## [x] O-005 Candidate Group Store

进程内保存：

```text
group lifecycle
candidate IDs
raw result references
materialization state
temporary assets
```

不写 SQLite。

后端重启：

```text
→ Candidate 全失效
```

属于正常。

> **回填依赖**：`H-008 icon_missing — Search Candidate 修复` 依赖本项提供的
> `candidate_ids / materialization state / temporary assets`，并复用 `P-002`
> 的 Temporary Original。完成本阶段并确保 Temporary Original 可复用到最终
> 保存后，须回到 `H-008` 接入其 Search Candidate 修复动作。

---

## [x] O-006 Candidate TTL / Close

必须支持：

- 用户取消；
- 新 Search 覆盖旧 Group；
- TTL 到期；
- 完成保存；

触发清理 Temporary Asset。

具体 TTL 数值属于实现参数。

---

# 18. Phase P — Candidate Materialization

## [x] P-001 Materialize 当前展示范围

Remote Candidate：

```text
fetch
↓
validate
↓
temporary original
↓
thumbnail
↓
format/width/height/size
```

Local Candidate：

```text
→ 复用正式文件与 Thumbnail
```

---

## [x] P-002 Temporary Original 存储

实现可以使用：

```text
system temp
tmpfs
temp file
```

但必须：

- 不写长期 Objects；
- 有 Candidate Group cleanup；
- 保存时可复用。

> **遗留标记（2026-08-30 已解决）**：`MaterializedAsset` 已携带 `final_url`；
> 候选来源的保存（P-005）与修复（H-008）`source_url` 记录最终实际取得 URL；
> 无 URL（本地上传 / 无 final_url）时保持 `None`。

---

## [x] P-003 Materialization Failure

任何：

```text
404
invalid image
too large
unsafe SVG
fetch failure
```

都：

```text
→ 当前 Candidate 淘汰
```

不进入 Pending/Notification。

---

## [x] P-004 自动补位

Browser Extension 当前页目标：

```text
10
```

如果第 4 个失败：

```text
→ 尝试第 11 个补上
```

直到：

- 10 个成功；
- 或列表耗尽。

---

## [x] P-005 Save 复用 Temporary Original

用户确认 Remote Candidate：

```text
candidate_id
↓
resolve temporary original
↓
final save validation
↓
Local Publish
```

测试中对 Remote Server 记录请求次数：

```text
Materialize 1 次
Save 不产生第 2 次 GET
```

---

# 19. Phase Q — Search API

## [x] Q-001 Simple Search Endpoint

输入：

```text
raw_input
```

返回：

```text
candidate_group
first materialized batch
pagination/group reference
```

不要返回全部 Remote 原图。

---

## [x] Q-002 Advanced Search Endpoint

使用同一 pipeline。

禁止复制：

```text
search_simple()
search_advanced()
```

两套核心排序逻辑。

---

## [x] Q-003 Candidate Next Page / Batch Endpoint

请求：

```text
group + position/cursor
```

后端：

```text
materialize next needed results
→ skip failures
→ backfill
```

Browser Extension 每页最多 10。

Management UI 可以传较大 batch，但服务端应有合理上限。

---

## [x] Q-004 Candidate Resolve API

输入：

```text
candidate_id
```

后端必须验证：

- Candidate 仍存在；
- Group 未过期；
- Remote Temporary Original 如需要已存在；
- Local Candidate 对应 Icon 仍有效。

---

# 20. Phase R — Management UI

## [x] R-001 保留 Jinja + 原生 JS

不要引入 SPA Framework。

可以拆更多 JS 模块，但继续沿当前部署方式。

---

## [x] R-002 Local Icon Gallery

列表显示至少：

- Thumbnail；
- filename；
- Icon ID；
- format；
- status；
- missing state。

支持：

- Rename；
- Trash；
- Restore；
- Permanent Delete（在 Trash）；
- Copy Stable URL。

> **复查补记（2026-08-30 已解决）**：列表卡片已显示 status 徽标与回收站时间/保留期文案，满足验收。详见 [Phase R 复查与补齐方案报告](../../issues/open/Phase_R_Management_UI_复查与补齐方案报告.md)。

---

## [x] R-003 Simple Search UI

输入一个普通搜索框。

调用统一 Search API。

Candidate 结果：

- 不分 Local/Remote Section；
- 用 Badge 显示 origin；
- 保持后端排序。

---

## [x] R-004 Advanced Search UI

字段：

```text
name
domain
keywords
description
```

空字段不提交或提交为空。

不增加 PRD 没有的几十个过滤器。

---

## [x] R-005 Candidate Lazy Loading

Management UI：

```text
Grid / continuous load
```

只请求当前需要的 batch。

禁止页面加载 Search 后一次性 Materialize 全部 Candidate。

> **复查补记（2026-08-30 已解决）**：管理端候选结果已接 `/api/search/next`（“加载更多”），总数改用后端 `total`；候选组过期提示重新搜索。详见 [Phase R 复查与补齐方案报告](../../issues/open/Phase_R_Management_UI_复查与补齐方案报告.md)。

---

## [x] R-006 Source Management

显示：

- Source name；
- provider；
- enabled；
- builtin；
- Git search_dirs（适用时）。

动作：

```text
enable/disable
delete user source
edit allowed search_dirs
```

Builtin 不显示 delete。

---

## [x] R-007 Git Source Add Flow

UI：

```text
输入 repository URL
↓
读取 remote top dirs
↓
选择 search_dirs
↓
确认
↓
正式 create
```

不要输入 URL 后立即创建一个 pending Source row。

---

## [x] R-008 Source Browse

只对后端声明/实现可枚举 Provider展示 Browse 入口。

不要给 Query-only API 放一个“浏览全部”空按钮。

> **复查补记（2026-08-30 已解决）**：`/api/sources` 已返回派生 `browsable`，前端据此显示浏览按钮；Query-only API Source 不再出现“浏览”。详见 [Phase R 复查与补齐方案报告](../../issues/open/Phase_R_Management_UI_复查与补齐方案报告.md)。

---

## [x] R-009 Trash UI

显示：

- trashed icons；
- trashed_at；
- Restore；
- Permanent Delete。

Retention 到期与“物理删除已完成”要在文案上区分。

> **复查补记（2026-08-30 已解决）**：`/api/icons` 已返回 `trashed_at` 与派生 `retention_expired`，卡片显示 status 与保留期/到期文案。详见 [Phase R 复查与补齐方案报告](../../issues/open/Phase_R_Management_UI_复查与补齐方案报告.md)。

---

## [x] R-010 Pending UI

按 kind 展示不同动作。

不能做一个统一：

```text
Retry / Ignore
```

按钮套所有 kind。

> **遗留标记（2026-08-30 已解决）**：Pending 页已提供「搜索 → 选候选 → 提交」
> 交互，复用 `/api/search` 与候选主链，以 `candidate_id` 调用
> `/api/pending/{id}/resolve`；不触发二次 Remote Fetch。

---

## [ ] R-011 Notification UI

保留：

- unread；
- read；
- read all；
- 历史分页。

Notification 不提供“解决问题”按钮。

> **复查补记（2026-08-30 已解决）**：通知页已实现上一页/下一页分页与页数信息，满足“历史分页”。详见 [Phase R 复查与补齐方案报告](../../issues/open/Phase_R_Management_UI_复查与补齐方案报告.md)。

---

# 21. Phase S — Browser Extension（新增）

> 复查与补齐方案见 [Phase S Browser Extension 复查与补齐方案报告](../../issues/open/Phase_S_Browser_Extension_复查与补齐方案报告.md)；2026-08-30 已按方案补齐 S-003 / S-004 / S-007 / S-010 / S-011 / S-013 缺口（Chrome / Edge 人工验收记录待本机执行后补充）。


## [x] S-001 新建 Extension 目录

建议：

```text
browser-extension/
├─ manifest.json
├─ shared/
├─ chromium/
├─ popup/
└─ options/
```

第一版只 Chrome / Edge。

---

## [x] S-002 Manifest V3 最小权限

只申请完成：

- active tab；
- 获取当前 tab favicon / title / URL；
- 必要时读取当前页面明确 icon link / manifest；

所需权限。

不要申请：

```text
<all_urls>
downloads
history
bookmarks
```

除非实际最小功能明确需要。

---

## [x] S-003 Browser Native favicon 优先

先取浏览器已经解析好的 favicon。

存在有效值：

```text
→ 不扫描 DOM / Manifest
```

---

## [x] S-004 DOM / Manifest fallback

只有 Native 不可用时：

- `<link rel=icon>`；
- apple-touch-icon；
- 显式 manifest；
- manifest.icons[]。

不猜 manifest path。

---

## [x] S-005 Hint 确定性处理

插件只做：

```text
relative → absolute
exact URL dedupe
保留 rel/sizes/type
```

不做“哪个最好”排序。

---

## [x] S-006 Options

只需要保存：

```text
PIR / Homepage Adapter 管理地址
认证密码
```

安全存储方式按浏览器 extension storage 的合理实现。

不引入 OAuth / refresh token。

---

## [x] S-007 Initialization Request

提交 Page Context：

```text
url
domain
title
description（能可靠获取才传）
icon_hints
```

后端返回三组：

```text
candidate_data
homepage_data
filename_preflight
```

---

## [x] S-008 Candidate 分页

每页：

```text
最多 10
```

Next：

```text
→ 向 PIR 请求下一批 Materialization
```

不在插件自己保留整份 Remote 文件列表并下载。

---

## [x] S-009 Bookmark Form

固定 Homepage Bookmark 能力，不动态猜 Schema。

至少：

```text
group
name
href
icon candidate
description?
```

---

## [x] S-010 Group UI

UI 可以：

```text
选择已有 group
或
输入新 group
```

最终提交只有：

```text
bookmark.group
```

不提交 `group_mode`。

---

## [x] S-011 Filename Preflight UX

后端返回 scoped occupied filenames。

用户最终改名时：

```text
→ 即时提示可以不完整
```

必须在 UI 明确最终保存仍以服务器终检为准。

---

## [x] S-012 Submit Payload

必须严格：

```text
{
  bookmark: {..., icon: candidate_id},
  overrides: {
    filename?: ...,
    force_overwrite?: true
  }
}
```

不重复：

```text
candidate_id
group_mode
overwrite_target_id
renamed=true
```

---

## [x] S-013 Chrome / Edge 验收

同一代码包分别：

- Chrome Load Unpacked；
- Edge Load Unpacked；

完成：

```text
page context
search
candidate page
submit bookmark
```

---

# 22. Phase T — Homepage Adapter（新增）

## [x] T-001 配置入口

Settings / environment 能提供：

```text
Homepage config directory
Homepage Icon Base URL override
Browser Extension access password/hash
```

Homepage config 必须是目录级 mount。

---

## [x] T-002 不创建缺失 `bookmarks.yaml`

如果：

```text
config dir exists
but bookmarks.yaml missing
```

Adapter 返回明确 Integration Not Ready。

不擅自创建 Homepage 文件。

---

## [x] T-003 Round-trip YAML 基线测试

在选择 YAML Library 前先建立 fixture：

包含：

- 注释；
- 多 Group；
- unknown Bookmark fields；
- description 缺失；
- 各类字符串。

要求 Read → Write 不做业务修改时：

```text
语义与用户未知字段保持
```

默认优先考虑 Round-trip YAML Library；若选其他库，必须通过同样 fixture。

---

## [x] T-004 Homepage Group Reader

返回当前 Group 名称列表。

只读当前 `bookmarks.yaml`。

---

## [x] T-005 Bookmark Match Preflight

至少：

```text
same URL → 提示
same base domain → weak hint
same group + same name + same href → block
```

初始化时的结果只用于 UX。

---

## [x] T-006 Final Recheck

正式写入前：

```text
重新读取当前 bookmarks.yaml
```

重新判断：

```text
same group + same name + same href
```

不能使用初始化快照直接写。

---

## [x] T-007 Group Write Rule

```text
group exists
→ append to group end

group not exists
→ create group at file bottom
→ insert first bookmark
```

不自动排序。

---

## [x] T-008 description 省略规则

```text
description 有内容
→ 写

无内容
→ 字段完全不出现
```

不要写：

```yaml
description: ""
```

除非 Homepage 本身已有该字段且用户明确保留。

---

## [x] T-009 Icon Base URL

Effective：

```text
Homepage Adapter override
or
PIR Default Stable Icon Base URL
```

最终：

```text
bookmark.icon = effective_base + stable icon route
```

Browser Extension 不提交该 Base URL。

---

## [x] T-010 Safe Write 准备

PIR 自己持久卷保存：

```text
journal
backup
manifest
```

Homepage Config 目录仅使用：

```text
same-filesystem temp file
```

用于 atomic replace。

---

## [x] T-011 Safe Write 执行

必须：

```text
read current
↓
modify in memory
↓
serialize prepared
↓
validate YAML
↓
backup
↓
write same-fs temp
↓
flush/fsync
↓
atomic replace
↓
final parse validate
↓
commit/cleanup
```

---

## [x] T-012 Homepage Safe Write Crash Tests

模拟：

```text
before replace
after backup
after temp fsync
after atomic replace
before cleanup
```

任何中断后：

- `bookmarks.yaml` 不是半份文件；
- 下一次启动/操作可以恢复或确认 committed 状态。

---

## [x] T-013 Browser Extension Access Auth

建立专门的 Extension API guard。

第一版只需要：

```text
管理地址
认证密码
固定 API surface
```

不引入：

```text
role
scope
OAuth
refresh token
device flow
```

必须测试：

- 错密码 401；
- 无密码 401；
- 正确密码仅可调用 Extension 所需 endpoint；
- 不能通过 Extension endpoint 删除 Source / Icon。

---

# 23. Phase U — API Surface 收口

## [x] U-001 重写 `/api/icons`

旧 API 当前仍返回：

```text
library_id
source_status
user_status
source_path
```

2.0 必须改为 Local Icon Object 语义。

列表不要暴露旧 Library 字段。

---

## [x] U-002 新增 `/api/sources`

替代：

```text
/api/libraries
```

API 字段用 Source / Provider 语义。

---

## [ ] U-003 删除 `/api/sync/*`

在新 Source Search 完整后删除：

- sync status；
- sync now；
- sync cancel。

不要保留“以后也许能用”。

---

## [ ] U-004 删除 duplicate_ignore API

2.0 不保留旧 Library Duplicate Ignore 生命周期。

如果 Local Search 发现相同 Hash：

```text
→ 不需要 ignore record
```

---

## [x] U-005 API Error Contract

继续保留当前：

```json
{
  "error": {
    "code": "...",
    "message": "...",
    "details": ...
  }
}
```

作为统一错误形态。

新增模块不得自行返回五花八门格式。

---

# 24. Phase V — Bootstrap 与后台 Worker

## [ ] V-001 重构 `bootstrap.py`

删除：

```text
registry.ensure_preset_hd_icons
SyncManager
recover_pending_jobs from sync
identity scan
```

启动流程改为：

```text
ensure dirs
↓
initialize 2.0 schema
↓
recover local publish jobs
↓
start asset writer
↓
start notification writer
↓
start trash scanner
↓
optional integrity initial scan
↓
register Flask routes
```

---

## [ ] V-002 Health Check

`/api/health`：

至少验证 SQLite 可访问。

不要因为某个 Remote Provider 下线就让整体 Health 503。

---

## [ ] V-003 Worker 生命周期

后台 Thread：

- Asset Writer；
- Notification Writer；
- Trash Cleaner；
- Thumbnail minimal retry / jobs；

必须：

- daemon / shutdown strategy 明确；
- 单元测试可注入同步模式或可等待完成；
- 不因为测试退出挂死。

---

# 25. Phase W — 删除旧 Sync / Library 主链

**前置条件**

以下必须已经通过测试：

- 2.0 Schema；
- Local Icon CRUD；
- Source API；
- GitHub Provider；
- Search；
- Candidate；
- Stable URL。

之后才执行删除，避免提前丢失可参考代码。

## [ ] W-001 删除 `sync/`

先确认其中仍有价值的：

```text
manifest write
recovery
rwlock concept
```

已经迁到 2.0 模块并有测试。

然后删除整个旧 Sync package。

---

## [ ] W-002 删除旧 `libraries/` 业务

删除：

- registry；
- identity；
- duplicates；
- Library icon lifecycle。

可以保留/移动：

```text
git_url.py
```

这类纯工具。

---

## [ ] W-003 删除旧 Upload 对象模型

删除：

```text
library_id='upload'
upload_dir
icon_location upload row
```

Local Upload 只是 Local Icon Create 的入口，不再是特殊 Library。

---

## [ ] W-004 清理旧 API

删除：

```text
/api/libraries
/api/sync
old pending types
duplicate_ignore
/u/
/l/
```

同时清理前端旧调用。

---

## [ ] W-005 清理旧 Schema 和 Trigger

代码库最终搜索不得再出现业务依赖：

```text
sync_record
icon_location
icon_sync_conflict
icon_ignore
source_status
user_status
library_id = 'upload'
sync_publish_journal
```

允许：

```text
设计演进文档
```

出现这些词，但运行代码不允许。

---

# 26. Phase X — Docker / README / Packaging

## [ ] X-001 更新 Docker 目录说明

仍然：

```text
/app/config
/app/icons
```

两个长期 Volume。

`/app/icons` 内部变为：

```text
objects/
thumbnails/
.publish/
```

README 不再指导用户查看 `upload/` / `libraries/`。

---

## [ ] X-002 依赖清理

保留需要的：

```text
Flask
Pillow
CairoSVG
tldextract
```

如果 Git Source 不再调用 git CLI：

```text
Dockerfile 中 git 包可以移除
```

只有确认所有代码不再使用后才删除。

---

## [ ] X-003 更新 THIRD_PARTY_NOTICES

新增实际使用的第三方 API / Library 说明：

- Iconify；
- Grida Icons；
- Open Icon；
- 新 YAML Library（如新增）。

不要把外部 Icon Set 许可证错误概括成统一许可。

---

## [ ] X-004 README 改成 2.0 当前产品

README 至少写：

- 定位；
- Docker 安装；
- Volume；
- Stable URL；
- Local Upload / Search；
- Source；
- Browser Extension；
- Homepage Integration；
- 不再介绍 Sync/Mirror。

---

# 27. Phase Y — 综合验收测试

## [ ] Y-001 Local Icon E2E

完整测试：

```text
upload
→ create
→ Stable URL 200
→ rename
→ same Stable URL still 200
→ overwrite
→ same Icon ID
→ Trash
→ Stable URL 404
→ Restore
→ Stable URL 200
→ Permanent Delete
→ 404
```

---

## [ ] Y-002 Missing E2E

```text
create icon
↓
manually remove formal file
↓
integrity scan
↓
file_status=missing
↓
Stable URL 200 Placeholder no-cache
↓
Pending + Notification
↓
user repair
↓
same icon_id
↓
Stable URL real image
```

---

## [ ] Y-003 Unknown File E2E

```text
manually place file into objects/
↓
scan
↓
Pending only
↓
no Notification
↓
import or delete
↓
Pending closes
```

---

## [ ] Y-004 Crash Recovery Matrix

对：

```text
create
overwrite
rename
permanent_delete
```

至少覆盖：

```text
preparing crash
publishing crash
DB committed / cleanup crash
```

启动后：

```text
DB + formal file state consistent
```

---

## [ ] Y-005 Search E2E

启用：

```text
Local
GitHub
Iconify
Grida
Open Icon
```

一个 Provider 强制超时。

结果：

- 其他来源正常；
- Local/Remote 统一排序；
- 不显示 Provider timeout error card；
- Candidate List 仍可继续。

---

## [ ] Y-006 Candidate Materialization E2E

构造：

```text
rank 1 valid
rank 2 invalid HTML
rank 3 valid
...
```

第一页目标 10：

```text
invalid 被跳过
后面结果补位
```

UI 不出现失败 Candidate。

---

## [ ] Y-007 Save No-refetch Test

Remote Candidate：

```text
Materialize
→ GET count = 1
↓
Save
→ GET count still = 1
```

---

## [ ] Y-008 Browser Extension + Homepage E2E

测试环境准备真实 `bookmarks.yaml` fixture。

流程：

```text
open page
→ extension context
→ search
→ candidate
→ bookmark submit
→ PIR save
→ Stable URL
→ Homepage Adapter write
```

验证：

- existing group append；
- new group bottom；
- description omission；
- icon replaced with Stable URL；
- candidate_id 不残留 YAML。

---

## [ ] Y-009 Homepage Concurrent Change Test

Initialization 后人为修改 `bookmarks.yaml`。

最终 Submit：

```text
→ Adapter 重新读取
→ Final Recheck
→ 按当前文件判断
```

不能覆盖掉用户中途修改。

---

## [ ] Y-010 Extension Auth Boundary

Extension 正确密码可以：

- init；
- page candidate；
- submit bookmark。

但不能调用：

- permanent delete；
- Source delete；
- Global settings mutation。

---

# 28. 开发顺序与阻塞关系

推荐严格按以下依赖推进：

```text
A 测试基线
↓
B Schema / Paths
↓
C Filename / Validation
↓
D Remote Fetch
↓
E Local Publish / Writer
↓
F Thumbnail
↓
G Local Icon Lifecycle / Stable URL
↓
H Pending / Integrity
↓
I Notification
↓
J Local Search / Context
↓
K Provider Core
↓
L GitHub
↓
M 3 API Providers
↓
N URL Resolver
↓
O Hard Filter / Candidate Store
↓
P Materialization
↓
Q Search API
↓
R Management UI
↓
S Browser Extension
↓
T Homepage Adapter
↓
U API 收口
↓
V Bootstrap
↓
W 删除旧架构
↓
X Packaging / Docs
↓
Y E2E / Crash Acceptance
```

## 不允许的跨阶段跳跃

例如：

```text
Local Publish 还没完成
→ 不应先写 Browser Extension Save Flow

Candidate Store 还没完成
→ 不应先在前端自己拼 Search Candidate 状态

Homepage Safe Write 还没完成
→ 不应让 Extension 直接修改 YAML

2.0 Source API 还没完成
→ 不应先删除所有 libraries/git 工具代码
```

---

# 29. 对编码模型的硬性实现约束

如果该清单交给 Codex / OpenCode / 其他编码模型，Prompt 中应同时包含以下约束：

1. **一次只实现当前 Task/小批次 Tasks。**
2. 不因为发现“更好的架构”擅自改 PRD。
3. 不新增数据库字段，除非：
   - 正式 PRD 已要求；
   - 或是纯实现索引 / FTS /内部辅助，并明确不是业务事实。
4. 不恢复 Library Sync。
5. 不为了复用旧代码保留错误业务语义。
6. 不因为“旧代码已经能跑”就跳过 2.0 验收标准。
7. 每个核心 Task 完成时：
   - 运行相关 pytest；
   - 运行全量 pytest；
   - 报告修改文件；
   - 报告仍未完成的下游 Task；
   - 不自动开始下一个 Epic。
8. 如果实现时发现 PRD 真正矛盾：
   - 停止该冲突点；
   - 指出冲突的两条现有规则；
   - 不自行选择新的产品行为。
9. 如果只是：
   - 类名；
   - 内部函数拆分；
   - batch 数；
   - mutex/worker 实现；
   - Parser 组织；
   则属于实现问题，直接按最简单可靠方式完成，不新开产品决策。
10. 禁止把历史《设计演进与弃用方案记录》当作实现依据。

---

# 30. 第一批建议实际开工任务

如果现在马上开始编码，不建议一次把整个清单交给模型执行。

第一批应只包含：

```text
A-001 ~ A-005
B-001 ~ B-010
C-001 ~ C-009
```

目标：

> **先把测试、路径、2.0 SQLite、Filename、Content Validation 这块底座做干净。**

第二批再做：

```text
D + E
```

目标：

> **Remote Fetch + Local Publish / Crash Recovery。**

只有这两批稳定后，才应该继续 Local Icon 生命周期和 Search。

---

# 31. 任务完成定义（Definition of Done）

单个 Task 只有同时满足以下条件才可以勾选：

```text
[1] 代码已实现
[2] 对应旧业务冲突已移除或隔离
[3] 自动测试已添加
[4] 新测试通过
[5] 全量测试通过
[6] 没有绕过 PRD 的临时捷径
[7] 没有留下“TODO: later fix correctness”
[8] 对外 API / DB / 文件系统行为符合本任务验收
```

Epic 完成还必须：

```text
[9] 运行该 Epic 的 E2E/异常测试
[10] 确认没有旧架构入口仍能绕过新主链
```

---

# 32. 最终目标

完成本任务清单后，代码库应从当前：

```text
Upload
+
Git Library Mirror
+
Sync Engine
+
Library / Location
```

运行结构，转化为当前正式 PRD 要求的：

```text
Local Icon Object
+
Local Publish
+
Stable Icon URL
+
Search Context
+
Local / Git / API / URL Resolution
+
Unified Candidate Pipeline
+
On-demand Materialization
+
Pending / Notification
+
Browser Extension
+
Homepage Adapter
```

同时保持：

```text
Flask
SQLite
单容器
轻量
自托管
本地优先
```

这才是 PIR 2.0 第一版实现完成的基线。

---

# 33. Phase Z — 追加登记：Browser Extension 可选页面事实接线（name / keywords）

## 登记说明

- 登记依据：PRD v0.5「Search 输入模型」§4 Browser Extension 输入【冻结】：插件拥有网页事实，可提交 `url / domain / title / description / name / keywords / icon_hints`；已经明确知道字段含义时直接结构化提交，不让 PIR 重复猜测。
- 现状缺口：任务清单 J-004 与 S-007 的验收只列五字段（url / domain / title / description / icon_hints），当前实现也只接线这五字段；PRD 允许但清单未要求的可选字段 `name / keywords` 未接入。现登记为正式任务补齐接线。
- 依赖：J-004（Browser Search Context）、S-007（Initialization Request）均已完成，本任务在其基础上扩展，不得回退既有行为。
- 本任务为追加登记，不改变第 28 节 A→Y 的依赖顺序；可独立于既有 Phase 执行。

## [x] Z-001 支持 Browser Extension 提交 name / keywords 并进入 CanonicalSearchContext

> 已按 [Phase S Browser Extension 复查与补齐方案报告](../../issues/open/Phase_S_Browser_Extension_复查与补齐方案报告.md) 实施并回填（2026-08-30）：后端 `from_browser` / `browser_init` 完成 name / keywords 接线与测试；扩展侧确定性收集与提交已完成。


### 背景与现状

当前链路：

```text
browser-extension/chromium/page-context.js
→ 只收集 url / domain / title / icon_hints；不收集 description / name / keywords

browser-extension/popup/popup.js
→ POST /api/browser/init 请求体固定为
   { url, domain, title, description: "", icon_hints }

app/icon_library/api/browser.py::browser_init
→ 只从请求体抽取 url / domain / title / description / icon_hints

app/icon_library/search/context.py::from_browser
→ 只接收 url / domain / title / description / icon_hints
```

后果：即使页面存在可确定性取得的显式事实（如 `og:site_name`、`meta keywords`），扩展也不会提交；PIR 只能依赖 title / domain 猜测，与 PRD「已明确字段含义时直接结构化提交」不一致。

目标：让扩展在存在可靠页面事实时提交 `name` 与 `keywords`，后端完整接收并写入 Search Context；不存在可靠事实时不提交、不猜测。

### 修改点（按链路自前向后）

1. `browser-extension/chromium/page-context.js`
   - 新增确定性收集：
     - `name`：读取 `<meta property="og:site_name">`，存在且内容非空时取该值；否则不设置。不得用 title 截断、不得猜品牌名。
     - `keywords`：读取 `<meta name="keywords">`，存在且内容非空时按 `,` / `;` 拆分，逐项 trim、去空、去重后返回数组；否则返回空数组。
   - 只读取页面显式声明，不扫描正文、不做语义推导；符合 PRD「不变成爬虫」与「原始事实不可破坏」。
   - 保持既有 url / domain / title / icon_hints 收集行为不变。
2. `browser-extension/popup/popup.js`
   - init 请求体增加 `name` 与 `keywords` 字段，仅当非空时携带；空则不出现该字段（与 S-007「能可靠获取才传」同一规则）。
3. `app/icon_library/search/context.py::from_browser`
   - 新增参数 `name=None, keywords=None`；空字符串 / 空数组归一为 `None` / `[]`；写入 `CanonicalSearchContext`；`input_origin` 保持 `browser_extension`。
4. `app/icon_library/api/browser.py::browser_init`
   - 从请求体读取 `name` / `keywords` 并传入 `from_browser`；不得把 name / keywords 压回 raw string 让后端重新猜测。
5. 下游锁定（预期无需改动，但须用测试确认）：
   - `CanonicalSearchContext.match_terms()` 已把 name + keywords 纳入检索词；
   - `dispatcher.dispatch_search` → `search_local` 与 Provider Context Projection 自动消费这两个字段；
   - `_filename_preflight` 基于 `match_terms()`，将随 name / keywords 生效。

### 不做的事

- 不新增 SQLite 字段；Search Context 不进入数据库、不跨重启恢复。
- 不改变 PRD 冻结语义：name / keywords 只是 Search 输入字段，不参与 Icon 身份，不改变检索规则。
- 不做语义扩写：扩展只提交页面显式声明的事实；后端仍禁止 `github → developer / repository` 这类主动扩展。
- 不改动 J-004 / S-007 已验收的既有五字段行为。
- 不处理 description 的既有偏差（见文末「关联观察」）。

### 验收标准（全部满足才算完成）

后端自动测试：

1. `from_browser(name="GitHub", keywords=["git"])`：`ctx.name == "GitHub"`、`ctx.keywords == ["git"]`、`ctx.input_origin == "browser_extension"`。
2. `from_browser(name="", keywords=[])`：`ctx.name is None`、`ctx.keywords == []`。
3. `match_terms()` 在提供 name / keywords 后包含二者，且去空、去重。
4. `POST /api/browser/init` 携带 name / keywords 时，候选结果按 name 命中（例如 name="github"、title 为空时仍返回 github.png 本地候选）；不带时行为与现状一致。
5. `POST /api/browser/init` 不携带 name / keywords 时后端不报错，Search Context 中二者为空。

扩展人工验收（Chrome / Edge，Load Unpacked，按 S-013 方式）：

6. 打开带 `og:site_name` 的页面：init 请求体包含对应 name。
7. 打开带 `meta keywords` 的页面：init 请求体包含拆分后的 keywords 数组。
8. 两者均缺失的页面：init 请求体不含 name / keywords 字段。
9. 页面无显式声明时，扩展不自行构造 name / keywords。

### 测试要求

- 后端：在 `app/tests/` 增加用例（建议 `test_browser_api.py` 或新建 `test_browser_context_fields.py`），覆盖上述验收 1～5；新增用例通过，且全量 `pytest` 通过。
- 扩展：当前无 JS 测试框架，按 S-013 人工验收并记录结果；若后续引入扩展测试环境，再补自动化。

### DoD 对照（第 31 节）

- [1] 代码已实现；
- [2] 既有 J-004 / S-007 行为不回退（旧五字段验收保持通过）；
- [3] 自动测试已添加；
- [4] 新测试通过；
- [5] 全量测试通过；
- [6] 无绕过 PRD 的临时捷径；
- [7] 无「TODO: later fix correctness」类遗留；
- [8] 对外 API / 扩展行为符合本节验收标准。

### 关联观察（不在本任务范围，另行登记）

- S-007 原文要求 `description（能可靠获取才传）`，但当前 `page-context.js` 不收集 meta description，`popup.js` 恒传 `description: ""`，与该项验收存在偏差。本任务不处理；如确认需要修复，应单独追加任务登记。
