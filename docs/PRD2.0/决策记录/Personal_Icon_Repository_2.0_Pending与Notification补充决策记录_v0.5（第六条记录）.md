# Personal Icon Repository 2.0
# Pending Issue 与 Notification 补充决策记录 v0.5

> 文档类型：阶段性架构 / 产品决策记录  
> 关联文档：
> - `Personal_Icon_Repository_2.0_缩略图与待处理中心补充决策记录_v0.3.md`
> - `Personal_Icon_Repository_2.0_浏览器插件统一搜索与Homepage写入流程决策记录_v0.4.md`
> - `Personal_Icon_Repository_2.0_未决设计与待讨论事项总清单_v0.1.md`
>  
> 用途：补充冻结 `pending_issue` 精简模型、`issue_key` 规则、Bookmark 写入失败与 Pending 的边界、Notification 分类与错误结果记录方式  
> 状态：本轮讨论结论整理  
> 日期：2026-08-18

---

# 1. 本轮讨论范围

本轮主要继续细化：

- `pending_issue` 最终字段收缩；
- `summary / detail / target_type` 是否继续持久化；
- `retry_count` 的语义调整；
- `context` 的 16 KiB 使用边界；
- `kind` 的枚举约束；
- `issue_key` 在不同 `kind` 下的格式；
- `unknown_file` 的相对路径规则；
- `bookmark_write_failed` 是否应该继续进入待处理中心；
- Bookmark 保存流程失败时的即时反馈；
- Notification 的大类 / 小类结构；
- Notification 的分类上限；
- 一次 Bookmark 操作产生几条通知；
- Notification 如何表达“在哪一步失败、为什么失败”；
- `result_code` 与技术错误详情的关系。

---

# 2. pending_issue 继续保持轻量化

## 2.1 删除 summary / detail【冻结】

`pending_issue` 不再持久化：

```text
summary
detail
```

原因：

这两个字段大部分都可以根据：

```text
kind
+
issue_key
+
context
+
当前业务数据
```

在程序层动态生成。

例如：

```text
kind = thumbnail_failed
```

程序可以根据预配置模板生成：

```text
summary = 缩略图生成失败
detail  = 图标 {filename} 的缩略图生成失败，已尝试 {attempt_count} 次。
```

其中：

```text
{filename}
{attempt_count}
```

由当前业务数据和待处理记录动态填充。

因此：

> 数据库存当前事实，程序负责生成展示文案。

这样以后调整中文文案、增加多语言或修改 UI 描述时，不需要迁移旧数据库记录。

---

## 2.2 删除 target_type【冻结】

`target_type` 删除。

原因：

`kind` 本身已经足够确定问题对象类型。

例如：

```text
thumbnail_failed
→ Icon

icon_missing
→ Icon

unknown_file
→ File
```

因此：

```text
kind = icon_missing
target_type = icon
```

属于重复表达。

---

## 2.3 target_key 改为 issue_key【冻结】

原：

```text
target_key
```

改为：

```text
issue_key
```

原因：

并不是所有待处理问题都一定对应一个正式业务对象。

例如：

```text
thumbnail_failed
→ Icon ID

unknown_file
→ 相对文件路径
```

未来也可能存在以其他稳定指纹作为问题身份的情况。

因此：

> `issue_key` 表示“这一类问题中的哪一个具体问题”。

---

# 3. attempt_count【冻结】

原字段：

```text
retry_count
```

改为：

```text
attempt_count
```

含义：

> 当前问题实际已经执行过多少次处理尝试。

它不只表示“重试”。

例如：

```text
thumbnail_failed
```

在进入 Pending 之前，系统已经自动尝试生成缩略图一次。

因此：

```text
attempt_count = 1
```

比：

```text
retry_count = 0
```

更准确。

---

# 4. context 使用边界

## 4.1 context 继续保留【冻结】

字段：

```text
context
```

继续作为：

> 当前待处理问题重新执行处理时所需的额外上下文。

规则：

- nullable；
- 建议保存 JSON；
- 只保存无法从现有业务表重新推导的信息；
- 不复制完整 Icon Object 或其他正式业务对象。

例如：

```text
icon_missing
```

如果 `source_url` 已经存在于 `icon` 表：

```text
context
```

就不应该重复保存 `source_url`。

---

