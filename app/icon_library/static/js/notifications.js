/* 通知页（Phase R、R-011）。 */
(function () {
  "use strict";
  const { api, toast } = window.App;
  const listEl = document.getElementById("notification-list");
  const pagerEl = document.getElementById("notification-pager");
  const markAll = document.getElementById("mark-all-read");
  const pageSize = 50;
  let page = 1;

  function escapeHtml(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;" }[c])); }

  function queryString(unread) {
    const params = new URLSearchParams();
    if (unread) params.set("unread", "1");
    if (page > 1) params.set("offset", (page - 1) * pageSize);
    const qs = params.toString();
    return qs ? "?" + qs : "";
  }

  async function load() {
    const unread = new URLSearchParams(window.location.search).get("unread") === "1";
    const data = await api("/api/notifications" + queryString(unread));
    const total = data.total || 0;
    if ((data.items || []).length === 0 && page > 1) {
      const pages = Math.max(1, Math.ceil(total / pageSize));
      if (page > pages) { page = pages; return load(); }
    }
    if (!(data.items || []).length) {
      listEl.innerHTML = '<p class="muted">暂无通知</p>';
      renderPager(0);
      return;
    }
    listEl.innerHTML = data.items.map((item) => `
      <div class="card"><div class="card-pad">
        <div>${item.is_read ? "" : '<span class="badge">未读</span> '}<strong>${escapeHtml(item.event_type)}</strong> · ${escapeHtml(item.category)}</div>
        <div class="muted">${item.result_code ? escapeHtml(item.result_code) + " · " : ""}${new Date(item.created_at).toLocaleString()}</div>
        <div class="detail-actions">${item.is_read ? "" : '<button class="btn btn-outline btn-sm" data-id="' + item.id + '">标为已读</button>'}</div>
      </div></div>`).join("");
    renderPager(total);
  }

  function renderPager(total) {
    if (!pagerEl) return;
    const pages = Math.max(1, Math.ceil(total / pageSize));
    pagerEl.innerHTML =
      '<button id="notif-prev" class="btn btn-outline btn-sm" type="button"' + (page <= 1 ? " disabled" : "") + '>上一页</button>' +
      '<span class="muted" style="margin:0 8px">第 ' + page + ' / ' + pages + ' 页 · 共 ' + total + ' 条</span>' +
      '<button id="notif-next" class="btn btn-outline btn-sm" type="button"' + (page >= pages || total === 0 ? " disabled" : "") + '>下一页</button>';
  }

  pagerEl.addEventListener("click", (event) => {
    if (event.target.id === "notif-prev" && page > 1) { page -= 1; load(); }
    if (event.target.id === "notif-next") { page += 1; load(); }
  });

  listEl.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-id]");
    if (!btn) return;
    await api("/api/notifications/" + btn.dataset.id + "/read", { method: "POST" });
    toast("已读");
    load();
  });
  markAll.addEventListener("click", async () => {
    await api("/api/notifications/read-all", { method: "POST" });
    toast("全部已读");
    load();
  });

  load();
})();
