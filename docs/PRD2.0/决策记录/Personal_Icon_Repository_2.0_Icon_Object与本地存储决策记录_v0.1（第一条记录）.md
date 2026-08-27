# Personal Icon Repository 2.0
# Icon Object 与本地存储决策记录 v0.1

> 文档类型：阶段性架构 / 产品决策记录  
> 用途：后续统一回写 PRD 与 SQLite 设计文档  
> 状态：本轮讨论结论整理  
> 日期：2026-08-17

---

# 1. 本轮决策范围

本轮主要冻结：

- Local Icon Object 基础身份；
- 文件名规则；
- 本地文件分桶；
- 名称冲突与强制覆盖；
- Hash 职责；
- 文件 Missing 与本地完整性检查；
- 图标来源记录；
- 删除生命周期；
- `icon` 表核心字段方向。

暂不冻结：

- SQLite 最终 SQL / 索引；
- Source 表；
- Candidate 数据结构；
- API Provider 最终实现；
- Homepage Integration；
- Browser Extension。

---

# 2. Icon Object 基础模型

## 2.1 一个 Icon Object 对应一个本地原图【冻结】

2.0 不再存在一个 Icon Object 对应多个 Location 的模型。

```text
Icon Object
    ↓
一个本地原图
```

## 2.2 Icon ID 沿用旧机制【冻结】

继续采用：

```text
I_ + 8 位十六进制随机值
```

例如：

```text
I_A82F19C3
```

ID 使用密码学安全随机方式生成。

Icon ID 是图标对象的稳定身份，不由文件名、Hash、URL 或目录决定。

---

# 3. 文件名

## 3.1 不再区分 original_name / display_name【冻结】

数据库只保留：

```text
filename
```

例如：

```text
github.svg
GitHub White.svg
github.png
```

## 3.2 冲突按完整文件名判断【冻结】

```text
github.svg
github.png
```

不是同名冲突。

真正冲突的是：

```text
github.svg
github.svg
```

## 3.3 保存前允许改名【冻结】

Candidate / URL 导入后，用户可以先修改最终文件名，再保存。

## 3.4 管理页面改名同步修改真实文件【冻结】

例如：

```text
github.svg
→ GitHub.svg
```

同时更新：

- 数据库 `filename`
- 磁盘真实文件名

Icon ID 保持不变。

---

# 4. 名称冲突与强制覆盖

## 4.1 正常保存只检查 filename【冻结】

正常保存流程：

```text
检查完整 filename
    ↓
不存在
→ 直接保存

已存在
→ 提示用户
   ├─ 改名
   ├─ 强制覆盖
   └─ 取消
```

Hash 不参与普通名称冲突判断。

## 4.2 强制覆盖【冻结】

强制覆盖表示：

> 替换同名 Icon Object 的文件内容，但保留原 Icon ID。

例如：

```text
原：
icon_id = I_A82F19C3
filename = github.svg

新：
github.svg
```

覆盖后：

```text
icon_id       不变
filename      不变
文件内容       替换
content_hash  重新计算
```

因此原有 `/I_A82F19C3` 外链继续有效。

---

# 5. Hash

## 5.1 Hash 不负责名称冲突【冻结】

普通保存只按完整文件名判断。

## 5.2 Hash 用于完全内容查重【冻结】

`content_hash` 判断的是：

> 文件字节是否完全一致。

不是视觉相似判断。

不同格式即使视觉一样，普通文件 Hash 通常也不同。

2.0 第一阶段不做跨格式视觉查重。

## 5.3 Hash 用于完整性维护【冻结】

Hash 可用于：

- 查重；
- 手动完整检查；
- 检测文件内容被外部修改；
- 辅助识别手工改名后的未知文件；
- 恢复 / 重新下载后的重新计算。

正常图标请求不重新计算 Hash。

---

# 6. 本地文件目录

## 6.1 使用 16 个固定 Bucket【冻结】

目录：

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

Bucket 取 Icon ID 的第一个十六进制字符。

例如：

```text
icon_id = I_A82F19C3
filename = github.svg
```

实际文件：

```text
/app/icons/objects/A/github.svg
```

## 6.2 不采用完全扁平目录【冻结】

不使用：

```text
objects/github.svg
objects/plex.svg
...
```

## 6.3 不采用一 ID 一目录【冻结】

不使用：

```text
objects/I_A82F19C3/github.svg
```

