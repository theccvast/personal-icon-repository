# Personal Icon Repository 2.0 决策记录 v0.21

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.20.md`  
> 日期：2026-08-19

---

# 1. 本轮讨论范围

本轮继续沿 PIR Search 主线，对 v0.20 中的 Result Evaluation / Initial Filtering 进一步收口。

本轮重点不是继续增加搜索算法复杂度，而是明确：

- Search 当前到底能从哪些入口获得信息；
- Normalizer 的规范化职责如何保持简单；
- 各个搜索来源现实中到底具备多少检索能力；
- Hard Filter 的作用范围必须限定在单一来源内部；
- 不同来源不能因为结果高度相似而被跨来源硬去重或合并；
- Local / Git Repository / Remote API / Website Discovery 不要求拥有相同复杂度；
- 各来源先按自身能力检索，再由各自过滤器处理，最后才进入统一 Soft Evaluation；
- 当前第三方远程仓库仅考虑 Git Repository，不提前为其他远程仓库类型设计规则；
- 当前 Search 的整体目标是保持轻量、明确、可解释，不提前构建大型通用搜索平台。

---

# 2. PIR Search 当前完整主链路【冻结】

当前 Search 主流程正式收口为：

```text
搜索信息来源
    │
    ├─ 管理页面用户输入
    └─ 浏览器插件自动发现
            │
            ▼
      Search Normalizer
            │
            ▼
Normalized Search Context
            │
            ▼
          Search
    ┌───────┼────────┬─────────┐
    ▼       ▼        ▼         ▼
  Local    Git     Remote    Website
 Search   Search     API     Discovery
    │       │        │         │
    ▼       ▼        ▼         ▼
Local     Git      API       Website
Filter   Filter  Validation   Filter
    │       │        │         │
    └───────┴────────┴─────────┘
            │
            ▼
      Soft Evaluation
            │
            ▼
       Candidate Group
            │
            ▼
          用户选择
```

核心原则：

> **先明确能拿到什么信息，再规范化；各来源按自身能力检索；各来源只处理自己的结果；最后统一软判断，再返回 Candidate Group。**

---

# 3. Search 信息来源仍然只有两个正式入口【延续冻结】

当前 PIR Search 不继续扩展输入入口。

正式来源只有：

```text
1. 管理页面用户输入
2. 浏览器插件自动发现
```

## 3.1 管理页面

用户可能输入：

```text
github
GitHub Logo
github.com
https://github.com
```

信息量可能非常少，也可能已经高度明确。

## 3.2 浏览器插件

插件可以主动提供：

```text
URL
Full Host
Base Domain
Title
Description
Icon Hints
```

插件负责轻量发现，不负责最终搜索判断。

---

# 4. Normalizer 仍然只负责规范化，不负责搜索【延续冻结】

Normalizer 的定位继续保持：

> **把用户或插件提供的信息整理成 Search 可以直接使用的结构化信息。**

它可以：

- 清理格式；
- 统一比较形式；
- 解析 URL；
- 保留 Full Host；
- 派生 Base Domain；
- 整理 Title / Description / Icon Hints；
- 对信息不足的输入产生低可信辅助推断。

但必须继续遵守：

```text
原始信息不可被覆盖
原始信息不可被丢弃
推断不能伪装成事实
```

Normalizer 的工作结束后，Search 收到的应该已经是相对干净、结构化、可判断的信息，而不是一团未经处理的原始输入。

---

# 5. Hard Filter 的边界限定在单一来源内部【冻结】

本轮正式确认：

> **Hard Filter 只能处理单一来源内部的结果。**

禁止：

```text
Local + Git + API + Website
        ↓
