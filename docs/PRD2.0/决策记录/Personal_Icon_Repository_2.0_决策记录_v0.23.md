# Personal Icon Repository 2.0 决策记录 v0.23

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.22.md`  
> 关联文档：`Personal_Icon_Repository_2.0_决策记录_v0.17.md`  
> 日期：2026-08-19

---

# 1. 本轮讨论范围

本轮继续对 PIR Search 的最终输出阶段进行收口，重点讨论：

- Candidate Group 内部来源与 UI 展示来源是否需要保持一致；
- Candidate Group 返回给 UI 时到底需要多少信息；
- 图标预览在 Candidate UI 中的优先级；
- `candidate_id` 是否必须返回给 UI；
- Candidate Group 是否需要额外的 Group ID；
- 单用户软件下 Candidate Group 的生命周期与当前搜索关系。

本轮不重新讨论：

- Soft Evaluation 算法；
- 各 Source 的 Hard Filter；
- Candidate 排序规则；
- Save Preflight 的数据库判断逻辑；
- External Candidate 的正式保存流程；
- `preview` 的具体网络传输格式。

---

# 2. Candidate Group 内部允许保留具体来源分类【冻结】

Candidate Group 属于 Search 运行时数据。

为了让后端正确处理不同来源，内部仍然可以保留当前不同的真实来源，例如：

```text
Local
Git Repository
Website Discovery
Remote API
```

这些具体来源信息主要服务于：

- 不同 Source Adapter 的处理；
- 资源取得方式；
- External Candidate 后续保存；
- 调试与内部运行逻辑；
- 其他来源特有的处理需求。

原则：

> Candidate Group 内部可以知道 Candidate 真正来自哪个 Source，不需要为了 UI 简化而丢失真实来源信息。

---

# 3. UI 一级来源只保留 Local / Remote【冻结】

虽然后端内部存在多个具体来源，但普通 UI 不需要把这些来源全部展开给用户。

UI 一级来源统一收缩为：

```text
Local
Remote
```

其中：

```text
Local
→ 已经存在于 PIR 中的本地 Icon Object

Remote
→ 所有尚未进入 PIR 正式仓库的外部 Candidate
   ├─ Git Repository
   ├─ Website Discovery
   └─ Remote API
```

因此：

> 用户只需要知道“这个图标已经在本地”还是“这个图标来自远端”。

Git、Website、API 等具体来源继续作为内部来源信息存在，但不作为普通 Candidate 列表的一级分类。

---

# 4. Candidate Group 与 UI 返回结构分层【冻结】

Candidate Group 本体属于 Search 的临时运行时数据，可以保留较完整的信息。

例如内部可能包含：

- Candidate 真实来源；
- Local Icon 引用；
- External Resource 引用；
- Search / Evaluation 运行信息；
- Save Preflight 结果；
- 资源取得信息；
- 其他 Source Adapter 所需的临时数据。

但：

> 内部数据完整，不代表 UI 必须接收或展示同样完整的数据。

Candidate Group → UI 时，只输出当前界面真正需要的轻量结果。

可以理解为：

```text
Candidate Group
   │
   │ 完整临时运行时数据
   ↓
UI Candidate Result
   │
   └─ 只保留选择与展示所需信息
```

---

# 5. UI Candidate 的两个硬性必要信息【冻结】

本轮明确：

每一个返回给 UI、允许用户选择的 Candidate，至少必须包含：

```text
candidate_id
preview
```

二者缺一不可。

---

## 5.1 `preview`：让用户知道自己正在选什么

图标本身是 Candidate UI 中最重要的信息。

用户选择 Candidate 的核心动作实际上是：

> 看见图标，然后决定是否选择它。

因此：

```text
preview
```

是 Candidate UI 的核心展示信息。

名称、来源、规格即使缺失，用户仍可能通过图标本身完成判断。

但如果 Candidate 无法可靠展示图标本身，则用户无法正常判断该候选是否符合需要。

冻结原则：

> **Candidate 返回 UI 时，图标本身不能丢。**

---

## 5.2 `candidate_id`：让系统知道用户选中了谁

仅仅把图标显示出来仍然不够。

当用户点击某个 Candidate 后，UI 必须能够明确告诉后端：

> 用户选择的是当前 Candidate Group 中的哪一条 Candidate。

因此每条 Candidate 必须带有临时：

```text
candidate_id
```

基本交互：

```text
Candidate Group
      ↓
UI 展示多个 Candidate
      ↓
用户点击其中一个
      ↓
UI 回传 candidate_id
      ↓
后端从当前 Candidate Group 找到对应 Candidate
      ↓
