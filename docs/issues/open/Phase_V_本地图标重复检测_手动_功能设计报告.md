# Phase V — 本地图标重复检测（手动）功能设计报告

> 文档角色：后续设计方案 / 问题与已确定设计（issues/open）
> 关联执行清单：待创建（`docs/tasks/active/Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md`，新增 Phase）
> 事实来源：PRD v0.5 正式实现基线 + 用户（产品所有者）确认的功能需求。

---

## 1. 背景与问题

2.0 的 `icon` 表以 `filename` 为唯一保存冲突主键、`content_hash` 为 SHA-256 且
`NOT UNIQUE`、`content_hash` 不定义身份（PRD 527-546 行）。即：**合法允许两个图标
拥有完全相同的 `content_hash`，系统不因内容相同而自动合并、拒绝或覆盖。**

但现实中会出现「名称不同、内容却完全相同」的图标——例如同一张图从不同来源、以
不同文件名分别导入。用户需要一个**手动**入口来发现这些内容重复的本地图标，并由
用户决定保留哪个、删除哪个。

> 本功能只做「发现重复」，不做「自动处理」。这是用户（产品所有者）明确确认的范围。

## 2. 用户确认的功能边界【冻结】

1. **判定依据**：第一版以 `content_hash` 完全相同作为「重复」判定。不做感知哈希 /
   视觉相似 / 文件名相似强判。后续有条件再做哈希指纹 / 感知哈希 / 视觉相似。
2. **处理动作**：只「检测 + 展示 + 用户选择保留/删除」，**不自动合并**。
3. **入口**：管理页 `/icons` 头部按钮区新增「重复检查」图标按钮（用代表重复检查的
   图标，不是放大镜——放大镜用于搜索）。
4. **与 `unknown_file` 分开**：`unknown_file` 是待处理中心发放的、由自动化任务发现
   「正式目录中 SQLite 无法解释的文件」→ Pending。本功能是**用户手动触发**对
   **数据库内已保存图标之间**做内容重复检测，二者触发方、对象、落点完全不同。
5. **只做手动触发**：不自动定时检查、不建「忽略表」、不设触发频率。避免「天天报告
   重复」和额外工作量，遵循 PRD G-05 保持轻量。

## 3. 功能定义

### 3.1 用户故事

作为图标库使用者，我希望在 `/icons` 管理页点击「重复检查」按钮，就能看到所有
`content_hash` 相同的本地图标分组，并决定保留哪个 / 删除哪个，而无需逐个比对文件名。

### 3.2 触发方式

- **手动**：用户点击 `/icons` 页头部的「重复检查」图标按钮触发。
- 不自动调度、不轮询、不设周期。

## 4. 后端设计

### 4.1 新增接口

`GET /api/icons/duplicates`

- 纯读操作，无副作用。
- 读取 `icon` 表中 `status = 'active'` 的行，按 `content_hash` 分组。
- 仅返回 `content_hash` 相同且组内 `icon_id` 互不相同的组（即真正重复的组）。

响应结构（拟定）：

```json
{
  "groups": [
    {
      "content_hash": "<sha256>",
      "icons": [
        {
          "icon_id": "I_...",
          "filename": "a.png",
          "format": "png",
          "file_size": 12345,
          "source_url": "...",
          "file_status": "available"
        }
      ]
    }
  ]
}
```

说明：

- `groups` 仅列出 `icons` 数量 ≥ 2 的组；不返回单个图标。
- 接口只读 `icon` 表，**不扫描正式文件系统**（那是 `unknown_file` 的职责）。
- `file_size` 可由 `formal_path` 读取；若文件缺失，`file_status = missing` 仍保留在组中。

### 4.2 复用现有 API

- 删除单个重复图标：复用现有 `DELETE /api/icons/<raw_id>`（Trash 生命周期），
  **不新增永久删除入口、不绕过 Permanent Delete 闸门**。
- 缩略图：复用 `GET /api/icons/<raw_id>/thumbnail`。

### 4.3 不做的事

- 不新增独立数据表（无忽略表、无重复记录表）。
- 不自动删除、不自动合并、不自动移动。
- 不参与保存逻辑、不改变 `icon` 模型。

## 5. 前端设计

### 5.1 入口

- 在 `app/icon_library/templates/icons.html` 的 `.page-header > .detail-actions` 区
  （现已有 `#theme-toggle`、`#upload-button`）新增一个图标按钮：

```html
<button id="duplicate-check" class="btn btn-outline btn-icon" type="button"
        title="检查重复图标" aria-label="检查重复图标">⊗</button>
```

- 图标用代表「重复检查」的符号（`⊗` / 叠加方块等），**不是放大镜**。
- 样式复刻现有 `btn-outline btn-icon`（居中方形按钮）。

### 5.2 交互

- 点击按钮 → 调用 `GET /api/icons/duplicates` → 弹出**模态框**展示重复组。
- 每个组：展示 `content_hash`、组内各图标缩略图 + `filename` + `format` + `file_size`。
- 每个图标提供「移入回收站」按钮（Trash）与「查看」链接。
- 用户确认后：调用 `DELETE /api/icons/<id>`（Trash），成功后刷新分组（从组中移除该
  图标；若组内剩余 <2，则整个组移除）。
- 不提供「全部删除」等批量危险动作；不提供永久删除。

### 5.3 空状态

- 无重复：模态框显示「未发现重复图标」。
- 未加载 / 后端错误：沿用现有 `toast(error)` 统一错误文案。

## 6. 验收标准

1. 点击「重复检查」按钮，能列出所有 `content_hash` 相同且 ≥2 个的图标组。
2. 无重复时显示空状态，不报错。
3. 组内某图标「移入回收站」后，再触发检查，该图标不再出现在组中；组剩余 <2 则消失。
4. 整个检测不扫描正式文件系统（只读 `icon` 表）。
5. 删除走现有 Trash API，不经 Permanent Delete 闸门。
6. 前端（icons.js / icons.html）`node --check` 通过；后端 `pytest` 相关用例通过。
7. 不新增忽略表 / 重复记录表；不做自动调度。

## 7. 与 PRD / 既有决策的关系

- 符合 PRD `content_hash` 定义（NOT UNIQUE、不定义身份、不合并对象）。
- 属于用户手动触发的「重复检查」，与 `unknown_file`（自动化发现、Pending 发放）严格区分。
- 符合 PRD G-05 保持轻量：不引入复杂中间件、不建忽略表、不自动轮询。
