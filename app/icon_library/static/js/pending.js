/* 待处理页（Phase R、R-010）。 */
(function () {
  "use strict";
  const { api, toast } = window.App;
  const listEl = document.getElementById("pending-list");
  const searchPanel = document.getElementById("candidate-search");
  const searchInput = document.getElementById("candidate-search-input");
  const searchGo = document.getElementById("candidate-search-go");
  const searchClose = document.getElementById("candidate-search-close");
  const searchStatus = document.getElementById("candidate-search-status");
  const searchResults = document.getElementById("candidate-search-results");

  let searchPendingId = null;

  function escapeHtml(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;" }[c])); }

  const ACTION_LABELS = {
    search_candidate: "搜索候选修复",
    restore_from_source: "从来源恢复",
    regenerate_thumbnail: "重新生成缩略图",
    trash: "移入回收站",
    dismiss: "移除",
  };

  function renderActionButtons(item) {
    return (item.actions || []).map((action) => {
      if (action === "upload_replace") {
        return '<input class="input" type="file" data-upload-target="' + item.id + '" accept="image/*,.svg">';
      }
      return '<button class="btn btn-outline btn-sm" data-act="' + action + '" data-id="' + item.id + '">' + (ACTION_LABELS[action] || action) + '</button>';
    }).join("");
  }

  async function load() {
    const data = await api("/api/pending");
    if (!(data.items || []).length) { listEl.innerHTML = '<p class="muted">暂无待处理事项</p>'; return; }
    listEl.innerHTML = data.items.map((item) => `
      <div class="card"><div class="card-pad">
        <strong>${escapeHtml(item.kind)}</strong> · ${escapeHtml(item.issue_key)}
        <div class="muted">尝试 ${item.attempt_count} 次${item.last_error ? " · " + escapeHtml(item.last_error) : ""}</div>
        <div class="detail-actions">${renderActionButtons(item)}</div>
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

  function openCandidateSearch(id) {
    searchPendingId = id;
    searchPanel.hidden = false;
    searchInput.value = "";
    searchStatus.textContent = "";
    searchResults.innerHTML = "";
    searchInput.focus();
  }

  function closeCandidateSearch() {
    searchPanel.hidden = true;
    searchPendingId = null;
    searchStatus.textContent = "";
    searchResults.innerHTML = "";
  }

  async function runCandidateSearch() {
    const q = searchInput.value.trim();
    if (!q) { searchStatus.textContent = "请输入搜索内容"; return; }
    searchStatus.textContent = "搜索中…";
    searchResults.innerHTML = "";
    try {
      const data = await api("/api/search", { method: "POST", body: JSON.stringify({ origin: "simple", input: q }) });
      const items = data.items || [];
      if (!items.length) { searchStatus.textContent = "没有找到候选"; return; }
      searchStatus.textContent = "共 " + data.total + " 个候选，请选择其中一个";
      searchResults.innerHTML = items.map((item) => `
        <div class="icon-card">
          <img class="icon-thumb" src="${item.thumbnail || ""}" alt="${escapeHtml(item.display_name)}" onerror="this.style.display='none'">
          <div class="icon-card-body">
            <div class="icon-card-name">${escapeHtml(item.display_name)}</div>
            <div class="icon-card-meta"><span class="badge">${escapeHtml(item.origin)}</span> · ${escapeHtml(item.format || "")}</div>
          </div>
          <div class="icon-card-actions">
            <button class="btn btn-primary btn-sm" data-pick-candidate="${escapeHtml(item.candidate_id)}">选择此候选修复</button>
          </div>
        </div>`).join("");
    } catch (error) {
      searchStatus.textContent = "搜索失败";
      toast(error.message || "搜索失败", "error");
    }
  }

  async function pickCandidate(candidateId) {
    if (!searchPendingId) return;
    try {
      await api("/api/pending/" + searchPendingId + "/resolve", {
        method: "POST",
        body: JSON.stringify({ action: "search_candidate", candidate_id: candidateId }),
      });
      toast("已用候选修复");
      closeCandidateSearch();
      load();
    } catch (error) {
      toast(error.message || "修复失败", "error");
    }
  }

  listEl.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-act]");
    if (!btn) return;
    if (btn.dataset.act === "search_candidate") {
      openCandidateSearch(btn.dataset.id);
      return;
    }
    resolve(btn.dataset.id, btn.dataset.act).catch((err) => toast(err.message || "处理失败", "error"));
  });
  listEl.addEventListener("change", (event) => {
    const input = event.target.closest("[data-upload-target]");
    if (!input || !input.files.length) return;
    resolve(input.dataset.uploadTarget, "upload_replace", input.files[0]).catch((err) => toast(err.message || "处理失败", "error"));
  });
  searchGo.addEventListener("click", runCandidateSearch);
  searchClose.addEventListener("click", closeCandidateSearch);
  searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") runCandidateSearch();
  });
  searchResults.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-pick-candidate]");
    if (!btn) return;
    pickCandidate(btn.dataset.pickCandidate);
  });

  load();
})();
