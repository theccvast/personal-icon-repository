# Personal Icon Repository 2.0
# 未决设计 / 待讨论事项总清单 v0.1

> 文档类型：设计缺口与后续讨论清单  
> 目的：基于现有 PRD 与 5 份补充决策记录，整理当前仍未完全冻结、尚未细化、需要实现前确认，或需要回写统一的事项。  
> 使用方式：后续逐项讨论；每完成一项，将 `[ ]` 改为 `[x]`，并在“结论 / 对应决策记录”处补充结果。  
> 日期：2026-08-17

---

# 0. 本清单的整理原则

本清单不是把 PRD 的“待冻结”原样复制出来。

整理时按以下规则处理：

1. **已经被后续决策记录解决的旧问题，不再放进主清单。**
2. **后续决策记录新增的问题，补入主清单。**
3. **纯实现参数**与**真正的产品 / 架构决策**分开。
4. **已经有明确方向但缺少最终 Schema / API / UI 行为**的，也视为待细化。
5. 如果旧 PRD 与后续记录存在差异，以较新的决策记录为准。
6. 当前对话中已经形成、但尚未正式回写某份决策记录的内容，单独标记为“需回写确认”。

---

# 1. 优先级说明

- **P0**：会阻塞数据库、核心 API 或主要业务流程，优先讨论。
- **P1**：MVP 前应明确，否则容易返工。
- **P2**：实现阶段可再确定，不必现在过度设计。
- **DOC**：主要是把后续结论回写到正式文档，避免旧文档继续误导。

---

# 2. 建议讨论顺序

建议后续按以下主线逐项推进：

```text
SQLite / pending_issue
↓
PIR Search
↓
Remote Source / Candidate
↓
Bookmark / Homepage Adapter
↓
Browser Extension API / Auth
↓
HTTP / Cache
↓
安全与文件处理
↓
UI / 日志 / 性能参数
```

原因：

> 上层插件与 Homepage 流程依赖搜索、Candidate、Icon Object 和数据库模型。  
> 如果底层没冻结，上层接口会反复修改。

---

# 3. SQLite 与核心数据模型

## DB-01【P0】icon 表最终 SQL Schema

- [ ] 冻结 `icon` 表最终 SQL。
- 已基本明确字段方向：

```text
icon_id
filename
content_hash
source_url
status
file_status
trashed_at
```

仍需明确：

- PRIMARY KEY；
- UNIQUE；
- CHECK；
- INDEX；
- NULL 规则；
- `status` / `file_status` 的合法枚举约束。

**来源：** Icon Object v0.1 §19、补充记录 v0.2 §15。

**结论 / 对应决策记录：**

---

## DB-02【P0】pending_issue 最终 Schema

- [ ] 冻结 `pending_issue` 最终 SQL。

v0.3 仍记录：

```text
id
kind
target_type
target_key
summary
detail
context
retry_count
last_error
created_at
last_attempt_at
```

但后续讨论已经出现简化方向：

```text
target_type 删除
target_key → issue_key
UNIQUE(kind, issue_key)
```

并已经讨论过：

```text
id = INTEGER PRIMARY KEY AUTOINCREMENT
context = nullable JSON text
context 最大 16 KB
```

因此这里需要做一次正式统一回写，避免 v0.3 继续保留旧结构。

**来源：** 待处理中心 v0.3 §12～§21；后续讨论。

**结论 / 对应决策记录：**

---

## DB-03【P0】pending_issue 首批 kind 正式回写

- [ ] 把首批待处理类型正式写入新记录。

当前讨论方向：

```text
thumbnail_failed
icon_missing
unknown_file
bookmark_write_failed
```

需要确认最终命名后回写。

**来源：** 待处理中心 v0.3；后续讨论。

**结论 / 对应决策记录：**

---

## DB-04【P1】notification 的 2.0 持久化模型

- [ ] 冻结 2.0 Notification 表是否沿用轻量历史模型。
- [ ] 冻结最小字段。
- [ ] 冻结已读 / 未读。
- [ ] 冻结通知保留数量或保留周期。

已经冻结的是职责：

> Notification 管“发生过什么”；Pending 管“现在还有什么未解决”。

但 2.0 自己的最终 Schema 尚未完整写出。

