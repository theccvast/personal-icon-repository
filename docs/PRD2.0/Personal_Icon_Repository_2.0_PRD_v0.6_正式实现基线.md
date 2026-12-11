# Personal Icon Repository 2.0 产品需求文档（PRD）v0.6

> 文档类型：正式产品需求文档 / 当前代码实现基线  
> 项目名称：Personal Icon Repository  
> 目标版本：2.0  
> 当前状态：**核心产品、业务流程与架构边界已冻结，可进入代码实现阶段**  
> 使用原则：**本文件只描述当前有效设计；历史方案、弃用原因与决策演进另见《Personal Icon Repository 2.0 设计演进与弃用方案记录》**

---

# 文档用途

本 PRD 是 PIR 2.0 当前唯一的产品与架构实现基线。

正文只回答：

- PIR 2.0 现在是什么；
- 第一版需要实现什么；
- 各核心对象和生命周期如何工作；
- Search / Candidate / Source / Browser Extension / Homepage Adapter 如何协作；
- 哪些行为已经冻结；
- 哪些内容属于实现参数。

本文件**不记录历史中间方案**，也不要求开发者阅读旧版本设计才能理解当前系统。

状态标记：

- **【冻结】**：业务/架构结论已明确，原则上直接实现。
- **【阶段性冻结】**：主方向明确，少量实现参数由编码或测试确定。
- **【冻结方向】**：方向明确，不冻结具体算法或数值。
- **【实现参数】**：实现时确定，不再作为产品议题讨论。

---

# 项目背景

PIR 面向 Homepage 等自托管场景中的真实图标使用需求：

1. 用户需要快速找到适合某个网站或服务的图标；
2. 外部图标地址可能失效，不能作为长期依赖；
3. 用户只希望长期保存真正使用的图标，而不是完整镜像大型远端图标库；
4. 已保存图标需要拥有不随文件名、目录或远端来源变化而失效的稳定身份与访问 URL；
5. 系统应保持轻量、自托管、本地优先。

因此 PIR 2.0 的核心主线是：

```text
发现
→ 搜索
→ 候选
→ 用户选择
→ 本地保存
→ Local Icon Object
→ Stable Icon URL
```

---
# 产品定位

## 1 正式定位【冻结】

Personal Icon Repository 2.0 是：

> **一个轻量、自托管的个人图标发现、保存、管理与分发服务。**

核心链路：

```text
发现
→ 搜索结果
→ 用户选择
→ 本地保存
→ Local Icon Object
→ Icon ID
→ Stable Icon URL
```

核心关键词：

> **发现、保存、分发**

## 2 Homepage 的定位【冻结】

Homepage 是第一优先级集成对象，但不是 PIR 本身。

PIR 必须能够：

```text
没有 Homepage
→ 仍然独立运行
→ 仍然可以上传 / 搜索 / 保存 / 管理 / 分发图标
```

Homepage Integration 属于可选扩展能力。

## 3 Browser Extension 的定位【冻结】

Browser Extension 是：

> **当前网页场景下的轻量采集、搜索、候选选择与 Bookmark 提交前端。**

它不是：

- 独立图标仓库；
- Homepage 配置文件编辑器；
- PIR 管理后台；
- Remote Fetch 执行器。

## 4 本地优先【冻结】

已经保存的 Local Icon Object：

- 不依赖原 Source 持续在线；
- 不依赖原 URL 持续有效；
- 不依赖外部 API 持续可用；
- 不依赖远程 Git 仓库继续存在。

外部网络主要影响：

> **发现新图标**

而不应影响：

> **使用已经保存的图标。**

---

---

# 产品目标

## G-01【冻结】只保存用户真正需要的图标

Remote Source 负责：

```text
发现
搜索
定位
候选构建
必要时 Fetch
```

默认不整库落盘。

## G-02【冻结】统一 Local Icon Object 生命周期

无论正式图标来自：

- Local Upload；
- URL Import；
- Browser 页面线索；
- Git Source；
- API-backed Icon Library；
- URL Icon Resolver；

只要用户确认正式保存，最终都进入：

```text
Local Icon Object
```

使用同一套资产生命周期。

## G-03【冻结】稳定 Icon ID

每个正式 Local Icon Object 拥有：

```text
I_ + 8 位十六进制密码学随机值
```

例如：

```text
I_A82F19C3
```

Icon ID：

- 不由 filename 决定；
- 不由 Hash 决定；
- 不由 URL 决定；
- 不由目录决定；
- Rename / Overwrite 不改变 Icon ID。

## G-04【冻结】资产生命周期独立于来源运行配置

正式图标保存完成后：

- 图标保留其 source_id，来源身份记录长期存在；
- Source 禁用或移除 Provider Configuration 不影响本地图标；
- 远端更新不自动覆盖；
- 远端仓库删除不自动删除本地图标；
- API 失效不自动删除本地图标；
- 原 source_url 失效不自动删除本地图标。

Source Identity 是图标的来源事实引用，不是图标所有权，也不要求对应 Provider Configuration 持续存在。移除来源运行配置不得删除 Source Identity、置空图标 source_id 或改变图标的 Icon ID、文件、稳定链接及资产生命周期。

## G-05【冻结】保持轻量

核心采用：

- Docker 单服务方向；
- SQLite；
- 本地持久化文件系统；
- 内存短生命周期对象；
- 不要求额外搜索服务；
- 不要求企业级消息系统；
- 不要求云账户；
- 不建设复杂中间件体系。

## G-06【冻结】Homepage 快速收藏

启用 Homepage Integration 后：

```text
浏览网页
↓
Browser Extension 采集网页事实
↓
PIR Search
↓
用户选择 Candidate
↓
必要时保存为 Local Icon Object
↓
取得 Icon ID / Stable Icon URL
↓
用户确认 Bookmark
↓
Homepage Adapter
↓
安全写入 bookmarks.yaml
```

---

---

# 非目标

PIR 2.0 第一版不做：

- 企业级 DAM；
- 多租户；
- 团队协作；
- 审批流；
- 复杂角色权限；
- 企业级审计；
- 完整事件总线；
- 高可靠持久消息队列；
- AI 作为核心图标管理能力；
- 图像编辑器；
- 完整 Homepage 配置管理器；
- 远端仓库完整镜像与同步系统；
- 图标历史版本系统；
- 远端 Source 生命周期对账；
- 通用任意 API 编排平台。

Homepage Integration 第一阶段只围绕：

```text
bookmarks.yaml
```

展开。

---

---

# 总体架构

```text
                       Search Input Origin
          ┌──────────────────┼──────────────────┐
          ▼                  ▼                  ▼
 Management Simple     Advanced Search     Browser Extension
     raw input           structured         page facts
          │                  │                  │
          └──────────────────┼──────────────────┘
                             ▼
                   Canonical Search Context
            name / domain / keywords / description
                   url / title / icon_hints
                             │
                             ▼
                       Parallel Retrieval
          ┌──────────────────┼──────────────────────┐
          ▼                  ▼                      ▼
      Local Search        Git Source          API-backed Source
                                                   │
                             ┌─────────────────────┘
                             ▼
                    URL Icon Resolver
               （有 URL / Domain 时才执行）
                             │
                             ▼
                         Raw Results
                             ▼
                         Hard Filter
                             ▼
                      Soft Evaluation
                             ▼
                Unified Candidate Metadata List
                             ▼
                   UI 请求当前展示范围
                             ▼
            Remote Candidate 按需 Materialization
                             ▼
          Temporary Original + Thumbnail + Metadata
                             ▼
                   UI / Browser Extension
                             ▼
                    user selects candidate_id
                             ▼
                        Backend Resolve
                 ┌───────────┴───────────┐
                 ▼                       ▼
             Local Candidate        Remote Candidate
                 │                       │
          existing icon_id        reuse Temporary Original
                 │                       │
                 └───────────┬───────────┘
                             ▼
                  Save / Local Icon Publish
                             ▼
                      Local Icon Object
                             ▼
                           icon_id
                 ┌───────────┴───────────┐
                 ▼                       ▼
             Stable Icon URL        Homepage Adapter
                                         │
                                   Final Recheck
                                         │
                                     Safe Write
                                         │
                                   bookmarks.yaml
```

注意：

> Browser Extension 的网页 favicon 发现与 PIR 的 URL Icon Resolver 是两条不同能力链。

---

---

# 核心对象

## 1 Local Icon Object【冻结】

Local Icon Object 表示：

> **用户已经确认保存，并由 PIR 长期管理的本地图标对象。**

每个对象对应：

```text
一个 Icon ID
+
一个正式原图
+
SQLite icon Record
+
可再生 Thumbnail
```

正式模型不使用：

```text
一个 Icon Object
→ 多个 Icon Location
```

作为正式模型。

## 2 Search Context【冻结】

Search Context 是：

> **一次 Search 请求内部的临时工作上下文。**

可以包含：

```text
name
domain
url
title
keywords
description
icon_hints
input_origin
其他确定性派生事实
```

它：

- 不进入 SQLite；
- 不成为业务历史对象；
- Search 生命周期结束后可以释放；
- 不要求跨重启恢复。

## 3 Source Identity / Source Registry【冻结】

Source Identity 表示：

> **PIR 中一个具体、长期稳定、可被正式图标引用的来源身份。**

Source Registry 统一登记 Upload、Git、API 和 URL Resolver 四类来源。

正式 Search 结构仍然是：

```text
PIR Search
├─ Local Search
└─ Remote Search Source
   ├─ Git
   ├─ API
   └─ Resolver
```

Upload 是正式来源分类，但不参与远端 Search，也不需要 Provider。

Local Icon Object 不属于 Source 的所有权范围；它通过 source_id 记录当前内容的来源事实。Source Identity 与 Provider Configuration 的逻辑职责分离，具体是否拆成物理数据库表属于实现参数。

## 4 Provider【冻结】

Provider 表示：

> **PIR 怎样操作某一类 Source。**

因此：

```text
Source
= 去哪里找 / 配置实例

Provider
= 怎么找 / 实现代码
```

## 5 Candidate【冻结】

Candidate 是：

> **一次 Search 生命周期中供 UI 选择的临时图标引用。**

Candidate：

- 不进入 SQLite；
- 不成为正式 Icon Object；
- 不写长期数据卷；
- 可以引用 Local Icon；
- 可以保存 Remote Result 的后端定位和物化状态；
- 通过 `candidate_id` 提供 UI 引用。

## 6 Candidate Group【冻结】

Candidate Group 是：

> **一次 Search 的临时结果容器与生命周期分组。**

后端可以维护：

```text
group_id
candidate_ids[]
TTL / timeout
```

但 UI 正常选择时：

```text
只提交 candidate_id
```

`group_id` 服务：

- 批次区分；
- TTL；
- 批量释放；
- 内存管理。

Candidate / Candidate Group 后端重启后失效属于正常行为。

## 7 Temporary Resource 与正式资产的区别【冻结】

临时资源与正式资产是生命周期区别，不是来源分类。

**Temporary Resource / Remote Candidate：**

