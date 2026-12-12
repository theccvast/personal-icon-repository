/* 手动检查 / 重复候选 / 已保留入口（PRD 8.7、批次 8）。 */
(function () {
  "use strict";
  const { api, toast, confirmDialog, openModal, closeModal } = window.App;

  const runCheckBtn = document.getElementById("run-check");
  if (!runCheckBtn) return;

  let sources = [];

  async function loadSources() {
    try {
      const response = await api("/api/sources");
      sources = (response.items || []).filter(
        (item) => item.source_type === "git" && item.configured
      );
    } catch (_error) {
      sources = [];
    }
  }

  runCheckBtn.addEventListener("click", () => openCheckPanel());

  async function openCheckPanel() {
    if (sources.length === 0) await loadSources();
    const options = sources
      .map((source) => '<option value="' + source.source_id + '">' + escapeHtml(source.name) + "</option>")
      .join("");
    const overlay = openModal(
      '<div class="modal-header"><h3 class="modal-title">手动检查</h3>' +
        '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
        '<div class="modal-body">' +
        '<div class="form-row">' +
        '<label class="form-label" for="check-library">检查目标（Git 来源）</label>' +
        '<select id="check-library" class="select">' + (options || '<option value="">（暂无已配置的 Git 来源）</option>') + "</select>" +
        "</div>" +
        '<div class="form-row">' +
        '<button id="check-run" class="btn btn-primary" type="button">开始检查</button>' +
        "</div>" +
        '<div id="check-result"></div>' +
        "</div>"
    );
    overlay.querySelector(".modal-close").addEventListener("click", closeModal);
    const runButton = overlay.querySelector("#check-run");
    runButton.addEventListener("click", async () => {
      const libraryId = overlay.querySelector("#check-library").value;
      if (!libraryId) {
        toast("请选择检查目标", "error");
        return;
      }
      runButton.disabled = true;
      runButton.textContent = "检查中…";
      try {
        const result = await api("/api/checks", {
          method: "POST",
          body: JSON.stringify({ target: "library", library_id: libraryId }),
        });
        renderResult(overlay, libraryId, result);
      } catch (error) {
        toast(error.message, "error");
      } finally {
        runButton.disabled = false;
        runButton.textContent = "开始检查";
      }
    });
  }

  function renderResult(overlay, libraryId, result) {
    const container = overlay.querySelector("#check-result");
    const candidates = result.candidates || [];
    const kept = result.kept || [];
    let html = "";
    if (result.cleaned_count > 0) {
      html += '<p class="placeholder-note">已清理 ' + result.cleaned_count + " 条失效的保持独立记录</p>";
    }
    if (candidates.length === 0 && kept.length === 0) {
      html += '<div class="empty-state"><p>未发现重复候选</p></div>';
    }
    if (candidates.length > 0) {
      html += "<h4 style=\"margin:14px 0 8px\">重复候选（" + candidates.length + " 组）</h4>";
      for (const group of candidates) {
        html += '<div class="group-card card" data-name="' + escapeHtml(group.original_name) + '">' +
          '<div class="group-card-header"><span class="group-title">' +
          escapeHtml(group.original_name) + " · " + escapeHtml(group.format) + "</span>" +
          '<button class="btn btn-outline btn-sm group-keep" type="button" disabled>保持独立</button></div>' +
          '<div class="group-icons">' +
          group.icons
            .map(
              (icon) =>
                '<label class="group-icon-item">' +
                '<input type="checkbox" class="keep-check" value="' + icon.icon_id + '"' +
                (group.icons.length === 2 ? " checked" : "") + ">" +
                '<img src="/api/icons/' + icon.icon_id + '/thumbnail" alt="">' +
                '<span>' + escapeHtml(icon.display_name) + "</span>" +
                '<button class="btn btn-ghost btn-icon btn-sm group-delete" type="button" data-icon="' +
                icon.icon_id + '" data-name="' + escapeHtml(icon.display_name) + '" title="删除">' +
                '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/></svg>' +
                "</button></label>"
            )
            .join("") +
          "</div></div>";
      }
    }
    if (kept.length > 0) {
      html += "<h4 style=\"margin:14px 0 8px\">已保持独立（" + kept.length + " 组）</h4>";
      for (const item of kept) {
        html += '<div class="group-card card">' +
          '<div class="group-card-header"><span class="group-title">' +
          escapeHtml(item.icon_a.display_name) + " / " + escapeHtml(item.icon_b.display_name) + "</span>" +
          '<button class="btn btn-ghost btn-sm group-revoke" type="button" data-id="' + item.id + '">撤销</button></div>' +
          '<div class="group-icons">' +
          '<span class="group-icon-item"><img src="/api/icons/' + item.icon_id_a + '/thumbnail" alt=""><span>' +
          escapeHtml(item.icon_a.display_name) + "</span></span>" +
          '<span class="group-icon-item"><img src="/api/icons/' + item.icon_id_b + '/thumbnail" alt=""><span>' +
          escapeHtml(item.icon_b.display_name) + "</span></span>" +
          "</div></div>";
      }
    }
    container.innerHTML = html;

    for (const groupEl of container.querySelectorAll(".group-card[data-name]")) {
      const checks = groupEl.querySelectorAll(".keep-check");
      const keepButton = groupEl.querySelector(".group-keep");
      const updateKeepState = () => {
        const selected = groupEl.querySelectorAll(".keep-check:checked").length;
        keepButton.disabled = selected !== 2;
      };
      for (const check of checks) check.addEventListener("change", updateKeepState);
      updateKeepState();
      keepButton.addEventListener("click", async () => {
        const selected = [...groupEl.querySelectorAll(".keep-check:checked")].map((c) => c.value);
        if (selected.length !== 2) return;
        try {
          await api("/api/duplicate-ignore", {
            method: "POST",
            body: JSON.stringify({ library_id: libraryId, icon_id_a: selected[0], icon_id_b: selected[1] }),
          });
          toast("已保持独立");
          refresh();
        } catch (error) {
          toast(error.message, "error");
        }
      });
    }
    for (const deleteBtn of container.querySelectorAll(".group-delete")) {
      deleteBtn.addEventListener("click", async () => {
        const confirmed = await confirmDialog({
          title: "删除图标",
          message: "确定删除“" + deleteBtn.dataset.name + "”吗？",
          confirmText: "删除",
          danger: true,
        });
        if (!confirmed) return;
        try {
          await api("/api/icons/" + deleteBtn.dataset.icon, { method: "DELETE" });
          toast("已删除");
          if (window._iconsFresh) window._iconsFresh();
          refresh();
        } catch (error) {
          toast(error.message, "error");
        }
      });
    }
    for (const revokeBtn of container.querySelectorAll(".group-revoke")) {
      revokeBtn.addEventListener("click", async () => {
        try {
          await api("/api/duplicate-ignore/" + revokeBtn.dataset.id, { method: "DELETE" });
          toast("已撤销，该组重新回到候选");
          refresh();
        } catch (error) {
          toast(error.message, "error");
        }
      });
    }
  }

  async function refresh() {
    const runButton = document.querySelector("#check-run");
    if (runButton) runButton.click();
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
})();
