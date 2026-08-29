# Personal Icon Repository 2.0
# Notification 数据模型补充决策记录 v0.6

> 文档类型：阶段性架构 / 数据模型决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_Pending与Notification补充决策记录_v0.5.md`  
> 用途：补充冻结 Notification 的业务身份、分类内序列、已读状态、时间字段、轻量上下文、技术细节，以及 `category / event_type / result_code` 的约束方向  
> 状态：本轮讨论结论整理  
> 日期：2026-08-18

---

# 1. 本轮讨论范围

本轮从 v0.5 之后继续细化 Notification，主要确认：

- Notification 是否采用全局整数 ID；
- “大类 + 整数 ID”如何落地；
- 每个大类是否拥有自己的 sequence；
- sequence 与通知数量上限如何解耦；
- 是否需要额外 `row_id`；
- 是否需要独立的分类 sequence 计数表；
- 已读 / 未读如何保存；
- Notification 需要哪些时间字段；
- Notification 是否需要 `context`；
- `context` 与 `technical_detail` 的职责边界；
- `technical_detail` 的 NULL 规则；
- `category` 是否做数据库枚举约束；
- `event_type` 是否做数据库枚举约束；
- `result_code` 如何做数据库约束；
- `event_type + result_code` 的合法组合由哪一层负责。

---

# 2. Notification 不采用单一全局业务整数 ID【冻结】

Notification 不使用：

```text
1
2
3
4
...
```

作为唯一的业务通知编号。

原因：

不同 Notification 大类的产生频率可能差异很大。

例如：

```text
bookmark
→ 可能高频产生大量成功 / 失败通知

icon
→ 相对低频

system
→ 更低频
```

如果所有大类共用一个全局 sequence：

```text
bookmark-10001
bookmark-10002
icon-10003
bookmark-10004
system-10005
```

虽然技术上可行，但人工查看时会比较混乱。

因此采用：

> **大类 + 大类内部整数 sequence**

的业务身份模型。

---

# 3. 每个 category 拥有独立 sequence【冻结】

示例：

```text
bookmark-1
bookmark-2
bookmark-3
...

icon-1
icon-2
...

thumbnail-1
thumbnail-2
...

system-1
...
```

数据库中不直接保存完整字符串：

```text
bookmark-8653
```

而是分别保存：

```text
category = bookmark
sequence = 8653
```

需要显示业务通知 ID 时，由程序动态拼接：

```text
bookmark + "-" + 8653
↓
bookmark-8653
```

这样更利于：

- 按大类检索；
- 按 sequence 定位；
- 保持字段职责单一；
- 避免重复保存可推导字符串。

---

# 4. sequence 与通知数量上限完全解耦【冻结】

Notification 的 sequence：

> 只负责身份编号。

它不代表：

> 当前数据库里实际存在多少条通知。

例如：

```text
bookmark.last_sequence = 8653
```

但由于分类上限，数据库中可能只保留最近 100 条：

```text
bookmark-8554
...
bookmark-8653
```

因此：

```text
sequence
→ 历史编号，只增不减

category 当前记录数
→ 由 Notification 表中的实际记录决定

