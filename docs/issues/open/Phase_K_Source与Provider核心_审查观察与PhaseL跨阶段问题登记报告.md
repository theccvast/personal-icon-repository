# Phase K 审查观察与 Phase L 跨阶段问题登记报告

> 文档类型：问题 / 观察登记报告（`docs/issues/open/`）
> 登记日期：2026-08-29
> 关联任务清单：[Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md](../../tasks/active/Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md)（Phase K、Phase L）
> 状态：观察均已核实；修复未定，其中问题四需在 Phase L 审查后形成决策或任务

## 背景

2026-08-29 完成 Phase K（Source / Provider Core，K-001～K-006）审查，结论为整体完成：

- Phase K 相关测试 61 项通过；全量 pytest 433 项通过（提交钩子运行）。
- 六项任务勾选状态与代码、测试、对外行为一致。

审查过程中发现以下非阻塞观察与一处跨阶段 API 缺口，按项目规范登记于本报告，供后续修复或决策使用。登记本身不改变 Phase K 已完成结论。

## 问题一：K-004 builtin 的 enabled/disabled 与「禁用不影响 Local Icon」缺少直接测试

- 问题描述：现有测试只覆盖 `builtin = true → 不能 delete`（`test_delete_builtin_rejected`），未覆盖 `builtin = true → 可以 enabled / disabled`；「禁用不影响 Local Icon」也没有直接测试。
- 影响：低。代码结构上 `enabled` 只影响 `list_enabled_sources()` 的检索参与，`icon` 表无 Source 外键，禁用 / 删除 Source 在结构上不可能影响已保存的 Local Icon。
- 约束：不新增未冻结设置；不改动 builtin 语义。
- 可选方案：在 `test_source_store.py` 补两条测试（builtin 源 toggle enabled；禁用后 Local Search 仍返回本地图标）。
- 当前处理：登记待补测试；可在 Phase K 收尾或 Phase Y 综合验收时补齐。

## 问题二：K-005「并行」与 Search Deadline 的覆盖范围

- 问题描述：`dispatcher.dispatch_search` 中 Local Search 同步先执行，Remote Source 在线程池中并行，URL Resolver 在 executor 结束后同步执行；`as_completed(timeout=deadline)` 的 Deadline 只约束 Remote Provider，不覆盖 Local Search 与 Resolver。
- 影响：低。第一版 Resolver 注册表为空；Local Search 为进程内快速查询。不构成产品语义违背（PRD 的并行要求为方向性表述）。
- 约束：不改变 PRD 语义；属实现层调度方式。
- 可选方案：将 Local / Resolver 一并纳入同一 deadline 调度（实现层调整）。
- 当前处理：登记；如后续出现真实慢 Resolver 或大仓库 Local 检索，再按此方案调整。

## 问题三：K-001 / K-003 Browse 不可用分支缺少测试

- 问题描述：`GET /api/sources/{id}/browse` 对未实现 `browse` 的 Provider 返回 `provider_not_browsable`（400）的分支没有专门测试；现有测试只覆盖可浏览 Provider 的正向路径（`test_source_browse`）与 GitHub `browse()` 直调。
- 影响：低。`hasattr` 判断逻辑简单。
- 约束：无。
- 可选方案：补一条「API Provider 或未实现 browse 的 Provider 请求 browse 返回 400」测试。
- 当前处理：登记待补测试。

## 问题四（跨阶段，Phase L）：Source 更新 API 允许原地修改 repository_url

- 问题描述：`PATCH /api/sources/{id}` 携带 `config.repository_url` 时，`source.update_source()` 经 Provider `validate_config()` 校验后直接落库；GitHub Provider 的 `validate_config()` 接受 `repository_url` 任意合法值。这与 L-003「不允许把 source 原地改成另一个 repository」以及 PRD「核心身份不自由编辑（repository_url、branch / ref）」冲突。
- 影响：用户可通过 API 绕过「删除旧 Source → 新建」的产品规则，原地改变 Source 身份，破坏 Source 配置语义；当前仅 UI 不暴露该编辑，API 层无护栏。
- 约束：L-003 冻结规则；Search 层统一经 SourceStore；不新增未冻结设置。
- 可选方案：
  1. `update_source` 对 GitHub Provider 的 config 更新只允许 `search_dirs`，拒绝 `repository_url` / `branch` 变更（返回 400）；
  2. 允许 `search_dirs` 与 `branch` 变更、仅锁定 `repository_url`（与 PRD 表述仍有出入，PRD 将 branch/ref 也列为核心身份）；
  3. 维持现状（不可接受，API 仍可绕过规则）。
- 已确定设计：未定。待 Phase L 审查完成后形成修复任务或决策记录，再依赖该结论修改代码。

## 处理建议

- 问题一、二、三：属于补测试 / 实现层调整，无需新的产品决策，可在对应阶段收尾时处理。
- 问题四：需先完成 Phase L 审查并确认修复边界，再形成正式任务（属于 API 层护栏，不改 PRD 语义）。
