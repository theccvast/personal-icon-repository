# Personal Icon Repository 2.0 决策记录 v0.15

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.14.md`  
> 日期：2026-08-18

---

# 1. 本轮讨论范围

本轮继续细化 Permanent Delete 与正式数据卷写入边界，主要确认：

- Permanent Delete 的失败重试策略；
- 提交前删除失败与提交后清理失败如何区分；
- 删除失败后的 Notification / Application Log 边界；
- 文件本来不存在是否算失败；
- Queue Item 资格失效是否算失败；
- 正式数据卷的默认读写原则；
- 普通检查、重复检查、整理操作是否允许直接永久删除；
- Permanent Delete 的唯一合法入口范围；
- “移入 Trash”与“真正删除数据卷文件”的权限边界。

---

# 2. Permanent Delete 重试策略保持极简【冻结】

Permanent Delete 不引入复杂重试框架。

单对象删除失败时：

```text
第一次失败
↓
恢复 / 回滚到安全状态
↓
完整重试一次
```

如果第二次仍失败：

```text
停止本次 Permanent Delete
↓
发送 Notification
```

不增加：

```text
指数退避
多级 Retry Queue
持久化重试表
复杂最大重试次数
```

原则：

> Permanent Delete 失败只做一次额外重试。

---

# 3. Permanent Delete 的主要失败关注点是正式数据卷写操作【冻结】

当前删除链路中，大部分前置条件已经通过：

```text
SQLite
Journal
Manifest
backup
业务状态检查
```

进行保护。

真正最需要关注的风险是：

> 对正式持久化数据卷执行文件移动 / 删除 / 清理时失败。

例如：

```text
数据卷只读
权限异常
文件系统异常
目录损坏
os.replace 失败
清理 backup 失败
```

这类失败属于 Permanent Delete 的主要异常来源。

---

# 4. 提交前失败与提交后失败必须区分【冻结】

Permanent Delete 分为两个不同失败阶段。

---

## 4.1 最终 SQLite 提交前失败

例如：

```text
Journal preparing
↓
Manifest
↓
Journal publishing
↓
live → backup
↓
SQLite DELETE 尚未成功提交
```

此时发生失败：

```text
恢复 backup → live
保持原 Icon Object
保持 status = trashed
```

第一次失败后：

```text
完整重试一次
```

第二次仍失败：

```text
停止本次删除
发送 Notification
```

---

## 4.2 SQLite 已 committed 后的 cleanup 失败

例如：

```text
live → backup
↓
DELETE icon
+
Journal → committed
↓
SQLite COMMIT 成功
↓
删除 backup
× 失败
```

此时：

> Icon Object 已经真正从 SQLite 生命周期中删除成功。

不能再对用户通知：

```text
“图标无法删除”
```

因为用户语义上的 Permanent Delete 已成功。

此时错误应描述为：

```text
删除后的存储残留清理失败
```

---

# 5. committed 后 cleanup 失败不得回滚 Icon【冻结】

如果：

```text
Journal = committed
```

则：

```text
不恢复 Icon
不恢复 backup 到 live
```

只保留：

```text
committed Journal
+
待清理 backup / Manifest
```

供后续启动恢复或巡检继续 cleanup。

原则：

> 用户可见删除成功后，不因尾部清理失败重新把 Icon 恢复出来。

---

# 6. 文件已经不存在不算删除失败【冻结】

Permanent Delete 的目标是：

```text
正式文件最终不存在
```

因此如果删除过程中发现：

```text
原始文件本来就不存在
```

或者：

```text
缩略图已经不存在
```

则：

```text
视为已经满足删除目标
```

不因为：

```text
FileNotFound
```

将任务判定为失败。

特别适用于：

```text
file_status = missing
```

的 trashed Icon。

---

# 7. Queue Item 资格失效不算失败【冻结】

Worker 真正执行前如果发现：

```text
status 已经不是 trashed
```

或者：

```text
按当前 trash_retention_days
已经不再过期
```

则：

```text
直接 skip
```

不重试：

```text
不 Notification
不 Pending
```

因为这不是错误，而是：

> 内存 Queue Item 已经过时。

---

# 8. 第二次 Permanent Delete 失败进入 Notification【冻结】

如果同一个单对象 Permanent Delete：

```text
第一次失败
↓
重试
↓
第二次仍失败
```

则：

```text
发送 Notification
```

用户通知语义应明确：

```text
该图标无法正常永久删除
```

并附带必要 context。

例如：

```text
icon_id
filename
删除动作
失败结果
```

---

# 9. 技术原因进入 `technical_detail`【冻结】

Notification 用户层保持简洁。

例如：

```text
图标永久删除失败
```

技术细节：

```text
PermissionError
Read-only filesystem
os.replace failed
I/O error
SQLite error
```

进入：

```text
technical_detail
```

不把底层异常堆到普通用户文案里。

---

# 10. Notification 自己失败时进入 Application Log【冻结】

Permanent Delete 第二次失败：

```text
尝试写 Notification
```

如果 Notification Writer 自己也失败：

```text
按既有 Notification Writer 规则
↓
Application Log
```

不得因为：

```text
“通知删除失败失败”
```

反过来阻塞 Permanent Delete 调度器。

---

# 11. 不为 Permanent Delete 失败新增复杂 Pending 状态【冻结】

当前 Permanent Delete 失败不额外增加新的 Pending Kind。

原因：

```text
已过期 Trash Icon
+
status = trashed
+
尚未真正删除
```

本身已经能够被下一次 Trash Cleaner 重新发现。

因此不需要再建立：

```text
permanent_delete_failed
delete_retry_pending
```

等新的 Pending 记录。

---

# 12. 后续巡检仍可重新尝试【冻结】

第二次失败并 Notification 后：

```text
Icon 仍然保持 trashed
且已经过期
```

后续 Trash Cleaner 再次扫描时：

```text
仍然可以重新发现它
↓
再次尝试 Permanent Delete
```

因此失败不是永久放弃。

---

# 13. 连续失败避免重复 Notification 轰炸【冻结方向】

如果某个 Icon 因为持续性数据卷问题：

```text
每次巡检都失败
```

不应每次都重复产生完全相同的 Notification。

推荐：

```text
同一进程的一次连续失败周期
只发送第一条 Notification
```

后续同类重复失败：

```text
仅写 Application Log
```

直到：

```text
某次 Permanent Delete 成功
```

该连续失败周期结束。

这一去重状态可只放内存，不新增数据库字段。

---

# 14. 正式数据卷采用“默认只读、显式写入”原则【冻结】

Personal Icon Repository 2.0 对正式持久化数据卷规定：

> **默认只读。只有明确业务动作要求改变正式资产时，才允许进行写操作。**

普通业务行为默认不得修改正式数据卷。

---

# 15. 普通读取 / 检查不得顺带修改数据卷【冻结】

以下行为原则上只读：

```text
浏览 Icon
搜索
筛选
Viewer
复制链接
读取原文件
检查文件是否存在
读取状态
完整性检查
Trash 页面展示
Restore
普通管理查询
```

不得出现：

```text
“检查时顺手删掉”
“页面打开时顺手整理”
“读取时自动搬文件”
```

等隐式写入。

---

# 16. 明确资产变更动作才允许写数据卷【冻结】

允许改变正式数据卷的操作必须具有明确业务语义。

例如：

```text
创建新 Icon
强制覆盖 Icon
Permanent Delete
明确确认的文件修复 / 重建
```

这些行为才能：

```text
写入
替换
移动
删除
```

正式文件。

---

# 17. 状态写入与数据卷写入必须区分【冻结】

不是所有“写操作”都等于：

```text
写数据卷
```

例如：

```text
Trash
Restore
重复检查后的移入 Trash
```

只修改：

```text
SQLite 生命周期状态
```

并不修改：

```text
objects/ 正式文件
```

因此：

> SQLite 写入 ≠ 数据卷写入。

---

# 18. 重复检查允许读，也允许写【冻结】

Duplicate Check / 重复检查允许：

```text
读取 Icon
读取 content_hash
判断重复
显示候选
```

同时允许用户执行：

```text
移入 Trash
```

因此它不是纯只读业务。

但它的写入范围被严格限制。

---

# 19. 重复检查不得直接 Permanent Delete【冻结】

重复检查页面即使用户确认：

```text
删除重复 Icon
```

其业务语义也只能是：

```text
active → trashed
trashed_at = 当前时间
```

不允许：

```text
直接 DELETE icon
直接 unlink 正式文件
直接 Permanent Delete
```

---

# 20. 普通业务删除的最高权限是“移入 Trash”【冻结】

包括：

```text
重复检查
普通图库
搜索结果
Viewer
批量整理
其他管理页面
```

如果提供：

```text
删除
```

其最高业务能力只能是：

```text
移入垃圾桶
```

不能直接真正销毁 Icon Object。

---

# 21. Permanent Delete 只允许从 Trash 相关入口触发【冻结】

真正 Permanent Delete 的合法入口严格限制为：

```text
1. Trash 页面
   → 用户点击“永久删除”