**来源：** 待处理中心 v0.3 §7、§19；PRD §53。

**结论 / 对应决策记录：**

---

## DB-05【P1】完全相同内容是否允许多个 Icon Object

- [ ] 冻结相同 SHA-256 的图标是否允许分别保存。
- [ ] 保存时是否提示“内容完全相同”。
- [ ] 用户是否可以坚持保存为两个独立对象。

当前推荐方向：

> 检测并提示，不自动合并。

**来源：** PRD §21.2；Icon Object v0.1 Hash 规则。

**结论 / 对应决策记录：**

---

# 4. Pending Center / 异常恢复

## PEND-01【P1】待处理中心排序规则

- [ ] 默认按什么排序：

例如：

```text
最新出现
最近失败
问题类型
需要用户操作优先
```

**来源：** 待处理中心 v0.3 §21。

**结论 / 对应决策记录：**

---

## PEND-02【P1】是否需要 Priority

- [ ] `pending_issue` 是否真的需要 `priority`。
- 如果不需要，应正式明确删除这个方向，保持轻量。

**来源：** 待处理中心 v0.3 §21。

**结论 / 对应决策记录：**

---

## PEND-03【P1】自动重试策略

- [ ] 哪些 `kind` 可以自动重试。
- [ ] 哪些只能用户主动处理。
- [ ] 自动重试是否需要间隔 / 最大次数。

重点包括：

```text
thumbnail_failed
icon_missing
bookmark_write_failed
```

**来源：** 待处理中心 v0.3 §21。

**结论 / 对应决策记录：**

---

## PEND-04【P1】哪些 Pending 同时产生 Notification

- [ ] 是否所有待处理问题首次出现都通知。
- [ ] 重试失败是否重复通知。
- [ ] 问题成功解决是否产生“恢复成功”通知。

**来源：** 待处理中心 v0.3 §19～§21。

**结论 / 对应决策记录：**

---

## PEND-05【P1】“忽略”机制

- [ ] 哪些问题允许用户忽略。
- [ ] 忽略是永久还是可恢复。
- [ ] 忽略信息保存在哪里。

最典型：

```text
unknown_file
```

**来源：** 待处理中心 v0.3 §21；补充记录 v0.2 §12。

**结论 / 对应决策记录：**

---

## PEND-06【P1】unknown_file 的最终操作集合

已经冻结：

> 未知文件不能自动导入、删除、移动或关联。

仍需明确用户最终能做什么：

- [ ] 导入为新 Icon Object；
- [ ] 删除文件；
- [ ] 忽略；
- [ ] 是否允许尝试关联已有 Icon Object。

**来源：** 补充记录 v0.2 §12；PRD §48。

**结论 / 对应决策记录：**

---

## PEND-07【P1】icon_missing 的管理页面操作

Missing 的基本恢复逻辑已经明确，但 UI / 动作集合仍需收口：

- [ ] 从 `source_url` 重试；
- [ ] 用户重新上传；
- [ ] 重新搜索 Candidate 并覆盖；
- [ ] 删除 / 移入 Trash；
- [ ] 各动作的显示条件。

**来源：** Icon Object v0.1 §15；PRD §18.2。

**结论 / 对应决策记录：**

---

# 5. PIR Search

## SEARCH-01【P0】PIR Search 正式输入模型

- [ ] 冻结统一搜索 API 接受哪些字段。

管理页面可能是：

```text
query
```

浏览器插件可能提供：

```text
title
domain
url
description
favicon metadata
```

需要确定：

> 两种入口如何进入同一套 Search，而不是维护两套搜索 API。

**来源：** PRD §8、§24、§26～§28；浏览器插件记录 v0.4 §4～§6、§29。

**结论 / 对应决策记录：**

---

## SEARCH-02【P0】Local Icon 搜索匹配算法

- [ ] filename 如何参与；
- [ ] 域名如何参与；
- [ ] title / 网站名称如何标准化；
- [ ] 模糊搜索规则；
- [ ] 是否使用 SQLite FTS5；
- [ ] 本地结果如何评分 / 排序。

**来源：** PRD §13、§26、§27；v0.4 §29。

**结论 / 对应决策记录：**

---

## SEARCH-03【P0】Remote Candidate 搜索与排序

