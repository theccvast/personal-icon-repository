# Personal Icon Repository 2.0 决策记录 v0.17

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.16.md`  
> 关联文档：`Personal_Icon_Repository_2.0_浏览器插件统一搜索与Homepage写入流程决策记录_v0.4.md`、`Personal_Icon_Repository_2.0_未决设计与待讨论事项总清单_v0.1.md`  
> 日期：2026-08-19

---

# 1. 本轮讨论范围

本轮从 PIR Search 主线继续细化，主要确认：

- PIR Search 的统一输入结构；
- 管理页面与浏览器插件如何进入同一套 Search；
- 浏览器插件上报 `icon_hints` 的职责边界；
- `Search Context` 的生命周期与持久化边界；
- Candidate / Candidate Group 的生命周期；
- Candidate 的核心类型如何收缩；
- Candidate ID 的轻量设计方向；
- Candidate 字段如何从正式 `icon` 表反向推导；
- Candidate 与正式 Icon Object 之间的转换边界；
- `preview`、来源显示信息等暂未冻结事项。

本轮不讨论：

- Local Icon 搜索评分算法；
- Remote Provider 的具体实现；
- Candidate 排序算法；
- 浏览器插件具体通信协议；
- Candidate `preview` 的正式数据结构。

---

# 2. PIR Search 继续保持唯一统一入口【冻结】

管理页面与浏览器插件继续共用同一套 PIR Search。

不设计：

```text
Management Search
+
Browser Extension Search
```

两套独立搜索逻辑。

统一方向：

```text
管理页面 ───────┐
                │
浏览器插件 ─────┼──→ PIR Search
                │
其他未来入口 ───┘
```

原则：

> 入口可以提供不同的信息，但进入 Search 核心后必须转换成统一的搜索上下文。

---

# 3. Search Request 采用两层结构【暂定冻结】

统一搜索请求暂定为：

```text
Search Request
├─ query
└─ page_context
```

规则：

```text
query
page_context
```

至少有一个包含有效内容。

其中：

## 3.1 query

表示用户主动输入的搜索内容。

典型来源：

```text
PIR 管理页面搜索框
```

可以是：

```text
github

github.com

https://github.com
```

---

## 3.2 page_context

表示已经掌握的网页上下文。

当前方向：

```text
page_context
├─ url
├─ domain
├─ title
├─ description
└─ icon_hints[]
```

所有字段根据入口和实际采集能力决定是否存在，不要求全部具备。

---

# 4. 管理页面与浏览器插件的输入职责不同，但 Search 核心不区分入口【冻结】

## 4.1 管理页面

管理页面主要提供：

```text
query
```

如果用户输入 URL / Domain，PIR 可以通过 Normalizer 识别并补充成可使用的网页上下文。

例如：

```text
query = https://github.com
```

可整理为：

```text
page_context.url = https://github.com
page_context.domain = github.com
```

具体 URL / Domain 标准化规则留待 SEARCH-04 继续讨论。

---

## 4.2 浏览器插件

浏览器插件主要提供：

```text
page_context
```

例如：

```text
url
domain
title
description
icon_hints
```

插件不需要为了适配 Search API 强行制造一个 `query`。

---

## 4.3 统一原则

进入 Search 核心后，不再依赖：

```text
request_from = management
request_from = extension
```

这类入口身份来决定搜索逻辑。

Search 只处理：

> 当前这一次搜索已经掌握了哪些有效信息。

---

# 5. `icon_hints` 定义为网页图标线索，而不是 Candidate【冻结】

浏览器插件允许具备一部分轻量发现能力。

插件可以把当前页面中已经发现的“可能与图标有关的信息”提交给 PIR，例如：

```text
icon_hints[]
```

这些内容的语义是：

> 插件在当前网页环境中观察到的图标线索。

而不是：

> 已经由插件判定完成的正式 Candidate。

因此：

```text
icon_hints
≠ Candidate
≠ Icon Object
```

插件只负责：

```text
发现
↓
上报
```

PIR Search 负责：

```text
接收线索
↓
继续搜索 / 补充
↓
筛选 / 去重 / 整理
↓
生成 Candidate Group
```

---

# 6. 浏览器插件需要具备双向通信能力，但具体协议后置【冻结边界】

浏览器插件未来需要同时具备：

```text
轻量发现 / 上报能力
+
搜索结果接收 / 展示能力
```

整体职责可以表示为：

```text
浏览器插件
   ↓ Page Context + icon_hints
