# Personal Icon Repository 2.0
# 图标访问与 HTTP 缓存决策记录 v0.2

> 文档类型：增量架构 / 产品决策记录  
> 关联文档：`Personal_Icon_Repository_2.0_Icon_Object与本地存储决策记录_v0.1.md`  
> 用途：后续统一回写 PRD、API 设计与实现文档  
> 状态：阶段性冻结  
> 日期：2026-08-17

---

# 1. 本轮讨论起点

上一份决策记录已经确定：

```text
icon_id
+
filename
↓
根据 Icon ID 首位确定 Bucket
↓
动态推导真实文件路径
```

例如：

```text
icon_id = I_A82F19C3
filename = GitHub.svg
```

得到：

```text
/app/icons/objects/A/GitHub.svg
```

本轮新增讨论主要围绕：

1. 每次请求动态推导路径会不会造成明显性能损耗；
2. 是否值得在数据库中增加 `storage_path`；
3. Homepage 存在大量 Bookmark 时，图标请求会形成什么压力；
4. 浏览器是否会缓存通过 Homepage 加载的图标；
5. 如何兼顾缓存性能与 Icon 内容更新；
6. Icon ID 不变但文件内容变化时，浏览器如何最终获得新内容；
7. Homepage 写入前如何避免首次就缓存错误图标。

---

# 2. 动态路径推导继续保留【冻结】

## 2.1 不因为性能原因增加 storage_path

继续采用：

```text
icon_id
+
filename
↓
拼出确定路径
```

不新增：

```text
storage_path
```

原因：

路径推导本质只是：

```text
1. 从 Icon ID 取首位十六进制字符
2. 与固定目录、filename 进行字符串拼接
```

相对于一次完整的图标请求中的：

- HTTP 处理；
- SQLite 查询；
- 文件系统访问；
- 文件读取；
- 网络传输；

路径字符串拼接的成本非常小，不是主要性能瓶颈。

---

## 2.2 不用冗余字段换取微小性能收益

如果数据库直接保存：

```text
storage_path = /app/icons/objects/A/GitHub.svg
```

虽然可以少一次路径拼接，但会重新引入一致性问题：

```text
filename 修改
↓
storage_path 也必须同步修改
```

因此当前结论：

> **继续采用固定规则动态推导路径，不为了极小的性能收益增加冗余路径字段。**

---

# 3. 图标请求真正需要关注的性能点【冻结方向】

真正需要关注的优先级不是“路径拼接”，而是：

```text
HTTP 请求数量
↓
SQLite 按 Icon ID 查询
↓
文件系统读取
↓
网络传输
```

其中尤其需要利用：

> **浏览器 HTTP Cache**

减少重复访问。

---

# 4. Homepage 大量 Bookmark 的理解【冻结方向】

即使 Homepage 中存在数千个 Bookmark，也不应简单理解为：

```text
页面一打开
↓
同一瞬间向 PIR 发出数千个完全同时的请求
```

实际请求会受到：

- 浏览器图片加载策略；
- 页面可视区域；
- 浏览器连接调度；
- HTTP 连接复用；
- 浏览器缓存；

等因素影响。

因此：

> **不能因为理论上存在数千 Bookmark，就为路径拼接做复杂优化。**

真正需要做的是让 Icon HTTP 接口具备合理的缓存能力。

---

# 5. Homepage 中的图标可以被浏览器缓存【冻结】

即使用户没有直接打开：

```text
https://icons.example.com/I_A82F19C3
```

只要 Homepage 页面引用了该地址：

```text
Homepage
↓
浏览器需要显示图标
↓
浏览器请求 /I_A82F19C3
```

该请求仍然是正常 HTTP 资源请求。

因此浏览器可以缓存它。

是否直接打开图标 URL，与是否能够进入浏览器 HTTP Cache 无关。

---

# 6. PIR 应主动提供 HTTP 缓存信息【冻结】

不能把缓存行为完全交给浏览器自行猜测。

Personal Icon Repository 在返回 Icon 资源时，应明确附带 HTTP 缓存响应信息。

核心采用：

```text
Cache-Control
ETag
```

例如：

```http
Cache-Control: public, max-age=300
ETag: "<当前图标内容版本>"
```

其中：

```text
max-age=300
```

表示浏览器可以在 5 分钟内直接使用缓存。

---

# 7. ETag 的作用【冻结】

ETag 不负责主动通知浏览器。

它的作用是：

> 当浏览器重新向 PIR 验证资源时，帮助服务器判断图标内容是否发生变化。

例如：

```text
第一次：
ETag = AAA

后来图标被覆盖：
ETag = BBB
```

浏览器重新验证后：

### 内容没有变化

