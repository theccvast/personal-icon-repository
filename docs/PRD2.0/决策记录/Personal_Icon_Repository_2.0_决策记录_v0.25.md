# Personal Icon Repository 2.0 决策记录 v0.25

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.24.md`  
> 日期：2026-08-19

---

# 1. 本轮讨论范围

本轮继续承接浏览器扩展与 Homepage 写入链路，重点冻结：

- Homepage Bookmark 表单是否需要动态生成；
- Homepage Adapter 如何决定 Bookmark 插入位置；
- 是否支持排序与重排；
- `bookmarks.yaml` 的安全写入与失败恢复思路；
- PIR 持久化工作区与 Homepage 配置目录的边界；
- Homepage 配置目录的挂载要求；
- Browser Extension 与 PIR 内部 Homepage Adapter 的职责区分；
- 二者之间的主次关系。

本轮不重新讨论：

- Candidate Search；
- Candidate Group；
- Save Preflight；
- Icon Object 保存事务；
- Homepage Bookmark 各字段的最终详细 Schema；
- 未来是否扩展到 `settings.yaml`、`services.yaml` 等具体能力。

---

# 2. Homepage Bookmark 表单采用固定结构【冻结】

Homepage 的 `bookmarks.yaml` 可配置项本身是明确、稳定的。

因此 Browser Extension 不需要：

```text
读取 YAML Schema
→ 动态生成表单
```

也不需要运行时猜测：

```text
有哪些字段
哪些字段必填
哪些字段选填
```

这些内容应在开发时直接固定。

原则：

> **Homepage Bookmark 支持什么字段，Browser Extension 就按固定规则提供对应表单。**

插件弹窗本身就是最终写入参数的前端编辑界面。

---

# 3. Browser Extension 负责“获取与提交”【冻结】

Browser Extension 属于浏览器侧前端。

其职责主要包括：

```text
读取当前网页信息
↓
预填 Bookmark 信息
↓
调用 PIR Search
↓
展示 Candidate
↓
接收用户选择
↓
补充 / 修改 Bookmark 参数
↓
提交最终写入请求
```

Browser Extension 不负责：

- 直接访问 Homepage 配置目录；
- 解析 `bookmarks.yaml`；
- 决定 YAML 具体写法；
- 管理 backup；
- 管理 staged；
- 执行原子替换；
- 处理文件恢复。

原则：

> **Browser Extension 只负责前端获取、展示、编辑和提交。**

---

# 4. Homepage Adapter 负责真正修改 Homepage 配置【冻结】

Homepage Adapter 是 PIR 服务端内部扩展组件。

其职责包括：

```text
接收最终 Bookmark 参数
↓
检查写入参数
↓
读取 Homepage 配置目录
↓
解析目标配置
↓
找到目标分组
↓
生成修改后的配置内容
↓
安全写入
↓
失败恢复
```

因此：

> **Browser Extension 负责“我要写什么”；Homepage Adapter 负责“怎样安全地写进去”。**

---

# 5. Browser Extension 与 Homepage Adapter 不属于同一层【冻结】

必须明确区分：

```text
Browser Extension
= 浏览器侧前端扩展

Homepage Adapter
= PIR 内部服务端扩展组件
```

二者有业务联系，但职责不重合。

基本关系：

```text
Browser Extension
        ↓
      PIR API
        ↓
Homepage Adapter
        ↓
Homepage Config Directory
```

禁止把两者混称为同一个“插件”。

---

# 6. Homepage Adapter 是能力本体，Browser Extension 是衍生前端【冻结】

PIR 的核心定位仍然是：

> **Personal Icon Repository，负责 Icon Object 管理、搜索、保存与对外访问。**

PIR 本身并不以 Homepage 管理工具为核心定位。

Homepage Adapter 属于 PIR 的扩展能力：

```text
PIR Core
└─ Homepage Adapter
   └─ 让 PIR 具备修改 Homepage 配置的能力
```

Browser Extension 则是为了方便使用这个扩展能力而衍生出来的前端入口。

因此主次关系是：

```text
Homepage Adapter
→ 能力本体