- [ ] Source 结果如何排名；
- [ ] 网站自身 favicon 如何排名；
- [ ] 公共 API 如何排名；
- [ ] 多来源结果先分组还是统一评分；
- [ ] 组内排序规则。

当前方向：

> 优先分组，再在组内排序，避免过度复杂总评分。

**来源：** PRD §12～§14；v0.4 §29。

**结论 / 对应决策记录：**

---

## SEARCH-04【P1】URL / Domain 标准化规则

- [ ] `www.` 是否删除；
- [ ] 子域名是否保留；
- [ ] query / fragment 是否参与；
- [ ] URL 输入如何提取域名；
- [ ] 国际化域名如何处理；
- [ ] 特殊端口是否参与。

**来源：** PRD §27、§28。

**结论 / 对应决策记录：**

---

## SEARCH-05【P1】Candidate 同次搜索去重

- [ ] 是否对远端 Candidate 计算临时 Hash 去重。
- [ ] 哪些来源之间做去重。
- [ ] 去重失败 / 无法下载预览时如何处理。

原则已明确：

> Candidate 去重不得自动合并 Local Icon Object。

**来源：** PRD §14。

**结论 / 对应决策记录：**

---

## SEARCH-06【P2】搜索触发节流

- [ ] 输入停止多久触发远端搜索。
- [ ] 是否必须 Enter / 点击才访问网络。
- [ ] 管理页面和插件是否使用相同策略。

**来源：** PRD §8.5。

**结论 / 对应决策记录：**

---

## SEARCH-07【P2】Candidate 默认数量

- [ ] 每个来源默认显示多少。
- [ ] 总候选上限。
- [ ] “查看更多”每次增加多少。

**来源：** PRD §9.3。

**结论 / 对应决策记录：**

---

# 6. Local Icon 与 Remote Candidate

## CAND-01【P0】Candidate 正式数据结构

- [ ] Candidate 最终字段。

至少需要分清：

```text
来源
预览信息
下载地址
suggested_filename
格式
可用于排序的名称 / 域名信息
```

同时必须保持：

> Candidate 不是 Local Icon Object，没有正式 Icon ID，也不正式占用 filename。

**来源：** PRD §5.2、§13；v0.4 §9～§11、§29。

**结论 / 对应决策记录：**

---

## CAND-02【P1】filename 冲突的 UI 形式

规则已经基本冻结：

```text
使用本地
改名保存
强制覆盖
```

仍需确定：

- [ ] 冲突 Candidate 怎么标记；
- [ ] 同名 Local Icon 是否固定展示在旁边；
- [ ] 是否在选择 Candidate 时立即弹出处理；
- [ ] 还是到最终保存时统一处理。

**来源：** v0.4 §12～§16、§29。

**结论 / 对应决策记录：**

---

## CAND-03【P1】插件是否允许直接编辑 suggested_filename

- [ ] 平时就允许编辑；
- [ ] 只在发生冲突时允许编辑；
- [ ] filename 输入规则 / 扩展名是否允许修改。

**来源：** v0.4 §29。

**结论 / 对应决策记录：**

---

# 7. Remote Source

## SOURCE-01【P0】第一批正式支持的 Source 类型

PRD 当前提出：

```text
Git Repository
JSON Catalog
Public API
```

需要明确 MVP 第一批到底支持哪些。

- [ ] Git Repository；
- [ ] JSON Catalog；
- [ ] Public API；
- [ ] 是否一开始只做最少两类。

**来源：** PRD §29、§59.C。

**结论 / 对应决策记录：**

---

## SOURCE-02【P0】Git Source 范围

- [ ] 第一版是否只支持 GitHub；
- [ ] 是否支持 GitLab / Gitea；
- [ ] 是否允许任意 Git HTTP 地址；
- [ ] GitHub 目录如何获取；
- [ ] branch / tag / path 怎么配置。

**来源：** PRD §29、§59.C。

**结论 / 对应决策记录：**

---

## SOURCE-03【P0】Source Provider 最小接口

PRD 当前推荐：

```text
list()
search()
preview()
fetch()
```

- [ ] 是否正式冻结这四个能力。
- [ ] Provider 错误接口 / 超时如何统一表达。

**来源：** PRD §10.2。

**结论 / 对应决策记录：**

---

