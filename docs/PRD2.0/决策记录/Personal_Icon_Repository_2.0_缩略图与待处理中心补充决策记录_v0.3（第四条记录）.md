# Personal Icon Repository 2.0
# 缩略图与待处理中心补充决策记录 v0.3

> 文档类型：阶段性架构 / 产品决策记录  
> 关联文档：`Personal_Icon_Repository_2.0_Icon_Object与本地存储补充决策记录_v0.2.md`  
> 参考现有项目设计：`theccvast/personal-icon-repository` 中通知中心与待处理中心实现  
> 用途：冻结缩略图缺失处理、内部/外部占位图语义、待处理中心职责、通知中心职责，以及待处理事项统一持久化模型  
> 状态：本轮讨论结论整理  
> 日期：2026-08-17

---

# 1. 本轮讨论范围

本轮讨论从上一份 `v0.2` 决策记录之后开始，主要补充以下内容：

- 缩略图缺失后的按需补建机制；
- 缩略图自动补建失败后的用户操作；
- 缩略图失败进入待处理中心；
- 内部缩略图占位图与外部 Missing 占位图的区别；
- 待处理中心与通知中心的职责边界；
- 是否需要为待处理事项建立统一持久化结构；
- 待处理事项如何避免重复；
- 待处理事项解决后的生命周期；
- `kind + handler` 的处理机制。

---

# 2. 缩略图缺失处理

## 2.1 缩略图按需自动补建一次【冻结】

缩略图不是 Local Icon Object 的原始资产，而是可重建的派生资源。

当管理页面需要显示某个图标缩略图时：

```text
缩略图存在
→ 直接显示

缩略图不存在
→ 自动尝试补建 1 次
```

不需要后台主动扫描全部缩略图，也不需要为了缩略图缺失改变 Icon Object 的文件状态。

---

## 2.2 自动补建成功【冻结】

如果补建成功：

```text
生成：

/app/icons/thumbnails/<icon_id>.webp

→ 正常显示
→ 不产生待处理事项
→ 不产生额外状态
```

例如：

```text
/app/icons/thumbnails/I_A82F19C3.webp
```

---

## 2.3 自动补建失败【冻结】

如果管理页面发现缩略图缺失，并且自动补建 1 次仍然失败：

```text
显示内部缩略图占位图
+
创建 / 更新待处理事项
```

该问题不改变：

```text
icon.file_status
```

只要原图仍然存在：

```text
file_status = available
```

即使缩略图生成失败，也仍然保持 `available`。

---

# 3. 内部缩略图占位图

## 3.1 内部占位图语义【冻结】

管理页面中的缩略图占位图不是“文件缺失”图标，而是：

> 缩略图暂时无法生成 / 可以尝试重新生成。

视觉上应更接近：

```text
刷新
重建
重新生成
```

的含义。

用户点击该占位图后：

```text
再次尝试生成缩略图
```

成功：

```text
恢复正常缩略图
→ 清除对应待处理事项
```

失败：

```text
显示具体错误提示
→ 保留待处理事项
→ 更新最近失败信息
```

---

# 4. 内部占位图与外部占位图区分

## 4.1 两类占位图不得混用【冻结】

### 对外公开 Icon URL 的占位图

适用于：

```text
status = active
file_status = missing
```

其含义：

> 这个公开图标对象仍然存在，但当前原始文件不可用。

视觉可以使用类似：

```text
简约地球图标
```

作为通用网站 / 图标缺失占位。

---

### 管理页面缩略图占位图

适用于：

```text
原图存在
缩略图不存在或生成失败
```

其含义：

> 原始 Icon Object 正常，只是缩略图需要重新生成。

视觉应使用：

```text
刷新 / 重建
```

含义的图标。

---

## 4.2 两者语义总结【冻结】

```text
外部地球占位图
= 原图当前不可用

内部刷新占位图
= 原图正常，但缩略图生成失败
```

两者不是同一个异常层级，也不应复用同一资源。

---

# 5. 缩略图失败进入待处理中心

## 5.1 不要求用户先看到图标才知道异常【冻结】

缩略图自动补建失败以后，必须进入待处理中心。

这样用户即使没有再次打开对应图标，也可以直接在待处理中心看到：

```text
某 Icon 的缩略图生成失败
```

并执行：

```text
重新生成
```

或查看错误信息。

---

# 6. 现有项目设计提供的参考

现有 `personal-icon-repository` 项目已经明确区分：

```text
通知中心
≠
待处理中心
```

现有设计中：

- 通知用于记录已经发生的事实；
- 支持已读 / 未读；
- 支持历史通知；
- 待处理用于展示当前仍然存在、并且用户可以执行处理动作的问题。

