# Personal Icon Repository 2.0 决策记录 v0.22

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.21.md`  
> 日期：2026-08-19

---

# 1. 本轮讨论范围

本轮继续沿 PIR Search 主线，对 v0.21 之后的 **Soft Evaluation 与 Candidate 返回阶段**进行收口。

本轮重点不是增加新的搜索算法，而是明确：

- Soft Evaluation 不应被设计成超级精确的评分器；
- Soft Evaluation 的判断深度应随当前 Search Context 的实际信息量变化；
- 普通管理页搜索、插件搜索、高级搜索可以使用同一套流程，但拥有不同的信息量；
- 信息不足时只做轻量相关性判断，不为了排序而猜测不存在的信息；
- Candidate Group 不需要强制凑固定数量；
- 外部 Candidate 返回前，可以基于数据库进行轻量的保存预检查；
- 命名冲突的提前提示只服务于 UI，不属于 Search 相关性判断；
- 是否真正重名必须以数据库查询结果和最终保存时的数据库约束为准。

---

# 2. Soft Evaluation 的正式定位【冻结】

Soft Evaluation 不再定义为：

> 一个必须对所有 Candidate 做精确评分、精确排名的全局评分器。

正式定位调整为：

> **根据当前实际拥有的可靠信息，对各来源过滤后的结果进行与信息量相匹配的轻量相关性判断。**

它主要负责：

```text
各来源有效结果
        ↓
Soft Evaluation
        ↓
明显无关 → 剔除
有关联   → 保留
能够判断高低 → 做相对排序
判断依据不足 → 保守保留
        ↓
Candidate Group
```

Soft Evaluation 的目标是：

> **尽可能把更可能符合用户意图的结果放在前面，而不是证明某一个结果一定比另一个结果更正确。**

---

# 3. Soft Evaluation 的判断能力随信息量变化【冻结】

当前 Search 的输入信息量并不固定。

因此 Soft Evaluation 也不要求每次执行相同复杂度的判断。

## 3.1 普通管理页搜索

例如用户只输入：

```text
github
```

Normalizer 最终可能主要只有：

```text
query = github
```

此时可用信息很少。

Soft Evaluation 只需要做轻量判断，例如：

```text
名称精确或高度匹配
    >
明显包含 / 强相关
    >
弱相关
    >
明显无关
```

不要求强行做：

- Domain 交叉验证；
- Website 身份判断；
- 多字段精确评分；
- 复杂来源可信度推断。

## 3.2 浏览器插件搜索

插件可能提供：

```text
URL
Full Host
Base Domain
Title
Description
Icon Hints
```

此时 Search Context 信息明显更丰富。

Soft Evaluation 可以自然增加判断依据，例如：

```text
Candidate 名称是否与 Title 一致
Candidate source_url 是否与当前 Host / Domain 对应
网页直接发现的 icon_hints 是否形成额外证据
多个独立信号是否共同指向同一结果
```

此时可以做更充分的多信号交叉判断。

## 3.3 高级搜索

未来高级搜索允许用户主动提供更规范的信息时，也沿用同一机制。

用户提供的信息越完整，Soft Evaluation 可使用的可靠信号越多。

因此冻结：

> **普通搜索、插件搜索、高级搜索不需要三套 Soft Evaluation；它们使用同一逻辑，只是当前可用信息量不同。**

---

# 4. 信息不足时保持保守【冻结】

当当前 Search Context 只有很少信息时，PIR 不为了制造“精确排序”而主动猜测。

原则：

```text
有可靠证据
→ 可以判断

证据较少
→ 只做轻量判断

