# PIR 2.0 Web UI 统一设计与响应式适配草案 v0.1

> 文档角色：开放问题 / 后续设计方案（issues/open）
> 日期：2026-12-08（2026-12-09 补充渲染代码与预览）
> 状态：讨论草案，非正式实现基线；不得据此直接施工。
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

具体色值、字体尺寸、间距、圆角与主题细节【待定】。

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

## 4. 主页面结构

【已认可方向】以图标网格为核心，减少常驻管理元素，让主要可视区域用于展示图标。

【建议】使用顶部导航 / 工具栏 + 图标展示区域，不使用大型常驻侧栏。顶部区域可包含站点标识、搜索、添加图标、筛选及必要的全局功能入口。通知、待处理、设置、来源管理等低频入口适当收纳，但不能丢失功能。

普通浏览和搜索建议采用两种页面状态：

- 日常浏览：默认展示已保存的本地图标。
- 统一搜索：沿用现有 Search、Source / Provider、Candidate 机制，展示本地及远程候选；不为 UI 另建搜索规则，不强制拆成两套结果区。

两种状态尽量复用相同的卡片和网格。操作能力根据对象实际状态决定，不得将远程候选误当作已保存的本地图标。

具体导航、搜索提交方式、普通 / 高级搜索、筛选位置、首字母筛选、排序、分页或继续加载、上传入口与列表视图是否保留【待定】。

### 4.1 主页面渲染参考（非线框图）

![电脑端图标网格与手机端操作面板的实际 SVG 渲染](PIR_Web_UI_原型/页面预览.svg)

此处为采用明确颜色、字体、边框、图标、间距和控件的 SVG 渲染参考，并非字符线框。图标为内置示例矢量，不是真实仓库图标。图中工具栏仅覆盖当前已讨论的部分，不代表完整导航定案。

[打开独立 HTML/CSS/JS 原型源文件](PIR_Web_UI_原型/图标卡片原型.html)（下载后用浏览器打开，无需构建、无需后端）。GitHub Markdown 会过滤自定义样式和脚本，因此文档使用 SVG 直接渲染视觉参考，同时在第 5.6 节保留完整可运行代码；不要将 SVG 预览误认作浏览器截图。后续 UI 实现以明确认可的原型结构和样式为参考，不允许仅凭文字重新发明卡片。

## 5. 图标卡片

### 5.1 默认信息结构【已认可方向】

以此前讨论的方案 B 为基础，保留图标、文件名、来源三项信息，并将原本常驻的操作栏改为按需展示的方向。

从上到下：

1. 图标预览：居中展示缩略图，保持原始宽高比。
2. 文件名：完整文件名，包含扩展名，如 docker.svg；不再另起一行展示 SVG / PNG 等格式。
3. 来源名称：显示图标实际来源的显示名称，如 Dashboard Icons、HD-Icons、Iconify、favicon.vip。
4. 快捷操作：按交互状态显示，不作为默认常驻信息行。

默认与悬停卡片渲染（含深浅色）：

![默认卡片与悬停操作栏的真实 SVG 渲染参考](PIR_Web_UI_原型/卡片预览.svg)

浅色与深色共用同一结构。卡片预览、文件名与来源使用实际字号和布局；悬停操作栏的尺寸与位置见第 5.6 节代码。

来源名称是用户识别来源的信息，不应仅显示 GitHub / API / Resolver 等技术分类。实际显示值应来自现有业务数据，不能根据文件名猜测来源。对于本地上传、链接上传、来源已删除或无来源、远程候选尚未确定真实格式等情况，具体显示规则待核实数据契约后确定；不能为了展示而伪造扩展名或来源。

### 5.2 电脑端与鼠标输入【建议】

默认只展示三项信息。鼠标悬停时显示快捷操作，离开后恢复；键盘聚焦时同样应能访问操作。

快捷操作初步为复制稳定链接、下载原图、更多操作。点击图标主体 / 文件名查看详情或放大预览；来源名称暂仅展示。

悬停操作栏应在卡片内部呈现，不向外展开，不改变卡片整体尺寸、网格位置及页面高度。优先验证不遮挡主要信息、不引起图标或文字明显跳动的表现形式。

