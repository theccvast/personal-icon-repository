# Personal Icon Repository 2.0
# Notification 写入与结构补充决策记录 v0.7

> 文档类型：阶段性架构 / 数据模型 / 并发机制决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_Notification数据模型补充决策记录_v0.6.md`  
> 关联文档：`Personal_Icon_Repository_2.0_Pending与Notification补充决策记录_v0.5.md`  
> 用途：继续收口 Notification 的身份模型、写入并发、队列保险丝、分类枚举、Bookmark 事件类型、通用结果码与 context JSON 结构  
> 状态：本轮讨论结论整理  
> 日期：2026-08-18

---

# 1. 本轮讨论范围

本轮从 v0.6 继续细化 Notification，主要确认：

- 是否继续保留 `category + sequence` 业务编号；
- `notification_sequence` 是否仍有存在必要；
- 超限清理旧通知是否需要 sequence；
- Notification 并发写入如何处理；
- 是否采用单 Writer Queue；
- Queue 是否需要持久化、重放与崩溃恢复；
- Queue 是否需要统一保险丝；
- Notification Writer 写 SQLite 失败时如何处理；
- 首批正式 `category`；
- `event_type` 应表达“步骤”还是“失败类型”；
- Bookmark 首批 `event_type`；
- `result_code` 应采用通用结果码还是大量专有码；
- Bookmark `event_type + result_code` 首批合法组合；
- Notification `context` 的 JSON 结构；
- `related` 如何同时表示 Icon ID、URL、路径等不同对象。

---

# 2. 本轮对 v0.6 的重要覆盖

v0.6 曾冻结：

```text
Notification 业务身份
=
category + category-local sequence
```

并增加：

```text
notification_sequence
─────────────────────
category
last_sequence
```

以及：

```text
PRIMARY KEY(category, sequence)
```

本轮经过继续讨论后，以上设计正式撤销。

原因不是 sequence 无法实现，而是：

> Notification 本身只是短期历史事件快照，没有必要为了最终会被清理的通知维护一套独立业务编号体系。

旧通知的：

- 排序；
- 分类清理；
- 全局清理；
- 并发唯一性；

都不需要依赖 category-local sequence。

因此：

> **本记录中的最终结论覆盖 v0.6 关于 `sequence / notification_sequence / category + sequence 主键` 的冻结结果。**

---

# 3. Notification 不再维护 category-local sequence【冻结】

正式删除：

```text
sequence
notification_sequence
last_sequence
```

不再生成：

```text
bookmark-1
bookmark-2
icon-1
thumbnail-1
...
```

Notification 不再拥有额外业务编号体系。

---

# 4. Notification 使用 SQLite 内部整数 ID【冻结方向】

Notification 只需要一个数据库内部唯一身份：

```text
id
```

当前方向：

```sql
id INTEGER PRIMARY KEY
```

`id` 的职责：

- 保证每条 Notification 数据库记录唯一；
- 作为内部定位字段；
- 在 `created_at` 完全相同时提供稳定排序；
- 不承担面向用户的长期业务编号职责。

当前不需要：

```text
notification_id
category-local sequence
完整业务 ID 字符串
```

是否使用其他 SQLite 主键细节，可在最终 SQL Schema 冻结时确认；本轮不额外引入业务编号。

---

# 5. 超限清理不依赖 sequence【冻结】

Notification 的历史保留只需要根据：

```text
category
created_at
id
```

进行。

例如某个 category 超出保留数量时：

```sql
ORDER BY created_at ASC, id ASC
```

删除最旧的多余记录。

其中：

```text
created_at
→ 主要表示时间先后

id
→ created_at 相同时提供稳定顺序
```

因此：

> 不需要为了判断“最旧通知”维护额外 sequence。

---

# 6. 超限清理不属于 Notification INSERT 事务【冻结】

Notification 写入成功后，再独立执行历史清理。

流程：

```text
写入 Notification
↓
成功提交
↓
检查 category / 全局数量是否超限
↓
如超限，删除最旧历史记录
```

清理失败时：

```text
Notification 本身仍然保留
```

最多只是暂时出现：

```text
上限 100
实际短暂存在 101
```

这不是核心数据一致性事故。

因此：

> **历史清理属于维护性操作，不需要和 Notification INSERT 绑成一个事务。**

---

# 7. Notification 采用进程内单 Writer Queue【冻结】

Notification 不是高吞吐业务。

正常情况下不应该一次性产生数百、数千条通知。

因此不设计复杂多 Writer 并发模型，而采用：

```text
业务线程 / 后台任务
        │
        │ 提交通知快照
        ↓
