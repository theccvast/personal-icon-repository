# Personal Icon Repository 2.0 决策记录 v0.13

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.12.md`  
> 日期：2026-08-18

---

# 1. 本轮讨论范围

本轮继续承接 v0.12，对 `icon` 核心 Schema 与生命周期进行收口，主要确认：

- `icon` 表第一版最终索引；
- `source_url` 的数据库约束边界；
- Trash 是否需要单独物理目录；
- Trash / Restore 是否需要进入 Local Icon Publish；
- Icon Object 生命周期是否应参考成熟照片库；
- 管理页面是否应参考成熟图片管理软件的交互与 UI；
- 第三方参考的边界：参考成熟逻辑，而不是强绑定或照搬组件。

---

# 2. `icon` 表索引坚持轻量化【冻结】

2.0 不为每一个可查询字段都建立索引。

原则：

> 只为明确存在高频查询、排序、去重、清理需求的字段建立索引；不为了“可能以后会用”提前堆积 B-Tree。

当前目标规模仍以个人轻量图库为前提，即使累计达到几万级 Icon Object，也不需要企业级索引堆叠。

---

# 3. `icon_id` 不额外创建普通 INDEX【冻结】

`icon_id` 已经是：

```sql
PRIMARY KEY
```

因此 SQLite 已经具备按 Icon ID 快速定位能力。

适用于：

```text
按 ID 获取 Icon
ID 外链解析
覆盖目标定位
Missing 修复
Viewer 打开指定 Icon
```

明确不再创建重复索引：

```sql
CREATE INDEX ... ON icon(icon_id)
```

---

# 4. `filename` 不额外创建普通 INDEX【冻结】

`filename` 已经冻结为：

```text
全局 UNIQUE
```

SQLite 会因此维护唯一索引。

所以：

```sql
WHERE filename = ?
```

已经可以高效执行。

同时，如果列表以后主要：

```sql
ORDER BY filename
```

该唯一索引也可以直接参与查询优化。

因此不再重复创建：

```sql
INDEX(filename)
```

---

# 5. `content_hash` 创建普通 INDEX【冻结】

`content_hash` 虽然不是身份，也不 UNIQUE，但存在明确查询价值。

正式增加：

```sql
CREATE INDEX idx_icon_content_hash
ON icon(content_hash);
```

主要用途：

```text
精确内容查重
手动完整性检查
重复候选推导
覆盖 / 修复后的内容比对
```

继续坚持：

```text
INDEX ≠ UNIQUE
```

多个 Icon Object 可以拥有相同 `content_hash`。

---

# 6. Trash 使用 `trashed_at` Partial Index【冻结】

不单独为：

```text
status
```

建立普通索引。

原因：

```text
status
只有 active / trashed
```

区分度较低。

针对 Trash 的实际高频操作：

```text
列出回收站
按删除时间排序
查找到期对象
自动永久清理
```

采用 Partial Index：

```sql
CREATE INDEX idx_icon_trashed_at
ON icon(trashed_at)
WHERE status = 'trashed';
```

这样只有真正处于 Trash 的 Icon Object 进入该索引。

正常 `active` Icon 不参与维护。

---

# 7. `file_status` 第一版不建 INDEX【冻结】

`file_status` 当前只有：

```text
available
missing
```

正常情况下绝大多数对象都是：

```text
available
```

`missing` 属于异常少数。

当前规模下：

```sql
WHERE file_status = 'missing'
```

即使偶尔扫描整个 `icon` 表，也不存在明显性能压力。

因此第一版不建立：

```text
INDEX(file_status)
```

未来如果 Pending / Integrity Check 高频查询 Missing，再按实际需要增加 Partial Index。

---

# 8. `status` 不单独建普通 INDEX【冻结】

由于：

```text
active
trashed
```

只有两个值，而且 Trash 已经通过：

```text
idx_icon_trashed_at
WHERE status='trashed'
```

覆盖核心需求，因此不再额外：

```sql
CREATE INDEX idx_icon_status
ON icon(status);
```

---

# 9. `source_url` 不建立 INDEX【冻结】

2.0 `source_url` 的核心用途是：

```text
记录 Icon 实际取得来源
展示来源
Missing 时尝试重新获取
```

通常查询流程是：

```text
先按 icon_id 找到 Icon
↓
读取该对象自己的 source_url
```

当前没有高频：

```sql
WHERE source_url = ?
```

需求。

因此第一版不创建 `source_url` 索引。

---

# 10. 第一版 `icon` 核心索引总结【冻结】

最终第一版只保留：

```text
PRIMARY KEY(icon_id)
→ SQLite 自带主键索引

