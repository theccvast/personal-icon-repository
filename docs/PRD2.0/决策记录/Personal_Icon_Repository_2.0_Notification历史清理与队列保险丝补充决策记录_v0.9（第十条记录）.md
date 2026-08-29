# Personal Icon Repository 2.0
# Notification 历史清理与队列保险丝补充决策记录 v0.9

> 文档类型：阶段性架构 / Notification 写入调度 / 历史保留策略决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_Notification时间与枚举约束补充决策记录_v0.8.md`  
> 用途：继续收口 Notification 的已读状态、历史容量约束、清理触发机制、队列池、保险丝与临时计数器设计  
> 状态：本轮讨论结论整理  
> 日期：2026-08-18

---

# 1. 本轮讨论范围

本轮在 v0.8 已冻结的 Notification 主体结构、时间与枚举规则基础上，继续确认：

- `is_read` 的数据库语义与约束；
- Notification 全局历史上限与各 category 上限的关系；
- category 上限是否允许为 `0`；
- 历史清理是否区分已读 / 未读；
- 历史上限是否属于实时硬限制；
- 清理应在每条写入后执行，还是在批次结束后执行；
- Notification Queue 与系统级保险丝之间的关系；
- 是否允许多个固定 Queue 循环使用；
- Writer 与 Receiver 如何并行工作；
- Queue 临时 category 计数器的职责；
- Notification 历史配置值继续保存在哪里；
- 现有旧实现中“每写一条立即 trim”的逻辑应如何被 2.0 替代。

---

# 2. 与 v0.8 的关系

v0.8 已冻结当前 Notification 主体：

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

并冻结：

```text
created_at
→ UTC Unix 毫秒时间戳

id
→ INTEGER PRIMARY KEY
→ 不使用 AUTOINCREMENT

最旧记录判断
→ ORDER BY created_at ASC, id ASC
```

本轮不改变上述结构。

本轮主要补充：

```text
Notification 历史容量
+
批次清理
+
固定 Queue 池
+
系统级保险丝
+
临时 category 计数器
```

---

# 3. is_read 使用 SQLite 整数布尔值【冻结】

`is_read` 正式定义为：

```text
0 = unread
1 = read
```

SQLite 字段方向：

```sql
is_read INTEGER NOT NULL DEFAULT 0
CHECK (is_read IN (0, 1))
```

新 Notification 默认：

```text
is_read = 0
```

用户查看或主动执行标记已读后：

```text
is_read = 1
```

---

# 4. is_read 只表示阅读状态【冻结】

`is_read` 只表示：

> 用户是否已经看过或明确标记过该 Notification。

不表示：

- 问题是否解决；
- Pending 是否处理完成；
- 对应业务是否已经恢复；
- 事件是否仍然有效。

Notification 本身记录的是已经发生的事件快照。

因此用户将 Notification 标记为已读，不改变：

```text
category
event_type
result_code
context
technical_detail
created_at
```

等事件事实。

当前不增加：

```text
read_at
read_by
read_count
```

等额外字段。

项目为个人轻量仓库，不需要把 Notification 阅读行为升级为审计模型。

---

# 5. Notification 历史容量采用全局上限 + category 上限【冻结】

Notification 历史保留数量采用两层用户配置：

```text
global notification retention limit

+

category retention limits
```

当前正式 category：

```text
bookmark
icon
thumbnail
source
system
```

每个 category 均拥有自己的历史保留上限。

例如：

```text
global = 500

