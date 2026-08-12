# Icon Repository P1 决策记录

> 已归档：本文档仅供追溯，不再作为设计依据。当前唯一事实源为 `docs/PRD/Icon_Repository_PRD_v2.0.md`。

> 状态：讨论中
> 建立日期：2026-08-07
> 关联文档：`Icon_Repository_PRD_v1.0.md`、`Icon_Repository_待确认事项清单_v1.0.md`

本文档记录 P1 问题的当前讨论结论和待决事项，作为后续回写 PRD 的依据。本文不表示相关功能已经实现。

## P1-01 缩略图规格

**状态：已决定**

管理页缩略图是单一规格的可再生缓存，只服务管理页面展示；对外 ID 链接与 Upload/Library 路径链接始终返回实际图标文件，不返回缩略图。

- 输出格式统一为 WebP，`thumbnail_extension = 'webp'`；全部图标使用同一输出格式，不按原图格式区分。
- 单一规格：每张缩略图由 Icon ID 固定推导为 `/app/icons/thumbnails/{icon_id}.webp`，不保存路径、不建立多规格文件；管理页显示尺寸由 CSS 控制。
- 最大边上限 256 像素，等比缩放、不裁切。
- 保留透明背景。
- SVG 原图栅格化为 WebP，不直接引用 SVG 原图作为缩略图。
- GIF 取首帧栅格化；ICO 取其中最大可用尺寸栅格化。
- 生成失败不阻断主发布，旧缩略图随主发布移除；缺失、损坏或生成失败时管理页显示内建占位图并进入进程内低优先级重建队列；不新增缩略图状态列、失败历史表、持久化队列或自动重试设置（沿用 P0-07 已冻结边界）。

## P1-02 图标管理的搜索和加载方式

**状态：已决定**

图标管理列表不提供一次加载全部图标，也不采用持续累积旧卡片的无限滚动。页面数量由当前响应式网格列数派生：`min(180, max(60, 当前网格列数 × 12))`；页面 DOM 只保留当前页卡片，缩略图进入视口后才请求。

- 页面数量不是用户设置。前端根据实际网格列数计算请求值：12 列大屏为 144，8 列中等桌面为 96，5 列及以下为 60；超宽屏最高为 180。
- 服务端接受该请求值，但必须硬性限制为 `LIMIT <= 180`；客户端传入更大数量不得扩大响应上限。
- 默认且当前唯一的排序字段是 `icon.display_name` 升序。`original_name` 不参与默认排序。
- `icon_id` 只作为显示名称相同时的稳定次级排序键，不能作为用户可见主排序依据。
- 当前不提供按时间、原始名称、来源或其他字段排序；后续需要时单独增加决策和索引。
- SQLite 使用 `COLLATE NOCASE` 解决 ASCII 名称的大小写稳定性。P1 不引入 ICU、区域语言排序规则或额外规范化排序列；非 ASCII 名称使用 SQLite 的确定性默认比较结果。

列表使用游标分页，而非深页 `OFFSET`。游标承载上一页最后一项的 `display_name` 与 `icon_id`；API 的具体 URL、参数编码和响应结构属于 P1-10。

按单个 Library 筛选时，查询形态为：

```sql
SELECT icon_id, library_id, original_name, display_name, content_hash,
       source_status, user_status
FROM icon
WHERE library_id = :library_id
  AND (
    :after_display_name IS NULL
    OR display_name COLLATE NOCASE > :after_display_name
    OR (
      display_name COLLATE NOCASE = :after_display_name
      AND icon_id > :after_icon_id
    )
  )
ORDER BY display_name COLLATE NOCASE ASC, icon_id ASC
LIMIT :page_size;
```

`:page_size` 由前端按上述公式计算；服务端在执行查询前将其限制为不大于 `180`。游标携带的排序键与页大小无关，因此不同屏幕尺寸之间继续翻页不会重复或遗漏对象。

P1 实现列表后，须建立以下索引；它们不属于 P0 的最小索引集：

