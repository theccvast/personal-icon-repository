/* 面向用户的整体流程测试（批次 1-9 用户可见功能）：
 * 导航、Libraries/详情、图标网格/分页/搜索/筛选、上传、改名、删除、
 * 复制链接（ID/路径）与外链直连、手动检查与已保留、主题切换。
 * 运行前应用必须已启动且为「已同步 HD-Icons、无 Upload 图标」的实例
 * （数据全部动态解析，不硬编码库 ID/图标 ID/文件名）。 */

const assert = require("node:assert/strict");
const { chromium } = require("playwright");

const baseUrl = process.env.LAYOUT_TEST_URL || "http://127.0.0.1:50560";
const HD_ICONS_SOURCE_URL = "https://github.com/xushier/HD-Icons";

async function skipGuideIfPresent(page) {
    if (new URL(page.url()).pathname === "/login"
        && (await page.locator("#setup-skip").count()) > 0) {
        await page.locator("#setup-skip").click();
        await page.waitForURL((url) => url.pathname !== "/login", { timeout: 10000 });
    }
}

async function hdLibraryId(page) {
    const resp = await page.request.get(baseUrl + "/api/libraries");
    assert.equal(resp.status(), 200);
    const items = await resp.json();
    const lib = items.find((item) => item.source_url === HD_ICONS_SOURCE_URL);
    assert.ok(lib, "应存在 HD-Icons Library");
    return lib.library_id;
}

async function firstGitIcon(page, libraryId) {
    const resp = await page.request.get(
        baseUrl + "/api/icons?source=" + encodeURIComponent(libraryId) + "&page_size=1"
    );
    assert.equal(resp.status(), 200);
    const body = await resp.json();
    assert.ok(body.items && body.items.length > 0, "HD-Icons 应有已同步图标");
    return body.items[0];
}

function libraryLink(base, libraryId, sourcePath) {
    return base + "/l/" + libraryId + "/" +
        sourcePath.split("/").map(encodeURIComponent).join("/");
}


const TINY_PNG = Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==",
    "base64",
);