PIR Search
   ↓
搜索 / 整理 / 筛选
   ↓
Candidate Group
   ↓
浏览器插件
```

但以下内容本轮不展开：

- HTTP / WebSocket / 其他通信方式；
- API 请求与回包结构；
- Candidate 选择后的具体交互协议；
- 插件权限；
- 插件缓存。

这些留到浏览器插件 API / Auth 专题继续讨论。

---

# 7. Search Context 只是一份运行时临时对象【冻结】

`Search Context` 不设计成正式业务数据模型。

它只在一次 Search Request 生命周期中存在：

```text
Search Request
      ↓
Normalize
      ↓
Search Context
      ↓
Local / Website / Remote Search
      ↓
Candidate Aggregation
      ↓
Candidate Group
      ↓
请求结束
```

请求生命周期结束后：

```text
Search Context
→ 可以直接丢弃
```

明确不做：

```text
Search Context SQLite Table
Search Context ID
Search Context 长期历史
Search Context 生命周期管理
```

原则：

> Search Context 是一次搜索的工作材料，不是业务资产。

---

# 8. Search Context 可以被缓存辅助，但缓存不是正式数据【冻结】

未来可以针对：

- Domain；
- Website Discovery；
- Provider Search；
- Candidate 结果；

增加短期缓存以降低重复请求成本。

但缓存仅属于：

> 性能优化。

缓存必须满足：

```text
缓存存在
→ 可以复用

缓存不存在 / 被清空
→ Search 仍然可以正常工作
```

因此：

```text
Cache
≠ Search Context 持久化
≠ 正式 Icon Object 数据
```

---

# 9. PIR Search 当前内部主骨架【冻结方向】

当前统一搜索层按以下逻辑理解：

```text
Search Request
      ↓
Search Normalizer
      ↓
Search Context
      ↓
┌──────────────┬──────────────────┬─────────────────┐
│              │                  │                 │
Local Search   Website Discovery  Remote Provider  ...
│              │                  │
└──────────────┴──────────────────┴─────────────────┘
                       ↓
              Candidate Aggregator
                       ↓
                Candidate Group
```

职责划分：

## Search Normalizer

负责：

- 整理输入；
- 统一格式；
- 形成 Search Context。

不负责：

- Candidate 排序；
- Provider 搜索；
- 最终图标判断。

## Search Provider / Discovery

负责：

> 根据 Search Context 在自己的来源范围内寻找可能结果。

## Candidate Aggregator

负责：

- 汇总；
- 基础筛选；
- 去重；
- 分组；
- 排序。

具体排序算法留待后续。

---

# 10. Candidate 不是持久对象【冻结】

Candidate 定义为：

> 一次搜索过程中的临时结果包装对象，用于描述一个可供用户选择的候选图标。

Candidate 本身：

```text
不进入 SQLite
不拥有长期生命周期
不属于正式 Icon Object
```

Candidate 可以：

```text
引用已有持久化 Icon Object
```

也可以：

```text
描述尚未保存的外部资源
```

因此：

```text
Candidate
≠ Icon Object
```

即使 Candidate 内部引用了一个已经持久化的 `icon_id`，也不改变 Candidate 自己的临时性质。

---

# 11. Candidate Group 同样属于临时搜索结果【冻结】

Candidate Group 只是：

> 当前搜索结果的一组临时 Candidate 集合。

其生命周期跟随当前 Search Result。

不设计：

```text
Candidate Group Table
Candidate Group 长期 ID
Candidate Group 历史记录
```

如未来为了性能保留结果，只属于 Cache 范畴。

---

# 12. Candidate 核心类型收缩为 `local / external`【冻结方向】

原先考虑：

```text
local
website
remote
```

本轮确认：

`website` 和 `remote` 都属于：

> 尚未进入 PIR 正式仓库的外部资源。

从用户选中后的业务处理来看，两者最终都是：

```text
取得外部资源
↓
校验
↓
保存
↓
形成正式 Icon Object
```

因此 Candidate 核心类型收缩为：

```text
type = local