## 4.2 16 KiB 不是 SQLite 字段硬限制【冻结】

数据库层：

```text
context TEXT NULL
```

不增加：

```sql
CHECK(length(context) <= 16384)
```

当前的 16 KiB 定义为：

> 通用 Pending 模型的业务使用边界，而不是 SQLite 字段能力上限。

建议规则：

```text
context JSON
↓
序列化
↓
按 UTF-8 字节数计算

<= 16 KiB
→ 允许作为普通 pending_issue.context

> 16 KiB
→ 不应继续简单塞入通用 context
```

如果某一种问题长期需要超过该规模的恢复数据：

> 说明它已经不是普通 Pending 问题，应重新评估是否需要独立业务表 / 专用恢复模型。

此时 `pending_issue` 只保存必要引用。

因此：

```text
16 KiB
```

是：

> 通用待处理事项的设计边界。

不是：

> SQLite 字段长度限制。

---

# 5. kind 枚举约束

## 5.1 kind 在数据库层做枚举约束【冻结】

`kind` 不是用户自定义标签，而是正式业务类型。

因此 SQLite 应通过 `CHECK` 限制合法值。

当前首批 Pending `kind` 收缩为：

```text
thumbnail_failed
icon_missing
unknown_file
```

原先讨论中的：

```text
bookmark_write_failed
```

本轮决定移出 Pending，详见后文。

方向示例：

```sql
kind TEXT NOT NULL CHECK (
    kind IN (
        'thumbnail_failed',
        'icon_missing',
        'unknown_file'
    )
)
```

新增正式 Pending 类型时：

```text
新增 kind
+
新增 handler
+
新增 UI 模板
+
对应数据库 Schema 迁移
```

这是可以接受的。

---

# 6. issue_key 基础规则

`pending_issue` 通过：

```text
kind + issue_key
```

唯一确定一个当前问题。

统一约束：

```text
UNIQUE(kind, issue_key)
```

数据库不负责理解 `issue_key` 的业务语义。

其具体格式由对应 `kind` 决定。

---

# 7. Icon 类 Pending 的 issue_key

## 7.1 thumbnail_failed【冻结】

```text
kind = thumbnail_failed
issue_key = <icon_id>
```

例如：

```text
kind = thumbnail_failed
issue_key = I_A82F19C3
```

不保存：

```text
icon:I_A82F19C3
```

也不保存 filename。

原因：

Icon ID 已经是 Local Icon Object 的稳定身份。

---

## 7.2 icon_missing【冻结】

同样：

```text
kind = icon_missing
issue_key = <icon_id>
```

例如：

```text
kind = icon_missing
issue_key = I_A82F19C3
```

filename 可以修改，不适合作为问题身份。

---

# 8. unknown_file 的 issue_key

## 8.1 使用相对于 objects 根目录的路径【冻结】

正式原图目录：

```text
/app/icons/objects/
```

内部继续使用 16 Bucket：

```text
/app/icons/objects/0/
/app/icons/objects/1/
...
/app/icons/objects/A/
...
/app/icons/objects/F/
```

如果发现未知文件：

```text
/app/icons/objects/A/MyIcon.SVG
```

保存：

```text
kind = unknown_file
issue_key = A/MyIcon.SVG
```

不保存：

```text
/app/icons/objects/A/MyIcon.SVG
```

也不保存：

```text
objects/A/MyIcon.SVG
```

---

## 8.2 保留真实大小写【冻结】

未知文件尚未成为正式 Local Icon Object。

因此不套用正式 `filename` 的统一小写规则。

例如：

```text
MyIcon.SVG
```

必须继续保存：

```text
A/MyIcon.SVG
```

而不是自动转换为：

```text
A/myicon.svg
```

原因：

Linux 文件系统大小写敏感。

不同大小写可能代表不同真实文件。

---

## 8.3 unknown_file 路径格式【冻结】

`issue_key`：

```text
相对于 /app/icons/objects/
+
保留真实大小写
+
统一使用 /
+
不带开头 /
+
不允许 ..
```

示例：

```text
A/MyIcon.SVG
F/test/icon.png
```

---

# 9. pending_issue 当前字段方向

当前收缩为：

```text
pending_issue
────────────────────────
id
kind
issue_key
context
attempt_count
last_error
created_at
last_attempt_at
```

