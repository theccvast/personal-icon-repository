# Personal Icon Repository 2.0 决策记录 v0.12

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.11.md`  
> 关联文档：`Personal_Icon_Repository_2.0_Icon_Object与本地存储决策记录_v0.1.md`  
> 参考实现：现有 `personal-icon-repository` 项目中的 SQLite Schema、Upload 写入与 Sync Publish / Recovery 机制  
> 日期：2026-08-18

---

# 1. 本轮讨论范围

Notification 专题在 v0.11 收口后，设计主线正式回到 Personal Icon Repository 2.0 的核心数据模型。

本轮主要确认：

- 全局时间字段存储规则；
- `icon` 核心字段的 SQLite CHECK / UNIQUE 边界；
- `filename` 的规范化、唯一性与冲突处理；
- 强制覆盖的业务语义；
- `status / file_status / trashed_at` 的联合约束；
- 新 Icon Object 创建后的默认状态；
- 文件正式写入数据卷时的安全发布机制；
- 是否沿用旧项目的 Journal + Manifest 发布方案；
- 2.0 `local_publish_journal` 的最小字段；
- Journal 的阶段状态与崩溃恢复判定。

---

# 2. 全局时间字段统一采用毫秒时间戳【冻结】

从本轮开始，Personal Icon Repository 2.0 统一采用：

```text
UTC Unix 毫秒时间戳
```

SQLite 类型统一：

```text
INTEGER
```

适用于所有表达“时间点”的字段，例如：

```text
created_at
trashed_at
last_attempt_at
last_successful_at
Notification.created_at
Journal.created_at
```

原则：

> 除非某个时间字段具有非常特殊的语义，确实不适合使用普通时间点表达，否则不再逐字段讨论秒 / 毫秒、TEXT / INTEGER 等格式。

特殊字段如未来确有需要，再单独讨论。

因此：

> 旧项目中仍存在的 `int(time.time())` 秒级时间写法，不作为 2.0 设计继续沿用。

---

# 3. `icon` 表核心字段继续保持七字段模型【冻结】

当前核心字段继续为：

```text
icon
────────────────────────────
icon_id
filename
content_hash
source_url
status
file_status
trashed_at
```

本轮不新增：

```text
storage_path
created_at
updated_at
source_type
library_id
icon_location
```

其中物理路径继续通过：

```text
icon_id + filename
```

按固定 Bucket 规则动态推导。

---

# 4. `icon_id` 采用强数据库检查【冻结】

`icon_id` 是 Icon Object 的稳定身份，因此数据库必须负责最后的格式与唯一性保证。

核心规则：

```text
TEXT
PRIMARY KEY
I_ + 8 位十六进制随机值
```

格式 CHECK 应与正式 Icon ID 生成器保持完全一致。

数据库职责：

- 防止非法格式 ID 进入核心表；
- 保证 ID 唯一；
- 不依赖业务层“理论上不会生成错误 ID”。

业务层仍负责：

- 使用密码学安全随机方式生成 ID；
- 在写入前提供正常的业务校验与错误信息。

---

# 5. `content_hash` 采用强数据库检查【冻结】

2.0 `content_hash` 正式采用：

```text
SHA-256
```

数据库存储形式：

```text
TEXT NOT NULL
64 位十六进制字符串
```

SQLite 应检查：

- 长度必须为 64；
- 字符必须符合最终统一的十六进制表示形式。

业务层负责：

- 对实际文件计算 SHA-256；
- 写入规范化 Hash。

数据库负责：

- 防止明显无效的 Hash 值进入核心表。

---

# 6. `content_hash` 不设置 UNIQUE【冻结】

Hash 不代表 Icon Object 身份。

允许：

```text
Icon A
content_hash = X

