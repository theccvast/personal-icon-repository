# HD-Icons Local Docker 同步优化与日志进度方案

> 修订日期：2026-08-03  
> 方案性质：后续实施设计，不代表本文所述改动已经完成  
> 主要实施位置：`icon_library/libraries/upstream/`、`settings/routes.py`、`bootstrap.py`、`tests/upstream_sync/`、`tests/web/`

## 1. 目标与边界

本方案实现上游 HD-Icons Git 图标库的后台同步、可读状态、一次有限网络重试、安全停止、最近同步摘要和设置页交互。同步始终保持HD-Icons 图标库作为扩展图标库注册表的一条记录；不得影响上传图标、其他扩展图标库、图标库 ID、目录改名和固定链接。

本方案不增加多任务队列、暂停/继续、断点续传、WebSocket/SSE、页面完整日志、通用多 Git 同步引擎或数据库。容器日志保留技术细节，页面仅显示脱敏错误。

## 2. 模块与依赖

| 职责 | 位置 |
|---|---|
| 生命周期、状态、重试、取消、暂存与发布 | `icon_library/libraries/upstream/sync.py` |
| Git 子进程、输出读取、超时、信号终止 | `icon_library/libraries/upstream/git_runner.py` |
| Git 输出与缩略图数量适配 | `icon_library/libraries/upstream/progress.py` |
| 最近 10 条摘要的原子读写 | `icon_library/libraries/upstream/history.py` |
| HD-Icons 图标库同步 HTTP 映射 | `icon_library/libraries/upstream/routes.py` |
| 自动同步设置 HTTP 映射 | `icon_library/settings/routes.py` |
| 路径与服务装配 | `icon_library/config.py`、`icon_library/bootstrap.py` |
| 页面状态区域 | `icon_library/static/js/settings.js`、`settings-modal.js`、模板与样式 |

根 `app.py` 仅保留兼容启动。同步模块不得导入 Flask、请求对象或 `app.py`。图标库目录只经 `resolve_library_path(library)` 取得，缩略图只经 `library_thumbnail_path(thumbnails_dir, library["id"])` 取得。设置由 `SettingsStore` 保存，注册表和 manifest 由图标库域保存。

## 3. 路径、配置与日志

`AppPaths` 新增 `upstream_sync_history_file`：`icons/.state/upstream-sync-history.json`。运行目录保持：

```text
icons/libraries/<library.directory>/
icons/thumbnails/libraries/<library.id>/
icons/.hd-icons-settings.json
icons/.libraries.json
icons/.state/upstream-sync-history.json
```

每次运行生成 `run_id`，仅可建立和清理：

```text
icons/libraries/.hd-icons-sync-<run-id>/repository/
icons/thumbnails/libraries/.hd-icons-sync-<run-id>/
```

网络 Git 命令保留 `GIT_HTTP_VERSION`、`GIT_SYNC_TIMEOUT`、`GIT_TERMINATE_GRACE_SECONDS`、`ALL_PROXY`/`all_proxy`。`git_environment()` 设置 `LC_ALL=C`、`LANG=C`、`GIT_TERMINAL_PROMPT=0`。网络参数为 `http.lowSpeedLimit=1`、`http.lowSpeedTime=600`，HTTP 版本非空时加入 `-c http.version=<value>`。不得把容器内 `127.0.0.1` 作为宿主机代理。

日志统一包含 `run_id`、图标库 ID、operation、phase、duration、retry 与最终结果。技术错误、命令环境、代理凭据和容器路径不得进入 HTTP 响应或摘要。

## 4. 自动同步、手动同步与停止

自动同步开关只控制未来自动任务：启动后的定时检查与每日检查在开关开启时才创建 automatic 任务。`PUT /api/settings/upstream-sync` 无论当前是否在同步都保存设置并返回成功；启用设置不隐式启动任务，关闭设置不取消已开始任务。

手动同步独立于开关。`POST /api/upstream-icons/sync` 创建 `manual` 任务；兼容的 `GET /check-update` 只转发该命令。已有活动任务时，两者返回该任务的 run_id、状态和 `202`，不得创建第二个 worker。

`POST /api/upstream-icons/stop` 请求体为：

```json
{"disable_auto_sync": false}
```

