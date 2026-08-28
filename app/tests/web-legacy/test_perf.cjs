/* 批次 13 性能验证：小视口下游标分页不一次加载全部 + 缩略图懒加载 +
 * 翻页不累积旧卡片。运行前应用必须已启动（HD-Icons 1700+ 图标）。 */

const assert = require("node:assert/strict");
const { chromium } = require("playwright");

const baseUrl = process.env.LAYOUT_TEST_URL || "http://127.0.0.1:50560";

async function run() {
    const browser = await chromium.launch();
    const context = await browser.newContext({ viewport: { width: 500, height: 400 } });
    const page = await context.newPage();

    let thumbnailRequests = 0;
    page.on("request", (req) => {
        if (req.url().includes("/thumbnail")) thumbnailRequests++;
    });

    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    if (new URL(page.url()).pathname === "/login"
        && (await page.locator("#setup-skip").count()) > 0) {
        await page.locator("#setup-skip").click();
        await page.waitForURL((url) => url.pathname !== "/login", { timeout: 10000 });
    }
    await page.waitForSelector(".icon-card");

    const firstPageCards = await page.locator(".icon-card").count();
    // 小视口页大小 60；demo 共 100 图标 → 第一页 60 张、存在后续页
    assert.ok(firstPageCards >= 60, `第一页应有 ≥60 卡片，实际 ${firstPageCards}`);
    assert.ok(firstPageCards < 100, `第一页应 < 全部图标，实际 ${firstPageCards}`);

    // 懒加载：首屏外卡片仅 data-src，未发起缩略图请求
    const lazyImgs = await page.locator("img[data-src]").count();
    const loadedImgs = await page.locator("img[src]").count();
    assert.ok(lazyImgs > 0, "首屏外卡片应保持 data-src 未加载");
    assert.ok(loadedImgs < firstPageCards, `首屏不应加载全部缩略图（已加载 ${loadedImgs}）`);
    assert.ok(
        thumbnailRequests > 0 && thumbnailRequests <= firstPageCards,
        `首屏缩略图请求数应介于 1 与 ${firstPageCards}，实际 ${thumbnailRequests}`
    );
    const initialRequests = thumbnailRequests;

    // 增量滚动到底（真实用户滚动方式）：本页剩余缩略图全部加载，请求数增加
    for (let i = 0; i < 30; i++) {
        if ((await page.locator("img[data-src]").count()) === 0) break;
        await page.mouse.wheel(0, 600);
        await page.waitForTimeout(120);
    }
    assert.equal(
        await page.locator("img[data-src]").count(),
        0,
        "滚动到底后本页缩略图应全部加载"
    );
    assert.ok(thumbnailRequests > initialRequests, "滚动后应触发更多缩略图请求");
    assert.equal(
        await page.locator("img[src]").count(),
        firstPageCards,
        "本页全部缩略图应已加载"
    );

    // 翻页：网格重建，不累积旧卡片；新页卡片重新进入懒加载
    const beforeNext = await page.locator(".icon-card").count();
    const firstPageIds = new Set(await page.$$eval(".icon-card",
        (cards) => cards.map((card) => card.dataset.iconId)));
    await page.click("#next-page");
    await page.waitForTimeout(500);
    const afterNext = await page.locator(".icon-card").count();
    assert.ok(
        afterNext > 0 && afterNext <= beforeNext,
        `第二页卡片数应介于 0 与 ${beforeNext}，实际 ${afterNext}`
    );
    const secondPageIds = await page.$$eval(".icon-card",
        (cards) => cards.map((card) => card.dataset.iconId));
    assert.ok(
        secondPageIds.every((id) => !firstPageIds.has(id)),
        "第二页不应包含第一页卡片（网格重建不累积）",
    );
    assert.ok(
        (await page.locator("img[data-src]").count()) > 0,
        "新页卡片应重新进入懒加载"
    );
}

run().then(
    () => {
        console.log("OK: test_perf");
        process.exit(0);
    },
    (error) => {
        console.error(error);
        process.exit(1);
    }
);