Icon B
content_hash = X
```

两个不同 Icon Object 可以拥有完全相同的文件内容。

因此明确禁止：

```sql
UNIQUE(content_hash)
```

`content_hash` 只用于：

- 精确内容查重；
- 完整性检查；
- 内容变化判断；
- 恢复 / 重下载后的重新计算；
- HTTP ETag 等后续可能的派生用途。

---

# 7. `filename` 的数据库职责【冻结】

`filename` 使用中等强度数据库约束。

SQLite 至少负责：

```text
NOT NULL
非空
全局 UNIQUE
必须是单一文件名而不是路径
不能为 "." / ".."
```

不得允许类似：

```text
icons/github.svg
../github.svg
.
..
```

进入正式 `filename`。

---

# 8. filename 规范化由业务层负责【冻结】

数据库不负责执行完整 filename 规范化。

业务层负责：

```text
收到 filename
↓
清理 / 规范化
↓
统一为系统正式存储形式
↓
再进行冲突判断与写入
```

当前已经确定：

> 正式保存的 filename 统一采用业务层规范化后的形式。

数据库不额外通过复杂 `lower()` / Unicode COLLATE 规则重复实现一套不完整的大小写规范化。

原因：

SQLite 内建大小写规则并不适合作为完整 Unicode filename 规范化引擎。

---

# 9. 文件格式白名单属于业务层【冻结】

现有项目已经拥有：

```text
svg
png
jpg
webp
gif
ico
avif
```

等格式识别与：

```text
jpeg → jpg
```

规范化逻辑。

但允许哪些格式属于：

> 当前程序支持能力

而不是：

> Icon Object 永远不允许违反的数据事实。

因此不把完整格式白名单直接写入 `filename` SQLite CHECK。

以后增加 / 删除支持格式时，不应因此重建 `icon` 表。

---

# 10. filename 唯一性采用“业务预检 + SQLite 最终保证”【冻结】

业务层负责主动查询：

```text
规范化 filename
↓
查询是否已经存在同名 Icon
```

这样可以在真正写入前给用户明确反馈。

但业务层查询不能作为唯一性的最终保证，因为并发情况下可能发生：

```text
请求 A 查询 → 不存在
请求 B 查询 → 不存在

