/* 来源管理页（Phase R、R-006~R-008；F-003 Source Browse Candidate UI）。 */
(function () {
  "use strict";
  const { api, toast, openModal, closeModal } = window.App;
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
  let activeBrowse = null;

  function escapeHtml(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;" }[c])); }


  function formatBrowseSize(value) {
    if (value === null || value === undefined || value === "") return "";
    const bytes = Number(value);
    if (!Number.isFinite(bytes) || bytes < 0) return "";
    if (bytes < 1024) return bytes + " B";
    const units = ["KB", "MB", "GB"];
    let size = bytes / 1024;
    let unit = 0;
    while (size >= 1024 && unit < units.length - 1) {
      size /= 1024;
      unit += 1;
    }
    return size.toFixed(size < 10 ? 1 : 0) + " " + units[unit];
  }

  function renderBrowseCard(item) {
    const filename = item.filename !== undefined
      ? String(item.filename)
      : String(item.display_name || "");
    const candidateId = escapeHtml(item.candidate_id);
    const meta = [];
    if (item.format) meta.push(String(item.format).toUpperCase());
    if (item.width && item.height) meta.push(item.width + " × " + item.height);
    const size = formatBrowseSize(item.file_size);
    if (size) meta.push(size);
    return '<article class="browse-card icon-card" data-candidate-id="' + candidateId + '">' +
      '<div class="thumbnail browse-thumbnail"><img src="' + escapeHtml(item.thumbnail || "") +
        '" alt="' + escapeHtml(filename) + '" loading="lazy"></div>' +
      '<div class="filename browse-filename-preview" data-filename-preview title="' +
        escapeHtml(filename) + '">' + escapeHtml(filename) + '</div>' +
      '<div class="source browse-source" title="' + escapeHtml(item.source_name || "") + '">' + escapeHtml(item.source_name || "") + '</div>' +
      (meta.length ? '<div class="browse-meta">' + escapeHtml(meta.join(" · ")) + '</div>' : "") +
      '<label class="browse-filename-field"><span>保存文件名</span>' +
        '<input class="input browse-filename-input" data-browse-filename type="text" ' +
        'autocomplete="off" spellcheck="false" value="' + escapeHtml(filename) + '">' +
      '</label>' +
      '<button class="btn btn-primary btn-sm browse-save" data-browse-save type="button">保存到本地仓库</button>' +
    '</article>';
  }

  function refreshBrowseControls(state) {
    if (!state.overlay) return;
    const busy = state.loadingMore || state.saving;
    const closeButton = state.overlay.querySelector("[data-browse-close]");
    const cancelButton = state.overlay.querySelector("[data-browse-cancel]");
    const moreButton = state.overlay.querySelector("[data-browse-more]");
    if (closeButton) closeButton.disabled = busy;
    if (cancelButton) cancelButton.disabled = busy;
    if (moreButton) {
      moreButton.disabled = busy;
      moreButton.textContent = state.loadingMore ? "加载中…" : "加载更多";
    }
    state.overlay.querySelectorAll("[data-browse-save]").forEach((button) => {
      button.disabled = busy;
    });
  }

  function renderBrowse(state) {
    const grid = state.overlay.querySelector("[data-browse-grid]");
    const empty = state.overlay.querySelector("[data-browse-empty]");
    const status = state.overlay.querySelector("[data-browse-status]");
    const footer = state.overlay.querySelector("[data-browse-footer]");
    const moreButton = state.overlay.querySelector("[data-browse-more]");

    grid.innerHTML = state.items.map(renderBrowseCard).join("");
    empty.hidden = state.items.length > 0;
    if (state.items.length === 0) {
      empty.textContent = state.total === 0
        ? "该来源没有可浏览的图标。"
        : "当前范围没有可展示的候选，可能是下载或格式校验失败；可以继续加载。";
    }
    status.textContent = state.total === 0
      ? "共 0 个候选"
      : "已检查 " + state.position + " / " + state.total + " 个候选";
    footer.textContent = "当前显示 " + state.items.length + " 个候选";
    moreButton.hidden = state.position >= state.total;
    refreshBrowseControls(state);
  }

  async function cancelCandidateGroup(groupId) {
    try {
      await api("/api/search/cancel", {
        method: "POST",
        body: JSON.stringify({ group_id: groupId }),
        keepalive: true,
      });
    } catch (error) {
      if (error.code !== "group_not_found") {
        console.warn("关闭 Browse Candidate Group 失败", error);
      }
    }
  }

  function closeBrowse(options) {
    const settings = options || {};
    const state = activeBrowse;
    if (!state) return;
    if (!settings.force && (state.loadingMore || state.saving)) return;

    activeBrowse = null;
    if (state.keydown) document.removeEventListener("keydown", state.keydown);
    closeModal();
    if (settings.cancel !== false && state.groupId) {
      void cancelCandidateGroup(state.groupId);
    }
  }

  async function loadBrowseMore(state) {
    if (activeBrowse !== state || state.loadingMore || state.saving || !state.groupId) return;
    state.loadingMore = true;
    refreshBrowseControls(state);
    try {
      const data = await api("/api/search/next", {
        method: "POST",
        body: JSON.stringify({
          group_id: state.groupId,
          position: state.position,
        }),
      });
      if (activeBrowse !== state) return;
      const known = new Set(state.items.map((item) => item.candidate_id));
      for (const item of data.items || []) {
        if (!known.has(item.candidate_id)) state.items.push(item);
      }
      state.position = Number(data.position) || state.position;
      state.total = Number(data.total) || 0;
      renderBrowse(state);
    } catch (error) {
      if (activeBrowse !== state) return;
      if (error.code === "group_not_found" || error.code === "group_expired") {
        toast("候选组已过期，请重新浏览", "error");
        closeBrowse({ cancel: false, force: true });
      } else {
        toast(error.message || "加载更多失败", "error");
      }
    } finally {
      state.loadingMore = false;
      if (activeBrowse === state) refreshBrowseControls(state);
    }
  }

  async function saveBrowseCandidate(state, button) {
    if (activeBrowse !== state || state.loadingMore || state.saving || !state.groupId) return;
    const card = button.closest(".browse-card");
    const candidateId = card && card.dataset.candidateId;
    const input = card && card.querySelector("[data-browse-filename]");
    const filename = input ? input.value.trim() : "";
    if (!candidateId || !filename) {
      toast("请填写有效的文件名", "error");
      if (input) input.focus();
      return;
    }

    const item = state.items.find((candidate) => candidate.candidate_id === candidateId);
    if (item) item.filename = filename;

    // 仅提交 Candidate 凭证和用户确认的文件名 / 覆盖参数；
    // source_id、fetch_locator 等来源信息始终由后端 Candidate 决定。
    const payload = {
      group_id: state.groupId,
      candidate_id: candidateId,
      filename: filename,
      force_overwrite: false,
    };
    state.saving = true;
    refreshBrowseControls(state);
    try {
      let result;
      try {
        result = await api("/api/candidate/save", {
          method: "POST",
          body: JSON.stringify(payload),
        });
      } catch (error) {
        if (error.code !== "conflict_name_exists") throw error;
        const overwrite = window.confirm("本地仓库已存在“" + filename + "”。确认覆盖现有图标？");
        if (!overwrite) return;
        payload.force_overwrite = true;
        result = await api("/api/candidate/save", {
          method: "POST",
          body: JSON.stringify(payload),
        });
      }

      if (activeBrowse !== state) return;
      // Save API 成功时已经关闭 Candidate Group 并清理 Temporary Asset。
      activeBrowse = null;
      if (state.keydown) document.removeEventListener("keydown", state.keydown);
      closeModal();
      toast((result.overwritten ? "已覆盖：" : "已保存：") + filename);
      window.location.assign("/icons");
    } catch (error) {
      toast(error.message || "保存失败", "error");
    } finally {
      state.saving = false;
      if (activeBrowse === state) refreshBrowseControls(state);
    }
  }

  async function openBrowse(sourceId, sourceName, trigger) {
    if (activeBrowse) closeBrowse({ force: true });

    const state = {
      groupId: null,
      items: [],
      position: 0,
      total: 0,
      loadingMore: false,
      saving: false,
      overlay: null,
      keydown: null,
    };
    activeBrowse = state;
    trigger.disabled = true;

    const overlay = openModal(
      '<div class="modal-header"><h3 class="modal-title">浏览来源：' +
        escapeHtml(sourceName) + '</h3>' +
        '<button class="btn btn-ghost btn-sm modal-close" data-browse-close type="button" aria-label="关闭">×</button></div>' +
      '<div class="modal-body modal-body-scroll">' +
        '<p class="browse-status" data-browse-status>正在读取候选…</p>' +
        '<div class="browse-grid" data-browse-grid></div>' +
        '<div class="browse-empty empty-state" data-browse-empty hidden></div>' +
      '</div>' +
      '<div class="modal-footer">' +
        '<span class="browse-footer" data-browse-footer></span>' +
        '<button class="btn btn-outline btn-sm" data-browse-more type="button" hidden>加载更多</button>' +
        '<button class="btn btn-outline btn-sm" data-browse-cancel type="button">取消浏览</button>' +
      '</div>'
    );
    state.overlay = overlay;
    overlay.querySelector(".modal").classList.add("modal-lg");

    overlay.querySelector("[data-browse-close]").addEventListener("click", () => closeBrowse());
    overlay.querySelector("[data-browse-cancel]").addEventListener("click", () => closeBrowse());

    // 拦截 App.openModal 的默认背景关闭，确保关闭时同步结束 Candidate Group。
    overlay.addEventListener("click", (event) => {
      if (event.target === overlay) {
        event.preventDefault();
        event.stopImmediatePropagation();
        closeBrowse();
      }
    }, true);

    overlay.addEventListener("input", (event) => {
      const input = event.target.closest("[data-browse-filename]");
      if (!input) return;
      const card = input.closest(".browse-card");
      if (!card) return;
      const preview = card.querySelector("[data-filename-preview]");
      if (preview) {
        preview.textContent = input.value.trim() || "请输入文件名";
        preview.title = input.value.trim();
      }
      const image = card.querySelector(".browse-thumbnail img");
      if (image) image.alt = input.value.trim();
      const item = state.items.find((candidate) => candidate.candidate_id === card.dataset.candidateId);
      if (item) item.filename = input.value.trim();
    });

    overlay.addEventListener("click", (event) => {
      const moreButton = event.target.closest("[data-browse-more]");
      if (moreButton) {
        event.preventDefault();
        void loadBrowseMore(state);
        return;
      }
      const saveButton = event.target.closest("[data-browse-save]");
      if (saveButton) {
        event.preventDefault();
        void saveBrowseCandidate(state, saveButton);
      }
    });

    state.keydown = (event) => {
      if (
        event.key === "Escape" &&
        activeBrowse === state &&
        document.querySelectorAll("#modal-root .modal-overlay").length === 1
      ) {
        event.preventDefault();
        closeBrowse();
      }
    };
    document.addEventListener("keydown", state.keydown);

    try {
      const data = await api("/api/sources/" + encodeURIComponent(sourceId) + "/browse");
      if (activeBrowse !== state) {
        if (data && data.group_id) await cancelCandidateGroup(data.group_id);
        return;
      }
      if (!data || typeof data.group_id !== "string") {
        throw new Error("Browse 响应缺少 Candidate Group");
      }
      state.groupId = data.group_id;
      state.items = Array.isArray(data.items) ? data.items : [];
      state.position = Number(data.position) || 0;
      state.total = Number(data.total) || 0;
      renderBrowse(state);
    } catch (error) {
      if (activeBrowse === state) {
        activeBrowse = null;
        if (state.keydown) document.removeEventListener("keydown", state.keydown);
        closeModal();
        toast(error.message || "来源浏览失败", "error");
      }
    } finally {
      trigger.disabled = false;
    }
  }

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
    if (!sources.length) { list.innerHTML = '<p class="muted">暂无来源</p>'; return; }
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
          ${s.browsable === true ? '<button class="btn btn-outline btn-sm" data-act="browse">浏览</button>' : ""}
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
      const item = sources.find((sourceItem) => sourceItem.source_id === id);
      await openBrowse(
        id,
        item ? item.name : (row.querySelector("strong")?.textContent || "来源"),
        btn
      );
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

  window.addEventListener("pagehide", () => {
    const state = activeBrowse;
    if (!state || !state.groupId || state.saving || state.loadingMore) return;
    const payload = JSON.stringify({ group_id: state.groupId });
    const body = new Blob([payload], { type: "application/json" });
    const sent = navigator.sendBeacon
      ? navigator.sendBeacon("/api/search/cancel", body)
      : false;
    if (!sent) {
      fetch("/api/search/cancel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: payload,
        keepalive: true,
      }).catch(() => {});
    }
  });

  load();
})();
