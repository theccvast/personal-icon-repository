# Personal Icon Repository 2.0
# Notification 时间与枚举约束补充决策记录 v0.8

> 文档类型：阶段性架构 / 数据模型 / 约束规则决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_Notification写入与结构补充决策记录_v0.7.md`  
> 用途：继续收口 Notification 的时间字段、内部 ID、最旧记录判定、数据库枚举约束，以及 category / event_type / result_code 的组合与文案映射规则  
> 状态：本轮讨论结论整理  
> 日期：2026-08-18

---

# 1. 本轮讨论范围

本轮在 v0.7 已冻结的 Notification 基础结构上继续细化，主要确认：

- `created_at` 使用什么存储格式；
- `created_at` 应表示事件形成时间还是数据库写入时间；
- Notification 内部 `id` 是否需要 `AUTOINCREMENT`；
- 同一时间戳下如何稳定判断哪条 Notification 更旧；
- `category / event_type / result_code` 应在数据库约束到什么程度；
- 跨字段合法组合应由数据库还是程序层负责；
- `event_type` 是否必须全局唯一；
- 不同 `category` 是否允许复用相同 `event_type`；
- 文案匹配应使用哪些字段作为键。

---

# 2. 与 v0.7 的关系

v0.7 已冻结 Notification 当前主体：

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

并已经撤销：

```text
sequence
notification_sequence
last_sequence
```

本轮不改变上述主体结构，而是继续明确：

- `id` 的真实职责；
- `created_at` 的具体含义与存储方式；
- 最旧记录的稳定排序规则；
- 三个正式枚举字段的数据库 / 业务层约束边界。

本轮同时对 v0.7 中：

```text
event_type + result_code
```

的组合校验表达进行升级。

正式改为：

```text
category
→ allowed_event_types

(category, event_type)
→ allowed_result_codes
```

原因是本轮确认：

> 不同 category 可以复用相同的 event_type 名称。

---

# 3. created_at 使用 UTC Unix 毫秒时间戳【冻结】

Notification：

```text
created_at
```

正式采用：

```text
UTC Unix timestamp in milliseconds
```

SQLite 字段方向：

```sql
created_at INTEGER NOT NULL
```

例如：

```text
1787077245123
```

数据库不直接保存：

```text
2026-08-18 20:20:45
```

这种带显示格式含义的时间字符串。

原因：

- Notification 主要需要排序、历史清理和界面显示；
- 整数时间戳排序简单直接；
- 数据库存储统一时间点，不承担用户时区显示职责；
- UI 根据用户当前时区负责格式化显示；
- 不需要让 SQLite 处理夏令时、地区时区等显示问题。

---

# 4. created_at 在 Notification 快照形成时确定【冻结】

`created_at` 表示：

> **该 Notification 对应事件形成的时间。**

而不是：

> Notification Writer 实际 INSERT SQLite 的时间。

流程：

```text
业务事件完成 / 首次失败
↓
生成 Notification 快照
↓
此时确定 created_at
↓
进入 Notification Queue
↓
单 Writer 稍后写入 SQLite
```

因此 Queue 等待本身不会改变 Notification 的事件时间。

当前不增加：

```text
written_at
inserted_at
```

等第二套写入时间字段。

如果未来真实业务需要区分事件发生时间和数据库落盘时间，再单独升级。

---

# 5. Notification id 使用 SQLite INTEGER PRIMARY KEY【冻结】

Notification 内部 ID 正式采用：

```sql
id INTEGER PRIMARY KEY
```

程序不手动生成该 ID。

INSERT 时省略 `id`，由 SQLite 自动分配。

`id` 的职责仅为：

- 当前 Notification 表中的内部唯一身份；
- 数据库内部定位；
- `created_at` 完全相同时提供稳定的第二排序条件。

`id` 不承担：

- 面向用户的业务编号；
- 永久历史编号；
- category-local sequence；
- 真实事件发生时间。

---

# 6. Notification id 不使用 AUTOINCREMENT【冻结】

当前明确不使用：

```sql
id INTEGER PRIMARY KEY AUTOINCREMENT
```

而只使用：

```sql
id INTEGER PRIMARY KEY
```

原因：

Notification 已经明确不需要：

> 历史上曾经使用过的整数 ID 永远不得复用。

旧 Notification 被清理后，其历史内部 ID 没有业务意义。

因此没有必要为了永久禁止 ROWID 复用而额外维护 `AUTOINCREMENT` 状态。

当前也不人为限定一段较小的 ID 范围。

SQLite `INTEGER PRIMARY KEY` 使用足够大的整数空间，Notification 无需额外设计：

```text
1 ~ 100000
```

之类的人工范围。

---

# 7. id 不表示真实事件先后【冻结】

必须明确：

```text
created_at
→ 主要表示事件时间先后

