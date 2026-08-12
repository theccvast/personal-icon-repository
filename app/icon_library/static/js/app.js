/* 管理界面共享脚本（批次 8）：主题、请求封装、toast、弹层、右键菜单。 */

(function () {
  "use strict";

  /* ---- 主题 ---- */
  function applyTheme(theme) {
    const resolved = theme === "system"
      ? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light")
      : theme;
    document.documentElement.setAttribute("data-theme", resolved);
  }
  const savedTheme = window.APP && window.APP.theme ? window.APP.theme : "system";
  applyTheme(savedTheme);
  const toggle = document.getElementById("theme-toggle");
  if (toggle) {
    /* 快捷入口只在 dark/light 间临时切换当前页面，不保存（PRD 8.9）；
       刷新/导航后由服务端注入的持久化 theme_mode 决定。 */
    toggle.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme");
      const next = current === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
    });
  }

  /* ---- 请求封装 ---- */
  async function api(path, options) {
    const isForm = options && options.body instanceof FormData;
    const response = await fetch(path, {
      headers: !isForm && options && options.body
        ? { "Content-Type": "application/json" }
        : undefined,
      ...options,
    });
    if (response.status === 204) return null;
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      if (response.status === 401 && window.location.pathname !== "/login") {
        window.location.href = "/login";
      }
      const error = new Error(
        (body.error && body.error.message) || "请求失败"
      );
      error.code = body.error && body.error.code;
      error.details = body.error && body.error.details;
      throw error;
    }
    return body;
  }

  /* ---- Toast ---- */
  function toast(message, kind) {
    const root = document.getElementById("toast-root");
    const el = document.createElement("div");
    el.className = "toast" + (kind === "error" ? " toast-error" : "");
    el.textContent = message;
    root.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 200ms";
      setTimeout(() => el.remove(), 220);
    }, 2600);
  }

  /* ---- 弹层 ---- */
  function openModal(html) {
    const root = document.getElementById("modal-root");
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay";
    overlay.innerHTML =
      '<div class="modal">' + html + "</div>";
    overlay.addEventListener("click", (event) => {
      if (event.target === overlay) closeModal();
    });
    root.appendChild(overlay);
    syncBodyLock();
    return overlay;
  }

  function closeModal() {
    const root = document.getElementById("modal-root");
    const overlays = root.querySelectorAll(".modal-overlay");
    if (overlays.length) overlays[overlays.length - 1].remove();
    syncBodyLock();
  }

  /* 弹窗打开时锁定底层页面滚动，全部关闭后恢复（防滚动穿透）。 */
  function syncBodyLock() {
    const root = document.getElementById("modal-root");
    const hasModal = root ? root.querySelector(".modal-overlay") !== null : false;
    const upload = document.getElementById("upload-modal");
    const hasUpload = upload ? !upload.hidden : false;
    document.body.classList.toggle("modal-lock", hasModal || hasUpload);
  }

  /* ---- 气泡弹窗（通知下拉等） ---- */
  let bubbleOutsideHandler = null;

  function openBubble(anchor, html) {
    closeBubble();
    const bubble = document.createElement("div");
    bubble.className = "bubble-pop";
    bubble.innerHTML = html;
    document.body.appendChild(bubble);
    const rect = anchor.getBoundingClientRect();
    bubble.style.top = (rect.bottom + 8) + "px";
    bubble.style.right = (window.innerWidth - rect.right) + "px";
    bubble.addEventListener("click", (event) => event.stopPropagation());
    bubbleOutsideHandler = (event) => {
      if (!bubble.contains(event.target)) closeBubble();
    };
    setTimeout(() => document.addEventListener("click", bubbleOutsideHandler, true), 0);
    return bubble;
  }

  function closeBubble() {
    const bubble = document.querySelector(".bubble-pop");
    if (bubble) bubble.remove();
    if (bubbleOutsideHandler) {
      document.removeEventListener("click", bubbleOutsideHandler, true);
      bubbleOutsideHandler = null;
    }
  }

  function confirmDialog({ title, message, confirmText, danger }) {
    return new Promise((resolve) => {
      const overlay = openModal(
        '<div class="modal-header"><h3 class="modal-title"></h3>' +
          '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
          '<div class="modal-body"></div>' +
          '<div class="modal-footer">' +
          '<button class="btn btn-outline modal-cancel" type="button">取消</button>' +
          '<button class="btn modal-confirm" type="button"></button>' +
          "</div>"
      );
      overlay.querySelector(".modal-title").textContent = title;
      overlay.querySelector(".modal-body").textContent = message;
      const confirmBtn = overlay.querySelector(".modal-confirm");
      confirmBtn.textContent = confirmText || "确定";
      if (danger) confirmBtn.classList.add("btn-danger");
      else confirmBtn.classList.add("btn-primary");
      const done = (value) => { closeModal(); resolve(value); };
      overlay.querySelector(".modal-cancel").addEventListener("click", () => done(false));
      overlay.querySelector(".modal-close").addEventListener("click", () => done(false));
      confirmBtn.addEventListener("click", () => done(true));
    });
  }

  /* ---- 同步目录选择弹窗（添加 Library 第二步 / 详情页添加目录共用） ---- */
  function openDirPicker({ sourceUrl, branch, initialDirs, title, confirmText, onSubmit }) {
    const overlay = openModal(
      '<div class="modal-header"><h3 class="modal-title">' + title + '</h3>' +
        '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
        '<div class="modal-body">' +
        '<div id="dir-picker-status" class="form-label">正在读取远端目录…</div>' +
        '<div id="dir-picker-list" class="dir-picker-list"></div>' +
        '</div>' +
        '<div class="modal-footer">' +
        '<button class="btn btn-outline modal-cancel" type="button">取消</button>' +
        '<button class="btn btn-primary modal-confirm" type="button">' + confirmText + '</button>' +
        '</div>'
    );
    const close = () => closeModal();
    overlay.querySelector(".modal-close").addEventListener("click", close);
    overlay.querySelector(".modal-cancel").addEventListener("click", close);
    const statusEl = overlay.querySelector("#dir-picker-status");
    const listEl = overlay.querySelector("#dir-picker-list");
    const confirmBtn = overlay.querySelector(".modal-confirm");
    const locked = new Set(initialDirs || []);
    confirmBtn.disabled = true;
    function loadDirectories() {
      confirmBtn.disabled = true;
      statusEl.textContent = "正在读取远端目录…（网络较慢时可能需要较长时间）";
      listEl.innerHTML = "";
      api("/api/libraries/remote-dirs", {
        method: "POST",
        body: JSON.stringify({ source_url: sourceUrl, branch }),
      })
        .then((data) => {
          statusEl.textContent = "请勾选需要同步的目录（至少一个）";
          if (!data.directories.length) {
            listEl.innerHTML = '<span class="muted">远端仓库没有子目录</span>';
            return;
          }
          listEl.innerHTML = data.directories
            .map((name) => {
              const isLocked = locked.has(name);
              return (
                '<label class="dir-picker-item">' +
                  '<input type="checkbox" value="' + escapeHtml(name) + '"' +
                  (isLocked ? " checked disabled" : "") + ">" +
                  "<span>" + escapeHtml(name) + (isLocked ? "（已选）" : "") + "</span>" +
                "</label>"
              );
            })
            .join("");
          refresh();
        })
        .catch((error) => {
          const message = (error && error.message) || "未知错误";
          statusEl.textContent = "读取远端目录失败：" + message;
          listEl.innerHTML =
            '<button id="dir-picker-retry" class="btn btn-outline btn-sm" type="button">重试</button>';
          overlay.querySelector("#dir-picker-retry").addEventListener("click", loadDirectories);
          toast(message, "error");
        });
    }
    function refresh() {
      const checked = listEl.querySelectorAll("input[type=checkbox]:checked").length;
      confirmBtn.disabled = checked === 0;
    }
    listEl.addEventListener("change", refresh);
    loadDirectories();
    confirmBtn.addEventListener("click", async () => {
      const checked = Array.from(
        listEl.querySelectorAll("input[type=checkbox]:checked")
      ).map((input) => input.value);
      if (checked.length === 0) {
        toast("请至少选择一个目录", "error");
        return;
      }
      const added = checked.filter((name) => !locked.has(name));
      try {
        const result = await onSubmit(checked, added);
        if (result !== false) close();
      } catch (error) {
        toast(error.message, "error");
      }
    });
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  /* ---- 右键菜单 ---- */
  function showContextMenu(event, items) {
    hideContextMenu();
    const menu = document.createElement("div");
    menu.className = "context-menu";
    for (const item of items) {
      if (item.separator) {
        const sep = document.createElement("div");
        sep.className = "context-menu-separator";
        menu.appendChild(sep);
        continue;
      }
      const button = document.createElement("button");
      button.type = "button";
      button.className = "context-menu-item";
      if (item.svg) {
        const icon = document.createElement("span");
        icon.innerHTML = item.svg;
        button.appendChild(icon);
      }
      button.appendChild(document.createTextNode(item.label));
      button.addEventListener("click", () => {
        hideContextMenu();
        item.action();
      });
      menu.appendChild(button);
    }
    document.body.appendChild(menu);
    const rect = menu.getBoundingClientRect();
    const left = Math.min(event.clientX, window.innerWidth - rect.width - 8);
    const top = Math.min(event.clientY, window.innerHeight - rect.height - 8);
    menu.style.left = left + "px";
    menu.style.top = top + "px";
    document.addEventListener("click", hideContextMenu, true);
    document.addEventListener("contextmenu", hideContextMenu, true);
  }

  function hideContextMenu() {
    const menu = document.querySelector(".context-menu");
    if (menu) menu.remove();
    document.removeEventListener("click", hideContextMenu, true);
    document.removeEventListener("contextmenu", hideContextMenu, true);
  }

  /* ---- 同步事件流（PRD 13.4）：阶段变化广播全局事件，供角标与弹窗刷新 ---- */
  if (document.getElementById("notifications-button")) {
    const source = new EventSource("/api/sync/stream");
    source.addEventListener("phase", () => {
      let detail = null;
      try {
        detail = JSON.parse(event.data || "null");
      } catch (_error) {
        detail = null;
      }
      document.dispatchEvent(new CustomEvent("sync-event", { detail }));
    });
    source.addEventListener("open", () => {
      document.dispatchEvent(new CustomEvent("sync-event"));
    });
  }

  /* ---- 导出 ---- */
  window.App = {
    api, toast, openModal, closeModal, syncBodyLock, confirmDialog, openDirPicker,
    openBubble, closeBubble,
    showContextMenu, hideContextMenu,
  };
})();
