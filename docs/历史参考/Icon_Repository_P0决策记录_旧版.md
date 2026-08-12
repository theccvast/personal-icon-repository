# Icon Repository P0 决策记录

> 已归档：本文档仅供追溯，不再作为设计依据。当前唯一事实源为 `docs/PRD/Icon_Repository_PRD_v2.0.md`。

> 状态：讨论中
> 建立日期：2026-08-05
> 关联文档：`Icon_Repository_PRD_v1.0.md`、`Icon_Repository_待确认事项清单_v1.0.md`

本文档记录 P0 问题的当前讨论结论和待决事项，作为后续回写 PRD 的依据。PRD 仍是产品目标文档；本记录不表示相关功能已经实现。

## 决策原则

- 产品以自定义图标为主，HD-Icons 是默认关闭的可选上游 Library。
- MVP 必须具备通用 Git Library 能力，HD-Icons 仅作为首个预配置的真实验证 Library，不得成为领域模型中的特殊分支。
- 不因未来来源类型或私有仓库需求，提前实现当前不需要的认证、插件或同步抽象。
- 所有同步都以不破坏已发布资源为前提；不持久化 Git 历史，不执行 Git 提交或推送。

## P0 状态总览

| 编号 | 议题 | 状态 |
|---|---|---|
| P0-01 | MVP 远程来源范围 | 已决定 |
| P0-02 | Git 来源参数 | 已决定 |
| P0-03 | Git 增量同步基线 | 已决定 |
| P0-04 | ID 最终格式 | 已决定 |
| P0-05 | SQLite 最终 DDL | 已决定 |
| P0-06 | settings 存储模型 | 已决定 |
| P0-07 | 增量同步最终提交顺序 | 已决定 |
| P0-08 | 未解决冲突与 Ignore 持久化 | 已决定 |
| P0-09 | 同步时间字段与调度基线 | 已决定 |
| P0-10 | 路径链接 | 已决定 |
| P0-11 | 缺失资源响应细节 | 已决定 |

## P0-01 MVP 远程来源范围

**状态：已决定**

MVP 支持用户明确添加的通用 Git Library，首个来源类型为 `git`。HD-Icons 使用同一套 Library、同步、索引和外链机制，只是预配置来源。

当前不实现本地或挂载目录型来源、WebDAV 和其他非 Git 来源，以及私有 Git 仓库。目录型来源及其他协议保留为后续产品能力，不能反向复杂化当前 Git MVP。

## P0-02 Git 来源参数

**状态：已决定**

| 参数 | 决策 |
|---|---|
| 来源地址 | 必填，仅接受公开 HTTPS Git 仓库地址。 |
| `source_type` | 用户明确选择 `git`，系统不依据 URL 猜测。 |
| 分支 | 可选；未填写时首次同步解析远端默认分支，并持久化实际分支名。 |
| Tag / 固定 Commit | 当前不支持。 |
| 仓库子目录 | 当前不支持。MVP 只添加整个 Git 仓库，不保存或暴露子目录来源配置。 |
| 私有仓库认证 | 当前不支持 Token、用户名密码、SSH 密钥、凭据代理或其他认证方式。 |
| Git 协议 | 不接受 `git://`、SSH URL 或 SCP 风格地址。 |

同一个规范化 Git 仓库地址在同一时刻只能对应一个现存 Library。用户再次添加时提示该仓库已存在，而不是按目录、分支或显示名称创建第二个 Library。删除该 Library 后，其数据库记录、图标资源、缩略图、Ignore 与同步记录全部清除；再次添加视为新的 Library，生成新的 `L_<id>`。

仓库地址的规范化仅消除 URL 语法等价差异，例如 scheme 与域名大小写、末尾 `/`、以及 `.git` 后缀。无法安全确认等价的不同地址不得自动合并，交由用户使用已添加 Library。

## P0-03 Git 增量同步基线

**状态：已决定**

每个 Git Library 持久化 `tracked_branch`、`last_remote_revision`，以及每个来源路径的 `source_blob_id`。`tracked_branch` 是首次同步确定的追踪分支；后续同步始终跟随该分支。`last_remote_revision` 是最近一次成功发布内容对应的 Commit SHA。`source_blob_id` 仅用于无需下载文件内容时的同步比对，不能取代应用自己的文件内容 Hash。

同步流程：

1. 使用 `git ls-remote` 查询追踪分支的最新 Commit SHA；SHA 未变化时结束任务，不 clone、不扫描、不写入。
2. SHA 变化时，在容器内部临时目录创建 `--bare --depth 1 --filter=blob:none` 的 Git 临时仓库。该仓库仅取得当前提交和目录树元数据，不取得 Git 历史或文件 Blob。
3. 读取仓库目录树，获得路径、格式、Git Blob ID 和大小；与 SQLite 中保存的来源路径、Blob ID、内容 Hash、状态和 Ignore 记录生成同步计划。
4. 对未变更、已明确忽略或已由用户删除且匹配 Ignore 规则的文件，不下载文件内容。
5. 仅按 Blob 获取计划中需要保留的新增或变化图标，计算应用内容 Hash，并尽力在临时目录生成所需缩略图；缩略图生成失败不阻断该 Icon 的主发布。
6. 图标原文件与数据库主关系成功发布后，才写入新的 `last_remote_revision`。已成功生成的缩略图随同本次发布；缩略图生成失败只留下待重建缓存，不回滚图标对象。失败、取消和校验失败必须保留旧值与旧资源。

初次同步同样不完整 clone 仓库：只取得当前提交和目录树，并只下载通过校验、且需要纳入 Library 的图标文件。README、源码、构建产物、Git 历史和 `.git` 工作目录都不进入正式图标库。

若公开 Git 服务不支持 partial clone 的 `blob:none` filter，MVP 返回明确的不支持错误；不得退回为完整 clone。`git ls-remote` 本身只能提供分支 SHA，无法做 Ignore 判断。Ignore 可以在获取最新目录树元数据后、下载文件 Blob 前进行匹配；同一路径但 Blob ID 已变化的处理遵循 P0-08。

## P0-04 ID 最终格式

**状态：已决定**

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

- 使用密码学安全随机源生成八位小写十六进制主体，即 `secrets.token_hex(4)`；随机性只服务于唯一性，不构成访问认证。
- SQLite 对 ID 施加唯一约束；发生冲突时重新生成后再插入。
- 数据库存储和系统生成的链接一律采用规范小写。
- 对外 ID 路由匹配大小写不敏感；服务端先规范化为大写类型前缀和小写十六进制主体后查询，以便人工输入和外部系统使用。
- ID 是唯一对象身份；对象正常修改不更换 ID，彻底删除后不永久保留该 ID。

ID 外链支持两种形式：

```text
/{icon_id}
/{icon_id}.{extension}
```

扩展名可选，不参与对象身份判断。请求带扩展名时，容器必须校验其与 Icon Object 的唯一实际格式一致；不带扩展名时，容器从对象记录确定实际文件与响应类型。扩展名不匹配时的默认图标与 HTTP 响应细节在 P0-11 决定。

管理页点击 Icon Object 时，复制 `settings` 指定的默认链接。默认复制模式仅有 `id` 与 `path`，默认值为 `id`：

- 默认模式为 `id` 时，`default_id_link_include_extension = 0` 复制 `/{icon_id}`，值为 `1` 时复制 `/{icon_id}.{extension}`。
- 默认模式为 `path` 时，Upload 复制 `/u/{filename}`；Git Library 复制 `/l/{library_id}/{relative_path}`。
- `default_id_link_include_extension` 是 ID 链接模式专属的持久化设置。settings UI 仅在默认模式为 `id` 时显示“ID 链接带扩展名”开关；切换至 `path` 时隐藏但不清空该值，切回 `id` 时恢复该值。
- 右键菜单始终提供三种显式临时选择，且不继承默认模式或扩展名开关：复制 ID 链接（无扩展名）、复制带扩展名 ID 链接、复制路径链接。

## P0-05 SQLite 最终 DDL

**状态：已决定**

容器必须分别持久化配置状态与图标资源：

```text
/app/config/
  icon-library.sqlite3

/app/icons/
  upload/
  libraries/
    {library_directory_name}/
      identity_file
      {Git 仓库的目录结构与图标文件}
  thumbnails/
    I_<icon_id>.<thumbnail_extension>
```

