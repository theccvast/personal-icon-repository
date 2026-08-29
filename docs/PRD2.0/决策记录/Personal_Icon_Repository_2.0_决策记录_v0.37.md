# Personal Icon Repository 2.0 决策记录 v0.37

> 文档类型：阶段性架构 / 产品决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.36.md`  
> 关联文档：`Personal_Icon_Repository_2.0_Pending与Notification补充决策记录_v0.5.md`  
> 日期：2026-08-20  
> 主题：Pending Center 首批问题的进入规则、通知边界、人工动作与退出生命周期

---

# 1. 本轮讨论范围

本轮不重新设计 `pending_issue` 数据结构。

此前已经冻结：

```text
Pending
= 当前仍未解决、未来还需要继续处理的问题

Notification
= 已经发生过的历史事件
```

`pending_issue` 首批正式 `kind` 也已经收缩为：

```text
thumbnail_failed
icon_missing
unknown_file
```

本轮只补齐以下业务语义：

- 3 类问题被发现后，系统是否自动处理；
- 哪些问题同时产生 Notification；
- 每种 `kind` 分别允许哪些人工处理动作；
- 人工处理成功 / 失败后 Pending 如何变化；
- 用户手动移除 Pending 的真实含义；
- 问题再次被发现时是否重新报告。

---

# 2. Pending 的处理动作按 kind 分类【冻结】

Pending Center 只是统一的问题入口。

它不提供一套所有问题共用的固定处理动作。

正式原则：

> **每一种 `kind` 自己定义允许的处理动作。**

因此：

```text
kind
↓
业务层根据 kind + 当前状态
↓
生成该问题可用的处理动作
↓
UI 展示
```

这些动作属于业务逻辑 / UI 模板，不写入 `pending_issue`。

继续沿用既有数据库设计：

```text
pending_issue
不增加 actions
不增加 handler
```

---

# 3. thumbnail_failed 处理规则【冻结】

`thumbnail_failed` 属于系统自身可以先做一次自动恢复尝试的问题。

正式流程：

```text
缩略图生成失败
↓
系统自动重新生成 1 次
↓
├─ 成功
│  → 结束
│  → 不进入 Pending
│  → 不因为本次失败产生待处理事项
│
└─ 仍然失败
   → 创建 / 更新 thumbnail_failed Pending
   → 产生 Notification
   → 等待用户处理
```

进入 Pending 后，主要人工动作：

```text
重新生成缩略图
```

用户再次执行后：

```text
成功
→ Pending 自动关闭