- 尚未成为正式 Local Icon Object；
- 不分配正式 Icon ID；
- 不写正式 icon 表和 Objects Bucket；
- 可以已经确定 Source Identity，并显示对应来源名称；
- Temporary Original / Thumbnail 与 Candidate Group 生命周期绑定，按既有规则释放。

**Local Candidate：**

- 引用已经正式保存的 Local Icon Object；
- 不创建第二份资产；
- Resolve 后使用原 Icon ID 与原 source_id。

**Remote Candidate：**

- 是尚未正式入库的远端资源临时引用；
- Materialization 成功后可拥有 Temporary Original；
- 用户确认保存时复用 Temporary Original，通过 Local Publish 正式入库；
- 正式入库时写入该候选实际来源对应的 source_id。

因此，“未分类”不是 Source Type，也不是正式 Icon Object 的状态。临时资源可以已经明确分类；正式资产必须具有非空 source_id。UI 如需描述临时状态，使用“尚未入库”，不建立 Unclassified Source 或未分类正式资产列表。

---

---

# Local Icon SQLite 模型

## 1 `icon` 核心八字段【冻结】

```text
icon
────────────────────────
icon_id
filename
content_hash
source_id
source_url
status
file_status
trashed_at
```

每个正式 Local Icon Object 必须具有非空 source_id，并关联 Source Registry 中真实存在的 Source Identity。

### icon_id

```text
TEXT PRIMARY KEY
格式：I_ + 8 hex
```

业务含义：

> 当前仓库内该 Local Icon Object 的稳定身份。

不依赖 filename / Hash / path / Source。

### filename

```text
TEXT NOT NULL
全局 UNIQUE
```

要求：

- 单一文件名，不是路径；
- 非空；
- 不能为 `.` / `..`；
- 业务层 normalization 后写入；
- 不在数据库里保存完整绝对路径。

### content_hash

```text
TEXT NOT NULL
SHA-256
64 位十六进制
NOT UNIQUE
```

Hash 不定义身份。

允许：

```text
Icon A.content_hash = X
Icon B.content_hash = X
```

正常保存不因为 Hash 相同自动：

- 合并；
- 拒绝；
- 覆盖。

Hash 用途：

- 精确内容比较；
- 完整性检查；
- 检测外部修改；
- 辅助 unknown_file 判断；
- 恢复 / 重新取得内容后的确认；
- HTTP ETag。

### source_id

```text
TEXT NOT NULL
FOREIGN KEY → Source Identity Registry
```

语义：

> 当前正式内容实际归属的来源身份。

- 每个正式 Icon Object 都必须有 source_id；
- 本地文件上传、直接 URL 导入归入固定 Upload Source ID；
- Git / API / Resolver 候选保存时，归入实际产生该候选的 Source ID；
- source_id 不从 source_url、域名、文件名或 MIME 推断；
- Source Identity 保留后，来源配置移除不影响此引用。

### source_url

```text
TEXT NULL
NOT UNIQUE
```

语义：

> 当前内容在保存 / 覆盖时真正用于取得文件的完整 URL。

本地文件上传：

```text
source_url = NULL
```

直接 URL 导入、Remote Candidate / API / Resolver 等：

```text
source_url = 实际取得文件的 URL
```

source_url：

- 不定义 Icon 身份；
- 不定义来源分类，不替代 source_id；
- 不控制对象生命周期；
- 只用于实际资源地址追溯及 Missing 恢复辅助。

### status

```text
active | trashed
```

### file_status

```text
available | missing
```

### trashed_at

```text
INTEGER NULL
UTC Unix ms
```

联合约束：

```text
active
→ trashed_at IS NULL

trashed
→ trashed_at IS NOT NULL
```

## 2 第一版核心索引【冻结】

```text
PRIMARY KEY(icon_id)
UNIQUE(filename)
INDEX(content_hash)
INDEX(source_id)
PARTIAL INDEX(trashed_at) WHERE status='trashed'
```

source_id 用于本地来源筛选与来源统计，需有对应索引。

暂不重复增加：

```text
INDEX(icon_id)
INDEX(filename)
INDEX(status)
INDEX(file_status)
INDEX(source_url)
```

## 3 时间字段【冻结】

普通时间点统一：

```text
SQLite INTEGER
UTC Unix 毫秒
```

例如：

```text
created_at
trashed_at
last_attempt_at
notification.created_at
local_publish_journal.created_at
```

具体表是否具有某个时间字段，以该表正式模型为准。

---

---

# PIR 2.0 数据范围与迁移边界【冻结】

当前 PIR 2.0 尚未公开发布；更早的已发布版本与当前 2.0 相互独立，旧版本数据不导入当前 2.0。

因此：

- 不建立旧版 Icon / Source ID 映射；
- 不建立历史来源回填或未分类数据迁移；
- 不要求兼容旧版 Library / Sync Schema；
- PIR 2.0 按当前正式 Schema 初始化；
- 开发期测试数据不形成产品迁移兼容约束。

# 正式文件存储

## 1 Formal Asset【冻结】

正式图标文件位于持久化数据卷。

概念路径：

```text
/app/icons/objects/{bucket}/{filename}
```

第一版采用：

```text
16 Bucket
```

用于避免所有正式文件堆在同一目录。

Bucket 的具体推导代码属于实现层，但必须：

- 稳定；
- 可由对象信息确定；
- 不改变 Icon ID 身份语义。

## 2 文件是资产表现，不是身份【冻结】

```text
Icon ID
= 身份

filename
= 当前正式文件名

formal path
= 当前正式存储位置

content_hash
= 当前文件内容指纹
```

文件名或路径发生变化：

```text
→ 不改变 Icon ID
```

---

---

# Local Icon Publish

## 1 适用范围【冻结】

SQLite 与文件系统无法天然处于同一个事务。

真正同时修改：

```text
SQLite
+
正式持久化文件
```

且存在崩溃一致性风险时，使用：

```text
Local Icon Publish
```

当前正式 operation：

```text
create
overwrite
permanent_delete
```

Rename 复用同一套短生命周期安全变更思想，但不要求为此给 `icon` 增加长期 Rename 状态字段。

Trash / Restore 不进入 Local Icon Publish。

## 2 工作目录【冻结】

概念目录：

```text
.publish/{job_id}/
├─ manifest.json
├─ staged/
└─ backup/
```

职责：

```text
staged
→ 准备发布的新文件

backup
→ 被替换 / 删除前的旧正式文件

manifest
→ 本次文件系统切换和恢复说明
```

恢复材料必须位于：

> **持久化数据卷**

不能只存在容器临时层。

## 3 `local_publish_journal`【阶段性冻结】

```text
local_publish_journal
────────────────────────
id
operation
target_icon_id
phase
manifest_sha256
created_at
```

规则：

- `target_icon_id` 不建立 `icon` 外键；
- create 时 Icon Record 可能尚未 INSERT；
- 同一目标 Icon 同时最多一笔未完成 Publish；
- Manifest 原子写入；
- `manifest_sha256` 校验 Journal 与 Manifest 是否一致。

## 4 三阶段【冻结】

```text
preparing
→ publishing
→ committed
→ cleanup
→ 删除 Journal
```

### preparing

表示：

- Journal 已创建；
- staged / manifest 正在准备；
- 正式 live 尚未进入需要恢复的切换阶段。

中断：

```text
→ 放弃未发布准备数据
```

### publishing

进入前：

```text
Manifest 已原子写入
+
manifest_sha256 已写入 Journal
```

表示：

- 正式文件可能已经开始切换；
- backup 可能存在；
- SQLite 最终业务状态尚未确认。

中断：

```text
→ 校验 Manifest
→ 恢复发布前文件状态
```

### committed

表示：

> SQLite 最终业务变更已经成功提交。

最终 Icon INSERT / UPDATE / DELETE 与：

```text
Journal → committed
```

必须在同一个 SQLite 事务内形成。

中断：

```text
→ 不恢复旧业务状态
→ 只 cleanup
```

`committed` 不是历史状态。

cleanup 完成：

```text
→ 删除 Journal
```

---

---

# 持久化写入边界

## 1 默认多读、受控单写【冻结】

Icon Asset 正式数据卷允许：

```text
Gallery / Viewer / Stable URL
→ 并行读取
```

但高风险正式写操作：

```text
Create
Overwrite
Permanent Delete
Repair
```

属于同一 Icon Asset 持久化写业务，默认受控串行。

## 2 Business-scoped Single Writer【冻结】

正式采用：

> **Business-scoped Single-Writer Rule**

即：

```text
同一类高风险持久化写业务
→ 内部默认串行

不同业务
→ 可以并行
```

例如：

```text
Icon Asset Writer
与
Notification Writer
```

彼此不使用整个应用共用的全局锁。

具体可以用：

- 单 Worker；
- Queue；
- Mutex；
- 串行 Executor；

属于实现选择。

业务代码不得绕过所属写入边界直接改正式资产。

## 3 Local Publish 与 Single Writer 不互相替代【冻结】

```text
Single Writer
→ 约束并发和写入口

Local Icon Publish
→ 解决 SQLite + File System 崩溃一致性
```

两者职责不同。

---

---

# Filename、Hash 与对象身份

## 1 filename 是保存冲突主键【冻结】

正式保存时，名称冲突围绕：

```text
filename
```

判断。

SQLite：

```text
UNIQUE(filename)
```

是最终兜底。

## 2 Hash 不负责合并对象【冻结】

Hash 只回答：

```text
内容是否完全相同
内容是否变化
内容是否损坏
```

不回答：

```text
这是不是同一个 Icon Object
是否允许保存
是否应该合并
```

## 3 强制覆盖【冻结】

用户明确强制覆盖同名 Icon：

```text
保留原 Icon ID
↓
替换正式文件内容
↓
更新 content_hash
↓
更新 source_id（指向新内容的实际来源）
↓
更新 source_url（如适用）
↓
重建 Thumbnail
```

同 filename 不代表同内容。source_id 表示当前正式内容的实际来源；仅 Rename、Trash、Restore 等不替换内容的操作不改变 source_id。

未经用户明确确认：

```text
不得自动 overwrite
```

---

---

# Filename Preflight 与最终权威校验

## 1 Scoped Filename Preflight【冻结】

Browser Extension 的 Filename Preflight 只服务：

> **正式保存前的即时 UX 提示。**

它不是：

- SQLite 完整快照；
- 全量 Filename Namespace；
- Filename Lock；
- 预占；
- 最终保存许可。

只返回：

> 与当前 Search Context / Candidate 明显相关的一小段已占用 Filename。

可以参考：

- domain；
- page title；
- canonical name；
- Candidate 名称；
- Candidate suggested filename；
- 相关关键词。

具体匹配算法和上限属于实现参数。

## 2 不返回冲突 Icon ID【冻结】

预检阶段只需要告诉前端：

```text
这个 filename 当前看起来已经占用
```

不返回：

```text
conflict_icon_id
overwrite_target_icon_id
```

## 3 Authoritative Filename Validation【冻结】

最终提交必须：

```text
用户最终 Filename
↓
Normalization
↓
查询当前 SQLite
↓
当前数据库事实为准
↓
SQLite UNIQUE 最终兜底
```

