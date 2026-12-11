# PIR 2.0 Web UI 统一设计与响应式适配草案 v0.1

> 文档角色：开放问题 / 后续设计方案（issues/open）
> 日期：2026-12-08（2026-12-11 更新至第十五轮定案前收口复审修正）
> 状态：讨论草案；第十五轮定案前收口修正已完成，仍待用户最终审阅与完整验收。未宣布正式冻结或实施授权。
> 范围：PIR 2.0 管理 Web UI，覆盖电脑、平板、手机；浏览器扩展本体暂不纳入本轮重设计。
> 关联：[2.0 PRD v0.5](../../PRD2.0/Personal_Icon_Repository_2.0_PRD_v0.5_正式实现基线.md)、[详细实现任务清单](../../tasks/active/Personal_Icon_Repository_2.0_详细实现任务清单_v1.0.md)、[Phase R 管理 UI 复查报告](Phase_R_Management_UI_复查与补齐方案报告.md)。

## 1. 背景与目标

此前 2.0 业务实现过程中，Web UI 发生了超出用户预期的调整，界面与交互失去统一性。用户希望重新设计完整的 Web UI，并在确认后建立明确的 UI 修改边界，避免后续业务开发擅自重构界面。

本轮目标不是重新设计后端，而是建立统一的视觉、组件、页面布局及交互规则，再接入现有 2.0 业务。PIR 应首先像一个简洁的图标资源浏览器，而不是传统企业后台管理系统。

本文记录三种状态：
- 【已认可方向】：用户已明确提出或原则上认可，可作为后续讨论依据。
- 【建议】：本轮讨论形成的推荐方案，仍允许调整。
- 【待定】：需进一步讨论或经原型验证，不得由实现者自行定案。

所有状态均不等同于正式实施授权。正式设计确认后，再建立独立实施清单及冻结基线。

【已认可设计原则】每轮先完整核对当前有效的正式 PRD 及相关决策记录，再提取必须展示的信息、操作、输入和状态，合理排列组合已有功能；不得根据旧版 UI、参考网站、原型占位控件或个人猜测增加业务、字段或组件。发现冲突先修正 UI；未确定的业务细节保持待定。已认可布局不重复讨论，只针对冲突或未决细节调整。

## 2. 视觉与产品方向

【已认可方向】

- 清爽、简约、直接，以图标本身为视觉主体；不追求装饰性设计。
- 优先考虑日常浏览、搜索、复制链接及保存图标等主要使用场景。
- 图标卡片不宜过大，尽可能利用屏幕空间。
- 电脑端为主要操作场景；平板和手机主要用于浏览与偶尔操作，允许不同交互方式，但视觉与功能语义保持统一。
- 不允许为不同设备复制三套独立业务逻辑。

【建议】

- 使用中性色背景、轻边框、适度圆角、克制的强调色；避免大面积渐变、毛玻璃、重阴影及无意义装饰。
- 统一浅色、深色与跟随系统主题；系统字体优先。
- 统一设计变量（颜色、文字、间距、圆角、边框、状态等）以及按钮、表单、菜单、弹层、卡片、反馈等组件。
- 不引入宣传区、热门推荐、大型统计仪表盘等与主要用途无关的常驻区域。

### 2.1 全局视觉变量与设计基线【统一建议基线，待最终确认】

![全局色彩、组件与三端适配预览](PIR_Web_UI_原型/全局视觉规范预览.svg)

本轮统一既有页面，不新增页面、业务组件或装饰区域。下列值已与独立 HTML 原型中的全局 token 对齐，作为最终审阅的统一建议基线；用户明确确认前仍不视为正式冻结值。

| 类别 | 统一规范 |
|---|---|
| 主背景 / 卡片 | 浅色 `#F7F8FA` / `#FFFFFF`；深色 `#141517` / `#202226` |
| 次级背景 | 浅色 `#EEF2F6`；深色 `#2B3037` |
| 正文 / 次级文字 | 浅色 `#1F2937` / `#5F6B7C`；深色 `#E5E7EB` / `#9CA3AF` |
| 边框 | 浅色 `#E4E7EB`；深色 `#34373D` |
| 品牌强调色 | 浅色 `#4E719B`；深色 `#7C9EC5` |
| 状态色 | 成功、警告、危险分别使用语义变量；不得把状态色当作装饰色 |
| 字体 | 系统字体栈，不加载远程字体；正文 14px，页面标题 19px，卡片名称 13px，来源/辅助信息 11–12px |
| 间距 | 4 / 8 / 12 / 16 / 20 / 24 / 32px 七档 |
| 圆角 | 控件 6px、卡片/列表 8px、对话框 12px |
| 控件高度 | 桌面常规 36px、紧凑 32px；触屏关键操作目标不小于 44px |
| 内容宽度 | 主内容最大 1440px；设置区最大 760px；认证面板最大 360px |

颜色、字号、间距和圆角只在根级 token 定义。页面及组件不得重新写入独立的主色、背景色或边框色；图标本身的品牌色属于图标资源，不受 UI 语义色替换。

以下为原型与后续实现共用的变量基线：

```css
:root {
  color-scheme: light;
  --color-canvas: #f7f8fa;
  --color-surface: #ffffff;
  --color-surface-muted: #eef2f6;
  --color-text: #1f2937;
  --color-text-muted: #5f6b7c;
  --color-border: #e4e7eb;
  --color-border-strong: #cbd2da;
  --color-accent: #4e719b;
  --color-accent-hover: #456b95;
  --color-on-accent: #ffffff;
  --color-success: #337A4E;
  --color-warning: #a16207;
  --color-warning-border: #e8c99b;
  --color-danger: #b42332;
  --color-danger-solid: #b42332;
  --color-danger-on-solid: #ffffff;
  --color-switch-off: #9ca3af;
  --color-switch-thumb: #ffffff;
  --shadow-card: 0 1px 2px rgb(15 23 42 / 0.04);
  --shadow-dialog: 0 14px 40px rgb(15 23 42 / 0.16);
  --font-ui: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", "Noto Sans SC", sans-serif;
  --font-2xs: 11px;
  --font-xs: 12px;
  --font-sm: 13px;
  --font-base: 14px;
  --font-lg: 16px;
  --font-xl: 19px;
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 20px;
  --space-6: 24px;
  --space-8: 32px;
  --radius-control: 6px;
  --radius-card: 8px;
  --radius-dialog: 12px;
  --radius-pill: 999px;
  --height-compact: 32px;
  --height-control: 36px;
  --height-touch: 44px;
  --content-max: 1440px;
  --settings-max: 760px;
  --auth-max: 360px;
  --motion-fast: 120ms;
  --motion-normal: 150ms;
  /* 兼容现有页面选择器的语义别名；新样式优先使用 color token。 */
  --bg: var(--color-canvas);
  --surface: var(--color-surface);
  --border: var(--color-border);
  --text: var(--color-text);
  --muted: var(--color-text-muted);
  --accent: var(--color-accent);
  --hover: var(--color-surface-muted);
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --color-canvas: #141517;
  --color-surface: #202226;
  --color-surface-muted: #2b3037;
  --color-text: #e5e7eb;
  --color-text-muted: #9ca3af;
  --color-border: #34373d;
  --color-border-strong: #4b515a;
  --color-accent: #7c9ec5;
  --color-accent-hover: #91b0d1;
  --color-on-accent: #141517;
  --color-success: #86d6a3;
  --color-warning: #f5c17c;
  --color-warning-border: #795b32;
  --color-danger: #fca5a5;
  --color-danger-solid: #991b1b;
  --color-danger-on-solid: #ffffff;
  --color-switch-off: #4b5563;
  --color-switch-thumb: #f8fafc;
  --shadow-card: 0 1px 2px rgb(0 0 0 / 0.24);
  --shadow-dialog: 0 14px 40px rgb(0 0 0 / 0.42);
}
```

### 2.2 通用组件规范【统一建议基线，待最终确认】

- **页面外壳：** 所有管理页共享同一全局顶栏、内容宽度、页面标题、主题和反馈体系；登录/初始化页使用独立居中认证布局，不显示管理工具栏。
- **页面标题与分区：** 页面标题统一层级；标题下方只放必要说明。设置、来源、通知、待处理等页面复用统一列表容器和分区面板，不重复嵌套装饰卡片。
- **按钮：** 统一主操作、次操作/描边、轻量操作、危险操作四种语义。一个操作组只突出当前主要动作；删除、清空、永久删除等危险色只用于确有破坏性的操作。
- **输入控件：** 统一边框、圆角、高度、占位符和聚焦样式。表单标签必须可见，不能用 placeholder 代替字段名称；错误必须对应真实字段或真实 API 错误。
- **列表与图标卡片：** 同一业务对象复用同一行/卡片结构；图标卡片保持紧凑，文件名与扩展名绑定，来源显示使用已确认的 Source.name 语义。不得为不同页面复制近似但不一致的卡片。
- **弹层：** 桌面居中；窄屏沿用已确认的底部操作面板/底部弹层。破坏性确认与普通详情保持清晰区分，不因统一样式而改变业务确认边界。
- **状态反馈：** 加载、空结果、真实错误、成功反馈使用同一排版和语义颜色。不能将局部来源/候选静默淘汰渲染成用户可见错误，也不能用虚假成功状态代替 API 结果。
- **图标：** 操作图标统一采用现有内联 SVG 风格，常规 16–20px、卡片图像按既定 48px 视觉尺寸；图标线宽保持约 1.7–1.8。无需为了统一额外引入图标库。
- **动效：** 仅保留轻微状态过渡；不使用持续动画、弹跳或装饰动效。遵守 `prefers-reduced-motion`。

### 2.3 三端响应式规范【统一建议基线，待最终确认】

断点统一为 **电脑端 ≥1024px、平板端 600–1023px、手机端 ≤599px**。断点只改变布局密度、入口收纳和输入方式，不复制业务逻辑，也不改变数据规则。

| 区域 | 电脑端（≥1024px） | 平板端（600–1023px） | 手机端（≤599px） |
|---|---|---|---|
| 全局顶栏 | 完整项目名称；主题、通知、待处理、管理入口 | 简称 PIR；保留主题、通知、待处理及管理入口 | 简称 PIR；通知、待处理、主题收纳到管理菜单 |
| 搜索 / 上传 | 完整搜索与高级入口；上传图标+文字 | 与电脑端相同 | 搜索常驻；上传只显示图标 |
| 来源与首字母 | 来源选择 + A–Z 快捷栏 | 来源选择 + 首字母下拉 | 来源选择 + 首字母下拉 |
| 图标网格 | 最小卡片列宽约 120px，自动填充 | 最小卡片列宽约 108px，自动填充 | 最小卡片列宽约 96px，自动填充 |
| 卡片操作 | 鼠标悬停显示操作栏；键盘聚焦同样显示，不引起卡片尺寸跳动 | 触屏点击打开共用操作面板；连接鼠标时可悬停 | 点击打开共用底部操作面板 |
| 管理列表 | 保留完整必要信息 | 隐藏非必要长地址，保留浏览、编辑、启停等操作 | 单列紧凑布局；必要操作仍可访问 |
| 弹层 | 居中对话框 | 居中对话框，宽度受视口限制 | 沿用底部弹层，内容可滚动并考虑安全区 |

- 卡片保持此前确认的紧凑尺寸和内容顺序；桌面悬停操作栏覆盖在卡片图像区域，图像轻微缩放上移，不改变卡片布局高度。键盘焦点进入卡片或操作区时显示同一操作栏。
- 平板和手机不依赖 hover。触屏点击卡片打开同一操作面板；所有已确认的卡片操作仍可在面板中访问。触控关键操作目标不小于 44×44px；搜索提交、筛选下拉、表单控件、弹层底部按钮、主题/通知筛选和来源开关均须覆盖，不只扩大顶栏图标。卡片本身不强行放大。
- 来源管理在平板和手机仍保留“浏览”入口；仅隐藏不影响识别的完整地址，不隐藏业务操作。
- 长文件名在卡片内单行省略，完整名称通过详情/可访问名称提供；长 URL、路径和错误文本允许换行或在技术详情内滚动。不得以横向滚动整个页面解决布局溢出。
- 表格或技术数据确实需要横向查看时，仅允许其自身容器横向滚动。

### 2.4 主题、可访问性与反馈【统一建议基线，待最终确认】

- 浅色主题中用于正文、链接、状态文字的语义色须在 `#F7F8FA` 与 `#FFFFFF` 上达到 WCAG AA 普通文本至少 4.5:1；深色主题在 `#141517` 与 `#202226` 上同样检查。图标品牌色不自动作为状态文字色。

- 继续使用已确认的 system / light / dark 三种主题；所有页面、弹层、控件和错误反馈均通过同一语义 token 适配主题。
- 主题颜色不得散落在页面 CSS 中；危险/警告/成功色必须使用语义 token，不能只在浅色主题定义。
- 所有可交互元素提供可见键盘焦点；按钮禁用状态、表单错误状态与当前选择状态必须可辨认。
- 触屏布局不以 hover 作为唯一操作入口；减少动效设置生效。
- 视口测试不得出现页面级横向溢出；移动端弹层与认证页考虑安全区和动态视口高度。

## 3. 参考网站与借鉴范围

以下为前期讨论的设计参考，不要求复制网站界面，也不将其视为 PIR 的业务规范。尚未完成这些网站的逐设备实际交互验证。

