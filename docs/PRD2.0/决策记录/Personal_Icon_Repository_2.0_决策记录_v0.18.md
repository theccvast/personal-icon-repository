# Personal Icon Repository 2.0 决策记录 v0.18

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.17.md`  
> 日期：2026-08-19

---

# 1. 本轮讨论范围

本轮继续沿 PIR Search 主线，正式进入：

> **SEARCH-02：Local Icon 搜索匹配规则。**

本轮重点确认：

- Local Search 第一版的搜索对象与可用对象范围；
- `query / title / domain` 等搜索信号的基础优先关系；
- `filename / source_url` 在 Local Search 中的作用；
- Domain 不应被视为固定低权重普通关键词；
- 完整 Domain 可以形成高确定性的结构化匹配；
- 子域名不能一律退化后丢弃；
- 多租户 / 博客平台等场景必须保留完整 Host；
- Search 前置 Normalizer 的职责边界；
- 原始输入不可被 Normalizer 篡改或丢失；
- 管理页面与浏览器插件可以拥有不同的前置规范化流程，但最终进入同一套 Search。

本轮暂不冻结：

- 精确数值评分公式；
- Candidate 最终总排序算法；
- Remote / Website Candidate 的搜索权重；
- `normal / exact` 搜索模式的最终 API 字段；
- 公共后缀列表（Public Suffix）等具体域名解析实现；
- Candidate `preview`。

---

# 2. Local Search 第一版保持轻量【冻结方向】

Local Search 第一版不引入：

- 标签系统；
- 别名系统；
- AI 语义搜索；
- 拼写纠错；
- 复杂编辑距离算法；
- 大型全文搜索引擎。

Local Search 只基于当前正式 Icon Object 已经拥有的数据完成基础匹配。

原则：

> **先保证简单、可解释、稳定，再根据真实搜索效果决定是否增加复杂算法。**

---

# 3. 普通 PIR Search 只返回当前可用的 Local Icon【冻结方向】

普通 Local Search 的候选对象应优先限制为当前真正可使用的 Icon Object。

当前规则方向：

```text
status = active
file_status = available
trashed_at = NULL
```

也就是说：

- 已进入 Trash 的 Icon 不进入普通 PIR Search；
- 原图 Missing / 当前不可用的 Icon 不作为正常 Local Candidate；
- 普通搜索优先只返回当前可直接使用的本地图标。

Trash 内部搜索属于 Trash 自己的业务入口，不与普通 PIR Search 混合。

---

# 4. Local Search 当前主要使用的正式 Icon 字段【冻结方向】

结合当前正式 `icon` Schema，第一版真正用于文本 / 来源匹配的字段主要为：

```text
filename
source_url
```

其中：

## 4.1 filename

代表本地图标当前正式文件名。

它是 Local Search 最直接的名称搜索依据。

## 4.2 source_url

表示当前 Icon Object 当时实际从哪里取得文件。

它可以提供：

- Domain；
- URL 路径；
- 来源中的名称信息。

因此即使：

```text
filename = logo.svg
```

但：

```text
source_url = https://example.com/github.svg
```

仍然可能通过来源信息被搜索到。

## 4.3 其他字段

```text
content_hash
status
file_status
trashed_at
```

主要负责：

- 内容事实；
- 生命周期；
- Candidate Eligibility。

不作为普通文本关键词的主要匹配字段。

`icon_id` 可以保留精确定位能力，但不作为普通名称搜索主线。

---

# 5. filename 搜索保持轻量规范化【冻结方向】

第一版 filename 搜索允许忽略常见的格式差异，例如：

```text
大小写
文件扩展名
-
_
空格
```

例如：

```text
GitHub-Mark.svg
github_mark.png
github mark.ico
```

在搜索阶段可以被规范为容易比较的名称形式。

基础匹配强度暂定为：

```text
完全匹配
>
前缀匹配
>
包含匹配
```

但暂不为这些层级写死数值分数。

---

# 6. Search 输入信号的默认优先关系【冻结方向】

对于普通文本搜索信号，第一版默认关系为：

```text
query
>
title
>
普通 domain 关联信息
```

含义：

## query

用户主动输入的信息，通常最能代表当前搜索意图。

## title

网页自动提供的标题信息，通常可以帮助识别当前服务 / 网站名称。

## domain

在仅作为普通关联信息时，可以作为稳定辅助条件。

但本规则不是：

> Domain 永远低权重。

因为一旦 Domain 被确认是完整、结构化的域名信息，它会进入更强的 Domain Match 逻辑。

---

# 7. Domain 是结构化搜索信号，不只是普通关键词【冻结】

本轮明确：

> **Domain 不能简单按固定低权重关键词处理。**

例如用户明确输入：

```text
github.com
```

而本地 Icon：

```text
source_url = https://github.com/assets/logo.svg
```

则：

```text
github.com
=
github.com
```

属于非常强的结构化匹配。

因此：

```text
完整 Domain 与 source_url Host / Domain 直接对应
```

可以获得非常高的匹配优先级。

原则：

> **权重主要取决于信号的确定性，而不是信号来自管理页面还是浏览器插件。**

例如：

- 用户输入完整 URL 后解析出的 Domain；
- 插件直接提供并经过规范化确认的 Domain；

只要最终得到同样可靠的结构化 Domain，都可以进入相同 Search 逻辑。

---

# 8. 普通关键词与完整 Domain 必须区别理解【冻结】

例如：

```text
github
```

只是普通关键词。

而：

```text
github.com
```

可以被识别为明确 Domain。

两者虽然在视觉上接近，但 Search 中的信息质量不同：

```text
github
→ 普通文本信号