type = external
```

含义：

## local

```text
Candidate 引用一个已经存在的正式 Icon Object
```

## external

```text
Candidate 描述一个尚未进入 PIR 的外部资源
```

网页发现结果不再成为一种特殊 Candidate Type。

它只表示：

> 这个 external Candidate 是从当前网页发现出来的。

---

# 13. Candidate ID 采用轻量临时短 ID【冻结方向】

Candidate 虽然不是持久对象，但在一次搜索结果中仍然需要有可引用的临时身份。

当前方向：

```text
CAND_0000
CAND_0001
CAND_0002
...
```

原则：

- `CAND_` 作为 Candidate 临时身份前缀；
- 后缀使用固定四位短序号；
- 在一次搜索结果中递增；
- Search Result 生命周期结束后即可失效；
- 下一次搜索可以重新从起始序号生成；
- 不要求全局唯一；
- 不进入数据库。

四位序号采用：

```text
十进制
或
十六进制
```

均可满足需求。

当前倾向：

```text
四位十六进制
```

但该选择属于轻量实现参数，不上升为核心架构约束。

---

# 14. Candidate 字段必须从正式 `icon` 表反向推导【冻结】

Candidate 不能凭空建立一套与正式 Icon Object 无关的数据体系。

当前正式 `icon` 核心字段为：

```text
icon_id
filename
content_hash
source_url
status
file_status
trashed_at
```

因此 Candidate 应围绕：

> 如果用户选择了这个 Candidate，它最终如何进入 / 引用正式 Icon Object？

反向设计。

原则：

```text
Candidate
不是一套平行资源模型
```

而是：

> Search 阶段对“已有 Icon Object”或“可能成为 Icon Object 的外部资源”的临时包装。

---

# 15. Candidate 当前最小字段方向【冻结方向】

当前建议 Candidate 第一版收敛为：

```text
Candidate
├─ candidate_id
├─ type
├─ name
├─ icon_id                # local 时使用
├─ source_url             # external 时使用
├─ suggested_filename     # 可选
├─ content_hash           # 可选
└─ metadata               # 可选
```

其中：

```text
type = local
→ icon_id 必须可用


type = external
→ source_url 必须可用
```

其他字段根据实际搜索结果决定是否存在。

---

# 16. `name` 只用于 Candidate 展示【冻结】

Candidate 的：

```text
name
```

表示：

> 搜索结果中给用户看的临时显示名称。

它不是最终 `icon.filename`。

例如：

```text
name = GitHub
```

并不意味着保存后正式 filename 必须是：

```text
GitHub
```

原则：

```text
Candidate.name
≠ icon.filename
```

---

# 17. `suggested_filename` 作为保存前建议值【冻结方向】

对于 external Candidate，可以提供：

```text
suggested_filename
```

例如：

```text
github.svg
```

该字段只是：

> Candidate 根据远端资源信息提供给保存流程的建议 filename。

真正保存时仍需经过：

```text
用户确认 / 修改
↓
filename 规范化
↓
全局 UNIQUE 冲突检查
↓
形成正式 icon.filename
```

Candidate 不提前占用正式 filename。

---

# 18. `source_url` 与正式 icon 表直接对齐【冻结】

对于 external Candidate，真正核心的来源信息是：

```text
source_url
```

它表示：

> 当前 Candidate 对应的外部图标资源实际可取得地址。

当 Candidate 最终成功保存为新的 Icon Object 时：

```text
Candidate.source_url
          ↓