UNIQUE(filename)
→ SQLite 自带唯一索引

INDEX(content_hash)
→ 内容查重 / 完整性查询

PARTIAL INDEX(trashed_at)
WHERE status='trashed'
→ Trash 展示 / 自动清理
```

明确暂不增加：

```text
INDEX(status)
INDEX(file_status)
INDEX(source_url)
重复的 INDEX(filename)
重复的 INDEX(icon_id)
```

---

# 11. `source_url` 不再继承旧 Library 唯一语义【冻结】

旧项目：

```text
library.source_url
```

曾承担 Library 身份语义，因此具有：

```text
UNIQUE(source_url)
```

2.0 已经完全不同。

现在：

```text
icon.source_url
```

只表示：

> 这个 Local Icon Object 当时实际从哪里取得文件。

同一个 URL 可以对应多个不同 Icon Object。

因此明确：

```text
source_url 不 UNIQUE
```

---

# 12. Upload / 本地来源使用 `NULL`【冻结】

本地上传没有远程取得地址时：

```text
source_url = NULL
```

不得使用：

```text
''
"upload"
"local"
```

等伪 URL 表示无来源。

正式语义：

```text
NULL
= 没有远程取得 URL

非 NULL
= 实际取得该文件时使用的来源 URL
```

---

# 13. `source_url` 数据库只做轻约束【冻结】

SQLite 不负责完整 URL 合法性判断。

数据库只需要避免：

```text
空字符串
```

概念约束：

```sql
source_url TEXT
CHECK (
    source_url IS NULL
    OR length(source_url) > 0
)
```

不在数据库中限制：

```text
HTTP / HTTPS
域名合法性
DNS
重定向
SSRF
内网地址
下载超时
文件大小
```

这些全部属于业务层获取能力。

---

# 14. URL 安全与可访问性由业务层负责【冻结】

链接导入时，业务层继续负责：

```text
URL 解析
协议白名单
DNS 解析
SSRF 防护
内网 / Loopback / Reserved 地址阻止
重定向限制
连接超时
文件大小限制
格式 / 内容校验
```

这些不进入 `icon` Schema。

原则：

> 当前程序允许怎样“取得资源”，属于业务能力；`source_url` 只是记录取得来源。

---

# 15. Trash 不创建独立物理目录【冻结】

本轮重新比较：

```text
方案 A：
Trash 只是数据库生命周期状态

方案 B：
Icon 进入 Trash 时，把文件从 objects/ 移到 trash/
```

最终采用：

> **方案 A：逻辑 Trash，不建立独立物理 Trash 目录。**

---

# 16. Trash 状态不改变 Icon 原文件位置【冻结】

Icon 原文件始终继续存放在：

```text
/app/icons/objects/{bucket}/{filename}
```

Icon 进入 Trash 时：

```text
文件不移动
```

只更新：

```text
status = trashed
trashed_at = 当前毫秒时间戳
```

恢复时：

```text
status = active
trashed_at = NULL
```

文件路径始终保持不变。

---

# 17. Trash / Restore 不进入 Local Icon Publish【冻结】

因为：

```text
Trash
Restore
```

都不修改正式文件系统位置和内容。

所以它们只是 SQLite 状态事务。

Trash：

```text
active
↓
trashed

trashed_at
NULL
↓
时间戳
```

Restore：

```text
trashed
↓
active

