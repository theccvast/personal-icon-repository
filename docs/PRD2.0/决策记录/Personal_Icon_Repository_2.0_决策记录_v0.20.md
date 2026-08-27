# Personal Icon Repository 2.0 决策记录 v0.20

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.19.md`  
> 日期：2026-08-19

---

# 1. 本轮讨论范围

本轮继续沿 PIR Search 主线，承接 v0.19 已冻结的：

- 多信号相关性判断；
- `filename` 与 Domain 精确命中同属高置信匹配；
- DisMax-like“最强证据优先、其他证据有限补强”思想；
- SQLite FTS5 / BM25 作为普通文本相关性基础方向；
- Local / Website / Remote 可以共用统一相关性思想。

本轮进一步确认：

- Search 信息当前只有两个入口：管理页面用户输入、浏览器插件自动发现；
- Normalizer 不只是清洗数据，也允许产生低可信推断，但必须和事实信息严格区分；
- Normalizer 不得把推断伪装成事实，也不得破坏原始信息；
- Search 的职责是根据规范化后的信息去不同来源“检索”；
- Search 检索结果不能直接成为最终 Candidate Group；
- Search 后必须存在 Result Evaluation / Initial Filtering（结果评估 / 初筛）阶段；
- 初筛阶段负责有效性判断、去重、相关性判断和明显无关结果剔除；
- Remote API 当前按“一次调用返回一个最相关结果”理解，不假设 API 会返回 score / rank；
- FlatNas 的 Smart Icon Match 可以作为“寻找图标流程结构”的参考实现之一；
- PIR 只借鉴 FlatNas 的整体流程思想，不照搬其固定打分、域名处理和前端实现方式。

本轮仍不冻结：

- Normalizer 低可信推断的具体字段 Schema；
- 低可信推断的具体数值置信度；
- Result Evaluation 的精确阈值；
- Candidate Group 最大数量；
- 不同远程 API 的具体接口协议；
- Website Discovery 的具体抓取实现；
- Search 任务的超时、并发数和取消协议细节。

---

# 2. Search 信息来源固定为两个入口【冻结】

当前 PIR Search 的搜索信息来源只有：

```text
① 管理页面用户输入
② 浏览器插件自动发现
```

## 2.1 管理页面

用户可能输入：

```text
github
GitHub Logo
github.com
https://github.com
```

输入信息可能非常少，也可能已经非常明确。

## 2.2 浏览器插件

插件可以在当前页面主动收集较丰富的页面事实，例如：

```text
URL
Full Host
Base Domain
Title
Description
Icon Hints
```

插件负责轻量发现和上报，不负责最终 Candidate 判断。

---

# 3. Normalizer 的职责进一步明确【冻结】

Normalizer 是 Search 之前的中间规范层。

它的职责不是“搜索”，而是：

```text
原始输入
    ↓
整理 / 解析 / 规范 / 补充结构化信息
    ↓
Normalized Search Context
```

Normalizer 可以：

- 去除无意义空白；
- 统一大小写比较形式；
- 识别输入是否像 URL / Domain / 普通关键词；
- 解析 URL；
- 提取 Full Host；
- 提取 Base Domain；
- 规范 URL；
- 整理 Title / Description / Icon Hints；
- 从信息不足的输入中产生低可信辅助推断。

Normalizer 不负责：

- 最终决定哪个 Candidate 最相关；
- 最终决定哪个搜索来源优先；
- 把低可信猜测写成确定事实；
- 删除仍可能有价值的原始信息；
- 提前完成 Candidate 排序。

---

# 4. 原始事实与推断信号必须分离【冻结】

本轮新增明确原则：

> **Normalizer 可以猜，但必须明确告诉 Search：这是推断，不是事实。**

例如用户只输入：

```text
github
```

可以确认的事实只有：

```text
raw_query = github
normalized_query = github
```

Normalizer 可以产生类似：

```text
possible_site_name = github
```

这样的辅助推断。

但它不能直接生成：

```text
domain = github.com
```

并把它当成确定事实。

因此 Search Context 概念上区分：

```text
Confirmed Signals
+
Inferred Signals
```

其中：

```text
Confirmed Signals
→ 来自用户明确输入或插件明确采集的事实