预检允许遗漏用户大幅改名后产生的新冲突。

原则：

> **Preflight 负责体验，PIR 最终校验负责正确性。**

---

---

# 图标格式与真实内容校验

## 1 第一版支持扩展名【冻结】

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

`jpg / jpeg` 视为同一格式家族。

## 2 扩展名不证明实际编码【冻结】

例如：

```text
filename = logo.png
actual content = JPEG
```

只要内容本身是 PIR 支持且可解析的图片：

```text
→ 不因为扩展名与编码不一致直接拒绝
```

扩展名只负责：

> 最终 Filename 是否属于允许的图标扩展名。

## 3 真实内容才是最终真实性判断【冻结】

必须拒绝：

- HTML 错误页；
- JSON；
- 普通文本；
- 登录页；
- 服务端错误内容；
- 未支持的资源；
- 无法解析的损坏图片。

二进制图像优先使用实际图像解析器/解码器判断。

## 4 MIME 只是辅助【冻结】

```text
Content-Type: application/octet-stream
+
实际为正常 PNG
→ 可接受
```

```text
Content-Type: image/png
+
实际为 HTML
→ 拒绝
```

原则：

> **不只信扩展名，也不把 MIME 当最终真相。**

## 5 统一验证入口【冻结】

以下正式保存入口共用同一套内容真实性规则：

```text
Local Upload
URL Import / Remote Fetch
Remote Candidate Save
Repair Replacement
```

## 6 基础验证链【冻结】

```text
输入资源
↓
Filename 扩展名白名单
↓
文件大小边界
↓
真实内容可解析
↓
SVG 额外安全检查
↓
计算 SHA-256
↓
Save / Publish
```

---

---

# SVG 第一版安全边界

第一版只接受：

> **可正常解析的静态 SVG。**

基础要求：

```text
XML / SVG 可解析
+
根元素为 <svg>
```

## 1 拒绝主动内容【冻结】

至少拒绝：

```text
<script>
事件属性 onload / onclick / onerror / ...
foreignObject
外部网络资源引用
file:// 等本地外部引用
```

## 2 允许正常内部引用【冻结】

允许：

```text
href="#symbol"
url(#gradient)
path
fill
stroke
gradient
symbol
use
```

等静态 SVG 内部结构。

## 3 不自动 Sanitization【冻结】

不采用：

```text
危险 SVG
→ 自动删节点
→ 保存“修过”的版本
```

正式规则：

```text
合法静态 SVG
→ 原样接受

存在不允许内容
→ 直接拒绝
```

---

---

# Thumbnail

## 1 定位【冻结】

Thumbnail 是：

> **Local Icon Object / Candidate 的可再生派生资源。**

不参与 Icon 身份。

## 2 第一版规格【冻结】

```text
输出格式：WebP
最大边：256 px
保持长宽比
不裁切
透明内容保留 Alpha
SVG 先栅格化
```

## 3 动态图【冻结】

例如：

```text
animated.gif
animated.webp
```

正式原图：

```text
保留动画
```

Thumbnail：

```text
静态 WebP
使用初始 / 首帧
```

## 4 Thumbnail 失败【冻结】

Thumbnail 失败：

```text
不改变原图 available 状态
```

流程：

```text
首次失败
↓
自动再生成 1 次
↓
成功 → 结束

仍失败
→ thumbnail_failed Pending
→ Notification
```

---

---

# Rename

## 1 Rename 不改变 Icon ID【冻结】

```text
filename 变化
→ Icon ID 保持
```

最终必须保证：

```text
SQLite icon.filename
=
正式数据卷真实文件名
```

## 2 不增加长期 Rename 状态字段【冻结】

不得因为改名向 `icon` 表增加：

```text
old_filename
pending_filename
rename_status
rename_target
rename_in_progress
```

Rename 是短生命周期资产修改，不是长期对象状态。

## 3 安全改名【冻结】

Rename 复用：

```text
Journal
Manifest
Backup
```

短生命周期安全变更思想。

提交前失败：

```text
→ 恢复旧文件名
→ SQLite 继续旧 filename
```

最终业务提交后：

```text
→ 新 filename 权威
→ 后续只 cleanup
```

---

---

# Stable Icon URL

## 1 稳定身份【冻结】

Stable URL 以：

```text
Icon ID
```

为核心。

Rename 不影响 Stable URL。

## 2 HTTP 行为【冻结】

| Icon 状态 | 对外结果 | HTTP | Cache |
|---|---|---:|---|
| `active + available` | 真实图标 | `200 / 304` | `public, max-age=300` + ETag |
| `active + missing` | Missing Placeholder | `200` | `no-cache` |
| `trashed` | 不提供正常图标 | `404` | 不缓存正常内容 |
| Icon ID 不存在 / Permanent Delete 完成 | 不提供图标 | `404` | 不缓存正常内容 |
| PIR Core Failure | 服务无法可靠判断 / 提供 | `503` | `no-store` |

## 3 ETag【冻结】

正常可用图标：

```text
ETag = 当前 content_hash
```

命中：

```text
If-None-Match
→ 304
```

## 4 Missing【冻结】

```text
status = active
file_status = missing
```

表示：

> 对象仍存在，但正式原文件当前不可用。

因此返回：

```text
200 + Missing Placeholder + no-cache
```

不是 404。

## 5 Trash【冻结】

Trash 保留期内仍可能 Restore，因此统一：

```text
404
```

不使用 `410 Gone`。

## 6 HEAD【冻结】

HEAD 与 GET 共用：

- 状态判断；
- HTTP Status；
- Cache Header；
- ETag。

唯一差异：

```text
HEAD 不返回 Body
```

---

---

# Trash / Restore 生命周期

## 1 生命周期【冻结】

```text
active
↓ Trash
trashed
├─ Restore → active
└─ Permanent Delete
```

不增加：

```text
deleted
pending_delete
restoring
recycled
```

等额外长期状态。

## 2 逻辑 Trash【冻结】

Trash 不移动正式文件。

正式文件仍在：

```text
/app/icons/objects/{bucket}/{filename}
```

Trash 只修改：

```text
status = trashed
trashed_at = 当前 UTC Unix ms
```

Restore：

```text
status = active
trashed_at = NULL
```

Trash / Restore 不进入 Local Icon Publish。

## 3 动态 Retention【冻结】

恢复资格根据：

```text
trashed_at
+
当前 trash_retention_days
```

动态计算。

不额外保存：

```text
expires_at
purge_at
expired status
```

当用户修改 retention：

```text
→ 只唤醒统一 scan_due / Trash Cleaner
```

不另造 settings-specific delete flow。

到期表示：

```text
恢复资格结束
```

不等于：

```text
文件已经完成物理删除
```

---

---

# Permanent Delete

## 1 唯一物理销毁闸门【冻结】

真正删除：

- Icon 原图；
- Thumbnail；
- SQLite Icon Object；

只能通过：

```text
Permanent Delete
```

普通完整性检查、重复检查、整理流程不得绕过该闸门物理销毁正式资产。

## 2 触发来源【冻结】

可以来自：

```text
用户手动永久删除
Trash Cleaner 到期
清空 Trash
```

底层共用：

```text
permanent_delete(icon_id)
```

## 3 Memory Queue【冻结】

批量删除逐对象执行。

Queue 可以存在于内存：

```text
容器崩溃
→ Queue Item 丢失允许
→ 下次重新扫描再入队
```

Queue Item 只是：

> 某次扫描认为“值得尝试处理”。

不是删除承诺。

Worker 真正执行前必须重新检查资格。

## 4 正式开始后进入 Local Publish【冻结】

一旦开始：

```text
permanent_delete
```

则创建：

```text
local_publish_journal
+
Manifest
+
backup
```

从此必须可崩溃恢复。

## 5 删除流程【冻结】

```text
原图 → backup
Thumbnail → backup
↓
SQLite DELETE icon
+
Journal → committed
↓
COMMIT
↓
cleanup backup / manifest / journal
```

## 6 pre-commit 失败【冻结】

SQLite 最终 DELETE 尚未成功：

```text
→ backup 恢复到 live
→ Icon Object 保持 trashed
```

第一次完整失败：

```text
→ 整体额外重试一次
```

第二次仍失败：

```text
→ 停止
→ Notification
```

## 7 committed 后 cleanup 失败【冻结】

如果：

```text
Journal = committed
```

则业务上的删除已经成功。

后续 cleanup 失败：

```text
→ 不恢复 Icon
→ 不恢复 backup 到 live
→ 保留残留清理上下文
```

这类错误语义是：

> 删除后的存储残留清理失败

不是：

> 图标删除失败。

## 8 FileNotFound【冻结】

删除目标本来就不存在：

```text
→ 不算删除失败
```

因为 Permanent Delete 的目标本身就是：

```text
正式文件最终不存在
```

---

---

# 完整性检查与 Missing

## 1 默认读取、显式写入【冻结】

普通检查主要负责：

```text
发现事实
→ 更新事实状态 / Pending
→ 不擅自修改正式资产
```

## 2 icon_missing【冻结】

如果 SQLite Icon Object 存在，但正式原图丢失：

```text
file_status = missing
```

系统不自动：

- 从 source_url 下载；
- 用其他 Candidate 覆盖；
- 创建新 Icon 代替；
- 删除对象；
- 移入 Trash。

而是：

```text
icon_missing
→ Pending
+
Notification
```

等待用户选择。

---

---

# Pending Center

## 1 职责【冻结】

Pending 回答：

> **现在还有什么问题没有解决？**

进入 Pending 的问题必须：

```text
当前仍存在
+
后续仍有处理动作
```

Pending 不是历史日志。

## 2 与 Notification 的边界【冻结】

```text
Pending
= 当前未解决问题

Notification
= 已发生历史事件
```

Pending 不默认伴随 Notification。

是否通知由 `kind` 决定。

## 3 `pending_issue`【阶段性冻结】

```text
pending_issue
────────────────────────
id
kind
issue_key
context
attempt_count
last_error
created_at
last_attempt_at
```

第一版 `kind`：

```text
thumbnail_failed
icon_missing
unknown_file
```

约束方向：

```text
id
→ INTEGER PRIMARY KEY AUTOINCREMENT

UNIQUE(kind, issue_key)
```

不保存：

```text
actions
handler
resolved
archived
priority
```

动作由业务层按：

```text
kind + 当前状态
```

动态生成。

## 4 issue_key【冻结】

```text
thumbnail_failed
→ icon_id

icon_missing
→ icon_id

unknown_file
→ 相对 /app/icons/objects/ 的路径
```

unknown_file 路径：

- 保留真实大小写；
- 使用 `/`；
- 不以 `/` 开头；
- 不允许 `..`。

## 5 context【冻结】

```text
TEXT NULL
推荐 JSON
```

只保存：

> 无法从正式业务数据重新推导、但处理问题确实需要的上下文。

约 16 KiB 是业务边界，不做 SQLite 字符串长度 CHECK。

## 6 thumbnail_failed【冻结】

```text
生成失败
↓
自动再生成 1 次
↓
仍失败
→ Pending + Notification
```