```text
ETag 仍然相同
↓
返回 304 Not Modified
↓
浏览器继续使用本地缓存
```

### 内容已经变化

```text
ETag 不同
↓
返回新的图标内容
↓
浏览器更新缓存
```

---

# 8. 缓存有效期内无法主动感知变化【冻结认知】

如果：

```text
Cache-Control: max-age=300
```

那么在这 5 分钟有效期内，浏览器通常直接使用本地缓存。

此时即使 PIR 中：

```text
Icon ID 不变
文件内容已经修改
```

浏览器也无法凭空知道服务器内容发生了变化。

因此：

> **在普通 HTTP 缓存模型下，“完全不请求服务器”和“服务器内容变化后立刻知道”不能同时成立。**

必须接受一个短暂的缓存更新窗口。

---

# 9. 采用 5 分钟短缓存 + ETag【阶段性冻结】

当前推荐策略：

```http
Cache-Control: public, max-age=300
ETag: "<内容版本>"
```

即：

```text
5 分钟内
→ 浏览器直接使用缓存
→ PIR 不处理重复请求

5 分钟后再次需要该资源
→ 浏览器重新验证 ETag
```

如果文件没变：

```text
304
→ 不重新传输图片正文
```

如果文件变化：

```text
200 + 新图标
→ 浏览器替换缓存
```

---

# 10. 为什么不使用超长缓存【冻结】

不建议直接设置：

```text
一天
一周
一年
```

等超长缓存。

原因：

Personal Icon Repository 明确支持：

```text
Icon ID 不变
↓
用户强制覆盖图标内容
```

如果缓存时间过长：

```text
PIR 已经更新
↓
Homepage 很长时间仍显示旧图
```

体验不合理。

---

# 11. 为什么不要求每次都验证【冻结】

也不建议默认：

```http
Cache-Control: no-cache
```

然后每次打开 Homepage 都向 PIR 验证。

虽然这种方式可以更快发现内容变化，但数千 Bookmark 场景下仍可能产生大量：

```text
GET /I_xxx
If-None-Match: ...
```

即使最终大量返回 304，也仍然需要服务器处理请求。

因此当前折中：

> **短时间完全使用缓存，缓存到期后再通过 ETag 验证。**

---

# 12. Icon ID 稳定性优先【冻结】

不采用：

```text
/I_A82F19C3?v=AAA
↓
内容改变
/I_A82F19C3?v=BBB
```

这种通过 URL 版本变化实现永久缓存的方式作为主要外链设计。

原因：

Personal Icon Repository 的核心目标之一是：

> **Icon ID 外链稳定。**

例如 Homepage 中：

```yaml
icon: https://icons.example.com/I_A82F19C3
```

用户覆盖图标内容后，不应该要求同步修改：

```text
bookmarks.yaml
```

因此继续保持：

```text
Icon ID URL 不变
内容允许变化
```

更新问题交给短缓存 + ETag 解决。

---

# 13. 首次写入 Homepage 前必须确认图标正确【冻结】

由于浏览器可能缓存 Icon，首次写入 Homepage 前必须保证图标对象已经正确建立。

正确流程：

```text
浏览器插件 / 管理页面
↓
搜索或获取 Candidate
↓
用户预览
↓
用户确认图标正确
↓
保存到 PIR
↓
PIR 成功创建 Local Icon Object
↓
确认 /I_xxxxxxxx 可以正常返回图标
↓
最后写入 Homepage bookmarks.yaml
```

不得采用：

```text
先写 bookmarks.yaml
↓
再尝试保存 / 修复 Icon
```

---

# 14. Homepage 写入成功的前置条件【冻结】

Homepage Adapter 在写入 Bookmark 前至少应确认：

```text
Icon Object 创建成功
+
本地文件存在
+
Icon ID 访问接口可正常返回资源
```

之后才写：

```yaml
icon: <Icon Base URL>/I_xxxxxxxx
```

这样可以避免：

```text
Bookmark 已经写入
但 Icon 保存失败
↓
Homepage 首次就显示坏图
```

---

# 15. 后期修改允许短暂缓存延迟【冻结】

如果图标已经写入 Homepage，之后用户在 PIR 中：

- 强制覆盖；
- 重新下载恢复；
- 手工替换并确认；

导致：

```text
Icon ID 不变
文件内容变化
```

系统不要求 Homepage 立即更新。

允许：

> **外部引用存在最多约一个缓存周期的显示延迟。**

在当前 5 分钟策略下：

```text
PIR 已修改
↓
Homepage 可能暂时显示旧图
↓
缓存到期
↓
ETag 验证
↓
自动获取新图
```

---

# 16. 用户提示规则【冻结方向】

当用户修改一个已经存在的 Icon Object 内容后，可以显示简短提示：