category limit
→ 决定当前最多保留多少条
```

三者相互独立。

---

# 5. 分类上限不依赖 sequence【冻结】

例如：

```text
bookmark 分类上限 = 100
```

插入：

```text
bookmark-8654
```

后，如果 Bookmark 当前实际记录数变成 101：

```text
删除 bookmark 分类中最旧的一条
↓
重新回到 100 条
```

不根据：

```text
sequence = 8654
```

判断保留数量。

因此：

> 通知保留上限只统计当前实际存在的记录。

---

# 6. sequence 不因旧通知删除而回收【冻结】

旧通知由于：

- category 上限；
- 全局总上限；
- 用户清理；

而被删除时：

```text
sequence
```

不回收、不重排。

例如：

```text
bookmark 当前已生成到 8653
```

即使旧通知已经全部删除：

```text
下一条仍然是 bookmark-8654
```

而不是重新回到：

```text
bookmark-1
```

这样可以避免通知业务编号重复使用。

---

# 7. notification_sequence 独立计数表【冻结】

为了避免通过：

```text
COUNT(*)
```

或：

```text
MAX(sequence) + 1
```

推导下一个编号，增加一张极小的计数表：

```text
notification_sequence
────────────────────────
category
last_sequence
```

例如：

```text
bookmark    8653
icon          38
thumbnail    127
system        14
```

---

## 7.1 notification_sequence 最小字段【冻结】

正式方向：

```text
category       TEXT PRIMARY KEY
last_sequence  INTEGER NOT NULL
```

不增加：

```text
id
created_at
updated_at
```

这张表只负责：

> 维护每个 Notification 大类历史上最后使用的 sequence。

---

# 8. Notification 不保存完整业务 ID 字符串【冻结】

不增加：

```text
notification_id = bookmark-8653
```

这种冗余字段。

只保存：

```text
category
sequence
```

程序需要展示时动态组成：

```text
bookmark-8653
```

---

# 9. 不增加额外 row_id【冻结】

Notification 不增加：

```text
row_id INTEGER PRIMARY KEY AUTOINCREMENT
```

原因：

当前没有其他业务表需要通过单字段外键引用 Notification。

真正的通知身份已经明确为：

```text
category + sequence
```

因此额外 `row_id` 只会形成一套没有业务用途的内部身份。

当前采用：

```text
PRIMARY KEY (category, sequence)
```

作为 Notification 的复合主键。

---

# 10. Notification 当前身份模型【冻结】

```text
notification
────────────────────────
category
sequence
...
```

唯一身份：

```text
PRIMARY KEY(category, sequence)
```

例如：

```text
category = bookmark
sequence = 8653
```

业务展示 ID：

```text
bookmark-8653
```

---

# 11. 已读 / 未读模型【冻结】

Notification 只保存：

```text
is_read
```

规则：

```text
0 = 未读
1 = 已读
```

SQLite 方向：

```sql
is_read INTEGER NOT NULL DEFAULT 0
CHECK (is_read IN (0, 1))
```

不保存：

```text
read_at
```

原因：

当前产品只需要判断：

> 这条通知是否已读。

没有明确业务需求需要保存：

> 用户具体在什么时间阅读了这条通知。

---

# 12. Notification 时间字段【冻结】

只保存：

```text
created_at
```

它表示：

> 这条 Notification 正式创建并写入通知中心的时间。

不增加：

```text
updated_at
occurred_at
read_at
```

`created_at` 同时用于：

- 通知列表排序；
- category 超限时判断最旧通知；
- 全局通知超限时判断最旧通知。

Notification 是一次性历史事件，创建后通常不需要修改其事件内容。

---

# 13. Notification 必须拥有轻量 context【冻结】

Notification 增加：

```text
context
```

用于保存：

> 这条历史事件的最小业务上下文 / 轻量事件快照。

原因：

Notification 是历史记录。

如果完全依赖当前业务数据实时查询：

- 对象可能已经改名；
- Bookmark 可能已经换组；
- 对象可能已经删除；
- 当前状态可能已经与事件发生时不同。

因此 Notification 必须保留足够的信息，让用户以后仍然知道：

```text
谁 / 什么对象
做了什么
涉及什么目标
```

---

## 13.1 context 示例【冻结方向】

例如 Bookmark：

```json
{
  "name": "GitHub",
  "href": "https://github.com",
  "group": "Development",
  "icon_id": "I_A82F19C3"
}
```

它只是一份轻量历史快照。

它不是：

- 完整 Final Bookmark Payload；
- 完整 Bookmark 对象副本；
- 完整日志；
- 完整调试数据。

---

# 14. Notification context 不做数据库硬长度限制【冻结】

数据库层：

```text
context TEXT NULL
```

不设置固定长度 `CHECK`。

但是业务层明确：

> `context` 必须保持轻量。

它只需要保存：

```text
谁 / 什么对象
做了什么
目标是什么
必要的最小识别信息
```

不应该把完整业务对象全部复制进 Notification。

具体大小边界以后根据实际 Notification 类型细化。

---

# 15. context 与 technical_detail 职责分离【冻结】

两者不能混为一谈。

## context

表示：

> 当时发生这件事的最小业务背景。

主要用于：

- 历史展示；
- 识别对象；
- 还原最基本事件上下文。

---

## technical_detail

表示：

> 当时实际产生的技术错误摘录，或程序生成的技术诊断说明。

例如：

```text
Permission denied: /integrations/homepage/bookmarks.yaml
```

或：

```text
YAML parse error at line 18, column 14
```

因此：

```text
context
= 发生在谁 / 什么对象身上

