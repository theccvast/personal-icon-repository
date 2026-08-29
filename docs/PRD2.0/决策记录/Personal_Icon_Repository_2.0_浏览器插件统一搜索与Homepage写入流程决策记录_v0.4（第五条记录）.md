# Personal Icon Repository 2.0
# 浏览器插件、统一搜索与 Homepage 写入流程决策记录 v0.4

> 文档类型：阶段性架构 / 产品决策记录  
> 关联文档：`Personal_Icon_Repository_2.0_缩略图与待处理中心补充决策记录_v0.3.md`  
> 关联文档：`Personal_Icon_Repository_2.0_PRD_v0.1.md`  
> 用途：冻结浏览器插件采集流程、PIR 统一搜索与候选结果模型、Local Icon / Remote Candidate 边界、filename 冲突处理，以及 Homepage Bookmark 写入主流程  
> 状态：本轮讨论结论整理  
> 日期：2026-08-17

---

# 1. 本轮讨论范围

本轮主要围绕浏览器插件场景展开，补充明确：

- 浏览器插件负责采集哪些网页信息；
- 插件与 PIR 之间如何交互；
- 插件是否自己拥有独立 Candidate 搜索机制；
- PIR 管理页面和浏览器插件是否共用同一套搜索服务；
- 本地图标和远端候选如何同时展示；
- Candidate 的 `filename` 与 Local Icon Object 的正式 `filename` 如何区分；
- 远端 Candidate 与本地正式图标发生 filename 冲突时如何处理；
- 用户最终确认 Bookmark 数据以后，PIR 如何落实图标；
- 最终 Bookmark Payload 如何交给 Homepage Adapter；
- `bookmark_write_failed` 为什么暂时不能脱离 Bookmark 写入流程单独设计。

---

# 2. 浏览器插件的定位【冻结】

浏览器插件不是一个独立图标管理系统。

它的定位是：

> 当前网页场景下的 PIR 采集与 Bookmark 提交入口。

浏览器插件负责：

1. 获取当前网页基本信息；
2. 将网页信息提交给 PIR；
3. 展示 PIR 返回的图标搜索结果；
4. 展示 Homepage 可用分组；
5. 让用户确认 / 修改 Bookmark 字段；
6. 让用户选择最终图标；
7. 将最终确认结果提交给 PIR。

浏览器插件不直接：

- 修改 `bookmarks.yaml`；
- 操作 PIR 数据卷；
- 创建 Local Icon Object 数据库记录；
- 自己维护另一套独立图标搜索算法。

---

# 3. 浏览器插件首次采集的信息【冻结方向】

用户点击浏览器插件后，插件自动读取当前网页的基础信息。

当前至少包括：

```text
网站名称 / title
网站描述 / description
当前 URL
域名
favicon
apple-touch-icon（如有）
其他后续确认需要的网页图标信息
```

这些信息属于：

> 初始采集值。

并不是最终 Bookmark 数据。

---

# 4. 插件向 PIR 发起搜索请求【冻结】

浏览器插件取得网页信息以后，将这些信息交给 PIR。

PIR 根据：

```text
网站名称
域名
URL
description
网页图标信息
```

进行统一图标搜索。

同时 PIR 还需要返回：

```text
Homepage 当前已有分组
```

供插件界面选择。

因此插件一次打开后的核心数据来源可以理解为：

```text
网页采集信息
↓
PIR

PIR 返回：
图标搜索结果
+
Homepage 分组
```

---

# 5. PIR 只有一套统一搜索能力【冻结】

浏览器插件不单独建立 Candidate 搜索算法。

PIR 管理页面搜索框与浏览器插件共用：

> 同一套 PIR Search。

也就是说：

```text
PIR Search
    │
    ├── 管理页面搜索框
    │
    └── 浏览器插件
```

两边只是输入来源和 UI 不同。

---

# 6. 管理页面与浏览器插件的差异【冻结】

## 管理页面

用户主动输入：

```text
github
github.com
https://github.com
```

PIR Search 返回统一搜索结果。

## 浏览器插件

插件不要求用户手动输入搜索词。

插件自动使用当前网页采集到的：

```text
title
domain
url
description
favicon 等
```

作为搜索上下文。

因此：

> 浏览器插件本质上是自动为 PIR Search 提供搜索条件。

---

# 7. 搜索结果统一包含本地与远端【冻结】

