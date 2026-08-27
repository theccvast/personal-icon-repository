# Personal Icon Repository 2.0 设计演进与弃用方案记录

> 文档类型：设计历史 / 决策追溯  
> 项目名称：Personal Icon Repository  
> 适用版本：PIR 2.0 设计阶段  
> 当前实现依据：`Personal_Icon_Repository_2.0_PRD_v0.5_正式实现基线.md`  
> 重要说明：**本文件用于解释“为什么变成现在这样”，不作为代码实现规范。**

---

# 1. 文档目的

PIR 在设计过程中经历了从“远端图标库同步系统”到“发现、保存、分发服务”的明显重构，也产生过一些后来被进一步收窄、覆盖或直接弃用的中间方案。

这些历史信息仍然有价值，因为它们可以帮助：

- 回答“为什么现在不做同步”；
- 理解某个字段或流程为什么没有被保留；
- 避免未来重新提出已经淘汰的问题；
- 在需要复盘时追踪设计方向变化；
- 区分“曾经讨论过”与“当前仍有效”。

但历史信息不应该污染正式 PRD。

因此本文件专门保存：

```text
历史方案
↓
出现原因
↓
暴露的问题
↓
最终替代方案
↓
当前是否仍有效
```

代码实现只以正式 PRD 为准。

---

# 2. 产品方向演进

## 2.1 远端 Library Mirror / Sync → Remote Search Source

早期系统把远端 Git 图标库作为需要同步到本地的数据源，围绕：

```text
Library
Sync
Remote Delete
Remote Update
Conflict
Ignore
Multi-location
Sync Record
```

构建生命周期。

随着设计深入，这条路线带来的复杂度远大于真实需求：

- 大量图标最终不会被用户使用；
- 远端仓库变化需要长期对账；
- 删除、移动、改名、冲突状态不断扩张；
- Local Icon 生命周期被远端状态牵制；
- 持久化规模和同步成本持续增加。

最终产品目标改为：

```text
Remote Source
→ 只负责发现 / 搜索

用户选择
→ 才保存

保存完成
→ Local Icon Object 与远端生命周期脱钩
```

当前替代方案：

> **Remote Search Source + Local Icon Object**

---

# 3. 对象模型演进

## 3.1 Upload / Library / Location 分裂 → Local Icon Object

早期曾区分：

```text
Upload
Library
Icon Location
```

并允许一个图标对象拥有多个 Location。

当前设计认为，真正需要长期管理的是：

> **用户已经保存的图标对象。**

因此正式模型收敛为：

```text
Local Icon Object
= Icon ID
+ 正式原图
+ SQLite Record
+ 可再生 Thumbnail
```

Source 只负责发现，Location 不再作为正式一对多身份模型。

## 3.2 Hash / Filename / Path 不再承担对象身份

设计过程中逐步明确：

```text
Icon ID
= 对象身份

filename
= 当前名称

content_hash
= 当前内容指纹

path
= 当前文件位置
```

因此：

- Rename 不改变 Icon ID；
- Overwrite 不改变 Icon ID；
- 相同 Hash 可以属于两个不同 Icon Object；
- Hash 不负责自动合并对象。

---

# 4. Source 分类演进

## 4.1 早期过宽的 Source 分类

曾出现过：

```text
Git Source
API Source
JSON Catalog Source
Favicon Service Source
```

并列的表达。

问题是：

- Browser favicon 属于页面发现，不是独立 Search Source；
- Catalog / Metadata / Manifest 往往只是某个 Provider 使用的结构化资料；
- URL Resolver 与关键词图标库 API 的业务语义不同。

最终拆分为：

```text
Remote Search Source
├─ Git Source
└─ API-backed Icon Library Source

Browser Extension Discovery
├─ Browser Native favicon
└─ Page explicit icon / manifest

PIR URL Resolution
└─ URL Icon Resolver

Source Auxiliary Data
├─ Catalog
├─ Metadata
└─ Manifest
```

---

# 5. API 语义演进

## 5.1 “API 单结果或无结果” → Provider 能力决定结果数量

早期设计里的 `Remote API` 语义比较模糊，其中相当一部分实际指向：

```text
URL / Domain
→ favicon / logo
```

因此出现过：

```text
Result / No Result
```

的单结果表达。

当正式引入 Iconify、Grida Icons、Open Icon 这类真正可搜索的远端图标 API 后，这个规则显然不能扩展到所有 API Provider。

