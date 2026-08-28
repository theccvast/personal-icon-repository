/* 来源管理页（Phase R、R-006~R-008）。 */
(function () {
  "use strict";
  const { api, toast } = window.App;
  const list = document.getElementById("source-list");
  const url = document.getElementById("source-url");
  const preflightBtn = document.getElementById("preflight-btn");
  const preflightResult = document.getElementById("preflight-result");
  const branchSpan = document.getElementById("preflight-branch");
  const dirsBox = document.getElementById("preflight-dirs");
  const createBtn = document.getElementById("create-source-btn");
  let preflight = null;

  function escapeHtml(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;" }[c])); }

  async function load() {
    const data = await api("/api/sources");
    if (!data.items.length) { list.innerHTML = '<p class="muted">暂无来源</p>'; return; }
    list.innerHTML = '<div class="card"><div class="card-pad">' + data.items.map((s) => `
      <div class="source-row" data-id="${s.source_id}" data-enabled="${s.enabled ? 1 : 0}">
        <strong>${escapeHtml(s.name)}</strong> · ${s.source_type}/${s.provider_type}
        · ${s.enabled ? "启用" : "停用"}${s.builtin ? " · 内置" : ""}
        ${s.config && s.config.search_dirs ? "<div class='muted'>目录：" + escapeHtml(s.config.search_dirs.join("、")) + "</div>" : ""}
        <div class="detail-actions">
          <button class="btn btn-outline btn-sm" data-act="toggle">${s.enabled ? "停用" : "启用"}</button>
          ${s.builtin ? "" : '<button class="btn btn-outline btn-sm" data-act="delete">删除</button>'}
          <button class="btn btn-outline btn-sm" data-act="browse">浏览</button>
        </div>
      </div>`).join("") + "</div></div>";
  }

  list.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-act]");
    if (!btn) return;
    const row = btn.closest("[data-id]");
    const id = row.dataset.id;
    const act = btn.dataset.act;
    if (act === "toggle") await api("/api/sources/" + id, { method: "PATCH", body: JSON.stringify({ enabled: !(row.dataset.enabled === "1") }) });
    if (act === "delete") { if (!confirm("删除来源？")) return; await api("/api/sources/" + id, { method: "DELETE" }); }
    if (act === "browse") {
      try {
        const data = await api("/api/sources/" + id + "/browse");
        alert("可浏览 " + (data.items || []).length + " 条候选");
      } catch (error) { toast(error.message || "该来源不支持浏览", "error"); }
    }
    if (act === "toggle" || act === "delete") load();
  });

  preflightBtn.addEventListener("click", async () => {
    try {
      preflight = await api("/api/sources/preflight", { method: "POST", body: JSON.stringify({ repository_url: url.value.trim() }) });
      branchSpan.textContent = preflight.default_branch || "";
      dirsBox.innerHTML = (preflight.top_level_dirs || []).map((d) => `<label><input type="checkbox" value="${escapeHtml(d)}"> ${escapeHtml(d)}</label>`).join("");
      preflightResult.hidden = false;
    } catch (error) { toast(error.message || "预检失败", "error"); }
  });

  createBtn.addEventListener("click", async () => {
    if (!preflight) return;
    const dirs = Array.from(dirsBox.querySelectorAll("input:checked")).map((i) => i.value);
    const name = (url.value.trim().split("/").pop() || "source").replace(/\.git$/, "");
    await api("/api/sources", {
      method: "POST",
      body: JSON.stringify({
        name,
        source_type: "git",
        provider_type: "github",
        config: { repository_url: preflight.repository_url, branch: preflight.default_branch, search_dirs: dirs },
      }),
    });
    toast("来源已创建");
    preflightResult.hidden = true;
    url.value = "";
    load();
  });

  load();
})();