bookmark  = 150
icon      = 100
thumbnail = 100
source    = 100
system    = 50
```

具体默认数字不在本阶段冻结。

---

# 6. category 上限合计不得超过全局上限【冻结】

核心联合约束：

```text
Σ category_limit <= global_limit
```

也就是说：

```text
bookmark_limit
+ icon_limit
+ thumbnail_limit
+ source_limit
+ system_limit
<= global_limit
```

全局上限的职责是：

> Notification 历史总容量预算。

各 category 上限的职责是：

> 这份历史容量预算如何分配给不同通知大类。

由于各 category 最终都受各自上限约束，并且所有 category 上限总和不超过 global limit，因此日常历史清理不需要再执行第二轮全局 trim。

---

# 7. category 上限不得为 0【冻结】

每个 category 的历史保留上限必须：

```text
category_limit >= 1
```

不允许：

```text
category_limit = 0
```

原因：

`0` 会让“历史保留数量”这一配置事实上变成：

> 不保留该 category 的 Notification。

这已经属于：

```text
是否启用某一类通知
```

而不是：

```text
保留多少历史通知
```

二者语义必须分离。

如果未来需要允许用户彻底关闭某个 Notification category，应新增独立的 category-level enable / disable 配置，而不能通过 retention limit = 0 间接表达。

---

# 8. global_limit 至少能够容纳每个 category 一条记录【冻结】

由于：

```text
每个 category_limit >= 1
```

因此必然有：

```text
global_limit >= 正式 category 数量
```

当前正式 category 数量为 5，因此当前配置校验应保证全局上限至少能够满足所有 category 的最小分配。

这一结果可以由：

```text
Σ category_limit <= global_limit
```

自然推出，不需要另建复杂规则。

---

# 9. Notification 历史清理不区分已读与未读【冻结】

无论：

```text
is_read = 0
```

还是：

```text
is_read = 1
```

都属于一条正式 Notification 记录。

因此 category 超限时：

> 不保护未读，不优先删除已读。

清理统一按：

```sql
ORDER BY created_at ASC, id ASC
```

删除最旧的超额记录。

也就是说：

```text
旧未读 Notification
```

同样可能因为用户自己设置的历史上限较小而被自动清理。

---

# 10. 设置页面只负责提示，不替用户保护未读历史【冻结】

如果用户把 Notification 历史上限设置得过低，设置页面可以提示：

> 通知历史上限过低时，较早的未读通知也可能被自动清理。

但只要配置符合正式约束：

```text
category_limit >= 1
Σ category_limit <= global_limit
```

系统不应进一步阻止用户保存。

历史容量大小最终由用户自己决定。

---

# 11. Notification 历史上限是“最终保留上限”，不是瞬时硬上限【冻结】

Notification retention limit 的正式语义：

> 一轮 Queue 写入与清理完成后，最终允许保留多少条历史记录。

它不是：

> 数据库在任何瞬间都绝对不能超过的数量。

因此写入过程中允许出现短暂超限。

例如：

```text
bookmark_limit = 100

写入前：
98

本轮 Queue 新增：
20

写入过程中允许：
99
100
101
...
118
```

这一过程不属于异常。

Queue 批次写入完成后再统一清理：

```text
118
↓
删除最旧超额记录
↓
最终回到 100
```

---

# 12. 不再每写入一条 Notification 就立即 trim【冻结】

2.0 正式不采用：

```text
INSERT 1 条
↓
立即 COUNT / trim

INSERT 下一条
↓
再次 COUNT / trim
```

这种逐条清理模式。

历史清理改为：

```text
Queue 批次写入完成
↓
统一执行一次 category 清理
```

因此允许写入期间短暂超过 retention limit。

---

# 13. Queue 是写入批次边界【冻结】

Notification 不再只理解为一个无限等待队列。

系统使用多个固定 Queue 槽位构成一个循环队列池。

每个 Queue 代表：

> 一次 Notification 写入批次。

例如：

```text
Queue 0
Queue 1
Queue 2
...
Queue N-1
```

这些 Queue 固定存在并循环复用。

---

# 14. Queue 数量与单 Queue 容量是系统内部参数【冻结】

当前阶段不冻结具体数值。

概念上存在：

```text
queue_capacity
→ 单个 Queue 最多接收多少条 Notification

queue_count
→ 固定存在多少个 Queue 槽位
```

例如仅作理解：

```text
queue_capacity = 100
queue_count = 10
```

则理论最大等待空间为：

```text
100 × 10
```

但这些数字目前不是用户设置。

当前由系统内部决定。

未来只有实际运行证明需要调优时，才考虑进一步开放配置。

---

# 15. Queue 与保险丝不是同一个限制【冻结】

必须明确区分：

```text
Queue
```

和：

```text
Fuse / 保险丝
```

Queue 负责：

> 一个批次能够暂存多少 Notification。

保险丝负责：

> 整个 Notification 等待区允许积压到什么程度。

因此：

```text
单 Queue 满
```

不代表立即触发保险丝。

单 Queue 满后：

```text
封存当前 Queue
↓
切换到下一个可用 Queue
↓
继续接收 Notification
```

只有当：

```text
所有固定 Queue 都已占用
```

且接收端无法找到新的可用 Queue 时，才真正达到保险丝。

---

# 16. 固定 Queue 使用环形循环【冻结】

Queue 使用固定编号：

```text
0
1
2
...
N-1
```

按顺序循环复用：

```text
0 → 1 → 2 → ... → N-1 → 0 → 1 → ...
```

Queue 编号没有业务意义。

它只是固定槽位编号。

接收端和 Writer 都按顺序前进，不动态无限创建 Queue。

---

# 17. 同一时刻只有一个 Queue 被 Writer 写入【冻结】

Notification Writer 继续保持：

> 单 Writer 串行写入 SQLite。

即同一时刻只有一个 Queue 处于：

```text
writing
```

Writer 不同时处理多个 Queue。

这样可以继续保持：

- SQLite Notification 写入简单；
- Queue 间顺序稳定；
- 同一毫秒下 `id` 作为第二排序条件的行为稳定；
- 不引入 Notification 多 Writer 并发复杂度。

---

# 18. 接收端与 Writer 可以并行【冻结】

虽然 Writer 同时只处理一个 Queue，但 Notification Receiver 可以同时向另一个 Queue 接收新 Notification。

例如：

```text
Queue 0
→ writing

