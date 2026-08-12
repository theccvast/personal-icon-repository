/* 批次 8 管理界面宽屏布局测试（弹窗化后：无侧边栏，右上角按钮组）。
 * 运行前应用必须已启动；参考 AGENTS.md 的 Playwright 环境变量与命令。 */

const assert = require("node:assert/strict");
const { chromium } = require("playwright");

const baseUrl = process.env.LAYOUT_TEST_URL || "http://127.0.0.1:50560";

async function skipGuideIfPresent(page) {
    if (new URL(page.url()).pathname === "/login"
        && (await page.locator("#setup-skip").count()) > 0) {
        await page.locator("#setup-skip").click();
        await page.waitForURL((url) => url.pathname !== "/login", { timeout: 10000 });
    }
}


const screenshotDirectory = process.env.LAYOUT_SCREENSHOT_DIR;

const viewports = [
    { width: 2560, height: 1440, minColumns: 10 },
    { width: 1920, height: 1080, minColumns: 8 },
    { width: 1024, height: 768, minColumns: 5 },
    { width: 768, height: 1024, minColumns: 3 },
    { width: 390, height: 844, minColumns: 2 },
];

async function layoutSnapshot(page, viewport) {
    await page.setViewportSize({ width: viewport.width, height: viewport.height });
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    await page.waitForSelector(".icon-card");
    return page.evaluate(() => {
        const shell = document.querySelector(".app-shell");
        const sidebar = document.querySelector(".sidebar");
        const navItems = document.querySelectorAll(".nav-item").length;
        const topButtons = document.querySelectorAll(
            "#theme-toggle, #notifications-button, #pending-button, #settings-button"
        ).length;
        const grid = document.querySelector("#icon-grid");
        const card = document.querySelector(".icon-card");
        const filename = card.querySelector(".filename");
        const columns = getComputedStyle(grid).gridTemplateColumns.split(" ").length;
        const withinCard = (element) => {
            if (!element) return true;
            const box = element.getBoundingClientRect();
            const cardBox = card.getBoundingClientRect();
            return box.left >= cardBox.left - 1 && box.right <= cardBox.right + 1;
        };
        return {
            viewportWidth: window.innerWidth,
            shellWidth: shell.getBoundingClientRect().width,
            mainWidth: document.querySelector(".main")
                ? document.querySelector(".main").getBoundingClientRect().width
                : 0,
            sidebarVisible: sidebar ? sidebar.getBoundingClientRect().width > 0 : false,
            navItems,
            topButtons,
            columns,
            documentWidth: document.documentElement.scrollWidth,
            cardWidth: card.getBoundingClientRect().width,
            filenameWithinCard: withinCard(filename),
        };
    });
}

async function run() {
    const browser = await chromium.launch();
    const page = await browser.newPage();
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    await skipGuideIfPresent(page);
    const results = [];
    for (const viewport of viewports) {
        const snapshot = await layoutSnapshot(page, viewport);
        assert.equal(snapshot.sidebarVisible, false, `弹窗化后不应有侧边栏（${viewport.width}px）`);
        assert.equal(snapshot.navItems, 0, `弹窗化后不应有导航项（${viewport.width}px）`);
        assert.equal(snapshot.topButtons, 4, `右上角应有 4 个按钮（${viewport.width}px）`);
        assert.ok(
            snapshot.columns >= viewport.minColumns,
            `${viewport.width}px 列数 ${snapshot.columns} 应 >= ${viewport.minColumns}`
        );
        assert.ok(
            snapshot.documentWidth <= snapshot.viewportWidth + 1,
            `${viewport.width}px 不应出现横向滚动（${snapshot.documentWidth} > ${snapshot.viewportWidth}）`
        );
        if (viewport.width >= 1536) {
            assert.ok(
                snapshot.mainWidth <= 1440,
                `${viewport.width}px 内容应限宽 1440px 居中（实际 ${snapshot.mainWidth}）`
            );
        }
        assert.ok(
            snapshot.filenameWithinCard,
            `${viewport.width}px 文件名应在卡片内`
        );
        results.push(snapshot);
        if (screenshotDirectory) {
            const file = `${screenshotDirectory}/layout-${viewport.width}.png`;
            await page.screenshot({ path: file, fullPage: true });
        }
    }
    await browser.close();
    for (const snapshot of results) {
        console.log(
            `viewport=${snapshot.viewportWidth} columns=${snapshot.columns}` +
            ` cards=${snapshot.cardWidth.toFixed(0)}px nav=${snapshot.navItems}`
        );
    }
    console.log("layout tests passed");
}

run().catch((error) => {
    console.error(error);
    process.exit(1);
});