避免数万 Icon Object 对应数万个目录。

---

# 7. 路径推导

## 7.1 不保存 storage_path【冻结】

由于规则固定：

```text
bucket = Icon ID 首位
path = /app/icons/objects/{bucket}/{filename}
```

因此数据库不保存完整路径。

只需要：

```text
icon_id
filename
```

即可推导文件位置。

---

# 8. 正常访问规则

## 8.1 不扫描数据卷【冻结】

收到：

```text
/I_A82F19C3
```

流程：

```text
查 SQLite
→ 取得 filename
→ 根据 Icon ID 算 Bucket
→ 拼出确定路径
→ 直接读取文件
```

正常请求不做：

- 目录遍历；
- 文件搜索；
- Hash；
- 自动猜测用户是否手工改名。

---

# 9. 用户手工修改数据卷

## 9.1 系统不主动追踪外部改名【冻结】

例如数据库仍是：

```text
A/github.svg
```

用户手工改成：

```text
A/GitHub-New.svg
```

系统不会自动搜索新文件名。

正常访问找不到原路径时，按 Missing / 无效资源处理。

## 9.2 外部修改属于维护问题【冻结】

只有用户主动执行完整检查 / 修复时，系统才允许扫描目录、计算 Hash、辅助重新关联。

---

# 10. 生命周期与文件状态

## 10.1 生命周期【冻结】

只有：

```text
active
trashed
```

永久删除后对象直接不存在。

## 10.2 文件状态【冻结】

另设：

```text
available
missing
```

生命周期与文件状态彼此独立。

例如：

```text
active + available
active + missing
trashed + available
trashed + missing
```

## 10.3 file_status 持久化【冻结】

`file_status` 写入 SQLite。

这样管理页只查数据库即可显示 Missing 状态，不需要每次打开页面扫描数据卷。

---

# 11. Missing 检测

## 11.1 请求时被动发现【冻结】

某 Icon 被访问时，如果推导出来的文件不存在：

```text
file_status = missing
```

并返回无效资源 / 404。

## 11.2 增加低频“本地完整性检查”【冻结】

它不是旧版 Remote Sync。

职责仅是：

```text
数据库有这个 Icon
↓
推导确定路径
↓
检查文件是否存在
↓
更新 available / missing
```

## 11.3 周期检查不遍历目录【冻结】

周期检查只对数据库中已有对象做确定路径 `exists` 检查。

不：

- 枚举 16 个桶；
- 搜索未知文件；
- 计算全部 Hash；
- 判断改名。

## 11.4 检查周期【待冻结】

候选：

- 6 小时；
- 12 小时；
- 24 小时；
- 7 天；
- 关闭自动检查。

---

# 12. 手动完整检查

只有用户主动执行：

> 检查本地资源 / 完整检查

才允许较重操作：

- 扫描 16 个桶；
- 查找数据库没有记录的文件；
- 查找数据库记录但文件不存在；
- 计算 Hash；
- 检测内容被外部修改；
- 辅助识别手工改名；
- 提供修复操作。

---

# 13. 来源记录

## 13.1 不保存来源分类字段【冻结】

不额外保存：

```text
source_type
origin_type
provider_type
```

## 13.2 保存实际获取文件时使用的完整 URL【冻结】

字段：

```text
source_url
```

定义：

> Local Icon Object 创建时，实际用于获取该文件的完整请求 URL。

### 本地上传

```text
source_url = NULL
```

### 直接 URL

```text
source_url =
https://example.com/icons/github.svg
```

### 远程仓库

保存真正用于获取该文件的绝对地址，例如：

```text
https://raw.githubusercontent.com/owner/repo/main/svg/github.svg
```

不额外保存 repo/path/branch 结构。

远程仓库以后改了、删了，找不到就视为来源失效。

### API

保存当时真正请求的完整 URL，例如：

```text
https://favicon-api.example/icon?domain=github.com
```

不保存 JSON，不设计自定义 URI。

---

# 14. API 来源失效

如果原 API URL 失败：

```text
source_url
→ 请求失败
```

Provider 层可以尝试：

```text
识别这是哪个已知 API
→ 从旧 URL 提取目标参数
→ 换另一个 Provider
→ 重新获取
```

例如从：

```text
https://api-a.example/icon?domain=github.com
```

提取：

```text
github.com
```

再改用 API B。