当前 SQL 方向：

```text
id
→ INTEGER PRIMARY KEY AUTOINCREMENT

kind
→ TEXT NOT NULL
→ CHECK 正式 kind 枚举

issue_key
→ TEXT NOT NULL

context
→ TEXT NULL
→ JSON
→ 数据库不强制 16 KiB

attempt_count
→ INTEGER NOT NULL DEFAULT 0

last_error
→ TEXT NULL

created_at
→ TEXT NOT NULL

last_attempt_at
→ TEXT NULL

UNIQUE(kind, issue_key)
```

明确不再加入：

```text
target_type
target_key
summary
detail
priority
resolved
archived
handler
actions
```

---

# 10. Bookmark 写入失败退出 Pending【冻结】

此前讨论方向中曾考虑：

```text
bookmark_write_failed
→ pending_issue
```

本轮正式调整：

> Bookmark 保存 / 写入失败不进入 `pending_issue`。

原因：

Bookmark 保存属于：

> 即时交互操作。

用户点击保存后，必须立即知道：

```text
成功
或
失败
```

不应该：

```text
写入失败
↓
用户以后再去 PIR 待处理中心查看
```

因此 Bookmark 流程采用：

```text
Browser Extension
↓
Final Bookmark Request
↓
PIR
↓
立即执行
↓
立即返回成功 / 失败
```

失败时：

```text
插件立即显示具体失败阶段和原因
```

---

# 11. Bookmark 流程失败不回滚已成功的 Icon Object【冻结】

如果流程为：

```text
Remote Candidate
↓
成功保存为 Local Icon Object
↓
成功生成 Icon ID
↓
Homepage 写入失败
```

则：

```text
Icon Object 保留
```

不因为 Homepage 写入失败而回滚图标。

原因：

```text
Icon 保存
```

与：

```text
Homepage Bookmark 写入
```

是两个前后衔接、但职责独立的阶段。

后续重新提交 Bookmark 时：

```text
直接复用已有 Icon ID
```

避免重复下载 / 重复创建 Icon Object。

---

# 12. Bookmark 操作采用“首次失败立即停止”【冻结】

一次 Bookmark 保存操作按顺序执行。

示意：

```text
① 落实 Icon Object
↓
② Icon 健康检查
↓
③ Homepage YAML 读取 / 解析 / 校验
↓
④ Bookmark 写入
↓
⑤ 完成
```

任意一步失败：

```text
立即停止后续步骤
```

并向浏览器插件返回失败结果。

---

# 13. 一次 Bookmark 操作最多一条 Notification【冻结】

同一次用户操作：

```text
最多产生一条 PIR Notification
```

不会产生：

```text
图标创建成功
Icon 检查成功
YAML 解析成功
Bookmark 写入失败
```

四条通知。

中间成功步骤只属于流程内部状态。

Notification 只记录：

> 本次操作最终停在了哪里。

例如：

```text
图标创建失败
```

或：

```text
Homepage YAML 解析失败
```

或：

```text
Bookmark 写入失败
```

---

# 14. Bookmark 成功也记录 Notification【冻结】

如果整个流程全部成功：

```text
Bookmark 保存成功
```

PIR Notification 也可以记录成功事件。

同时：

```text
浏览器插件
→ 即时显示保存成功
```

Notification 作为：

> 后续可查看的历史记录。

---

# 15. Notification 采用“大类 + 具体事件”【冻结】

Notification 分类不是无限细碎的单层分类。

采用：

```text
category
+
event_type
```

---

## 15.1 category 是大类【冻结】

例如：

```text
bookmark
icon
thumbnail
source
system
```

具体最终枚举后续继续细化。

`category` 的职责：

> 用于通知中心大类归属与分类数量上限。

---

## 15.2 event_type 是具体事件【冻结】

以 Bookmark 为例：

```text
category = bookmark
```

其 `event_type` 可以是：

```text
bookmark_saved
icon_create_failed
icon_check_failed
homepage_yaml_failed
bookmark_write_failed
```

具体枚举可在 Bookmark 流程继续细化时补充。

---

# 16. Notification 数量上限【冻结方向】

通知数量控制采用两层：

```text
通知总上限
+
category 大类上限
```

例如：

```text
全局总上限
→ 限制整个 Notification 表规模

bookmark 上限
→ 限制 Bookmark 类通知数量

icon 上限
→ 限制 Icon 类通知数量
```