```sql
CREATE INDEX icon_library_display_name_icon_id_idx
ON icon (library_id, display_name COLLATE NOCASE, icon_id);

CREATE INDEX icon_display_name_icon_id_idx
ON icon (display_name COLLATE NOCASE, icon_id);
```

前者覆盖 Upload 或单个 Library 的筛选分页，后者覆盖“全部”筛选分页。分页游标依赖与排序完全一致的 `display_name COLLATE NOCASE, icon_id` 顺序，避免同名对象跨页重复或遗漏。

### 名称搜索职责边界

图标管理页的来源筛选与顶层图标搜索是两个独立机制，不得隐式互相继承条件。

- 页面常驻来源筛选只用于自由浏览，固定提供“全部”、“Upload”和每个具体 Git Library。选择某个 Library 或其快捷查看操作时，只切换该 Library 的浏览视图。
- 顶层搜索框在无高级条件时，固定在全部 Icon Object 中匹配 `display_name`；不因当前浏览筛选位于 Upload 或某个 Library 而收窄范围。
- 高级选项才允许显式指定搜索来源范围：全部、Upload 或一个具体 Library；并允许选择匹配字段：展示名称、原始名称或两者。
- 按 Library 名称或来源 URL 寻找 Library 本身，不属于图标搜索；若后续需要，应在 Libraries 管理页提供独立的 Library 搜索。
- 名称匹配采用子串包含匹配：匹配词出现在名称任意位置即命中；ASCII 大小写不敏感（与排序一致使用 `COLLATE NOCASE`），中文按字面子串匹配；ID 不参与搜索，匹配字段仅展示名称与原始名称。
- 搜索为显式提交式：输入框加搜索按钮，点击后才发起请求；不提供实时联想、无候选项，因此不存在最小输入长度，也不需要输入防抖；搜索框为空时点击搜索等同于清除搜索条件，回到全部浏览。
- 搜索组合语义为维度之间 AND、维度内多选 OR：搜索词 AND 来源范围 AND 匹配字段 AND 格式筛选；格式多选内部为 OR。
- 格式是高级选项的搜索维度：按 `icon.original_name` 的最后一个扩展名匹配，比较时规范化为小写；不新增 `format` 冗余列。
- 高级选项控件为搜索框旁的“高级搜索”开关，点击展开下拉面板并让搜索框进入高级模式；面板含来源范围、匹配字段与格式多选，不引入复杂筛选面板。
- 请求参数编码与分页游标编码并入 P1-10，不在本项继续展开。

## P1-03 图标卡片最终操作

**状态：已决定**

不建立 Icon 详情页。图标管理页以网格卡片展示缩略图与名称；卡片常驻操作只有删除与放大两个，其余操作全部归入右键菜单。

- 点击卡片复制 `settings` 指定的默认链接，并给出复制成功反馈。
- 放大操作弹出原图大图预览弹层：只读预览，仅点击放大按钮后出现，不建立详情页。
- 删除操作需二次确认。Upload 图标为物理删除（删除 Icon、Location、缩略图及关联记录）；Git 图标为逻辑删除（`user_status=deleted`，删除本地图标文件与缩略图，保留 Icon 与 Location，并按 P0-08 写入 Ignore）。
- 右键菜单提供三种复制选择（复制 ID 链接无扩展名、复制带扩展名 ID 链接、复制路径链接）与修改显示名称。
- 远端先删除（`source_status=deleted`、`user_status=alive`）的图标，其保留/删除处理不放在展示页卡片中，改由独立通知/处理入口承载；该入口的具体形态并入 P1-06 讨论。

## P1-04 重复检查结果操作

**状态：已决定**

重复候选在同步过程中自动产生，首次同步与增量同步使用同一套规则。同时提供手动检查入口，与 P0-07 已冻结的 Upload“检查 Upload 目录”对账统一为同一个入口：用户选择检查目标——指定 Git Library 时立即重新推导该 Library 的重复候选并进入待处理；选择 Upload 时执行既有目录对账。手动检查不改变候选的可推导机制，也不新增候选持久化状态；自动产生的候选与手动检查的结果共用同一待处理入口。