若为 true，先由设置域原子保存关闭，再请求停止。没有活动任务时返回 `409`；重复停止返回当前 `stopping` 状态和 `202`。停止只设置取消事件，绝不直接删除正式图标库。

## 5. 状态模型与摘要

`UpstreamSync.state()` 保留顶层兼容字段 `in_progress`、`last_message`、`last_success`。同时返回以下不可变快照：

```json
{
  "run_id": "uuid",
  "trigger": "manual",
  "phase": "fetching",
  "message": "正在下载HD-Icons 图标库",
  "processed": null,
  "total": null,
  "changes": {"created": null, "updated": null, "deleted": null},
  "retry": {"attempt": 0, "max_attempts": 1, "retry_at": null},
  "cancellation_requested": false,
  "started_at": "2026-08-03T12:00:00Z"
}
```

阶段只能是 `idle`、`preparing`、`fetching`、`validating`、`thumbnails`、`publishing`、`retry_wait`、`stopping`、`succeeded`、`failed`、`cancelled`。`processed/total` 只在任务总数真实可得时填写。下载与连接只显示阶段和已等待时间，不显示整体百分比。

所有状态读写在服务的状态锁内完成。worker 在 finally 中清除 `in_progress` 并写入最终状态，任何未预期异常也不能遗留运行中状态。

每次最终状态都追加摘要，保留最近 10 条：run ID、起止时间、trigger、最终状态、失败阶段、脱敏错误、可靠变化数、最终图标数、重试次数和停止标记。`history.py` 临时文件加 `os.replace()` 原子保存；缺失或损坏文件记录警告后从空历史继续。

## 6. Git 运行器与可读进度

网络命令使用：

```bash
git -c http.lowSpeedLimit=1 -c http.lowSpeedTime=600 \
  clone --depth 1 --single-branch --branch main --no-tags --progress \
  https://github.com/xushier/HD-Icons.git <staging-repository>
```

`git_runner` 以 `Popen(start_new_session=True)` 启动专属进程组，合并或并发读取 stdout/stderr，并用 UTF-8、`errors="replace"` 处理输出。读取器必须把 `\r` 和 `\n` 都视为逻辑行边界；最近输出使用 `deque(maxlen=200)`，供失败日志诊断，不能无限缓存。

`progress.py` 可将 `Enumerating objects`、`Receiving objects`、`Resolving deltas`、`Updating files` 映射为用户可读阶段，但只记录阶段和 Git 已报告的对象数量。未知输出不导致失败。若 30 秒无可报告变化，写一条心跳并更新“正在连接或下载，已等待 n 秒”。

每条网络命令使用独立 deadline。超时或取消时向专属进程组发送 `SIGTERM`，等待 `GIT_TERMINATE_GRACE_SECONDS`，仍未退出才 `SIGKILL`，最后 `wait()` 回收。返回结果必须区分 normal、failed、timed_out、cancelled；不得终止 Flask 进程。

## 7. 暂存、校验与发布

正式图标库不得执行 `git pull`、`git fetch`、`reset` 或 `clean`。每次同步在图标和缩略图暂存目录完成：

```text
创建 run_id 与取消事件
-> 创建暂存 repository，执行浅 clone
-> 校验至少一个有效图标
-> 枚举缩略图任务，生成暂存缩略图
-> 比较正式与暂存有效图标，计算变化数
-> 再次检查取消事件
-> 发布图标与缩略图，再写 manifest
-> 写最终状态和摘要
```

图标校验继续使用现有图标计数能力。只扫描一层分类目录，跳过非目录、`__pycache__`、非文件。缩略图格式保持 PNG、JPG/JPEG、GIF、WEBP、BMP、TIFF/TIF、ICO；SVG 不新增渲染依赖。每个缩略图任务完成后增加 `processed`；任一缩略图无法生成则本次失败，不发布混合版本。

变化数按有效图标相对路径和内容摘要比较：新增、消失、同路径内容变化分别记为 created/deleted/updated；无法可靠比较时使用 null。暂存结果为空、取消、超时、Git 失败或缩略图失败均清理两个暂存目录，不触碰正式目录。