统一硬去重 / 硬合并
```

原因：

不同来源即使：

- 名称完全相同；
- URL 高度相关；
- 内容可能相同；
- 视觉上高度一致；

也不能由 PIR 在硬处理阶段直接判断：

> “它们就是同一个候选，只保留其中一个。”

例如：

```text
Local      → github.svg
Git Repo   → github.svg
Remote API → github.svg
Website    → favicon.svg
```

这些都可能是高可信结果。

PIR 无法在确定性规则阶段替用户裁决“哪个才应该留下”。

因此冻结：

> **跨来源只比较，不裁决；同来源才允许确定性过滤或去重。**

---

# 6. Cross-source 阶段只允许 Soft Evaluation【冻结】

各来源完成自己的检索与内部处理后，结果统一进入：

```text
Soft Evaluation
```

这一阶段可以：

- 判断相关性；
- 调整排序；
- 剔除明显弱相关结果；
- 根据多信号判断可信程度；
- 将高度相关结果放得更靠前；
- 未来如有必要，对相似候选进行展示层分组。

但不能：

- 因不同来源内容相似就直接合并；
- 因不同来源名称相同就删除其中一个；
- 自动决定某个来源“更官方”；
- 把不同来源 Candidate 变成同一个 Candidate。

Candidate Group 的意义之一，就是：

> **软件负责找到、清理和排序，最终选哪个仍交给用户。**

---

# 7. 各来源不要求拥有相同检索能力【冻结】

本轮进一步收缩统一 Search 的含义。

统一 Search 统一的是：

```text
输入模型
规范化入口
最终软判断
Candidate 输出
```

不统一的是：

```text
每个来源具体怎么搜
每个来源能使用多少信息
每个来源需要多强的过滤
```

原则：

> **每个来源只发挥它现实中天然具备的最小能力。**

不为了所谓“统一”强迫所有来源支持：

- Domain；
- Title；
- Description；
- Source URL；
- 模糊匹配；
- 复杂 Hard Filter；
- 完整对象信息。

---

# 8. Local Search：信息最多，过滤最宽松【冻结方向】

Local Icon Object 是当前信息最丰富、可信程度最高的来源。

Local Search 可以根据现有信息利用：

```text
filename
source_url
已规范化的 query / title / domain 等 Search Signal
```

进行较丰富的相关性判断。

但 Local Hard Filter 应保持宽松。

当前只处理非常确定的不可用情况，例如：

```text
status 不可用
file_status 不可用
处于 Trash
文件明确不存在
```

不在 Local Hard Filter 阶段因为：

- 名称不够像；
- Domain 不够接近；
- 多个本地图标高度相似；

就提前删除结果。

这些交给后面的 Soft Evaluation。

冻结原则：

> **Local Filter 主要保证“对象可用”，而不是替用户提前选图标。**

---

# 9. 第三方远程仓库当前只考虑 Git Repository【冻结】

当前 2.0 不设计多种远程仓库协议。

第三方远程仓库暂时仅指：

```text
Git Repository
```

未来如果真正引入：

- 阿里等公开图标库；
- 大厂图标平台；
- 其他结构化图库；
- 其他远程来源类型；

再根据该来源实际提供的数据结构单独设计 Adapter / Filter。

当前不提前建设通用大型远程图库框架。

---

# 10. Git Repository Search 只依赖现实可取得的信息【冻结方向】

当前 Git Repository 在 Search 阶段能稳定利用的信息非常有限。

第一版主要检索依据就是：

```text
文件名
```

例如：

```text
query = github

Git Repository:
brands/github.svg
brands/github-mark.svg
services/github-actions.svg
```

Git Search 主要根据文件名获得原始结果。

当前不要求 Git Search 具备：

- Domain 搜索；
- Title 搜索；
- Description 搜索；
- 站点语义识别；
- Logo 官方性识别；
- 复杂图像内容判断。

相对路径未来如果实际证明有帮助，可以作为弱辅助信号增加；第一版不把它设为核心依赖。

冻结原则：

> **先看 Git Search 实际能拿到什么，再决定能做什么，不凭空设计复杂检索能力。**

---

# 11. Git Filter 保持最小确定性处理【冻结方向】

由于 Git 来源信息少，Git Filter 也不应发展成复杂“图标识别器”。

当前只考虑可以明确判断的内容，例如：

```text
不支持的文件格式
明显不是候选图标资源的文件类型
同一 Git 来源内部完全重复的同一结果
明确无效的资源
```

不在 Git Filter 阶段判断：

- 哪个图标更官方；
- 哪个 Logo 视觉上更像目标；
- SVG 一定优于 PNG；
- 某个名称在语义上是否真正属于目标网站；
- 与其他来源结果是否重复。

这些不是当前 Git 来源能可靠确定的事情。

---

# 12. Remote API：只有 Result / No Result【冻结】

当前 Remote API 的正式行为模型继续保持：

```text
输入 Query
    ↓
Remote API
    ↓