- 候选组是同一 Library 内完整文件名、格式、`content_hash` 三项均相同的多个 Icon Object，由数据库状态实时推导，不新增候选表或状态列。Upload 因 `local_path` 唯一且同名覆盖，不存在可合并候选；候选只出现在 Git Library。
- 候选组不放进展示页卡片，由独立处理入口承载；与 P1-03 的 `source_status=deleted` 处理及 P1-06 告警共用同一通知/处理入口，具体形态并入 P1-06。
- 候选组提供三个动作，合并与删除属危险操作需二次确认，确认前可撤销选择：
  - 合并：将多个 Location 归入同一 Icon Object，保留既有 `icon_id`，转移 Location 后删除空的临时对象（沿用 P0-05 既定事务顺序）；
  - 删除指定对象：按 P0-08 既有删除语义执行（Git 为逻辑删除并写入 Ignore，避免远端文件仍在时被同步重新导入）；
  - 保持独立：用户明确决定候选对象各自独立，写入持久化忽略记录，后续同步不再提示该组；条件满足期间候选持续显示在待处理入口，直到用户三选一。
- 候选推导只针对未删除对象（`user_status='alive'`），已逻辑删除或已处理的对象不参与候选。
- 保持独立的忽略记录绑定内容：以候选双方共同的 `content_hash` 为绑定值；下一次同步重新推导候选时，当前 `content_hash` 与忽略记录一致则继续忽略，不一致则忽略失效、候选重新出现。不绑定 `source_blob_id`：blob ID 是 Git 侧即时比对信号、算法不固定且 Upload 为 NULL，应用统一内容判定以 `content_hash` 为准。

保持独立新增忽略表草案（经已冻结的 Schema 版本迁移引入，不改变 P0 v1 Schema）：

```sql
CREATE TABLE duplicate_ignore (
  id INTEGER PRIMARY KEY,
  library_id TEXT NOT NULL,
  icon_id_a TEXT NOT NULL,
  icon_id_b TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  CONSTRAINT duplicate_ignore_pair_unique
    UNIQUE (library_id, icon_id_a, icon_id_b),
  CONSTRAINT duplicate_ignore_icon_a_fk
    FOREIGN KEY (icon_id_a, library_id)
    REFERENCES icon (icon_id, library_id)
    ON DELETE CASCADE,
  CONSTRAINT duplicate_ignore_icon_b_fk
    FOREIGN KEY (icon_id_b, library_id)
    REFERENCES icon (icon_id, library_id)
    ON DELETE CASCADE
);
```

## P1-06 告警生命周期

**状态：已决定**

系统不设单一混合入口，区分两个独立入口：待处理入口与通知入口。

### 待处理入口（可操作）

只承载需要用户决定的三类事项：远端先删未决定（保留/删除）、路径复用冲突（忽略新版本/接受新版本）、重复候选组（合并/删除一个/保持独立）。每条带明确的操作选项：

- 用户执行处理动作后条目自动消失；未处理则持续显示，直到处理为止。
- 不做已读/未读、通用忽略、清除、手动重新检查按钮，也不保留已处理历史（P0 不建墓碑）。
- 同类条目在展示层按 Library 与类型分组折叠，存储层不合并、不新增待处理表。
- 重复候选三操作与同步/推导的交互：
  - 合并：单对象多 Location，候选条件自然消失，无需忽略记录；
  - 删除一个：按 P0-08 逻辑删除并写入 `user_deleted` Ignore，防止远端文件仍在时被同步重新导入；候选因对象不再 `alive` 而消失；远端同路径换成新内容时走既有路径复用冲突；
  - 保持独立：写 `duplicate_ignore` 排除该对，绑定内容 hash，任一方内容变化后失效、候选重新出现；
  - 未同步时打开入口的候选推导：只取 `user_status='alive'` 的对象并排除 `duplicate_ignore` 中的记录对，三条路径均不重复提示。

### 通知入口（只读 + 已读管理）

只承载已发生、用户不可改变的事实：同步失败/冲突终态（`sync_record`）、identity file 异常、核心异常等。提供已读/未读管理：

