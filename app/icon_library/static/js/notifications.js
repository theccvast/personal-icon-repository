/* 通知（PRD 7.7、8.8.2、批次 11 改造）：图标管理页气泡弹窗 + 日志查看 + 设置内历史回顾。 */
(function () {
  "use strict";
  const { api, toast, openModal, closeModal, openBubble } = window.App;

  const button = document.getElementById("notifications-button");
  const badge = document.getElementById("notifications-badge");

  const KIND_LABELS = {
    sync_failed: "同步失败",
    sync_conflict: "同步冲突",
    identity_file_error: "身份文件异常",
    core_error: "核心异常",
  };

  function kindBadge(kind) {
    const label = KIND_LABELS[kind] || kind;
    const tone = kind === "sync_conflict" || kind === "identity_file_error"
      ? "badge-warning"
      : kind === "core_error" ? "badge-danger" : "badge-primary";
    return '<span class="badge ' + tone + '">' + escapeHtml(label) + "</span>";
  }

  function timeText(unix) {
    if (!unix) return "—";
    return new Date(unix * 1000).toLocaleString();
  }

  function libraryLabel(item) {
    if (!item.library_name) return item.library_id ? escapeHtml(item.library_id) : "";
    return escapeHtml(item.library_name) + (item.library_deleted ? "（已删除）" : "");
  }

  async function refreshBadge() {
    if (!badge) return;
    try {
      const body = await api("/api/notifications?unread=1&limit=1");
      badge.hidden = body.total === 0;
      badge.textContent = body.total > 99 ? "99+" : String(body.total);
    } catch (_error) {
      /* 角标刷新失败不打扰用户 */
    }
  }

  function openLogDetail(detail) {
    const overlay = openModal(
      '<div class="modal-header"><h3 class="modal-title">同步失败日志</h3>' +
        '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
        '<div class="modal-body"><pre class="log-detail">' +
        escapeHtml(detail) + "</pre></div>" +
        '<div class="modal-footer"><button class="btn btn-outline modal-close" type="button">关闭</button></div>'
    );
    overlay.querySelectorAll(".modal-close").forEach((el) =>
      el.addEventListener("click", closeModal)
    );
  }

  function rowHtml(item) {
    return (
      '<div class="notification-item" data-id="' + item.id + '">' +
        '<div class="notification-row">' +
          kindBadge(item.kind) +
          '<div class="notification-body">' +
            '<div class="notification-summary">' + escapeHtml(item.summary) + "</div>" +
            '<div class="notification-meta">' +
              ((item.library_name || item.library_id) ? libraryLabel(item) + " · " : "") +
              timeText(item.created_at) +
            "</div>" +
          "</div>" +
          '<div class="notification-actions">' +
            (item.detail
              ? '<button class="btn btn-outline btn-sm action-log" type="button">日志</button>'
              : "") +
            '<button class="btn btn-outline btn-sm action-read" type="button">标记已读</button>' +
          "</div>" +
        "</div>" +
      "</div>"
    );
  }

  /* 未读通知列表：气泡与窄屏全屏页共用同一套加载/交互逻辑。 */
  function bindUnreadList({ root, list, readAll, close }) {
    function showEmpty() {
      list.innerHTML =
        '<div class="empty-state" style="padding:24px 0"><p>暂无未读通知</p></div>';
    }

    api("/api/notifications?unread=1&limit=50")
      .then((body) => {
        if (body.items.length === 0) {
          showEmpty();
          return;
        }
        list.innerHTML = body.items.map(rowHtml).join("");
      })
      .catch((error) => {
        list.textContent = "加载失败：" + (error.message || "未知错误");
      });

    readAll.addEventListener("click", async () => {
      try {
        await api("/api/notifications/read-all", { method: "POST" });
        close();
        refreshBadge();
        toast("已全部标记已读");
      } catch (error) {
        toast(error.message, "error");
      }
    });

    root.addEventListener("click", async (event) => {
      const readButton = event.target.closest(".action-read");
      if (readButton) {
        const row = readButton.closest(".notification-item");
        const id = row.dataset.id;
        try {
          await api("/api/notifications/" + id + "/read", { method: "POST" });
          row.remove();
          refreshBadge();
          if (!list.querySelector(".notification-item")) showEmpty();
        } catch (error) {
          toast(error.message, "error");
        }
        return;
      }
      const logButton = event.target.closest(".action-log");
      if (logButton) {
        const row = logButton.closest(".notification-item");
        const item = await api("/api/notifications?unread=1&limit=200")
          .then((body) =>
            body.items.find((entry) => String(entry.id) === row.dataset.id)
          );
        if (item && item.detail) openLogDetail(item.detail);
        return;
      }
    });
  }

  function renderBubble() {
    const bubble = openBubble(
      button,
      '<div class="bubble-header">' +
        "<span>通知</span>" +
        '<button class="btn btn-ghost btn-sm bubble-close" type="button">×</button>' +
        "</div>" +
        '<div class="bubble-body" id="notification-bubble-list">加载中…</div>' +
        '<div class="bubble-footer">' +
        '<button id="bubble-read-all" class="btn btn-outline btn-sm" type="button">全部标记已读</button>' +
        "</div>"
    );
    const list = bubble.querySelector("#notification-bubble-list");
    bubble.querySelector(".bubble-close").addEventListener("click", () => {
      window.App.closeBubble();
    });
    bindUnreadList({
      root: bubble,
      list: list,
      readAll: bubble.querySelector("#bubble-read-all"),
      close: () => window.App.closeBubble(),
    });
  }

  /* 窄屏（≤767px，与设置/待处理全屏断点一致）：通知改为全屏页形态。 */
  function renderFullscreen() {
    const overlay = openModal(
      '<div class="modal-header"><h3 class="modal-title">通知</h3>' +
        '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
        '<div class="modal-body modal-body-scroll" id="notification-modal-list">加载中…</div>' +
        '<div class="modal-footer">' +
        '<button id="notification-read-all" class="btn btn-outline btn-sm" type="button">全部标记已读</button>' +
        "</div>"
    );
    overlay.querySelector(".modal").classList.add("modal-lg");
    overlay.querySelectorAll(".modal-close").forEach((el) =>
      el.addEventListener("click", closeModal)
    );
    const list = overlay.querySelector("#notification-modal-list");
    bindUnreadList({
      root: list,
      list: list,
      readAll: overlay.querySelector("#notification-read-all"),
      close: closeModal,
    });
  }

  if (button) {
    button.addEventListener("click", () => {
      if (document.querySelector(".bubble-pop")) {
        window.App.closeBubble();
      } else if (window.innerWidth <= 767) {
        renderFullscreen();
      } else {
        renderBubble();
      }
    });
  }

  /* ---- 设置内历史回顾（只读 + 查看日志） ---- */
  async function renderHistory(container, onLog) {
    container.innerHTML = '<p class="muted">加载中…</p>';
    try {
      const body = await api("/api/notifications?limit=200");
      if (body.items.length === 0) {
        container.innerHTML = '<p class="muted">暂无通知</p>';
        return;
      }
      container.innerHTML =
        '<div class="card"><div class="card-body" style="padding:0">' +
        body.items
          .map(
            (item) =>
              '<div class="notification-item">' +
                '<div class="notification-row">' +
                  kindBadge(item.kind) +
                  '<div class="notification-body">' +
                    '<div class="notification-summary">' + escapeHtml(item.summary) + "</div>" +
                    '<div class="notification-meta">' +
                      ((item.library_name || item.library_id) ? libraryLabel(item) + " · " : "") +
                      timeText(item.created_at) +
                      (item.read_at ? " · 已读" : " · 未读") +
                    "</div>" +
                  "</div>" +
                  (item.detail
                    ? '<button class="btn btn-outline btn-sm action-history-log" type="button">日志</button>'
                    : "") +
                "</div>" +
              "</div>"
          )
          .join("") +
        "</div></div>";
      container.querySelectorAll(".action-history-log").forEach((el, index) => {
        el.dataset.index = index;
        el.addEventListener("click", () => {
          const item = body.items[Number(el.dataset.index)];
          if (item && item.detail) {
            if (onLog) onLog(item.detail);
            else openLogDetail(item.detail);
          }
        });
      });
    } catch (error) {
      container.innerHTML =
        '<p class="muted">加载失败：' + escapeHtml(error.message) + "</p>";
    }
  }

  window.NotificationsHistory = { render: renderHistory };

  document.addEventListener("sync-event", refreshBadge);
  refreshBadge();

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
})();