最终规则：

```text
API-backed Icon Library
→ Provider 能返回多少合理结果，就返回多少 Raw Result

URL Icon Resolver
→ 可以天然是 Result / No Result
```

---

# 6. 首批 API Provider 的选择演进

设计阶段验证过多个公共来源。

最终第一版只固定：

```text
Iconify
Grida Icons
Open Icon
```

原因：

- 有明确公开查询能力；
- 接入方式可验证；
- 不依赖商业订阅；
- 足以覆盖第一版公共 API Search Source。

曾参考 FlatNas 中的 `nasicon.top/icons.json` / AliIcons 方案。

实际检查后确认 FlatNas 的逻辑是：

```text
远端 icons.json Catalog
↓
本地缓存
↓
Fuse 搜索
```

而不是阿里 iconfont 官方 Search API。

因此第一版：

- 不把 `nasicon.top` 作为第四 Provider；
- 不称其为阿里官方 API；
- 不因为该实现存在 JSON Catalog 就新增 `Catalog Source Type`。

---

# 7. Candidate 流程演进

## 7.1 “搜索时全部准备好 Candidate” → Metadata List + 按需 Materialization

早期 Candidate 表达比较接近：

```text
Search
→ Candidate
→ UI 直接展示 icon
```

随着 Remote Source 增多，这会导致：

- Search 阶段下载大量用户永远不会看到的原图；
- 网络开销不可控；
- API/Git Source 延迟被放大；
- Browser Extension 一页只显示少量 Candidate，却可能提前 Fetch 全部结果。

最终模型改为：

```text
Search
→ Raw Result
→ Hard Filter
→ Soft Evaluation
→ Candidate Metadata List
→ UI 请求当前展示范围
→ 只 Materialize 当前需要的 Remote Candidate
```

## 7.2 Save-time Fetch → 复用 Temporary Original

曾存在“用户选中 Remote Candidate 后再 Fetch”的中间流程。

Materialization 模型冻结后，该路径被废弃。

现在：

```text
Materialization
→ 已取得 Temporary Original
→ 生成 Thumbnail / Metadata
→ 用户看到并选择
→ 保存时直接复用同一 Temporary Original
```

禁止再次 Fetch 同一远端资源。

这保证：

- 预览内容与最终保存内容一致；
- 不重复消耗网络；
- 不因为第二次远端请求失败导致已选择 Candidate 无法保存。

## 7.3 Remote Materialization Failure

最终形成：

```text
失败
→ Candidate 静默淘汰
→ 从后续排名自动补位
```

而不是：

```text
失败卡
Pending
Notification
```

因为此时还没有形成正式 Local Icon Object。

---

# 8. Local / Remote 排序演进

曾考虑过：

```text
Local Section
Remote Section
```

最终放弃。

原因：

> Search 已经负责相关性排序，UI 再按来源拆区会破坏搜索结果顺序。

当前：

```text
Local / Remote
= Candidate 属性

不是 UI 分区
```

---

# 9. Browser favicon 发现演进

早期方案讨论过：

- DOM favicon；
- Manifest；
- `/favicon.ico`；
- 各类公共 favicon 服务；

容易逐渐演变成 Browser Extension 自己重新实现一套网站图标爬取逻辑。

最终收敛为：

```text
Browser Native favicon
↓ 失败
页面明确声明的 icon / manifest
↓
提交 icon_hints 给 PIR
```

明确不：

- 猜 Manifest 路径；
- 遍历页面任意图片；
- 扫整个网站；
- 插件自己做复杂“最佳 favicon”排序。

PIR URL Icon Resolver 则被拆成独立 Search 侧能力。

---

# 10. URL Icon Resolver 演进

URL Resolver 曾与“API Source”“Favicon Service Source”“Browser Discovery”混用。

最终定义：

```text
Canonical Search Context 中有 URL / Domain
↓
PIR URL Resolver
↓
实际远端图标 locator / No Result
↓
Remote Raw Result
↓
正常 Candidate 主链
```

它：

- 不是 Browser Native favicon；
- 不是 Query-based Icon Library API；
- 不拥有 Resolver Candidate / Resolver UI；
- 没有 URL / Domain 时不工作。

---

# 11. Source Browse 演进

早期“Source 浏览”很容易被理解成所有 Source 都应该提供直接浏览能力。

