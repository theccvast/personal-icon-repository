# Personal Icon Repository 2.0 决策记录 v0.16

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.15.md`  
> 日期：2026-08-18

---

# 1. 本轮讨论范围

本轮继续收口 Trash / Permanent Delete 的批量执行模型，并进一步将其中的串行写入原则上升为通用架构约束。

主要确认：

- Trash 批量永久删除在 UI 与底层执行层的差异；
- 正式数据卷写操作是否允许并发；
- “清空垃圾桶”是否需要真正并发执行；
- Create / Overwrite / Permanent Delete / Repair 是否应共用同类写入边界；
- Notification Writer 与 Icon Asset Writer 是否需要互相串行；
- 是否应该建立“全局大锁”；
- 单写规则究竟是具体锁机制，还是业务级约束；
- 不同持久化业务之间是否允许并行。

---

# 2. 批量 Permanent Delete 是 UI 批量，不是底层并发【冻结】

用户在 UI 中可以一次选择多个 Icon：

```text
选择 50 个 Icon
↓
点击“永久删除”
```

或者：

```text
清空垃圾桶
```

UI 可以把它表现为一个整体批量任务，例如：

```text
正在永久删除…
12 / 50
```

但底层不允许同时对多个 Icon 执行正式数据卷删除。

正式执行模型：

```text
Icon A
→ Permanent Delete 完整结束

Icon B
→ Permanent Delete 完整结束

Icon C
→ Permanent Delete 完整结束
```

即：

> UI 可以呈现批量任务，但正式资产写入始终逐对象串行执行。

---

# 3. “清空垃圾桶”本质上只是批量投递【冻结】

假设 Trash 中有：

```text
300 个 Icon
```

用户点击：

```text
清空垃圾桶
```

经过危险操作二次确认后：

```text
300 个 Icon
↓
投递到内存 Permanent Delete Queue
```

底层采用单 Worker 顺序处理：

```text
I_A
↓
I_B
↓
I_C
↓
...
```

不创建：

```text
300 个并行删除 Worker
```

---

# 4. 单对象失败不阻塞整个批次【冻结】

批量 Permanent Delete 中：

```text
A 成功
B 成功
C 失败
D 继续
E 继续
```

单对象失败：

```text
第一次失败
→ 重试一次

第二次仍失败
→ Notification
```

随后：

```text
继续处理下一个对象
```

因此：

> 批量操作整体继续推进，不因单对象失败中断整批。

---

# 5. 正式数据卷写入采用单写安全边界【冻结】

针对 Icon Asset 正式数据卷：

```text
objects/
publish/
backup/
Manifest
```

等正式资产区域，所有会改变资产内容或存在性的操作必须串行。

例如：

```text
Create
Overwrite
Permanent Delete
明确的 Repair
```

这些都属于同一类：

> Icon Asset 持久化写业务。

该业务内部同一时刻只允许一个正式写操作进入。

---

# 6. Icon Asset 读取仍然允许并行【冻结】

以下操作仍然可以正常并发：

```text
Gallery 浏览
Viewer
外链读取
搜索
筛选
读取原文件
状态检查
完整性读取
```

原则：

```text
读
→ 默认允许并行

Icon Asset 正式写
→ 串行
```

因此并不是：

> 整个数据卷只能单线程访问。

而是：

> 会改变正式资产的写入必须受控串行。

---

# 7. 不把 Trash Cleaner 的并发问题单独设计成特殊机制【冻结】

Trash Cleaner 不单独维护：

```text
delete_concurrency = 1
```

作为一个孤立规则。

其串行行为只是：

> Icon Asset 持久化写业务内部单写约束的一种体现。

因此：

```text
Permanent Delete
```

和：

```text
Create
Overwrite
Repair
```

遵守同一个业务级写入边界。

---

# 8. 不建立整个软件共用的“全局大锁”【冻结】

虽然：

```text
Notification 写入
Icon Asset 写入
```

都属于持久化写操作，但它们是完全不同的业务。

因此不采用：

```text
一个全局 Persistent Write Lock
↓
所有写操作全部串行
```

这种设计。

否则：

```text
Permanent Delete
```

可能无意义地阻塞：

```text
Notification Writer
```

反之亦然。

---

# 9. 不同持久化业务允许并行【冻结】

例如：

```text
Notification Writer
```

和：

```text
Icon Asset Writer
```

可以同时工作。

概念上：

```text
Notification Write
        ║
        ║ 并行
        ║