## SOURCE-04【P0】Source Cache 存哪里

两个方向仍未冻结：

```text
SQLite
vs
JSON / cache 文件
```

需要根据：

- 搜索速度；
- 重建成本；
- 索引数量；
- Schema 复杂度；

做最终选择。

**来源：** PRD §11.3、§20.4。

**结论 / 对应决策记录：**

---

## SOURCE-05【P1】Source Cache 刷新机制

- [ ] 仅手动刷新；
- [ ] TTL；
- [ ] 打开 Source 时检查；
- [ ] 后台轻量刷新；
- [ ] 失败后的旧缓存是否继续可用。

**来源：** PRD §11.3。

**结论 / 对应决策记录：**

---

## SOURCE-06【P1】公共 favicon / API 来源顺序

当前只是推荐：

```text
网站声明 icon
→ /favicon.ico
→ 公共 favicon 服务
→ 其他图标 API
```

仍需明确：

- [ ] 第一批启用哪些；
- [ ] 是否并发；
- [ ] 超时；
- [ ] 单来源失败后是否继续；
- [ ] API Provider URL 的识别 / 切换规则。

**来源：** PRD §12；Icon Object v0.1 §14、§22。

**结论 / 对应决策记录：**

---

# 8. Browser Extension 与 Bookmark Request

## EXT-01【P0】Final Bookmark Request 正式字段

当前流程已经冻结，但请求字段尚未正式定义。

需要明确：

```text
name
description
url
group
selected icon
selected candidate / local icon identity
filename conflict decision
```

- [ ] 正式 JSON Schema；
- [ ] 必填 / 可选；
- [ ] Local Icon 与 Remote Candidate 如何区分。

**来源：** v0.4 §17～§21、§29。

**结论 / 对应决策记录：**

---

## EXT-02【P0】Final Bookmark Payload 正式字段

PIR 落实 Icon Object 后才形成。

需要明确：

```text
name
description
href
group
icon_id
final icon URL
```

- [ ] 哪些字段真正交给 Homepage Adapter；
- [ ] 是否保留 `icon_id` 仅供内部使用。

**来源：** v0.4 §22、§29。

**结论 / 对应决策记录：**

---

## EXT-03【P0】Browser Extension ↔ PIR API

- [ ] 搜索 API；
- [ ] Homepage Group API；
- [ ] Final Bookmark Request API；
- [ ] 重试 / 状态 API；
- [ ] 错误返回格式。

原则：

> 插件只是调用 PIR 能力，不直接接触 Homepage 文件。

**来源：** PRD §24；v0.4。

**结论 / 对应决策记录：**

---

## EXT-04【P0】插件认证与 Token

- [ ] 是否正式采用独立 Extension Token；
- [ ] Token 权限范围；
- [ ] Token 创建；
- [ ] Token 撤销；
- [ ] Token 是否可多枚；
- [ ] 内网 HTTP 场景；
- [ ] HTTPS 场景。

**来源：** PRD §25、§49。

**结论 / 对应决策记录：**

---

## EXT-05【P1】浏览器支持范围

- [ ] Chromium；
- [ ] Chrome；
- [ ] Edge；
- [ ] Firefox；
- [ ] Safari 是否在 MVP。

**来源：** PRD §59.G。

**结论 / 对应决策记录：**

---

## EXT-06【P1】页面 metadata 采集规则

已确定大方向：

```text
URL
title
description
favicon
apple-touch-icon
其他 icon 声明
```

仍需明确：

- [ ] 多个 favicon 怎么选；
- [ ] 相对 URL 怎么解析；
- [ ] 空 description；
- [ ] SPA 动态 title；
- [ ] manifest icon 是否读取。

**来源：** PRD §24.2；v0.4 §3。

**结论 / 对应决策记录：**

---

# 9. Homepage Integration / Bookmark 写入

## HOME-01【P0】Homepage Adapter 精确写入结构

- [ ] 以哪个 Homepage 版本的 `bookmarks.yaml` 格式作为实现基准。
- [ ] Bookmark / Group 的精确 YAML 节点结构。
- [ ] 字段顺序是否需要保持。
- [ ] Round-trip YAML 库选择。

**来源：** PRD §23.4、§23.6、§23.7。

**结论 / 对应决策记录：**

---

