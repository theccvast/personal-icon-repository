# Personal Icon Repository 2.0 决策记录 v0.10

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_Notification历史清理与队列保险丝补充决策记录_v0.9.md`  
> 日期：2026-08-18

---

# 1. 本轮新增决策

本轮只补充 Notification Queue 生命周期与临时 category counter 的状态边界。

核心问题：

> Queue 中的 Notification 已经写入 SQLite 后，Queue 是否可以立即从 `writing` 转为 `free`，还是必须等待该 Queue 对应的临时 category counter、历史清理与 reset 全部完成后才能释放。

---

# 2. Queue 的 writing 状态覆盖整个批次收尾过程【冻结】

`writing` 不只表示：

> 正在把 Queue 内的 Notification INSERT 到 SQLite。

而是表示：

> 当前 Queue 这一整个批次仍然由 Writer 持有，尚未完全结束。

因此一个 Queue 从：

```text
waiting
↓
writing
```

之后，必须依次完成：

```text
1. 将 Queue 内全部 Notification 写入 SQLite

2. 读取并使用该 Queue 的临时 category counter

3. 根据 counter 判断本批次涉及哪些 category

4. 查询 SQLite 中这些 category 的实际 Notification 数量

5. 结合对应 category retention limit 计算超额数量

6. 按 created_at ASC, id ASC 清理最旧的超额 Notification

7. 清空 / reset 该 Queue 的临时 category counter

8. 清空 / reset Queue 自身数据
```

只有以上步骤全部完成后：

```text
writing
↓
free
```

该 Queue 才允许重新被 Receiver 使用。

---

# 3. 临时 category counter 生命周期与 Queue 生命周期绑定【冻结】

每个 Queue 自己维护的：

```text
bookmark_count
icon_count
thumbnail_count
source_count
system_count
```

只属于当前 Queue 的这一轮批次。

它的生命周期：

```text
Queue 开始 receiving
↓
counter 从 0 开始累计
↓
Queue waiting
↓
Queue writing
↓
Writer 使用 counter 完成本批次历史清理
↓
counter reset
↓
Queue free
```

因此：

> counter 仍在被上一批次使用时，Queue 不允许提前进入 `free`。

---

# 4. 不允许 Queue 提前复用【冻结】

禁止出现：

```text
Queue Notification 已经 INSERT 完成
↓
Queue 提前变为 free
↓
Receiver 开始向该 Queue 写入下一批 Notification
↓
新的 category counter 开始变化

与此同时：

上一批 Writer 仍然使用旧 counter 做历史清理
```

这种行为会造成：

- 上一批与下一批计数混合；
- 清理参考失真；
- Queue 生命周期边界不清；
- 增加不必要的并发同步复杂度。

因此：

> Queue 必须在整个批次收尾完成后才能复用。

---

# 5. 当前不新增 finalizing / cleaning 状态【冻结】

虽然理论上可以进一步拆分：

```text
writing
↓
cleaning
↓
resetting
↓
free
```

但当前阶段没有必要。

因为对 Queue Manager 来说，这些阶段有相同的核心语义：

> 该 Queue 仍然被 Writer 占用，Receiver 不能使用。

因此继续统一归入：

```text
writing
```

状态。

当前 Queue 最小状态模型仍保持：

```text
free
receiving
waiting
writing
```

不增加额外状态。

---

# 6. 当前不采用 counter 快照提前释放 Queue【冻结】

理论上可以在 Notification INSERT 完成后：

```text
copy queue counter
↓
local counter snapshot
↓
提前释放 Queue
↓
Writer 使用 snapshot 继续历史清理
```

这样能够让 Queue 更早进入 `free`。

但当前不采用这一优化。

原因：

- 固定 Queue 池本身已经提供缓冲；
- 提前释放带来的收益很小；
- 会增加 Queue 生命周期与 counter 生命周期理解复杂度；
- 会重新引入上一批和下一批之间的并发边界。

因此第一版继续使用：

> 一个 Queue 完整处理结束后再统一释放。

---

# 7. 本轮最终冻结结论

1. `writing` 表示整个 Queue 批次尚未结束，而不只是 SQLite INSERT 阶段。
2. Notification 写入、category counter 使用、历史超限清理、counter reset、Queue reset 全部属于 `writing` 生命周期。
3. 只有以上工作全部完成后，Queue 才能从 `writing` 转为 `free`。
4. 临时 category counter 生命周期与所属 Queue 批次严格绑定。
5. counter 尚未完成上一批次用途时，不允许 Queue 被下一批次复用。
6. 当前不增加 `cleaning`、`finalizing` 等额外 Queue 状态。
7. 当前不采用 counter snapshot + Queue 提前释放优化。
8. 固定 Queue 池继续以“完整批次结束后复用”为第一版实现原则。

---

# 8. 文件命名规则调整

从本记录开始，后续阶段性决策记录统一采用：

```text
Personal_Icon_Repository_2.0_决策记录_vX.XX.md
```

文件名只使用版本号表达先后顺序。

不再把本轮具体讨论主题写入文件名。

具体内容与讨论范围统一在文档正文中说明。

这样可以直接通过：

```text
v0.10
v0.11
v0.12
...
```

判断决策记录的时间与覆盖顺序。
