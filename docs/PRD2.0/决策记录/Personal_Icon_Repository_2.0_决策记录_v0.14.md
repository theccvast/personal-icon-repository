# Personal Icon Repository 2.0 决策记录 v0.14

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.13.md`  
> 日期：2026-08-18

---

# 1. 本轮讨论范围

本轮继续细化 Trash / Permanent Delete 生命周期，主要确认：

- Trash 保留期限如何计算；
- 是否需要 `expires_at / purge_at`；
- 修改全局保留期限后，对既有 Trash 对象如何生效；
- 危险设置修改是否需要二次确认；
- Trash 页面剩余时间如何展示；
- 到期后 UI 是否立即隐藏；
- 到期与真正物理删除之间如何区分；
- Permanent Delete 待执行队列是否持久化；
- 是否复用旧项目的周期巡检 / 调度机制；
- UI 可见性与底层资产真实存在性之间的边界。

---

# 2. `trashed_at` 只记录真实删除时间【冻结】

`trashed_at` 的唯一语义：

> 用户真正把 Icon Object 移入 Trash 的时间。

因此：

```text
trashed_at
= 事实时间
```

不用于保存：

```text
预定删除时间
当前 retention
历史 retention
预计清理时间
```

继续按全局时间规则使用：

```text
UTC Unix 毫秒时间戳
INTEGER
```

---

# 3. 不增加 `expires_at / purge_at`【冻结】

2.0 不保存：

```text
expires_at
purge_at
retention_days_at_delete
```

等派生字段。

过期时间始终动态计算：

```text
expire_time
=
trashed_at
+
当前全局 trash_retention_days
```

原则：

> 数据库存事实，不持久化会随着全局设置变化而失真的派生结果。

---

# 4. Trash 保留期限采用全局动态规则【冻结】

系统设置提供：

```text
trash_retention_days
```

作为全局 Trash 保留期限。

默认值建议继续采用：

```text
30 天
```

但具体允许的设置范围可在设置 Schema 阶段继续细化。

所有 Trash 对象都使用：

> 当前全局 retention

重新判断是否过期。

---

# 5. 修改 retention 对既有 Trash 对象立即生效【冻结】

例如：

```text
Icon A
trashed_at = 10 天前

原设置：
trash_retention_days = 30
```

如果用户修改为：

```text
trash_retention_days = 7
```

则：

```text
10 天 > 7 天
```

该 Icon 立即视为：

```text
已过恢复期限
```

不继续沿用删除时的旧 30 天规则。

原则：

> 当前全局 retention 始终是唯一权威规则。

---

# 6. 缩短 retention 属于潜在危险操作【冻结】

如果修改：

```text
30 天 → 7 天
```

可能导致现有 Trash Icon 立即失去恢复资格。

因此设置提交前必须：

```text
先根据新 retention
重新计算 Trash
↓
统计会立即过期的 Icon 数量
```

如果数量大于 0：

> 必须进入危险操作二次确认。

---

# 7. 二次确认应展示实际影响【冻结】

危险确认不只显示：

```text
是否确认修改？
```

而应明确告知：

```text
旧保留期限
新保留期限
将立即过期的 Icon 数量
这些对象将失去恢复资格
系统会开始 Permanent Delete 流程
```

示例语义：

```text
将垃圾桶保留期限从 30 天修改为 7 天。

修改后：
36 个图标将立即过期。
这些图标将无法再恢复，
系统会开始永久删除流程。
```

---

# 8. 是否二次确认按实际影响判断【冻结】

如果：

```text
缩短 retention
```

但当前 Trash 中没有对象会立即过期：

```text
立即过期数量 = 0
```

则不强制进入危险二次确认。

如果：

```text
延长 retention
```

不会立即触发永久删除，因此普通保存即可。

原则：

> 二次确认根据“是否会立即造成不可逆影响”决定，而不是单纯根据数值变大或变小。

---

# 9. retention 修改后的正式执行顺序【冻结】

危险操作二次确认成功后：

```text
1. 先提交新的 trash_retention_days
2. 新设置成为权威规则
3. 立即唤醒 Trash 巡检机制
4. 重新查询已过期 Trash Icon
5. 投递内存 Permanent Delete Queue
6. 逐个执行 Permanent Delete
```

不采用：

```text
先删除对象
最后才提交设置
```

的顺序。

---

# 10. Restore 永远按当前 retention 重新判断【冻结】

Restore 执行时，不能只看：

```text
status = trashed
```

还必须重新计算：

```text
当前服务器时间
<
trashed_at + 当前 trash_retention_days
```

只有：

```text
仍在恢复期限内
```

才允许：

```text
trashed → active
```

已经过期，即使物理文件仍存在，也不允许 Restore。

---

# 11. 页面倒计时不写数据库【冻结】

SQLite 保存毫秒时间戳，不代表 UI 必须显示毫秒。

前端根据：

```text
trashed_at
+
trash_retention_days
```

计算：

```text
remaining_time
```

页面倒计时完全属于展示逻辑。

不得：

```text
每秒 UPDATE SQLite
```

也不要求：

```text
每秒请求服务器
```

服务器只需要提供足够计算剩余时间的数据。

真正 Restore / Delete 资格仍以服务器端重新判断为准。

---

# 12. Trash 剩余时间采用渐进精度展示【冻结方向】

页面无需一直显示秒级倒计时。

推荐：

```text
较长时间
→ 天 / 小时