2. Trash 页面
   → 用户点击“清空垃圾桶”

3. Trash Cleaner
   → 到期自动清理
```

其他业务模块不得直接触发 Permanent Delete。

---

# 22. Permanent Delete 是统一删除安全闸门【冻结】

整个系统正式形成：

```text
普通业务操作
↓
最多进入 Trash
↓
Trash
↓
Permanent Delete
↓
正式数据卷销毁
```

原则：

> 任何普通检查、管理、整理功能，都不能绕过 Trash 生命周期直接销毁正式资产。

---

# 23. UI 文案应区分“移入垃圾桶”与“永久删除”【冻结方向】

普通页面推荐使用：

```text
移入垃圾桶
```

而不是模糊的：

```text
删除
```

Trash 页面明确使用：

```text
恢复
永久删除
清空垃圾桶
```

避免用户无法判断当前操作是否可恢复。

---

# 24. Permanent Delete 才允许进入正式数据卷删除流程【冻结】

只有真正 Permanent Delete 才能进入：

```text
local_publish_journal
Manifest
backup
正式文件删除
SQLite DELETE icon
```

普通：

```text
Trash
Restore
Duplicate Check 删除
```

均不得进入正式文件删除流程。

---

# 25. 检查型功能默认发现问题，不自动修正正式资产【冻结】

例如：

```text
完整性检查
重复检查
文件检查
Missing 检查
```

其基本原则：

```text
发现
↓
标记 / 展示 / 提示
↓
等待明确业务动作
```

不得因为发现问题：

```text
自动修改正式数据卷
```

除非该功能本身已经进入：

```text
用户明确确认的修复动作
```

---

# 26. 本轮最终冻结结论

1. Permanent Delete 失败后只额外重试一次。
2. 第二次仍失败则 Notification。
3. 不引入复杂 Retry Queue / 指数退避 / 持久化重试表。
4. 数据卷写失败是 Permanent Delete 最主要的失败关注点。
5. 最终 SQLite 提交前失败需要恢复旧状态。
6. committed 后 cleanup 失败不恢复 Icon。
7. committed 后 cleanup 失败通知语义必须是“残留清理失败”，而不是“图标删除失败”。
8. 文件本来不存在视为已经满足删除目标，不算错误。
9. Queue Item 因状态或 retention 变化失效时直接 skip，不算失败。
10. Permanent Delete 第二次失败通知用户。
11. 技术错误进入 `technical_detail`。
12. Notification 自己失败则按既有规则进入 Application Log。
13. Permanent Delete 失败不新增 Pending Kind。
14. 后续 Trash Cleaner 可以重新发现并再次尝试。
15. 连续同类失败应避免 Notification 轰炸，推荐进程内去重。
16. 正式数据卷采用“默认只读、显式写入”原则。
17. 普通浏览、查询、检查不得顺带修改数据卷。
18. 只有明确资产变更动作才允许写正式数据卷。
19. SQLite 状态写入与正式数据卷写入必须明确区分。
20. 重复检查允许读，也允许修改 SQLite 生命周期状态。
21. 重复检查的删除只能“移入 Trash”。
22. 重复检查不得直接 Permanent Delete。
23. 普通图库、搜索、Viewer、批量整理等删除能力最高只能进入 Trash。
24. Permanent Delete 只允许由 Trash 页面显式永久删除、清空垃圾桶、Trash Cleaner 自动清理触发。
25. Permanent Delete 是整个系统唯一正式资产销毁闸门。
26. 普通 UI 推荐使用“移入垃圾桶”，Trash 页面才使用“永久删除”。
27. 只有 Permanent Delete 才能进入正式数据卷删除与 Local Publish 流程。
28. 检查型功能默认只发现问题，不自动修正正式资产。

---

# 27. 下一阶段

至此：

```text
active
↓
Trash
↓
Restore / Expire
↓
Permanent Delete
```

的主生命周期、调度、失败处理与正式数据卷写入边界已经基本闭环。

下一阶段可以继续细化：

```text
Trash Cleaner 并发上限
+
“清空垃圾桶”的批量交互
+
重复检查页面的具体交互
+
Permanent Delete Notification 的 enum / event_type / result_code
```

其中如果继续沿生命周期主线，优先建议：

> 先讨论“清空垃圾桶”和批量 Permanent Delete 的 UI / 并发行为，再结束 Trash 生命周期章节。