继续 Local 使用 / External Save 流程
```

冻结原则：

> **`preview` 解决“用户知道选什么”；`candidate_id` 解决“程序知道用户选了什么”。**

---

# 6. UI Candidate 的辅助展示信息【冻结】

除两个硬性必要信息外，Candidate UI 当前允许携带三类辅助信息：

```text
filename
source
specification
```

---

## 6.1 完整名称

UI 可显示 Candidate 当前对应的完整名称，并保留格式后缀。

例如：

```text
github.svg
github-1024.png
favicon.ico
```

完整文件名本身已经能够表达文件格式，因此普通候选卡片不需要额外再单独展示一个 Format 字段。

---

## 6.2 来源

普通 UI 只显示：

```text
Local
Remote
```

不要求直接显示：

```text
Git Repository
Website Discovery
Remote API
```

具体来源仍可留在 Candidate 内部。

---

## 6.3 规格

对于位图，可以显示：

```text
512 × 512
1024 × 1024
```

用于帮助用户选择不同清晰度的资源。

对于 SVG 等矢量图标，可以使用类似：

```text
Vector
```

的轻量说明。

规格属于辅助判断信息，不属于 Candidate 成立的必要条件。

---

# 7. UI Candidate 最小结构【冻结】

当前 UI Candidate 可以整理为：

```text
UI Candidate
├─ candidate_id      # 必须
├─ preview           # 必须
├─ filename          # 辅助
├─ source            # 辅助，仅 Local / Remote
└─ specification     # 辅助
```

优先级：

```text
第一层：必须
candidate_id
preview

第二层：辅助
filename
source
specification
```

原则：

> 不为了“信息完整”向候选卡片继续堆叠无关字段。

---

# 8. `preview` 的语义冻结，但具体传输形式继续后置【冻结边界】

v0.17 曾暂缓 `preview` 的具体模型。

本轮只进一步冻结：

> Candidate 返回 UI 时必须能够提供实际可展示的图标内容。

但仍然不在本轮固定它必须采用：

```text
preview_url
thumbnail_url
source_url
base64
blob
proxy resource
```

中的哪一种方式。

Local 与 Remote Candidate 未来可以采用不同的实际取得方式，只要 UI 最终能够正常展示图标即可。

因此：

```text
preview 是必须存在的能力
```

但：

```text
preview 的具体 API / 数据载体
```

继续留到接口实现阶段确定。

---

# 9. Candidate ID 继续保持临时身份【延续冻结】

沿用此前 Candidate ID 设计：

```text
CAND_0000
CAND_0001
CAND_0002
...
```

Candidate ID：

- 只在当前搜索结果生命周期内有效；
- 不进入 SQLite；
- 不要求全局唯一；
- 不属于 Icon Object ID；
- 新一轮搜索可以重新生成同样的短序号；
- 当前 Candidate Group 失效后，对应 Candidate ID 一并失效。

原则：

> Candidate ID 只是为了让当前 UI 与当前 Search Result 之间能够可靠引用某一条 Candidate。

---

# 10. Candidate Group 不设置 Group ID【冻结】

本轮明确：

```text
Candidate Group
```

本身不需要额外：

```text
candidate_group_id
search_result_id
search_session_id
```

之类的身份。

原因是 PIR 当前定位为：

> 单用户个人软件。

当前运行模型中，同一时刻只维护一次有效搜索结果。

不需要处理：

```text
多个用户同时搜索
多个并发搜索结果同时等待选择
不同用户持有不同 Candidate Group
```

这类多人 / 并发业务场景。

因此不为当前不存在的问题增加 Group ID。

---

# 11. 当前搜索采用“唯一活动 Candidate Group”模型【冻结】

当前可理解为：

```text
发起 Search A
↓
生成 Candidate Group A
↓
A 成为当前有效候选组
↓
UI 进行选择
```

如果之后发起新的 Search B：

```text
Search B
↓
Candidate Group B
↓
B 取代 A
↓
A 及其 candidate_id 失效
```

也就是说：

> 系统同一时刻只认当前一次 Search 产生的 Candidate Group。

因此 UI 回传：

```text
candidate_id
```

即可找到当前候选。

不需要再组合：

```text
group_id + candidate_id
```

来定位结果。

---

# 12. Candidate Group 继续保持纯运行时对象【延续冻结】

Candidate Group：

- 不进入 SQLite；
- 不建立长期历史；
- 不拥有永久 ID；
- 不作为正式业务对象；
- 当前搜索结束后即可释放；
- 新搜索可以直接替换旧结果。

因此它仍然只是：

> **当前 Search 为用户临时准备的一组可选择结果。**

---

# 13. Save Preflight 与本轮 UI 简化不冲突【延续 v0.22】

v0.22 已冻结：

> External Candidate 可以在返回前进行轻量 Save Preflight，用数据库判断当前 suggested filename 是否发生冲突。

本轮不撤销该设计。

但需要继续区分：

```text
Candidate 内部 / 交互状态
```

与：

```text
普通候选卡片需要直接展示的信息
```

Save Preflight 可以继续参与后续保存提示和交互。

但 Candidate 卡片的核心视觉信息仍然只需要围绕：

```text
图标
名称
Local / Remote
规格
```

展开。

最终保存时仍然继续以正式数据库检查和 SQLite UNIQUE 约束为准。

---

# 14. 当前 Candidate Group → UI 的完整关系【冻结】

当前结构可以整理为：

```text
Search
  ↓