- `/app/config` 保存 SQLite 数据库，以及未来明确需要持久化的非图标配置；部署时必须独立映射。
- `/app/icons` 只保存与图标直接相关的实际资源和缩略图；部署时也必须独立映射。
- `settings` 进入 SQLite 的统一数据模型，不再以 JSON 文件作为业务配置事实源。
- SQLite 是整个容器的唯一业务事实源，统一管理 Upload 与 Library 的对象、来源、同步、状态与设置。identity manifest 仅可作为目录改名或数据库恢复时的辅助身份信息，不得覆盖数据库事实。
- `libraries/` 是所有具体 Library 的固定父目录。每个 `library` 代表一个完整 Git 仓库，且只能位于该目录中；其他位置不识别为 Library。
- 每个 Library 根目录直接承载下载后的 Git 仓库目录结构，不建立额外的 `icons/` 子目录。根目录中的 identity file 是软件额外写入的本地身份文件，不属于远端仓库内容，必须在同步、扫描与路径链接中排除。
- identity file 固定命名为 `ICON_REPOSITORY_LIBRARY_IDENTITY.json`，位于每个 Library 根目录。文件使用 JSON，至少包含 `_notice`、`version`、`library_id`、`original_name` 与规范化 `source_url`；`_notice` 是面向用户的删除、移动和编辑警告，不使用 JSON 不支持的 `#` 或 `//` 注释。添加 Git Library 时若远端仓库根目录已有该保留文件名，必须拒绝添加，不得覆盖远端文件。
- `directory_name` 不是 Library 的唯一身份。目录被用户重命名后，系统只扫描 `libraries/` 的直接子目录身份文件；仅当找到唯一且与数据库中 Library ID、来源身份匹配的目录时，才更新 `library.directory_name`。身份文件缺失、损坏、不匹配或重复时生成异常，不自动猜测。
- `library.source_url` 仅保存规范化后的公开 HTTPS Git URL，不保留原始输入 URL。该规范化值是 Git Library 同仓库唯一性约束与 identity file 来源身份的唯一 URL 依据；规范化规则遵循 P0-02。
- Git Library 只有在首次同步于临时目录完全成功后，才创建正式 Library 目录、identity file 与数据库记录；首次同步失败不保留半成品。故正式 Git Library 的 `tracked_branch` 与 `last_remote_revision` 均为非空的已确定值。
- `library.original_name` 表示来源仓库的原始名称，由规范化 Git URL 推导；`library.display_name` 初始等于原始名称，之后可独立修改。目录改名不改变这两个名称。Upload 特殊行固定为 `original_name='upload'`、`display_name='Upload'`。
- 当前不建立 `libraries` 表，避免与 `libraries/` 父目录混淆。单个 Git 仓库的业务记录统一使用单数 `library` 表；未来若出现多个存储根或分组，再通过迁移引入语义明确的 `library_root` 表。
- Upload 与 Git Library 图标共用统一 `icon` 表，均拥有全局唯一的 `I_<id>`；`/{icon_id}` 只查询该统一对象表，不按来源分流。Upload 使用固定、受保护的特殊 `library_id=upload`，不使用 `NULL`；Git Library 使用 `L_<8位小写十六进制>`。`upload` 是 `library` 表中的特殊来源记录，资源根固定为 `/app/icons/upload/`，不可删除、不可作为普通 Git Library 展示，且不具备来源地址、分支、远端版本或自动同步。
- 数据库初始化必须创建唯一 `library_id=upload` 的特殊行。`CHECK` 约束必须强制该行的 `source_type=upload` 且 Git 字段为 `NULL`，普通 Git 行则须满足对应的 Git 字段约束；涉及 `NULL` 的条件使用 `IS NULL`、`IS NOT NULL` 与 `CASE` 表达。另以 SQLite `BEFORE DELETE`、`BEFORE UPDATE` 触发器拒绝删除或修改该特殊行。应用层也必须将其排除在普通 Library 的展示、编辑、删除与同步入口之外。
- `icon.original_name` 与 `icon.display_name` 描述具体 Icon Object，与同名的 Library 字段互不复用。Git Library 图标保留来源文件的原始名称，并具有独立显示名称；Upload 图标的原始名称与显示名称恒相等，均保留上传文件名。
- `icon` 表不保存冗余的 `format` 字段。图标格式由 `icon.original_name` 的最后一个扩展名唯一派生，写入与同步时必须校验其为允许格式；比较时规范化为小写。无扩展名 ID 链接的实际格式与带扩展名 ID 链接的匹配，均使用该派生值。
- `icon.content_hash` 使用 SHA-256 且非空，是 Icon Object 复合身份判断中最重要的内容条件。内容 Hash 相同本身不能合并 Icon Object，但不相同则绝不能合并。
- 同一 Icon Object 的多个 Location 必须位于同一个 `library_id`，来源完整文件名相同、扩展名（即格式）相同，且 `content_hash` 相同。即使基础名称相同，不同格式的文件也必须是不同 Icon Object，拥有独立 Icon ID。同步中的 Ignore 与路径复用冲突处理遵循 P0-08；不同内容 Hash 不得自动合并为同一对象。
- `icon_location` 是所有 Icon Object 的统一位置关系，`library_id` 非空。Upload 与 Git Library 都必须拥有 Location；Upload 当前只有一个扁平 Location，其 `library_id=upload`，`local_path` 只能是文件名，`source_path` 与 `source_blob_id` 为 `NULL`。Git Library 的 Location 使用对应 `L_<id>`，`local_path` 与 `source_path` 为标准相对路径，`source_blob_id` 为 Git Blob ID。未来 Upload 支持子目录或多路径时，继续复用该关系，不创建第二套 Upload Location 表。
- `icon_location` 不设独立 `location_id`，主键为 `(library_id, local_path)`。每条 Location 通过非空 `(icon_id, library_id)` 复合外键唯一归属一个 Icon Object，同一 Icon Object 可拥有多个 Location；Git Library 的 `(library_id, source_path)` 也必须唯一。
- `source_status` 与 `user_status` 只属于单个 Icon Object，且共用 `alive`、`deleted` 两个状态值。对于 Git Library 内的 Icon Object，`source_status` 表示对应远端来源文件是否仍存在，`user_status` 表示用户意图；两者不可合并为单一字段。Library 本身不使用这套状态，用户删除 Library 即整体删除。
- 当一个 Icon Object 初始为双 `alive` 时，必须基于最先发生的 `alive -> deleted` 转换处理；同一 Library 内同步与用户操作必须串行，转换时读取旧状态，不需要额外保存“谁先删除”的字段。
- 用户先将 `user_status` 设为 `deleted` 时，立即清空该对象的所有本地图标文件与缩略图，保留 `icon` 及其 `icon_location` 记录，并写入该 Library 的 Ignore 记录，防止远端仍为 `alive` 的对象在后续同步中重新下载。
- 远端先将 `source_status` 设为 `deleted` 而 `user_status` 仍为 `alive` 时，保留本地文件和全部数据库记录，仅告警并等待用户决定。用户选择保留时，状态维持 `source_status=deleted`、`user_status=alive`，并写入 Ignore，后续同步不得因远端缺失删除该对象；用户选择不保留时，物理删除本地文件、缩略图及全部相关数据库记录。
- Upload 当前不使用删除状态：存在的 Upload Icon 的两个状态恒为 `alive`；用户删除或发现映射目录文件已移除时，直接删除对应 Icon、Location、缩略图及关联规则。Upload 不存在远端同步冲突。
- 每个 Icon Object 的 Location 必须全部属于与 `icon.library_id` 相同的 Library 边界。Library 图标的多个 Location 只能出现在同一个 Library 内；不同 Library 或 Upload 即使内容 Hash 相同，也必须是独立 Icon Object，不得自动合并。Hash 比较、重复检查与用户确认的 Location 合并均以相同 `library_id` 为边界。
- `icon_location.library_id` 冗余保存来源边界，便于路径唯一约束和同步查询；DDL 必须通过复合关系或 SQLite 触发器保证其始终与 `icon.library_id` 相同，不需要 `NULL` 专用约束。
- 每个 Icon Object 只有一个管理页面缩略图缓存。缩略图使用统一根目录，文件名以全局 `I_<id>` 为基础，不使用原文件名、显示名称、Library 名称或来源路径。
- 缩略图只服务管理页面展示；对外 ID 链接和 Library 路径链接始终返回实际图标文件。缩略图生成失败不阻止 Icon Object 存在，但应由异常机制报告并允许后续重试。
- `icon` 表不保存 `thumbnail_path`。缩略图路径固定为 `/app/icons/thumbnails/{icon_id}.{thumbnail_extension}`，由 Icon ID 与全局缩略图输出规格推导；缩略图输出扩展名与最终生成规格仍由 P1-01 决定。

`library`、`icon` 与 `icon_location` 的具体字段、复合外键、CHECK 约束和索引仍待本轮 P0-05 继续讨论。

### sync_record

`sync_record` 只持久化已经实际开始、且已到达终态的 Git 同步摘要；不记录排队任务或运行中任务，也不得关联 `library_id=upload`。运行状态、任务锁与取消能力仅存在于进程内。

首次添加 Git Library 的同步属于创建前流程。首次同步失败时尚不存在 `library`，因此不写入 `sync_record`；错误只作为本次操作结果与容器日志输出。首次同步完全成功时，正式创建 `library` 及其 `success` 同步记录；与文件、缩略图的精确原子发布顺序属于 P0-07。

`sync_record` 的状态仅为 `success`、`failed`、`cancelled` 或 `conflict`；每条记录都已经结束，因此 `finished_at` 始终非空。

| 字段 | 约束与含义 |
|---|---|
| `id` | SQLite 整数主键，仅供内部管理。 |
| `library_id` | 非空，所属 Git Library。 |
| `trigger` | 非空，仅为 `manual` 或 `auto`。 |
| `status` | 非空，仅为 `success`、`failed`、`cancelled` 或 `conflict`。 |
| `started_at` | 非空，UTC Unix 秒；与实际任务启动及 `last_sync_attempt_at` 使用同一时点。 |
| `finished_at` | 非空，UTC Unix 秒。 |
| `observed_remote_revision` | 本次实际观察到的远端 Commit SHA；在成功取得远端版本前失败或取消时为 `NULL`。 |
| `added_count`、`modified_count`、`deleted_count` | 非空、默认 `0`、不得为负；只统计本次已经成功发布的实际变更。 |
| `error_summary` | `success` 时为 `NULL`；`failed`、`cancelled` 或 `conflict` 时保存用户可理解的终态摘要。 |

`status=success` 包含远端 SHA 未变化但 `ls-remote` 查询成功的任务，此时三个计数均为 `0`。`conflict` 是按 P0-08 安全停止、等待用户决定的业务终态，不是 `failed`；冲突、失败和取消均不得产生已发布变更，三个计数均为 `0`。

进程异常退出、被强制终止或容器重启时，运行中的任务不补造 `sync_record` 终态；只能通过容器日志和已在任务启动时更新的 `library.last_sync_attempt_at` 判断该次尝试。

- 仅 `success` 更新 `library.last_successful_sync_at`；只有成功发布实际内容变化时才更新 `library.last_remote_revision`。
- DDL 以外键和触发器保证 `library_id` 指向 Git Library，拒绝 Upload 记录。
- 删除 Library 时级联删除其全部 `sync_record`。
- P0 默认每个 Git Library 最多保留 100 条 `sync_record`。实际数量由 P0-06 的全局设置 `sync_record_retention_limit` 决定，允许范围为 10 至 1000。每次新增终态记录后，必须在同一 SQLite 事务内裁剪该 Library 最旧的超额记录；裁剪失败则新增记录也回滚。P0 不提供手动清理入口。

#### 已冻结的终态记录 DDL 片段

以下片段定义 `sync_record` 的字段、终态约束、Library 级联删除、拒绝 Upload 的触发器，以及终态历史不可变触发器。