请求 A INSERT
请求 B INSERT
```

因此正式规则：

> `UNIQUE(filename)` 是 filename 全局唯一性的最终数据库保证。

业务层预检的职责只是：

- 改善用户体验；
- 提前进入冲突处理流程。

SQLite UNIQUE 的职责是：

- 消除并发窗口；
- 保证数据库永远不会同时存在两个相同 filename 的 Icon Object。

---

# 11. filename 冲突默认直接拒绝【冻结】

如果业务层发现：

```text
filename 已存在
```

且本次请求没有明确携带强制覆盖参数，则：

```text
直接拒绝保存
```

用户可自行选择：

```text
修改 filename 后重新尝试
```

或：

```text
勾选“强制覆盖”
↓
重新提交
```

系统不自动替用户：

- 改名；
- 增加随机后缀；
- 覆盖旧对象；
- 合并两个对象。

---

# 12. `force_overwrite` 是单次请求参数，不进入数据库【冻结】

强制覆盖只表达：

> 本次操作如果发现同名对象，允许覆盖已有 Icon Object。

例如：

```json
{
  "filename": "github.svg",
  "force_overwrite": true
}
```

它不是 Icon Object 的持久状态。

因此不增加：

```text
icon.force_overwrite
```

等数据库字段。

---

# 13. 强制覆盖保留原 Icon ID【冻结】

如果：

```text
github.svg
```

已经属于：

```text
icon_id = I_xxxxxxxx
```

用户再次保存同名文件并明确：

```text
force_overwrite = true
```

则正式语义为：

```text
更新已有 Icon Object
```

不是：

```text
删除旧对象
+
创建新对象
```

覆盖后保持：

```text
icon_id
filename
```

不变。

根据新内容更新：

```text
实际文件
content_hash
source_url（如本次具有新的来源）
file_status = available
缩略图
```

因此原有 Icon ID 外链继续保持稳定。

---

# 14. 强制覆盖不是绕过 UNIQUE【冻结】

正常创建：

```text
INSERT icon
↓
UNIQUE(filename) 最终兜底
```

强制覆盖：

```text
查询已有 filename
↓
找到目标 Icon Object
↓
UPDATE 该 Icon
```

因此：

> 强制覆盖不是绕过 `UNIQUE(filename)`，而是从“新建对象”流程切换为“更新已有对象”流程。

---

# 15. `status` 与 `file_status` 继续保持两个独立维度【冻结】

生命周期状态：

```text
status
├─ active
└─ trashed
```

实际文件状态：

```text
file_status
├─ available
└─ missing
```

二者表达不同事实。

允许：

```text
active  + available
active  + missing
trashed + available
trashed + missing
```

不建立：

```text
status → 强制决定 file_status
```

的联合限制。

---

# 16. `status / trashed_at` 建立强联合 CHECK【冻结】

`trashed_at` 只在 Icon Object 进入 Trash 后才有意义。

因此数据库必须保证：

```text
status = active
→ trashed_at IS NULL
```

以及：

```text
status = trashed
→ trashed_at IS NOT NULL
```

概念 SQL：

```sql
CHECK (
    (status = 'active' AND trashed_at IS NULL)
    OR
    (status = 'trashed' AND trashed_at IS NOT NULL)
)
```

`trashed_at` 一旦存在，按全局规则保存：

```text
UTC Unix 毫秒时间戳
INTEGER
```

---

# 17. 新 Icon Object 默认状态【冻结】

一个 Icon Object 正式创建成功后，默认：

```text
status      = active
file_status = available
trashed_at  = NULL
```

因此数据库推荐直接提供：

```text
status DEFAULT 'active'
file_status DEFAULT 'available'
```

并保留各自枚举 CHECK。

---

# 18. 创建阶段文件写入失败时不创建 missing Icon【冻结】

`missing` 的语义正式收口为：

> 一个已经成立的 Icon Object，本来应该存在本地文件，但后来检测不到对应文件。

因此：

```text
正式文件写入失败
```

发生在 Icon Object 真正创建之前时：

```text
整个创建失败
```

不得创建：

```text
active + missing
```

的新对象作为“半成功结果”。

正确流程：

```text
文件获取 / 校验 / 准备失败
↓
创建失败
↓
icon 表不产生新对象
```

只有已经成立的对象后续文件异常消失，才更新：

```text
file_status:
available → missing
```

---

# 19. 正式数据卷写入采用安全发布机制【冻结】

2.0 不采用：

```text
下载完成
↓
直接粗暴覆盖 objects/
↓
再尝试更新 SQLite
```

的简单写入方式。

原因：

文件系统与 SQLite 无法天然处于同一个事务。

尤其强制覆盖时，如果：

```text
旧文件已经被新文件覆盖
↓
SQLite UPDATE 随后失败
```

可能导致数据库仍是旧状态，但旧文件已经永久丢失。

因此 2.0 正式沿用旧项目成熟的安全发布思想。

---

# 20. 继续采用“SQLite Journal + 数据卷 Manifest”方案【冻结】

本轮对比两种方案：

```text
A. SQLite Journal + Manifest
B. Manifest Only
```

最终选择：

> **方案 A。**

理由：

- 原项目已经拥有相对成熟的实现；
- Journal 可明确指出是否存在未完成跨文件系统事务；
- Manifest 专门描述文件恢复细节；
- 两者职责分离；
- 强制覆盖等操作需要可靠 backup / recovery；
- 没有必要为了“少一张很小的表”重新设计另一套弱化版恢复机制。

---

# 21. 2.0 不原样继承旧 Sync Journal【冻结】

旧项目 `sync_publish_journal` 中的：

```text
target_library_id
operation_kind = initial / incremental
old_remote_revision
new_remote_revision
```

属于旧 Library Sync 语义。

2.0 不继续保留这些字段。

2.0 改为：

> 面向 Local Icon Object 的通用文件发布 Journal。

暂定表名：

```text
local_publish_journal
```

---

# 22. Local Icon Publish 的职责边界【冻结】

获取阶段可以在普通临时区域执行：

```text
下载
上传接收
格式校验
大小校验
内容校验
SHA-256
filename 规范化
冲突预检
```

这些失败时可以直接丢弃临时数据。

当操作真正准备改变：

```text
正式 objects/
+
SQLite Icon Object
```

时，进入：

```text
Local Icon Publish
```

正式发布阶段使用持久化数据卷中的：

```text
staged
backup
manifest
```

保证容器中断后仍有恢复基础。

---

# 23. 当前明确进入 Local Icon Publish 的操作【冻结】

当前已经明确：

```text
create
overwrite
```

必须使用 Local Icon Publish。

其中：

### create

需要保证：

```text
正式文件
+
SQLite 新 Icon Object
```

不会出现半完成状态。

### overwrite

需要保证：

```text
旧正式文件 backup
+
新文件切换
+
SQLite UPDATE
```

可以在失败时恢复到操作前状态。

其他操作例如：

```text
rename
trash
restore
permanent_delete
```

是否进入 Local Icon Publish，等对应流程细化时再决定。

原则：

> 只有真正同时修改 SQLite 与正式数据卷文件、并存在中断一致性风险的操作，才进入 Local Icon Publish。

---

# 24. Local Publish 继续采用 staged + backup + manifest【冻结】

发布目录沿用旧项目思想，但名称和路径按 2.0 重构。

概念：

```text
.publish/{job_id}/
├─ manifest.json
├─ staged/
└─ backup/
```

职责：

```text
staged
→ 准备发布的新文件

