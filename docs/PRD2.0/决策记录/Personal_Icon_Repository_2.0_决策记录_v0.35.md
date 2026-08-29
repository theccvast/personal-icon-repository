# Personal Icon Repository 2.0 决策记录 v0.35

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.34.md`  
> 日期：2026-08-20

---

# 1. 本轮讨论范围

本轮继续细化 PIR Search 完成 Hard Filter 与 Soft Evaluation 后：

- Candidate Group 最终返回什么；
- Candidate 默认给 UI 的最小字段；
- `display_name` 与 `format` 是否重复；
- UI 是否需要知道具体 Remote Source；
- Candidate 辅助 metadata 是否默认返回；
- 管理页面何时读取 Candidate 详情；
- Browser Extension 如何引用 Candidate；
- UI / 插件是否需要知道底层资源 locator；
- Candidate ID 如何衔接 Local Icon Object / Icon ID；
- Local Candidate 与 Remote Candidate 在用户最终选择后的分流。

---

# 2. Candidate Group 保持轻量，不变成复杂业务对象【冻结】

Candidate Group 只是：

> **一次 Search 最终形成的一组临时候选结果。**

它不是正式持久化业务对象，也不需要承载：

```text
Source 执行报告
超时来源
过滤统计
Soft Evaluation 内部判断细节
各来源耗时
底层 Fetch 信息
```

Candidate Group 的核心职责仅是：

```text
向 UI / Browser Extension 提供本次 Search 的候选结果
```

---

# 3. Candidate 默认返回字段进一步收缩【冻结】

一个 Candidate 默认给 UI 的最小信息只需要：

```text
candidate_id
display_name
icon
origin
```

其中：

## candidate_id

本次 Candidate Group 内的临时 ID。

用途：

```text
UI 选择
插件引用
查看详情
后续 Save / Resolve
```

它不是正式 Icon ID。

## display_name

直接用于 UI 展示。

`display_name` 已经包含必要的格式表达，因此：

> **第一版不再额外返回独立 `format` 字段。**

例如：

```text
GitHub.svg
GitHub.png
GitHub Dark.svg
```

UI 不需要同时再显示：

```text
display_name = GitHub.svg
format = svg
```

避免重复信息。

## icon

用于 UI 直接展示 Candidate 图标本身。

它是 Candidate 列表最核心的视觉信息。

具体内部如何生成：

```text
preview URL
临时资源
Local icon access
Remote preview
```

属于后端实现，不要求 UI 理解底层来源。

## origin

第一版只区分：

```text
local
remote
```

即可。

UI 不需要知道：

```text
HD Icons
Dashboard Icons
Git Source A
API Source B
```

等具体 Remote Source 身份。

原则：

> **用户在 Candidate 选择阶段只需要知道“这是本地已有图标，还是远端候选”。**

具体 Source 属于后端内部信息。

---

# 4. Candidate 默认不返回独立 format 字段【冻结】

由于：

```text
display_name
```

已经包含用户需要看到的格式信息，因此：

```text
format
```

不再作为 Candidate 默认列表字段。

注意：

后端内部仍然可以保存真实格式信息，用于：

```text
Fetch
Save
Validation
Preview
```

只是：

> **不需要因为后端需要，就把它重复暴露给 UI。**

---

# 5. Candidate 默认不返回具体 Remote Source【冻结】

Candidate 如果来自 Remote：

```text
origin = remote
```

即可。

不需要向普通 UI 返回：

```text
source_name
source_id
repository_url
provider
```

原因：

这些信息对用户选择“要哪个图标”没有直接价值。

原则：

> **Remote Source 身份属于 Search / Fetch 内部实现信息，不是 Candidate 列表的必要 UI 信息。**

---

# 6. Candidate 辅助 metadata 不进入默认列表响应【冻结】

Remote Source 或 Local Icon Object 可能拥有：

```text
aliases
categories
description
tags
variant
source metadata
其他辅助信息
```

这些信息可以用于：

```text
Search
Soft Evaluation
详情展示
调试
```

但不需要默认塞进 Candidate Group 列表响应。

正常列表保持：

```text
candidate_id
display_name
icon
origin
```

即可。

---

# 7. 管理页面详情采用按需获取【冻结】

如果用户在管理页面：

```text
点击放大
查看详情
```

这时才根据：

```text
candidate_id
```

向后端获取该 Candidate 的详细信息。

例如详情可以按实际拥有的信息返回：

```text
aliases
categories
description
variant
其他有价值 metadata
```

原则继续沿用：

> **有就返回，没有就不补。**

Candidate 不要求所有来源拥有统一、完整的详情字段。

---

# 8. Browser Extension 不需要 Candidate 详细 metadata【冻结】

Browser Extension 的主要目标是：

```text
找到合适图标
让用户选择
把选择结果写入后续配置流程
```

因此插件通常只需要 Candidate 默认信息。

不需要同步加载：

```text
aliases
categories
description
Source metadata
Fetch locator
```

等 Candidate 详情。

---

# 9. 前端与插件都只通过 Candidate ID 操作【冻结】

UI / Browser Extension 不需要知道 Candidate 背后的：

```text
repository_url
branch
path
raw_url
Provider
Source ID
Fetch 方法
Local icon_id
```

普通操作只提交：

```text
candidate_id
```

后端根据 Candidate ID 自行解析：

```text
Candidate 是谁
来自 Local 还是 Remote
后端应该如何获取
是否已经拥有 icon_id
```

原则：

> **前端只负责“选择 Candidate”，后端负责“理解 Candidate”。**

---

# 10. 底层资源 locator 不暴露给前端【冻结】

Remote Candidate 内部可能拥有：

```text
path
url
raw_url
repository
ref
Provider-specific locator
```

这些都属于：

```text
后端内部 Fetch 信息
```

不返回给：

```text
Management UI
Browser Extension
```

这样可以避免：

```text
前端保存 locator
前端重新提交 locator
后端再重新验证 locator
```

这一整套不必要往返。

---

# 11. Browser Extension 配置使用 Candidate ID 引用图标【冻结】

Browser Extension 在用户选中 Candidate 后，会形成后续需要写入的结构化配置。

其中图标字段直接填写：

```text
candidate_id
```

概念示例：

```text
name = GitHub
href = https://github.com
icon = <candidate_id>
description = ...
```

这里的 `icon` 在这一阶段只是：

> **对本次 Candidate 的临时引用。**

插件不需要知道：

```text
它最终是不是 Remote
最终 icon_id 是什么
具体从哪里 Fetch
```

这些由后端后续解析。

---

# 12. Candidate ID 是临时引用，不是正式图标身份【再次冻结】

Candidate ID：

```text
只属于本次 Search / Candidate Group 生命周期
```

它用于：

```text
展示
选择
详情
后续 Resolve / Save
```

但不会成为正式长期图标身份。

正式长期身份仍然是：

```text
Icon ID
```

也就是说：

```text
Candidate ID
≠
Icon ID
```

---

# 13. 用户最终选择后，Local / Remote 开始分流【冻结】

当用户通过：

```text
candidate_id
```

选择一个 Candidate 后，后端检查：

```text
origin = local
还是
origin = remote
```

然后进入不同路径。

---

# 14. Local Candidate 直接解析到现有 Icon ID【冻结】

如果 Candidate 是：

```text
origin = local
```

后端已经知道它对应哪个：

```text
Local Icon Object
```

因此：

```text
candidate_id
↓
现有 Local Icon Object
↓
现有 icon_id
```

不需要：

```text
重新下载
重新保存
重新创建 Icon Object
```

后续业务直接使用正式：

```text
icon_id
```

即可。

---

# 15. Remote Candidate 必须先落成本地 Icon Object【再次冻结】

如果 Candidate 是：

```text
origin = remote
```

则流程为：

```text
candidate_id
↓
后端找到对应 Remote Candidate
↓
根据内部 locator / Provider Fetch
↓
获取源文件
↓
执行必要验证
↓
保存为 Local Icon Object
↓
生成 / 获得正式 Icon ID
↓
后续业务使用 icon_id
```

因此：

> **Remote Candidate 不直接成为长期业务引用。**

一旦真正被用户采用：

```text
必须先转化为 Local Icon Object
```

---

# 16. Browser Extension 最终写入正式配置前需完成 Candidate Resolve【冻结】

插件阶段可以暂时使用：

```text
candidate_id
```

表示用户选择。

但真正写入长期配置时，后端必须先完成：

```text
candidate_id
↓
resolve
```

结果：

## Local

```text
candidate_id
→ existing icon_id
```

## Remote

```text
candidate_id
→ Fetch
→ Local Icon Object
→ icon_id
```

最终长期配置应依赖：

```text
正式 icon_id
```

而不是 Candidate ID。

---

# 17. Candidate 详情与 Fetch 信息严格分离【冻结】

管理页面查看详情：

```text
candidate_id
↓
Candidate Detail
```

只返回适合 UI 查看、实际存在的辅助信息。

而真正 Fetch 使用的：

```text
source locator
provider state
repository path
raw URL
```

仍然只留后端。

因此：

```text
Candidate Detail API
≠
Fetch Internal Context
```

不把技术定位信息借“详情”接口暴露出去。

---

# 18. Local / Remote 统一 Candidate UI 结构【冻结】

虽然 Local 与 Remote 后端生命周期不同，但 Candidate 列表层保持统一：

```text
Candidate {
    candidate_id
    display_name
    icon
    origin
}
```

不建立：

```text
LocalCandidateResponse
RemoteCandidateResponse
```

两套前端数据模型。

差异只由：

```text
origin = local | remote
```

表达。

真正的处理分歧由后端在用户选择以后解决。

---

# 19. Candidate Group 第一版返回模型【冻结方向】

第一版可以理解为：

```text
CandidateGroup {
    candidates: [
        {
            candidate_id,
            display_name,
            icon,
            origin
        },
        ...
    ]
}
```

如前端实际需要：

```text
total_count
```

可以作为方便性字段补充。

但：

```text
total_count
```

不是核心业务语义。

Candidate Group 不承载：

```text
Search 执行报告
Source 状态
Hard Filter 统计
Soft Evaluation 分值
底层 Fetch 信息
```

---

# 20. Soft Evaluation 内部信息不直接返回 UI【冻结】

Soft Evaluation 可能内部判断：

```text
更相关
较相关
较弱
明显不相关
```

用于：

```text
过滤
排序
Candidate Group 构建
```

但 Candidate 默认返回不需要携带：

```text
score
confidence
evaluation_level
reason
```

等内部判断字段。

UI 只需要看到：

```text
后端已经排序后的 Candidate
```

---

# 21. Candidate 的设计原则进一步收口

本轮可以压缩成：

> **Candidate 对前端只是一个“可选图标引用”，而不是完整 Remote Resource 描述。**

UI 只需要：

```text
临时 ID
展示名称
图标
Local / Remote
```

真正复杂的：

```text
来源
定位
Fetch
Local Icon Object
Icon ID
```

全部留在后端。

---

# 22. 当前 Candidate 主流程

```text
Search
↓
Raw Results
↓
Hard Filter
↓
Soft Evaluation
↓
Candidate Group
↓
UI / Browser Extension
    ├─ 列表：最小 Candidate 信息
    └─ 管理页面详情：candidate_id 按需获取
