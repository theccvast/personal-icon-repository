# Phase S — Browser Extension 复查与补齐方案报告

> 文档角色：复查报告 / 风险报告 / 后续设计方案（issues/open）
> 关联执行清单：`docs/tasks/active/Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md`（Phase S，S-001~S-013；Phase Z，Z-001）
> 事实来源：PRD v0.5 正式实现基线 + 任务清单 v1.0 + 当前 `dev` 工作树代码
> 状态：已复查；缺口与本实施方案已登记（2026-08-30），实施待后续执行并在本节回填完成情况

---

## 1. 结论

Phase S 任务清单 S-001~S-013 全部勾选 `[x]`，但按 DoD 与各任务验收描述逐条对照，**扩展侧存在多处未落地的验收点**：

- S-003「Browser Native favicon 优先」**未实现**：代码从未读取浏览器已解析的 favicon，DOM 扫描无条件执行；
- S-004「manifest.icons[]」**未实现**：manifest 只被当作一个 icon hint 提交，未解析其 `icons[]`；
- S-007「description 能可靠获取才传」**存在偏差**：`popup.js` 恒传 `description: ""`（该偏差在 Z-001 关联观察中已承认、本报告登记）；
- S-010「选择已有 group 或输入新 group」**只实现一半**：只有新分组输入框，`homepage_data.groups` 未被消费；
- S-011「Filename Preflight UX」**UI 未实现**：后端返回 `filename_preflight`，但扩展无文件名输入、无预检展示、无“以服务器终检为准”提示；
- S-013「Chrome / Edge 验收」**无验收记录**：每日汇总与 issues 中均无 Load Unpacked 人工验收记录；
- 跨 T-013 的认证边界存在风险：默认配置（扩展认证未启用）下 `/api/browser/init` 与 `/api/browser/submit` 完全无认证可访问。

后端可测部分为真实实现：Phase S/T 相关自动测试 13 项通过；复查当日全量 `pytest` 493 项通过。缺口集中在扩展前端行为、验收记录与一处认证边界。

---

## 2. 逐项完成度（S-001 ~ S-013）

| 任务 | 实现 | 测试 | 结论 |
|---|---|---|---|
| S-001 新建 Extension 目录 | `browser-extension/` 下 `manifest.json / shared / chromium / popup / options` 齐全 | — | 完成 |
| S-002 Manifest V3 最小权限 | `activeTab / scripting / storage / tabs` + 可选主机权限；无 `<all_urls>/downloads/history/bookmarks` | — | 完成（`tabs` 权限偏宽，可后续收窄，不阻塞） |
| S-003 Browser Native favicon 优先 | 仅注释声称“chrome://favicon 已有值”，无实际读取 | 无 | **未实现** |
| S-004 DOM / Manifest fallback | `<link rel=icon>` / apple-touch-icon 有收集；manifest 未解析 `icons[]` | 无 | **部分实现** |
| S-005 Hint 确定性处理 | 相对→绝对、精确 URL 去重、保留 rel/sizes/type | 无 JS 测试（人工） | 完成 |
| S-006 Options | 保存管理地址 + 认证密码到 `chrome.storage.sync` | 无 JS 测试（人工） | 完成 |
| S-007 Initialization Request | 后端三组返回齐备；扩展恒传 `description: ""`，`name/keywords` 未接（Z-001） | `test_browser_api`（后端） | **后端完成 / 扩展侧有偏差** |
| S-008 Candidate 分页 | 每页 10；`/api/search/next` + `group_id/position`；候选组过期有提示 | `test_search_api` | 完成 |
| S-009 Bookmark Form | group / name / href / description + 候选单选，固定字段 | 人工 | 完成 |
| S-010 Group UI | 只有“输入新分组”，未消费 `homepage_data.groups` | 无 | **部分实现** |
| S-011 Filename Preflight UX | 后端 `_filename_preflight` 返回 scoped 已占用文件名；扩展无任何展示与提示 | `test_browser_api`（后端） | **UI 未实现** |
| S-012 Submit Payload | `bookmark.icon = candidate_id`、`overrides`，无 `group_mode / overwrite_target_id / renamed` | `test_browser_api` | 完成（因 S-011 未落地，`overrides` 恒为空） |
| S-013 Chrome / Edge 验收 | 无人工验收记录 | 无 | **未完成** |