接近过期
→ 分钟

最后约 10 分钟
→ 实时倒计时

最后 60 秒
→ 秒级显示
```

示例：

```text
还剩 18 天
还剩 4 小时
还剩 42 分钟

09:59
09:58
...
00:59
00:58
...
00:01
```

具体 UI 阈值可在前端设计阶段微调。

---

# 13. 不提前隐藏即将过期的 Trash Icon【冻结】

不采用：

```text
剩余 10 分钟
→ 提前从 Trash 页面隐藏
```

的做法。

只要仍满足：

```text
当前时间 < expire_time
```

用户仍可：

```text
看到
恢复
手动永久删除
```

直到真正到期。

---

# 14. “到期”与“物理删除完成”正式分离【冻结】

到期并不等于：

```text
文件已经 unlink
SQLite 已 DELETE
```

到期首先代表：

> 用户生命周期结束，Restore 权利结束。

真正的物理删除可以由后台随后完成。

---

# 15. Trash 页面只展示仍有恢复资格的对象【冻结】

Trash 页面查询语义：

```text
status = trashed
AND
当前时间 < trashed_at + 当前 retention
```

满足者：

```text
用户可见
可 Restore
可手动 Permanent Delete
```

---

# 16. 已过期对象立即从 UI 消失【冻结】

一旦：

```text
当前时间 >= expire_time
```

该 Icon：

```text
立即从 Trash 页面消失
```

且：

```text
立即失去 Restore 权利
```

这不要求后台 Permanent Delete 已经完成。

---

# 17. 已过期但未物理删除是合法中间状态【冻结】

此时底层可能仍然：

```text
status = trashed
Icon 数据仍在
原文件仍在
缩略图仍在
```

但由于：

```text
已经超过当前 retention
```

它：

```text
不再对用户可见
不再允许 Restore
等待后台清理
```

不新增：

```text
expired
deleting
```

等生命周期状态。

---

# 18. 不增加 `expired` 生命周期状态【冻结】

“是否过期”是派生事实：

```text
status = trashed
+
trashed_at
+
当前 retention
+
当前服务器时间
```

因此无需持久化：

```text
status = expired
```

也无需：

```text
expired_at
```

数据库继续保持简单：

```text
active
trashed
```

---

# 19. UI 可见性与资产真实存在性正式分离【冻结】

本轮形成重要架构原则：

> **UI 是否展示一个 Icon，与该 Icon 是否已经从系统底层真正消失，是两个不同问题。**

UI 可见性：

```text
由生命周期展示资格决定
```

底层存在性：

```text
由 SQLite 记录
+
实际文件
+
Permanent Delete 是否完成
决定
```

---

# 20. Trash 到期后的完整流程【冻结】

正式流程：

```text
可恢复 Trash
↓
到期
↓
UI 立即隐藏
Restore 权利立即结束
↓
对象底层仍可能存在
↓
等待 Trash 巡检
↓
被识别为已过期
↓
进入内存 Permanent Delete Queue
↓
Worker 再次确认资格
↓
进入 local_publish_journal
↓
真正执行 Permanent Delete
↓
SQLite + 文件资产真正销毁
```

---

# 21. Permanent Delete Queue 不持久化【冻结】

待执行的 Permanent Delete Queue：

```text
仅存在内存
```

不增加：

```text
permanent_delete_queue
trash_delete_job
delete_task
```

等持久化表。

理由：

> “谁应该被删除”可以随时根据 SQLite 权威事实重新推导。

---

# 22. 真正持久化的是任务产生条件【冻结】

决定一个 Trash Icon 是否应该进入 Permanent Delete 的权威数据只有：

```text
status = trashed
trashed_at
当前 trash_retention_days
```

因此：

```text
内存 Queue 丢失
```

并不会造成任务永久丢失。

下次巡检即可重新发现。

原则：

> 任务本身不持久化，任务产生条件持久化。

---

# 23. 复用旧项目周期巡检 / 调度思想【冻结】

旧项目 SyncManager 已采用：

```text
进程内任务
+
周期扫描 SQLite
+
重新推导到期任务
+
内存排队
+
限流执行
```

2.0 Trash Cleaner 复用这一调度思想。

概念映射：

```text
旧 Sync：

