# Personal Icon Repository 2.0 决策记录 v0.34

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.33.md`  
> 日期：2026-08-20

---

# 1. 本轮讨论范围

本轮继续细化 PIR Search 中 Raw Result 进入 Candidate Group 前的 Hard Filter。

重点确认：

- Hard Filter 的职责边界；
- 哪些规则真正属于 Hard Filter；
- 哪些此前提过的规则应移出 Hard Filter；
- Git / Local / Remote API 是否需要完全不同的过滤系统；
- 同一 Source 内重复结果如何处理；
- 跨 Source 是否允许去重；
- 结构化 metadata 解析失败是否属于过滤条件；
- `search_dirs` 是否属于 Hard Filter；
- `name / domain / keywords / description` 不匹配是否属于 Hard Filter；
- 第一版暂定支持哪些图标文件格式。

---

# 2. Hard Filter 的定位再次收口【冻结】

Hard Filter 只回答一个问题：

> **这个 Raw Result 是否具备进入后续 Soft Evaluation 的基本资格。**

它不负责：

```text
哪个结果更相关
哪个结果更像用户真正想找的图标
哪个 Source 更可信
哪个视觉效果更好
哪个结果更“官方”
```

这些属于：

```text
Soft Evaluation
+
最终用户选择
```

因此 Hard Filter 必须保持：

```text
确定性
保守
可解释
来源内处理
```

原则：

> **只删除“确定不能参加”的结果，不删除“可能不是最佳答案”的结果。**

---

# 3. Hard Filter 不负责相关性判断【冻结】

以下情况不属于 Hard Filter：

```text
name 不完全匹配
domain 不完全匹配
keywords 相关性较弱
description 语义不够接近
aliases 没有直接命中
categories 只属于辅助相关
```

原因：

这些都属于：

```text
“像不像”
“相关程度多高”
```

而不是：

```text
“这个资源是否有资格成为 Candidate”
```

因此全部留给 Soft Evaluation。

---

# 4. `search_dirs` 主要属于 Retrieval Scope，而不是 Hard Filter【冻结】

Git Source 已经在 Source 配置阶段明确：

```text
search_dirs
```

因此正常 Search 应直接：

```text
只在 search_dirs 范围内检索
```

而不是：

```text
先搜整个仓库
↓
再让 Hard Filter 删除范围外结果
```

所以：

> **`search_dirs` 是 Source Retrieval Scope。**

Hard Filter 可以保留一层防御性检查：

```text
如果 Provider 异常返回范围外结果
→ 丢弃
```

但它不是第一版 Hard Filter 的主要业务规则。

---

# 5. 结构化 metadata 无法完全理解，不属于 Hard Filter【冻结】

此前已经冻结：

```text
能理解的结构化字段
→ 使用

部分字段无法理解
→ 忽略