Queue 1
→ receiving

Queue 2 ~ Queue N-1
→ free / waiting
```

Writer 写 Queue 0 时，不阻塞 Queue 1 继续接收。

因此：

> 接收和数据库写入解耦，但数据库实际写入仍保持单 Writer。

---

# 19. Queue 最小状态模型【冻结方向】

当前 Queue 至少需要表达：

```text
free
receiving
waiting
writing
```

语义：

```text
free
→ 空闲，可被接收端重新使用

receiving
→ 当前正在接收 Notification

waiting
→ 已封存，等待 Writer

writing
→ 当前由 Writer 写入 SQLite
```

写入和清理完成后：

```text
writing
↓
reset
↓
free
```

Queue 随后可以再次被循环利用。

当前不设计更复杂状态机。

---

# 20. 单 Queue 满后的交接规则【冻结】

当当前 receiving Queue 达到：

```text
queue_capacity
```

时：

```text
当前 Queue
receiving → waiting
```

然后接收端尝试切换到下一个固定 Queue。

如果下一个 Queue：

```text
free
```

则：

```text
free → receiving
```

并继续接收。

如果下一个固定槽位仍被占用，则继续按环形顺序判断是否存在可用 Queue。

当整个 Queue 池不存在任何 free Queue 时，才触发系统级保险丝。

---

# 21. 保险丝触发条件【冻结】

保险丝的正式触发条件：

> 接收端需要新的 Queue，但固定 Queue 池中已经没有任何 `free` Queue。

例如：

```text
Queue 0 ~ Queue 9
全部处于：

receiving
waiting
writing
```

此时新的 Notification 不再强行塞入已有 Queue，也不动态创建第 11 个 Queue。

而是：

```text
触发保险丝
↓
丢弃新 Notification
↓
主业务继续
```

---

# 22. 保险丝属于系统总量兜底，而不是特定错误恢复【冻结】

保险丝不是为了某一种低概率故障设计。

它属于：

> Notification 子系统统一的总容量安全边界。

它防止：

- Writer 长时间落后；
- 异常代码短时间疯狂产生 Notification；
- Notification 等待区无限吃内存；
- 通知系统反过来拖死核心业务。

因此保险丝必须存在。

但当前不为某种特定崩溃场景增加：

- Queue 持久化；
- 队列恢复；
- 重放；
- 去重；
- 精细恢复机制。

---

# 23. 保险丝触发后丢弃新 Notification，不阻塞主业务【冻结】

当 Queue 池已经满载：

```text
没有 free Queue
```

新 Notification：

```text
直接丢弃
```

核心业务：

```text
继续执行
```

不能因为 Notification 子系统拥堵，让：

- Bookmark；
- Icon 保存；
- 缩略图；
- Source；
- 其他核心任务

被阻塞。

Notification 属于附属事件记录能力，不应成为主业务硬依赖。

---

# 24. 保险丝不是永久熔断【冻结】

触发保险丝后，不需要建立复杂的持久熔断状态机。

只要 Writer 后续完成一个 Queue：

```text
writing
↓
完成写入与清理
↓
free
```

接收端重新发现存在：

```text
free Queue
```

即可自然恢复接收 Notification。

因此保险丝语义为：

> 当前积压已经达到安全上限，暂时拒绝新增 Notification。

而不是：

> Notification 系统永久关闭，等待人工恢复。

---

# 25. 每个 Queue 拥有临时 category 计数器【冻结】

每个 Queue 自己维护一组内存临时计数：

```text
bookmark_count
icon_count
thumbnail_count
source_count
system_count
```

例如某一 Queue：

```text
总 Notification = 73