> **图标已更新。外部引用可能因浏览器缓存延迟数分钟刷新。**

不需要向普通用户解释：

- `Cache-Control`
- `ETag`
- `304`
- 浏览器缓存实现细节

这些只属于底层实现。

---

# 17. 首次正确、后续允许短延迟【核心产品原则】

本轮最终形成一个非常明确的产品原则：

> **首次写入保证正确，后续修改允许存在短暂缓存延迟。**

即：

```text
首次写 Homepage
→ 必须确认图标正确

后期替换图标
→ Icon ID 保持不变
→ 最多等待短缓存周期自然刷新
```

这样不需要为了偶发的即时更新需求，让所有 Icon 每次页面打开都重新验证。

---

# 18. 不需要新增数据库缓存字段【冻结】

HTTP 缓存策略属于：

```text
Icon HTTP Response
```

不是 Icon Object 数据模型的一部分。

因此当前 `icon` 表仍然保持上一份决策记录中的核心字段：

```text
icon_id
filename
content_hash
source_url
status
file_status
trashed_at
```

不新增：

```text
cache_status
cache_expire
storage_path
url_version
```

---

# 19. ETag 来源【待实现细化】

ETag 的具体生成方式暂不在本轮冻结。

后续可以考虑直接利用：

```text
content_hash
```

作为 ETag 的基础。

这样当文件内容变化并重新计算 `content_hash` 时：

```text
ETag 自然变化
```

但以下内容留到实现阶段确定：

- 是否直接暴露完整 Hash；
- 是否使用短 Hash；
- ETag 的具体字符串格式；
- Missing / Trash 状态下如何响应；
- SVG / PNG / WebP 是否采用完全相同策略。

---

# 20. 当前完整访问模型

```text
Homepage
    ↓
浏览器发现 Icon URL
    ↓
缓存是否仍然有效？
    │
    ├─ 是
    │   ↓
    │  直接使用浏览器缓存
    │  PIR 不参与
    │
    └─ 否
        ↓
       请求 /I_xxxxxxxx
        ↓
       SQLite 按 ID 查询
        ↓
       得到 filename
        ↓
       根据 ID 首位推导 Bucket
        ↓
       拼出确定文件路径
        ↓
       ETag 是否匹配？
        │
        ├─ 匹配
        │   ↓
        │  304
        │
        └─ 不匹配 / 无缓存
            ↓
           200 + 图标文件
           + Cache-Control
           + ETag
```

---

# 21. 性能优化优先级

当前明确不优先优化：

```text
路径字符串拼接
```

真正的优化优先级为：

```text
1. 浏览器 HTTP Cache
2. ETag / 304
3. SQLite Icon ID 主键 / 索引查询
4. 文件读取与 HTTP 服务效率
5. 只有实际压测证明有必要时，再考虑内存 ID → filename 缓存
```

不提前增加复杂缓存层。

---

# 22. 后续待细化

1. `max-age=300` 是否最终固定为默认值；
2. 是否允许高级设置调整缓存时间；
3. ETag 是否直接基于 `content_hash`；
4. Icon HTTP API 对 304 的具体实现；
5. 强制覆盖完成后，管理页面是否提供“缓存可能延迟”的提示；
6. Browser Extension 写 Bookmark 前的健康检查方式；
7. Homepage Adapter 如何确认 Icon URL 已可正常访问；
8. Missing Icon 的 HTTP 响应；
9. 浏览器缓存与 Thumbnail 接口是否采用相同规则；
10. 是否需要针对本地管理页面绕过外部 Icon Cache。

---

# 23. 本轮最终结论

## 路径

```text
不保存 storage_path
↓
每次通过 icon_id + filename 动态推导
```

路径拼接成本不是当前性能瓶颈。

## 浏览器缓存

```text
Homepage 引用 Icon URL
↓
浏览器正常使用 HTTP Cache
```

PIR 应主动返回：

```text
Cache-Control
ETag
```

## 推荐缓存策略

```text
约 5 分钟短缓存
+
ETag 验证
```

目标：

```text
减少大量重复 Icon 请求
+
控制内容更新延迟
```

## Icon 内容更新

```text
Icon ID 不变
文件内容可变
```

缓存有效期内浏览器可能仍显示旧内容。

缓存到期后通过 ETag 自动发现变化并刷新。

## Homepage 写入

```text
先确认 Icon 正确并保存成功
↓
确认 Icon ID 可正常访问
↓
再写 bookmarks.yaml
```

## 产品体验

> **首次写入保证正确；后续修改允许存在数分钟缓存更新延迟。**

这是当前 Personal Icon Repository 2.0 在稳定 Icon ID、轻量运行和浏览器缓存之间的折中方案。