backup
→ 被替换 / 删除前的旧正式文件

manifest
→ 记录本次文件系统应该执行及恢复的操作
```

正式路径仍由：

```text
icon_id + filename
```

推导到：

```text
/app/icons/objects/{bucket}/{filename}
```

---

# 25. `manifest_sha256` 继续保留【冻结】

不因为 2.0 精简而删除 Manifest Hash。

SQLite Journal 中保存：

```text
manifest_sha256
```

用于确认：

> 恢复程序读取到的 `manifest.json`，确实是这笔 Journal 正式认可的完整 Manifest。

Manifest 应采用原子写入方式。

写入完成后：

```text
计算 SHA-256
↓
写入 Journal
↓
进入 publishing
```

这样可以识别：

- Manifest 写入不完整；
- 文件损坏；
- Manifest 与 Journal 不匹配。

---

# 26. `local_publish_journal` 最小字段【阶段性冻结】

当前最小字段：

```text
id
operation
target_icon_id
phase
manifest_sha256
created_at
```

职责如下：

| 字段 | 作用 |
|---|---|
| `id` | Journal 内部主键 / Job ID |
| `operation` | 本次 Local Publish 操作类型 |
| `target_icon_id` | 本次发布对应的目标 Icon ID |
| `phase` | 当前发布阶段 |
| `manifest_sha256` | 当前正式 Manifest 的 SHA-256 |
| `created_at` | Journal 创建时间，UTC Unix 毫秒 |

---

# 27. `target_icon_id` 不建立 Icon 外键【冻结】

对于：

```text
operation = create
```

Journal 创建时：

```text
target_icon_id
```

已经分配，但：

```text
icon 表中的对象尚未 INSERT
```

因此不能建立：

```sql
REFERENCES icon(icon_id)
```

否则 create 在概念上无法成立。

`target_icon_id` 表示：

> 本次发布最终要创建或修改的 Icon Object 身份。

---

# 28. 同一 Icon 同时只能存在一个未完成 Publish【冻结】

Journal 对：

```text
target_icon_id
```

设置唯一性限制。

即：

> 同一个 Icon Object 同一时间只能存在一笔未完成 Local Publish。

例如：

```text
I_xxxxxxxx
```

正在执行 overwrite 时，不允许另一笔 overwrite 同时进入正式发布阶段。

目的：

- 防止多个 Job 同时争用同一正式文件；
- 防止 backup 相互覆盖；
- 避免恢复顺序变得不可判定。

---

# 29. Journal 采用三阶段短生命周期【冻结】

2.0 不再完全照搬旧项目：

```text
preparing
→ publishing
```

两阶段模型。

改为：

```text
preparing
→ publishing
→ committed
→ 删除 Journal
```

`committed` 不是历史状态。

它只表示：

> SQLite 最终业务状态已经提交成功，但发布目录 / Journal 可能尚未完成清理。

清理完成后该 Journal 行直接删除。

---

# 30. `preparing` 的正式语义【冻结】

```text
phase = preparing
```

表示：

- Journal 已创建；
- staged / manifest 正在准备；
- 正式 live 文件尚未进入不可逆切换；
- `manifest_sha256` 尚未正式确认。

此阶段如果进程中断：

> 不需要根据新 Icon 状态进行复杂恢复，只需放弃本次尚未发布的准备数据。

---

# 31. `publishing` 的正式语义【冻结】

进入：

```text
phase = publishing
```

的前置条件：

```text
Manifest 已原子写入
+
manifest_sha256 已计算
+
Journal 已保存该 Hash
```

此时表示：

- 正式文件可能已经开始切换；
- backup 可能已经产生；
- SQLite 最终 Icon 状态尚未确认提交。

因此容器在此阶段中断：

```text
下次启动
↓
校验 Manifest
↓
按照 Manifest 恢复文件系统到发布前状态
```

---

# 32. `committed` 的正式语义【冻结】

```text
phase = committed
```

表示：

> SQLite 最终业务变更已经成功提交。

例如 overwrite：

```text
UPDATE icon
SET content_hash = ...,
    source_url = ...,
    file_status = 'available'