```sql
CREATE TABLE sync_record (
  id INTEGER PRIMARY KEY,
  library_id TEXT NOT NULL,
  "trigger" TEXT NOT NULL,
  status TEXT NOT NULL,
  started_at INTEGER NOT NULL,
  finished_at INTEGER NOT NULL,
  observed_remote_revision TEXT,
  added_count INTEGER NOT NULL DEFAULT 0,
  modified_count INTEGER NOT NULL DEFAULT 0,
  deleted_count INTEGER NOT NULL DEFAULT 0,
  error_summary TEXT,

  CONSTRAINT sync_record_trigger_enum CHECK (
    "trigger" IN ('manual', 'auto')
  ),
  CONSTRAINT sync_record_status_enum CHECK (
    status IN ('success', 'failed', 'cancelled', 'conflict')
  ),
  CONSTRAINT sync_record_counts_nonnegative CHECK (
    added_count >= 0
    AND modified_count >= 0
    AND deleted_count >= 0
  ),
  CONSTRAINT sync_record_optional_text_nonempty CHECK (
    (observed_remote_revision IS NULL OR length(observed_remote_revision) > 0)
    AND (error_summary IS NULL OR length(error_summary) > 0)
  ),
  CONSTRAINT sync_record_terminal_fields CHECK (
    CASE
      WHEN status = 'success' THEN
        error_summary IS NULL
        AND observed_remote_revision IS NOT NULL
        AND length(observed_remote_revision) > 0
      WHEN status = 'conflict' THEN
        error_summary IS NOT NULL
        AND length(error_summary) > 0
        AND observed_remote_revision IS NOT NULL
        AND length(observed_remote_revision) > 0
      WHEN status IN ('failed', 'cancelled') THEN
        error_summary IS NOT NULL
        AND length(error_summary) > 0
      ELSE 0
    END
  ),
  CONSTRAINT sync_record_unpublished_counts CHECK (
    CASE
      WHEN status = 'success' THEN 1
      ELSE added_count = 0
        AND modified_count = 0
        AND deleted_count = 0
    END
  ),
  CONSTRAINT sync_record_library_fk
    FOREIGN KEY (library_id)
    REFERENCES library (library_id)
    ON DELETE CASCADE
);

CREATE TRIGGER sync_record_require_git_library_insert
BEFORE INSERT ON sync_record
FOR EACH ROW
WHEN NOT EXISTS (
  SELECT 1
  FROM library
  WHERE library_id = NEW.library_id
    AND source_type = 'git'
)
BEGIN
  SELECT RAISE(ABORT, 'sync record requires an existing git library');
END;

CREATE TRIGGER sync_record_require_git_library_update
BEFORE UPDATE OF library_id ON sync_record
FOR EACH ROW
WHEN NOT EXISTS (
  SELECT 1
  FROM library
  WHERE library_id = NEW.library_id
    AND source_type = 'git'
)
BEGIN
  SELECT RAISE(ABORT, 'sync record requires an existing git library');
END;


CREATE TRIGGER sync_record_prevent_update
BEFORE UPDATE ON sync_record
FOR EACH ROW
BEGIN
  SELECT RAISE(ABORT, 'sync record is immutable');
END;
```

- `success` 与 `conflict` 必须已有实际观察到的远端 Revision；`failed` 与 `cancelled` 允许在获取远端 Revision 前或后结束。
- 只有 `success` 可以有非零发布计数；其余终态不发布任何变更，三个计数均必须为 `0`。
- 外键保证 Library 存在，触发器进一步保证它是 Git Library；首次同步失败时尚无 Library，因而不写入本表。
- `sync_record` 仅在终态时插入一次，之后完全禁止 `UPDATE`，包括无变化更新。重试、再次同步和再次冲突均新增记录；保留数量裁剪与 Library 级联删除使用 `DELETE`，不受该触发器影响。

#### 终态记录数量上限

每个 Git Library 保留最新 `sync_record_retention_limit` 条 `sync_record`，默认值为 100。新增终态记录后，在同一数据库事务内按 `started_at DESC, id DESC` 保留最新的设置数量，并执行：

```sql
DELETE FROM sync_record
WHERE id IN (
  SELECT id
  FROM sync_record
  WHERE library_id = :library_id
  ORDER BY started_at DESC, id DESC
  LIMIT -1 OFFSET :retention_limit
);
```

`id` 是同一秒内多个任务的稳定次序。裁剪只删除该 Library 的超额历史，不影响其他 Library，也不改变 Library 删除时的外键级联规则。

设置值降低时，保存设置与对全部 Git Library 执行该裁剪必须处于同一 SQLite 事务；设置值上调只影响后续保留数量，不恢复已删除历史。

#### 强制中断与自动重试最终规则

- 已存在 Git Library 的同步以单独提交 `library.last_sync_attempt_at` 作为实际启动边界；该值在执行远端查询、下载或发布前写入，并且是自动调度的唯一时间依据。
- 正常停止时，进程应尽力取消任务并写入 `cancelled` 终态记录。进程被强制终止、容器被强制关闭或断电时，不保证有机会写入任何终态 `sync_record`，重启后也不补造终态历史。
- 强制中断后，`last_sync_attempt_at` 保留本次启动时间，`last_successful_sync_at` 与 `last_remote_revision` 保留上一次成功值。自动同步严格按 `当前时间 - last_sync_attempt_at >= 配置间隔` 判断，不因缺少终态记录在重启后立即重试；默认间隔为 24 小时，手动同步可绕过等待。
- 不新增 `running`、`interrupted` 等持久化状态，不建立持久化运行标记、恢复状态机或自动补写失败记录。
- 首次添加 Git Library 属于创建前流程。其间被强制中断时，不留下 `library` 或 `sync_record`；用户重新执行添加流程。
- 强制中断不得破坏已经发布的资源。临时文件清理以及图标文件、缩略图与数据库的发布和恢复顺序属于 P0-07。

### library

`library` 只保存来源身份和同步基线；同步任务过程、错误摘要与增删改计数只进入 `sync_record`。

| 字段 | 约束与含义 |
|---|---|
| `library_id` | 主键，仅允许 `upload` 或 `L_<8位小写十六进制>`。 |
| `original_name` | 非空；Git 由规范化 URL 推导，Upload 固定为 `upload`。 |
| `display_name` | 非空；Git 初始等于 `original_name`，Upload 固定为 `Upload`。 |
| `source_type` | 非空，仅为 `upload` 或 `git`。 |
| `source_url` | Upload 为 `NULL`；Git 非空，保存规范化公开 HTTPS URL。 |
| `directory_name` | Upload 为 `NULL`；Git 非空，对应 `libraries/` 下的直接子目录。 |
| `tracked_branch` | Upload 为 `NULL`；Git 非空，为首次同步解析后的实际分支。 |
| `last_remote_revision` | Upload 为 `NULL`；Git 非空，为最近一次成功发布内容的 Commit SHA。 |
| `last_sync_attempt_at` | Upload 为 `NULL`；Git 非空，为最近一次实际启动同步的 UTC Unix 秒。 |
| `last_successful_sync_at` | Upload 为 `NULL`；Git 非空，为最近一次成功同步的 UTC Unix 秒。 |
| `auto_sync_enabled` | Upload 为 `NULL`；Git 非空，仅为 `0` 或 `1`。 |

约束：

- Git Library 只在首次同步成功后创建，故其分支、远端版本与两个同步时间均不得为 `NULL`。
- `library_id=upload` 是唯一特殊行；其来源类型、名称和全部 Git 字段必须为上述固定值。
- 规范化 `source_url` 全局唯一，保证同一 Git 仓库只能存在一个现存 Library。
- `directory_name` 全局唯一。它不是 Library 身份，而是当前占用的 `libraries/` 直接子目录；两个 Git Library 不得同时指向同一物理目录。
- Git 行中规定为非空的文本字段必须拒绝空字符串。该 `CHECK` 只保证最小结构完整性；URL、路径、分支与名称的语义、规范化和合法性仍由业务入口负责。
- `CHECK` 约束区分 Upload 与 Git 行；`BEFORE UPDATE`、`BEFORE DELETE` 触发器拒绝修改或删除 Upload。
- `library` 不保存任务状态、任务错误或同步计数；这些数据只能通过 `sync_record` 查询。
- `auto_sync_enabled` 不设 SQL 列默认值：Upload 必须为 `NULL`，Git Library 的创建事务必须显式写入 `0` 或 `1`。具体初始值策略见 P0-06。

#### 已冻结的分支约束 DDL 片段

以下片段只定义 `library` 的 ID、Upload/Git 分支与来源目录唯一性；字段声明、外键、索引和 Upload 保护触发器仍在 P0-05 的后续审阅中分别确定。

```sql
CONSTRAINT library_id_format CHECK (
  library_id = 'upload'
  OR (
    length(library_id) = 10
    AND library_id GLOB 'L_[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]'
  )
),

CONSTRAINT library_names_nonempty CHECK (
  length(original_name) > 0
  AND length(display_name) > 0
),

CONSTRAINT library_source_type_enum CHECK (
  source_type IN ('upload', 'git')
),

CONSTRAINT library_source_branch CHECK (
  CASE
    WHEN library_id = 'upload' THEN
      source_type = 'upload'
      AND original_name = 'upload'
      AND display_name = 'Upload'
      AND source_url IS NULL
      AND directory_name IS NULL
      AND tracked_branch IS NULL
      AND last_remote_revision IS NULL
      AND last_sync_attempt_at IS NULL
      AND last_successful_sync_at IS NULL
      AND auto_sync_enabled IS NULL

    WHEN library_id <> 'upload' AND source_type = 'git' THEN
      source_url IS NOT NULL
      AND length(source_url) > 0
      AND directory_name IS NOT NULL
      AND length(directory_name) > 0
      AND tracked_branch IS NOT NULL
      AND length(tracked_branch) > 0
      AND last_remote_revision IS NOT NULL
      AND length(last_remote_revision) > 0
      AND last_sync_attempt_at IS NOT NULL
      AND last_successful_sync_at IS NOT NULL
      AND auto_sync_enabled IS NOT NULL
      AND auto_sync_enabled IN (0, 1)

    ELSE 0
  END
),

CONSTRAINT library_source_url_unique UNIQUE (source_url),
CONSTRAINT library_directory_name_unique UNIQUE (directory_name)
```

`CASE ... ELSE 0` 用于避免 SQLite 的 `CHECK` 在表达式结果为 `NULL` 时放行未知分支；`UNIQUE(directory_name)` 表示物理目录占用唯一，不改变 `library_id` 才是永久业务身份的既定规则。

#### Upload 特殊行保护触发器

Upload 是固定来源行，不进入普通 Library 的编辑、删除或同步入口。DDL 使用以下触发器拒绝任何直接针对该行的更新或删除：

```sql
CREATE TRIGGER library_prevent_upload_delete
BEFORE DELETE ON library
FOR EACH ROW
WHEN OLD.library_id = 'upload'
BEGIN
  SELECT RAISE(ABORT, 'upload library is protected');
END;

CREATE TRIGGER library_prevent_upload_update
BEFORE UPDATE ON library
FOR EACH ROW
WHEN OLD.library_id = 'upload'
BEGIN
  SELECT RAISE(ABORT, 'upload library is protected');
END;
```

- `RAISE(ABORT, ...)` 回滚当前 SQL 语句，避免批量删除或更新留下部分成功的结果，但不主动回滚外层事务。
- 触发器只作用于 `library` 表。删除 `icon` 表中 `library_id=upload` 的单个 Upload Icon 不会触发它，也不会删除 Upload Library 行。
- 外键级联方向为删除 Library 时删除其 Icon 等从属记录；删除单个 Icon 只清理其自身的 Location、缩略图和关联记录，保留固定 Upload Library 行。文件与数据库的精确发布和删除顺序属于 P0-07。

### icon

`icon` 表保存统一 Icon Object 的身份、当前内容与双状态；不保存由文件名、Location 或缩略图规则可推导的信息。

| 字段 | 约束与含义 |
|---|---|
| `icon_id` | 主键，格式为 `I_<8位小写十六进制>`。 |
| `library_id` | 非空，外键关联 `library`。 |
| `original_name` | 非空，来源文件原始名称。 |
| `display_name` | 非空，用户展示名称。 |
| `content_hash` | 非空，当前对象内容的 SHA-256。 |
| `source_status` | 非空，仅为 `alive` 或 `deleted`。 |
| `user_status` | 非空，仅为 `alive` 或 `deleted`。 |

