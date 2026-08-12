/* 查重 / 重复候选 / 已保留入口（PRD 8.7、批次 8）。 */
(function () {
  "use strict";
  const { api, toast, confirmDialog, openModal, closeModal } = window.App;

  const runCheckBtn = document.getElementById("run-check");
  if (!runCheckBtn) return;

  let libraries = [];

  async function loadLibraries() {
    try {
      libraries = await api("/api/libraries");
    } catch (_error) {
      libraries = [];
    }
  }

  runCheckBtn.addEventListener("click", () => openCheckPanel());

  async function openCheckPanel() {
    if (libraries.length === 0) await loadLibraries();
    const libraryOptions = libraries
      .map((lib) => '<option value="' + lib.library_id + '">' + escapeHtml(lib.display_name) + "</option>")
      .join("");
    const options = '<option value="upload">Upload</option>' + libraryOptions;
    const overlay = openModal(
      '<div class="modal-header"><h3 class="modal-title">查重</h3>' +
        '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
        '<div class="modal-body">' +
        '<div class="form-row">' +
        '<label class="form-label" for="check-target">检查目标</label>' +
        '<select id="check-target" class="select">' + options + "</select>" +
        "</div>" +
        '<div class="form-row">' +
        '<button id="check-run" class="btn btn-primary" type="button">开始查重</button>' +
        "</div>" +
        '<div id="check-result"></div>' +
        "</div>"
    );
    overlay.querySelector(".modal-close").addEventListener("click", closeModal);
    const runButton = overlay.querySelector("#check-run");
    runButton.addEventListener("click", async () => {
      const target = overlay.querySelector("#check-target").value;
      if (!target) {
        toast("请选择查重目标", "error");
        return;
      }
      runButton.disabled = true;
      runButton.textContent = "查重中…";
      try {
        if (target === "upload") {
          const result = await api("/api/checks", {
            method: "POST",
            body: JSON.stringify({ target: "upload" }),
          });
          renderUploadResult(overlay, result);
        } else {
          const result = await api("/api/checks", {
            method: "POST",
            body: JSON.stringify({ target: "library", library_id: target }),
          });
          renderLibraryResult(overlay, target, result);
        }
      } catch (error) {
        toast(error.message, "error");
      } finally {
        runButton.disabled = false;
        runButton.textContent = "开始查重";
      }
    });
  }

  function renderUploadResult(overlay, result) {
    const container = overlay.querySelector("#check-result");
    const report = result.report || {};
    const candidates = result.candidates || [];
    const reportLines = [];
    if (report.new && report.new.length) {
      reportLines.push("新增：" + report.new.join("、"));
    }
    if (report.modified && report.modified.length) {
      reportLines.push("内容已变化：" + report.modified.join("、"));
    }
    if (report.missing && report.missing.length) {
      reportLines.push("数据库有但目录已缺失：" + report.missing.join("、"));
    }
    if (report.invalid_format && report.invalid_format.length) {
      reportLines.push("格式不支持：" + report.invalid_format.join("、"));
    }
    if (report.subdirectories && report.subdirectories.length) {
      reportLines.push("子目录（需手动处理）：" + report.subdirectories.join("、"));
    }
    if (report.unreadable && report.unreadable.length) {
      reportLines.push("不可读：" + report.unreadable.join("、"));
    }

    let html = "";
    if (reportLines.length === 0 && candidates.length === 0) {
      html = '<div class="empty-state"><p>没有发现问题</p></div>';
    }
    if (reportLines.length > 0) {
      html += '<h4 style="margin:14px 0 8px">目录差异</h4>';
      html += reportLines
        .map((line) => "<p>" + escapeHtml(line) + "</p>")
        .join("");
      if (
        (report.new && report.new.length) ||
        (report.modified && report.modified.length) ||
        (report.missing && report.missing.length)
      ) {
        html += '<button id="upload-apply" class="btn btn-primary" type="button">应用变更</button>';
      }
    }
    if (candidates.length > 0) {
      html += '<h4 style="margin:14px 0 8px">重复候选（' + candidates.length + " 组）</h4>";
      html += '<p class="placeholder-note">每组先选中要保留的 1 个，再点“删除未选中项”，其余重复文件会被删除。</p>';
      candidates.forEach((group, groupIndex) => {
        html += '<div class="group-card card">' +
          '<div class="group-card-header"><span class="group-title">' +
          escapeHtml(group.format) + " · " + group.icons.length + " 个文件</span></div>" +
          '<div class="group-icons">' +
          group.icons
            .map(
              (icon, iconIndex) =>
                '<label class="group-icon-item">' +
                '<input type="radio" name="upload-keep-' + groupIndex + '" value="' + icon.icon_id + '"' +
                (iconIndex === 0 ? " checked" : "") + ">" +
                '<img src="/api/icons/' + icon.icon_id + '/thumbnail" alt="">' +
                '<span>' + escapeHtml(icon.display_name) + "</span></label>"
            )
            .join("") +
          "</div>" +
          '<button class="btn btn-outline btn-sm upload-keep-one" type="button">删除未选中项</button>' +
          "</div>";
      });
    }
    container.innerHTML = html;

    const applyButton = container.querySelector("#upload-apply");
    if (applyButton) {
      applyButton.addEventListener("click", async () => {
        applyButton.disabled = true;
        try {
          await api("/api/checks", {
            method: "POST",
            body: JSON.stringify({ target: "upload", apply: true }),
          });
          toast("已应用 Upload 目录变更");
          if (window._iconsLoad) window._iconsLoad();
          const next = await api("/api/checks", {
            method: "POST",
            body: JSON.stringify({ target: "upload" }),
          });
          renderUploadResult(overlay, next);
        } catch (error) {
          toast(error.message, "error");
          applyButton.disabled = false;
        }
      });
    }

    for (const groupEl of container.querySelectorAll(".upload-keep-one")) {
      groupEl.addEventListener("click", async () => {
        const card = groupEl.closest(".group-card");
        const radios = [...card.querySelectorAll("input[type=radio]")];
        const keep = radios.find((radio) => radio.checked);
        if (!keep) return;
        const deleteIds = radios
          .map((radio) => radio.value)
          .filter((iconId) => iconId !== keep.value);
        const confirmed = await confirmDialog({
          title: "删除重复图标",
          message: "将保留选中项，删除其余 " + deleteIds.length + " 个图标，确定吗？",
          confirmText: "删除",
          danger: true,
        });
        if (!confirmed) return;
        for (const iconId of deleteIds) {
          await api("/api/icons/" + iconId, { method: "DELETE" });
        }
        toast("已删除未选中项");
        if (window._iconsLoad) window._iconsLoad();
        const next = await api("/api/checks", {
          method: "POST",
          body: JSON.stringify({ target: "upload" }),
        });
        renderUploadResult(overlay, next);
      });
    }
  }

  function renderLibraryResult(overlay, libraryId, result) {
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