```

与：

```text
UPDATE local_publish_journal
SET phase = 'committed'
```

必须处于：

> **同一个 SQLite 事务**

两者一起成功，或一起 rollback。

因此：

```text
Journal = publishing
```

即可明确解释为：

> Icon 最终数据库事务未成功提交，需要文件恢复。

而：

```text
Journal = committed
```

即可明确解释为：

> Icon 最终数据库事务已成功提交，不再恢复旧文件，只需要清理残留发布数据。

---

# 33. 为什么 2.0 增加 `committed`【冻结理由】

旧 Sync Journal 可以通过：

```text
new_remote_revision
```

与 Library 当前 Revision 对比，判断数据库到底已经提交新状态还是仍停留在旧状态。

2.0 已经删除：

```text
Library
Remote Revision
Sync Revision
```

如果仍只保留：

```text
preparing
publishing
```

则发布中断后需要重新通过：

```text
content_hash
filename
其他字段
```

猜测数据库是否已经提交。

因此 2.0 增加：

```text
committed
```

作为明确的数据库提交标记。

它不是增加长期业务状态，而是：

> 用一个极短生命周期状态替代旧 Sync 对 Remote Revision 的依赖。

---

# 34. Journal 状态流转由 SQLite 限制【冻结】

允许：

```text
preparing → publishing
publishing → committed
```

禁止：

```text
preparing → committed
publishing → preparing
committed → publishing
committed → preparing
```

建议继续沿用旧项目 Trigger 思想限制状态流转。

Journal 创建后：

```text
operation
target_icon_id
created_at
```

不得随意修改。

`manifest_sha256`：

```text
preparing
→ NULL

preparing → publishing
→ 写入正式 SHA-256