Notification Queue
        ↓
单 Notification Writer
        ↓
SQLite
```

规则：

1. 各业务线程不直接 INSERT `notification`；
2. 业务线程只负责生成 Notification 快照并提交给 Queue；
3. 只有一个 Notification Writer 从 Queue 中依次取出记录；
4. Writer 串行写入 SQLite；
5. 同一时间只存在一个 Notification 写入动作。

这样可以直接避免：

- 多线程同时抢 Notification 编号；
- 自己维护 sequence 原子分配；
- 多个 Notification INSERT 相互竞争；
- 为 Notification 专门设计复杂锁模型。

---

# 8. Queue 不做持久化与崩溃重放【冻结】

如果程序突然崩溃：

```text
Queue 中已经进入
但尚未写入 SQLite 的少量 Notification
```

允许丢失。

当前明确不增加：

```text
Queue 持久化
崩溃恢复
重启后重放
Notification 去重重放机制
```

原因：

Notification 是历史事件快照，不是必须可靠落盘的核心业务数据。

如果只为了极低概率的：

```text
程序恰好在少量 Notification 尚未落库时崩溃
```

去增加完整持久化队列，会明显扩大系统复杂度。

当前原则：

> **不为低概率、非关键的具体异常建立精细恢复系统；只有真实运行证明其已经成为持续问题时，再升级设计。**

---

# 9. Queue 必须拥有系统级保险丝【冻结】

不做针对某个刁钻小概率问题的复杂恢复，不代表系统不需要通用安全边界。

Notification Queue 必须为：

> **有限内存队列。**

但本轮不冻结具体容量，例如：

```text
50
100
200
```

具体数值留到实现阶段根据正常通知量确定。

需要冻结的是行为：

```text
Queue 有明确上限
+
Queue 满时触发保险丝
+
Notification 不能反过来拖死主业务
```

---

# 10. Queue 满时不阻塞主业务【冻结】

业务线程入队采用非阻塞方向：

```text
正常
→ Notification 入队

Queue Full
→ 当前 Notification 放弃
→ 记录程序日志
→ 主业务继续
```

不允许：

```text
Notification Queue 满
↓
业务线程无限等待
↓
同步 / Bookmark / Icon 等核心流程一起被拖死
```

因此：

> **Notification 是附属能力，不能成为核心业务的阻塞点。**

---

# 11. Queue 溢出只做轻量诊断【冻结方向】

当 Queue 持续满载时，不应因为每丢一条 Notification 就疯狂刷日志。

可采用简单内存状态：

```text
dropped_count
```

例如：

```text
首次进入 Queue Full
→ 日志：Notification Queue 已满，开始丢弃通知

持续溢出
→ 仅在内存累计 dropped_count

恢复正常
→ 日志：Notification Queue 已恢复，本轮共丢弃 N 条通知
```

`dropped_count`：

- 只属于运行时诊断；
- 不需要写入 SQLite；
- 不生成新的 Notification；
- 不生成 Pending Issue。

---

# 12. 通用设计原则：具体低概率异常 vs 系统级保险丝【冻结】

本轮明确区分两类处理：

## 12.1 不需要精细处理

例如：

```text
程序恰好在 Queue 中还有几条通知时崩溃
```

不为它增加：

- 持久化；
- 重放；
- 去重；
- 恢复协议。

## 12.2 应该提供统一保险丝

例如：

```text
Notification 产生速度异常
↓
Queue 无限制增长
↓
最终拖垮整个程序
```

这属于整个机制都可能遇到的通用失控风险，因此应提供：

```text
有限 Queue
+
非阻塞丢弃
+
日志诊断
```

当前原则：

> **不为低概率、刁钻、具体的异常增加大量复杂度；但对于整个机制普遍适用的失控风险，应提供简单统一的系统级兜底。**

---

# 13. Notification Writer 的 SQLite 写入竞争【冻结】

Notification Writer 虽然自身是单 Writer，但 SQLite 仍可能同时被其他业务模块写入。

例如：

```text
Icon 事务
     ↓
   SQLite
     ↑
