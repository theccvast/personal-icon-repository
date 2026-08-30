/* 设置（批次 10/12 改造）：图标管理页大弹窗，内部视图层级切换。
 * home（入口）→ 访问认证 / 普通设置 / Libraries（列表→详情→同步·目录·删除）/ 通知历史。 */
(function () {
  "use strict";
  const { api, toast, confirmDialog, openModal, closeModal, openDirPicker } = window.App;

  const settingsButton = document.getElementById("settings-button");

  const ACTIVE_PHASES = new Set([
    "resolving", "cloning", "parsing", "downloading", "publishing",
  ]);
  const PHASE_LABELS = {
    resolving: "解析远端",
    cloning: "克隆仓库",
    parsing: "分析变化",
    downloading: "下载图标",
    publishing: "发布中",
  };
  const PHASE_TEXT = {
    preparing: "准备中",
    publishing: "发布中",
    done: "已完成",
    failed: "失败",
    cancelled: "已取消",
    conflict: "冲突",
  };
  const VIEW_TITLES = {
    home: "设置",
    auth: "访问认证",
    general: "普通设置",
    libraries: "Libraries",
    "notifications-history": "通知历史",
  };

  let overlay = null;
  let bodyEl = null;
  let backBtn = null;
  let titleEl = null;
  let currentView = "home";
  let currentLibraryId = null;

  function openSettings() {
    overlay = openModal(
      '<div class="modal-header">' +
        '<button id="settings-back" class="btn btn-ghost btn-sm" type="button" hidden>← 返回</button>' +
        '<h3 id="settings-title" class="modal-title">设置</h3>' +
        '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button>' +
        "</div>" +
        '<div class="modal-body modal-body-scroll" id="settings-body"></div>'
    );
    overlay.querySelector(".modal").classList.add("modal-lg");
    overlay.querySelector(".modal-close").addEventListener("click", closeModal);
    backBtn = overlay.querySelector("#settings-back");
    titleEl = overlay.querySelector("#settings-title");
    bodyEl = overlay.querySelector("#settings-body");
    backBtn.addEventListener("click", goBack);
    showView("home");
  }

  function showView(view, libraryId) {
    currentView = view;
    currentLibraryId = libraryId || null;
    titleEl.textContent = view === "library-detail"
      ? "Library 详情"
      : (VIEW_TITLES[view] || "设置");
    backBtn.hidden = view === "home";
    bodyEl.innerHTML = "";
    if (view === "home") renderHome();
    else if (view === "auth") renderAuth();
    else if (view === "general") renderGeneral();
    else if (view === "libraries") renderLibraries();
    else if (view === "notifications-history") renderNotificationsHistory();
    else if (view === "library-detail" && currentLibraryId) {
      renderLibraryDetail(currentLibraryId);
    }
  }

  function goBack() {
    if (currentView === "library-detail") showView("libraries");
    else showView("home");
  }

  function renderHome() {
    const entries = [
      { view: "auth", label: "访问认证", desc: "设置 / 修改 / 清除访问密码" },
      { view: "general", label: "普通设置", desc: "同步记录保留、自动同步、复制模式、主题模式等" },
      { view: "libraries", label: "Libraries", desc: "管理 Git 图标来源：同步、目录、删除" },
      { view: "notifications-history", label: "通知历史", desc: "回顾已发生的同步失败 / 冲突等通知" },
    ];
    bodyEl.innerHTML = entries
      .map(
        (entry) =>
          '<button class="settings-entry" data-view="' + entry.view + '" type="button">' +
            '<span class="settings-entry-title">' + entry.label + "</span>" +
            '<span class="settings-entry-desc">' + entry.desc + "</span>" +
          "</button>"
      )
      .join("");
    bodyEl.querySelectorAll(".settings-entry").forEach((el) => {
      el.addEventListener("click", () => showView(el.dataset.view));
    });
  }

  /* ---- 访问认证 ---- */
  function renderAuth() {
    bodyEl.innerHTML = '<p class="muted">加载中…</p>';
    api("/api/auth/status")
      .then((status) => {
        if (status.auth_enabled) {
          bodyEl.innerHTML =
            '<div class="card"><div class="card-body">' +
              '<p class="auth-note">密码设置属于访问认证区，不随普通设置同步；清除密码后回到无认证直开状态。</p>' +
              '<form id="password-change-form">' +
                '<div class="form-row"><label class="form-label" for="password-current">当前密码</label>' +
                '<input id="password-current" class="input" type="password" autocomplete="current-password"></div>' +
                '<div class="form-row"><label class="form-label" for="password-new">新密码（至少 8 位）</label>' +
                '<input id="password-new" class="input" type="password" autocomplete="new-password"></div>' +
                '<div class="auth-actions">' +
                  '<button class="btn btn-primary" type="submit">修改密码</button>' +
                  '<button id="password-clear" class="btn btn-outline" type="button">清除密码</button>' +
                "</div>" +
              "</form>" +
            "</div></div>";
          const currentInput = bodyEl.querySelector("#password-current");
          const newInput = bodyEl.querySelector("#password-new");
          bodyEl.querySelector("#password-change-form").addEventListener("submit", async (event) => {
            event.preventDefault();
            const ok = await postPassword(
              { current_password: currentInput.value, new_password: newInput.value },
              "已修改密码，请重新登录",
            );
            if (ok) setTimeout(() => { location.href = "/login"; }, 800);
          });
          bodyEl.querySelector("#password-clear").addEventListener("click", async () => {
            if (!currentInput.value) {
              toast("请输入当前密码", "error");
              return;
            }
            const ok = await postPassword(
              { current_password: currentInput.value },
              "已清除密码",
            );
            if (ok) setTimeout(() => location.reload(), 800);
          });
          return;
        }
        bodyEl.innerHTML =
          '<div class="card"><div class="card-body">' +
            '<form id="password-setup-form">' +
              '<div class="form-row"><label class="form-label" for="password-new">密码（至少 8 位）</label>' +
              '<input id="password-new" class="input" type="password" autocomplete="new-password"></div>' +
              '<div class="form-row"><label class="form-label" for="password-confirm">确认密码</label>' +
              '<input id="password-confirm" class="input" type="password" autocomplete="new-password"></div>' +
              '<div class="auth-actions">' +
                '<button class="btn btn-primary" type="submit">设置密码</button>' +
              "</div>" +
            "</form>" +
          "</div></div>";
        bodyEl.querySelector("#password-setup-form").addEventListener("submit", async (event) => {
          event.preventDefault();
          const password = bodyEl.querySelector("#password-new").value;
          const confirm = bodyEl.querySelector("#password-confirm").value;
          if (password !== confirm) {
            toast("两次输入的密码不一致", "error");
            return;
          }
          const ok = await postPassword({ new_password: password }, "已设置密码");
          if (!ok) return;
          try {
            await api("/api/auth/login", {
              method: "POST",
              body: JSON.stringify({ password }),
            });
          } catch (_error) {
            /* 登录失败仍回登录页，由用户手动登录 */
          }
          setTimeout(() => { location.href = "/icons"; }, 300);
        });
      })
      .catch((error) => {
        bodyEl.innerHTML = '<p class="muted">加载失败：' + escapeHtml(error.message) + "</p>";
      });
  }

  async function postPassword(payload, okMessage) {
    try {
      await api("/api/settings/password", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      toast(okMessage);
      return true;
    } catch (error) {
      toast(error.message, "error");
      return false;
    }
  }

  /* ---- 普通设置 ---- */
  function renderGeneral() {
    bodyEl.innerHTML =
      '<div class="card"><div class="card-body">' +
        '<form id="settings-form">' +
          '<div class="form-row"><label class="form-label" for="sync-retention">同步记录保留上限（10–1000）</label>' +
          '<input id="sync-retention" class="input" type="number" min="10" max="1000"></div>' +
          '<div class="form-row"><label class="form-label" for="notification-retention">通知保留上限（10–100000）</label>' +
          '<input id="notification-retention" class="input" type="number" min="10" max="100000"></div>' +
          '<div class="form-row"><label class="form-label" for="sync-interval">自动同步间隔（1–168 小时）</label>' +
          '<input id="sync-interval" class="input" type="number" min="1" max="168"></div>' +
          '<div class="form-row"><label class="form-label" for="sync-concurrency">自动同步并发上限</label>' +
          '<input id="sync-concurrency" class="input" type="number" min="1"></div>' +
          '<div class="form-row"><label class="form-label" for="copy-mode">默认复制模式</label>' +
          '<select id="copy-mode" class="select"><option value="id">ID 链接</option><option value="path">路径链接</option></select></div>' +
          '<div class="form-row" id="ext-row"><label class="form-label" for="copy-ext">ID 链接带扩展名</label>' +
          '<label class="switch-label"><input id="copy-ext" class="input switch" type="checkbox"> 复制时包含文件扩展名</label></div>' +
          '<div class="form-row"><label class="form-label" for="custom-url">自定义复制地址（可选）</label>' +
          '<input id="custom-url" class="input" type="text" placeholder="https://icons.example.com"></div>' +
          '<div class="form-row"><label class="form-label" for="sync-proxy">同步代理地址（可选，支持 http/https/socks5/socks5h）</label>' +
          '<input id="sync-proxy" class="input" type="password" autocomplete="off" placeholder="socks5://host:port"></div>' +
          '<div class="form-row"><label class="form-label" for="theme-mode">主题模式</label>' +
          '<select id="theme-mode" class="select"><option value="system">跟随系统</option><option value="dark">深色</option><option value="light">浅色</option></select></div>' +
          '<div class="auth-actions"><button class="btn btn-primary" type="submit">保存设置</button></div>' +
        "</form>" +
      "</div></div>";

    const form = bodyEl.querySelector("#settings-form");
    const copyMode = bodyEl.querySelector("#copy-mode");
    const extRow = bodyEl.querySelector("#ext-row");

    function updateExtVisibility() {
      extRow.hidden = copyMode.value !== "id";
    }

    api("/api/settings")
      .then((data) => {
        bodyEl.querySelector("#sync-retention").value = data.sync_record_retention_limit;
        bodyEl.querySelector("#notification-retention").value = data.notification_retention_limit;
        bodyEl.querySelector("#sync-interval").value = data.auto_sync_interval_hours;
        bodyEl.querySelector("#sync-concurrency").value = data.max_concurrent_syncs;
        copyMode.value = data.default_copy_link_mode;
        bodyEl.querySelector("#copy-ext").checked = data.default_id_link_include_extension;
        bodyEl.querySelector("#custom-url").value = data.custom_copy_url || "";
        bodyEl.querySelector("#sync-proxy").value = data.sync_proxy_url || "";
        bodyEl.querySelector("#theme-mode").value = data.theme_mode;
        updateExtVisibility();
      })
      .catch((error) => toast(error.message, "error"));

    copyMode.addEventListener("change", updateExtVisibility);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const payload = {
        sync_record_retention_limit: Number(bodyEl.querySelector("#sync-retention").value),
        notification_retention_limit: Number(bodyEl.querySelector("#notification-retention").value),
        auto_sync_interval_hours: Number(bodyEl.querySelector("#sync-interval").value),
        max_concurrent_syncs: Number(bodyEl.querySelector("#sync-concurrency").value),
        default_copy_link_mode: copyMode.value,
        default_id_link_include_extension: bodyEl.querySelector("#copy-ext").checked,
        theme_mode: bodyEl.querySelector("#theme-mode").value,
        custom_copy_url: bodyEl.querySelector("#custom-url").value.trim() || null,
        sync_proxy_url: bodyEl.querySelector("#sync-proxy").value.trim() || null,
      };
      try {
        await api("/api/settings", { method: "PATCH", body: JSON.stringify(payload) });
        toast("设置已保存");
        setTimeout(() => location.reload(), 400);
      } catch (error) {
        toast(error.message, "error");
      }
    });
  }

  /* ---- Libraries 列表 ---- */
  function timeText(unix) {
    if (!unix) return "—";
    return new Date(unix * 1000).toLocaleString();
  }

  function statusBadge(item) {
    if (item.sync_queued) {
      return '<span class="badge badge-warning">队列中</span>';
    }
    if (item.sync_phase === "cancelled") {
      return '<span class="badge badge-warning">已取消</span>';
    }
    if (ACTIVE_PHASES.has(item.sync_phase)) {
      return '<span class="badge badge-primary">' +
        (PHASE_LABELS[item.sync_phase] || "正在同步") + "</span>";
    }
    if (item.sync_status === "pending") {
      if (item.last_sync_status === "failed") {
        const errorText = item.last_sync_error || item.sync_error || "初始化失败，请查看通知中心";
        return '<span class="badge badge-danger" title="' +
          escapeHtml(errorText) + '">初始化失败 · 可重试</span>';
      }
      if (item.last_sync_status === "cancelled") {
        return '<span class="badge badge-warning">初始化未完成</span>';
      }
      return '<span class="badge">未初始化</span>';
    }
    if (item.last_sync_status === "failed") {
      const errorText = item.last_sync_error || item.sync_error || "同步失败，请查看通知中心";
      return '<span class="badge badge-danger" title="' +
        escapeHtml(errorText) + '">同步失败</span>';
    }
    if (item.last_successful_sync_at) {
      return '<span class="badge badge-success">同步成功</span>';
    }
    return '<span class="badge">未同步</span>';
  }

  const REBUILDABLE_STATUSES = new Set(["missing", "corrupt", "mismatch"]);

  function identityBadge(item) {
    const status = item.identity_status;
    if (!status || status === "ok") return "";
    const tone = status === "duplicate" || status === "dir_missing"
      ? "badge-danger" : "badge-warning";
    const labels = {
      missing: "身份文件缺失",
      corrupt: "身份文件损坏",
      mismatch: "身份文件不匹配",
      duplicate: "身份重复",
      dir_missing: "目录缺失",
    };
    return '<span class="badge ' + tone + '" title="' +
      escapeHtml(item.identity_summary || "") + '">' +
      (labels[status] || status) + "</span>";
  }

  function repairButton(item) {
    if (!REBUILDABLE_STATUSES.has(item.identity_status)) return "";
    return '<button class="btn btn-outline btn-sm action-repair" type="button">修复</button>';
  }

  function renderLibraries() {
    bodyEl.innerHTML =
      '<div class="settings-toolbar">' +
        '<button id="add-library" class="btn btn-primary btn-sm" type="button">添加 Library</button>' +
      "</div>" +
      '<div id="library-grid" class="library-grid"></div>' +
      '<div id="libraries-empty" class="empty-state" hidden>' +
        "<p>暂无 Git Library</p></div>";

    const grid = bodyEl.querySelector("#library-grid");
    const empty = bodyEl.querySelector("#libraries-empty");

    function render(items) {
      grid.innerHTML = "";
      empty.hidden = items.length > 0;
      for (const item of items) {
        const card = document.createElement("div");
        const hasDirs = item.sync_dirs && item.sync_dirs.length > 0;
        card.className = "card library-card";
        card.dataset.libraryId = item.library_id;
        card.dataset.syncStatus = item.sync_status || "";
        card.dataset.hasDirs = hasDirs ? "1" : "";
        card.dataset.sourceUrl = item.source_url || "";
        card.dataset.syncPhase = item.sync_phase || "";
        card.innerHTML =
          '<div class="library-card-header">' +
            "<h2 class=\"library-name\">" + escapeHtml(item.display_name) + "</h2>" +
            '<span class="badge">' + escapeHtml(item.source_type) + "</span>" +
          "</div>" +
          '<div class="library-meta">' + statusBadge(item) +
            identityBadge(item) +
            "<span class=\"badge\">" + item.icon_count + " 个图标</span>" +
            '<label class="switch-label" title="自动同步">' +
              '<input class="switch auto-sync-switch" type="checkbox"' +
                ' data-library-id="' + item.library_id + '"' +
                (item.auto_sync_enabled ? " checked" : "") + "> 自动同步" +
            "</label>" +
          "</div>" +
          (item.unavailable_summary
            ? '<div class="library-alert">⚠ ' + escapeHtml(item.unavailable_summary) + "</div>"
            : "") +
          '<div class="library-url">' + escapeHtml(item.source_url) + "</div>" +
          '<div class="library-meta"><span>上次同步：' +
            timeText(item.last_successful_sync_at) + "</span></div>" +
          '<div class="library-actions">' +
            '<button class="btn btn-outline btn-sm action-sync" type="button">立即同步</button>' +
            '<button class="btn btn-outline btn-sm action-open" type="button">进入详情</button>' +
            repairButton(item) +
            (item.sync_queued || ACTIVE_PHASES.has(item.sync_phase)
              ? '<button class="btn btn-outline btn-sm action-cancel-sync" type="button">取消同步</button>'
              : "") +
            '<button class="btn btn-ghost btn-sm action-delete" type="button">删除</button>' +
          "</div>";
        grid.appendChild(card);
      }
    }

    function load() {
      api("/api/libraries")
        .then((items) => render(items))
        .catch((error) => toast(error.message, "error"));
    }

    grid.addEventListener("click", async (event) => {
      const card = event.target.closest(".library-card");
      if (!card) return;
      const libraryId = card.dataset.libraryId;
      if (event.target.closest(".action-sync")) {
        if (card.dataset.syncStatus === "pending" && card.dataset.hasDirs !== "1") {
          openDirPicker({
            sourceUrl: card.dataset.sourceUrl,
            branch: null,
            initialDirs: [],
            title: "选择同步目录",
            confirmText: "开始同步",
            onSubmit: async (dirs) => {
              await api("/api/libraries/" + libraryId, {
                method: "PATCH",
                body: JSON.stringify({ add_dirs: dirs }),
              });
              await api("/api/libraries/" + libraryId + "/sync", { method: "POST" });
              toast("已触发首次同步");
              load();
            },
          });
          return;
        }
        try {
          await api("/api/libraries/" + libraryId + "/sync", { method: "POST" });
          toast("已触发同步");
          load();
        } catch (error) {
          toast(error.message, "error");
        }
        return;
      }
      if (event.target.closest(".action-open")) {
        showView("library-detail", libraryId);
        return;
      }
      if (event.target.closest(".action-repair")) {
        openIdentityModal(libraryId, load);
        return;
      }
      if (event.target.closest(".action-cancel-sync")) {
        const running = ACTIVE_PHASES.has(card.dataset.syncPhase);
        const doCancel = async () => {
          try {
            await api("/api/libraries/" + libraryId + "/sync/cancel", { method: "POST" });
            toast("已取消同步");
            load();
          } catch (error) {
            toast(error.message, "error");
          }
        };
        if (running) {
          confirmDialog({
            title: "取消同步",
            message: "取消正在执行的同步属于危险操作，确认取消？",
            confirmText: "确认取消",
            danger: true,
          }).then((ok) => { if (ok) doCancel(); });
        } else {
          doCancel();
        }
        return;
      }
      if (event.target.closest(".action-delete")) {
        const confirmed = await confirmDialog({
          title: "删除 Library",
          message: "确定删除该 Library 及其全部图标吗？此操作不可撤销。",
          confirmText: "删除",
          danger: true,
        });
        if (!confirmed) return;
        try {
          await api("/api/libraries/" + libraryId, { method: "DELETE" });
          toast("已删除");
          load();
        } catch (error) {
          toast(error.message, "error");
        }
      }
    });

    grid.addEventListener("change", async (event) => {
      const input = event.target.closest(".auto-sync-switch");
      if (!input) return;
      try {
        await api("/api/libraries/" + input.dataset.libraryId, {
          method: "PATCH",
          body: JSON.stringify({ auto_sync_enabled: input.checked }),
        });
        toast("已更新自动同步");
        load();
      } catch (error) {
        toast(error.message, "error");
        load();
      }
    });

    bodyEl.querySelector("#add-library").addEventListener("click", () => {
      const overlay = openModal(
        '<div class="modal-header"><h3 class="modal-title">添加 Library</h3>' +
          '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
          '<div class="modal-body">' +
          '<div class="form-row"><label class="form-label" for="source-url">来源地址</label>' +
          '<input id="source-url" class="input" type="text" placeholder="https://github.com/user/repo.git"></div>' +
          '<div class="form-row"><label class="form-label" for="source-branch">分支（可选）</label>' +
          '<input id="source-branch" class="input" type="text" placeholder="main"></div>' +
          "</div>" +
          '<div class="modal-footer">' +
          '<button class="btn btn-outline modal-cancel" type="button">取消</button>' +
          '<button class="btn btn-primary modal-confirm" type="button">下一步</button>' +
          "</div>"
      );
      const done = () => closeModal();
      overlay.querySelector(".modal-cancel").addEventListener("click", done);
      overlay.querySelector(".modal-close").addEventListener("click", done);
      overlay.querySelector(".modal-confirm").addEventListener("click", () => {
        const sourceUrl = overlay.querySelector("#source-url").value.trim();
        if (!sourceUrl) {
          toast("请填写来源地址", "error");
          return;
        }
        const branch = overlay.querySelector("#source-branch").value.trim() || null;
        done();
        openDirPicker({
          sourceUrl,
          branch,
          initialDirs: [],
          title: "选择同步目录",
          confirmText: "添加",
          onSubmit: async (dirs) => {
            await api("/api/libraries", {
              method: "POST",
              body: JSON.stringify({ source_url: sourceUrl, branch, sync_dirs: dirs }),
            });
            toast("已提交，开始首次同步");
            load();
          },
        });
      });
    });

    load();
  }

  /* ---- Library 详情 ---- */
  function renderLibraryDetail(libraryId) {
    bodyEl.innerHTML = '<p class="muted">加载中…</p>';
    let displayName = "";
    let sourceUrl = "";
    let trackedBranch = null;
    let syncDirs = [];

    function rows(pairs) {
      return pairs
        .map(
          ([label, value]) =>
            "<tr><th>" + label + "</th><td>" + (value ?? "—") + "</td></tr>"
        )
        .join("");
    }

    function renderSyncRecords(records) {
      const syncTable = bodyEl.querySelector("#sync-table");
      if (records.length === 0) {
        syncTable.innerHTML =
          '<tr><td colspan="5" style="text-align:center;color:var(--muted-foreground)">暂无同步记录</td></tr>';
        return;
      }
      syncTable.innerHTML =
        "<thead><tr><th>开始时间</th><th>触发</th><th>状态</th><th>变更</th><th>远端版本</th></tr></thead>" +
        "<tbody>" +
        records
          .map((record) => {
            return (
              "<tr><td>" + timeText(record.started_at) + "</td>" +
              "<td>" + (record.trigger === "auto" ? "自动" : "手动") + "</td>" +
              "<td>" + (PHASE_TEXT[record.status] || record.status) + "</td>" +
              "<td>+" + record.added_count + " / ~" + record.modified_count +
              " / -" + record.deleted_count + "</td>" +
              "<td>" + escapeHtml(String(record.observed_remote_revision || "").slice(0, 8)) + "</td></tr>"
            );
          })
          .join("") +
        "</tbody>";
    }

    async function load() {
      try {
        const item = await api("/api/libraries/" + encodeURIComponent(libraryId));
        displayName = item.display_name;
        sourceUrl = item.source_url || "";
        trackedBranch = item.tracked_branch || null;
        syncDirs = item.sync_dirs || [];
        titleEl.textContent = item.display_name + " · Library 详情";
        bodyEl.innerHTML =
          '<div class="card"><div class="card-body" style="padding:0">' +
            "<table class=\"detail-table\">" + rows([
              ["原始名称", escapeHtml(item.original_name)],
              ["显示名称", escapeHtml(item.display_name) +
                (item.sync_status === "ready"
                  ? ' <button class="btn btn-outline btn-sm action-rename" type="button">改名</button>'
                  : ' <span class="badge">未初始化完成，不支持改名</span>')],
              ["Library ID", escapeHtml(item.library_id)],
              ["来源类型", escapeHtml(item.source_type)],
              ["来源地址", '<a href="' + escapeHtml(item.source_url) + '" target="_blank" rel="noopener">' + escapeHtml(item.source_url) + "</a>"],
              ["同步目录", (item.sync_dirs && item.sync_dirs.length
                ? escapeHtml(item.sync_dirs.join(", "))
                : "—") +
                ' <button class="btn btn-outline btn-sm action-add-dirs" type="button">添加目录</button>'],
              ["自动同步", item.auto_sync_enabled ? "开启" : "关闭"],
              ["上次同步尝试", timeText(item.last_sync_attempt_at)],
              ["上次同步成功", timeText(item.last_successful_sync_at)],
              ["图标数量", item.icon_count],
            ]) + "</table></div></div>" +
          '<div class="card"><div class="card-header-row"><h2 class="card-title">同步记录</h2></div>' +
            '<div class="card-body" style="padding:0">' +
              '<div class="table-scroll"><table id="sync-table" class="detail-table"></table></div>' +
            "</div></div>" +
          '<div class="settings-toolbar">' +
            '<button id="sync-library" class="btn btn-primary btn-sm" type="button">立即同步</button>' +
            '<button id="delete-library" class="btn btn-ghost btn-sm" type="button">删除 Library</button>' +
          "</div>";

        renderSyncRecords(item.sync_records || []);
        bodyEl.querySelector("#sync-library").addEventListener("click", async () => {
          if (item.sync_status === "pending" && (!syncDirs || syncDirs.length === 0)) {
            openDirPicker({
              sourceUrl,
              branch: trackedBranch,
              initialDirs: syncDirs,
              title: "选择同步目录",
              confirmText: "开始同步",
              onSubmit: async (dirs) => {
                await api("/api/libraries/" + encodeURIComponent(libraryId), {
                  method: "PATCH",
                  body: JSON.stringify({ add_dirs: dirs }),
                });
                await api("/api/libraries/" + encodeURIComponent(libraryId) + "/sync", {
                  method: "POST",
                });
                toast("已触发首次同步");
                load();
              },
            });
            return;
          }
          try {
            await api("/api/libraries/" + encodeURIComponent(libraryId) + "/sync", {
              method: "POST",
            });
            toast("已触发同步");
            load();
          } catch (error) {
            toast(error.message, "error");
          }
        });
        bodyEl.querySelector("#delete-library").addEventListener("click", async () => {
          const confirmed = await confirmDialog({
            title: "删除 Library",
            message: "确定删除该 Library 及其全部图标吗？此操作不可撤销。",
            confirmText: "删除",
            danger: true,
          });
          if (!confirmed) return;
          try {
            await api("/api/libraries/" + encodeURIComponent(libraryId), {
              method: "DELETE",
            });
            showView("libraries");
          } catch (error) {
            toast(error.message, "error");
          }
        });
        bodyEl.querySelector(".detail-table").addEventListener("click", (event) => {
          if (event.target.closest(".action-add-dirs")) {
            openDirPicker({
              sourceUrl,
              branch: trackedBranch,
              initialDirs: syncDirs,
              title: "添加同步目录",
              confirmText: "添加",
              onSubmit: async (_checked, added) => {
                if (added.length === 0) {
                  toast("所选目录已在同步范围内");
                  return false;
                }
                await api("/api/libraries/" + encodeURIComponent(libraryId), {
                  method: "PATCH",
                  body: JSON.stringify({ add_dirs: added }),
                });
                toast("已添加同步目录");
                load();
              },
            });
            return;
          }
          if (!event.target.closest(".action-rename")) return;
          const renameOverlay = openModal(
            '<div class="modal-header"><h3 class="modal-title">修改显示名称</h3>' +
              '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
              '<div class="modal-body">' +
              '<label class="form-label" for="rename-library-input">显示名称</label>' +
              '<input id="rename-library-input" class="input" type="text"></div>' +
              '<div class="modal-footer">' +
              '<button class="btn btn-outline modal-cancel" type="button">取消</button>' +
              '<button class="btn btn-primary modal-confirm" type="button">保存</button></div>'
          );
          const input = renameOverlay.querySelector("#rename-library-input");
          input.value = displayName;
          input.focus();
          const close = () => closeModal();
          renameOverlay.querySelector(".modal-close").addEventListener("click", close);
          renameOverlay.querySelector(".modal-cancel").addEventListener("click", close);
          renameOverlay.querySelector(".modal-confirm").addEventListener("click", async () => {
            try {
              await api("/api/libraries/" + encodeURIComponent(libraryId), {
                method: "PATCH",
                body: JSON.stringify({ display_name: input.value }),
              });
              close();
              toast("已改名");
              load();
            } catch (error) {
              toast(error.message, "error");
            }
          });
        });
      } catch (error) {
        toast(error.message, "error");
        if (error.code === "library_not_found") {
          titleEl.textContent = "Library 不存在";
        }
      }
    }

    load();
  }

  /* ---- identity 修复面板（PRD 8.8.3） ---- */
  async function openIdentityModal(libraryId, afterRebuild) {
    let data;
    try {
      data = await api("/api/libraries/" + libraryId + "/identity");
    } catch (error) {
      toast(error.message, "error");
      return;
    }
    const statusLabels = {
      missing: "身份文件缺失",
      corrupt: "身份文件损坏",
      mismatch: "身份文件不匹配",
      duplicate: "身份重复（多个目录匹配）",
      dir_missing: "目录缺失",
      ok: "正常",
    };
    const authoritative = data.authoritative || {};
    const diffRows = (data.diff || []).map(function (entry) {
      return "<tr><td>" + escapeHtml(entry.field) + "</td>" +
        "<td>" + escapeHtml(entry.current) + "</td>" +
        "<td>" + escapeHtml(entry.authoritative) + "</td></tr>";
    }).join("");
    const overlay = openModal(
      '<div class="modal-header"><h3 class="modal-title">修复身份文件</h3>' +
        '<button class="btn btn-ghost btn-sm modal-close" type="button">×</button></div>' +
        '<div class="modal-body">' +
        '<p class="pending-meta">状态：' + (statusLabels[data.status] || data.status) +
          (data.rebuildable ? "（可重建）" : "（不可自动修复）") + "</p>" +
        "<p class=\"pending-meta\">目标路径：<code>" + escapeHtml(data.target_path || "") + "</code></p>" +
        "<h4>将写入的数据库权威值</h4>" +
        "<table class=\"diff-table\">" +
          "<tr><th>字段</th><th>当前值</th><th>权威值</th></tr>" +
          "<tr><td>version</td><td>" + escapeHtml(data.current && data.current.version) + "</td><td>1</td></tr>" +
          "<tr><td>library_id</td><td>" + escapeHtml(data.current && data.current.library_id) + "</td><td>" + escapeHtml(authoritative.library_id) + "</td></tr>" +
          "<tr><td>original_name</td><td>" + escapeHtml(data.current && data.current.original_name) + "</td><td>" + escapeHtml(authoritative.original_name) + "</td></tr>" +
          "<tr><td>source_url</td><td>" + escapeHtml(data.current && data.current.source_url) + "</td><td>" + escapeHtml(authoritative.source_url) + "</td></tr>" +
        "</table>" +
        (data.status === "mismatch"
          ? "<p class=\"pending-meta\">差异字段：" + diffRows + "</p>" : "") +
        (data.rebuildable
          ? '<p class="pending-meta">重建后本库恢复读取，通知状态不变，可自行标记已读。</p>'
          : '<p class="pending-meta">' + escapeHtml(data.summary || "") + "</p>") +
        "</div>" +
        '<div class="modal-footer">' +
        '<button class="btn btn-outline modal-cancel" type="button">取消</button>' +
        (data.rebuildable
          ? '<button class="btn btn-primary modal-confirm" type="button">以权威值重建</button>'
          : "") +
        "</div>"
    );
    const done = () => closeModal();
    overlay.querySelector(".modal-cancel").addEventListener("click", done);
    overlay.querySelector(".modal-close").addEventListener("click", done);
    const confirmButton = overlay.querySelector(".modal-confirm");
    if (confirmButton) {
      confirmButton.addEventListener("click", async () => {
        try {
          await api("/api/libraries/" + libraryId + "/identity/rebuild", {
            method: "POST",
          });
          closeModal();
          toast("身份文件已重建");
          afterRebuild();
        } catch (error) {
          toast(error.message, "error");
        }
      });
    }
  }

  /* ---- 通知历史 ---- */
  function renderNotificationsHistory() {
    const container = document.createElement("div");
    bodyEl.innerHTML = "";
    bodyEl.appendChild(container);
    container.innerHTML = '<p class="muted">加载中…</p>';
    window.NotificationsHistory.render(container, (detail) => {
      bodyEl.innerHTML =
        '<div class="card"><div class="card-body">' +
          '<pre class="log-detail">' + escapeHtml(detail) + "</pre>" +
        "</div></div>" +
        '<div style="margin-top:12px">' +
          '<button id="history-log-back" class="btn btn-outline" type="button">返回通知历史</button>' +
        "</div>";
      bodyEl.querySelector("#history-log-back").addEventListener("click", renderNotificationsHistory);
    });
  }

  /* 同步事件：设置弹窗内自动刷新当前视图（PRD 13.4）。 */
  document.addEventListener("sync-event", () => {
    if (!overlay || !document.body.contains(overlay)) return;
    if (currentView === "libraries") renderLibraries();
    else if (currentView === "library-detail" && currentLibraryId) {
      renderLibraryDetail(currentLibraryId);
    }
  });

  /* ---- 独立设置页（/settings）：Browser Extension Access（Phase S 复查 9.6） ---- */
  const beSave = document.getElementById("be-save");
  if (beSave) {
    const beEnabled = document.getElementById("be-enabled");
    const bePassword = document.getElementById("be-password");
    const beStatus = document.getElementById("be-status");
    const beClear = document.getElementById("be-clear");
    const renderStatus = (status) => {
      beEnabled.checked = status.enabled;
      beStatus.textContent =
        "当前状态：" + (status.enabled ? "已启用" : "未启用") +
        "；扩展密码：" + (status.has_password ? "已设置" : "未设置");
    };
    api("/api/extensions/browser-access")
      .then(renderStatus)
      .catch((error) => {
        beStatus.textContent = "读取状态失败：" + (error.message || "未知错误");
      });
    beSave.addEventListener("click", async () => {
      const body = { enabled: beEnabled.checked };
      const password = bePassword.value.trim();
      if (password) body.password = password;
      try {
        const status = await api("/api/extensions/browser-access", {
          method: "POST",
          body: JSON.stringify(body),
        });
        bePassword.value = "";
        renderStatus(status);
        toast("已保存");
      } catch (error) {
        toast(error.message, "error");
      }
    });
    beClear.addEventListener("click", async () => {
      try {
        const status = await api("/api/extensions/browser-access", {
          method: "POST",
          body: JSON.stringify({ password: "" }),
        });
        renderStatus(status);
        toast("已清除密码");
      } catch (error) {
        toast(error.message, "error");
      }
    });
  }

  if (settingsButton) {
    settingsButton.addEventListener("click", openSettings);
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
})();
