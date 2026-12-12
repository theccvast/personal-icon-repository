/* 设置（批次 10/12 改造）：图标管理页大弹窗，内部视图层级切换。
 * home（入口）→ 访问认证 / 普通设置 / 来源管理（独立页面）/ 通知历史。 */
(function () {
  "use strict";
  const { api, toast, confirmDialog, openModal, closeModal } = window.App;

  const settingsButton = document.getElementById("settings-button");

  const VIEW_TITLES = {
    home: "设置",
    auth: "访问认证",
    general: "普通设置",
    "notifications-history": "通知历史",
  };

  let overlay = null;
  let bodyEl = null;
  let backBtn = null;
  let titleEl = null;

  function openSettings() {
    overlay = openModal(
      '<div class="modal-header">' +
        '<button id="settings-back" class="btn btn-ghost btn-sm" type="button" hidden>← 返回</button>' +
        '<h3 id="settings-title" class="modal-title">设置</h3>' +
        '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button>' +
        "</div>" +
        '<div class="modal-body modal-body-scroll" id="settings-body"></div>'
    );
    overlay.querySelector(".modal").classList.add("modal-lg");
    overlay.querySelector(".modal-close").addEventListener("click", closeModal);
    backBtn = overlay.querySelector("#settings-back");
    titleEl = overlay.querySelector("#settings-title");
    bodyEl = overlay.querySelector("#settings-body");
    backBtn.addEventListener("click", goBack);
    showView("home");
  }

  function showView(view) {
    titleEl.textContent = VIEW_TITLES[view] || "设置";
    backBtn.hidden = view === "home";
    bodyEl.innerHTML = "";
    if (view === "home") renderHome();
    else if (view === "auth") renderAuth();
    else if (view === "general") renderGeneral();
    else if (view === "notifications-history") renderNotificationsHistory();
  }

  function goBack() {
    showView("home");
  }

  function renderHome() {
    const entries = [
      { view: "auth", label: "访问认证", desc: "设置 / 修改 / 清除访问密码" },
      { view: "general", label: "普通设置", desc: "同步记录保留、自动同步、复制模式、主题模式等" },
      { view: "sources", label: "来源管理", desc: "管理 Git、API 与 Resolver 来源" },
      { view: "notifications-history", label: "通知历史", desc: "回顾已发生的同步失败 / 冲突等通知" },
    ];
    bodyEl.innerHTML = entries
      .map(
        (entry) =>
          '<button class="settings-entry" data-view="' + entry.view + '" type="button">' +
            '<span class="settings-entry-title">' + entry.label + "</span>" +
            '<span class="settings-entry-desc">' + entry.desc + "</span>" +
          "</button>"
      )
      .join("");
    bodyEl.querySelectorAll(".settings-entry").forEach((el) => {
      el.addEventListener("click", () => {
        if (el.dataset.view === "sources") {
          window.location.href = "/sources";
          return;
        }
        showView(el.dataset.view);
      });
    });
  }

  /* ---- 访问认证 ---- */
  function renderAuth() {
    bodyEl.innerHTML = '<p class="muted">加载中…</p>';
    api("/api/auth/status")
      .then((status) => {
        if (status.auth_enabled) {
          bodyEl.innerHTML =
            '<div class="card"><div class="card-body">' +
              '<p class="auth-note">密码设置属于访问认证区，不随普通设置同步；清除密码后回到无认证直开状态。</p>' +
              '<form id="password-change-form">' +
                '<div class="form-row"><label class="form-label" for="password-current">当前密码</label>' +
                '<input id="password-current" class="input" type="password" autocomplete="current-password"></div>' +
                '<div class="form-row"><label class="form-label" for="password-new">新密码（至少 8 位）</label>' +
                '<input id="password-new" class="input" type="password" autocomplete="new-password"></div>' +
                '<div class="auth-actions">' +
                  '<button class="btn btn-primary" type="submit">修改密码</button>' +
                  '<button id="password-clear" class="btn btn-outline" type="button">清除密码</button>' +
                "</div>" +
              "</form>" +
            "</div></div>";
          const currentInput = bodyEl.querySelector("#password-current");
          const newInput = bodyEl.querySelector("#password-new");
          bodyEl.querySelector("#password-change-form").addEventListener("submit", async (event) => {
            event.preventDefault();
            const ok = await postPassword(
              { current_password: currentInput.value, new_password: newInput.value },
              "已修改密码，请重新登录",
            );
            if (ok) setTimeout(() => { location.href = "/login"; }, 800);
          });
          bodyEl.querySelector("#password-clear").addEventListener("click", async () => {
            if (!currentInput.value) {
              toast("请输入当前密码", "error");
              return;
            }
            const ok = await postPassword(
              { current_password: currentInput.value },
              "已清除密码",
            );
            if (ok) setTimeout(() => location.reload(), 800);
          });
          return;
        }
        bodyEl.innerHTML =
          '<div class="card"><div class="card-body">' +
            '<form id="password-setup-form">' +
              '<div class="form-row"><label class="form-label" for="password-new">密码（至少 8 位）</label>' +
              '<input id="password-new" class="input" type="password" autocomplete="new-password"></div>' +
              '<div class="form-row"><label class="form-label" for="password-confirm">确认密码</label>' +
              '<input id="password-confirm" class="input" type="password" autocomplete="new-password"></div>' +
              '<div class="auth-actions">' +
                '<button class="btn btn-primary" type="submit">设置密码</button>' +
              "</div>" +
            "</form>" +
          "</div></div>";
        bodyEl.querySelector("#password-setup-form").addEventListener("submit", async (event) => {
          event.preventDefault();
          const password = bodyEl.querySelector("#password-new").value;
          const confirm = bodyEl.querySelector("#password-confirm").value;
          if (password !== confirm) {
            toast("两次输入的密码不一致", "error");
            return;
          }
          const ok = await postPassword({ new_password: password }, "已设置密码");
          if (!ok) return;
          try {
            await api("/api/auth/login", {
              method: "POST",
              body: JSON.stringify({ password }),
            });
          } catch (_error) {
            /* 登录失败仍回登录页，由用户手动登录 */
          }
          setTimeout(() => { location.href = "/icons"; }, 300);
        });
      })
      .catch((error) => {
        bodyEl.innerHTML = '<p class="muted">加载失败：' + escapeHtml(error.message) + "</p>";
      });
  }

  async function postPassword(payload, okMessage) {
    try {
      await api("/api/settings/password", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      toast(okMessage);
      return true;
    } catch (error) {
      toast(error.message, "error");
      return false;
    }
  }

  /* ---- 普通设置 ---- */
  function renderGeneral() {
    bodyEl.innerHTML =
      '<div class="card"><div class="card-body">' +
        '<form id="settings-form">' +
          '<div class="form-row"><label class="form-label" for="sync-retention">同步记录保留上限（10–1000）</label>' +
          '<input id="sync-retention" class="input" type="number" min="10" max="1000"></div>' +
          '<div class="form-row"><label class="form-label" for="notification-retention">通知保留上限（10–100000）</label>' +
          '<input id="notification-retention" class="input" type="number" min="10" max="100000"></div>' +
          '<div class="form-row"><label class="form-label" for="sync-interval">自动同步间隔（1–168 小时）</label>' +
          '<input id="sync-interval" class="input" type="number" min="1" max="168"></div>' +
          '<div class="form-row"><label class="form-label" for="sync-concurrency">自动同步并发上限</label>' +
          '<input id="sync-concurrency" class="input" type="number" min="1"></div>' +
          '<div class="form-row"><label class="form-label" for="copy-mode">默认复制模式</label>' +
          '<select id="copy-mode" class="select"><option value="id">ID 链接</option><option value="path">路径链接</option></select></div>' +
          '<div class="form-row" id="ext-row"><label class="form-label" for="copy-ext">ID 链接带扩展名</label>' +
          '<label class="switch-label"><input id="copy-ext" class="input switch" type="checkbox"> 复制时包含文件扩展名</label></div>' +
          '<div class="form-row"><label class="form-label" for="custom-url">自定义复制地址（可选）</label>' +
          '<input id="custom-url" class="input" type="text" placeholder="https://icons.example.com"></div>' +
          '<div class="form-row"><label class="form-label" for="sync-proxy">同步代理地址（可选，支持 http/https/socks5/socks5h）</label>' +
          '<input id="sync-proxy" class="input" type="password" autocomplete="off" placeholder="socks5://host:port"></div>' +
          '<div class="form-row"><label class="form-label" for="theme-mode">主题模式</label>' +
          '<select id="theme-mode" class="select"><option value="system">跟随系统</option><option value="dark">深色</option><option value="light">浅色</option></select></div>' +
          '<div class="auth-actions"><button class="btn btn-primary" type="submit">保存设置</button></div>' +
        "</form>" +
      "</div></div>";

    const form = bodyEl.querySelector("#settings-form");
    const copyMode = bodyEl.querySelector("#copy-mode");
    const extRow = bodyEl.querySelector("#ext-row");

    function updateExtVisibility() {
      extRow.hidden = copyMode.value !== "id";
    }

    api("/api/settings")
      .then((data) => {
        bodyEl.querySelector("#sync-retention").value = data.sync_record_retention_limit;
        bodyEl.querySelector("#notification-retention").value = data.notification_retention_limit;
        bodyEl.querySelector("#sync-interval").value = data.auto_sync_interval_hours;
        bodyEl.querySelector("#sync-concurrency").value = data.max_concurrent_syncs;
        copyMode.value = data.default_copy_link_mode;
        bodyEl.querySelector("#copy-ext").checked = data.default_id_link_include_extension;
        bodyEl.querySelector("#custom-url").value = data.custom_copy_url || "";
        bodyEl.querySelector("#sync-proxy").value = data.sync_proxy_url || "";
        bodyEl.querySelector("#theme-mode").value = data.theme_mode;
        updateExtVisibility();
      })
      .catch((error) => toast(error.message, "error"));

    copyMode.addEventListener("change", updateExtVisibility);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const payload = {
        sync_record_retention_limit: Number(bodyEl.querySelector("#sync-retention").value),
        notification_retention_limit: Number(bodyEl.querySelector("#notification-retention").value),
        auto_sync_interval_hours: Number(bodyEl.querySelector("#sync-interval").value),
        max_concurrent_syncs: Number(bodyEl.querySelector("#sync-concurrency").value),
        default_copy_link_mode: copyMode.value,
        default_id_link_include_extension: bodyEl.querySelector("#copy-ext").checked,
        theme_mode: bodyEl.querySelector("#theme-mode").value,
        custom_copy_url: bodyEl.querySelector("#custom-url").value.trim() || null,
        sync_proxy_url: bodyEl.querySelector("#sync-proxy").value.trim() || null,
      };
      try {
        await api("/api/settings", { method: "PATCH", body: JSON.stringify(payload) });
        toast("设置已保存");
        setTimeout(() => location.reload(), 400);
      } catch (error) {
        toast(error.message, "error");
      }
    });
  }

  /* ---- 通知历史 ---- */
  function renderNotificationsHistory() {
    const container = document.createElement("div");
    bodyEl.innerHTML = "";
    bodyEl.appendChild(container);
    container.innerHTML = '<p class="muted">加载中…</p>';
    window.NotificationsHistory.render(container, (detail) => {
      bodyEl.innerHTML =
        '<div class="card"><div class="card-body">' +
          '<pre class="log-detail">' + escapeHtml(detail) + "</pre>" +
        "</div></div>" +
        '<div style="margin-top:12px">' +
          '<button id="history-log-back" class="btn btn-outline" type="button">返回通知历史</button>' +
        "</div>";
      bodyEl.querySelector("#history-log-back").addEventListener("click", renderNotificationsHistory);
    });
  }

  /* ---- 独立设置页（/settings）：Browser Extension Access（Phase S 复查 9.6） ---- */
  const beSave = document.getElementById("be-save");
  if (beSave) {
    const beEnabled = document.getElementById("be-enabled");
    const bePassword = document.getElementById("be-password");
    const beStatus = document.getElementById("be-status");
    const beClear = document.getElementById("be-clear");
    const renderStatus = (status) => {
      beEnabled.checked = status.enabled;
      beStatus.textContent =
        "当前状态：" + (status.enabled ? "已启用" : "未启用") +
        "；扩展密码：" + (status.has_password ? "已设置" : "未设置");
    };
    api("/api/extensions/browser-access")
      .then(renderStatus)
      .catch((error) => {
        beStatus.textContent = "读取状态失败：" + (error.message || "未知错误");
      });
    beSave.addEventListener("click", async () => {
      const body = { enabled: beEnabled.checked };
      const password = bePassword.value.trim();
      if (password) body.password = password;
      try {
        const status = await api("/api/extensions/browser-access", {
          method: "POST",
          body: JSON.stringify(body),
        });
        bePassword.value = "";
        renderStatus(status);
        toast("已保存");
      } catch (error) {
        toast(error.message, "error");
      }
    });
    beClear.addEventListener("click", async () => {
      try {
        const status = await api("/api/extensions/browser-access", {
          method: "POST",
          body: JSON.stringify({ password: "" }),
        });
        renderStatus(status);
        toast("已清除密码");
      } catch (error) {
        toast(error.message, "error");
      }
    });
  }

  if (settingsButton) {
    settingsButton.addEventListener("click", openSettings);
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
})();