PIR Search 返回的图标选择结果，应区分：

```text
Local Icon
Remote Candidate
```

界面可以统一放在同一个“图标选择”区域中，但数据模型必须明确区分。

例如：

```text
图标选择

本地已有
[ Local A ] [ Local B ]

远端候选
[ Remote C ] [ Remote D ] [ Remote E ]
```

如果本地没有匹配结果：

```text
不显示“本地已有”区域
```

只展示远端候选。

---

# 8. 本地图标为什么出现【冻结】

本地图标是否出现在候选区域：

> 不以 filename 是否相同作为判断依据。

本地图标是 PIR Search 的正常搜索结果。

例如当前网页为 GitHub：

```text
title = GitHub
domain = github.com
```

PIR Search 可以根据统一搜索规则找出：

```text
本地已有 GitHub 图标
其他与 GitHub 相关的 Local Icon
```

并与远端 Candidate 一起返回。

---

# 9. Local Icon 与 Candidate 的概念边界【冻结】

本地图标不是 Candidate。

## Local Icon

已经存在于本地 SQLite 和数据卷：

```text
Local Icon Object
→ 已有正式 Icon ID
→ 已有正式 filename
→ 可直接使用
```

## Remote Candidate

仍处于发现 / 预览阶段：

```text
Remote Candidate
→ 尚未成为 Local Icon Object
→ 没有正式 Icon ID
→ 没有正式 filename 占用
```

因此界面层可以统一叫：

> 图标选择结果。

但数据层仍应区分：

```text
local_icons
remote_candidates
```

---

# 10. Candidate 的 filename 定义【冻结】

Remote Candidate 不拥有正式 `filename`。

Candidate 只有：

```text
suggested_filename
```

例如：

```text
suggested_filename = github.svg
```

其含义只是：

> 如果用户最终选择保存这个 Candidate，系统建议使用这个文件名。

只有 Candidate 真正被保存为 Local Icon Object 后：

```text
suggested_filename
↓
冲突检查 / 用户确认
↓
正式 filename
```

正式 `filename` 才成立。

---

# 11. filename 占用规则【冻结】

只有已经保存的 Local Icon Object 才真正占用 filename。

因此：

```text
Remote Candidate A
suggested_filename = github.svg

Remote Candidate B
suggested_filename = github.svg
```

本身不是冲突。

它们都还没有创建 Local Icon Object。

真正的冲突只发生在：

```text
Remote Candidate.suggested_filename
vs
SQLite 中已经存在的 Local Icon Object.filename
```

---

# 12. 搜索结果中的 filename 冲突提示【冻结】

PIR Search 返回 Remote Candidate 时，可以同步判断：

```text
该 Candidate.suggested_filename
是否已经被本地 Local Icon Object 占用
```

如果已占用：

```text
Remote Candidate
→ 标记“本地存在同名图标”
```

同时应能明确关联到对应的本地 Local Icon Object。

目的不是自动判断二者内容相同，而是：

> 让用户在真正点击保存之前就知道 filename 冲突。

---

# 13. 同 filename 不等于同一个图标【冻结】

必须明确：

```text
同 filename
≠
内容相同
≠
同一个 Icon Object
```

例如：

```text
本地：
home.svg

远端：
home.svg
```

两者可能视觉内容完全不同。

因此 filename 冲突只能触发：

> 用户选择。

不能自动合并、自动替换或自动判断为同一对象。

---

# 14. 远端 Candidate filename 冲突时的处理【冻结】

当用户选中一个 Remote Candidate，而其 `suggested_filename` 已经被本地 Local Icon Object 占用时：

提供三个方向：

```text
使用本地
改名保存
强制覆盖
```

---

## 14.1 使用本地

放弃当前 Remote Candidate。

直接使用发生 filename 冲突的本地 Local Icon Object：

```text
使用现有 Icon ID
```

不下载远端文件。

不创建新 Icon Object。

---

## 14.2 改名保存

用户修改 Candidate 的 `suggested_filename`。

例如：

```text
github.svg
↓
github-alt.svg
```

再次确认不存在全局 filename 冲突后：

```text
保存为新的 Local Icon Object
→ 生成新的 Icon ID
```

---

## 14.3 强制覆盖

用户明确选择：

```text
使用当前 Remote Candidate 内容
覆盖本地同 filename Icon Object
```

按照已冻结规则：

