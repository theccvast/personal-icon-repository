# Personal Icon Repository 2.0 决策记录 v0.36

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.35.md`  
> 日期：2026-08-20

---

# 1. 本轮讨论范围

本轮继续细化 Candidate / Candidate Group 的临时生命周期与后端内存管理。

重点确认：

- 是否需要单独引入 Operation Context；
- Candidate 自身是否已经包含后续 Resolve 所需信息；
- Candidate Group 是否足以承担“一次 Search 的临时结果容器”职责；
- Candidate Group 是否需要 group_id；
- candidate_id 与 group_id 的关系；
- 前端是否需要同时提交 group_id + candidate_id；
- Search Input 是否必须保留到 Candidate 生命周期结束；
- Candidate / Candidate Group 是否写入 SQLite / 数据卷；
- Candidate 临时生命周期的终止条件；
- 后端重启后 Candidate 是否需要恢复。

---

# 2. 第一版不引入独立 Operation Context【冻结】

本轮明确：

> **第一版不单独引入 Operation Context。**

原因：

Candidate 本身已经能够保存后续 Resolve 所需的完整内部信息。

例如：

```text
Candidate
├─ candidate_id
├─ display_name
├─ icon
├─ origin
└─ internal resolve data
   ├─ Local → icon_id
   └─ Remote → source / locator / fetch info
```

后端只要拿到：

```text
candidate_id
```

就已经能够知道：

```text
这个 Candidate 是谁
来自 Local 还是 Remote
Local 对应哪个 icon_id
Remote 应如何 Fetch
后续应如何 Resolve
```

因此当前没有必要再额外增加：

```text
Operation Context
├─ search_input
├─ candidate_group
├─ selected_candidate
├─ temporary_config
└─ ...
```

这一整层状态模型。

---

# 3. Candidate Group 作为一次 Search 的临时结果容器【冻结】

Candidate Group 足以承担当前第一版所需要的：

> **一次 Search 的临时结果分组与生命周期管理。**

概念结构：

```text
Candidate Group
├─ group_id
├─ candidate_ids[]
└─ timeout / lifecycle info
```

Candidate Group 的主要职责是：

```text
区分不同 Search 的结果批次
批量管理 Candidate
批量释放 Candidate
管理 TTL / Timeout
```

它不需要复制 Candidate 已经拥有的业务信息。

---

# 4. Candidate Group 不重复保存 Candidate 内部信息【冻结】

Candidate Group 不需要再次保存：

```text
source
locator
icon_id
metadata
fetch info
```

这些信息应该只存在于各自 Candidate 中。

Candidate Group 只需要知道：

```text
这一组有哪些 candidate_id
```

原则：

> **Group 负责“这一批是谁”，Candidate 负责“我自己是谁以及后续怎么处理”。**

---

# 5. group_id 用于区分一次 Search 结果批次【冻结】

每次 Search 最终形成 Candidate Group 时，可以生成：

```text
group_id
```

用于区分：

```text
Search A 的 Candidate Group
Search B 的 Candidate Group
Search C 的 Candidate Group
```

group_id 的主要用途：

```text
后端分组管理
批量清理
TTL 管理
必要时整组失效
```

它不是正式业务 ID，也不写入长期数据库。

---

# 6. candidate_id 仍然应为临时全局唯一 ID【冻结】

虽然 Candidate 属于某个 Candidate Group，但前端正常操作不需要：

```text
group_id + candidate_id
```

两个 ID 一起才能定位 Candidate。

第一版应继续使用：

> **临时全局唯一 candidate_id。**

例如：

```text
candidate_id = C_xxx
```

后端可以直接：

```text
candidate_id
→ Candidate
→ 所属 group_id
```

因此：

- Management UI 选择 Candidate：只提交 candidate_id；
- Browser Extension 选择 Candidate：只保存 candidate_id；
- 查看详情：只使用 candidate_id；
- Resolve：只使用 candidate_id。

---

# 7. group_id 主要是后端管理 ID，不是前端选择必需参数【冻结】

group_id 可以存在，也可以在某些 API 中返回。

但普通 Candidate 操作不要求：

```text
group_id
candidate_id
```

成对提交。

原则：

> **candidate_id 足以唯一定位 Candidate；group_id 主要服务于后端整批管理。**

如果未来 UI 需要：

```text
整组刷新
整组失效
整组分页
```

再使用 group_id。

第一版不把 group_id 强制传播到所有前端操作。

---

# 8. Candidate / Candidate Group 原则上只存在内存【冻结】

Candidate 与 Candidate Group 都属于临时 Search 状态。

第一版：

```text
不写 SQLite
不写长期数据库
不写数据卷
不要求容器重启后恢复
```

概念上可以存在：

```text
In-Memory Candidate Store
```

例如：

```text
group_id
→ candidate_ids[]