Browser Extension
→ 为该能力服务的配套前端
```

原则：

> **没有 Browser Extension，Homepage Adapter 仍然可以存在并被其他客户端调用。**

> **当前 Browser Extension 的主要价值，来自 PIR 已经拥有 Homepage Adapter 这项扩展能力。**

---

# 7. Bookmark 插入规则采用“追加”而不是“重排”【冻结】

对于已有分组：

```text
找到目标 Group
↓
找到该组最后一条 Bookmark
↓
把新 Bookmark 追加到最后
```

对于新建分组：

```text
创建新 Group
↓
追加到整个 bookmarks.yaml 最底部
↓
在新 Group 中写入 Bookmark
```

因此：

> **已有组追加到组尾；新组追加到文件末尾。**

当前不做任何主动重排。

---

# 8. 当前不支持排序能力【冻结】

Browser Extension 与 Homepage Adapter 当前只承担：

- 新增 Bookmark；
- 选择已有 Group；
- 新建 Group；
- 向已有 Group 尾部追加；
- 向文件末尾追加新 Group。

当前不承担：

- 调整 Group 顺序；
- 调整 Bookmark 顺序；
- 自动排序；
- 按名称排序；
- 拖拽重排；
- 重新组织整个配置文件。

原则：

> **当前扩展能力只有追加，没有排序。**

如果未来需要排序，再作为独立能力重新设计。

---

# 9. `bookmarks.yaml` 写入采用安全发布模式【冻结】

Homepage Adapter 不采用直接在正式文件上逐步修改的方式。

设计参考旧同步机制已经验证过的安全发布思想：

```text
prepare
→ validate
→ backup
→ staged
→ atomic replace
→ validate
→ commit / rollback
```

但不复用旧 Library Sync 的完整复杂业务模型。

原因：

- Homepage 当前只是单配置文件写入；
- 不需要多文件 manifest；
- 不需要 Library Revision；
- 不需要 Remote Sync 的复杂冲突状态。

原则：

> **复用安全发布思想，不复用旧同步业务模型。**

---

# 10. PIR 必须保留持久化恢复状态【冻结】

Homepage Adapter 的恢复材料不能只存在容器内部临时目录。

否则容器断电 / 重启后：

```text
/tmp
```

中的 staged、backup、journal 都会消失，无法恢复。

因此恢复相关数据必须位于 PIR 自己的持久化数据卷。

概念结构：

```text
PIR Persistent State
└─ homepage-write/
   └─ <job_id>/
      ├─ journal / state
      ├─ backup
      └─ prepared
```

具体目录名称后续实现时再确定。

原则：

> **能够支撑断电恢复的状态必须持久化。**

---

# 11. 不把 PIR 的长期工作目录放进 Homepage 配置目录【冻结】

Homepage 配置目录属于 Homepage 自身配置空间。

PIR 不应在里面长期建立：

```text
.sync/
backup/
journal/
job_xxx/
```

等内部工作结构。

真正长期保留的：

- journal；
- backup；
- recovery state；
- prepared data；

应放在 PIR 自己的持久化区域。

Homepage 配置目录只允许出现：

> **完成最终原子替换所必需的最小、短生命周期临时文件。**

---

# 12. Homepage 配置目录允许短暂同文件系统临时文件【冻结】

为了保证最终 `bookmarks.yaml` 的原子替换，临时文件需要与目标文件处于同一文件系统。

因此允许在 Homepage 配置卷内短暂存在类似：

```text
.bookmarks.yaml.pir-tmp
```

的文件。

基本过程：

```text
PIR 持久化区
├─ backup
├─ journal
└─ prepared
        ↓
Homepage 配置卷内生成临时文件
        ↓
完整写入
        ↓
flush / fsync
        ↓
YAML 校验
        ↓
原子 replace
        ↓
bookmarks.yaml
```

临时文件必须：

- 生命周期短；
- 不影响 Homepage；
- 成功后及时清理；
- 不形成长期目录污染。

---

# 13. Homepage 原子替换不要求停止容器【冻结】

当前确认 Homepage 对 `bookmarks.yaml` 的读取是按路径重新读取配置，而不是长期绑定旧文件对象。

因此正常目录挂载下：

```text
临时文件
→ 原子替换 bookmarks.yaml
```

不会要求：

- 停止 Homepage；
- 重启 Homepage；
- 手动重新加载容器。

目标是：

> **Homepage 在整个写入过程中保持运行。**

原则：

> **安全写入不能以中断 Homepage 运行为代价。**

---

# 14. Homepage 配置采用目录级挂载【冻结】

PIR 不支持 Homepage 配置的单文件挂载。

唯一支持方式：

> **挂载完整 Homepage 配置目录。**

PIR 认的是：

```text
Homepage Config Root
```

而不是：

```text
bookmarks.yaml
settings.yaml
某一个单独文件
```

因此：

```text
目录级挂载
→ 支持

单文件挂载
→ 不支持
```

不提供兼容兜底。

---

# 15. Homepage Adapter 使用固定配置目录【冻结】

Homepage Adapter 不设计成通用“任意路径 Adapter”。

PIR 内部会规定一个固定 Homepage 配置挂载目录。

例如概念上：

```text
/data/homepage-config
```

具体最终目录名后续实现时确定。

程序只认这个固定目录：

```text
目录存在且符合要求
→ Homepage Adapter 可用