约束：

- `icon` 不保存 `format`、`thumbnail_path`、本地路径、来源路径或 Git Blob ID；这些信息分别由文件名、缩略图规则及 `icon_location` 派生或保存。
- 不对 `(library_id, original_name, content_hash)` 设置唯一约束。内容相同或名称相同均不能触发自动归并；只有既定的用户确认流程才能合并 Location。
- 正常同步更新同一对象时保留 `icon_id`，并更新其 `content_hash`；保留旧版本的路径复用分叉不更新旧对象的 `content_hash`。
- Upload Icon 的 `source_status`、`user_status` 恒为 `alive`；Git Icon 才适用两种删除状态与 P0-08 的 Ignore 规则。
- 增设 `UNIQUE(icon_id, library_id)`，供 `icon_location`、`icon_ignore` 和 `icon_sync_conflict` 的复合外键约束同库归属。
- 删除 Git Library 级联删除其 Icon；用户删除单个 Git Icon 仅更新 `user_status`，具体资源与 Ignore 处理遵循既定生命周期规则。

#### 已冻结的 Icon DDL 片段

```sql
CREATE TABLE icon (
  icon_id TEXT PRIMARY KEY,
  library_id TEXT NOT NULL,
  original_name TEXT NOT NULL,
  display_name TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  source_status TEXT NOT NULL,
  user_status TEXT NOT NULL,

  CONSTRAINT icon_id_format CHECK (
    length(icon_id) = 10
    AND icon_id GLOB 'I_[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]'
  ),
  CONSTRAINT icon_names_nonempty CHECK (
    length(original_name) > 0
    AND length(display_name) > 0
  ),
  CONSTRAINT icon_content_hash_format CHECK (
    length(content_hash) = 64
    AND content_hash NOT GLOB '*[^0-9a-f]*'
  ),
  CONSTRAINT icon_status_enum CHECK (
    source_status IN ('alive', 'deleted')
    AND user_status IN ('alive', 'deleted')
  ),
  CONSTRAINT icon_upload_branch CHECK (
    CASE
      WHEN library_id = 'upload' THEN
        original_name = display_name
        AND source_status = 'alive'
        AND user_status = 'alive'
      ELSE 1
    END
  ),
  CONSTRAINT icon_library_pair UNIQUE (icon_id, library_id),
  CONSTRAINT icon_library_fk
    FOREIGN KEY (library_id)
    REFERENCES library (library_id)
    ON DELETE CASCADE
);
```

`UNIQUE(icon_id, library_id)` 虽然由全局唯一 `icon_id` 逻辑上蕴含，仍须显式存在，以作为 `icon_location`、`icon_ignore` 和 `icon_sync_conflict` 同库复合外键的父键。

### icon_location

`icon_location` 保存 Icon Object 在所属 Library 内的实际位置与 Git 来源版本。每个 Icon 至少需要一条 Location；该下限不设数据库强制，由统一的 Icon 事务入口保证，具体事务顺序见“Location 完整性与事务边界”。绕过统一入口直接写入造成的数据不一致，系统不检测、不修复、不兜底，由操作者自行负责。

| 字段 | 约束与含义 |
|---|---|
| `library_id` | 非空；与 `local_path` 共同构成主键。 |
| `local_path` | 非空；Icon 实际资源相对所属资源根的路径。 |
| `icon_id` | 非空；与 `library_id` 通过复合外键关联同一 Library 的 Icon。 |
| `source_path` | Git 为非空的标准化远端相对路径；Upload 为 `NULL`。 |
| `source_blob_id` | Git 为非空的 Git Blob ID；Upload 为 `NULL`。 |

约束：

- 主键为 `(library_id, local_path)`；同一位置只能归属一个 Icon。
- Git Location 对 `(library_id, source_path)` 施加唯一约束；Upload 的 `source_path=NULL` 不参与该唯一性冲突。
- 为 P0-08 的复合外键另设 `UNIQUE(icon_id, library_id, source_path)` 与 `UNIQUE(icon_id, library_id, source_path, source_blob_id)`；Upload 的 `source_path`、`source_blob_id` 均为 `NULL`，不构成可被这两组非空引用字段匹配的父记录。
- Git 的 `local_path`、`source_path` 均为标准化相对路径；Upload 的 `local_path` 只能是扁平文件名。
- `icon_location` 以 `(icon_id, library_id)` 复合外键关联 `icon`，保证 Location 不能跨 Library 归属。
- 正常 Git 同步更新同一路径的当前对象时，更新该 Location 的 `source_blob_id`；用户保留旧版本而忽略新 Blob 时，不得覆盖旧 Location 的 Blob，Ignore 另记录当前拒绝导入的远端 Blob。

#### 已冻结的 Icon Location DDL 片段

```sql
CREATE TABLE icon_location (
  library_id TEXT NOT NULL,
  local_path TEXT NOT NULL,
  icon_id TEXT NOT NULL,
  source_path TEXT,
  source_blob_id TEXT,

  CONSTRAINT icon_location_pk PRIMARY KEY (library_id, local_path),
  CONSTRAINT icon_location_paths_nonempty CHECK (
    length(local_path) > 0
    AND (source_path IS NULL OR length(source_path) > 0)
    AND (source_blob_id IS NULL OR length(source_blob_id) > 0)
  ),
  CONSTRAINT icon_location_source_branch CHECK (
    CASE
      WHEN library_id = 'upload' THEN
        source_path IS NULL
        AND source_blob_id IS NULL
        AND instr(local_path, '/') = 0
        AND local_path NOT IN ('.', '..')
      ELSE
        source_path IS NOT NULL
        AND source_blob_id IS NOT NULL
    END
  ),
  CONSTRAINT icon_location_source_path_unique
    UNIQUE (library_id, source_path),
  CONSTRAINT icon_location_ignore_parent
    UNIQUE (icon_id, library_id, source_path),
  CONSTRAINT icon_location_conflict_parent
    UNIQUE (icon_id, library_id, source_path, source_blob_id),
  CONSTRAINT icon_location_icon_fk
    FOREIGN KEY (icon_id, library_id)
    REFERENCES icon (icon_id, library_id)
    ON DELETE CASCADE
);

CREATE UNIQUE INDEX icon_location_upload_one_per_icon
ON icon_location (icon_id)
WHERE library_id = 'upload';
```

`icon_location` 不额外直接外键关联 `library`：其 `(icon_id, library_id)` 复合外键已保证同库归属，`icon` 再关联 `library`。部分唯一索引只限制 Upload，使一个 Upload Icon 当前只有一个 Location，不影响 Git Icon 的多 Location 候选。

#### 路径迁移与多 Location

路径迁移不等于建立第二条 Location。同步以最新远端目录树中既有 `source_path` 是否仍存在来区分两者；只有当前远端同时保留多个路径时，才可能形成多 Location。

- 既有路径仍存在时，保持同一条 Location；同路径新 Blob 仍是当前对象的常规内容更新。
- 既有路径消失，且恰有一个新路径位于同一 Library、完整文件名和格式相同、`source_blob_id` 完全相同，则判定为一对一的路径迁移。原地更新该 Location 的 `source_path` 与 `local_path`，保留 `icon_id`，不新建 Location、不合并对象，也不将旧对象标为来源删除。
- 既有路径与符合条件的新路径在当前远端同时存在时，新路径是多 Location 候选而非路径迁移。新路径先保持为独立 Icon Object；只有用户确认后，才将其 Location 归入既有 Icon Object。
- 既有路径消失但新路径的 Blob、完整文件名或格式不满足上述条件时，旧路径按来源删除处理，新路径作为新 Icon Object 处理，不自动关联。
- 存在多个旧路径与多个候选新路径，无法建立唯一一对一对应时，不猜测迁移关系，交由用户决定。

由此，Location 数量的维护具有明确顺序：

- 路径迁移使用同一条 Location 的 `UPDATE`，数量不变；
- 用户确认合并多路径时，将第二个对象的 Location 归入既有对象，再删除空的临时对象；
- 用户解除多路径归属时，先创建新的 Icon Object，再转移指定 Location。

#### Location 完整性与事务边界

不增加 `anchor_local_path`、主 Location 或其他等价字段。Location 是为 Icon 服务的从属集合，多个 Location 之间不存在一对一绑定或主从业务语义。

- SQLite 负责以复合外键保证 Location 只归属同一 Library 的既有 Icon，并以唯一约束、`CHECK` 与级联删除保证单条关系的正确性。
- “现存 Icon 至少有一条 Location”是聚合对象在事务提交后的完整性条件，由统一的 Icon 事务保证，不为此引入反向锚点字段或删除触发器。
- 业务代码不得直接执行会使现存 Icon 成为空对象的 Location 删除；所有 Icon 与 Location 的写入均经过统一事务入口。

每次事务按以下顺序维护该条件：

- 新建 Icon：同一事务内创建 Icon 与首条 Location；
- 路径迁移：原地更新同一条 Location；
- 合并多路径：先转移 Location，再删除空的临时 Icon；
- 解除多路径归属：先创建新的 Icon，再转移指定 Location；
- 彻底删除：删除 Icon，由外键级联删除其全部 Location；逻辑删除只变更状态并保留 Location。

### P0-05 索引

P0 只建立已决定访问路径需要的索引。主键与唯一约束自身已创建索引时，不再为相同前缀重复建立普通索引。

| 表 | 非唯一索引 | 用途 |
|---|---|---|
| `icon` | `(library_id, content_hash)` | 单个 Library 的 Hash 重复检查；同时覆盖按 Library 读取。 |
| `sync_record` | `(library_id, started_at DESC)` | Library 详情页按时间倒序读取同步历史。 |
| `library` | `(last_sync_attempt_at) WHERE source_type='git' AND auto_sync_enabled=1` | 自动同步到期扫描，仅索引已启用自动同步的 Git Library。 |

除上述三条索引外，P0-05 表的现有主键与唯一约束已覆盖 Icon ID 链接、Upload 与 Library 路径链接、同步按 `(library_id, source_path)` 查找 Location、Git URL 同源检查及复合外键查找。`icon_ignore` 与 `icon_sync_conflict` 的路径查找各自由 P0-08 中定义的唯一键覆盖，不在本节重复定义。

#### 已冻结的索引 DDL 片段

```sql
CREATE INDEX icon_library_content_hash_idx
ON icon (library_id, content_hash);

CREATE INDEX sync_record_library_started_at_idx
ON sync_record (library_id, started_at DESC);

CREATE INDEX library_auto_sync_due_idx
ON library (last_sync_attempt_at)
WHERE source_type = 'git'
  AND auto_sync_enabled = 1;

CREATE UNIQUE INDEX icon_location_upload_one_per_icon
ON icon_location (icon_id)
WHERE library_id = 'upload';
```

