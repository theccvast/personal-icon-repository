# Personal Icon Repository 2.0 决策记录 v0.26

> 文档类型：阶段性架构决策记录  
> 前置文档：`Personal_Icon_Repository_2.0_决策记录_v0.25.md`  
> 日期：2026-08-19

---

# 1. 本轮讨论范围

本轮继续收口 Browser Extension → PIR → Homepage Adapter → `bookmarks.yaml` 的最终写入链路，重点冻结：

- `abbr` 是否进入第一版；
- Final Bookmark Request 的字段边界；
- Group 的选择与新建方式；
- Bookmark 写入前后的最小校验；
- 单文件写入在断电后的恢复判断；
- Homepage Adapter 的最终职责边界。

本轮不重新讨论：

- Search / Candidate Group；
- Save Preflight；
- Icon Object 保存逻辑；
- Homepage 配置目录挂载规则；
- Browser Extension 与 Homepage Adapter 的层级关系；
- Bookmark 排序 / 重排；
- 未来 `settings.yaml`、`services.yaml` 等扩展能力。

---

# 2. `abbr` 第一版不实现【冻结】

Homepage 原生 Bookmark 支持 `abbr`，但 PIR 的核心能力是 Icon。

当前 PIR → Homepage Bookmark 流程本身就是围绕：

```text
搜索 / 选择 Icon
→ 生成 ID Link
→ 写入 Bookmark
```

因此 `abbr` 对 PIR 第一版价值很低。

决定：

> **Browser Extension 第一版不提供 `abbr` 字段。**

当前不实现：

- `abbr` 输入框；
- `abbr` 自动生成；
- `abbr` 与 `icon` 的优先级切换；
- 无 Icon 时自动回退 `abbr`。

未来若实际产生需求，再单独增加即可。

---

# 3. 第一版 Final Bookmark Request 字段【冻结】

第一版 Final Bookmark Request 收敛为：

```text
Bookmark Request
├─ group_mode
├─ group_name
├─ name
├─ href
├─ icon
└─ description?
```

字段含义：

### `group_mode`

表示分组操作方式：

```text
existing
new
```

Browser Extension 在提交前已经明确决定。

### `group_name`

目标分组名称。

### `name`

Bookmark 显示名称。

主要由 Browser Extension 根据当前网页信息自动预填，并允许用户修改。

### `href`

Bookmark 目标地址。

主要来自当前浏览器页面 URL，并允许用户确认 / 修改。

### `icon`

写入 Homepage 的图标地址。

在当前集成流程中，应为 PIR 已经确定的正式 ID Link。

### `description`

可选。

有内容：

```yaml
description: ...
```

无内容：

> **完全不写该字段。**

不写：

```yaml
description: ""
```

---

# 4. Browser Extension 的 Group 选择方式【冻结】

Browser Extension 不维护独立 Group 数据。

打开 / 刷新表单时：

```text
Homepage Adapter / PIR
↓
读取当前 bookmarks.yaml
↓
提取已有 Group
↓
返回 Browser Extension
↓
作为下拉框选项
```

界面概念：

```text
分组
[ 已有分组 ▼ ]   [ + 新建 ]
```

原则：

> **`bookmarks.yaml` 当前有什么 Group，Browser Extension 就显示什么 Group。**

---

# 5. 新建 Group 采用最简单交互【冻结】

用户点击：

```text
+ 新建
```

之后切换为新 Group 名称输入状态。

例如：

```text
[ 新分组名称________ ] [取消]
```

不增加：

- 独立 Group 管理页；
- Group 模板；
- Group 元数据；
- Group 数据库；
- Group 排序；
- Group ID。

Browser Extension 最终只需要明确告诉后端：

```text
这是 existing group
```

或者：

```text
这是 new group
```

以及具体 `group_name`。

---

# 6. Group 判断在进入 Homepage Adapter 前已经完成【冻结】

Homepage Adapter 不负责猜测：

- 用户想选哪个 Group；
- 是否应该新建 Group；
- 同名是否代表已有 Group；
- 是否应该自动调整 Group。

它收到 Final Bookmark Request 时已经明确：

```text
group_mode = existing
```

或：

```text
group_mode = new
```

因此 Adapter 只执行。

---

# 7. Group 写入规则继续沿用 v0.25【冻结】

### Existing Group

```text
找到指定 Group
↓
把新 Bookmark 追加到该 Group 最后一项之后
```

### New Group

```text
创建新 Group
↓
把新 Group 追加到 bookmarks.yaml 最底部
↓
写入第一条 Bookmark
```

当前不做任何排序或重排。

---

# 8. Bookmark 写入前只做最小必要校验【冻结】

Homepage Adapter 不构建复杂业务校验系统。

开始写入前只检查真正决定“能否执行”的条件。

主要包括：

```text
固定 Homepage 配置目录可用
↓
bookmarks.yaml 存在
↓
bookmarks.yaml 可读取 / 可解析
↓
本次请求必要字段存在
↓
开始写入
```

不增加大量额外规则。

---

# 9. Bookmark 写入后的确认同样保持简单【冻结】

安全替换结束以后：

```text
重新读取 bookmarks.yaml
↓
确认能够正常解析
↓
确认本次 Bookmark 已写入目标位置
↓
返回成功
```

不构建复杂的写入确认事务体系。

原则：

> **成功就是成功；失败就是失败。**

---

# 10. 写入失败处理【冻结】

写入失败时：

```text
写入失败
或
最终确认失败
↓
执行既定 backup / manifest 恢复
↓
恢复到安全状态
↓
返回失败
↓
写入 Notification
```

