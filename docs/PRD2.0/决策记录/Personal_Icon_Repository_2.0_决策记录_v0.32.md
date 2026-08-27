# Personal Icon Repository 2.0 决策记录 v0.32

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.31.md`  
> 日期：2026-08-20

---

# 1. 本轮讨论范围

本轮继续细化 PIR Search 的输入模型与 Soft Evaluation。

前置 v0.31 已经冻结：

- 第三方 Git Source 使用通用字段词典；
- 预置 Source 可以使用轻量专用字段映射；
- 结构化字段只在上下文明确时使用；
- 看不懂的字段忽略；
- 无法可靠理解时退化为 filename / path；
- Remote Source 如果能提供与 Local 类似的可靠信息，就可以参与同类搜索判断。

本轮进一步冻结：

1. Search Input 应如何按来源区分；
2. Browser Extension、普通管理页面、高级搜索三种入口的职责；
3. 标准输入字段第一版包含哪些；
4. Normalizer 能做什么、不能做什么；
5. Soft Evaluation 的强度由什么决定；
6. Remote Candidate 的字段是否可以与 Local Search 的同类字段等价参与判断；
7. `icon_hints` 的定位；
8. `title / description / url` 等字段如何进入标准输入模型。

---

# 2. Soft Evaluation 不是独立评分器，而是输入与 Candidate 的匹配层【冻结】

Soft Evaluation 不应理解为：

```text
拿到一组 Candidate
↓
根据 Candidate 自己的信息多少
↓
进行复杂评分
```

而应该理解为：

> **根据当前 Search Input 中实际拥有的可靠信息，与 Candidate 实际拥有的可比较信息进行软匹配。**

因此：

```text
输入信息少
→ 可判断内容少

输入信息多
→ 可比较信号多
→ 可以做更强的软判断
```

Soft Evaluation 的复杂度不由 Candidate 数量决定，也不由 Candidate metadata 数量单独决定。

---

# 3. Soft Evaluation 的判断强度由“双边可用信息”决定【冻结】

决定判断强度的不是单边信息量，而是：

```text
Search Input
+
Candidate
```

双方是否存在可比较的可靠信号。

例如：

```text
输入：
domain = github.com
```

Candidate 即使拥有：

```text
name
aliases
tags
categories
description
format
variants
```

真正能有效比较的仍然主要是：

```text
domain
name
aliases
```

其他字段不能因为存在就强行参与。

反过来，如果 Browser Extension 提供：

```text
domain
name
keywords
description
```

Candidate 同时拥有：

```text
name
aliases
categories
description
source/domain
```

那么双方就有更多可以互相验证的信号。

原则：

> **只有双方语义能够对应的信息，才真正参与 Soft Evaluation。**

---

# 4. 信息少时，Soft Evaluation 必须主动收缩【冻结】

例如用户只输入：

```text
github.com
```

Normalizer 最多可以可靠得到：

```text
domain = github.com
name ≈ github
```

这时 Soft Evaluation 只能做很轻的判断，例如：

```text
Candidate.name 是否接近 github
Candidate.aliases 是否包含 github
Candidate.domain / source 是否与 github.com 有明确关系
```

最多轻微参考 description / categories 等辅助信息。

不能因为输入信息不足，就主动扩展成：

```text
developer
git
repository
code hosting
software development
```

再利用这些由 PIR 自己推导出来的语义去强化判断。

原则：

> **输入少，就少判断；不要为了“做出判断”而制造额外语义。**

---

# 5. 信息丰富时，可以进行多信号软判断【冻结】

Browser Extension 场景通常会提供更多网页上下文。

例如：

```text
name
domain
keywords
description
url
其他网页事实
```

这时 Candidate 侧如果也拥有：

```text
name
aliases
tags
categories
description
source/domain
```

Soft Evaluation 可以做更多交叉验证，例如：

```text
domain
↔
Candidate domain / source

name
↔
Candidate name / aliases

keywords
↔
Candidate aliases / tags / categories