失败
→ Pending 保留
→ 更新本次处理失败信息
→ 由用户决定继续保留还是移除
```

本轮不重新修改此前已经冻结的 `attempt_count / last_error / last_attempt_at` 记录语义。

---

# 4. icon_missing 发现后不自动恢复【冻结】

当系统确认某个正式 Icon Object 的原图文件丢失时：

> **系统不自动决定如何恢复。**

不得自动：

```text
从 source_url 下载
用其他 Candidate 覆盖
创建新 Icon Object 替代
删除原 Icon Object
移入 Trash
```

发现后直接：

```text
icon_missing
↓
进入 Pending Center
+
产生 Notification
↓
等待用户决定
```

这里的“不自动处理”指：

> 不执行自动恢复、替换或删除。

Missing 状态本身仍按既有 Icon Object 状态模型记录。

---

# 5. icon_missing 的人工处理动作【冻结】

`icon_missing` 的恢复方式不再额外设计一层“恢复策略”。

> **用户选择的处理动作本身，就是恢复方式。**

当前人工动作集合：

```text
1. 从原来源恢复
2. 重新上传文件进行替换
3. 重新 Search，选择 Candidate 进行修复
4. 移入 Trash
```

具体某个动作是否可用，可以根据当前 Icon Object 的实际状态动态决定。

例如：

```text
没有可用原来源
→ 不展示“从原来源恢复”
```

但 Pending 数据库本身不保存动作列表。

---

# 6. icon_missing 的恢复目标仍是原 Icon Object【冻结方向】

对于：

```text
从原来源恢复
重新上传替换
Search Candidate 修复
```

这些动作的目标都是：

> **修复当前 Missing 的 Icon Object。**

不是默认另外创建一个全新的 Icon Object 来代替它。

因此恢复成功后：

```text
原 Icon Object 恢复可用
↓
原有 Icon ID 继续代表该对象
↓
对应 icon_missing Pending 自动关闭
```

如果用户选择：

```text
移入 Trash
```

则 Missing 待处理问题也不再继续存在，当前 Pending 自动关闭。

---

# 7. unknown_file 只进入 Pending，不产生 Notification【冻结】

当完整性检查发现：

```text
/app/icons/objects/
```

中存在 SQLite 无法解释的未知文件时：

```text
unknown_file
↓
进入 Pending Center
↓
不产生 Notification
```

系统不自动：

```text
导入
删除
移动
关联
重命名
```

原因：

未知文件需要用户决定，但它本身不属于必须主动打扰用户的即时故障。

因此：

> **unknown_file 是 Pending-only 问题。**

---

# 8. unknown_file 的人工处理动作【冻结】

当前人工动作集合：

```text
1. 导入为新的 Icon Object
2. 删除未知文件
```

第一版不把以下动作列入正式处理集合：

```text
永久忽略
任意关联到已有 Icon Object
```

如果未来确实出现新的真实需求，再单独增加对应业务动作。

---

# 9. 3 类 Pending 与 Notification 的边界【冻结】

首批 3 类问题统一为：

| kind | 自动处理 | Pending | Notification |
|---|---|---|---|
| `thumbnail_failed` | 自动重新生成 1 次 | 自动重试仍失败后进入 | 自动重试仍失败后产生 |
| `icon_missing` | 不自动恢复 | 发现后立即进入 | 发现后立即产生 |
| `unknown_file` | 不自动处理 | 发现后立即进入 | 不产生 |

因此正式原则为：

> **Pending 不默认附带 Notification。**

是否通知，由具体 `kind` 的业务性质决定。

---

# 10. 处理成功后 Pending 自动关闭【冻结】

用户执行某个正式处理动作后，如果该动作成功解决当前问题：

```text
处理成功
↓
当前问题已不再成立
↓
自动删除对应 pending_issue
↓
Pending 关闭
```

不增加：

```text
resolved = true
archived = true
```

继续保持既有原则：

> **Pending 表只保存“当前仍存在的问题”。**

---

# 11. 处理失败后 Pending 继续保留【冻结】

如果用户执行处理动作后仍然失败：

```text
处理失败
↓
当前问题仍然存在
↓
原 Pending 保留
↓
更新对应尝试次数 / 最近错误 / 最近尝试时间
```

此后由用户决定：

```text
继续保留
→ 以后继续处理

手动移除
→ 删除当前 Pending 记录
```

系统不强迫用户必须把每一个 Pending 处理成功后才能离开。

---

# 12. 手动移除 Pending 不等于解决【冻结】

用户手动移除一个仍未解决的 Pending，仅表示：

> **当前不再保留这一条待处理记录。**

它不表示：

```text
问题已经解决
永久忽略
以后不要再检查
加入 ignore list
建立 tombstone
```

也不会自动改变底层问题对象或文件状态。

因此：

> **Remove Pending ≠ Resolve ≠ Ignore**

---

# 13. 再次发现同一问题时继续报告【冻结】

如果用户手动移除了 Pending，但底层问题仍然存在：

```text
Pending 被移除
↓
底层问题没有被解决
↓
后续检查再次发现
↓
重新创建对应 Pending
```

例如：

```text
unknown_file
→ 用户移除 Pending
→ 未知文件仍在 objects/
→ 下一次完整性检查再次发现
→ 重新创建 unknown_file Pending
```

同理适用于：

```text
icon_missing
thumbnail_failed
```

只要该问题在后续检测中再次成立，就可以重新报告。

---

# 14. Pending 不建立永久忽略状态【冻结】

基于上述生命周期：

第一版不需要因为“用户不想继续处理当前 Pending”而增加：

```text
ignored
ignored_at
ignore_forever
pending_ignore
```

用户如果暂时不想处理：

```text
直接移除当前 Pending
```

以后如果系统再次检测到问题：

```text
重新报告
```

这保持了 Pending 模型的轻量性，也避免重新引入长期 ignore 状态体系。

---

# 15. 当前完整 Pending 生命周期【冻结】

可以统一表示为：

```text
系统检测问题
↓
按 kind 执行进入规则
↓
创建 / 更新 Pending
↓
按 kind 决定是否产生 Notification
↓
等待用户
↓
用户选择该 kind 支持的处理动作
↓
├─ 成功
│  → 自动删除 Pending
│  → 问题关闭
│
└─ 失败
   → Pending 保留并更新失败信息
   ↓
   用户决定
   ├─ 继续保留
   └─ 手动移除
       ↓
       不产生永久忽略
       ↓
       后续再次发现
       → 重新报告