人工动作：

```text
重新生成缩略图
```

成功：

```text
DELETE Pending
```

失败：

```text
保留 Pending
+
更新 attempt_count / last_error / last_attempt_at
```

## 7 icon_missing【冻结】

发现：

```text
→ Pending + Notification
```

人工动作：

1. 从原来源恢复（如果存在可用来源）；
2. 重新上传文件替换；
3. 重新 Search，选择 Candidate 修复；
4. 移入 Trash。

前三类恢复动作目标：

> **修复原 Icon Object，而不是创建新对象替代。**

恢复成功：

```text
原 Icon ID 保持
file_status = available
Pending 自动关闭
```

## 8 unknown_file【冻结】

正式对象目录发现 SQLite 无法解释的文件：

```text
→ Pending only
→ 不产生 Notification
```

系统不自动：

- 导入；
- 删除；
- 移动；
- 关联；
- Rename。

人工动作：

```text
导入为新的 Local Icon Object
或
删除未知文件
```

第一版不提供永久 Ignore。

## 9 Pending 关闭规则【冻结】

处理成功：

```text
→ DELETE Pending
```

不保留：

```text
resolved
archived
```

处理失败：

```text
→ Pending 保留
→ 更新失败信息
```

用户可以手动移除。

但：

```text
手动移除
≠ 问题解决
≠ 永久忽略
```

以后再次发现：

```text
→ 重新报告
→ 重新创建 Pending
```

---

---

# Notification Center

## 1 职责【冻结】

Notification 回答：

> **发生过什么？**

它是历史事件快照，不负责维持当前问题状态。

## 2 `notification`【冻结主体】

```text
notification
────────────────────────
id
category
event_type
result_code
context
technical_detail
is_read
created_at
```

方向：

```text
id
→ INTEGER PRIMARY KEY
→ no AUTOINCREMENT

created_at
→ UTC Unix ms

is_read
→ 0 / 1

context
→ JSON text
→ NOT NULL

technical_detail
→ nullable
```

`category / event_type / result_code`：

- 单字段合法值可由 SQLite CHECK；
- 跨字段合法组合由业务层维护。

## 3 Notification 写入模型【冻结】

```text
业务结果
↓
Notification Snapshot
↓
有限 Queue Pool
↓
Single Writer
↓
SQLite
↓
Retention 清理
```

使用轻量：

- 有限 Queue；
- 环形顺序；
- 通知式唤醒；
- Single Writer；
- `retry_once`；
- Application Log 兜底。

不建设企业级消息系统。

## 4 Notification 失败不得拖死核心业务【冻结】

Notification 写入失败：

```text
→ 不回滚已经成功的核心业务
```

本身可以重试一次。

仍失败：

```text
→ Application Log
```

---

---

# Search 输入模型

## 1 唯一 Search Core【冻结】

Management UI、Advanced Search、Browser Extension：

```text
共用同一个 PIR Search
```

不维护三套 Search Engine。

`input_origin`：

```text
simple_search
advanced_search
browser_extension
```

只表示输入来源，不直接作为相关性分值。

## 2 Simple Search【冻结】

输入：

```text
raw_input
```

然后：

```text
Normalizer
→ Canonical Search Context
```

Normalizer 只做确定或高把握：

- 清洗；
- Domain 识别；
- 明显名称提取；
- 关键词拆分；
- 确定性转换。

例如：

```text
https://www.github.com/
→ domain = github.com
→ name ≈ github
```

允许。

但禁止自动扩展：

```text
developer
git
repository
code hosting
```

等由系统想象出来的语义。

## 3 Advanced Search【冻结】

第一版核心字段：

```text
name
domain
keywords
description
```

用户填写什么就用什么。

空字段不参与 Search。

Advanced Search 只是结构化输入，不是第二套搜索引擎。

## 4 Browser Extension 输入【冻结】

插件拥有网页事实，可提交：

```text
url
domain
title
description
name
keywords
icon_hints
```

已经明确知道字段含义时：

```text
→ 直接结构化提交
```

不让 PIR 重复猜测。

## 5 原始事实不可破坏【冻结】

例如：

```text
docs.github.com
```

可以派生：

```text
full_host = docs.github.com
base_domain = github.com
```

但不能覆盖丢失原始 Host。

---

---

# Local Search

## 1 数据来源【冻结】

Local Search 只查询：

```text
已经正式保存的 Local Icon Object
```

从 SQLite 获取。

本地来源筛选：

- 使用 icon.source_id 过滤正式图标；
- Source.name 从 Source Identity Registry 读取，不从 source_url 推断；
- 来源身份即使没有当前 Provider Configuration，只要仍被正式图标引用，仍保留名称与筛选能力；
- 移除配置不会使已保存图标变成未分类，也不会将其改归 Upload。

## 2 匹配方向【冻结方向】

Local Search 使用：

```text
Structured Match
+
FTS5 / BM25
+
DisMax-like strongest-evidence-first
```

方向。

不冻结固定字段百分比权重。

## 3 高置信证据【冻结】

例如：

```text
filename exact
Domain exact
```

都可以是高置信证据。

不是：

```text
filename 永远绝对高于 domain
```

## 4 Hash 不参与普通 Search 身份排序【冻结】

Hash 用于内容事实，不承担普通文本/语义检索主职责。

---

---

# Remote Source 与 Provider 总模型

## 1 Source Type 与 Search 分类【冻结】

Source Registry 的正式来源类型：

```text
Upload
Git
API
Resolver
```

远端 Search 只调用具有有效 Provider Configuration 且 enabled 的：

```text
Remote Search Source
├─ Git Source
├─ API-backed Icon Library Source
└─ URL Resolver Source
```

另外存在：

```text
Browser Extension Discovery
├─ Browser Native favicon
└─ Page explicit icon / manifest
   → icon_hints
```

Browser Discovery 是网页上下文与资源发现入口，不是独立 Source Type。最终正式来源由用户采用的具体候选决定。

Source 可利用的辅助结构：

```text
Catalog
Metadata
Manifest
```

它们默认不是独立 Source Type。

## 2 Source Identity / Provider Configuration【冻结】

Source Identity Registry 的逻辑主体：

```text
Source Identity
├─ source_id
├─ name
├─ source_type
├─ provider_type?
├─ identity_key
├─ identity_locator
└─ builtin
```

Provider Configuration 的逻辑主体：

```text
Provider Configuration
├─ source_id
├─ enabled
└─ config / config_ref
```

上述为逻辑职责模型，不强制拆成两张物理表。实际 SQL 列名与表结构属于实现阶段，但不得把来源身份与可删除运行配置继续混为一个生命周期。

统一规则：

- Source.name 是可编辑显示名称，不参与身份匹配；
- source_id 一经创建即稳定，不随改名、禁用、配置移除或重新添加而变化；
- identity_key 由 Provider 声明的规范化不可变身份字段构成，并在 Registry 中唯一；
- identity_locator 保留指向具体来源的身份定位信息；
- Upload 的 provider_type 为空，不需要 Provider Configuration；
- Git / API / Resolver 通过对应 Provider 执行 Search / Browse / Fetch。

Provider 身份键遵循以下来源语义：

- Git：规范化 repository_url + branch/ref；search_dirs 是可变搜索范围，不参与身份键；
- API：Provider 声明的稳定服务 / Catalog 身份；固定单一 Catalog 的 Provider 可使用其稳定 Provider 身份；
- Resolver：规范化 Resolver 端点作为来源定位身份；不得将既有 Source ID 静默改指向另一个解析服务。

相同 identity_key 重新添加时，恢复原 Source ID 和原 Source.name，再建立新的运行配置；不同 identity_key 创建新的 Source ID。更改来源名称不改变身份。

Provider 自己负责：

- 运行配置字段；
- 配置校验与读取；
- Retrieval；
- 外部响应解析；
- 转换 PIR Raw Result。

未来 Provider 配置复杂时：

```text
config_ref
→ 独立 Provider Config Table
```

Source Identity 主体不堆叠 Provider 私有运行字段。

## 3 不建设万能 Provider 配置平台【冻结】

第一版不提供：

- 任意 headers；
- 任意 POST body；
- 任意 JSONPath；
- 用户 JS 脚本；
- OAuth 工作流；
- GraphQL 通用适配；
- 多步骤 API 编排。

---

---

# Provider 如何使用 Search Context

Canonical Search Context 是 PIR 内部统一工作材料。

不同 Provider：

> **只消费自己现实能够利用、且对检索有意义的信息。**

## 1 Git【冻结】

普通 Git 主要利用：

```text
normalized name
keywords
filename
path
Catalog / Metadata 中明确存在的字段
```

没必要强行使用：

```text
完整网页 description
所有 icon_hints
完整 URL
```

## 2 API-backed Icon Library【冻结】

如果 API 原生支持：

```text
keyword
domain
title
alias
category
```

可以充分使用。

不人为压缩，也不要求所有 Provider 字段一致。

## 3 URL Icon Resolver【冻结】

Resolver 根据接口能力选择：

```text
domain
或
完整 URL
```

明显无法被公网 Resolver 访问/识别的 LAN URL：

```text
→ 不为了“上下文完整”无意义发送
```

第一版不建设：

- 端口猜服务；
- URL 路径猜产品；
- Web App Fingerprinting；
- AI 服务识别。

不建立额外的全局“第三方字段投影策略层”。

---

---

# Git Source

## 1 第一版平台范围【冻结】

```text
GitHub
→ 第一版必须支持
```

GitLab / Gitea：

```text
→ 如果可以低成本复用，可追加
→ 不作为第一版完成阻塞条件
```

其他平台不正式保证。

## 2 Repository 边界【冻结继承】

第一版继续只支持：

```text
Public HTTPS Git Repository
```

不加入：

- Private Repository Token；
- SSH Key；
- SCP Git URL；
- Credential 生命周期。

## 3 Git Source 不是 Mirror / Sync【冻结】

Git Source 只是：

> **实时可查询的远端发现来源。**

不建立：

- 本地仓库镜像；
- 自动同步；
- Remote Revision 对账；
- Ignore / Conflict；
- Sync Record；
- 长期 Source Cache / Index。

一次 Search 内已经读取：

```text
Tree / Catalog / Metadata
```

可以复用。

Search 结束后不升级为需要维护一致性的持久缓存。

## 4 Search 先定位，不先下载【冻结】

```text
Repository Tree / Catalog
↓
filename / path / locator
↓
Raw Result
```

不会对所有 Raw Result 提前下载原文件。

完整原文件只在 Candidate Materialization 需要时 Fetch。

## 5 Structured Reader【冻结】

优先级：

```text
Source-specific Mapping
↓
Generic Field Dictionary
↓
filename / path fallback
```

Source-specific Mapping：

- 只用于已知结构的预置 Source；
- 小型；
- 可测试；
- 不形成独立 Search Engine。

Generic Field Dictionary 可以保守识别：

```text
name / title / label
url / path / file / filename / source / source_url
alias / aliases
tag / tags / keyword / keywords / category / categories
format / extension / base
variant / variants / light / dark
```

但必须：