github.com
→ 结构化 Domain 信号
```

因此 Normalizer 不应把：

```text
github
```

擅自猜成：

```text
github.com
```

避免把普通关键词错误提升成高确定性 Domain 条件。

---

# 9. 子域名不能一律强制退化后丢弃【冻结】

此前讨论过：

```text
docs.github.com
→ github.com
```

作为图标搜索的常见处理方式。

本轮进一步修正：

> **可以提取 Base Domain，但不能因此丢弃完整 Host。**

原因：

## 9.1 普通服务型子域

例如：

```text
docs.github.com
api.github.com
support.github.com
```

这些场景中：

```text
github.com
```

通常足以表达主要服务身份。

## 9.2 多租户 / 用户站点型子域

例如：

```text
alice.blog-provider.com
company.blog-provider.com
```

其中：

```text
blog-provider.com
```

只代表平台本身。

真正的目标网站身份可能存在于：

```text
alice
company
```

这样的子域信息中。

如果只保留：

```text
blog-provider.com
```

Search 可能错误搜索到平台自己的图标，而不是实际用户站点 / 公司站点图标。

因此完整 Host 必须被保留。

---

# 10. Domain Normalization 应同时保留 Full Host 与 Base Domain【冻结】

域名规范化后，Search 应至少能够同时获得：

```text
full_host
base_domain
```

例如：

```text
原始：
docs.github.com

得到：
full_host   = docs.github.com
base_domain = github.com
```

又例如：

```text
原始：
company.blog-provider.com

得到：
full_host   = company.blog-provider.com
base_domain = blog-provider.com
```

Normalizer 的职责是：

> 告诉 Search 当前存在这些结构化信息。

而不是提前替 Search 决定：

> 哪一个才是最终网站身份。

---

# 11. 不设计强硬的“子域层级评分系统”【冻结方向】

当前不需要设计：

```text
一级域多少分
二级域多少分
三级域多少分
```

或：

```text
docs / api / assets / support
```

各自不同的固定评分规则。

第一版只需要理解：

```text
完整 Host 直接命中
→ 高确定性

Base Domain 命中
→ 强辅助信号

