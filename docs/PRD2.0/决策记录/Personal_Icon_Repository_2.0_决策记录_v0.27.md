# Personal Icon Repository 2.0 决策记录 v0.27

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.26.md`  
> 日期：2026-08-19

---

# 1. 本轮讨论范围

本轮继续收口 Browser Extension 与 PIR 之间的调用边界，重点冻结：

- Browser Extension 打开后的初始化流程；
- 当前网页基础信息如何进入 PIR；
- PIR 初始化响应返回哪些内容；
- Browser Extension 最终提交什么；
- `candidate_id` 与最终 `icon` 的转换边界；
- Browser Extension 的权限范围；
- Candidate Group / Candidate ID 的口述与正式术语约定。

本轮不重新讨论：

- Homepage Adapter 的 YAML 安全写入；
- Bookmark Group 的写入位置；
- Bookmark Final Payload；
- Search / Candidate Group 内部排序；
- Token 的具体实现方式；
- 浏览器扩展 UI 视觉细节。

---

# 2. Browser Extension 属于薄前端【冻结】

Browser Extension 的职责继续保持轻量。

它主要负责：

```text
读取当前网页基础信息
↓
提交给 PIR
↓
展示 PIR 返回结果
↓
让用户完成选择 / 输入
↓
提交最终表单
```

Browser Extension 不承担：

- 图标检索算法；
- Candidate 排名；
- Remote Candidate 保存逻辑；
- Icon Object 创建；
- Homepage YAML 写入；
- Homepage 配置目录访问；
- Adapter 安全恢复。

原则：

> **Browser Extension 是快速 Bookmark 流程的前端入口，不是业务处理层。**

---

# 3. Browser Extension 打开后的初始化流程【冻结】

当用户点击 Browser Extension 时：

```text
Browser Extension
↓
读取当前网页基础信息
```

主要包括：

- 当前页面 URL；
- 当前页面标题；
- 后续明确需要的其他基础 Page Context。

然后：

```text
Browser Extension
↓
将 Page Context 提交给 PIR
```

PIR 收到后同时完成两类工作：

```text
A. Search
→ 根据 Page Context 搜索 Icon Candidate

B. Homepage Adapter
→ 读取 bookmarks.yaml
→ 获取当前已有 Group
```

---

# 4. PIR 初始化响应同时返回 Candidate 与 Homepage Group【冻结】

完成初始化处理后，PIR 返回 Browser Extension：

```text
Initialization Response
├─ candidates
└─ homepage_groups
```

其中：

### `candidates`

用于 Browser Extension 展示当前搜索得到的 Icon Candidate。

Candidate UI 投影继续沿用此前已冻结设计。

### `homepage_groups`

直接来自当前 `bookmarks.yaml` 中已经存在的 Group。

Browser Extension 用于生成 Group 下拉选项。

原则：

> **Browser Extension 打开后，一次初始化即可同时拿到图标候选与现有 Homepage 分组。**

当前不要求为二者建立复杂的独立初始化流程。

---

# 5. Browser Extension 最终提交的是“用户选择结果”【冻结】

用户完成：

- Candidate 选择；
- Group 选择或新建；
- Bookmark Name；
- Bookmark URL；
- 可选 Description；

并点击保存后，Browser Extension 提交：

```text
Bookmark Submit Request
├─ group_mode
├─ group_name
├─ name
├─ href
├─ candidate_id
└─ description?
```

注意：

> **Browser Extension 此时提交的是 `candidate_id`，不是最终的 `icon` URL。**

---

# 6. `candidate_id` 到最终 ID Link 的转换由 PIR 完成【冻结】

PIR 收到 Bookmark Submit Request 后：

```text
candidate_id
↓
找到对应 Candidate
```

如果 Candidate 是 Local：

```text
直接取得现有 Icon Object
↓
得到正式 ID Link
```

如果 Candidate 是 Remote：

```text
按照既定 Remote Save 流程处理
↓
保存 / 覆盖完成
↓
得到正式 Icon Object
↓
得到正式 ID Link
```

最终：

```text
candidate_id
↓
PIR 解析
↓
icon = ID Link
```

原则：

> **Browser Extension 不负责把 Candidate 转换成最终图标地址。**

---

# 7. Browser Extension Submit Request 与 Homepage Final Payload 分离【冻结】

需要区分两个不同阶段的数据结构。

## Browser Extension → PIR

```text
Bookmark Submit Request
├─ group_mode
├─ group_name
├─ name
├─ href
├─ candidate_id
└─ description?
```

这是：

> **用户最终选择结果。**

## PIR → Homepage Adapter

PIR 完成 Candidate 解析以后，生成：

```text
Final Bookmark Payload
├─ group_mode
├─ group_name
├─ name
├─ href
├─ icon
└─ description?
```

其中：

```text
icon = PIR 正式 ID Link
```

Homepage Adapter 不认识 `candidate_id`。

原则：

> **Candidate 解析属于 PIR；Homepage Adapter 只接收最终可写入 Homepage 的结构化数据。**

---

# 8. Browser Extension 权限范围保持极小【冻结】

Browser Extension 不需要管理 PIR。

它第一版只需要拥有完成当前 Bookmark 流程所需的最小调用能力。

概念上包括：

```text
1. 提交当前 Page Context
2. 获取 Icon Candidates
3. 获取 Homepage Groups
4. 提交最终 Bookmark Form
```

Browser Extension 不应获得：

- Library 删除；
- Icon 批量删除；
- PIR 系统设置修改；
- 数据库管理；
- 其他后台管理能力。

原则：

> **Browser Extension 只拥有完成快速 Bookmark 流程所需的接口权限。**

当前不引入复杂角色 / Scope 体系。

---

# 9. 第一版不需要复杂权限模型【冻结方向】

当前需求并不要求：

```text
scope_a
scope_b
scope_c
role
permission matrix
```

等复杂体系。

Browser Extension 的可调用接口可以由 PIR 后端直接固定。

即：

```text
Browser Extension API
→ 固定允许 Browser Extension 调用