description
↔
Candidate description / categories / tags
```

多个信号同时一致时，可以更有把握地将 Candidate 靠前。

如果多个信号明显冲突，也可以更有把握地降级或排除。

原则：

> **信息越丰富，允许的判断依据越多；但仍然是软判断，不转化为精确评分器。**

---

# 6. Local 与 Remote 的同类可靠字段应等价参与判断【冻结】

结构化字段是否参与 Search / Soft Evaluation，不取决于：

```text
它来自 Local
还是来自 Remote
```

而取决于：

> **它是否能够可靠映射成 PIR 已经认识的搜索信号。**

例如 Local Icon Object 可能拥有：

```text
name
aliases
domain
tags
categories
description
```

某个 Remote Source 如果也能够可靠提供：

```text
name
aliases
categories
domain
```

那么这些字段应直接作为同类 Search Signal 使用。

不能人为规定：

```text
Local 可以用丰富字段
Remote 永远只能 filename
```

原则：

> **Local 通常只是信息更丰富，不是因为来源身份而拥有特殊搜索资格。**

---

# 7. 已识别结构化字段按“搜索价值”分三类【冻结】

读取层识别出一个字段后，不需要因为“已经读懂”就全部参与 Search。

按用途分为：

## A. 可作为 Search Signal

例如：

```text
name
aliases
domain
source
keywords
tags
categories
description
```

只要语义可靠，并且当前输入存在可以对应的信息，就可以参与 Search / Soft Evaluation。

## B. Candidate / Fetch 补充信息

例如：

```text
url
path
raw_url
format
variant
variants
size
```

这些可能不直接提高相关性，但后续：

```text
定位
预览
获取源文件
展示
保存
```

需要使用。

## C. 当前无业务价值

即使 PIR 能理解，但：

```text
既不帮助 Search
也不帮助 Candidate
也不帮助 Fetch
```

则直接忽略。

原则：

> **是否使用字段看业务价值，不看字段是否“成功解析出来”。**

---

# 8. Search Input 必须先区分“从哪里来”【冻结】

标准输入字段虽然最终会统一，但不同入口产生这些字段的方式不同。

第一版明确存在 3 种主要 Search Input 来源：

```text
1. Browser Extension
2. Management Simple Search
3. Advanced Search
```

输入来源本身应保留为上下文元信息，例如：

```text
input_origin =
browser_extension
simple_search
advanced_search
```

`input_origin` 不直接作为相关性信号。

它的作用是：

> **说明这些标准字段是如何产生的，并帮助系统理解当前输入信息质量。**

---

# 9. Browser Extension 负责主动结构化网页输入【冻结】

Browser Extension 拥有当前网页上下文，因此它不应只是把一堆原始网页数据扔给 PIR。

插件侧可以直接整理出 PIR 已经认识的标准字段，例如：

```text
name
domain
keywords
description
url
```

以及其他明确的网页事实。

流程：

```text
Current Web Page
↓
Browser Extension
↓
读取网页事实
↓
整理成标准字段
↓
提交 PIR Search
```

原则：

> **插件已经知道某个值是什么，就应直接以明确字段提交，不再让 PIR 二次猜测。**

---

# 10. Browser Extension 输入通常属于高信息输入【冻结认知】

插件能够提供：

```text
domain
网页名称
title-derived information
keywords
description
url
```

因此相较于管理页面单一搜索框，它通常能提供更多可靠 Search Signal。

这也是 Browser Extension 对 PIR Search 的主要价值之一：

> **不是增加一个新的 Website Search Source，而是显著提高 Search Input 的信息量。**

输入信息越丰富，Soft Evaluation 就拥有越多可比较依据。

---

# 11. `icon_hints` 不属于核心标准 Search Signal【冻结】

此前 `icon_hints` 容易被误解成与：

```text
name
domain
keywords
description
```

同一级的标准搜索字段。

本轮重新明确：

> **`icon_hints` 属于 Browser Extension 额外发现的图标资源线索，不是所有 Search Input 都应拥有的核心标准字段。**

例如插件发现：

```text
<link rel="icon">
apple-touch-icon
其他页面图标地址
```

这些可以作为：

```text
extension_context
或
resource_hints
```

参与后续 Candidate 发现 / 验证。

但不需要把 `icon_hints` 提升为所有输入入口都必须理解的核心 Search Signal。

---

# 12. 普通管理页面搜索第一步只有 raw_input【冻结】

管理页面普通搜索只有一个输入框。

例如用户输入：

```text
GitHub
github.com
github developer logo
```

这时 PIR 初始只拥有：

```text
raw_input
```

然后交给 Normalizer。

流程：

```text
raw_input
↓
Normalizer
↓
尽可能生成标准字段
```

普通搜索的标准字段不是用户直接填写的，而是 Normalizer 从单一文本中保守提取的。

---

# 13. Normalizer 只做确定或高把握的规范化【冻结】

Normalizer 的职责不是语义扩写。

它只负责：

```text
清洗
格式统一
域名识别
明显名称提取
关键词拆分
确定性转换
```

例如：

```text
https://www.github.com/
↓
domain = github.com
name = github
```

这种转换是可靠的。

但不能：

```text
github.com
↓
developer
git
repository
code hosting
software development
```

这种扩展已经属于较强语义推断。

原则：

> **Normalizer 能确定到哪里，就输出到哪里；不能为了填满标准字段而猜。**

---

# 14. 普通搜索最终可能只产生少量标准字段【冻结】

经过 Normalizer 后，普通搜索可能得到：

```text
name
```

或者：

```text
domain
```

或者：

```text
name + domain
```

或者：

```text
name + keywords
```

甚至只有：

```text
keywords
```

都是允许的。

标准输入模型不要求：

```text
每次 Search 必须拥有全部字段
```

原则：

> **标准字段是可选信号集合，不是固定完整表单。**

---

# 15. Advanced Search 由用户直接提供结构化字段【冻结】

高级搜索与普通搜索不同。

它不再只有：

```text
raw_input
```

而是由用户明确填写一个更完整的结构化搜索表单。

例如：

```text
name
domain
keywords
description
其他未来明确开放的字段
```

因为这些字段是用户主动填写的，所以不需要 Normalizer 去猜它们的含义。

流程：

```text
Advanced Search Form
↓
用户明确填写标准字段
↓
Canonical Search Input
```

原则：

> **高级搜索是用户主动提高输入信息量和精确度的入口。**

---

# 16. 第一版核心标准 Search Input 字段【冻结方向】

第一版核心标准字段先保持精简：

```text
name
domain
keywords
description
```

另外保留：

```text
url
```

作为输入上下文信息。

其中：

## name

最核心、最明确的搜索信号。

例如：

```text
GitHub
Docker
Cloudflare
```

## domain

同样属于强确定信号。

例如：

```text
github.com
docker.com
cloudflare.com
```

domain 可以进行轻量确定性规范化，例如：

```text
github.com
→
github
```

作为名称线索。

## keywords

属于辅助搜索信号。

例如：

```text
developer
repository
container
cdn
```

可用于与 Candidate：

```text
aliases
tags
categories
description
```

进行匹配。

但判断力度通常弱于明确的 name / domain。

## description

属于较模糊的辅助文本。

它可以参与软判断，但不作为强确定信号。

例如：

```text
输入 description
↔
Candidate description / tags / categories
```

可以互相印证。

但不能仅凭 description 中出现某个词，就强行判定 Candidate 正确或错误。

---

# 17. title 不作为第一版核心标准字段【冻结方向】

Browser Extension 可以读取网页 title。

但第一版不要求 Soft Evaluation 单独维护：

```text
TITLE
```

这一套搜索信号。

更合理的是：

```text
title
↓
插件侧 / Normalizer
↓
提取：
name
keywords
```

原始 title 可以保留在 Browser Extension Context 中。

但核心 Search Input 不因此额外增加一个必备 `title` 字段。

目的：

> **减少重复信号，保持输入模型简单。**

---

# 18. URL 主要作为 Context，不直接成为复杂 Search Signal【冻结方向】

插件或管理页面可能提供完整 URL。

例如：

```text
https://github.com/features/actions
```

PIR 可以从中可靠提取：

```text
domain = github.com
```

必要时也可以提取非常明确的 path token。

但第一版不将完整 URL 字符串直接作为复杂 Soft Evaluation 信号。

URL 主要作用：

```text
提供 domain
提供上下文
必要时帮助定位来源
```

---

# 19. 三种输入入口最终统一到 Canonical Search Input【冻结】

总体流程：

```text
Browser Extension
↓
插件主动结构化
↓
name / domain / keywords / description / context
        │
        │