---

## 3. 问题 1（S-003）：Browser Native favicon 未优先

### 3.1 现象与影响

- `popup.js` 通过 `chrome.tabs.query` 只取 `tab.id`，从未读取浏览器已解析的 `favIconUrl`；
- `page-context.js` 无条件扫描 DOM link / manifest；`favIconUrl` 相关仅是一句注释，没有对应代码；
- 违反 PRD「第一层 Browser Native：浏览器已经提供有效 favicon → 直接作为 icon_hint，不再次扫 DOM / Manifest」。

影响：页面无显式 icon link、但浏览器已解析 favicon 的场景无法工作；显式声明与 native 同时存在时无法保证 native 优先。

### 3.2 方案

1. `popup.js` 读取 `tab.favIconUrl`：
   - 仅当为 `http(s)` 时视为有效 native hint（`rel: "icon"`，来源标记 native）；
   - `chrome://` 等浏览器内部 scheme 不可被 PIR Remote Fetch（仅 http/https），不作为 hint 提交，也不报错；
2. native hint 有效时，`chrome.scripting.executeScript` 携带参数 `collectHints: false`，`page-context.js` 跳过 DOM / manifest 收集（仍返回 url / domain / title / description / name / keywords 等页面事实）；
3. native hint 无效（null 或非 http(s)）时，回退现有 DOM / manifest 收集与去重逻辑；
4. native hint 与后续 DOM hint 同 URL 时按现有精确去重保留一条。

### 3.3 验收

- 打开浏览器已有 favicon 的页面：init 请求 `icon_hints` 首项为 native favicon，且不再包含 DOM / manifest 扫描项；
- 打开无可用 native favicon 的页面：回退 DOM / manifest hints；
- `chrome://` favicon 不进入 `icon_hints`；
- Chrome 与 Edge 均按 S-013 人工记录。

---

## 4. 问题 2（S-004）：manifest 未解析 `icons[]`

### 4.1 现象与影响

- `page-context.js` 只把 `<link rel="manifest">` 的 URL 本身作为 hint（`rel: "manifest"`）提交；
- manifest 是 JSON，PIR 物化时内容校验必然拒绝，该 hint 实际是无效提示；
- 任务要求「读取 manifest → 读取其明确 icons[]」未实现。

### 4.2 方案

1. 仅读取页面显式声明的 `<link rel="manifest">`，不猜 `/manifest.json` 等路径（保持现有约束）；
2. 对 manifest URL 发起读取并解析 JSON 的 `icons[]`：
   - 每项 `src` 转绝对 URL，仅保留 `http(s)`；
   - 携带 entry 的 `sizes` / `type`，`rel` 标记 `manifest-icon`；
   - 读取失败（fetch / JSON 解析失败）静默忽略，不影响其余 hint；
3. 不再把 manifest URL 本身作为 icon hint 提交；
4. 去重沿用精确 URL 规则。

### 4.3 验收

- 页面带可解析 manifest 且含 `icons[]`：init 请求包含 `manifest-icon` hints；
- manifest 解析失败：无该组 hint，其余 hint 不受影响；
- 页面无 `<link rel="manifest">`：不发起任何 manifest 路径请求；
- Chrome / Edge 人工记录。

---

## 5. 问题 3（S-007 + Z-001）：description 恒传空；name / keywords 未接线

### 5.1 现象

- `popup.js` init 请求体恒含 `description: ""`，与 S-007「description（能可靠获取才传）」不符（Z-001 关联观察已承认，本报告即“另行登记”之处）；
- `page-context.js` 不收集 meta description；
- `from_browser` / `browser_init` 不接收 `name` / `keywords`，Z-001 仍为 `[ ]`。