candidate_id
→ Candidate
```

---

# 9. Candidate 临时状态与持久缓存分离【再次冻结】

“Candidate 不写数据卷”不代表：

```text
PIR 所有缓存都不能写数据卷
```

以后某些缓存如果：

```text
重新生成成本较高
跨 Search 复用价值明显
确实有必要跨进程保留
```

可以单独讨论是否持久化。

但：

> **Candidate / Candidate Group 本身不因为使用了某个缓存，就跟着持久化。**

临时操作状态与持久缓存必须分开设计。

---

# 10. Candidate 生命周期跟随操作终止点【冻结】

Candidate / Candidate Group 不采用：

```text
必须长期保存多少天
```

这种思路。

而是：

> **跟随当前操作是否仍然有效。**

主要终止条件包括：

## Complete

最终操作成功提交。

例如 Remote Candidate：

```text
candidate_id
↓
Fetch
↓
Local Icon Object
↓
icon_id
↓
正式配置写入
↓
操作完成
```

此时 Candidate 的使命结束。

---

## Cancel

用户主动：

```text
取消
放弃
退出当前图标选择流程
```

对应 Candidate Group 可以释放。

---

## Superseded

当前结果明确被新一轮操作替代。

例如 UI 已经明确不再需要旧 Candidate Group：

```text
旧 Group
↓
释放
```

第一版不要求每次新 Search 都必须立刻删除旧 Group，但允许在明确被替代时主动清理。

---

## Timeout

用户长时间不继续操作。

Candidate Group 超过合理临时有效期后：

```text
自动失效
↓
释放内存
```

---

# 11. 必须存在 Timeout 兜底，但具体时长暂不冻结【冻结】

Candidate / Candidate Group 不能无限驻留内存。

第一版必须存在：

```text
TTL / Idle Timeout / Expiration
```

中的一种或组合。

但本轮不冻结：

```text
10 分钟
30 分钟
1 小时
```

等具体数值。

具体时长作为实现参数，后续根据实际体验调整。

---

# 12. 后端重启后 Candidate 失效是正常行为【冻结】

由于 Candidate / Candidate Group：

```text
只存在内存
```

因此：

```text
后端进程重启
容器重启
进程崩溃
```

后：

```text
所有 candidate_id / group_id 失效
```

这是设计允许的正常结果。

第一版不做：

```text
Candidate 恢复
Candidate Group 恢复
Search Context 恢复
```

---

# 13. Candidate 失效后的前端处理保持简单【冻结】

如果前端提交：

```text
candidate_id
```

但后端已经找不到对应 Candidate，例如：

```text
Timeout
Restart
Group 已释放
```

则返回明确但简单的失效状态，例如：

```text
candidate_expired
```

UI 只需：

```text
提示重新搜索 / 重新选择图标
```

不需要复杂恢复流程。

---

# 14. Search Input 不要求随 Candidate Group 一直保留【冻结方向】

Search 完成以后，Candidate 自身已经包含：

```text
展示
详情
Resolve
Fetch
```

所需要的信息。

因此：

> **原始 Search Input 不是 Candidate Group 的必需生命周期字段。**

如果以后为了：

```text
调试
重新搜索
分析
```

觉得有价值，可以在内存中保留少量 Search Context。

但第一版不把：

```text
search_input
```

作为 Candidate Group 必需内容。

---

# 15. Candidate Group 不等于 Operation Context【冻结】

Candidate Group 的定位保持单纯：

```text
一次 Search 的结果容器
```

不逐渐扩张成：

```text
当前 UI 状态
当前表单状态
临时业务配置
用户完整操作会话
```

这些如果未来真的出现明确需求，再考虑是否升级为更完整的：

```text
Operation Context
```

当前不提前设计。

---

# 16. 如果未来需求扩大，再考虑 Operation Context【冻结方向】

未来只有在出现以下真实需求时，再重新评估 Operation Context：

```text
一次操作需要管理多批 Candidate Group
需要统一保存大量跨步骤临时状态
取消一次操作必须同步释放多个临时资源
插件流程出现复杂多阶段状态
```

在这些需求真正出现之前：

> **Candidate Group + Candidate Store 已经足够。**

---

# 17. 第一版内存结构概念模型【冻结方向】

第一版后端可以概念上使用：

```text
In-Memory Candidate Store