Icon Asset Write
```

只要它们操作的是不同业务边界，不要求互相等待。

---

# 10. 单写规则的作用范围是“业务类别”【冻结】

正式形成：

> **业务级单写约束**

英文概念可表示为：

```text
Business-scoped Single-Writer Rule
```

它不是：

```text
Global Write Lock
```

也不是：

```text
整个软件统一一个 Writer
```

而是：

> 同一类高风险持久化写业务内部默认串行，不同业务之间彼此独立，可以并行运行。

---

# 11. Notification Writer 是一个业务级单写实例【冻结】

Notification 业务已经具有：

```text
单 Writer
内存队列
串行 SQLite 写入
```

这一机制。

它属于：

```text
Notification Business
```

自己的单写边界。

Notification Writer 不决定 Icon Asset 的执行顺序，也不与 Icon Asset Writer 共用一个锁。

---

# 12. Icon Asset Writer 是另一个独立单写实例【冻结】

Icon Asset 业务包括：

```text
Create
Overwrite
Permanent Delete
Repair
```

这些正式资产变更统一进入：

```text
Icon Asset Write Boundary
```

内部串行。

它与：

```text
Notification Writer
```

互相独立。

---

# 13. “闸门”首先是一条约束，不强制某种具体实现【冻结】

本轮明确：

所谓：

```text
Write Gate
Single Writer
写入闸门
```

首先是一条架构约束。

它不要求所有业务必须使用同一种技术实现。

具体业务可以根据需要选择：

```text
单 Worker
内存 Queue
Mutex
串行 Executor
Task Manager
其他等价串行机制
```

只要满足：

> 同一业务内的高风险持久化写操作不会并发修改同一正式资源。

---

# 14. 业务代码不得绕过业务级写入边界【冻结】

如果某类业务已经定义了单写边界：

```text
Notification
Icon Asset
```

则普通业务代码不得：

```text
直接并发写 notification
直接并发修改 objects/
直接绕过 Asset Writer unlink
直接绕过 Local Publish 改正式文件
```

必须进入对应业务自己的受控入口。

---

# 15. “默认读取、显式写入”原则进一步统一【冻结】

结合 v0.15，2.0 正式形成两层规则：

第一层：

> **默认读取，显式写入。**

即：

```text
没有明确业务动作
→ 不修改持久化状态
```

第二层：

> **显式持久化写入仍必须进入对应业务的受控单写边界。**

因此：

```text
普通读取
→ 自由并行

明确业务写
→ 找到对应业务 Write Boundary
→ 按该业务规则执行
```

---

# 16. 跨 SQLite + 文件系统写仍需 Local Publish【冻结】

业务级单写约束并不替代：

```text
Journal
Manifest
backup
```

例如 Icon Asset：

```text
Create
Overwrite
Permanent Delete
```

如果同时修改：

```text
SQLite
+
正式文件系统
```

仍必须进入：

```text
Local Icon Publish
```

因此两者是不同层：

```text
业务级单写约束
→ 控制“能不能同时写”

Local Icon Publish
→ 控制“跨 SQLite + FS 崩溃时怎么恢复”
```

---

# 17. UI 不暴露底层串行技术细节【冻结】

用户无需看到：

```text
Worker = 1
Lock acquired
Manifest phase
Journal publishing
```

UI 只需要展示业务级进度。

例如：

```text
正在永久删除…
42 / 100
```

完成：

```text
永久删除完成