bookmark  = 31
icon      = 12
thumbnail = 20
source    = 7
system    = 3
```

这些数字只表示：

> 这个 Queue 本轮成功接收 / 写入了多少条各 category Notification。

---

# 26. 临时计数器不写数据库【冻结】

Queue category counter：

- 只存在内存；
- 不进入 Notification 表；
- 不新增统计表；
- 不做持久化；
- 不做崩溃恢复；
- Queue reset 时归零。

它不是历史业务数据。

---

# 27. 临时计数器只是清理参考，不是数据库事实来源【冻结】

必须明确：

```text
counter = 8
```

不能直接解释成：

> 数据库应该删除 8 条。

它只表示：

> 这一批新增了 8 条某 category Notification。

Queue 写入完成后，清理程序使用计数器判断：

```text
哪些 category 在本批次发生过新增
```

然后再结合：

```text
数据库当前实际数量
+
用户 category retention limit
```

计算真正需要清理多少。

例如：

```text
bookmark_limit = 100
Queue counter bookmark = 8
数据库当前 bookmark = 106
```

最终：

```text
需要删除 6 条
```

而不是删除 8 条。

---

# 28. Queue 批次完成后再执行历史清理【冻结】

Writer 完整处理一个 Queue 后：

```text
Queue 全部 Notification 已写 SQLite
↓
读取该 Queue 临时 category counter
↓
仅检查本批次涉及过的 category
↓
查询数据库实际数量
↓
比较对应 category_limit
↓
删除最旧超额记录
↓
Queue reset
↓
free
```

没有在本批次出现新增的 category：

> 不需要执行无意义的 COUNT / trim。

---

# 29. 清理时仍以数据库实际数量为准【冻结】

清理程序的最终事实来源：

```text
SQLite 当前 Notification 实际记录数
```

而不是：

```text
Queue counter
```

因此 Queue counter 只负责降低无意义检查范围。

数据库实际数量与 retention limit 决定：

```text
excess = current_count - category_limit
```

只有：

```text
excess > 0
```

时才执行删除。

---

# 30. 超额记录统一删除最旧记录【冻结】

历史清理继续沿用 v0.8：

```sql
ORDER BY created_at ASC, id ASC
```

规则：

```text
created_at 更早
→ 更旧

created_at 相同
→ id 更小
→ 稳定意义上更旧
```

无论已读未读，都按这一规则清理。

---

# 31. Notification 历史配置继续使用现有 settings 体系【冻结】

当前仓库已经存在：

```text
settings
id = 1
```

的单例设置模型。

Notification 历史保留配置继续放入现有：

```text
settings
```

体系。

不新建：

```text
notification_settings
```

等独立配置表。

同时继续沿用现有：

```text
GET /api/settings
PATCH /api/settings
```

设置读写入口与程序层字段校验方式。

---

# 32. 现有 notification_retention_limit 升级为全局历史上限【冻结方向】

当前代码已有：

```text
notification_retention_limit
```

2.0 中它可以继续承担：

> Notification 全局历史保留上限。

并新增各正式 category 的 retention 配置。

字段具体最终命名留到最终 Settings Schema / Migration 时统一确定。

当前先冻结语义，而不冻结最终列名。

---

# 33. category retention 联合约束由程序层负责【冻结】

单个 retention 字段可以在 SQLite 侧保证：

```text
>= 1
```

但：

```text
Σ category_limit <= global_limit
```

属于跨字段业务约束。

正式交由现有 Settings 更新逻辑在程序层校验。

保存失败时：

```text
整次设置更新不落库
```

不建立复杂数据库跨列 Trigger。

---

# 34. Queue 容量与 Queue 数量暂不进入普通用户 Settings【冻结】

当前：

```text
queue_capacity
queue_count
```

属于系统安全参数。

它们不是：

> 用户想保留多少 Notification 历史。

因此当前不进入普通设置页面。

也不与：

```text
notification_retention_limit
```

绑定。

未来如果实际运行证明需要用户或高级用户调优，再单独开放。

---

# 35. 对现有旧实现的覆盖【冻结】

当前仓库旧 Notification 实现采用：

```text
insert_notification()
↓
每插入一条
↓
_trim()
↓
读取 notification_retention_limit
↓
立即删除超限记录
```

2.0 正式不继续这一行为。

新方向覆盖为：

```text
Notification 进入固定 Queue 池
↓
单 Writer 按 Queue 顺序写 SQLite
↓
每个 Queue 自带临时 category counter
↓
Queue 批次完整写入
↓
仅检查本批次涉及的 category
↓
结合数据库实际数量和 settings 中 category_limit
↓
统一删除最旧超额记录
↓
Queue reset / 循环复用
```

---

# 36. 当前 Queue / Fuse 最终模型

```text
业务线程产生 Notification
        ↓
当前 receiving Queue
        ↓
未满
        └─→ 继续接收

已满
        ↓
当前 Queue → waiting
        ↓
寻找下一个 free Queue
        ↓
