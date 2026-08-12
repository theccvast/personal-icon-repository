# 项目协作规则

## 项目目标

本项目是本地 Docker 部署的轻量图标仓库，统一管理用户 Upload 图标和通用 Git Library 图标，以 SQLite 管理对象、来源、同步状态和设置，并提供稳定的图标访问链接与管理能力。

HD-Icons 可以作为预配置的 Git Library，但不是独立领域类型，也不得形成专用的数据模型或同步分支。

## 当前开发阶段

当前处于新架构从零落地阶段，按实施任务清单（`docs/tasks/active/`）的批次顺序推进。

新架构功能只有在相关业务规则、数据模型和失败边界已经冻结后，才可以开始实现。未冻结事项可以分析、提出方案、验证假设和编写决策草案，但不得直接实现为数据库 Schema、持久化格式、接口、目录结构、设置项、同步状态或兼容逻辑。

用户明确要求修复旧系统行为时，可以进行范围明确的维护；该维护不得被视为新架构实现，也不得反向成为新架构约束。

## 新旧架构边界

新架构按全新系统设计：

- 不读取、扫描或迁移旧 JSON、旧目录、旧数据库或旧同步状态。
- Schema Migration 仅指新架构内部 SQLite Schema 的连续版本升级。
- 旧架构不构成兼容对象，也不构成迁移对象。

既有代码和历史文档仅可作为局部实现参考，例如 Git 操作、文件读写、校验、内容 Hash、缩略图和错误处理。不得因复用旧代码而继承其目录布局、数据模型、接口设计、同步流程、配置格式或兼容要求。

## 事实来源与文档职责

具体设计以已冻结且当前工作树可访问的决策记录为准。

PRD 定义产品目标；前情提要记录进度、背景和继续入口；旧代码、旧 PRD、迁移记录和历史方案仅作参考。若相应决策记录不存在、不可访问或仍标记为待讨论，该细节即视为未冻结，不得自行补全。

生成或更新前情提要时，只记录决策状态、未决事项与下一步顺序，不写入 git 提交、暂存等易过期状态，避免提交后文档过期需要反复修改。

前情提要可提前创建、随时更新（保持工作树最新即可），但不得提前提交；提交须待审阅通过后按明确指令进行。

用户在对话中确认但尚未记录的架构决定，应先写入正式决策记录，再开始依赖该决定的实现。

## 必须遵守

- 全程采用中文交流，提交信息也使用中文。
- 但凡是图片,全部交给claude-vision-skill这个技能来帮助理解。
- 只实现已经决定的最小范围，不为迁移、兼容或未来扩展预先增加设计。
- 相同的新架构业务语义必须复用统一入口，不得因入口不同复制两套规则。
- 新架构代码位于 `app/`，从零落地；旧代码整套归档至 `docs/历史参考/旧代码归档/`，仅作局部实现参考，不读取其运行时数据，也不得改造或恢复其目录布局、数据模型、接口设计与同步流程。
- 修改前读取与该任务直接相关的决策记录、PRD、前情提要和现有代码。
- 不得把历史目录、函数名、接口或旧单体结构视为新架构事实。

## 开发验证环境

宽屏布局的 Playwright 开发依赖不安装在仓库内，持久化于本机用户目录
`~/.local/share/pire-dev/`（2026-08-09 自 `/tmp` 迁移，避免临时目录在重启或系统清理后丢失），复用以下本机路径：

- Node 模块：`/home/c/.local/share/pire-dev/node_modules`（Playwright 1.55.x，与 `chromium-1187` 配套）。
- Chromium 缓存：`/home/c/.cache/ms-playwright`（当前为 `chromium-1187`；浏览器本体位于持久位置，不随依赖目录迁移）。
- 补充动态库：`/home/c/.local/share/pire-dev/playwright-libs/root/usr/lib/x86_64-linux-gnu`。

运行布局测试前，应用必须已启动。使用下列环境变量执行 `docs/历史参考/旧代码归档/tests/web/test_layout.cjs`；`LAYOUT_TEST_URL` 按实际验证地址设置，截图目录可通过 `LAYOUT_SCREENSHOT_DIR` 指定：

```bash
NODE_PATH=/home/c/.local/share/pire-dev/node_modules \
PLAYWRIGHT_BROWSERS_PATH=/home/c/.cache/ms-playwright \
LD_LIBRARY_PATH=/home/c/.local/share/pire-dev/playwright-libs/root/usr/lib/x86_64-linux-gnu \
LAYOUT_TEST_URL=http://127.0.0.1:50560 \
node docs/历史参考/旧代码归档/tests/web/test_layout.cjs
```

不得在仓库内安装 `node_modules` 或下载浏览器；这些依赖和截图均不得提交或同步到 `main`。

## apply_patch 工具使用约定

- `apply_patch` 是 Codex 注入 PATH 的 shell 命令包装器，不是 MCP 工具或函数工具；一律通过 `exec_command` 调用，禁止以 `function_call(name="apply_patch")` 形式直接调用。
- 收到 `unsupported call: apply_patch` 或 `command not found` 时，先执行 `command -v apply_patch` 验证环境，不得断言“环境无此工具”。

## 工作树同步规则

当前目录是独立开发工作树。操作前必须使用 Git 查询当前分支，不得依赖写死的分支名称。严禁将本工作树的全部变更同步到原主分支目录 `/home/c/projects/HD-Icons-docker`。

同步到 `main` 时，只允许选择以下文件：

- 仓库根目录的 `README*` 文件。
- Docker 构建和部署文件：`app/Dockerfile`、`app/docker-compose.yml`、`app/.dockerignore` 及运行依赖文件（如 `app/requirements.txt`）。
- 容器运行必需的应用文件：Dockerfile 的 `COPY . .` 所复制、且为应用启动或运行所需的 `app/app.py`、`app/icon_library/**` 及其依赖资源。
- 本文件 `AGENTS.md` 发生规则变更时，作为唯一的规则文件例外同步到 `main`，以便后续智能体遵守同一规则。

下列内容严禁同步到 `main`：`docs/**`（含旧代码归档）、`app/tests/**`、`app/package.json`、`app/package-lock.json`、`.venv/`、`__pycache__/`、`*.py[cod]`、`node_modules/`，以及其他缓存、迁移记录、本地工具文件和与 Docker 容器运行无关的文件。

每次同步前，必须列出目标路径并逐一确认；使用按功能拆分的提交，或使用 `git restore --source=<经确认的源分支> -- <路径>` 只取明确允许的路径。不得对整个目录或整个分支执行合并、复制或还原。

新架构需要同步白名单外的运行文件时，必须先明确更新本规则并逐项确认；不得因此同步整个目录。