Notification Writer
```

短暂写竞争交给 SQLite 自己处理。

当前方向：

```text
SQLite busy_timeout
```

用于等待短暂锁竞争。

Notification Writer 不自行实现复杂抢锁循环。

---

# 14. Notification 最终写入失败时直接放弃【冻结】

如果经过 SQLite `busy_timeout` 等正常等待后，Notification INSERT 仍失败：

```text
记录程序日志
↓
放弃这一条 Notification
```

明确不做：

```text
无限重试
重新塞回 Queue
转成 Pending Issue
再生成另一条 Notification
```

尤其禁止：

```text
Notification 写入失败
↓
再要求 Notification 系统通知“Notification 写入失败”
```

避免形成递归错误链。

如果未来实际发现 Notification 因 SQLite 写竞争大量丢失，再根据真实原因重新升级方案。

---

# 15. Notification 首批 category【冻结】

首批正式大类：

```text
bookmark
icon
thumbnail
source
system
```

含义：

```text
bookmark
→ Bookmark 保存、修改、Homepage 写入等 Bookmark 业务流程

icon
→ Local Icon Object 创建、恢复、Missing、文件状态等图标对象事件

thumbnail
→ 缩略图生成、重建、失败等事件

source
→ Remote Source / Candidate 来源获取、检查、刷新等来源事件

system
→ 无法合理归入以上业务领域的系统级事件
```

---

# 16. category 按业务领域分类【冻结】

`category` 表达：

> 这件事属于哪个业务领域。

不表达：

> 哪个技术模块报错。

因此例如 Bookmark 保存过程中：

```text
Homepage 配置解析失败
```

仍然属于：

```text
category = bookmark
```

而不是新增：

```text
category = homepage
```

当前不把以下概念作为 category：

```text
pending
homepage
browser_extension
database
queue
```

原因：

- `pending` 是处理中心；
- `homepage` 是 Bookmark 流程中的 Adapter / 目标系统；
- `browser_extension` 是交互入口；
- `database / queue` 是技术实现层。

这些信息应由：

```text
event_type
result_code
context
technical_detail
```

表达。

---

# 17. system 是窄兜底，不是默认垃圾桶【冻结】

`system` 用于：

> 确实无法合理归入 bookmark / icon / thumbnail / source 的系统级事件。

不允许为了省事，把不明确的事件全部写成：

```text
system
```

否则 category 会失去分类意义。

---

# 18. event_type 改为正式步骤 / 事件名称【冻结】

旧方向曾使用：

```text
bookmark_saved
icon_create_failed
icon_check_failed
homepage_yaml_failed
bookmark_write_failed
```

本轮正式调整。

`event_type` 不再包含：

```text
failed
success
```

等结果语义。

正式定义：

> **`event_type` 表示发生在哪一个正式业务步骤 / 事件。**

结果由：

```text
result_code
```

单独表达。

因此：

```text
event_type
= 哪一步 / 哪种业务事件