证据不足
→ 保守保留，不强行裁决
```

例如：

```text
Local      → GitHub
Git        → github.svg
Remote API → GitHub
```

如果当前只有：

```text
query = github
```

三者都明显相关，则可以全部返回。

PIR 不要求一定判断：

```text
Local 一定比 Git 更正确
API 一定比 Local 更官方
```

Candidate Group 本身就允许多个合理结果同时存在。

---

# 5. Soft Evaluation 不要求固定打分模型【冻结】

Soft Evaluation 内部未来可以按实际实现需要使用：

- 普通字符串匹配；
- SQLite FTS5 / BM25；
- DisMax-like 多信号融合思路；
- RapidFuzz 等模糊匹配；
- 其他轻量相关性算法。

但这些属于：

> **可选工具，而不是每次 Search 都必须完整运行的固定流水线。**

当前不冻结：

```text
固定权重
固定百分比分数
永久字段优先级
复杂统一评分公式
```

如果内部实现产生临时 relevance score，它只用于本次 Search 运行。

不进入：

- Icon Object；
- Candidate 持久化数据；
- SQLite 正式业务字段；
- 用户必须理解的 UI 信息。

---

# 6. Candidate Group 不强制固定数量【冻结】

Candidate Group 的数量由：

```text
实际找到的结果
+
来源内部有效性过滤
+
Soft Evaluation 判断
```

共同决定。

不要求：

```text
必须返回 5 个
必须返回 10 个
必须凑满固定配额
```

例如只有 3 个结果明显合理：

```text
Local GitHub
Git Repository GitHub
Remote API GitHub
```

则直接返回 3 个。

不为了填满候选数量主动加入大量弱相关结果。

冻结原则：

> **Candidate 数量服从实际搜索质量，不服从固定配额。**

---

# 7. 跨来源仍然不做硬合并【延续冻结】

Soft Evaluation 可以比较来自不同来源的结果，但不能因为：

- 名称相同；
- URL 相似；
- 内容可能相同；
- 图标视觉高度相似；

就把不同来源 Candidate 合并成一个对象。

例如：

```text
Local      → github.svg
Git        → github.svg
Remote API → GitHub.svg
Website    → favicon.svg
```

Soft Evaluation 可以把它们都判断为高度相关。

但仍然保持：

```text
4 个独立 Candidate
```

而不是：

```text
合并成 1 个 GitHub Candidate
```

最终选择权继续留给用户。

---

# 8. 保存命名冲突不属于 Soft Evaluation【冻结】

本轮明确：

> **“Candidate 是否与搜索目标相关”和“Candidate 保存时是否会发生 filename 冲突”是两件不同的事情。**

Soft Evaluation 回答：

> 这个结果值不值得给用户看？

保存预检查回答：

> 如果用户选择这个外部 Candidate，目前保存时是否已经存在可预见的名称冲突？

二者不得混在一起。

命名冲突：

- 不参与搜索相关性评分；
- 不决定 Candidate 是否保留；
- 不用于跨来源去重；
- 不改变 Candidate 的来源身份。

---

# 9. Candidate 返回前允许进行轻量 Save Preflight【冻结方向】

对于：

```text
type = external
```

的 Candidate，在返回前端展示前，可以进行一次轻量的保存预检查。

基本思路：

```text
External Candidate
        ↓
取得 suggested filename
        ↓
按照正式 filename 规范化规则整理
        ↓
查询 SQLite 当前 icon.filename
        ↓
存在冲突 / 当前未发现冲突
        ↓