- 用户可标记已读；已读通知折叠或淡出，但保留历史可回看。
- 除标记已读外不提供其他操作。
- 通知经新增 `notification` 表持久化（经已冻结的 Schema 版本迁移引入，不改变 P0 v1 Schema）：

```sql
CREATE TABLE notification (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL,
  library_id TEXT,
  ref_id INTEGER,
  summary TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  read_at INTEGER
);
```

## P1-07 Library 身份文件与同步日志文件

**状态：已决定**

### 身份文件细则（P0-05 已冻结文件名、格式与必需字段，本节收束剩余开放点）

- 必需字段暂定为 5 个：`_notice`、`version`（固定为 `1`）、`library_id`、`original_name`、规范化 `source_url`。未来确有需要时经 Schema 版本迁移扩展，不预先增加字段（不加 `directory_name`、`tracked_branch` 等：目录名与分支不是身份，目录改名识别只以 `library_id` 与 `source_url` 为匹配依据）。
- 不允许用户编辑，不作为受支持功能。identity file 仅在首次同步完全成功时写入一次，系统此后不主动重写；`_notice` 明示“请勿删除、移动或编辑”。
- 用户手工改动导致文件缺失、损坏、不匹配或重复时，按 P0-05 生成异常、不自动猜测修复；识别扫描只比对 `library_id` 与 `source_url`，不校验用户改动的无关字段差异。

### 告警方式

identity file 异常（缺失、损坏、不匹配、重复）走 P1-06 通知入口：新增 `kind='identity_file_error'`，关联对应 `library_id`，`summary` 区分异常类型，可标记已读。通知中心不提供修复按钮，通知内容提示用户前往 libraries 列表对应 Library 条目处理；修复操作流程形态见下。

### 修复操作流程形态

**状态：已决定**

- 修复入口：libraries 列表对应 Library 条目（通知中心不提供修复按钮）。
- 重建前提：仅当数据库 `directory_name` 指向的目录存在（路径未变）且身份文件缺失、损坏或不匹配时提供重建。
- 重建形态：修复面板只读展示目标路径（`libraries/{directory_name}/ICON_REPOSITORY_LIBRARY_IDENTITY.json`）与将写入的数据库权威值（`_notice`、`version=1`、`library_id`、`original_name`、规范化 `source_url`）；不匹配场景额外展示差异对比（文件当前值 vs 数据库权威值）；用户核对确认后，系统以数据库权威值重建。用户不需要填写任何字段。
- 重建是用户显式发起的一次性例外，完成后系统仍不主动重写身份文件。
- 识别依据与路径都不可用（身份文件缺失/损坏/不匹配，且 `directory_name` 指向的目录不存在）→ 不提供重建、抛异常，异常提示中展示期望目录路径 `libraries/{directory_name}`；用户恢复目录路径后系统重新识别。
- 只改目录名而身份文件完好时，不属修复范畴：按 P0-05 目录改名识别机制扫描，唯一匹配后更新 `directory_name`。
- 重复异常：多个目录匹配同一 Library 身份时系统不判定正本，仅提示用户手动清理多余目录，清理后通知可标记已读。
- 修复成功后不自动修改通知状态：`identity_file_error` 通知保持"只读 + 已读管理"，由用户自行标记已读。

### 同步日志

不建立独立 `sync_log` 文件：

- 同步历史数据只存数据库 `sync_record`（P0-05 已冻结，含保留上限、无手动清理入口）。
- 用户查看同步状况的两个入口均为既有冻结设计：libraries 列表展示当前同步状态（正在同步、队列中、上次成功时间等，P0-07 已定）；Library 详情页按时间倒序展示最近 N 条同步历史（P0-05 索引已按 `(library_id, started_at DESC)` 服务该页）。
- 进程级诊断依赖容器日志（P0 多处已定），不另造用户可见日志文件。

## P1-08 管理页面访问保护

**状态：已决定**

### 保护范围