现有项目的待处理中心主要通过聚合不同业务状态生成，而通知则有正式持久化记录。

本次 2.0 设计不要求兼容旧项目实现，但保留其职责边界作为参考。

---

# 7. 通知中心职责【冻结】

通知中心回答：

> 发生了什么？

其内容属于已经发生的事件。

例如：

```text
缩略图生成失败
缩略图重新生成成功
Icon 原图恢复成功
某操作失败
某修复完成
```

通知具有：

```text
已读
未读
历史记录
```

通知不是处理任务本身。

通知记录即使对应问题已经解决，也可以继续存在于历史中。

---

# 8. 待处理中心职责【冻结】

待处理中心回答：

> 现在还有什么事情没有解决？

进入待处理中心的问题必须满足：

```text
当前仍然存在
+
用户或系统仍然可以执行处理动作
```

典型事项：

```text
缩略图生成失败
Icon 原图 Missing
未知文件
重新下载失败
来源恢复失败
可重试的资源处理失败
以后新增的其他可恢复问题
```

待处理中心不是历史日志。

---

# 9. 待处理中心定位【冻结】

Personal Icon Repository 2.0 的待处理中心定义为：

> 一个统一的“可恢复问题工作队列”。

它负责承载：

- 重试；
- 重建；
- 修复；
- 用户判断；
- 删除；
- 忽略；
- 其他可以使问题结束的操作。

---

# 10. 待处理事项统一持久化

## 10.1 建立统一待处理事项表【冻结方向】

由于 2.0 的待处理中心未来需要承载多种不同问题，且部分问题：

- 没有自然业务表可以保存；
- 必须跨页面刷新保留；
- 必须跨进程 / 容器重启保留；
- 需要保存失败次数和最近错误；

因此建立统一持久化表：

```text
pending_issue
```

---

# 11. pending_issue 的设计原则

## 11.1 不为每种问题建立独立表【冻结】

不采用：

```text
thumbnail_pending
missing_pending
unknown_file_pending
source_pending
...
```

所有待处理事项统一进入：

```text
pending_issue
```

---

## 11.2 不让 Schema 随问题种类不断膨胀【冻结】

不为每种业务问题增加大量专用 nullable 字段。

例如不设计：

```text
thumbnail_error
source_url
old_hash
new_hash
provider
unknown_path
homepage_group
...
```

全部作为固定列。

统一表只保存公共骨架。

---

# 12. pending_issue 公共字段方向

当前字段方向：

```text
pending_issue
────────────────────────
id
kind
target_type
target_key
summary
detail
context
retry_count
last_error
created_at
last_attempt_at
```

最终 SQL Schema 留待数据库专题进一步冻结。

---

# 13. 字段语义

## id

待处理事项自身的唯一 ID。

---

## kind

问题类型。

例如：

```text
thumbnail_failed
icon_missing
unknown_file
source_fetch_failed
```

`kind` 是待处理体系最核心的业务分类字段。

---

## target_type

问题关联对象类型。

例如：

```text
icon
file
source
homepage
```

---

## target_key

关联对象的稳定标识。

例如 Icon：

```text
I_A82F19C3
```

未知文件：

```text
/app/icons/objects/A/test.svg
```

---

## summary

用于待处理中心列表展示的简短说明。

例如：

```text
缩略图生成失败
发现未知文件
原始图标文件缺失
```

---

## detail

较详细的问题说明，可供用户展开查看。

---

## context

用于保存当前待处理动作所需的额外上下文。

建议使用轻量 JSON。

例如：

```json
{
  "filename": "github.svg",
  "expected_hash": "...",
  "source_url": "..."
}
```

`context` 只保存重新处理所需的辅助信息。

不把完整 Icon Object 或其他业务对象复制一份到这里。

---

## retry_count

当前事项已经尝试处理的次数。

---

## last_error

最近一次处理失败的错误信息。

---

## created_at

该待处理事项首次出现时间。

---

## last_attempt_at

最近一次尝试处理时间。

---

# 14. 业务事实与待处理记录的关系【冻结】

`pending_issue` 不应成为业务数据的第二份副本。

例如：

```text
icon.file_status = missing
```

仍然是真正的 Icon Object 文件状态。

`pending_issue` 只是表达：

> 这个问题当前需要处理。

因此：

```text
业务表
= 当前真实状态

pending_issue
= 当前需要处理的工作事项
```

---

# 15. kind + handler 机制【冻结】

待处理表不保存“按钮配置”或“动作列表”。

具体可执行操作由程序根据 `kind` 决定。

例如：

```text
thumbnail_failed
→ retry_thumbnail()

icon_missing
→ restore_icon()

unknown_file
→ handle_unknown_file()

source_fetch_failed
→ retry_source_fetch()
```