publishing / committed
→ 不再修改
```

---

# 35. Journal 当前 operation 初始枚举【阶段性冻结】

第一阶段只需要：

```text
create
overwrite
```

不提前写入尚未证明需要 Journal 的：

```text
rename
trash
restore
delete
```

未来如果对应业务流程确认：

> 必须同时改变 SQLite 与正式文件系统，并且存在崩溃一致性风险

再增加新的 operation。

---

# 36. create 发布流程【冻结方向】

概念流程：

```text
获取 / 上传文件
↓
格式与内容校验
↓
计算 SHA-256
↓
filename 规范化
↓
冲突预检
↓
生成 target_icon_id
↓
创建 Journal(preparing)
↓
准备 staged
↓
原子写 Manifest
↓
记录 manifest_sha256
↓
Journal → publishing
↓
staged → 正式 objects 路径
↓
同一 SQLite 事务：
    INSERT icon
    +
    Journal → committed
↓
清理 staged / backup / manifest
↓
删除 Journal
```

创建成功后的 Icon 默认：

```text
active
available
trashed_at = NULL
```

---

# 37. overwrite 发布流程【冻结方向】

概念流程：

```text
filename 已存在
+
force_overwrite = true
↓
确定已有 target_icon_id
↓
准备新文件
↓
计算新 SHA-256
↓
创建 Journal(preparing)
↓
新文件进入 staged
↓
写 Manifest
↓
Journal → publishing
↓
旧 live → backup
↓
staged → live
↓
同一 SQLite 事务：
    UPDATE icon
    +
    Journal → committed