该能力属于 Provider / Search 层，不需要把结构化 Provider 信息塞进 `icon` 表。

---

# 15. Missing 后恢复

## 15.1 数据库记录保留【冻结】

文件 Missing 时，Icon Object 仍然存在。

管理页面显示占位：

```text
GitHub.svg
I_A82F19C3
⚠ 本地文件不存在
```

## 15.2 有 source_url 时允许重新下载【冻结】

成功后：

```text
Icon ID 不变
filename 不变
文件重新保存
content_hash 重新计算
file_status = available
```

## 15.3 source_url 失效【冻结】

可以依次：

```text
原 URL 重试
→ 已知 API 则尝试切换 Provider
→ 仍失败则按 filename / 网站信息重新搜索 Candidate
→ 用户选择新候选覆盖原对象
```

## 15.4 Upload 丢失【冻结】

如果：

```text
source_url = NULL
```

只能：

- 用户重新上传；
- 重新搜索候选；
- 删除对象。

---

# 16. Candidate 与 Local Icon Object

在线浏览到的图标只是：

```text
Candidate
```

不写入 `icon` 表。

只有用户点击保存：

```text
Candidate
→ 下载文件
→ 确定 filename
→ 生成 Icon ID
→ 计算 Hash
→ 保存 source_url
→ 创建 Local Icon Object
```

---

# 17. 删除规则

## 17.1 普通删除【冻结】

```text
active
→ trashed
```

同时记录：

```text
trashed_at
```

## 17.2 到期自动永久删除【冻结】

到达保留周期后：

- 删除原图；
- 删除缩略图；
- 删除数据库记录；
- Icon ID 失效。

## 17.3 手动永久删除【冻结】

用户可直接永久删除，不必等待 Trash 到期。

永久删除立即移除文件、缩略图和数据库记录。

---

# 18. 时间字段

不保存普通：

```text
created_at
updated_at
```

当前没有明确业务用途。

只保留：

```text
trashed_at
```

用于计算自动永久删除时间。

---

# 19. 当前 icon 表字段方向【阶段性冻结】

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

字段职责：

| 字段 | 作用 |
|---|---|
| `icon_id` | 稳定对象身份 |
| `filename` | 当前完整文件名 |
| `content_hash` | 完全内容查重 / 完整性维护 |
| `source_url` | 当初实际获取文件的完整 URL，可为空 |
| `status` | `active / trashed` |
| `file_status` | `available / missing` |
| `trashed_at` | 进入回收站时间 |

---

# 20. 当前明确不需要的字段 / 模型

```text
storage_path
original_name
display_name
created_at
updated_at
origin_type
source_type
library_id
location_id
icon_location
remote_revision
sync_status
```

---

# 21. 示例

数据库：

```text
icon_id      = I_A82F19C3
filename     = GitHub.svg
content_hash = <hash>
source_url   = https://raw.githubusercontent.com/.../github.svg
status       = active
file_status  = available
trashed_at   = NULL
```

物理文件：

```text
/app/icons/objects/A/GitHub.svg
```

对外访问：

```text
/I_A82F19C3
```

---

# 22. 后续待细化

1. `content_hash` 最终算法；
2. filename 大小写冲突规则；
3. 自动完整性检查默认周期；
4. Missing 请求最终返回 404 还是占位图；
5. source_url 请求重试策略；
6. API Provider URL 识别方式；
7. Trash 默认保留周期；
8. 永久删除是否必须二次确认；
9. 未知文件在手动完整检查中的处理；
10. `icon` 表 UNIQUE / CHECK / INDEX；
11. 缩略图是否采用同样的 16 桶；
12. 缩略图缺失时何时自动重建。

---

# 23. 本轮最终模型

```text
SQLite
  │
  ├─ icon_id
  ├─ filename
  ├─ content_hash
  ├─ source_url
  ├─ status
  ├─ file_status
  └─ trashed_at
  │
  ▼
根据 Icon ID 首位计算 Bucket
  │
  ▼
/app/icons/objects/A/GitHub.svg
```

正常运行：

```text
查数据库
→ 推导路径
→ 直接读文件
```

周期维护：

```text
只检查已知路径 exists
→ 更新 available / missing
```

手动完整检查：

```text
扫描目录
→ Hash
→ 查未知文件 / 外部改名 / 内容变化
→ 由用户修复
```

该决策记录作为后续 PRD 修订和 SQLite Schema 细化的输入。