当前不为 Homepage Bookmark 写入建立额外 Pending 流程。

用户如果需要再次尝试：

> **重新提交即可。**

---

# 11. 单文件 Manifest 恢复规则【冻结】

Homepage Adapter 不引入复杂恢复状态机。

持久化 Manifest 至少保存能够判断本次写入结果的信息，例如：

```text
target
old_hash
new_hash
backup_path
prepared_path
```

程序异常退出 / 容器断电后，如果发现残留 Manifest：

```text
读取当前 bookmarks.yaml
↓
计算当前 Hash
```

判断：

### 当前 Hash = `new_hash`

表示新文件实际已经完成替换。

再确认 YAML 可正常解析：

```text
成功
→ 承认本次写入成功
→ 清理 Manifest / Backup / Prepared
```

### 当前 Hash = `old_hash`

表示旧文件仍然存在，本次替换未完成。

```text
视为写入失败
→ 保留旧文件
→ 清理无用临时状态
→ Notification
```

### 当前 Hash 既不是 `old_hash` 也不是 `new_hash`

或：

- 文件缺失；
- YAML 损坏；
- 内容无法确认；

则：

```text
使用 backup 恢复旧 bookmarks.yaml
↓
确认恢复结果
↓
Notification
```

---

# 12. 不再增加复杂写入状态机【冻结】

当前不继续扩展：

```text
preparing
publishing
committed
recovering
retrying
...
```

等复杂状态体系。

Manifest 的职责只是：

> **让 PIR 在重启后知道“旧文件是什么、新文件应该是什么、备份在哪里”，从而做一次简单可靠的结果判断。**

原则：

> **能确认新文件已经成功，就承认成功；不能确认，就恢复安全状态并通知。**

---

# 13. Homepage Adapter 最终定位【冻结】

Homepage Adapter 的核心定位收敛为：

> **Homepage 配置翻译 + 安全写入组件。**

上游流程在请求进入 Adapter 之前已经完成：

- 网页信息获取；
- Bookmark 名称确定；
- URL 确定；
- Icon Search；
- Candidate 选择；
- Remote Candidate 保存；
- Icon Object 确认；
- ID Link 生成；
- Group 选择；
- Existing / New Group 判断；
- Description 是否填写。

Homepage Adapter 不重新参与这些业务判断。

---

# 14. Homepage Adapter 最终写入流程【冻结】

完整流程：

```text
收到 Final Bookmark Request
↓
读取 bookmarks.yaml
↓
根据 group_mode：
├─ existing → 找到已有 Group
└─ new      → 创建新 Group
↓
写入 Bookmark：
├─ name
├─ href
├─ icon
└─ description（存在才写）
↓
生成新的完整 YAML
↓
执行安全发布
↓
重新读取 / 校验
↓
成功 → 返回成功
失败 → 恢复 + Notification
↓
结束
```

---

# 15. Homepage Adapter 明确不负责的内容【冻结】

Homepage Adapter 不负责：

- 搜索图标；
- Candidate 排名；
- Candidate 选择；
- Remote Candidate 是否保存；
- Icon Object 文件名冲突；
- Save Preflight；
- 猜 Bookmark Name；
- 猜 URL；
- 决定 Group；
- 判断用户是否想新建 Group；
- Bookmark 排序；
- Group 排序；
- 复杂业务校验；
- 长期失败重试队列。

原则：

> **上游决定“写什么”，Adapter 只决定“怎样按既定规则安全写进去”。**

---

# 16. 第一版 Bookmark 写入结构示例【冻结示意】

请求：

```text
group_mode = existing
group_name = Developer
name = GitHub
href = https://github.com/
icon = https://pir.example/i/xxxx
description = null
```

写入结果概念：

```yaml
- Developer:
    - Existing Bookmark:
        - href: ...
          icon: ...

    - GitHub:
        - href: https://github.com/
          icon: https://pir.example/i/xxxx
```

如果存在 Description：

```yaml
    - GitHub:
        - href: https://github.com/
          icon: https://pir.example/i/xxxx
          description: ...
```

---

# 17. 本轮最终冻结结论

本轮最终形成以下结论：

> **`abbr` 第一版完全不实现。**

> **第一版 Final Bookmark Request 只包含 `group_mode`、`group_name`、`name`、`href`、`icon` 和可选 `description`。**

> **Browser Extension 直接读取 `bookmarks.yaml` 已有 Group 作为下拉选项，并提供一个简单的新建 Group 入口。**

> **是否新建 Group 在进入 Homepage Adapter 前已经明确。**

> **Homepage Adapter 不维护 Group 数据库，也不进行排序。**

> **Bookmark 写入前后只做最小必要校验。**

> **写入成功直接返回成功；失败执行安全恢复并产生 Notification。**

> **断电恢复仅依靠轻量 Manifest + old/new Hash + backup 做简单判断，不引入复杂状态机。**

> **Homepage Adapter 最终定位为“Homepage 配置翻译 + 安全写入组件”。**

> **Adapter 收到请求时，上游业务判断已经结束；它的任务就是按明确参数修改 `bookmarks.yaml` 并安全落盘。**

---

# 18. 下一阶段

至此：

```text
Browser Extension
→ Search / Candidate
→ Icon Link
→ Final Bookmark Request
→ Homepage Adapter
→ Safe Write
→ bookmarks.yaml
```

这一整条 Bookmark 主链路已经基本冻结。

后续应离开 Bookmark 写入内部细节，继续讨论 PIR 2.0 仍未收口的其他架构节点。
