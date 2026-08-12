# 决策记录：Library 预分配与通知/待处理归类补齐

> 状态：已确认（2026-08-12 用户对话逐条拍板；实现未开始，待用户明确指令）。
> 关联：PRD 6.1、8.1.1、8.1.2、8.1.3、8.1.5、7.7、8.5.4、8.8.2、11.9、11.10、13.2、13.4；Schema v9。
> 撤回与替换：`docs/issues/closed/决策记录-预配置HD-Icons占位条目.md` 中「合成占位、占位不是正式记录」的实现与表述；PRD 8.1.1「首次同步成功前不创建正式 Library 记录」旧条款；`list_libraries` 合成占位实现（registry.py）。

## 背景

- 添加仓库后卡片页无占位、无工作流程可见；首次同步失败无 `sync_record`、无通知，失败原因仅存容器日志与进程内任务（60 秒过期）。
- 通知/待处理归类此前未完整执行。用户确认归类原则：**通知 = 无力改变的已发生事实；待处理 = 已发生但可改变**。

## 决策内容

1. **Library 预分配**：目录选择确认后（`POST /api/libraries`）立即创建 Library 行（`L_<id>`、`sync_status=pending`、来源地址、同步目录、自动同步开关、显示名称）；首次同步成功转为 `ready`；失败保留行。
2. **`sync_status` 仅两态**：`pending` / `ready`，显式加列；失败、阶段、取消由 `sync_record` 与进程内同步任务表达，不写入 Library 状态。
3. **`directory_name` 发布时分配**：预分配只创建记录与显示层，不创建磁盘目录、不占用目录名；正式发布时才分配 `directory_name`、建目录与 identity file（与现状一致）。
4. **首次同步失败落库**：预分配行保留（`sync_status` 仍为 `pending`），写 `failed` `sync_record`（含错误摘要与堆栈 detail）与 `sync_failed` 通知；用户可重试或删除。
5. **任务 key 绑定预分配行**：`add_initial` 任务 key 由 `initial:{source_url}` 改为预分配行 `library_id`；删除 `list_libraries` 的 `preset_status` 特殊透传；SSE 任务键统一为 `library_id`。
6. **删除语义统一**：删除确认不做差异化文案，与普通 Library 同一删除流程；「未初始化成功」状态由卡片状态条表达。
7. **HD-Icons 系统自动预分配**：预分配是统一机制，HD-Icons 与普通库唯一区别在触发方——启动时由系统预分配真实行（`sync_dirs=[]`、`auto_sync_enabled=0`），用户删除后系统自动再次预分配（还原未下载占位）；删除 `list_libraries` 合成占位实现；用户手动添加该来源返回 `409`。
8. **通知名称快照**：`notification` 表新增 `library_name` 列，落库时写入当时显示名称（确定性文本）；API 直接返回前端展示；Library 删除后通知保留并显示原始名称（如「HD-Icons（已删除）」），前端不做关联查找。
9. **通知保留上限**：`settings` 表新增 `notification_retention_limit`（默认 100，范围放宽至 10–100000，可配置）；新增通知后按上限裁剪，删除最早的通知，不永久累积。
10. **冲突双轨保留**：`sync_conflict` 通知承载冲突已发生的事实，待处理 conflict 项承载可 resolve 的冲突项。
11. **调度循环异常不进通知**：仅容器日志，进程级问题不属业务终态。
12. **取消语义**：取消写 `cancelled` `sync_record`，预分配行保持 `pending`。

## 影响范围（实现时）

- Schema v9：`library.sync_status`、`settings.notification_retention_limit`、`notification.library_name`；放松 V1 对 Git 行全字段非空的 CHECK 约束。
- 后端：`api/libraries.py`（添加即建行）、`sync/manager.py`（任务 key）、`sync/engine.py`（首次失败落库与通知）、`libraries/registry.py`（移除合成占位、预分配行渲染）、`bootstrap.py`（系统预分配 HD-Icons）、`notifications.py`/`api/notifications.py`（名称快照、上限裁剪）、`settings.py`。
- 前端：`static/js/settings.js`（预分配行卡片/详情状态展示）。
- 测试：引擎首次失败落库与通知、API 预分配/重试/删除、通知上限与名称快照、HD-Icons 自动预分配与删除重建、Playwright 交互。
- 文档：本决策记录；PRD 相关章节已同步修订（见关联清单）。
