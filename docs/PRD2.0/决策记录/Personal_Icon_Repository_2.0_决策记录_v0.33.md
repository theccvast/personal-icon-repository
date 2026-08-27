# Personal Icon Repository 2.0 决策记录 v0.33

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.32.md`  
> 日期：2026-08-20

---

# 1. 本轮讨论范围

本轮继续收口 PIR Search 主线，重点包括：

- Advanced Search 第一版字段与入口；
- 普通搜索与高级搜索的 UI 切换；
- Local Search 与多个 Remote Source 的调度方式；
- Search 是否并行；
- 是否需要等待所有来源；
- 是否限制单个来源返回的原始结果数量；
- Raw Result、Candidate、Candidate Group 三者边界；
- Hard Filter 与 Soft Evaluation 的处理顺序；
- Candidate Group 的数量是否由搜索层主动截断；
- Browser Extension 场景下结果如何排序；
- Source 查询超时如何处理；
- 单个 Source 超时是否需要告知用户；
- Search 整体失败与 Source 局部失败的区别。

本轮不讨论：

- 精确超时时间参数；
- 并发线程 / async 实现细节；
- Hard Filter 的完整规则表；
- Soft Evaluation 的固定评分模型；
- Candidate UI 的具体分页尺寸；
- Source 级日志表结构。

---

# 2. Advanced Search 第一版保持极简【冻结】

Advanced Search 第一版直接使用已经冻结的核心标准输入字段：

```text
name
domain
keywords
description
```

不额外引入复杂高级条件。

用户填写哪些字段：

```text
就使用哪些字段
```

未填写字段：

```text
不参与 Search
不参与 Soft Evaluation
```

Advanced Search 不要求用户把全部字段填满。

---

# 3. Advanced Search 本质上只是“用户主动结构化输入”【冻结】

普通搜索：

```text
raw_input
↓
Normalizer
↓
Canonical Search Input
```

高级搜索：

```text
用户直接填写标准字段
↓
Canonical Search Input
```

因此：

> **Advanced Search 不建立第二套 Search Engine。**

它只是绕过一部分 Normalizer 猜测过程，让用户自己明确：

```text
什么是 name
什么是 domain
什么是 keywords
什么是 description
```

后续仍然进入同一套：

```text
PIR Search
↓
Hard Filter
↓
Soft Evaluation
↓
Candidate Group
```

---

# 4. 普通搜索与高级搜索共用同一页面【冻结】

第一版 UI 不建立：

```text
普通搜索页
高级搜索页
```

两套独立页面。

普通搜索栏保持主入口。

高级搜索入口放置在：

```text
搜索按钮左侧
```

示意：

```text
[ 搜索输入框                      ] [高级] [搜索]
```

点击：

```text
高级
```

后展开高级表单。

再次点击可以收起。

原则：

> **Advanced Search 是普通 Search 的展开能力，不是另一套产品流程。**

---

# 5. PIR Search 对 Local 与各 Remote Source 采用并行调度【冻结】

一次 Search 可能同时查询：

```text
Local Search
HD Icons
Dashboard Icons
其他 Git Source
Remote API
其他 enabled Source
```

这些来源彼此不依赖。

因此：

> **Search 不应按来源串行等待。**

应采用并行调度思路：

```text
Canonical Search Input
↓
并行发起：
├─ Local Search
├─ Source A
├─ Source B
├─ Source C
└─ ...
```

谁先完成不影响其他来源继续工作。

---

# 6. Search 必须有整体等待时限【冻结】

PIR Search 不允许因为某一个远端来源长时间无响应而无限等待。

一次 Search 应存在：

```text
大致的整体 Search Deadline
```

达到时限后：

```text
不再继续等待尚未完成的来源
```

而是：

```text
使用当前已经取得的结果继续处理
```

原则：

> **Search 以“及时给用户可用结果”为优先，不追求等待所有来源百分之百完成。**

本轮只冻结：

```text
必须存在合理时限
```

不冻结具体秒数。

---

# 7. 到达 Deadline 后采用“有多少用多少”【冻结】

例如：

```text
Local              已完成
HD Icons           已完成
Dashboard Icons    仍未返回
Remote API         已完成
```

达到 Search Deadline 后：

```text
停止等待 Dashboard Icons
↓
使用其他已返回来源结果
↓
继续 Hard Filter
↓
Soft Evaluation
↓
Candidate Group
```

不因为单个来源未完成而让整个 Search 失败。

---

# 8. 单个 Source 不设置业务意义上的原始结果数量上限【冻结】

如果某个 Source 对一次查询实际命中：

```text
几十
几百
甚至更多
```

原始结果，Search 层不应为了“Candidate Group 看起来不要太多”而提前武断截断。

例如不采用：

```text
每个 Source 最多取 10 个
```

这类业务规则。

原因：

在 Hard Filter 与 Soft Evaluation 之前，PIR 还不能确定：

```text
第 11 个是否比前 10 个更合适
```

因此：

> **Source Search 负责尽可能完整地返回当前查询命中的 Raw Result。**

如果未来需要纯技术性的安全上限：

```text
属于性能保护
```

而不是当前 Search 业务规则。

---

# 9. Raw Result 不等于 Candidate【冻结】

来源搜索返回的结果第一阶段只是：

```text
Raw Result
```

例如 Git Source 可能返回：

```text
github.svg
github-light.svg
github-dark.svg
github-actions.svg
github-desktop.svg
...
```

这些不能直接全部视为最终 Candidate。

正确流程：

```text
Raw Results
↓
Hard Filter
↓
Soft Evaluation
↓
通过后的结果
↓
Candidate Group
```

原则：

> **Candidate Group 是 Search 处理后的结果集合，不是各来源原始命中结果的简单拼接。**

---

# 10. Hard Filter 先处理确定性排除【冻结】

Raw Result 首先进入 Hard Filter。

Hard Filter 负责处理：

```text
确定不能用
确定不符合
确定不是目标资源
```

的结果。

例如方向上包括：

```text
不支持的资源格式
不在 Source 允许搜索范围
明显无效的资源定位
明显不符合确定性输入条件
其他可以确定排除的情况
```

Hard Filter 不负责复杂相关性判断。

原则：

> **确定不能用的先去掉，不把明显无效结果交给 Soft Evaluation。**

---

# 11. Soft Evaluation 再处理相关性【冻结】

通过 Hard Filter 后的结果进入 Soft Evaluation。

Soft Evaluation 按 v0.32 已冻结原则：

```text
看 Search Input 有多少可靠信息
+
看 Candidate 有多少可比较信息
```

决定能做多少判断。

它负责：

```text
明显更相关
→ 靠前

