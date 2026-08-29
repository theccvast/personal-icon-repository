# Personal Icon Repository 2.0 决策记录 v0.29

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.28.md`  
> 关联文档：`Personal_Icon_Repository_2.0_决策记录_v0.21.md`、`Personal_Icon_Repository_新架构升级与迁移方案.md`  
> 日期：2026-08-20

---

# 1. 本轮讨论范围

本轮重新校正 PIR Search 与 Source 的概念边界，并开始收口 Git Source 的第一版模型。

重点确认：

- PIR Search、Local Search、Source Search 的关系；
- Browser Extension 提供的网页信息是否属于 Search Source；
- API、Git Repository 等是否都属于 Source；
- Source 与 Provider / Adapter 的职责区别；
- 预置 Git Source 与用户添加 Git Source 是否需要两套模型；
- Source 是否需要类似 Icon ID / Candidate ID 的独立身份体系；
- Git Source 第一版最少需要保存哪些配置；
- Git 仓库 URL、默认分支与搜索目录如何配置；
- Git Source 添加流程中何时选择搜索目录；
- `enabled` 与“是否允许删除”之间的边界。

本轮不讨论：

- Git Source 的具体远程查询实现；
- Source Cache 的刷新与失效机制；
- GitHub API / Git Tree / clone 等具体技术选型；
- Search 排序与 Soft Evaluation 算法；
- Candidate Group 已冻结的数据结构；
- Local Icon Object 保存与生命周期。

---

# 2. PIR Search 只负责“搜索”，不拥有浏览器网页发现能力【冻结】

此前将 `Website Discovery` 直接作为 PIR Search 内部来源的表述过宽。

PIR 本身运行在软件 / 服务端内部，并不天然拥有浏览器当前页面 DOM、当前页面加载状态等浏览器上下文。

因此重新明确：

> **PIR Search 的职责是根据已经获得的搜索信息，在本地和外部可搜索来源中寻找图标。**

Browser Extension 可以读取当前网页，并提供：

```text
URL
Domain
Title
Description
Icon Hints
其他当前网页事实
```

这些属于：

```text
Search Input / Search Context
```

而不是 PIR 自己进行 Website Discovery。

原则：

> **网页事实由拥有浏览器上下文的一侧发现；PIR Search 负责利用这些事实继续搜索和判断。**

---

# 3. Browser Extension 的网页发现结果不是 Source【冻结】

Browser Extension 可以发现：

```text
favicon
apple-touch-icon
页面声明的图标地址
其他 icon_hints
```

这些是插件已经取得的事实或资源线索。

它们进入 PIR 后可以：

- 参与 Search；
- 参与相关性判断；
- 经过验证后形成 Candidate。

但不需要为了这些信息虚构一个：

```text
Website Source
```

因此：

> **Browser Extension 是 Search Context 的提供者，不是 PIR 内部的 Website Search Source。**

---

# 4. PIR Search 的总体结构重新定义【冻结】

当前正式结构调整为：

```text
PIR Search
├─ Local Search
└─ Source Search
```

其中：

## Local Search

搜索已经正式保存的：

```text
Local Icon Object
```

Local Icon Object 是 PIR 自己管理的本地资产，不属于外部 Source。

## Source Search

搜索 PIR 已配置或内置的外部图标发现来源。

例如：

```text
Git Repository
Public / Remote API
JSON Catalog
Favicon Service
未来其他可搜索来源
```

原则：

> **Local 是 PIR 自己已有的资产范围；Source 是 PIR 可以去外部寻找 Candidate 的地方。**

---

# 5. Source 的定义保持宽泛【冻结】

Source 定义为：

> **PIR 可以去哪里寻找图标的外部来源。**

因此以下都可以属于 Source：

```text
Git Repository
Remote / Public API
JSON Catalog
Favicon Service
未来其他结构化图标来源
```

不再把 Source 收缩成只有 Git Repository。

同时：

> **当前只优先细化 Git Source，不代表 API 等来源不属于 Source。**

不同 Source 可以具备完全不同的搜索能力。

---

# 6. Source 与 Provider / Adapter 的职责正式拆分【冻结】

Source 与 Provider 不是同一个概念。

定义：

```text
Source
= 去哪里找

Provider / Adapter
= PIR 怎么操作这种来源
```

例如：

```text
HD Icons
type = git
repository_url = ...
        ↓
Git Provider
        ↓
读取目录 / 搜索 / 获取资源
```

另一个 API Source：

```text
某公共图标 API
type = api
endpoint = ...
        ↓
API Provider
        ↓