无法建立可靠 record → icon 对应关系
→ 退化 filename / path
```

因此：

> **metadata 解析不完整不代表图标资源无效。**

只要：

```text
filename / path
```

仍然可以可靠建立资源定位，就可以继续 Search。

结构化 Reader 失败只是：

```text
搜索增强能力下降
```

而不是：

```text
Candidate 资格失败
```

---

# 6. 第一版暂定支持文件格式【冻结当前范围】

第一版暂定只支持：

```text
svg
png
jpg
jpeg
webp
gif
ico
avif
```

其中：

```text
jpg / jpeg
```

视为同一格式家族。

当前设计中使用 allowlist：

```text
SUPPORTED_ICON_FORMATS
```

进行判断。

原则：

> **不在当前支持格式 allowlist 内的资源，不进入后续 Candidate 流程。**

该格式列表当前属于：

```text
第一版暂定支持范围
```

未来可以根据实际兼容性：

```text
增加
删除
调整
```

而不需要改变 Search 主流程。

---

# 7. Hard Filter 第一条：资源必须属于受支持的图标资源【冻结】

Raw Result 首先判断：

```text
是否属于当前支持的图标资源
```

例如：

```text
.svg
.png
.jpg
.jpeg
.webp
.gif
.ico
.avif
```

可以继续。

明显属于：

```text
README
Markdown
JSON
SQLite DB
脚本
普通文本
目录
构建文件
其他非图标资源
```

则直接过滤。

注意：

```text
metadata.json
icons.json
tree.json
```

等结构化信息文件可以被 Source Reader 使用，但它们本身不是 Icon Candidate。

---

# 8. Hard Filter 第二条：必须存在可靠的资源定位【冻结】

Remote Raw Result 想进入 Candidate 流程，必须能够回答：

> **以后 PIR 到哪里取得这个资源？**

允许的可靠定位可以来自：

```text
path
url
raw_url
Provider 能够可靠解析的资源定位信息
```

如果 Raw Result：

```text
没有有效 path
没有有效 URL
没有任何 Provider 可理解的资源定位
```

则没有资格进入 Candidate。

---

# 9. Search 阶段不逐个下载文件验证资源健康【冻结】

“存在可靠资源定位”不等于：

```text
Search 阶段立即逐个下载源文件
```

Search 只需要确认：

```text
后续知道怎么 Fetch
```

不需要为了几百个 Raw Result：

```text
逐个 HTTP 请求
逐个验证 200
逐个读取完整文件
逐个做 Content-Type 深度验证
```

真正的：

```text
下载
文件大小
Content-Type
扩展名
文件内容
保存安全检查
```

应放在：

```text
Preview / Fetch / Save
```

等真正需要源文件的阶段。

---

# 10. Hard Filter 第三条：同一 Source 内完全相同资源去重【冻结】

同一个 Source 可能通过多个检索路径得到同一个资源。

例如：

```text
Catalog
→ svg/github.svg

Repository Tree
→ svg/github.svg
```

如果能够确定：

```text
同一个 Source
+
同一个标准化资源 locator
```

则属于同一个 Raw Result。

只保留一个即可。

原则：

> **Hard Filter 只做“确定完全相同”的来源内去重。**

---

# 11. 不同格式不是重复资源【冻结】

例如：

```text
github.svg
github.png
```

即使名称相同：

```text
格式不同
→ 不做 Hard Filter 去重
```

它们可能代表：

```text
不同资源格式
不同用户选择
不同后续保存目标
```

因此继续保留。

---

# 12. 不同路径不视为确定重复【冻结】

例如：

```text
svg/github.svg
brands/github.svg
```

即使文件名相同，也不能仅凭名称判断为完全重复。

因为：

```text
路径不同
→ 可能代表不同资源
```

因此不能 Hard Filter。

---

# 13. light / dark / variant 不属于确定重复【冻结】

例如：

```text
github.svg
github-light.svg
github-dark.svg
```

属于：

```text
variant
```

而不是完全相同资源。

因此：

```text
不在 Hard Filter 中互相删除
```

后续可以由：

```text
Soft Evaluation
UI
用户选择
```

决定优先级。

---

# 14. 跨 Source 禁止 Hard Filter 去重【再次冻结】

例如：

```text
HD Icons / github.svg
Dashboard Icons / github.svg
```

即使：

```text
名称完全相同
看起来内容相同
URL 看起来相近
```

也不能在 Hard Filter 阶段互相删除。

原因：

```text
Source 不同
→ 来源语义不同
→ 后续可能有不同格式、版本、质量、授权信息或维护状态
```

原则：

> **Hard Filter 只做来源内确定性处理，不跨 Source 合并结果。**

---

# 15. Hard Filter 第四条：Local Icon Object 必须当前可用【冻结】

Local Search 与 Remote Search 不同。

Local 已经是正式 Icon Object，因此可以判断：

```text
对象状态
文件状态
生命周期状态
```

以下情况属于确定不可用：

```text
处于 Trash
Icon Object 明确不可用
原始文件明确不存在
文件状态明确异常
对象状态明确不允许作为正常搜索结果
```

这些结果直接 Hard Filter。

原因：

> **这不是相关性问题，而是资源当前能不能正常使用的问题。**

---

# 16. Remote API 不需要独立复杂 Hard Filter【冻结】

Remote API 可以沿用相同通用规则。

例如：

```text
API 返回 No Result
→ 没有 Raw Result

API 返回合法资源
→ 进入通用 Hard Filter

API 返回资源格式不支持
→ Filter

