/* 通知页（Phase R、R-011）。 */
(function () {
  "use strict";
  const { api, toast } = window.App;
  const listEl = document.getElementById("notification-list");
  const markAll = document.getElementById("mark-all-read");

  function escapeHtml(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;" }[c])); }

  async function load() {
    const unread = new URLSearchParams(window.location.search).get("unread") === "1";
    const data = await api("/api/notifications" + (unread ? "?unread=1" : ""));
    if (!(data.items || []).length) { listEl.innerHTML = '<p class="muted">暂无通知</p>'; return; }
    listEl.innerHTML = data.items.map((item) => `
      <div class="card"><div class="card-pad">
        <div>${item.is_read ? "" : '<span class="badge">未读</span> '}<strong>${escapeHtml(item.event_type)}</strong> · ${escapeHtml(item.category)}</div>
        <div class="muted">${item.result_code ? escapeHtml(item.result_code) + " · " : ""}${new Date(item.created_at).toLocaleString()}</div>
        <div class="detail-actions">${item.is_read ? "" : '<button class="btn btn-outline btn-sm" data-id="' + item.id + '">标为已读</button>'}</div>
      </div></div>`).join("");
  }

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