明显不相关
→ 不进入最终 Candidate Group / 降低优先级

无法判断
→ 保留
```

仍然不建立固定分值评分器。

---

# 12. Candidate Group 只接收通过判断的合理候选【冻结】

如果一个来源返回：

```text
500 个 Raw Result
```

不代表：

```text
Candidate Group = 500
```

而是：

```text
500 Raw Results
↓
Hard Filter
↓
Soft Evaluation
↓
只保留合理结果
↓
Candidate Group
```

如果最后确实仍有大量结果都合理：

```text
可以全部保留
```

Search 层不为了 UI 好看而主动丢弃合理 Candidate。

---

# 13. Candidate Group 数量与 UI 展示数量分离【冻结】

Search 层负责：

```text
保留合理 Candidate
```

UI 层负责：

```text
先展示哪些
如何排序
是否折叠
是否继续展开
```

不能反过来因为：

```text
插件一次只想先显示少量图标
```

就要求 Search 层：

```text
只保留前 N 个 Candidate
```

原则：

> **Search 正确性与 UI 展示密度分离。**

---

# 14. Browser Extension 场景应充分利用高信息输入进行排序【冻结】

Browser Extension 通常能够提供较丰富的：

```text
name
domain
keywords
description
其他网页上下文
```

因此在插件场景中：

> **Soft Evaluation 可以基于更丰富的输入信息，对合理 Candidate 做更明确的相关性排序。**

例如：

```text
当前页面 = github.com
```

Candidate：

```text
GitHub
GitHub Actions
GitHub Desktop
GitHub Copilot
```

都可能相关。

但：

```text
GitHub 主图标
```

应自然排在更具体的子产品之前。

原则：

> **插件不是把几百个 Raw Result 原样塞给用户，而是先经过 Search 判断，再按当前网页上下文优先展示。**

---

# 15. 排序不等于截断【冻结】

即使 Soft Evaluation 能明确排序：

```text
更相关
较相关
弱相关
```

也不代表 Search 层只保留：

```text
前 5 个
前 10 个
```

如果后续结果仍然合理：

```text
继续保留
```

UI 可以优先展示最相关部分，再允许查看更多。

---

# 16. Source 局部超时采用静默降级【冻结】

单个 Source：

```text
timeout
connection failed
temporary unavailable
```

不应直接转化为普通 Search UI 中的用户提示。

原因：

用户真正需要的是：

> **当前能找到哪些图标。**

而不是：

```text
哪个 Source 超时
哪个 Source HTTP 500
哪个 Source DNS 失败
```

因此：

> **Source 级失败属于内部执行细节，正常 Search 对用户静默处理。**

---

# 17. Source 超时不显示“结果可能不完整”【冻结】

例如：

```text
Local              No Result
HD Icons           No Result
Dashboard Icons    timeout
Remote API         No Result
```

最终没有 Candidate。

普通 UI 直接显示：

```text
未找到合适的图标
```

不需要显示：

```text
Dashboard Icons 查询超时
```

也不需要显示：

```text
部分来源失败，结果可能不完整
```

原则：

> **Search UI 面向“结果”，不面向“来源执行报告”。**

---

# 18. Source 级错误保留在内部日志 / 诊断层【冻结】

“用户不看到 Source 超时”不等于：

```text
系统完全不记录
```

内部仍然可以记录：

```text
source
search request / trace
result = timeout / failed
duration
error detail
```

用途：

```text
开发调试
长期异常排查
Source 健康诊断
必要时进入更高层系统问题处理
```

但这些默认不进入：

```text
正常 Search UI
Candidate Group
Browser Extension 普通结果区域
```

---

# 19. Search UI 不展示逐来源执行状态【冻结】

普通 Search 不需要展示：

```text
Local：成功
HD Icons：成功
Dashboard Icons：超时
API A：失败
```

这类来源级状态面板。

PIR Search 面向用户的输出主要是：

```text
Candidate Group
或
No Result
```

---

# 20. 只有 PIR Search 整体无法执行时才显示用户级错误【冻结】

需要区分：

## Source 局部失败

例如：

```text
1 个 Source 超时
其他来源正常
```

处理：

```text
静默忽略
继续返回结果
```

## PIR Search 整体失败

例如：

```text
Search 服务自身异常
核心查询流程无法执行
无法形成任何正常 Search 结果
```

这种情况才显示通用用户级错误，例如：

```text
搜索暂时无法完成，请稍后重试。
```

仍然不向普通用户展示底层技术细节。

---

# 21. Search 主调度流程当前冻结模型

第一版可简化为：

```text
Search Input
↓
Canonical Search Input
↓
并行查询：
├─ Local Search
└─ Enabled Sources
↓
统一 Search Deadline
↓
到时间：
不再等待未完成 Source
↓
汇总当前 Raw Results
↓
Hard Filter
↓
Soft Evaluation
↓
形成 Candidate Group
↓
按相关性排序
↓
Management UI / Browser Extension 展示
```

其中：

```text
Source timeout / failure
→ 内部记录
→ 不打断 Search
→ 不进入普通 UI
```

---

# 22. 本轮最终冻结结论

本轮正式形成以下结论：

> **Advanced Search 第一版只使用 name、domain、keywords、description 四个核心标准字段。**

> **用户填哪些字段就使用哪些字段，未填字段不参与 Search。**

> **高级搜索入口位于搜索按钮左侧，以展开表单方式存在，不建立独立 Search 页面。**

> **普通搜索与高级搜索最终统一进入同一 Canonical Search Input 与同一 Search 主流程。**

> **Local Search 与各 enabled Remote Source 并行执行，不按来源串行等待。**

> **一次 Search 必须存在合理的整体 Deadline，不能因为单个来源无限等待。**

> **到达 Deadline 后，有多少结果就使用多少结果。**

> **单个 Source 不设置业务意义上的 Raw Result 数量上限。**

> **Source 返回的是 Raw Result，不是最终 Candidate。**

> **Raw Result 必须先经过 Hard Filter，再经过 Soft Evaluation，只有合理结果进入 Candidate Group。**

> **Candidate Group 可以保留全部合理 Candidate，不因为 UI 展示空间主动截断。**

> **Browser Extension 场景应利用丰富网页输入对 Candidate 做更明确的相关性排序。**

> **排序与结果截断是两回事；UI 可以优先展示，但 Search 不应武断删除合理 Candidate。**

> **单个 Source 超时 / 失败对用户静默降级，不显示来源错误，也不显示“结果可能不完整”。**

> **Source 级失败只进入内部日志 / 诊断层。**

> **只有 PIR Search 整体无法执行时，才向用户显示通用搜索失败提示。**

---

# 23. 下一步讨论入口

目前 Search 主线已经基本形成：

```text
Input
↓
Normalizer / Structured Input
↓
Parallel Retrieval
↓
Deadline
↓
Raw Results
↓
Hard Filter
↓
Soft Evaluation
↓
Candidate Group
↓
排序与展示
```

下一步建议回到仍未完全细化的：

> **Hard Filter 第一版到底包含哪些“确定性排除规则”。**

因为 Hard Filter 是 Raw Result 进入 Candidate 之前最后一个明确规则层。

后续可继续讨论：

- 支持的文件格式；
- 明确无效资源；
- Source search_dirs 范围；
- URL / path 无效；
- 与明确 domain / name 条件直接冲突时是否硬过滤；
- 重复 Raw Result 如何处理；
- light / dark / format variants 是否属于重复；
- 什么情况不能 Hard Filter，必须留给 Soft Evaluation。