id
→ 表示当前数据库中的写入顺序辅助值
```

因此：

```text
id 更小
```

不能单独解释成：

> 这个业务事件一定更早发生。

只有在：

```text
created_at 完全相同
```

时，才使用 `id` 决定稳定的第二顺序。

由于 Notification 已冻结为：

```text
有限 Queue
↓
单 Notification Writer
↓
SQLite
```

所以同一时间戳下，Writer 的串行 INSERT 能够提供稳定的数据库写入顺序。

---

# 8. 最旧 Notification 的稳定判定规则【冻结】

正式定义：

```text
最旧 Notification
=
created_at 最小
+
created_at 相同时 id 最小
```

SQL 排序：

```sql
ORDER BY created_at ASC, id ASC
```

规则：

1. `created_at` 更小 → 更旧；
2. `created_at` 相同 → `id` 更小视为更旧；
3. 排序结果最前面的记录就是稳定意义上的“最旧记录”。

例如：

```text
id     created_at
38     10000
39     10000
40     10001
```

清理顺序：

```text
38
↓
39
↓
40
```

如果两个事件真实发生时间细到毫秒以下，但最终得到完全相同的 `created_at`：

系统不尝试恢复已经不存在的更高精度事件先后信息。

此时统一采用：

> **更早进入 SQLite 的 Notification 作为更旧记录。**

这已经满足 Notification 历史超限清理的稳定性需求。

---

# 9. category / event_type / result_code 均为正式枚举字段【冻结】

三个字段继续保持：

```text
category
event_type
result_code
```

数据库类型均为：

```text
TEXT NOT NULL
```

并分别使用 SQLite `CHECK` 保证：

> 写入值必须属于系统正式登记过的枚举集合。

例如当前 category：

```text
bookmark
icon
thumbnail
source
system
```

当前通用 result_code：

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

Bookmark 当前 event_type：

```text
icon_resolve
icon_check
homepage_config
bookmark_write
bookmark_save
```

最终完整 `event_type CHECK` 需要等其他 category 的首批 event_type 一并确认后再形成最终 SQL。

---

# 10. 数据库只约束“单个值是否合法”【冻结】

SQLite 负责：

```text
category 是不是正式 category

event_type 是不是正式 event_type

result_code 是不是正式 result_code
```

例如避免写入：

```text
bookmak
icon_chek
time_out
```

这种拼写错误或未经登记的自由值。

数据库不负责判断：

```text
这个 category 能不能使用这个 event_type