悬停状态见上方卡片渲染及第 4.1 节页面渲染：快捷栏位于预览区内，文件名和来源位置不变，卡片外框尺寸固定。

三个按钮的具体位置、图标预览是否调整、右键菜单与更多操作关系【待定】。

### 5.3 平板与手机触屏【建议】

用户明确指出平板与手机的操作频率较低，因此不宜为了保持形式一致而让每张卡片常驻三个按钮。

优先原型方案：
- 默认卡片与电脑端保持相同的三项信息。
- 单次点击卡片直接打开该图标的操作面板，不采用先激活卡片再点小按钮的多阶段操作。
- 手机使用底部操作面板（Bottom Sheet），平板根据可用空间使用浮动面板或弹窗。
- 面板中优先提供复制链接、下载原图和查看详情；其他管理操作收纳在同一面板或既有详情入口中。
- 不强制依赖长按，不因屏幕小而删减已定义业务能力。
- 面板打开不改变图标网格高度与位置；关闭后保持浏览位置。

上述触屏交互方案尚需用户确认，尤其是点击卡片直接打开操作面板还是直接打开带主要操作的详情，以及面板内的操作顺序。

### 5.4 响应式与输入能力

【建议】分别处理两类条件：

- 屏幕可用宽度决定布局、网格列数、卡片尺寸和间距。
- 鼠标悬停能力、键盘与实际触屏输入决定快捷操作如何出现。

不能单纯以屏幕宽度或设备名称判断是否支持悬停。平板连接鼠标后可获得适合鼠标的操作能力；混合输入设备仍须保留触摸入口。

初步尺寸参考（未冻结，非新增用户设置）：

| 属性 | 原型参考 |
|---|---|
| 卡片宽度 | 120–140 px |
| 卡片高度 | 110–130 px |
| 图标展示尺寸 | 48–56 px |
| 卡片圆角 | 6–8 px |
| 卡片间距 | 8–12 px |
| 文件名字号 | 13 px |
| 来源字号 | 11–12 px |

以上仅为紧凑至标准密度的试验起点；手机端需根据真实可用宽度和触控区域调整。名称过长时的截断、完整名称查看方式、三端实际列数、断点及触控尺寸均待原型验证。

### 5.5 对象状态与操作能力【待定】

本地图标、远程候选、回收站图标、缺失图标可以复用卡片视觉结构，但不能套用完全相同的操作集合。

本地图标主要操作为复制稳定链接、下载原图、更多管理操作；远程候选主要操作为保存或预览，是否用保存替代复制链接按钮待确认。候选必须在成功保存后才可作为本地图标提供稳定链接。回收站、缺失图标等状态应遵循现有 PRD 和 API 的实际可用操作，不新增业务能力。

### 5.6 可直接运行的 UI 渲染代码（草案）

以下 HTML 包含完整 CSS、卡片 DOM、示例 SVG 图标以及原生 JavaScript 交互，与[独立原型](PIR_Web_UI_原型/图标卡片原型.html)内容一致。可复制为 .html 文件直接打开。它是后续迭代的实际代码参考，而非由实现者自行重新设计的线框描述。

已实现的原型行为：响应式网格、深浅主题切换、模拟数据搜索、鼠标悬停与键盘聚焦操作、触摸点击操作面板、详情预览、模拟链接和示例图标下载。重命名与回收站仅演示入口，不修改真实数据；无网络依赖。当前颜色和尺寸仍是可讨论的设计参数，不是正式冻结基线。操作栏出现时示例图标上移并缩小，外框与文字不动；这一细节仍待确认。