前三条是非唯一访问索引；最后一条是 Upload 单 Location 的完整性唯一索引，不计入访问索引数量。

- 不为 `display_name`、`original_name` 建立索引；名称搜索、分页和大规模加载属于 P1。
- 不建立单独的 `content_hash` 索引；重复检查严格以同一 Library 为边界。
- 不建立单独的 `source_blob_id` 或状态索引；P0 同步先按路径读取，再比较 Blob 与状态。

### P0-05 字段类型与通用约束

SQLite 中，对外 ID、名称、路径、URL、分支名、Git Blob、Commit SHA、内容 Hash、状态与类型枚举、错误摘要一律使用 `TEXT`；内部 `sync_record.id`、UTC Unix 秒时间、计数与布尔值一律使用 `INTEGER`。

- `sync_record.id` 使用 `INTEGER PRIMARY KEY`，不使用 `AUTOINCREMENT`；它只供内部管理，不是永久对外身份。
- 全部时间字段使用 `INTEGER` 保存 UTC Unix 秒。
- 全部计数使用 `INTEGER NOT NULL DEFAULT 0 CHECK (value >= 0)`；具体 DDL 以各字段名替换 `value`。
- Git Library 的 `auto_sync_enabled` 使用 `INTEGER NOT NULL CHECK (auto_sync_enabled IN (0, 1))`；Upload 的该字段仍为 `NULL`，由 `library` 的 Upload/Git 分支 `CHECK` 统一约束。
- `source_status`、`user_status` 使用 `TEXT NOT NULL`，枚举严格限于 `alive`、`deleted`；`sync_record.trigger`、`sync_record.status`、Ignore 的 `reason` 与冲突的 `kind` 同样使用 `TEXT NOT NULL CHECK (...)`，仅接受各自已经决定的枚举集合。
- `content_hash` 使用 `TEXT NOT NULL`，DDL 校验为 64 位小写十六进制 SHA-256；内容计算仍由应用层完成。
- Git Blob ID 与 Commit SHA 使用 `TEXT NOT NULL`，不在 DDL 限制长度或哈希算法，以兼容 SHA-1 与 SHA-256 Git 仓库。
- `library_id`、`icon_id` 使用 `TEXT`，并以既定格式 `CHECK` 限制；`upload` 只允许作为 `library` 表的固定特殊 ID。
- 路径、名称、URL 与错误摘要不设任意长度上限；但已规定为非空的文本字段须以 `CHECK(length(field) > 0)` 拒绝空字符串。路径规范化、URL 校验、文件格式与内容读取仍由统一业务入口负责，不以 SQLite 字符串规则替代。

### P0-05 Schema 版本与迁移规则

- `PRAGMA user_version` 是唯一的 Schema 版本状态；P0 不增加迁移历史表或迁移文件校验表。
- 首个完整 Schema 为版本 `1`。它一次性包含已冻结的全部 P0 表、外键、唯一约束、索引和 Upload 保护触发器，不将同一业务模型拆分为多个初始版本。
- 空数据库初始化为 `0 -> 1`：在单一 SQLite 事务内创建完整 Schema、创建唯一的 Upload 特殊行，最后将 `user_version` 设为 `1`。任一步失败均回滚，数据库仍视为未初始化。
- 每个 SQLite 连接创建后必须立即执行 `PRAGMA foreign_keys = ON`，并确认读取结果为 `1`；无法启用外键约束时，停止管理功能，不得继续初始化、迁移或写入。
- 版本 `1` 的初始化顺序固定为：连接完成外键启用与确认后，执行 `BEGIN IMMEDIATE`，在该事务内读取 `PRAGMA user_version`；版本为 `0` 时依次创建 `library`、`settings`（并插入唯一 `id=1` 行）、`icon`、`icon_location`、`icon_ignore`、`icon_sync_conflict`、`sync_record`、`sync_publish_journal`，再创建全部触发器和非约束索引，最后写入 `PRAGMA user_version = 1` 并提交。
- 后续升级采用连续整数版本。应用只能执行当前版本的下一迁移；缺少中间版本、试图跳版本，或数据库版本高于应用支持版本时，明确失败并停止管理功能。
- 每个迁移在独立、单一的数据库事务中执行；其 DDL、数据变换和 `user_version` 更新必须原子提交。失败后版本号和数据库内容均保持迁移前状态。
- 迁移在应用开放任何管理或写入入口前执行，并使用 `BEGIN IMMEDIATE` 获取写锁，避免两个进程同时升级。
- P0 不支持自动降级、自动备份、自动修复或跳过失败迁移。数据库版本不兼容时，应用报告错误并等待明确处理。
- 新架构以空数据库首次启动为前提；本项迁移只指新架构自身的 SQLite Schema 版本升级，不读取、导入或兼容旧 JSON、旧目录、旧数据库或旧同步状态。
- Schema 迁移只处理 SQLite 内的模式和行数据。图标文件、缩略图、临时文件与数据库的协同发布、取消和恢复完全属于 P0-07，不由迁移机制处理。

## P0-06 settings 存储模型

**状态：已决定**

`sync_record_retention_limit` 是全局 SQLite 设置，作用于全部 Git Library，不提供按 Library 覆盖。默认值为 `100`，持久化值必须是 `INTEGER NOT NULL DEFAULT 100 CHECK (sync_record_retention_limit BETWEEN 10 AND 1000)`；不允许 `0`、`NULL`、负数或无限保留。该值属于 `settings` 固定字段表，settings 的六列定义见下文。

用户可修改该设置。上调不恢复已经裁剪的记录；下调是不可逆删除，设置界面必须二次确认。保存下调值与对所有 Git Library 裁剪超额 `sync_record` 必须在同一 SQLite 事务中完成，任一步失败均回滚。裁剪的精确 SQL 见 P0-05 `sync_record` 数量上限。

`auto_sync_interval_hours` 是全局自动同步间隔，作用于全部 Git Library，不提供按 Library 覆盖。它使用整小时，默认 `24`，允许范围为 `1` 至 `168`，持久化值必须是 `INTEGER NOT NULL DEFAULT 24 CHECK (auto_sync_interval_hours BETWEEN 1 AND 168)`。

自动同步仅在 `当前时间 - library.last_sync_attempt_at >= auto_sync_interval_hours × 3600` 时允许启动；手动同步不受该间隔限制。调度检查频率不是用户设置，可以在后续实现中缩短，但不得长于一小时；它只决定到期任务最晚何时被发现，不得令任何 Library 在间隔届满前启动自动同步。

用户可直接修改该值；新值只影响后续自动同步资格，不改变已有 `last_sync_attempt_at`。此项不是同步历史保留数量，下调时不触发历史裁剪或二次确认。

`max_concurrent_syncs` 是全部 Git Library 共享的自动同步并发上限，默认 `2`。它必须是大于或等于 `1` 的整数；`1` 表示同一时刻只允许一个自动同步任务运行，其他自动任务进入等待队列。P0 不设置产品层的硬上限，用户可按容器资源调高；`0` 非法，不复用为暂停或关闭自动同步的语义。

该上限只计算实际运行中的自动 Git 同步任务，Upload 不计入；自动任务从实际启动到到达终态、完成发布清理为止占用一个名额。手动“立即同步”不等待且不占用此自动同步名额，即使因此超过该上限；同一 Library 的任务锁仍独立生效，始终禁止同一 Library 同时运行两个同步任务。

用户上调上限后，等待的自动任务可立即按既有优先级启动。用户下调上限时，已运行的自动任务继续执行，不取消或暂停；仅当运行中的自动任务数小于新上限时，才允许从自动等待队列启动新任务。

settings UI 必须在该字段旁显示非阻断提示，说明过高并发会增加容器的网络、CPU、内存和磁盘压力；提示不限制用户保存合法值，也不产生额外的数值阈值。

`theme_mode` 是全局主题偏好，持久化值仅为 `system`、`dark` 或 `light`，默认 `system`。settings 页面提供完整三态选择；保存后立即全局生效且不需要二次确认。`system` 在不存在临时覆盖时持续跟随系统颜色偏好变化。

管理页面右上角提供只在 `dark` 与 `light` 间切换的快捷入口。该入口只改变当前管理页面的临时显示状态，不修改或保存 `theme_mode`；页面刷新、重新打开后临时状态丢弃，重新按持久化主题偏好显示。设置页保存新的 `theme_mode` 时，必须立即清除管理页的临时覆盖并按新偏好显示。

```sql
CREATE TABLE settings (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  sync_record_retention_limit INTEGER NOT NULL DEFAULT 100
    CHECK (sync_record_retention_limit BETWEEN 10 AND 1000),
  auto_sync_interval_hours INTEGER NOT NULL DEFAULT 24
    CHECK (auto_sync_interval_hours BETWEEN 1 AND 168),
  max_concurrent_syncs INTEGER NOT NULL DEFAULT 2
    CHECK (max_concurrent_syncs >= 1),
  default_copy_link_mode TEXT NOT NULL DEFAULT 'id'
    CHECK (default_copy_link_mode IN ('id', 'path')),
  default_id_link_include_extension INTEGER NOT NULL DEFAULT 0
    CHECK (default_id_link_include_extension IN (0, 1)),
  theme_mode TEXT NOT NULL DEFAULT 'system'
    CHECK (theme_mode IN ('system', 'dark', 'light'))
);

CREATE TRIGGER settings_prevent_delete
BEFORE DELETE ON settings
FOR EACH ROW
WHEN OLD.id = 1
BEGIN
  SELECT RAISE(ABORT, 'settings row is protected');
END;

CREATE TRIGGER settings_prevent_id_update
BEFORE UPDATE OF id ON settings
FOR EACH ROW
WHEN OLD.id = 1
BEGIN
  SELECT RAISE(ABORT, 'settings row is protected');
END;
```

数据库初始化创建唯一 `id=1` 行。P0-06 当前定义以上六列；后续已确认的管理页设置通过版本迁移追加具名列，不引入键值表。

### Git Library 自动同步初始值

`auto_sync_enabled` 是单个 Git Library 的持久化开关，不是 `settings` 中的全局覆盖项。该列不设置 SQL `DEFAULT`，因为 Upload 行必须为 `NULL`；所有 Git Library 创建事务必须显式写入初始值。

- 用户手动添加、且首次同步成功后创建的普通 Git Library，初始值固定为 `1`，即默认加入自动同步调度。
- 随应用预配置的 HD-Icons Library，初始值固定为 `0`，即默认不自动同步；用户可在该 Library 的管理入口显式开启。
- 这只是预配置记录与用户主动创建记录的初始值差异，不改变 `library` 领域模型、自动调度、同步流程或索引。HD-Icons 不获得任何特殊的表结构、状态或调度分支。
- Upload 不适用自动同步，`auto_sync_enabled` 恒为 `NULL`。手动同步仍可绕过 Git Library 的自动等待间隔，但 Upload 不进入该机制。


## P0-07 增量同步的最终提交顺序