访问保护只针对管理页（设置、libraries 列表、待处理/通知中心、图标管理页）。外链 `/{icon_id}` 与 `/l/{library_id}/{path}` 不做认证，保持可被 Homepage、书签页等服务直接引用。多用户与角色权限不在本轮（P2）。

### 认证模型

三态模型，本轮只实现密码认证：

- 未设置密码：管理页无认证直开，进入前有密码设置引导页（见下）；
- 已设置密码：进入管理页需密码登录；
- 外部认证：作为未来受支持的认证方式之一，本轮不实现，也不在设置页放置占位入口；未来实现外部认证功能时再新增设置入口与配置列。

### 密码设置引导页

仅在全新数据卷首次启动（数据库首次初始化）时，进入管理页之前显示一次，用户可选择跳过或设置密码：

- 跳过 = 本次直接进入管理页；此后（含容器重启后）不再自动出现引导页。
- 判定方式为“本次启动是否初始化了全新数据库”，进程内只提示一次，不新增持久化引导标志。
- 用户随时可在设置页“访问认证 → 密码设置”补设密码；引导页只是首次启动的提示，不是唯一设置入口。

### 密码存储与设置页

- 密码经 Schema 版本迁移向 settings 追加可空列 `auth_password_hash`（符合 P0-06“后续管理页设置经迁移追加具名列”），仅存单向哈希、不存明文；`NULL` 表示未启用密码认证：

```sql
ALTER TABLE settings ADD COLUMN auth_password_hash TEXT;
```

- 设置页“访问认证”区本轮只有“密码设置”一个入口，可设置、修改、清除密码；清除密码后回到无认证直开状态，引导页不再出现。
- 不引入环境变量密码通道，密码来源唯一为设置页写入的该列。

### 会话

进程内内存 Session，带过期时间；容器重启后会话失效、需重新登录。不做多会话管理，不做“记住我”。

### 默认监听范围与安全提示

- 容器默认监听 `0.0.0.0`（compose 端口映射依赖），实际暴露范围由部署方的端口映射与网络决定。
- 部署文档写明安全提示：不建议将管理端口直接暴露公网；建议仅内网访问，或经反向代理统一加 TLS 与访问控制；外链可保持内网公开。

## P1-09 上传限制

**状态：已决定**

- **允许格式定稿**：SVG、PNG、JPG/JPEG、WebP、GIF、ICO、AVIF。格式由 `original_name` 的最后一个扩展名转小写派生（P0-05 已冻结）；不在列表内的文件 Upload 上传直接拒绝并提示。同一允许格式列表同时约束 Git 同步导入的格式校验（P0-05 已定“写入与同步时必须校验其为允许格式”）。
- **单文件大小上限**：10 MB，超限拒绝并提示。上限为硬编码常量，不做设置项。
- **批量上传上限**：单次最多 100 个文件，超限拒绝整批并提示。上限为硬编码常量，不做设置项。
- **MIME 与扩展名不一致**：格式由扩展名决定，MIME 不参与最终判定，仅作客户端参考信息，业务规则不依赖它。上传时执行一次轻量内容校验（PNG/JPEG/WebP/GIF/ICO/AVIF 检查文件头魔数，SVG 检查 XML/SVG 文本），内容与扩展名明显不符时拒绝并提示“文件内容与扩展名不一致”。
- **同名文件处理**：同名上传 = 覆盖——保留 `icon_id`、`local_path`、`original_name`、`display_name`，更新 `content_hash` 并重建缩略图（与 P0-07 对账规则 4、P1-04 一致）；因会改变已发布外链内容，覆盖前二次确认。同一批内出现同名文件 = 拒绝整批并提示。
- **Hash 重复判断**：上传入口只按名称处理，不做哈希重复判断——名称不同即直接创建新的 Icon Object，即使内容与其他对象相同也不提示、不阻断。哈希参与的内容比较只在用户手动检查（“检查 Upload 目录”对账，P0-07 已冻结）时进行。

## P1-10 API 和前端通信方式

**状态：已决定**

本节按子议题分节记录，全部子议题已收束；待确认事项清单中的本议题条目已同步更新。

### 外链访问接口与管理 API 的分离