Query → Result / No Result
```

因此：

> **Source 是配置实例；Provider / Adapter 是处理某类 Source 的实现代码。**

不要求所有 Provider 都实现完全相同的能力。

---

# 7. 不强迫所有 Source 拥有统一完整接口【冻结】

继续延续此前“各来源按现实能力工作”的原则。

不能为了统一 Source 而强制所有来源都必须支持：

```text
list
search
preview
fetch
```

例如：

Git Source 可能支持：

```text
browse
search
preview
fetch
```

而某个 Remote API 可能天然只有：

```text
search
→ Result / No Result
```

因此统一的是：

```text
Search 输入
Candidate 输出
后续 Soft Evaluation
```

而不是统一每个 Source 内部的检索实现。

---

# 8. 预置 Git Source 与用户 Git Source 使用同一模型【冻结】

例如：

```text
HD Icons
Dashboard Icons
用户添加的 Git 仓库
```

只要本质上都是 Git Repository，就统一使用：

```text
Git Source
+
Git Provider
```

不因为“系统预置”而建立第二套 Source 类型或搜索逻辑。

它们真正的区别主要在配置管理权限：

```text
预置 Source
→ 不允许删除
→ 可以启用 / 禁用

用户 Source
→ 可以删除
→ 可以启用 / 禁用
```

原则：

> **预置只是配置来源不同，不改变 Git Source 的技术身份。**

---

# 9. Source 不再承担同步仓库职责【再次冻结】

第二代架构下 Git Source 只是搜索 / 浏览来源。

添加 Git Source 不意味着：

```text
clone 整个仓库
长期同步
维护远端变化
跟踪远端删除
维护 Ignore / Conflict
```

而是：

```text
注册 Git Source
↓
允许 PIR Search / Source Browser 查询
↓
生成 Remote Candidate
↓
用户明确选择
↓
只获取选中的图标
↓
保存为 Local Icon Object
```

Source 被删除、远端仓库失效或某个远端图标消失：

> **都不影响已经保存的 Local Icon Object。**

---

# 10. Source 不建立类似 Icon ID 的公开身份体系【冻结】

此前提出为 Source 设计独立格式化 ID 的方向没有必要。

区分三个层级：

## Source 数据库主键

只用于内部数据库关联。

可以直接采用普通 SQLite 主键，例如：

```text
sources.id
```

不需要：

```text
S_xxxxxxxx
```

这类对外身份体系。

## Candidate ID

Candidate 在某一次 Search / Candidate Group 中仍可以拥有临时 `candidate_id`。

作用：

> 让前端在当前搜索上下文中准确引用某个候选。

Candidate ID 不长期存在。

## Icon ID

只有 Candidate 被用户正式保存后，才进入 Local Icon Object，并拥有正式、长期使用的 Icon ID。

因此：

```text
Source DB ID
= 内部配置主键

Candidate ID
= 当前候选结果的临时引用

Icon ID
= 正式 Local Icon Object 身份
```

原则：

> **真正需要稳定、正式身份的是 Local Icon Object，不把 ID 体系扩散到所有对象。**

---

# 11. Git Source 第一版最小配置【冻结方向】

当前 Git Source 第一版配置收缩为：

```text
id                  数据库内部主键
name                展示名称
type = git
repository_url      仓库正常网址
search_dirs         搜索目录
enabled             是否启用
builtin             是否系统预置
branch / ref?       可选高级配置
```

其中：

- `id` 不对外设计特殊格式；
- `name` 只是普通展示字段；
- `builtin` 主要决定能否删除；
- `enabled` 决定是否参与正常搜索；
- 不加入任何旧同步字段。

明确不需要：

```text
last_sync_time
last_remote_revision
sync_status
auto_sync
local_path
manifest_path
ignore
conflict
```

---

# 12. repository_url 保存正常仓库网址，不要求 `.git`【冻结】

用户添加 Git Source 时保存正常项目仓库地址，例如：

```text
https://github.com/xushier/HD-Icons
```

不要求用户提供：

```text
https://github.com/xushier/HD-Icons.git
```

PIR / Git Provider 根据普通仓库网址自行推导后续所需的技术地址或 API 地址。

因此：

> **Source 配置保存“仓库是什么”，具体怎么访问属于 Provider 内部实现。**

这样未来即使底层使用：

```text
GitHub API
Git Tree API
其他仓库查询接口
```

也不需要改变用户保存的 Source 配置。

---

# 13. 默认分支自动识别，branch / ref 不作为普通必填项【冻结】

用户添加 Source 时不应被强制要求知道：

```text
main
master
其他默认分支
```

第一版默认流程：

```text
repository_url
↓
PIR 读取仓库信息
↓
自动识别默认分支
↓
使用默认分支
```

`branch / ref` 如底层确有需要，可以保留为可空的高级配置。

默认：

```text
NULL
→ 使用远程默认分支
```

只有以后真正出现“必须指定非默认分支”的需求，再开放高级设置。

原则：

> **默认路径自动工作，不把 Git 技术细节推给普通配置流程。**

---

# 14. Git Source 搜索目录沿用原项目“一级目录选择”思路【冻结方向】

原项目已经能够针对仓库根目录下指定的最高层子目录进行处理。

第二代不再使用它进行“同步”，但可以复用同样的目录选择思路。

旧语义：

```text
选择一级目录
→ 只同步这些目录
```

新语义：

```text
选择一级目录
→ PIR Search 只在这些目录中寻找 Candidate
```

第一版不需要立刻支持任意深度路径规则。

例如：

```text
repo/
├─ svg/
├─ png/
├─ circle/
├─ docs/
└─ screenshots/
```

用户可以选择：

```text
svg
png
circle
```

从而避免把：

```text
docs
screenshots
```

等无关资源纳入搜索范围。

原则：

> **目录配置从“同步范围”改为“搜索范围”。**

---

# 15. search_dirs 必须在添加 Source 流程内完成【冻结】

Git Source 不能先创建完成，再要求用户去其他页面补目录配置。

正式添加流程：

```text
用户填写 Repository URL
↓
PIR 读取仓库基本信息
↓
自动识别默认分支
↓
读取仓库根目录下的一级目录
↓
用户选择参与搜索的目录
↓
确认 / 修改 Source 名称
↓
最终点击添加
↓
Source 正式创建
```

因此：

> **目录选择属于 Source 创建流程本身，而不是创建后的补充配置。**

在最终点击“添加”之前，Source 的基础搜索范围已经确定。

当前暂不进一步冻结：

- 仓库根目录直接存在图标文件时的交互方式；
- 是否提供“一键选择全部一级目录”；
- 是否需要自动推荐可能的图标目录。

这些可在后续 Source UI / Git Search 专题继续确定。

---

# 16. enabled 与删除权限完全分离【冻结】

`enabled` 和“是否允许删除”是两个不同概念。

例如预置 Source：

```text
builtin = true
enabled = false
```

表示：

```text
Source 仍然存在
不能被删除
当前不参与正常 PIR Search
```

用户 Source：

```text
builtin = false
enabled = false
```

表示：

```text
Source 仍然保留
用户以后可以重新启用
同时用户仍然可以选择删除它
```

原则：

> **禁用是临时不使用；删除是移除 Source 配置。**

两者不应混为同一生命周期状态。

---

# 17. 当前 Git Source 模型总结【冻结】

当前第一版可以简化理解为：

```text
Git Source
├─ DB id
├─ name
├─ repository_url
├─ search_dirs
├─ enabled
├─ builtin
└─ branch / ref?（默认自动）
```

它的职责只有：

```text
告诉 PIR：
这是哪个 Git 仓库
去哪些目录里搜索
当前是否参与搜索
```

它不负责：

```text
整库同步
本地镜像
远端生命周期
正式 Icon Object 身份
Candidate 长期保存
```

---

# 18. 本轮对旧表述的修正

本轮正式修正此前容易产生误解的表述：

旧：

```text
PIR Search
├─ Local
├─ Git
├─ Remote API
└─ Website Discovery
```

修正为：

```text
Browser Extension / Management UI
        ↓