```text
保留原 Icon ID
保留原 filename
替换原始文件
重新计算 SHA-256
重新生成缩略图
```

---

# 15. 本地图标选择后的处理【冻结】

如果用户直接选择 PIR Search 返回的 Local Icon：

```text
直接使用现有 Icon ID
```

不需要：

- 再下载；
- 再创建 Local Icon Object；
- 再生成 Icon ID；
- 再走 filename 冲突流程。

---

# 16. 远端 Candidate 无冲突时【冻结】

如果用户选择 Remote Candidate，并且：

```text
suggested_filename
```

没有与本地正式 filename 冲突：

```text
保存 Candidate
↓
创建新的 Local Icon Object
↓
生成新的 Icon ID
↓
得到正式 filename
```

---

# 17. 浏览器插件中的 Bookmark 确认界面【冻结方向】

浏览器插件内部负责让用户完成最终确认。

当前需要展示：

```text
网站名称
网站描述
网站地址
Homepage 分组
图标选择区域
```

分组需要支持：

```text
选择已有分组
新建分组
```

图标区域展示：

```text
Local Icon 搜索结果
+
Remote Candidate 搜索结果
```

用户完成确认后点击最终保存按钮。

---

# 18. 浏览器采集值与最终 Bookmark 数据的关系【冻结】

浏览器插件最初采集的：

```text
title
description
url
domain
favicon
```

只是初始建议值。

最终提交给 PIR 的 Bookmark 信息以：

> 用户最终确认后的值

为准。

因此浏览器原始 metadata 与最终 Bookmark 内容必须区分。

---

# 19. Final Bookmark Request【冻结】

用户在插件中完成：

```text
网站名称
描述
URL
分组
最终图标选择
```

后点击保存。

插件提交给 PIR 的这一笔数据定义为：

> Final Bookmark Request

此时图标可能是：

```text
已有 Local Icon ID
```

也可能仍然是：

```text
用户最终选择的 Remote Candidate
```

因此此时还不一定存在最终公开 Icon URL。

---

# 20. PIR 接收 Final Bookmark Request 后的处理【冻结】

PIR 收到最终请求后：

```text
Final Bookmark Request
↓
落实最终图标
```

## 如果选择 Local Icon

```text
直接取得现有 Icon ID
```

## 如果选择 Remote Candidate

```text
检查 filename 冲突
↓
按用户确认策略处理
↓
保存为 Local Icon Object
或
覆盖既有 Local Icon Object
↓
得到最终 Icon ID
```

---

# 21. filename 最终正确性仍由 PIR 保证【冻结】

插件界面的 filename 冲突提示主要用于：

> 提前阻断和改善用户体验。

真正正式创建 / 覆盖 Local Icon Object 时：

> PIR 后端仍然必须再次确认 SQLite 中的 filename 全局唯一状态。

不能只依赖插件之前看到的搜索结果。

原因：

在用户确认期间，本地数据可能已经发生变化。

最终数据库约束仍然是唯一性的最后保证。

---

# 22. Final Bookmark Payload【冻结】

只有 PIR 完成最终图标落实以后，才能形成真正准备写入 Homepage 的：

> Final Bookmark Payload

此时至少已经确定：

```text
最终网站名称
最终描述
最终 URL
最终 Homepage 分组
最终 Icon ID
最终公开 Icon URL
```

例如：

```text
icon_id = I_A82F19C3
↓
公开 URL = /I_A82F19C3
```

PIR 将 Candidate / Local Icon 选择结果替换成最终可写入的 Icon URL。

---

# 23. Homepage Adapter 写入流程【冻结方向】

Final Bookmark Payload 交给 PIR 内部 Homepage Adapter。

Homepage Adapter 负责：

```text
读取当前 bookmarks.yaml
↓
创建备份
↓
解析 YAML
↓
定位目标分组
↓
必要时创建新分组
↓
插入最终 Bookmark
↓
安全写回
```

浏览器插件不直接参与文件操作。

---

# 24. 整体 Bookmark 写入主流程【冻结】

```text
用户点击浏览器插件
↓
插件采集网页基本信息
↓
插件请求 PIR
↓
PIR Search
↓
返回：

Local Icon
+
Remote Candidate
+
Homepage Groups
↓
插件展示 Bookmark 确认界面
↓
用户确认 / 修改：

网站名称
描述
URL
分组
图标
↓
提交 Final Bookmark Request
↓
PIR 落实最终图标
↓
得到最终 Icon ID / Icon URL
↓
生成 Final Bookmark Payload
↓
Homepage Adapter
↓
备份 + 修改 bookmarks.yaml
↓
完成
```