这个 category + event_type 能不能搭配这个 result_code
```

这些属于业务组合规则。

---

# 11. 跨字段合法组合由程序业务层维护【冻结】

不在 SQL 中构造庞大的：

```sql
CHECK (
  (...) OR
  (...) OR
  (...) OR
  ...
)
```

交叉组合约束。

原因：

- category / event_type / result_code 会继续扩展；
- 将全部组合硬编码进 SQL 会迅速膨胀；
- 每新增一个正常业务组合都可能迫使数据库 Schema 迁移；
- 这类组合本质上属于业务规则，不属于字段本身的数据合法性。

因此正式边界：

> **数据库约束单字段枚举合法性；程序层约束多个枚举之间的业务组合合法性。**

---

# 12. 不允许使用自由字符串绕过正式枚举【冻结】

如果现有正式 result_code 已经能够表达错误：

必须使用现有通用结果码。

例如：

```text
Connection reset by peer
HTTP 502
TLS connection closed
```

统一优先归类：

```text
network_error
```

具体错误进入：

```text
technical_detail
```

不允许运行时临时写入：

```text
github_download_connection_reset
homepage_yaml_line_38_error
some_random_error
```

如果未来确认某种结果具有独立业务意义，必须：

```text
正式新增枚举
+
更新 Schema / 程序规则
```

而不是绕过约束写任意字符串。

---

# 13. event_type 不要求全局唯一【冻结】

本轮确认：

> **event_type 只需要在所属 category 中语义明确，不要求跨整个 Notification 系统全局唯一。**

因此不同 category 可以复用相同 event_type 名称。

例如未来可以同时存在：

```text
bookmark + icon_check
icon     + icon_check
```

虽然子类名称相同，但其业务上下文不同：

```text
bookmark + icon_check
→ Bookmark 保存流程中的 Icon 检查步骤

icon + icon_check
→ Icon 业务领域自身的一次 Icon 检查事件
```

---

# 14. 不强制 event_type 带 category 前缀【冻结】

既然 category 已经明确表达业务大类，则不强制创造：

```text
bookmark_icon_check
icon_icon_check
thumbnail_icon_check
```

这种全局唯一名称。

否则：

```text
category
```

已经表达一次大类，`event_type` 又重复表达一次，会造成名称冗余。

因此继续采用：

```text
category
→ 大类

event_type
→ 大类内部较详细的子类 / 正式步骤

result_code
→ 通用结果类别
```

---

# 15. event_type 合法性映射升级为 category 作用域【冻结】

由于 event_type 可以跨 category 复用，程序层规则不能再只维护：

```text
event_type
→ allowed_result_codes
```

正式改为两层：

```text
category
→ allowed_event_types
```

以及：

```text
(category, event_type)
→ allowed_result_codes
```

例如：

```text
bookmark
→ icon_resolve
→ icon_check
→ homepage_config
→ bookmark_write
→ bookmark_save
```

以及：

```text
(bookmark, icon_check)
→ not_found
→ unavailable
→ invalid
→ unsupported
→ io_error
→ permission_denied
→ unknown_error
```

这样即使未来：

```text
icon + icon_check
```

也可以拥有自己独立的合法 `result_code` 集合。

---

# 16. 用户文案采用三元键映射【冻结】

Notification 用户可读文案不再只通过：

```text
event_type + result_code
```

匹配。

正式使用：

```text
category
+
event_type
+
result_code
```

作为业务语义键。

例如：

```text
bookmark + icon_check + not_found
→ 保存 Bookmark 失败：所使用的图标文件不存在
```

而未来：

```text
icon + icon_check + not_found
→ 图标检查发现原始文件不存在
```

两者即使复用了：

```text
icon_check
+
not_found
```

也可以拥有不同的用户文案。

实现概念上可视为：

```text
(category, event_type, result_code)
→ title / summary / suggestion
```

具体用户文案结构仍留待后续单独冻结。

---

# 17. 三层 Notification 分类模型【冻结】

当前正式语义关系：

```text
category
→ 这件事属于哪个业务大类

      ↓

event_type
→ 这个大类内部是哪一个正式步骤 / 事件子类

      ↓

result_code
→ 该事件最终属于哪一类通用结果
```

完整定位依赖三者：

```text
category + event_type + result_code
```

而：

```text
context
→ 保存本次事件具体发生时的轻量快照

technical_detail
→ 保存必要的实际技术错误 / 技术诊断摘要
```

因此五部分职责保持分离，不互相替代。

---

# 18. Notification 当前数据模型方向【更新确认】

经过 v0.7 + v0.8 后，Notification 当前模型继续为：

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

当前已经明确：

```text
id
→ INTEGER PRIMARY KEY
→ SQLite 自动分配
→ 不使用 AUTOINCREMENT