```text
先确认当前结构记录确实对应一个图标
↓
再读取已知字段
```

禁止全局扫 `name / url` 后凭字段名猜语义。

## 6 创建、身份匹配与编辑边界【冻结】

Add Git Source：

```text
识别并规范化仓库
↓
识别默认分支
↓
读取根目录一级子目录
↓
用户选择 search_dirs
↓
形成 Git identity_key
↓
查询 Source Registry
↓
相同身份 → 恢复原 Source ID
不同身份 → 创建新 Source ID
```

Git 身份沿用现有不可变规则：

```text
repository_url + branch / ref
```

`search_dirs`：

- 可以增加或移除；
- 第一版仍限根目录一级子目录；
- 属于可变搜索范围，不参与 identity_key；
- 影响未来 Search；
- 不影响已经保存的 Local Icon。

核心身份字段不可原地改为另一个来源：

```text
repository_url
branch / ref
source_type
provider identity
```

需要更换仓库或 branch/ref 时，建立新的 Source Identity；旧身份保留，已有图标继续引用旧 Source ID。移除旧配置不销毁旧身份。

## 7 builtin 与来源配置移除【冻结】

Upload：

```text
builtin = true
固定 source_id
不可删除
不可禁用
无 Provider Configuration
```

现有内置 Git / API / Resolver：

```text
builtin = true
Source Identity 保留
沿用现有不可删除约束
可按既有规则 enabled / disabled
```

普通用户配置的远端来源：

```text
builtin = false
允许移除 Provider Configuration
Source Identity 不删除
```

禁用：

```text
= 保留运行配置，但暂时不参加 Search / Browse
```

移除配置：

```text
= 删除该来源的运行配置
= 保留 Source Identity、Source ID、名称和身份定位
= 不再参加 Search / Browse
```

重新添加相同来源时，按 identity_key 恢复原 Source ID；不同身份创建新 Source ID。来源名称保留，改名通过独立操作完成。

---

---

# API-backed Icon Library Source

## 1 正式定位【冻结】

API-backed Icon Library 属于：

```text
Remote Search Source
```

与 Git Source 业务地位相同，只是访问方式不同。

## 2 结果数量【冻结】

结果数量规则不是：

```text
API 必须单结果
```

正确规则：

```text
Provider 支持几个合理结果
→ 就可以转换为几个 Raw Result
```

天然只能返回单个解析结果的 Resolver 可以使用 Result / No Result 语义。

## 3 第一版不开放任意自定义 Search API【冻结】

第一版只实现 PIR 内置专用 Provider。

用户不能任意填写：

```text
Search Endpoint
+
自定义字段映射
+
任意响应解析规则
```

未来只有真实 Provider 形成稳定共同格式后，才重新考虑 Simple REST Profile。

---

---

# 第一版 API Provider

第一版正式固定：

```text
1. Iconify
2. Grida Icons
3. Open Icon
```

不为了凑“3～4 个”继续加入第四个来源。

## 1 Iconify【冻结】

API Base：

```text
https://api.iconify.design
```

Search：

```http
GET /search
```

典型：

```text
/search?query=github
```

核心参数：

```text
query
limit
start
prefix
prefixes
category
```

核心响应：

```text
icons[]
total
limit
start
collections
```

Icon 引用：

```text
{prefix}:{name}
```

SVG：

```text
/{prefix}/{name}.svg
```

可选图标数据接口：

```text
/{prefix}.json?icons={icons}
```

第一版推荐最简主线：

```text
Search
→ prefix:name
→ SVG URL
→ Raw Result
→ Materialization
```

默认使用官方公共 API，不增加自建实例配置。

注意：

> Iconify 聚合多套 Icon Set，图标许可证以各上游集合为准，不视为统一许可。

接入资料：

- `https://iconify.design/docs/api/search.html`
- `https://iconify.design/docs/api/`
- `https://iconify.design/docs/api/svg.html`
- `https://iconify.design/docs/api/icon-data.html`
- `https://github.com/iconify/api`

## 2 Grida Icons【冻结】

API Base：

```text
https://icons.grida.co
```

Search：

```http
GET /api/search
```

典型：

```text
/api/search?q=github
```

当前参数：

```text
q
vendor
limit
offset
```

搜索主要使用：

```text
name
tags
```

其他接口：

```text
GET /api
GET /api/logos
GET /api/vendors
```

SVG：

```text
/dist/{vendor}/{file}
```

Metadata 可以包含：

```text
name
file
properties
description
tags
```

当前定位：

```text
free
public
zero-auth
REST API
```

第一版不增加账号或 Token。

上游 Icon Set 许可证继续各自有效。

接入资料：

- `https://github.com/gridaco/icons`
- `https://icons.grida.co`
- `https://icons.grida.co/docs`
- `https://icons.grida.co/llms.txt`

## 3 Open Icon【冻结】

API Base：

```text
https://api.open-icon.org
```

GET Search：

```http
GET /v1/icons
```

典型：

```text
/v1/icons?query=github&page=1&perPage=24
```

参数：

```text
query
category
page
perPage
```

POST Search：

```http
POST /v1/icons/search
```

第一版优先 GET。

Detail：

```text
GET /v1/icons/:name
```

SVG / PNG：

```text
GET /v1/icons/:name.svg
GET /v1/icons/:name.png
```

第一版优先把 SVG 作为 Remote Candidate 原始资源。

Catalog：

```text
GET /v1/catalog
GET /v1/categories
GET /v1/packages
```

`/v1/catalog?include=entries` 可获取完整条目。

当前公开文档没有要求 API Key / OAuth。

接入资料：

- `https://open-icon.org/api/`
- `https://api.open-icon.org`
- `https://open-icon.org/icons/`

---

---

# Source Browse

## 1 只适用于可枚举 Provider【冻结】

“直接浏览 Source”不是 Source 的通用能力。

只有 Provider 本身具有：

```text
Tree
List
Catalog
Browse API
```

等可枚举数据能力时，Management UI 才能提供直接 Browse。

典型：

```text
Git Repository
→ Tree
→ Browse
```

## 2 Query-only API【冻结】

如果：

```text
必须先有 query
→ 才能返回 Search Result
```

则：

```text
没有 query
→ 没有可浏览结果
```

不要求凭空展示。

## 3 URL Resolver【冻结】

没有：

```text
URL / Domain
```

Resolver 根本没有输入。

因此不存在无条件 Browse 语义。

## 4 不建设复杂 Capability 系统【冻结】

第一版只根据 Provider 实际实现能力提供 UI 入口。

不为此提前建设复杂 capability matrix。

---

---

# Browser Extension 页面图标发现

## 1 第一层：Browser Native【冻结】

Browser Extension 优先使用浏览器已经解析好的 favicon。

浏览器已经提供有效 favicon：

```text
→ 直接作为 icon_hint
```

不再次：

- 扫 DOM；
- 扫 Manifest；
- 猜 `/favicon.ico`；
- 自己选择“更优 favicon”。

## 2 第二层：页面显式声明兜底【冻结】

只有 Browser Native 结果不可用时，读取页面明确声明：

```text
<link rel="icon">
<link rel="apple-touch-icon">
其他明确 icon link
<link rel="manifest">
```

如果页面明确有 Manifest：

```text
→ 读取 manifest
→ 读取其明确 icons[]
```

没有 `<link rel="manifest">`：

```text
→ 当作没有
```

不猜：

```text
/manifest.json
/manifest.webmanifest
/site.webmanifest
```

## 3 不变成爬虫【冻结】

第一版不：

- 递归扫描页面资源；
- 扫网站目录；
- 遍历任意图片；
- 猜大量 favicon 路径；
- 爬整个站点。

## 4 多个 Icon Hint【冻结】

多个 Hint：

```text
→ 全部提交 PIR
```

插件只做确定性处理：

```text
relative URL → absolute URL
完全相同 URL → 去重
保留 rel / sizes / type 等页面事实
```

不做复杂“最佳图标”算法。

---

---

# URL Icon Resolver

## 1 定位【冻结】

URL Icon Resolver 是 PIR Search 侧能力：

```text
URL / Domain
↓
Resolver
↓
actual icon locator / No Result
```

它不是 Browser Extension 自己的 favicon 发现流程。

## 2 执行条件【冻结】

只有 Canonical Search Context 中存在：

```text
可供该 Resolver 使用的 URL / Domain
```

才执行。

没有输入：

```text
→ 不执行
→ 不产生结果
```

## 3 Result 进入正常 Candidate 主链【冻结】

Resolver 一旦解析出真实远端图标 locator：

```text
→ Remote Raw Result
→ Hard Filter
→ Soft Evaluation
→ Candidate Metadata List
```

不建立：

- Resolver Candidate；
- Resolver Candidate Group；
- Resolver UI；
- Resolver 专属保存流程。

## 4 未来自定义 Resolver【冻结方向】

未来如果开放用户添加 Resolver，只考虑轻量模板模式。

概念允许：

```text
name
endpoint_template
input_mode = url | domain
response_type
```

可支持：

1. 直接图片响应；
2. HTTP Redirect 到图片；
3. 简单 JSON 中某个图标 URL 字段。

明确不做：

- 任意脚本；
- OAuth；
- 任意 Header 编排；
- GraphQL；
- 复杂 JSONPath；
- 多阶段工作流。

具体字段 Schema 留到真正实现时再冻结。

---

---

# Remote Fetch 安全

## 1 后端负责 Fetch【冻结】

Browser Extension 不直接下载 Remote Candidate。

Remote Fetch 由 PIR 后端统一执行。

## 2 基础安全链【冻结】

继续保留：

```text
仅 HTTP / HTTPS
流式下载
大小限制
连接 / 下载超时
有限 Redirect
DNS Rebinding 防护
每次 Redirect 重新检查目标
失败不留下半成品
完成后统一真实内容校验
```

第一版基础参数沿当前设计：

```text
最大文件大小：10 MB
超时：15 秒
最大 Redirect：5 次
```

这些数值如实际库实现需要拆分连接/读取超时，可以在实现层细化，但不得削弱上述安全边界。

## 3 普通 LAN【冻结】

用户明确输入的 URL：

```text
http://192.168.1.20/icon.png
```

可以访问普通 LAN。

用户明确配置的 Source 也可以访问普通 LAN。

## 4 Browser Extension 自动 Hint 的 LAN 边界【冻结】

自动发现的页面 Icon Hint：

只有：

```text
当前页面本身属于 LAN
+
目标与当前页面具有合理关联
```

才允许 PIR Fetch 对应普通 LAN 图标。

公网页面不能借 Icon Hint 驱动 PIR 任意访问无关内网。

## 5 特殊危险地址继续禁止【冻结】

普通 LAN 放行不等于开放：

- Loopback；
- Link-local；
- Multicast；
- Unspecified；
- 明确保留地址；
- 云 Metadata 等敏感目标。

Redirect 每跳重新执行同一安全判断。

---

---

# Search Retrieval 与 Hard Filter

## 1 并行调度【冻结】

一次 Search：

```text
Local Search
+
所有 enabled Remote Source
+
满足输入条件的 URL Resolver
```