last_sync_attempt_at
+ auto_sync_interval
↓
扫描 due Library
↓
内存 Sync Queue

2.0 Trash：

trashed_at
+ trash_retention_days
↓
扫描 expired Icon
↓
内存 Permanent Delete Queue
```

---

# 24. Trash Cleaner 周期巡检【冻结方向】

Trash Cleaner 采用：

```text
后台巡检线程 / 调度器
```

周期执行：

```text
扫描已过期 Trash Icon
```

基础扫描周期可参考旧项目：

```text
约 60 秒
```

具体最终值可在实现阶段调整。

不需要高频毫秒级或秒级轮询。

---

# 25. 关键事件可主动唤醒巡检器【冻结】

除周期巡检外，某些事件应：

```text
wake_event
```

主动触发立即重扫。

至少包括：

```text
程序启动后
trash_retention_days 修改成功
需要立即重评估 Trash 的操作
```

因此：

```text
危险设置修改成功
```

不需要等待下一次 60 秒巡检。

---

# 26. 设置修改不直接自己创建删除逻辑【冻结】

当：

```text
trash_retention_days
```

修改成功时：

```text
只负责唤醒统一巡检机制
```

不另外实现：

```text
settings-specific delete flow
```

这样所有过期判定始终只有一个入口：

```text
Trash Cleaner / scan_due
```

避免出现：

```text
定时清理一套
设置修改一套
启动恢复一套
```

多份重复逻辑。

---

# 27. 内存 Queue 可以丢失【冻结】

例如：

```text
Icon A 已过期
↓
进入内存 Queue
↓
还没开始执行
↓
容器崩溃
```

无需恢复这条 Queue Item。

下一次启动后：

```text
重新扫描
↓
再次发现 Icon A
↓
重新入队
```

---

# 28. 进入 Local Publish 后必须持久化恢复【冻结】

一旦 Worker 真正开始 Permanent Delete：

```text
创建 local_publish_journal
```

则已经进入：

> 跨 SQLite + 文件系统正式事务阶段。

此后如果容器崩溃：

```text
由 local_publish_journal
+
Manifest
+
backup
```

负责恢复。

因此正式区分：

```text
内存 Queue
= 可以随时丢

Local Publish Journal
= 必须持久化
```

---

# 29. Permanent Delete 正式进入 Local Icon Publish【冻结】

`local_publish_journal.operation` 增加：

```text
permanent_delete
```

Permanent Delete 需要处理：

```text
原始 Icon 文件
缩略图
SQLite Icon Object
```

因此必须采用：

```text
Journal
Manifest
backup
```

安全发布 / 删除机制。

---

# 30. Permanent Delete 不直接 unlink【冻结】

不采用：

```text
unlink 原文件
↓
DELETE icon
```

而采用：

```text
原文件 → backup
缩略图 → backup
↓
SQLite DELETE icon
+
Journal → committed
↓
COMMIT
↓
真正清理 backup
```

这样 SQLite 失败时仍可恢复原文件。

---

# 31. Permanent Delete 的 publishing 恢复规则【冻结】

如果：

```text
Journal = publishing
```

说明：

```text
正式文件可能已经移入 backup
但 SQLite 最终 DELETE 尚未成功提交
```

恢复：

```text
backup → 原 live 路径
```

Icon Object 继续保持原 Trash 状态。

---

# 32. Permanent Delete 的 committed 规则【冻结】

如果：

```text
Journal = committed
```

说明：

```text
SQLite Icon Object 已正式删除
```

此时：

```text
不恢复 backup
```

只执行：

```text
清理 backup
清理 Manifest
删除 Journal
```

---

# 33. 手动、自动、清空 Trash 共用单对象删除入口【冻结】

底层统一：

```text
permanent_delete(icon_id)
```

上层触发来源可包括：

```text
用户手动永久删除
Trash Cleaner 自动到期删除
用户“清空垃圾桶”
```

不分别实现三套删除逻辑。

---

# 34. 批量永久删除逐对象执行【冻结】

如果：

```text
100 个 Icon 到期
```

不建立一个巨大事务。

采用：

```text
逐 Icon Permanent Delete
```

例如：

```text
A 成功
B 成功
C 失败
D 继续
E 继续
```

单对象失败：

```text
不阻塞整个批次
```

---

# 35. Worker 删除前必须重新确认资格【冻结】

一个 Icon 进入内存 Queue 后，其状态或 retention 可能变化。

因此真正执行 Permanent Delete 前必须重新检查：

```text
status 仍然 = trashed
```

以及：

```text
按当前 retention
仍然已经过期
```

对于自动清理，这是必须条件。

---

# 36. Queue Item 不是删除承诺【冻结】

内存 Queue 只表示：

> 巡检时认为该 Icon 值得尝试处理。

并不代表：

```text
一定必须删除
```

Worker 运行时必须现场重新判断。

例如：

```text
30 天 → 7 天
Icon A 入队