子域 / Base Domain 与 title、query 共同形成更具体判断
```

Search 根据当前上下文选择更有价值的信息。

---

# 12. Search 不直接消费“一团乱麻”的入口数据【冻结】

PIR Search 核心不应该承担：

- 猜用户输入格式；
- 修复所有 URL 格式；
- 自己判断插件字段是否合法；
- 一边清洗输入一边做 Candidate 排序。

整体应该是：

```text
管理页面输入
      ↓
Input Parser / Normalizer
      │
      │
浏览器插件 Page Context
      ↓
Page Context Normalizer
      │
      └─────────┐
                ↓
       Normalized Search Context
                ↓
              Search
```

两个入口可以拥有不同的前置整理逻辑。

但最终：

> **Search 核心消费的是已经规范化、结构化好的搜索信号。**

---

# 13. 管理页面 Normalizer 的职责【冻结方向】

管理页面面对的是用户自由输入。

例如：

```text
github
GitHub Logo
github.com
www.github.com
https://github.com
https://github.com/foo/bar
```

因此管理页面前置层可以负责：

```text
识别输入类型
↓
普通关键词？
Domain？
完整 URL？
↓
规范格式
↓
补充结构化信息
↓
交给 Search
```

但：

```text
github
```

不能仅凭猜测被强行改写为：

```text
github.com
```

---

# 14. 浏览器插件 Normalizer 的职责【冻结方向】

浏览器插件本身已经具备较强的页面上下文采集能力，可以提供：

```text
url
host / domain
title
description
icon_hints
```

因此插件侧 / PIR 接收侧的 Normalizer 主要负责：

- 校验和整理 URL；
- 规范 Host / Domain；
- 提取 Full Host / Base Domain；
- 整理 title / description；
- 整理 `icon_hints`；
- 生成 Search 可以直接消费的结构化信息。

插件不负责：

- 最终 Local Search 排序；
- Candidate 最终判断；
- Remote Provider 排序。

---

# 15. Normalizer 是“规范化改写器”，不是 Search 决策者【冻结】

本轮明确 Normalizer 的定位：

> **Normalizer 负责清洗、解析、规范、补充结构化信息。**

它不负责：

- 决定哪个 Domain 更重要；
- 决定哪个 Candidate 更相关；
- 进行最终 Candidate 排序；
- 把子域名强制删除；
- 改写用户原本真正表达的搜索语义。

真正的解释和匹配权仍然属于：

```text
Search
```

---

# 16. 原始输入不可破坏原则【冻结】

这是本轮最重要的边界之一。

原则：

> **所有规范化行为只能整理、解释或派生新的标准化信息，不得覆盖、删除或改变原始输入的事实含义。**

例如插件提供：

```text
url   = https://docs.github.com/en/rest
host  = docs.github.com
title = GitHub Docs
```

Normalizer 可以补充：

```text
normalized_url
full_host   = docs.github.com
base_domain = github.com
```

但不能把原始：

```text
docs.github.com
```

直接覆盖成：

```text
github.com
```

并让原始 Host 消失。

因此 Search Context 中应能够保留：

```text
原始事实
+
规范化 / 派生事实
```

两者并存。

---

# 17. Search Context 继续保持运行时临时对象【延续 v0.17】

本轮对 Search Context 的细化不会改变 v0.17 的生命周期结论。

它仍然只是：

> **一次 Search Request 生命周期中的运行时工作对象。**

它可以同时携带：

```text
原始搜索信息
+
Normalizer 产生的结构化信息
```

但：

- 不进入 SQLite；
- 不拥有长期 ID；
- 请求结束后可以直接销毁；
- 缓存只属于可丢弃性能优化。

---

# 18. Normalized Search Context 当前概念方向【冻结方向】

当前可按概念理解为：

```text
Normalized Search Context
├─ 原始输入信息
│  ├─ query
│  ├─ url
│  ├─ host / domain
│  ├─ title
│  └─ description
│
├─ 规范化 / 派生信息
│  ├─ normalized_query
│  ├─ normalized_url
│  ├─ full_host
│  └─ base_domain
│
└─ 页面线索
   └─ icon_hints[]