Inferred Signals
→ Normalizer 根据有限信息产生的低可信辅助判断
```

推断信号只能作为保底参考，不能获得与确定事实相同的可信度。

---

# 5. Normalizer 继续遵守“原始信息不可破坏”原则【冻结】

Normalizer 的任何规范化行为都只能：

```text
新增标准化字段
或
新增辅助字段
```

不得：

```text
覆盖原始事实
删除可能有价值的信息
改变用户输入的真实语义
```

例如：

```text
raw_host  = docs.github.com
full_host = docs.github.com
base_domain = github.com
```

可以同时存在。

不能把：

```text
docs.github.com
```

直接改写成：

```text
github.com
```

然后丢失原始 Host。

---

# 6. Search 的职责重新收口为“检索”【冻结】

Normalized Search Context 进入 Search 后，Search 的主要职责是：

> **根据当前拥有的搜索信号，去可用来源获取潜在结果。**

概念结构：

```text
Normalized Search Context
        ↓
      Search
   ┌────┼────┐
   ▼    ▼    ▼
 Local Website Remote
```

不同请求能启用的来源不同。

例如只有普通关键词：

```text
query = github
```

通常可以直接调用：

```text
Local Search
Remote API
```

如果拥有明确网页信息：

```text
url / full_host / icon_hints
```

则可以额外启用：

```text
Website Discovery
```

原则：

> **Search 负责“找到什么”，但找到的结果还不是最终 Candidate Group。**

---

# 7. Remote API 不假设存在 score / rank【修正并冻结】

v0.19 中曾讨论 Provider 可能提供：

```text
native_score
native_rank
```

本轮根据当前 Provider 设计正式修正：

> **当前 Remote API 按“一次查询返回一个最相关结果”理解，不假设 API 会返回任何 score / rank / weight。**

因此典型情况为：

```text
API A(query)
→ Result A

API B(query)
→ Result B
```

PIR 只能获得这些结果本身。

最终相关性由 PIR 根据自己已有的 Search Context 和结果可用信息重新判断。

不再把：

```text
Provider native score / rank
```

作为第一版统一 Search 的必要设计元素。

---

# 8. Search 后新增 Result Evaluation / Initial Filtering【冻结】

本轮正式补齐 Search 主链路：

```text
输入
→ Normalizer
→ Search Retrieval
→ Result Evaluation / Initial Filtering
→ Candidate Group
```

Search 不能把所有检索结果原封不动返回给 UI。

Result Evaluation / Initial Filtering 的职责包括：

```text
有效性检查
去重
相关性判断
明显无关结果剔除
基础排序 / 初筛
```

例如 Search 得到：

```text
Local
├─ github.svg
├─ github-mark.svg
└─ github-actions.svg

Remote API A
└─ GitHub.svg

Remote API B
└─ GitHub Logo.png

Website
├─ favicon.svg
└─ apple-touch-icon.png
```

这些结果需要经过统一评估后，才形成最终 Candidate Group。

---

# 9. Signal Confidence 与 Match Relevance 分离【冻结】

本轮明确区分两种不同概念。

## 9.1 Signal Confidence

表示：

> **输入给 Search 的某条信息本身有多可信。**

例如：

```text
插件明确提供 full_host
→ 高可信

用户明确输入 github.com
→ 高可信

从 github 推断可能是网站名
→ 低可信
```

## 9.2 Match Relevance

表示：

> **某个检索结果和当前搜索意图有多相关。**

例如：

```text
query = github
Candidate.name = GitHub
→ 高相关

Candidate.name = GitHub Actions
→ 有相关性但较弱

Candidate.name = GitLab
→ 很低
```

最终 Result Evaluation 会综合考虑：

```text
Signal Confidence
+
Match Relevance
```

但当前仍不冻结具体数学公式。

---

# 10. FlatNas 作为“流程结构参考实现”之一【冻结方向】

本轮查看了 FlatNas 当前 Smart Icon Match 相关实现。

值得 PIR 借鉴的是整体寻找图标流程：

```text
收集多个输入信号
        ↓