---

## 16.1 event_type 不设置独立上限【冻结】

小类：

```text
event_type
```

不单独限制数量。

例如 Bookmark 类中：

```text
bookmark_saved
homepage_yaml_failed
bookmark_write_failed
icon_create_failed
```

它们共同受：

```text
category = bookmark
```

的大类上限约束。

因此：

> 小类能保留多少条，最终由大类上限决定。

---

# 17. Notification 不再额外设置 result 字段【冻结】

不增加：

```text
result = success / failed
```

原因：

成功 / 失败可以由 `event_type` 直接表达。

例如：

```text
bookmark_saved
```

表示成功。

```text
bookmark_write_failed
```

表示失败。

成功只有：

> 整条 Bookmark 流程完整跑通

这一种情况。

因此不需要额外重复保存 `result`。

---

# 18. 二级结果字段改为 result_code【冻结】

此前曾讨论：

```text
error_code
```

但由于成功事件也需要明确值：

```text
success
```

因此最终字段方向改为：

```text
result_code
```

而不是：

```text
error_code
```

---

## 18.1 result_code 含义【冻结】

```text
event_type
→ 发生在哪一步 / 发生了什么

result_code
→ 这一步具体是什么结果 / 为什么失败
```

例如：

```text
category    = bookmark
event_type  = bookmark_saved
result_code = success
```

以及：

```text
category    = bookmark
event_type  = homepage_yaml_failed
result_code = invalid_yaml
```

以及：

```text
category    = bookmark
event_type  = bookmark_write_failed
result_code = permission_denied
```

---

# 19. result_code 不允许全局自由组合【冻结】

`result_code` 字段可以被不同事件复用。

例如：

```text
permission_denied
timeout
file_not_found
```

可能适用于多个事件。

但：

> 并不是任何 `event_type` 都允许搭配任何 `result_code`。

采用：

```text
event_type
→ allowed_result_codes
```

的程序层映射。

例如：

```text
homepage_yaml_failed
允许：
- invalid_yaml
- file_not_found
- read_failed
- permission_denied
- unknown_error
```

而：

```text
icon_create_failed
```

可能允许：

```text
download_failed
unsupported_format
filename_conflict
storage_failed
unknown_error
```

程序必须防止出现：

```text
event_type = homepage_yaml_failed
result_code = download_failed
```

这种语义错误组合。

---

# 20. unknown_error【冻结】

如果程序捕获到了实际异常，但暂时无法映射到现有正式 `result_code`：

```text
result_code = unknown_error
```

不留空。

这样：

```text
result_code
```

始终有明确值。

---

# 21. success【冻结】

成功事件：

```text
result_code = success
```

不使用：

```text
NULL
```

例如：

```text
category    = bookmark
event_type  = bookmark_saved
result_code = success
```

因此当前方向：

```text
result_code
→ NOT NULL
```

---

# 22. technical_detail【冻结】

Notification 需要保存本次事件中：

> 无法从分类字段重新推导的实际技术详情。

字段方向：

```text
technical_detail
```

它可以保存：

- 底层异常的关键报错行；
- YAML parser 的具体错误位置；
- 文件系统错误；
- 网络错误摘要；
- 程序自己生成的技术性说明。

例如：

```text
category    = bookmark
event_type  = homepage_yaml_failed
result_code = invalid_yaml

technical_detail =
mapping values are not allowed here at line 18, column 14
```

---

## 22.1 technical_detail 不要求必须是原始异常原文【冻结】

如果存在底层异常：

```text
提取关键报错行 / 几行
```

如果没有可直接使用的原始异常，但程序明确知道技术原因：

```text
允许程序生成技术说明
```

因此：

> `technical_detail` 是技术诊断信息，不是严格意义上的“原始异常文本”。

---

## 22.2 不保存完整 Stack Trace【冻结方向】

Notification 不应成为完整日志系统。

推荐：

```text
Notification
→ 保存有意义的技术错误摘录

Log
→ 保存完整 Stack Trace / 调试细节
```

避免通知中心被大量内部堆栈信息淹没。

---

# 23. Notification 展示文本继续由程序生成【冻结方向】

Notification 的用户可读：

```text
标题
摘要
处理建议
```

尽量通过：

