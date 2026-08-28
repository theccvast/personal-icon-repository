# Phase T — Homepage Adapter 系列研究报告

> 文档角色：后续设计方案 / 深入研究结论（issues/open）
> 关联执行清单：`docs/tasks/active/Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md`（Phase T，T-001~T-013）
> 事实来源：以 PRD v0.5 正式实现基线 + 任务清单 v1.0 为主；仍有效的较新决策记录为辅；历史/过时决策记录不作为实现依据。

---

## 1. 组件定位（本轮梳理结论）

Homepage Adapter 是 PIR 的一个**独立扩展组件**，不是核心模块。Browser Extension 是这个扩展组件的**附属前端**（尚未开发，PRD 已固定其契约结构）。二者不直接对话，统一经由 **PIR** 这个中间件通信。

- 插件侧：与 PIR 通信强度高——图标检索、候选、查重、提交，全部透过 PIR API 走。
- Adapter 侧：只负责对 Homepage 配置文件的**读取与安全写入**，不感知插件，不处理检索/排序/冲突决策。

完整链路是**双向**，PIR 站在中间做翻译、鉴权、候选解析、写入编排：

```text
[ Browser Extension（附属前端，未开发）]
     │  ▲ 读：init —— 取当前 groups / 已有 bookmark 匹配
     │  ▼ 写：submit —— 提交 candidate_id + bookmark.group
     ▼
[ PIR API / 中间件 ]  ────（插件专用密码鉴权）
     │
     ├─ 读：Homepage Adapter.read()   → 读 bookmarks.yaml → 现有 groups / matches
     └─ 写：Homepage Adapter.write()  → 安全写入 bookmarks.yaml
          ▲
     [ Homepage Config Directory ]
```

插件只能感知 PIR 的 API，感知不到 Adapter 的存在；Adapter 只是 PIR 手里的「文件读写翻译器」。

## 2. 用户确认的三项架构决定

1. **YAML 库**：采用 `ruamel.yaml`（round-trip 模式）作为 T-003 默认与前置验收条件，并新增依赖到 `app/requirements.txt`。
2. **配置归属走方案 B**：Browser Extension 密码 / Homepage Icon Base URL override 不进 PIR Global settings 表，采用**独立配置存储**。这与「Adapter 是扩展组件、非核心」的定性一致。
3. **两套独立密码**：Browser Extension 专用密码 ≠ PIR 登录密码。二者是独立凭据，Extension guard 维护自己的一套，插件只能用插件密码访问受限 API，不能触及 PIR 管理面。

> 注：按用户指示，本报告直接作为研究结论，不另写决策记录；历史决策记录大部分已过时，不作为实现依据。

## 3. T-001~T-013 任务研究与实现要点

### T-001 配置入口
- 新增独立环境变量 `ICON_REPOSITORY_HOMEPAGE_CONFIG_DIR` 作为 Homepage Config Directory；**不复用** `AppPaths.config_dir`（那是 PIR 自己的 SQLite 配置目录）。
- 独立配置存储承载：Homepage config directory、Homepage Icon Base URL override、Browser Extension 专用密码/hash、启用开关。
- Homepage config 必须是目录级 mount。

### T-002 不创建缺失 bookmarks.yaml
- config dir 存在但 `bookmarks.yaml` 缺失 → 返回「Integration Not Ready」；不擅自创建文件。

### T-003 Round-trip YAML 基线
- 用 `ruamel.yaml`（`round-trip` / `rt` 模式）。
- fixture 含：注释、多 Group、unknown Bookmark fields、description 缺失、各类字符串（含中英文/特殊字符）。
- Read→Write 不做业务修改时，语义与用户未知字段保持（注释、键序、未知字段不丢）。

### T-004 Homepage Group Reader
- 只读当前 `bookmarks.yaml`，返回当前 Group 名称列表。
- 结构：根为 YAML 序列，每个元素是单键映射，键 = Group 名，值 = 该 Group 的 Bookmark 列表。

### T-005 Bookmark Match Preflight
- same URL → 提示（不禁止）；same base domain → weak hint；same group + same name + same href → block。
- 初始化结果只用于 UX。

### T-006 Final Recheck
- 正式写入前重新读取当前 `bookmarks.yaml`，重新判 same group + same name + same href；**不能用初始化快照直接写**。
- 失败 → 不进入安全替换，直接返回失败提示刷新重试。

### T-007 Group Write Rule
- group 存在 → 追加到该 group 末尾；不存在 → 在文件底部建组并插入第一条 bookmark；不自动排序。

### T-008 description 省略规则
- 有内容才写；无内容字段完全不出现，不写 `description: ""`。