```html
<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PIR · 图标卡片交互原型</title>
<style>
:root { --bg:#f7f8fa;--surface:#ffffff;--border:#e4e7eb;--text:#1f2937;--muted:#64748b;--accent:#5278a3;--hover:#eef2f6; color-scheme:light; }
:root[data-theme="dark"] { --bg:#141517;--surface:#202226;--border:#34373d;--text:#e5e7eb;--muted:#9ca3af;--accent:#7c9ec5;--hover:#2b3037; color-scheme:dark; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--text); font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }
button,input { font:inherit; color:inherit; }
button { cursor:pointer; }
button:focus-visible,input:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
header { display:flex; gap:12px; align-items:center; padding:12px 20px; background:var(--surface); border-bottom:1px solid var(--border); }
header strong { flex:1; }
.icon-button { display:grid; place-items:center; width:36px; height:36px; border:1px solid var(--border); border-radius:7px; background:var(--surface); }
main { max-width:1440px; padding:20px; margin:auto; }
h1 { font-size:19px; margin:0 0 12px; font-weight:600; }
.search { display:flex; align-items:center; gap:8px; background:var(--surface); border:1px solid var(--border); border-radius:7px; padding:8px 12px; }
.search input { width:100%; min-width:0; border:0; background:transparent; outline:none; }
.count { color:var(--muted); margin:14px 0 9px; font-size:12px; }
.icon-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(120px,1fr)); gap:10px; }
.icon-card { position:relative; height:122px; min-width:0; border:1px solid var(--border); border-radius:8px; background:var(--surface); overflow:hidden; }
.card-body { display:flex; flex-direction:column; align-items:center; width:100%; height:100%; padding:8px 6px; gap:2px; border:0; background:transparent; text-align:center; }
.icon-preview { height:76px; width:100%; display:grid; place-items:center; }
.icon-preview svg { width:48px; height:48px; transition:transform .12s ease; }
.filename,.source { display:block; max-width:100%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.filename { font-size:13px; font-weight:500; line-height:18px; }
.source { font-size:11px; color:var(--muted); line-height:15px; }
.card-actions { position:absolute; display:flex; justify-content:space-evenly; align-items:center; gap:2px; left:8px; right:8px; top:54px; height:30px; border-radius:6px; background:var(--hover); opacity:0; visibility:hidden; pointer-events:none; }
.card-actions button { display:grid; place-items:center; min-width:30px; height:28px; padding:0; border:0; border-radius:4px; background:transparent; }
.card-actions button:hover { background:var(--surface); }
@media (any-hover:hover) and (any-pointer:fine) {
  .icon-card:hover { border-color:var(--accent); }
  .icon-card:hover .card-actions { opacity:1; visibility:visible; pointer-events:auto; }
  .icon-card:hover .icon-preview svg { transform:translateY(-11px) scale(.82); }
}
/* 键盘访问独立于设备类型；触屏点击不要求先显示操作栏。 */
.icon-card:has(:focus-visible),.icon-card:has(.card-actions:focus-within) { border-color:var(--accent); }
.icon-card:has(:focus-visible) .card-actions,.icon-card:has(.card-actions:focus-within) .card-actions { opacity:1; visibility:visible; pointer-events:auto; }
.icon-card:has(:focus-visible) .icon-preview svg,.icon-card:has(.card-actions:focus-within) .icon-preview svg { transform:translateY(-11px) scale(.82); }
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
.sheet-actions .danger { color:#c24141; border-top:1px solid var(--border); border-radius:0; }
#detail { padding:14px 0; text-align:center; }
#detail[hidden] { display:none; }
#detail svg { display:block; margin:8px auto; }
#feedback { min-height:18px; font-size:12px; color:var(--muted); }
@media (max-width:599px) {
  header { padding:10px 12px; }
  main { padding:12px; }
  .icon-grid { grid-template-columns:repeat(auto-fill,minmax(96px,1fr)); gap:8px; }
  .icon-card { height:116px; }
  .icon-preview { height:70px; }
  .card-actions { top:48px; }
  .filename { font-size:12px; }
  dialog { position:fixed; inset:auto 0 0; margin:0; width:100%; max-width:none; border-radius:16px 16px 0 0; padding-bottom:max(16px,env(safe-area-inset-bottom)); }
  dialog::before { content:""; display:block; width:32px; height:4px; background:var(--border); border-radius:4px; margin:0 auto 12px; }
}
@media(prefers-reduced-motion:reduce){ * { transition:none!important; } }
</style>
</head>
<body>
<header><strong>Personal Icon Repository</strong><button type="button" class="icon-button" id="theme" aria-label="切换深浅主题"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 15A9 9 0 0 1 9 4 9 9 0 1 0 20 15Z"/></svg></button></header>
<main>
  <h1>我的图标</h1>
  <label class="search"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/></svg><input type="search" id="search" placeholder="搜索图标…" aria-label="搜索图标"></label>
  <p class="count" id="count">9 个图标 · 模拟数据</p>
  <section class="icon-grid" aria-label="图标列表">
  <article class="icon-card" data-index="0">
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
  <article class="icon-card" data-index="1">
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
  <article class="icon-card" data-index="2">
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
  <article class="icon-card" data-index="3">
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
  <article class="icon-card" data-index="4">
    <button class="card-body" type="button" aria-label="查看 homepage.svg" aria-haspopup="dialog">
      <span class="icon-preview"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#6687a8" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 10h18M10 10v11"/></svg></span>
      <span class="filename" title="homepage.svg">homepage.svg</span>
      <span class="source" title="本地上传">本地上传</span>
    </button>
    <div class="card-actions" role="group" aria-label="homepage.svg 快捷操作">
      <button type="button" data-action="copy" title="复制链接" aria-label="复制链接"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 11a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg></button>
      <button type="button" data-action="download" title="下载原图" aria-label="下载原图"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/></svg></button>
      <button type="button" data-action="more" title="更多操作" aria-label="更多操作" aria-haspopup="dialog"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg></button>
    </div>
  </article>
  <article class="icon-card" data-index="5">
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
  <article class="icon-card" data-index="6">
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
  <article class="icon-card" data-index="7">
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
  <article class="icon-card" data-index="8">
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
</main>
<dialog id="sheet" aria-labelledby="sheet-name">
  <div class="sheet-head"><div><strong id="sheet-name"></strong><small id="sheet-source"></small></div><button type="button" class="icon-button" id="close" aria-label="关闭"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button></div>
  <div id="detail" hidden></div>
  <div class="sheet-actions">
    <button type="button" data-action="copy"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1.5 1.5M14 11a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1.5-1.5"/></svg>复制链接</button>
    <button type="button" data-action="download"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4"/></svg>下载原图</button>
    <button type="button" data-action="detail"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10h.01"/></svg>查看详情</button>
    <button type="button" data-action="rename"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m4 16 12-12 4 4L8 20H4v-4ZM14 6l4 4"/></svg>重命名</button>
    <button type="button" data-action="trash" class="danger"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/></svg>移入回收站</button>
  </div>
  <div id="feedback" role="status"></div>
</dialog>
<script>
const cards=[...document.querySelectorAll(".icon-card")];
const sheet=document.querySelector("#sheet");
const detail=document.querySelector("#detail");
const feedback=document.querySelector("#feedback");
let current=null, inputType="keyboard", trigger=null;
document.addEventListener("pointerdown",e=>{inputType=e.pointerType;},true);
document.addEventListener("keydown",()=>{inputType="keyboard";},true);
document.querySelector("#theme").addEventListener("click",()=>{
  document.documentElement.dataset.theme=document.documentElement.dataset.theme==="dark"?"light":"dark";
});
document.querySelector("#search").addEventListener("input",e=>{
  const q=e.target.value.toLowerCase().trim();
  cards.forEach(c=>{c.hidden=!c.textContent.toLowerCase().includes(q);});
  document.querySelector("#count").textContent=cards.filter(c=>!c.hidden).length+" 个图标 · 模拟数据";
});
function openSheet(card,showDetail=false){
  current=card; trigger=document.activeElement;
  document.querySelector("#sheet-name").textContent=card.querySelector(".filename").textContent;
  document.querySelector("#sheet-source").textContent=card.querySelector(".source").textContent;
  detail.replaceChildren(card.querySelector(".icon-preview svg").cloneNode(true));
  detail.hidden=!showDetail; feedback.textContent="";
  if(!sheet.open)sheet.showModal();
}
function action(card,type){
  if(type==="more"){openSheet(card);return;}
  if(type==="detail"){detail.hidden=false;return;}
  const name=card.querySelector(".filename").textContent;
  if(type==="copy"){
    const url="https://pir.example.com/I_demo-"+card.dataset.index;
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
cards.forEach(card=>{
  card.querySelector(".card-body").addEventListener("click",()=>openSheet(card,inputType!=="touch"));
  card.querySelectorAll("[data-action]").forEach(b=>b.addEventListener("click",()=>action(card,b.dataset.action)));
});
sheet.querySelectorAll("[data-action]").forEach(b=>b.addEventListener("click",()=>action(current,b.dataset.action)));
document.querySelector("#close").addEventListener("click",()=>sheet.close());
sheet.addEventListener("click",e=>{if(e.target===sheet){const r=sheet.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)sheet.close();}});
sheet.addEventListener("close",()=>{if(trigger&&trigger.isConnected)trigger.focus({preventScroll:true});});
</script>
</body>
</html>
```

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