前端根据 `kind` 显示对应操作。

例如：

```text
thumbnail_failed
→ [重新生成]

unknown_file
→ [导入] [删除] [忽略]
```

因此新增待处理类型时主要扩展：

```text
新的 kind
+
对应 handler
+
对应 UI
```

不需要修改 `pending_issue` 表结构。

---

# 16. 待处理事项防重复

## 16.1 同一问题只保留一条【冻结】

同一个对象的同一种问题不能重复产生多条待处理记录。

例如：

```text
I_A82F19C3
thumbnail_failed
```

即使失败 10 次，也只存在一条待处理事项。

建议唯一性依据：

```text
kind
+
target_type
+
target_key
```

---

## 16.2 再次发生时更新原记录【冻结】

同一问题再次失败：

```text
不 INSERT 新记录
```

而是更新：

```text
retry_count
last_error
last_attempt_at
detail / context（如需要）
```

这样待处理中心始终展示：

```text
1 个实际问题
```

而不是一堆重复失败日志。

---

# 17. 待处理事项解决后的生命周期

## 17.1 成功后直接删除【冻结】

当问题已经成功处理：

```text
DELETE pending_issue
```

不增加：

```text
resolved
archived
closed
history
```

等额外状态。

---

## 17.2 待处理中心不保存历史【冻结】

待处理中心只保存：

> 当前还活着的问题。

历史发生过什么，由通知中心负责。

因此：

```text
问题出现
→ pending_issue 创建 / 更新
→ notification 可记录“问题发生”

问题解决
→ pending_issue 删除
→ notification 可记录“问题已解决”
```

---

# 18. 缩略图失败完整流程

```text
管理页面请求缩略图
↓
缩略图不存在
↓
系统自动补建 1 次
↓
成功
→ 返回缩略图
→ 结束
```

失败：

```text
自动补建失败
↓
显示内部“刷新 / 重建”占位图
↓
创建 / 更新：

pending_issue
kind = thumbnail_failed
target_type = icon
target_key = I_xxxxxxxx
```

同时可以写通知：

```text
缩略图生成失败
```

用户从：

```text
缩略图占位图
或
待处理中心
```

点击重新生成。

成功：

```text
生成缩略图
↓
DELETE pending_issue
↓
恢复正常显示
```

可额外写通知：

```text
缩略图重新生成成功
```

再次失败：

```text
更新 retry_count
更新 last_error
更新 last_attempt_at
继续保留待处理事项
```

---

# 19. 通知与待处理最终边界

## 通知中心

```text
发生过什么？
```

特征：

- 已读 / 未读；
- 历史记录；
- 主要是事实、错误、警告、完成信息；
- 用户不能通过“修改通知本身”解决业务问题。

---

## 待处理中心

```text
现在还有什么没解决？
```

特征：

- 当前问题；
- 可操作；
- 可重试；
- 可重建；
- 可修复；
- 可由用户判断；
- 问题解决后从列表消失；
- 不承担历史记录职责。

---

# 20. 本轮最终结论

## 缩略图

```text
缺失
→ 按需自动补建 1 次

失败
→ 内部刷新 / 重建占位图
→ 进入 pending_issue

成功
→ 正常显示
→ 不产生额外状态
```

缩略图失败不改变：

```text
icon.file_status
```

---

## 占位图

```text
对外 Missing
→ 地球类通用占位图

对内缩略图失败
→ 刷新 / 重建类占位图
```

两者语义完全分离。

---

## 待处理中心

正式定位：

> 统一的可恢复问题工作队列。

底层采用：

```text
pending_issue
```

统一承载当前未解决事项。

---

## 待处理事项

通过：

```text
kind
+
target_type
+
target_key
```

识别问题。

同一问题重复发生：

```text
更新原记录
```

而不是新增重复事项。

---

## 问题处理

```text
kind
→ 对应 handler
```

数据库不保存具体动作逻辑。

---

## 问题解决

```text
成功
→ DELETE pending_issue
```

不保留待处理历史。

历史由：

```text
notification
```

负责。

---

# 21. 后续仍需进一步冻结

本轮暂未继续展开：

1. `pending_issue.id` 使用整数、自增 ID 还是随机业务 ID；
2. `context` JSON 的具体格式和大小限制；
3. `kind` 的首批正式枚举；
4. `target_type` 的正式枚举；
5. 待处理事项是否需要优先级；
6. 某些可自动重试问题的重试间隔；
7. 哪些待处理事项需要同时产生通知；
8. `pending_issue` 最终 SQLite UNIQUE / INDEX / CHECK；
9. 待处理中心的排序规则；
10. 是否允许用户对某些问题执行“忽略”。

以上留待后续逐项讨论，不在本轮一次性展开。
