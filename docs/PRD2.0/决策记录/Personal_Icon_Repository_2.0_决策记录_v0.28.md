# Personal Icon Repository 2.0 决策记录 v0.28

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.27.md`  
> 日期：2026-08-19

---

# 1. 本轮讨论范围

本轮继续收口 Browser Extension 与 Homepage Adapter 的连接、认证与 Bookmark 重复检查机制，重点冻结：

- Browser Extension 如何连接 Homepage Adapter；
- 连接与认证配置归属；
- Browser Extension 与 PIR Core / Homepage Adapter 的层级边界；
- Bookmark URL 在插件打开时的提前检查；
- 同 URL、同主域名与真正冲突的区别；
- Browser Extension 如何在保存前提前阻止确定性冲突；
- Homepage Adapter 最终只保留一次轻量兜底复查。

本轮不重新讨论：

- Search / Candidate Group；
- Final Bookmark Request 字段；
- YAML 安全写入与 Manifest 恢复；
- Homepage 配置目录挂载；
- Token 生命周期体系；
- 多用户 / OAuth / Role / Scope 权限体系。

---

# 2. Browser Extension 第一版连接方式保持最简单【冻结】

Browser Extension 设置页只需要用户提供：

```text
PIR / Homepage Adapter 管理地址
认证密码
```

例如：

```text
http://192.168.1.10:3000
```

或者：

```text
https://pir.example.com
```

Browser Extension 自己负责保存这些配置，并通过 API 与 PIR 通信。

第一版不引入：

- OAuth；
- Access Token / Refresh Token；
- 配对码；
- Session 管理；
- Token 生命周期；
- 复杂设备授权流程。

原则：

> **第一版以“地址 + 认证密码”完成连接。**

---

# 3. 认证配置归属于 Homepage Adapter【冻结】

Browser Extension 并不是 PIR 的通用管理客户端。

它是为了 Homepage Adapter 这项扩展能力而存在的配套前端。

因此认证配置不属于：

```text
PIR Global Settings
```

而应该属于：

```text
PIR
└─ Extensions
   └─ Homepage Adapter
      └─ Browser Extension Access
```

概念上可包含：

```text
启用 / 禁用 Browser Extension Access
认证密码
```

原则：

> **Browser Extension 的连接与认证属于 Homepage Adapter，不属于 PIR 全局设置。**

---

# 4. Browser Extension 与 Homepage Adapter 的主次关系继续冻结

当前关系：

```text
Browser Extension
= Homepage Adapter 的配套前端

Homepage Adapter
= PIR 内部扩展组件