作为 UI 展示提示返回
```

这里的判断必须：

> **直接以数据库查询结果为依据。**

不能根据：

```text
Candidate Group 里面有没有 Local Candidate
```

来猜测是否重名。

“存在 Local Candidate 时往往更容易出现重名”只能作为现象说明，不是正式判断规则。

---

# 10. Local Candidate 不需要进行新增命名冲突检查【冻结方向】

Local Candidate 本身已经指向正式存在的 Icon Object。

因此：

```text
type = local
```

并不是：

> 准备新建一个同名图标。

而是：

> 直接引用已有本地图标。

所以 Candidate 返回阶段的保存命名预检查，主要针对：

```text
type = external
```

即可。

---

# 11. 前端可以提前展示“保存时需要重命名”【冻结方向】

如果数据库预检查明确发现：

```text
suggested filename
```

已经被当前 Local Icon Object 占用，则 Candidate 返回给 UI 时可以携带一个轻量状态。

字段名称暂不冻结。

概念上只需要表达：

```text
当前建议文件名存在冲突
```

UI 即可在用户真正保存之前提前提示，例如：

```text
名称已被占用
保存时需要修改名称
```

这样用户在选择 Candidate 时就能预先知道保存影响，而不是点击最终保存以后才第一次发现问题。

该状态：

- 临时产生；
- 不持久化；
- 不参与 Soft Evaluation；
- 不属于 Icon Object 正式字段；
- 仅用于 Candidate 展示和保存前体验优化。

---

# 12. Save Preflight 不是最终保存保证【冻结】

Candidate 返回时查询数据库，只代表：

> **当前这个时间点是否发现 filename 冲突。**

它不能：

- 预占文件名；
- 锁定文件名；
- 保证用户稍后保存时仍然没有冲突。

因为 Search 与 Save 之间可能存在时间差。

因此正式保存时仍必须重新执行：

```text
filename normalization
        ↓
业务层冲突处理
        ↓
SQLite UNIQUE(filename) 最终约束
```

冻结：

> **Candidate Save Preflight 服务于 UX；正式 Save Validation 和数据库约束服务于数据正确性。**

前者不能替代后者。

---

# 13. 当前 Candidate 返回阶段的完整结构【冻结方向】

当前主流程进一步整理为：

```text
Search Information
        ↓
Normalizer
        ↓
Normalized Search Context
        ↓
各 Source 按自身能力检索
        ↓
各 Source 自己过滤自己的结果
        ↓
Soft Evaluation
├─ 根据信息量决定判断深度
├─ 剔除明显无关结果
└─ 做必要的相对排序
        ↓
Candidate Results
        ↓
Save Preflight
└─ External Candidate 查询当前 filename 冲突
        ↓
Candidate Group
        ↓
前端展示
        ↓
用户选择
        ↓
正式 Save / Create Icon
        ↓
最终 filename 冲突检查
```

其中 Save Preflight 是轻量展示增强，不改变 Search 主逻辑。

---

# 14. 当前 Search 复杂度继续保持收缩【冻结】

本轮再次确认：

PIR 2.0 Search 当前不需要：

- 超级精确的统一评分器；
- 为所有来源建立统一复杂评分规则；
- 固定权重模型；
- 跨来源硬去重；
- 自动判断哪个来源最官方；
- 固定 Candidate 数量；
- Search 阶段预占 filename；
- 为未来未知来源提前建立大型通用框架。

当前目标仍然是：

> **利用实际拥有的信息做足够可靠的判断，而不是追求理论上的搜索系统完整度。**

---

# 15. 本轮最终冻结结论

本轮最终形成以下核心结论：

> **PIR Soft Evaluation 是一个随 Search Context 信息量变化而调整判断深度的轻量相关性判断层，而不是超级精确的评分器。**

> **信息丰富时可以使用更多信号进行交叉判断；信息不足时只进行基本相关性判断，并保持保守。**

> **Candidate Group 不要求固定数量，也不跨来源硬合并。**

> **外部 Candidate 返回前允许基于当前数据库状态进行轻量保存预检查，用于提前告诉 UI 当前建议 filename 是否已存在冲突。**

> **命名冲突必须以数据库查询结果为依据，不能根据 Candidate Group 中是否出现 Local Candidate 进行推断。**

> **保存预检查只服务于 UI 体验；正式保存时仍必须重新执行 filename 冲突验证，并由 SQLite UNIQUE 约束作为最终保障。**

---

# 16. 后续讨论入口

经过 v0.21 与 v0.22，PIR Search 主流程已经基本收口。

后续可以继续讨论：

```text
Candidate Group 的最小返回结构
        ↓
管理页面 / 浏览器插件如何消费 Candidate
        ↓
用户选择 External Candidate 后的 Save / Create Icon 流程
```

后续讨论继续遵守：

> **只解决当前真实需要，不为了未来可能存在的复杂场景提前扩张模型。**
