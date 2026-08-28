/* 待处理页（Phase R、R-010）。 */
(function () {
  "use strict";
  const { api, toast } = window.App;
  const listEl = document.getElementById("pending-list");

  function escapeHtml(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;" }[c])); }

  async function load() {
    const data = await api("/api/pending");
    if (!(data.items || []).length) { listEl.innerHTML = '<p class="muted">暂无待处理事项</p>'; return; }
    listEl.innerHTML = data.items.map((item) => `
      <div class="card"><div class="card-pad">
        <strong>${escapeHtml(item.kind)}</strong> · ${escapeHtml(item.issue_key)}
        <div class="muted">尝试 ${item.attempt_count} 次${item.last_error ? " · " + escapeHtml(item.last_error) : ""}</div>
        <div class="detail-actions">
          ${(item.actions || []).map((action) =>
            action === "upload_replace"
              ? '<input class="input" type="file" data-upload-target="' + item.id + '" accept="image/*,.svg">'
              : '<button class="btn btn-outline btn-sm" data-act="' + action + '" data-id="' + item.id + '">' + action + '</button>'
          ).join("")}
        </div>
      </div></div>`).join("");
  }

  async function resolve(id, action, file) {
    if (file) {
      const form = new FormData();
      form.append("action", action);
      form.append("file", file);
      await api("/api/pending/" + id + "/resolve", { method: "POST", body: form });
    } else {
      await api("/api/pending/" + id + "/resolve", { method: "POST", body: JSON.stringify({ action }) });
    }
    toast("已处理");
    load();
  }

  listEl.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-act]");
    if (!btn) return;
    resolve(btn.dataset.id, btn.dataset.act).catch((err) => toast(err.message || "处理失败", "error"));
  });
  listEl.addEventListener("change", (event) => {
    const input = event.target.closest("[data-upload-target]");
    if (!input || !input.files.length) return;
    resolve(input.dataset.uploadTarget, "upload_replace", input.files[0]).catch((err) => toast(err.message || "处理失败", "error"));
  });

  load();
})();