trashed_at
时间戳
↓
NULL
```

不需要：

```text
Journal
Manifest
staged
backup
```

因此：

> Trash / Restore 第一版不进入 Local Icon Publish。

---

# 18. Permanent Delete 仍属于真正的物理销毁【冻结方向】

Trash 只是“最近删除 / 待永久删除”。

只有：

```text
用户立即永久删除
```

或者：

```text
到期自动清理
```

才真正：

```text
删除原文件
删除缩略图
删除 Icon 数据
```

Permanent Delete 涉及：

```text
SQLite
+
正式文件系统
```

因此是否使用 Local Icon Publish / 安全删除机制，需要在下一阶段继续细化。

---

# 19. Icon Object 生命周期采用通用图片资产模型【冻结】

Personal Icon Repository 2.0 不再为了“Icon”单独发明一套强绑定生命周期。

核心认识：

> Icon 与 Photo 本质上都属于图片资产。

因此生命周期优先采用成熟照片库已经验证过的 Image Asset Lifecycle。

基础模型：

```text
保存 / 导入
↓
正常图库
↓
移入最近删除
├─ 恢复
└─ 永久删除
    ├─ 用户立即删除
    └─ 到期自动清理
```

对应 2.0：

```text
active
↓
trashed
├─ restore → active
└─ permanent delete
```

---

# 20. 不再发明多余 Icon 专属生命周期状态【冻结】

除非未来确实出现无法用通用图片资产生命周期表达的新业务，否则不增加类似：

```text
icon_deleted
icon_pending_delete
icon_restoring
icon_recycled
```

等额外状态。

生命周期保持简单：

```text
status
├─ active
└─ trashed
```

文件事实继续独立：

```text
file_status
├─ available
└─ missing
```

---

# 21. Icon 特有能力放在业务能力层【冻结】

生命周期保持通用，但 Icon Repository 自己仍保留真正属于 Icon 的能力。

例如：

```text
Icon ID
稳定外链
filename
source_url
content_hash
强制覆盖
缩略图
Homepage 消费关系
Candidate → Save
```

原则：

> 生命周期尽量通用化；Icon 特性只放在身份、来源、命名、内容与分发能力上。

---

# 22. 生命周期优先参考成熟照片库【冻结】

后续设计以下能力时，优先研究成熟照片库的成熟模式：

```text
导入
图库展示
多选
预览
最近删除
恢复
永久删除
自动清理
批量操作
```

不再默认从零开始设计。

需要做的是：

```text
成熟照片库已有方案
↓
判断是否适合 Icon Asset
↓
做减法
↓
映射到自己的 Icon Object / SQLite 模型
```

---

# 23. “第三方参考”不是“第三方强绑定”【冻结】

本轮明确：

所谓参考第三方，不是：

```text
找一个照片组件
↓
让整个 Icon Repository 去适配它
```

而是：

> 研究成熟图片管理产品已经验证过的生命周期、信息架构和交互模式，然后按 Icon Repository 自己的架构重新实现。

允许：

```text
参考
复现
局部采用组件
混合采用
自行优化
```

不要求：

```text
完全照搬
整体接入
数据模型兼容
组件反向决定业务架构
```

---

# 24. 管理页面同样采用成熟图片资产 UI 作为参考【冻结】

不只生命周期参考照片库。

整个 Icon 管理页面也可以优先参考成熟图片管理软件的 UI / UX。

重点包括：

```text
Gallery
Grid
List / Compact View
Selection Mode
批量操作
Viewer
Search
Filter
Sort
Trash
Restore
Permanent Delete
```

这些都是成熟图片资产管理软件已经长期验证的交互问题。

---

# 25. 管理 UI 不为 Icon 重造基础交互【冻结】

以下问题原则上不优先自行发明新模式：

```text
图片如何被选中
如何多选
批量操作栏放哪里
Gallery 怎么排列
如何切换 Grid / List
如何打开 Viewer
垃圾桶如何展示
Restore 放在哪里
如何显示剩余删除时间
```

先参考成熟图片管理产品。

只有 Icon Repository 特有问题才需要重点自行设计。

---

# 26. Icon 管理页真正需要自定义的部分【冻结】

管理页面的设计精力优先投入：

```text
Icon ID 怎么展示
复制哪一种 URL
filename 怎么重命名
source_url 怎么呈现
Candidate 如何保存
强制覆盖如何确认
Missing 如何处理
Pending 如何跳转
Homepage 等消费者关系如何展示
```

这些属于 Personal Icon Repository 自己的业务。

---

# 27. 当前推荐参考对象【参考方向】

当前可重点参考：

```text
Immich
→ 主图库信息架构
→ Gallery
→ Trash / Archive
→ Viewer