存在
        └─→ free → receiving

不存在
        ↓
保险丝触发
        ↓
丢弃新的 Notification
        ↓
主业务继续


与此同时：

单 Notification Writer
        ↓
一次只处理一个 waiting Queue
        ↓
writing
        ↓
串行 INSERT SQLite
        ↓
读取本 Queue category counters
        ↓
按数据库实际数量执行 category trim
        ↓
Queue reset
        ↓
free
        ↓
继续下一个 waiting Queue
```

---

# 37. 当前冻结结论汇总

本轮正式冻结：

1. `is_read` 使用 `INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0,1))`。
2. `is_read` 只表示阅读状态，不表示业务解决状态。
3. 不新增 `read_at`。
4. Notification 历史容量采用全局上限 + category 上限。
5. 所有 category 上限之和不得超过全局上限。
6. 每个 category 上限必须 `>= 1`。
7. `0` 不用于表达“关闭该类通知”。
8. 历史清理不区分已读 / 未读。
9. 用户自己决定 retention limit，设置页只负责必要提示。
10. retention limit 是最终保留上限，不是瞬时硬上限。
11. 写入过程中允许暂时超限。
12. 不再每 INSERT 一条就立即 trim。
13. Queue 是 Notification 批次边界。
14. 使用固定数量 Queue 槽位循环复用。
15. Queue 编号按 `0 ~ N-1` 环形循环。
16. 同一时刻只有一个 Queue 被 Writer 写入 SQLite。
17. Receiver 与 Writer 可以同时工作。
18. 当前 Queue 满后封存为 waiting，并切换到下一个 free Queue。
19. Queue 池没有 free Queue 时触发系统级保险丝。
20. 保险丝触发后丢弃新的 Notification，但不阻塞主业务。
21. Writer 释放 Queue 后系统自然恢复，不设计复杂永久熔断状态。
22. Queue 容量与 Queue 数量目前属于内部安全参数。
23. 每个 Queue 维护 category 临时计数器。
24. 临时计数器只存在内存，不落数据库。
25. 临时计数器只是历史清理参考，不是最终删除数量。
26. Queue 写入完成后，根据 counter 只检查本批涉及的 category。
27. 最终超额数量以 SQLite 实际数量和 category limit 为准。
28. 清理继续使用 `created_at ASC, id ASC`。
29. Notification 历史配置继续使用现有单例 `settings` 体系。
30. `notification_retention_limit` 升级为全局历史容量方向。
31. 各 category retention limit 继续存入 settings。
32. retention 联合约束由程序层校验。
33. Queue 容量 / Queue 数量暂不进入普通用户 Settings。
34. 2.0 覆盖旧实现中“每写一条立即 `_trim()`”的行为。

---

# 38. 后续仍需继续细化

下一阶段可以继续讨论：

1. Notification Queue 的默认：
   - `queue_capacity`
   - `queue_count`
   是否需要现在给出系统默认值，还是继续留到实现阶段。

2. Queue Manager 的并发保护方式：
   - Receiver 切换 Queue 时如何避免多个生产线程同时抢占同一个 `free` Queue；
   - 是否统一通过一个极轻量锁保护 Queue 状态与接收指针。

3. Notification Writer 的唤醒机制：
   - Condition；
   - Event；
   - 其他轻量方式。

4. Queue 内部 Notification 的具体内存对象结构。

5. 保险丝触发 / 恢复时程序日志如何避免刷屏。

6. 各 category retention setting 的最终字段命名与默认值。

7. Notification 表最终 INDEX。

8. Notification 最终 SQL Schema。

9. 其他 category：
   - `icon`
   - `thumbnail`
   - `source`
   - `system`
   的首批 `event_type` 与合法 `result_code`。

---

# 39. 当前阶段判断

经过 v0.7、v0.8、v0.9 三轮收口后，Notification 已经从早期的：

```text
简单数据库记录
+
category sequence
+
逐条 trim
```

进一步稳定为：

```text
业务事件快照
+
固定 category / event_type / result_code
+
JSON context
+
有限固定 Queue 池
+
单 Writer
+
系统级保险丝
+
批次 category 计数
+
批次结束统一历史清理
+
现有 settings 体系承载用户 retention 配置
```

当前已经不需要继续增加：

- Notification sequence；
- notification_sequence 表；
- Queue 持久化；
- 队列重放；
- 多 Writer；
- 每条写入即时 trim；
- 未读保护清理；
- 独立 Notification Settings 表。

后续设计继续遵循：

> **优先通过简单、统一、可预测的机制覆盖普遍风险；不为低概率、刁钻异常提前增加复杂恢复系统。**
