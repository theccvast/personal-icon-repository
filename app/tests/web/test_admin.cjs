/* 批次 11 管理功能测试：待处理操作、通知已读/全部已读、identity 修复面板。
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

    // 1. Libraries（设置弹窗内）：identity 缺失徽标 + 修复面板（校验内容后取消，不重建）
    await page.goto(baseUrl + "/icons", { waitUntil: "load" });
    await skipGuideIfPresent(page);
    await page.locator("#settings-button").click();
    await page.locator('.settings-entry[data-view="libraries"]').click();
    await page.waitForSelector(".library-card");
    const libCard = page.locator(".library-card", { hasText: "HD-Icons" });
    assert.ok(
        (await libCard.locator(".badge").allTextContents()).includes("身份文件缺失"),
        "应有身份文件缺失徽标");
    await libCard.locator(".action-repair").click();
    await page.waitForFunction(() =>
        document.querySelectorAll("#modal-root .modal-overlay:not([hidden])").length >= 2);
    const modalText = await page
        .locator("#modal-root .modal-overlay:not([hidden])").last().textContent();
    assert.match(modalText, /libraries\/hd-icons\/ICON_REPOSITORY_LIBRARY_IDENTITY\.json/);
    assert.match(modalText, /HD-Icons/);
    await page
        .locator("#modal-root .modal-overlay:not([hidden])").last()
        .locator(".modal-cancel").click();
    await page.waitForFunction(() =>
        document.querySelectorAll("#modal-root .modal-overlay:not([hidden])").length === 1);
    await page.locator("#modal-root .modal-overlay:not([hidden]) .modal-close").click();
    await page.waitForSelector("#modal-root .modal-overlay", { state: "detached" });

    // 2. 待处理弹窗：身份异常（可重建）→ 修复 → 空态
    await page.locator("#pending-button").click();
    await page.waitForSelector("#pending-modal-body .pending-item");
    const pendingText = await page.locator("#pending-modal-body").textContent();
    assert.match(pendingText, /身份文件异常/);
    assert.match(pendingText, /身份文件缺失/);
    assert.match(pendingText, /可一键重建修复/);
    await page.locator('#pending-modal-body .action-resolve[data-action="repair"]').click();
    await page.locator(".toast", { hasText: /身份文件已重建/ }).first().waitFor();
    await page.waitForSelector("#pending-modal-body .empty-state");
    assert.match(
        await page.locator("#pending-modal-body .empty-state").textContent(),
        /没有待处理事项/,
    );
    await page.locator("#modal-root .modal-overlay .modal-close").first().click();
    await page.waitForSelector("#modal-root .modal-overlay", { state: "detached" });

    // 3. 通知气泡：列表、逐条已读（即消失）、全部已读（自动关闭）
    await page.locator("#notifications-button").click();
    await page.waitForSelector(".bubble-pop");
    const bubbleItemCount = await page.locator(".bubble-pop .notification-item").count();
    if (bubbleItemCount > 0) {
      // 气泡列表仅加载未读通知（unread=1），项本身即未读
      await page.locator(".bubble-pop .notification-item .action-read").first().click();
      await page.waitForFunction((before) =>
          document.querySelectorAll(".bubble-pop .notification-item").length === before - 1,
          bubbleItemCount);
      await page.locator("#bubble-read-all").click();
      await page.waitForFunction(() => !document.querySelector(".bubble-pop"));
    } else {
      assert.match(await page.locator(".bubble-pop").textContent(), /暂无未读通知/);
      await page.locator(".bubble-close").click();
      await page.waitForSelector(".bubble-pop", { state: "detached" });
    }

    // 4. 通知历史 API：修复后不应再包含身份文件异常
    const notifResp = await page.request.get(baseUrl + "/api/notifications");
    assert.ok(notifResp.ok(), "通知历史应可读取");
    const notifBody = await notifResp.json();
    assert.ok(
        notifBody.items.every((item) => item.kind !== "identity_file_error"),
        "通知历史不应包含身份文件异常");

    // 5. Libraries：修复后 HD-Icons 卡不再有身份缺失徽标
    await page.locator("#settings-button").click();
    await page.locator('.settings-entry[data-view="libraries"]').click();
    await page.waitForSelector(".library-card");
    await page.waitForFunction(() => {
      const card = [...document.querySelectorAll(".library-card")].find(
        (el) => el.textContent.includes("HD-Icons"));
      return card && !card.textContent.includes("身份文件缺失");
    });
    assert.equal(
        await page.locator(".library-card .action-repair").count(), 0,
        "修复后不应再显示修复按钮");

    await browser.close();
    console.log("admin tests passed");
}

run().catch((error) => {
    console.error(error);
    process.exit(1);
});