### 5.2 方案（含 Z-001 全部验收）

1. `page-context.js` 新增确定性收集：
   - `name`：读取 `<meta property="og:site_name">`，非空才设置；不用 title 截断、不猜品牌名；
   - `keywords`：读取 `<meta name="keywords">`，非空时按 `,` / `;` 拆分、trim、去空、去重；
   - `description`：读取 `<meta name="description">` 或 `og:description`（实现层二选一或按优先级，非空才返回）；
2. `popup.js` init 请求体：`description` / `name` / `keywords` 仅在非空时携带，空则字段不出现；不把 name / keywords 压回 raw string；
3. `search/context.py::from_browser` 增加 `name=None, keywords=None` 参数，空值归一为 `None` / `[]`，写入 `CanonicalSearchContext`，`input_origin` 保持 `browser_extension`；
4. `api/browser.py::browser_init` 从请求体读取 `name` / `keywords` 并透传；
5. 测试：按 Z-001 验收 1~5 增加后端用例（建议 `test_browser_api.py` 内新增或新建 `test_browser_context_fields.py`），并确认 S-007 旧五字段行为不回退。

### 5.3 验收

- Z-001 验收 1~5 全部通过（`from_browser` 字段映射、`match_terms` 纳入、`/api/browser/init` 携带与不携带两种场景）；
- 扩展人工验收 6~9（Chrome / Edge）：`og:site_name` → 携带 name；meta keywords → 携带拆分数组；均缺失 → 字段不出现；
- description 缺失时不携带该字段。

---

## 6. 问题 4（S-010）：Group UI 缺少“选择已有分组”

### 6.1 现象

- `popup.html` 只有文本输入框；`popup.js` 提交时直接取 `groupEl.value`；
- 后端 `homepage_data` 已返回 `groups`（`homepage_init_data` 的 `groups` 字段），扩展未消费。

### 6.2 方案

1. `popup.html` 增加已有分组 `<select>`，与“新分组”文本输入并存；
2. `popup.js` 在 init 后以 `homepage_data.groups` 填充 select：
   - 选择已有分组 → 回填为当前 group；
   - 新分组输入框非空时优先使用输入值；
   - Homepage 未就绪（`groups` 为空）→ select 为空，仅可输入新分组；
3. 提交载荷仍只含 `bookmark.group`，不提交 `group_mode` / `group_name`。

### 6.3 验收

- 已有分组可下拉选择；新分组可输入；提交载荷不含 `group_mode`；
- Homepage 未就绪时 select 为空且流程可用；
- Chrome / Edge 人工记录。

---

## 7. 问题 5（S-011）：Filename Preflight UX 未落地

### 7.1 现象

- 后端 `_filename_preflight` 已实现并随 init 返回（scoped、不返回 Icon ID）；
- 扩展端没有文件名输入、没有预检展示、没有“最终保存以服务器校验为准”提示。

### 7.2 方案

1. `popup.html` 在 Bookmark 区增加“图标文件名”输入框，默认值随候选切换更新为 `display_name`（无扩展名时后端按物化格式派生，本输入仅作展示与覆盖入口）；
2. `popup.js`：
   - init 后保存 `filename_preflight`；
   - 用户修改文件名且大小写不敏感命中预检列表（相等或包含）时，输入框下方提示“该文件名当前可能已被占用（预检结果，最终以服务器校验为准）”；
   - 始终显示“最终保存以服务器校验为准”小字说明；
3. submit 时仅当用户修改过文件名且与候选默认名不同，才在 `overrides.filename` 携带最终文件名；未修改则不携带（保持 S-012 载荷规则）。

### 7.3 验收

- 输入已占用文件名 → 提示出现；预检为空 → 无提示；
- 未修改文件名 → `overrides` 无 `filename`；修改后 → 携带 `overrides.filename`；
- 不返回冲突 Icon ID（保持 PRD 约束）；
- Chrome / Edge 人工记录。

---