```

---

# 16. 对旧未决清单的收口

本轮结论可以视为对旧《未决设计与待讨论事项总清单》中以下事项的正式收口：

```text
PEND-03 自动重试策略
PEND-04 哪些 Pending 同时产生 Notification
PEND-05 “忽略”机制
PEND-06 unknown_file 的最终操作集合
PEND-07 icon_missing 的管理页面操作
```

其中：

```text
thumbnail_failed
→ 只有它先自动重试 1 次

icon_missing
→ 不自动恢复

unknown_file
→ 不自动处理
```

以及：

```text
手动移除 Pending
→ 不建立永久 Ignore
```

---

# 17. 本轮不修改的既有设计

本记录不重新修改：

```text
pending_issue 字段集合
kind + issue_key 唯一规则
issue_key 格式
context 使用边界
Notification SQLite Schema
Notification 队列 / Writer 机制
Icon Object 数据库 Schema
完整性检查触发周期
```

这些继续以前置决策记录为准。

本轮只补齐：

> **Pending 问题被发现以后，到用户处理结束之间的业务生命周期。**

---

# 18. 本轮最终冻结结论

> **Pending Center 的处理动作按 kind 分类，不建立一套所有问题共用的动作集合。**

> **处理动作由业务层根据 kind 与当前状态动态提供，不写入 pending_issue。**

> **thumbnail_failed 首次失败后自动重新生成 1 次；仍失败才进入 Pending，并产生 Notification。**

> **thumbnail_failed 进入 Pending 后，用户可手动重新生成。**

> **icon_missing 不执行自动恢复；发现后直接进入 Pending，并产生 Notification。**

> **icon_missing 当前人工动作包括：从原来源恢复、重新上传替换、Search Candidate 修复、移入 Trash。**

> **恢复类动作以修复原 Icon Object 为目标，恢复后继续使用原 Icon ID。**

> **unknown_file 不自动处理；发现后直接进入 Pending，但不产生 Notification。**

> **unknown_file 当前人工动作包括：导入为新的 Icon Object、删除未知文件。**

> **处理成功后，对应 Pending 自动关闭并删除，不保留 resolved / archived 状态。**

> **处理失败后 Pending 保留并更新失败信息，由用户决定继续保留或手动移除。**

> **手动移除 Pending 不等于问题已经解决，也不等于永久忽略。**

> **底层问题以后再次被发现时，继续重新报告并重新创建 Pending。**

> **第一版不为 Pending 增加永久 Ignore 状态体系。**

---

# 19. 下一步讨论入口

经过本轮补充，Pending Center 首批 3 类问题已经形成完整闭环：

```text
发现
→ Pending / Notification 分流
→ 按 kind 展示动作
→ 用户处理
→ 成功自动关闭 / 失败保留或移除
→ 再发现重新报告
```

因此 Pending Center 的核心业务模型可以暂时结束讨论。

后续主线可以重新回到 v0.36 留下的入口：

> **Candidate 被选择后，从 candidate_id Resolve 到正式 Icon ID 的事务边界。**

