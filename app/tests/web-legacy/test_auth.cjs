/* 批次 10 认证流程 Playwright 测试：引导页设置密码、登录、改密、清除。
 * 运行前须以独立数据目录启动第二实例（避免与 /tmp/pire-web-test 混用）：
 *   ICON_REPOSITORY_CONFIG_DIR=/tmp/pire-web-auth/config \
 *   ICON_REPOSITORY_ICONS_DIR=/tmp/pire-web-auth/icons \
 *   .venv/bin/python -c "from icon_library.bootstrap import create_app, run_app; run_app(create_app())"
 * 默认端口 50561（LAYOUT_TEST_URL 可覆盖）；数据目录应为全新（未设密码）。 */

const assert = require("node:assert/strict");
const { chromium } = require("playwright");

const baseUrl = process.env.LAYOUT_TEST_URL || "http://127.0.0.1:50561";
const PASSWORD = "auth-test-123";
const NEW_PASSWORD = "auth-test-456";

async function run() {
    const browser = await chromium.launch();
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });

    // 1. 全新数据卷：进入管理页先重定向到引导页（设置密码表单）
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    assert.match(page.url(), /\/login/);
    await page.waitForSelector("#setup-form");

    // 2. 两次输入不一致 → 错误提示
    await page.fill("#setup-password", PASSWORD);
    await page.fill("#setup-confirm", PASSWORD + "x");
    await page.locator("#setup-form button[type=submit]").click();
    await page.waitForSelector(".toast");
    assert.match(await page.locator(".toast").first().textContent(), /不一致/);

    // 3. 设置密码并自动登录 → 回跳默认落地页 /icons
    await page.fill("#setup-confirm", PASSWORD);
    await page.locator("#setup-form button[type=submit]").click();
    await page.waitForURL((url) => url.pathname === "/icons", { timeout: 10000 });
    await page.waitForSelector("#icons-empty:not([hidden]), .icon-card");

    // 4. 刷新仍保持登录（会话有效）
    await page.reload({ waitUntil: "load" });
    assert.match(page.url(), /\/icons/);

    // 5. 登出 → 再访问管理页重定向登录页
    await page.evaluate(() => fetch("/api/auth/logout", { method: "POST" }));
    await page.goto("about:blank");
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    assert.match(page.url(), /\/login/);
    await page.waitForSelector("#login-form");

    // 6. 错误密码登录 → 错误提示且停留登录页
    await page.fill("#login-password", "wrong-password");
    await page.locator("#login-form button[type=submit]").click();
    await page.waitForSelector(".toast");
    assert.match(await page.locator(".toast").first().textContent(), /密码错误/);
    assert.match(page.url(), /\/login/);

    // 7. 正确密码登录 → /icons
    await page.fill("#login-password", PASSWORD);
    await page.locator("#login-form button[type=submit]").click();
    await page.waitForURL((url) => url.pathname === "/icons", { timeout: 10000 });

    // 8. 设置弹窗修改密码（当前 + 新）→ 会话失效回登录页
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    await page.locator("#settings-button").click();
    await page.locator('.settings-entry[data-view="auth"]').click();
    await page.waitForSelector("#password-change-form");
    await page.fill("#password-current", PASSWORD);
    await page.fill("#password-new", NEW_PASSWORD);
    await page.locator("#password-change-form button[type=submit]").click();
    await page.waitForSelector(".toast");
    assert.match(await page.locator(".toast").first().textContent(), /已修改密码/);
    await page.waitForURL((url) => url.pathname === "/login", { timeout: 10000 });

    // 9. 旧密码登录失败，新密码登录成功
    await page.fill("#login-password", PASSWORD);
    await page.locator("#login-form button[type=submit]").click();
    await page.waitForSelector(".toast");
    assert.match(await page.locator(".toast").first().textContent(), /密码错误/);
    await page.fill("#login-password", NEW_PASSWORD);
    await page.locator("#login-form button[type=submit]").click();
    await page.waitForURL((url) => url.pathname === "/icons", { timeout: 10000 });

    // 10. 设置弹窗清除密码 → 回到无认证直开
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    await page.locator("#settings-button").click();
    await page.locator('.settings-entry[data-view="auth"]').click();
    await page.waitForSelector("#password-change-form");
    await page.fill("#password-current", NEW_PASSWORD);
    await page.locator("#password-clear").click();
    await page.waitForSelector(".toast");
    assert.match(await page.locator(".toast").first().textContent(), /已清除密码/);
    // 清除后页面 reload；重开设置→访问认证应为"设置密码"表单
    await page.waitForSelector("#settings-button");
    await page.locator("#settings-button").click();
    await page.locator('.settings-entry[data-view="auth"]').click();
    await page.waitForSelector("#password-setup-form");
    assert.match(page.url(), /\/icons/);

    await browser.close();
    console.log("auth tests passed");
}

run().catch((error) => {
    console.error(error);
    process.exit(1);
});
