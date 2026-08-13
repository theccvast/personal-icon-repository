# 决策记录：Upload 重复候选与查重入口

> 状态：已确认（2026-08-13 用户拍板）
> 关联：PRD 8.2.4、8.7。

## 背景

- 现有“手动检查”入口只对 Git Library 做重复候选推导；选择 Upload 时仅做目录对账。
- 用户要求 Upload 也提供重复候选，并把界面名称改为“查重”，不再突出“手动”二字。

## 决策内容

1. 管理页按钮与弹窗标题统一改为“查重”，不再显示“手动检查”。
2. 选择 Upload 后，结果分两个区块展示：
   - `目录差异`：只在该区块存在差异时显示；
   - `重复候选`：只在该区块存在候选时显示；
   - 两者都没有问题时，只显示一句“没有发现问题”。
3. Upload 重复候选定义：同一 Upload 内 `content_hash` 相同、格式相同、文件名不同，且 `user_status='alive'`。
4. Upload 重复候选不提供“保持独立”：每组由用户选择一个保留项，删除其余全部；未处理时下次查重继续提示。
5. Git Library 的重复候选与“保持独立”逻辑保持不变。
6. `POST /api/checks` 在 `target=upload` 时返回 `report` 与 `candidates`；`apply=true` 仍只应用目录差异，不处理重复候选。

## 影响范围

- 后端：`app/icon_library/uploads/check.py`、`app/icon_library/api/checks.py`。
- 前端：`app/icon_library/static/js/checks.js`、`app/icon_library/templates/icons.html`。
- 文档：本决策记录；PRD 8.2.4、8.7 与 MVP 验收标准。