发布时获取 `exclusive_operation()`，但 Git、重试等待、扫描和缩略图生成期间不持有图标库注册表锁。发布先将现有图标和缩略图目录改名为同级 run_id 备份，再将两个暂存目录替换为正式目录，保存 manifest；任何一步失败均恢复已改名备份。确认 manifest 与注册表一致后删除备份。不得先 `rmtree()` 正式图标库，也不得清理 `upload/`、其他图标库、其他缩略图根目录或 `.libraries.json`。

## 8. 重试与取消状态机

仅 TLS/RPC/EOF/连接中断、DNS 临时失败、连接超时和远端临时不可达可重试。首次可重试失败进入 `retry_wait`，`retry.attempt=1`，`retry_at` 为 3 至 5 秒后。worker 以短间隔等待，同时检查取消事件与立即重试事件；立即重试取消等待但不增加次数。

权限、配置、仓库不存在、磁盘空间、内容校验、程序异常不重试。第二次临时失败立即为 failed。取消在发布前发生时为 cancelled；发布已开始后完成发布并以 succeeded 或 failed 结束，避免半发布状态。

立即重试使用 `POST /api/upstream-icons/retry`，仅 `retry_wait` 可调用；其他状态返回 `409`。该接口不创建新 worker，只通知当前任务跳过剩余等待。

## 9. 状态接口与设置页

`GET /api/upstream-icons/status` 保留当前 `exists`、`library_id`、`library_name`、`directory`、`sync_enabled`、`syncing`、`state`、`count`、`categories`、`has_upstream_icons`、`hidden_count`、`message`，并追加 `sync`、`last_run`、`actions`。`GET /api/upstream-icons/history` 返回最近 10 条脱敏摘要。

`actions` 由服务状态决定：空闲可 `sync`；运行可 `stop` 且开关可改；`retry_wait` 可 `retry`/`stop`；最终状态可 `sync`/`history`。路由只校验请求和映射状态码，业务判断在 `UpstreamSync`。

设置页保持 3 秒轮询，新增固定同步状态区域。运行显示阶段和已等待时间或 `已处理 n / total`；重试显示倒计时、立即重试、停止；停止显示清理中；成功显示图标与变化数；失败和取消显示阶段、原因或结果、重新同步和查看记录。完整错误留在该区域，短提示只能补充。自动开关在任务运行时可操作；HD-Icons 图标库删除、改名和编辑仍在任务运行时禁用。

## 10. 并发、测试、部署与验收

服务锁保护单一 worker 和发布；状态锁保护快照；注册表锁只保护注册表短临界区。删除HD-Icons 图标库在任务运行时返回 `409`。启动可清理陈旧 `.hd-icons-sync-*`，但仅清理明确的暂存前缀。

`tests/upstream_sync/` 覆盖状态机、错误分类、Git 读取与信号、重试等待、暂存发布、回滚和历史原子写；`tests/web/` 覆盖接口状态码、设置语义和 JSON。所有 Git 使用 fake process、临时仓库或 mock，不访问 GitHub。

必须测试：默认关闭时启动/定时无网络；手动同步绕过开关；同步中开关可关闭且不取消；重复请求不启动第二 worker；取消发生在 Git、等待、缩略图和发布前均保留旧库；临时错误只重试一次；历史最多 10 条且损坏降级；发布后图标、缩略图、manifest、注册表和 `/l/<id>/...` 一致；自定义与其他图标库不受影响。

验收使用隔离数据卷和 `0.0.0.0:50560` 局域网访问：空卷启动、手动同步、自动任务、运行中关开关、重试、取消、成功发布、失败回退、容器重启、桌面与移动设置页均通过。发布前备份持久化数据；回滚恢复卷快照，不手工删除整个 `icons/`。

## 11. 实施顺序

1. 为状态、历史、Git runner、取消和暂存发布写领域测试；
2. 增加路径、history、状态模型和运行器；
3. 实现浅克隆暂存、缩略图暂存、校验、备份与发布恢复；
4. 接入一次重试、停止和立即重试；
5. 修改设置与HD-Icons 图标库同步路由，补齐状态、历史与命令接口；
6. 完成固定状态区域、Docker、隔离卷和局域网浏览器验收。

每一步完成后运行对应领域测试；最后运行全部基线测试、Docker 构建与浏览器冒烟。