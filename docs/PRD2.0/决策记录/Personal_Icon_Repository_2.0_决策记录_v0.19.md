# Personal Icon Repository 2.0 决策记录 v0.19

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.18.md`  
> 日期：2026-08-19

---

# 1. 本轮讨论范围

本轮继续沿 PIR Search 主线，承接 v0.18 已冻结的：

- Search Input Normalizer；
- 原始输入不可破坏原则；
- `query / title / full_host / base_domain` 等规范化搜索信号；
- Local Search 主要匹配 `filename / source_url`；
- Domain 属于结构化搜索信号，而不是固定低权重普通关键词。

本轮进一步确认：

- `filename` 精确命中与 Domain 精确命中属于同一级别的高置信匹配；
- 不预先写死 `filename > domain` 或 `domain > filename`；
- Search 应根据本次请求实际提供的信息做相关性判断；
- 搜索排序采用“多信号相关性”思路，而不是固定字段权重矩阵；
- 参考成熟搜索算法思想，避免从零自造完整排序轮子；
- `DisMax-like` 多信号融合 + SQLite FTS5 / BM25 作为第一版主要技术方向；
- RapidFuzz 仅作为未来可选的模糊匹配兜底；
- 该相关性框架不只适用于 Local Search，也可以复用于 Website / Remote Provider Candidate；
- 不同来源只使用自己实际拥有的搜索信号，不要求所有来源字段完全一致；
- “字段更多”不能天然获得更高相关性。

本轮仍不冻结：

- 精确数学评分公式；
- 每个 Channel 的具体数值权重；
- `tie_breaker` 的具体数值；
- RapidFuzz 是否一定进入 2.0 第一版；
- Remote Provider 的最终统一返回 Schema；
- Candidate 最终跨来源全局排序细节；
- Search 最大返回数量。

---

# 2. filename 与 Domain 精确命中同属高置信匹配【冻结】

此前讨论中曾尝试建立：

```text
filename
>
domain
```

或者反向：

```text
domain
>
filename
```

这样的固定关系。

本轮正式否定这种强硬排序。

原则：

> **filename 精确命中与 Domain 精确命中都属于高置信匹配，不预设永久绝对高低。**

例如用户输入：

```text
github
```

本地存在：

```text
filename = github.svg
```

则 filename 是当前最直接的证据。

如果用户输入：

```text
github.com
```

而本地 Icon：

```text
filename   = logo.svg
source_url = https://github.com/assets/logo.svg
```

则 Domain 精确命中反而是更直接的证据。

因此最终顺序应取决于：

```text
当前请求提供了什么信息
+
Candidate 对这些信息形成了什么质量的匹配
```

而不是字段名本身拥有永久固定优先级。

---

# 3. Search 排序从“固定字段权重”转向“多信号相关性判断”【冻结】

本轮进一步明确：

> **PIR Search 不应把各字段预先写死成固定百分比。**

不采用类似：

```text
filename = 50%
domain   = 30%
title    = 20%
```

这样的僵硬模型作为核心架构原则。

原因：

同一个字段在不同请求中的信息价值并不固定。

例如：

```text
query = github
```

与：

```text
query = github.com
```

虽然都可能最终指向 GitHub，但后一种已经包含更明确的结构化 Domain 信号。

因此 Search 更应该理解为：

```text
Search Context
    ↓
产生多个独立匹配证据
    ↓
判断每个证据的相关性 / 可信度
    ↓
融合成最终排序
```

---

# 4. 相关性判断采用“最强证据优先，其他证据辅助”原则【冻结】

本轮确认 PIR Search 的总体相关性思想为：

> **优先采用当前 Candidate 最强的匹配证据；其他一致证据可以提供有限补强，但不能无限机械叠加。**

例如：

```text
Candidate A
filename 精确命中
Domain 弱相关
title 普通相关
```

则主要依据：

```text
filename 精确命中
```

另一个 Candidate：

```text
Candidate B
filename 弱相关
Domain 精确命中
title 强相关
```

则主要依据：

```text
Domain 精确命中
```

其他一致信息可以提高可信度，但不能简单采用：

```text
出现越多字段
→ 分数无限累加
```

原则：

> **多个支持信号可以增强确定性，但 Candidate 不应因为“字段数量更多”天然占优。**

---

# 5. DisMax-like 作为多信号融合参考方向【冻结方向】

本轮参考成熟搜索系统中的 DisMax（Disjunction Max）思想。

PIR 不需要引入 Elasticsearch / OpenSearch 等大型搜索基础设施。

只借鉴其核心思想：

```text
多个匹配 Channel
      ↓
