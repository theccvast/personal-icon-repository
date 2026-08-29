# Personal Icon Repository 2.0
# Icon Object 与本地存储补充决策记录 v0.2

> 文档类型：阶段性架构 / 产品决策记录  
> 关联文档：`Personal_Icon_Repository_2.0_Icon_Object与本地存储决策记录_v0.1.md`  
> 关联文档：`Personal_Icon_Repository_2.0_图标访问与HTTP缓存决策记录_v0.2.md`  
> 用途：补充冻结 filename 唯一性、Icon ID 删除后复用、Hash 职责、Trash / Missing 访问行为、本地完整性维护与缩略图目录规则  
> 状态：本轮讨论结论整理  
> 日期：2026-08-17

---

# 1. 本轮决策范围

本轮主要补充冻结：

- `filename` 全局唯一规则；
- `filename` 大小写规则；
- Candidate 保存前的名称检查时机；
- Icon ID 永久删除后的复用原则；
- Hash 在保存流程中的职责；
- Hash 算法方向；
- Trash 状态下的公开访问规则；
- Missing 状态下的公开访问规则；
- 完整性检查周期配置；
- Trash 保留周期配置；
- 永久删除确认；
- 未知文件处理；
- 缩略图命名与目录结构。

暂不完全冻结：

- 缩略图缺失后的具体重建触发机制；
- `icon` 表最终 SQL / UNIQUE / CHECK / INDEX；
- HTTP 占位图的具体缓存响应细节。

---

# 2. filename 全局唯一

## 2.1 filename 在业务层全局唯一【冻结】

无论真实文件最终位于哪个 Bucket：

```text
/app/icons/objects/0/
/app/icons/objects/1/
...
/app/icons/objects/F/
```

系统都不允许两个 Local Icon Object 拥有相同的 `filename`。

例如：

```text
I_A82F19C3
→ /app/icons/objects/A/github.svg

I_B938102A
→ /app/icons/objects/B/github.svg
```

虽然文件系统允许这样同时存在，但业务层不允许。

判断唯一性的依据始终是：

> SQLite 中的 `filename`。

不通过扫描数据卷判断重名。

---

# 3. filename 大小写规则

## 3.1 文件名比较完全忽略大小写【冻结】

以下名称全部视为同名：

```text
GitHub.svg
github.svg
GITHUB.SVG
Github.Svg
```

系统不区分 filename 大小写。

## 3.2 实际统一为小写存储【冻结】

保存前统一标准化为小写。

例如：

```text
用户输入：
GitHub.SVG

标准化后：
github.svg
```

最终：

数据库：

```text
filename = github.svg
```

真实文件：

```text
/app/icons/objects/{bucket}/github.svg
```

因此不额外保留用户输入时的大小写形式。

---

# 4. Candidate 保存前的名称检查

## 4.1 Icon ID 在名称确认之后生成【冻结】

Candidate 预览阶段尚未正式创建 Local Icon Object。

保存顺序：

```text
Candidate
↓
用户确认 / 修改 filename
↓
filename 转为小写
↓
查询 SQLite
↓
检查全局 filename 冲突
↓
不存在冲突
↓
生成 Icon ID
↓
正式创建 Local Icon Object
```

因此：

> filename 冲突检查发生在 Icon ID 生成之前。

## 4.2 同名冲突处理沿用原规则【冻结】

如果 SQLite 已存在相同 filename：

```text
改名
强制覆盖
取消
```

其中强制覆盖：

- 保留原 Icon ID；
- 保留原 filename；
- 替换文件内容；
- 重新计算 Hash；
- 更新缩略图。

---

# 5. Icon ID 永久删除后的复用

## 5.1 不建立 deleted ID / tombstone 表【冻结】

Local Icon Object 永久删除后：

- 删除原图；
- 删除缩略图；
- 删除数据库记录；
- 不额外保留历史 Icon ID；
- 不维护已删除 ID 黑名单。

## 5.2 ID 生成只保证当前数据库唯一【冻结】

生成新的 Icon ID 时：

```text
密码学安全随机生成
↓
检查当前 SQLite 是否已经存在
↓
存在 → 重新生成
↓
不存在 → 使用
```