随着 API / Resolver 引入，发现这个理解过宽。

最终规则：

```text
Provider 有 Tree / List / Catalog / Browse
→ 可以直接 Browse

Query-only API
→ 必须先有 Query

URL Resolver
→ 必须先有 URL / Domain
```

所以 Browse 是 Provider 的客观能力，不是 Source 抽象的强制要求。

---

# 12. Source 配置模型演进

随着 Git Source 与 API Source 共存，如果把 Provider 私有字段全部塞入 Source 主表，会造成：

```text
repository_url
branch
search_dirs
api_endpoint
api_query_param
resolver_template
...
```

不断膨胀。

最终收敛为：

```text
Source
├─ 公共身份 / 生命周期
├─ provider_type
└─ config / config_ref
       ↓
Provider-specific Config
```

`config / config_ref` 是抽象配置入口，不是无约束 JSON。

Provider 自己负责：

- 配置字段；
- 校验；
- 读取；
- Retrieval。

未来可以自然升级到 Provider Config 独立表。

---

# 13. Browser Extension 提交模型演进

## 13.1 三段式提交草案 → bookmark + overrides

曾出现：

```text
bookmark_data
candidate_selection
save_options
```

最终收敛为：

```text
Submit Request
├─ bookmark
└─ overrides
```

其中：

```text
bookmark.icon = candidate_id
```

不重复提交独立 candidate_id。

`overrides` 只在需要时出现：

```text
filename
force_overwrite
```

## 13.2 group_mode → bookmark.group

曾考虑：

```text
group_mode = existing | new
group_name
```

最终认为这只是插件 UI 的填写方式。

PIR 后端只需要最终事实：

```text
bookmark.group
```

Adapter 写入时读取当前 `bookmarks.yaml`：

```text
存在 → append
不存在 → create at bottom
```

---

# 14. Homepage Icon URL 演进

随着 PIR Stable Icon URL 成为长期外部入口，需要明确 Homepage 到底写哪个 Base URL。

最终形成：

```text
Homepage Adapter 专用 Icon Base URL
↓ 若未配置
PIR Default Icon Base URL
```

该设置只影响：

```text
Final Bookmark Payload.icon
```

不改变 Icon Object 本身。

插件连接 PIR 的管理地址与 Homepage Icon Base URL 被明确拆分。

---

# 15. Stable Icon URL 语义演进

最终 HTTP 语义明确为：

```text
active + available
→ 200 / 304
→ public max-age=300
→ ETag = content_hash

active + missing
→ 200 Missing Placeholder
→ no-cache

trashed
→ 404

not exists
→ 404

PIR core failure
→ 503
→ no-store
```

Trash 不使用 `410`，因为仍可能 Restore。

Missing 不返回 `404`，因为对象仍然存在。

---

# 16. Rename 方案演进

曾有可能通过 `icon` 表新增：

```text
old_filename
pending_filename
rename_status
```

等字段表达改名过程。

最终否决。

原因：

> Rename 是短生命周期正式资产修改，不是长期 Icon Object 状态。

当前复用：

```text
Journal
Manifest
Backup
```

完成可恢复切换。

---

# 17. Remote Fetch LAN 边界演进

过度严格的 SSRF 规则可能把所有 LAN 地址都禁止。

这与 PIR 的 HomeLab / 自托管定位冲突。

最终规则：

```text
用户明确输入 LAN URL
→ 允许普通 LAN

用户明确配置 LAN Source
→ 允许普通 LAN

Browser Extension 自动 Hint
→ 只有当前页面本身属于 LAN 且目标合理关联时允许
```

但仍禁止：

- Loopback；
- Link-local；
- Multicast；
- Unspecified；
- 云 Metadata 等敏感目标。

Redirect 每跳重新检查。

---

# 18. Thumbnail 演进

最终固定：

```text
WebP
最大边 256
等比
不裁切
保留 Alpha
SVG 栅格化
动态图使用静态初始 / 首帧
```

动态图正式原图仍保留动画。

Thumbnail 是可再生派生资源，不承担对象身份。

---

# 19. 文件真实性校验演进

早期只看扩展名或 MIME 容易接受：

- HTML 错误页；
- JSON；
- 登录页；
- 错误 Content-Type；

最终改成：

```text
扩展名
→ 只检查允许保存的 Filename 类型

MIME
→ 辅助

实际解码 / 解析
→ 最终真实性判断
```