一个结果
或
无结果
```

不假设：

```text
多结果列表
score
rank
weight
```

因此 Remote API 不存在真正意义上的“结果集 Hard Filter”。

它最多只需要：

```text
Response Validation
```

即判断：

```text
有合法结果
→ 交给 Soft Evaluation

无结果
→ No Result

请求失败 / 返回无效数据
→ Source Failed
```

除此之外不增加额外过滤层。

---

# 13. Website Discovery 保持来源自身处理【冻结方向】

Website Discovery 的前提是当前 Search Context 中已经拥有足够明确的网页信息，例如：

```text
URL
Full Host
Icon Hints
```

插件场景通常天然具备这些信息。

管理页面如果用户明确输入 URL / Domain，也可以形成相应网页信息。

Website Discovery 只处理自己发现的网页图标结果，并在自身来源内部进行必要的有效性检查。

不与 Local / Git / Remote API 做跨来源硬去重。

Website Discovery 的具体抓取规则、优先级和实现方式继续留待后续专题，不在本轮展开。

---

# 14. Hard Filter 与 Soft Evaluation 的职责正式区分【冻结】

本轮最终形成一个简单定义：

## Hard Filter

回答：

> **这个来源自己的结果，有没有资格进入统一判断？**

特点：

- Source-local；
- 确定性；
- 不跨来源；
- 不做复杂语义判断。

## Soft Evaluation

回答：

> **这些来自不同来源的有效结果，哪些更像用户真正想找的？**

特点：

- Cross-source；
- 使用多种 Search Signal；
- 做相关性判断；
- 做排序和初筛；
- 不替用户做最终来源裁决。

可简化为：

```text
Hard Filter
= 有没有资格参加

Soft Evaluation
= 参加以后有多相关
```

---

# 15. 当前各来源的最小职责【冻结】

| 来源 | 主要可用信息 | 当前检索方式 | 来源内处理 |
|---|---|---|---|
| Local | filename、source_url、Local Object 信息 | 多信号本地匹配 | 宽松可用性过滤 |
| Git Repository | 主要是 filename | 文件名搜索 | 最小确定性过滤 |
| Remote API | API 自身返回值 | Query → Result / No Result | Response Validation |
| Website Discovery | URL、Host、Icon Hints 等页面事实 | 网页图标发现 | Website 自身有效性处理 |

这张表仅描述当前 2.0 能力，不代表未来所有来源都必须遵守同样结构。

---

# 16. 复杂来源能力延后设计【冻结】

未来如果真正增加某个更丰富的公开图标来源，并且它能提供：

```text
名称
中文名
分类
标签
品牌
关键词
Domain
更多 Metadata
```

则届时可以为该 Source Adapter 增加：

- 更丰富的搜索；
- 更精细的过滤；
- 更多 Relevance Signal。

但这些能力属于：

> **具体来源的增强能力。**

不能提前变成整个 PIR Search 2.0 的基础复杂度。

---

# 17. 本轮最终冻结原则

## Search 主流程

```text
用户 / 插件
→ Normalizer
→ Search
→ 各来源自身检索
→ 各来源自身过滤
→ Soft Evaluation
→ Candidate Group
→ 用户选择
```

## 来源隔离

```text
Hard Filter 不跨来源
```

## 搜索能力

```text
来源有什么信息
就使用什么信息
```

而不是：

```text
为了统一 Search
强迫所有来源支持同等能力
```

## 当前复杂度控制

```text
Local       → 信息丰富，适度利用
Git         → 文件名搜索为主
Remote API  → Result / No Result
Website     → 利用已有网页事实
```

## 跨来源阶段

统一只进入：

```text
Soft Evaluation
```

由其根据现有搜索信号进行相关性判断和初筛，再生成 Candidate Group。

---

# 18. 下一阶段建议

当前 Search 主骨架、来源职责和过滤边界已经基本清楚。

下一阶段不建议继续扩张 Hard Filter。

更适合继续讨论：

> **Soft Evaluation 的“最小输出规则”与 Candidate Group 的结果组织方式。**

重点只需要确认：

- 明显低相关结果是否直接不返回；
- 每个来源是否需要保留至少一个有效结果；
- Candidate Group 是否按统一相关性排序，还是同时保留来源分组信息；
- 相似但不同来源的 Candidate 如何在 UI 中表达；
- 返回数量是否需要一个简单上限。

仍然坚持：

> **只解决第一版真实需要的问题，不继续为未来未知来源增加复杂度。**