↓
用户选择 candidate_id
↓
Backend Resolve
├─ Local
│   ↓
│ existing icon_id
│
└─ Remote
    ↓
    Fetch
    ↓
    Local Icon Object
    ↓
    icon_id
↓
后续长期业务使用 Icon ID
```

---

# 23. 本轮最终冻结结论

> **Candidate 默认返回字段只需要 candidate_id、display_name、icon、origin。**

> **display_name 已包含格式信息，因此不额外返回 format 字段。**

> **origin 只区分 local / remote，不向普通 UI 区分具体 Remote Source。**

> **aliases、categories、description、variant 等辅助信息不默认返回，只在管理页面查看详情时按需读取。**

> **Browser Extension 不需要 Candidate 详细 metadata。**

> **Management UI 和 Browser Extension 都只通过 candidate_id 操作，不接触底层 locator。**

> **repository_url、path、raw_url、Provider 等 Fetch 信息只保留在后端。**

> **Browser Extension 的结构化配置在候选选择阶段可以用 candidate_id 引用图标。**

> **Candidate ID 是临时引用，不是正式 Icon ID。**

> **Local Candidate 被选择后直接解析到现有 icon_id。**

> **Remote Candidate 被选择后必须 Fetch 并保存为 Local Icon Object，再生成 / 获得正式 icon_id。**

> **长期配置和后续业务最终都使用正式 Icon ID，而不是 Candidate ID。**

> **Local 与 Remote 共用同一 Candidate UI 结构，差异由后端 Resolve 阶段处理。**

> **Soft Evaluation 的内部判断值不直接暴露给前端，只通过最终过滤与排序体现。**

---

# 24. 下一步讨论入口

经过 v0.35，目前 Search 主链已经接近闭环：

```text
Search Input
↓
Retrieval
↓
Hard Filter
↓
Soft Evaluation
↓
Candidate Group
↓
Candidate Selection
↓
Resolve
↓
Icon ID
```

下一步可以继续讨论：

> **Candidate ID / Candidate Group 的实际临时生命周期，以及后端如何在 Search 后继续解析这个 ID。**

需要进一步确认：

- Candidate Group 是否需要短期保留；
- Candidate ID 在什么范围内有效；
- 页面刷新后是否继续有效；
- Browser Extension 从搜索到提交配置之间 Candidate ID 如何保持；
- Candidate 什么时候释放；
- 是否需要真正写入 SQLite，还是只存在内存 / 临时缓存；
- Candidate 过期后前端如何处理。
