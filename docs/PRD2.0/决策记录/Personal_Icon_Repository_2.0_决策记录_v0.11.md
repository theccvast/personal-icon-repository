# Personal Icon Repository 2.0 决策记录 v0.11

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.10.md`  
> 日期：2026-08-18

---

# 1. 本轮讨论范围

本轮继续收口 Notification Queue / Writer 的最后一组运行时边界，主要确认：

- Writer 采用通知式唤醒时，是否应该在第一条 Notification 到达后立即抢占 Queue；
- 未满 Queue 如何避免毫秒级频繁切换；
- 低频场景只有一条 Notification 时如何保证最终仍会落库；
- Writer 如何按固定 Queue 池顺序处理；
- `receive_index` / `write_index` 如何维护环形顺序；
- 单条 Notification INSERT 失败是否影响整个 Queue；
- 失败 Notification 是否重新进入普通 Queue；
- 最终仍无法写入的 Notification 由谁兜底；
- Notification 专题是否继续深入，还是回到项目整体设计。

---

# 2. Notification Writer 采用通知式唤醒【冻结】

Notification Writer 不采用持续空转轮询。

当系统出现新的待写 Notification 时，通过通知式机制唤醒 Writer。

概念流程：

```text
Notification 到达
↓
进入当前 receiving Queue
↓
系统由“无待写工作”变为“存在待写工作”
↓
唤醒 Writer
```

具体使用：

```text
Condition
Event
或其他等价轻量同步原语
```

属于实现阶段选择。

当前冻结的是：

> Writer 应通过事件通知获得工作，而不是持续占用 CPU 轮询 Queue。

---

# 3. Writer 被唤醒不等于立即抢占 receiving Queue【冻结】

Writer 收到唤醒信号，只表示：

> 当前已经存在需要处理的 Notification。

不表示：

> 当前 receiving Queue 必须立即被切换为 writing。

如果第一条 Notification 刚刚进入 Queue，而 Writer 几乎同时获得 CPU：

```text
Queue
0 → 1 条
↓
Writer 被唤醒
```

Writer 不应立刻抢走这一 Queue。

否则容易出现：

```text
Queue 0 只有几条
→ writing
→ Queue 1 开始 receiving

Queue 0 很快写完
→ Writer 又立刻抢 Queue 1

Queue 2
Queue 3
...
```

形成毫秒级频繁 Queue 切换，失去批次写入意义。

---

# 4. receiving Queue 增加短暂 batch window【冻结】

未满的 receiving Queue 拥有一个很短的：

```text
batch_window
```

它表示：

> 该 Queue 从第一条 Notification 到达开始，允许继续聚合 Notification 的最大等待时间。

第一条 Notification 到达：

```text
Queue 由空变为非空
↓
记录 batch deadline
↓
唤醒 Writer
```

在 deadline 到达前：

```text
Receiver 继续向当前 Queue 接收 Notification
```

Writer 即使已经醒来，也不立即抢占该 Queue。

---

# 5. batch_window 是最大等待时间，不是最低数量要求【冻结】

`batch_window` 不表示：

> 必须积攒到某个数量才能写入。

它只表示：

> 最长允许给这一批 Notification 多长的聚合机会。

因此未满 Queue 有两个正式写入触发条件：

```text
Queue 满
OR
batch_window 到期
```

任意一个先发生，都允许 Writer 接管。

---

# 6. 只有一条 Notification 时也必须按时写入【冻结】

如果一段时间内只有一条 Notification：

```text
第 1 条进入
↓
唤醒 Writer
↓
Queue 未满
↓
期间没有第二条
↓
batch_window 到期
↓
Writer 接管 Queue
↓
写入 SQLite
```

因此不会出现：

> Writer 为了等待更多 Notification 而无限等待。

低频通知最多只额外等待一个很短的 `batch_window`。

---

# 7. Queue 满时不等待 batch_window【冻结】

如果 receiving Queue 在 deadline 前已经达到容量：

```text
receiving
↓
Queue Full
↓
waiting
```

则立即成为正式待写批次。

Writer 不需要等待原 batch deadline。

即：

```text
Queue Full
→ 立即可写
```

---

# 8. waiting Queue 优先于未满 receiving Queue【冻结】

如果同时存在：

```text
较早的 waiting Queue
+
较新的 receiving Queue
```

Writer 必须优先处理较早的 waiting Queue。

不得为了处理一个已到 batch deadline 的较新 Queue，而越过之前已经封存的 Queue。

原则：

> 先处理已经形成的较早批次，再处理后续批次。

---

# 9. 固定 Queue 池维护 receive_index 与 write_index【冻结】

固定环形 Queue 池维护两个独立运行时指针：

```text
receive_index
```

表示：

> Receiver 当前使用 / 下一步接收的 Queue。

```text
write_index
```

表示：

> Writer 当前应该检查 / 下一步处理的最早 Queue。

两个指针只存在运行时内存。

不写数据库。

---

# 10. Receiver 按环形顺序前进【冻结】

固定 Queue 编号：

```text
0
1
2
...
N-1
```

Receiver 只沿：

```text
0 → 1 → 2 → ... → N-1 → 0
```

循环。

当前 receiving Queue 被：

- Writer 接管；
- 或 Queue 满后封存；

Receiver 再切换到下一个可用 Queue。

不动态无限创建新的 Queue。

---

# 11. Writer 严格按 write_index 顺序处理【冻结】

Writer 不通过 Queue 数字大小判断新旧。

例如：

```text
write_index = 8
```

则当前批次顺序可能是：

```text
8 → 9 → 0 → 1
```

而不是因为：

```text
0 < 8
```

就认为 Queue 0 更旧。

Writer 按 `write_index` 维护的环形顺序处理。

不得跨过较早 Queue 去处理较新 Queue。

---

# 12. 当前不增加额外 batch sequence【冻结】

不为 Queue 批次增加：

```text
batch_id
batch_sequence
```

固定 Queue 池已经拥有：

```text
receive_index
+
write_index
+
单 Writer
+
环形顺序
```

足以维护批次先后。

当前不再建立一套新的批次编号系统。

---

# 13. Writer 可以接管尚未满的 receiving Queue【冻结】

如果：

```text
write_index
```

已经指向当前最早的非空 receiving Queue，并且：

```text
batch_window 已到期
```

则 Writer 可以直接接管这一 Queue。

接管发生时：

```text
receiving → writing
```

同时 Receiver 切换到新的 free Queue：

```text
free → receiving
```

此后：

```text
旧 Queue
→ Writer 独占