Management Simple Search
↓
raw_input
↓
Normalizer
↓
name / domain / keywords / ...
        │
        │
Advanced Search
↓
用户明确填写
↓
name / domain / keywords / description / ...
        │
        ▼
Canonical Search Input
        ↓
PIR Search
        ↓
Soft Evaluation
```

PIR Search 后面的流程不需要分别维护三套独立搜索逻辑。

---

# 20. Soft Evaluation 不需要按 input_origin 写三套算法【冻结】

虽然：

```text
browser_extension
simple_search
advanced_search
```

三种入口产生字段的方式不同，但进入 Canonical Search Input 后：

> **Soft Evaluation 主要看当前到底有哪些可靠字段，而不是入口名称本身。**

例如：

如果 Advanced Search 只填写：

```text
name = github
```

那它实际仍然是低信息输入。

如果 Browser Extension 只成功取得：

```text
domain = github.com
```

也不应因为它来自插件就强行执行高强度判断。

因此：

```text
input_origin
```

只作为上下文。

真正决定 Soft Evaluation 强度的是：

```text
当前有效 Search Signal 的数量
+
信号质量
+
Candidate 侧是否有对应信息
```

---

# 21. Soft Evaluation 第一版不引入固定等级字段【冻结方向】

虽然讨论中可以用：

```text
低信息
中等信息
高信息
```

帮助理解，但第一版不需要在数据库或 API 中正式保存：

```text
evaluation_level = low / medium / high
```

实际逻辑只需要根据：

```text
本次有哪些可用输入信号
```

自然决定能比较多少。

原则：

> **信息层级是理解模型，不必变成新的业务状态。**

---

# 22. Soft Evaluation 不引入固定分值系统【再次冻结】

第一版不设计：

```text
name +30
domain +40
aliases +10
categories +5
```

这类固定评分器。

而是继续保持：

```text
明显相关
→ 优先

