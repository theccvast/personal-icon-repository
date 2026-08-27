# Personal Icon Repository 2.0 决策记录 v0.30

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.29.md`  
> 日期：2026-08-20

---

# 1. 本轮讨论范围

本轮继续细化 Git Source 与 PIR Search 的实际检索方式，重点解决：

- Git Source 是否需要长期缓存 / 本地索引；
- 远端仓库更新后缓存失效怎么办；
- Git Source 搜索时是否需要直接获取源文件；
- 普通 Git 仓库实际能提供多少可搜索信息；
- 预置 Git Source 是否存在可直接利用的结构化信息；
- 用户自己添加的 Git Source 是否也应尝试利用 metadata / catalog；
- PIR 是否应该猜测陌生结构化字段；
- 不同远端来源的信息丰富度不同，Search 应该如何自适应。

本轮不讨论：

- Local Search 的完整字段权重；
- Candidate Group 已冻结结构；
- Soft Evaluation 的更细排序规则；
- Source Browser 的完整 UI；
- Source Provider 的具体 GitHub / GitLab 技术实现；
- Remote API 的具体接口适配方式。

---

# 2. 不建立长期 Source Cache / Source Index【冻结】

此前考虑为 Git Source 建立一份长期存在的轻量目录索引，例如：

```text
source_index
├─ filename
├─ path
├─ format
└─ remote_location
```

本轮决定不采用该方向作为第一版基础机制。

原因：

长期维护 Source Index 会带来：

```text
远端是否更新
缓存是否过期
什么时候刷新
是否需要 revision
刷新失败怎么办
缓存与远端是否一致
```

这会逐步重新形成：

```text
远端状态维护
+
本地同步状态
```

虽然没有完整同步源文件，但本质上重新走向旧 Library Sync 的状态管理路线。

因此冻结：

> **Git Source 第一版不维护长期、需要跟踪远端更新状态的 Source Cache / Source Index。**

---

# 3. 每次 Search 直接基于当前远端信息检索【冻结】

Git Source 搜索采用：

```text
Search
↓
读取当前远端仓库信息
↓
只处理 Source 配置允许的搜索目录
↓
获得当前文件列表 / 结构化目录信息
↓
根据可用信息检索
↓
形成 Remote Candidate
```

这样远端仓库更新后：

```text
下一次 Search
↓
自然读取当前远端状态
```

不需要：

```text
检测增量
同步缓存
更新 revision
维护 last_refresh
```

原则：

> **Source 是实时可查询的发现来源，不是需要维护本地状态副本的同步对象。**

---

# 4. Search 阶段只先找“文件位置”，不立即拉取源文件【冻结】

Git Search 不应该在第一步就下载每一个可能相关的图标文件。

更合理的流程：

```text
阶段 1：发现

读取目录 / Tree / Catalog
↓
得到：
filename
path
format
必要的远端定位信息
↓
根据 query 筛选
↓
形成 Candidate 元信息
```

只有后续真正需要时：

```text
预览
验证
用户选中
正式保存
```

再：

```text
fetch 对应源文件
```

原则：

> **先找“在哪里”，再在需要时拿“文件本体”。**

这样可以避免一次 Search 为大量候选提前下载远端源文件。

---

# 5. 允许一次 Search 请求内部复用数据，但不形成持久缓存【冻结】

一次 Search 过程中已经取得的：

```text
目录列表
Tree
Catalog
Metadata
```

可以在当前请求生命周期内复用。

例如：

```text
读取一次 remote tree
↓
Hard Filter
↓
Candidate 构造
↓
Soft Evaluation
```

这些步骤不需要重复访问远端。

但 Search 结束后，这些数据不作为需要维护一致性的长期 Source Cache。

原则：

> **允许请求内复用，不建立跨请求的远端同步状态。**

---

# 6. 普通 Git Source 天然可提供的信息有限【冻结认知】

如果一个 Git 仓库自身没有额外结构化元数据，那么 PIR 能可靠得到的信息通常只有：

```text
目录结构
filename
path
format
size（视接口能力）
blob/hash（视接口能力）
branch / revision（视接口能力）
```

Git 本身不会天然告诉 PIR：

```text
这是哪个品牌
对应哪个网站
有哪些别名
属于什么分类
适合什么主题
是不是官方 Logo
```

因此：

> **普通 Git Source 默认只做基于 filename / path 等确定信息的轻量搜索。**

PIR 不主动从缺失的信息中推导复杂语义。

---

# 7. Remote Source 的复杂度由来源自身信息决定【冻结】

PIR Search 不主动把所有远端来源设计成统一复杂搜索引擎。

各来源按自身实际能力工作。

例如：

```text
普通 Git
→ filename / path

Remote API
→ query → result / no result

Public Icon Library
→ 查询是否存在对应图标