并行执行。

存在整体：

```text
Search Deadline
```

达到 Deadline：

```text
→ 停止等待未完成来源
→ 使用已取得结果继续
```

单一 Source：

- timeout；
- connection failed；
- temporary unavailable；

正常 UI：

```text
→ 静默降级
```

内部日志可以记录。

只有 PIR Search 整体无法执行时，才返回通用 Search 错误。

## 2 Raw Result 与 Candidate 分离【冻结】

```text
Retrieval
→ Raw Result
→ Hard Filter
→ Soft Evaluation
→ Candidate Metadata List
```

Source Search 不直接生成最终 UI Candidate。

## 3 第一版 Hard Filter 四条【冻结】

```text
① 是否属于受支持图标资源？
   否 → Filter

② 是否有可靠后续 Fetch locator？
   否 → Filter

③ 是否与同一 Source 内已有 Raw Result
   明确指向完全相同资源？
   是 → 来源内去重

④ 如果是 Local：
   当前 Icon Object / File 是否明确不可用？
   是 → Filter
```

Hard Filter 不负责：

- 名称相关性；
- Domain 相关性；
- Source 官方程度；
- Variant 优先级；
- 格式偏好；
- 跨 Source 去重；
- Local / Remote 谁优先。

Search 阶段：

```text
不逐个下载完整原图验证
```

只需要确认以后知道如何 Fetch。

---

---

# Soft Evaluation

Soft Evaluation 是：

> **根据 Search Input 与 Result 双方实际可比较的可靠信息做轻量相关性判断。**

不是要求实现一个精确全局评分器。

## 1 信息少就少判断【冻结】

例如：

```text
input = github.com
```

只能可靠使用：

```text
domain
name
```

等少量事实。

不能为了“更聪明”主动发明：

```text
developer
git
repository
code hosting
```

再强化匹配。

## 2 信息丰富时允许多信号【冻结】

Browser Extension 可能有：

```text
name
domain
keywords
description
title
```

Candidate / Raw Result 也可能有：

```text
name
aliases
tags
categories
description
domain
```

只有双方语义对应的字段才参与。

## 3 Local 与 Remote 不设固有优先级【冻结】

Local 与 Remote：

```text
同类可靠信号
→ 等价参与相关性判断
```

不因为：

```text
Local
或
Remote
```

身份本身给予固定优先级。

## 4 允许结果行为【冻结】

```text
明显无关
→ 排除

明显更相关
→ 排前

无法充分判断
→ 保守保留
```

具体评分公式、权重、阈值属于实现参数。

---

---

# Candidate Metadata List

## 1 逻辑列表与昂贵物化分离【冻结】

经过 Soft Evaluation 后形成：

```text
Unified Candidate Metadata List
```

这里保存候选逻辑顺序和后端 Resolve 信息。

不意味着所有 Remote Candidate 原图已经下载。

## 2 不设固定业务结果上限【冻结】

只要仍是合理候选：

```text
→ 可以保留
```

不因为 UI 一页 10 个，就把 Search 总结果强制截成 10 个。

排序不等于截断。

## 3 跨 Source 不做硬合并【冻结】

不同 Source 的结果即使：

- 名称相同；
- URL 相似；
- 内容可能相同；
- 视觉高度相似；

仍保持独立 Candidate。

用户最终选择。

## 4 Local / Remote 是属性，不是分区【冻结】

统一排序可能是：

```text
1. Remote A
2. Local B
3. Remote C
4. Local D
```

UI 不重新分成：

```text
Local Section
Remote Section
```

Candidate 内部保留：

```text
origin = local | remote
```

用于后端 Resolve 与前端行为判断。卡片不额外展示 Local / Remote 文字标签；Local Candidate 沿用既有“已保存”小标识。

---

---

# Candidate Materialization

## 1 何时物化【冻结】

Remote Raw Result 初期只需要轻量 locator / metadata。

当 UI 实际需要展示某一段 Candidate：

```text
→ PIR Materialize 当前展示范围
```

物化包括：

```text
Remote Fetch
↓
真实内容校验
↓
SVG 安全校验
↓
Temporary Original
↓
Thumbnail
↓
format / width / height / file_size
```

## 2 Temporary Original【冻结】

Temporary Original：

- 不是正式 Icon Object；
- 不要求长期持久化；
- 与 Candidate 生命周期绑定。

底层可以是：

```text
RAM
temp file
tmpfs
RAM + temp file
```

属于实现选择。

## 3 前端投影【冻结】

Candidate 交互数据必须包含：

```text
candidate_id
thumbnail
display_name
source_name
origin
```

其中：

- `candidate_id` 是前端内部持有并提交的临时选择凭证，不向用户展示；
- `thumbnail` 用于图标预览；
- `display_name` 是完整建议文件名，包含扩展名；
- `source_name` 是 PIR 后端提供的真实来源显示名称；
- `origin` 供前端区分 Local / Remote 行为，不作为额外来源标签；
- 不向前端提供 source_id、icon_id 或 fetch_locator。

Candidate 卡片默认只显示三项：图标预览、完整文件名、来源名称。格式、尺寸、文件大小不作为卡片常驻信息；既有详情按需展示规则保持。

来源名称由后端根据候选实际来源上下文投影，不由前端从 URL / 主机名 / 文件名推断。

Local Candidate：

```text
→ 复用正式 Local Asset / Thumbnail
→ source_name 通过正式 icon.source_id 查询
```

Remote Candidate：

```text
→ 读取候选实际 Source Identity 的当前 name
```

## 4 Initialization Response 与 Materialization【修订后最终规则】

Browser Extension 初始化仍可以返回三组：

```text
Initialization Response
├─ candidate_data
├─ homepage_data
└─ filename_preflight
```

但：

> `candidate_data` 不代表“整条逻辑 Candidate List 已经全部完成 Remote Fetch”。

正确理解：

```text
Search
→ Candidate Metadata List
→ 初始化时只物化 UI 当前马上需要展示的第一页 / 当前批次
→ candidate_data 返回当前可展示 Candidate + 后续分页所需临时引用信息
```

具体分页 cursor / page token 字段属于实现参数。

因此禁止再把初始化模型理解为：

```text
所有 Remote Candidate
→ Search 完成时全部下载
→ 全部直接返回 icon
```

---

---

# Candidate 分页、加载与补位

## 1 Browser Extension【冻结】

第一版：

```text
每页最多 10 个 Candidate
```

进入某页：

```text
→ Materialize 该页所需 Candidate
```

已经物化过的 Candidate：

```text
→ 当前 Candidate Group 生命周期内复用
```

## 2 Management UI【冻结】

Management UI 不受“10 个/页”限制。

可以：

- Grid；
- Continuous Loading；
- Lazy Loading；
- “查看更多”。

仍遵守：

```text
需要哪一批
→ Materialize 哪一批
```

具体 batch 数是实现参数。

## 3 物化失败【冻结】

如果 Remote Candidate：

- 404；
- Fetch 失败；
- 实际返回 HTML / JSON / 文本；
- 超过大小限制；
- 不支持的图片；
- SVG 不安全；
- 文件损坏；

则：

```text
→ 当前 Result 静默淘汰
```

UI 不展示失败卡。

## 4 自动补位【冻结】

例如当前页目标 10 个：

```text
第 3 个 Materialization 失败
↓
跳过
↓
继续物化后续排名
↓
尝试补满 10 个
```

直到：

```text
达到目标
或
Candidate List 耗尽
```

耗尽后不足：

```text
→ 有多少返回多少
```

不得为了凑数降低 Hard Filter。

## 5 不进 Pending / Notification【冻结】

Remote Candidate 物化失败发生在：

> 尚未形成正式 Local Icon Object 的临时阶段。

因此：

```text
→ 不进 Pending
→ 不进 Notification
```

可以进入内部日志 / Search Diagnostic。

轻量 Retry 属于实现参数，不形成业务 Retry State。

---

---

# Candidate 选择与正式保存

## 1 Local Candidate【冻结】

用户选中 Local Candidate：

```text
candidate_id
↓
Resolve
↓
existing icon_id
```

不创建新 Icon Object。

## 2 Remote Candidate【冻结】

用户能够最终选择的 Remote Candidate，已经是成功 Materialize 的 Candidate。

因此正式保存：

```text
candidate_id
↓
Resolve
↓
Candidate Temporary Original
↓
Final Save Validation
↓
Local Icon Publish
↓
Local Icon Object
```

## 3 禁止保存时再次 Remote Fetch【修订后最终规则】

Candidate Materialization 阶段已经取得完整原文件后：

```text
最终保存不得再次回 Remote Source 下载同一资源
```

这样避免：

- 重复带宽；
- 第二次远端故障；
- 预览内容与最终保存内容变化；
- 无意义等待。

如果 Candidate 尚未成功 Materialize：

```text
→ 不能作为可确认保存的 Remote Candidate
```

应先完成 Materialization，而不是另造“Save-time Fetch”路径。

## 4 临时资源释放【冻结】

Candidate Group：

- Complete；
- Cancel；
- Superseded；
- Timeout；

后：

```text
未保存 Temporary Original
+
临时 Thumbnail
+
临时 Metadata
→ 清理
```

正式保存成功后，该 Remote Asset 已升级进入正式 Local Icon Object 生命周期。

---

---

# Browser Extension 第一版支持范围

## 1 浏览器【冻结】

第一版正式支持：

```text
Google Chrome
Microsoft Edge
```

共用：

```text
Chromium
+
Manifest V3
```

Firefox / Safari：

```text
→ 第一版不正式支持
→ 后续按真实需求评估
```

不自动承诺所有 Chromium 浏览器。

## 2 Shared Core / Chromium Adapter【冻结】

```text
Browser Extension
├─ Shared Core
│  ├─ PIR Communication
│  ├─ Candidate / Bookmark Logic
│  ├─ Data Model
│  ├─ UI / Form State
│  └─ 通用字段标准化
│
└─ Chromium Adapter
   ├─ Tabs
   ├─ Favicon
   ├─ activeTab
   ├─ scripting
   ├─ Permissions
   ├─ Manifest V3
   └─ runtime / messaging
```

不提前建设万能跨浏览器兼容层。

---

---

# Browser Extension API 职责

Browser Extension 第一版只需要：

```text
提交 Page Context
获取当前 Candidate
请求下一页 / 当前批 Candidate Materialization
获取 Homepage 当前 Groups / Match facts
提交最终 Bookmark + Overrides
```

Browser Extension 不拥有：

- Icon 批量删除；
- Source 删除管理；
- 系统设置写权限；
- SQLite 管理；
- Server 文件系统访问；
- Remote Fetch；
- Local Publish。

第一版不建设复杂：

```text
role
scope matrix
OAuth
Access Token / Refresh Token
配对码
复杂设备授权
```

Browser Extension API surface 固定为完成快速 Bookmark 流程所需的最小集合。

## 1 第一版连接与认证【冻结】

第一版 Browser Extension 设置只需要：

```text
PIR / Homepage Adapter 管理地址
认证密码
```

认证配置归属于：