### T-009 Icon Base URL
- `effective_base = Homepage Icon Base URL override（若配置） else PIR Default Icon Base URL`。
- 最终 `bookmark.icon = effective_base + "/I_" + icon_id`。
- PIR Default Icon Base URL：从环境变量 `ICON_REPOSITORY_BASE_URL` 读取，默认空（即继承现有相对路径 `/I_<id>` 行为）。
- 不自动猜 host/scheme/port；只影响 Final Bookmark Payload.icon；不改 Icon ID/filename/hash/SQLite/路径。
- Browser Extension 不提交该 Base URL。

### T-010 Safe Write 准备
- PIR 自己持久卷保存 journal/backup/manifest；Homepage Config 目录只用 same-filesystem temp file 做 atomic replace。

### T-011 Safe Write 执行
- read current → modify in memory → serialize prepared → validate YAML → backup → 写 same-fs temp → flush/fsync → atomic replace → final parse validate → commit/cleanup。

### T-012 Homepage Safe Write Crash 测试
- 注入故障点：before replace / after backup / after temp fsync / after atomic replace / before cleanup。
- 任何中断后 `bookmarks.yaml` 不是半份文件；下一次启动/操作可恢复或确认 committed。

### T-013 Browser Extension Access Auth
- 独立 Extension API guard，用插件专用密码（≠PIR 登录密码）。
- 第一版仅：管理地址 + 认证密码 + 固定 API surface；不引入 role/scope/OAuth/refresh token/device flow。
- 必须测试：错密码 401、无密码 401、正确密码仅能调用 Extension 所需 endpoint、不能通过 Extension endpoint 删除 Source/Icon。

## 4. 实现结构与边界

- 新增 `app/icon_library/integrations/homepage/`：
  - `config.py`：独立配置读写（方案 B）。
  - `yaml_io.py`：`ruamel.yaml` round-trip 读写与解析。
  - `adapter.py`：Group Reader / Match Preflight / Final Recheck / Group Write Rule / description / Icon Base URL。
  - `safe_write.py`：journal/backup/manifest + same-fs temp + atomic replace + crash point。
  - `auth.py`：Extension API guard（插件专用密码）。
- 接入 `app/icon_library/api/browser.py` 的 init / submit。
- 独立配置不走 `settings` 表，避免污染 Global Settings。

## 5. 风险与边界

- `ruamel.yaml` 为新增依赖，需安装并纳入 requirements。
- PIR Default Icon Base URL 当前无显式默认值；本报告定为 `ICON_REPOSITORY_BASE_URL`，默认空（继承相对路径行为），可在实现时复核 PRD。
- Safe Write 需要与现有 local_publish 机制隔离（Homepage 目录与 PIR 持久卷在不同位置），journal/backup 放 PIR 持久卷，Homepage 目录仅 atomic replace。

---

## 6. 实现完成情况（Phase T 全部落地）

Phase T 系列任务（T-001~T-013）已全部实现并通过 2.0 基线测试。

### 新增模块（`app/icon_library/integrations/homepage/`）
- `config.py`：T-001 独立配置入口（方案 B，不进 PIR Global settings）。
- `yaml_io.py`：T-003 ruamel round-trip 读写（保留注释/键序/未知字段/引号）。
- `adapter.py`：T-004 Group Reader / T-005 Bookmark Match Preflight / T-006 Final Recheck / T-007 Group Write Rule / T-008 description 省略 / T-009 Icon Base URL / write_bookmark 统一写入入口。
- `safe_write.py`：T-010 准备（journal/backup/manifest 放 PIR 持久卷）/ T-011 执行（temp+fsync+atomic replace+验证）/ T-012 崩溃点接缝。
- `auth.py`：T-013 Browser Extension 专用密码 guard（独立于 PIR 登录密码，仅覆盖 `/api/browser/*` 固定 surface）。

### 接入改动
- `api/browser.py`：init 填充 `homepage_data`（groups + bookmark_matches）；submit 保存 icon 后执行 `write_bookmark` 并返回 homepage 写入状态。
- `auth.py`：`/api/browser/` 前缀脱离 PIR 全局密码校验，交由 extension guard。
- `bootstrap.py`：启动时注册 extension guard。
- `fault.py`：新增 5 个 Homepage Safe Write 崩溃点（before replace / after backup / after temp fsync / after replace / before cleanup）。
- `requirements.txt`：新增 `ruamel.yaml==0.19.1`。

### 测试
- 新增 `test_homepage_adapter.py` / `test_homepage_safe_write.py` / `test_homepage_auth.py`，共 33 项，全部通过。
- 2.0 基线全量（排除 `app/tests/legacy/` 旧模型测试）**396 项全部通过**。
- 任务清单 Phase T（T-001~T-013）已全部勾选为 `[x]`。

### 说明
全量 pytest 中 `app/tests/legacy/` 下的失败为旧 1.0 模型测试（依赖旧 schema/API），`conftest.py` 已声明其不参与基线的采集与覆盖，属环境固有预期失败，K 与 Phase T 无关。