## 7. UI 与业务职责隔离

【已认可方向】UI 表现部分独立，不能因后端开发随意改变。保持现有轻量化产品方向。

【建议】采用逻辑层面的前后端隔离，不等同于更换框架或拆分部署：

```text
UI 表现层（模板 / 样式 / 组件 / 响应式）
        ↕
前端交互层（事件 / 状态 / 数据绑定）
        ↕
统一 API 契约
        ↕
后端业务层（Search / Source / Icon / SQLite 等）
```

- UI 表现层负责布局、视觉、组件、呈现与可访问性。
- 前端交互层负责事件、请求、页面状态与数据绑定，不自行重复实现后端业务规则。
- 后端负责真实业务、数据、校验、权限及错误边界，不决定页面布局。
- 优先使用现有 Flask + Jinja + 原生 HTML/CSS/JS 及单容器部署，不因 UI 重设计自行引入框架或拆服务。
- 实现时应明确代码边界与公共组件复用规则，具体目录结构、模板职责、API 适配方式待讨论。

本草案不授权修改 API、Schema、持久化格式、业务规则或现有部署方式。

## 8. UI 冻结及防止回归的建议规则

待用户确认完整 UI 设计后，建议建立以下约束，并在实施前将正式规则写入项目协作规则：

1. 已确认的设计稿、组件规范、页面布局与响应式交互作为 UI 冻结基线。
2. 未经用户明确授权，不得修改已冻结的样式、组件结构、布局、操作入口与交互方式；不得借业务实现、重构、修复或优化之名改动 UI。
3. 业务任务只修改相关业务与必要交互接线；新功能优先复用已确认组件。
4. 若现有设计无法承载新增功能，应先说明问题、提出变更方案并获得明确授权。
5. 建立可浏览的 UI 原型及三端深浅主题的视觉基准，结合现有 Playwright 环境进行视觉回归验证；必要时人工验收。
6. 禁止通过删除、修改或擅自重建视觉基准来掩盖未授权的界面变化。
7. 视觉回归测试应区分数据正常变化与 UI 结构变化，避免不必要的测试复杂度。

