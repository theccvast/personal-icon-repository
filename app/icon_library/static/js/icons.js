/* 图标管理页（Phase R、R-002~R-005、R-009）。 */
(function () {
  "use strict";
  const { api, toast, confirmDialog } = window.App;
  const grid = document.getElementById("icon-grid");
  const empty = document.getElementById("icons-empty");
  const emptyText = document.getElementById("icons-empty-text");
  const prevBtn = document.getElementById("prev-page");
  const nextBtn = document.getElementById("next-page");
  const pagerInfo = document.getElementById("pager-info");
  const statusFilter = document.getElementById("status-filter");
  const searchInput = document.getElementById("search-input");
  const searchButton = document.getElementById("search-button");
  const advancedToggle = document.getElementById("advanced-toggle");
  const advancedPanel = document.getElementById("advanced-panel");
  const advSearch = document.getElementById("adv-search");
  const advName = document.getElementById("adv-name");
  const advDomain = document.getElementById("adv-domain");
  const advKeywords = document.getElementById("adv-keywords");
  const advDescription = document.getElementById("adv-description");
  const uploadButton = document.getElementById("upload-button");
  const uploadInput = document.getElementById("upload-input");
  const clearTrashButton = document.getElementById("clear-trash-button");
  const loadMoreButton = document.getElementById("load-more-button");

  let mode = "gallery";
  let status = "active";
  let page = 1;
  let pageSize = 60;
  let total = 0;
  let candidates = [];
  let lastGroupId = null;
  let searchPosition = 0;
  let searchTotal = 0;

  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[ch]));
  }

  function stableUrl(iconId, format) {
    const copy = window.COPY_CONFIG || {};
    const base = copy.root_url || window.location.origin;
    const path = "/I_" + iconId + (copy.id_include_extension && format ? "." + format : "");
    return base + path;
  }

  function renderGallery(items) {
    grid.innerHTML = items.map((item) => `
      <div class="icon-card" data-id="${item.icon_id}">
        <img class="icon-thumb" src="/api/icons/${item.icon_id}/thumbnail" alt="${escapeHtml(item.filename)}">
        <div class="icon-card-body">
          <div class="icon-card-name">${escapeHtml(item.filename)}</div>
          <div class="icon-card-meta">${escapeHtml(item.icon_id)} · ${escapeHtml(item.format || "")} · ${item.file_status}</div>
          ${item.file_status === "missing" ? '<span class="badge badge-warn">缺失</span>' : ""}
          ${item.status === "trashed" ? '<span class="badge">回收站</span>' : '<span class="badge">活跃</span>'}
          ${item.status === "trashed" && item.trashed_at ? `<div class="muted">${escapeHtml(new Date(item.trashed_at).toLocaleString())} · ${item.retention_expired ? "已超过保留期" : "保留期内"}</div>` : ""}
        </div>
        <div class="icon-card-actions">
          <button class="btn btn-outline btn-sm" data-act="rename">改名</button>
          ${item.status === "active" ? '<button class="btn btn-outline btn-sm" data-act="trash">回收</button>' : ""}
          ${item.status === "trashed" ? '<button class="btn btn-outline btn-sm" data-act="restore">恢复</button>' : ""}
          ${item.status === "trashed" ? '<button class="btn btn-outline btn-sm" data-act="permanent">彻底删除</button>' : ""}
          <button class="btn btn-outline btn-sm" data-act="copy">复制链接</button>
        </div>
      </div>`).join("");
  }

  function renderCandidates(items) {
    grid.innerHTML = items.map((item) => `
      <div class="icon-card">
        <img class="icon-thumb" src="${item.thumbnail || ""}" alt="${escapeHtml(item.display_name)}">
        <div class="icon-card-body">
          <div class="icon-card-name">${escapeHtml(item.display_name)}</div>
          <div class="icon-card-meta"><span class="badge">${item.origin}</span> · ${escapeHtml(item.format || "")}</div>
        </div>
      </div>`).join("");
  }

  async function loadGallery() {
    mode = "gallery";
    searchPosition = 0;
    searchTotal = 0;
    updateLoadMore();
    const q = searchInput.value.trim();
    const params = new URLSearchParams({ status, page: String(page), page_size: String(pageSize) });
    if (q) params.set("q", q);
    const data = await api("/api/icons?" + params.toString());
    total = data.total;
    page = data.page;
    renderGallery(data.items);
    updatePager();
  }

  function updatePager() {
    const pages = Math.max(1, Math.ceil(total / pageSize));
    pagerInfo.textContent = "第 " + page + " / " + pages + " 页 · 共 " + total + " 条";
    prevBtn.disabled = page <= 1;
    nextBtn.disabled = page >= pages;
  }

  async function runSearch(payload) {
    mode = "search";
    const body = { ...payload };
    if (lastGroupId) body.supersede_group_id = lastGroupId;
    const data = await api("/api/search", { method: "POST", body: JSON.stringify(body) });
    lastGroupId = data.group_id;
    candidates = data.items || [];
    renderCandidates(candidates);
    searchPosition = data.position != null ? data.position : candidates.length;
    searchTotal = data.total != null ? data.total : candidates.length;
    total = searchTotal;
    pagerInfo.textContent = "候选 " + searchTotal + " 条";
    nextBtn.disabled = true;
    prevBtn.disabled = true;
    updateLoadMore();
  }

  async function handleGalleryAction(iconId, action) {
    if (action === "rename") {
      const name = prompt("新文件名");
      if (!name) return;
      await api("/api/icons/" + iconId, { method: "PATCH", body: JSON.stringify({ filename: name }) });
      toast("已改名");
    } else if (action === "trash") {
      if (confirmDialog) await confirmDialog("确定移入回收站？");
      await api("/api/icons/" + iconId, { method: "DELETE" });
      toast("已移入回收站");
    } else if (action === "restore") {
      await api("/api/icons/" + iconId + "/restore", { method: "POST" });
      toast("已恢复");
    } else if (action === "permanent") {
      if (!confirm("彻底删除不可恢复，确认？")) return;
      await api("/api/icons/" + iconId + "/permanent-delete", { method: "POST" });
      toast("已彻底删除");
    } else if (action === "copy") {
      const item = document.querySelector(`[data-id="${iconId}"]`);
      const format = item ? (item.querySelector(".icon-card-meta").textContent.split("·")[1] || "").trim() : "";
      await navigator.clipboard.writeText(stableUrl(iconId, format));
      toast("已复制链接");
    }
    await loadGallery();
  }

  function updateLoadMore() {
    loadMoreButton.hidden = mode !== "search";
    loadMoreButton.disabled = !lastGroupId || searchPosition >= searchTotal;
  }

  loadMoreButton.addEventListener("click", async () => {
    if (!lastGroupId) return;
    try {
      const data = await api("/api/search/next", {
        method: "POST",
        body: JSON.stringify({ group_id: lastGroupId, position: searchPosition, target: 24 }),
      });
      const more = data.items || [];
      candidates = candidates.concat(more);
      searchPosition = data.position != null ? data.position : searchPosition + more.length;
      searchTotal = data.total != null ? data.total : searchTotal;
      total = searchTotal;
      renderCandidates(candidates);
      pagerInfo.textContent = "候选 " + searchTotal + " 条";
      updateLoadMore();
    } catch (error) {
      if (error.code === "group_not_found") {
        toast("候选已过期，请重新搜索", "error");
        lastGroupId = null;
        loadGallery();
      } else {
        toast(error.message || "加载失败", "error");
      }
    }
  });

  grid.addEventListener("click", (event) => {
    const card = event.target.closest("[data-id]");
    if (!card || mode !== "gallery") return;
    const actionButton = event.target.closest("[data-act]");
    if (!actionButton) return;
    handleGalleryAction(card.dataset.id, actionButton.dataset.act);
  });

  statusFilter.addEventListener("change", () => {
    status = statusFilter.value;
    page = 1;
    clearTrashButton.hidden = status !== "trashed";
    loadGallery();
  });
  searchButton.addEventListener("click", () => {
    const input = searchInput.value.trim();
    if (input) runSearch({ origin: "simple", input });
  });
  advancedToggle.addEventListener("click", () => { advancedPanel.hidden = !advancedPanel.hidden; });
  advSearch.addEventListener("click", () => {
    runSearch({
      origin: "advanced",
      name: advName.value,
      domain: advDomain.value,
      keywords: advKeywords.value ? advKeywords.value.split(/[\s,;]+/).filter(Boolean) : [],
      description: advDescription.value,
    });
  });
  prevBtn.addEventListener("click", () => { if (page > 1) { page -= 1; loadGallery(); } });
  nextBtn.addEventListener("click", () => { if ((page + 1) * pageSize < total) { page += 1; loadGallery(); } });
  uploadButton.addEventListener("click", () => uploadInput.click());
  uploadInput.addEventListener("change", async () => {
    const files = Array.from(uploadInput.files || []);
    if (!files.length) return;
    const form = new FormData();
    files.forEach((file) => form.append("files", file));
    await api("/api/upload", { method: "POST", body: form });
    toast("上传完成");
    uploadInput.value = "";
    loadGallery();
  });

  clearTrashButton.addEventListener("click", async () => {
    if (!confirm("清空回收站将彻底删除其中全部图标，不可恢复，确认？")) return;
    const result = await api("/api/icons/trash/clear", { method: "POST" });
    toast(`已清空回收站（删除 ${result.deleted || 0} 项）`);
    loadGallery();
  });
  loadGallery();
})();