**状态：已决定**

- 物理层不拆分：外链与管理 API 运行在同一进程、同一端口（P1-08 已冻结容器默认监听 `0.0.0.0`），通过路由空间隔离，不建立独立服务或独立端口。
- 路由分工：
  - 管理页路由（HTML）与 `/api/*`（JSON）：受访问保护，行为遵循 P1-08；
  - 外链 `/I_*`、`/u/*`、`/l/*`：无认证，返回图标文件字节，或按 P0-11 返回内建默认 SVG（HTTP 200）与核心故障 503。
- 根路径 `/` 是管理入口之一：仅输入域名或 IP:端口时，默认重定向到带后缀的登录页或管理页；带后缀的管理页路径同样是可直接访问的入口，两种进入方式并存。
- 未认证访问管理页面的行为遵循 P1-08 已冻结结论：已设置密码时进入管理页需密码登录（显示登录页）；未设置密码时管理页直开，仅在全新数据卷首次启动进入管理页前显示一次密码设置引导页。`/api/*` 未认证的响应形式归入本节后续“错误返回结构”子议题。
- 外链 URL 只经复制功能产生（P0-04 复制链接模式、P1-03 卡片点击与右键复制），不存在用户记忆或手动推导输入场景；用户日常只需记忆域名或 IP:端口。
- 路由边界约束：管理页路由不得占用外链 `/l/{library_id}/{path}` 空间；管理页路由的具体路径清单归入本节后续子议题。

### REST API 路径清单

**状态：已决定**

#### 管理页 HTML 路由

- 管理界面是一个受访问保护的框架页，带常驻导航；各功能页是框架下的子路由，与 API 一一对应。
- 根路径 `/` 是管理界面入口：未认证 → `/login`（全新数据卷首次启动时先显示密码设置引导页，遵循 P1-08）；已认证 → 重定向到默认落地页。
- 默认落地页为 `/icons`（图标管理页）；`/icons` 同时是导航项与默认落地页。
- 路由清单：

```text
/login                  登录页
/libraries              Libraries 卡片页
/libraries/{id}         Library 详情页
/icons                  图标管理页（统一查看 Upload 与所有 Library 图标）
/pending                待处理入口
/notifications          通知中心
/settings               设置页
```

- Upload 不是独立管理页面：按 PRD 7.3、8.3.1 与 P1-02，Upload 是图标管理页内固定来源筛选（全部 / Upload / 各 Library）之一；上传入口放在 `/icons` 页面内，不设独立 `/upload` 路由。
- 管理页路由均不得占用外链 `/l/{library_id}/{path}` 空间。

#### 管理 API 路径

页面路由与 API 是两套命名空间：页面路由是浏览器地址栏的 HTML；API 由页面 JS 调用，统一以 `/api/*` 前缀返回 JSON。外链 `/I_*`、`/u/*`、`/l/*` 是无认证的文件响应，不属于 API（见本议题"外链访问接口与管理 API 的分离"）。

- 认证：`POST /api/auth/login`、`POST /api/auth/logout`、`GET /api/auth/status`、`POST /api/settings/password`（设置/修改/清除密码，首次引导页与设置页共用；密码不暴露为普通设置字段）。
- Libraries：`GET /api/libraries`、`POST /api/libraries`、`GET /api/libraries/{id}`、`DELETE /api/libraries/{id}`、`POST /api/libraries/{id}/sync`、`POST /api/libraries/{id}/sync/cancel`。
- Icons：`GET /api/icons`（游标分页 + 搜索 + 筛选，参数编码归后续子议题）、`PATCH /api/icons/{id}`（仅改 `display_name`）、`DELETE /api/icons/{id}`、`GET /api/icons/{id}/thumbnail`、`GET /api/icons/{id}/source`（原图字节，放大预览用）。
- Upload：`POST /api/upload`（multipart 批量上传；覆盖确认机制归后续"文件上传方式"子议题）。
- 手动检查（统一入口）：`POST /api/checks`，请求体 `{ "target": "upload" }` 或 `{ "target": "library", "library_id": "L_xxx" }`。统一的是"发起手动检查"的调用入口与任务模型；Upload 目录对账与 Git 重复候选推导内部仍是各自独立的检查逻辑，不强行共用同一套代码。该接口是同步执行完返回结果还是创建后台任务立即返回，归后续"同步状态轮询或事件推送"子议题。
- 待处理：`GET /api/pending`、`POST /api/pending/{id}/resolve`。
- 通知：`GET /api/notifications`、`POST /api/notifications/{id}/read`。
- 设置：`GET /api/settings`、`PATCH /api/settings`（普通设置直接生效，不含密码）。
- 同步状态：`GET /api/sync/status`（轮询机制归后续"同步状态轮询或事件推送"子议题）。