取最强匹配作为主要相关性
      +
其他有效匹配只做有限补强
```

概念上可以理解为：

```text
final_relevance
≈ strongest_match
+ small_support_from_other_matches
```

当前不冻结具体数学公式，也不冻结补强比例。

PIR 只采用：

> **DisMax-like 的相关性融合思想。**

而不是把任何第三方搜索引擎作为项目运行时依赖。

---

# 6. SQLite FTS5 / BM25 作为普通文本相关性基础【冻结方向】

PIR 当前核心数据库已经采用 SQLite。

因此普通文本相关性优先复用 SQLite 自身已有能力，而不是自行实现：

- 词频统计；
- 关键词稀有度；
- 长短文本归一化；
- 基础全文相关性排序。

第一版推荐方向：

```text
SQLite FTS5
+
BM25
```

主要用于：

```text
filename
source_url 中可文本化部分
Provider 返回的 name / slug / title 等普通文本字段
```

但 BM25 不负责结构化事实判断。

例如：

```text
github.com == github.com
```

这种 Domain 精确关系应由结构化匹配逻辑直接判断，而不是交给 BM25。

---

# 7. 结构化匹配与文本匹配分开处理【冻结】

PIR Search 第一版建议同时保留两类 Match Channel：

## 7.1 Structured Match

负责确定性较强的事实匹配，例如：

```text
filename 完全一致
完整 Domain 精确一致
Full Host 精确一致
Base Domain 精确一致
明确 URL 关系
```

## 7.2 Text Relevance Match

负责普通文本相关性，例如：

```text
filename 前缀
filename 包含
query ↔ title
query ↔ provider name
query ↔ slug
source_url 路径中的名称信息
```

可优先复用：

```text
FTS5 / BM25
```

两类 Match Channel 最终进入统一相关性融合。

---

# 8. RapidFuzz 暂列可选模糊匹配兜底【冻结方向】

对于：

```text
githb
→ github
```

这样的：

- 拼写错误；
- 很小的名称差异；
- 普通精确 / FTS 搜索无法很好覆盖的情况；

未来可以考虑使用 RapidFuzz 作为低优先级模糊匹配 Channel。

但当前原则：

> **RapidFuzz 不作为主搜索算法，只作为可选兜底。**

原因：

它更适合回答：

> 两个字符串有多相似？

而不是独立决定：

> 多个字段、多种结构化信息共同存在时，哪个 Candidate 最相关？

因此 2.0 第一版是否启用 RapidFuzz，留到实际搜索效果验证后决定。

---

# 9. Local Search 可以按多个 Match Channel 理解【冻结方向】

当前 Local Search 可以概念化为：

```text
Normalized Search Context
        ↓
┌───────┼────────┬─────────┐
▼       ▼        ▼         ▼
Filename Domain  Title   Source URL
Channel  Channel Channel   Channel
│        │        │         │
└────────┴────────┴─────────┘
             ↓
      DisMax-like Relevance
             ↓
       Local Candidate
```

不同 Channel 可以使用不同的底层匹配方法。

例如：

```text
Filename Channel
→ Exact / Prefix / FTS5 / 可选 Fuzzy

Domain Channel
→ Structured Domain Match

Title Channel
→ 文本相关性

