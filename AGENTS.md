# 项目协作规则

## 项目目标

本项目是本地 Docker 部署的轻量图标仓库，围绕「发现 → 搜索 → 候选 → 本地保存 → Local Icon Object → Stable Icon URL」提供个人图标的发现、保存、管理与分发能力；以 SQLite 管理对象、来源、候选与设置，并提供稳定的图标访问链接与管理能力。Browser Extension 是当前网页场景的采集与候选前端，Homepage 是可选的集成对象。

2.0 不再保留旧架构的 Sync / Library 主链（Git Source 是统一 Source/Provider，不是 Mirror/Sync）；HD-Icons 若接入只能作为普通 Git Source，不得形成独立领域类型、专用数据模型或同步分支。

## 当前开发阶段

当前处于 PIR 2.0 v0.6 实施阶段：以 `docs/PRD2.0/Personal_Icon_Repository_2.0_PRD_v0.6_正式实现基线.md` 和当前冻结决策记录为产品与架构依据；跨版本执行顺序以 `docs/tasks/active/PIR_2.0_v0.6_跨版本统一实施路线图_v1.0.md` 为准。来源身份、统一入库、Candidate 来源及 Source API/UI 改造按 `docs/tasks/active/PIR_2.0_v0.6_来源身份与统一入库改造_实施任务清单_v1.2.md` 执行；其余未被 v1.2 覆盖的总体工程、旧架构清理与最终验收仍按 `docs/tasks/active/Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md` 执行。任务状态以原始清单为记录位置，但勾选状态必须有当前代码、测试和验收证据；不得把 v1.0 的历史完成状态直接视为 v0.6 已验收。

功能只有在相关业务规则、数据模型和失败边界已经冻结后，才可以开始实现。未冻结事项可以分析、提出方案、验证假设和编写决策草案，但不得直接实现为数据库 Schema、持久化格式、接口、目录结构、设置项、候选/物化状态或兼容逻辑。

Schema Migration 仅指本项目 SQLite Schema 的连续版本升级。

## 事实来源与文档职责

具体设计以已冻结且当前工作树可访问的决策记录为准。

PRD 定义产品目标；迁移记录和历史方案仅作参考。若相应决策记录不存在、不可访问或仍标记为待讨论，该细节即视为未冻结，不得自行补全。

文档修改规范：操作 `docs/` 前必须先读取其中的 `INDEX.md`，了解各子目录用途与文档模板。

用户在对话中确认但尚未记录的架构决定，应先写入正式决策记录，再开始依赖该决定的实现。

## 必须遵守

- 全程采用中文交流，提交信息也使用中文。
- 只实现已经决定的最小范围，不为迁移、兼容或未来扩展预先增加设计。
- 相同的业务语义必须复用统一入口，不得因入口不同复制两套规则。
- 项目代码位于 `app/`（容器运行）与 `browser-extension/`（浏览器扩展，不进容器镜像）。
- 修改前读取与该任务直接相关的决策记录、PRD、每日汇总和现有代码。

## 开发验证环境

宽屏布局的 Playwright 开发依赖不安装在仓库内，持久化于本机用户目录
`~/.local/share/pire-dev/`（2026-08-09 自 `/tmp` 迁移，避免临时目录在重启或系统清理后丢失），复用以下本机路径：

- Node 模块：`/home/c/.local/share/pire-dev/node_modules`（Playwright 1.55.x，与 `chromium-1187` 配套）。
- Chromium 缓存：`/home/c/.cache/ms-playwright`（当前为 `chromium-1187`；浏览器本体位于持久位置，不随依赖目录迁移）。
- 补充动态库：`/home/c/.local/share/pire-dev/playwright-libs/root/usr/lib/x86_64-linux-gnu`。

不得在仓库内安装 `node_modules` 或下载浏览器；这些依赖和截图均不得提交或同步到 `main`。

## apply_patch 工具使用约定

- 当前 Codex 环境中，`apply_patch` 是原生提供的文件编辑工具（函数工具），直接调用即可，无需通过 `exec_command` 执行。
- 若在其他环境中 `apply_patch` 以 shell 命令包装器形式注入 PATH，再通过 `exec_command` 调用；收到 `unsupported call: apply_patch` 或 `command not found` 时，先执行 `command -v apply_patch` 验证环境，不得断言“环境无此工具”。

## 工作树同步规则

当前目录是独立开发工作树。操作前必须使用 Git 查询当前分支，不得依赖写死的分支名称。严禁将本工作树的全部变更同步到新仓库的 main 工作树（根内 `main/`）。

同步到 `main` 时，只允许选择以下文件：

- 仓库根目录的 `README*` 文件。
- 根目录的 `LICENSE`、`THIRD_PARTY_NOTICES.md` 和 `preview/`（README 引用的赞助图）。
- 发布 CI 工作流：`.github/workflows/publish-ghcr.yml`。
- Docker 构建和部署文件：`app/Dockerfile`、`app/docker-compose.yml`、`app/.dockerignore` 及运行依赖文件（如 `app/requirements.txt`）。
- 容器运行必需的应用文件：Dockerfile 的 `COPY . .` 所复制、且为应用启动或运行所需的 `app/app.py`、`app/reset-password`、`app/reset_password.py`、`app/icon_library/**` 及其依赖资源。
- 浏览器扩展代码：`browser-extension/**`（虽不进容器镜像，但属于仓库发布内容，允许同步到 `main`）。

下列内容严禁同步到 `main`：`AGENTS.md`、`.gitignore`、`docs/**`、`app/tests/**`、`app/package.json`、`app/package-lock.json`、`.venv/`、`__pycache__/`、`*.py[cod]`、`node_modules/`，以及其他缓存、迁移记录、本地工具文件和与 Docker 容器运行无关的文件。

每次同步前，必须列出目标路径并逐一确认；使用按功能拆分的提交，或使用 `git restore --source=<经确认的源分支> -- <路径>` 只取明确允许的路径。不得对整个目录或整个分支执行合并、复制或还原。

需要同步白名单外的运行文件时，必须先明确更新本规则并逐项确认；不得因此同步整个目录。

## Web UI 实现与冻结约束（待生效）

必须以用户确认的正式 Web UI 设计基线及其对应的 HTML/CSS/JavaScript 原型代码为直接实现依据。仅允许必要的数据绑定、业务接线及保持视觉与交互一致的组件化拆分；严禁依据文字描述、示意图或旧版 UI 重新生成界面，严禁擅自修改已冻结的布局、样式、尺寸、组件结构、操作入口及交互方式。旧版 UI 仅供业务接入参考。任何偏离冻结基线的 UI 变更均须事先获得用户明确授权，不得以业务开发、重构、修复或优化为由规避本约束。

**生效时间：** 本节仅在整套 Web UI 设计及对应原型代码经用户明确确认、正式冻结为实现基线后生效，以用户明确宣布冻结的时间为准。在此之前，本节处于待生效状态，不限制 UI 草案讨论与原型迭代，也不构成提前实施或擅自修改现有 UI 的授权。