#### 待处理事项的标识（pending 中间层）

- 前端通过"事项 id + 动作"处理待处理事项，不接触业务细节：`GET /api/pending` 返回事项列表，每项带 `id`、`type` 与展示所需元数据；`POST /api/pending/{id}/resolve` 请求体只带 `action`。
- `id` 是服务端推导的稳定标识，不新增持久化表；resolve 时解码回源并校验：

```text
remote_deleted  →  id = remote_deleted:{icon_id}
conflict        →  id = conflict:{icon_sync_conflict.id}
duplicate       →  id = duplicate:{library_id}:{icon_id_a}:{icon_id_b}
```

- 重复候选与远端先删实时推导；路径复用冲突使用既有 `icon_sync_conflict` 表。`icon_sync_conflict.id`（P0-08 注明"仅供内部管理、不作为对外 ID"）在此作为待处理事项的 API 动作标识是明确例外。
- 动作按类型限定：远端先删 = 保留 / 删除；冲突 = 忽略新版本 / 接受新版本；重复候选 = 合并 / 删除一个 / 保持独立（对应 `merge`、`delete`、`keep_independent`、`keep`、`accept` 等取值）。新增待处理类型不改变接口形状。

### 同步状态轮询或事件推送

**状态：已决定**

- 采用短轮询，不使用 SSE / WebSocket：前端仅在存在正在执行或排队的同步任务时，每 2 秒调用一次 `GET /api/sync/status`；无运行中任务时不轮询，任务全部到达终态后停止轮询。
- `GET /api/sync/status` 返回所有正在执行/排队的任务：`[{ library_id, phase, queued }]`；"等待中"即排队（PRD 8.5.1 并发上限与队列）。阶段按 PRD 8.5.6 展示（等待中 / 获取远端内容 / 分析变化 / 应用变化 / 生成缩略图 / 完成 / 失败 / 已取消）。
- 终态不依赖轮询实时性：完成 / 失败 / 取消 / 冲突详情从 `sync_record` 读取（libraries 列表展示当前状态、Library 详情页展示历史倒序，P0-09、P1-06/07 已冻结）。
- `POST /api/checks` 采用同步语义：执行完检查后直接返回结果（发现的事项或"无问题"摘要），前端等待返回后刷新待处理页；不创建后台任务、不返回任务标识、不轮询。理由：Upload 目录对账与 Git 重复候选推导均为本地快速操作，无网络等待；不为"未来可能变慢"提前建设任务系统。
- 未来若性能测试证明手动检查成为长耗时操作，再单独决策升级为后台任务；本轮不建设、不预留接口占位。
- 轮询间隔 2 秒为实现建议值，可在实现时按实际调整，不改变本决策。

### 错误返回结构

**状态：已决定**

- 管理 API（`/api/*`）错误统一为 JSON 错误体：

```json
{ "error": { "code": "conflict_name_exists", "message": "存在同名图标", "details": {} } }
```

- `code` 为机器可读英文标识，前端据此分支处理；`message` 为用户可读中文提示；`details` 可选，携带可处理数据（如同名文件列表、待处理事项标识）。
- HTTP 状态码语义：
  - `400`：参数或校验错误（含未知筛选值、格式/数量超限中的校验类错误）；
  - `401`：未认证——`/api/*` 一律返回 `401` JSON，不重定向、不回跳登录页（页面路由才重定向，见"外链访问接口与管理 API 的分离"）；
  - `404`：资源不存在（Library、Icon、通知等）；
  - `409`：业务冲突：仓库已存在、同名覆盖需确认、批内同名；
  - `413`：单文件超 10 MB（P1-09）；
  - `503`：数据库不可用等核心故障。