| 网站 | 参考内容 |
|---|---|
| [selfh.st/icons](https://selfh.st/icons/) | 自托管图标浏览、紧凑网格、搜索与复制链接 |
| [Dashboard Icons](https://dashboardicons.com/) | 自托管服务图标的展示、详情、下载和 URL 操作 |
| [Lucide](https://lucide.dev/icons/) | 高密度图标排列、低干扰的视觉结构 |
| [Simple Icons](https://simpleicons.org/) | 品牌图标为视觉主体，减少无关装饰 |
| [Iconify](https://icon-sets.iconify.design/) | 跨图标集搜索与单来源浏览 |
| [SVG Repo](https://www.svgrepo.com/) | 大量图标资源的浏览、筛选及详情分离 |

综合方向：借鉴成熟图标网站的浏览体验，保留 PIR 自身的本地管理、远程候选、稳定链接与来源管理能力。

## 4. 主页面结构（第二轮方向已认可，细节待定）

【已认可方向】采用顶部全局工具栏、图标操作区、快速筛选区与紧凑图标网格，不设常驻侧栏、手机底部导航栏或大面积标题/介绍区。全局操作与图标操作分开，低频管理入口集中收纳。不同设备复用同一页面与卡片组件。

| 区域 | 电脑端 | 平板端 | 手机端 |
|---|---|---|---|
| 全局工具栏 | 完整项目名称、主题、通知、待处理、管理菜单 | PIR 简称、主题、通知、待处理、管理菜单 | PIR 简称、管理菜单（收纳其余全局入口） |
| 图标操作区 | 常驻搜索、高级搜索入口、上传（图标+文字） | 同电脑端 | 常驻搜索、高级搜索入口、上传（加号） |
| 浏览筛选区 | 来源入口、首字母快捷筛选、当前数量 | 来源入口、首字母收纳 | 来源入口、首字母收纳 |
| 图标展示区 | 紧凑网格、按需快捷操作 | 同一网格，自适应列数与输入方式 | 同一网格，触屏操作面板 |
| 低频管理 | 来源管理、回收站、设置等经管理菜单访问 | 同电脑端 | 同一菜单，收纳通知、待处理、主题等 |

以上为布局及入口位置的认可，不代表入口背后的具体功能、筛选范围、权限、排序及请求规则已经冻结。手动检查等入口须依据正式业务能力核对；不为原型自行新增操作。

### 4.1 第二轮主页面渲染参考

![第二轮电脑、平板、手机主页面渲染](PIR_Web_UI_原型/页面预览.svg)

[打开独立 HTML/CSS/JS 原型源文件](PIR_Web_UI_原型/图标卡片原型.html)（下载后直接用浏览器打开）。第 5.6 节保留同一份完整代码。SVG 是布局视觉参考，不是浏览器实测截图；图标和数量为模拟数据；来源管理、上传与回收站已接入交互原型，其他管理入口待设计。

### 4.2 搜索与筛选专题【已认可方向】

依据正式 [PRD v0.5](../../PRD2.0/Personal_Icon_Repository_2.0_PRD_v0.5_正式实现基线.md) 的 Search 输入模型、Local Search、Source Browse、Candidate Materialization 与分页、选择及保存，以及 [v0.33](../../PRD2.0/决策记录/Personal_Icon_Repository_2.0_决策记录_v0.33.md)、[v0.36](../../PRD2.0/决策记录/Personal_Icon_Repository_2.0_决策记录_v0.36.md)、[V1.06](../../PRD2.0/决策记录/决策记录_V1.06.md)、[V1.07](../../PRD2.0/决策记录/决策记录_V1.07.md)、[V1.11](../../PRD2.0/决策记录/决策记录_V1.11.md)、[V1.13](../../PRD2.0/决策记录/决策记录_V1.13.md)。

![普通/高级搜索与候选加载视觉参考](PIR_Web_UI_原型/搜索与筛选预览.svg)

| 状态 | 本地仓库浏览 | 统一 Search | Source Browse |
|---|---|---|---|
| 对象 | 已保存 active Local Icon Object | Local / Remote Candidate | 指定可枚举来源的 Remote Candidate |
| 顺序 | 文件名（不区分大小写） | 后端统一相关性顺序 | 来源浏览顺序 |
| 筛选 | Source ID、A–Z 首字母 | 无额外筛选 | 已指定来源，无额外筛选 |
| 加载 | 本地列表分页 | 分批物化、加载更多 | 分批物化、加载更多 |

- 三种状态复用相同网格、图标卡片、详情和现有操作面板；不是三套 Search Engine。来源筛选仅过滤已经保存的图标，不触发远端 Browse 或 Search。Source Browse 仍从来源管理进入，仅真实可枚举 Provider 有入口，沿用 6.1 节返回来源管理的导航；正式保存成功后返回本地仓库。Search 模式不展示本地筛选，来源直接浏览不提供普通/高级搜索或本地筛选。
- 普通搜索接受 raw_input（名称、域名、URL 等），不在 UI 推断语义。高级按钮位于搜索提交按钮左侧；在同页展开/收起四字段表单，不再使用旧弹窗。name、domain、keywords、description 均可单独填写，空字段不参与；keywords 按用户输入分隔为数组（原型采用空格、英文及中文逗号，具体输入解析属于接线细节）。普通与高级输入分别保留；展开时普通输入不参与提交，收起恢复普通输入。切换、编辑或清空条件不自动请求，也不改变当前已提交结果；仅有效非空表单明确提交或 Enter 发起 Search。不新增格式、来源、颜色、精度或排序条件。
- 本地列表按 Source ID 筛选，以 Source Registry 当前 Source.name 为显示名称；筛选数据来自 Source Identity Registry，而不是仅来自当前启用的 Provider Configuration。若某来源配置已移除但仍被正式图标引用，该来源身份和名称仍可用于筛选与卡片展示；来源暂时不可检索不影响已保存图标。首字母为完整文件名 A–Z、不区分大小写。两条件同时生效，变化时回到第一页，电脑展示 A–Z，平板/手机下拉收纳；本地总数来自真实列表 API。无匹配显示空状态和清除筛选；不通过 URL 域名推测来源。非 A–Z 文件名仍可通过全部浏览，不在本轮增加新分类。
- 统一 Search 使用 POST /api/search；Simple 传 raw_input，Advanced 传 origin=advanced 与已填写四字段。返回 group_id、items、position、total；按 items 实际成功物化数量显示“已显示 N 个结果”，不将候选名单 total 误作最终可显示总数。加载更多使用 POST /api/search/next 的 group_id 和上次实际 position，position 达到 total 时结束；保持同一排序，不按 Local/Remote/Source 分区，不由 UI 二次排序。首批/后续 target 为 UI 性能参数，受现有 API 1–50 限制，管理端不受插件 10 个/页产品限制。
- 首批加载反馈、无结果、整体错误、候选组失效分别展示；继续加载时保留既有结果并禁用重复加载，后续请求失败可重试该批，组失效则停止旧候选操作，以最后提交的条件重新搜索。来源局部失败及远程候选物化失败静默淘汰、自动补位，不显示来源报告、失败卡或“可能不完整”，不进入 Pending/Notification。不降低过滤规则凑数。
- 新 Search 使用 supersede_group_id 替换旧组；返回仓库/放弃选择流程通过 /api/search/cancel 关闭组，恢复原本地来源、首字母、页码与浏览位置。成功保存遵循 5.7.3 关闭组并返回仓库，禁止继续操作失效候选。对迟到响应按当前请求身份丢弃，必要时释放被放弃的后端候选组，不新增持久化搜索会话。
- 详情、保存及文件名冲突复用 5.7 节；仅搜索中本地已有卡片带小型已保存标识，远程临时候选无稳定链接。候选卡片的可见信息仅为图标预览、完整文件名、来源名称三项；candidate_id 由前端内部持有并在选择时提交，不展示给用户。source_id、icon_id、fetch_locator 不交给前端。远程 slug 应按物化真实格式形成建议文件名，来源名称由后端按实际候选来源提供，不从 URL 或文件名推断。
- Candidate 展示契约：前端持有 candidate_id、thumbnail、display_name、source_name 及必要的 Local/Remote 行为属性；candidate_id 仅为内部选择凭证，不展示。卡片只可见图标预览、完整建议文件名和来源名称。source_id、icon_id、fetch_locator 不向前端暴露。规格信息仅在既有详情需要时按需提供，不增加到默认卡片。Local Candidate 的来源名称由 icon.source_id 查询 Source Registry；Remote Candidate 的来源名称由 PIR 根据实际来源上下文投影。前端不得从 URL/主机名猜 Source.name、从 MIME 猜测扩展名，或用显示名称代替 Candidate 身份。

**实现缺口（仅记录，不施工）：** 当前 icons.js 仍以本地 q 模拟搜索；高级字段、真实候选分页、取消/替换组及迟到响应接入待完成；keywords 须提交数组而非字符串。/api/icons 的 source 仍按 source_url 主机匹配，正式实现须改为直接读取 icon.source_id；Upload 需要作为固定 Source Identity 初始化，正式图标不得出现空 source_id。候选响应需投影 source_name，但不得向前端暴露 source_id；部分 API display_name 为无扩展名 slug，须按物化后的真实格式形成建议文件名。Local Candidate 对应的 existing icon_id 仍只由后端在 Resolve 阶段使用。Source Browse 现有 API 仅返回 Raw Result，须复用候选物化及保存链路，不直接将 Raw Result 伪装成可保存卡片。

原型已将高级弹窗替换为同页展开；可体验独立输入、来源 ID 和 A–Z 筛选、本地分页、搜索分批加载、返回与恢复本地状态、来源浏览及标注为演示的错误/过期状态。候选名称、顺序、position、加载等待与结果均为内存示例，不执行真实 Search、Provider Fetch、Materialization 或 API；具体批次大小不是正式业务规则。原型中的来源删除禁用按钮和未展示 Upload 内置来源仍是旧示意，需后续按 V1.14 同步；实际三端浏览器验收及最终视觉冻结仍待完成。


## 5. 图标卡片

### 5.1 默认信息结构【已认可方向】

以此前讨论的方案 B 为基础，保留图标、文件名、来源三项信息，并将原本常驻的操作栏改为按需展示的方向。

从上到下：

1. 图标预览：居中展示缩略图，保持原始宽高比。
2. 文件名：完整文件名，包含扩展名，如 docker.svg；不再另起一行展示 SVG / PNG 等格式。
3. 来源名称：正式 Local Icon 必须具有 source_id，因此始终通过 Source Registry 显示对应 Source 的当前 name，如 Dashboard Icons、HD-Icons、Iconify、Upload；即使 Provider Configuration 已移除，仍显示保留的来源名称。Remote Candidate 显示后端根据实际来源上下文提供的 source_name；不得由前端从 URL、主机名或文件名推断。
4. 快捷操作：按交互状态显示，不作为默认常驻信息行。

默认与悬停卡片渲染（含深浅色）：

![默认卡片与悬停操作栏的真实 SVG 渲染参考](PIR_Web_UI_原型/卡片预览.svg)

浅色与深色共用同一结构。卡片预览、文件名与来源使用实际字号和布局；悬停操作栏的尺寸与位置见第 5.6 节代码。

【已确认方向】依据 [V1.14 来源身份、统一分类与临时资源生命周期](../../PRD2.0/决策记录/决策记录_V1.14.md)，Source.name 是可编辑显示名称；source_id 是永久来源身份。所有正式 Local Icon 必须关联 Source Registry 中的来源身份。Source Identity 与 Provider Configuration 在逻辑上分离；移除来源配置不删除身份记录，已有图标继续通过原 source_id 显示来源名称并参与筛选；重新添加相同来源时恢复原 Source ID。来源改名不改变 Icon ID、source_id 或稳定链接。

Upload 是系统内置、固定 ID、不可删除/禁用且无 Provider 的正式来源；本地文件上传、用户直接 URL 导入归入 Upload。Git、API、Resolver 各自关联具体来源身份。source_url 只记录实际资源 URL，不用于推断来源。Candidate 的来源由 PIR 后端根据实际候选来源解析，前端只接收 source_name，不接收 source_id。

【已确认的生命周期边界】临时资源可以已经有明确来源；“未分类”不是 Source，也不是正式资产状态。正式 Icon Object 必须有 source_id；尚未正式保存的 Candidate 仅属于临时资源，UI 如需表达该状态使用“尚未入库”。

### 5.2 电脑端与鼠标输入【已认可方向】

默认只展示三项信息；搜索结果中本地已有图标额外显示右上角小型已保存标识，远程候选不增加常驻文字标签，日常本地浏览不显示该标识。鼠标悬停时显示快捷操作，离开后恢复；键盘聚焦时同样应能访问操作。标识需提供可访问名称，不能仅依赖颜色。

本地图标快捷操作为复制稳定链接、下载原图、更多操作；远程候选为保存图标（较宽点击区域）与查看详情。点击图标主体 / 文件名查看详情或放大预览；来源名称暂仅展示。

悬停操作栏应在卡片内部呈现，不向外展开，不改变卡片整体尺寸、网格位置及页面高度。优先验证不遮挡主要信息、不引起图标或文字明显跳动的表现形式。

悬停状态见上方卡片渲染及第 4.1 节页面渲染：快捷栏位于预览区内，文件名和来源位置不变，卡片外框尺寸固定。

三个按钮的具体位置、图标预览是否调整、右键菜单与更多操作关系【待定】。

### 5.3 平板与手机触屏【已认可方向】

用户明确指出平板与手机的操作频率较低，因此不宜为了保持形式一致而让每张卡片常驻三个按钮。

已认可的交互方向：
- 默认卡片与电脑端保持相同的三项信息。
- 单次点击卡片直接打开该图标的操作面板，不采用先激活卡片再点小按钮的多阶段操作。
- 手机使用底部操作面板（Bottom Sheet），平板根据可用空间使用浮动面板或弹窗。
- 面板中优先提供复制链接、下载原图和查看详情；其他管理操作收纳在同一面板或既有详情入口中。
- 不强制依赖长按，不因屏幕小而删减已定义业务能力。
- 面板打开不改变图标网格高度与位置；关闭后保持浏览位置。

触屏单击直接打开共用操作面板：本地图标依次为复制链接、下载原图、查看详情、重命名、移入回收站；远程候选仅提供保存图标、查看详情。危险操作与普通操作分隔；不为两类对象开发两套面板。具体尺寸、详情内容与业务接线待验证。

### 5.4 响应式与输入能力

【建议】分别处理两类条件：

- 屏幕可用宽度决定布局、网格列数、卡片尺寸和间距。
- 鼠标悬停能力、键盘与实际触屏输入决定快捷操作如何出现。

不能单纯以屏幕宽度或设备名称判断是否支持悬停。平板连接鼠标后可获得适合鼠标的操作能力；混合输入设备仍须保留触摸入口。

当前独立 HTML 原型的实际布局参数如下，已与第 2.1、2.3 节统一。这里的网格列宽是 minmax 下限，不是固定卡片宽度；实际卡片随可用空间自动扩展。

| 视口 | 网格列宽下限 | 普通卡片高度 | 预览区域高度 | 网格间距 |
|---|---:|---:|---:|---:|
| 电脑端（≥1024px） | 120px | 122px | 71px | 12px |
| 平板端（600–1023px） | 108px | 122px | 71px | 10px |
| 手机端（≤599px） | 96px | 116px | 65px | 8px |

| 其他属性 | 当前原型值 |
|---|---:|
| SVG 图标视觉尺寸 | 48px |
| 卡片圆角 | 8px |
| 文件名字号 / 行高 | 13px / 18px |
| 来源字号 / 行高 | 11px / 15px |
| 桌面常规控件 / 紧凑控件 | 36px / 32px |
| 触屏关键操作目标 | 设计目标不小于 44×44px；混合输入判定与实际覆盖范围待专项评估 |

回收站与重复检测卡片包含额外状态和操作内容，使用各自的内容布局，不套用普通主页面卡片固定高度。普通卡片内部采用固定网格行，依次容纳预览、文件名与来源。正式图标必须有来源名称；临时候选也按实际来源上下文提供来源名称，不设计无来源正式卡片或未分类来源占位。桌面悬停操作栏只在具备 hover 且使用精确指针时出现；键盘焦点独立触发同一操作栏；粗指针设备使用触屏操作面板及 44px 目标。混合输入设备必须同时保留触屏入口和可用的鼠标/键盘入口。当前触控目标覆盖范围与混合输入判定尚未冻结，本轮保留原型现状，另行讨论。以上仍须通过最终视口与输入方式验收。

### 5.5 对象状态与操作能力【已认可方向】

本地与远程候选共用图标、文件名、来源名称三层卡片及操作面板，保持 Search 后端统一相关性顺序，不分区、不二次排序。仅搜索中本地已有图标右上角显示小型已保存标识（无障碍名称“本地已有”）；远程候选不显示该标识，日常本地浏览也不显示。此处为 V1.07 origin 属性的视觉呈现，不改变业务属性。

| 操作 | 本地已有 | 远程候选 |
|---|---|---|
| 电脑悬停 / 键盘聚焦 | 复制稳定链接、下载原图、更多操作 | 保存图标、查看详情 |
| 触屏单击 | 共用面板：复制链接、下载原图、查看详情、重命名、移入回收站 | 共用面板：保存图标、查看详情 |

远程候选尚未正式保存时没有稳定链接，不提供本地图标管理操作。保存需遵守现有最终校验、命名冲突与 Candidate Materialization 规则。已核实当前正式保存成功即关闭 Candidate Group；用户认可保存后返回仓库、展示成功及复制稳定链接入口，不采用原地转换后继续操作旧候选。详见第 5.7 节。回收站、缺失图标的操作按实际状态后续设计。

移除来源配置只停止该来源的 Search / Browse，不销毁 Source Identity；已保存图标继续保留原 source_id、来源名称、Icon ID 与稳定链接。Source filter 通过 Source Registry 读取身份，因此即使对应配置已移除，仍可筛选引用该来源的正式图标。重新添加相同来源时恢复原 Source ID。原图缺失状态在待处理中心、回收站及重复检测详情中按实际状态展示；详情保留已知文件名、来源名和格式，不伪造缺失的文件大小/尺寸。主页面 active 图标卡片是否增加缺失标识、如何限制不可用操作仍未决定，本轮不将该状态纳入冻结，也不在原型主网格新增未确认表现。

### 5.6 可直接运行的 UI 渲染代码（草案）

以下 HTML 包含完整 CSS、卡片 DOM、示例 SVG 图标以及原生 JavaScript 交互，与[独立原型](PIR_Web_UI_原型/图标卡片原型.html)内容一致。可复制为 .html 文件直接打开。它是后续迭代的实际代码参考，而非由实现者自行重新设计的线框描述。

原型保留前轮主页面与候选卡片，并加入第四轮详情、保存、重命名、冲突和上传交互。输入 docker 搜索可体验远程候选保存，改名为 docker.svg 可模拟同名冲突；保存成功模拟关闭候选组并返回仓库。上传可选择本地文件（仅读取文件名和大小）或填写原图链接。管理菜单中的来源管理已加入第五轮列表、添加/编辑和来源浏览交互。第六轮回收站支持模拟移入、恢复、永久删除和清空。第七轮待处理中心支持三类问题和模拟处理，第八轮通知中心支持历史分页、未读筛选、详情及已读操作。第九轮完整性检查及重复检测使用独立菜单入口、模拟结果及回收站交互。所有业务均为示例，不接后端。第十轮设置、第十一轮认证、第十二轮搜索及筛选、第十三轮全局视觉变量与三端响应式规范均已接入独立交互原型；高级搜索采用 v0.33 同页展开形式。

```html
<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PIR · 第十三轮全局视觉规范原型</title>
<style>
:root {
  color-scheme: light;
  --color-canvas: #f7f8fa;
  --color-surface: #ffffff;
  --color-surface-muted: #eef2f6;
  --color-text: #1f2937;
  --color-text-muted: #5f6b7c;
  --color-border: #e4e7eb;
  --color-border-strong: #cbd2da;
  --color-accent: #4e719b;
  --color-accent-hover: #456b95;
  --color-on-accent: #ffffff;
  --color-success: #337a4e;
  --color-warning: #a16207;
  --color-warning-border: #e8c99b;
  --color-danger: #b42332;
  --color-danger-solid: #b42332;
  --color-danger-on-solid: #ffffff;
  --color-switch-off: #9ca3af;
  --color-switch-thumb: #ffffff;
  --shadow-card: 0 1px 2px rgb(15 23 42 / 0.04);
  --shadow-dialog: 0 14px 40px rgb(15 23 42 / 0.16);
  --font-ui: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", "Noto Sans SC", sans-serif;
  --font-2xs: 11px;
  --font-xs: 12px;
  --font-sm: 13px;
  --font-base: 14px;
  --font-lg: 16px;
  --font-xl: 19px;
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 20px;
  --space-6: 24px;
  --space-8: 32px;
  --radius-control: 6px;
  --radius-card: 8px;
  --radius-dialog: 12px;
  --radius-pill: 999px;
  --height-compact: 32px;
  --height-control: 36px;
  --height-touch: 44px;
  --content-max: 1440px;
  --settings-max: 760px;
  --auth-max: 360px;
  --motion-fast: 120ms;
  --motion-normal: 150ms;
  /* 兼容现有页面选择器的语义别名；新样式优先使用 color token。 */
  --bg: var(--color-canvas);
  --surface: var(--color-surface);
  --border: var(--color-border);
  --text: var(--color-text);
  --muted: var(--color-text-muted);
  --accent: var(--color-accent);
  --hover: var(--color-surface-muted);
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --color-canvas: #141517;
  --color-surface: #202226;
  --color-surface-muted: #2b3037;
  --color-text: #e5e7eb;
  --color-text-muted: #9ca3af;
  --color-border: #34373d;
  --color-border-strong: #4b515a;
  --color-accent: #7c9ec5;
  --color-accent-hover: #91b0d1;
  --color-on-accent: #141517;
  --color-success: #86d6a3;
  --color-warning: #f5c17c;
  --color-warning-border: #795b32;
  --color-danger: #fca5a5;
  --color-danger-solid: #991b1b;
  --color-danger-on-solid: #ffffff;
  --color-switch-off: #4b5563;
  --color-switch-thumb: #f8fafc;
  --shadow-card: 0 1px 2px rgb(0 0 0 / 0.24);
  --shadow-dialog: 0 14px 40px rgb(0 0 0 / 0.42);
}
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--text); font:var(--font-base)/1.5 var(--font-ui); }
button,input { font:inherit; color:inherit; }
button { cursor:pointer; }
button:focus-visible,input:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
header { display:flex; gap:12px; align-items:center; padding:12px 20px; background:var(--surface); border-bottom:1px solid var(--border); }
header strong { flex:1; }
.icon-button { display:grid; place-items:center; width:36px; height:36px; border:1px solid var(--border); border-radius:var(--radius-control); background:var(--surface); }
main { max-width:1440px; padding:20px; margin:auto; }
h1 { font-size:19px; margin:0 0 12px; font-weight:600; }
.search { display:flex; align-items:center; gap:8px; background:var(--surface); border:1px solid var(--border); border-radius:var(--radius-control); padding:8px 12px; }
.search input { width:100%; min-width:0; border:0; background:transparent; outline:none; }
.count { color:var(--muted); margin:14px 0 9px; font-size:12px; }
.icon-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(120px,1fr)); gap:10px; }
.icon-card { position:relative; height:122px; min-width:0; border:1px solid var(--border); border-radius:var(--radius-card); background:var(--surface); overflow:hidden; }
.card-body { display:grid; grid-template-rows:71px 18px 15px; justify-items:center; align-content:start; width:100%; height:100%; padding:6px; gap:2px; border:0; background:transparent; text-align:center; }
.icon-preview { height:71px; width:100%; display:grid; place-items:center; }
.icon-preview svg { width:48px; height:48px; transition:transform .12s ease; }
.filename,.source { display:block; max-width:100%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.filename { font-size:13px; font-weight:500; line-height:18px; }
.source { font-size:11px; color:var(--muted); line-height:15px; }
.source.is-empty { visibility:hidden; }
.card-actions { position:absolute; display:flex; justify-content:space-evenly; align-items:center; gap:2px; left:8px; right:8px; top:54px; height:30px; border-radius:6px; background:var(--hover); opacity:0; visibility:hidden; pointer-events:none; }
.card-actions button { display:grid; place-items:center; min-width:30px; height:28px; padding:0; border:0; border-radius:4px; background:transparent; }
.card-actions button:hover { background:var(--surface); }
@media (any-hover:hover) and (any-pointer:fine) {
  .icon-card:hover { border-color:var(--accent); }
  .icon-card:hover .card-actions { opacity:1; visibility:visible; pointer-events:auto; }
  .icon-card:has(.card-actions):hover .icon-preview svg { transform:translateY(-11px) scale(.82); }
}
/* 键盘访问独立于设备类型；触屏点击不要求先显示操作栏。 */
.icon-card:has(:focus-visible),.icon-card:has(.card-actions:focus-within) { border-color:var(--accent); }
.icon-card:has(:focus-visible) .card-actions,.icon-card:has(.card-actions:focus-within) .card-actions { opacity:1; visibility:visible; pointer-events:auto; }
.icon-card:has(.card-actions):has(:focus-visible) .icon-preview svg,.icon-card:has(.card-actions:focus-within) .icon-preview svg { transform:translateY(-11px) scale(.82); }
.icon-card[hidden] { display:none; }
dialog { width:min(380px,calc(100% - 32px)); max-height:90dvh; padding:16px; border:1px solid var(--border); border-radius:12px; background:var(--surface); color:var(--text); }
dialog::backdrop { background:rgb(0 0 0 / .28); }
.sheet-head { display:flex; align-items:center; gap:10px; padding-bottom:12px; border-bottom:1px solid var(--border); }
.sheet-head>div { flex:1; min-width:0; }
.sheet-head strong { display:block; overflow-wrap:anywhere; }
.sheet-head small { color:var(--muted); }
.sheet-actions { padding-top:6px; }
.sheet-actions button { width:100%; display:flex; gap:12px; align-items:center; min-height:44px; padding:8px; border:0; background:transparent; border-radius:6px; text-align:left; }
.sheet-actions button:hover { background:var(--hover); }
.sheet-actions .danger { color:var(--color-danger); border-top:1px solid var(--border); border-radius:0; }
#detail { padding:14px 0; text-align:center; }
#detail[hidden] { display:none; }
#detail svg { display:block; margin:8px auto; }
#feedback { min-height:18px; font-size:12px; color:var(--muted); }
@media (max-width:599px) {
  header { padding:10px 12px; }
  main { padding:12px; }
  .icon-grid { grid-template-columns:repeat(auto-fill,minmax(96px,1fr)); gap:8px; }
  .card-body { grid-template-rows:65px 18px 15px; }
  .icon-preview { height:65px; }
  .card-actions { top:48px; }
  .filename { font-size:12px; }
  dialog { position:fixed; inset:auto 0 0; margin:0; width:100%; max-width:none; border-radius:16px 16px 0 0; padding-bottom:max(16px,env(safe-area-inset-bottom)); }
  dialog::before { content:""; display:block; width:32px; height:4px; background:var(--border); border-radius:4px; margin:0 auto 12px; }
}
@media(prefers-reduced-motion:reduce){ * { transition:none!important; } }

/* 第二轮主页面布局；筛选行为只用于原型验证，尚非 Search 契约。 */
.topbar {gap:8px;}
.brand-mark {display:grid;place-items:center;width:28px;height:28px;flex:none;background:var(--accent);color:var(--color-on-accent);border-radius:6px;}
.brand {min-width:0;}
.brand-short,.mobile-menu {display:none;}
.desktop-menu,.mobile-menu {line-height:0;}
.toolbar,.browse-bar {display:flex;align-items:center;gap:8px;}
.toolbar .search {flex:1;min-width:0;padding:0 0 0 12px;height:36px;}
.search-submit {height:34px;width:36px;flex:none;display:grid;place-items:center;border:0;border-left:1px solid var(--border);background:transparent;border-radius:0 6px 6px 0;}
.toolbar .icon-button {flex:none;}
.upload-button {display:flex;align-items:center;justify-content:center;gap:5px;flex:none;height:36px;padding:0 12px;border:0;border-radius:var(--radius-control);background:var(--accent);color:var(--color-on-accent);}
.browse-bar {margin:12px 0 8px;justify-content:space-between;}
.browse-bar select,.prototype-form select {height:34px;max-width:100%;background:var(--surface);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:0 8px;font:inherit;}
.browse-bar .count {margin:0;text-align:right;}
.letter-bar {display:flex;flex-wrap:wrap;gap:3px;margin:0 0 10px;}
.letter-bar button {padding:3px 6px;min-width:22px;border:0;border-radius:4px;background:transparent;color:var(--muted);font-size:12px;}
.letter-bar button[aria-pressed="true"] {background:var(--hover);color:var(--text);font-weight:600;}
.sr-only {position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0;}
.empty {padding:24px 0;text-align:center;color:var(--muted);}
.prototype-form {display:grid;gap:10px;padding:12px 0 0;}
.prototype-form label {display:grid;gap:4px;font-size:13px;}
.prototype-form input {height:36px;padding:0 8px;background:var(--surface);border:1px solid var(--border);border-radius:6px;width:100%;}
.prototype-note {font-size:12px;color:var(--muted);margin:0;}
.dialog-footer {display:flex;justify-content:flex-end;gap:8px;}
.dialog-footer button {border:1px solid var(--border);border-radius:6px;background:var(--surface);padding:7px 12px;}
.dialog-footer button.primary {background:var(--accent);color:var(--color-on-accent);border-color:var(--accent);}
@media(max-width:1023px){.brand-full,.letter-bar{display:none;}.brand-short{display:inline;}}
@media(min-width:1024px){.compact-letter{display:none!important;}}
@media(max-width:599px){.wide-action,.desktop-menu,.upload-button span{display:none;}.mobile-menu{display:inline;}.upload-button{width:36px;padding:0;}.topbar{gap:6px;}.browse-bar select{max-width:60%;}.count{font-size:11px;}}

/* 第三轮已认可：候选复用卡片；只有搜索中的本地已有图标显示角标。 */
[hidden]{display:none!important;}
.local-mark{position:absolute;right:5px;top:5px;line-height:0;pointer-events:none;color:var(--color-success);}
.card-actions .save-action{display:flex;align-items:center;justify-content:center;gap:3px;flex:1;font-size:12px;}
.back-button{border:0;background:transparent;color:var(--accent);padding:4px 0;white-space:nowrap;}
.search-label{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12px;color:var(--muted);}
#search-state .count{white-space:nowrap;}
#sheet[data-origin="remote"] .sheet-actions [data-action="save"]{font-weight:600;color:var(--accent);}

/* 第四轮：统一详情、文件名编辑与上传弹层；不接真实业务。 */
.operation-dialog{width:min(510px,calc(100% - 32px));}
.operation-dialog .sheet-head{justify-content:space-between;}
.operation-dialog .prototype-form{gap:12px;}
.detail-preview{display:grid;place-items:center;min-height:130px;background:var(--hover);border-radius:var(--radius-card);}
.detail-preview svg{width:96px;height:96px;}
.detail-name{font-size:16px;font-weight:600;margin:8px 0 0;overflow-wrap:anywhere;}
.detail-source{color:var(--muted);font-size:12px;margin:0 0 12px;}
.detail-fields{display:grid;gap:8px;border-top:1px solid var(--border);padding:12px 0;text-align:left;}
.detail-fields>div{display:flex;justify-content:space-between;gap:12px;font-size:13px;overflow-wrap:anywhere;}
.detail-fields dt{color:var(--muted);flex:none;}
.detail-fields dd{margin:0;text-align:right;min-width:0;}
.detail-link{display:flex;gap:6px;align-items:center;}
.detail-link input{flex:1;min-width:0;border:1px solid var(--border);border-radius:6px;background:var(--surface);padding:8px;font:12px inherit;}
.detail-link button,.detail-footer button,.small-button{border:1px solid var(--border);border-radius:6px;background:var(--surface);padding:7px 10px;}
.detail-footer{display:flex;justify-content:flex-end;gap:8px;margin-top:12px;}
.detail-footer .primary,.dialog-footer .primary{background:var(--accent);color:var(--color-on-accent);border-color:var(--accent);}
.edit-summary{display:flex;gap:12px;align-items:center;}
.edit-summary svg{width:48px;height:48px;flex:none;}
.edit-summary small{display:block;color:var(--muted);}
.inline-error{color:var(--color-danger);font-size:12px;margin:0;}
#overwrite-row{display:flex;align-items:center;gap:8px;}
#overwrite-row input{width:auto;height:auto;}
.dialog-footer button:disabled{opacity:.45;cursor:not-allowed;}
.dialog-footer button.danger{background:var(--color-danger-solid);color:var(--color-on-accent);border-color:var(--color-danger-solid);}
.upload-tabs{display:flex;gap:4px;background:var(--hover);padding:3px;border-radius:var(--radius-control);margin-top:12px;}
.upload-tabs button{flex:1;border:0;border-radius:5px;background:transparent;padding:7px;}
.upload-tabs button[aria-pressed="true"]{background:var(--surface);font-weight:600;}
.drop-area{border:1px dashed var(--muted);border-radius:var(--radius-card);padding:18px;text-align:center;display:grid;gap:8px;justify-items:center;}
.drop-area.dragging{border-color:var(--accent);background:var(--hover);}
.file-list{list-style:none;margin:0;padding:0;max-height:200px;overflow:auto;}
.file-list li{display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid var(--border);}
.file-list li>div{flex:1;min-width:0;overflow-wrap:anywhere;}
.file-list small{display:block;color:var(--muted);}
.file-list button{border:0;background:transparent;padding:6px;}
.file-summary{display:flex;justify-content:space-between;align-items:center;color:var(--muted);font-size:12px;}
.name-tools{display:flex;gap:6px;flex-wrap:wrap;}
.success-panel{text-align:center;padding:20px 0;}
.success-panel strong{display:block;font-size:16px;margin-bottom:8px;}
.success-panel p{color:var(--muted);overflow-wrap:anywhere;}
@media(max-width:599px){.operation-dialog{width:100%;max-width:none;}.detail-preview{min-height:110px;}}

/* 第五轮来源管理：复用主题、按钮、表单、弹层与图标网格。 */
.source-page-head{display:flex;align-items:center;gap:12px;margin-bottom:12px;}
.source-page-head h1{margin:0;flex:1;min-width:0;font-size:16px;overflow-wrap:anywhere;}
.source-list{border:1px solid var(--border);border-radius:8px;background:var(--surface);padding:0 12px;}
.source-row-demo{display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid var(--border);}
.source-row-demo:last-child{border-bottom:0;}
.source-type-icon{width:34px;height:34px;flex:none;display:grid;place-items:center;background:var(--hover);border-radius:6px;color:var(--muted);}
.source-meta{flex:1;min-width:0;display:grid;gap:3px;}
.source-meta strong{font-size:13px;overflow-wrap:anywhere;}
.source-meta small{font-size:11px;color:var(--muted);}
.source-address{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.source-control{display:flex;align-items:center;gap:8px;flex:none;}
.source-toggle{width:34px;height:20px;border:0;border-radius:12px;background:var(--color-switch-off);padding:3px;display:flex;align-items:center;}
.source-toggle[aria-checked="true"]{background:var(--accent);justify-content:flex-end;}
.source-toggle span{width:14px;height:14px;background:var(--color-switch-thumb);border-radius:50%;}
.source-form-section{display:grid;gap:10px;}
.source-dir-list{display:grid;gap:8px;max-height:220px;overflow:auto;padding:10px;border:1px solid var(--border);border-radius:6px;}
.source-dir-list label{display:flex;gap:8px;align-items:center;}
.source-dir-list input{width:auto;height:auto;}
.source-readonly{color:var(--muted);overflow-wrap:anywhere;font-size:12px;}
.source-menu{display:grid;gap:6px;}
.source-menu button{text-align:left;min-height:36px;}
.source-menu .danger{color:var(--color-danger);}
.source-browse-head{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:12px 0;color:var(--muted);font-size:12px;}
.source-load-more{display:flex;justify-content:center;margin-top:12px;}
@media(max-width:1023px){.source-address,.source-browse-wide{display:none!important;}}
@media(max-width:599px){.source-list{padding:0 9px;}.source-row-demo{gap:8px;}.source-control{gap:5px;}.source-type-icon{width:30px;height:30px;}}

/* 第六轮：回收站卡片复用预览和按需操作区，附加必要的时间与状态。 */
.trash-card{height:auto;display:flex;flex-direction:column;}
.trash-card .card-body{height:122px;}
.trash-meta{min-height:42px;margin:auto 6px 0;padding:3px 0;border-top:1px solid var(--border);display:grid;place-content:center;text-align:center;gap:1px;color:var(--muted);font-size:11px;}
.trash-meta .expired{color:var(--color-danger);}
.trash-meta .missing{color:var(--color-warning);}
.trash-card .card-actions .danger{color:var(--color-danger);}
.trash-card button:disabled,#sheet button:disabled{opacity:.4;cursor:not-allowed;}
.trash-clear{border:1px solid var(--border);border-radius:var(--radius-control);background:var(--surface);color:var(--color-danger);display:flex;align-items:center;gap:5px;padding:7px 10px;}
.trash-clear:disabled{opacity:.4;cursor:not-allowed;}
.trash-empty{text-align:center;padding:48px 12px;color:var(--muted);}
.trash-empty strong{display:block;color:var(--text);margin:8px 0;}
.trash-confirm-text{font-size:13px;overflow-wrap:anywhere;}
.trash-confirm-note{color:var(--muted);font-size:12px;}
#trash-confirm-submit.danger{background:var(--color-danger-solid);color:var(--color-on-accent);border-color:var(--color-danger-solid);}
@media(max-width:599px){.trash-card .card-body{height:116px;}.trash-clear{font-size:12px;} .trash-meta{font-size:11px;}}

/* 第七轮：待处理中心。沿用统一列表、操作面板与反馈，不新增业务状态。 */
.pending-page-head{display:flex;align-items:center;gap:12px;margin-bottom:6px;}
.pending-page-head h1{flex:1;min-width:0;margin:0;font-size:17px;}
.pending-summary{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:8px 0 18px;color:var(--muted);font-size:12px;}
.pending-groups{display:grid;gap:18px;}
.pending-group-title{display:flex;align-items:center;gap:8px;margin:0 0 8px;font-size:13px;font-weight:600;}
.pending-group-title small{color:var(--muted);font-weight:400;}
.pending-list{border:1px solid var(--border);border-radius:8px;background:var(--surface);padding:0 12px;}
.pending-row{display:grid;grid-template-columns:36px minmax(0,1fr) auto;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid var(--border);}
.pending-row:last-child{border-bottom:0;}
.pending-kind-icon{width:34px;height:34px;display:grid;place-items:center;background:var(--hover);border-radius:var(--radius-control);color:var(--muted);}
.pending-kind-icon svg{width:19px;height:19px;}
.pending-row-info{min-width:0;display:grid;gap:3px;}
.pending-row-info strong{font-size:13px;font-weight:550;overflow-wrap:anywhere;}
.pending-row-info small{font-size:11px;color:var(--muted);overflow-wrap:anywhere;}
.pending-row-info .pending-error{color:var(--color-warning);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.pending-row-actions{display:flex;align-items:center;gap:6px;}
.pending-button{min-height:34px;padding:6px 11px;border:1px solid var(--border);border-radius:6px;background:var(--surface);font-size:12px;white-space:nowrap;}
.pending-button:hover{background:var(--hover);}
.pending-button.primary{background:var(--accent);border-color:var(--accent);color:var(--color-on-accent);}
.pending-button.danger{color:var(--color-danger);}
.pending-button:disabled{opacity:.45;cursor:not-allowed;}
.pending-status{min-height:20px;margin:12px 0 0;color:var(--muted);font-size:12px;}
.pending-empty{padding:56px 16px;text-align:center;color:var(--muted);}
.pending-empty strong{display:block;color:var(--text);font-size:14px;margin:10px 0 4px;}
#pending-dialog{width:min(520px,calc(100% - 32px));}
#pending-dialog .pending-dialog-body{display:grid;gap:12px;padding:14px 0;max-height:min(66dvh,560px);overflow:auto;}
.pending-dialog-summary{display:grid;gap:4px;padding:10px 12px;background:var(--hover);border-radius:var(--radius-card);}
.pending-dialog-summary strong{font-size:14px;overflow-wrap:anywhere;}
.pending-dialog-summary small,.pending-muted{font-size:12px;color:var(--muted);}
.pending-detail-grid{display:grid;gap:9px;padding:4px 0;}
.pending-detail-line{display:flex;justify-content:space-between;gap:16px;font-size:12px;}
.pending-detail-line span:first-child{color:var(--muted);flex:none;}
.pending-detail-line span:last-child{text-align:right;overflow-wrap:anywhere;min-width:0;}
.pending-action-list{display:grid;gap:6px;}
.pending-action-list button{display:flex;align-items:center;gap:10px;width:100%;min-height:42px;padding:9px 10px;border:1px solid var(--border);border-radius:var(--radius-control);background:var(--surface);text-align:left;font-size:13px;}
.pending-action-list button:hover{background:var(--hover);}
.pending-action-list button.danger{color:var(--color-danger);}
.pending-inline-error{padding:10px 12px;border:1px solid var(--color-warning-border);border-radius:var(--radius-card);background:var(--hover);font-size:12px;color:var(--color-warning);}
.pending-search-row{display:flex;gap:8px;}
.pending-search-row input,.pending-file-field input[type=text]{min-width:0;flex:1;border:1px solid var(--border);border-radius:6px;background:var(--surface);padding:8px 10px;}
#pending-dialog .pending-candidate-list{grid-template-columns:repeat(auto-fill,minmax(96px,1fr));}
.pending-candidate .card-body[aria-pressed=true]{box-shadow:inset 0 0 0 2px var(--accent);border-radius:inherit;background:var(--hover);}
.pending-candidate:has(.card-body[aria-pressed=true]){border-color:var(--accent);}
.pending-file-field{display:grid;gap:6px;min-width:0;}
.pending-file-field input{width:100%;min-width:0;}
.pending-file-field small{overflow-wrap:anywhere;}
.pending-dialog-footer{display:flex;justify-content:flex-end;gap:8px;padding-top:10px;border-top:1px solid var(--border);}
.pending-note{font-size:12px;color:var(--muted);line-height:1.55;}
@media(max-width:599px){
 .pending-page-head{gap:8px;}
 .pending-row{grid-template-columns:minmax(0,1fr) auto;gap:8px;padding:11px 0;}
 .pending-kind-icon{display:none;}
 .pending-row-info strong{font-size:12px;}
 .pending-row-actions{gap:4px;}
 .pending-button{padding:6px 8px;font-size:11px;}
 .pending-summary{margin-bottom:14px;}
 #pending-dialog{position:fixed;inset:auto 0 0;width:100%;max-width:none;max-height:88dvh;margin:0;border-radius:14px 14px 0 0;border-bottom:0;padding:16px;}
 #pending-dialog .pending-dialog-body{max-height:65dvh;}
}

/* 第八轮通知中心：历史快照与已读操作。 */
#notifications,#pending{position:relative;}
.notification-count-badge{position:absolute;top:-4px;right:-5px;min-width:16px;height:16px;padding:0 3px;border-radius:9px;background:var(--accent);color:var(--color-on-accent);display:grid;place-items:center;font-size:10px;line-height:16px;pointer-events:none;}
.notification-menu-count{margin-left:auto;font-size:11px;color:var(--muted);}
.notification-tools{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:12px 0;}
.notification-tabs{display:flex;gap:4px;padding:3px;border-radius:var(--radius-control);background:var(--hover);}
.notification-tabs button{border:0;background:transparent;padding:6px 10px;border-radius:5px;white-space:nowrap;font-size:12px;}
.notification-tabs button[aria-pressed=true]{background:var(--surface);font-weight:600;}
.notification-row{display:flex;align-items:center;gap:10px;padding:12px 0;border-bottom:1px solid var(--border);}
.notification-row:last-child{border-bottom:0;}
.notification-dot{width:8px;height:8px;border-radius:50%;flex:none;background:transparent;}
.notification-row[data-unread=true] .notification-dot{background:var(--accent);}
.notification-open{border:0;background:transparent;padding:0;text-align:left;flex:1;min-width:0;display:grid;gap:4px;}
.notification-open strong{font-size:13px;font-weight:400;overflow-wrap:anywhere;}
.notification-row[data-unread=true] .notification-open strong{font-weight:600;}
.notification-open span{font-size:12px;overflow-wrap:anywhere;}
.notification-open small{color:var(--muted);font-size:11px;}
.notification-row .icon-button{flex:none;}
.notification-pager{display:flex;align-items:center;justify-content:center;gap:12px;margin:16px 0;font-size:12px;color:var(--muted);}
.notification-pager button:disabled,#notification-read-all:disabled{opacity:.45;cursor:not-allowed;}
.notification-detail{display:grid;gap:12px;padding-top:14px;}
.notification-detail h2{font-size:16px;margin:0;}
.notification-detail .technical{border-top:1px solid var(--border);padding-top:10px;}
.notification-detail summary{cursor:pointer;font-size:13px;font-weight:500;}
.notification-detail pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--hover);border-radius:6px;padding:10px;font-size:12px;max-height:220px;overflow:auto;}
.notification-copy-row{display:flex;justify-content:flex-end;}
@media(max-width:599px){.notification-row{gap:7px;}.notification-tabs button{padding:6px 8px;}.notification-tools .prototype-note{font-size:11px;}.notification-row .icon-button{width:28px;}}

/* 第九轮：手动完整性检查和重复图标检测。 */
#duplicate-dialog{width:min(720px,calc(100% - 32px));}
.check-body{display:grid;gap:12px;padding-top:12px;max-height:65dvh;overflow:auto;}
.check-summary-row{display:flex;justify-content:space-between;gap:12px;font-size:13px;padding:5px 0;}
.check-group{display:grid;gap:8px;padding:12px 0;border-bottom:1px solid var(--border);}
.check-group:last-child{border-bottom:0;}
.check-group-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:13px;}
.check-group-head details{margin-left:auto;font-size:11px;color:var(--muted);max-width:100%;overflow-wrap:anywhere;}
.check-group-head summary{cursor:pointer;text-align:right;}
.check-group-head code{display:block;padding:6px 0;user-select:all;}
.duplicate-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px;}
.icon-card.duplicate-card{height:auto;min-height:174px;display:flex;flex-direction:column;align-items:stretch;padding:6px;gap:5px;}
.duplicate-card .card-body{height:112px;width:100%;position:relative;grid-template-rows:63px 18px 15px;}
.duplicate-card .icon-preview{height:63px;}
.duplicate-card .icon-preview svg{width:48px;height:48px;}
.duplicate-card .duplicate-spec{font-size:11px;color:var(--muted);text-align:center;min-height:15px;}
.duplicate-card .duplicate-buttons{display:flex;flex-wrap:wrap;justify-content:space-evenly;border-top:1px solid var(--border);padding-top:3px;}
.duplicate-card .duplicate-buttons button{font-size:11px;border:0;background:transparent;padding:6px 4px;}
.duplicate-card .duplicate-buttons .danger{color:var(--color-danger);}
.check-result-head{display:flex;align-items:center;justify-content:space-between;gap:8px;}
#duplicate-confirm-submit{background:var(--color-danger-solid);color:var(--color-on-accent);border-color:var(--color-danger-solid);}
@media(max-width:599px){#duplicate-dialog{width:100%;max-width:none;}.duplicate-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;}.duplicate-card .card-body{height:112px;} .duplicate-card .duplicate-buttons button{font-size:11px;}.check-group-head details{max-width:100%;}}

/* 第十轮：普通设置、独立扩展访问配置。 */
.settings-content{max-width:760px;margin:auto;display:grid;gap:18px;}
.settings-content h2{font-size:14px;margin:0 0 8px;font-weight:600;}
.settings-panel{border:1px solid var(--border);background:var(--surface);border-radius:8px;padding:14px;display:grid;gap:12px;}
.settings-row{display:flex;align-items:center;justify-content:space-between;gap:12px;}
.settings-row>div:first-child{flex:1;min-width:0;}
.settings-row strong,.settings-field>label{font-size:13px;font-weight:550;}
.settings-row small,.settings-field small{display:block;font-size:11px;color:var(--muted);margin-top:4px;line-height:1.5;}
.settings-rule{border:0;border-top:1px solid var(--border);margin:0;}
.settings-field{display:grid;gap:6px;}
.settings-field input,.settings-number,.settings-select{border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);padding:8px;min-width:0;}
.settings-field input{width:100%;}
.settings-field input[aria-invalid=true],.settings-number[aria-invalid=true]{border-color:var(--color-danger-solid);}
.settings-number{width:86px;}
.settings-unit{display:flex;align-items:center;gap:6px;flex:none;font-size:12px;}
.settings-theme-options{display:flex;gap:4px;flex-wrap:wrap;padding:3px;background:var(--hover);border-radius:var(--radius-control);}
.settings-theme-options button{background:transparent;border:0;border-radius:5px;padding:7px 10px;font-size:12px;}
.settings-theme-options button[aria-pressed=true]{background:var(--surface);font-weight:600;}
.settings-preview,.settings-readonly{background:var(--hover);padding:10px;border-radius:6px;overflow-wrap:anywhere;font-size:12px;}
.settings-warning{color:var(--color-warning);font-size:12px;line-height:1.5;}
:root[data-theme=dark] .settings-warning{color:var(--color-warning);}
.settings-actions{display:flex;align-items:center;justify-content:flex-end;gap:8px;flex-wrap:wrap;}
.settings-actions .prototype-note{margin-right:auto;}
.settings-actions button:disabled{opacity:.4;cursor:not-allowed;}
.settings-entry-demo{display:flex;align-items:center;gap:12px;width:100%;border:0;background:transparent;text-align:left;padding:0;}
.settings-entry-demo span:first-child{flex:1;display:grid;gap:4px;}
.settings-entry-demo small{font-size:11px;color:var(--muted);}
.settings-state{font-size:12px;color:var(--muted);}
.settings-password{font-size:12px;}
.settings-confirm-copy{font-size:13px;line-height:1.6;}
@media(max-width:599px){.settings-content{gap:14px;}.settings-panel{padding:12px;}.settings-row{gap:8px;}.settings-number{width:76px;}.settings-row.theme-row{align-items:flex-start;flex-direction:column;}.settings-theme-options{width:100%;}.settings-theme-options button{flex:1;}.settings-actions .prototype-note{flex-basis:100%;}.settings-entry-demo{gap:8px;}}

/* 第十一轮：共用认证表单、管理密码页面与服务故障状态。 */
.auth-screen{min-height:100dvh;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:22px;padding:24px 16px;}
.auth-screen[hidden],#auth-settings-page[hidden]{display:none;}
.auth-brand{display:grid;justify-items:center;gap:10px;text-align:center;}
.auth-brand-mark{display:grid;place-items:center;width:48px;height:48px;background:var(--surface);border:1px solid var(--border);border-radius:10px;}
.auth-brand strong{font-size:18px;font-weight:600;}
.auth-panel{width:min(360px,100%);border:1px solid var(--border);background:var(--surface);border-radius:12px;padding:22px;display:grid;gap:14px;}
.auth-panel h1{font-size:19px;margin:0;}
.auth-panel p{margin:0;}
.auth-form{display:grid;gap:14px;}
.auth-password-row{display:flex;align-items:center;gap:6px;}
.auth-password-row input{flex:1;min-width:0;}
.auth-password-row button{flex:none;}
.auth-panel .primary{width:100%;min-height:38px;}
.auth-skip{width:100%;background:transparent;border:0;padding:8px;color:var(--muted);}
.auth-inline-error{font-size:12px;color:var(--color-danger);line-height:1.5;}
:root[data-theme=dark] .auth-inline-error{color:var(--color-danger);}
.auth-demo-tools{width:min(360px,100%);display:flex;flex-wrap:wrap;gap:6px;justify-content:center;}
.auth-demo-tools[hidden]{display:none;}
.auth-demo-tools small{width:100%;text-align:center;color:var(--muted);}
#auth-settings-page .settings-panel{max-width:100%;}
#auth-settings-page .auth-form{max-width:440px;}
.auth-failure{align-items:center;text-align:center;}
.auth-failure svg{width:40px;height:40px;color:var(--muted);}
@media(max-width:599px){.auth-panel{padding:18px;}.auth-brand strong{font-size:16px;}.auth-screen{gap:16px;}}

/* 第十二轮：同页结构化搜索、独立本地筛选与候选加载。 */
#search-form{display:grid;gap:10px;margin:0;}
#search-form .toolbar{margin-bottom:0;}
#advanced{flex:none;display:flex;align-items:center;gap:4px;white-space:nowrap;padding:0 9px;width:auto;}
#advanced[aria-expanded=true]{background:var(--hover);font-weight:600;}
#advanced-panel{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding:12px;border:1px solid var(--border);border-radius:var(--radius-card);background:var(--surface);}
#advanced-panel label{display:grid;gap:4px;font-size:12px;}
#advanced-panel input{height:36px;padding:0 9px;min-width:0;width:100%;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);}
#advanced-panel .advanced-footer{grid-column:1/-1;display:flex;justify-content:flex-end;}
#search-form input:disabled{opacity:.55;}
#search-form button:disabled{opacity:.45;cursor:not-allowed;}
#gallery-page .compact-letter{display:flex;align-items:center;gap:6px;}
#search-state{margin-top:10px;}
#search-state .search-label{overflow-wrap:anywhere;min-width:0;}
#search-status{margin:8px 0;}
#search-status:empty{display:none;}
.gallery-pagination{display:flex;align-items:center;justify-content:center;gap:10px;margin:16px 0;font-size:12px;color:var(--muted);}
.gallery-pagination button:disabled{opacity:.45;cursor:not-allowed;}
.search-demo-controls{margin-top:12px;color:var(--muted);font-size:11px;}
.search-demo-controls summary{cursor:pointer;}
.search-demo-controls button{margin:6px 6px 0 0;}
@media(max-width:599px){#advanced-panel{grid-template-columns:minmax(0,1fr);}.search-label{font-size:11px;}#advanced{padding:0 6px;}.gallery-pagination{gap:6px;}#search-state{flex-wrap:wrap;}}

/* 第十三轮统一视觉层：本层是原型视觉变量与公共组件的唯一规范入口。 */
body { font-family:var(--font-ui); font-size:var(--font-base); line-height:1.5; }
header { min-height:52px; padding:10px 20px; gap:12px; }
main { width:100%; max-width:var(--content-max); padding:20px 24px 40px; }
h1,.source-page-head h1,.pending-page-head h1 { font-size:var(--font-xl); line-height:1.35; font-weight:600; }
.page-subtitle,.prototype-note { line-height:1.5; }
.icon-grid { gap:var(--space-3); }
.icon-card { border-radius:var(--radius-card); border-color:var(--border); background:var(--surface); box-shadow:none; }
.icon-card .filename { font-size:var(--font-sm); line-height:18px; }
.icon-card .source { font-size:var(--font-2xs); line-height:15px; }
.icon-button { width:36px; height:36px; border-radius:var(--radius-control); }
.upload-button,.small-button,.pending-button,.trash-clear,.dialog-footer button,.detail-footer button,.detail-link button,.pending-action-list button { min-height:var(--height-control); border-radius:var(--radius-control); }
.upload-button { background:var(--accent); color:var(--color-on-accent); }
.primary,.dialog-footer button.primary,.detail-footer .primary,.pending-button.primary { background:var(--accent); border-color:var(--accent); color:var(--color-on-accent); }
.danger,.dialog-footer button.danger,#trash-confirm-submit.danger,#duplicate-confirm-submit { color:var(--color-danger); }
.dialog-footer button.danger,#trash-confirm-submit.danger,#duplicate-confirm-submit { background:var(--color-danger-solid); border-color:var(--color-danger-solid); color:var(--color-danger-on-solid); }
input:not([type="checkbox"]):not([type="radio"]),select,textarea { font-family:var(--font-ui); color:var(--text); }
input::placeholder,textarea::placeholder { color:var(--muted); opacity:1; }
button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,summary:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
button:disabled,[aria-disabled="true"] { cursor:not-allowed; opacity:.48; }
dialog { border-radius:var(--radius-dialog); box-shadow:var(--shadow-dialog); max-height:90dvh; }
.settings-panel,.source-list,.pending-list { border-radius:var(--radius-card); }
.settings-panel { padding:14px; }
.settings-content { max-width:var(--settings-max); }
.auth-panel { max-width:var(--auth-max); border-radius:var(--radius-dialog); }
.source-page-head,.pending-page-head { gap:var(--space-3); }
.source-page-head h1,.pending-page-head h1 { margin:0; }
.source-toggle { width:40px; height:24px; background:var(--color-switch-off); border-radius:var(--radius-pill); }
.source-toggle[aria-checked="true"] { background:var(--accent); }
.source-toggle span { width:16px; height:16px; background:var(--color-switch-thumb); }
.notification-tabs { border-radius:var(--radius-control); }
.notification-tabs button { min-height:var(--height-compact); border-radius:var(--radius-control); }
.notification-row[data-unread=true] .notification-dot { background:var(--accent); }
.trash-meta .expired,.trash-card .card-actions .danger,.trash-clear,.inline-error,.source-menu .danger,.pending-button.danger:not(.primary),.pending-action-list button.danger,.duplicate-card .duplicate-buttons .danger,.auth-inline-error { color:var(--color-danger); }
.trash-meta .missing,.pending-row-info .pending-error,.pending-inline-error,.settings-warning { color:var(--color-warning); }
.pending-inline-error { border-color:var(--color-warning-border); }
.pending-dialog-footer button.danger { background:var(--color-danger-solid); border-color:var(--color-danger-solid); color:var(--color-danger-on-solid); }
.settings-field input[aria-invalid=true],.settings-number[aria-invalid=true] { border-color:var(--color-danger); }
.auth-screen { min-height:100vh; min-height:100dvh; }
@media(max-width:1023px) {
  header { padding:10px 16px; }
  main { padding:18px 16px 36px; }
  .brand-full,.letter-bar { display:none; }
  .brand-short { display:inline; }
}
@media(min-width:1024px) {
  .compact-letter { display:none!important; }
}
@media(min-width:600px) and (max-width:1023px) {
  .icon-grid { grid-template-columns:repeat(auto-fill,minmax(108px,1fr)); gap:10px; }
  .source-page-head { gap:10px; }
}
@media(max-width:599px) {
  header { min-height:48px; padding:10px 12px; gap:6px; }
  main { padding:12px 12px 32px; }
  .icon-grid { grid-template-columns:repeat(auto-fill,minmax(96px,1fr)); gap:8px; }
  .icon-card:where(:not(.trash-card,.duplicate-card)) { height:116px; }
  .card-body { grid-template-rows:65px 18px 15px; }
  .icon-preview { height:65px; }
  .source-page-head { gap:8px; }
  .source-page-head h1,.pending-page-head h1 { font-size:17px; }
  .settings-panel { padding:12px; }
  .auth-screen { padding-top:max(24px,env(safe-area-inset-top)); padding-bottom:max(24px,env(safe-area-inset-bottom)); }
  .browse-bar { flex-wrap:wrap; justify-content:flex-start; }
  .browse-bar #source-filter { flex:1 1 0; min-width:0; max-width:none; }
  .browse-bar .compact-letter { display:block; flex:0 0 36%; min-width:0; }
  .browse-bar .compact-letter select { width:100%; max-width:none; }
  .browse-bar #count { flex:0 0 100%; text-align:right; }
  dialog { max-height:88dvh; border-radius:var(--radius-dialog) var(--radius-dialog) 0 0; padding-bottom:max(16px,env(safe-area-inset-bottom)); }
}
@media(any-pointer:coarse) {
  button:not(.card-body) { min-height:44px; }
  input:not([type="checkbox"]):not([type="radio"]),select,textarea { min-height:44px; }
  .icon-button { min-width:44px; min-height:44px; }
  .upload-button { min-width:44px; }
  .toolbar .search { height:44px; }
  .search-submit { width:44px; height:44px; }
  .browse-bar select { height:44px; }
  .notification-tabs button,.settings-theme-options button,.upload-tabs button,
  .dialog-footer button,.detail-footer button { min-height:44px; }
  .source-dir-list label { min-height:44px; }
  .sheet-actions button { min-height:48px; }
  .source-toggle { position:relative; width:48px; height:44px; padding:0; background:transparent; justify-content:center; }
  .source-toggle::before { content:""; position:absolute; width:40px; height:24px; border-radius:12px; background:var(--color-switch-off); }
  .source-toggle[aria-checked="true"] { background:transparent; justify-content:center; }
  .source-toggle[aria-checked="true"]::before { background:var(--accent); }
  .source-toggle span { position:absolute; left:4px; top:13px; width:18px; height:18px; }
  .source-toggle[aria-checked="true"] span { left:auto; right:4px; }
}
@media(prefers-reduced-motion:reduce) {
  *,*::before,*::after { scroll-behavior:auto!important; transition:none!important; animation:none!important; }
}
</style>
</head>
<body>
<header class="topbar"><span class="brand-mark"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1"/><circle cx="17" cy="7" r="4"/><path d="m7 14 4 7H3l4-7ZM14 14h7v7h-7z"/></svg></span><strong class="brand"><span class="brand-full">Personal Icon Repository</span><span class="brand-short">PIR</span></strong><button type="button" id="theme" class="icon-button wide-action" title="切换主题" aria-label="切换主题"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 15A9 9 0 0 1 9 4 9 9 0 1 0 20 15Z"/></svg></button><button type="button" id="notifications" class="icon-button wide-action" title="通知中心" aria-label="通知中心"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/></svg><span id="notification-badge-demo" class="notification-count-badge" hidden></span></button><button type="button" id="pending" class="icon-button wide-action" title="待处理中心" aria-label="待处理中心"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 13 6 5h12l3 8v6H3zM3 13h5l2 3h4l2-3h5"/></svg><span id="pending-badge-demo" class="notification-count-badge" hidden></span></button><button type="button" id="manage" class="icon-button manage-button" title="管理菜单" aria-label="管理菜单" aria-haspopup="dialog"><span class="desktop-menu"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/></svg></span><span class="mobile-menu"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg></span></button></header>
<main id="gallery-page">
  <form id="search-form" role="search">
  <div class="toolbar"><div class="search"><input type="search" id="search" placeholder="搜索名称、域名或 URL…" aria-label="搜索图标"><button type="button" id="advanced" class="icon-button" aria-controls="advanced-panel" aria-expanded="false" aria-label="高级搜索">高级 <span aria-hidden="true">⌄</span></button><button type="submit" class="search-submit" aria-label="搜索"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/></svg></button></div><button type="button" id="upload" class="upload-button" aria-label="上传图标"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg><span>上传</span></button></div>
  <div id="advanced-panel" hidden>
  <label>名称<input id="advanced-name" name="name" placeholder="例如 docker"></label><label>域名<input id="advanced-domain" name="domain" placeholder="例如 docker.com"></label><label>关键词<input id="advanced-keywords" name="keywords" placeholder="以空格或逗号分隔"></label><label>描述<input id="advanced-description" name="description" placeholder="补充目标描述"></label>
  <div class="advanced-footer"><button type="button" class="small-button" id="advanced-clear">清空条件</button></div></div>
  </form>
  <div class="browse-bar" id="local-browse-bar"><label class="sr-only" for="source-filter">来源筛选</label><select id="source-filter"><option value="">全部来源</option><option>Dashboard Icons</option><option>HD-Icons</option><option>Iconify</option><option>favicon.vip</option></select><label class="compact-letter"><span class="sr-only">首字母</span><select id="compact-letter"><option value="">全部字母</option><option value="A">A</option><option value="B">B</option><option value="C">C</option><option value="D">D</option><option value="E">E</option><option value="F">F</option><option value="G">G</option><option value="H">H</option><option value="I">I</option><option value="J">J</option><option value="K">K</option><option value="L">L</option><option value="M">M</option><option value="N">N</option><option value="O">O</option><option value="P">P</option><option value="Q">Q</option><option value="R">R</option><option value="S">S</option><option value="T">T</option><option value="U">U</option><option value="V">V</option><option value="W">W</option><option value="X">X</option><option value="Y">Y</option><option value="Z">Z</option></select></label><p class="count" id="count">9 个图标 · 模拟数据</p></div>
  <div class="letter-bar" role="group" aria-label="首字母筛选（原型）"><button type="button" data-letter="" aria-pressed="true">全部</button><button type="button" data-letter="A" aria-pressed="false">A</button><button type="button" data-letter="B" aria-pressed="false">B</button><button type="button" data-letter="C" aria-pressed="false">C</button><button type="button" data-letter="D" aria-pressed="false">D</button><button type="button" data-letter="E" aria-pressed="false">E</button><button type="button" data-letter="F" aria-pressed="false">F</button><button type="button" data-letter="G" aria-pressed="false">G</button><button type="button" data-letter="H" aria-pressed="false">H</button><button type="button" data-letter="I" aria-pressed="false">I</button><button type="button" data-letter="J" aria-pressed="false">J</button><button type="button" data-letter="K" aria-pressed="false">K</button><button type="button" data-letter="L" aria-pressed="false">L</button><button type="button" data-letter="M" aria-pressed="false">M</button><button type="button" data-letter="N" aria-pressed="false">N</button><button type="button" data-letter="O" aria-pressed="false">O</button><button type="button" data-letter="P" aria-pressed="false">P</button><button type="button" data-letter="Q" aria-pressed="false">Q</button><button type="button" data-letter="R" aria-pressed="false">R</button><button type="button" data-letter="S" aria-pressed="false">S</button><button type="button" data-letter="T" aria-pressed="false">T</button><button type="button" data-letter="U" aria-pressed="false">U</button><button type="button" data-letter="V" aria-pressed="false">V</button><button type="button" data-letter="W" aria-pressed="false">W</button><button type="button" data-letter="X" aria-pressed="false">X</button><button type="button" data-letter="Y" aria-pressed="false">Y</button><button type="button" data-letter="Z" aria-pressed="false">Z</button></div>
  <p id="empty" hidden class="empty">没有符合条件的本地图标。</p><div id="local-empty-actions" class="gallery-pagination" hidden><button type="button" id="local-clear-filters" class="small-button">清除筛选</button></div>
  <div id="search-state" class="browse-bar" hidden><button type="button" id="return-browse" class="back-button">← 返回仓库</button><span id="search-label" class="search-label"></span><span id="candidate-count" class="count"></span></div><p class="prototype-note" id="search-status" role="status"></p><section class="icon-grid" aria-label="图标列表">
  <article class="icon-card" data-index="r1" data-origin="remote" hidden>
    <button class="card-body" type="button" aria-label="查看 docker.png" aria-haspopup="dialog">
      <span class="icon-preview"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#2496ed" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="6" width="18" height="12" rx="2"/><path d="M8 6v12m8-12v12M3 11h18"/></svg></span>
      <span class="filename" title="docker.png">docker.png</span>
      <span class="source" title="HD-Icons">HD-Icons</span>
    </button>
    <div class="card-actions" role="group" aria-label="docker.png 快捷操作"><button type="button" class="save-action" data-action="save" aria-label="保存图标"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg><span>保存</span></button><button type="button" data-action="detail" title="查看详情" aria-label="查看详情"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10h.01"/></svg></button></div>
  </article>
  <article class="icon-card" data-index="0" data-origin="local"><span class="local-mark" title="本地已有" role="img" aria-label="本地已有" hidden><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="currentColor" stroke="none"/><path d="m8 12 3 3 5-6" stroke="var(--surface)"/></svg></span>
    <button class="card-body" type="button" aria-label="查看 docker.svg" aria-haspopup="dialog">
      <span class="icon-preview"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#2496ed" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="6" width="18" height="12" rx="2"/><path d="M8 6v12m8-12v12M3 11h18"/></svg></span>
      <span class="filename" title="docker.svg">docker.svg</span>
      <span class="source" title="Dashboard Icons">Dashboard Icons</span>
    </button>
    <div class="card-actions" role="group" aria-label="docker.svg 快捷操作">
      <button type="button" data-action="copy" title="复制链接" aria-label="复制链接"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 11a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg></button>
      <button type="button" data-action="download" title="下载原图" aria-label="下载原图"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/></svg></button>
      <button type="button" data-action="more" title="更多操作" aria-label="更多操作" aria-haspopup="dialog"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg></button>
    </div>
  </article>
  <article class="icon-card" data-index="r2" data-origin="remote" hidden>
    <button class="card-body" type="button" aria-label="查看 docker-dark.svg" aria-haspopup="dialog">
      <span class="icon-preview"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#2496ed" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="6" width="18" height="12" rx="2"/><path d="M8 6v12m8-12v12M3 11h18"/></svg></span>
      <span class="filename" title="docker-dark.svg">docker-dark.svg</span>
      <span class="source" title="Iconify">Iconify</span>
    </button>
    <div class="card-actions" role="group" aria-label="docker-dark.svg 快捷操作"><button type="button" class="save-action" data-action="save" aria-label="保存图标"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg><span>保存</span></button><button type="button" data-action="detail" title="查看详情" aria-label="查看详情"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10h.01"/></svg></button></div>
  </article>
  <article class="icon-card" data-index="1" data-origin="local"><span class="local-mark" title="本地已有" role="img" aria-label="本地已有" hidden><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="currentColor" stroke="none"/><path d="m8 12 3 3 5-6" stroke="var(--surface)"/></svg></span>
    <button class="card-body" type="button" aria-label="查看 github.png" aria-haspopup="dialog">
      <span class="icon-preview"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#777777" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 19c-4 1-4-2-6-2m12 5v-3.9c0-1 .1-1.5-.5-2.1 3.2-.4 6.5-1.6 6.5-7A5.5 5.5 0 0 0 19.5 5 5 5 0 0 0 19.4 1s-1.2-.4-4.4 1.6a15 15 0 0 0-6 0C5.8.6 4.6 1 4.6 1A5 5 0 0 0 4.5 5 5.5 5.5 0 0 0 3 9c0 5.4 3.3 6.6 6.5 7-.5.5-.5 1-.5 2.1V22"/></svg></span>
      <span class="filename" title="github.png">github.png</span>
      <span class="source" title="HD-Icons">HD-Icons</span>
    </button>
    <div class="card-actions" role="group" aria-label="github.png 快捷操作">
      <button type="button" data-action="copy" title="复制链接" aria-label="复制链接"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 11a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg></button>
      <button type="button" data-action="download" title="下载原图" aria-label="下载原图"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/></svg></button>
      <button type="button" data-action="more" title="更多操作" aria-label="更多操作" aria-haspopup="dialog"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg></button>
    </div>
  </article>
  <article class="icon-card" data-index="2" data-origin="local"><span class="local-mark" title="本地已有" role="img" aria-label="本地已有" hidden><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="currentColor" stroke="none"/><path d="m8 12 3 3 5-6" stroke="var(--surface)"/></svg></span>
    <button class="card-body" type="button" aria-label="查看 cloudflare.svg" aria-haspopup="dialog">
      <span class="icon-preview"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#f38020" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 18h15a4 4 0 0 0 .5-8A6 6 0 0 0 8 8.5 4.8 4.8 0 0 0 4 18Z"/></svg></span>
      <span class="filename" title="cloudflare.svg">cloudflare.svg</span>
      <span class="source" title="Iconify">Iconify</span>
    </button>
    <div class="card-actions" role="group" aria-label="cloudflare.svg 快捷操作">
      <button type="button" data-action="copy" title="复制链接" aria-label="复制链接"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 11a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg></button>
      <button type="button" data-action="download" title="下载原图" aria-label="下载原图"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/></svg></button>
      <button type="button" data-action="more" title="更多操作" aria-label="更多操作" aria-haspopup="dialog"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg></button>
    </div>
  </article>
  <article class="icon-card" data-index="3" data-origin="local"><span class="local-mark" title="本地已有" role="img" aria-label="本地已有" hidden><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="currentColor" stroke="none"/><path d="m8 12 3 3 5-6" stroke="var(--surface)"/></svg></span>
    <button class="card-body" type="button" aria-label="查看 truenas.png" aria-haspopup="dialog">
      <span class="icon-preview"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#0095d5" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/></svg></span>
      <span class="filename" title="truenas.png">truenas.png</span>
      <span class="source" title="HD-Icons">HD-Icons</span>
    </button>
    <div class="card-actions" role="group" aria-label="truenas.png 快捷操作">
      <button type="button" data-action="copy" title="复制链接" aria-label="复制链接"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 11a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg></button>
      <button type="button" data-action="download" title="下载原图" aria-label="下载原图"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/></svg></button>
      <button type="button" data-action="more" title="更多操作" aria-label="更多操作" aria-haspopup="dialog"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg></button>
    </div>
  </article>
  <article class="icon-card" data-index="4" data-origin="local"><span class="local-mark" title="本地已有" role="img" aria-label="本地已有" hidden><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="currentColor" stroke="none"/><path d="m8 12 3 3 5-6" stroke="var(--surface)"/></svg></span>
    <button class="card-body" type="button" aria-label="查看 homepage.svg" aria-haspopup="dialog">
      <span class="icon-preview"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#6687a8" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 10h18M10 10v11"/></svg></span>
      <span class="filename" title="homepage.svg">homepage.svg</span>
      <span class="source is-empty" aria-hidden="true"></span>
    </button>
    <div class="card-actions" role="group" aria-label="homepage.svg 快捷操作">
      <button type="button" data-action="copy" title="复制链接" aria-label="复制链接"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 11a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg></button>
      <button type="button" data-action="download" title="下载原图" aria-label="下载原图"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/></svg></button>
      <button type="button" data-action="more" title="更多操作" aria-label="更多操作" aria-haspopup="dialog"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg></button>
    </div>
  </article>
  <article class="icon-card" data-index="5" data-origin="local"><span class="local-mark" title="本地已有" role="img" aria-label="本地已有" hidden><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="currentColor" stroke="none"/><path d="m8 12 3 3 5-6" stroke="var(--surface)"/></svg></span>
    <button class="card-body" type="button" aria-label="查看 openwrt.ico" aria-haspopup="dialog">
      <span class="icon-preview"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#0099ba" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="12" width="18" height="8" rx="2"/><path d="M7 12V4m10 8V4M7 16h.01m4 0h.01"/></svg></span>
      <span class="filename" title="openwrt.ico">openwrt.ico</span>
      <span class="source" title="favicon.vip">favicon.vip</span>
    </button>
    <div class="card-actions" role="group" aria-label="openwrt.ico 快捷操作">
      <button type="button" data-action="copy" title="复制链接" aria-label="复制链接"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 11a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg></button>
      <button type="button" data-action="download" title="下载原图" aria-label="下载原图"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/></svg></button>
      <button type="button" data-action="more" title="更多操作" aria-label="更多操作" aria-haspopup="dialog"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg></button>
    </div>
  </article>
  <article class="icon-card" data-index="6" data-origin="local"><span class="local-mark" title="本地已有" role="img" aria-label="本地已有" hidden><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="currentColor" stroke="none"/><path d="m8 12 3 3 5-6" stroke="var(--surface)"/></svg></span>
    <button class="card-body" type="button" aria-label="查看 telegram.svg" aria-haspopup="dialog">
      <span class="icon-preview"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#229ed9" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m22 2-7 20-4-9-9-4 20-7ZM22 2 11 13"/></svg></span>
      <span class="filename" title="telegram.svg">telegram.svg</span>
      <span class="source" title="Iconify">Iconify</span>
    </button>
    <div class="card-actions" role="group" aria-label="telegram.svg 快捷操作">
      <button type="button" data-action="copy" title="复制链接" aria-label="复制链接"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 11a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg></button>
      <button type="button" data-action="download" title="下载原图" aria-label="下载原图"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/></svg></button>
      <button type="button" data-action="more" title="更多操作" aria-label="更多操作" aria-haspopup="dialog"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg></button>
    </div>
  </article>
  <article class="icon-card" data-index="7" data-origin="local"><span class="local-mark" title="本地已有" role="img" aria-label="本地已有" hidden><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="currentColor" stroke="none"/><path d="m8 12 3 3 5-6" stroke="var(--surface)"/></svg></span>
    <button class="card-body" type="button" aria-label="查看 adguard.png" aria-haspopup="dialog">
      <span class="icon-preview"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#67b279" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z"/><path d="m9 12 2 2 4-4"/></svg></span>
      <span class="filename" title="adguard.png">adguard.png</span>
      <span class="source" title="HD-Icons">HD-Icons</span>
    </button>
    <div class="card-actions" role="group" aria-label="adguard.png 快捷操作">
      <button type="button" data-action="copy" title="复制链接" aria-label="复制链接"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 11a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg></button>
      <button type="button" data-action="download" title="下载原图" aria-label="下载原图"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/></svg></button>
      <button type="button" data-action="more" title="更多操作" aria-label="更多操作" aria-haspopup="dialog"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg></button>
    </div>
  </article>
  <article class="icon-card" data-index="8" data-origin="local"><span class="local-mark" title="本地已有" role="img" aria-label="本地已有" hidden><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="currentColor" stroke="none"/><path d="m8 12 3 3 5-6" stroke="var(--surface)"/></svg></span>
    <button class="card-body" type="button" aria-label="查看 jellyfin.svg" aria-haspopup="dialog">
      <span class="icon-preview"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#8b5cce" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3 22 20H2L12 3Z"/><path d="m12 10 5 8H7l5-8Z"/></svg></span>
      <span class="filename" title="jellyfin.svg">jellyfin.svg</span>
      <span class="source" title="Dashboard Icons">Dashboard Icons</span>
    </button>
    <div class="card-actions" role="group" aria-label="jellyfin.svg 快捷操作">
      <button type="button" data-action="copy" title="复制链接" aria-label="复制链接"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 11a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg></button>
      <button type="button" data-action="download" title="下载原图" aria-label="下载原图"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/></svg></button>
      <button type="button" data-action="more" title="更多操作" aria-label="更多操作" aria-haspopup="dialog"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg></button>
    </div>
  </article>
  </section>
<div id="local-pager" class="gallery-pagination" hidden><button type="button" id="local-prev" class="small-button" aria-label="上一页">‹</button><span id="local-page-info"></span><button type="button" id="local-next" class="small-button" aria-label="下一页">›</button></div>
<div id="search-pager" class="gallery-pagination" hidden><button type="button" class="small-button" id="search-more">加载更多</button><span id="search-end" hidden>已全部加载</span></div>
<details class="search-demo-controls" id="search-demo-controls" hidden><summary>仅原型演示：异常状态</summary><button type="button" class="small-button" id="search-demo-error">模拟搜索失败</button><button type="button" class="small-button" id="search-demo-batch-error">模拟继续加载失败</button><button type="button" class="small-button" id="search-demo-expire">模拟候选组失效</button></details>
</main>
<main id="source-page" hidden>
<div class="source-page-head"><button type="button" class="small-button" id="source-back">←</button><h1>来源管理</h1><button type="button" class="upload-button" id="source-add">＋ 添加来源</button></div>
<p class="prototype-note" id="source-status" role="status">示例来源 · 不连接真实服务</p>
<div class="source-list" id="source-list-demo"></div>
</main>
<main id="source-browse-page" hidden>
<div class="source-page-head"><button type="button" class="small-button" id="source-browse-back">←</button><h1 id="source-browse-name"></h1><span class="prototype-note">远程来源浏览</span></div>
<div class="source-browse-head"><span id="source-browse-dirs"></span><span id="source-browse-count"></span></div>
<section class="icon-grid" id="source-browse-grid" aria-label="远程来源图标"></section>
<p id="source-browse-empty" class="empty" hidden>该来源暂无可展示图标</p><div class="source-load-more"><button type="button" class="small-button" id="source-browse-more">加载更多</button><span class="prototype-note" id="source-browse-end" hidden>已全部加载</span></div>
<p class="prototype-note">仅模拟可展示候选；正式浏览需接入统一候选物化与保存，不直接下载整库。</p>
</main>
<main id="trash-page" hidden>
<div class="source-page-head"><button type="button" class="small-button" id="trash-back" aria-label="返回仓库">←</button><h1>回收站</h1><button class="trash-clear" id="trash-clear-demo" type="button"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/></svg>清空回收站</button></div>
<div class="source-browse-head"><span id="trash-count"></span><span id="trash-retention-demo">保留期限：30 天（示例）</span></div>
<section class="icon-grid" id="trash-grid" aria-label="回收站图标"></section>
<div class="trash-empty" id="trash-empty" hidden><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/></svg><strong>回收站为空</strong><span>移入回收站的图标将在这里显示。</span></div>
<p class="prototype-note" id="trash-status" role="status">示例数据 · 所有操作仅改变当前原型</p>
</main>
<main id="pending-page" hidden>
  <div class="pending-page-head"><button type="button" class="small-button" id="pending-back">←</button><h1>待处理中心</h1><span class="prototype-note">当前未解决的问题</span></div>
  <div class="pending-summary"><span id="pending-count"></span><span>处理成功后自动关闭</span></div>
  <div class="pending-groups" id="pending-list"></div>
  <div class="pending-empty" id="pending-empty" hidden><strong>暂无待处理事项</strong><span>当前没有需要人工处理的问题。</span></div>
  <p class="pending-status" id="pending-status" role="status">示例数据 · 所有操作仅改变当前原型</p>
</main>
<main id="notification-page" hidden>
 <div class="source-page-head"><button type="button" class="small-button" id="notification-back" aria-label="返回仓库">←</button><h1>通知中心</h1><button type="button" class="small-button" id="notification-read-all">全部已读</button></div>
 <div class="notification-tools"><div class="notification-tabs" role="group" aria-label="通知筛选"><button type="button" data-notification-filter="all" aria-pressed="true">全部</button><button type="button" data-notification-filter="unread" aria-pressed="false">未读</button></div><span class="prototype-note" id="notification-total"></span></div>
 <div class="source-list" id="notification-list-demo"></div>
 <div class="pending-empty" id="notification-empty" hidden><strong id="notification-empty-title"></strong><p id="notification-empty-note"></p><button type="button" class="small-button" id="notification-show-all">查看全部通知</button></div>
 <div class="notification-pager" id="notification-pager-demo"><button type="button" class="small-button" id="notification-prev" aria-label="上一页">‹</button><span id="notification-page-info"></span><button type="button" class="small-button" id="notification-next" aria-label="下一页">›</button></div>
 <p class="prototype-note" id="notification-status" role="status">示例数据 · 每页 4 条，仅用于原型体验</p>
</main>
<dialog class="operation-dialog" id="notification-detail-dialog" aria-labelledby="notification-detail-title">
 <div class="sheet-head"><div><strong id="notification-detail-title">通知详情</strong></div><button type="button" class="icon-button" data-close="notification-detail-dialog" aria-label="关闭">×</button></div>
 <div class="notification-detail" id="notification-detail-body"></div>
 <div class="dialog-footer"><button type="button" data-close="notification-detail-dialog">关闭</button><button type="button" class="primary" id="notification-read-one">标记已读</button></div>
</dialog>


<dialog class="operation-dialog" id="trash-confirm-dialog" aria-labelledby="trash-confirm-title"><div class="sheet-head"><div><strong id="trash-confirm-title"></strong></div><button type="button" class="icon-button" data-close="trash-confirm-dialog" aria-label="关闭">×</button></div><p class="trash-confirm-text" id="trash-confirm-text"></p><p class="trash-confirm-note" id="trash-confirm-note"></p><div class="dialog-footer"><button type="button" data-close="trash-confirm-dialog">取消</button><button type="button" id="trash-confirm-submit" class="danger"></button></div></dialog>

<dialog class="operation-dialog" id="pending-dialog" aria-labelledby="pending-dialog-title">
 <div class="sheet-head"><div><strong id="pending-dialog-title">处理问题</strong><small>根据问题类型提供对应操作</small></div><button class="icon-button" type="button" id="pending-dialog-close" aria-label="关闭">×</button></div>
 <div class="pending-dialog-body" id="pending-dialog-body"></div>
 <div class="pending-dialog-footer" id="pending-dialog-footer"></div>
</dialog>

<dialog class="operation-dialog" id="integrity-dialog" aria-labelledby="integrity-title"><div class="sheet-head"><div><strong id="integrity-title">完整性检查</strong></div><button type="button" class="icon-button" data-close="integrity-dialog" aria-label="关闭">×</button></div><div class="check-body" id="integrity-body"></div><div class="dialog-footer" id="integrity-footer"></div></dialog>
<dialog class="operation-dialog" id="duplicate-dialog" aria-labelledby="duplicate-title"><div class="sheet-head"><div><strong id="duplicate-title">重复图标检测</strong></div><button type="button" class="icon-button" data-close="duplicate-dialog" aria-label="关闭">×</button></div><div class="check-body"><div class="check-result-head"><span id="duplicate-count" class="prototype-note"></span><button type="button" class="small-button" id="duplicate-refresh">重新检测</button></div><div id="duplicate-groups"></div><p id="duplicate-status" class="prototype-note" role="status">按示例数据库 Hash 分组；不重新验证文件内容。</p></div></dialog>
<dialog class="operation-dialog" id="duplicate-confirm" aria-labelledby="duplicate-confirm-title"><div class="sheet-head"><div><strong id="duplicate-confirm-title">移入回收站</strong></div><button type="button" class="icon-button" data-close="duplicate-confirm" aria-label="关闭">×</button></div><p id="duplicate-confirm-text" class="trash-confirm-text"></p><p class="trash-confirm-note">该图标已有的稳定链接将暂时无法正常访问；其他同组图标及其链接不变。</p><div class="dialog-footer"><button type="button" data-close="duplicate-confirm">取消</button><button type="button" id="duplicate-confirm-submit" class="danger">确认移入</button></div></dialog>

<main id="settings-page" hidden><div class="settings-content">
<div class="source-page-head"><button type="button" class="small-button" id="settings-back" aria-label="返回仓库">←</button><h1>系统设置</h1><span id="settings-dirty" class="prototype-note" hidden>有未保存的修改</span></div>
<form id="settings-demo-form" class="settings-content" novalidate>
<section><h2>外观</h2><div class="settings-panel"><div class="settings-row theme-row"><div><strong>主题模式</strong></div><div class="settings-theme-options" role="group" aria-label="主题模式"><button type="button" data-settings-theme="system" aria-pressed="true">跟随系统</button><button type="button" data-settings-theme="light" aria-pressed="false">浅色</button><button type="button" data-settings-theme="dark" aria-pressed="false">深色</button></div></div></div></section>
<section><h2>链接复制</h2><div class="settings-panel">
<div class="settings-row"><div><strong>ID 链接包含扩展名</strong><small>不含扩展名的链接在图标格式变化后更稳定。</small></div><button type="button" class="source-toggle" id="settings-extension" role="switch" aria-label="ID 链接包含扩展名" aria-checked="false"><span></span></button></div>
<hr class="settings-rule"><div class="settings-field"><label for="settings-url">自定义复制地址</label><input id="settings-url" type="text" placeholder="https://icons.example.com" autocomplete="off"><small id="settings-url-hint">留空时使用环境变量 CUSTOM_URL 或当前访问地址。</small></div>
<div class="settings-preview"><span class="prototype-note">复制结果预览（示例）</span><div class="settings-row"><code id="settings-link-preview"></code><button type="button" id="settings-copy-preview" class="small-button">复制</button></div><span id="settings-copy-status" class="prototype-note" role="status"></span></div>
</div></section>
<section><h2>数据保留</h2><div class="settings-panel">
<div class="settings-row"><div><strong><label for="settings-trash-days">回收站保留期限</label></strong><small>1～365 天；修改后唤醒后台清理器。</small></div><div class="settings-unit"><input id="settings-trash-days" class="settings-number" type="number" min="1" max="365" step="1">天</div></div><p class="settings-warning" id="settings-trash-warning" hidden>缩短期限可能导致已有回收站图标提前失去恢复资格。</p>
<hr class="settings-rule"><div class="settings-row"><div><strong><label for="settings-notification-limit">通知保留上限</label></strong><small>10～100000 条；后续通知写入时裁剪旧记录。</small></div><div class="settings-unit"><input id="settings-notification-limit" class="settings-number" type="number" min="10" max="100000" step="1">条</div></div><p class="settings-warning" id="settings-notification-warning" hidden>超过新上限的旧通知将按保留规则清理。</p>
</div></section>
<div class="settings-actions"><span id="settings-status" class="prototype-note" role="status"></span><button type="button" class="small-button" id="settings-cancel">取消修改</button><button type="submit" class="primary small-button" id="settings-save">保存设置</button></div>
</form>
<section><h2>访问认证与扩展</h2><div class="settings-panel"><button type="button" class="settings-entry-demo" id="settings-auth"><span><strong>管理访问密码</strong><small>管理页面的访问认证</small></span><span class="settings-state" id="settings-auth-state">已启用（示例）</span><span>›</span></button><hr class="settings-rule"><button type="button" class="settings-entry-demo" id="settings-homepage"><span><strong>Homepage Adapter</strong><small>集成配置及浏览器扩展访问</small></span><span>›</span></button></div></section>
<p class="prototype-note">所有设置仅为本次原型内存状态，不连接真实服务。</p>
</div></main>
<main id="homepage-settings-page" hidden><div class="settings-content">
<div class="source-page-head"><button type="button" class="small-button" id="homepage-settings-back" aria-label="返回系统设置">←</button><h1>Homepage Adapter</h1></div>
<section><h2>集成配置</h2><div class="settings-panel">
<div class="settings-field"><label>Homepage 配置目录</label><div class="settings-readonly">/homepage/config（示例）</div><small>ICON_REPOSITORY_HOMEPAGE_CONFIG_DIR，部署环境变量，仅供查看。</small></div><hr class="settings-rule">
<div class="settings-field"><label>PIR 默认图标基础地址</label><div class="settings-readonly">https://pir.example.com（示例）</div><small>ICON_REPOSITORY_BASE_URL，部署环境变量，仅供查看。</small></div><hr class="settings-rule">
<div class="settings-field"><label>Homepage 专用图标基础地址</label><div class="settings-readonly">未配置（示例）</div><small>留空继承 PIR 默认图标基础地址；独立读写 API 尚需补齐，原型暂只展示，不提供虚假保存。</small></div>
</div></section>
<section><h2>浏览器扩展访问</h2><form id="homepage-access-form" class="settings-panel" novalidate>
<div class="settings-row"><div><strong>启用扩展访问</strong><small>允许 Chrome / Edge 扩展通过专用密码访问固定 API。</small></div><button type="button" id="homepage-access-enabled" class="source-toggle" role="switch" aria-checked="false" aria-label="启用扩展访问"><span></span></button></div><hr class="settings-rule">
<div class="settings-row"><span>扩展密码状态</span><strong id="homepage-password-state">未设置</strong></div>
<div class="settings-field"><label for="homepage-password-demo">扩展专用密码</label><input type="password" id="homepage-password-demo" autocomplete="off" placeholder="请输入示例密码"><small>请勿输入真实密码。正式环境不回传密码或哈希，与管理登录密码独立。</small></div>
<p id="homepage-password-warning" class="settings-warning" hidden>启用扩展访问前必须设置扩展专用密码。</p>
<div class="settings-actions"><button type="button" id="homepage-clear-password" class="small-button danger">清除密码</button><span id="homepage-access-status" class="prototype-note" role="status"></span><button type="submit" id="homepage-access-save" class="primary small-button">保存配置</button></div>
</form></section>
</div></main>
<dialog class="operation-dialog" id="settings-confirm-dialog" aria-labelledby="settings-confirm-title"><div class="sheet-head"><div><strong id="settings-confirm-title"></strong></div><button type="button" class="icon-button" data-close="settings-confirm-dialog" aria-label="关闭">×</button></div><div id="settings-confirm-body" class="settings-confirm-copy"></div><div class="dialog-footer"><button type="button" data-close="settings-confirm-dialog">取消</button><button type="button" class="primary" id="settings-confirm-submit">确认</button></div></dialog>

<main id="auth-screen" class="auth-screen" hidden>
<div class="auth-brand"><span class="auth-brand-mark"><svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1"/><circle cx="17" cy="7" r="4"/><path d="m7 14 4 7H3l4-7ZM14 14h7v7h-7z"/></svg></span><strong>Personal Icon Repository</strong></div>
<div class="auth-panel" id="auth-login-panel">
<h1 id="auth-screen-title">登录</h1><p id="auth-screen-note" class="prototype-note"></p>
<form class="auth-form" id="auth-login-form" novalidate>
<div class="settings-field"><label for="auth-login-password" id="auth-password-label">密码</label><div class="auth-password-row"><input id="auth-login-password" type="password" autocomplete="off" placeholder="请输入示例密码"><button type="button" id="auth-password-visible" class="icon-button" aria-label="显示密码" aria-pressed="false"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg></button></div></div>
<div class="settings-field" id="auth-login-confirm-field" hidden><label for="auth-login-confirm">确认密码</label><input type="password" id="auth-login-confirm" autocomplete="off" placeholder="再次输入密码"></div>
<p class="auth-inline-error" id="auth-login-error" role="alert" hidden></p>
<button type="submit" id="auth-login-submit" class="primary small-button">登录</button>
</form>
<div id="auth-skip-area" hidden><button type="button" id="auth-skip" class="auth-skip">暂时跳过</button><p class="prototype-note">未设置密码时，能够访问管理地址的人均可操作仓库。</p></div>
</div>
<div class="auth-panel auth-failure" id="auth-failure-panel" hidden><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><rect x="3" y="3" width="18" height="7" rx="2"/><rect x="3" y="14" width="18" height="7" rx="2"/><path d="M7 6.5h.01M7 17.5h.01M13 6.5h4M13 17.5h4"/></svg><h1>服务暂不可用</h1><p>PIR 核心服务当前无法正常访问。</p><p class="prototype-note">请检查容器运行状态及服务日志后重试。</p><button type="button" id="auth-reload" class="small-button">重新加载</button></div>
<p class="prototype-note">Personal Icon Repository · PIR</p>
<div class="auth-demo-tools"><small>仅原型演示 · 不连接真实服务，请勿输入真实密码</small><button type="button" id="auth-demo-setup" class="small-button">模拟首次启动</button><button type="button" id="auth-demo-login" class="small-button">模拟登录</button><button type="button" id="auth-demo-expired" class="small-button">模拟会话失效</button><button type="button" id="auth-demo-failure" class="small-button">模拟服务故障</button><button type="button" id="auth-demo-rate-limit" class="small-button">模拟登录限速</button></div>
</main>
<main id="auth-settings-page" hidden><div class="settings-content">
<div class="source-page-head"><button type="button" class="small-button" id="auth-settings-back" aria-label="返回系统设置">←</button><h1>管理访问密码</h1><span class="settings-state" id="auth-enabled-state"></span></div>
<div class="settings-panel">
<div class="settings-theme-options" id="auth-action-tabs" role="group" aria-label="管理密码操作"><button type="button" data-auth-action="change" aria-pressed="true">修改密码</button><button type="button" data-auth-action="clear" aria-pressed="false">清除密码</button></div>
<p id="auth-settings-note" class="prototype-note"></p>
<form id="auth-settings-form" class="auth-form" novalidate>
<div class="settings-field" id="auth-current-field"><label for="auth-current-password">当前密码</label><input type="password" id="auth-current-password" autocomplete="off" placeholder="请输入当前密码"></div>
<div class="settings-field" id="auth-new-field"><label for="auth-new-password" id="auth-new-label">新密码</label><input type="password" id="auth-new-password" autocomplete="off" placeholder="至少 8 个字符"></div>
<div class="settings-field" id="auth-repeat-field"><label for="auth-repeat-password">确认密码</label><input type="password" id="auth-repeat-password" autocomplete="off" placeholder="再次输入密码"></div>
<p id="auth-settings-error" class="auth-inline-error" role="alert" hidden></p>
<div class="settings-actions"><span class="prototype-note" id="auth-settings-status" role="status"></span><button type="submit" id="auth-settings-submit" class="primary small-button">保存新密码</button></div></form>
</div>
<div class="settings-panel"><p class="prototype-note">仅原型演示 · 初始示例密码 demo1234；请勿输入真实密码。模拟场景按钮不是正式功能。</p><div class="settings-actions"><button type="button" id="auth-settings-demo-setup" class="small-button">模拟首次启动</button><button type="button" id="auth-settings-demo-expired" class="small-button">模拟会话失效</button><button type="button" id="auth-settings-demo-failure" class="small-button">模拟服务故障</button></div></div>
</div></main>
<dialog id="source-menu-dialog" aria-labelledby="source-menu-name"><div class="sheet-head"><div><strong id="source-menu-name"></strong></div><button type="button" class="icon-button" data-close="source-menu-dialog" aria-label="关闭">×</button></div><div class="source-menu sheet-actions" id="source-menu-actions"></div></dialog>
<dialog class="operation-dialog" id="source-form-dialog" aria-labelledby="source-form-title"><div class="sheet-head"><div><strong id="source-form-title"></strong></div><button type="button" class="icon-button" data-close="source-form-dialog" aria-label="关闭">×</button></div>
<div class="upload-tabs" id="source-type-tabs"><button type="button" data-source-type="git" aria-pressed="true">Git 仓库</button><button type="button" data-source-type="resolver" aria-pressed="false">URL 解析器</button></div>
<form id="source-form" class="prototype-form">
<div id="git-source-fields" class="source-form-section"><label>仓库地址<input id="git-repo" placeholder="https://github.com/owner/repo"></label><button type="button" class="small-button" id="git-preflight">读取仓库信息</button><p id="git-branch" class="prototype-note" hidden></p></div>
<div id="source-common-fields" class="source-form-section"><label>来源名称<input id="source-name-input" autocomplete="off"></label></div>
<div id="git-dirs-fields" class="source-form-section" hidden><label>搜索目录</label><div class="source-dir-list" id="git-dirs-list"></div><p id="git-dirs-hint" class="prototype-note"></p></div>
<div id="resolver-fields" class="source-form-section" hidden><label>输入方式<select id="resolver-mode"><option value="domain">域名</option><option value="url">完整 URL</option></select></label><label>地址模板<input id="resolver-template-demo"></label><p id="resolver-hint" class="prototype-note"></p><label>响应方式<select id="resolver-response-demo"><option value="direct">直接返回图标</option><option value="redirect">重定向至图标</option></select></label></div>
<p id="api-source-note" class="prototype-note" hidden>内置 Provider 不开放自定义接口配置。</p>
<p id="source-form-error" class="inline-error" role="alert" hidden></p>
<div class="dialog-footer"><button type="button" data-close="source-form-dialog">取消</button><button type="submit" class="primary" id="source-form-submit">添加来源</button></div>
</form></dialog>
<dialog id="sheet" aria-labelledby="sheet-name">
  <div class="sheet-head"><div><strong id="sheet-name"></strong><small id="sheet-source"></small></div><button type="button" class="icon-button" id="close" aria-label="关闭"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button></div>
  <div id="detail" hidden></div>
  <div class="sheet-actions">
    <button type="button" data-action="restore" hidden><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 3-7M3 4v8h8"/></svg>恢复图标</button>
    <button type="button" data-action="save" hidden><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>保存图标</button>
    <button type="button" data-action="copy"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 11a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg>复制链接</button>
    <button type="button" data-action="download"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/></svg>下载原图</button>
    <button type="button" data-action="detail"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10h.01"/></svg>查看详情</button>
    <button type="button" data-action="rename"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m4 16 12-12 4 4L8 20H4v-4ZM14 6l4 4"/></svg>重命名</button>
    <button type="button" data-action="trash" class="danger"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/></svg>移入回收站</button>
    <button type="button" data-action="permanent-delete" class="danger" hidden><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/></svg>永久删除</button>
  </div>
  <div id="feedback" role="status"></div>
</dialog>
<dialog id="manage-dialog" aria-labelledby="manage-title"><div class="sheet-head"><div><strong id="manage-title">管理</strong><small>布局原型 · 非真实管理入口</small></div><button class="icon-button" type="button" data-close="manage-dialog" aria-label="关闭"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button></div><div class="sheet-actions"><button type="button" data-entry="来源管理">来源管理</button><button type="button" data-entry="通知中心">通知中心<span id="notification-menu-count" class="notification-menu-count" hidden></span></button><button type="button" data-entry="待处理中心">待处理中心<span id="pending-menu-count" class="notification-menu-count" hidden></span></button><button type="button" data-entry="回收站">回收站</button><button type="button" data-entry="完整性检查">完整性检查</button><button type="button" data-entry="重复图标检测">重复图标检测</button><button type="button" data-entry="系统设置">系统设置</button><button type="button" data-entry="切换主题">切换主题</button><button type="button" data-entry="退出登录" id="auth-logout" class="danger">退出登录</button></div><p class="prototype-note" id="manage-feedback" role="status"></p></dialog>

<dialog id="notice-dialog" aria-labelledby="notice-title"><div class="sheet-head"><div><strong id="notice-title"></strong><small>入口位置示意，业务界面尚未设计。</small></div><button class="icon-button" type="button" data-close="notice-dialog" aria-label="关闭"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button></div></dialog>
<dialog class="operation-dialog" id="edit-dialog" aria-labelledby="edit-title">
<div class="sheet-head"><div><strong id="edit-title">保存图标</strong></div><button type="button" class="icon-button" data-close="edit-dialog" aria-label="关闭">×</button></div>
<form class="prototype-form" id="edit-form">
<div class="edit-summary" id="edit-summary"></div>
<label>文件名<input id="edit-name" required autocomplete="off"></label>
<p class="prototype-note" id="rename-note" hidden>重命名不会改变 Icon ID 或稳定链接。</p>
<p class="inline-error" id="edit-error" role="alert" hidden></p>
<label id="overwrite-row" hidden><input type="checkbox" id="edit-overwrite">覆盖已有图标</label>
<p class="inline-error" id="overwrite-note" hidden>覆盖将替换已有图标内容，原 Icon ID 与稳定链接保持不变。</p>
<div class="dialog-footer"><button type="button" data-close="edit-dialog">取消</button><button class="primary" type="submit" id="edit-submit">保存</button></div>
</form></dialog>
<dialog class="operation-dialog" id="saved-dialog" aria-labelledby="saved-title"><div class="sheet-head"><div><strong id="saved-title">操作结果</strong></div><button type="button" class="icon-button" data-close="saved-dialog" aria-label="关闭">×</button></div><div class="success-panel"><strong>✓ 图标已保存（模拟）</strong><p id="saved-name"></p><p id="saved-note"></p></div><div class="dialog-footer"><button type="button" data-close="saved-dialog">返回仓库</button><button type="button" class="primary" id="saved-copy">复制链接</button></div><p class="prototype-note" id="saved-feedback" role="status"></p></dialog>
<dialog class="operation-dialog" id="upload-dialog" aria-labelledby="upload-title">
<div class="sheet-head"><div><strong id="upload-title">上传图标</strong></div><button type="button" class="icon-button" data-close="upload-dialog" aria-label="关闭">×</button></div>
<div class="upload-tabs" role="group" aria-label="上传方式"><button type="button" data-tab="file" aria-pressed="true">本地上传</button><button type="button" data-tab="url" aria-pressed="false">链接导入</button></div>
<form class="prototype-form" id="upload-form">
<section id="file-panel"><div class="drop-area" id="drop-area"><strong>拖入图标文件</strong><small class="prototype-note">SVG、PNG、JPG、JPEG、WebP、GIF、ICO、AVIF</small><button type="button" class="small-button" id="choose-files">选择文件</button><input type="file" id="upload-files" multiple accept=".svg,.png,.jpg,.jpeg,.webp,.gif,.ico,.avif" hidden><button type="button" class="small-button" id="demo-files">添加示例文件</button></div><div class="file-summary"><span id="file-count">已选择 0 个文件</span><button type="button" class="small-button" id="clear-files">清空</button></div><ul class="file-list" id="file-list"></ul></section>
<section id="url-panel" class="prototype-form" hidden><label>图标原图链接<input id="import-url" type="url" placeholder="https://example.com/icon.svg"></label><label>保存文件名<input id="import-name" placeholder="icon.svg"></label><div class="name-tools"><button type="button" class="small-button" data-suggest="filename">使用原文件名</button><button type="button" class="small-button" data-suggest="site">使用网站名称</button></div><p class="prototype-note">后端负责获取及校验原图；普通网站地址请使用搜索。网站名称建议由正式 API 提供，原型不猜测主域。</p></section>
<p class="inline-error" id="upload-feedback" role="status" hidden></p><label id="upload-overwrite-row" hidden><input type="checkbox" id="upload-overwrite" style="width:auto;height:auto">明确确认覆盖已列出的同名图标</label>
<div class="dialog-footer"><button type="button" data-close="upload-dialog">取消</button><button type="submit" class="primary" id="upload-submit-demo">上传</button></div>
</form></dialog>
<script>
const demoSettingsDefaults={theme_mode:"system",default_id_link_include_extension:false,custom_copy_url:"",trash_retention_days:30,notification_retention_limit:100};
let demoSettings={...demoSettingsDefaults},demoSettingsDraft={...demoSettingsDefaults};
let demoAccess={enabled:false,has_password:false},demoAccessEnabled=false;
const cards=[...document.querySelectorAll(".icon-card")];
const localCardTemplate=cards.find(card=>card.dataset.origin==="local").cloneNode(true);
const demoAssets=new WeakMap();
const demoFixtureSpecs=new Map([
 ["docker.png",{format:"PNG",bytes:19046,width:512,height:512}],
 ["docker.svg",{format:"SVG",bytes:2458}],
 ["docker-dark.svg",{format:"SVG",bytes:1932}],
 ["github.png",{format:"PNG",bytes:11014,width:256,height:256}],
 ["cloudflare.svg",{format:"SVG",bytes:3125}],
 ["truenas.png",{format:"PNG",bytes:14150,width:256,height:128}],
 ["homepage.svg",{format:"SVG",bytes:4301}],
 ["openwrt.ico",{format:"ICO",bytes:5662,width:48,height:48}],
 ["telegram.svg",{format:"SVG",bytes:1671}],
 ["adguard.png",{format:"PNG",bytes:7832,width:128,height:128}],
 ["jellyfin.svg",{format:"SVG",bytes:2849}]
]);
let nextDemoIcon=1;
const demoName=card=>card.querySelector(".filename").textContent;
const demoId=card=>"I_demo-"+card.dataset.index;
const demoAsset=card=>demoAssets.get(card);
const demoSize=bytes=>bytes<1024?bytes+" B":(bytes/1024).toFixed(1)+" KB";
const demoDimensions=asset=>asset.width&&asset.height?asset.width+" × "+asset.height:"";
const validDemoName=name=>/^[^\\/]+\.(svg|png|jpe?g|webp|gif|ico|avif)$/i.test(name);
const findDemoName=(name,except)=>cards.find(c=>c.dataset.origin==="local"&&c!==except&&demoName(c)===name);
function renameDemoCard(card,name){
 const filename=card.querySelector(".filename");filename.textContent=name;filename.title=name;
 card.querySelector(".card-body").setAttribute("aria-label","查看 "+name);
 card.querySelector(".card-actions")?.setAttribute("aria-label",name+" 快捷操作");
}
function setDemoAsset(card,asset,missing=false){
 demoAssets.set(card,asset);
 card.dataset.missing=String(missing);
 card.querySelector(".icon-preview").innerHTML=missing?missingIcon:(asset.preview||genericIcon);
}
function writeDemoIcon(name,asset,{target=findDemoName(name),sourceId}={}){
 const card=target||localCardTemplate.cloneNode(true);
 if(!target){
  card.dataset.index="new-"+nextDemoIcon++;
  card.dataset.state="active";
  if(sourceId)card.dataset.sourceId=sourceId;else delete card.dataset.sourceId;
  const source=card.querySelector(".source");
  source.textContent=demoSources.find(s=>s.id===sourceId)?.name||"";
  source.title=source.textContent;source.classList.toggle("is-empty",!source.textContent);source.setAttribute("aria-hidden",String(!source.textContent));
  cards.push(card);bindDemoCard(card);galleryGrid.append(card);
 }
 renameDemoCard(card,name);setDemoAsset(card,asset);
 if(asset.hash)card.dataset.demoHash=asset.hash;else delete card.dataset.demoHash;
 if(pendingItems.some(item=>item.context.icon_id===demoId(card))){
  pendingItems=pendingItems.filter(item=>item.context.icon_id!==demoId(card));renderPendingList();
 }
 return card;
}
async function demoAssetFromFile(file, name){
 try{
  const bytes=file.size;
  if(/\.svg$/i.test(name)){
   const xml=new DOMParser().parseFromString(await file.text(),"image/svg+xml");
   return xml.documentElement.localName==="svg"?{format:"SVG",bytes}:null;
  }
  const header=new Uint8Array(await file.slice(0,32).arrayBuffer());
  const tag=(start,end)=>String.fromCharCode(...header.slice(start,end));
  const signature=tag(0,4);
  let format;
  if(signature==="\x89PNG")format="PNG";
  else if(header[0]===255&&header[1]===216&&header[2]===255)format="JPEG";
  else if(["GIF87a","GIF89a"].includes(tag(0,6)))format="GIF";
  else if(signature==="RIFF"&&tag(8,12)==="WEBP")format="WEBP";
  else if(signature==="\x00\x00\x01\x00")format="ICO";
  else if(tag(4,8)==="ftyp"&&["avif","avis"].some(brand=>tag(8,12)===brand||tag(16,32).includes(brand)))format="AVIF";
  if(!format)return null;
  const bitmap=await createImageBitmap(file);
  const {width,height}=bitmap;bitmap.close();
  return {format,bytes,width,height};
 }catch(e){return null;}
}
function demoCandidateCopy(original){
 const card=original.cloneNode(true);setDemoAsset(card,demoAsset(original));card.hidden=false;
 return card;
}
const sheet=document.querySelector("#sheet");
const detail=document.querySelector("#detail");
const feedback=document.querySelector("#feedback");
let current=null, inputType="keyboard", trigger=null;
document.addEventListener("pointerdown",e=>{inputType=e.pointerType;},true);
document.addEventListener("keydown",()=>{inputType="keyboard";},true);
document.querySelector("#theme").addEventListener("click",()=>{document.documentElement.dataset.theme=document.documentElement.dataset.theme==="dark"?"light":"dark";});
let demoQuery="",demoLetter="",demoMode="browse",demoAdvanced=false,demoLocalPage=1,demoSearchState="idle",demoSearchToken=0,demoSearchPosition=0,demoSearchResults=[],demoSearchLoaded=[],demoLastSubmission=null,demoLocalScroll=0;
const demoLocalPageSize=8,demoSearchBatch=4;
const sourceFilter=document.querySelector("#source-filter");
const compactLetter=document.querySelector("#compact-letter");
const galleryGrid=document.querySelector("#gallery-page .icon-grid");
const simpleInput=document.querySelector("#search"),advancedInputs=["name","domain","keywords","description"].map(k=>document.getElementById("advanced-"+k));
const searchSubmit=document.querySelector("#search-form .search-submit");
function readDemoSubmission(){
 if(!demoAdvanced)return {origin:"simple",raw_input:simpleInput.value.trim()};
 const body={origin:"advanced"};advancedInputs.forEach(n=>{const value=n.value.trim();if(value)body[n.name]=n.name==="keywords"?value.split(/[\s,，]+/).filter(Boolean):value;});return body;
}
function demoSubmissionText(body){return body.origin==="simple"?body.raw_input:["name","domain","keywords","description"].flatMap(k=>body[k]||[]).join(" · ");}
function refreshSearchSubmit(){searchSubmit.disabled=!demoSubmissionText(readDemoSubmission());}
function setAdvancedMode(on){demoAdvanced=on;document.querySelector("#advanced").setAttribute("aria-expanded",String(on));document.querySelector("#advanced-panel").hidden=!on;simpleInput.disabled=on;refreshSearchSubmit();}
function refreshLocalSourceFilter(){
 const old=sourceFilter.value;
 sourceFilter.replaceChildren(new Option("全部来源",""));
 demoSources.forEach(s=>sourceFilter.append(new Option(s.name,s.id)));
 if(demoSources.some(s=>s.id===old))sourceFilter.value=old;
}
function seedSearchExamples(){
 const template=cards.find(c=>c.dataset.origin==="remote");
 [["docker-desktop.svg","s1","SVG",1805],["docker-light.svg","s1","SVG",2143],["docker-blue.png","s2","PNG",8192,128,128],["docker-original.svg","s2","SVG",2512],["github-dark.svg","s1","SVG",1670],["github-desktop.svg","s2","SVG",1820],["github.svg","s3","SVG",1610],["docker-alt.svg","s1","SVG",2180],["docker-compact.svg","s2","SVG",1492]].forEach(([name,id,format,bytes,width,height],i)=>{
  const c=template.cloneNode(true);c.dataset.index="search-demo-"+i;c.dataset.sourceId=id;c.hidden=true;
  renameDemoCard(c,name);
  const source=c.querySelector(".source");source.textContent=demoSources.find(s=>s.id===id).name;source.title=source.textContent;source.classList.remove("is-empty");source.removeAttribute("aria-hidden");
  setDemoAsset(c,{format,bytes,width,height,preview:c.querySelector(".icon-preview").innerHTML});
  cards.push(c);galleryGrid.append(c);
 });
}
function demoSearchMatches(body){
 const terms=demoSubmissionText(body).toLowerCase().split(/[^a-z0-9\u4e00-\u9fff]+/).filter(Boolean).filter(t=>!["https","http","www","com","org","net","svg","png"].includes(t));
 return cards.filter(c=>{
  if(c.dataset.state==="trashed"||c.dataset.missing==="true")return false;
  if(c.dataset.origin==="remote"&&!demoSources.some(s=>s.id===c.dataset.sourceId&&s.enabled))return false;
  return terms.some(t=>c.querySelector(".filename").textContent.toLowerCase().includes(t));
 });
}
function applyDemoBrowse(){
 const searchMode=demoMode==="search";
 document.querySelector("#local-browse-bar").hidden=searchMode;document.querySelector(".letter-bar").hidden=searchMode;document.querySelector("#search-state").hidden=!searchMode;
 const allLocal=cards.filter(c=>c.dataset.origin==="local"&&c.dataset.state!=="trashed"&&(!sourceFilter.value||c.dataset.sourceId===sourceFilter.value)&&(!demoLetter||c.querySelector(".filename").textContent.toUpperCase().startsWith(demoLetter))).sort((a,b)=>a.querySelector(".filename").textContent.localeCompare(b.querySelector(".filename").textContent,undefined,{sensitivity:"base"})||a.dataset.index.localeCompare(b.dataset.index));
 const pages=Math.max(1,Math.ceil(allLocal.length/demoLocalPageSize));demoLocalPage=Math.min(Math.max(1,demoLocalPage),pages);
 const visible=searchMode?(demoSearchState==="expired"?[]:demoSearchLoaded.filter(c=>c.dataset.state!=="trashed")):allLocal.slice((demoLocalPage-1)*demoLocalPageSize,demoLocalPage*demoLocalPageSize);
 cards.forEach(c=>{c.hidden=true;const mark=c.querySelector(".local-mark");if(mark)mark.hidden=!searchMode;});
 visible.forEach(c=>{c.hidden=false;galleryGrid.append(c);});
 document.querySelector("#count").textContent=allLocal.length+" 个图标 · 模拟数据";
 document.querySelector("#candidate-count").textContent="已显示 "+visible.length+" 个结果";
 document.querySelector("#search-label").textContent="搜索："+demoQuery+"（模拟）";
 const empty=document.querySelector("#empty");empty.hidden=visible.length!==0||(searchMode&&demoSearchState!=="ready");empty.textContent=searchMode?"未找到合适的图标":"没有符合条件的本地图标";
 document.querySelector("#local-empty-actions").hidden=searchMode||allLocal.length!==0||(!sourceFilter.value&&!demoLetter);
 document.querySelector("#local-pager").hidden=searchMode||pages<=1;document.querySelector("#local-page-info").textContent="第 "+demoLocalPage+" / "+pages+" 页";document.querySelector("#local-prev").disabled=demoLocalPage<=1;document.querySelector("#local-next").disabled=demoLocalPage>=pages;
 document.querySelectorAll("[data-letter]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.letter===demoLetter)));compactLetter.value=demoLetter;
 const status=document.querySelector("#search-status"),more=document.querySelector("#search-more"),end=document.querySelector("#search-end"),pager=document.querySelector("#search-pager");
 const labels={loading:"正在搜索…",error:"搜索暂时无法完成，请重试。",batch_error:"继续加载失败，已保留当前结果。",expired:"搜索结果已失效，请重新搜索。",more_loading:"正在加载更多…"};
 status.textContent=searchMode?(labels[demoSearchState]||""):"";
 const done=searchMode&&demoSearchState==="ready"&&demoSearchPosition>=demoSearchResults.length;
 const hasMore=demoSearchPosition<demoSearchResults.length;
 pager.hidden=!searchMode||(done&&!visible.length);more.hidden=done;end.hidden=!done;
 more.disabled=demoSearchState==="loading"||demoSearchState==="more_loading";
 more.textContent=demoSearchState==="error"?"重试":demoSearchState==="expired"?"重新搜索":demoSearchState==="batch_error"?"重试加载":demoSearchState==="loading"?"正在搜索…":demoSearchState==="more_loading"?"正在加载更多…":"加载更多";
 document.querySelector("#search-demo-controls").hidden=!searchMode;
 document.querySelector("#search-demo-batch-error").disabled=!hasMore||demoSearchState!=="ready";
 document.querySelector("#search-demo-error").disabled=demoSearchState==="loading";
 document.querySelector("#search-demo-expire").disabled=demoSearchState==="loading";
}
function beginDemoSearch(body,simulateError=false){
 if(!body||!demoSubmissionText(body))return;
 if(demoMode!=="search")demoLocalScroll=window.scrollY;
 const token=++demoSearchToken;demoLastSubmission=body;demoQuery=demoSubmissionText(body);demoMode="search";demoSearchState="loading";demoSearchPosition=0;demoSearchLoaded=[];demoSearchResults=[];applyDemoBrowse();
 setTimeout(()=>{if(token!==demoSearchToken||demoMode!=="search")return;if(simulateError){demoSearchState="error";applyDemoBrowse();return;}demoSearchResults=demoSearchMatches(body);demoSearchLoaded=demoSearchResults.slice(0,demoSearchBatch);demoSearchPosition=demoSearchLoaded.length;demoSearchState="ready";applyDemoBrowse();},180);
}
function loadDemoSearchMore(simulateError=false){
 if(demoMode!=="search"||!["ready","batch_error"].includes(demoSearchState)||demoSearchPosition>=demoSearchResults.length)return;
 const token=demoSearchToken;demoSearchState="more_loading";applyDemoBrowse();
 setTimeout(()=>{if(token!==demoSearchToken||demoMode!=="search")return;if(simulateError){demoSearchState="batch_error";applyDemoBrowse();return;}const next=demoSearchResults.slice(demoSearchPosition,demoSearchPosition+demoSearchBatch);demoSearchLoaded.push(...next);demoSearchPosition+=next.length;demoSearchState="ready";applyDemoBrowse();},180);
}
function returnBrowse(restoreScroll=true){
 const wasSearch=demoMode==="search";++demoSearchToken;demoMode="browse";demoQuery="";demoSearchState="idle";demoSearchPosition=0;demoSearchResults=[];demoSearchLoaded=[];demoLastSubmission=null;applyDemoBrowse();if(wasSearch&&restoreScroll)requestAnimationFrame(()=>window.scrollTo(0,demoLocalScroll));
}
function exitDemoSearch(){if(demoMode==="search")returnBrowse(false);}
document.querySelector("#return-browse").addEventListener("click",()=>returnBrowse());
document.querySelector("#search-form").addEventListener("submit",e=>{e.preventDefault();beginDemoSearch(readDemoSubmission());});
simpleInput.addEventListener("input",refreshSearchSubmit);advancedInputs.forEach(n=>n.addEventListener("input",refreshSearchSubmit));
document.querySelector("#advanced").addEventListener("click",()=>setAdvancedMode(!demoAdvanced));
document.querySelector("#advanced-clear").addEventListener("click",()=>{advancedInputs.forEach(n=>n.value="");refreshSearchSubmit();});
sourceFilter.addEventListener("change",()=>{demoLocalPage=1;applyDemoBrowse();});
document.querySelectorAll("[data-letter]").forEach(b=>b.addEventListener("click",()=>{demoLetter=b.dataset.letter;demoLocalPage=1;applyDemoBrowse();}));
compactLetter.addEventListener("change",()=>{demoLetter=compactLetter.value;demoLocalPage=1;applyDemoBrowse();});
document.querySelector("#local-clear-filters").addEventListener("click",()=>{sourceFilter.value="";demoLetter="";demoLocalPage=1;applyDemoBrowse();});
document.querySelector("#local-prev").addEventListener("click",()=>{demoLocalPage--;applyDemoBrowse();});
document.querySelector("#local-next").addEventListener("click",()=>{demoLocalPage++;applyDemoBrowse();});
document.querySelector("#search-more").addEventListener("click",()=>{if(["error","expired"].includes(demoSearchState))beginDemoSearch(demoLastSubmission);else loadDemoSearchMore();});
document.querySelector("#search-demo-error").addEventListener("click",()=>beginDemoSearch(demoLastSubmission,true));
document.querySelector("#search-demo-batch-error").addEventListener("click",()=>loadDemoSearchMore(true));
document.querySelector("#search-demo-expire").addEventListener("click",()=>{++demoSearchToken;demoSearchState="expired";demoSearchLoaded=[];demoSearchResults=[];demoSearchPosition=0;applyDemoBrowse();});
refreshSearchSubmit();
const manageDialog=document.querySelector("#manage-dialog"),noticeDialog=document.querySelector("#notice-dialog");
function showNotice(label){document.querySelector("#notice-title").textContent=label;noticeDialog.showModal();}
document.querySelector("#manage").addEventListener("click",()=>{document.querySelector("#manage-feedback").textContent="";manageDialog.showModal();});
document.querySelectorAll("[data-close]").forEach(b=>b.addEventListener("click",()=>document.getElementById(b.dataset.close).close()));
document.querySelectorAll("[data-entry]").forEach(b=>b.addEventListener("click",()=>{if(b.dataset.entry==="切换主题"){document.querySelector("#theme").click();manageDialog.close();}else{manageDialog.close();if(b.dataset.entry==="来源管理")showSourcePage();else if(b.dataset.entry==="回收站")showTrashPage();else if(b.dataset.entry==="待处理中心")showPendingPage();else if(b.dataset.entry==="通知中心")showNotificationPage();else if(b.dataset.entry==="完整性检查")openIntegrityCheck();else if(b.dataset.entry==="重复图标检测")openDuplicateCheck();else if(b.dataset.entry==="系统设置")showSettingsPage();else if(b.dataset.entry==="退出登录")demoLogout();else showNotice(b.dataset.entry);}}));
document.getElementById("notifications").addEventListener("click",showNotificationPage);


const editDialog=document.querySelector("#edit-dialog"),editName=document.querySelector("#edit-name"),editError=document.querySelector("#edit-error"),editOverwrite=document.querySelector("#edit-overwrite"),savedDialog=document.querySelector("#saved-dialog");
let editCard=null,editMode="save",editConflict=false,savedLink="";
function showDemoWriteResult(written,candidateSaved=false){
 const canCopy=written.length===1&&written[0].dataset.state!=="trashed";
 savedLink=canCopy?demoLink(written[0]):"";
 $s("saved-copy").hidden=!canCopy;
 $s("saved-name").textContent=written.map(demoName).join("、");
 $s("saved-note").textContent=candidateSaved?"候选组已关闭，结果仅保留在本次模拟会话。":"结果仅保留在本次模拟会话。";
 $s("saved-feedback").textContent="";savedDialog.showModal();
}
const demoLink=c=>(demoSettings.custom_copy_url||"https://pir.example.com")+"/"+demoId(c)+(demoSettings.default_id_link_include_extension&&demoAsset(c).format?"."+demoAsset(c).format.toLowerCase():"");
function makeButton(label,fn,primary=false){const b=document.createElement("button");b.type="button";b.textContent=label;if(primary)b.className="primary";b.addEventListener("click",fn);return b;}
function copyDemo(url,target){if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(url).then(()=>{target.textContent="已复制模拟链接";}).catch(()=>{target.textContent=url;});}else target.textContent=url;}
function renderDetails(card){
  const remote=card.dataset.origin==="remote",trash=card.dataset.origin==="trash",name=card.querySelector(".filename").textContent,source=card.querySelector(".source").textContent;
  const preview=document.createElement("div");preview.className="detail-preview";preview.append(card.querySelector(".icon-preview svg").cloneNode(true));
  const title=document.createElement("p");title.className="detail-name";title.textContent=name;
  const sub=document.createElement("p");sub.className="detail-source";sub.textContent=source;sub.hidden=!source;
  const fields=document.createElement("dl");fields.className="detail-fields";
  const asset=demoAsset(card),missing=card.dataset.missing==="true",entries=[];
  if(asset.format)entries.push(["文件格式",asset.format]);
  if(!missing&&Number.isFinite(asset.bytes))entries.push(["文件大小",demoSize(asset.bytes)]);
  if(!missing&&demoDimensions(asset))entries.push(["图标尺寸",demoDimensions(asset)]);
  if(!remote)entries.push(["Icon ID",demoId(card)]);
  if(trash)entries.push(["移入时间",demoDate(card.dataset.trashedAt)],["保留状态",card.dataset.expired==="true"?"已超过保留期":"保留期内"]);
  if(trash||missing)entries.push(["原文件状态",missing?"缺失":"正常"]);
  entries.forEach(([k,v])=>{const row=document.createElement("div"),dt=document.createElement("dt"),dd=document.createElement("dd");dt.textContent=k;dd.textContent=v;row.append(dt,dd);fields.append(row);});
  detail.replaceChildren(preview,title,sub,fields);
  if(!remote&&!trash&&card.dataset.missing!=="true"){const label=document.createElement("label");label.textContent="稳定链接（示例）";label.htmlFor="detail-link-input";const row=document.createElement("div");row.className="detail-link";const input=document.createElement("input");input.id="detail-link-input";input.readOnly=true;input.value=demoLink(card);row.append(input,makeButton("复制",()=>copyDemo(input.value,feedback)));detail.append(label,row);}
  const footer=document.createElement("div");footer.className="detail-footer";
  if(trash){const note=document.createElement("p");note.className="prototype-note";note.textContent="回收站内的图标不提供正常稳定链接访问。";detail.append(note);}
  else if(remote)footer.append(makeButton("保存图标",()=>openEdit(card,"save"),true));
  else{footer.append(makeButton("重命名",()=>openEdit(card,"rename")));if(!missing)footer.append(makeButton("复制链接",()=>copyDemo(demoLink(card),feedback),true));}
  detail.append(footer);
}
function showDetails(){detail.hidden=false;sheet.querySelector(".sheet-actions").hidden=true;}
function resetEditConflict(){editConflict=false;editOverwrite.checked=false;editError.hidden=true;document.querySelector("#overwrite-row").hidden=true;document.querySelector("#overwrite-note").hidden=true;updateEditButton();}
function updateEditButton(){const btn=document.querySelector("#edit-submit");btn.textContent=editOverwrite.checked?"确认覆盖":editMode==="rename"?"确认修改":"保存";btn.classList.toggle("danger",editOverwrite.checked);btn.disabled=!editName.value.trim()||(editConflict&&(!editOverwrite.checked||editMode==="rename"));document.querySelector("#overwrite-note").hidden=!editOverwrite.checked;}
function openEdit(card,mode){
  editCard=card;editMode=mode;document.querySelector("#edit-title").textContent=mode==="rename"?"重命名":"保存图标";editName.value=card.querySelector(".filename").textContent;
  const summary=document.querySelector("#edit-summary"),meta=document.createElement("div"),strong=document.createElement("strong"),small=document.createElement("small");strong.textContent=editName.value;small.textContent=card.querySelector(".source").textContent;meta.append(strong,small);summary.replaceChildren(card.querySelector(".icon-preview svg").cloneNode(true),meta);
  document.querySelector("#rename-note").hidden=mode!=="rename";resetEditConflict();editDialog.showModal();editName.focus();editName.select();
}
editName.addEventListener("input",resetEditConflict);editOverwrite.addEventListener("change",updateEditButton);
document.querySelector("#edit-form").addEventListener("submit",e=>{
  e.preventDefault();const name=editName.value.trim();if(!name)return;
  if(!validDemoName(name)){editError.textContent="请输入带受支持扩展名的单一文件名（模拟校验）。";editError.hidden=false;return;}
  const target=findDemoName(name,editMode==="rename"?editCard:null);
  if(target&&!editOverwrite.checked){
   editConflict=true;editError.textContent="该文件名已被占用，请修改名称。";editError.hidden=false;
   document.querySelector("#overwrite-row").hidden=editMode==="rename";updateEditButton();return;
  }
  editDialog.close();
  if(editMode==="rename"){
   renameDemoCard(editCard,name);applyDemoBrowse();renderPendingList();if(duplicateDialog.open)renderDuplicates();
   openSheet(editCard,true);feedback.textContent="已重命名（模拟）";return;
  }
  const saved=writeDemoIcon(name,demoAsset(editCard),{target,sourceId:editCard.dataset.sourceId});
  if(sheet.open)sheet.close();showGallery();returnBrowse();
  showDemoWriteResult([saved],true);
});
document.querySelector("#saved-copy").addEventListener("click",()=>copyDemo(savedLink,document.querySelector("#saved-feedback")));
const uploadDialog=document.querySelector("#upload-dialog"),fileList=document.querySelector("#file-list"),uploadFeedback=document.querySelector("#upload-feedback"),uploadOverwrite=document.querySelector("#upload-overwrite"),uploadSubmit=document.querySelector("#upload-submit-demo");
let uploadTab="file",demoFiles=[],uploadConflicts=[],uploadValidation=null;
function setUploadFeedback(message){uploadFeedback.textContent=message;uploadFeedback.hidden=!message;}
function clearUploadConflict(){uploadValidation=null;uploadConflicts=[];uploadOverwrite.checked=false;document.querySelector("#upload-overwrite-row").hidden=true;setUploadFeedback("");updateUploadButton();}
function updateUploadButton(){uploadSubmit.textContent=uploadValidation?"正在校验…":uploadOverwrite.checked?"确认覆盖":uploadTab==="file"?"上传 "+demoFiles.length+" 个图标":"导入图标";uploadSubmit.disabled=!!uploadValidation||(uploadTab==="file"?!demoFiles.length:!document.querySelector("#import-url").value.trim())||(uploadConflicts.length>0&&!uploadOverwrite.checked);uploadSubmit.classList.toggle("danger",uploadOverwrite.checked);}
function renderFiles(){fileList.replaceChildren();demoFiles.forEach((file,index)=>{const li=document.createElement("li"),meta=document.createElement("div"),name=document.createElement("span"),size=document.createElement("small");name.textContent=file.name;size.textContent=demoSize(file.size);meta.append(name,size);const remove=makeButton("×",()=>{demoFiles.splice(index,1);renderFiles();clearUploadConflict();});remove.setAttribute("aria-label","移除 "+file.name);li.append(meta,remove);fileList.append(li);});document.querySelector("#file-count").textContent="已选择 "+demoFiles.length+" 个文件";updateUploadButton();}
function addFiles(files){demoFiles.push(...files);renderFiles();clearUploadConflict();}
function switchUpload(tab){uploadTab=tab;document.querySelector("#file-panel").hidden=tab!=="file";document.querySelector("#url-panel").hidden=tab!=="url";document.querySelectorAll("[data-tab]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.tab===tab)));clearUploadConflict();}
document.querySelector("#upload").addEventListener("click",()=>{demoFiles=[];document.querySelector("#upload-form").reset();renderFiles();switchUpload("file");uploadDialog.showModal();});
document.querySelectorAll("[data-tab]").forEach(b=>b.addEventListener("click",()=>switchUpload(b.dataset.tab)));
document.querySelector("#choose-files").addEventListener("click",()=>document.querySelector("#upload-files").click());
document.querySelector("#upload-files").addEventListener("change",e=>{addFiles(e.target.files);e.target.value="";});
document.querySelector("#demo-files").addEventListener("click",()=>{demoFiles.push({name:"docker.svg",size:2610,asset:{format:"SVG",bytes:2610}},{name:"homepage-new.svg",size:4301,asset:{format:"SVG",bytes:4301}});renderFiles();clearUploadConflict();});
document.querySelector("#clear-files").addEventListener("click",()=>{demoFiles=[];renderFiles();clearUploadConflict();});
const dropArea=document.querySelector("#drop-area");dropArea.addEventListener("dragover",e=>{e.preventDefault();dropArea.classList.add("dragging");});dropArea.addEventListener("dragleave",()=>dropArea.classList.remove("dragging"));dropArea.addEventListener("drop",e=>{e.preventDefault();dropArea.classList.remove("dragging");addFiles(e.dataTransfer.files);});
["#import-url","#import-name"].forEach(id=>document.querySelector(id).addEventListener("input",clearUploadConflict));
document.querySelectorAll("[data-suggest]").forEach(b=>b.addEventListener("click",()=>{clearUploadConflict();try{const u=new URL(document.querySelector("#import-url").value);if(!["http:","https:"].includes(u.protocol))throw Error();if(b.dataset.suggest==="site"){setUploadFeedback("网站名称建议由现有后端接口生成；原型不自行推断。");return;}const name=decodeURIComponent(u.pathname.split("/").pop());if(!/\.[^.]+$/.test(name)){setUploadFeedback("无法从地址识别文件名，请手动填写。");return;}document.querySelector("#import-name").value=name;}catch(e){setUploadFeedback("请输入有效的 HTTP(S) 原图地址。");}}));
uploadOverwrite.addEventListener("change",()=>{uploadValidation=null;updateUploadButton();});
document.querySelector("#upload-form").addEventListener("submit",async e=>{
  e.preventDefault();if(uploadValidation)return;let names=demoFiles.map(f=>f.name);
  if(uploadTab==="url"){try{const u=new URL(document.querySelector("#import-url").value);if(!["http:","https:"].includes(u.protocol))throw Error();names=[document.querySelector("#import-name").value.trim()||decodeURIComponent(u.pathname.split("/").pop())];}catch(e){setUploadFeedback("请输入有效的 HTTP(S) 原图地址。");return;}}
  if(names.some(n=>!validDemoName(n))){setUploadFeedback("存在不支持的文件名或格式（模拟检查），请修正后重试。");return;}
  if(new Set(names.map(n=>n.toLowerCase())).size!==names.length){setUploadFeedback("本批文件存在同名，整批拒绝，请移除重复项。");return;}
  const targets=names.map(n=>findDemoName(n));
  const conflicts=names.filter((_,i)=>targets[i]);if(conflicts.length&&!uploadOverwrite.checked){uploadConflicts=conflicts;setUploadFeedback("同名冲突："+conflicts.join("、")+"。请移除冲突文件、修改导入文件名或明确确认覆盖。");document.querySelector("#upload-overwrite-row").hidden=false;updateUploadButton();return;}
  const validation={};uploadValidation=validation;setUploadFeedback("");updateUploadButton();
  const assets=uploadTab==="file"?await Promise.all(demoFiles.map(file=>file.asset||demoAssetFromFile(file,file.name))):[{}];
  if(uploadValidation!==validation||!uploadDialog.open)return;
  uploadValidation=null;
  const invalid=names.filter((_,i)=>!assets[i]);
  if(invalid.length){updateUploadButton();setUploadFeedback("无法读取图标内容："+invalid.join("、"));return;}
  const written=names.map((name,i)=>writeDemoIcon(name,assets[i],{target:targets[i]}));
  demoFiles=[];uploadDialog.close();showGallery();returnBrowse();
  showDemoWriteResult(written);
});


/* 所有数据为内存示例。来源 ID 仅用于原型关联，不是正式 Schema。 */
const demoSources=[
{id:"s1",name:"Dashboard Icons",type:"git",address:"https://github.com/homarr-labs/dashboard-icons",branch:"main",dirs:["svg","png"],builtin:true,enabled:true,browsable:true},
{id:"s2",name:"HD-Icons",type:"git",address:"https://github.com/xushier/HD-Icons",branch:"main",dirs:["icons"],builtin:false,enabled:true,browsable:true},
{id:"s3",name:"Iconify",type:"api",address:"api.iconify.design",builtin:true,enabled:true,browsable:false},
{id:"s4",name:"Grida Icons",type:"api",address:"icons.grida.co",builtin:true,enabled:true,browsable:false},
{id:"s5",name:"Open Icon",type:"api",address:"api.open-icon.org",builtin:true,enabled:false,browsable:false},
{id:"s6",name:"DuckDuckGo Icons",type:"resolver",address:"https://icons.duckduckgo.com/ip3/{domain}.ico",mode:"domain",response:"direct",builtin:true,enabled:true,browsable:false},
{id:"s7",name:"favicon.vip",type:"resolver",address:"https://www.favicon.vip/get.php?url={url}",mode:"url",response:"direct",builtin:true,enabled:true,browsable:false},
{id:"s8",name:"bqb.cool",type:"resolver",address:"https://icon.bqb.cool/?url={url}",mode:"url",response:"direct",builtin:true,enabled:true,browsable:false}];
let nextSource=9,sourceEditing=null,sourceFormType="git",sourcePreflight=false,sourceBrowsing=null,sourceShown=0;
const sourcePage=document.querySelector("#source-page"),sourceBrowsePage=document.querySelector("#source-browse-page"),galleryPage=document.querySelector("#gallery-page"),sourceListDemo=document.querySelector("#source-list-demo"),sourceMenuDialog=document.querySelector("#source-menu-dialog"),sourceFormDialog=document.querySelector("#source-form-dialog");
const $s=id=>document.getElementById(id);
cards.forEach(c=>{
 const source=c.querySelector(".source"),s=demoSources.find(s=>s.name===source.textContent);
 if(s){c.dataset.sourceId=s.id;source.classList.remove("is-empty");source.removeAttribute("aria-hidden");}else{source.textContent="";source.title="";source.classList.add("is-empty");source.setAttribute("aria-hidden","true");}
 demoAssets.set(c,{...demoFixtureSpecs.get(demoName(c)),preview:c.querySelector(".icon-preview").innerHTML});
});seedSearchExamples();refreshLocalSourceFilter();
function sourceStatus(message){$s("source-status").textContent=message;}
function sourceTypeLabel(s){return s.type==="git"?"Git":s.type==="api"?"API":"URL Resolver";}
function showSourcePage(){if(!leaveSettings(()=>showSourcePage()))return;exitDemoSearch();notificationPage.hidden=true;pendingPage.hidden=true;trashPage.hidden=true;galleryPage.hidden=true;sourceBrowsePage.hidden=true;sourcePage.hidden=false;renderSourceList();}
function showGallery(){if(!leaveSettings(()=>showGallery()))return;notificationPage.hidden=true;pendingPage.hidden=true;trashPage.hidden=true;sourcePage.hidden=true;sourceBrowsePage.hidden=true;galleryPage.hidden=false;sourceBrowsing=null;applyDemoBrowse();}
function sourceGlyph(type){const v=document.createElement("span");v.className="source-type-icon";v.innerHTML=type==="git"?'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M3 6h7l2 2h9v12H3z"/><path d="M8 12v5m0-3h6"/></svg>':type==="api"?'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/></svg>':'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/></svg>';return v;}
function renderSourceList(){
 sourceListDemo.replaceChildren();
 demoSources.forEach(s=>{const row=document.createElement("div");row.className="source-row-demo";
 const meta=document.createElement("div");meta.className="source-meta";const name=document.createElement("strong");name.textContent=s.name+(s.builtin?" · 内置":"");const summary=document.createElement("small");summary.textContent=sourceTypeLabel(s)+(s.type==="git"?" · "+(s.dirs.length?s.dirs.length+" 个目录":"根目录"):"");const address=document.createElement("small");address.className="source-address";address.textContent=s.address;address.title=s.address;meta.append(name,summary,address);
 const controls=document.createElement("div");controls.className="source-control";if(s.browsable){const browse=makeButton("浏览",()=>openSourceBrowse(s));browse.className="small-button source-browse-wide";controls.append(browse);}
 const toggle=makeButton("",()=>{s.enabled=!s.enabled;renderSourceList();sourceStatus(s.name+(s.enabled?" 已启用（模拟）":" 已停用（模拟）"));});toggle.className="source-toggle";toggle.setAttribute("role","switch");toggle.setAttribute("aria-label",s.name+" 参与搜索");toggle.setAttribute("aria-checked",String(s.enabled));toggle.append(document.createElement("span"));
 const menu=makeButton("⋯",()=>openSourceMenu(s));menu.className="small-button";menu.setAttribute("aria-label",s.name+" 更多操作");controls.append(toggle,menu);row.append(sourceGlyph(s.type),meta,controls);sourceListDemo.append(row);});
}
function openSourceMenu(s){$s("source-menu-name").textContent=s.name;const actions=$s("source-menu-actions");actions.replaceChildren(makeButton("编辑来源",()=>{sourceMenuDialog.close();openSourceForm(s);}));
 if(s.browsable&&matchMedia("(max-width: 1023px)").matches)actions.append(makeButton("浏览来源",()=>{sourceMenuDialog.close();openSourceBrowse(s);}));
 if(!s.builtin){const del=makeButton("删除来源（待定）",()=>{});del.className="danger";del.disabled=true;del.title="来源删除后的图标引用处理尚未确定（V1.13），暂不开放。";actions.append(del);}sourceMenuDialog.showModal();}
function setSourceError(message){$s("source-form-error").textContent=message;$s("source-form-error").hidden=!message;}
function renderDirChoices(selected){const dirs=[...new Set(["svg","png","webp","icons","docs","screenshots",...selected])];const list=$s("git-dirs-list");list.replaceChildren();dirs.forEach(d=>{const label=document.createElement("label"),c=document.createElement("input");c.type="checkbox";c.value=d;c.checked=selected.includes(d);c.addEventListener("change",updateDirsHint);label.append(c,document.createTextNode(d+"/"));list.append(label);});updateDirsHint();}
function checkedDirs(){return [...$s("git-dirs-list").querySelectorAll("input:checked")].map(x=>x.value);}
function updateDirsHint(){const n=checkedDirs().length;$s("git-dirs-hint").textContent=n?"已选择 "+n+" 个目录；仅搜索所选目录。":"未选择子目录，仅搜索仓库根目录文件。";}
function updateResolverHint(){const url=$s("resolver-mode").value==="url";const ph=url?"{url}":"{domain}";$s("resolver-template-demo").placeholder=url?"https://example.com/icon?url="+ph:"https://example.com/icon/"+ph+".png";$s("resolver-hint").textContent="HTTP(S) 地址模板必须包含 "+ph+" 占位符。";}
function updateSourceForm(){const git=sourceFormType==="git",resolver=sourceFormType==="resolver";$s("git-source-fields").hidden=!git;$s("git-dirs-fields").hidden=!git||!sourcePreflight;$s("source-common-fields").hidden=git&&!sourcePreflight;$s("resolver-fields").hidden=!resolver;$s("api-source-note").hidden=sourceFormType!=="api";$s("git-branch").hidden=!git||!sourcePreflight;$s("git-preflight").hidden=!!sourceEditing||sourcePreflight;$s("git-repo").readOnly=!!sourceEditing;$s("source-type-tabs").hidden=!!sourceEditing;$s("source-form-submit").disabled=(git&&!sourcePreflight)||!$s("source-name-input").value.trim();document.querySelectorAll("[data-source-type]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.sourceType===sourceFormType)));updateResolverHint();}
function openSourceForm(s=null){sourceEditing=s;sourceFormType=s?s.type:"git";sourcePreflight=!!s&&s.type==="git";$s("source-form").reset();$s("source-form-title").textContent=s?"编辑来源":"添加来源";$s("source-form-submit").textContent=s?"保存":"添加来源";$s("source-name-input").value=s?s.name:"";$s("git-repo").value=s&&s.type==="git"?s.address:"";$s("git-branch").textContent=s&&s.type==="git"?"默认分支："+s.branch+"（示例）":"";renderDirChoices(s?.dirs||[]);$s("resolver-template-demo").value=s&&s.type==="resolver"?s.address:"";$s("resolver-mode").value=s?.mode||"domain";$s("resolver-response-demo").value=s?.response||"direct";setSourceError("");updateSourceForm();sourceFormDialog.showModal();}
document.querySelectorAll("[data-source-type]").forEach(b=>b.addEventListener("click",()=>{sourceFormType=b.dataset.sourceType;sourcePreflight=false;$s("source-name-input").value="";setSourceError("");updateSourceForm();}));
$s("git-repo").addEventListener("input",()=>{if(!sourceEditing){sourcePreflight=false;updateSourceForm();}});
$s("git-preflight").addEventListener("click",()=>{try{const u=new URL($s("git-repo").value);if(u.protocol!=="https:"||u.hostname!=="github.com"||u.pathname.split("/").filter(Boolean).length!==2)throw Error();sourcePreflight=true;$s("source-name-input").value=u.pathname.split("/").filter(Boolean).pop().replace(/\.git$/,"");$s("git-branch").textContent="默认分支：main（模拟读取）";renderDirChoices([]);setSourceError("");updateSourceForm();}catch(e){setSourceError("请输入公开 GitHub 仓库的 HTTPS 地址（模拟检查）。");}});
$s("source-name-input").addEventListener("input",updateSourceForm);$s("resolver-mode").addEventListener("change",updateResolverHint);
$s("source-form").addEventListener("submit",e=>{e.preventDefault();const name=$s("source-name-input").value.trim();if(!name)return;const s=sourceEditing||{id:"s"+nextSource++,type:sourceFormType,builtin:false,enabled:true,browsable:sourceFormType==="git"};if(s.type==="git"&&!sourcePreflight)return;
 if(s.type==="resolver"){const template=$s("resolver-template-demo").value.trim(),mode=$s("resolver-mode").value;if(!/^https?:\/\//i.test(template)||!template.includes(mode==="url"?"{url}":"{domain}")){setSourceError("地址模板必须为 HTTP(S)，且包含相应占位符。");return;}s.address=template;s.mode=mode;s.response=$s("resolver-response-demo").value;}
 if(s.type==="git"){if(!sourceEditing){s.address=$s("git-repo").value.trim();s.branch="main";}s.dirs=checkedDirs();}
 s.name=name;if(!sourceEditing)demoSources.push(s);
 // 展示通过示例 ID 关联；不按下载域名推断。
 cards.filter(c=>c.dataset.sourceId===s.id).forEach(c=>{const node=c.querySelector(".source");node.textContent=s.name;node.title=s.name;});
 refreshLocalSourceFilter();
 sourceFormDialog.close();renderSourceList();sourceStatus(s.name+" 已"+(sourceEditing?"修改":"添加")+"（模拟）");applyDemoBrowse();renderTrash();});
function openSourceBrowse(s){if(!leaveSettings(()=>openSourceBrowse(s)))return;exitDemoSearch();notificationPage.hidden=true;pendingPage.hidden=true;trashPage.hidden=true;sourceBrowsing=s;sourceShown=0;sourcePage.hidden=true;galleryPage.hidden=true;sourceBrowsePage.hidden=false;$s("source-browse-name").textContent=s.name;$s("source-browse-dirs").textContent="搜索范围："+(s.dirs.length?s.dirs.join("、"):"根目录");$s("source-browse-grid").replaceChildren();appendSourceBatch();}
function appendSourceBatch(){
 const samples=cards.filter(c=>c.dataset.origin==="remote"&&c.dataset.sourceId===sourceBrowsing.id);
 const end=Math.min(sourceShown+4,samples.length);
 for(const sample of samples.slice(sourceShown,end)){
  const card=demoCandidateCopy(sample);bindDemoCard(card);$s("source-browse-grid").append(card);
 }
 sourceShown=end;$s("source-browse-count").textContent="已显示 "+sourceShown+" 个图标 · 模拟";
 $s("source-browse-more").hidden=sourceShown>=samples.length;$s("source-browse-empty").hidden=samples.length!==0;
 $s("source-browse-end").hidden=!(sourceShown>0&&sourceShown>=samples.length);
}
$s("source-back").addEventListener("click",showGallery);$s("source-browse-back").addEventListener("click",showSourcePage);$s("source-add").addEventListener("click",()=>openSourceForm());$s("source-browse-more").addEventListener("click",appendSourceBatch);


/* 回收站示例使用已有卡片组件；原型不接 API、不操作文件。 */
const trashPage=$s("trash-page"),trashGrid=$s("trash-grid"),trashConfirm=$s("trash-confirm-dialog");
let trashRows=[],trashOperation=null;
const trashIcons={restore:"<svg width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M3 12a9 9 0 1 0 3-7M3 4v8h8\"/></svg>","permanent-delete":"<svg width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7\"/></svg>",more:"<svg width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><circle cx=\"5\" cy=\"12\" r=\"1\"/><circle cx=\"12\" cy=\"12\" r=\"1\"/><circle cx=\"19\" cy=\"12\" r=\"1\"/></svg>"};
const missingIcon="<svg width=\"48\" height=\"48\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><rect x=\"3\" y=\"3\" width=\"18\" height=\"18\" rx=\"2\"/><path d=\"m3 3 18 18M3 16l5-5 4 4\"/></svg>";
const genericIcon='<svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8" cy="8" r="1"/><path d="m3 17 5-5 4 4 4-5 5 6"/></svg>';
function demoDate(ms){const d=new Date(Number(ms));return d.toLocaleString("zh-CN",{year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hour12:false});}
function trashShortDate(ms){const d=new Date(Number(ms));return d.toLocaleString("zh-CN",{month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hour12:false});}
function bindDemoCard(c){c.querySelector(".card-body").addEventListener("click",()=>openSheet(c,inputType!=="touch"));c.querySelectorAll("[data-action]").forEach(b=>b.addEventListener("click",()=>action(c,b.dataset.action)));}
function createTrashEntry(original,at,expired=false){
 original.dataset.state="trashed";original.hidden=true;const item={original,at,expired};trashRows.push(item);return item;
}
const trashMissing=item=>item.original.dataset.missing==="true";
function seedTrash(){
 const samples=cards.filter(c=>c.dataset.origin==="local").slice(0,6);
 samples.forEach((sample,i)=>{
  const card=sample.cloneNode(true);card.dataset.index="trash-example-"+i;
  renameDemoCard(card,demoName(sample).replace(/\.[^.]+$/,extension=>"-old"+extension));
  setDemoAsset(card,demoAsset(sample),i===4);
  cards.push(card);galleryGrid.append(card);createTrashEntry(card,Date.now()-(i===3?35:i+1)*86400000,i===3);
 });
}
function renderTrash(){
 trashGrid.replaceChildren();
 trashRows.forEach(item=>{const c=item.original.cloneNode(true);c.hidden=false;c.classList.add("trash-card");c.dataset.origin="trash";c.dataset.expired=String(item.expired);c.dataset.missing=String(trashMissing(item));c.dataset.trashedAt=String(item.at);c.querySelector(".local-mark")?.remove();if(trashMissing(item))c.querySelector(".icon-preview").innerHTML=missingIcon;
 const controls=c.querySelector(".card-actions");controls.replaceChildren();[["restore","恢复图标"],["permanent-delete","永久删除"],["more","更多操作"]].forEach(([key,label])=>{const b=document.createElement("button");b.type="button";b.dataset.action=key;b.title=label;b.setAttribute("aria-label",label);b.innerHTML=trashIcons[key];if(key==="permanent-delete")b.className="danger";if(key==="restore"&&item.expired){b.disabled=true;b.title="已超过保留期，不能恢复";}controls.append(b);});
 const meta=document.createElement("div");meta.className="trash-meta";const date=document.createElement("span");date.textContent=trashShortDate(item.at);date.title=demoDate(item.at);const state=document.createElement("span");state.textContent=item.expired?"已超过保留期":trashMissing(item)?"原文件缺失 · 保留期内":"保留期内";state.className=item.expired?"expired":trashMissing(item)?"missing":"";meta.append(date,state);c.append(meta);demoAssets.set(c,demoAsset(item.original));bindDemoCard(c);trashGrid.append(c);});
 $s("trash-count").textContent=trashRows.length+" 个图标";$s("trash-empty").hidden=trashRows.length!==0;$s("trash-clear-demo").disabled=trashRows.length===0;
}
function showTrashPage(){if(!leaveSettings(()=>showTrashPage()))return;exitDemoSearch();notificationPage.hidden=true;pendingPage.hidden=true;galleryPage.hidden=true;sourcePage.hidden=true;sourceBrowsePage.hidden=true;trashPage.hidden=false;renderTrash();}
function trashStatus(t){$s("trash-status").textContent=t;}
function getTrashRow(card){return trashRows.find(r=>r.original.dataset.index===card.dataset.index);}
function moveToTrash(card){if(card.dataset.origin!=="local"||card.dataset.state==="trashed")return;createTrashEntry(card,Date.now());
 pendingItems=pendingItems.filter(item=>item.context.icon_id!==demoId(card));renderPendingList();if(sheet.open)sheet.close();applyDemoBrowse();trashStatus(card.querySelector(".filename").textContent+" 已移入回收站（模拟）");renderTrash();}
function restoreTrash(item){if(!item||item.expired)return;item.original.dataset.state="active";trashRows=trashRows.filter(r=>r!==item);if(sheet.open)sheet.close();applyDemoBrowse();renderTrash();trashStatus(item.original.querySelector(".filename").textContent+(trashMissing(item)?" 已恢复对象，原文件仍缺失（模拟）":" 已恢复（模拟）"));}
function openTrashConfirm(type,item=null){trashOperation={type,item};const name=item?.original.querySelector(".filename").textContent||"";const restoreMode=type==="restore";
 $s("trash-confirm-title").textContent=restoreMode?"恢复图标":type==="clear"?"清空回收站":"永久删除";
 $s("trash-confirm-text").textContent=restoreMode?name+" 的原文件已缺失。恢复后仍需要修复原文件。":type==="clear"?"确定永久删除回收站内全部 "+trashRows.length+" 个图标？":"确定永久删除 "+name+"？";
 $s("trash-confirm-note").textContent=restoreMode?"恢复将保留原 Icon ID。":type==="clear"?"包括仍在保留期内的图标，操作不可撤销。":"原图、缩略图和图标记录将被删除，原有链接无法恢复。此操作不可撤销。";
 const btn=$s("trash-confirm-submit");btn.textContent=restoreMode?"确认恢复":type==="clear"?"确认清空":"永久删除";btn.className=restoreMode?"primary":"danger";trashConfirm.showModal();}
function removeTrashItems(items){items.forEach(item=>{const c=item.original;const i=cards.indexOf(c);if(i>=0)cards.splice(i,1);c.remove();});trashRows=trashRows.filter(r=>!items.includes(r));if(sheet.open)sheet.close();applyDemoBrowse();renderTrash();}
$s("trash-confirm-submit").addEventListener("click",()=>{if(!trashOperation)return;const {type,item}=trashOperation;trashConfirm.close();if(type==="restore"){restoreTrash(item);return;}if(type==="clear"){const n=trashRows.length;removeTrashItems([...trashRows]);trashStatus("已删除 "+n+" 个图标，0 个失败（模拟）");}else if(item){const name=item.original.querySelector(".filename").textContent;removeTrashItems([item]);trashStatus(name+" 已永久删除（模拟）");}});
$s("trash-back").addEventListener("click",showGallery);$s("trash-clear-demo").addEventListener("click",()=>{if(trashRows.length)openTrashConfirm("clear");});
seedTrash();


/* 第七轮：待处理中心原型。数据为本地模拟，不连接真实 API。 */
const pendingPage=$s("pending-page"),pendingList=$s("pending-list"),pendingDialog=$s("pending-dialog"),pendingBody=$s("pending-dialog-body"),pendingFooter=$s("pending-dialog-footer");
const demoUnknownFiles=new Set(["a2/custom-icon.svg"]);
let nextDemoPendingId=105;
let pendingItems=[
 {id:101,kind:"thumbnail_failed",issue_key:"I_demo-0",context:{icon_id:"I_demo-0",filename:"docker.svg"},actions:["regenerate_thumbnail","dismiss"],attempt_count:2,last_error:"WebP 缩略图生成失败：示例编码错误",created_at:Date.now()-3600000,last_attempt_at:Date.now()-1800000,failNext:true},
 {id:102,kind:"icon_missing",issue_key:"I_demo-1",context:{icon_id:"I_demo-1",filename:"github.png",source_url:"https://assets.example.test/github.png"},actions:["restore_from_source","upload_replace","search_candidate","trash","dismiss"],attempt_count:0,last_error:null,created_at:Date.now()-7200000,last_attempt_at:null},
 {id:103,kind:"icon_missing",issue_key:"I_demo-4",context:{icon_id:"I_demo-4",filename:"homepage.svg",source_url:null},actions:["upload_replace","search_candidate","trash","dismiss"],attempt_count:1,last_error:"上传替换文件校验失败（示例）",created_at:Date.now()-86400000,last_attempt_at:Date.now()-4000000},
 {id:104,kind:"unknown_file",issue_key:"a2/custom-icon.svg",context:{path:"a2/custom-icon.svg"},actions:["import","delete","dismiss"],attempt_count:0,last_error:null,created_at:Date.now()-3000000,last_attempt_at:null}
];
const pendingKindInfo={
 thumbnail_failed:{title:"缩略图生成失败",icon:"<svg viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.7' stroke-linecap='round' stroke-linejoin='round'><rect x='3' y='3' width='18' height='18' rx='2'/><circle cx='8.5' cy='8.5' r='1.5'/><path d='m21 15-5-5L5 21'/><path d='m17 3 4 4m0-4-4 4'/></svg>",primary:"重新生成"},
 icon_missing:{title:"原文件缺失",icon:"<svg viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.7' stroke-linecap='round' stroke-linejoin='round'><path d='M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z'/><path d='M14 2v6h6M12 11v4m0 3h.01'/></svg>",primary:"修复"},
 unknown_file:{title:"未知文件",icon:"<svg viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.7' stroke-linecap='round' stroke-linejoin='round'><path d='M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z'/><path d='M14 2v6h6M10 13a2 2 0 1 1 3 1.7c-.7.4-1 .8-1 1.3m0 3h.01'/></svg>",primary:"处理"}
};
const pendingOrder=["thumbnail_failed","icon_missing","unknown_file"];
let pendingCurrent=null,pendingCandidateId=null,pendingConfirmAction=null,pendingSearchQuery="",pendingCandidates=[];
const pendingIcon=item=>cards.find(c=>c.dataset.origin==="local"&&demoId(c)===item.context.icon_id);
function pendingName(item){
 const card=pendingIcon(item);
 return card?demoName(card):item.context.path||item.issue_key;
}
pendingItems.filter(item=>item.kind==="icon_missing").forEach(item=>{
 const card=pendingIcon(item);setDemoAsset(card,demoAsset(card),true);
 if(item.context.source_url)card.dataset.demoSourceUrl=item.context.source_url;
});
function pendingTime(ms){return ms?new Date(ms).toLocaleString("zh-CN",{year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hour12:false}):"—";}
function pendingActionNames(item){return Array.isArray(item.actions)?item.actions.filter(action=>action!=="dismiss"):[];}
function pendingCanDismiss(item){return Array.isArray(item.actions)&&item.actions.includes("dismiss");}
function refreshDemoPendingBadge(){
 const count=pendingItems.length,label=count>99?"99+":String(count);
 $s("pending-badge-demo").textContent=label;$s("pending-badge-demo").hidden=count===0;
 $s("pending-menu-count").textContent=count?String(count):"";$s("pending-menu-count").hidden=count===0;
 $s("pending").setAttribute("aria-label",count?"待处理中心，"+count+" 项":"待处理中心");
 document.querySelector('[data-entry="待处理中心"]').setAttribute("aria-label",count?"待处理中心，"+count+" 项":"待处理中心");
}
function pendingNode(tag,cls,textValue){const n=document.createElement(tag);if(cls)n.className=cls;if(textValue!==undefined)n.textContent=textValue;return n;}
function pendingButton(label,fn,cls){const b=pendingNode("button","pending-button"+(cls?" "+cls:""),label);b.type="button";b.addEventListener("click",fn);return b;}
function renderPendingList(){
 pendingList.replaceChildren();const total=pendingItems.length;refreshDemoPendingBadge();
 $s("pending-count").textContent=total+" 项待处理";$s("pending-empty").hidden=total!==0;
 pendingOrder.forEach(kind=>{
  const list=pendingItems.filter(x=>x.kind===kind);if(!list.length)return;
  const group=pendingNode("section","pending-group"),title=pendingNode("h2","pending-group-title",pendingKindInfo[kind].title);
  title.append(pendingNode("small","",list.length+" 项"));group.append(title);
  const rows=pendingNode("div","pending-list");
  list.forEach(item=>{
   const row=pendingNode("article","pending-row");row.dataset.id=String(item.id);
   const glyph=pendingNode("span","pending-kind-icon");glyph.innerHTML=pendingKindInfo[kind].icon;
   const info=pendingNode("div","pending-row-info");info.append(pendingNode("strong","",pendingName(item)));
   const sub=kind==="unknown_file"?"对象目录中的未识别文件":"Icon ID："+(item.context.icon_id||item.issue_key);
   info.append(pendingNode("small","",sub+" · "+pendingTime(item.created_at)));
   if(item.attempt_count)info.append(pendingNode("small","","处理失败 "+item.attempt_count+" 次"));
   if(item.last_error)info.append(pendingNode("small","pending-error",item.last_error));
   const actions=pendingNode("div","pending-row-actions"),available=pendingActionNames(item);
   const primary=pendingButton(pendingKindInfo[kind].primary,()=>{
    if(kind==="thumbnail_failed"&&available.includes("regenerate_thumbnail")){pendingCurrent=item;runPendingAction("regenerate_thumbnail");}
    else openPendingDialog(item,"actions");
   },"primary");
   primary.disabled=available.length===0;actions.append(primary);
   actions.append(pendingButton("详情",()=>openPendingDialog(item,"detail")));
   row.append(glyph,info,actions);rows.append(row);
  });
  group.append(rows);pendingList.append(group);
 });
}
function pendingSummary(item){
 const box=pendingNode("div","pending-dialog-summary");
 box.append(pendingNode("strong","",pendingName(item)));
 box.append(pendingNode("small","",pendingKindInfo[item.kind].title+" · "+(item.kind==="unknown_file"?"文件路径："+item.issue_key:"Icon ID："+(item.context.icon_id||item.issue_key))));
 return box;
}
function pendingDetailRows(item){
 const grid=pendingNode("div","pending-detail-grid");
 [["首次发现",pendingTime(item.created_at)],["最近处理",pendingTime(item.last_attempt_at)],["处理失败次数",String(item.attempt_count)],["错误信息",item.last_error||"暂无"]].forEach(pair=>{
  const line=pendingNode("div","pending-detail-line");line.append(pendingNode("span","",pair[0]),pendingNode("span","",pair[1]));grid.append(line);
 });
 return grid;
}
function pendingFooterButtons(cancelLabel,confirmLabel,fn,danger,enabled=true){
 pendingFooter.replaceChildren();pendingFooter.append(pendingButton(cancelLabel,()=>renderPendingDialog("actions")));
 if(confirmLabel){const confirm=pendingButton(confirmLabel,fn,"primary"+(danger?" danger":""));confirm.disabled=!enabled;pendingFooter.append(confirm);}
}
function openPendingDialog(item,mode){
 pendingCurrent=item;pendingCandidateId=null;pendingSearchQuery="";pendingCandidates=[];
 renderPendingDialog(mode);if(!pendingDialog.open)pendingDialog.showModal();
}
function renderPendingDialog(mode){
 pendingBody.replaceChildren();pendingFooter.replaceChildren();
 $s("pending-dialog-title").textContent=mode==="detail"?"问题详情":mode==="search"?"搜索候选修复":mode==="upload"?"上传替换文件":mode==="confirm"?"确认操作":"处理问题";
 const item=pendingCurrent;if(!item)return;
 pendingBody.append(pendingSummary(item));
 if(mode==="detail"){
  pendingBody.append(pendingDetailRows(item));
  pendingBody.append(pendingNode("p","pending-note",item.last_error?"最近错误："+item.last_error:"当前没有处理失败记录。"));
  const actions=pendingNode("div","pending-action-list");
  actions.append(pendingButton("处理问题",()=>renderPendingDialog("actions")));
  if(pendingCanDismiss(item))actions.append(pendingButton("移除待处理记录",()=>askPendingConfirm("dismiss"),"danger"));
  pendingBody.append(actions);pendingFooter.append(pendingButton("关闭",()=>pendingDialog.close()));return;
 }
 if(mode==="actions"){
  if(item.last_error)pendingBody.append(pendingNode("div","pending-inline-error","上次处理失败："+item.last_error));
  const actions=pendingNode("div","pending-action-list");
  const map={
   regenerate_thumbnail:["重新生成缩略图",()=>runPendingAction("regenerate_thumbnail")],
   restore_from_source:["从原来源恢复",()=>runPendingAction("restore_from_source")],
   upload_replace:["上传替换文件",()=>renderPendingDialog("upload")],
   search_candidate:["搜索候选修复",()=>renderPendingDialog("search")],
   trash:["移入回收站",()=>askPendingConfirm("trash")],
   import:["导入图标仓库",()=>askPendingConfirm("import")],
   delete:["删除未知文件",()=>askPendingConfirm("delete")]
  };
  pendingActionNames(item).forEach(action=>{const spec=map[action];if(spec)actions.append(pendingButton(spec[0],spec[1],action==="delete"||action==="trash"?"danger":""));});
  actions.append(pendingButton("查看详情",()=>renderPendingDialog("detail")));
  if(pendingCanDismiss(item))actions.append(pendingButton("移除待处理记录",()=>askPendingConfirm("dismiss"),"danger"));
  pendingBody.append(actions);pendingFooter.append(pendingButton("关闭",()=>pendingDialog.close()));return;
 }
 if(mode==="search"){
  pendingBody.append(pendingNode("p","pending-note","复用现有 Search 候选。选择可用于修复的候选原图，修复原 Icon Object，不创建新对象。"));
  const form=pendingNode("form","pending-search-row"),input=pendingNode("input");input.type="search";input.required=true;input.setAttribute("aria-label","搜索候选");input.placeholder="名称、域名或关键词";input.value=pendingSearchQuery||pendingName(item).replace(/\.[^.]+$/,"");
  const submit=pendingNode("button","pending-button primary","搜索");submit.type="submit";
  form.append(input,submit);pendingBody.append(form);
  const list=pendingNode("div","icon-grid pending-candidate-list");
  function renderCandidates(){
   list.replaceChildren();
   pendingCandidates.forEach(candidate=>{
    const card=demoCandidateCopy(candidate);card.classList.add("pending-candidate");card.querySelector(".card-actions").remove();
    const button=card.querySelector(".card-body");button.removeAttribute("aria-haspopup");button.setAttribute("aria-label","选择 "+demoName(candidate));button.setAttribute("aria-pressed",String(candidate.dataset.index===pendingCandidateId));
    button.addEventListener("click",()=>{
     pendingCandidateId=candidate.dataset.index;
     list.querySelectorAll(".card-body").forEach(control=>control.setAttribute("aria-pressed",String(control===button)));
     confirm.disabled=false;
    });list.append(card);
   });
   if(pendingSearchQuery&&!pendingCandidates.length)list.append(pendingNode("p","prototype-note","没有可用于修复的候选"));
  }
  form.addEventListener("submit",e=>{
   e.preventDefault();pendingSearchQuery=input.value.trim();pendingCandidateId=null;
   pendingCandidates=pendingSearchQuery?demoSearchMatches({origin:"simple",raw_input:pendingSearchQuery}).filter(card=>card.dataset.origin==="remote"):[];
   renderCandidates();confirm.disabled=true;
  });
  input.addEventListener("input",()=>{pendingSearchQuery="";pendingCandidateId=null;pendingCandidates=[];renderCandidates();confirm.disabled=true;});
  pendingBody.append(list);
  pendingFooterButtons("返回","确认修复",()=>runPendingAction("search_candidate"),false,!!pendingCandidateId);
  const confirm=pendingFooter.lastElementChild;renderCandidates();return;
 }
 if(mode==="upload"){
  pendingBody.append(pendingNode("p","pending-note","上传文件用于替换原图，保留原 Icon ID；上传内容仍需通过现有格式及内容校验。"));
  const fileLabel=pendingNode("label","pending-file-field","选择替换文件"),file=pendingNode("input");file.type="file";file.accept=".svg,.png,.jpg,.jpeg,.webp,.gif,.ico,.avif";
  fileLabel.append(file);pendingBody.append(fileLabel);
  const nameLabel=pendingNode("label","pending-file-field","最终文件名"),nameInput=pendingNode("input");nameInput.type="text";nameInput.value=pendingName(item);nameLabel.append(nameInput);
  const error=pendingNode("p","inline-error");error.hidden=true;error.setAttribute("role","alert");pendingBody.append(nameLabel,error);
  pendingFooterButtons("返回","确认替换",async ()=>{
   const name=nameInput.value.trim(),selected=file.files[0];
   if(!selected)return;
   if(!validDemoName(name)){error.textContent="请输入带受支持扩展名的单一文件名。";error.hidden=false;nameInput.focus();return;}
   if(findDemoName(name,pendingIcon(item))){error.textContent="该文件名已被占用，请修改名称。";error.hidden=false;nameInput.focus();return;}
   confirm.disabled=true;file.disabled=true;nameInput.disabled=true;error.hidden=true;
   const asset=await demoAssetFromFile(selected,name);
   if(!pendingDialog.open||!pendingBody.contains(nameInput))return;
   if(!asset){error.textContent="无法读取替换文件的图标内容，请重新选择。";error.hidden=false;confirm.disabled=false;file.disabled=false;nameInput.disabled=false;return;}
   runPendingAction("upload_replace",{name,asset});
  },false,false);
  const confirm=pendingFooter.lastElementChild;
  file.addEventListener("change",()=>{error.hidden=true;confirm.disabled=!file.files[0];});
  nameInput.addEventListener("input",()=>{error.hidden=true;});return;
 }
 if(mode==="confirm"){
  const copy={trash:"将原 Icon Object 移入回收站。此操作不修复缺失的原图。",import:"验证未知文件后，将其导入为新的 Local Icon Object。",delete:"直接删除未知物理文件。该文件不是正式 Icon Object，不进入回收站。",dismiss:"仅删除待处理记录，不代表问题已解决；下次扫描再次发现时会重新报告。"};
  pendingBody.append(pendingNode("p","pending-note",copy[pendingConfirmAction]||"确认执行该操作？"));
  pendingFooterButtons("取消","确认",()=>finishPendingConfirm(),pendingConfirmAction==="delete"||pendingConfirmAction==="trash");
 }
}
function askPendingConfirm(action){pendingConfirmAction=action;renderPendingDialog("confirm");}
function pendingRemoveItem(message){
 const name=pendingName(pendingCurrent);pendingItems=pendingItems.filter(x=>x.id!==pendingCurrent.id);
 if(pendingDialog.open)pendingDialog.close();renderPendingList();$s("pending-status").textContent=name+"："+message+"（模拟）";
}
function runPendingAction(action,replacement){
 const item=pendingCurrent;
 if(action==="regenerate_thumbnail"){
  if(item.failNext){item.failNext=false;item.attempt_count+=1;item.last_attempt_at=Date.now();item.last_error="缩略图重建失败：示例编码错误";renderPendingList();openPendingDialog(item,"actions");pendingBody.prepend(pendingNode("div","pending-inline-error","本次重新生成失败，问题仍保留；失败信息与次数已更新。"));$s("pending-status").textContent="缩略图重建失败，待处理事项仍保留。";return;}
  pendingRemoveItem("缩略图已重新生成，待处理自动关闭");return;
 }
 const icon=pendingIcon(item);
 if(!icon)return;
 if(action==="restore_from_source"){
  writeDemoIcon(demoName(icon),demoAsset(icon),{target:icon});applyDemoBrowse();
  pendingRemoveItem("已从原来源恢复，保留原 Icon ID");
 }
 if(action==="search_candidate"){
  const candidate=pendingCandidates.find(card=>card.dataset.index===pendingCandidateId);if(!candidate)return;
  writeDemoIcon(demoName(icon),demoAsset(candidate),{target:icon});applyDemoBrowse();
  pendingRemoveItem("候选已修复原图标对象，保留原 Icon ID");
 }
 if(action==="upload_replace"){
  writeDemoIcon(replacement.name,replacement.asset,{target:icon});applyDemoBrowse();
  pendingRemoveItem("替换文件已应用，保留原 Icon ID");
 }
}
function finishPendingConfirm(){
 const action=pendingConfirmAction,item=pendingCurrent;
 if(action==="trash")moveToTrash(pendingIcon(item));
 if(action==="import"){
  const name=item.context.path.split("/").pop();
  if(findDemoName(name)){
   pendingBody.append(pendingNode("p","inline-error","该文件名已被占用，未知文件仍待处理。"));return;
  }
  writeDemoIcon(name,{format:"SVG",bytes:1860});applyDemoBrowse();
 }
 if(action==="import"||action==="delete")demoUnknownFiles.delete(item.context.path);
 const message={trash:"已移入回收站",import:"已导入为新的图标对象",delete:"未知文件已删除",dismiss:"待处理记录已移除，问题不一定解决"};
 pendingRemoveItem(message[action]||"操作完成");
}
$s("pending-dialog-close").addEventListener("click",()=>pendingDialog.close());
$s("pending-back").addEventListener("click",showGallery);
document.getElementById("pending").addEventListener("click",showPendingPage);
refreshDemoPendingBadge();
function showPendingPage(){if(!leaveSettings(()=>showPendingPage()))return;exitDemoSearch();notificationPage.hidden=true;galleryPage.hidden=true;sourcePage.hidden=true;sourceBrowsePage.hidden=true;trashPage.hidden=true;pendingPage.hidden=false;renderPendingList();}



/* 通知记录使用真实字段语义；内容和操作均为本地模拟。 */
const notificationPage=$s("notification-page"),notificationList=$s("notification-list-demo"),notificationDetail=$s("notification-detail-dialog");
const demoNotificationTypes={
 "thumbnail/generate_failed/error":["缩略图","缩略图生成失败"],
 "integrity/icon_missing/error":["完整性检查","原文件缺失"],
 "core/publish_recovery_failed/error":["核心业务","发布恢复失败"]
};
let demoNotificationItems=[
 [8,"thumbnail","generate_failed",{icon_id:"I_a1b2c3d4"},"缩略图生成失败：图像编码异常（示例）",0,0.3],
 [7,"integrity","icon_missing",{filename:"github.png",icon_id:"I_b2c3d4e5",source_url:"https://assets.example.test/github.png"},"正式原图缺失",0,1.5],
 [6,"core","publish_recovery_failed",{job_id:18},"发布恢复过程中发生文件操作异常（示例）",0,2.7],
 [5,"thumbnail","generate_failed",{icon_id:"I_c3d4e5f6"},"图像解码失败（示例）",1,18],
 [4,"integrity","icon_missing",{filename:"homepage.svg",icon_id:"I_d4e5f6a7",source_url:null},"正式原图缺失",1,21],
 [3,"thumbnail","generate_failed",{icon_id:"I_e5f6a7b8"},"缩略图编码失败（示例）",1,42],
 [2,"core","publish_recovery_failed",{job_id:12},"发布恢复失败（示例）",1,76],
 [1,"integrity","icon_missing",{filename:"docker.png",icon_id:"I_f6a7b8c9"},"正式原图缺失",1,96]
].map(([id,category,event_type,context,technical_detail,is_read,hours])=>({id,category,event_type,result_code:"error",context:JSON.stringify(context),technical_detail,is_read,created_at:Date.now()-hours*3600000}));
let nextDemoNotificationId=9,notificationFilter="all",notificationPageNo=1,notificationSelected=null;
const notificationPageSize=4;
function notificationContext(item){try{const value=JSON.parse(item.context);return value&&typeof value==="object"&&!Array.isArray(value)?value:{};}catch(e){return {};}}
function notificationLabels(item){return demoNotificationTypes[[item.category,item.event_type,item.result_code].join("/")]||[item.category,item.event_type];}
function notificationObject(item){const ctx=notificationContext(item);return ctx.filename||ctx.icon_id||(ctx.job_id!==undefined?"发布任务 #"+ctx.job_id:"");}
function notificationTime(ms,full=false){return new Date(ms).toLocaleString("zh-CN",{...(full?{year:"numeric"}:{}),month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",...(full?{second:"2-digit"}:{}),hour12:false});}
function refreshDemoNotificationBadge(){
 const count=demoNotificationItems.filter(x=>x.is_read===0).length,label=count>99?"99+":String(count);
 $s("notification-badge-demo").textContent=label;$s("notification-badge-demo").hidden=count===0;
 $s("notification-menu-count").textContent=label;$s("notification-menu-count").hidden=count===0;
 $s("notifications").setAttribute("aria-label","通知中心，"+count+" 条未读");
 document.querySelector('[data-entry="通知中心"]').setAttribute("aria-label","通知中心，"+count+" 条未读");
 $s("notification-read-all").disabled=count===0;
 document.querySelector('[data-notification-filter="unread"]').textContent="未读 ("+count+")";
}
function setNotificationFilter(value){notificationFilter=value;notificationPageNo=1;renderNotifications();}
function renderNotifications(){
 refreshDemoNotificationBadge();
 const rows=demoNotificationItems.filter(x=>notificationFilter==="all"||x.is_read===0);
 const pages=Math.max(1,Math.ceil(rows.length/notificationPageSize));notificationPageNo=Math.max(1,Math.min(notificationPageNo,pages));
 $s("notification-total").textContent=rows.length+" 条通知";
 document.querySelectorAll("[data-notification-filter]").forEach(x=>x.setAttribute("aria-pressed",String(x.dataset.notificationFilter===notificationFilter)));
 notificationList.replaceChildren();notificationList.hidden=rows.length===0;
 $s("notification-empty").hidden=rows.length!==0;$s("notification-empty-title").textContent=notificationFilter==="unread"?"暂无未读通知":"暂无通知";
 $s("notification-empty-note").textContent=notificationFilter==="unread"?"历史通知仍可在全部列表中查看。":"发生的通知事件将在此显示。";
 $s("notification-show-all").hidden=notificationFilter!=="unread";
 rows.slice((notificationPageNo-1)*notificationPageSize,notificationPageNo*notificationPageSize).forEach(item=>{
  const [category,title]=notificationLabels(item),row=pendingNode("article","notification-row");row.dataset.unread=String(item.is_read===0);
  const dot=pendingNode("span","notification-dot");dot.setAttribute("aria-hidden","true");
  const open=pendingNode("button","notification-open");open.type="button";open.setAttribute("aria-label",title+" "+notificationObject(item)+(item.is_read?"，已读":"，未读")+"，查看详情");
  open.append(pendingNode("strong","",title));const object=notificationObject(item);if(object)open.append(pendingNode("span","",object));
  open.append(pendingNode("small","",category+" · "+notificationTime(item.created_at)));open.addEventListener("click",()=>openNotificationDetail(item));row.append(dot,open);
  if(!item.is_read){const read=makeButton("✓",()=>markDemoNotificationRead(item));read.className="icon-button";read.setAttribute("aria-label","标记已读："+title);read.title="标记已读";row.append(read);}
  const next=makeButton("›",()=>openNotificationDetail(item));next.className="icon-button";next.setAttribute("aria-label","查看通知详情："+title);row.append(next);notificationList.append(row);
 });
 $s("notification-pager-demo").hidden=rows.length===0;$s("notification-page-info").textContent="第 "+notificationPageNo+" / "+pages+" 页";
 $s("notification-prev").disabled=notificationPageNo<=1;$s("notification-next").disabled=notificationPageNo>=pages;
}
function markDemoNotificationRead(item){item.is_read=1;renderNotifications();$s("notification-status").textContent="已标记已读（模拟），历史记录保留。";}
function openNotificationDetail(item){
 notificationSelected=item;const [category,title]=notificationLabels(item),ctx=notificationContext(item),body=$s("notification-detail-body");
 body.replaceChildren(pendingNode("h2","",title),pendingNode("p","prototype-note",category+" · "+notificationTime(item.created_at,true)));
 const fields=pendingNode("div","detail-fields"),entries=[];
 if(notificationObject(item))entries.push(["涉及对象",notificationObject(item)]);
 if(ctx.filename&&ctx.icon_id)entries.push(["Icon ID",ctx.icon_id]);
 if(ctx.source_url)entries.push(["原始资源地址",ctx.source_url]);
 entries.push(["执行结果",item.result_code==="error"?"失败":item.result_code||"—"],["阅读状态",item.is_read?"已读":"未读"]);
 entries.forEach(([k,v])=>{const row=pendingNode("div");row.append(pendingNode("dt","",k),pendingNode("dd","",String(v)));fields.append(row);});
 body.append(fields);
 if(item.technical_detail){const tech=pendingNode("details","technical"),summary=pendingNode("summary","","技术详情"),pre=pendingNode("pre","",item.technical_detail),copyRow=pendingNode("div","notification-copy-row"),status=pendingNode("p","prototype-note");
  const copy=makeButton("复制",()=>copyDemo(item.technical_detail,status));copy.className="small-button";copyRow.append(copy);tech.append(summary,pre,copyRow,status);body.append(tech);}
 $s("notification-read-one").hidden=!!item.is_read;if(!notificationDetail.open)notificationDetail.showModal();
}
function showNotificationPage(){if(!leaveSettings(()=>showNotificationPage()))return;exitDemoSearch();galleryPage.hidden=true;sourcePage.hidden=true;sourceBrowsePage.hidden=true;trashPage.hidden=true;pendingPage.hidden=true;notificationPage.hidden=false;renderNotifications();}
$s("notification-back").addEventListener("click",showGallery);
document.querySelectorAll("[data-notification-filter]").forEach(x=>x.addEventListener("click",()=>setNotificationFilter(x.dataset.notificationFilter)));
$s("notification-prev").addEventListener("click",()=>{notificationPageNo--;renderNotifications();});
$s("notification-next").addEventListener("click",()=>{notificationPageNo++;renderNotifications();});
$s("notification-show-all").addEventListener("click",()=>setNotificationFilter("all"));
$s("notification-read-all").addEventListener("click",()=>{demoNotificationItems.forEach(x=>x.is_read=1);notificationPageNo=1;renderNotifications();$s("notification-status").textContent="全部通知已标记已读（模拟），历史记录保留。";});
$s("notification-read-one").addEventListener("click",()=>{if(notificationSelected)markDemoNotificationRead(notificationSelected);notificationDetail.close();});
refreshDemoNotificationBadge();


/* 第九轮：检查结果为模拟数据，不扫描真实文件、不调用真实 API。 */
const integrityDialog=$s("integrity-dialog"),duplicateDialog=$s("duplicate-dialog"),duplicateConfirm=$s("duplicate-confirm");
let duplicateTarget=null;
function openIntegrityCheck(){
 const body=$s("integrity-body"),footer=$s("integrity-footer");
 body.replaceChildren(pendingNode("p","trash-confirm-text","检查已保存的图标与本地文件是否一致，并发现未关联图标对象的文件。"),pendingNode("p","prototype-note","检查不会自动删除、替换或导入正式文件。"));
 footer.replaceChildren(makeButton("关闭",()=>integrityDialog.close()),makeButton("开始检查",renderIntegrityResult,true));
 integrityDialog.showModal();
}
function scanDemoIntegrity(){
 const createdAt=Date.now();
 const alreadyReported=(kind,key)=>pendingItems.some(item=>item.kind===kind&&item.issue_key===key);
 let missing=0;
 for(const card of cards){
  if(card.dataset.origin!=="local"||card.dataset.state==="trashed"||card.dataset.missing!=="true")continue;
  const id=demoId(card);
  if(alreadyReported("icon_missing",id))continue;
  const sourceUrl=card.dataset.demoSourceUrl||null;
  const context={icon_id:id,filename:demoName(card),source_url:sourceUrl};
  const actions=["upload_replace","search_candidate","trash","dismiss"];
  if(sourceUrl)actions.unshift("restore_from_source");
  pendingItems.push({id:nextDemoPendingId++,kind:"icon_missing",issue_key:id,context,actions,attempt_count:0,created_at:createdAt});
  demoNotificationItems.unshift({id:nextDemoNotificationId++,category:"integrity",event_type:"icon_missing",result_code:"error",context:JSON.stringify(context),is_read:0,created_at:createdAt});
  missing++;
 }
 for(const path of demoUnknownFiles){
  if(alreadyReported("unknown_file",path))continue;
  pendingItems.push({id:nextDemoPendingId++,kind:"unknown_file",issue_key:path,context:{path},actions:["import","delete","dismiss"],attempt_count:0,created_at:createdAt});
 }
 renderPendingList();renderNotifications();
 return {missing,recovered:0,unknownFiles:demoUnknownFiles.size};
}
function renderIntegrityResult(){
 const {missing,recovered,unknownFiles}=scanDemoIntegrity();
 const body=$s("integrity-body"),footer=$s("integrity-footer");
 body.replaceChildren(pendingNode("strong","","检查已完成（模拟）"));
 [["新增原文件缺失待处理",missing],["文件存在状态已恢复",recovered],["发现未知文件",unknownFiles]].forEach(([label,num])=>{const row=pendingNode("div","check-summary-row");row.append(pendingNode("span","",label),pendingNode("strong","",String(num)));body.append(row);});
 body.append(pendingNode("p","prototype-note","新增数量只统计本次建立的待处理事项，已有问题仍可在待处理中心查看。"));
 footer.replaceChildren(makeButton("关闭",()=>integrityDialog.close()),makeButton("前往待处理中心",()=>{integrityDialog.close();showPendingPage();},true));
}
function duplicateDemoSeed(){
 const groups=[{base:"0",hash:"a84c"+"0".repeat(56)+"9f20",copies:[["docker-blue.svg","HD-Icons",false],["docker-original.svg",null,false]]},{base:"1",hash:"6db2"+"0".repeat(56)+"4e81",copies:[["github-duplicate.png",null,true]]}];
 groups.forEach((group,g)=>{
  const base=cards.find(c=>c.dataset.index===group.base);if(!base)return;
  base.dataset.demoHash=group.hash;demoAsset(base).hash=group.hash;
  group.copies.forEach(([name,source,missing],i)=>{
   const c=base.cloneNode(true);c.dataset.index="duplicate-"+g+"-"+i;c.dataset.state="active";
   renameDemoCard(c,name);
   const sn=c.querySelector(".source"),s=demoSources.find(x=>x.name===source);
   sn.textContent=s?.name||"";sn.title=sn.textContent;sn.classList.toggle("is-empty",!s);sn.setAttribute("aria-hidden",String(!s));
   if(s)c.dataset.sourceId=s.id;else delete c.dataset.sourceId;
   setDemoAsset(c,demoAsset(base),missing);c.dataset.demoHash=group.hash;
   cards.push(c);galleryGrid.append(c);
  });
 });
 applyDemoBrowse();
}
function duplicateGroups(){
 const groups=new Map();
 cards.filter(c=>c.dataset.origin==="local"&&c.dataset.state!=="trashed"&&c.dataset.demoHash).forEach(c=>{const key=c.dataset.demoHash;if(!groups.has(key))groups.set(key,[]);groups.get(key).push(c);});
 return [...groups].filter(([,items])=>items.length>=2);
}
function renderDuplicates(){
 const root=$s("duplicate-groups"),groups=duplicateGroups();
 root.replaceChildren();$s("duplicate-count").textContent="发现 "+groups.length+" 组 · "+groups.reduce((n,[,items])=>n+items.length,0)+" 个图标";
 if(!groups.length){const empty=pendingNode("div","pending-empty");empty.append(pendingNode("strong","","未发现重复图标"));root.append(empty);return;}
 groups.forEach(([hash,items],i)=>{
  const group=pendingNode("section","check-group"),head=pendingNode("div","check-group-head"),hashDetail=pendingNode("details");
  hashDetail.append(pendingNode("summary","",hash.slice(0,4)+"…"+hash.slice(-4)),pendingNode("code","",hash));head.append(pendingNode("strong","","重复组 "+(i+1)),pendingNode("span","prototype-note",items.length+" 个"),hashDetail);group.append(head);
  const grid=pendingNode("div","duplicate-grid");
  items.forEach(original=>{
   const card=original.cloneNode(true);card.hidden=false;card.classList.add("duplicate-card");card.querySelector(".local-mark")?.remove();card.querySelector(".card-actions")?.remove();
   const body=card.querySelector(".card-body");body.addEventListener("click",()=>openSheet(original,true));
   const name=demoName(original),asset=demoAsset(original),missing=original.dataset.missing==="true";
   const specs=[asset.format];
   if(missing)specs.push("原文件缺失");
   else{if(demoDimensions(asset))specs.push(demoDimensions(asset));if(Number.isFinite(asset.bytes))specs.push(demoSize(asset.bytes));}
   const spec=pendingNode("div","duplicate-spec",specs.filter(Boolean).join(" · "));
   const actions=pendingNode("div","duplicate-buttons");const view=makeButton("查看详情",()=>openSheet(original,true)),trash=makeButton("移入回收站",()=>{duplicateTarget=original;$s("duplicate-confirm-text").textContent="确定将 "+name+" 移入回收站？";duplicateConfirm.showModal();});trash.className="danger";actions.append(view,trash);card.append(spec,actions);grid.append(card);
  });group.append(grid);root.append(group);
 });
}
function openDuplicateCheck(){renderDuplicates();$s("duplicate-status").textContent="按示例数据库 Hash 分组；不重新验证文件内容。";duplicateDialog.showModal();}
$s("duplicate-refresh").addEventListener("click",()=>{renderDuplicates();$s("duplicate-status").textContent="已重新读取当前模拟检测结果。";});
$s("duplicate-confirm-submit").addEventListener("click",()=>{if(!duplicateTarget)return;const name=duplicateTarget.querySelector(".filename").textContent;duplicateConfirm.close();moveToTrash(duplicateTarget);duplicateTarget=null;renderDuplicates();$s("duplicate-status").textContent=name+" 已模拟移入回收站，重复组已更新。";});
duplicateDemoSeed();


/* 第十轮：普通设置与扩展配置的内存模拟。管理认证留至下一轮。 */
const settingsPage=$s("settings-page"),homepageSettingsPage=$s("homepage-settings-page"),settingsConfirmDialog=$s("settings-confirm-dialog");
let settingsConfirmCallback=null;
function applySettingsTheme(mode){document.documentElement.dataset.theme=mode==="system"?(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"):mode;}
function settingsIsDirty(){return JSON.stringify(demoSettingsDraft)!==JSON.stringify(demoSettings);}
function homepageIsDirty(){return demoAccessEnabled!==demoAccess.enabled||!!$s("homepage-password-demo").value;}
function settingsConfirm(title,lines,confirmLabel,callback){
 $s("settings-confirm-title").textContent=title;const body=$s("settings-confirm-body");body.replaceChildren(...lines.map(s=>pendingNode("p","",s)));
 $s("settings-confirm-submit").textContent=confirmLabel;settingsConfirmCallback=callback;settingsConfirmDialog.showModal();
}
$s("settings-confirm-submit").addEventListener("click",()=>{const cb=settingsConfirmCallback;settingsConfirmCallback=null;settingsConfirmDialog.close();if(cb)cb();});
function leaveSettings(next){
 if(!authSettingsPage.hidden)clearAuthSettingsFields();authSettingsPage.hidden=true;
 const dirty=(!settingsPage.hidden&&settingsIsDirty())||(!homepageSettingsPage.hidden&&homepageIsDirty());
 if(dirty){settingsConfirm("放弃未保存的修改？",["离开后本次尚未保存的设置将丢失。"],"放弃修改",()=>{demoSettingsDraft={...demoSettings};demoAccessEnabled=demoAccess.enabled;$s("homepage-password-demo").value="";applySettingsTheme(demoSettings.theme_mode);settingsPage.hidden=true;homepageSettingsPage.hidden=true;next();});return false;}
 settingsPage.hidden=true;homepageSettingsPage.hidden=true;applySettingsTheme(demoSettings.theme_mode);return true;
}
function hideSettingsOtherPages(){exitDemoSearch();galleryPage.hidden=true;sourcePage.hidden=true;sourceBrowsePage.hidden=true;trashPage.hidden=true;pendingPage.hidden=true;notificationPage.hidden=true;}
function showSettingsPage(){if(!leaveSettings(showSettingsPage))return;hideSettingsOtherPages();settingsPage.hidden=false;demoSettingsDraft={...demoSettings};$s("settings-status").textContent="";refreshDemoAuthState();renderSettingsDraft();}
function validSettingInt(value,min,max){return /^\d+$/.test(String(value))&&Number(value)>=min&&Number(value)<=max;}
function validSettingsUrl(value){return !value.trim()||/^https?:\/\/[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::[0-9]{1,5})?\/?$/.test(value.trim());}
function settingsPreview(){return (validSettingsUrl(demoSettingsDraft.custom_copy_url)&&demoSettingsDraft.custom_copy_url.trim()?demoSettingsDraft.custom_copy_url.trim().replace(/\/$/,""):"https://pir.example.com")+"/I_a1b2c3d4"+(demoSettingsDraft.default_id_link_include_extension?".svg":"");}
function renderSettingsDraft(){
 const d=demoSettingsDraft,dirty=settingsIsDirty(),trashOK=validSettingInt(d.trash_retention_days,1,365),notificationOK=validSettingInt(d.notification_retention_limit,10,100000),urlOK=validSettingsUrl(d.custom_copy_url);
 document.querySelectorAll("[data-settings-theme]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.settingsTheme===d.theme_mode)));
 applySettingsTheme(d.theme_mode);$s("settings-extension").setAttribute("aria-checked",String(d.default_id_link_include_extension));
 $s("settings-url").value=d.custom_copy_url;$s("settings-trash-days").value=d.trash_retention_days;$s("settings-notification-limit").value=d.notification_retention_limit;
 [["settings-url",urlOK],["settings-trash-days",trashOK],["settings-notification-limit",notificationOK]].forEach(([id,ok])=>$s(id).setAttribute("aria-invalid",String(!ok)));
 $s("settings-url-hint").textContent=urlOK?"留空时使用环境变量 CUSTOM_URL 或当前访问地址。":"请输入不含路径、参数或锚点的 HTTP(S) 服务地址。";
 $s("settings-trash-warning").hidden=!(trashOK&&Number(d.trash_retention_days)<demoSettings.trash_retention_days);
 $s("settings-notification-warning").hidden=!(notificationOK&&Number(d.notification_retention_limit)<demoSettings.notification_retention_limit);
 $s("settings-dirty").hidden=!dirty;$s("settings-cancel").disabled=!dirty;$s("settings-save").disabled=!dirty||!trashOK||!notificationOK||!urlOK;
 $s("settings-link-preview").textContent=settingsPreview();$s("settings-copy-preview").disabled=!urlOK;
}
function changeSetting(field,value){demoSettingsDraft[field]=value;$s("settings-status").textContent="";$s("settings-copy-status").textContent="";renderSettingsDraft();}
function saveDemoSettings(){
 demoSettings={...demoSettingsDraft,custom_copy_url:demoSettingsDraft.custom_copy_url.trim().replace(/\/$/,""),trash_retention_days:Number(demoSettingsDraft.trash_retention_days),notification_retention_limit:Number(demoSettingsDraft.notification_retention_limit)};
 demoSettingsDraft={...demoSettings};renderSettingsDraft();$s("settings-status").textContent="设置已保存（模拟）";
 // 仅示例恢复资格重新计算，不模拟后台物理清理。
 trashRows.forEach(item=>{item.expired=Date.now()-item.at>=demoSettings.trash_retention_days*86400000;});
 $s("trash-retention-demo").textContent="保留期限："+demoSettings.trash_retention_days+" 天（示例）";renderTrash();
}
document.querySelectorAll("[data-settings-theme]").forEach(btn=>btn.addEventListener("click",()=>changeSetting("theme_mode",btn.dataset.settingsTheme)));
$s("settings-extension").addEventListener("click",()=>changeSetting("default_id_link_include_extension",!demoSettingsDraft.default_id_link_include_extension));
[["settings-url","custom_copy_url"],["settings-trash-days","trash_retention_days"],["settings-notification-limit","notification_retention_limit"]].forEach(([id,field])=>$s(id).addEventListener("input",()=>{const val=$s(id).value;changeSetting(field,field==="custom_copy_url"||val===""?val:Number(val));}));
$s("settings-copy-preview").addEventListener("click",()=>copyDemo(settingsPreview(),$s("settings-copy-status")));
$s("settings-cancel").addEventListener("click",()=>{demoSettingsDraft={...demoSettings};renderSettingsDraft();$s("settings-status").textContent="已撤销未保存的修改";});
$s("settings-demo-form").addEventListener("submit",e=>{e.preventDefault();if($s("settings-save").disabled)return;const lines=[];if(Number(demoSettingsDraft.trash_retention_days)<demoSettings.trash_retention_days)lines.push("回收站保留期限将由 "+demoSettings.trash_retention_days+" 天缩短为 "+demoSettingsDraft.trash_retention_days+" 天，已有图标可能提前失去恢复资格并被清理。");if(Number(demoSettingsDraft.notification_retention_limit)<demoSettings.notification_retention_limit)lines.push("通知保留上限将由 "+demoSettings.notification_retention_limit+" 条降低至 "+demoSettingsDraft.notification_retention_limit+" 条，后续写入通知时可能清理超额历史。");if(lines.length)settingsConfirm("确认修改保留规则",lines,"确认保存",saveDemoSettings);else saveDemoSettings();});
$s("settings-back").addEventListener("click",showGallery);
$s("settings-auth").addEventListener("click",showAuthSettings);
function showHomepageSettings(){if(!leaveSettings(showHomepageSettings))return;hideSettingsOtherPages();homepageSettingsPage.hidden=false;demoAccessEnabled=demoAccess.enabled;$s("homepage-password-demo").value="";$s("homepage-access-status").textContent="";renderHomepageSettings();}
function renderHomepageSettings(){
 const password=$s("homepage-password-demo"),invalid=demoAccessEnabled&&!demoAccess.has_password&&!password.value;
 $s("homepage-access-enabled").setAttribute("aria-checked",String(demoAccessEnabled));$s("homepage-password-state").textContent=demoAccess.has_password?"已设置":"未设置";password.placeholder=demoAccess.has_password?"留空表示不修改":"请输入示例密码";$s("homepage-password-warning").hidden=!invalid;
 $s("homepage-clear-password").disabled=!demoAccess.has_password;$s("homepage-access-save").disabled=invalid||!homepageIsDirty();
}
$s("settings-homepage").addEventListener("click",showHomepageSettings);$s("homepage-settings-back").addEventListener("click",showSettingsPage);
$s("homepage-access-enabled").addEventListener("click",()=>{demoAccessEnabled=!demoAccessEnabled;$s("homepage-access-status").textContent="";renderHomepageSettings();});
$s("homepage-password-demo").addEventListener("input",()=>{$s("homepage-access-status").textContent="";renderHomepageSettings();});
$s("homepage-access-form").addEventListener("submit",e=>{e.preventDefault();if($s("homepage-access-save").disabled)return;demoAccess={enabled:demoAccessEnabled,has_password:demoAccess.has_password||!!$s("homepage-password-demo").value};$s("homepage-password-demo").value="";renderHomepageSettings();$s("homepage-access-status").textContent="扩展访问配置已保存（模拟）";});
$s("homepage-clear-password").addEventListener("click",()=>settingsConfirm("清除扩展专用密码",["清除密码时同时停用扩展访问；原有扩展将无法调用专用 API。"],"确认清除",()=>{demoAccess={enabled:false,has_password:false};demoAccessEnabled=false;$s("homepage-password-demo").value="";renderHomepageSettings();$s("homepage-access-status").textContent="已停用扩展并清除密码（模拟）";}));
matchMedia("(prefers-color-scheme: dark)").addEventListener("change",()=>{applySettingsTheme(!settingsPage.hidden?demoSettingsDraft.theme_mode:demoSettings.theme_mode);});
applySettingsTheme(demoSettings.theme_mode);


/* 第十一轮认证演示：只使用内存中的示例凭据，不构成真实安全边界。 */
const authScreen=$s("auth-screen"),authSettingsPage=$s("auth-settings-page");
let demoManagementPassword="demo1234",demoAuthMode="login",demoAuthAction="change",demoAuthReturn=()=>showGallery();
function authError(id,message){const node=$s(id);node.textContent=message||"";node.hidden=!message;}
function refreshDemoAuthState(){
 const enabled=!!demoManagementPassword;
 $s("settings-auth-state").textContent=enabled?"已启用（示例）":"未启用（示例）";
 $s("auth-logout").hidden=!enabled;
}
function clearAuthSettingsFields(){
 ["auth-current-password","auth-new-password","auth-repeat-password"].forEach(id=>$s(id).value="");
 authError("auth-settings-error","");$s("auth-settings-status").textContent="";
}
function clearDemoLoginFields(){
 ["auth-login-password","auth-login-confirm"].forEach(id=>{$s(id).value="";$s(id).type="password";});
 $s("auth-password-visible").setAttribute("aria-pressed","false");$s("auth-password-visible").setAttribute("aria-label","显示密码");authError("auth-login-error","");
}
function enterDemoAuth(mode,returnTo=()=>showGallery()){
 exitDemoSearch();document.querySelectorAll("dialog[open]").forEach(d=>d.close());
 clearAuthSettingsFields();clearDemoLoginFields();demoAuthMode=mode;demoAuthReturn=returnTo;
 document.querySelectorAll("main").forEach(m=>m.hidden=true);document.querySelector("header.topbar").hidden=true;
 applySettingsTheme(demoSettings.theme_mode);authScreen.hidden=false;
 $s("auth-login-panel").hidden=mode==="failure";$s("auth-failure-panel").hidden=mode!=="failure";
 const setup=mode==="setup";$s("auth-screen-title").textContent=setup?"设置访问密码":"登录";$s("auth-screen-note").textContent=setup?"为管理页面设置访问密码。也可以跳过，稍后在系统设置中启用。":mode==="expired"?"登录会话已失效，请重新登录。":"";$s("auth-screen-note").hidden=!$s("auth-screen-note").textContent;
 $s("auth-password-label").textContent=setup?"访问密码":"密码";$s("auth-login-password").placeholder=setup?"至少 8 个字符":"请输入示例密码";$s("auth-login-confirm-field").hidden=!setup;$s("auth-skip-area").hidden=!setup;$s("auth-login-submit").textContent=setup?"设置并进入":"登录";
 if(mode!=="failure")$s("auth-login-password").focus();
}
function finishDemoAuth(){
 clearDemoLoginFields();authScreen.hidden=true;document.querySelector("header.topbar").hidden=false;refreshDemoAuthState();const next=demoAuthReturn;demoAuthReturn=()=>showGallery();next();
}
function demoLogout(){if(!leaveSettings(demoLogout))return;enterDemoAuth("login");}
function showAuthSettings(){
 if(!leaveSettings(showAuthSettings))return;hideSettingsOtherPages();authSettingsPage.hidden=false;demoAuthAction="change";clearAuthSettingsFields();renderAuthSettings();
}
function renderAuthSettings(){
 const enabled=!!demoManagementPassword,clear=enabled&&demoAuthAction==="clear";
 refreshDemoAuthState();$s("auth-enabled-state").textContent=enabled?"已启用":"未启用";$s("auth-action-tabs").hidden=!enabled;
 document.querySelectorAll("[data-auth-action]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.authAction===demoAuthAction)));
 $s("auth-current-field").hidden=!enabled;$s("auth-new-field").hidden=clear;$s("auth-repeat-field").hidden=clear;
 $s("auth-new-label").textContent=enabled?"新密码":"访问密码";
 $s("auth-settings-note").textContent=clear?"清除密码后，管理页面将恢复为无密码访问。":enabled?"修改成功后，所有管理会话均会失效，需要重新登录。":"设置密码后，访问管理页面将需要认证。";
 const submit=$s("auth-settings-submit");submit.textContent=clear?"清除密码":enabled?"保存新密码":"设置密码";submit.className=(clear?"danger":"primary")+" small-button";
}
document.querySelectorAll("[data-auth-action]").forEach(b=>b.addEventListener("click",()=>{demoAuthAction=b.dataset.authAction;clearAuthSettingsFields();renderAuthSettings();}));
["auth-current-password","auth-new-password","auth-repeat-password"].forEach(id=>$s(id).addEventListener("input",()=>authError("auth-settings-error","")));
$s("auth-settings-back").addEventListener("click",showSettingsPage);
$s("auth-settings-form").addEventListener("submit",e=>{
 e.preventDefault();const enabled=!!demoManagementPassword,cur=$s("auth-current-password").value,pw=$s("auth-new-password").value,repeat=$s("auth-repeat-password").value;
 if(enabled&&cur!==demoManagementPassword){authError("auth-settings-error","当前密码错误。");return;}
 if(enabled&&demoAuthAction==="clear"){
  settingsConfirm("确认清除访问密码？",["能够访问管理地址的人此后无需登录即可操作仓库。已有图标、设置及扩展密码不会被删除。"],"确认清除",()=>{demoManagementPassword="";demoAuthAction="change";clearAuthSettingsFields();renderAuthSettings();$s("auth-settings-status").textContent="已清除密码，恢复无密码访问（模拟）";});return;
 }
 if(Array.from(pw).length<8){authError("auth-settings-error","新密码至少需要 8 个字符。");return;}
 if(pw!==repeat){authError("auth-settings-error","两次输入的密码不一致。");return;}
 demoManagementPassword=pw;clearAuthSettingsFields();refreshDemoAuthState();
 if(enabled){enterDemoAuth("expired",showAuthSettings);}else{renderAuthSettings();$s("auth-settings-status").textContent="密码已设置并建立新会话（模拟）";}
});
$s("auth-password-visible").addEventListener("click",()=>{const show=$s("auth-login-password").type==="password";["auth-login-password","auth-login-confirm"].forEach(id=>$s(id).type=show?"text":"password");$s("auth-password-visible").setAttribute("aria-pressed",String(show));$s("auth-password-visible").setAttribute("aria-label",show?"隐藏密码":"显示密码");});
["auth-login-password","auth-login-confirm"].forEach(id=>$s(id).addEventListener("input",()=>authError("auth-login-error","")));
$s("auth-login-form").addEventListener("submit",e=>{
 e.preventDefault();const pw=$s("auth-login-password").value;
 if(demoAuthMode==="setup"){
  if(Array.from(pw).length<8){authError("auth-login-error","密码至少需要 8 个字符。");return;}
  if(pw!==$s("auth-login-confirm").value){authError("auth-login-error","两次输入的密码不一致。");return;}
  demoManagementPassword=pw;finishDemoAuth();return;
 }
 if(!pw){authError("auth-login-error","密码不能为空。");return;}
 if(pw!==demoManagementPassword){authError("auth-login-error","密码错误，请重新输入。");return;}
 finishDemoAuth();
});
$s("auth-skip").addEventListener("click",()=>{demoManagementPassword="";finishDemoAuth();});
function demoFirstStart(){demoManagementPassword="";enterDemoAuth("setup");}
function demoExpired(returnTo=()=>showGallery()){if(!demoManagementPassword)demoManagementPassword="demo1234";enterDemoAuth("expired",returnTo);}
function demoCoreFailure(returnTo=()=>showGallery()){enterDemoAuth("failure",returnTo);}
$s("auth-reload").addEventListener("click",()=>{if(demoManagementPassword)enterDemoAuth("login",demoAuthReturn);else finishDemoAuth();});
$s("auth-demo-setup").addEventListener("click",demoFirstStart);
$s("auth-demo-login").addEventListener("click",()=>{demoManagementPassword="demo1234";enterDemoAuth("login");});
$s("auth-demo-expired").addEventListener("click",()=>demoExpired());
$s("auth-demo-failure").addEventListener("click",()=>demoCoreFailure());
$s("auth-demo-rate-limit").addEventListener("click",()=>{enterDemoAuth("login");authError("auth-login-error","登录请求过于频繁（模拟服务端返回 login_rate_limited）。");});
$s("auth-settings-demo-setup").addEventListener("click",demoFirstStart);
$s("auth-settings-demo-expired").addEventListener("click",()=>demoExpired(showAuthSettings));
$s("auth-settings-demo-failure").addEventListener("click",()=>demoCoreFailure(showAuthSettings));
refreshDemoAuthState();

function openSheet(card,showDetail=false){
  current=card; if(!sheet.open)trigger=document.activeElement;
  const remote=card.dataset.origin==="remote",trash=card.dataset.origin==="trash";
  sheet.dataset.origin=card.dataset.origin;
  sheet.querySelectorAll(".sheet-actions [data-action]").forEach(b=>{b.hidden=trash?!["restore","detail","permanent-delete"].includes(b.dataset.action):remote?!["save","detail"].includes(b.dataset.action):["save","restore","permanent-delete"].includes(b.dataset.action);b.disabled=trash&&b.dataset.action==="restore"&&card.dataset.expired==="true";});
  document.querySelector("#sheet-name").textContent=card.querySelector(".filename").textContent;
  const source=document.querySelector("#sheet-source");source.textContent=card.querySelector(".source").textContent;source.hidden=!source.textContent;
  renderDetails(card);
  detail.hidden=!showDetail; sheet.querySelector(".sheet-actions").hidden=showDetail; feedback.textContent=trash&&card.dataset.expired==="true"?"已超过保留期，等待系统清理。":"";
  if(!sheet.open)sheet.showModal();
}
function action(card,type){
  if(type==="more"){openSheet(card);return;}
  if(type==="detail"){if(!sheet.open)openSheet(card,true);else showDetails();return;}
  if(card.dataset.origin==="trash"){const item=getTrashRow(card);if(type==="restore"&&item&&!item.expired){if(trashMissing(item))openTrashConfirm("restore",item);else restoreTrash(item);}else if(type==="permanent-delete"&&item)openTrashConfirm("delete",item);return;}
  if(type==="trash"){moveToTrash(card);return;}
  if(type==="save"){openEdit(card,"save");return;}
  if(type==="rename"){openEdit(card,"rename");return;}
  if(card.dataset.origin==="remote")return;
  const name=card.querySelector(".filename").textContent;
  if(["copy","download"].includes(type)&&card.dataset.missing==="true"){openSheet(card,true);feedback.textContent="原文件缺失，请前往待处理中心修复。";return;}
  if(type==="copy"){
    const url=demoLink(card);
    if(navigator.clipboard&&window.isSecureContext){
      navigator.clipboard.writeText(url).then(()=>{feedback.textContent="已复制模拟链接";}).catch(()=>{feedback.textContent=url;});
    }else{feedback.textContent=url;}
    if(!sheet.open){openSheet(card);feedback.textContent="模拟链接："+url;}
  }else if(type==="download"){
    const svg=card.querySelector(".icon-preview svg");
    const clone=svg.cloneNode(true);
    clone.setAttribute("xmlns","http://www.w3.org/2000/svg");
    const url=URL.createObjectURL(new Blob([clone.outerHTML],{type:"image/svg+xml"}));
    const a=document.createElement("a");a.href=url;a.download=name.replace(/\.[^.]+$/,"")+".demo.svg";a.click();URL.revokeObjectURL(url);
    if(sheet.open)feedback.textContent="下载的是原型示例 SVG，不是真实原图。";
  }else{feedback.textContent="原型仅展示操作入口，不执行真实数据修改。";}
}
cards.forEach(bindDemoCard);
sheet.querySelectorAll("[data-action]").forEach(b=>b.addEventListener("click",()=>action(current,b.dataset.action)));
applyDemoBrowse();
document.querySelector("#close").addEventListener("click",()=>sheet.close());
sheet.addEventListener("click",e=>{if(e.target===sheet){const r=sheet.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)sheet.close();}});
sheet.addEventListener("close",()=>{if(trigger&&trigger.isConnected)trigger.focus({preventScroll:true});});
</script>
</body>
</html>
```

### 5.7 图标详情、保存、重命名与上传【已认可方向】

依据正式 PRD 的 Filename、Hash、真实内容校验、Rename、Local Upload、URL Import、Candidate Materialization 和 Candidate 选择与正式保存，以及 [v0.35 详情按需获取](../../PRD2.0/决策记录/Personal_Icon_Repository_2.0_决策记录_v0.35.md)、[v0.36 候选生命周期](../../PRD2.0/决策记录/Personal_Icon_Repository_2.0_决策记录_v0.36.md)、[V1.03 Rename](../../PRD2.0/决策记录/决策记录_V1.03.md)。不新建独立页面，共用弹层及文件名输入、反馈组件。

![图标操作视觉参考](PIR_Web_UI_原型/操作预览.svg)

#### 5.7.1 详情

本地与远程复用预览和规格区域。完整名称、实际 Source.name、真实格式、尺寸、文件大小及可取得的其他信息按需显示，不为缺失字段造值或大量留空。仅正式本地图标展示 Icon ID 和稳定链接（可复制）；实际资源 URL 按已允许公开的数据展示，禁止泄露内部 locator。远程候选提供保存入口，本地提供重命名与复制链接；低频动作仍由卡片操作菜单提供。原型数据仅示例，真实规格投影与接口接入待核实。

#### 5.7.2 保存、冲突与重命名

远程候选点击保存后打开简洁弹层：缩略图、来源、可编辑的完整建议文件名、取消/保存。普通保存不显示覆盖选项。后端预检可辅助提示，但最终冲突以数据库校验为准；同名冲突时展示错误及明确覆盖选择，修改名称重置原覆盖确认，覆盖按钮改为“确认覆盖”，说明替换内容但保留原 Icon ID 和稳定链接。不得默认覆盖或依据 Hash 自动合并。重命名共用文件名组件，不提供覆盖其他资产的选项。

#### 5.7.3 保存成功

核对当前 materialize.save_candidate：成功即 close_group(group_id)，清理临时候选。用户认可依照现有规则结束搜索选择流程、返回仓库，并展示成功结果及复制稳定链接入口。不得继续展示可操作的失效候选，不擅自改变候选生命周期；先前原地转换建议不采用。连续保存多个候选如需改变业务规则另议。失败时保留可用输入，候选过期提示重新搜索。

#### 5.7.4 上传

共用上传弹层，以本地上传 / 链接导入切换。本地支持文件多选、拖放、待上传列表、移除和清空；显示真实文件名、大小。已有接口批内重名或校验失败整批拒绝，列出具体问题；与已有图标冲突须明确确认后才可覆盖，不新增逐文件改名、细粒度覆盖或上传管理中心。文件选择、校验预览和同名确认期间可以取消。正式发布请求发出后，显示处理中并禁用取消和重复提交，收到结果后更新界面。批量发布过程不能承诺未定义的全批事务原子性。URL Import 输入实际原图 URL 与最终文件名，保留现有原文件名/网站名称建议 API；普通网站地址使用 Search，实际下载和内容校验由后端负责。无来源的归类延后处理。

#### 5.7.5 原型与接入缺口

原型支持详情、保存与重命名弹层、模拟同名冲突，以及保存后返回仓库并展示成功结果。文件列表显示名称和大小。校验成功后，图标详情使用已识别的格式、大小及已解码的位图尺寸。取消或变更选择会使当前校验结果失效。无法读取内容时保留文件列表和错误提示，由用户调整后重试。原型校验用于演示交互，正式校验复用后端上传入口。链接导入使用模拟数据，未提供的规格留空。保存、重命名、上传及导入会更新本次会话的图标对象；同名覆盖保留原 Icon ID。网站名称建议只演示入口，原型不发送网络请求。原型的模拟规则不是业务校验实现。现有上传 API 与候选保存核心已存在；管理端独立候选保存、按需详情及真实来源数据投影仍需补齐，上传参数与现有接口契约须核对。不在本次 UI 讨论中施工。

## 6. 三端页面及组件范围

本轮设计覆盖 Web 管理端。以下是待设计范围，不代表新增页面路由或功能：

| 区域 | 设计内容 |
|---|---|
| 全局 | 导航、主题、公共布局、基础组件 |
| 图标主页面 | 默认网格、搜索、筛选、候选结果、分页 |
| 图标操作 | 预览详情、快捷操作、更多菜单、上传、重命名 |
| 来源管理 | 来源列表、添加与编辑、目录选择、来源浏览 |
| 回收站 | 浏览、恢复、删除等现有操作 |
| 待处理中心 | 问题列表、修复入口、候选选择 |
| 通知中心 | 未读、历史、详情及分页 |
| 设置中心 | 普通设置、访问认证、扩展访问等既有功能 |
| 手动重复检测 | 按已登记方案设计，不借机实现新业务 |
| 登录与首次初始化 | 登录、初始化、密码设置等 |

所有区域应考虑正常、加载、空、失败、禁用及必要的确认状态。哪些使用独立页面、弹窗、底部操作面板或其他布局，逐项讨论。

### 6.1 来源管理与来源浏览【已认可方向】

依据 [v0.29 Git Source](../../PRD2.0/决策记录/Personal_Icon_Repository_2.0_决策记录_v0.29.md)、[V1.11 Browse](../../PRD2.0/决策记录/决策记录_V1.11.md)、[V1.12 Resolver](../../PRD2.0/决策记录/决策记录_V1.12.md)、[V1.14 来源身份](../../PRD2.0/决策记录/决策记录_V1.14.md) 及现有 Source API/Provider。

![来源管理及配置视觉参考](PIR_Web_UI_原型/来源管理预览.svg)

- 统一紧凑列表；每项显示名称、类型、内置属性、必要配置摘要及适用的启停/更多操作。Upload 作为系统内置来源显示，拥有固定 Source ID，不提供 Provider 配置、Browse、启停或删除操作。远端来源按现有规则显示启停与更多操作。宽屏展示地址和可浏览来源的独立浏览按钮；窄屏地址收纳至编辑表单，浏览入口收纳至更多菜单；宽屏只显示独立浏览按钮，更多菜单不重复提供同一入口。启停不影响已保存资产。
- 添加入口只提供 Git 仓库和 URL 解析器。内置 API 不开放用户任意添加或通用接口配置。所有来源的显示名称均可编辑，名称不参与 Source Identity 匹配。重新添加时，PIR 按规范化 identity_key 查找来源身份；相同来源恢复原 Source ID 和原名称，再建立运行配置，不生成重复身份。
- Git 添加：公开 HTTPS 仓库地址 → 读取仓库信息、自动默认分支、根目录一级子目录 → 形成规范化 Git identity_key（repository_url + branch/ref）并查询 Source Registry → 若身份已存在则恢复原 Source ID 和原名称，否则创建新身份 → 用户选择搜索目录并完成配置。未读取成功不得创建/恢复运行配置。目录列表仅一级，不创建复杂目录树；按现有 Provider 行为，空选择只搜索仓库根目录文件，并明确提示。编辑复用表单，仓库地址、分支只读，名称和搜索目录可修改。
- Resolver 添加/编辑：名称、输入方式（域名/完整 URL）、HTTP(S) 地址模板（对应 `{domain}` / `{url}`）、响应方式（直接返回图标/重定向）。规范化端点用于 Resolver Source Identity 匹配；更换为不同端点不得静默复用旧 Source ID。仅展示已定义字段，不增加 JSON、任意请求头、脚本或认证配置。API 来源编辑只需名称，启停在列表处理。
- 来源浏览从当前有有效 Provider Configuration 且 enabled 的管理列表进入，按后端实际 browsable 能力显示入口（当前 Git，三个 API 及 Resolver 不显示）。已移除配置的来源身份不再 Browse，但其历史图标仍保留来源名称并可在本地 Source ID 筛选中使用。复用现有网格、远程候选卡片、详情及保存弹层；显示来源名称、配置搜索范围、已展示数量及加载更多，返回列表。保存成功沿用 5.7 的候选组结束及返回仓库方向。不重新建立下载、验证或保存管线；不全量下载原图。
- 不展示同步时间、同步进度、远程版本或已同步图标数。Source 不是图标所有权或镜像。

原型从主页面管理菜单 → 来源管理进入，可进行模拟添加、编辑名称与配置、启停、浏览及分批展示；当前删除按钮仍是旧版禁用占位，尚未演示“移除运行配置但保留 Source Identity”的新规则；Upload 内置来源行也待补入原型。Git 仓库信息、目录、来源清单及浏览结果均为示例，不代表实际内置来源清单或网络读取结果。来源名称通过示例 ID 更新卡片显示。实际 Browse API 目前只返回 Raw Result，尚未完整接入候选物化、缩略图及保存流程；正式实施须核对并补齐，不据原型发明接口。SVG 为布局参考，非浏览器截图。

### 6.2 回收站【已认可方向】

依据 [正式 PRD](../../PRD2.0/Personal_Icon_Repository_2.0_PRD_v0.5_正式实现基线.md) 的 Trash / Restore 生命周期、Permanent Delete、Stable Icon URL，[Phase R 复查报告](Phase_R_Management_UI_复查与补齐方案报告.md) R-009 与现有 trash.py、icons API。

![回收站与危险操作确认视觉参考](PIR_Web_UI_原型/回收站预览.svg)

- 从管理菜单进入回收站页面，复用主页面图标网格。顶部为返回、回收站标题、清空入口；显示真实图标总数与当前系统保留期限，不单独增加设置。空状态禁用清空操作。需要分页时复用已有本地列表分页，不增加专属搜索或批量选择系统。
- 卡片保留缩略图、文件名、Source.name，增加移入时间和保留状态；缺失文件显示明确状态及占位预览。回收站页面不必重复标记所有对象均已移入回收站。卡片在悬停前后外框和网格位置不变，允许回收站卡片为额外信息预留固定高度。
- 电脑悬停/键盘聚焦为恢复、永久删除、更多；触屏单击复用操作面板，显示恢复、查看详情、永久删除。详情复用已有预览与规格，增加移入时间、保留状态及文件状态，不提供复制稳定链接、重命名等日常操作。trashed 状态 Stable Icon URL 不提供正常图标（404）。
- 恢复正常图标不增加二次确认；原文件缺失则说明恢复对象不会恢复文件，确认后仅恢复对象。若下一次完整性检查仍发现缺失，按原 Icon ID 报告到待处理中心，由用户选择现有修复动作。恢复保留 Icon ID 和原引用。永久删除与清空共用危险操作确认弹层，明确不可撤销，清空范围为全部回收站（包括未到期、非当前页对象）。
- 保留期以 trashed_at + 当前 trash_retention_days 动态判断，以后端资格为准。到期表示恢复资格结束，不等于物理删除完成；到期卡片仍在列表时禁用恢复，提示等待清理，不伪造后台任务进度。永久删除成功后刷新移除对象；失败则按实际状态展示。清空响应使用 deleted / failed 数量，部分失败不得显示“全部清空成功”。
- 不增加删除历史、回收站专属状态或独立修复系统。统一操作确认及结果反馈组件，手机使用底部弹层，不改变原网格位置。

**已核实的实现缺口：** 当前 trash.restore_icon 仅验证 status=trashed，未校验当前保留期，与 PRD 恢复资格结束的定义不一致；实施时补齐后端权威校验及相应测试，不能仅依赖前端禁用。当前 clear_trash 返回 deleted/failed，正式 UI 按实际响应刷新，而不是假定全部成功。无需修改数据模型或提前施工。

原型从管理菜单进入回收站，可体验移入回收站、恢复、缺失文件提示、永久删除与清空确认，种子数据和 30 天保留期均为模拟；示例到期由固定标记展示，不模拟真实自动清理或部分删除失败。视觉 SVG 为布局参考，非浏览器实测截图。

### 6.3 待处理中心【已认可方向】

依据 [正式 PRD 的 Pending Center](../../PRD2.0/Personal_Icon_Repository_2.0_PRD_v0.5_正式实现基线.md)、H-004～H-012 实现任务及现有 `api/pending.py`、`repair.py`、`integrity.py`、`thumbnails.py`。

![待处理中心与处理面板视觉参考](PIR_Web_UI_原型/待处理中心预览.svg)

- 待处理中心是当前未解决问题列表，不是通知历史。由顶部待处理入口和管理菜单进入；保留全局工具栏及现有视觉体系。主区域使用紧凑分组列表，不复用图标网格：按 `thumbnail_failed`、`icon_missing`、`unknown_file` 分组，只展示当前有记录的组；每组显示条数。
- 每条记录展示问题对象名称/路径、首次发现时间、必要的 Icon ID、处理失败次数及简短错误信息。未知文件展示真实相对路径；图标类问题展示文件名及 Icon ID。缩略图失败的当前 context 只有 icon_id，缺少文件名投影；应由读取层从现有 icon/source 数据派生展示字段，不新增 pending_issue 持久化字段，也不把 URL 当成用户自定义 Source.name。
- 每条记录提供类型对应的主要操作及详情入口。动作严格按后端返回的 `actions` 渲染，不能前端硬编码成通用 Retry / Ignore。详情展示首次发现、最近处理、失败次数和最近错误；手动移除放在详情/次级操作，不与正常修复并列突出。
- `thumbnail_failed`：仅“重新生成缩略图”。成功后自动关闭 Pending；失败则保留记录、更新失败次数和错误。原图本身仍可用，不提供重新上传、搜索、Trash 等无关操作。
- `icon_missing`：按后端实际允许动作展示“从原来源恢复”（仅 context.source_url 非空时）、“上传替换文件”、“搜索候选修复”、“移入回收站”。前三种修复原 Icon Object，保留原 Icon ID；移入 Trash 成功后关闭 Pending。上传复用现有文件校验与 Local Publish，Search 复用主页面候选卡片与 Candidate ID，不另造搜索器或候选 UI。
- Search 修复仅允许后端确认具备可用临时原图的 Candidate。当前 `materialize.py` 的 Local Candidate 复用正式文件，`temp_original=None`；但 `repair_from_candidate()` 要求 `asset.temp_original` 存在，因此 Local Candidate 当前不能直接用于修复。未补齐后端适配前，UI 不应把这类候选显示为可选；不得用再次 Remote Fetch 规避 Candidate Temporary Original 规则。
- `unknown_file`：仅“导入为新的 Local Icon Object”或“删除未知文件”。导入沿用现有格式/内容校验与同名冲突反馈；删除是直接删除未知物理文件，不经过 Trash。该类型只进入 Pending，不产生 Notification。
- 手动移除只删除 Pending 记录，不代表问题已解决或永久忽略；后续 Scanner 再次发现时仍会重新报告。处理成功后从列表移除；失败时记录保留并刷新当前列表与数量。确认操作仅用于删除未知文件、移入 Trash、手动移除等不可逆/易误解操作；常规重新生成与可恢复动作不额外增加确认。
- 搜索候选、上传替换、结果反馈及确认弹层复用既有 UI 组件。手机端使用底部操作面板，列表保持单列；平板与电脑使用同一分组列表与紧凑行布局，不引入额外仪表盘、批量处理或历史页。
- 待处理与 Notification 保持职责分离：Pending 显示当前问题；Notification 显示已发生事件。角标按当前 Pending 条目数刷新，不引入未读/已读状态。

**已核实的实现缺口（仅记录，不在本轮施工）：**

1. 当前 `static/js/pending.js` 仍使用旧的 `remote_deleted / identity / conflict` UI 类型，必须按新 API 契约重做，不能在旧界面上继续叠加。
2. `pending_issue` 的 created_at / last_attempt_at 以 Unix 毫秒存储；旧前端 `timeText()` 却乘以 1000，时间显示会错误，改造时按毫秒直接格式化。
3. `repair._record_failure()` 调用 `pending.record_failure()` 时未保留原 context，而 `pending.record_failure` 的冲突更新会把 context 覆盖为 excluded.context；对 icon_missing 可能丢失 filename / source_url，导致失败后原来源恢复动作消失。实现时必须保留已有 context，不能仅靠 UI 兜底。
4. 缩略图失败的 Pending context 当前只含 icon_id；列表若要展示文件名，应由查询层从 icon 表派生，不把展示字段写入 pending_issue。
5. Local Candidate 修复的临时原图契约尚未闭合，需在实施阶段先决定后端如何安全复用本地正式文件；UI 不自行暴露当前不可执行的候选。

原型可从顶部待处理入口或管理菜单进入，体验三类分组、详情、类型对应动作、候选选择、上传替换、失败保留与手动移除。候选修复复用搜索数据和图标卡片，只允许选择有模拟临时原图的远程候选。上传替换提交可编辑的最终文件名。文件内容无法读取或文件名冲突时保留当前输入与待处理记录，替换成功才恢复原对象的可用状态。修复更新原对象，移入回收站和导入也会反映在共享对象列表中。种子数据、候选与文件处理均为本地模拟，不连接真实 API；视觉 SVG 为布局参考，非浏览器实测截图。

### 6.4 通知中心【已认可方向】

依据[正式 PRD Notification Center](../../PRD2.0/Personal_Icon_Repository_2.0_PRD_v0.5_正式实现基线.md)、I-001～I-005、R-011，以及当前 `notifications.py`、`api/notifications.py`。

![通知列表、详情及角标视觉参考](PIR_Web_UI_原型/通知中心预览.svg)

- 通知中心仅负责历史事件快照，不维持当前问题状态。独立页面统一承载全部与未读通知，从全局通知按钮或管理菜单进入；不保留两套气泡/设置历史列表。复用紧凑列表、详情弹层及反馈组件；窄屏沿用单列与底部弹层。
- 当前合法事件组合仅为 `thumbnail / generate_failed / error`（缩略图生成失败）、`integrity / icon_missing / error`（原文件缺失）、`core / publish_recovery_failed / error`（发布恢复失败）。依实际 category、event_type、result_code 映射中文文案。未知组合可保留实际值，不虚构通知类型或成功结果。
- 保持 API 倒序（id DESC）排列，不按类型重新分组。列表显示事件标题、context 中的实际对象、分类、发生时间；未读用小圆点和略加粗标题区分。提供显式单条已读按钮与详情入口。context 为 JSON 文本，按实际字段安全解析；缩略图失败快照仅有 Icon ID 时直接显示 ID，完整性事件有原文件名时展示历史文件名，核心事件显示 job_id。不得以当前对象名称覆盖历史快照，不伪造缺失字段。
- 详情展示事件标题、分类、发生时间、实际 context、结果、阅读状态。technical_detail 有内容才提供默认折叠的技术详情及复制；文本安全呈现，不当作 HTML。查看详情不自动标记已读。历史记录不能因当前资产改名、修复或删除而改变。
- 筛选仅全部/未读；不增加分类筛选、日期筛选、搜索、标记未读、手动删除、归档或清空通知。单条已读只修改 is_read；全部已读覆盖全库未读而非当前页。未读列表中已读项消失，全部列表中历史仍保留。失败时保持真实状态，显示错误并刷新。
- 复用现有 limit/offset/total 分页（正式默认 50 条，原型每页 4 条便于体验），两种筛选均可上一页/下一页；已读、保留清理或刷新后超出范围回退最后一页。历史数量上限按 Settings 与后端 Writer 的实际规则维护，UI 不自行裁剪或增加 expires_at。
- 顶部通知角标展示未读 total，0 隐藏，超过 99 显示 99+；手机在管理菜单通知中心入口显示同一数值。已读操作后刷新，保留现有轻量机制，不引入 WebSocket 或消息服务。通知不出现重新生成、恢复、解决问题等 Pending 操作。

**实现缺口（只记录，不施工）：** 当前 notifications.js 仍读取旧 kind、summary、library_name、detail、read_at 等字段，时间将 UTC Unix 毫秒错误乘以 1000，仍沿用旧气泡和设置历史入口。虽然 Phase R 复查报告及任务补记称分页已完成，但当前 dev 中通知模板 pager 未被现有 JS 渲染；正式实现须重新核实 R-011，按当前 API 字段、毫秒时间、真实历史分页和已读反馈接入。无需新建通知数据表或修改业务事件白名单。

原型可从全局通知按钮或管理菜单进入，体验全部/未读、单条/全部已读、详情、技术详情复制与分页；事件和状态为内存模拟，不接 API，不模拟真实 Writer 或 Retention。SVG 为布局参考，非浏览器实测截图。

### 6.5 完整性检查与重复图标检测【已认可方向】

依据 [正式 PRD](../../PRD2.0/Personal_Icon_Repository_2.0_PRD_v0.5_正式实现基线.md) 的完整性检查、Filename / Hash / 对象身份，H-001～H-003 及 [本地图标重复检测专项报告](本地图标重复检测（手动）功能设计报告.md)。

![检查与重复检测视觉参考](PIR_Web_UI_原型/检查与重复检测预览.svg)

- 两个独立功能，分别从管理菜单的“完整性检查”和“重复图标检测”直接进入，不增加检查类型选择层。本轮用户确认将专项报告原定的主页面头部独立重复检测按钮收纳至管理菜单；专项报告同步修正入口，不改变重复检测业务规则。
- 完整性检查复用 POST /api/scans。弹层说明检查不会自动删除、导入、替换或移入回收站；开始检查后禁用重复提交，真实完成后展示 missing（本次新发现的原文件缺失）、recovered（文件存在状态恢复）、unknown_files（本次发现的未知文件）及关闭/前往待处理中心入口。失败只展示真实错误。三个统计均为 0 不代表全库无待处理事项；刷新真实 Pending 数量及通知角标，不另建检查历史、进度系统或检查配置。不重新计算全库 Hash，不负责缩略图重建，仍由现有机制负责。
- 重复检测仅手动触发，依据数据库 active 图标的已存 SHA-256 content_hash 分组，仅展示至少两个不同 Icon ID 的组。包含原文件缺失对象时明确标记、缺失的大小不伪造，不声称已重新验证内容。复用拟定 GET /api/icons/duplicates；无定时、自动合并、自动删除、忽略表、视觉相似检测及额外通知/Pending。
- 结果使用可滚动模态框，复用图标卡片和网格，按组展示数量、可展开的完整 Hash、缩略图、文件名、Source.name、格式、大小与缺失状态；仅提供查看详情和逐个移入回收站。无默认选中/推荐保留项；保留所有图标只需关闭，不需要“保持独立”操作。手机底部弹层两列，宽屏响应式网格。
- 移入回收站前明确确认，使用现有 Trash API，保留可恢复生命周期；告知该对象原稳定链接暂不可正常访问、其他对象不变。成功后重新请求分组，少于两个 active 对象的组不再显示；失败保留当前真实状态并反馈。无批量全部删除、永久删除及合并入口。无重复显示“未发现重复图标”，查询失败不显示虚假空结果。

**实现缺口（仅记录，不施工）：** 现有 checks.js 仍使用旧 Git Library /api/checks 和 duplicate-ignore 流程；/api/scans 已可用，GET /api/icons/duplicates 及对应实施任务尚未完成/纳入正式清单。完整性扫描仅在 available 转 missing 时上报。恢复回收站中的缺失对象或手动移除 Pending 后，持续 missing 的对象可能无法再次报告。正式实施时由扫描器补齐，按问题类型和 Icon ID 去重。

原型从管理菜单打开检查弹层，关闭后回到原页面并保留设置草稿。选择“前往待处理中心”时才执行页面导航。完整性检查读取共享模拟对象，发现 active 且仍然缺失的图标时，按原 Icon ID 创建待处理事项，并更新通知角标。已有事项保持一条；手动移除后，只要问题仍存在，下次检查可以再次报告。未知文件按示例文件是否仍存在统计，并沿用只进入 Pending 的规则。原型未模拟外部文件重新出现，因此检查结果中的“文件存在状态已恢复”为 0。重复检测以同一原型仓库的示例 Hash 分组，逐个移入回收站复用现有模拟状态与回收站，查看详情复用原弹层。原型检查只处理内存示例。SVG 为布局参考，非浏览器实测截图。

### 6.6 系统设置【已认可方向】

依据 B-008、当前 settings.py / schema.py / api/settings.py / copy.py / assets.py、api/auth.py、api/extensions.py，以及 [Phase T Homepage Adapter 研究报告](Phase_T_Homepage_Adapter_系列研究报告.md) 与 [Phase S 扩展认证复查报告](Phase_S_Browser_Extension_复查与补齐方案报告.md)。

![系统设置与 Homepage Adapter 视觉参考](PIR_Web_UI_原型/系统设置预览.svg)

- 从管理菜单进入系统设置。单列分区：外观、链接复制、数据保留、访问认证与扩展。普通设置统一显式保存，管理访问密码与 Homepage Adapter 独立入口、独立提交，不混用配置存储。来源管理、通知历史不在设置中重复建设。三端共用表单，手机按宽度换行。
- 普通设置当前白名单为六项；实际可编辑 UI 保留五项：theme_mode（system/light/dark，默认 system）、default_id_link_include_extension（布尔，默认 false）、custom_copy_url（默认空）、trash_retention_days（整数 1–365，默认 30）、notification_retention_limit（整数 10–100000，默认 100）。默认值仅用于解释/原型，正式加载以 GET /api/settings 为准。旧自动同步间隔、同步并发、同步记录保留、同步代理不再提交。
- 用户确认不再提供 default_copy_link_mode 的 path 选项：2.0 外链仅有 /I_<id> 与 /I_<id>.<extension>；旧 /u/ 与 /l/ 路由不能生成有效新链接。默认复制统一走 ID，是否附扩展名按设置；格式变化后带扩展名链接可能失效，不带扩展名更稳定。正式实施须处理现有 path 存量及字段/API 清理，不在本轮改 Schema 或迁移规则。
- 自定义复制地址仅影响生成链接，校验遵循现有 HTTP(S) 完整服务地址（可含端口、无路径/参数/锚点，去末尾斜杠）；空值回退 CUSTOM_URL，再回退当前请求 Host。预览以真实后端有效地址为准，原型使用明确标注的示例域名。不可通过 UI 写环境变量或改变监听地址。
- 普通设置独立草稿、字段级校验、显式保存；主题即时预览，取消/放弃恢复已保存主题，未修改或非法值禁用保存。提交变更字段，PATCH 单事务校验，成功按返回值刷新并立即生效，无需重启；失败保留草稿、显示实际错误。离开有未保存修改的页面需提示。
- 回收站期限缩短、通知上限降低需统一确认弹层；增加或延长无需额外确认。trash_retention_days 更新会唤醒清理器，已有回收站对象按当前期限动态判断；notification_retention_limit 由 Writer 后续写入时裁剪超额旧记录，不承诺立即删除。UI 不自行物理删除或伪造数量。
- 管理访问密码独立入口及表单详见 6.7 节，不在普通设置请求中携带密码或哈希。
- Homepage Adapter 独立配置页面：配置目录 ICON_REPOSITORY_HOMEPAGE_CONFIG_DIR 与默认图标基础地址 ICON_REPOSITORY_BASE_URL 为部署提供的只读信息；Homepage 专用图标基础地址 homepage_icon_base_url 留空继承默认地址（默认地址为空则相对 ID 路径），仅影响 Bookmark.icon，不与管理页 custom_copy_url 合并。专用地址已有独立配置存储但缺读写 API，当前原型仅展示，不假装可保存；正式实施补齐既定配置入口，不新增普通 settings 字段。
- Browser Extension Access 通过现有 /api/extensions/browser-access 独立读写 enabled / has_password；密码只提交、不回传明文/哈希，留空不修改；无已保存密码时启用必须提供新密码，停用不必清除。用户确认清除扩展专用密码需确认并同时停用扩展访问（同一请求 enabled=false、password=""），不可保留启用而无密码状态。管理密码不作为扩展凭据。不增加 Token、OAuth、权限配置或新密码长度规则。

**实现缺口（仅记录，不施工）：** 旧 settings.js 仍提交废弃同步字段而被白名单拒绝，缺少回收站保留期限，并保留旧 Library/通知历史；default_copy_link_mode 仍允许 path，需与当前稳定 URL 统一处理；Homepage 专用基础地址缺独立接口；扩展访问 API 目前先写配置再校验 enabled/has_password，可能在返回 400 时已持久化非法状态，必须先验证最终配置再写入。不得仅靠前端限制。

原型可体验普通设置、主题预览、链接预览及模拟复制、保留期限确认、撤销/放弃修改、扩展启停/保存/清除。普通设置与扩展状态只在内存中变化，不写入真实凭据或服务；示例回收站按保存期限更新恢复资格，不模拟物理清理；通知不模拟 Writer 裁剪。管理认证表单见 6.7 节，Homepage 专用地址真实读写尚未接入，SVG 为布局参考而非浏览器截图。

### 6.7 登录、初始化与管理访问认证【已认可方向】

依据当前 auth.py、api/auth.py、pages.py、bootstrap.py、static/js/login.js 与 app.js，以及管理认证既有实现。Browser Extension Access 保持 Phase S/T 确定的独立认证边界。

![首次启动、登录及管理密码视觉参考](PIR_Web_UI_原型/访问认证预览.svg)

- 首次创建数据库时显示密码引导（现有 setup_guide_pending）；设置密码并进入或暂时跳过。跳过后未设置密码的管理面开放，明确说明任何能访问管理地址的人均可操作；不新增持久化引导字段，不要求配置来源、Homepage 或扩展，不增加多步初始化向导。已存在数据库且无密码时直接进入管理页。
- 首次引导与登录使用同一居中认证表单、统一品牌与主题变量。无管理工具栏、搜索、通知及菜单。首次设置包含密码与确认密码；普通登录仅密码；支持显示/隐藏密码、键盘提交、字段错误、请求进行中禁用重复提交。密码长度至少 8 个字符，不自行增加复杂度规则。正式页面使用相应 autocomplete=new-password/current-password，不保存或回传明文/哈希。
- 首次设置使用 POST /api/settings/password 再 POST /api/auth/login；两步都成功后进入安全校验后的站内 next。设置已成功但登录失败时转普通登录并提示真实错误，不重新设置密码。跳过使用 POST /api/auth/skip-setup。无密码且不需引导时 /login 回到仓库。
- 系统设置的管理访问密码入口进入独立页面，展示 auth_enabled 实际状态。未启用：新密码、确认密码，设置成功后建立登录会话；已启用：当前密码、新密码、确认密码，修改成功后全部管理会话失效，返回登录。清除密码为独立动作，验证当前密码并二次确认，new_password 为空；成功后恢复无密码访问，不误删图标、普通设置及扩展密码。错误留在当前表单，不因密码错误退出。无用户名、找回流程、强度评分、多用户角色或外部认证占位。
- 已启用认证才在统一管理菜单末尾显示退出登录；POST /api/auth/logout 仅销毁当前会话。会话为进程内固定 24 小时，容器重启失效；设置/修改/清除密码遵循现有销毁全部管理会话规则。Stable Icon URL 不受管理密码保护；扩展密码与管理密码相互独立。
- 管理 API 仅在实际 unauthorized（401）时跳转登录并提示会话失效，登录后回到后端校验的站内原页面（默认 /icons），不自动重放失败的写操作；invalid_credentials、password_too_short、login_rate_limited 等错误在原表单反馈。现有登录限速由后端负责，UI 不自建计时/锁定系统，不伪造重试时间。
- core_unavailable（503）与认证状态分离；服务仍能响应时提供简洁故障页和重新加载，不提供强制初始化、重置数据库或修复操作。容器未启动/HTTP 不可达时不能显示该页。数据库读取失败不能等同于“无密码”。
- 修正上一轮原型的快捷主题偏差：依据现有 app.js，顶部快捷切换只临时改变当前页面深浅主题，不改变持久设置或草稿；刷新/页面导航恢复已保存 theme_mode，系统设置显式保存才持久化。设置内主题选项仍可预览及撤销。

**实现缺口（仅记录，不施工）：** app.js 对非登录页所有 401 一律跳 /login，误将 invalid_credentials 当作会话过期，且丢失原页面；login.js 首次密码设置成功后登录失败未切换状态；auth/status 与 login_page 数据库异常时将读取失败解释为未启用密码；正式验收需补齐错误码分流、安全 next、异常响应和当前认证测试（部分在 legacy 下）。故障页仅为响应式 UI 设计，不新增核心恢复机制。

原型默认沿用仓库页面；系统设置 → 管理访问密码可体验修改、清除、重新设置及退出登录。该页附明确标注的原型专用按钮用于模拟首次启动、会话失效、服务故障及服务端登录限速响应；限速只模拟 `login_rate_limited` 错误，不实现前端失败次数阈值或计时锁定。正式 UI 不包含这些按钮。初始示例密码 demo1234，模拟密码仅内存保留，请勿输入真实凭据。原型不调用 API、不实现真实认证、会话或计时限速；首次两次请求及错误分支、故障恢复等真实行为留实施验收。SVG 为布局参考而非浏览器截图。

## 7. UI 与业务职责隔离

【已认可方向】UI 表现部分独立，不能因后端开发随意改变。保持现有轻量化产品方向。本轮以当前真实 Flask + Jinja + 原生 CSS/JavaScript 结构为基础明确职责，不引入新框架或拆分部署。

```text
UI 表现层
  base.html / 页面模板 / 统一 CSS token 与公共组件
        ↓ 绑定真实数据与状态
前端交互层
  app.js / 页面控制器 / API 请求适配 / 页面状态
        ↓ 请求与响应
API 边界
  明确的字段、对象 ID、状态和错误码
        ↓
后端业务层
  Python API / Search、Source、Icon、Pending、Notification 等服务
        ↓
SQLite / 文件资产
```

**沿用现有代码职责：**

| 现有位置 | 负责内容 | 不负责内容 |
|---|---|---|
| `templates/base.html` | 全局页面外壳、公共资源加载、基础主题入口 | 业务计算、数据库访问、页面私有业务状态 |
| `templates/*.html` | 页面结构、语义化 HTML、组件组合及必要的服务端初始数据 | API 业务决策、重复的校验规则、内联样式/脚本 |
| `static/css/app.css` | 唯一共享视觉变量、公共组件、响应式和页面局部样式 | 业务状态与数据计算 |
| `static/js/app.js` | 全局导航、主题、公共弹层/通知、通用 UI 行为 | 复制各业务模块的业务规则 |
| 页面 JS（如 `icons.js`、`sources.js`、`pending.js`、`notifications.js`、`settings.js`、`checks.js`） | 页面事件、临时交互状态、请求调用、响应到视图的映射 | 直接操作 SQLite/文件、重写后端业务规则、决定页面视觉 |
| Python API / Service | 权限、业务校验、状态迁移、数据持久化、真实错误边界 | 输出 HTML/CSS 或决定组件布局 |

**必须遵循的边界：**

1. 页面模板只负责结构和数据占位，不把业务规则写进 Jinja 条件，不在模板内访问数据库或调用业务函数。
2. CSS 统一通过根级 token 与公共组件类控制；页面样式只能补充该页面确实独有的布局，不得另建一套同义按钮、输入框、卡片或颜色体系。
3. JavaScript 可以维护展开/收起、当前页、弹层开关、请求中等纯 UI 状态；涉及候选过滤、来源启停、权限、格式校验、文件名冲突、保存/删除等业务结论，以后端响应为准。
4. 前端 API 适配只负责序列化请求、处理响应、将真实字段映射为视图模型及错误反馈；不得根据域名、文件名或页面标签猜测 Source 身份，不得在前端复制后端过滤、排序、校验或事务规则。
5. API 返回业务字段、稳定 ID、状态和错误码；不得返回 CSS 类名、布局指令或 HTML 片段来控制前端外观。
6. UI 与业务通过稳定 API 契约连接。后端字段变化时更新 API 适配，不以重写模板/卡片布局作为默认解决方案。
7. 保持单容器 Flask + Jinja + 原生 HTML/CSS/JS。不得因本轮 UI 设计引入 React/Vue、组件库、CSS 框架、独立前端构建链或拆分服务；确有必要时另行说明并取得用户同意。
8. 当前 `app/icon_library/static/css/app.css` 仍包含旧版 RGB 形式的 `--accent` 变量及 `.icon-grid`、`.icon-card` 等旧选择器；本原型的 `--accent` 已改为 HEX 语义 token，且使用相同选择器。正式接入时必须清理/替换冲突的旧版样式，不得把新原型 CSS 简单追加到旧文件末尾，否则旧规则中的 `rgb(var(--accent))` 会失效，并可能残留旧卡片 padding、hover/display 等布局行为。本轮不修改正式 `app.css`。

本轮只冻结职责原则，不提前规定新的目录结构、接口、Schema、持久化字段或业务状态；实际实施时优先复用现有文件和 API。
## 8. UI 冻结及防止回归的建议规则

待用户确认完整 UI 设计后，建议建立以下约束，并在实施前将正式规则写入项目协作规则：

1. 已确认的设计稿、组件规范、页面布局与响应式交互作为 UI 冻结基线。
2. 未经用户明确授权，不得修改已冻结的样式、组件结构、布局、操作入口与交互方式；不得借业务实现、重构、修复或优化之名改动 UI。
3. 业务任务只修改相关业务与必要交互接线；新功能优先复用已确认组件。
4. 若现有设计无法承载新增功能，应先说明问题、提出变更方案并获得明确授权。
5. 建立可浏览的 UI 原型及三端深浅主题的视觉基准，结合现有 Playwright 环境进行视觉回归验证；必要时人工验收。
6. 禁止通过删除、修改或擅自重建视觉基准来掩盖未授权的界面变化。
7. 视觉回归测试应区分数据正常变化与 UI 结构变化，避免不必要的测试复杂度。

相关严格约束已登记在 [AGENTS.md](../../../AGENTS.md) 末尾，待用户明确冻结整套 UI 设计及原型后生效。本次不建立测试基准或实施清单。

## 9. 后续讨论及实施顺序【建议】

1. 用户审阅本轮收口后的视觉参数、卡片边界、数据展示契约及仍待决策事项。
2. 对已确定的页面和状态完成第 11 节的最终浏览器验收；未决状态明确排除，不由实现者补全。
3. 用户确认后，建立正式 UI 设计基线与独立实施任务清单，并记录冻结提交。
4. 只有用户明确宣布冻结后，才启用 AGENTS.md 中的 Web UI 修改约束。
5. 冻结后再按任务清单将原型接入现有 2.0 API；只允许数据绑定、必要的交互接线和不改变外观的组件化拆分。

## 10. 当前状态与待收口事项

**状态标记：** 本节的 `[x]` 表示设计方向或展示契约已完成审阅，不代表功能已经实现，也不代表整份 UI 已正式冻结；`[ ]` 表示仍需用户决定、实施接线或最终验收。

### 10.1 已完成设计收口（不重复开启讨论）

- [x] 主页面布局、导航入口、三端收纳方向。
- [x] 图标卡片主体、桌面悬停/键盘操作及平板/手机共用操作面板方向。
- [x] 搜索中的本地已有标识、远程候选保存/详情操作、统一网格与候选组关闭流程。
- [x] Source.name 可编辑且不承担身份；Source ID 永久稳定；Source Identity 与 Provider Configuration 分离；Upload 为固定内置来源；移除配置保留身份并可按 identity_key 恢复（V1.14；尚未实施）。
- [x] 详情、保存/冲突、重命名、上传及链接导入的展示与交互方向。
- [x] 全局颜色、字体、间距、圆角、控件高度、主题及通用组件建议基线。
- [x] 三端断点、网格列宽下限、卡片/预览尺寸及网格间距；卡片内部固定行布局已与独立 HTML 原型对齐。混合输入判定与触控目标覆盖范围保留为开放事项。
- [x] 来源管理、Git/Resolver 添加与编辑、启停及来源浏览方向。
- [x] 回收站、待处理中心、通知中心、完整性检查及重复检测的页面结构与已确认操作。
- [x] 普通设置、Homepage Adapter、扩展访问及管理认证页面方向。
- [x] UI 表现、前端交互、API 适配及 Python 业务层职责边界。

### 10.2 保留为用户决策的开放事项（不擅自补全）

- [ ] 混合输入设备的输入模式判定与触控目标策略；当前保留原型的 pointerdown/keydown 输入类型记录、any-hover/any-pointer CSS 判断及现有 44px 触屏样式，本轮不作修改，待专项讨论。
- [x] 正式图标必须有 source_id；临时资源可已有来源分类；不建立 Unclassified Source 或未分类正式资产状态。临时状态如需文案使用“尚未入库”（V1.14）。
- [ ] 主页面 active 图标原文件缺失时的专属卡片标识及操作可用性。
- [ ] 主页面 active 图标原文件缺失时的专属卡片标识及操作可用性。

### 10.3 已明确的展示契约与待实施接线（不再作为设计方向反复讨论）

- [x] Candidate 卡片可见信息仅为图标预览、完整文件名、来源名称；candidate_id 仅由前端内部持有并提交，不展示；source_id、icon_id、fetch_locator 不暴露给前端。来源名称由后端按实际来源上下文投影。Local Candidate 继续使用已保存标识。
- [ ] 真实 Search 接线、Source Registry 来源筛选、Candidate 数据投影及 Source Browse 物化/保存接入。
- [ ] 来源管理原型同步 Upload 内置来源行及“移除运行配置、保留来源身份”的确认流程；当前删除禁用按钮仍为旧原型状态。
- [ ] 来源管理改名 API 与 Browse 候选物化/保存接入。
- [ ] 回收站恢复资格后端校验及部分删除失败反馈接入。
- [ ] Pending API 展示字段、失败 context 保留、毫秒时间格式及 Local Candidate 修复能力核对。
- [ ] Notification 前端字段、毫秒时间、历史分页及统一入口接入（R-011）。
- [ ] 旧检查前端清理、重复检测 API/独立实施任务登记，以及持续缺失重新报告的接入。
- [ ] 清理旧设置与 path 复制模式，补齐 Homepage Adapter 独立配置接口及扩展访问写入前校验。
- [ ] 认证错误码分流、安全 next、首次设置部分成功、数据库异常及正式认证验收。

### 10.4 最终验收与正式冻结

- [ ] 按第 11 节完成六种视口、浅色/深色、鼠标/键盘/触屏及页面/弹层覆盖验收。
- [ ] 对主页面缺失图标状态明确标注排除范围，不用占位内容冒充已确认设计。
- [ ] 用户审阅最终修订稿及原型，并明确确认正式 UI 基线。
- [ ] 正式确认后建立独立 UI 实施任务清单、记录冻结提交，再启用 AGENTS.md 中的 UI 修改约束。

本文件仍为开放设计草案。来源身份、来源配置移除、Upload 分类、Candidate 临时/正式边界已由 V1.14 确认；当前仍待收口的是主页面原图缺失状态、原型同步及完整浏览器验收。AGENTS.md 中的 UI 修改约束继续保持“待生效”。本轮不修改正式 Schema、API、后端业务代码、任务完成状态或部署方式。

## 11. 第十三轮验收基准与冻结门槛

**视口矩阵：** 1440px（宽屏电脑）、1024px（电脑边界）、768px（平板）、600px（平板边界）、390px（常见手机）、320px（窄屏下限）。每种尺寸分别检查浅色与深色主题；system 模式需跟随系统偏好。

**输入方式：** 电脑鼠标悬停、键盘 Tab/Enter/Escape、平板/手机触屏。不得存在仅 hover 可用的操作；不得出现焦点丢失、重复提交或弹层超出视口。

**页面覆盖：** 主页面、本地/搜索/来源浏览、来源管理、回收站、待处理中心、通知中心、完整性检查、重复检测、系统设置、Homepage Adapter、首次初始化、登录、管理访问密码及全部已设计的弹层和确认状态。

**内容与状态覆盖：** 长文件名/来源名/URL、已关联来源与无来源行隐藏的原型边界、空列表、无搜索结果、加载中、整体失败、单批失败、候选组失效、已确认的原图缺失详情/回收站/待处理状态、未读/已读、危险操作确认、表单校验、未保存设置离开提示。主页面缺失图标卡片和来源删除后的状态仍未决定，不得自行添加为验收预期。

**通过条件：**

- 同一组件在不同页面保持一致的尺寸、颜色、圆角、排版和交互反馈。
- 三端仅改变布局和输入方式，不丢失已确认的操作入口。
- 浅色/深色主题没有未适配的文字、边框、错误或警告色。
- 页面无意外横向溢出；列表/表格自身必要的横向滚动除外。
- 无控制台错误；原型中所有可见按钮均有明确、真实的演示行为，并明确标注模拟范围。
- Markdown 内嵌 HTML 与独立 HTML 原型内容完全一致；SVG 仅作为视觉参考，不替代可运行原型。
- 用户明确审阅并确认整套原型后，才建立正式 UI 基线、记录冻结提交，并将 AGENTS.md 的 UI 约束改为生效。未获得明确确认前，任何设计仍可继续讨论，不得宣称已冻结。

## 12. 第十三轮整体设计审阅记录（第一轮）

本轮按独立 HTML 原型、全部页面 SVG 参考、PRD v0.5、V1.11、V1.13、v0.35、v0.37、AGENTS.md 及当前前端代码进行静态交叉审阅。只修改设计草案、独立原型和视觉参考；未修改正式模板、正式 CSS/JS、API、Schema、业务逻辑或 AGENTS.md。

### 12.1 已按既有设计修正

1. **Source Browse 入口：** 宽屏仅保留列表行内“浏览”；平板/手机隐藏行内按钮，并在更多菜单提供入口，避免重复。
2. **Pending 数量角标：** 顶栏待处理入口与管理菜单均显示当前 Pending 总数，0 隐藏，超过 99 显示 99+；不是未读数。处理成功、移除或失败后刷新。
3. **Pending 动作来源：** 原型改为读取模拟 API 投影的 `item.actions`，不再在前端按 `kind` 推导动作；`dismiss` 也按返回动作决定是否显示。缩略图失败的唯一主要动作改为列表内直接执行，失败时才打开反馈详情。
4. **窄屏本地筛选：** 手机端来源与首字母下拉并排，图标数量移至下一行，避免 320px 窄屏将三个控件挤在同一行；平板和手机预览补齐首字母下拉示意。
5. **触屏目标：** 补齐搜索提交、表单控件、筛选、上传方式、弹层按钮、主题/通知筛选等 44×44px 触控目标；来源开关保留紧凑轨道，但扩大实际点击区域。
6. **移动端弹层：** 底部弹层统一保留上圆角、下边缘贴合视口，避免通用 dialog 规则覆盖底部弹层形态。
7. **颜色对比度：** 浅色主题的次级文字、强调色和成功色适当加深；语义文本颜色按普通文本 4.5:1 最低对比度复核，并同步全部页面 SVG 参考色板。
8. **认证原型：** 移除前端累计 10 次失败即锁定的演示逻辑，改为独立按钮模拟服务端 `login_rate_limited` 错误，避免暗示前端负责限速。
9. **来源删除占位：** 非内置来源的删除入口明确标记为待定并禁用；不模拟删除、不暗示引用处理规则已经确定。

### 12.2 仍须保留为开放事项

1. **无 Source 引用的本地图标：** 正式文案、分类及筛选语义仍待用户决定。原型已隐藏该类示例卡片的来源行，不再以“本地上传”冒充 Source.name；该展示保护不代表业务分类已经决定。
2. **删除 Source 后的引用：** 删除不得级联删除图标，不得改变 Icon ID、稳定链接或资产生命周期；尚未决定的是既有 source_id 引用如何处理，以及历史名称展示与筛选方式。不得自行新增名称快照、软删除、历史表或预先确定数据库外键行为。
3. **主页面原图缺失状态：** 待处理中心、回收站及重复检测详情已有真实状态展示方向；主页面 active 卡片是否显示标识、哪些操作禁用仍待决定。
4. **Candidate 数据投影：** 展示层需要的身份、origin、完整建议文件名、来源显示名称及可用规格已在第 4.2/5.1 节明确；具体 API 字段与实现仍按实施任务处理，不新增未经批准的 Schema。
5. **Homepage Adapter 专用图标基础地址：** 设计只展示配置位置，真实读写 API 尚缺；不得把原型展示误认为已经可保存。
6. **其他接入缺口：** Search / Source Browse 物化、Source 改名、Pending / Notification、回收站、认证等后端接入继续按独立实施任务处理，不因 UI 审阅提前施工。
7. **混合输入设备：** 输入模式判定、触控目标尺寸与覆盖范围尚未冻结；本轮明确不修改相关样式和判定逻辑，待单独讨论后再决定是否引入开源组件或独立输入层。

上述开放事项仅限制对应状态进入冻结，不阻止其余已确认页面和公共视觉组件形成正式基线；正式基线须明确列出排除状态。

### 12.3 接入现有代码时的特别约束

当前正式 `app.css` 与原型存在同名选择器及 token 类型冲突。实施时应以确认后的 UI 设计为准，清理旧版冲突规则后接入现有 Flask + Jinja 结构；不得把原型完整 CSS 叠加到旧样式，也不得把独立原型的全部 CSS/JS 直接塞入 `base.html`。原型用于锁定表现与交互，正式代码仍按第 7 节职责拆分。

### 12.4 验收状态

- **静态检查：** 第十五轮重新核对了独立 HTML 原型与 Markdown 内嵌代码完全一致、258 个 HTML ID 无重复、CSS 花括号配平、无 Source 示例不再显示“本地上传”，以及新报告链接与旧路径清理。JavaScript 语法检查沿用第十四轮结果；本轮只改动 HTML 标签和静态示例数据，没有改动 JavaScript 逻辑，因此未重新运行 JS parser。
- **既有浏览器检查：** 第十三轮记录了 Chrome 下六种视口、浅色/深色布局及部分页面/流程检查；第十四轮记录了指定上传、修复、回收站和重复扫描路径的定向验证。这些是阶段性检查，不等于第 11 节完整验收矩阵全部通过。
- **尚未完成：** 所有页面/弹层的完整浏览器交互验收、完整键盘与触屏操作验收，以及本轮修订后的最终复核。当前本轮没有执行真实浏览器或 Playwright 测试；不得将静态检查描述为浏览器验收通过。
- **下一步：** 仍按第 11 节矩阵检查 1440、1024、768、600、390、320px，以及浅色/深色、鼠标/键盘/触屏。自动化连续失败三次后，改用有针对性的手动验证，不重复死磕失败脚本。

本轮不宣布 UI 冻结。只有用户审阅全部页面并明确确认后，才建立正式基线并启用 AGENTS.md 的待生效规则。


## 13. 整体设计审阅修正（第二轮）

- 手机回收站和重复检测卡片保留各自的内容空间，元数据与操作区不受仓库卡片固定高度覆盖。公共按钮继续使用同一套主题变量与控件尺寸。
- 原型在本次会话内共享模拟对象。保存产生新 ID，同名覆盖和重命名保留原 ID。搜索修复、上传替换和原来源恢复更新原对象；Pending 移入回收站和未知文件导入分别影响回收站与仓库。
- 详情与重复检测读取独立的规格字段。原文件缺失时保留已记录的格式和状态，省略无从取得的大小和尺寸。候选规格来自示例数据，真正的 API 投影仍需核实。
- 来源删除及无 Source 引用图标的分类仍待讨论。无引用对象在原型中不显示模拟来源类别。整套 UI 仍为待审阅草案。

Chrome 已检查 1440、1024、768、600、390、320px 下的浅色与深色布局，覆盖仓库和高级筛选、来源及浏览、回收站、设置、两类检查、待处理候选和通知。手机回收站和重复检测截图已复核。自动验证已走通候选保存与覆盖、重命名、上传与覆盖、链接导入、Pending 候选修复、上传替换与未知文件导入。完整交互脚本连续三次中断，后续手动浏览器无法打开本地文件地址。真实设备、完整键盘和触屏交互、其余弹层，以及正式 API 接入仍待验证。

## 14. 正式定案前复审修正

- 校验期间关闭上传弹层或调整文件选择，旧结果失效。同名覆盖仍须明确确认，并保留原 Icon ID。
- 普通上传和 Pending 上传替换共用原型内容读取。损坏文件保留当前表单和错误反馈，用户可以重新选择后重试。
- 恢复缺失对象只恢复仓库状态。完整性检查重新报告缺失，重复扫描复用现有 Pending，成功修复后关闭事项。

本次定向 JavaScript 检查覆盖取消与更换文件、损坏位图替换失败与重试、回收站恢复后重新报告及重复扫描去重。JavaScript 语法与 Markdown 内嵌 HTML 同步通过。本次未重新执行六视口浏览器矩阵和完整输入方式验收。

## 15. 定案前收口复审修正（第十五轮）

- **视觉参数统一：** 将第 5.4 节原先的宽泛试验范围替换为独立 HTML 原型当前实际值，并与第 2.1、2.3 节统一：电脑/平板/手机网格列宽下限分别为 120/108/96px；普通卡片高度分别为 122/122/116px；预览区高度为 76/76/70px；网格间距为 12/10/8px。明确列宽为自动填充网格的最小值，不是固定宽度；回收站与重复检测卡片保留独立内容布局。该组尺寸为第十五轮当时的参数，已由第十六轮固定行布局修正覆盖；当前尺寸以第 5.4 节及第 16 节为准。
- **无 Source 引用示例：** 将主页面原型中原先标注“本地上传”的卡片来源行隐藏；重复检测示例中同类对象也不再显示该标签。该修改只防止把输入方式误当来源名称，不决定无 Source 对象的正式分类、文案或筛选规则。
- **Candidate 展示契约：** 明确 UI 所需的身份、origin、完整建议文件名、实际来源显示名称及可取得规格；Local Candidate 的 icon_id 仅供后端 Resolve 使用，前端只使用 candidate_id。该约束只定义展示所需信息，不规定新增 Schema 字段或提前冻结 API 字段名。
- **原图缺失状态：** 区分已确定的待处理中心、回收站、重复检测详情状态，与尚未决定的主页面 active 卡片标识及操作可用性；不在原型主网格擅自增加新状态表现。
- **重复检测专项报告：** 移除其与实现任务清单 Phase V（Bootstrap 与后台 Worker）的编号冲突，改用不占用 Phase 编号的独立报告名称；对应链接同步更新，任务清单原有 Phase V 不变。
- **状态与验收记录：** 区分设计审阅完成、功能实施完成及正式冻结；保留来源删除、无来源分类、主页面缺失图标状态等开放事项。既有 Chrome 检查与定向流程检查只记为阶段性验证，不宣称完整矩阵已通过。

本轮仅修改设计草案、独立 HTML 原型及重复检测专项报告；未修改正式 PRD、任务清单、AGENTS.md、正式模板/CSS/JS、API、Schema、数据库或业务代码。用户最终审阅及完整浏览器验收仍未完成，因此本轮不宣布 UI 冻结。

## 16. 第十六轮修正与复核记录

本轮根据最新 UI 草案、独立 HTML 原型、PRD v0.5 与 V1.13 决策记录进行交叉修正。仅修改本 UI 草案与独立 HTML 原型，不修改正式 PRD、Schema、API、后端业务代码、任务清单、AGENTS.md 或正式页面代码。

### 16.1 已完成修正

1. **Candidate 身份边界：** Local Candidate 对应的 icon_id 仅由后端在 Resolve 阶段使用；前端只持有并提交 candidate_id，不接收、展示或提交 icon_id。
2. **Source 删除边界：** 明确删除不得级联删除图标，不得改变 Icon ID、稳定链接及资产生命周期；Source 禁用也不影响已保存图标可用性。删除后既有 source_id 引用、历史来源名称展示及筛选方式仍待决定，不擅自增加名称快照、软删除、历史表或决定外键行为。
3. **卡片布局：** 普通卡片改为固定网格行，依次容纳预览、文件名和来源；无来源时仅隐藏来源文字并保留来源行占位，避免预览区域随来源是否存在而收缩。当前预览区高度为电脑/平板 71px、手机 65px；重复检测卡片独立使用 63px。
4. **设计 Token：** 将遗留 7px 圆角按组件语义统一到 radius-control 或 radius-card；紧凑通知筛选控件改用 height-compact；本地已有标识改用 color-success，不再硬编码成功色。
5. **文档同步：** Markdown 内嵌 HTML 与独立原型保持一致；第 5.4 节当前尺寸覆盖第十五轮历史记录中的旧尺寸。

### 16.2 本轮明确暂缓

- **触控尺寸：** 不调整现有 any-pointer: coarse 下的 44px 触控样式，不扩大或缩小任何触控目标。
- **输入模式判定：** 不修改现有 pointerdown / keydown 输入类型记录，也不修改 any-hover / any-pointer CSS 判定。
- **混合输入层：** 输入能力识别、当前输入方式识别、悬停交互及触控目标策略留待专项讨论；本轮不引入任何第三方库。

### 16.3 静态检查与验收边界

- 独立 HTML 与 Markdown 内嵌 HTML 完全一致。
- HTML ID 无重复；CSS 花括号数量配平。
- 旧 7px 圆角值已清理；color-success 与 height-compact 均有实际引用。
- 触控尺寸 CSS、pointerdown / keydown 监听及 any-hover / any-pointer 规则保持原样。
- 本轮调整了来源行的 class 与 aria 状态更新逻辑；尚未执行新的 JavaScript 语法解析，也未执行真实浏览器或 Playwright 验收。不得沿用上一轮检查结果宣称本轮 JS 已通过。
- 本轮不宣布 UI 冻结；完整视口、主题、鼠标、键盘、触屏及弹层验收仍须在后续完成。

## 17. 输入层设计方案（What Input v6）

**状态：** 本节为输入层设计草案，待用户审阅；尚未冻结，尚未接入正式代码。仅定义输入识别与 UI 的职责边界，不修改触控目标尺寸，不改变既有页面功能范围。

### 17.1 设计目标与边界

1. **电脑端优先：** 大屏电脑是完整功能的主要使用环境，以鼠标为主要指针输入，同时完整支持键盘操作。
2. **移动端轻量：** 手机与平板以浏览、搜索及简单管理为主，沿用已确认的触屏操作面板；不因检测到鼠标或触控板而自动开放桌面端功能。
3. **混合输入兼容：** Windows 触屏笔记本、平板外接鼠标/触控板等设备可以在鼠标、触屏和键盘之间切换，不要求用户切换设备模式或刷新页面。
4. **保持轻量：** 输入层只识别当前输入方式并向 UI 暴露状态；不负责业务逻辑、页面布局、设备型号识别或功能权限判断。

响应式断点继续负责页面布局与移动端操作收纳；输入层不根据屏幕宽度推断输入方式，也不根据输入方式决定是否提供完整业务功能。

### 17.2 组件选型

采用 **What Input v6.0.2** 作为当前首选输入识别组件。

- MIT License。
- 原生 JavaScript，不依赖 React、Vue 或 UI 组件框架。
- 提供 UMD 浏览器构建，可作为普通静态脚本加载；同时提供 ES Module 与 TypeScript 类型。
- 支持 Chrome / Edge 90+、Firefox 90+、Safari 15+ 等常青浏览器。
- 通过全局事件监听识别输入，并在 `<html>` 根元素上更新状态属性。

What Input v6 的识别范围：

- `pointerdown`：直接指针输入；Mouse 识别为 `mouse`，Touch 识别为 `touch`。
- `keydown / keyup`：识别键盘输入。
- `pointermove / wheel`：作为间接信号，将交互意图更新为 Mouse。
- Pen 当前归类为 Touch；第一版不区分手写笔与手指。
- 表单输入期间会缓冲键盘导致的 intent 变化，避免鼠标用户在输入框打字时，鼠标交互意图被错误切换。

官方资料：
- What Input：<https://github.com/ten1seven/what-input>
- What Input v6 README 与兼容性：<https://github.com/ten1seven/what-input#compatibility>
- MIT License：<https://github.com/ten1seven/what-input/blob/main/LICENSE>

### 17.3 最小职责划分

输入层仅由以下两种识别能力组成，不再引入 Detect It、React Aria 或其他设备识别库：

| 层次 | 采用方式 | 负责内容 |
|---|---|---|
| 指针能力 | 浏览器原生 CSS Media Queries | 判断是否存在可悬停指针、精确指针或粗指针 |
| 当前输入方式 | What Input v6 | 识别最近一次直接输入及当前交互意图 |
| UI 交互 | PIR 现有组件与页面脚本 | 决定显示悬停操作栏、触屏操作面板或键盘焦点状态 |

CSS 能力查询使用 `any-hover` 与 `any-pointer`，不使用单一 `hover` / `pointer` 或设备型号判断混合设备。混合设备上，`any-pointer: fine` 与 `any-pointer: coarse` 可以同时匹配；它们只表示存在相应能力，不代表用户此刻正在使用哪一种输入。

### 17.4 What Input 状态使用约定

第一版只使用两个核心状态：

| 状态 | 含义 | PIR 用途 |
|---|---|---|
| `data-whatinput` | 最近一次直接输入方式 | JavaScript 在点击/激活事件中判断当前操作来自 Mouse、Touch 还是 Keyboard |
| `data-whatintent` | 当前交互意图，包含鼠标移动、滚轮等间接信号 | CSS 控制悬停类交互是否出现 |

JavaScript 需要读取直接输入方式时使用 `whatInput.ask()`；只有确实需要读取交互意图时才使用 `whatInput.ask('intent')`。

以下状态不作为第一版业务判断依据：

- `data-whathint` / `whatInput.ask('hint')`：它只根据主指针给出初始提示，不能准确代表混合设备的全部能力。例如 iPad 外接触控板仍可能提示 Touch，触屏笔记本也可能提示 Mouse。
- `data-whatelement`、`data-whatclasses`：当前 UI 没有必要使用，不增加依赖。
- 不额外建立 PIR 自有的输入状态 Store、事件总线或重复的全局监听器。

What Input 默认通过 sessionStorage 在同一浏览器会话的页面导航间保留输入/意图状态。当前 Flask + Jinja 多页面结构保留该默认行为；不额外引入 localStorage 或服务端持久化。

### 17.5 交互规则

| 使用方式 | 识别与表现 |
|---|---|
| 电脑鼠标 | 当设备存在可悬停的精确指针，且当前 intent 为 Mouse 时，卡片悬停显示快捷操作栏；离开卡片后隐藏 |
| 键盘 | 使用 `:focus-visible` / `:focus-within` 显示相同操作入口；Tab、Enter、Space、Escape 等键盘行为独立可用，不依赖鼠标状态 |
| 手机/平板触屏 | 点击卡片打开现有共用操作面板；不要求先出现悬停操作栏 |
| 混合输入设备 | 鼠标移动后允许悬停操作；手指触碰后按触屏方式操作；键盘聚焦仍然有效。输入方式变化不要求刷新页面 |
| 初始/未知状态 | 不预设设备类型；不显示依赖悬停的专属入口，卡片仍保留可点击/可聚焦的通用操作入口 |

补充约束：

1. 悬停操作必须同时满足指针能力与当前输入意图：`@media (any-hover: hover) and (any-pointer: fine)`，并由根元素的 `data-whatintent="mouse"` 限定当前鼠标意图。
2. 键盘焦点规则独立于上述媒体查询，不能因为当前 intent 不是 Mouse 就隐藏键盘操作入口或焦点样式。
3. 触屏操作面板始终是触屏操作入口；不能因为设备同时具有鼠标能力，就删除或禁用触屏入口。
4. 移动端简化功能范围由既有页面/响应式设计决定，What Input 只负责识别输入，不负责将移动端切换成完整桌面功能。
5. 当前触控尺寸、44px 样式及其覆盖范围仍按用户要求暂缓，本节不作调整。

建议的悬停规则示意（仅为设计表达，尚未接入代码）：

```css
@media (any-hover: hover) and (any-pointer: fine) {
  :root[data-whatintent="mouse"] .icon-card:hover .card-actions {
    opacity: 1;
    visibility: visible;
    pointer-events: auto;
  }
}
```

### 17.6 与现有 PIR 代码的接入边界

现有项目继续沿用 Flask + Jinja + 原生 HTML / CSS / JavaScript，不增加前端构建链或 UI 框架。

拟采用以下接入方式，待本节确认后再实施：

1. 将 What Input v6.0.2 的 UMD 浏览器构建作为本地静态依赖，建议放入 `static/vendor/what-input/`，同时保留 MIT License；不依赖运行时 CDN。
2. 在 `templates/base.html` 中、现有公共 `app.js` 之前加载 What Input，使全站页面共用同一输入识别实例。
3. `static/css/app.css` 只在悬停专属规则上增加 `data-whatintent="mouse"` 限定；保留现有 `any-hover`、`any-pointer` 与键盘 `:focus-visible` 规则。
4. 页面 JavaScript 直接使用 `whatInput.ask()` 读取当前直接输入方式；不再自行注册重复的 `pointerdown` / `keydown` 全局监听器。
5. 原型当前通过 `inputType` 区分触屏与非触屏卡片入口。正式接入时由 What Input 的直接输入状态替代；Touch 继续打开共用操作面板，Mouse / Keyboard 保留现有非触屏分支。初始或无法识别时回退到通用操作面板，不猜测设备类型。
6. 不修改业务 API、Schema、后端服务、页面功能范围及数据规则。

### 17.7 验收要求

- **桌面鼠标：** 鼠标移动到卡片时显示快捷操作栏，离开后隐藏；鼠标点击仍执行既有操作。
- **键盘：** Tab 可聚焦卡片及快捷操作；Enter / Space 可激活；焦点样式不依赖 Mouse intent。
- **移动触屏：** 点击卡片打开共用操作面板；不存在必须悬停才能访问的操作。
- **混合输入：** Windows 触屏笔记本可在鼠标悬停、手指触碰、键盘聚焦之间直接切换；触屏操作不会被残留的 hover 状态遮挡。
- **表单：** 鼠标用户在搜索框等表单控件中输入文字时，不因键盘输入导致 Mouse intent 不必要地闪烁切换。
- **页面导航：** Flask 页面跳转后输入状态按 What Input 默认会话策略正常延续。
- **异常/初始状态：** 即使输入状态为 initial，仍可通过卡片主体、键盘焦点或触屏操作入口访问功能。
- **回归边界：** 不改变触控目标尺寸，不改变移动端功能范围，不影响现有弹层、焦点恢复及业务操作。



### 17.8 输入识别层与 PIR 的职责隔离原则

本节作为输入层的最高优先级架构约束：

1. **输入层只识别，不决策业务。** What Input 及浏览器能力查询只负责识别当前输入方式、交互意图和可用指针能力，并向 PIR UI 提供中立的状态信息。它不识别用户正在操作哪个业务对象，不解释用户的业务意图，也不决定应执行哪项业务操作。
2. **PIR UI 决定如何响应。** 页面与 UI 组件根据输入状态及自身交互设计，决定采用悬停快捷栏、点击操作面板、键盘焦点提示等表现。输入层不控制页面布局、功能开放范围或业务权限。
3. **PIR 业务逻辑只接收语义操作。** 业务层只处理明确的业务动作及其参数，例如保存、下载、重命名、删除；不得接收、保存或依赖 `mouse`、`touch`、`keyboard` 等输入设备状态。
4. **输入识别实现可替换。** What Input 只是第一版的输入状态提供器。未来即使替换或移除该组件，也只需替换 UI 侧的状态适配，不应要求修改业务逻辑、API、Schema 或数据规则。
5. **依赖方向保持单向：** 输入识别层向 UI 提供状态；UI 将用户操作转换为既有语义事件并调用 PIR 业务功能。业务层不得反向依赖输入识别层。

因此，输入方式只影响 UI 如何呈现和接收操作，不改变用户操作本身的业务含义，也不改变 PIR 对该操作的处理结果。

本节确认后，才进入依赖接入与交互验收；本节本身不代表组件已经安装或功能已经实现。


## 17. V1.14 来源身份与临时资产生命周期同步

本节为当前有效的来源与 Candidate 规则，依据 [V1.14 决策记录](../../PRD2.0/决策记录/决策记录_V1.14.md) 和 [PRD v0.6](../../PRD2.0/Personal_Icon_Repository_2.0_PRD_v0.6_正式实现基线.md) 更新。第 12～16 节保留当时的审阅过程记录；其中较早的来源删除、无 Source 引用及 Candidate 展示未决表述，已由本节与 V1.14 替代。

### 17.1 Source Identity 与 UI 来源展示

- 每个正式 Local Icon 都有非空 source_id，来源名称始终通过 Source Registry 获取；Source.name 是可编辑显示名称，不是身份。
- Upload 是固定 Source ID 的系统内置来源，无 Provider 配置，不可删除或禁用；本地文件上传和用户直接 URL 导入归入 Upload。
- Git、API、Resolver 各自关联具体 Source Identity。Source ID 不展示给用户，也不由前端从 URL 推断。
- 移除远端来源配置只停止 Search / Browse，不删除 Source Identity。已有图标继续保留 source_id、来源名称、Icon ID 和稳定链接。
- 本地 Source ID 筛选读取 Source Registry；若某来源配置已移除但仍有正式图标引用，仍保留该来源的筛选项与显示名称。
- 重新添加相同来源时，按规范化 identity_key 恢复原 Source ID 和原 Source.name；不同身份创建新的 Source ID。

### 17.2 Candidate 与临时/正式生命周期

- 临时资源可以已经明确来源；“未分类”不是来源类型，也不是正式 Icon Object 状态。
- 不建立 Unclassified Source，不允许正式 Icon Object 的 source_id 为空。
- 临时资源不分配正式 Icon ID、不写正式 icon 表和 Objects Bucket；正式保存时由 PIR 根据最终选中的候选解析来源并执行 Local Publish。
- Candidate ID 是临时选择凭证，不是 Source ID 或 Icon ID。前端内部持有并提交 candidate_id，但不向用户展示；source_id、icon_id、fetch_locator 不暴露给前端。
- Candidate 卡片只显示图标预览、完整文件名、来源名称三项。Local Candidate 保留既有已保存小标识；不额外展示 Local / Remote 文本标签。
- UI 不提供常规“未分类图标”筛选。若需描述临时状态，使用“尚未入库”，它不是持久化分类。

### 17.3 浏览器插件最终来源判定

- 浏览器发现的网页图标只是候选线索，不提前决定正式来源。
- 用户最终选择网页直接发现的图标并按其资源 URL 直接导入，归入 Upload。
- 用户最终选择 Git / API / Resolver 候选，归入实际产生该候选的 Source ID。
- 用户最终选择 Local Candidate，保留原图标的 source_id。
- 未被用户选择的候选不产生正式资产，临时资源随 Candidate 生命周期清理。

### 17.4 后续 UI 同步与保留事项

- 当前独立 HTML 原型中的来源删除按钮仍为旧版禁用占位，且尚未展示 Upload 内置来源行；后续原型修订应体现“移除运行配置、保留 Source Identity”和同源重新添加恢复原 ID 的行为。
- 真实 Search、Source Registry 筛选、Candidate 数据投影、Source Browse 物化/保存仍属于后端/API 接线工作，不代表已实现。
- 混合输入判定和触控尺寸继续保持原有状态，本次不作调整。
- 主页面 active 图标原文件缺失时的专属卡片标识及操作可用性仍待单独确认。

本节更新只同步设计规则，不表示 UI 已正式冻结，也不表示相关 Schema、API、前端正式代码或后端业务代码已经实施。