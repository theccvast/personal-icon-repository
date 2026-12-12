/* 图标管理页（PRD 7.5、8.3、批次 8）。 */
(function () {
  "use strict";
  const { api, toast, confirmDialog, openModal, closeModal, showContextMenu } = window.App;

  const grid = document.getElementById("icon-grid");
  const empty = document.getElementById("icons-empty");
  const emptyText = document.getElementById("icons-empty-text");
  const prevBtn = document.getElementById("prev-page");
  const nextBtn = document.getElementById("next-page");
  const pagerInfo = document.getElementById("pager-info");
  const pagerPages = document.getElementById("pager-pages");
  const sourceFilter = document.getElementById("source-filter");
  const searchInput = document.getElementById("search-input");
  const searchButton = document.getElementById("search-button");
  const advancedToggle = document.getElementById("advanced-toggle");
  const advancedPanel = document.getElementById("advanced-panel");
  const advSource = document.getElementById("adv-source");
  const advFields = document.getElementById("adv-fields");
  const letterBar = document.getElementById("letter-bar");
  const uploadButton = document.getElementById("upload-button");
  const uploadInput = document.getElementById("upload-input");

  let currentPage = 1;
  let totalCount = 0;
  let lastPageSize = 0;
  let loading = false;
  let observer = null;
  let currentInitial = "";

  /* ---- 页大小：min(180, max(60, 列数×12)) ---- */
  function computePageSize() {
    const width = grid.clientWidth || window.innerWidth - 320;
    const columns = Math.max(1, Math.floor(width / 132));
    return Math.min(180, Math.max(60, columns * 12));
  }

  async function loadSources() {
    const selects = [sourceFilter, advSource];
    const resetSelects = () => {
      for (const select of selects) {
        const allOption = document.createElement("option");
        allOption.value = "all";
        allOption.textContent = "全部";
        select.replaceChildren(allOption);
      }
    };

    // 不保留模板中的旧 value="upload"；来源筛选值必须始终是 Source ID。
    resetSelects();
    try {
      const response = await api("/api/sources");
      const items = Array.isArray(response.items) ? response.items : [];
      const groups = [
        ["upload", "本地"],
        ["git", "Git 仓库"],
        ["api", "API"],
        ["resolver", "URL 解析器"],
      ];

      for (const select of selects) {
        for (const [sourceType, label] of groups) {
          const groupItems = items.filter((item) => item.source_type === sourceType);
          if (groupItems.length === 0) continue;

          const group = document.createElement("optgroup");
          group.label = label;
          for (const item of groupItems) {
            if (!item.source_id || !item.name) continue;
            const option = document.createElement("option");
            option.value = item.source_id;
            option.textContent = item.name;
            group.appendChild(option);
          }
          if (group.children.length > 0) select.appendChild(group);
        }
      }
    } catch (_error) {
      // 来源列表加载失败时只保留“全部”，避免提交旧的 upload 特判值。
    }
  }

  function buildQuery(extra) {
    const params = new URLSearchParams();
    params.set("page_size", computePageSize());
    const advanced = !advancedPanel.hidden;
    if (advanced) {
      params.set("source", advSource.value);
      if (searchInput.value.trim()) {
        params.set("q", searchInput.value.trim());
        params.set("fields", advFields.value);
      }
      const formats = [...document.querySelectorAll("#adv-formats input:checked")]
        .map((input) => input.value);
      if (formats.length) params.set("formats", formats.join(","));
    } else {
      params.set("source", sourceFilter.value);
      if (searchInput.value.trim()) {
        params.set("q", searchInput.value.trim());
        params.set("fields", "display_name");
      }
    }
    if (currentInitial) params.set("initial", currentInitial);
    for (const [key, value] of Object.entries(extra || {})) {
      if (value !== null && value !== undefined) params.set(key, value);
    }
    return params.toString();
  }

  async function load(fresh) {
    if (loading) return;
    loading = true;
    try {
      if (fresh) currentPage = 1;
      lastPageSize = computePageSize();
      const query = buildQuery({ page: currentPage });
      const data = await api("/api/icons?" + query);
      totalCount = data.total_count || 0;
      renderGrid(data.items);
      updatePager();
    } catch (error) {
      toast(error.message, "error");
    } finally {
      loading = false;
    }
  }

  function renderGrid(items) {
    grid.innerHTML = "";
    empty.hidden = items.length > 0;
    if (items.length === 0) {
      emptyText.textContent = advancedPanel.hidden && !searchInput.value.trim()
        ? "没有图标，点击右上角“上传”添加"
        : "没有匹配的图标";
    }
    if (observer) observer.disconnect();
    observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            const img = entry.target;
            if (img.dataset.src) {
              img.src = img.dataset.src;
              img.removeAttribute("data-src");
            }
            observer.unobserve(img);
          }
        }
      },
      { rootMargin: "200px" }
    );
    for (const item of items) {
      const card = document.createElement("div");
      card.className = "icon-card";
      card.dataset.iconId = item.icon_id;
      card.dataset.displayName = item.display_name;
      card.dataset.libraryId = item.library_id || "";
      card.dataset.originalName = item.original_name;
      card.dataset.format = item.format || "";
      card.dataset.sourcePath = item.source_path || "";
      const sourceName = item.source_name || item.library_name || item.library_id;
      card.innerHTML =
        '<div class="thumbnail">' +
          '<img data-src="' + item.thumbnail_url + '" alt="' + escapeHtml(item.display_name) + '">' +
        "</div>" +
        '<div class="filename" title="' + escapeHtml(item.display_name) + '">' +
          escapeHtml(item.display_name) + "</div>" +
        '<div class="source">' + escapeHtml(sourceName) + "</div>" +
        '<div class="card-actions">' +
          '<button class="btn btn-ghost btn-icon btn-sm action-zoom" type="button" title="放大">' +
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/><path d="M8 11h6M11 8v6"/></svg></button>' +
          '<button class="btn btn-ghost btn-icon btn-sm action-delete" type="button" title="删除">' +
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg></button>' +
        "</div>";
      const img = card.querySelector("img");
      observer.observe(img);
      card.addEventListener("click", (event) => {
        if (event.target.closest("button")) return;
        copyLink(cardItem(card), defaultKind());
      });
      card.addEventListener("contextmenu", (event) => {
        event.preventDefault();
        showContextMenu(event, [
          {
            label: "修改显示名称",
            svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/></svg>',
            action: () => openRename(item),
          },
          {
            separator: true,
          },
          {
            label: "复制 ID 链接（无扩展名）",
            action: () => copyLink(cardItem(card), "id"),
          },
          {
            label: "复制 ID 链接（带扩展名）",
            action: () => copyLink(cardItem(card), "id_ext"),
          },
          {
            label: "复制路径链接",
            action: () => copyLink(cardItem(card), "path"),
          },
        ]);
      });
      grid.appendChild(card);
    }
  }

  /* 同步发布成功（phase=done）后自动刷新图标网格（PRD 13.4 事件流） */
  document.addEventListener("sync-event", (event) => {
    if (event.detail && event.detail.phase === "done") load(true);
  });

  /* ---- 复制链接（PRD 8.4.4） ---- */
  const COPY = window.COPY_CONFIG || {
    root_url: "", default_mode: "id", id_include_extension: false,
  };

  function cardItem(card) {
    return {
      icon_id: card.dataset.iconId,
      display_name: card.dataset.displayName,
      library_id: card.dataset.libraryId,
      original_name: card.dataset.originalName,
      format: card.dataset.format,
      source_path: card.dataset.sourcePath,
    };
  }

  function defaultKind() {
    if (COPY.default_mode === "path") return "path";
    return COPY.id_include_extension ? "id_ext" : "id";
  }

  function buildLink(item, kind) {
    const root = (COPY.root_url || "").replace(/\/+$/, "");
    if (kind === "id") return root + "/" + item.icon_id;
    if (kind === "id_ext") return root + "/" + item.icon_id + "." + item.format;
    if (kind === "path") {
      if (item.library_id === "upload") {
        return root + "/u/" + item.original_name;
      }
      return root + "/l/" + item.library_id + "/" + item.source_path;
    }
    return "";
  }

  async function copyLink(item, kind) {
    const url = buildLink(item, kind);
    if (!url) {
      toast("无法生成链接", "error");
      return;
    }
    try {
      await copyText(url);
      toast("已复制链接");
    } catch (_error) {
      toast("复制失败，请检查浏览器剪贴板权限", "error");
    }
  }

  async function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return;
    }
    // 非安全上下文（http://局域网 IP 等）降级：临时 textarea + execCommand
    const textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.setAttribute("readonly", "");
    textarea.style.position = "fixed";
    textarea.style.top = "0";
    textarea.style.opacity = "0";
    document.body.appendChild(textarea);
    textarea.select();
    const ok = document.execCommand("copy");
    textarea.remove();
    if (!ok) throw new Error("copy failed");
  }

  function totalPages() {
    const size = computePageSize();
    return Math.max(1, Math.ceil(totalCount / size));
  }

  function pageWindow(total, current) {
    const narrow = window.innerWidth <= 767;
    const head = narrow ? 1 : 3;
    const around = narrow ? 1 : 2;
    const tail = narrow ? 1 : 3;
    const wanted = new Set();
    for (let i = 1; i <= Math.min(head, total); i++) wanted.add(i);
    for (let i = Math.max(1, current - around);
         i <= Math.min(total, current + around); i++) wanted.add(i);
    for (let i = Math.max(1, total - tail + 1); i <= total; i++) wanted.add(i);
    return [...wanted].sort((a, b) => a - b);
  }

  function updatePager() {
    const total = totalPages();
    if (totalCount > 0 && currentPage > total) {
      currentPage = total;
      load(false);
      return;
    }
    prevBtn.disabled = currentPage <= 1;
    nextBtn.disabled = currentPage >= total;
    pagerInfo.textContent = totalCount > 0
      ? "第 " + currentPage + " / " + total + " 页"
      : "";
    let html = "";
    let previous = 0;
    for (const page of pageWindow(total, currentPage)) {
      if (previous && page - previous > 1) {
        html += '<span class="pager-ellipsis">…</span>';
      }
      html += '<button class="pager-page' +
        (page === currentPage ? " pager-page-current" : "") +
        '" type="button" data-page="' + page + '">' + page + "</button>";
      previous = page;
    }
    pagerPages.innerHTML = html;
  }

  function nextPage() {
    if (currentPage >= totalPages()) return;
    currentPage += 1;
    load(false);
  }

  function prevPage() {
    if (currentPage <= 1) return;
    currentPage -= 1;
    load(false);
  }

  function jumpToPage(page) {
    if (page < 1 || page === currentPage) return;
    currentPage = page;
    load(false);
  }

  prevBtn.addEventListener("click", prevPage);
  nextBtn.addEventListener("click", nextPage);
  pagerPages.addEventListener("click", (event) => {
    const button = event.target.closest(".pager-page");
    if (!button) return;
    jumpToPage(Number(button.dataset.page));
  });

  let resizeTimer = null;
  window.addEventListener("resize", () => {
    if (resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      const size = computePageSize();
      if (size !== lastPageSize) {
        lastPageSize = size;
        load(false);
      }
    }, 200);
  });

  /* ---- 放大预览 ---- */
  function openZoom(item) {
    const overlay = openModal(
      '<div class="modal-header"><h3 class="modal-title">' + escapeHtml(item.display_name) + "</h3>" +
        '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
        '<div class="modal-body"><img class="preview" src="/api/icons/' + item.icon_id + "/source\" alt=\"" +
        escapeHtml(item.display_name) + '"></div>'
    );
    overlay.querySelector(".modal-close").addEventListener("click", closeModal);
  }

  /* ---- 改名 ---- */
  function openRename(item) {
    const overlay = openModal(
      '<div class="modal-header"><h3 class="modal-title">修改显示名称</h3>' +
        '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
        '<div class="modal-body"><div class="form-row">' +
        '<label class="form-label" for="rename-input">显示名称</label>' +
        '<input id="rename-input" class="input" type="text" value="' + escapeHtml(item.display_name) + '">' +
        "</div></div>" +
        '<div class="modal-footer">' +
        '<button class="btn btn-outline modal-cancel" type="button">取消</button>' +
        '<button class="btn btn-primary modal-confirm" type="button">保存</button></div>'
    );
    const input = overlay.querySelector("#rename-input");
    input.focus();
    input.select();
    const done = () => closeModal();
    overlay.querySelector(".modal-cancel").addEventListener("click", done);
    overlay.querySelector(".modal-close").addEventListener("click", done);
    overlay.querySelector(".modal-confirm").addEventListener("click", async () => {
      const displayName = input.value.trim();
      if (!displayName) {
        toast("显示名称不能为空", "error");
        return;
      }
      try {
        await api("/api/icons/" + item.icon_id, {
          method: "PATCH",
          body: JSON.stringify({ display_name: displayName }),
        });
        closeModal();
        toast("已改名");
        load(false);
      } catch (error) {
        toast(error.message, "error");
      }
    });
  }

  /* ---- 删除 ---- */
  async function deleteIcon(item) {
    const confirmed = await confirmDialog({
      title: "删除图标",
      message: "确定删除“" + item.display_name + "”吗？此操作不可撤销。",
      confirmText: "删除",
      danger: true,
    });
    if (!confirmed) return;
    try {
      await api("/api/icons/" + item.icon_id, { method: "DELETE" });
      toast("已删除");
      load(false);
    } catch (error) {
      toast(error.message, "error");
    }
  }

  grid.addEventListener("click", (event) => {
    const card = event.target.closest(".icon-card");
    if (!card) return;
    const item = {
      icon_id: card.dataset.iconId,
      display_name: card.dataset.displayName,
    };
    if (event.target.closest(".action-zoom")) openZoom(item);
    else if (event.target.closest(".action-delete")) deleteIcon(item);
  });

  /* ---- 筛选与搜索 ---- */
  sourceFilter.addEventListener("change", () => load(true));
  const searchToggle = document.getElementById("search-toggle");
  const searchBox = document.querySelector(".search-box");
  const closeSearch = () => searchBox.classList.remove("search-open");
  searchButton.addEventListener("click", () => { load(true); closeSearch(); });
  searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") { load(true); closeSearch(); }
  });
  if (searchToggle) {
    searchToggle.addEventListener("click", () => {
      searchBox.classList.add("search-open");
      searchInput.focus();
    });
    document.addEventListener("click", (event) => {
      if (!event.target.closest(".search-box, #search-toggle")) closeSearch();
    });
  }
  advancedToggle.addEventListener("click", () => {
    advancedPanel.hidden = !advancedPanel.hidden;
    advancedToggle.textContent = advancedPanel.hidden ? "高级搜索" : "收起高级搜索";
  });
  advSource.addEventListener("change", () => load(true));
  advFields.addEventListener("change", () => load(true));
  document.getElementById("adv-formats").addEventListener("change", () => load(true));
  letterBar.addEventListener("click", (event) => {
    const btn = event.target.closest(".letter-btn");
    if (!btn) return;
    currentInitial = btn.dataset.initial || "";
    letterBar.querySelectorAll(".letter-btn").forEach((el) =>
      el.classList.toggle("active", el === btn)
    );
    load(true);
  });

  /* ---- 上传（批次 15：弹窗，本地上传 + 链接上传） ---- */
  const uploadModal = document.getElementById("upload-modal");
  const uploadTabLocal = document.getElementById("upload-tab-local");
  const uploadTabUrl = document.getElementById("upload-tab-url");
  const uploadPanelLocal = document.getElementById("upload-panel-local");
  const uploadPanelUrl = document.getElementById("upload-panel-url");
  const dropZone = document.getElementById("drop-zone");
  const uploadFolderInput = document.getElementById("upload-folder-input");
  const uploadFileList = document.getElementById("upload-file-list");
  const uploadSubmit = document.getElementById("upload-submit");
  const urlSubmit = document.getElementById("url-submit");
  const urlInput = document.getElementById("url-input");
  const urlFilename = document.getElementById("url-filename");
  let pendingFiles = [];

  function openUploadModal() {
    uploadModal.hidden = false;
    window.App.syncBodyLock();
  }
  function closeUploadModal() {
    uploadModal.hidden = true;
    pendingFiles = [];
    renderUploadFileList();
    uploadInput.value = "";
    uploadFolderInput.value = "";
    window.App.syncBodyLock();
  }
  function setUploadTab(mode) {
    const isUrl = mode === "url";
    uploadTabLocal.classList.toggle("active", !isUrl);
    uploadTabUrl.classList.toggle("active", isUrl);
    uploadPanelLocal.hidden = isUrl;
    uploadPanelUrl.hidden = !isUrl;
    uploadSubmit.hidden = isUrl;
    urlSubmit.hidden = !isUrl;
  }
  function renderUploadFileList() {
    uploadFileList.innerHTML = "";
    for (const file of pendingFiles) {
      const el = document.createElement("div");
      el.className = "upload-file";
      el.textContent = file.name;
      uploadFileList.appendChild(el);
    }
  }
  function addPendingFiles(files) {
    for (const file of files) pendingFiles.push(file);
    renderUploadFileList();
  }

  uploadButton.addEventListener("click", openUploadModal);
  document.getElementById("upload-modal-close").addEventListener("click", closeUploadModal);
  document.getElementById("upload-cancel").addEventListener("click", closeUploadModal);
  uploadModal.addEventListener("click", (event) => {
    if (event.target === uploadModal) closeUploadModal();
  });
  uploadTabLocal.addEventListener("click", () => setUploadTab("local"));
  uploadTabUrl.addEventListener("click", () => setUploadTab("url"));

  dropZone.addEventListener("click", () => uploadInput.click());
  document.getElementById("pick-files").addEventListener("click", () => uploadInput.click());
  document.getElementById("pick-folder").addEventListener("click", () => uploadFolderInput.click());
  uploadInput.addEventListener("change", () => {
    addPendingFiles(uploadInput.files);
    uploadInput.value = "";
  });
  uploadFolderInput.addEventListener("change", () => {
    addPendingFiles(
      [...uploadFolderInput.files].filter((file) => !file.webkitRelativePath.includes("/"))
    );
    uploadFolderInput.value = "";
  });

  ["dragenter", "dragover"].forEach((type) =>
    dropZone.addEventListener(type, (event) => {
      event.preventDefault();
      dropZone.classList.add("dragover");
    })
  );
  ["dragleave", "drop"].forEach((type) =>
    dropZone.addEventListener(type, (event) => {
      event.preventDefault();
      dropZone.classList.remove("dragover");
    })
  );
  dropZone.addEventListener("drop", (event) => {
    if (event.dataTransfer.files && event.dataTransfer.files.length) {
      addPendingFiles(event.dataTransfer.files);
    }
  });

  async function doUpload(confirmOverwrite) {
    if (pendingFiles.length === 0) {
      toast("请先选择文件", "error");
      return;
    }
    const form = new FormData();
    for (const file of pendingFiles) form.append("files", file);
    if (confirmOverwrite) form.append("confirm_overwrite", "true");
    try {
      const results = await api("/api/upload", { method: "POST", body: form });
      toast("上传完成：" + results.length + " 个图标");
      closeUploadModal();
      load(true);
    } catch (error) {
      if (error.code === "conflict_name_exists" && !confirmOverwrite && pendingFiles.length === 1) {
        const names = (error.details && error.details.names) || [];
        const confirmed = await confirmDialog({
          title: "同名覆盖",
          message: "已存在同名图标：" + names.join("、") + "。确认覆盖？",
          confirmText: "覆盖",
          danger: true,
        });
        if (confirmed) doUpload(true);
        return;
      }
      toast(error.message, "error");
    }
  }
  uploadSubmit.addEventListener("click", () => doUpload(false));

  /* ---- 链接上传 ---- */
  let suggestSeq = 0;
  async function suggestName(source) {
    const url = urlInput.value.trim();
    if (!url) {
      toast("请先输入链接地址", "error");
      return;
    }
    const requestId = ++suggestSeq;
    try {
      const data = await api("/api/upload/suggest-name", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url, source }),
      });
      if (requestId === suggestSeq) urlFilename.value = data.filename;
    } catch (error) {
      if (requestId === suggestSeq) {
        urlFilename.value = "";
        toast(error.message, "error");
      }
    }
  }
  document.getElementById("name-filename").addEventListener("click", () => suggestName("filename"));
  document.getElementById("name-site").addEventListener("click", () => suggestName("site"));
  urlInput.addEventListener("input", () => {
    suggestSeq += 1;
    urlFilename.value = "";
  });

  async function doUrlUpload(overwrite) {
    const url = urlInput.value.trim();
    if (!url) {
      toast("请先输入链接地址", "error");
      return;
    }
    try {
      const result = await api("/api/upload/from-url", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url,
          filename: urlFilename.value.trim(),
          overwrite,
        }),
      });
      toast("已保存：" + result.display_name);
      closeUploadModal();
      load(true);
    } catch (error) {
      if (error.code === "conflict_name_exists" && !overwrite) {
        const names = (error.details && error.details.names) || [];
        const confirmed = await confirmDialog({
          title: "同名覆盖",
          message: "已存在同名图标：" + names.join("、") + "。确认覆盖？",
          confirmText: "覆盖",
          danger: true,
        });
        if (confirmed) doUrlUpload(true);
        return;
      }
      toast(error.message, "error");
    }
  }
  urlSubmit.addEventListener("click", () => doUrlUpload(false));
  setUploadTab("local");

  /* ---- 页面初始化 ---- */
  window.addEventListener("resize", () => load(false));
  /* ---- 回收站（独立视图，不复用状态筛选） ---- */
  const trashButton = document.getElementById("trash-button");
  async function openTrash() {
    const data = await api("/api/icons?status=trashed&page_size=180");
    const items = data.items || [];
    const list = items.length
      ? items.map((it) => '<div class="trash-item">' +
          '<img class="trash-thumb" src="/api/icons/' + it.icon_id + '/thumbnail" alt="">' +
          '<div class="trash-name">' + escapeHtml(it.display_name) + "</div>" +
          '<div class="btn-group"><button class="btn btn-outline btn-sm" data-trash-act="restore" data-id="' + it.icon_id + '">恢复</button>' +
          '<button class="btn btn-outline btn-sm" data-trash-act="delete" data-id="' + it.icon_id + '">彻底删除</button></div>' +
        "</div>").join("")
      : '<p class="pager-info">回收站为空</p>';
    const overlay = openModal(
      '<div class="modal-header"><h3 class="modal-title">回收站</h3>' +
        '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
        '<div class="modal-body">' + list + "</div>" +
        '<div class="modal-footer"><button class="btn btn-outline" id="trash-clear">清空回收站</button>' +
        '<button class="btn btn-outline modal-cancel" type="button">关闭</button></div>'
    );
    overlay.querySelector(".modal-close").addEventListener("click", closeModal);
    overlay.querySelector(".modal-cancel").addEventListener("click", closeModal);
    overlay.querySelector("#trash-clear").addEventListener("click", async () => {
      if (!confirm("清空回收站将彻底删除其中全部图标，不可恢复，确认？")) return;
      await api("/api/icons/trash/clear", { method: "POST" });
      toast("已清空回收站");
      closeModal();
    });
    overlay.querySelectorAll("[data-trash-act]").forEach((b) => {
      b.addEventListener("click", async () => {
        const id = b.dataset.id;
        if (b.dataset.trashAct === "restore") {
          await api("/api/icons/" + id + "/restore", { method: "POST" });
          toast("已恢复");
        } else {
          if (!confirm("彻底删除不可恢复，确认？")) return;
          await api("/api/icons/" + id + "/permanent-delete", { method: "POST" });
          toast("已彻底删除");
        }
        closeModal();
        openTrash();
        load(false);
      });
    });
  }
  if (trashButton) trashButton.addEventListener("click", openTrash);

  loadSources().then(() => load(true));
  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
  window._iconsLoad = load; // 供 checks.js 删除/改名后刷新
  window._iconsFresh = () => load(true);
})();