```text
PIR
└─ Extensions
   └─ Homepage Adapter
      └─ Browser Extension Access
```

不属于 PIR Global Settings。

这里冻结的是第一版产品边界：

> **使用简单认证密码 + 固定 API 权限边界，不再额外设计独立 Extension Token / OAuth / 多 Scope 权限模型。**

密码具体怎样存储、请求头/会话怎样承载、HTTPS 部署细节属于安全实现层，但不得改变上述产品语义。

---

---

# Browser Extension Initialization

## 1 三组返回【冻结】

```text
Initialization Response
├─ candidate_data
├─ homepage_data
└─ filename_preflight
```

三者职责独立。

## 2 candidate_data【修订后最终规则】

`candidate_data` 服务 Candidate 展示和分页。

初始化时：

```text
→ 只返回当前已成功 Materialize、马上要展示的 Candidate
→ 以及继续加载所需的临时分页/组引用信息
```

单条 Candidate 展示数据以：

```text
candidate_id
display_name
thumbnail
format
width?
height?
file_size?
origin
```

为当前主模型。

Remote Candidate 不使用：

```text
candidate_id
display_name
icon
origin
```

作为最终 Remote Candidate 契约。

具体分页字段名属于实现层。

## 3 homepage_data【冻结】

用于：

- 当前 Homepage Groups；
- 当前 URL / Bookmark Match；
- Bookmark 表单确定性预检。

概念：

```text
homepage_data
├─ homepage_groups
├─ bookmark_matches
└─ 当前页面相关的 Homepage 事实
```

## 4 filename_preflight【冻结】

只提供：

```text
与本次上下文相关的 occupied filenames
```

不返回全库，也不返回 Icon ID。

---

---

# Browser Extension 最终提交

最终顶层：

```text
Submit Request
├─ bookmark
└─ overrides
```

## 1 bookmark【冻结】

表示：

> **用户最终希望写入 Homepage 的完整 Bookmark 配置。**

核心：

```text
bookmark
├─ group
├─ name
├─ href
├─ icon
├─ description?
└─ Homepage Bookmark 其他当前支持字段
```

提交给 PIR 时：

```text
bookmark.icon = candidate_id
```

不再额外提交独立：

```text
candidate_id
candidate_selection.candidate_id
```

## 2 overrides【冻结】

只表达：

> Bookmark Schema 自己无法表达、但 PIR 保存图标时需要额外执行的用户意图。

正常：

```text
overrides = {}
```

### Rename

只有用户明确修改 Candidate Filename：

```text
overrides.filename = 最终 Filename
```

没改：

```text
字段不存在
```

不提交：

```text
renamed = true
```

### Force Overwrite

只有用户明确选择：

```text
overrides.force_overwrite = true
```

正常情况下字段不存在。

Browser Extension 不提交：

```text
overwrite_target_icon_id
```

PIR 根据：

```text
最终 filename + 当前 SQLite
```

决定覆盖对象。

---

---

# Browser Extension → PIR → Homepage 最终主链

```text
用户打开插件
↓
Browser Native 取得 URL / Title / Favicon
↓
必要时 DOM / Manifest 轻量兜底
↓
Page Context → PIR
↓
Canonical Search Context
↓
Search
↓
Candidate Metadata List
↓
Materialize 第一页
↓
Initialization Response
├─ candidate_data
├─ homepage_data
└─ filename_preflight
↓
用户浏览 / 翻页
↓
按页继续 Materialize Candidate
↓
用户确认 Bookmark / Candidate / overrides
↓
Submit Request
↓
基础结构 + candidate_id 有效
↓
最终 Filename
├─ overrides.filename
└─ Candidate 原 Filename
↓
Filename normalization
↓
Authoritative Filename Validation
↓
冲突 / force_overwrite 校验
↓
Candidate Resolve
├─ Local → existing Icon Object
└─ Remote → 已存在 Temporary Original
↓
Remote：Final Save Validation
↓
必要时 Local Icon Publish
↓
取得正式 icon_id
↓
生成 Homepage Effective Stable Icon URL
↓
替换 bookmark.icon
↓
Final Bookmark Payload
↓
Homepage Adapter Final Recheck
↓
Safe Write bookmarks.yaml
```

Fail Fast：

```text
Filename 不合法 / 冲突无授权
→ 停止

Candidate 失效
→ 停止并要求重新 Search

Remote Temporary Original 不可用
→ 当前 Candidate 不可继续保存

Local Publish 失败
→ 不写 Homepage

Homepage Final Recheck 失败
→ 不执行正式 YAML Replace
```

---

---

# Browser Extension Candidate 来源确定

Browser Extension 采集网页 URL、Title、Favicon、DOM / Manifest 等线索，只负责提供发现上下文，不直接决定最终正式图标的来源。

最终来源由用户选中的 Candidate 决定：

| 最终选择 | 正式来源 |
|---|---|
| Browser Native / 页面直接发现的图标，按其资源 URL 直接保存 | Upload |
| Git Candidate | 实际 Git Source ID |
| API Candidate | 实际 API Source ID |
| Resolver Candidate | 实际 Resolver Source ID |
| Local Candidate | 保留已有 icon.source_id |

未被用户选择的候选不创建正式资产。Candidate ID 仅供插件提交给 PIR；PIR 在后端 Resolve 来源并完成 Publish。Homepage Adapter 只接收最终稳定图标 URL，不负责判断来源分类。

---
# Homepage Adapter

## 1 定位【冻结】

Homepage Adapter 是：

> **Homepage 配置翻译 + 安全写入组件。**

它不参与：

- Search；
- Soft Evaluation；
- Candidate 排序；
- Filename 冲突决策；
- Candidate Materialization。

## 2 Browser Extension 不直接碰配置文件【冻结】

完整方向：

```text
Browser Extension
↓
PIR API
↓
PIR Core
↓
Homepage Adapter
↓
Homepage Config Directory
```

## 3 配置目录【冻结】

只支持：

> **完整 Homepage Config Directory 目录级挂载。**

不支持单文件 mount 作为第一版正式模型。

Adapter 使用 PIR 约定的固定 Config Root。

`bookmarks.yaml` 属于 Homepage。

PIR：

```text
不负责创建一个不存在的 Homepage bookmarks.yaml
```

如果 Homepage 配置目录 / 文件不处于可用集成状态：

```text
→ Adapter 不执行写入
```

## 4 Bookmark 字段【冻结】

Homepage Bookmark 字段按 Homepage 本身固定能力处理，不动态猜表单 Schema。

`description`：

```text
有内容 → 写入
无内容 → 完全省略
```

第一版不实现 `abbr` 自动回退。

## 5 Group【冻结】

最终只使用：

```text
bookmark.group
```

Browser Extension UI 可以表现：

```text
选择已有
或
新建
```

但后端不接收：

```text
group_mode
group_name
```

Final Write 时读取当前 `bookmarks.yaml`：

```text
group 已存在
→ 追加到该 Group 最后一条

group 不存在
→ 新 Group 追加到文件最底部
→ 写入第一条 Bookmark
```

第一版不做 Bookmark / Group 排序与重排。

---

---

# Homepage Bookmark Preflight / Final Recheck

Homepage 的冲突提示与 Filename 冲突是两套不同逻辑。

当前已经冻结的 Homepage Preflight：

```text
同 URL
→ 提示

同主域名
→ 弱提示

same group + same name + same href
→ 阻止保存
```

Final Recheck：

> **写入前再次读取当前 Homepage 配置事实。**

不依赖初始化时的旧快照直接写。

第一版不引入多用户：

- group version；
- optimistic concurrency token；
- collaborative editing state。

---

---

# Homepage Safe Write

`bookmarks.yaml` 不在正式文件上逐步编辑。

采用：

```text
prepare
↓
validate
↓
backup
↓
prepared / staged
↓
同文件系统临时文件
↓
flush / fsync
↓
YAML validate
↓
atomic replace
↓
final validate
↓
commit / cleanup
```

如果中途失败：

```text
→ 不留下半份正式 YAML
→ 按既有恢复边界回到可用状态
```

PIR 长期：

```text
journal
backup
manifest
job directories
```

必须放 PIR 自己的持久化数据卷。

Homepage Config Directory 只允许原子替换需要的短生命周期临时文件。

精确 Round-trip YAML Library 属于实现阶段选择，但必须尽量避免无意义破坏用户原有配置结构。

---

---

# Homepage Icon Base URL

## 1 默认【冻结】

```text
Homepage Effective Icon Base URL
=
PIR Default Icon Base URL
```

## 2 专用覆盖【冻结】

配置属于：

```text
Extensions
└─ Homepage Adapter
   └─ Homepage Icon Base URL
```

优先级：

```text
Homepage Adapter 专用值
↓ 若无
PIR Default Icon Base URL
```

该设置只影响：

```text
Final Bookmark Payload.icon
```

不改变：

- Icon ID；
- filename；
- content_hash；
- SQLite；
- 本地路径；
- Candidate。

## 3 与插件管理地址分离【冻结】

Browser Extension 的 PIR 管理/API 地址：

```text
= 插件怎么连 PIR
```

Homepage Icon Base URL：

```text
= bookmarks.yaml 最终写哪个图标地址
```

两者可以相同，但语义独立。

Browser Extension 不在每次 Submit 中提交 Icon Base URL。

## 4 不自动猜网络地址【冻结】

第一版不根据：

- 插件连接地址；
- Homepage 容器；
- Config 路径；
- 当前 Request Host；

自动改写：

- Host；
- Scheme；
- Port。

地址在 Final Bookmark Payload 形成前确定。

Homepage Adapter 写入时不再修改。

---

---

# Source / API / Resolver 失败语义

## 1 Remote Search Source 失败【冻结】

单 Source：

```text
timeout / unavailable / error
→ 本轮无结果
→ 不阻塞其他来源
```

正常 Search UI 不逐 Source 告警。

内部日志保留诊断。

## 2 Remote Candidate 失败【冻结】

Materialization 失败：

```text
→ 当前 Candidate 淘汰
→ 自动补位
→ 不进 Pending / Notification
```

## 3 Local Formal Asset 失败【冻结】

一旦已经是正式 Local Icon Object：

```text
→ 使用 Missing / Pending / Notification 等正式生命周期
```

临时 Candidate 故障与正式资产故障不得混在一起。

---

---

# 第一版自定义 API / Resolver 边界

## 1 Search API【冻结】

第一版：

```text
→ 只实现内置专用 API Provider
→ Iconify / Grida Icons / Open Icon
```

不开放用户自由定义任意 Search API。

## 2 URL Resolver【冻结方向】

未来可以优先考虑轻量模板式自定义 Resolver。

但它不是：

> 通用 API 平台。

任何需要：

- OAuth；
- 任意脚本；
- 复杂 response transform；
- GraphQL；
- 多步骤调用；

的接口，第一版和当前方向都不支持。

---

---

# Source Browser 与 Management UI

Management UI 可以统一管理：

- Local Icon；
- Search；
- Source；
- Trash；
- Pending；
- Notification；
- Settings。

但 Source Browser 只在：

```text
Provider 可枚举
```

时出现。

例如：

