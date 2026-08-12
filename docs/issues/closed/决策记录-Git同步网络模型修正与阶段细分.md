# 决策记录：Git 同步网络模型修正与阶段细分

> 状态：已确认并执行（2026-08-12 用户审阅分析后拍板执行；实现完成，代码改动未暂存，待审阅）。
> 关联：PRD 8.5.2（增量同步流程）、8.5.6（同步状态展示）、13.4（同步状态推送）；Schema v9。
> 撤回与替换：修订 PRD 8.5.2 步骤 3（删除「大小」）；同步任务阶段新增 `parsing`。

## 背景

- 现场故障：用户添加 `dashboard-icons` 后多次同步失败，通知中心显示「连接图标库中断，请稍后重试」与「连接图标库超时，本次操作已停止，请稍后重试」（`notification id=1/3/4`），失败详情全部指向 `parse_tree`（`git ls-tree -r -l`）。
- 根因（已定位并复现）：git tree 条目不存储 blob 字节大小，`ls-tree -l` 必须读取每个 blob 的对象头才能输出大小；在 partial clone（`--filter=blob:limit=1M`）下，>1MB 的 blob 克隆时被服务端过滤、本地缺失，`-l` 触发 promisor lazy fetch 逐批联网拉取（dashboard-icons 恰有 20 个 >1MB 的 PNG，共 74MB），使「读目录树」这一本应纯本地的步骤变成全量联网下载。网络波动时即报「中断/超时」。
- 复现证据：同一仓库 `git ls-tree -r`（无 `-l`）毫秒级纯本地完成（14,162 条）；`git ls-tree -r -l` 触发 `git fetch --filter=blob:none --stdin` + `index-pack` 联网下载，耗时 2 分 1 秒。
- 附带事实：`parse_tree` 的 `size` 字段自批次 5 引入起无任何下游消费方（`engine.py`/`plan.py`/`download.py` 仅读取 `source_path` 与 `blob_id`）；库同步流程无大小上限校验（10MB 上限仅限 8.2.1.1 链接上传）；PRD 8.5.2 步骤 3「获得…大小」与步骤 4/5「不需要的文件不下载内容」自相矛盾。
- 阶段误判：`parse_tree`、身份/格式校验、`build_plan`、冲突分支均发生在 `set_phase("cloning")` 与 `set_phase("downloading")` 之间，UI 全程显示「克隆仓库」；PRD 8.5.6 的展示列表本就有「分析变化」一档，13.4 的 API `phase` 取值列表未跟上。

## 决策内容

1. **`parse_tree` 去掉 `-l`（消除意外联网）**：改用 `git ls-tree -r`（不带 `-l`）纯本地读取目录树，返回 `{source_path, blob_id}`，不再解析 `size`。同步计划不再依赖 blob 大小；若未来确有大小需求，一律在下载阶段对实际文件读取（该文件本就是计划判定需要下载的）。PRD 8.5.2 步骤 3 同步修订：删除「和大小」，明确步骤 3 仅读取路径、格式与 Git Blob ID，且为纯本地操作。
2. **同步任务新增 `parsing`（分析变化）阶段**：在 `cloning` 与 `downloading` 之间新增阶段 `parsing`，覆盖 `parse_tree`、身份/格式校验、`build_plan`、冲突分支；阶段链更新为 `waiting → resolving → cloning → parsing → downloading → publishing → done/failed/cancelled`。PRD 13.4 的 `phase` 取值列表同步加入 `parsing`（分析变化），与 8.5.6 展示列表对齐。只细分阶段标签，不做进度百分比展示（用户明确不需要）。

## 影响范围（实现时）

- 后端：`sync/git.py`（`parse_tree` 去 `-l` 与 `size`）；`sync/engine.py`（初始/增量两处 `set_phase("parsing")`）。
- 前端：`static/js/settings.js`（`ACTIVE_PHASES`、`PHASE_LABELS` 增加 `parsing`）。
- 文档：PRD 8.5.2 步骤 3、13.4；`docs/工作前情提要/2026-08-12.md` 状态同步。
- 测试：`test_sync_engine.py` 两处阶段序列断言、`test_sync_manager.py` 阶段序列断言补充 `parsing`；全量 pytest。