目录不存在 / 挂载错误
→ Homepage Adapter 不工作
```

不提供：

- 自定义路径；
- 多路径选择；
- 每个 YAML 单独指定路径；
- 自动猜测配置文件位置。

原则：

> **约定优于配置。**

---

# 16. 固定目录是 PIR / Homepage Adapter 的边界，不是 Browser Extension 的边界【冻结】

Browser Extension 不知道：

- Homepage 配置目录叫什么；
- 目录挂载在哪里；
- YAML 文件具体路径是什么。

这些全部属于 PIR 内部 Homepage Adapter 的实现边界。

因此：

```text
Browser Extension
→ API

Homepage Adapter
→ 固定 Homepage Config Root
```

不能把服务器文件系统路径暴露到 Browser Extension 层。

---

# 17. 固定目录设计为后续扩展预留空间【冻结方向】

虽然当前主要处理：

```text
bookmarks.yaml
```

但 Homepage Adapter 未来可能进一步支持：

```text
settings.yaml
services.yaml
其他 Homepage 配置
```

因此从一开始就认完整配置目录，而不是只认某一个文件。

这样未来扩展：

> 不需要重新设计挂载方式。

但本轮只冻结目录级能力边界，不代表上述未来配置文件已经确定进入支持范围。

---

# 18. 当前整体架构关系【冻结】

当前关系可以统一表示为：

```text
                    Personal Icon Repository
                              │
                ┌─────────────┴─────────────┐
                │                           │
             PIR Core                Internal Extension
                │                           │
        Icon Object / Search         Homepage Adapter
                                            │
                                            │
                              Homepage Config Directory
                                            ↑
                                            │ API
                                            │
                                  Browser Extension
```

更准确的调用方向：

```text
Browser Extension
↓
PIR API
↓
PIR Core / Search
↓
Homepage Adapter
↓
Homepage Config Directory
```

---

# 19. Browser Extension 的当前产品定位【冻结】

Browser Extension 不是独立的 Homepage 管理器。

它也不是 PIR 核心的一部分。

它当前的主要意义是：

> **让用户在浏览网页时，快速完成“获取网页信息 → 搜索图标 → 填写 Bookmark → 写入 Homepage”的操作。**

如果没有 Homepage Adapter，Browser Extension 最多只能帮助用户搜索 / 复制图标链接，其独立价值会明显降低。

因此：

> **Browser Extension 是围绕 Homepage Adapter 扩展能力衍生出的便捷前端。**

---

# 20. 本轮最终冻结结论

本轮最终形成以下结论：

> **Browser Extension 与 Homepage Adapter 必须严格区分：前者是浏览器侧前端，后者是 PIR 内部服务端扩展组件。**

> **Homepage Adapter 是能力本体，Browser Extension 是为方便使用该能力而衍生的配套前端。**

> **Browser Extension 只负责获取、展示、编辑和提交，不直接处理 Homepage 配置文件。**

> **Homepage Adapter 负责解析和安全写入 Homepage 配置。**

> **Bookmark 表单采用固定字段设计，不动态生成、不猜 Schema。**

> **已有 Group 新 Bookmark 追加到组尾；新 Group 追加到文件末尾。**

> **当前不支持 Bookmark / Group 排序与重排。**

> **`bookmarks.yaml` 写入采用简化的安全发布模式：prepare → validate → backup → staged → atomic replace → validate → commit / rollback。**

> **持久化 journal、backup 与恢复状态必须保存在 PIR 自己的持久化数据卷。**

> **Homepage 配置目录不承载 PIR 的长期工作目录，只允许最终原子替换所需的短生命周期临时文件。**

> **Homepage 配置只支持目录级挂载，不支持单文件挂载。**

> **Homepage Adapter 只认 PIR 预先规定的固定配置目录，不提供自定义路径。**

> **Browser Extension 不感知任何服务器文件系统路径。**

> **安全替换过程必须保证 Homepage 容器持续运行，不要求为写入而停止或重启 Homepage。**

---

# 21. 下一步讨论入口

本轮之后：

```text
Browser Extension
→ Bookmark Request
→ Homepage Adapter
→ Safe Write
→ bookmarks.yaml
```

的整体职责边界已经基本打通。

下一步可以继续收口两个方向之一：

```text
A. Bookmark Request / Payload 的最终字段边界
```

或者：

```text
B. Homepage Adapter 的单文件写入状态机
```

例如：

```text
preparing
→ publishing
→ committed
→ cleanup
```

以及：

```text
容器启动后发现未完成写入
→ 如何判断恢复旧文件还是保留新文件
```

继续遵守：

> **保持个人轻量工具定位，不提前引入通用配置管理平台能力。**
