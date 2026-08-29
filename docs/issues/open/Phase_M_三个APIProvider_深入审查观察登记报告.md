# Phase M 三个 API Provider 深入审查观察登记报告

> 文档类型：问题 / 观察登记报告（`docs/issues/open/`）
> 登记日期：2026-08-29
> 关联任务清单：[Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md](../../tasks/active/Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md)（Phase M）
> 状态：观察均已核实；修复未定，待后续按需处理

## 背景

2026-08-29 完成 Phase M（三个 API Provider，M-001～M-005）深入审查，结论为整体完成：

- M 系列相关测试 67 项通过（`test_api_providers.py` / `test_materialize.py` / `test_candidates.py` / `test_remote_fetch.py`）；全量 pytest 462 项通过。
- 五项任务勾选均成立，不存在「声称完成但未实现」的问题（与 Phase L 的 L-007 不同）。

审查中发现以下 5 项观察，均不构成 M 系列未完成，登记供后续处理或决策。

## 观察一：M-003 Grida 的 tags / description 字段未完整接线

- 问题描述：M-003 任务写明「支持按 API 实际字段解析：vendor / file / name / tags / description」，实现只解析 vendor / file / name（locator 必需），tags / description 未进入 RawResult metadata。
- 影响：低。当前 Soft Evaluation 不使用 tags，功能行为无差异；但字段清单与实现不完全一致，未来若要按 tags 做相关性增强需要补接线。
- 约束：不新增未冻结设置；不改 PRD 语义。
- 可选方案：在 `GridaProvider` 解析时把 tags / description 写入 `metadata`（纯实现层补充，不改变 Search 语义）。
- 当前处理：登记待补；可在后续实现相关增强时一并处理。

## 观察二：M-004 Open Icon 的 name 未做 URL 编码

- 问题描述：`/v1/icons/{name}.svg` 直接字符串拼接，未对 name 做 `quote`；若 name 含 `+`、空格、`#` 等字符会生成无效 fetch URL。
- 影响：低。常规图标名不受影响；极端名字会导致该 Candidate 物化失败（按 P-003 静默淘汰，不会报错）。
- 约束：无。
- 可选方案：构造 locator 时使用 `quote(name, safe='')`。
- 当前处理：登记待补；一行改动，可在下一次 Provider 维护时处理。

## 观察三：M-001 验收缺少端到端组合测试

- 问题描述：M-001 验收「搜索 github 至少可以得到可 Materialize 的 Remote Candidate」目前由三段单测分别覆盖（Provider 解析 → Hard Filter 保留 → Materialize 下载），没有一条把 iconify 搜索 → 候选构建 → 物化串起来的集成测试。
- 影响：低。各环节行为已分别验证；Y-005 Search E2E（未勾选）正是计划中的端到端覆盖点。
- 约束：无。
- 可选方案：在 Y-005 之前补一条 monkeypatch `get_json` / `fetch_remote_asset` 的集成测试，或直接等待 Y-005。
- 当前处理：登记；建议随 Y-005 一并覆盖。

## 观察四：M-005 的 invalid JSON / HTML 失败用例为等价模拟

- 问题描述：M-005 的「invalid JSON / returned HTML」通过 monkeypatch 让 `get_json` 抛异常或返回字符串来模拟，不是真实字节级响应（如真实 HTML 页面内容或损坏 JSON 字节流）测试。
- 影响：低。代码路径等价（`get_json` 内 `json.load` 抛异常 → Provider 捕获 → 0 结果）；真实字节级差异不会改变该路径。
- 约束：无。
- 可选方案：如追求更真实，可在 `test_fake_remote.py` 基础上加字节级 500 / HTML / 损坏 JSON 用例。
- 当前处理：登记；非必须。

## 观察五：api_providers 未显式传递 FetchContext

- 问题描述：`api_providers.py` 调 `remote_json.get_json(url)` 时依赖默认 `FetchContext.CONFIGURED_SOURCE`，未显式声明来源类型；与 D-002「Remote Fetch 调用必须显式告诉底层当前来源类型」的表述有距离。
- 影响：极低。三个内置 Provider 均为固定公网地址，CONFIGURED_SOURCE 与 API_PROVIDER_ASSET 的差异（普通 LAN 放行）对它们无实际影响；「用户明确配置的 Source 可访问普通 LAN」语义也自洽。
- 约束：不改安全边界。
- 可选方案：在 `get_json` 调用处显式传 `FetchContext.CONFIGURED_SOURCE`（或为搜索请求新分类），纯显式性改进。
- 当前处理：登记；属实现整洁性，不紧急。

## 处理建议

- 观察二（URL 编码）与观察一（tags/description 接线）改动最小，可在后续 Provider 维护批次一并处理。
- 观察三建议等待 Y-005 或提前补一条集成测试。
- 观察四、五非必须，视维护节奏决定。
- 本报告问题全部处理后，按项目流转移入 `issues/closed/`。