created_at
→ INTEGER NOT NULL
→ UTC Unix 毫秒时间戳
→ Notification 快照形成时确定
```

以及：

```text
最旧排序
→ ORDER BY created_at ASC, id ASC
```

---

# 19. 当前 SQL 约束方向【非最终完整 Schema】

当前可以确认的基础方向：

```sql
CREATE TABLE notification (
    id INTEGER PRIMARY KEY,
    category TEXT NOT NULL,
    event_type TEXT NOT NULL,
    result_code TEXT NOT NULL,
    context TEXT NOT NULL,
    technical_detail TEXT,
    is_read INTEGER NOT NULL,
    created_at INTEGER NOT NULL
);
```

其中最终 Schema 还需要继续补入：

- `category CHECK`；
- 完整 `event_type CHECK`；
- `result_code CHECK`；
- `json_valid(context)`；
- `is_read` 的最终布尔约束；
- INDEX；
- 其他已冻结但尚未写成最终 SQL 的字段约束。

因此本节只是当前骨架，不视为最终建表 SQL。

---

# 20. 本轮新增冻结结论汇总

本轮新增确认：

1. `created_at` 使用 UTC Unix 毫秒时间戳；
2. `created_at` 保存为 `INTEGER NOT NULL`；
3. `created_at` 在 Notification 快照形成时确定；
4. 不增加 `written_at / inserted_at`；
5. `id` 使用 `INTEGER PRIMARY KEY`；
6. `id` 由 SQLite 自动分配；
7. `id` 不使用 `AUTOINCREMENT`；
8. `id` 不承担业务编号或真实事件时间语义；
9. 最旧记录按 `created_at ASC, id ASC` 稳定判断；
10. 时间戳完全相同时，以更早写入 SQLite 的记录作为更旧记录；
11. `category / event_type / result_code` 分别做数据库正式枚举约束；
12. 数据库只约束单字段是否合法；
13. 跨字段组合合法性由程序业务层维护；
14. 不允许运行时写入任意自由字符串绕过正式枚举；
15. `event_type` 不要求全局唯一；
16. 不同 `category` 可以复用相同 `event_type`；
17. 不强制 `event_type` 携带 category 前缀；
18. 程序合法性模型采用 `category → allowed_event_types`；
19. 结果组合采用 `(category, event_type) → allowed_result_codes`；
20. 用户文案采用 `category + event_type + result_code` 三元键映射。

---

# 21. 当前仍待继续细化

结合 v0.7 与本轮结果，后续仍需继续确认：

1. `icon / thumbnail / source / system` 首批 `event_type`；
2. 其他 category 的 `(category, event_type) → allowed_result_codes`；
3. `actor / action / result / related` 的首批正式值约定；
4. `related.type` 首批正式类型是否需要业务层枚举；
5. Notification 用户可读 `title / summary / suggestion` 模板结构；
6. `is_read` 最终 SQL 表达与约束；
7. 完整 `event_type CHECK`；
8. 最终 Notification SQL Schema；
9. Notification INDEX；
10. Notification 全局总上限具体数值；
11. 各 category 默认上限具体数值；
12. 超限清理的执行时机；
13. Notification Queue 默认容量；
14. Queue Writer 启动 / 停止生命周期；
15. 应用正常退出时是否做短暂 Queue drain。

---

# 22. 当前核心原则

Notification 继续遵循：

> **用少量正式枚举完成稳定分类，用 context 保存轻量事件快照，用 technical_detail 保存必要技术细节；数据库负责基础合法性，程序负责业务组合，不为通知系统引入不必要的身份与并发复杂度。**

当前分类主线：

```text
category
↓
event_type
↓
result_code
↓
用户文案
```

当前历史排序主线：

```text
created_at
↓
相同时间时使用 id
↓
稳定决定最旧 Notification
```