result_code
= 该步骤最终是什么结果
```

---

# 19. Bookmark 首批 event_type【冻结】

Bookmark 第一版：

```text
icon_resolve
icon_check
homepage_config
bookmark_write
bookmark_save
```

含义：

## icon_resolve

```text
落实本次 Bookmark 最终要使用的 Icon Object
```

它比旧：

```text
icon_create_failed
```

更准确，因为最终 Icon 可能来自：

- 已有 Local Icon；
- Remote Candidate 新建；
- filename 冲突后的强制覆盖；
- 其他最终 Icon 落实方式。

---

## icon_check

```text
检查已经落实的最终 Icon 是否健康、可用
```

---

## homepage_config

```text
读取 / 解析 / 校验 Homepage Bookmark 配置
```

不再使用：

```text
homepage_yaml
```

原因：

YAML 是当前实现格式，不应把 Notification 正式事件类型长期绑定到文件格式。

---

## bookmark_write

```text
真正执行 Bookmark 写入
```

---

## bookmark_save

```text
整条 Bookmark 保存流程最终完成
```

正常情况下用于成功结果。

---

# 20. Bookmark 一次操作仍最多一条 Notification【延续冻结】

Bookmark 流程：

```text
icon_resolve
↓
icon_check
↓
homepage_config
↓
bookmark_write
↓
bookmark_save
```

任意一步失败：

```text
立即停止
↓
只生成一条最终 Notification
```

因此不会记录：

```text
icon_resolve + success
icon_check + success
homepage_config + success
bookmark_write + success
bookmark_save + success
```

五条过程通知。

正常完整成功只产生：

```text
category = bookmark
event_type = bookmark_save
result_code = success
```

前四个步骤只有在成为本次流程最终停止点时，才形成 Notification。

---

# 21. result_code 采用通用结果词典【冻结】

`result_code` 不为每一个具体技术错误设计一个专有枚举。

正式原则：

> **使用少量、跨 event_type 可复用的通用结果码。**

具体技术细节继续放入：

```text
technical_detail
```

例如旧的：

```text
invalid_yaml
file_not_found
filename_conflict
storage_failed
read_failed
write_failed
download_failed
connection_failed
```

优先收敛为：

```text
invalid
not_found
conflict
io_error
network_error
```

---

# 22. 首批通用 result_code【冻结】

当前第一版通用全集：

```text
success
unknown_error
timeout
not_found
unavailable
invalid
conflict
permission_denied
unsupported
io_error
network_error
```

含义：

## success

操作成功。

---

## unknown_error

明确失败，但暂时无法归入其他正式结果类型。

---

## timeout

操作超过允许时间。

---

## not_found

所需对象、文件或资源不存在。

---

## unavailable

对象存在或理论上存在，但当前不可正常使用。

---

## invalid

内容、配置、输入或状态不合法。

---

## conflict

发生无法直接继续的冲突。

---

## permission_denied

权限不足。

---

## unsupported

格式、类型或能力当前不支持。

---

## io_error

本地读取、写入、存储等 I/O 错误。

---

## network_error

网络连接、远端访问、下载等网络类错误。

---

# 23. 不增加 failed 通用结果码【冻结】

不增加：

```text
failed
```

原因：

```text
icon_resolve + failed
```

几乎没有提供有效分类信息。

已经存在：

```text
network_error
io_error
invalid
conflict
...
```

如果确实无法分类，则使用：

```text
unknown_error
```

因此 `failed` 没有必要成为额外中间兜底层。

---

# 24. 专有 result_code 的新增原则【冻结】

当前第一版不预设任何专有码。

只有当某种错误：

1. 具有明确独立业务意义；
2. 与普通通用结果在用户处理方式上明显不同；
3. 需要独立用户文案 / 独立处理逻辑；
4. 使用通用 result_code 会造成关键语义丢失；

才允许新增专有 `result_code`。

原则：

> **先使用通用码，真实需要时再增加专有码，不提前穷举未来异常。**

---

# 25. event_type + result_code 组合由程序层维护【延续冻结】

数据库仍可分别对：

```text
category
event_type
result_code
```

做正式枚举约束。

但：

```text
event_type + result_code
```

的组合合法性继续由程序业务层维护。

不在 SQL 中构造庞大的交叉组合 CHECK。

同时新增原则：

> **合法组合不追求“理论上都说得通”，而应尽量让一种业务问题只有一个明确归属。**

避免同一种问题既能归到前一步，又能归到后一步。

---

# 26. Bookmark 第一版 event_type × result_code 合法组合【冻结】

## 26.1 icon_resolve

允许：

```text
network_error
timeout
not_found
conflict
unsupported
io_error
permission_denied
unknown_error
```

含义：

> 最终 Icon Object 没能成功落实。

暂不允许：

```text
success
invalid
unavailable
```

其中内容合法性 / 当前可用性检查尽量交给后续 `icon_check`。

---

## 26.2 icon_check

允许：

```text
not_found
unavailable
invalid
unsupported
io_error
permission_denied
unknown_error
```

含义：

> Icon 已经落实，但检查后不能正常使用。

例如：

```text
icon_check + not_found
→ 数据库存在 Icon，但真实原图不存在

icon_check + invalid
→ 文件内容损坏或不合法

icon_check + unavailable
→ 当前存在但不能正常使用
```

---

## 26.3 homepage_config

允许：

```text
not_found
unavailable
invalid
io_error
permission_denied
unknown_error
```

不再设计：

```text
invalid_yaml
yaml_parse_failed
bookmarks_file_not_found
```

具体错误进入：

```text
technical_detail
```

---

## 26.4 bookmark_write

允许：

```text
conflict
io_error
permission_denied
unavailable
unknown_error
```

第一版暂不允许：

```text
network_error
timeout
```

原因：

当前 Homepage Adapter 的最终 Bookmark 写入本质上是 PIR 对本地配置进行写入，而不是远程网络行为。

如果未来 Homepage Adapter 改为远程 API，再根据真实需求增加。

---

## 26.5 bookmark_save

允许：

```text
success
```

表示整条 Bookmark 保存流程完整成功。

---

# 27. Notification context 采用固定语义 JSON【冻结】

Notification `context` 用于记录：

> 这次事件本身的轻量历史快照。

固定表达四类信息：

```text
actor
→ 谁干的