## HOME-02【P0】新建分组规则

- [ ] 新分组插入文件什么位置；
- [ ] 同名分组如何判断；
- [ ] 大小写是否敏感；
- [ ] 空分组是否允许；
- [ ] 新建分组失败如何回退。

**来源：** PRD §23.5；v0.4 §17、§23、§29。

**结论 / 对应决策记录：**

---

## HOME-03【P0】重复 URL / 重复 Bookmark

当 URL 已存在时，最终行为仍未冻结：

```text
阻止新增
提示覆盖
允许重复
更新已有
```

当前推荐：

> 检测后交给用户选择，不自动覆盖。

需要正式冻结。

**来源：** PRD §42；v0.4 §29。

**结论 / 对应决策记录：**

---

## HOME-04【P1】Bookmark 名称自动清理

例如：

```text
GitHub · Build and ship software
```

是否自动建议：

```text
GitHub
```

- [ ] 完全不自动处理；
- [ ] 仅给建议；
- [ ] 默认清理但允许用户改回。

**来源：** PRD §44。

**结论 / 对应决策记录：**

---

## HOME-05【P1】Homepage Integration 检测

- [ ] 如何判断“未配置 / 已检测 / 可用 / 错误”；
- [ ] `bookmarks.yaml` 不存在；
- [ ] 目录只读；
- [ ] YAML 已损坏；
- [ ] 权限不足。

**来源：** PRD §23.1、§23.2。

**结论 / 对应决策记录：**

---

## HOME-06【P0】写入事务边界

需要明确一次写入到底怎么完成：

```text
读取
→ 解析
→ 修改
→ 临时文件
→ 校验
→ 备份
→ 原子替换
```

仍需冻结：

- [ ] 哪一步算“成功”；
- [ ] 哪一步失败需要回滚；
- [ ] 原文件被外部同时修改怎么办；
- [ ] 是否在写前再次读取 / 校验。

**来源：** PRD §23.6、§41；v0.4 §23、§29。

**结论 / 对应决策记录：**

---

## HOME-07【P1】Bookmark 写入失败后的备份策略

- [ ] 失败时保留哪些临时文件；
- [ ] 备份保留多少份；
- [ ] 成功后是否清理旧备份；
- [ ] 是否提供手动恢复。

**来源：** PRD §23.6、§41；v0.4 §29。

**结论 / 对应决策记录：**

---

## HOME-08【P0】bookmark_write_failed 的 issue_key

只有在 Final Bookmark Payload 已经形成、Homepage Adapter 写入失败时才产生。

仍需冻结：

- [ ] 使用什么字段组成稳定写入指纹；
- [ ] 是否 SHA-256；
- [ ] 哪些字段参与；
- [ ] 分组变化是否意味着新问题。

**来源：** v0.4 §26、§29。

**结论 / 对应决策记录：**

---

## HOME-09【P0】bookmark_write_failed.context

- [ ] 保存哪些 Final Bookmark Payload 字段；
- [ ] 是否保存 Homepage 目标信息；
- [ ] 重试时哪些信息必须重新读取当前配置；
- [ ] 如何遵守 `context <= 16 KB`。

原则：

> 不保存浏览器最初采集的原始 metadata；保存能够重新执行最终 Bookmark 写入的必要信息。

**来源：** v0.4 §26、§29；Pending 设计。

**结论 / 对应决策记录：**

---

# 10. Icon HTTP / Cache

## HTTP-01【P1】ETag 最终格式

- [ ] 是否直接基于 SHA-256；
- [ ] 是否使用完整 Hash；
- [ ] 是否使用短 Hash；
- [ ] 是否加引号 / 前缀；
- [ ] 各格式是否完全一致。

**来源：** HTTP 缓存记录 v0.2 §19、§22。

**结论 / 对应决策记录：**

---

## HTTP-02【P2】max-age 是否允许设置

当前阶段性方向：

```text
Cache-Control: public, max-age=300
```

仍需明确：

- [ ] 300 秒是否成为默认固定值；
- [ ] 是否提供高级设置。

**来源：** HTTP 缓存记录 v0.2 §9、§22。

**结论 / 对应决策记录：**

---

## HTTP-03【P1】各状态的精确 HTTP 响应

业务语义已经明确：