## 8. 问题 6（S-013）：Chrome / Edge 人工验收无记录

### 8.1 现象

- 2026-08-28 / 2026-08-29 每日汇总与 `issues/open/` 均无 Chrome / Edge Load Unpacked 验收记录；
- 仅有 2026-08-29 的后端 API 冒烟（Browser init 对 `github.com` 产出候选），不是扩展人工验收。

### 8.2 方案

本机（不进仓库）分别以 Chrome 与 Edge Load Unpacked 加载 `browser-extension/`，在补齐问题 1~5 后按 S-013 流程走查并记录：

```text
page context（native favicon 优先 / DOM / manifest fallback / description / name / keywords）
→ search
→ candidate 分页（10/页 + 加载更多）
→ 已有分组选择 / 新分组输入
→ filename preflight 提示
→ submit bookmark（PIR 保存 + Homepage 写入或“集成未就绪”提示）
```

### 8.3 验收

- Chrome 与 Edge 两条流程均完成；
- 验收结果（含关键截图 / 结果摘要）回填本报告“完成情况”节。

---

## 9. 问题 7（跨 T-013）：`/api/browser/*` 默认无认证可访问

### 9.1 现象

- `auth.py` 的 `auth_guard` 对 `path.startswith("/api/browser/")` 无条件放行；
- 扩展专用 guard 仅在 `browser_extension_enabled = true` 时接管；默认未启用时直接放行；
- 因此默认部署下 `/api/browser/init` 与 `/api/browser/submit` 无认证可访问，即使 PIR 全局密码已设置；
- 现有测试 `test_extension_disabled_returns_not_intercepted` 将该行为固化为预期。

### 9.2 影响

未认证调用方可发起 Search / 提交 Bookmark，并在 Homepage 集成就绪时写入 `bookmarks.yaml`、创建正式 Icon；属于对外暴露的写入口。

### 9.3 插件凭证模型（先厘清）

- 插件侧唯一凭证是**扩展专用密码**：Options 保存的“认证密码”经 `X-PIR-Password` 头发送，与 `browser_extension_password_hash` 比对；
- 全局管理密码 / 管理会话**不是**插件的凭证；插件设置页只保存地址与扩展密码，不可能也不应该持有全局密码；
- 因此“未启用扩展认证时回退主 `auth_guard`（用全局密码）”在模型上不成立——那样等于让插件永远无法访问，**方案 A 作废，不再作为候选**。

### 9.4 确定方案

未启用 Browser Extension Access 时，`/api/browser/*` 直接返回 404 / 410（功能关闭），不存在“无认证放行”路径；启用后才接受 `X-PIR-Password` 扩展密码校验。同步更新 `test_extension_disabled_returns_not_intercepted` 的预期：未启用时断言端点不可用（404 / 410），而不是“沿原 auth guard 放行”。

### 9.5 验收

- 未启用扩展认证：`/api/browser/init`、`/api/browser/submit` 不被未认证调用成功；
- 启用扩展认证：错密码 401、无密码 401、正确密码可用；Extension 无法删除 Source / Icon（现有 `test_homepage_auth.py` 保持通过）；
- `/api/search/next` 与 `/api/candidates/*/thumbnail` 双认证行为不变。

### 9.6 配套缺口：扩展访问缺少启用入口（登记）

- 现状：`browser_extension_enabled` / `browser_extension_password_hash` 只能通过 `integrations/homepage/config.py` 的 JSON 文件（`homepage_adapter.json`）配置；`/api/settings` 与管理页设置区均无入口；
- 影响：用户无法在界面上启用扩展访问，“插件填密码即可用”的闭环依赖手工改配置文件，容易漏配或误配；
- 方向（实现层选择，不改变认证模型）：在管理设置页提供“Browser Extension Access”启用开关与密码设置，或至少在部署文档 / README 中说明配置方式；作为配套事项与本次收口一并登记，不阻塞第 9 节主体收口。
- 落实（2026-08-30）：管理页「设置 → Browser Extension Access」已提供启用开关与密码设置（`/api/extensions/browser-access`，密码明文提交、服务端转哈希存储、不回传）；仓库根 `README.md` 同步改为以设置页为主、JSON 文件仅作高级备选说明。