Search Input / Search Context
        ↓
PIR Search
├─ Local Search
└─ Source Search
   ├─ Git Source
   ├─ API Source
   ├─ JSON Catalog Source
   ├─ Favicon Service Source
   └─ future sources
```

其中 Browser Extension 发现的网页 Icon Hints：

```text
作为 Search Context / Candidate 线索进入 PIR
```

不再被定义为 PIR 自己拥有的 Website Discovery Source。

---

# 19. 本轮最终冻结结论

本轮形成以下结论：

> **PIR Search 本身只负责搜索，不拥有浏览器网页发现能力。**

> **Browser Extension 负责采集当前网页事实和 Icon Hints，并把它们作为 Search Context 提交给 PIR。**

> **PIR Search = Local Search + Source Search；Local Icon Object 不属于 Source。**

> **Source 的定义保持宽泛，Git Repository、API、JSON Catalog、Favicon Service 等都可以是 Search Source。**

> **Source 是“去哪里找”，Provider / Adapter 是“怎么找”。**

> **预置 Git Source 与用户 Git Source 使用完全相同的 Git Source 模型和 Provider，只在是否允许删除等配置管理权限上存在区别。**

> **Git Source 只是图标发现来源，不再承担任何旧 Library / Sync 仓库职责。**

> **Source 不建立类似 Icon ID 的公开 ID 体系，只保留普通数据库主键；Candidate ID 继续作为当前搜索中的临时引用；正式保存后才拥有 Icon ID。**

> **Git Source 保存正常仓库网址，不要求 `.git`；具体访问地址由 Provider 推导。**

> **默认分支由 PIR 自动识别，branch / ref 不作为普通必填项。**

> **Git Source 的搜索范围第一版沿用原项目“仓库根目录下一级目录选择”的思路。**

> **搜索目录必须在添加 Source 的流程中完成选择，最终点击添加时 Source 配置已经完整。**

> **`enabled` 与删除权限完全独立：禁用表示暂时不参与搜索，删除表示移除 Source。**

---

# 20. 下一步讨论入口

本轮已经基本收口：

```text
Source 是什么
Git Source 最少保存什么
Git Source 怎么添加
```

下一步继续讨论：

> **Git Source 在实际 Search 时，PIR 到底如何读取这些已选择的目录，并在不重新回到“整库同步”的前提下完成轻量搜索。**

重点可继续细化：

- Git Source 是否维护轻量目录索引；
- 搜索时是实时查询还是读取 Source Cache；
- 目录索引什么时候建立；
- Source Cache 什么时候刷新；
- 用户进入 Source Browser 与统一 Search 是否共用同一份索引；
- 远端查询失败时如何处理已有 Cache。