JSON Catalog
→ 使用它公开的结构化字段
```

原则：

> **远端来源能提供多少可靠信息，PIR 就利用多少。**

不因为 PIR 统一提供 Search，就强迫所有来源拥有相同的信息丰富度。

---

# 8. 预置 Git Source 应优先利用仓库现有结构化信息【冻结】

本轮实际检查两个当前预置 Git 仓库后确认：

## HD Icons

仓库自身存在可利用的：

```text
icons.json
```

其中已经提供类似：

```text
name
url
```

这意味着搜索时可以优先使用该 Catalog：

```text
读取 icons.json
↓
按 name 搜索
↓
直接获得对应远端 URL
```

如果该结构化信息不可用，再退化为普通 Git filename / path 检索。

## Dashboard Icons

仓库自身存在更丰富的：

```text
metadata.json
tree.json
meta/*.json
```

其中包含可利用的结构化信息，例如：

```text
name
aliases
categories
base
colors / light-dark variants
文件列表
```

因此该 Source 可以获得比 filename-only 更丰富的检索能力。

原则：

> **仓库已经提供可靠结构化信息时，PIR 应直接利用，而不是无视这些信息重新从文件名开始。**

---

# 9. Git Source 仍然是同一种 Source，不因 metadata 丰富度拆成多个大类型【冻结】

即使：

```text
HD Icons
Dashboard Icons
普通用户 Git Repository
```

拥有不同的信息丰富度，它们仍然都是：

```text
type = git
```

不需要因此建立：

```text
HDIconsProvider
DashboardIconsProvider
GenericGitProvider
```

三套完全独立的大模型。

更合理的是：

```text
Git Provider
↓
根据当前 Source 能明确读取到的信息
↓
启用对应能力
```

例如：

```text
有 Catalog
→ 使用 Catalog

有 Metadata
→ 使用 Metadata

什么都没有
→ filename / path
```

原则：

> **Source 类型保持简单，搜索能力按来源实际可理解信息自适应。**

---

# 10. 用户添加的 Git Source 也可以尝试读取结构化信息【冻结】

结构化信息利用能力不应只属于预置 Source。

用户自己添加的 Git Repository，也可以进行一次轻量的结构化信息检查。

例如仓库中存在：

```text
metadata.json
manifest.json
catalog.json
icons.json
tree.json
*.yaml
*.yml
```

PIR 可以尝试解析。

但目标不是：

```text
“识别所有世界上的自定义 Schema”
```

而只是：

> **检查其中是否存在 PIR 可以明确理解的通用字段与可靠关系。**

---

# 11. 结构化信息采用“能看懂就用，看不懂就退化”原则【冻结】

这是本轮最核心的原则。

PIR 读取结构化信息时：

```text
可以明确理解
↓
使用

无法明确理解
↓
不猜
↓
退化为 filename / path Search
```

例如 PIR 可以明确理解：

```text
name
title
filename
path
url
format
aliases
tags
categories
variants
light
dark
```

这些字段语义通常较明确。

但如果出现：

```text
abc
type2
relation_code
foo_internal
custom_xxx
```

且 PIR 无法可靠知道其业务意义，则：

> **不尝试猜测字段含义。**

---

# 12. 不要求整份结构化数据“全部看懂”【冻结】

如果一份 metadata 中：

```text
name
aliases
category
foo_internal_code
something_special
```

PIR 可以：

```text
认识：
name
aliases
category
→ 使用

不认识：
foo_internal_code
something_special
→ 忽略
```

不需要因为存在陌生字段，就整份结构化数据作废。

真正需要退化的是：

> **PIR 无法从结构化信息中建立可靠的“这条记录对应哪个图标 / 图标如何定位”关系。**

例如无法确认：

```text
图标名称
文件路径
资源 URL
记录与图标之间的对应关系
```

则该结构化信息不参与 Search。

---

# 13. 不做 Schema 猜测器【冻结】

PIR 不承担通用 JSON / YAML 语义推断任务。

禁止演变成：

```text
“这个字段可能是名称”
“那个字段可能是分类”
“这个数字可能是权重”
“这个 relation_code 也许是别名”
```

原则：

> **只使用语义明确、关系可靠、可以确定映射的字段。**

无法确认时：

```text
忽略未知字段
或
整体退化到 filename / path
```

保持轻量、可预测。

---

# 14. Git Source 可按可理解信息自然形成三种能力层级【冻结认知】

这不是数据库中的正式类型，只是能力理解。

## Level 1：Generic Git Source

没有可用结构化信息：

```text
filename
path
```

即可完成搜索。

## Level 2：Simple Structured Source

存在简单 Catalog，例如：

```text
name
url
```

则：

```text
name
→ 搜索

url
→ Candidate 定位
```

## Level 3：Rich Structured Source

存在较丰富 metadata，例如：

```text
name
aliases
categories
variants
file location
```

则可以：

```text
名称搜索
别名搜索
分类辅助
变体关系理解
```

原则：

> **这三个层级只是“PIR 当前能读懂多少”，不是三种不同 Source 类型。**

---

# 15. PIR 不主动发明远端不存在的 metadata【冻结】

如果来源只提供：

```text
github.svg
```

PIR 不应该自己推断：

```text
brand = GitHub
category = Developer
domain = github.com
official = true
```

除非这些信息来自：

- Source 自己的结构化数据；
- 明确的 API 返回；
- 当前 Search Context；
- 已有 Local Icon Object 数据；
- 其他可以可靠确认的来源。

原则：

> **Remote Source 的 metadata 必须有真实信息来源，不凭空补齐。**

---

# 16. 结构化信息的价值主要服务于检索，不扩大 Source 生命周期【冻结】

即使某个 Source 存在：

```text
metadata.json
catalog.json
tree.json
```

PIR 也只是利用它们：

```text
查询
定位
构建 Candidate
```

不因此建立：

```text
metadata 同步状态
catalog 增量同步
本地 metadata 镜像
revision 对账
```

结构化数据仍然属于：

> **Search 时读取的远端信息。**

不改变 Source “发现来源”的定位。

---

# 17. PIR Search 第一版整体复杂度重新收缩【冻结】

当前可以简化为：

```text
PIR Search
│
├─ Local Search
│  └─ 利用 Local Icon Object 的丰富正式信息
│
├─ Source Search
│  ├─ 普通 Git → filename / path
│  ├─ 有 Catalog 的 Git → Catalog 字段
│  ├─ 有 Metadata 的 Git → 可理解 metadata
│  ├─ API → API 自己能返回什么就用什么
│  └─ 其他 Source → 按实际能力
│
└─ Result Evaluation
   ├─ 明显无关 → 去掉
   ├─ 信息足够 → 做轻量优先判断
   └─ 信息不足 → 保留
```

不需要：

```text
统一大型索引
复杂跨来源评分
长期远端缓存
远端语义推断
统一 metadata 标准
持续刷新任务
```

---

# 18. 本轮对“Search Engine”定位的最终修正【冻结】

PIR Search 不应被理解为大型搜索引擎。

更准确的定位是：

> **一个轻量搜索协调层。**

它负责：

```text
接收 query / context
↓
调用 Local Search
↓
调用各 Source 的实际能力
↓
拿回结果
↓
做轻量整理
↓
形成 Candidate Group
```

远端复杂度不是 PIR Search 主动创造的，而是：

> **来源有什么可靠信息，PIR 就利用什么。**

---

# 19. 本轮最终冻结结论

本轮形成以下正式结论：

> **Git Source 第一版不维护长期 Source Cache / Source Index，不重新进入远端同步状态管理。**

> **每次 Search 基于当前远端信息进行查询；远端更新后，下一次 Search 自然读取新状态。**

> **Search 第一阶段先查目录 / Tree / Catalog / Metadata，得到文件位置和候选信息，不直接下载所有源文件。**

> **只有预览、验证、用户选择或正式保存时，才进一步获取对应图标源文件。**

> **普通 Git Source 默认只能可靠利用 filename / path 等确定信息。**

> **Source 自身存在 Catalog / Metadata / Manifest 等结构化信息时，PIR 应优先利用。**

> **预置 Source 和用户添加 Source 都可以使用结构化信息能力。**

> **PIR 只使用能够明确理解、可靠映射的结构化字段，不做复杂 Schema 猜测。**

> **未知字段可以忽略；如果整体无法建立可靠图标对应关系，则退化为 filename / path Search。**

> **不同 Git Source 仍属于同一个 Git Source 类型，结构化信息丰富度只影响搜索能力，不改变 Source 身份。**

> **PIR 不主动发明远端不存在的 metadata。**

> **PIR Search 定位为轻量搜索协调层，不发展为大型统一搜索引擎。**

---

# 20. 下一步讨论入口

本轮已经基本收口：

```text
远端 Git Source 到底怎么搜
是否需要缓存
结构化信息是否利用
看不懂 metadata 怎么处理
```

下一步建议继续讨论：

> **“结构化信息读取层”第一版究竟认哪些字段、满足什么最低条件才算‘看懂’，以及这些字段如何进入 Candidate。**

重点可以继续细化：

- 最小可理解字段集合；
- `name / aliases / categories / path / url / format / variants` 的语义；
- 什么条件下结构化记录可以可靠对应到具体图标；
- metadata 与 filename/path 冲突时以什么为准；
- 一个 metadata 记录对应多个格式或 light/dark 变体时，Candidate 应如何组织。