Icon Object.source_url
```

因此 Candidate 核心模型不需要为了不同 Provider 强制增加：

```text
provider_id
remote_id
website_id
source_ref
```

这类额外来源身份。

只要最终存在可取得资源的 `source_url`，就已经满足当前 Icon Object 持久化所需的来源信息。

---

# 19. “发现来源”与 `source_url` 必须区分【冻结】

如果 UI 希望告诉用户：

```text
来自当前网页
来自 Simple Icons
来自某公共 API
```

这属于：

> Candidate 是在哪里被发现的。

它不等于：

```text
icon.source_url
```

因此该信息当前只建议作为：

```text
metadata
```

中的辅助展示内容，例如：

```text
metadata.source_label = Simple Icons
```

它不作为正式 Icon Object 核心字段持久化。

如果未来确认“发现来源”在 Icon Object 保存后仍有长期业务价值，应重新评估正式 `icon` Schema，而不是让 Candidate 私自维护一套长期来源字段。

---

# 20. `content_hash` 在 Candidate 中只允许作为可选事实【冻结】

Candidate 可以带：

```text
content_hash
```

但前提是：

> 搜索流程已经实际取得资源并计算过 Hash。

如果搜索阶段没有下载实际资源：

```text
content_hash
→ 可以不存在
```

真正保存时仍应基于实际写入文件重新确认：

```text
SHA-256
```

因此 Candidate 的 Hash 只能作为：

> 已知的辅助事实。

不能直接替代正式保存阶段的内容确认。

---

# 21. `status / file_status / trashed_at` 不进入 Candidate【冻结】

正式 `icon` 表中的：

```text
status
file_status
trashed_at
```

属于正式 Icon Object 生命周期字段。

Candidate 不管理正式生命周期，因此不需要携带这些字段。

external Candidate 真正保存成功后，由正式保存流程生成对应状态。

当前正常新建对象默认方向仍为：

```text
status = active
file_status = available
trashed_at = NULL
```

这些属于 Icon Object 保存层责任，不属于 Search / Candidate 责任。

---

# 22. Local Candidate 与已有 Icon Object 的关系【冻结】

Local Candidate 只负责引用已有对象：

```text
Local Candidate
      ↓
icon_id
      ↓
Existing Icon Object
```

用户选择 Local Candidate 后：

```text
直接使用已有 Icon Object
```

不需要：

- 下载；
- 创建新对象；
- 生成新 Icon ID；
- 重新保存；
- 重新建立来源信息。

---

# 23. External Candidate 保存后才真正成为 Icon Object【冻结】

External Candidate 的生命周期：

```text
External Candidate
      ↓ 用户选择
取得 source_url 对应资源
      ↓
验证 / 规范化
      ↓
确认 filename
      ↓
计算 / 确认 content_hash
      ↓
正式保存
      ↓
生成 Icon ID
      ↓
创建 Icon Object
```

因此：

```text
搜索到
≠ 已保存

Candidate 存在
≠ Icon Object 存在
```

原则：

> 搜索本身不能污染正式仓库；只有用户最终选择并完成保存流程后，外部资源才进入持久业务层。

---

# 24. Search / Candidate / Icon Object 三层生命周期正式分离【冻结】

当前主线可以明确分为：

```text
临时输入 / 工作层
────────────────
Search Request
Search Context

        ↓

临时搜索结果层
────────────────
Candidate
Candidate Group

        ↓ 用户选择

正式持久业务层
────────────────
Icon Object
File
Thumbnail
SQLite Record
```

其中：

```text
Search Request / Search Context
→ 请求生命周期

Candidate / Candidate Group
→ 搜索结果生命周期