**状态：已决定**

容器内部临时目录只能用于下载、Git 目录树读取、文件校验、内容 Hash 计算、缩略图生成和 Sync Plan 预处理；其中的任何文件都不得成为发布后资源或恢复所需备份的唯一副本。容器被强制关闭、替换或其临时文件系统丢失后，P0 仍必须能够依据持久化卷完成本系统自身未完成发布的确定性恢复。

所有即将发布的图标文件、缩略图、被替换或删除的旧资源及其恢复清单，必须位于已映射的 `/app/icons/` 卷内。为此保留系统私有目录：

```text
/app/icons/
  .sync-publish/
    <job_id>/
      staged/       # 已校验、待发布的新图标和缩略图
      backup/       # 被替换或删除的旧图标和缩略图
      manifest.json # 本次发布的精确文件操作清单
  upload/
  libraries/
  thumbnails/
```

- `.sync-publish/` 不属于 Upload、Library 或缩略图资源根；扫描、Library 身份发现、管理列表、路径链接和外链请求必须明确排除它。
- 增量同步发布前，已在内部临时目录完成验证的新文件必须复制到对应 `staged/` 并完成持久化落盘；旧文件不能在未先移入同一 `<job_id>/backup/` 的情况下替换或删除。
- 增量同步的每个文件替换按“正式旧文件移入 `backup/`，再将 `staged/` 中的新文件移入正式路径”的顺序执行；删除按“正式文件移入 `backup/`”执行，不直接删除。增量发布阶段的图标、缩略图、暂存与备份均在同一 `/app/icons/` 持久化卷内，保证可用同一文件系统内的原子移动完成切换。
- SQLite 中必须持久化与 `<job_id>` 一一对应的发布日志，完整字段、生命周期和恢复清单契约见本节后文。该日志是短期恢复状态，不是 `sync_record`，不得作为用户可见同步历史。
- 正式文件切换完成后，使用单一 SQLite 事务提交 `icon`、`icon_location`、`icon_ignore`、`icon_sync_conflict`、`library` 同步基线及终态 `sync_record` 的本次变化；数据库提交成功后才清理 `<job_id>` 下的 `staged/`、`backup/`、`manifest.json` 与发布日志。
- 进程内文件替换失败或数据库提交失败时，依据 `manifest.json` 删除已放入正式路径的新文件，并从 `backup/` 原位恢复旧文件；恢复成功后清理该 Job。恢复失败则停止该 Library 的管理与外链读取并报告核心异常。
- 容器启动时，必须先检查未清理的发布日志及其对应 `<job_id>` 目录，再开放受影响 Library 的管理或外链读取：数据库仍为旧 Revision 时恢复旧资源；已是新 Revision 时保留新资源并只清理残留；两者均不匹配时停止该 Library 并报告核心异常，不猜测修复。
- 发布期间，受影响 Library 的读取入口必须受与发布共用的读写锁保护：外链和管理读取持共享锁，发布持独占锁。进程重启后先完成上述恢复再开放读取，避免外部请求观察到旧文件已移走而新文件尚未就位的中间状态。
- 首次同步没有已发布的旧资源，不使用 `backup/` 或持久化 `staged/`。在容器内部临时目录完成全部下载、校验、Hash、缩略图和同步计划后，先持久化该 Job 的发布日志及全部目标相对路径，再将新 Library 的图标资源直接写入预定正式目录、将新缩略图直接写入正式缩略图目录；不需要二次暂存或备份。新 Library 的 identity file 在其余资源写入完成后写入；SQLite 事务随后创建 `library`、`icon`、`icon_location` 与首次 `success` `sync_record`。在数据库提交前，该目录没有 Library 数据库记录，不能作为可用 Library 对外提供服务。
- 首次同步写入中断或数据库提交失败时，依据发布日志删除该 Job 已新建的正式目录、缩略图与 identity file；数据库提交成功后才清理发布日志。启动恢复必须先处理这类日志，再执行 `libraries/` 直接子目录的 identity file 发现，确保半成品目录不会被识别为 Library。
- 该机制只恢复本系统有精确发布日志和备份的未完成操作，不扫描或推测用户手工移动、修改或删除的普通资源；后者仍按既定异常规则报告，不自动修复。

### 同步任务状态、手动启动与取消

同步队列、运行状态、任务锁和取消请求均仅存在于进程内，不建立持久化运行态。管理页按该进程内状态展示并限制操作：

- 同一 Library 正在同步时，显示“正在同步”。“立即同步”操作必须阻断并提示该 Library 正在同步，不创建第二个任务；取消操作可用。
- 同一 Library 在自动同步队列中时，显示“正在队列中等待同步”。用户点击“立即同步”时，不创建第二个任务，而是将既有任务提升为手动任务并立即启动；它不等待 `max_concurrent_syncs` 的自动同步上限，终态 `sync_record.trigger` 记为 `manual`。
- 同一 Library 没有排队或运行任务时，用户点击“立即同步”创建手动任务并立即启动；它不等待 `max_concurrent_syncs` 的自动同步上限。手动启动不取消、暂停或抢占其他已运行任务。
- 同一 Library 没有排队或运行任务时，不显示或禁用取消操作。

队列中的任务尚未实际启动。用户取消该任务时立即移出队列，无需二次确认、不写入 `sync_record`，也不修改 `library.last_sync_attempt_at`。

用户取消正在运行的任务时，管理页必须先二次确认；确认后状态变为“正在取消”，不再接受重复取消或“立即同步”操作。取消必须在发布安全边界完成，不能在文件切换或 SQLite 提交的中间直接强杀：下载、扫描、Hash 和缩略图阶段可停止对应工作进程并清理临时资源；已经进入发布流程时，必须先依据发布日志完成旧资源回滚和清理，再结束任务。

已实际启动后被取消的既有 Git Library 任务，保留启动时已写入的 `last_sync_attempt_at`，并在安全清理完成后写入一条 `status='cancelled'`、三个变更计数均为 `0` 的终态 `sync_record`。首次添加 Git Library 时尚无 `library` 行；取消后仅清理本次临时资源和发布日志，不写同步历史。

### 缩略图失败与自动重建

缩略图是管理界面的可再生缓存，不是 Icon Object、原图文件、Location 或数据库主关系的存在前提。缩略图失败不得破坏或阻断图标管理界面与 SQLite 之间已经成功建立的对象关系；其结果仅是该 Icon 暂时使用占位图，并等待重建。

- 新增或内容变化的 Icon 在临时目录成功生成缩略图时，将缩略图作为发布清单的 `create` 或 `replace` 项，和主资源一并发布。
- 临时目录生成缩略图失败时，图标原文件与数据库主关系仍可正常发布。若该 Icon 原有缩略图且内容已经变化，发布清单必须加入该旧缩略图的 `remove` 项，在主发布中将其移入备份并于成功后清理，避免管理页显示与新内容不一致的旧缓存；新增 Icon 没有旧缓存时不新增缩略图文件操作。
- 缩略图的正式移除或替换本身失败时，主发布必须失败并依发布日志回滚。此时无法保证旧缓存不会被继续读取，不能把它当作可忽略的生成失败。
- 删除 Icon 时，关联缩略图清理仍属于主发布；清理失败不得留下孤儿缩略图，也不得提交数据库删除。
- 已发布缩略图之后缺失、损坏或无法读取时，管理页立即显示内建占位图，并将对应 `icon_id` 加入进程内去重、低优先级的重建队列；不得在 HTTP 请求中同步执行图片转换。
- 后台重建器按 `icon` 表分批检查派生的固定缩略图路径，不扫描 `/app/icons/` 全目录。重建前后持对应 Library 的共享读取锁；同步发布持独占锁。对象已删除、原图缺失或转换失败时放弃本次任务并记录容器日志，后续可再次尝试。
- P0 不增加缩略图状态列、失败历史表、持久化队列或自动重试设置，也不将缩略图警告写入 `sync_record.error_summary`。同步仍为成功终态；本次操作可返回警告，缺失的派生缓存路径是后续重建的唯一依据。

### Upload 目录人工对账

Upload 不参与 Git 同步、自动调度、文件系统监听或启动自动扫描。为支持用户直接通过文件管理器维护 `/app/icons/upload/`，管理页提供唯一的人工“检查 Upload 目录”入口；它是用户主动发起的目录对账，不写入 `sync_record`，也不使用 `last_sync_attempt_at`。

1. 操作先只读扫描扁平 Upload 目录，并与 Upload 的 `icon_location.local_path` 及 `icon` 记录比较，输出新增、同名内容变化、实际文件缺失、非法格式、子目录、无权限和读取失败等差异。
2. 用户确认后，才以当前目录状态为准应用可处理的数据库变更；原始 Upload 文件由用户直接维护，系统不尝试恢复、覆盖或回滚这些文件。
3. 新的有效文件经校验和 Hash 计算后创建新的 Upload Icon、Location 与可用缩略图；缩略图生成失败不阻断对象创建，遵循本节既定的缓存重建规则。
4. 同名文件内容变化时，保留既有 `icon_id`、`local_path`、`original_name` 与 `display_name`，更新 `content_hash` 并重建或失效缩略图，保证外链身份稳定。
5. 数据库有 Upload 记录而实际文件已不存在时，用户确认后删除对应 Icon、Location、缩略图和关联缓存。文件改名不猜测移动关系，按旧文件删除和新文件创建处理，因而产生新的 Icon ID。
6. 非法格式、子目录、无权限或读取失败的项不修改数据库，只作为本次检查结果与容器日志报告。对账期间的 SQLite 写入仍使用统一 Upload 事务入口；数据库写入失败时不反向修改用户已经直接放入、替换或删除的原始文件，用户修复后再次手动检查。

### 发布日志与恢复清单 DDL

`sync_publish_journal` 是一次未完成文件发布的唯一持久化协调记录。`id` 同时是 `<job_id>`；清单位置固定推导为：

```text
/app/icons/.sync-publish/<id>/manifest.json
```

因此表中不保存可由 `id` 推导的 manifest 路径，也不保存文件操作、暂存路径或备份路径等可由清单和固定目录规则推导的信息。

