# Personal Icon Repository 2.0 决策记录 v0.31

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.30.md`  
> 日期：2026-08-20

---

# 1. 本轮讨论范围

本轮继续细化：

> **Git Source 的结构化信息读取层到底如何工作。**

前置 v0.30 已经冻结：

- Git Source 不维护长期 Source Cache / Source Index；
- Search 基于当前远端信息执行；
- 来源存在 Catalog / Metadata / Manifest 时优先利用；
- 看得懂的结构化信息就用；
- 看不懂时不猜，退化到 filename / path；
- 预置 Source 与用户添加 Source 都属于同一种 Git Source。

本轮进一步补充并冻结：

1. 用户添加的第三方 Git Source 使用什么字段识别机制；
2. 预置 Source 是否允许拥有更明确的专用结构规则；
3. 通用词典与预置专用词典的优先级；
4. 字段识别是否可以只看字段名；
5. 专用 Source 适配是否意味着建立独立 Search Engine；
6. 最终退化顺序如何统一。

---

# 2. 第三方 Git Source 使用“通用字段词典”【冻结】

用户自己添加的第三方 Git Repository，不为每个仓库单独编写专用解析器。

第一版采用：

> **通用字段词典 + 保守结构判断。**

PIR 内置一组较常见、语义明确的字段名称，并将它们归类为 PIR 自己能够理解的标准语义。

例如：

```text
名称类
name
title
label

资源定位类
url
path
file
filename
source
source_url

别名类
alias
aliases

搜索辅助类
tag
tags
category
categories
keyword
keywords

格式类
format
extension
base

变体类
variant
variants
light
dark
```

这些字段不是强制 Schema。

它们只是：

> **PIR 能够明确理解的通用字段词典。**

---

# 3. 通用字段词典只负责“归类”，不定义外部 Schema【冻结】

第三方仓库可以拥有完全不同的 JSON / YAML 结构。

PIR 不要求远端结构符合：

```text
PIR Metadata Schema
```

而是：

```text
远端结构化数据
↓
找到 PIR 认识的字段
↓
归入内部统一语义
```

例如：

```text
name
title
label
→ NAME

url
path
file
filename
source
source_url
→ LOCATION / SOURCE LOCATION

alias
aliases
→ ALIASES

tag
tags
keyword
keywords
→ KEYWORDS

category
categories
→ CATEGORIES

format
extension
base
→ FORMAT

variant
variants
light
dark
→ VARIANTS
```

原则：

> **PIR 只做字段语义归类，不要求第三方仓库迁就 PIR 的数据格式。**

---

# 4. 不能只看字段名，必须结合所在结构上下文【冻结】

即使字段名称本身属于通用词典，也不能无条件使用。

例如：

```text
name
```

既可能是：

```text
icon.name
```

也可能是：

```text
update.author.name
```

因此：

> **通用字段必须在已经确认“当前记录确实描述某个图标”的上下文中才可以使用。**

结构化信息读取顺序必须是：

```text
先确认：
这条记录是否能够可靠对应某个图标

↓ 再确认：

里面有哪些 PIR 认识的字段

↓ 最后：

把这些字段归入内部语义
```

不能采用：

```text
全局扫描所有 name
全局扫描所有 url
```

这种无上下文读取方式。

---

# 5. “记录与图标的可靠对应关系”优先于字段丰富度【冻结】

一份结构化数据是否值得参与 Search，第一判断不是：

```text
认识了多少字段
```

而是：

> **PIR 能否可靠知道这条记录对应哪个图标，以及如何定位该图标。**

例如以下关系通常可以明确理解：

```text
icons[]
└─ {
     name,
     url
   }