↓
成功
↓
清理 backup / staged / manifest
↓
删除 Journal
```

如果在：

```text
publishing
```

阶段失败：

```text
Manifest 逆向恢复
↓
backup → live
↓
保持旧 Icon 数据
```

原 Icon ID 始终不变。

---

# 38. committed 后清理失败不回滚业务结果【冻结】

如果：

```text
Icon 数据已经提交
+
Journal = committed
```

但：

```text
backup / staged / manifest 清理失败
```

则：

> 不再把业务结果回滚到旧版本。

因为数据库已经明确提交。

正确处理：

```text
保留新正式文件
↓
保留 committed Journal
↓
下次启动继续清理残留
```

清理成功后：

```text
删除 Journal
```

---

# 39. Journal 与 Manifest 的职责正式分离【冻结】

SQLite Journal 负责：

```text
有没有一笔未完成 Local Publish
这笔 Publish 是什么操作
目标 Icon 是谁
当前处于哪个数据库确认阶段
正式 Manifest Hash 是什么
```

Manifest 负责：

```text
本次具体改了哪些文件
live 在哪里
staged 在哪里
backup 在哪里
如何正向发布
如何逆向恢复
```

不把 Manifest 中大量文件操作细节重复塞入 SQLite Journal。

---

# 40. 对旧实现的继承与删除边界【冻结】

继续参考 / 复用的思想：

```text
staged
backup
manifest
manifest SHA-256
原子 Manifest 写入
apply_manifest
recover_manifest
启动恢复
统一 SQLite transaction
```

不继续继承的旧 Sync 语义：

```text
Library
initial / incremental
Remote Revision
target_library_id
old_remote_revision
new_remote_revision
Library Sync Plan
```

原则：

> 复用成熟的“安全发布机制”，不复用已经被 2.0 架构淘汰的 Remote Sync 业务模型。

---

# 41. 本轮对旧决策的覆盖说明

## 41.1 时间规则

此前各文档中尚未统一：

```text
秒级
毫秒级
```

的时间表达。

本轮正式统一：

```text
UTC Unix 毫秒时间戳
INTEGER
```

未来除特殊字段外不再逐项重复讨论。

## 41.2 Icon Schema 待讨论项

`Personal_Icon_Repository_2.0_Icon_Object与本地存储决策记录_v0.1.md` 中：

```text
content_hash 最终算法
filename 大小写冲突规则
icon 表 UNIQUE / CHECK / INDEX
```

中的核心部分已在本轮进一步收口：

```text
content_hash → SHA-256
filename → 业务层规范化 + SQLite UNIQUE
icon_id / content_hash → 强格式 CHECK
status / trashed_at → 强联合 CHECK
file_status → 独立枚举
```

INDEX 的最终组合仍可继续细化。

## 41.3 旧 Sync Publish Journal

旧：

```text
sync_publish_journal
```

只作为实现参考。

2.0 正式转为：

```text
local_publish_journal
```

并采用：

```text
preparing
→ publishing
→ committed
```

三阶段短生命周期。

---

# 42. 本轮最终冻结结论

1. 2.0 所有普通时间点字段统一采用 UTC Unix 毫秒时间戳，SQLite 使用 INTEGER。
2. `icon` 核心继续保持七字段模型。
3. `icon_id` 采用主键 + 强格式 CHECK。
4. `content_hash` 正式采用 SHA-256，并进行完整格式 CHECK。
5. `content_hash` 不 UNIQUE，不作为对象身份。
6. `filename` 由业务层规范化。
7. SQLite 对 `filename` 保证非空、单文件名语义与全局唯一。
8. filename 唯一性采用“业务层主动预检 + SQLite UNIQUE 最终兜底”。
9. filename 冲突且未携带强制覆盖参数时直接拒绝。
10. 用户自行选择改名或勾选强制覆盖后重试。
11. `force_overwrite` 只属于本次请求，不进入数据库。
12. 强制覆盖更新已有 Icon Object，保持 Icon ID 和 filename 不变。
13. `status` 与 `file_status` 是两个独立维度。
14. `status` 只允许 `active / trashed`。
15. `file_status` 只允许 `available / missing`。
16. `status` 与 `trashed_at` 建立强联合 CHECK。
17. 新 Icon Object 默认 `active + available + trashed_at=NULL`。
18. 创建前文件写入失败则整个创建失败，不创建一个新的 missing Icon。
19. 正式数据卷写入继续采用安全发布机制。
20. 2.0 选择 SQLite Journal + 数据卷 Manifest，不采用 Manifest Only。
21. 旧 Sync Journal 不原样继承，只复用安全发布 / 恢复思想。
22. 2.0 使用 `local_publish_journal`。
23. Journal 最小字段为 `id / operation / target_icon_id / phase / manifest_sha256 / created_at`。
24. `target_icon_id` 不建立 Icon 外键。
25. 同一 `target_icon_id` 同时最多存在一个未完成 Local Publish。
26. 当前 operation 只冻结 `create / overwrite`。
27. Journal 生命周期为 `preparing → publishing → committed → 删除`。
28. `committed` 必须与 Icon 最终 INSERT / UPDATE 处于同一个 SQLite 事务。
29. `publishing` 中断代表数据库最终状态尚未提交，应按 Manifest 恢复旧文件状态。
30. `committed` 中断代表数据库已经提交，只需保留新结果并清理残留。
31. Manifest SHA-256 继续作为 Journal 与 Manifest 的一致性校验。
32. Journal 状态流转应由 SQLite CHECK / Trigger 限制。
33. Local Publish 只服务真正存在“SQLite + 正式文件系统跨事务一致性风险”的操作。
34. 旧项目成熟的 staged / backup / manifest / recovery 思想继续作为 2.0 实现基础。

---

# 43. 下一阶段

`icon` 核心字段及 Local Icon Publish 基础已经基本收口。

下一阶段可以继续细化：

```text
icon 表最终 INDEX
+
source_url 的数据库约束边界
+
Trash / Restore / Permanent Delete 是否进入 Local Icon Publish
```

其中优先建议：

> **先完成 `icon` 表最终 INDEX 与剩余字段约束，再进入 Trash / Restore 的物理文件处理。**

这样可以先把 `icon` 核心 Schema 正式冻结，再继续扩展生命周期操作。