Candidate Group
  │
  │ 内部保留完整临时信息
  │
  ├─ Candidate A
  ├─ Candidate B
  └─ Candidate C
  ↓
UI Projection
  ↓
每条 Candidate 最少返回
  ├─ candidate_id
  └─ preview

并可辅助返回
  ├─ filename
  ├─ Local / Remote
  └─ specification
  ↓
用户选择
  ↓
UI 回传 candidate_id
  ↓
从当前 Candidate Group 取得完整 Candidate
  ↓
后续业务处理
```

---

# 15. 当前 Candidate Card 的产品方向【冻结】

候选卡片应保持非常轻量。

概念上类似：

```text
┌─────────────────────┐
│                     │
│      图标预览        │
│                     │
│ github-1024.png     │
│ Remote · 1024×1024  │
└─────────────────────┘
```

UI 不需要直接展示：

- content_hash；
- Search Signal；
- Soft Evaluation 评分；
- 匹配原因；
- 具体 Hard Filter 信息；
- 完整 Source Adapter 信息；
- Icon 生命周期状态；
- 大量技术 Metadata。

原则：

> **Candidate UI 的任务不是解释 Search 是怎样算出来的，而是让用户快速看图、比较、选择。**

---

# 16. 本轮最终冻结结论

本轮最终形成以下结论：

> **Candidate Group 内部可以保留 Local、Git Repository、Website Discovery、Remote API 等真实来源信息，但普通 UI 一级来源只显示 Local / Remote。**

> **Candidate Group 属于临时运行时数据，可以内部完整；返回 UI 时只需要进行轻量投影。**

> **每条可选择 Candidate 返回 UI 时，真正不可缺少的信息只有 `candidate_id` 与 `preview`。**

> **`preview` 用于让用户知道自己选的是什么；`candidate_id` 用于让系统知道用户最终选择的是哪一个 Candidate。**

> **完整名称、Local / Remote 来源、规格属于辅助展示信息。**

> **图标本身是候选结果中最高优先级的信息，不能因为简化 UI 而丢失。**

> **Candidate Group 不设置 Group ID。**

> **PIR 当前采用单用户、同一时刻唯一活动搜索结果模型；新搜索产生后，上一轮 Candidate Group 及其 Candidate ID 失效。**

> **UI 只需要回传当前 Candidate 的 `candidate_id`，不需要 `group_id + candidate_id` 组合定位。**

---

# 17. 对前序决策的影响

## v0.17

v0.17 中：

```text
Candidate / Candidate Group 为临时对象
Candidate ID 为搜索生命周期内的短 ID
preview 具体模型暂缓
```

继续有效。

本轮补充冻结：

```text
preview 作为 UI 能力必须存在
```

但不固定其具体传输形式。

---

## v0.22

v0.22 中：

```text
Soft Evaluation
→ Save Preflight
→ Candidate Group
→ Frontend
```

继续有效。

本轮进一步定义：

```text
Candidate Group
→ UI Projection
→ Candidate Selection
```

并正式收紧 UI Candidate 的最小信息范围。

---

# 18. 后续讨论入口

Candidate Group 到 UI 的基本边界已经可以视为收口。

下一阶段如果继续沿 Search → Save 主线讨论，最自然的入口是：

```text
用户选中 Candidate
        ↓
Local Candidate 如何直接使用
External Candidate 如何进入 Save / Create Icon
        ↓
重命名 / 覆盖等用户选择
        ↓
正式 Icon Object
```

同时，`preview` 的具体 API 传输方式可以留到实际接口 Schema 设计阶段再决定。

继续遵守：

> **只解决个人轻量软件当前真实存在的问题，不提前引入多人搜索、Group Session、复杂结果状态模型。**