technical_detail
= 具体发生了什么技术问题
```

---

# 16. technical_detail 字段名正式保留【冻结】

正式字段名：

```text
technical_detail
```

不改为：

```text
detail
```

原因：

`detail` 容易与 UI 层的人类可读说明混淆。

`technical_detail` 明确表示：

> 技术诊断信息。

---

# 17. technical_detail NULL 规则【冻结】

字段方向：

```text
technical_detail TEXT NULL
```

规则：

### 成功事件

通常：

```text
technical_detail = NULL
```

### 已知失败

如果存在有意义的技术信息：

```text
保存
```

如果没有额外技术细节：

```text
允许 NULL
```

### unknown_error

如果：

```text
result_code = unknown_error
```

程序层必须：

> 尽可能保存 `technical_detail`。

这样即使错误暂时无法归类，用户仍然能够看到实际错误内容并进行搜索 / 排查。

---

# 18. Notification 不保存完整 Stack Trace【延续冻结方向】

Notification 不作为完整日志系统。

推荐：

```text
Notification
→ 保存关键错误行 / 几行 / 技术说明

Log
→ 保存完整 Stack Trace 与调试上下文
```

避免 Notification 被大量内部堆栈信息淹没。

---

# 19. category 数据库枚举约束【冻结】

`category` 是稳定的大类。

例如当前方向：

```text
bookmark
icon
thumbnail
source
system
```

具体首批枚举可在后续 Schema 完整冻结时统一确认。

数据库层：

```text
category TEXT NOT NULL
+
CHECK(category IN (...))
```

以后真正新增大类：

```text
修改正式枚举
+
执行 Schema 迁移
```

不允许程序自由写入任意 category。

---

# 20. event_type 数据库枚举约束【冻结】

`event_type` 同样属于：

> 程序正式定义的事件类型。

因此：

```text
event_type TEXT NOT NULL
+
CHECK(event_type IN (...))
```

不允许自由文本。

例如 Bookmark 当前讨论中的事件方向：

```text
bookmark_saved
icon_create_failed
icon_check_failed
homepage_yaml_failed
bookmark_write_failed
```

具体最终枚举仍需随着 Bookmark / Homepage Adapter 流程继续冻结。

新增正式 `event_type`：

```text
新增程序处理
+
更新数据库枚举
+
执行 Schema 迁移
```

---

# 21. result_code 数据库枚举约束【冻结】

`result_code` 同样不是自由文本。

数据库应限制：

> 所有正式合法 `result_code` 的全集。

例如可能包括：

```text
success
unknown_error
invalid_yaml
permission_denied
file_not_found
timeout
...
```

具体最终全集后续继续根据正式业务流程整理。

---

# 22. event_type + result_code 组合不在 SQL 中完全展开【冻结】

虽然：

```text
result_code
```

可以被多个 `event_type` 复用，

但：

> 不是任意 event_type 都可以搭配任意 result_code。

例如：

```text
homepage_yaml_failed
```

可以允许：

```text
invalid_yaml
file_not_found
read_failed
permission_denied
unknown_error
```

而：

```text
icon_create_failed
```

可能允许：

```text
download_failed
unsupported_format
filename_conflict
storage_failed
unknown_error
```

不允许出现：

```text
event_type = homepage_yaml_failed
result_code = download_failed
```

这种语义错误组合。

---

## 22.1 数据库与程序职责【冻结】

数据库负责：

```text
category
event_type
result_code
```

每一个字段自身必须属于正式枚举。

程序层负责：

```text
event_type
→ allowed_result_codes
```

的合法组合校验。

不在 SQLite 中建立一个非常庞大、难以维护的组合 `CHECK`。

---

# 23. result_code 的 success / unknown_error 规则【延续冻结】

成功：

```text
result_code = success
```

不用：

```text
NULL
```

无法分类的错误：

```text
result_code = unknown_error
```

不用：

```text
NULL
```

因此当前方向：

```text
result_code TEXT NOT NULL
```

---

# 24. Notification 当前字段方向

本轮讨论后，Notification 主体已经收缩到：

```text
notification
────────────────────────────
category
sequence
event_type
result_code
context
technical_detail
is_read
created_at
```

其中：

```text
PRIMARY KEY(category, sequence)
```

---

# 25. 当前 notification_sequence

```text
notification_sequence
────────────────────────────
category
last_sequence
```

约束方向：

```text
category
→ TEXT PRIMARY KEY