```text
active + available → 真图
active + missing   → 外部占位图
trashed            → 不正常公开服务
```

仍需实现层冻结：

- [ ] Missing 返回状态码；
- [ ] Missing 占位图缓存头；
- [ ] Trash 返回 404 / 410 / 其他；
- [ ] ETag 怎么处理；
- [ ] HEAD 是否支持。

**来源：** 补充记录 v0.2 §7～§8；HTTP v0.2 §19、§22。

**结论 / 对应决策记录：**

---

## HTTP-04【P1】Homepage 写入前 Icon 健康检查

已经冻结：

> 首次写入 Homepage 必须保证图标 URL 正确可用。

仍需明确：

- [ ] PIR 内部直接验证文件 / DB；
- [ ] 还是实际请求 Icon HTTP API；
- [ ] 检查哪些条件；
- [ ] 失败时 Final Bookmark Request 如何返回。

**来源：** HTTP v0.2 §13～§15、§22；v0.4。

**结论 / 对应决策记录：**

---

## HTTP-05【P2】管理页面 / Thumbnail Cache

- [ ] Thumbnail 是否采用相同 Cache-Control；
- [ ] 管理页面是否绕过公开 Icon Cache；
- [ ] Thumbnail 重建后如何保证管理页及时刷新。

**来源：** HTTP v0.2 §22。

**结论 / 对应决策记录：**

---

# 11. 文件、Thumbnail 与数据完整性

## FILE-01【P1】正式支持的图片格式

PRD 当前建议：

```text
svg
png
jpg/jpeg
webp
gif
ico
avif
```

- [ ] MVP 最终支持范围；
- [ ] 是否允许动画 GIF / WebP；
- [ ] AVIF 是否第一版支持。

**来源：** PRD §38。

**结论 / 对应决策记录：**

---

## FILE-02【P1】Thumbnail 尺寸与生成参数

已经冻结：

```text
WebP
```

尚未冻结：

- [ ] 最大边；
- [ ] WebP quality；
- [ ] alpha；
- [ ] SVG rasterize 规则；
- [ ] GIF 是否取首帧。

**来源：** PRD §37。

**结论 / 对应决策记录：**

---

## FILE-03【P2】自动完整性检查的默认 UI 选项

业务原则已冻结：

> 用户可配置，自动检查保持轻量。

仍可在 UI 阶段确认：

```text
关闭
6 小时
12 小时
24 小时
7 天
```

- [ ] 最终默认选项；
- [ ] 默认值。

**来源：** 补充记录 v0.2 §9。

**结论 / 对应决策记录：**

---

## FILE-04【P2】Trash 默认保留天数

原则已冻结：

> 用户可配置保留天数。

还需 UI / 设置阶段确定：

- [ ] 默认天数；
- [ ] 可选范围；
- [ ] 是否允许“永不自动清理”。

**来源：** 补充记录 v0.2 §10。

**结论 / 对应决策记录：**

---

# 12. URL Fetch 与安全

## SEC-01【P0】SSRF 边界

自托管场景不能简单禁止所有内网地址。

仍需正式冻结：

- [ ] localhost；
- [ ] loopback；
- [ ] link-local；
- [ ] Docker internal network；
- [ ] RFC1918 私网；
- [ ] IPv6 私网 / link-local；
- [ ] DNS Rebinding；
- [ ] 重定向到危险地址。

**来源：** PRD §40、§59.H。

**结论 / 对应决策记录：**

---

## SEC-02【P1】下载文件大小与超时

- [ ] 最大原图大小；
- [ ] 连接超时；
- [ ] 总下载超时；
- [ ] 最大重定向次数；
- [ ] 最大响应体。

**来源：** PRD §39、§40。

**结论 / 对应决策记录：**

---

## SEC-03【P1】文件真实性校验

- [ ] MIME；
- [ ] magic bytes；
- [ ] 扩展名；
- [ ] 三者冲突怎么办；
- [ ] SVG 是否单独验证。

**来源：** PRD §39。

**结论 / 对应决策记录：**

---

## SEC-04【P1】SVG 安全策略

需要单独决定：

- [ ] 是否原样保存；
- [ ] 是否检查 script；
- [ ] 是否清理外部引用；
- [ ] 是否限制 embedded data / foreignObject；
- [ ] Thumbnail 渲染是否使用隔离环境。