API 返回无法可靠定位资源
→ Filter
```

如果：

```text
API 请求失败
API 超时
```

则按照 v0.33：

```text
Source 静默降级
```

不会进入 Hard Filter。

---

# 17. Source 请求失败与 Hard Filter 分离【冻结】

需要明确区分：

```text
Source Retrieval Failure
```

与：

```text
Hard Filter Reject
```

前者例如：

```text
timeout
network failure
HTTP request failure
Provider 无法读取 Source
```

属于：

```text
Source 执行层
```

后者例如：

```text
格式不支持
无法定位资源
本地对象不可用
```

属于：

```text
Raw Result 资格判断
```

二者不混合。

---

# 18. 第一版 Hard Filter 最终规则【冻结】

第一版正式收敛为 4 条：

```text
Raw Result
↓
① 是否属于当前支持的图标资源？
   否 → Filter

↓
② 是否拥有可靠、可用于后续 Fetch 的资源定位？
   否 → Filter

↓
③ 是否与同一 Source 内已有 Raw Result
   明确指向完全相同资源？
   是 → 来源内去重

↓
④ 如果是 Local：
   当前 Icon Object / File 是否明确不可用？
   是 → Filter

↓
通过 Hard Filter
↓
Soft Evaluation
```

---

# 19. 明确不进入 Hard Filter 的事项【冻结】

以下事项全部不属于第一版 Hard Filter：

```text
name 相似度
domain 相似度
keywords 相关度
description 语义相关度
aliases 命中程度
categories 匹配程度
哪个结果更官方
哪个 Source 更可信
哪个图标视觉更好
light / dark 哪个更适合
不同格式哪个更优
多个相似图标哪个应该优先
跨 Source 去重
远端 metadata 是否足够丰富
Remote 与 Local 谁优先
```

这些交给：

```text
Soft Evaluation
+
UI 排序
+
用户选择
```

---

# 20. 当前 Hard Filter 的设计原则

可以压缩成一句话：

> **Hard Filter 只负责删除“确定不能作为 Candidate”的结果，不负责替用户决定“哪个 Candidate 更好”。**

因此整个 Search 主线继续保持：

```text
Raw Result
↓
Hard Filter
↓
Soft Evaluation
↓
Candidate Group
↓
排序
↓
用户选择
```

---

# 21. 本轮最终冻结结论

> **Hard Filter 第一版只有 4 类核心规则。**

> **暂定支持格式为 SVG、PNG、JPG/JPEG、WebP、GIF、ICO、AVIF。**

> **不支持格式直接过滤。**

> **Remote Raw Result 必须拥有可靠资源定位，但 Search 阶段不逐个下载验证源文件。**

> **同一 Source 内只有“确定指向完全相同资源”的 Raw Result 才去重。**

> **不同格式、不同路径、light/dark/variant 都不视为确定重复。**

> **跨 Source 禁止 Hard Filter 去重。**

> **Local Icon Object 如果处于 Trash、文件明确不存在或状态明确不可用，则直接过滤。**

> **`search_dirs` 主要属于 Retrieval Scope，不属于 Hard Filter 主规则。**

> **metadata 解析失败不属于 Hard Filter，能退化 filename/path 就继续。**

> **name / domain / keywords / description 等相关性判断全部交给 Soft Evaluation。**

> **Source 超时 / 请求失败属于 Retrieval Failure，不属于 Hard Filter。**

---

# 22. 下一步讨论入口

经过 v0.34，目前：

```text
Search Input
↓
Parallel Retrieval
↓
Raw Result
↓
Hard Filter
↓
Soft Evaluation
```

已经基本明确。

下一步可以继续讨论：

> **Candidate Group 最终到底返回什么结构。**

重点包括：

- Candidate Group 是否只是一组 Candidate；
- 是否需要 Group-level metadata；
- Candidate 最终最少返回哪些字段；
- Local Candidate 与 Remote Candidate 是否共用同一结构；
- Candidate 是否需要返回 Source 信息；
- 是否需要返回用于排序的内部判断信息；
- Browser Extension 与 Management UI 是否共用同一 Candidate 返回结构；
- 哪些字段只用于后端判断、不应该暴露给前端。