新 Queue
→ Receiver 继续接收
```

Writer 不与 Receiver 同时修改同一个 Queue。

---

# 14. Writer 被唤醒后可以连续排空已有批次【冻结】

Writer 被唤醒后，不要求：

```text
只处理一个 Queue
↓
立即重新休眠
```

而是：

```text
处理当前最早可写 Queue
↓
完成
↓
继续检查下一个最早 Queue
↓
如果仍有可写工作
→ 继续处理
```

只有确认：

```text
没有 waiting Queue
+
当前最早 receiving Queue 尚未达到可写条件
```

才进入等待。

---

# 15. 单条 Notification 写入失败不得终止整个 Queue【冻结】

Writer 处理一个 Queue 时，如果其中某一条 Notification INSERT 失败：

```text
A 成功
B 失败
C
D
E
...
```

不能因为 B 失败就停止整个 Queue。

Writer 必须继续处理：

```text
C
D
E
...
```

原则：

> 单条 Notification 的持久化失败只影响这一条 Notification，不扩大成整个批次失败。

---

# 16. 失败 Notification 不重新进入普通 receiving Queue【冻结】

单条 Notification INSERT 失败后，不重新塞回：

```text
正常 receiving Queue
```

原因：

如果一条持续无法写入的 Notification 不断回队：

```text
Queue 1 失败
↓
Queue 4
↓
再次失败
↓
Queue 7
↓
再次失败
...
```

可能形成无界循环，并持续消耗 Notification Queue 容量。

因此：

> Writer 写失败项不得重新进入正常 Queue 生命周期。

---

# 17. 单条失败允许一次 Writer 内部兜底重试【冻结】

为了避免一次极短暂状态导致 Notification 直接丢失，当前允许一个非常轻量的单次兜底：

```text
第一次 INSERT 失败
↓
放入当前 Writer / 当前批次的一次性 retry_once 暂存
↓
继续处理本 Queue 剩余 Notification
↓
正常项全部处理完成
↓
对 retry_once 项最多再尝试一次
```

这一机制：

- 不持久化；
- 不重新排队；
- 不形成长期 Retry 系统；
- 不创建 Pending Issue。

---

# 18. retry_once 第二次仍失败则正式放弃【冻结】

如果第二次仍然失败：

```text
记录 Application Log
↓
放弃该 Notification
```

明确不做：

```text
第三次重试
无限重试
重新进入 Queue
死信数据库表
Pending Issue
新的 Notification
```

---

# 19. Application Log 是 Notification 子系统自身故障的最后兜底【冻结】

Notification 的职责是：

> 记录业务中已经发生的事件。

如果 Notification 自己无法写入数据库，不能再要求 Notification 系统继续记录：

> Notification 写入失败。

否则会产生递归错误链。

因此正式定义：

> Application Log 是 Notification 子系统自身运行失败的最终诊断边界。

最终失败日志应保存足够的排查信息，例如：

```text
时间
category
event_type
result_code
必要的 context 摘要
实际 SQLite / Writer 异常
```

不要求保存完整 Notification 历史副本。

---

# 20. 不建立 Notification Dead Letter Queue【冻结】

当前明确不增加：

```text
notification_failed
notification_dead_letter
failed_notification
notification_retry
```

等数据库表或持久消息队列。

也不把 Notification 写入失败转成：

```text
pending_issue
```

原因：

Notification 不是核心业务数据，不值得为了极少量最终失败记录再建立第二套可靠事件系统。

---

# 21. category counter 以实际成功落库为最终参考【冻结】

Queue 的临时 category counter 用于：

> 帮助批次结束后的历史清理判断哪些 category 实际新增。

因此最终有效计数必须以：

```text
成功写入 SQLite
```

为准。

例如：

```text
本批 bookmark Notification = 10
```

其中：

```text
9 条成功
1 条 retry_once 后仍失败
```

则该批对数据库实际新增：

```text
bookmark = 9
```

历史清理应以实际成功数量 / SQLite 实际状态为依据。

counter 仍然不是最终删除数量，数据库真实记录数仍是最终事实来源。

---

# 22. Notification 专题当前正式收口【冻结】

经过 v0.6 ～ v0.11 多轮细化，Notification 已经明确：

```text
数据结构
枚举职责
context / technical_detail
时间与 ID
已读状态
历史保留
category retention
批次清理
固定 Queue 池
Writer
Receiver
batch window
环形顺序
保险丝
counter 生命周期
单条写入失败
最终日志兜底
```

对于 Personal Icon Repository 2.0 当前定位：

> 一个轻量个人图标仓库

以上设计已经足以支撑第一版实现。

因此当前不再继续把 Notification 扩展为：

- 高可靠消息系统；
- 独立事件总线；
- 完整审计日志；
- 死信系统；
- 持久 Retry 系统；
- 高吞吐多 Writer 消息队列。

---

# 23. 以下 Notification 项目降级为实现阶段参数

以下事项不再继续作为当前核心架构讨论主线：

```text
queue_capacity 的具体数值
queue_count 的具体数值
batch_window 的具体毫秒数
Condition / Event 的具体选择
线程同步原语的具体代码
retry_once 的具体等待间隔
Notification INDEX 的最终微调
具体性能毫秒指标
```

需要实现时再根据语言、运行模型和测试结果确定。

---

# 24. 后续新增 Notification 枚举采用按业务补充原则【冻结】

当前没有必要一次性凭空设计完整：

```text
icon
thumbnail
source
system
```

所有 `event_type × result_code`。

后续讨论对应业务模块时：

```text
出现真实需要通知用户的业务事件
↓
再补充对应 category / event_type / result_code
```

避免为了追求“枚举完整”提前创造大量没有真实业务用途的事件类型。

---

# 25. 对旧决策的覆盖说明

较早 v0.7 曾采用：

```text
SQLite busy_timeout
↓
仍失败
↓
日志 + 直接丢弃
```

并明确不再重试。

本轮增加了一个更轻量的新边界：

```text
第一次失败
↓
当前 Writer 内部 retry_once
↓
第二次仍失败
↓
Application Log + 丢弃
```

因此：

> v0.11 关于单条 Notification 写失败的一次性兜底规则，覆盖 v0.7 中“busy_timeout 后立即丢弃、不做任何重试”的旧结论。

其余“不回普通 Queue、不转 Pending、不无限重试、不递归生成 Notification”的原则继续保持。

---

# 26. 本轮最终冻结结论

1. Writer 采用通知式唤醒，不持续空转轮询。
2. 唤醒表示“有工作”，不等于立即抢走 receiving Queue。
3. receiving Queue 拥有短暂 `batch_window`。
4. `batch_window` 是最大聚合等待时间，不是最低数量要求。
5. Queue 满或 `batch_window` 到期，任一条件先满足即可写入。
6. 即使只有一条 Notification，deadline 到期后也必须写入。
7. waiting Queue 优先于后续 receiving Queue。
8. 固定 Queue 池维护 `receive_index` 与 `write_index`。
9. Receiver 与 Writer 都沿固定环形顺序前进。
10. Writer 不跨过较早批次。
11. 不增加额外 batch sequence。
12. Writer 可以在 deadline 到期后接管未满 receiving Queue。
13. Writer 被唤醒后可以连续处理当前已经可写的多个 Queue。
14. 单条 Notification 写失败不终止整个 Queue。
15. 失败项不重新进入普通 receiving Queue。
16. 失败项允许当前 Writer 内部最多一次 `retry_once`。
17. 第二次仍失败则 Application Log + 丢弃。
18. Application Log 是 Notification 子系统自身故障的最终兜底。
19. 不建立 Notification Dead Letter Queue。
20. 不把 Notification 写失败转成 Pending Issue。
21. category counter 以实际成功落库为有效新增参考。
22. Notification 专题当前正式收口。
23. 后续 Notification 细节以实现参数和按业务补充枚举为主，不再继续扩大架构设计。

---

# 27. 下一阶段

Notification 专题结束后，设计主线回到 Personal Icon Repository 2.0 整体。

结合现有未决设计清单与后续已经完成的 Pending / Notification 决策，下一项优先进入：

> **`icon` 核心表最终 SQLite Schema / Constraints。**

原因：

`icon` 是 Icon Object 的数据库核心，其最终 Schema 会直接影响：

```text
同步
Local Search
Trash
Missing
Thumbnail
Stable URL
Candidate 保存
Bookmark
完整性检查
```

后续讨论应优先确认 Icon Object 本身的最终数据边界，而不是继续扩展 Notification。