**来源：** PRD §39、§59.H。

**结论 / 对应决策记录：**

---

# 13. UI / 管理页面

## UI-01【P1】统一搜索结果的最终展示方式

已经冻结：

```text
Local Icon
+
Remote Candidate
```

仍需 UI 细化：

- [ ] 两组是否上下分区；
- [ ] 本地为空时是否隐藏；
- [ ] Source 分组怎么展示；
- [ ] filename 冲突标记放哪里；
- [ ] “查看更多”如何表现。

**来源：** PRD §9；v0.4。

**结论 / 对应决策记录：**

---

## UI-02【P1】异常 / Pending Center 页面

- [ ] Badge；
- [ ] 分类；
- [ ] 展开详情；
- [ ] Retry；
- [ ] Ignore；
- [ ] Delete；
- [ ] 成功后是否立即从列表消失。

业务原则已冻结，但页面行为尚未正式记录。

**来源：** 待处理中心 v0.3；PRD §36。

**结论 / 对应决策记录：**

---

## UI-03【P2】管理页面信息架构

PRD 中以下仍主要是“建议”：

```text
首页 / 图标
Source
回收站
异常 / Pending
设置
通知
```

- [ ] MVP 最终导航结构；
- [ ] 默认首页显示什么；
- [ ] Source 页面和 Search 页面是否合并入口。

**来源：** PRD §32～§36。

**结论 / 对应决策记录：**

---

# 14. 日志、备份与运行维护

## OPS-01【P1】日志模型

- [ ] 哪些事件写日志；
- [ ] 日志级别；
- [ ] 日志保留；
- [ ] 是否保存到文件；
- [ ] UI 是否查看日志。

建议重点：

```text
应用错误
Source 获取失败
URL 下载失败
Homepage 写入失败
数据完整性异常
```

**来源：** PRD §52。

**结论 / 对应决策记录：**

---

## OPS-02【P1】正式备份 / 恢复流程

备份范围已有方向：

```text
/app/config
/app/icons/objects
```

仍需明确：

- [ ] SQLite 与 objects 如何保证同一时间点一致；
- [ ] Restore 步骤；
- [ ] 缩略图是否恢复后自动补建；
- [ ] Source Cache 是否忽略。

**来源：** PRD §47、§48。

**结论 / 对应决策记录：**

---

## OPS-03【P2】性能指标

目标规模已经有：

> 数万级 Local Icon Object / Source Metadata。

但具体指标尚未冻结：

- [ ] 本地搜索响应目标；
- [ ] 图标 HTTP 响应目标；
- [ ] Source 搜索超时；
- [ ] Candidate 首屏等待时间；
- [ ] 完整检查规模目标。

**来源：** PRD §50。

**结论 / 对应决策记录：**

---

# 15. 可以留到实现阶段再定的参数

以下不建议现在投入太多讨论时间，只需要实现前给出默认值：

- [ ] 搜索 debounce 毫秒数；
- [ ] 每组 Candidate 默认数量；
- [ ] Source Cache TTL；
- [ ] Thumbnail 最大边；
- [ ] WebP quality；
- [ ] HTTP `max-age` 默认值是否最终为 300 秒；
- [ ] 自动完整性检查 UI 默认值；
- [ ] Trash 默认保留天数；
- [ ] 网络请求 timeout；
- [ ] 最大 redirect 数；
- [ ] Notification 历史保留数量；
- [ ] 日志保留天数；
- [ ] 性能目标的具体毫秒值。

这些属于：

> **参数冻结**

而不是：

> **架构重新讨论**

---

# 16. 已经被后续记录解决，不应再次作为主问题讨论

以下事项虽然仍可能出现在旧 PRD 的“待冻结清单”中，但已经被后续记录覆盖。

## RESOLVED-01 Icon ID 长度

已冻结：

```text
I_ + 8 hex
```

永久删除后不维护历史 ID tombstone，只检查当前 SQLite 冲突。

---

## RESOLVED-02 tombstone

已冻结：

> 不建立 deleted-ID / tombstone 表。

---

## RESOLVED-03 filename 全局唯一

已冻结：

> filename 在业务层全局唯一。

---

## RESOLVED-04 filename 大小写

已冻结：