groups:
    group_id
    → {
        candidate_ids[],
        expires_at / last_activity
    }

candidates:
    candidate_id
    → {
        group_id,
        display data,
        origin,
        internal resolve data,
        optional detail
    }
```

这只是概念模型。

不冻结：

```text
具体语言数据结构
具体缓存库
具体 Map / Dictionary 实现
```

---

# 18. Candidate Group 与 Candidate 的职责边界【冻结】

可以压缩成：

```text
Candidate Group
→ 管理“一批”

Candidate
→ 管理“一个”
```

Candidate Group：

```text
分组
TTL
批量释放
```

Candidate：

```text
展示
详情
Local / Remote
内部 Resolve 信息
```

---

# 19. 当前完整临时生命周期

```text
Search
↓
生成 group_id
↓
生成 Candidate Group
↓
生成 candidate_id[]
↓
Candidate 全部写入内存 Candidate Store
↓
UI / Browser Extension 通过 candidate_id 操作
↓
用户最终选择
↓
Resolve
├─ Local → icon_id
└─ Remote → Fetch → Local Icon Object → icon_id
↓
Complete / Cancel / Superseded / Timeout
↓
释放 Candidate Group
↓
释放对应 Candidate
```

如果：

```text
Process Restart
```

则：

```text
内存全部自然清空
```

无需恢复。

---

# 20. 本轮最终冻结结论

> **第一版不引入独立 Operation Context。**

> **Candidate 自身已经包含后续 Resolve 所需信息，没有必要再复制到 Operation Context。**

> **Candidate Group 作为一次 Search 的临时结果容器。**

> **Candidate Group 使用 group_id 区分不同 Search 结果批次。**

> **group_id 主要用于后端分组、TTL 和批量释放，不是前端正常选择 Candidate 的必需参数。**

> **candidate_id 保持临时全局唯一，UI / Browser Extension 只需要 candidate_id 即可操作。**

> **Candidate Group 不重复保存 source、locator、icon_id、metadata 等 Candidate 内部信息。**

> **Candidate / Candidate Group 原则上全部只驻留内存，不写 SQLite，不写数据卷。**

> **持久缓存与 Candidate 临时状态分离，未来另行判断。**

> **Candidate 生命周期主要由 Complete、Cancel、Superseded、Timeout 终止。**

> **必须存在超时兜底，但具体 TTL 时长暂不冻结。**

> **后端重启导致 Candidate / Candidate Group 全部失效属于允许行为，不做恢复。**

> **Candidate 失效后，前端只需要提示重新搜索 / 重新选择。**

> **Search Input 不要求随 Candidate Group 一直保留。**

> **只有未来真正出现大量跨步骤临时状态时，再考虑升级为 Operation Context。**

---

# 21. 下一步讨论入口

经过 v0.36，目前 Candidate 临时链路已经基本闭合：

```text
Search
↓
Candidate Group
↓
candidate_id
↓
In-Memory Candidate Store
↓
UI / Plugin Select
↓
Resolve
↓
Icon ID
↓
Group / Candidate Release
```

下一步可以继续往后讨论：

> **Candidate 被选择后，从 candidate_id Resolve 到正式 Icon ID 的具体事务边界。**

重点包括：

- Remote Candidate Fetch 失败时怎么处理；
- Fetch 成功但保存 Local Icon Object 失败时怎么处理；
- Local Candidate 是否需要再次验证对象可用；
- Remote Candidate 保存前是否需要重名判断；
- Resolve 成功后 Candidate 是否立即失效；
- Browser Extension 最终配置写入与 Remote Candidate 保存是否需要同一事务；
- Resolve 是否需要幂等。