```text
Git Tree
→ 可以 Browse

Open Icon Catalog
→ 客观可枚举，但第一版不强制实现 Browse UI

Query-only API
→ 不能凭空 Browse

URL Resolver
→ 没 URL / Domain 就没有结果
```

不因为 Source UI 希望统一，就强迫 Provider 伪造不存在的能力。

---

---

# 第一版实现参数边界

以下内容已经不再需要产品级决策记录：

- `CREATE TABLE` 最终 SQL 文本；
- Trigger 的具体实现；
- `config_ref` 最终列名；
- Provider Config 第一版是轻量字段还是独立表；
- Candidate Store 的类名；
- Temporary Original 使用 RAM / temp file / tmpfs；
- Search Deadline 精确数值；
- Management UI batch 数；
- Candidate 轻量 retry 次数；
- Soft Evaluation 精确权重；
- FTS5 query 细节；
- Thumbnail 编码质量参数；
- Provider JSON Parser 类结构；
- YAML Library 选型；
- UI 具体按钮位置；
- 浏览器扩展内部状态组织；
- Single Writer 用 Mutex / Worker / Queue 的具体方式；
- 认证密码的安全存储、传输与会话承载细节。

只要实现不违反本 PRD 的冻结业务语义，就应通过：

```text
编码
↓
测试
↓
调整
```

解决。

---

---

# 当前 SQLite 实现基线汇总

第一版至少需要承载：

```text
icon
local_publish_journal
pending_issue
notification
Source 持久化配置
Settings / 必要配置
```

其中已冻结主体：

## icon

```text
icon_id
filename
content_hash
source_id
source_url
status
file_status
trashed_at
```

## local_publish_journal

```text
id
operation
target_icon_id
phase
manifest_sha256
created_at
```

## pending_issue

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

## notification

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

## Source Identity Registry

逻辑主体：

```text
source_id
name
source_type
provider_type?
identity_key
identity_locator
builtin
```

## Provider Configuration

逻辑主体：

```text
source_id
enabled
config / config_ref
```

Upload 为内置 Source Identity，provider_type 为空且无 Provider Configuration。其他远端 Source 关联对应 Provider Configuration。

上述逻辑分层不强制物理拆表；不得因配置移除而删除 Source Identity。

---

---

# 当前关键端到端流程

## 1 Local Upload

```text
用户上传
↓
来源 = 固定 Upload Source ID
↓
Filename Normalize / Conflict Check
↓
内容真实性校验
↓
Hash
↓
Icon ID
↓
Local Icon Publish(create, source_id)
↓
SQLite + Formal Asset
↓
Thumbnail
↓
Stable Icon URL
```

## 2 URL Import

```text
用户明确提供准确 URL
↓
来源 = 固定 Upload Source ID
↓
PIR Remote Fetch
↓
网络安全检查
↓
内容真实性校验
↓
用户最终 Filename
↓
Authoritative Conflict Check
↓
Local Icon Publish(source_id)
↓
Local Icon Object
```

## 3 Remote Search

```text
Canonical Context
↓
Local + enabled Git / API / Resolver Source 并行
↓
Raw Results
↓
Hard Filter
↓
Soft Evaluation
↓
Unified Candidate Metadata List
↓
按 UI 需求 Materialize
↓
Thumbnail / Metadata + 实际来源显示名称
↓
用户选择 candidate_id
↓
PIR 后端 Resolve 实际 Source Identity
↓
Temporary Original 直接升级保存，并写入对应 source_id
```

Browser Extension 提供网页上下文与图标线索，但不预先决定正式来源。用户最终选择网页直接发现的图标时归入 Upload；选择 Git / API / Resolver 候选时归入实际来源；选择 Local Candidate 时保留原 source_id。未选候选不正式入库。

## 4 Overwrite

```text
用户明确 force overwrite
↓
最终 filename 查当前 SQLite
↓
找到现有 Icon
↓
新内容 Validate / Hash
↓
Local Icon Publish(overwrite)
↓
保留 Icon ID
↓
更新正式内容 / hash / source_url
↓
重建 Thumbnail
```

## 5 Trash / Restore

```text
active
↓ Trash
trashed + trashed_at

trashed
↓ Restore
active + trashed_at NULL
```

文件不移动。

## 6 Permanent Delete

```text
trashed Icon
↓
手动 / 到期 / 清空 Trash
↓
Memory Queue
↓
资格复检
↓
Local Publish(permanent_delete)
↓
live → backup
↓
SQLite DELETE + committed
↓
cleanup
```

## 7 Missing Repair

```text
发现正式原文件 Missing
↓
file_status = missing
↓
Pending + Notification
↓
用户选择：
├─ 原来源恢复 → 保留原 source_id
├─ 上传替换 → source_id = Upload
├─ Search Candidate 修复 → source_id = 所选候选实际来源
└─ Trash
↓
修复原 Icon Object
↓
Icon ID 保持
```

## 8 Browser Extension → Homepage

见“Browser Extension → PIR → Homepage 最终主链”章节。

---

---

# 第一版实现顺序建议

本顺序是实现规划，不改变业务语义：

```text
1. SQLite + Local Icon Object + 正式文件存储
2. Local Icon Publish + Write Boundary
3. Thumbnail + Validation + Stable URL
4. Trash / Restore / Permanent Delete
5. Pending + Notification
6. Local Search + Canonical Search Context
7. Candidate / Group / Materialization
8. GitHub Source
9. Iconify / Grida Icons / Open Icon
10. URL Icon Resolver
11. Management UI Search / Source / Pending / Notification
12. Browser Extension Chrome / Edge
13. Homepage Adapter
14. 集成测试 / 崩溃恢复 / 异常链路
```

进入实现以后，不要求严格一次把整套系统全部做完再测试。

每个底层闭环应尽早通过真实代码验证。

---

---

# 进入实现阶段后的决策门槛

从本 PRD 开始，不再主动执行：

```text
“继续找下一个可能的问题”
```

只有遇到下列情况才重新进入决策：

1. 两个已冻结结论发生真实冲突；
2. 不做一个新的业务选择就无法继续实现；
3. 不同选择会明显改变：
   - Icon Object 身份；
   - 正式资产生命周期；
   - Source / Provider 核心职责；
   - Search / Candidate 主流程；
   - 用户可观察的核心行为。

下面这类问题直接在实现阶段解决：

```text
字段最终叫什么
某个类怎么拆
Batch 是 12 还是 20
Mutex 还是 Worker
某个 API DTO 怎么组织
哪个 YAML Library
```

---

---

# 第一版验收原则

第一版实现至少应验证：

## 1 Local Asset

- 创建 Icon 后 Icon ID 稳定；
- Rename 不改变 Icon ID；
- Overwrite 不改变 Icon ID；
- 相同 Hash 可以存在多个 Icon；
- filename UNIQUE 有最终兜底；
- Formal Asset 与 SQLite 最终一致。

## 2 Crash Safety

针对：

```text
create
overwrite
permanent_delete
Rename / Repair 的受控资产写
```

验证：

- preparing 中断；
- publishing 中断；
- committed cleanup 中断；
- 启动恢复后业务状态明确。

## 3 Stable URL

验证：

- available 200 / 304；
- ETag；
- missing 200 Placeholder + no-cache；
- trashed 404；
- nonexistent 404；
- core failure 503 no-store；
- HEAD 对应行为。

## 4 Search

验证：

- Local + enabled Source 并行；
- Source timeout 不拖死全局；
- Hard Filter 四条；
- Local / Remote 不分区；
- Candidate 排序稳定；
- Search Context 不主动制造语义。

## 5 Candidate

验证：

- Search 不提前 Fetch 全部 Remote Result；
- 当前页才 Materialize；
- Browser Extension 10/页；
- 失败自动补位；
- 保存复用 Temporary Original；
- 不发生第二次 Remote Fetch；
- Group 结束后临时资源释放。

## 6 Provider

验证：

- GitHub Provider；
- Iconify；
- Grida Icons；
- Open Icon；
- 不同 Provider 原始 JSON 统一转换成 PIR Raw Result；
- 单 Provider 故障不阻塞其他来源。

## 7 Browser Discovery

验证：

- Browser Native favicon 优先；
- 失败后才读取显式 DOM / Manifest；
- 不猜 Manifest 路径；
- 多 Hint 交 PIR；
- URL Resolver 与 Browser Discovery 分离。

## 8 Homepage

验证：

- Extension 不直接触碰文件系统；
- bookmark.group 最终规则；
- existing group append；
- new group append file bottom；
- Final Recheck；
- Safe Write；
- Icon Base URL override；
- 写入时不再次改 Icon URL。

## 9 Pending / Notification

验证：

- thumbnail_failed retry once；
- icon_missing 不自动恢复；
- unknown_file Pending-only；
- Pending 成功删除、失败保留；
- 手动移除后重新发现仍报告；
- Notification Writer 失败不影响核心业务。

---

---

# 当前产品一句话定义

> **Personal Icon Repository 2.0 是一个轻量、自托管的个人图标服务：从本地、网页上下文、Git 仓库和公共图标 API 中发现候选，只保存用户真正选择的资源，并通过稳定 Icon ID 长期向 Homepage 等外部应用提供图标。**

---

---

# 实现基线总结

当前稳定实现基线包括：

```text
Local Icon Object
+
八字段 icon Schema
+
I_ + 8 hex Icon ID
+
filename normalization + SQLite UNIQUE
+
SHA-256 content_hash / NOT UNIQUE
+
16 Bucket
+
Local Icon Publish
+
Journal + Manifest + staged / backup
+
Business-scoped Single Writer
+
active / trashed
+
available / missing
+
动态 Trash Retention
+
Permanent Delete 统一物理销毁闸门
+
Thumbnail 静态 WebP 派生模型
+
统一真实内容校验
+
静态 SVG 安全边界
+
Stable URL 完整 HTTP 语义
+
Canonical Search Context
+
Local Search + Remote Search Source
+
GitHub Git Provider
+
Iconify / Grida Icons / Open Icon
+
PIR URL Icon Resolver
+
Source / Provider / Provider Config 分层
+
Raw Result → Hard Filter → Soft Evaluation
+
Unified Candidate Metadata List
+
按需 Materialization
+
Temporary Candidate Original
+
失败静默淘汰 + 自动补位
+
Local / Remote 统一排序流
+
Browser Extension Chrome / Edge
+
Browser Native favicon 优先
+
bookmark + overrides
+
Homepage Adapter + Safe Write
+
Pending 三类首批生命周期
+
Notification 轻量 Single Writer
```

---

---

# 开发阶段与变更原则

当前开发阶段：

> **PIR 2.0 从持续架构细化阶段切换到实现与测试阶段。**

正常后续工作方式：

```text
PRD v0.6 作为当前实现约束
↓
编码
↓
单元 / 集成 / 崩溃恢复测试
↓
发现真实实现问题
↓
实现层调整
```

只有真实架构冲突才重新：

```text
提出问题
↓
验证现有文档是否已有答案
↓
确认确实未决
↓
再形成新的决策记录
```

不再为了“可能存在问题”主动无限细化。