PhotoPrism
→ 管理型图库
→ Grid / Cards / List
→ Selection Mode
→ Search / Filter
→ 批量管理

Ente
→ 图片 Viewer
→ 浏览 / 缩放 / 切换等图片查看体验
```

这些对象只作为：

```text
生命周期与 UI 参考样板
```

不代表 2.0 必须依赖它们的代码、组件或数据模型。

---

# 28. 第三方 UI 组件仍可局部使用【冻结原则】

如果某项能力已有成熟、轻量、维护良好的组件，可直接采用。

例如可能包括：

```text
Gallery Layout
Virtual Scrolling
Lightbox / Viewer
Drag Selection
Selection Utilities
```

但前提是：

> 组件服务于已经确定的 2.0 交互，而不是 2.0 业务反过来迁就组件。

---

# 29. UI 技术选型延后到页面实现阶段【冻结】

本轮不提前锁定：

```text
React Photo Album
PhotoSwipe
TanStack Virtual
其他具体 UI Library
```

当前只冻结：

> 后续实现管理页时，应优先调研成熟图片资产 UI 和优秀第三方组件，减少不必要的自定义实现。

具体技术栈等进入前端实现阶段再决定。

---

# 30. 2.0 管理页面设计原则【冻结】

Personal Icon Repository 2.0 的管理页可概括为：

> **一个面向 Icon Asset 的轻量图片资产管理界面。**

基础交互尽量继承成熟照片库习惯：

```text
图库浏览
搜索
筛选
多选
预览
删除
最近删除
恢复
永久删除
```

Icon Repository 特有能力作为附加业务层：

```text
复制 Icon URL
查看 Icon ID
查看来源
重命名
强制覆盖
处理 Missing
进入 Pending
```

---

# 31. 本轮最终冻结结论

1. `icon_id` 不额外建索引，使用 PRIMARY KEY。
2. `filename` 不额外建普通索引，使用 UNIQUE 自带索引。
3. `content_hash` 建普通 INDEX。
4. `status` 不单独建 INDEX。
5. `file_status` 第一版不建 INDEX。
6. `source_url` 第一版不建 INDEX。
7. Trash 采用 `trashed_at` Partial Index。
8. `source_url` 不 UNIQUE。
9. 本地上传 / 无远程来源时 `source_url = NULL`。
10. `source_url` 禁止空字符串，但不由数据库校验完整 URL 合法性。
11. URL 获取、安全、SSRF、超时、重定向等由业务层负责。
12. 2.0 不建立独立物理 Trash 目录。
13. Trash 后原文件继续留在 `objects/` 原位置。
14. Trash / Restore 只是 SQLite 生命周期状态切换。
15. Trash / Restore 不进入 Local Icon Publish。
16. Permanent Delete 才真正涉及文件物理销毁。
17. Icon Object 生命周期采用通用图片资产生命周期模型。
18. 不为了 Icon 自定义不必要的专属生命周期状态。
19. 生命周期优先参考成熟照片库的 Image Asset Lifecycle。
20. 管理页面同样优先参考成熟图片资产管理 UI。
21. 第三方参考以“成熟逻辑 / 交互模式”为主，不强绑定组件。
22. 可以复现、借鉴、局部使用成熟组件，但业务模型始终由 2.0 自己决定。
23. 管理页基础 Gallery / Selection / Viewer / Trash 等交互优先采用行业成熟答案。
24. Icon 特有能力继续作为独立业务层设计。
25. 具体 UI Library / Framework 等到前端实现阶段再选择。

---

# 32. 下一阶段

下一阶段可以继续细化：

```text
Permanent Delete
+
Trash 自动清理策略
+
Restore / Permanent Delete 的并发与异常处理
```

其中重点是：

> Permanent Delete 同时修改 SQLite 与正式文件系统，是否以及如何进入 Local Icon Publish。

完成这一部分后，Icon Object 的完整生命周期即可基本闭环。