并统一覆盖：

- Local Upload；
- Remote Fetch；
- Remote Candidate Save。

SVG 只接受静态内容，不自动 Sanitization。

---

# 20. Browser Extension 浏览器范围演进

第一版最终只承诺：

```text
Chrome
Edge
```

共用 Chromium / Manifest V3 核心实现。

Firefox / Safari 不作为第一版阻塞项。

为了未来复用，形成：

```text
Shared Core
+
Chromium Adapter
```

但不提前建设万能跨浏览器框架。

---

# 21. Browser Extension 认证范围

第一版最终采用：

```text
PIR / Homepage Adapter 管理地址
+
认证密码
```

认证归属于 Homepage Adapter 的 Browser Extension Access 配置。

不引入：

- OAuth；
- Access / Refresh Token；
- 配对码；
- 多 Scope 权限模型。

具体密码安全存储、传输和会话承载属于实现层。

---

# 22. Pending / Notification 分离

设计过程中明确了两种完全不同的语义：

```text
Pending
= 当前仍未解决的问题

Notification
= 已经发生过的历史事件
```

因此：

- Pending 成功处理后直接删除；
- Notification 保留历史；
- unknown_file 只进 Pending；
- icon_missing / thumbnail_failed 可同时产生 Notification；
- Remote Candidate Materialization Failure 两边都不进。

---

# 23. 设计阶段结束条件

随着 V1.00～V1.11 完成，继续主动寻找“可能的问题”开始产生重复问题和过度细化。

因此项目阶段正式收口为：

```text
PRD
↓
代码实现
↓
测试
↓
真实冲突
↓
必要时再做新决策
```

只有会改变：

- Icon Object 身份；
- 正式资产生命周期；
- Source / Provider 核心职责；
- Search / Candidate 主流程；
- 用户可观察核心业务行为；

的问题，才重新进入架构决策。

---

# 24. 弃用方案速查表

| 已弃用 / 收窄方案 | 当前替代 |
|---|---|
| Remote Library 全量镜像 + Sync 生命周期 | Remote Search Source + 用户选择后保存 |
| 一个 Icon Object 多 Location | 一个 Local Icon Object 对应一个正式原图 |
| Hash 用于对象身份 / 自动合并 | Icon ID 定义身份；Hash 仅描述内容 |
| Git / API / JSON Catalog / Favicon Service 全部并列 Source | Search Source / Browser Discovery / URL Resolution / Auxiliary Data 分层 |
| 所有 API 单结果 | API-backed Provider 按自身能力返回结果 |
| Search 时物化全部 Remote Candidate | Candidate Metadata List + 按需 Materialization |
| 保存时再次 Remote Fetch | 复用 Candidate Temporary Original |
| Local / Remote UI 分区 | 统一相关性排序，来源仅作属性 |
| Browser Extension 自己遍历 favicon 来源 | Browser Native 优先 + 显式 DOM/Manifest 兜底 |
| URL Resolver 作为独立 Candidate 管线 | Resolver Result → Remote Raw Result → 统一 Candidate 主链 |
| 所有 Source 都必须 Browse | 仅可枚举 Provider 支持 Browse |
| Source 主表堆 Provider 专属字段 | 小型 Source 主体 + config/config_ref |
| 通用任意 Search API 配置器 | 第一版只实现专用 Provider |
| `bookmark_data + candidate_selection + save_options` | `bookmark + overrides` |
| `group_mode + group_name` | `bookmark.group` |
| Rename 长期状态字段 | Journal / Manifest / Backup 短生命周期变更 |
| 所有 LAN Remote Fetch 一律禁止 | 用户明确 LAN 可用；自动 Hint 受来源限制 |
| 动态 Thumbnail 保留动画 | 正式原图保留动画；Thumbnail 静态 WebP |
| 扩展名 / MIME 作为真实性权威 | 实际图像解析为最终判断 |
| NasIcon / FlatNas AliIcons 作为第四个正式 Provider | 第一版只接 Iconify / Grida Icons / Open Icon |

---

# 25. 使用规则

当历史文档与正式 PRD 表述不一致时：

> **永远以当前正式 PRD 为准。**

本文件只能用于：

- 历史追溯；
- 设计复盘；
- 解释已废弃方向；
- 避免重复提出旧问题。

不得直接从本文件抽取旧方案进入实现。
