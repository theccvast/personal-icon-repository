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
  const resolverName = document.getElementById("resolver-name");
  const resolverTemplate = document.getElementById("resolver-template");
  const resolverInputMode = document.getElementById("resolver-input-mode");
  const resolverResponseType = document.getElementById("resolver-response-type");
  const createResolverBtn = document.getElementById("create-resolver-btn");
  let preflight = null;
  let preflightInput = null;
  let sources = [];

  function escapeHtml(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;" }[c])); }

  url.addEventListener("input", () => {
    if (preflight && url.value.trim() !== preflightInput) {
      preflight = null;
      preflightInput = null;
      preflightResult.hidden = true;
    }
  });

  async function load() {
    const data = await api("/api/sources");
    sources = data.items || [];
    if (!data.items.length) { list.innerHTML = '<p class="muted">暂无来源</p>'; return; }
    list.innerHTML = '<div class="card"><div class="card-pad">' + data.items.map((s) => `
      <div class="source-row" data-id="${s.source_id}" data-enabled="${s.enabled ? 1 : 0}">
        <strong>${escapeHtml(s.name)}</strong> · ${s.source_type}/${s.provider_type}
        · ${s.enabled ? "启用" : "停用"}${s.builtin ? " · 内置" : ""}
        ${s.config && s.config.search_dirs ? "<div class='muted'>目录：" + escapeHtml(s.config.search_dirs.join("、")) + "</div>" : ""}
        ${s.config && s.config.endpoint_template ? "<div class='muted'>模板：" + escapeHtml(s.config.endpoint_template) + "</div>" : ""}
        <div class="detail-actions">
          <button class="btn btn-outline btn-sm" data-act="toggle">${s.enabled ? "停用" : "启用"}</button>
          ${s.builtin ? "" : '<button class="btn btn-outline btn-sm" data-act="delete">删除</button>'}
          ${s.config && s.config.repository_url ? '<button class="btn btn-outline btn-sm" data-act="edit-dirs">目录</button>' : ""}
          ${s.browsable ? '<button class="btn btn-outline btn-sm" data-act="browse">浏览</button>' : ""}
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
    if (act === "edit-dirs") {
      const s = sources.find((x) => x.source_id === id);
      if (!s || !s.config) return;
      const existing = row.nextElementSibling;
      if (existing && existing.classList.contains("dirs-editor")) { existing.remove(); return; }
      try {
        const pre = await api("/api/sources/preflight", { method: "POST", body: JSON.stringify({ repository_url: s.config.repository_url }) });
        const current = s.config.search_dirs || [];
        const panel = document.createElement("div");
        panel.className = "card dirs-editor";
        panel.innerHTML = '<div class="card-pad"><strong>编辑目录</strong><div>' +
          (pre.top_level_dirs || []).map((d) => `<label><input type="checkbox" class="dir-cb" value="${escapeHtml(d)}"${current.includes(d) ? " checked" : ""}> ${escapeHtml(d)}</label>`).join("") +
          '</div><button class="btn btn-primary btn-sm" data-dir-save>保存</button> <button class="btn btn-outline btn-sm" data-dir-cancel>取消</button></div>';
        row.after(panel);
        panel.querySelector("[data-dir-save]").addEventListener("click", async () => {
          const dirs = Array.from(panel.querySelectorAll(".dir-cb:checked")).map((i) => i.value);
          try {
            await api("/api/sources/" + id, { method: "PATCH", body: JSON.stringify({ config: { search_dirs: dirs } }) });
          } catch (error) { toast(error.message || "保存失败", "error"); }
          panel.remove();
          load();
        });
        panel.querySelector("[data-dir-cancel]").addEventListener("click", () => panel.remove());
      } catch (error) { toast(error.message || "读取目录失败", "error"); }
    }
    if (act === "toggle" || act === "delete") load();
  });

  createResolverBtn.addEventListener("click", async () => {
    const name = resolverName.value.trim();
    const template = resolverTemplate.value.trim();
    if (!name || !template) { toast("名称与模板不能为空", "error"); return; }
    try {
      await api("/api/sources", {
        method: "POST",
        body: JSON.stringify({
          name,
          source_type: "resolver",
          provider_type: "url_icon_resolver",
          config: {
            endpoint_template: template,
            input_mode: resolverInputMode.value,
            response_type: resolverResponseType.value,
          },
        }),
      });
      toast("解析器已添加");
      resolverName.value = "";
      resolverTemplate.value = "";
      load();
    } catch (error) { toast(error.message || "添加失败", "error"); }
  });

  preflightBtn.addEventListener("click", async () => {
    const repositoryUrl = url.value.trim();
    preflight = null;
    preflightInput = null;
    preflightResult.hidden = true;
    try {
      preflight = await api("/api/sources/preflight", { method: "POST", body: JSON.stringify({ repository_url: repositoryUrl }) });
      if (!preflight.default_branch) throw new Error("GitHub 未返回默认分支，请稍后重试");
      preflightInput = repositoryUrl;
      branchSpan.textContent = preflight.default_branch;
      dirsBox.innerHTML = (preflight.top_level_dirs || []).map((d) => `<label><input type="checkbox" value="${escapeHtml(d)}"> ${escapeHtml(d)}</label>`).join("");
      preflightResult.hidden = false;
    } catch (error) {
      preflight = null;
      preflightInput = null;
      toast(error.message || "预检失败", "error");
    }
  });

  createBtn.addEventListener("click", async () => {
    if (!preflight || !preflight.default_branch || url.value.trim() !== preflightInput) {
      toast("请重新执行预检，确认仓库及默认分支", "error");
      return;
    }
    const dirs = Array.from(dirsBox.querySelectorAll("input:checked")).map((i) => i.value);
    const name = (preflight.repository_url.split("/").pop() || "source").replace(/\.git$/, "");
    await api("/api/sources", {
      method: "POST",
      body: JSON.stringify({
        name,
        source_type: "git",
        provider_type: "github",
        config: { repository_url: preflight.repository_url, branch: preflight.default_branch, search_dirs: dirs },
      }),
    });
    toast("来源已保存");
    preflight = null;
    preflightInput = null;
    preflightResult.hidden = true;
    url.value = "";
    load();
  });

  load();
})();