action
→ 干了什么

result
→ 结果怎么样

related
→ 涉及哪些对象 / 资源
```

基础结构：

```json
{
  "actor": "...",
  "action": "...",
  "result": "...",
  "related": []
}
```

`context` 不应无限增加顶层字段。

如果未来确实需要新的通用语义，再正式修改约定，而不是开发过程中任意塞入新的 JSON Key。

---

# 28. context 与外层分类字段职责不同【冻结】

外层：

```text
category
event_type
result_code
```

用于：

- 分类；
- 检索；
- 文案匹配；
- 程序判断。

`context` 用于：

> 保存这次事件当时的简洁业务快照。

因此 `context.result` 可以是简短事件描述，但不替代正式：

```text
result_code
```

例如：

```text
category = bookmark
event_type = icon_check
result_code = not_found
```

同时 context 可以记录：

```json
{
  "actor": "browser_extension",
  "action": "save_bookmark",
  "result": "stopped_at_icon_check",
  "related": []
}
```

两者职责不同，不视为重复字段。

---

# 29. context 不保存具体技术错误【冻结】

具体技术错误继续进入：

```text
technical_detail
```

例如：

```text
context
→ 谁做了什么、最终停在哪里、涉及什么

technical_detail
→ Permission denied / parser error / HTTP 错误摘要等
```

`context` 不承担完整日志职责。

---

# 30. related 不是数据库外键【冻结】

`related` 的定义：

> **记录事件发生当时涉及到了什么。**

它不是：

- 外键集合；
- 永久对象引用系统；
- 必须拥有 Icon ID 的对象列表；
- 用于以后重新定位全部业务对象的关系模型。

因此：

```text
有稳定 ID
→ 可以记录 ID

没有稳定 ID
→ 允许直接记录 URL / 路径 / 其他原始标识
```

例如网络图标尚未保存为 Icon Object 时：

```text
只有 URL
没有 Icon ID
```

仍然可以正常进入 `related`。

---

# 31. related 使用 type / value / label 小结构【冻结】

当前结构：

```json
[
  {
    "type": "...",
    "value": "...",
    "label": "..."
  }
]
```

含义：

## type

表示：

> 这个 related 项是什么类型。

例如：

```text
icon
url
source
bookmark
file
```

---

## value

表示：

> 当时最有意义的识别值。

可以是：

```text
Icon ID
URL
文件相对路径
Source 标识
其他必要原始值
```

---

## label

可选的人类可读名称 / 显示名称。

例如：

```text
Docker
GitHub
Homepage Bookmark
```

`label` 保存的是：

> 事件发生当时的显示快照。

以后正式对象即使改名，旧 Notification 仍可以显示当时名称。

---

# 32. related 的 type 不表达结果【冻结】

不设计：

```text
url_failed
icon_missing_target
source_download_failed
```

这种把“对象是什么”和“结果怎样”揉在一起的类型。

例如网络下载失败：

```json
{
  "type": "url",
  "value": "https://example.com/icon.svg"
}
```

外层同时通过：

```text
event_type = icon_resolve
result_code = network_error
```

表达失败语义。

因此：

```text
type
→ 对象 / 资源种类

result_code
→ 结果类别
```

职责保持分离。

---

# 33. context 数据库约束方向【冻结方向】

Notification 必须能够说明：

```text
谁干的
干了什么
结果怎样
涉及哪些
```

因此当前方向：

```text
context TEXT NOT NULL
```

并要求内容为合法 JSON。

SQLite 可采用：

```sql
CHECK(json_valid(context))
```

JSON 顶层结构与：

```text
actor
action
result
related
```

的业务约束由程序层负责，不在 SQL 中构造复杂 JSON Schema CHECK。

---

# 34. technical_detail 延续 v0.6 定义【延续冻结】

正式字段名继续：

```text
technical_detail
```

含义：

> 实际技术错误摘录，或程序生成的技术诊断说明。

规则继续：

```text
成功
→ 通常 NULL

已知失败
→ 有必要技术信息则保存，没有则允许 NULL