```sql
CREATE TABLE sync_publish_journal (
  id INTEGER PRIMARY KEY,
  phase TEXT NOT NULL DEFAULT 'preparing',
  operation_kind TEXT NOT NULL,
  target_library_id TEXT NOT NULL,
  old_remote_revision TEXT,
  new_remote_revision TEXT NOT NULL,
  manifest_sha256 TEXT,
  created_at INTEGER NOT NULL,

  CONSTRAINT sync_publish_journal_phase_enum CHECK (
    phase IN ('preparing', 'publishing')
  ),
  CONSTRAINT sync_publish_journal_kind_enum CHECK (
    operation_kind IN ('initial', 'incremental')
  ),
  CONSTRAINT sync_publish_journal_library_id_format CHECK (
    length(target_library_id) = 10
    AND target_library_id GLOB 'L_[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]'
  ),
  CONSTRAINT sync_publish_journal_revision_nonempty CHECK (
    length(new_remote_revision) > 0
    AND (old_remote_revision IS NULL OR length(old_remote_revision) > 0)
  ),
  CONSTRAINT sync_publish_journal_revision_branch CHECK (
    CASE
      WHEN operation_kind = 'initial' THEN old_remote_revision IS NULL
      WHEN operation_kind = 'incremental' THEN old_remote_revision IS NOT NULL
      ELSE 0
    END
  ),
  CONSTRAINT sync_publish_journal_manifest_phase CHECK (
    CASE
      WHEN phase = 'preparing' THEN manifest_sha256 IS NULL
      WHEN phase = 'publishing' THEN
        manifest_sha256 IS NOT NULL
        AND length(manifest_sha256) = 64
        AND manifest_sha256 NOT GLOB '*[^0-9a-f]*'
      ELSE 0
    END
  )
);

CREATE TRIGGER sync_publish_journal_allow_prepare_to_publish
BEFORE UPDATE ON sync_publish_journal
FOR EACH ROW
WHEN NOT (
  OLD.phase = 'preparing'
  AND NEW.phase = 'publishing'
  AND NEW.id IS OLD.id
  AND NEW.operation_kind IS OLD.operation_kind
  AND NEW.target_library_id IS OLD.target_library_id
  AND NEW.old_remote_revision IS OLD.old_remote_revision
  AND NEW.new_remote_revision IS OLD.new_remote_revision
  AND NEW.created_at IS OLD.created_at
)
BEGIN
  SELECT RAISE(ABORT, 'invalid publish journal transition');
END;

CREATE TRIGGER library_prevent_delete_with_publish_journal
BEFORE DELETE ON library
FOR EACH ROW
WHEN EXISTS (
  SELECT 1
  FROM sync_publish_journal
  WHERE target_library_id = OLD.library_id
)
BEGIN
  SELECT RAISE(ABORT, 'library has an unfinished publish job');
END;
```

- `target_library_id` 不设外键：首次同步创建日志时，其 `library` 行尚不存在；增量同步则由统一入口确认其已存在并取得该 Library 的发布锁。`upload` 不符合 ID 约束，不能成为发布日志目标。
- 创建 Job 时先插入 `phase='preparing'` 的日志行；此阶段严格禁止修改正式图标、缩略图、Library 目录或 identity file。随后在 `/app/icons/.sync-publish/<id>/` 原子写入并校验 `manifest.json`，计算其 SHA-256，再以唯一允许的 `UPDATE` 将日志切换为 `phase='publishing'`。只有该更新提交后才可修改正式资源。
- 触发器拒绝任何其他 `UPDATE`，因此 Job 的目标、版本与清单 Hash 一旦开始发布即不可篡改。完成清理或完成旧状态回滚后可 `DELETE` 日志；不以 `sync_record` 伪造、覆盖或替代这项恢复状态。
- 删除既有 Library 前，若存在对应发布日志，数据库触发器必须拒绝删除；业务入口必须先完成或恢复该 Job。首次同步尚无父行，因而不受该触发器影响。

`manifest.json` 的规范化结构如下；它只保存恢复不可推导的正式文件操作。`live` 均相对于 `/app/icons/`，不得为绝对路径，且任一路径段不得为 `.` 或 `..`。增量同步的暂存和备份位置由 `live` 固定推导为 `<job>/staged/<live>` 与 `<job>/backup/<live>`，不在清单中重复记录。

```json
{
  "version": 1,
  "created_directories": [
    "libraries/example"
  ],
  "entries": [
    {"op": "create", "live": "thumbnails/I_a13f9c42.webp"},
    {"op": "replace", "live": "libraries/example/icons/a.svg"},
    {"op": "remove", "live": "libraries/example/icons/old.svg"}
  ]
}
```

- `create` 用于首次同步或增量新增：回滚时仅删除清单指定的新建正式文件。
- `replace` 用于增量修改：先将旧正式文件移入派生的 `backup/`，再放入派生的 `staged/` 新文件；回滚时删除新文件并恢复旧文件。
- `remove` 用于增量删除：旧正式文件只移入派生的 `backup/`；回滚时恢复该文件。
- 同一 `live` 路径在一个清单中只能出现一次。首次同步只能使用 `create`；其 `created_directories` 逐级列出系统创建的目录。回滚只删除清单所列文件，并从最深层目录开始执行空目录删除；遇到未知文件或无法删除的目录即停止并报告核心异常，不递归删除用户文件。

恢复顺序固定如下：

1. `phase=preparing`：此阶段按约束尚未修改正式资源；删除该日志和 `.sync-publish/<id>/` 私有目录即可。
2. `phase=publishing` 且 `operation_kind=initial`：目标 `library` 行不存在时，校验 manifest SHA-256 后删除清单列出的新建资源并清理 Job；目标行存在且其 `last_remote_revision` 等于日志 `new_remote_revision` 时，数据库新状态已提交，保留正式资源并清理 Job；其他情况停止该 Library 并报告核心异常。
3. `phase=publishing` 且 `operation_kind=incremental`：`library.last_remote_revision` 仍等于日志 `old_remote_revision` 时，校验 manifest SHA-256 后依清单回滚正式资源；等于日志 `new_remote_revision` 时保留正式资源并清理 Job；其他情况停止该 Library 并报告核心异常。
4. 所有需要读取清单的恢复路径中，缺失、无法解析或 SHA-256 校验失败的 manifest 均为核心异常；不得猜测文件操作或递归清理普通资源。数据库已是新状态后的残留清理只触及 `.sync-publish/<id>/` 私有目录，即使清单已在该清理中消失也不回滚。

## P0-08 未解决冲突与 Ignore 持久化

**状态：已决定**

P0-08 区分两类持久化信息：`icon_ignore` 记录用户已经确认的稳定意图；`icon_sync_conflict` 记录尚未由用户选择的路径复用冲突。两表均只适用于 Git Library。Upload 不写入 Ignore 或同步冲突记录。

### Ignore 规则

`icon_ignore` 字段如下：

| 字段 | 约束与含义 |
|---|---|
| `library_id` | 非空，所属 Git Library。 |
| `source_path` | 非空，标准化远端相对路径。 |
| `source_blob_id` | 非空，用户当前选择忽略的远端文件的 Git Blob ID。 |
| `icon_id` | 非空，被删除或保留的既有 Icon Object。 |
| `reason` | 非空，仅为 `user_deleted` 或 `preserve_source_deleted`。 |
| `created_at` | 非空，UTC Unix 秒级时间。 |

每条 Ignore 的唯一键为 `(library_id, source_path)`。`source_blob_id` 是匹配条件而不是单独唯一键；一次只允许一条针对该远端路径的当前用户意图。DDL 以 `(icon_id, library_id, source_path)` 三字段外键指向 `icon_location` 的同名唯一键，并使用 `ON UPDATE CASCADE ON DELETE CASCADE`；这直接保证 Ignore 必须关联同一 Library、同一 Icon 与同一来源路径的既有 Git Location，不使用触发器，也不得任意关联到其他库、路径或 Icon。

`icon_location.source_blob_id` 记录当前 Icon Object 所属版本的来源 Blob。正常 `alive/alive` 同步更新不存在被保留的旧版本，Location 随当前对象更新为新 Blob。只有用户明确保留旧版本后，该旧对象的 Location Blob 才保持不变；`icon_ignore.source_blob_id` 则记录用户当前选择不导入的新远端 Blob，两者可以不同。DDL 不得要求两者相等，也不得为了写入 Ignore 修改被保留旧对象的 Location Blob。

#### 已冻结的 Icon Ignore DDL 片段

```sql
CREATE TABLE icon_ignore (
  library_id TEXT NOT NULL,
  source_path TEXT NOT NULL,
  source_blob_id TEXT NOT NULL,
  icon_id TEXT NOT NULL,
  reason TEXT NOT NULL,
  created_at INTEGER NOT NULL,

  CONSTRAINT icon_ignore_path_unique
    UNIQUE (library_id, source_path),
  CONSTRAINT icon_ignore_text_nonempty CHECK (
    length(source_path) > 0
    AND length(source_blob_id) > 0
  ),
  CONSTRAINT icon_ignore_reason_enum CHECK (
    reason IN ('user_deleted', 'preserve_source_deleted')
  ),
  CONSTRAINT icon_ignore_location_fk
    FOREIGN KEY (icon_id, library_id, source_path)
    REFERENCES icon_location (icon_id, library_id, source_path)
    ON UPDATE CASCADE
    ON DELETE CASCADE
);
```

该复合外键使 Upload 因 `source_path=NULL` 无法成为父记录，无需额外触发器。`source_blob_id` 故意不与 Location Blob 相等检查，以保留旧对象并忽略新 Blob。

同步只在以下三项全部相等时应用 Ignore：

```text
library_id
source_path
source_blob_id
```

不得只按文件名、路径、内容 Hash 或 Blob ID 单独匹配。远端同路径但 Blob ID 改变时，旧 Ignore 不能自动覆盖新文件。

用户先删除 Git Icon 时，系统将 `user_status` 置为 `deleted`，删除实际图标文件和缩略图，保留 `icon` 与所有 `icon_location`，并为每个 Location 写入 `reason=user_deleted` 的 Ignore。后续同步遇到相同三元组时跳过下载和恢复。

远端先删除而用户选择保留时，系统维持 `source_status=deleted`、`user_status=alive`，保留实际文件、缩略图、Icon 与 Location，并为每个 Location 写入 `reason=preserve_source_deleted` 的 Ignore。该记录表示用户确认本地版本可在远端缺失时继续存在，不能被后续同步自动清理。

当用户选择不保留时，删除实际文件、缩略图、Icon、Location、Ignore 与关联开放冲突。当双方均删除时，也可执行相同的彻底清理；此时旧用户意图不延续到未来重新出现的同名远端文件。Library 物理删除必须级联清理其全部 Ignore。

远端重新出现相同路径和相同 Blob 时：

- 对 `preserve_source_deleted`，恢复 `source_status=alive` 并删除该 Ignore；
- 对 `user_deleted`，继续跳过该文件，不自动恢复用户已删除的 Icon。

### 同步状态流

以下规则按同一 Library、同一标准化 `source_path` 比较远端目录树与既有 Location；Ignore 匹配仍要求 `library_id`、`source_path` 与 `source_blob_id` 三项完全相等。

1. 正常对象为 `source_status=alive`、`user_status=alive` 且没有 Ignore：远端同路径、同 Blob 时不下载；远端同路径、新 Blob 时是常规同步更新，下载、校验并更新当前对象，保留 Icon ID。

2. 正常对象的远端路径消失时，系统将 `source_status` 设为 `deleted` 并提供用户处理入口。此时尚未形成“保留旧版本”的稳定意图，不写入 `preserve_source_deleted` Ignore，也不得按该 Ignore 参与后续匹配。