以上是规则草案；本次不修改 AGENTS.md，也不建立测试基准或实施清单。

## 9. 后续讨论及实施顺序【建议】

1. 继续完善图标主页面与卡片交互，重点确认三端浏览和操作面板。
2. 确定基础视觉规范及通用组件。
3. 用模拟数据制作可交互、可改变窗口宽度的独立 Web 原型，验证三端和深浅主题，不接真实后端。
4. 逐项设计其余页面与必要状态，复用公共组件。
5. 用户审阅确认后，形成正式 UI 设计基线、变更规则及实施任务清单。
6. 按确认的设计接入现有 2.0 后端，完成 UI 验收，随后继续剩余业务任务。

## 10. 当前待讨论清单

- [ ] 电脑端悬停操作栏的具体表现与位置，确保无布局跳动。
- [ ] 平板 / 手机点击卡片后的操作面板或详情形式及其操作顺序。
- [ ] 远程候选与本地图标的操作差异，以及实际文件名 / 来源显示边界。
- [ ] 卡片尺寸、网格列数、响应式断点、触控尺寸及长名称处理。
- [ ] 主页面工具栏、导航、搜索与筛选的详细交互。
- [ ] 全局视觉变量、浅色 / 深色主题及通用组件规范。
- [ ] 其余页面、弹层、状态和错误反馈的设计。
- [ ] UI 代码隔离边界、原型交付形式及视觉回归验收规范。

本文件仅为当前讨论的阶段性草案，不表示 Phase R 已重新完成，不改变现有任务勾选，不替代正式 PRD 或决策记录。