```

或者：

```text
meta/github.json
↓
文件名 github
↓
对应 github 图标
```

又或者：

```text
record
├─ name
└─ path
```

只要对应关系明确，就可以继续读取：

```text
aliases
categories
tags
format
variants
```

如果无法确认：

```text
这条记录是谁
对应哪个文件
资源在哪里
```

则即使 JSON 可以正常解析，也不作为增强 Search 依据。

---

# 6. 未识别字段直接忽略，不要求整份 metadata 全部看懂【冻结】

例如：

```json
{
  "name": "github",
  "aliases": ["git-hosting"],
  "categories": ["Developer"],
  "foo_internal": 12,
  "relation_code": "A7"
}
```

PIR 可以：

```text
name
→ 使用

aliases
→ 使用

categories
→ 使用

foo_internal
→ 忽略

relation_code
→ 忽略
```

因此：

> **未知字段不会导致整份结构化信息自动失效。**

只有当：

```text
已识别字段
+
已知结构关系
```

仍然不足以可靠对应图标时，才整体退化。

---

# 7. 第三方 Source 的最终退化规则【冻结】

用户添加的 Git Source 采用以下顺序：

```text
发现结构化数据
↓
能否可靠确认图标记录关系？
│
├─ 否
│  ↓
│  filename / path Search
│
└─ 是
   ↓
   读取通用字段词典
   ↓
   使用认识的字段
   ↓
   忽略陌生字段
   ↓
   信息是否足够用于检索 / 定位？
   │
   ├─ 是 → Enhanced Search
   └─ 否 → filename / path Search
```

原则：

> **第三方仓库默认保守增强，而不是默认猜测。**

---

# 8. 预置 Source 允许拥有“专用字段词典 / 结构规则”【冻结】

预置 Git Source 与用户 Git Source：

```text
仍然属于同一个 Git Source 类型
```

但预置 Source 允许拥有一层轻量特权：

> **PIR 可以明确知道这个仓库的结构化文件在哪里、记录结构是什么、哪些字段代表什么。**

因为这些 Source 本身就是 PIR 官方预置并长期测试的来源。

因此：

```text
预置 Source
→ 可以使用 Source-specific Mapping

第三方 Source
→ 默认使用 Generic Mapping
```

这不违反统一 Source 模型。

---

# 9. HD Icons 的预置专用映射方向【冻结方向】

当前 HD Icons 已知存在：

```text
icons.json
```

其中：

```text
icons[].name
→ 图标名称

icons[].url
→ 图标资源定位
```

因此预置 HD Icons 不需要每次依靠通用词典重新猜测：

```text
哪个数组是图标列表
哪个 name 是图标名
哪个 url 是资源地址
```

PIR 可以明确配置：

```text
catalog = icons.json

record_root = icons[]

name_field = name