3. 用户对远端删除选择保留时，写入 `preserve_source_deleted` Ignore 并保留旧文件、Icon 与 Location；选择不保留时，按既有清理规则删除对象及其关联记录。

4. 用户删除 Git Icon 时，写入 `user_deleted` Ignore，删除本地文件与缩略图，保留 Icon 与 Location。

5. 已存在 Ignore 的对象在远端以相同路径、相同 Blob 出现时：`preserve_source_deleted` 恢复 `source_status=alive` 并删除 Ignore；`user_deleted` 继续跳过，不自动恢复。

6. 已有 `user_deleted` 或 `preserve_source_deleted` Ignore 的对象在远端以相同路径、不同 Blob 出现时，写入路径复用冲突。系统不下载、不覆盖、不发布该 Revision 的其他变更，等待用户选择保留旧对象并忽略新版本，或接受新版本。

### 路径复用冲突

只有既有 Icon Object 已带有 `user_deleted` 或 `preserve_source_deleted` Ignore 时，远端以相同路径、不同 Blob ID 出现的版本才构成路径复用冲突。正常 `source_status=alive`、`user_status=alive` 对象的同路径新 Blob 属于常规同步更新，不写入冲突。发生冲突时，系统不得覆盖本地文件、更新被保留的旧 Icon Object、合并内容不同的对象，或插入第二条相同 `(library_id, local_path)` 的 Location；此情形必须写入 `icon_sync_conflict`。

`icon_sync_conflict` 字段如下：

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

每个开放冲突的唯一键为 `(library_id, source_path)`，且 `remote_blob_id` 必须不同于 `existing_source_blob_id`。DDL 以 `(existing_icon_id, library_id, source_path, existing_source_blob_id)` 四字段外键指向 `icon_location` 的同名唯一键，并使用 `ON UPDATE CASCADE ON DELETE CASCADE`；这保证既有 Icon、路径与旧 Blob 全部来自同一条既有 Location。`CHECK` 约束强制两个 Blob 不同。在冲突未解决前，既有 Icon Object 不可被绕过冲突直接删除。远端同一路径的 Blob 在未解决期间继续变化时，更新 `remote_blob_id`、`remote_revision` 与 `last_seen_at`，保留原 `detected_at`。

#### 已冻结的 Icon Sync Conflict DDL 片段

```sql
CREATE TABLE icon_sync_conflict (
  id INTEGER PRIMARY KEY,
  library_id TEXT NOT NULL,
  source_path TEXT NOT NULL,
  existing_icon_id TEXT NOT NULL,
  existing_source_blob_id TEXT NOT NULL,
  remote_blob_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  remote_revision TEXT NOT NULL,
  detected_at INTEGER NOT NULL,
  last_seen_at INTEGER NOT NULL,

  CONSTRAINT icon_sync_conflict_path_unique
    UNIQUE (library_id, source_path),
  CONSTRAINT icon_sync_conflict_text_nonempty CHECK (
    length(source_path) > 0
    AND length(existing_source_blob_id) > 0
    AND length(remote_blob_id) > 0
    AND length(remote_revision) > 0
  ),
  CONSTRAINT icon_sync_conflict_blob_diff CHECK (
    remote_blob_id <> existing_source_blob_id
  ),
  CONSTRAINT icon_sync_conflict_kind_enum CHECK (
    kind IN ('reused_after_user_deleted', 'reused_after_preserve')
  ),
  CONSTRAINT icon_sync_conflict_location_fk
    FOREIGN KEY (existing_icon_id, library_id, source_path, existing_source_blob_id)
    REFERENCES icon_location (icon_id, library_id, source_path, source_blob_id)
    ON UPDATE CASCADE
    ON DELETE CASCADE
);
```

该复合外键保证冲突绑定同库、同路径、同既有 Icon 与同旧 Blob 的现存 Location；Upload 无法满足该非空来源父键。

#### 开放冲突下的删除边界

`icon_sync_conflict` 对 Location 保持 `ON UPDATE CASCADE ON DELETE CASCADE`，使删除整个 Library 时能级联清理全部 Icon、Location、Ignore、冲突与同步记录。不得使用 `BEFORE DELETE ON icon` 触发器阻止冲突对象删除，因为该触发器也会阻断 Library 的外键级联。

单个 Icon 的业务删除必须经过统一事务入口；若存在以该 Icon 为 `existing_icon_id` 的开放冲突，入口必须拒绝删除并要求用户先处理冲突。数据库的级联职责只保证引用完整性，删除权限与冲突流程由业务事务入口保证。

接受远端版本不是覆盖旧 Icon：必须删除旧 Icon、Location、Ignore 与冲突，释放路径后将远端文件作为新的 Icon Object 下载、校验、生成缩略图并分配新的 Icon ID。

发现开放冲突时，本次同步在下载 Blob 和发布任何资源前停止：写入或更新冲突记录与同步摘要，更新 `last_sync_attempt_at`，但不更新 `last_remote_revision`、`last_successful_sync_at`，也不发布该 Revision 的其他文件、缩略图或数据库变更。这样保持一轮发布的图标文件、缩略图和数据库原子一致。下一次手动或到期自动同步重新读取远端目录树，重新计算冲突；不会自动覆盖、不会忽略冲突，也不会永久阻塞用户的处理入口。

开放冲突只提供两类用户决定：

- 继续保留既有对象并忽略当前远端版本：将对应路径的 Ignore 更新为当前 `remote_blob_id`，删除冲突记录，后续同步跳过该远端文件；该 Blob 记录被忽略的新远端版本，可以不同于被保留旧对象 Location 的 Blob，且不得修改该旧 Location；
- 接受当前远端文件：删除既有 Icon、Location、Ignore 和冲突记录，释放路径后将远端文件作为新的 Icon Object 下载、校验、生成缩略图并分配新的 Icon ID。

不同内容 Hash 的远端文件不得复用既有 Icon ID。远端文件在后续同步中消失时，删除对应开放冲突；保留对象是否继续存在仍由其 `source_status`、`user_status` 与 Ignore 规则决定。

## P0-09 同步时间字段与调度基线

**状态：已决定**

Git Library 不使用单一的 `last_sync_time`。以下三个字段职责分离：

```text
last_remote_revision      最近一次成功发布内容对应的远端 Commit SHA，用于差异比较。
last_sync_attempt_at      最近一次实际启动同步任务的时间，用于自动同步调度。
last_successful_sync_at   最近一次成功完成同步的时间，用于管理页与运行情况展示。
```

- 自动同步按 `当前时间 - last_sync_attempt_at >= 配置间隔` 判断是否到期；默认间隔为 24 小时。同步任务一旦实际启动，无论成功、远端无变化、失败或取消，都更新 `last_sync_attempt_at`，避免失败后被每小时扫描反复触发。
- 远端无变化但 `ls-remote` 查询成功，属于成功同步；有变化时，只有图标原文件与数据库主关系成功发布后，才更新 `last_successful_sync_at` 与 `last_remote_revision`。已成功生成的缩略图随同发布；缩略图生成失败不回滚该成功同步。
- 手动同步可以绕过自动同步等待，但同一 Library 仍必须由任务锁串行执行。
- 每次任务到达终态后，将其开始、结束、终态、错误摘要与增删改计数写入 `sync_record`，不再塞入 `library` 主记录。
- 所有同步时间字段统一使用 SQLite `INTEGER` 保存 UTC Unix 秒级时间戳，包括 `last_sync_attempt_at`、`last_successful_sync_at` 与 `sync_record` 的开始、结束时间；管理页面在读取时格式化，默认 24 小时调度不需要毫秒精度。

## P0-10 路径链接

**状态：已决定**

对外路径链接按来源严格区分；只有 ID 链接统一所有来源：

```text
ID 链接：       /I_82bd10ef
               /I_82bd10ef.svg
Upload 路径链接：/u/docker.svg
Library 路径链接：/l/L_a13f9c42/brands/docker.svg
```

- ID 链接按 Icon ID 查询统一对象表，可选扩展名的校验规则遵循 P0-04。
- Upload 路径链接固定为 `/u/{filename}`，直接映射到 `/app/icons/upload/{filename}`。Upload 不使用 `/l/upload/...`。
- Library 路径链接固定为 `/l/{library_id}/{relative_path}`，其中 `library_id` 必须为对应的 `L_<8位小写十六进制>`，`relative_path` 是图标相对该 Library 根目录的路径。Library 根目录中的软件身份文件不属于可访问图标路径。
- 路径链接按来源记录和位置关系定位实际文件；两种路径格式不可互换。

## P0-11 缺失与已删除 Icon 的 ID 链接响应

**状态：已决定**

本项只规定已进入 ID 链接解析入口的请求，不改变应用其他普通 URL 的常规 `404` 行为。

当 ID 链接请求的 Icon 已被删除时，解析入口直接返回内建默认 SVG：

```text
HTTP 200
Content-Type: image/svg+xml
```

已删除、从未存在、ID 或扩展名参数不合法、数据库中不存在对应 Icon，以及数据库记录存在但当前原图文件缺失，均视为当前不可用的对象，使用同一默认 SVG 响应。不得为已删除 Icon 保留墓碑记录，也不得对外返回 `404`、`410`、重定向或无响应。

默认 SVG 必须直接写入本次响应，`Content-Type` 必须反映实际返回的 SVG 内容；即使请求 URL 带有 `.png` 等扩展名，也不得伪装为该格式。默认 SVG 响应使用：

```text
Cache-Control: no-cache
```

SQLite 不可用或损坏、服务初始化失败、未分类内部异常等无法可靠判断对象状态的核心服务故障，不得伪装为默认图标，必须返回：

```text
HTTP 503
Cache-Control: no-store
```

### 缓存策略

**状态：已决定**

正常 Icon 响应（ID 链接与 Upload/Library 路径链接统一，不做区分）使用：

```text
Cache-Control: public, max-age=300
ETag: <content_hash>
```

- 支持条件请求：`If-None-Match` 与当前 `content_hash` 匹配时返回 `304`，不重传文件体。
- 覆盖或同步更新内容后 `content_hash` 变化，`max-age` 过期后客户端回源校验并获取新内容。
- 对象已删除或缺失时回源返回内建默认 SVG（HTTP 200、`Cache-Control: no-cache`，见上），替换缓存中的旧真实图标；已删除对象在缓存中的最长存活时间为 `max-age`（300 秒），即已删除对象缓存失效时机边界。
- 不引入版本化 URL、墓碑记录或主动缓存清理机制；核心故障仍按上文返回 `503` 与 `Cache-Control: no-store`。

## 回写规则

当一项 P0 决策明确且与其关联的实现边界一致时，再将结论回写至 PRD 与 MVP 验收标准。回写前必须检查是否影响其他 P0 决策、数据模型、外链规则或已有实现迁移路径。