```text
category
+
event_type
+
result_code
+
technical_detail
```

由程序模板生成。

例如：

```text
event_type = homepage_yaml_failed
result_code = invalid_yaml
```

程序可以生成：

```text
Homepage 配置解析失败
bookmarks.yaml 格式无效，请检查配置文件。
```

如果用户展开“详细信息”：

```text
technical_detail
```

可以显示：

```text
mapping values are not allowed here at line 18, column 14
```

这样用户既能理解问题，也有足够信息自行搜索或排查。

---

# 24. Bookmark Notification 当前逻辑模型

一次 Bookmark 保存：

```text
Browser Extension
↓
Final Bookmark Request
↓
PIR
↓
逐阶段执行
```

失败：

```text
第一次失败
↓
停止后续步骤
↓
生成结构化结果：

category
event_type
result_code
technical_detail
↓
一份结果同时用于：

Browser Extension 即时提示
+
PIR Notification 历史记录
```

成功：

```text
全部阶段完成
↓
category = bookmark
event_type = bookmark_saved
result_code = success
↓
插件提示成功
+
Notification 保存成功历史
```

---

# 25. 本轮对旧设计的修订

## 删除 Pending 类型

旧方向：

```text
bookmark_write_failed
→ pending_issue
```

本轮取消。

新的首批 Pending：

```text
thumbnail_failed
icon_missing
unknown_file
```

---

## 删除待处理字段

旧：

```text
target_type
target_key
summary
detail
retry_count
```

新：

```text
issue_key
attempt_count
```

其中：

```text
target_type → 删除
summary → 删除
detail → 删除
target_key → issue_key
retry_count → attempt_count
```

---

## Notification 新增明确方向

```text
category
event_type
result_code
technical_detail
```

其中：

```text
category
→ 大类

event_type
→ 具体发生了什么 / 哪一步失败

result_code
→ 具体结果 / 为什么失败

technical_detail
→ 当时实际技术错误或技术说明
```

---

# 26. 当前仍未完全冻结

本轮暂未继续确定：

1. Notification 最终 SQLite Schema；
2. Notification 的主键类型；
3. Notification 的时间字段；
4. 已读 / 未读字段最终命名；
5. Notification 总上限具体数值；
6. 各 `category` 默认上限；
7. Notification 清理顺序；
8. Notification 首批正式 `category` 枚举；
9. Bookmark 首批正式 `event_type` 枚举；
10. 各 `event_type` 对应允许的 `result_code`；
11. `technical_detail` 是否需要业务层长度建议；
12. Notification 是否需要额外 `context`；
13. Browser Extension 与 Notification 是否完全复用同一套用户提示模板；
14. Homepage Adapter 各阶段的正式错误码；
15. Bookmark 成功 / 失败通知中是否保存 Bookmark 的最小识别信息。

以上留待下一轮继续采用“逐项提问、逐项冻结”的方式讨论。

---

# 27. 本轮核心结论

## Pending

```text
pending_issue
=
当前仍未解决、未来还需要继续处理的问题
```

保持轻量。

当前字段方向：

```text
id
kind
issue_key
context
attempt_count
last_error
created_at
last_attempt_at
```

---

## issue_key

```text
thumbnail_failed
→ Icon ID

icon_missing
→ Icon ID

unknown_file
→ 相对于 /app/icons/objects/ 的真实相对路径
```

---

## Bookmark

```text
Bookmark 保存失败
→ 即时返回插件
→ 不进入 Pending
```

---

## Notification

```text
Notification
=
已经发生过的历史事件
```

一次 Bookmark 操作：

```text
最多一条结果通知
```

首次失败：

```text
立即停止后续流程
```

成功：

```text
也记录一条成功通知
```

---

## Notification 分类

```text
category
→ 大类，用于分类与数量上限

event_type
→ 小类，说明发生了什么

result_code
→ 说明具体结果 / 失败原因

technical_detail
→ 保存实际技术诊断信息
```

---

## 数量控制

```text
全局通知总上限
+
category 大类上限
```

`event_type` 不设置独立上限。

---

本记录作为后续：

- `pending_issue` SQLite Schema；
- Notification SQLite Schema；
- Bookmark / Homepage Adapter 错误模型；
- Browser Extension 即时结果反馈；

继续细化的直接输入。
