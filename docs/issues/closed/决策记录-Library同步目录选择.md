# 决策记录：Library 同步目录选择

> 状态：已确认（2026-08-11 用户对话确认：添加 Library 分两步——填仓库顶级地址后勾选至少一个顶层目录再同步；根目录散文件一律不收；范围外一概不管；详情页可追加目录，本轮不做移除）。
> 关联：PRD 8.1.1、8.5.2、13.2；Schema v6；撤回 `docs/issues/closed/决策记录-同步排除根目录与演示目录图片.md`。

## 背景与理由

- 上一轮"排除根目录与演示目录图片"规则只能覆盖有限名单，仓库其他目录中与图标无关的图片仍可能被收录，属于治标不治本。
- 改为由用户主动选择需要同步的顶层目录：同步范围完全由用户决定，根目录散文件与未勾选目录天然不收录，不再需要任何排除名单。

## 决策内容

1. **添加 Library 两步流程**：用户只填仓库顶级地址（分支可选）→ 读取远端目录树（`ls-remote` + partial clone + 顶层 `ls-tree`，只读元数据、不下载文件内容）→ 展示顶层目录供勾选 → 必须勾选至少一个目录才能继续 → 只同步所选目录。
2. **同步范围数据模型**：`library` 表新增 `sync_dirs` 列（Schema v6，JSON 数组存顶层目录名）。首次同步成功创建 Library 时写入；后续每次同步按该范围过滤。
3. **范围语义**：
   - 只收集所选顶层目录内的、扩展名合法的文件；
   - 仓库根目录顶层散文件一律不在范围内（不提供勾选入口，永不同步）；
   - 范围外文件不下载、不收录；增量同步对范围外路径不产生 create/replace/remote_deleted 等任何操作；
   - 所选目录内无合法图标时沿用 `sync_no_icons` 提示。
4. **远端目录读取端点**：新增 `POST /api/libraries/remote-dirs`（入参 `source_url`/`branch`），返回顶层目录列表与实际分支；URL 校验与添加 Library 一致。
5. **后续追加目录**：`PATCH /api/libraries/{id}` 扩展支持 `add_dirs`（追加去重），详情页提供入口；本轮不做移除，移除留待后续有实际需求再定。
6. **撤回上一轮排除规则**：删除 `names.is_library_icon_path`/`DEMO_DIRECTORIES`，同步过滤恢复为"扩展名合法 + 顶层目录在 `sync_dirs` 内"；原决策记录、PRD 8.5.2 补充段落与相关测试一并撤回。

## 影响与后续

- Schema：`SCHEMA_VERSION=6`，`MIGRATIONS[6]` 为 `library.sync_dirs TEXT NOT NULL DEFAULT '[]'`。
- 后端：`sync/engine.py` 首次/增量同步按 `sync_dirs` 过滤（统一入口 `_in_sync_dirs`）；`sync/git.py` 新增顶层目录读取；`api/libraries.py` 新增 remote-dirs 端点、POST 校验 `sync_dirs`、PATCH 支持 `add_dirs`；`sync/manager.py` 透传 `sync_dirs`。
- 前端：添加 Library 弹窗两步化；占位卡片"立即同步"也先选目录；详情页新增"添加目录"入口。
- 测试：migrations 断言 `sync_dirs` 列；引擎首次/增量范围过滤与追加目录用例；API 校验与端点用例；既有排除相关用例回退。