PIR Core
= Search / Icon Object 等基础能力提供者
```

调用链：

```text
Browser Extension
↓
Homepage Adapter API / PIR API
↓
Homepage Adapter
├─ 调用 PIR Core 的 Search / Icon Object 能力
└─ 修改 Homepage 配置
```

原则：

> **Browser Extension 不直接属于 PIR Core。**

---

# 5. Browser Extension 权限由接口边界控制【冻结】

Browser Extension 只需要完成快速 Bookmark 流程。

它能够访问的能力固定在 Homepage Adapter 相关接口范围内。

包括：

```text
提交当前 Page Context
获取 Icon Candidates
获取 Homepage Groups
获取当前 URL 相关 Bookmark 信息
提交最终 Bookmark Form
```

不允许通过同一认证直接获得：

- Library 管理；
- Icon 批量删除；
- PIR 全局设置修改；
- 数据库管理；
- 其他后台管理能力。

原则：

> **不做复杂 Scope，直接通过 API 边界限制 Browser Extension 能做什么。**

---

# 6. Bookmark 重复检查前置到 Browser Extension 初始化阶段【冻结】

用户打开 Browser Extension 时，插件已经知道当前页面 URL。

因此初始化请求中：

```text
Browser Extension
↓
Page Context / Current URL
↓
PIR
```

PIR 在返回 Candidate 与 Homepage Groups 的同时，还应通过 Homepage Adapter 检查：

```text
当前 URL 在 bookmarks.yaml 中是否已经存在
当前 URL 存在哪些 Group
对应 Bookmark Name 是什么
是否存在同主域名 / 相关 Bookmark
```

然后统一返回 Browser Extension。

原则：

> **能够在插件打开时确定的信息，应尽量在初始化阶段一次性返回。**

---

# 7. Bookmark 初始化响应增加关联信息【冻结】

Initialization Response 在此前：

```text
candidates
homepage_groups
```

基础上增加：

```text
bookmark_matches
```

`bookmark_matches` 用于告诉 Browser Extension：

- 当前 URL 是否已经存在；
- 存在哪些 Group；
- 使用哪些 Name；
- 是否存在同主域名 / 相关 URL。

Browser Extension 根据这些事实直接展示提示。

---

# 8. Bookmark 检查不是复杂评分系统【冻结】

Bookmark 关联检查保持确定性、轻量。

主要区分：

```text
完全相同 URL
同主域名 / 相关 URL
```

以及在最终表单状态下判断：

```text
同 Group + 同 Name + 同 href
```

不引入：

- BM25；
- 模糊评分；
- 多级权重；
- 相似度复杂模型；
- 去重推荐算法。

原则：

> **有就是有，没有就是没有。**

---

# 9. 同 URL 本身不构成写入禁止【冻结】

如果已有 Bookmark：

```text
href 相同
```

但：

- Name 不同；
- 或 Group 不同；

则不视为必须阻止的冲突。

Browser Extension 只做明确提示，例如：

```text
该网址已存在于：
Developer / GitHub
```

用户仍然可以继续保存。

原则：

> **重复 URL 属于信息提示，不自动等于写入冲突。**

---

# 10. 同主域名 / 相关 URL 只做弱提示【冻结】

例如：

```text
https://github.com/
https://github.com/theccvast/personal-icon-repository
```

即使属于同一主域名，只要最终 URL 不相同，就不构成冲突。

Browser Extension 可以提示：

```text
该域名已有相关 Bookmark
```

但不阻止保存。

原则：

> **同主域名只是上下文信息，不是约束。**

---

# 11. Homepage 当前真正需要避免的冲突【冻结】

当前 Homepage Bookmark 前端渲染使用：

```text
name + href
```

作为 Bookmark 列表项的 React key。

因此真正需要避免的是：

```text
同一个 Group
+
相同 Name
+
相同 href
```

这种情况下，即使 Icon 或 Description 不同，也会产生相同渲染 key。

因此：

> **同 Group + 同 Name + 同 href 视为确定性冲突。**

---

# 12. 确定性冲突由 Browser Extension 提前阻止【冻结】

Browser Extension 初始化时已经获得：

```text
当前 URL 对应的已有 Bookmark
Group
Name
href
```

用户编辑表单时，前端同时知道：

```text
当前 group
当前 name
当前 href
```

因此可以直接在前端判断：

```text
当前 group + name + href
是否已经存在
```

如果撞上：

```text
立即提示
↓
禁用保存
```

不需要等用户点击 Save 之后才开始发现。

原则：

> **可预知的确定性错误，必须尽量在最终提交前排除。**

---

# 13. Browser Extension 的冲突判断可实时更新【冻结方向】

如果用户：

- 修改 Name；
- 更换 Group；

Browser Extension 可立即重新判断是否仍构成：

```text
same group + same name + same href
```

冲突解除后：

```text
Save
→ 恢复可用
```

如果用户修改了 href，则之前针对旧 URL 返回的 `bookmark_matches` 可能失效。

此时可重新向 PIR 做一次轻量 Bookmark 查询，再刷新匹配结果。

不要求每输入一个字符都请求后端。

---

# 14. 所有正常可预判问题尽量前置【冻结】

Browser Extension 设计原则进一步明确：

> **插件应尽可能在用户点击最终保存之前，提前知道并展示所有能够确定的错误和冲突。**

例如：

- 当前 URL 已存在；
- 当前 URL 存在哪个 Group；
- 当前 URL 使用什么 Name；
- 当前表单是否与已有 Bookmark 构成确定性冲突。

真正留到 PIR 内部处理阶段的主要是：

- 文件在极短时间内被外部修改；
- 文件系统错误；
- YAML 写入失败；
- 其他不可提前预测的运行时错误。

---

# 15. Homepage Adapter 最终仍保留轻量复查【冻结】

尽管主冲突判断已经前置到 Browser Extension，Homepage Adapter 在真正写入前仍做一次极轻的兜底复查。

原因：

> Browser Extension 完成预检后，`bookmarks.yaml` 仍可能被用户或其他程序手动修改。

最终复查只检查：

```text
最终 group + name + href
是否已经出现确定性冲突
```

不重新执行：

- 同域名分析；
- 相关 Bookmark 查询；
- 复杂 Preflight；
- 重新生成全部提示信息。

---

# 16. 最终复查失败时不进入写入流程【冻结】

如果 Final Recheck 发现：

```text
同 Group + 同 Name + 同 href
```

已经存在：

```text
不开始安全替换
↓
直接返回失败
↓
提示配置已发生变化 / 请刷新后重试
```

由于此时尚未修改正式文件，因此：

- 不需要 rollback；
- 不需要 Manifest recovery；
- 不需要复杂失败状态。

原则：

> **Final Recheck 是最后一道非常轻的外部修改保险。**

---

# 17. 前端 Preflight 与最终 Recheck 的职责区分【冻结】

明确区分：

```text
Browser Extension Preflight
= 主判断
= 用户交互依据
= 提前排除所有确定性问题