location_field = url
```

这种专用映射只是：

> **告诉通用读取层如何准确读取已知结构。**

不是单独建立 HD Icons Search Engine。

---

# 10. Dashboard Icons 的预置专用映射方向【冻结方向】

当前 Dashboard Icons 已知存在较丰富结构化数据，例如：

```text
metadata.json
tree.json
meta/*.json
```

其中可以明确利用：

```text
文件名 / record key
→ 图标基础名称

aliases
→ 别名

categories
→ 分类

base
→ 基础资源格式

colors / light / dark
→ 主题变体关系

tree
→ 文件定位信息
```

因此预置 Dashboard Icons 可以比第三方通用解析更明确地利用其仓库约定。

原则：

> **既然 PIR 已经把它作为预置 Source，就允许对它做小范围、明确、可测试的结构适配。**

---

# 11. 预置 Source 的“特权”只存在于读取映射层【冻结】

预置 Source 的特殊能力不扩大到：

```text
独立 Source 类型
独立 Candidate 模型
独立 Search Engine
独立生命周期
独立同步系统
```

它只影响：

```text
如何更准确读取该 Source 已知结构化信息
```

最终仍然走：

```text
Git Provider
↓
Structured Reader
↓
PIR Search
↓
Candidate
```

因此：

> **专用映射是小型 Override，不是架构分叉。**

---

# 12. 专用词典与通用词典的优先级【冻结】

预置 Source 的读取优先级确定为：

```text
Source-specific Mapping
↓
Generic Field Dictionary
↓
filename / path fallback
```

即：

## 第一层

如果 PIR 已知这个预置 Source 的正式结构：

```text
优先使用专用映射
```

## 第二层

专用映射没有覆盖、但又遇到语义明确的通用字段：

```text
可以继续使用通用词典
```

## 第三层

如果结构化信息整体不可用或无法可靠理解：

```text
退化到 filename / path
```

原则：

> **专用能力增强通用能力，不取代基本退化能力。**

---

# 13. 第三方 Source 不自动升级为“专用 Source”【冻结】

即使 PIR 成功读懂某个用户仓库的：

```text
metadata.json
catalog.json
```

也不因此永久建立：

```text
某某仓库专用 Provider
```

第一版仍然只在：

```text
Generic Structured Reader
```

范围内工作。

以后如果某个来源：

- 被正式加入 PIR 预置；
- 结构稳定；
- 使用量高；
- 专用映射确实能明显提升质量；

才可以再考虑增加：

```text
Source-specific Mapping
```

---

# 14. 结构化读取层的总体模型【冻结】

最终可以简化为：

```text
Git Source
↓
Structured Information Reader
│
├─ Built-in Source Mapping
│  ├─ HD Icons Mapping
│  └─ Dashboard Icons Mapping
│
└─ Generic Field Dictionary
   ├─ name / title / label
   ├─ url / path / source
   ├─ aliases
   ├─ tags / keywords
   ├─ categories
   ├─ format / base
   └─ variants / light / dark

↓
无法可靠理解
↓
filename / path Search
```

---

# 15. 与 v0.30 的关系【补充冻结】

v0.30 已冻结：

> **有结构化信息就利用，看不懂就退化。**

本轮 v0.31 进一步明确：

```text
“怎么判断看得懂”
+
“第三方怎么读”
+
“预置 Source 为什么可以更懂”
```

因此 v0.31 不推翻 v0.30，而是对其：

```text
Structured Information Reader
```

部分进行实现边界补充。

---

# 16. 本轮最终冻结结论

本轮正式形成：

> **用户添加的第三方 Git Source 使用通用字段词典进行保守结构化读取。**

> **通用词典只识别语义明确、较常见的字段，不要求第三方仓库符合 PIR 自定义 Schema。**

> **字段名不能脱离上下文使用；必须先确认当前结构记录能够可靠对应某个图标。**

> **认识的字段使用，不认识的字段忽略；不要求整份 metadata 全部看懂。**

> **如果无法可靠确认图标对应关系或资源定位，则直接退化为 filename / path Search。**

> **预置 Git Source 允许拥有轻量的 Source-specific Mapping，以更充分利用 PIR 已知且稳定的仓库结构。**

> **HD Icons 和 Dashboard Icons 可以分别拥有针对现有 Catalog / Metadata 结构的小范围专用映射。**

> **预置 Source 的专用能力只存在于结构读取层，不建立独立 Source 类型、Search Engine、Candidate 模型或生命周期。**

> **预置 Source 读取优先级为：专用映射 → 通用词典 → filename/path。**

> **第三方 Source 默认只使用通用词典，不为每个用户仓库创建专用解析器。**

---

# 17. 下一步讨论入口

经过 v0.30 与 v0.31，目前结构化信息读取层的总体方向已经比较明确。

下一步建议继续讨论：

> **这些被识别出来的字段，哪些真正应该参与 Search，哪些只作为 Candidate 的补充信息。**

例如：

```text
name
aliases
tags
categories
```

显然可以参与搜索。

但：

```text
format
source_url
path
variants
```

更可能用于：

```text
定位
筛选
Candidate 展示
变体组织
```

而不是都拿来做 query 匹配。

下一阶段应明确：

```text
Searchable Fields
vs
Candidate Metadata Fields
```

避免“只要读懂字段就全部参与搜索”导致新的复杂度。