> 大小写不敏感，正式 DB 与物理 filename 统一小写。

---

## RESOLVED-05 Hash 算法

已冻结方向：

```text
SHA-256 完整值
```

Hash 不参与普通 filename 保存冲突判断。

---

## RESOLVED-06 file_status

已冻结：

> `file_status` 持久化，`available / missing`。

不是每次完全实时派生。

---

## RESOLVED-07 Missing 的公开访问

已冻结：

> `active + missing` 不返回普通 404，而是返回统一外部占位图。

---

## RESOLVED-08 Trash 的公开访问

已冻结：

> `trashed` 立即停止正常公开服务；Restore 后同 Icon ID 恢复。

---

## RESOLVED-09 自动完整性检查原则

已冻结：

> 用户可配置周期；自动检查只针对 DB 已知对象做确定路径 exists 检查。

---

## RESOLVED-10 Trash 自动清理原则

已冻结：

> 保留天数用户可配置；到期自动永久删除。

所以旧 PRD 中“是否支持自动清空”不再是架构问题。

---

## RESOLVED-11 永久删除二次确认

已冻结：

> 永久删除必须二次确认。

---

## RESOLVED-12 Unknown File

已冻结：

> 不自动处理，进入待处理中心。

后续只需讨论用户能执行哪些具体动作。

---

## RESOLVED-13 Thumbnail 目录

已冻结：

```text
/app/icons/thumbnails/<icon_id>.webp
```

不使用 16 Bucket。

---

## RESOLVED-14 Thumbnail 缺失

已冻结：

> 管理页面需要缩略图时，缺失则按需自动补建一次；失败进入 Pending Center。

---

## RESOLVED-15 Notification / Pending 的职责

已冻结：

```text
Notification
= 历史：发生过什么

Pending
= 当前：还有什么未解决
```

因此旧 PRD 中“是否保留通知中心”不再作为开放问题。

---

## RESOLVED-16 浏览器插件不直接写 Homepage

已冻结：

```text
Browser Extension
→ PIR API
→ Homepage Adapter
→ bookmarks.yaml
```

---

## RESOLVED-17 PIR Search 统一入口

已冻结：

> 管理页面与浏览器插件共用同一套 PIR Search，不维护两套 Candidate 搜索逻辑。

---

## RESOLVED-18 Local Icon / Remote Candidate 边界

已冻结：

```text
Local Icon
= 已有正式 Icon Object

Remote Candidate
= 尚未保存的外部候选
```

Candidate 只有：

```text
suggested_filename
```

---

## RESOLVED-19 Candidate filename 冲突基本行为

已冻结：

```text
使用本地
改名保存
强制覆盖
```

同 filename 不代表同一图标，不允许自动合并。

---

# 17. 当前最值得优先讨论的 10 项

如果希望继续保持“一次只讨论一个问题”，建议先按这个顺序：

1. [ ] `pending_issue` 最终 Schema；
2. [ ] `icon` 最终 SQLite Schema / Constraints；
3. [ ] PIR Search 正式输入模型；
4. [ ] Local Icon 搜索算法；
5. [ ] Remote Candidate 数据结构与排序；
6. [ ] 第一批 Source 类型 + Source Cache；
7. [ ] Final Bookmark Request；
8. [ ] Final Bookmark Payload；
9. [ ] Homepage Adapter 写入事务 / 重复 URL；
10. [ ] Browser Extension Token / API 权限。

完成这十项以后：

> PIR 2.0 的数据库、搜索、插件、Homepage 主链路基本就会完整闭环。

---

# 18. 当前总体判断

从现有文档来看，2.0 的**产品方向和 Icon Object 底座已经比较稳定**。

当前真正还比较“虚”的主要不是：

```text
Icon ID
文件目录
Trash / Missing
Thumbnail
HTTP Stable URL
```

这些已经有较明确结论。

目前最需要继续细化的是四块：

```text
1. SQLite 最终 Schema
2. PIR Search / Candidate
3. Remote Source
4. Browser Extension → Homepage Bookmark 写入
```

其次才是：

```text
Pending 细节
HTTP 实现参数
安全边界
UI
性能参数
```

因此后续无需重新大范围讨论产品定位，可以直接进入：

> **逐项冻结核心接口与数据结构。**
