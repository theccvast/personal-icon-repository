/* 待处理（PRD 7.6、批次 11 改造）：图标管理页大弹窗 + 数量角标。 */
(function () {
  "use strict";
  const { api, toast, openModal, closeModal } = window.App;

  const button = document.getElementById("pending-button");
  const badge = document.getElementById("pending-badge");
  const IDENTITY_STATUS_LABELS = {
    missing: "身份文件缺失",
    corrupt: "身份文件损坏",
    mismatch: "身份文件不匹配",
  };

  function timeText(unix) {
    if (!unix) return "—";
    return new Date(unix * 1000).toLocaleString();
  }

  function typeBadge(type) {
    if (type === "remote_deleted") {
      return '<span class="badge badge-warning">远端先删</span>';
    }
    if (type === "identity") {
      return '<span class="badge badge-danger">身份文件异常</span>';
    }
    return '<span class="badge badge-danger">路径复用冲突</span>';
  }

  function actionButtons(item) {
    if (item.type === "remote_deleted") {
      return (
        '<button class="btn btn-outline btn-sm action-resolve" data-action="keep" type="button">保留</button>' +
        '<button class="btn btn-ghost btn-sm action-resolve" data-action="delete" type="button">删除</button>'
      );
    }
    if (item.type === "identity") {
      return (
        '<button class="btn btn-primary btn-sm action-resolve" data-action="repair" type="button">修复</button>'
      );
    }
    return (
      '<button class="btn btn-outline btn-sm action-resolve" data-action="ignore_new" type="button">忽略新版本</button>' +
      '<button class="btn btn-ghost btn-sm action-resolve" data-action="accept" type="button">接受新版本</button>'
    );
  }

  function detailText(item) {
    if (item.type === "remote_deleted") {
      return "远端已删除该图标，请决定保留或删除";
    }
    if (item.type === "identity") {
      const label = IDENTITY_STATUS_LABELS[item.status] || "身份文件异常";
      return label + "，可一键重建修复";
    }
    return "远端同路径内容已变化，请决定忽略新版本或接受新版本";
  }

  function renderGroups(container, items) {
    container.innerHTML = "";
    const byLibrary = new Map();
    for (const item of items) {
      if (!byLibrary.has(item.library_name)) {
        byLibrary.set(item.library_name, []);
      }
      byLibrary.get(item.library_name).push(item);
    }
    if (byLibrary.size === 0) {
      container.innerHTML =
        '<div class="empty-state" style="padding:32px 0">' +
          "<p>没有待处理事项</p></div>";
      return;
    }
    for (const [libraryName, list] of byLibrary) {
      const card = document.createElement("div");
      card.className = "card";
      card.innerHTML =
        '<div class="card-header-row" style="padding:12px 16px">' +
          "<h2 class=\"card-title\">" + escapeHtml(libraryName) + "</h2>" +
          '<span class="badge">' + list.length + " 项</span>" +
        "</div>";
      for (const item of list) {
        const row = document.createElement("div");
        row.className = "pending-item";
        row.dataset.id = item.id;
        row.innerHTML =
          '<div class="pending-item-info">' +
            typeBadge(item.type) +
            '<span class="pending-name">' + pendingName(item) + "</span>" +
            '<span class="pending-path">' + escapeHtml(item.source_path) + "</span>" +
            '<span class="pending-meta">' + detailText(item) +
              " · 检测时间：" + timeText(item.last_seen_at || item.detected_at) + "</span>" +
          "</div>" +
          '<div class="pending-actions">' + actionButtons(item) + "</div>";
        card.appendChild(row);
      }
      container.appendChild(card);
    }
  }

  function pendingName(item) {
    if (item.type === "identity") {
      return escapeHtml(IDENTITY_STATUS_LABELS[item.status] || "身份文件异常");
    }
    return escapeHtml(item.display_name || item.source_path);
  }

  function openPendingModal() {
    const overlay = openModal(
      '<div class="modal-header"><h3 class="modal-title">待处理</h3>' +
        '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
        '<div class="modal-body modal-body-scroll" id="pending-modal-body">加载中…</div>' +
        '<div class="modal-footer">' +
        '<button class="btn btn-outline modal-close" type="button">关闭</button>' +
        "</div>"
    );
    overlay.querySelector(".modal").classList.add("modal-lg");
    overlay.querySelectorAll(".modal-close").forEach((el) =>
      el.addEventListener("click", closeModal)
    );
    const bodyEl = overlay.querySelector("#pending-modal-body");

    function load() {
      api("/api/pending")
        .then((data) => renderGroups(bodyEl, data.items))
        .catch((error) => {
          bodyEl.textContent = "加载失败：" + (error.message || "未知错误");
        });
    }

    bodyEl.addEventListener("click", async (event) => {
      const resolveButton = event.target.closest(".action-resolve");
      if (!resolveButton) return;
      const row = resolveButton.closest(".pending-item");
      const id = row.dataset.id;
      const action = resolveButton.dataset.action;
      try {
        await api("/api/pending/" + encodeURIComponent(id) + "/resolve", {
          method: "POST",
          body: JSON.stringify({ action }),
        });
        toast(
          action === "accept" ? "已接受新版本，已触发同步"
            : action === "repair" ? "身份文件已重建"
            : "已处理"
        );
        load();
        refreshBadge();
      } catch (error) {
        toast(error.message, "error");
      }
    });

    load();
  }

  async function refreshBadge() {
    if (!badge) return;
    try {
      const body = await api("/api/pending");
      badge.hidden = body.items.length === 0;
      badge.textContent = body.items.length > 99
        ? "99+" : String(body.items.length);
    } catch (_error) {
      /* 角标刷新失败不打扰用户 */
    }
  }

  if (button) {
    button.addEventListener("click", openPendingModal);
  }

  document.addEventListener("sync-event", refreshBadge);
  refreshBadge();

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
})();