unknown_error
→ 必须尽可能保留 technical_detail
```

Notification 不保存完整 Stack Trace。

完整调试细节继续交给程序日志。

---

# 35. Notification 当前字段方向【更新】

经过本轮覆盖后，Notification 当前主体收缩为：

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

明确删除：

```text
sequence
notification_sequence
last_sequence
notification_id
row_id（作为第二套额外身份的概念）
```

其中当前 `id` 是 Notification 自身唯一的 SQLite 内部整数主键，不再同时维护第二套业务身份。

---

# 36. 当前整体 Notification 写入逻辑【冻结】

```text
某业务操作完成 / 首次失败
↓
确定 category
↓
确定 event_type
↓
确定合法 result_code
↓
生成轻量 context JSON
↓
如有技术信息：
生成 technical_detail
↓
提交 Notification Queue
↓
单 Notification Writer
↓
SQLite INSERT
↓
成功
↓
独立执行历史超限清理
```

Queue Full：

```text
丢弃当前 Notification
+
记录轻量诊断
+
不阻塞主业务
```

SQLite 最终写入失败：

```text
记录程序日志
+
放弃当前 Notification
+
不重试 / 不回队 / 不转 Pending
```

---

# 37. 当前仍待继续细化

本轮之后，Notification 仍有以下事项需要继续确认：

1. Notification 最终 SQL Schema；
2. `id INTEGER PRIMARY KEY` 的最终 SQL 细节；
3. `created_at` 的最终时间存储格式；
4. `category / event_type / result_code` 最终 SQL CHECK；
5. Notification INDEX；
6. Notification 全局总上限具体数值；
7. 各 category 默认上限具体数值；
8. 超限清理是每次 INSERT 后同步执行，还是采用轻量延后维护；
9. Notification Queue 默认容量；
10. Queue Writer 的启动 / 停止生命周期；
11. 应用正常退出时是否做短暂 Queue drain；
12. `actor / action / result / related` 的首批正式值约定；
13. `related.type` 首批正式类型是否需要做业务层枚举；
14. `icon / thumbnail / source / system` 首批 event_type；
15. 其他 category 的 `event_type × result_code` 合法组合；
16. Notification 用户可读标题 / 摘要 / 建议的模板映射。

其中：

```text
Queue 具体容量
category 具体保留数量
全局总上限
```

属于实现参数，不应重新上升为核心架构争议。

---

# 38. 本轮核心结论

## Notification 身份进一步简化

```text
不再维护 category-local sequence
不再维护 notification_sequence
```

只使用：

```text
SQLite 内部整数 id
```

---

## 并发写入

```text
业务线程
↓
有限内存 Notification Queue
↓
单 Notification Writer
↓
SQLite
```

Notification 不需要自己设计复杂多线程写入竞争协议。

---

## 通用保险丝

```text
Queue 有上限
Queue Full 时丢弃 Notification
主业务不阻塞
日志记录异常
```

不为 Queue 做持久化与崩溃重放。

---

## Writer 写失败

```text
SQLite busy_timeout
↓
仍失败
↓
日志 + 丢弃
```

不重试、不回队、不转 Pending、不递归生成 Notification。

---

## category

```text
bookmark
icon
thumbnail
source
system
```

按业务领域分类，不按技术模块分类。

---

## event_type

表示：

> 正式业务步骤 / 事件名称。

Bookmark 首批：

```text
icon_resolve
icon_check
homepage_config
bookmark_write
bookmark_save
```

---

## result_code

采用少量通用词典：

```text
success
unknown_error
timeout
not_found
unavailable
invalid
conflict
permission_denied
unsupported
io_error
network_error
```

不使用泛化 `failed`。

专有码仅在具有明确独立业务意义时新增。

---

## context

固定表达：

```text
actor
+
action
+
result
+
related
```

`related` 使用：

```text
type
value
label（可选）
```

它保存事件发生时的轻量快照，不承担数据库外键职责。

---

# 39. 当前原则总结

本轮继续沿用 Personal Icon Repository 2.0 的轻量化方向：

> **能由 SQLite 自身、单 Writer 和简单 Queue 解决的问题，不额外构建复杂分布式 / 高并发模型。**

同时明确：

> **不为某个低概率刁钻异常建立精细恢复系统，但对整个机制普遍适用的失控风险，应提供简单统一的保险丝。**

Notification 的目标仍然是：

```text
记录发生过什么
+
让用户知道哪一步出现了什么结果
+
保留足够轻量的事件背景与技术诊断
```

而不是演变为：

- 完整日志系统；
- 持久消息队列；
- 高可靠事件总线；
- 复杂工作流系统。

---

本记录作为后续 Notification 最终 SQLite Schema、Notification Writer 实现、通知中心清理策略、其他 category 事件枚举继续细化的直接输入。