---

# 25. 统一搜索结果处理流程【冻结】

可以压缩为：

```text
PIR Search
↓
统一搜索结果
        │
        ├── Local Icon
        │      ↓
        │   直接使用
        │
        └── Remote Candidate
               ↓
          检查 suggested_filename
               ↓
        ┌───────┴────────┐
        │                │
     无冲突            有冲突
        │                │
   保存新对象       使用本地
                    / 改名保存
                    / 强制覆盖
```

---

# 26. bookmark_write_failed 暂不继续独立细化【冻结方向】

本轮讨论确认：

> `bookmark_write_failed` 不能脱离 Bookmark 写入流程单独设计。

在 Final Bookmark Payload 和 Homepage Adapter 写入边界没有明确之前，直接决定：

```text
issue_key
context
```

属于过早设计。

当前已经明确：

如果 Homepage Adapter 在：

```text
Final Bookmark Payload
```

已经形成之后写入失败，那么待处理事项记录的应该是：

> 已经完成图标落实、只剩 Homepage 写入尚未完成的那一笔最终写入数据。

不应该保存浏览器最初采集的原始 metadata。

具体稳定指纹和 `context` 结构留待下一轮单独冻结。

---

# 27. 当前已明确的职责边界

## Browser Extension

```text
采集网页
展示 PIR 搜索结果
选择 Homepage 分组
允许用户确认 Bookmark 字段
提交 Final Bookmark Request
```

## PIR Search

```text
统一服务管理页面和浏览器插件
搜索 Local Icon
搜索 Remote Candidate
返回统一图标选择结果
标记 filename 冲突
```

## Icon Object 保存层

```text
Local Icon 直接复用
Remote Candidate 正式保存
filename 冲突处理
生成 / 保留 Icon ID
```

## Homepage Adapter

```text
接收 Final Bookmark Payload
备份
解析
写入 bookmarks.yaml
```

---

# 28. 本轮最终结论

## 搜索

```text
只有一套 PIR Search
```

管理页面与浏览器插件共用。

## 图标结果

```text
Local Icon
+
Remote Candidate
```

统一展示，但概念和处理逻辑保持分离。

## Local Icon

```text
已有正式 Icon ID
已有正式 filename
选择后直接使用
```

## Remote Candidate

```text
只有 suggested_filename
没有正式 Icon ID
不占用 filename
```

真正保存时才成为 Local Icon Object。

## filename 冲突

只发生于：

```text
Remote Candidate.suggested_filename
vs
Local Icon Object.filename
```

冲突后：

```text
使用本地
改名保存
强制覆盖
```

不得因为同名自动合并。

## 浏览器插件

```text
采集网页
↓
请求 PIR Search
↓
展示搜索结果 + Homepage 分组
↓
用户最终确认
↓
提交 Final Bookmark Request
```

## PIR

```text
落实最终 Icon Object
↓
生成最终 Icon URL
↓
形成 Final Bookmark Payload
↓
交给 Homepage Adapter
```

## Homepage Adapter

```text
读取
备份
解析
插入
写回 bookmarks.yaml
```

---

# 29. 后续仍需进一步冻结

下一阶段建议逐项讨论，不一次性展开：

1. PIR Search 的正式输入模型；
2. 搜索结果分组和排序规则；
3. Local Icon 搜索匹配算法；
4. Remote Candidate 搜索与排序规则；
5. filename 冲突结果在 UI 中如何具体呈现；
6. Remote Candidate 在插件中是否允许直接修改 `suggested_filename`；
7. Final Bookmark Request 的正式字段；
8. Final Bookmark Payload 的正式字段；
9. 新建 Homepage 分组的写入规则；
10. Homepage 中重复 URL / 重复书签的处理规则；
11. `bookmark_write_failed` 的稳定指纹生成规则；
12. `bookmark_write_failed.context` 的最终结构；
13. Homepage Adapter 写入成功 / 失败的事务边界；
14. 写入失败后备份如何保留 / 回滚；
15. 浏览器插件与 PIR API 的权限边界。

以上内容留待后续逐项冻结。