```

以上只表示职责和信息分层。

当前不强行冻结成最终 API JSON Schema。

原则：

> **保留原始事实，同时提供 Search 更容易使用的规范化信号。**

---

# 19. “基础搜索 / 精确搜索”方向保留，但暂不冻结实现【待讨论】

管理页面未来可以考虑：

```text
基础搜索
+
精确搜索
```

其中精确搜索可以更强调：

- 完整名称；
- 完整 Domain；
- URL；
- 更严格的匹配条件。

但本轮不冻结：

```text
match_mode = normal / exact
```

这样的具体 API 字段，也不冻结两种模式的最终行为。

该问题留到 Search API / Match Mode 专题继续细化。

---

# 20. 本轮 Local Search 的匹配思路汇总【冻结方向】

当前第一版可以理解为三层判断：

```text
① Candidate Eligibility
   ↓
② 规范化搜索信号与 Icon 字段匹配
   ↓
③ 基础排序
```

其中：

## Candidate Eligibility

优先只考虑当前可用的 Local Icon。

## 搜索信号

主要包括：

```text
query
title
full_host
base_domain
```

## 本地 Icon 匹配字段

主要包括：

```text
filename
source_url
```

## 普通文本基础关系

```text
query > title > 普通 domain 关联信息
```

## Domain 特殊规则

如果输入被确认是完整 Domain / URL 中的明确 Domain：

```text
Domain Match
```

可以获得明显高于普通字符串包含的优先级。

## filename 基础匹配

```text
完全匹配
>
前缀匹配
>
包含匹配
```

暂不写死具体数字。

---

# 21. 不重复堆叠同义信号【冻结方向】

如果多个入口信息规范化后最终表达的是同一个核心关键词，不应因为重复出现而无限叠加权重。

例如：

```text
title = GitHub
domain = github.com
```

都可能提供：

```text
github
```

这一核心信息。

Search 可以理解它们来自不同证据，但不应简单采用：

```text
出现两次
→ 分数直接翻倍
```

原则：

> **信息来源可以增强确定性，但不能用机械重复计数制造虚假的高相关度。**

具体如何实现仍留到排序算法阶段。

---

# 22. 本轮最终冻结结论

## Search 前置层

```text
管理页面
→ Input Parser / Normalizer

浏览器插件
→ Page Context Normalizer
```

两个入口最终汇入：

```text
Normalized Search Context
→ PIR Search
```

---

## Normalizer

负责：

```text
解析
清洗
规范
补充结构化信息
```

不负责：

```text
最终匹配判断
Candidate 排序
删除原始语义
```

---

## 原始信息

```text
不能被篡改或丢弃
```

Normalizer 只能在其基础上生成新的规范化 / 派生字段。

---

## Domain

```text
完整 Domain
→ 高确定性结构化信号
```

普通关键词不能擅自升级成 Domain。

---

## 子域名

```text
full_host
+
base_domain
```

同时保留。

不能一律：

```text
子域名
→ 主域
→ 丢弃原始 Host
```

---

## Local Search

第一版主要使用：

```text
Search Context:
query / title / full_host / base_domain

Icon:
filename / source_url
```

保持轻量、可解释，不提前设计复杂评分系统。

---

# 23. 下一阶段建议

本轮已经把：

```text
SEARCH-02 的输入信号
+
Domain 处理边界
+
Normalizer 职责
```

基本理顺。

下一步建议继续停留在 Local Search，不立即跳去 Remote Provider。

优先讨论：

> **Local Search 如何把 query / title / full_host / base_domain 与 filename / source_url 组合起来，形成一个简单、可解释、不过度复杂的基础排序规则。**

重点不是建立精确数学评分，而是先确定：

- 哪些匹配属于最高优先级；
- 哪些属于次级匹配；
- Domain 精确命中与 filename 精确命中如何比较；
- 多个信号同时命中时如何避免机械叠加；
- 第一版最多返回多少 Local Candidate。

