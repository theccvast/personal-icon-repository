/* 批次 12 设置与主题测试：表单加载、扩展名开关条件、保存生效、主题快捷切换。
 * 运行前应用必须已启动且已 seed_demo。 */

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

async function run() {
    const browser = await chromium.launch();
    const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    const page = await context.newPage();

    // 1. 设置弹窗 → 普通设置表单加载默认值
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    await skipGuideIfPresent(page);
    await page.locator("#settings-button").click();
    await page.locator('.settings-entry[data-view="general"]').click();
    await page.waitForSelector("#settings-form");
    await page.waitForFunction(() =>
        document.querySelector("#sync-retention").value !== "");
    assert.equal(await page.locator("#sync-retention").inputValue(), "100");
    assert.equal(await page.locator("#sync-interval").inputValue(), "24");
    assert.equal(await page.locator("#sync-concurrency").inputValue(), "2");
    assert.equal(await page.locator("#copy-mode").inputValue(), "id");
    assert.equal(await page.locator("#theme-mode").inputValue(), "system");

    // 2. 默认复制模式切换：path 时隐藏扩展名开关，id 时显示
    await page.selectOption("#copy-mode", "path");
    assert.equal(await page.locator("#ext-row").isHidden(), true, "path 模式应隐藏扩展名开关");
    await page.selectOption("#copy-mode", "id");
    assert.equal(await page.locator("#ext-row").isVisible(), true, "id 模式应显示扩展名开关");

    // 3. 关闭弹窗后主题快捷切换不持久化：切换后刷新恢复持久化偏好
    await page.locator("#modal-root .modal-overlay .modal-close").first().click();
    await page.waitForSelector("#modal-root .modal-overlay", { state: "detached" });
    await page.locator("#theme-toggle").click();
    const tempTheme = await page.evaluate(() =>
        document.documentElement.getAttribute("data-theme"));
    assert.ok(tempTheme === "dark" || tempTheme === "light", "快捷切换应生效");
    await page.reload({ waitUntil: "load" });
    assert.equal(
        await page.evaluate(() => document.documentElement.getAttribute("data-theme")),
        await page.evaluate(() => {
            const match = window.matchMedia("(prefers-color-scheme: dark)");
            return match.matches ? "dark" : "light";
        }),
        "刷新后应恢复持久化偏好（system 跟随系统）",
    );

    // 4. 保存 theme_mode=dark 与自定义地址 → 刷新后生效
    await page.locator("#settings-button").click();
    await page.locator('.settings-entry[data-view="general"]').click();
    await page.waitForSelector("#settings-form");
    await page.waitForFunction(() =>
        document.querySelector("#sync-retention").value !== "");
    await page.selectOption("#theme-mode", "dark");
    await page.fill("#custom-url", "https://icons.example.com/");
    await page.locator("#settings-form button[type=submit]").click();
    await page.locator(".toast", { hasText: /设置已保存/ }).first().waitFor();
    // 保存后页面 reload（等新页面注入 theme_mode=dark）；重开设置→普通设置验证
    await page.waitForFunction(() => window.APP && window.APP.theme === "dark");
    await page.locator("#settings-button").click();
    await page.locator('.settings-entry[data-view="general"]').click();
    await page.waitForSelector("#theme-mode");
    await page.waitForFunction(() =>
        document.querySelector("#theme-mode").value === "dark");
    assert.equal(await page.locator("#theme-mode").inputValue(), "dark");
    assert.equal(
        await page.evaluate(() => document.documentElement.getAttribute("data-theme")),
        "dark",
        "保存 theme_mode 后立即按新偏好显示",
    );
    assert.equal(
        await page.locator("#custom-url").inputValue(),
        "https://icons.example.com",
        "自定义地址应规范化（去末尾 /）",
    );

    // 5. 恢复默认，保持种子状态干净
    await page.selectOption("#theme-mode", "system");
    await page.fill("#custom-url", "");
    await page.locator("#settings-form button[type=submit]").click();
    await page.locator(".toast", { hasText: /设置已保存/ }).first().waitFor();
    await page.waitForFunction(() => window.APP && window.APP.theme === "system");
    await page.locator("#settings-button").click();
    await page.locator('.settings-entry[data-view="general"]').click();
    await page.waitForSelector("#theme-mode");

    await browser.close();
    console.log("settings tests passed");
}

run().catch((error) => {
    console.error(error);
    process.exit(1);
});