成功：99
失败：1
```

---

# 18. UI 的“同时消失”不代表底层并发删除【冻结】

UI 可以根据批量操作体验：

```text
陆续隐藏
批量更新
统一展示进度
```

这些只是：

```text
展示行为
```

不能反向决定底层：

```text
必须并行 Permanent Delete
```

原则：

> UI 的批量感与底层执行并发度完全解耦。

---

# 19. Icon Asset 单写边界的核心价值是安全，不是性能【冻结】

对于 Personal Icon Repository 当前规模：

```text
个人自托管
几万级 Icon
```

正式资产写入吞吐并不是主要瓶颈。

因此：

```text
串行写入
```

优先换取：

```text
更简单的状态
更低的文件系统并发风险
更清晰的 Journal 恢复
更容易推导的生命周期
更低的开发与维护成本
```

不为了提高少量写入吞吐量引入复杂并发控制。

---

# 20. 业务级单写约束不是“所有业务必须单写”【冻结】

该规则只适用于：

> 存在高风险持久化写入、并发修改可能带来一致性或恢复复杂度的业务。

未来新增业务时，应先判断：

```text
它是否真的需要单写边界？
```

而不是无条件：

```text
所有模块全部单线程
```

---

# 21. 当前已确认的业务级单写边界【冻结】

当前至少存在：

```text
1. Notification Business
   → Notification Writer
   → 串行写 notification

2. Icon Asset Business
   → Icon Asset Write Boundary
   → 串行 Create / Overwrite / Permanent Delete / Repair
```

两者：

```text
内部串行
相互并行
```

---

# 22. 本轮正式形成的架构原则【冻结】

Personal Icon Repository 2.0 对持久化写入采用：

> **Business-scoped Single-Writer Rule**

核心定义：

```text
同一类高风险持久化写业务
→ 内部默认串行

不同业务
→ 彼此独立
→ 可以并行
```

该规则主要承担：

```text
约束
边界
安全
一致性
实现指导
```

而不是要求实现一个整个软件共用的真正全局锁。

---

# 23. 本轮最终冻结结论

1. 批量 Permanent Delete 只是 UI 批量，不是底层并发删除。
2. 清空垃圾桶只是批量投递到内存删除队列。
3. Icon Asset 正式写入逐对象串行。
4. 单对象失败不阻塞整个批次。
5. Icon Asset 正式数据卷采用“多读、单写”模型。
6. Gallery / Viewer / 外链等读取可以正常并行。
7. Trash Cleaner 串行不是特殊规则，而是 Icon Asset 单写边界的一部分。
8. Create / Overwrite / Permanent Delete / Repair 属于同一 Icon Asset 持久化写业务。
9. 不建立整个软件共用的全局写锁。
10. Notification Writer 与 Icon Asset Writer 不互相阻塞。
11. 不同持久化业务之间允许并行。
12. 正式采用“业务级单写约束”概念。
13. 单写边界的作用域是业务类别，而不是整个应用。
14. Write Gate 首先是一条架构约束，不强制某一种具体锁实现。
15. 具体实现可以是单 Worker、Queue、Mutex、串行 Executor 等。
16. 业务代码不得绕过所属业务的受控写入边界。
17. “默认读取、显式写入”与“业务级单写约束”共同组成持久化写入原则。
18. Business-scoped Single-Writer 不替代 Local Icon Publish。
19. Local Icon Publish 继续负责 SQLite + 文件系统跨事务崩溃恢复。
20. UI 只展示批量任务进度，不展示底层锁与 Journal 技术状态。
21. UI 的批量感与底层并发度完全解耦。
22. Icon Asset 串行写入主要为了安全与简化，而不是吞吐性能。
23. 未来新增持久化业务时，按业务风险决定是否建立自己的单写边界。
24. 当前已确认 Notification 与 Icon Asset 各自拥有独立单写边界。
25. 同类业务内部串行，不同业务之间可并行，正式成为 2.0 的通用持久化写入约束规则。

---

# 24. 下一阶段

至此，Trash / Permanent Delete 的：

```text
生命周期
到期判断
UI 隐藏
巡检调度
内存 Queue
崩溃恢复
失败重试
Notification
数据卷写入边界
批量串行模型
```

已经基本形成完整闭环。

下一阶段可以回到更大的 Icon Object 生命周期或管理能力继续讨论，例如：

```text
清空垃圾桶的具体 UI 二次确认
重复检查的管理交互
Missing Icon 的修复流程
Icon Asset Writer 的统一操作入口
```

也可以先结束 Trash 章节，回到整体 2.0 架构继续往下细化。