---

## 10. 实施顺序

1. 后端契约与测试先行：
   - `search/context.py`（`from_browser` 增加 name / keywords）、`api/browser.py`（透传）；
   - 认证边界收口（未启用即 404 / 410，更新 `test_homepage_auth.py` 预期）；
   - 新增 `test_browser_context_fields.py`（或并入 `test_browser_api.py`），补充 `test_browser_api.py` 断言；
2. 扩展实现：
   - `page-context.js`（native favicon 优先、manifest `icons[]`、description / name / keywords 收集）；
   - `popup.html` / `popup.js`（group select、filename 输入与 preflight 提示、`overrides.filename`、description / name / keywords 携带）；
3. 静态与回归验证：`node --check` 全部扩展 JS；全量 `pytest`；
4. 人工验收：Chrome + Edge Load Unpacked，按第 8 节流程记录；
5. 回填：任务清单 S-003 / S-004 / S-007 / S-010 / S-011 / S-013 勾选状态、Z-001 勾选，以及本报告“完成情况”节。

---

## 11. 不做的事

- 不新增 SQLite 字段、Schema 或 Settings 项（name / keywords / description 只进入 Search Context；preflight 只读不落库）；
- 不引入 JS 测试框架（S-013 维持人工验收并记录；如需自动化另行登记）；
- 不改变 PRD 冻结语义：name / keywords / description 只是 Search 输入事实；native favicon 只决定 hint 顺序；不猜测 manifest 路径；不做语义扩写；
- 不修改 S-012 载荷形状之外的字段，不新增 `group_mode` / `overwrite_target_id` / `renamed`；
- 不实现 OAuth / scope / refresh token 等未冻结认证模型；
- 不执行 Phase W 旧代码删除。

---

## 12. 完成情况

按本报告第 10 节实施（2026-08-30），主体补齐已完成：

- 后端契约：`search/context.py::from_browser` 新增 `name / keywords`（去空、trim、大小写不敏感去重）；`api/browser.py::browser_init` 透传 `name / keywords`。
- 认证边界收口：未启用 Browser Extension Access 时 `/api/browser/*` 返回 404 `extension_disabled`；`test_homepage_auth.py` 原“未启用放行”用例改为断言 404。
- 扩展实现：
  - `page-context.js` 只收集页面事实（url / domain / title / description / name / keywords）：`description` 取 `og:description` 或 `meta description`，`name` 取 `og:site_name`，`keywords` 拆分去重；
  - 新增 `page-hints.js`：读取显式 `<link rel=icon>` / apple-touch-icon / manifest `icons[]`，不再把 manifest URL 本身当 hint；
  - `popup.js`：原生 `favIconUrl`（http/https）优先且不再注入 DOM 扫描；原生不可用时回退 page-hints；init 仅非空时携带 description / name / keywords；已有分组下拉（`homepage_data.groups`）+ 新分组输入；文件名输入与 preflight 命中提示（始终显示“最终以服务器校验为准”）；提交时仅改名才携带 `overrides.filename`。
- 测试：新增 `test_browser_context_fields.py`（6 项）；更新 `test_browser_api.py`（扩展认证启用 + 请求头）；Phase S/Z 相关测试 19 项通过；全量 pytest 499 项通过；`node --check` 全部扩展 JS 通过。
- 任务清单回填：Z-001 勾选；Phase S 与 Z-001 补记本报告链接。
- 遗留（待办）：
  - S-013 Chrome / Edge Load Unpacked 人工验收尚未执行与记录（需本机 GUI 环境）；
  - 第 9.6 节已落地管理设置页「Browser Extension Access」启用与密码设置（不再要求手搓哈希或手改 JSON）；README 同步更新为以设置页为主。
  - 扩展无 JS 自动化测试框架，维持人工验收记录。