不检查该 ID 是否曾经在历史上被使用。

## 5.3 Icon ID 语义【冻结】

Icon ID 表示：

> 当前存在的 Local Icon Object 的稳定身份。

它不是永久历史资产编号。

对象永久删除后：

> 不保证该 ID 在理论上永远不会再次被随机生成。

由于采用：

```text
I_ + 8 位十六进制密码学随机值
```

历史碰撞概率很低，因此不为了极低概率增加额外历史 ID 管理模型。

---

# 6. Hash 职责

## 6.1 Hash 不参与普通保存判断【冻结】

正常保存只检查：

```text
filename
```

不执行：

```text
保存前 Hash 查重
```

原因：

Hash 如果进入普通保存主流程，会增加不必要的复杂度。

## 6.2 Hash 仍然作为维护工具【冻结】

Hash 主要用于：

- 手动查重；
- 手动完整性检查；
- 检测文件是否被外部修改；
- 辅助未知文件判断；
- 恢复 / 重新下载后的内容确认。

## 6.3 Hash 算法方向【阶段性冻结】

当前采用：

```text
SHA-256
```

并保存完整 Hash 值。

Hash 不属于高频请求数据，不需要为了缩短字段而截断。

---

# 7. Trash 状态与公开访问

## 7.1 trashed 图标不再提供正常公开访问【冻结】

公开 Icon URL 只服务于：

```text
status = active
```

的 Local Icon Object。

当用户执行普通删除：

```text
active
↓
trashed
```

即代表用户已经明确不希望该图标继续在线使用。

因此：

```text
/I_xxxxxxxx
```

不再返回原图。

## 7.2 Restore 后恢复公开访问【冻结】

恢复：

```text
trashed
↓
active
```

之后该 Icon ID 重新恢复正常访问。

Icon ID 不变化。

## 7.3 恢复后的缓存延迟【冻结方向】

由于浏览器可能仍受到现有 HTTP Cache 影响，Restore 后不要求外部页面立即显示新状态。

允许存在约一个缓存周期的刷新延迟。

管理页面可提示：

> 图标已恢复，外部页面可能需要等待几分钟刷新。

系统不为此增加额外生命周期状态。

---

# 8. Missing 状态与公开访问

## 8.1 Missing 不返回 404【冻结】

如果：

```text
status = active
file_status = missing
```

公开 Icon URL 不返回普通 404 页面。

原因：

Homepage 等消费者把该 URL 当作图片资源使用，普通 404 响应未必能够提供合适的视觉结果。

## 8.2 Missing 返回统一占位图【冻结】

访问：

```text
/I_xxxxxxxx
```

在 Icon Object 存在但真实文件 Missing 时：

```text
返回统一占位图
```

而不是返回原图。

当文件之后恢复：

```text
missing
↓
available
```

恢复返回真实图标。

如果外部页面仍暂时显示占位图，可以接受短缓存周期带来的刷新延迟。

## 8.3 不新增第三种业务生命周期值【冻结】

Missing 继续由：

```text
file_status = missing
```

表达。

不因为 HTTP 响应行为新增：

```text
broken
invalid
offline
```

等额外状态。

---

# 9. 自动完整性检查

## 9.1 周期由用户配置【冻结】

系统不固定唯一默认周期。

设置页面提供多个候选周期，由用户自行选择。

例如：

```text
关闭自动检查
6 小时
12 小时
24 小时
7 天
```

实际候选值可在 UI 设计阶段微调。

## 9.2 自动完整性检查仍保持轻量【冻结】

自动检查只执行：

```text
读取数据库中的 Icon Object
↓
推导确定文件路径
↓
检查文件是否存在
↓
更新 available / missing
```

不扫描未知文件。

不计算全部 Hash。

不尝试自动识别外部改名。

---

# 10. Trash 保留周期

## 10.1 保留天数由用户配置【冻结】

Trash 自动永久删除周期不固定为某一个天数。

设置页面允许用户选择或设置保留天数。

到期后：

```text
删除原图
删除缩略图
删除数据库记录
Icon ID 当前对象生命周期结束
```

---

# 11. 永久删除

## 11.1 永久删除必须二次确认【冻结】

无论：