其他 PIR 管理 API
→ 不属于 Browser Extension 调用范围
```

具体 Token / 配对方式后续单独讨论。

---

# 10. Browser Extension 与 Homepage Adapter 的关系再次确认【冻结】

Browser Extension 不直接调用 Homepage 配置文件。

完整链路：

```text
Browser Extension
↓
PIR API
↓
Search / Candidate Resolution
↓
Icon Object / ID Link
↓
Homepage Adapter
↓
bookmarks.yaml
```

Homepage Adapter 仍然只是：

> **配置翻译 + 安全写入组件。**

Browser Extension 仍然只是：

> **当前网页信息采集 + 用户交互 + 请求提交前端。**

---

# 11. Candidate Group / Candidate ID 的口述约定【冻结】

正式设计继续保持：

```text
Candidate Group
→ 当前只有一个活动组
→ 不设 Candidate Group ID

Candidate
→ 每个 Candidate 拥有 candidate_id
```

由于当前软件只有一个 Candidate Group，用户口述中可能会把：

> “候选组 ID”

作为：

> “候选图标 ID”

的简称。

后续讨论中：

- 若上下文明确指向具体候选图标；
- 则默认理解为 `candidate_id`；
- 不反复打断讨论纠正口述。

但正式文档、API、字段命名仍统一使用：

```text
candidate_id
```

不得引入 `candidate_group_id`。

---

# 12. 当前 Browser Extension 主链路【冻结】

完整流程可表示为：

```text
用户点击 Browser Extension
↓
读取当前网页信息
↓
提交 Page Context 给 PIR
↓
PIR：
├─ Search → Candidates
└─ Homepage Adapter → Existing Groups
↓
返回 Browser Extension
├─ candidates
└─ homepage_groups
↓
用户完成表单
↓
提交：
├─ group_mode
├─ group_name
├─ name
├─ href
├─ candidate_id
└─ description?
↓
PIR 解析 Candidate
↓
得到正式 ID Link
↓
生成 Final Bookmark Payload
↓
交给 Homepage Adapter
↓
安全写入 bookmarks.yaml
↓
成功 / 失败返回 Browser Extension
```

---

# 13. 本轮最终冻结结论

本轮最终形成以下结论：

> **Browser Extension 是薄前端，只负责当前网页信息采集、结果展示、用户输入和最终提交。**

> **Browser Extension 打开后，将当前 Page Context 提交给 PIR。**

> **PIR 初始化处理同时返回 Icon Candidates 与当前 Homepage Groups。**

> **Browser Extension 最终提交的是 `candidate_id`，不是最终 `icon` URL。**

> **`candidate_id` 到正式 Icon Object / ID Link 的转换由 PIR 完成。**

> **Homepage Adapter 只接收最终 `icon = ID Link` 的 Final Bookmark Payload，不认识 Candidate。**

> **Browser Extension 的权限范围只覆盖当前快速 Bookmark 流程，不拥有 PIR 管理权限。**

> **第一版不引入复杂 Scope / Role 权限体系。**

> **正式设计中仍然不存在 Candidate Group ID；正式字段统一使用 `candidate_id`。**

---

# 14. 下一阶段

Browser Extension → PIR → Homepage Adapter 的业务调用链已经基本清晰。

后续可继续讨论：

```text
Browser Extension 如何与 PIR 建立最轻量的连接 / 授权方式
```

包括：

- 是否使用固定 Token；
- Token 如何首次配置；
- 是否需要配对；
- Token 保存在哪里；
- PIR 如何拒绝非 Browser Extension API 的调用。

继续遵守：

> **不做多用户权限平台，只解决单用户 Browser Extension 与 PIR 之间的安全调用。**