随后：
7 天 → 30 天

Worker 轮到 A
↓
重新判断
↓
A 当前未过期
↓
跳过
```

---

# 37. Restore 与自动删除并发的时间边界【冻结】

Restore 的硬边界：

```text
当前时间 < expire_time
```

才允许。

Automatic Permanent Delete：

```text
当前时间 >= expire_time
```

才允许进入正式删除。

因此两者使用同一时间边界，不需要新增：

```text
restoring
deleting
```

生命周期状态。

---

# 38. 到期后等待巡检期间仍不可 Restore【冻结】

即使：

```text
还没被巡检器扫描
还没进入内存 Queue
还没创建 local_publish_journal
原文件还在
SQLite 记录还在
```

只要：

```text
已经超过 expire_time
```

就：

```text
不允许 Restore
```

这是用户生命周期规则，与后台执行进度无关。

---

# 39. 前端隐藏不代表数据库删除【冻结】

前端在到期后可以立即：

```text
停止展示该 Icon
```

即使底层还处于：

```text
等待巡检
等待 Queue
等待 Worker
```

阶段。

因此：

> 用户看到“已经消失”，不代表底层已经完成物理删除。

这是正常、预期设计。

---

# 40. 系统真实存在性的最终判定【冻结】

一个 Icon 真正从系统消失，必须完成：

```text
Permanent Delete
```

即：

```text
SQLite Icon Object 已 DELETE
+
原始文件已真正清理
+
缩略图等对应资产已清理
+
Local Publish Job 已收尾
```

只有此时才是：

> 底层资产真正不存在。

---

# 41. 本轮最终冻结结论

1. `trashed_at` 只记录用户进入 Trash 的真实时间。
2. 不增加 `expires_at / purge_at`。
3. 过期时间由 `trashed_at + 当前 trash_retention_days` 动态计算。
4. 修改 retention 对已有 Trash 对象立即生效。
5. 缩短 retention 导致现有对象立即过期时必须危险二次确认。
6. 二次确认必须展示受影响 Icon 数量和不可恢复后果。
7. 新 retention 提交后立即成为权威规则。
8. 设置修改成功后唤醒统一 Trash Cleaner。
9. Trash 页面只展示仍在恢复期限内的 trashed Icon。
10. 页面可采用渐进式剩余时间显示，最后约 10 分钟进入实时倒计时。
11. 倒计时只属于前端展示，不持续写 SQLite。
12. Icon 不提前隐藏，直到真正到期。
13. 到期瞬间立即从 Trash UI 消失。
14. 到期瞬间立即失去 Restore 权利。
15. 到期不等于 Permanent Delete 已完成。
16. 已过期但底层仍存在是合法中间状态。
17. 不增加 expired / deleting 生命周期状态。
18. UI 可见性与底层资产真实存在性正式分离。
19. Permanent Delete Queue 只存在内存，不持久化。
20. `status + trashed_at + 当前 retention` 是重新推导删除任务的权威依据。
21. 复用旧项目周期巡检 + 内存队列 + 限流执行思想。
22. 程序启动、retention 修改等事件可主动唤醒巡检器。
23. 内存 Queue 丢失不需要恢复，下一次扫描重新推导。
24. 真正开始 Permanent Delete 后才进入持久化 Local Publish。
25. `local_publish_journal.operation` 增加 `permanent_delete`。
26. Permanent Delete 使用 backup + Manifest + Journal，不直接 unlink。
27. `publishing` 中断则恢复旧文件。
28. `committed` 后不恢复，只清理残留。
29. 手动永久删除、自动清理、清空 Trash 共用同一个单对象删除入口。
30. 批量删除逐 Icon 执行，单对象失败不阻塞后续对象。
31. Worker 执行前必须重新确认当前状态与当前 retention 下的删除资格。
32. Queue Item 只是候选，不是必须执行的删除承诺。
33. 到期后即使尚未巡检，也不再允许 Restore。
34. 前端隐藏只代表用户不可见，不代表底层已真正删除。
35. 只有 Permanent Delete 完整收尾后，Icon 才真正从系统底层消失。

---

# 42. 下一阶段

Trash / Restore / Permanent Delete 的主生命周期已经基本闭环。

下一阶段可以继续细化：

```text
Trash Cleaner 并发上限
+
Permanent Delete 失败重试策略
+
失败后是否进入 Pending / Notification / Application Log
+
“清空垃圾桶”的批量交互
```

其中优先建议：

> 先确定 Permanent Delete 的失败语义和重试边界，再决定哪些失败需要进入 Pending 或 Notification。

这样可以避免把删除失败同时塞进多个异常处理通道。