last_sequence
→ INTEGER NOT NULL
```

不增加额外字段。

---

# 26. 当前整体 Notification 逻辑

```text
某业务事件完成 / 首次失败
↓
确定 category
↓
确定 event_type
↓
确定合法 result_code
↓
提取轻量 context
↓
如有技术信息：
生成 technical_detail
↓
取得该 category 的下一个 sequence
↓
写入 Notification
↓
检查：

category 上限
+
Notification 全局总上限
↓
必要时删除最旧历史通知
```

sequence 的增长：

```text
与实际保留数量无关
```

---

# 27. 本轮明确不需要的字段

当前明确不加入：

```text
row_id
notification_id
read_at
updated_at
occurred_at
result
```

其中：

```text
notification_id
→ category + sequence 可动态生成

result
→ event_type + result_code 已足够表达结果
```

---

# 28. 当前仍待继续细化

本轮之后，Notification 仍有以下事项需要继续逐项冻结：

1. `notification_sequence.last_sequence` 的初始值；
2. sequence 分配时的 SQLite 原子性 / 并发规则；
3. `last_sequence` 是否需要 `CHECK(last_sequence >= 0)`；
4. `sequence` 是否需要正整数约束；
5. Notification 首批正式 `category` 枚举；
6. Bookmark 首批正式 `event_type` 枚举；
7. 各 `event_type` 对应允许的 `result_code`；
8. `result_code` 首批正式全集；
9. `context` 是否始终允许 NULL；
10. 不同 category 的 context 最小字段约定；
11. Notification 全局总上限具体数值；
12. 各 category 默认上限具体数值；
13. 超限删除时的精确顺序；
14. 用户手动清空某个 category 后，sequence 是否继续保留（当前方向：继续保留，不重置）；
15. notification 与 notification_sequence 的事务边界；
16. `created_at` 的最终时间存储格式；
17. Notification 最终 SQL Schema / INDEX。

以上继续采用：

> 一次只讨论一个问题，逐项冻结。

---

# 29. 本轮核心结论

## Notification 身份

```text
业务身份
=
category + category-local sequence
```

数据库保存：

```text
category
sequence
```

不保存完整业务 ID。

---

## Sequence

```text
每个 category 独立递增
+
不因旧通知清理而回收
+
不参与通知数量上限计算
```

单独通过：

```text
notification_sequence
```

维护最后编号。

---

## 主键

```text
PRIMARY KEY(category, sequence)
```

不增加额外：

```text
row_id
```

---

## Notification 内容

```text
category
sequence
event_type
result_code
context
technical_detail
is_read
created_at
```

---

## Context

```text
轻量历史事件快照
```

数据库不做硬长度限制。

业务层限制其只保存最小必要背景。

---

## Technical Detail

```text
实际技术错误摘录 / 技术诊断说明
```

允许 NULL。

`unknown_error` 时必须尽可能保留。

---

## 枚举

数据库层枚举约束：

```text
category
event_type
result_code
```

但：

```text
event_type + result_code
```

的合法组合由程序层维护，不构造庞大的 SQL 组合约束。

---

本记录作为后续 Notification 最终 SQLite Schema、通知清理机制、Bookmark 错误枚举和通知中心 UI 继续细化的直接输入。
