const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const baseUrl = process.env.LAYOUT_TEST_URL || "http://192.168.10.28:50560";
const screenshotDirectory = process.env.LAYOUT_SCREENSHOT_DIR;
const viewports = [
    { width: 2560, height: 1440, expectedColumns: { minimum: 11 } },
    { width: 1920, height: 1080 },
    { width: 1024, height: 768 },
    { width: 768, height: 1024, expectedColumns: { exact: 6 } },
    { width: 390, height: 844, expectedColumns: { exact: 3 } },
];

async function layoutSnapshot(page, viewport) {
    await page.setViewportSize({ width: viewport.width, height: viewport.height });
    await page.goto(baseUrl, { waitUntil: "networkidle" });
    await page.waitForSelector(".image-card");
    return page.evaluate(() => {
        const layout = document.querySelector(".app-layout");
        const grid = document.querySelector(".icon-group-grid");
        const card = document.querySelector(".image-card");
        const filename = card.querySelector(".filename");
        const actions = card.querySelector(".image-buttons");
        const columns = getComputedStyle(grid).gridTemplateColumns.split(" ").length;
        const withinCard = (element) => {
            if (!element) return true;
            const elementBox = element.getBoundingClientRect();
            const cardBox = card.getBoundingClientRect();
            return elementBox.left >= cardBox.left - 1 && elementBox.right <= cardBox.right + 1;
        };
        return {
            viewportWidth: window.innerWidth,
            layoutWidth: layout.getBoundingClientRect().width,
            columns,
            documentWidth: document.documentElement.scrollWidth,
            cardWidth: card.getBoundingClientRect().width,
            filenameWithinCard: withinCard(filename),
            actionsWithinCard: withinCard(actions),
        };
    });
}

async function ensureNightMode(page) {
    const isNightMode = await page.locator("body").evaluate((body) => (
        body.classList.contains("night-mode")
    ));
    if (!isNightMode) {
        await page.click("#toggle-mode");
    }
}

async function nightModeHeightSnapshot(page) {
    await page.setViewportSize({ width: 390, height: 595 });
    await page.goto(baseUrl, { waitUntil: "networkidle" });
    await page.waitForSelector(".image-card");
    await ensureNightMode(page);
    return page.evaluate(() => ({
        viewportHeight: window.innerHeight,
        documentHeight: document.documentElement.scrollHeight,
        bodyHeight: document.body.getBoundingClientRect().height,
        htmlBackground: getComputedStyle(document.documentElement).backgroundColor,
        bodyBackground: getComputedStyle(document.body).backgroundColor,
    }));
}

async function shortNightModeSnapshot(page, viewport) {
    await page.setViewportSize(viewport);
    await page.goto(baseUrl, { waitUntil: "networkidle" });
    await page.locator('.category-button[data-library-id="upload"]').click();
    await page.waitForFunction(() => (
        document.querySelector("#status")?.textContent.includes("1 个")
    ));
    await ensureNightMode(page);
    return page.evaluate(() => {
        const footer = document.querySelector("body > footer").getBoundingClientRect();
        return {
            viewportHeight: window.innerHeight,
            documentHeight: document.documentElement.scrollHeight,
            bodyHeight: document.body.getBoundingClientRect().height,
            footerBottom: footer.bottom,
            bodyBackground: getComputedStyle(document.body).backgroundColor,
        };
    });
}

(async () => {
    const browser = await chromium.launch({ headless: true });
    const page = await browser.newPage();
    const results = [];
    try {
        if (screenshotDirectory) {
            fs.mkdirSync(screenshotDirectory, { recursive: true });
        }
        for (const viewport of viewports) {
            const result = await layoutSnapshot(page, viewport);
            results.push(result);
            if (screenshotDirectory) {
                await page.screenshot({
                    path: path.join(screenshotDirectory, `${viewport.width}x${viewport.height}.png`),
                    fullPage: false,
                });
            }
            assert.ok(
                result.documentWidth <= result.viewportWidth,
                `${viewport.width}px 页面发生横向溢出：${result.documentWidth}px`,
            );
            assert.ok(result.filenameWithinCard, `${viewport.width}px 文件名越出卡片`);
            assert.ok(result.actionsWithinCard, `${viewport.width}px 操作按钮越出卡片`);
            if (viewport.width === 2560) {
                assert.ok(
                    result.layoutWidth >= result.viewportWidth * 0.9,
                    `2560px 主布局只使用 ${result.layoutWidth}px`,
                );
            }
            if (viewport.expectedColumns?.exact !== undefined) {
                assert.equal(
                    result.columns,
                    viewport.expectedColumns.exact,
                    `${viewport.width}px 网格列数不正确`,
                );
            }
            if (viewport.expectedColumns?.minimum !== undefined) {
                assert.ok(
                    result.columns >= viewport.expectedColumns.minimum,
                    `${viewport.width}px 网格只有 ${result.columns} 列`,
                );
            }
        }
        const nightModeHeight = await nightModeHeightSnapshot(page);
        assert.ok(
            nightModeHeight.documentHeight > nightModeHeight.viewportHeight,
            "夜间模式测试页面没有形成长页面",
        );
        assert.ok(
            nightModeHeight.bodyHeight >= nightModeHeight.documentHeight,
            `夜间背景只覆盖 ${nightModeHeight.bodyHeight}px，页面总高 ${nightModeHeight.documentHeight}px`,
        );
        results.push({ nightModeHeight });
        for (const viewport of [
            { width: 403, height: 1275 },
            { width: 1920, height: 1080 },
        ]) {
            const shortNightMode = await shortNightModeSnapshot(page, viewport);
            assert.ok(
                shortNightMode.bodyHeight >= shortNightMode.viewportHeight,
                `${viewport.width}px 短页面背景只覆盖 ${shortNightMode.bodyHeight}px，视口高 ${shortNightMode.viewportHeight}px`,
            );
            assert.ok(
                shortNightMode.footerBottom >= shortNightMode.viewportHeight - 48,
                `${viewport.width}px 短页面 footer 在 ${shortNightMode.footerBottom}px 提前结束`,
            );
            results.push({ viewport, shortNightMode });
        }
        console.log(JSON.stringify(results, null, 2));
    } finally {
        await browser.close();
    }
})().catch((error) => {
    console.error(error.stack || error);
    process.exit(1);
});