async function run() {
    const browser = await chromium.launch();
    const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
    const page = await context.newPage();

    // 1. 根路径重定向到图标管理页（全新种子先跳过引导页），右上角按钮组
    await page.goto(baseUrl + "/", { waitUntil: "load" });
    await skipGuideIfPresent(page);
    assert.match(page.url(), /\/icons$/);
    for (const id of ["theme-toggle", "notifications-button", "pending-button", "settings-button"]) {
      assert.equal(await page.locator("#" + id).count(), 1, "应存在右上角按钮 #" + id);
    }

    // 2. Libraries 卡片与详情（设置弹窗内）
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    await page.locator("#settings-button").click();
    await page.locator('.settings-entry[data-view="libraries"]').click();
    await page.waitForSelector(".library-card");
    const libName = await page.locator(".library-card .library-name").first().textContent();
    assert.match(libName, /HD-Icons/);
    await page.locator(".library-card .action-open").first().click();
    await page.waitForSelector("#settings-body .detail-table");
    assert.match(
        await page.locator("#settings-body .detail-table").first().textContent(), /HD-Icons/);
    await page.locator("#settings-back").click();
    await page.waitForSelector(".library-card");
    await page.locator("#modal-root .modal-overlay .modal-close").first().click();
    await page.waitForSelector("#modal-root .modal-overlay", { state: "detached" });

    // 动态解析：HD-Icons 库 ID 与首个图标（避免与具体同步实例的 ID 耦合）
    const hdId = await hdLibraryId(page);
    const probe = await firstGitIcon(page, hdId);
    const probeName = probe.display_name;

    // 3. 图标网格：加载、分页、筛选、搜索
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    await page.waitForSelector(".icon-card");
    const total = await page.locator(".icon-card").count();
    assert.ok(total >= 60, `首页应有 ≥60 卡片，实际 ${total}`);
    const page1Ids = await page.$$eval(".icon-card",
        (cards) => cards.map((card) => card.dataset.iconId).sort());
    await page.click("#next-page");
    await page.waitForTimeout(300);
    const page2Ids = await page.$$eval(".icon-card",
        (cards) => cards.map((card) => card.dataset.iconId).sort());
    assert.ok(page2Ids.length > 0, "第二页应有图标卡片");
    assert.ok(page2Ids.some((id) => !page1Ids.includes(id)),
        "第二页应包含第一页未出现的图标（游标前进不重复）");
    await page.click("#prev-page");
    await page.waitForTimeout(300);
    const restoredIds = await page.$$eval(".icon-card",
        (cards) => cards.map((card) => card.dataset.iconId).sort());
    assert.deepEqual(restoredIds, page1Ids, "返回第一页后卡片集合不变");
    await page.selectOption("#source-filter", "upload");
    await page.waitForTimeout(300);
    assert.equal(await page.locator(".icon-card").count(), 0, "当前数据无 Upload 图标，应为 0");
    await page.selectOption("#source-filter", "all");
    await page.waitForTimeout(300);
    await page.fill("#search-input", probeName);
    await page.click("#search-button");
    await page.waitForTimeout(300);
    assert.equal(await page.locator(".icon-card").count(), 1, "搜索探针图标应命中 1 个");
    await page.fill("#search-input", "");
    await page.click("#search-button");
    await page.waitForTimeout(300);

    // 4. 上传图标：选择文件 → toast → 网格出现
    await page.selectOption("#source-filter", "all");
    await page.waitForTimeout(300);
    await page.click("#upload-button");
    await page.waitForSelector("#upload-modal:not([hidden])");
    await page.setInputFiles("#upload-input", {
        name: "e2e-upload.png", mimeType: "image/png", buffer: TINY_PNG,
    });
    await page.click("#upload-submit");
    await page.locator(".toast", { hasText: /上传完成/ }).first().waitFor();
    await page.fill("#search-input", "e2e-upload");
    await page.click("#search-button");
    await page.waitForTimeout(300);
    assert.equal(await page.locator(".icon-card").count(), 1, "上传后搜索应命中 1 个");

    // 5. 复制路径链接并直接访问该外链（上传图标 → /u/）
    await page.locator(".icon-card").first().click({ button: "right" });
    await page.waitForSelector(".context-menu-item");
    await page.locator(".context-menu-item", { hasText: "复制路径链接" }).click();
    await page.waitForTimeout(300);
    const uploadLink = await page.evaluate(() => navigator.clipboard.readText());
    assert.equal(uploadLink, baseUrl + "/u/e2e-upload.png", "上传图标路径链接应指向 /u/");
    const upResp = await page.evaluate((url) =>
        fetch(url).then((r) => ({ status: r.status, type: r.headers.get("content-type") })),
        uploadLink);
    assert.equal(upResp.status, 200, "上传外链应可访问");
    assert.match(upResp.type, /^image\/png/, "上传外链应为 PNG");

    // 6. 改名（Git 图标）：搜索命中卡片 → 修改显示名称 → 新名称可搜到
    await page.fill("#search-input", probeName);
    await page.click("#search-button");
    await page.waitForTimeout(300);
    assert.equal(await page.locator(".icon-card").count(), 1, "搜索探针图标应命中 1 个");
    const newName = "e2e-改名牌" + Date.now();
    await page.locator(".icon-card").first().click({ button: "right" });
    await page.waitForSelector(".context-menu-item");
    await page.locator(".context-menu-item", { hasText: "修改显示名称" }).click();
    await page.waitForSelector("#rename-input");
    const originalName = await page.locator("#rename-input").inputValue();
    await page.fill("#rename-input", newName);
    await page.locator(".modal-confirm").click();
    await page.locator(".toast", { hasText: /已改名/ }).first().waitFor();
    await page.fill("#search-input", newName);
    await page.click("#search-button");
    await page.waitForTimeout(300);
    assert.equal(await page.locator(".icon-card").count(), 1, "新名称应可搜到 1 个");
    // 改回原名，避免污染真实库数据
    await page.locator(".icon-card").first().click({ button: "right" });
    await page.waitForSelector(".context-menu-item");
    await page.locator(".context-menu-item", { hasText: "修改显示名称" }).click();
    await page.waitForSelector("#rename-input");
    await page.fill("#rename-input", originalName);
    await page.locator(".modal-confirm").click();
    await page.locator(".toast", { hasText: /已改名/ }).first().waitFor();

    // 7. 删除（上传图标）：取消不生效，确认后消失
    await page.fill("#search-input", "e2e-upload");
    await page.click("#search-button");
    await page.waitForTimeout(300);
    const beforeDelete = await page.locator(".icon-card").count();
    await page.locator(".icon-card").first().hover();
    await page.locator(".icon-card .action-delete").first().click();
    await page.waitForSelector("#modal-root .modal-overlay");
    await page.locator(".modal-cancel").click();
    await page.waitForTimeout(200);
    assert.equal(await page.locator(".icon-card").count(), beforeDelete, "取消删除后数量不变");
    await page.locator(".icon-card").first().hover();
    await page.locator(".icon-card .action-delete").first().click();
    await page.waitForSelector("#modal-root .modal-overlay");
    await page.locator(".modal-confirm").click();
    await page.waitForTimeout(400);
    const afterDelete = await page.locator(".icon-card").count();
    assert.equal(afterDelete, beforeDelete - 1, "确认删除后数量应减 1");

    // 8. 外链直连：ID / Library 路径 / 默认 SVG / 未知 404 / 条件请求 304
    const gitId = probe.icon_id;
    const idResp = await page.evaluate((url) =>
        fetch(url).then((r) => ({ status: r.status, type: r.headers.get("content-type"), etag: r.headers.get("etag") })),
        baseUrl + "/" + gitId);
    assert.equal(idResp.status, 200);
    assert.match(idResp.type, /^image\/svg\+xml/);
    assert.ok(idResp.etag, "ID 链接应带 ETag");
    const cond304 = await page.evaluate(({ url, etag }) =>
        fetch(url, { headers: { "If-None-Match": etag } }).then((r) => r.status),
        { url: baseUrl + "/" + gitId, etag: idResp.etag });
    assert.equal(cond304, 304, "ETag 匹配应返回 304");
    const libResp = await page.evaluate((url) =>
        fetch(url).then((r) => ({ status: r.status, type: r.headers.get("content-type") })),
        libraryLink(baseUrl, hdId, probe.source_path));
    assert.equal(libResp.status, 200);
    assert.match(libResp.type, /^image\/svg\+xml/);
    const missingResp = await page.evaluate((url) =>
        fetch(url).then((r) => ({ status: r.status, type: r.headers.get("content-type") })),
        baseUrl + "/I_ffffffff");
    assert.equal(missingResp.status, 200);
    assert.match(missingResp.type, /^image\/svg\+xml/);
    const unknownResp = await page.evaluate((url) =>
        fetch(url).then((r) => r.status),
        baseUrl + "/not-an-icon");
    assert.equal(unknownResp, 404, "未知单段路径应 404");

    // 9. 手动检查：当前数据无重复候选 → 空态 → 关闭
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    await page.waitForSelector(".icon-card");
    await page.click("#run-check");
    await page.waitForSelector("#check-library");
    await page.selectOption("#check-library", hdId);
    await page.click("#check-run");
    await page.waitForSelector("#check-result .empty-state");
    assert.match(
        await page.locator("#check-result .empty-state").textContent(),
        /未发现重复候选/,
        "当前数据无重复候选，应显示空态",
    );
    await page.locator("#modal-root .modal-overlay .modal-close").first().click();
    await page.waitForSelector("#modal-root .modal-overlay", { state: "detached" });

    // 10. 主题切换
    await page.locator("#theme-toggle").click();
    const theme = await page.evaluate(() =>
        document.documentElement.getAttribute("data-theme"));
    assert.ok(theme === "dark" || theme === "light", "主题应切换");

    // 11. 待处理/通知弹窗可打开
    await page.locator("#pending-button").click();
    await page.waitForSelector("#pending-modal-body");
    assert.match(
      await page.locator("#pending-modal-body").textContent(),
      /待处理|没有待处理事项/,
    );
    await page.locator("#modal-root .modal-overlay .modal-close").first().click();
    await page.locator("#notifications-button").click();
    await page.waitForSelector(".bubble-pop #notification-bubble-list");
    await page.locator(".bubble-close").click();
    await page.waitForSelector(".bubble-pop", { state: "detached" });

    await browser.close();
    console.log("e2e tests passed");
}

run().catch((error) => {
    console.error(error);
    process.exit(1);
});