从多个来源并行寻找图标
        ↓
校验结果
        ↓
去重
        ↓
相关性判断 / 初筛
        ↓
候选结果
```

其实现中可以观察到：

- 会同时利用标题、URL 等信息生成搜索词；
- 会从图标库与 favicon 来源并行寻找结果；
- 单个来源失败不会直接破坏整个寻找过程；
- 会对候选图标进行有效性检查；
- 会做 URL 去重；
- 会在候选展示前做一定程度的匹配和排序。

PIR 将这些视为：

> **实际项目中值得借鉴的 Smart Icon Discovery 流程思想。**

---

# 11. FlatNas 不作为 PIR 的直接模板【冻结】

本轮同时明确：

> **PIR 不复制 FlatNas 的 Smart Icon Match 实现。**

不直接继承：

- 固定数值打分规则；
- 某个字段写死的固定加分；
- 某个 favicon 来源写死的固定优先分；
- 过早把 Domain 退化成单一关键词；
- 把完整 Search / Match 逻辑放在前端；
- FlatNas 自身的数据结构与 UI 工作流。

PIR 只参考其：

```text
寻找图标的整体结构
多来源发现
结果验证
去重
初筛
候选展示
```

而具体算法继续遵守 PIR 已冻结的：

```text
Normalized Search Context
+
多信号相关性判断
+
DisMax-like 思想
+
SQLite FTS5 / BM25
```

---

# 12. 当前 PIR Search 主流程【更新冻结】

```text
               搜索信息来源
          ┌─────────┴─────────┐
          ▼                   ▼
      管理页面输入         浏览器插件发现
          │                   │
          └─────────┬─────────┘
                    ▼
              Search Normalizer
                    │
          ┌─────────┴─────────┐
          ▼                   ▼
   Confirmed Signals    Inferred Signals
          │              （低可信辅助）
          └─────────┬─────────┘
                    ▼
          Normalized Search Context
                    │
                    ▼
                 Search
        ┌───────────┼───────────┐
        ▼           ▼           ▼
      Local       Website      Remote
        │           │           │
        └───────────┼───────────┘
                    ▼
        Result Evaluation
        / Initial Filtering
                    │
          ┌─────────┼─────────┐
          ▼         ▼         ▼
        校验       去重     相关性判断
                    │
                    ▼
             Candidate Group
                    │
           ┌────────┴────────┐
           ▼                 ▼
        管理页面          浏览器插件
```

---

# 13. 本轮最终冻结结论

## 输入来源

```text
管理页面用户输入
+
浏览器插件自动发现
```

是当前 PIR Search 的两个正式搜索信息入口。

## Normalizer

负责：

```text
规范事实
+
保留原始信息
+
产生可选低可信推断
```

但：

```text
推断 ≠ 事实
```

## Search

负责：

```text
根据规范化 Search Context
去各来源检索可能结果
```

## Result Evaluation

负责：

```text
校验
去重
相关性判断
初筛
```

之后才生成 Candidate Group。

## Remote API

当前假设：

```text
一次查询
→ 返回一个最相关结果
```

不假设存在：

```text
score
rank
weight
```

## FlatNas

定位为：

> **寻找图标流程结构的参考实现之一。**

借鉴整体思路，不照搬算法与实现。

---

# 14. 下一阶段建议

当前 Search 主链路已经基本成型：

```text
输入
→ Normalizer
→ Retrieval
→ Evaluation
→ Candidate
```

下一步建议正式细化：

> **Result Evaluation / Initial Filtering 到底应该做哪些“硬过滤”和哪些“软判断”。**

重点讨论：

- 什么结果属于无条件剔除；
- 图标 URL 无效如何处理；
- 相同资源如何去重；
- Local / Website / Remote 之间如何判断重复；
- 相关性低到什么程度可以直接不返回；
- 初筛只负责过滤，还是同时完成最终 Candidate 排序；
- 每个来源最多保留多少结果；
- 单个来源失败是否完全不影响其他来源。

目标仍然是：

> **先保证返回给用户的是“有效且大致相关”的 Candidate，再去考虑更精细的排序体验。**
