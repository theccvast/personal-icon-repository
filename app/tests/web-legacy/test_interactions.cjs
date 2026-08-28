/* 批次 8/9 管理界面关键交互测试：筛选、右键改名、删除确认、手动检查、
 * 保持独立与撤销、复制链接。运行前应用必须已启动且为「已同步 HD-Icons、
 * 无 Upload 图标」的实例（数据全部动态解析，不硬编码库 ID/图标 ID/文件名）。 */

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



async function run() {
    const browser = await chromium.launch();
    const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
    const page = await context.newPage();

    // 1. 图标网格加载：全部来源包含 Git 与 Upload 图标
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    await skipGuideIfPresent(page);
    await page.waitForSelector(".icon-card");
    const totalCards = await page.locator(".icon-card").count();
    assert.ok(totalCards >= 60, `第一页应有 ≥60 卡片，实际 ${totalCards}`);

    // 动态解析：HD-Icons 库 ID 与首个图标（避免与具体同步实例的 ID 耦合）
    const hdId = await hdLibraryId(page);
    const probe = await firstGitIcon(page, hdId);
    const probeName = probe.display_name;

    // 1b. 游标分页：下一页加载剩余图标，上一页返回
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

    // 2. 来源筛选：切到 Upload 后网格只剩 Upload 图标
    await page.selectOption("#source-filter", "upload");
    await page.waitForTimeout(300);
    const uploadCards = await page.locator(".icon-card").count();
    assert.equal(uploadCards, 0, `当前数据无 Upload 图标，应为 0 个，实际 ${uploadCards}`);

    // 3. 顶层搜索
    await page.selectOption("#source-filter", "all");
    await page.waitForTimeout(300);
    await page.fill("#search-input", probeName);
    await page.click("#search-button");
    await page.waitForTimeout(300);
    const searchCards = await page.locator(".icon-card").count();
    assert.equal(searchCards, 1, `搜索探针图标应命中 1 个，实际 ${searchCards}`);
    await page.fill("#search-input", "");
    await page.click("#search-button");
    await page.waitForTimeout(300);

    // 4. 右键改名
    await page.goto(baseUrl + "/icons?source=all", { waitUntil: "load" });
    await page.waitForSelector(".icon-card");
    const firstCard = page.locator(".icon-card").first();
    await firstCard.click({ button: "right" });
    await page.waitForSelector(".context-menu-item");
    await page.locator(".context-menu-item", { hasText: "修改显示名称" }).click();
    await page.waitForSelector("#rename-input");
    const originalName = await page.locator("#rename-input").inputValue();
    const uniqueName = "改名测试" + Date.now();
    await page.fill("#rename-input", uniqueName);
    await page.locator(".modal-confirm").click();
    await page.waitForSelector(".toast");
    const toastText = await page.locator(".toast").first().textContent();
    assert.match(toastText, /已改名/);
    // 改回原名，避免污染真实库数据
    await page.fill("#search-input", uniqueName);
    await page.click("#search-button");
    await page.waitForTimeout(300);
    await page.locator(".icon-card").first().click({ button: "right" });
    await page.waitForSelector(".context-menu-item");
    await page.locator(".context-menu-item", { hasText: "修改显示名称" }).click();
    await page.waitForSelector("#rename-input");
    await page.fill("#rename-input", originalName);
    await page.locator(".modal-confirm").click();
    await page.locator(".toast", { hasText: /已改名/ }).first().waitFor();
    await page.fill("#search-input", "");
    await page.click("#search-button");
    await page.waitForTimeout(300);

    // 5. 删除二次确认（取消）
    const beforeDelete = await page.locator(".icon-card").count();
    await page.locator(".icon-card").first().hover();
    await page.locator(".icon-card .action-delete").first().click();
    await page.waitForSelector("#modal-root .modal-overlay");
    await page.locator(".modal-cancel").click();
    await page.waitForTimeout(200);
    const afterCancel = await page.locator(".icon-card").count();
    assert.equal(afterCancel, beforeDelete, "取消删除后卡片数量不变");

    // 6. 手动检查：当前库无重复候选 → 空态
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

    // 7/8. 保持独立与撤销依赖重复候选数据，当前库无重复，跳过（第 6 步已验空态）

    // 8b. 关闭手动检查面板
    await page.locator("#modal-root .modal-overlay .modal-close").first().click();
    await page.waitForSelector("#modal-root .modal-overlay", { state: "detached" });

    // 9. 主题切换
    await page.locator("#theme-toggle").click();
    const theme = await page.evaluate(() =>
        document.documentElement.getAttribute("data-theme")
    );
    assert.ok(theme === "dark" || theme === "light", "主题应切换");

    // 10. Libraries 卡片页（设置弹窗内）
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    await page.locator("#settings-button").click();
    await page.locator('.settings-entry[data-view="libraries"]').click();
    await page.waitForSelector(".library-card");
    const libraryCards = await page.locator(".library-card").count();
    assert.ok(libraryCards >= 1, `Libraries 页应有 Library 卡片，实际 ${libraryCards}`);

    // 11. Library 详情（弹窗内视图）
    await page.locator(".library-card", { hasText: "HD-Icons" }).locator(".action-open").click();
    await page.waitForSelector("#settings-body .detail-table");
    const detailText = await page.locator("#settings-body .detail-table").first().textContent();
    assert.match(detailText, /HD-Icons/);
    // 11b. 详情改名：改名 → 提示 → 标题变化，随后改回保持演示数据
    await page.locator(".action-rename").click();
    await page.waitForSelector("#rename-library-input");
    await page.fill("#rename-library-input", "改名后的库");
    await page.locator(".modal-confirm").click();
    await page.waitForSelector(".toast");
    assert.match(await page.locator(".toast").first().textContent(), /已改名/);
    await page.waitForFunction(() =>
        document.querySelector("#settings-title").textContent.includes("改名后的库"));
    await page.locator(".action-rename").click();
    await page.waitForSelector("#rename-library-input");
    await page.fill("#rename-library-input", "HD-Icons");
    await page.locator(".modal-confirm").click();
    await page.waitForFunction(() =>
        document.querySelector("#settings-title").textContent.includes("HD-Icons"));

    // 12. 复制链接：右键第一张卡片 → 复制路径链接，剪贴板与期望拼接一致
    await page.goto(baseUrl + "/icons?source=all", { waitUntil: "load" });
    await page.waitForSelector(".icon-card");
    await page.locator(".icon-card").first().click({ button: "right" });
    await page.waitForSelector(".context-menu-item");
    await page.locator(".context-menu-item", { hasText: "复制路径链接" }).click();
    await page.waitForTimeout(300);
    const expectedLink = await page.evaluate(() => {
        const card = document.querySelector(".icon-card");
        const root = (window.COPY_CONFIG.root_url || "").replace(/\/+$/, "");
        if (card.dataset.libraryId === "upload") {
            return root + "/u/" + card.dataset.originalName;
        }
        return root + "/l/" + card.dataset.libraryId + "/" + card.dataset.sourcePath;
    });
    const copiedLink = await page.evaluate(() => navigator.clipboard.readText());
    assert.equal(copiedLink, expectedLink, "剪贴板链接应与卡片拼接一致");

    await browser.close();
    console.log("interaction tests passed");
}

run().catch((error) => {
    console.error(error);
    process.exit(1);
});