- 不使用 `422`，校验类错误统一并入 `400`，保持状态码集合最小。
- 内部异常不向客户端泄露细节：错误体不含堆栈、内部路径、SQL 或实现细节；未分类内部异常返回泛化提示，细节只写容器日志。
- 外链错误行为遵循 P0-11（缺失对象返回默认 SVG HTTP 200、核心故障 503 no-store），不属于本错误体范围。

### 文件上传方式

**状态：已决定**

- 上传接口为 `POST /api/upload`（multipart），字段 `files`（多个文件）+ 可选 `confirm_overwrite=true`（仅单文件覆盖场景使用）。
- 批量上传以文件夹为单位：只读文件夹最外层（扁平结构，不递归子目录，与 PRD 8.2.2 扁平目录一致），最多读取 100 个文件（P1-09），超过则警告并整批拒绝；任一文件校验失败（格式、大小、内容、批内同名）整批拒绝，不产生部分成功。
- 服务端校验顺序：格式/大小/内容校验 → 批内同名检查 → 与已有图标同名检查。
- 覆盖仅发生在单文件上传场景：
  - 单文件与已有图标同名 → 二次确认（`409` + 同名列表）→ 带 `confirm_overwrite=true` 重发 → 覆盖该图标（保留 `icon_id`、`local_path`、`original_name`、`display_name`，更新 `content_hash` 并重建缩略图，P1-09），提示"将覆盖原图标 X"。
  - 批量上传与已有图标同名 → 整批拒绝 + 返回重名文件列表（`409`），不提供批量覆盖；用户改名后重传，或改用单文件上传单独处理。
  - 批内同名（跨目录手动多选时的防御）永远拒绝整批，即使带确认标记也不接受（P1-09）。
  - 没有确认标记的同名覆盖一律拒绝，服务端不提供绕过路径。
- 成功响应返回本次创建/覆盖的图标摘要：`[{ icon_id, display_name, overwritten }]`（`overwritten=true` 表示覆盖）；覆盖提示只针对单文件场景的那一个图标（"已覆盖原图标 X"），不使用"已覆盖 N 个"表述。

### GET /api/icons 请求参数与游标编码

**状态：已决定**

- 游标编码：明文两个查询参数 `after_display_name` + `after_icon_id`（各自标准 URL 编码），不用 base64 封装。理由：游标只含排序键、无安全敏感性，明文可读易调试；排序键与页大小无关，不同屏幕尺寸翻页不重不漏（P1-02）。
- 请求参数：
  - `page_size`：整数，前端按列数公式计算（P1-02）；服务端硬限 `LIMIT <= 180`，缺省 60，超限截断不报错。
  - `source`：`all` / `upload` / `{library_id}`；浏览筛选与高级搜索来源范围共用此参数，由前端按交互语义决定传值（普通搜索固定 `all`，不继承当前浏览筛选，P1-02）。
  - `q`：搜索词，缺省或空 = 全部浏览；子串包含匹配（P1-02）。
  - `fields`：`display_name` / `original_name` / `both`，缺省 `display_name`；仅在 `q` 非空时生效。
  - `formats`：逗号分隔多选（如 `svg,png`），缺省不限；多选内部 OR（P1-02）。
  - 未知 `source` / `fields` / `formats` 取值 → `400`（见"错误返回结构"子议题）。
- 响应结构：
  - `items`：图标摘要数组，字段为 `icon_id`、`display_name`、`original_name`、`library_id`（Upload 为 `null`）、`format`、`thumbnail_url`（受保护的管理 API 端点）、`source_status`、`user_status`。
  - `next_cursor`：`{ "after_display_name": ..., "after_icon_id": ... }`；为 `null` 表示无更多页，非空时前端原样回传给下一次请求。