Icon Object
→ 正式仓库业务生命周期
```

三者不混用。

---

# 25. `preview` 暂不进入 Candidate 核心冻结模型【暂缓】

Candidate 如何向管理页面 / 浏览器插件提供预览，目前尚未完全明确。

可能方向包括：

```text
Local Candidate
→ 根据 icon_id 获取现有 Thumbnail

External Candidate
→ 使用 source_url
→ 或未来独立 preview_url
→ 或 PIR Proxy / Cache
```

目前不提前冻结：

```text
preview
preview_url
preview_resource
```

等具体字段。

原则：

> 先保证 Candidate 能正确指向真实资源，再单独讨论 Candidate 的预览传输方式。

---

# 26. Candidate 的 metadata 保持完全轻量【冻结方向】

`metadata` 用于承载：

> 搜索阶段已经知道、但不是 Candidate 核心业务关系的数据。

例如可能包括：

```text
format
mime_type
width
height
source_label
网页 rel / sizes
Provider 辅助信息
```

但：

- 不要求所有 Candidate 都存在；
- 不定义为严格完整 Schema；
- 不允许依赖 metadata 建立正式 Icon Object 的核心身份关系；
- 有就使用，没有也不影响 Candidate 成立。

---

# 27. 本轮对旧待讨论清单的影响

旧待讨论清单中的：

```text
SEARCH-01【P0】PIR Search 正式输入模型
```

本轮已经得到较明确结论，可以视为：

> 主体冻结，后续只剩具体 API Schema / 参数格式实现化。

同时：

```text
SEARCH-03 Remote Candidate 搜索与排序
```

需要在后续文档中逐渐调整表述，因为本轮已经把 Candidate 核心类型从：

```text
Local Icon / Remote Candidate
```

进一步抽象为：

```text
Local Candidate / External Candidate
```

其中：

- Website Discovery；
- Remote Provider；
- Public API；

都只是 External Candidate 的发现来源。

---

# 28. 本轮最终冻结结论

## Search Request

```text
query
+
page_context
```

两者至少有一个有效。

---

## Page Context

当前方向：

```text
url
domain
title
description
icon_hints[]
```

其中 `icon_hints` 只是网页图标线索，不是 Candidate。

---

## Search Context

```text
一次搜索请求中的临时运行时对象
```

不持久化，不进入 SQLite。

---

## Candidate

```text
临时搜索结果对象
```

不持久化，可以引用已经持久化的 Icon Object。

---

## Candidate Type

```text
local
external
```

Website / Provider 不再成为核心 Type。

---

## Candidate ID

```text
CAND_ + 四位短序号
```

一次搜索内递增，结果生命周期结束后失效。

当前倾向四位十六进制，但不作为架构强约束。

---

## Candidate 与 Icon Object 的关系

Candidate 字段必须从正式 `icon` Schema 反向推导。

当前 Candidate 最小方向：

```text
candidate_id
type
name
icon_id            # local
source_url          # external
suggested_filename  # optional
content_hash        # optional
metadata            # optional
```

---

## 正式持久化

```text
Local Candidate
→ 直接使用已有 Icon Object

External Candidate
→ 用户选择后才进入保存流程
→ 最终创建 Icon Object
```

---

# 29. 下一阶段建议继续讨论

本轮已经基本完成：

```text
SEARCH-01 PIR Search 正式输入模型
+
Candidate 临时数据边界
```

下一阶段建议继续沿 Search 主线，而不是跳回插件通信细节。

优先顺序建议：

1. **Local Icon 搜索匹配算法**；
2. Search Context 中 query / title / domain 等信息如何参与 Local Search；
3. Local Candidate 的基础排序；
4. External Source / Website Discovery 如何消费 Search Context；
5. External Candidate 的去重与分组；
6. Candidate `preview` 模型；
7. Candidate Group 的最终返回结构；
8. 最后再回到浏览器插件 Search API / 通信细节。

当前最适合下一轮正式进入：

> **SEARCH-02：Local Icon 搜索匹配算法。**