Source URL Channel
→ Host / Base Domain / URL path / 文本相关性
```

当前不强制要求所有 Channel 都存在。

---

# 10. 统一相关性框架不只属于 Local Search【冻结】

本轮进一步确认：

> **SEARCH-02 当前形成的多信号相关性框架，可以作为 PIR 全局 Candidate 排序的共同基础，而不是 Local Search 专用算法。**

即：

```text
Local
Website
Remote Provider
```

都可以采用相同的核心思想：

```text
有什么可靠信息
→ 使用对应 Match Channel
→ 得到多组匹配证据
→ 最强证据优先
→ 其他证据有限补强
→ 得到相关性排序
```

---

# 11. 不同来源只启用自己实际拥有的 Match Channel【冻结】

不同来源拥有的信息天然不同。

## Local Candidate

通常可能拥有：

```text
filename
source_url
icon_id
content_hash
```

所以本地可以得到相对丰富的匹配证据。

## Remote Provider Candidate

可能只有：

```text
name
slug
resource_url
provider metadata
```

因此只使用这些实际存在的信息。

## Website Candidate

可能主要只有：

```text
resource_url
rel
sizes
mime type
当前 Page Context
```

同样只使用当前实际存在的信号。

原则：

> **没有的信息不扣分，也不伪造。**

---

# 12. 禁止“字段数量优势”【冻结】

由于 Local Icon 往往比 Remote / Website Candidate 拥有更多字段，如果直接采用简单加权总和，会产生：

```text
字段越多
→ 越容易获得高分
```

这种偏差。

本轮明确禁止把“字段数量”本身当作相关性优势。

正确问题应该是：

> **当前已有的可靠证据中，最强匹配是什么？其他证据是否一致支持它？**

而不是：

> 谁拥有的可匹配字段更多？

这也是采用 DisMax-like 思路的重要原因之一。

---

# 13. Provider 与统一 Search 的职责继续分离【冻结方向】

本轮同步明确 Remote Provider 的职责边界：

## Provider 负责

```text
如何访问自己的远端来源
如何提交查询
如何解析远端返回
如何得到可供 PIR 使用的初步结果
```

## PIR Search / Relevance 层负责

```text
这些结果与当前 Search Context 有多相关
如何与 Local / Website Candidate 统一比较
如何形成最终 Candidate Group
```

因此：

> **Provider 负责“找到了什么”，统一 Relevance 负责“这些东西有多相关”。**

Provider 可以保留自己原生的相关性信息作为辅助 metadata，但不应成为 PIR 最终全局排序的唯一依据。

---

# 14. 当前统一 Search / Relevance 主骨架【冻结方向】

```text
                Search Request
                      ↓
            Input / Page Normalizer
                      ↓
          Normalized Search Context
                      ↓
      ┌───────────────┼────────────────┐
      ▼               ▼                ▼
    Local          Website          Remote
    Search         Discovery        Provider
      │               │                │
      ▼               ▼                ▼
 各自产生 Candidate + 可用 Match Evidence
      │               │                │
      └───────────────┼────────────────┘
                      ↓
             Unified Relevance
                      ↓
              Candidate Aggregator
                      ↓
               Candidate Group
```

统一 Relevance 的核心原则：

```text
Structured Match
+
Text Relevance
+
可选 Fuzzy Match
        ↓
DisMax-like 融合
```

---

# 15. 当前明确不做的事情【冻结】

第一版暂不引入：

- Elasticsearch；
- OpenSearch；
- 独立搜索服务；
- AI / Embedding 语义检索；
- 机器学习排序模型；
- 复杂人工评分矩阵；
- 针对每个 Provider 单独重新设计一套总排序算法。

项目继续保持：

> **SQLite 核心、轻量、可解释、可维护。**

---

# 16. 本轮最终冻结结论

## 相关性思想

```text
不写死某个字段永久最高
```

而是：

```text
根据当前请求提供的实际信息
+
Candidate 实际能够形成的匹配证据
→ 判断相关性
```

---

## 高置信匹配

```text
filename 精确命中
≈
Domain 精确命中
```

同属高置信级别，不预设绝对高低。

---

## 多信号融合

采用：

```text
最强证据优先
+
其他证据有限补强
```

参考：

```text
DisMax-like
```

---

## 普通文本相关性

优先复用：

```text
SQLite FTS5 / BM25
```

---

## 模糊匹配

```text
RapidFuzz
```

暂列可选兜底，不作为核心主算法。

---

## 适用范围

该相关性框架同时适用于：

```text
Local Candidate
Website Candidate
Remote Provider Candidate
```

各来源只启用自己实际拥有的信息和 Match Channel。

---

## 公平性原则

```text
信息少
≠ 自动低分

字段多
≠ 自动高分
```

最终仍看：

```text
匹配证据质量
```

---

# 17. 下一阶段建议

当前 SEARCH-02 已经从：

```text
Local Search 怎么排
```

推进为：

```text
PIR 全局 Candidate 相关性框架
```

下一步建议进入：

> **Remote Provider / Website Discovery 应向统一 Search 提供哪些最小搜索信号。**

重点讨论：

- Provider 最少需要返回什么；
- `name / url / slug / source label / metadata` 哪些属于核心信息；
- Provider 自己的原生相关性结果是否保留；
- Website Candidate 与 Remote Candidate 是否继续共用 `external` Candidate 类型；
- 如何在不增加 Provider 耦合的前提下，把结果交给 Unified Relevance；
- 哪些信息只是 Search 运行时 Evidence，不需要进入 Candidate 最终输出。

目标仍然是：

> **让不同来源可以接入同一 Search，而不是要求所有来源变成同一种数据结构。**