- 从 Trash 中永久删除；
- 直接执行永久删除；

都必须执行二次确认。

原因：

永久删除会真正移除：

- 原图；
- 缩略图；
- 数据库记录；

且无法通过普通 Restore 恢复。

---

# 12. 未知文件

## 12.1 未知文件不自动处理【冻结】

手动完整检查发现：

```text
文件存在
SQLite 无记录
```

时，不自动：

- 创建 Icon Object；
- 删除文件；
- 移动文件；
- 关联已有 Icon Object。

## 12.2 未知文件进入待处理通道【冻结】

统一进入：

> 待处理 / 本地资源异常

由用户决定后续动作。

核心原则：

> 系统不知道，就不替用户做判断。

---

# 13. 缩略图目录结构

## 13.1 缩略图不使用 16 Bucket【冻结】

原图继续使用：

```text
/app/icons/objects/{bucket}/{filename}
```

缩略图不跟随原图分桶。

统一目录：

```text
/app/icons/thumbnails/
```

## 13.2 缩略图直接使用 Icon ID 命名【冻结】

格式：

```text
<icon_id>.webp
```

例如：

```text
/app/icons/thumbnails/I_A82F19C3.webp
/app/icons/thumbnails/I_18C913AA.webp
```

缩略图：

- 不需要用户直接管理；
- 不需要保留原 filename；
- 不需要来源目录；
- 属于可删除、可重建派生资源。

因此没有必要引入 Bucket。

---

# 14. 缩略图缺失后的重建【待冻结】

当前已明确：

> 缩略图缺失不属于 Local Icon Object 丢失。

原图仍然存在时，Icon Object 仍然是：

```text
available
```

缩略图只是派生资源。

但目前还需要继续冻结：

```text
缩略图缺失时
→ 是否完全由用户主动点击重建

还是

→ 管理页面发现缺失时允许轻量自动补建
```

不在本轮擅自确定。

---

# 15. 当前 icon 表方向

继续沿用：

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

其中新增明确约束方向：

```text
icon_id
→ 当前数据库唯一

filename
→ 全局唯一
→ 大小写不敏感
→ 实际统一小写存储

content_hash
→ SHA-256 完整值
→ 不参与普通保存冲突判断
```

具体 SQL、UNIQUE、CHECK、INDEX 留到 SQLite Schema 专题冻结。

---

# 16. 当前本地文件模型

正式原图：

```text
/app/icons/objects/

0/
1/
2/
3/
4/
5/
6/
7/
8/
9/
A/
B/
C/
D/
E/
F/
```

例如：

```text
icon_id = I_A82F19C3
filename = github.svg

↓
/app/icons/objects/A/github.svg
```

缩略图：

```text
/app/icons/thumbnails/I_A82F19C3.webp
```

数据库：

```text
icon_id      = I_A82F19C3
filename     = github.svg
content_hash = <完整 SHA-256>
source_url   = ...
status       = active
file_status  = available
trashed_at   = NULL
```

---

# 17. 本轮最终结论

## filename

```text
全局唯一
+
忽略大小写
+
实际统一小写保存
+
只通过 SQLite 判断冲突
```

Candidate 保存时：

```text
先确认 filename
↓
查数据库
↓
确认无冲突
↓
再生成 Icon ID
```

## Icon ID

```text
密码学随机
+
当前数据库唯一
```

永久删除后：

```text
不保存 tombstone
不维护 deleted ID 表
不保证历史 ID 永久不可复用
```

## Hash

```text
SHA-256 完整值
```

只承担维护 / 查重 / 完整性职责。

不进入普通保存主流程。

## 公开访问

```text
active + available
→ 返回真实图标

active + missing
→ 返回统一占位图

trashed
→ 不再提供正常图标访问
```

Restore 后恢复原 Icon ID 的正常访问。

## 本地维护

```text
自动完整性检查周期
→ 用户配置

Trash 保留周期
→ 用户配置

永久删除
→ 二次确认

未知文件
→ 待处理
```

## Thumbnail

```text
/app/icons/thumbnails/<icon_id>.webp
```

不分 16 Bucket。

缩略图缺失后的最终重建触发规则继续下一轮讨论。