明显无关
→ 排除或降低

判断不了
→ 保留
```

如果输入信号丰富，可以综合更多依据。

如果输入信号少，则减少判断。

---

# 23. 本轮最终冻结结论

本轮正式形成：

> **Soft Evaluation 是 Search Input 与 Candidate 之间的软匹配层，不是 Candidate 独立评分器。**

> **判断强度由双方实际可比较的可靠信息决定。**

> **输入少就少判断，输入多才允许多信号交叉判断。**

> **Remote Source 如果能够可靠提供与 Local 相同语义的信息，应等价参与 Search / Soft Evaluation。**

> **已识别字段按用途分为：Search Signal、Candidate / Fetch 补充信息、无业务价值信息。**

> **PIR Search 第一版主要有 Browser Extension、Management Simple Search、Advanced Search 三类输入入口。**

> **Browser Extension 负责在插件侧尽量结构化网页事实，再提交 PIR。**

> **普通管理页面第一步只有 raw_input，由 Normalizer 保守提取标准字段。**

> **Advanced Search 由用户明确填写结构化字段，用于提高搜索精度。**

> **第一版核心标准输入字段先保持：name、domain、keywords、description；url 主要作为上下文。**

> **name / domain 属于较强信号，keywords 属于辅助信号，description 属于较模糊辅助文本。**

> **title 不作为第一版核心独立 Search Signal，可以在插件侧或 Normalizer 中转化为 name / keywords。**

> **`icon_hints` 不属于核心标准 Search Signal，而是 Browser Extension 提供的额外图标资源线索。**

> **Normalizer 只做确定性或高把握规范化，不进行大规模语义扩写。**

> **三种输入最终统一进入 Canonical Search Input，后续 Search / Soft Evaluation 不维护三套独立算法。**

> **第一版不引入正式的 low / medium / high evaluation_level，也不建立固定分值评分器。**

---

# 24. 下一步讨论入口

经过 v0.30、v0.31、v0.32，目前：

```text
Source 信息怎么读取
Search Input 怎么进入
Soft Evaluation 根据什么判断
```

已经基本形成完整主线。

下一步可以继续细化：

> **Advanced Search 第一版到底要开放哪些字段，以及普通 Search 与 Advanced Search 在 UI 上如何切换。**

重点可以继续讨论：

- 高级搜索是否只包含 `name / domain / keywords / description`；
- 是否允许限定 Source；
- 是否允许限定 Local / Remote；
- 是否允许限定格式；
- 高级搜索是否属于同一 Search API；
- 普通搜索与高级搜索是否共用同一个结果页。