Homepage Adapter Final Recheck
= 极轻量兜底
= 防止预检后配置被外部修改
```

不能把正常冲突发现职责重新推回 Homepage Adapter。

---

# 18. 当前初始化链路【冻结】

更新后的 Browser Extension 初始化流程：

```text
用户打开 Browser Extension
↓
读取当前网页基础信息
↓
提交 Page Context 给 PIR
↓
PIR 同时处理：
├─ Search
│  └─ Icon Candidates
│
└─ Homepage Adapter
   ├─ Existing Groups
   └─ Bookmark Matches
↓
返回 Browser Extension：
├─ candidates
├─ homepage_groups
└─ bookmark_matches
↓
Browser Extension 展示表单
↓
实时判断可预知冲突
```

---

# 19. 当前保存链路【冻结】

```text
用户完成表单
↓
Browser Extension 已确认无确定性冲突
↓
提交 Bookmark Submit Request
↓
PIR 解析 candidate_id
↓
生成正式 ID Link
↓
Homepage Adapter Final Recheck
↓
无冲突
↓
执行既定 Safe Write
↓
成功 / 失败
```

---

# 20. 本轮最终冻结结论

本轮最终形成以下结论：

> **Browser Extension 第一版只需要配置 Homepage Adapter / PIR 地址和认证密码，不引入 Token、OAuth、配对码等复杂授权体系。**

> **Browser Extension 的认证配置属于 Homepage Adapter，而不是 PIR Global Settings。**

> **Browser Extension 是 Homepage Adapter 的配套前端；Homepage Adapter 再调用 PIR Core 的 Search、Icon Object 等能力。**

> **Browser Extension 的权限由固定 API 边界限制，不建立复杂 Scope / Role 系统。**

> **Browser Extension 打开时，PIR 除返回 Candidates 与 Homepage Groups 外，还返回当前 URL 相关 Bookmark 信息。**

> **重复 URL 本身不禁止写入；同主域名只做弱提示。**

> **真正需要禁止的是同一个 Group 下相同 `name + href`，因为 Homepage 当前使用该组合作为 Bookmark 渲染 key。**

> **这种确定性冲突由 Browser Extension 在最终保存前直接判断并阻止。**

> **Homepage Adapter 只保留一次非常轻的 Final Recheck，用于防止预检完成后 `bookmarks.yaml` 被外部修改。**

> **所有能够提前确定的问题尽量在前端阶段排除，PIR 内部只处理无法提前预测的运行时失败和最终安全兜底。**

---

# 21. 下一阶段

至此 Browser Extension → Homepage Adapter 的：

```text
连接
认证归属
初始化
Bookmark Preflight
保存前冲突判断
最终轻量兜底
```

已经基本打通。

下一步应继续回到 PIR 2.0 尚未收口的其他架构节点，而不继续扩大 Browser Extension / Bookmark Adapter 的内部复杂度。
