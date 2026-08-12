let settingsOverlay;
let upstreamStatusPoller;
let currentUpstreamLibraryId = "";
let currentUpstreamLibraryName = "HD-Icons";

function showSettingsPage(page) {
    const pages = document.getElementById("settings-pages");
    pages.dataset.page = page;
    const title = document.querySelector('[data-settings-page="' + page + '"] h2');
    if (title) title.focus({preventScroll: true});
}

function renderCopyUrlSummary() {
    document.getElementById("copy-url-summary").textContent = getCopyUrlSummary();
}

function renderExtensionLibrarySummary(status) {
    const summary = document.getElementById("extension-libraries-summary");
    if (!status) {
        summary.textContent = "读取中";
    } else if (status.syncing) {
        summary.textContent = "HD-Icons：同步中";
    } else if (status.state === "ready") {
        summary.textContent = "HD-Icons：已下载 · " + status.count + " 个";
    } else if (status.state === "incomplete") {
        summary.textContent = "HD-Icons：需要重新同步";
    } else if (status.state === "failed") {
        summary.textContent = "HD-Icons：同步失败";
    } else {
        summary.textContent = "HD-Icons：未下载";
    }
}

function renderUpstreamSyncAction() {
    const actions = document.querySelector(".library-summary-actions");
    if (!actions) return;
    const existing = document.getElementById("check-update");
    if (upstreamSyncEnabled && !existing) {
        const button = document.createElement("button");
        button.id = "check-update";
        button.type = "button";
        button.className = "p-2 bg-green-600 text-white rounded-lg";
        button.textContent = "立即同步";
        button.addEventListener("click", checkForUpdates);
        actions.insertBefore(button, actions.firstElementChild);
    } else if (!upstreamSyncEnabled && existing) {
        existing.remove();
    }
}

function setUpstreamLibraryControls(status) {
    upstreamSyncEnabled = status.sync_enabled === true;
    upstreamSyncInProgress = status.syncing === true;
    renderUpstreamSyncState();
    renderExtensionLibrarySummary(status);
    renderUpstreamSyncAction();
    renderUpstreamLibraryIdentity(status);
    currentUpstreamLibraryId = status.library_id || "";
    currentUpstreamLibraryName = status.library_name || "HD-Icons";

    const summary = document.getElementById("upstream-library-summary");
    const key = document.getElementById("upstream-library-key");
    if (summary) {
        if (!status.library_id && !status.syncing) {
            summary.textContent = "";
        } else {
            const stateText = status.syncing ? "同步中" : status.state === "ready" ? "已同步" : status.state === "failed" ? "同步失败" : "未下载";
            const countText = Number.isFinite(status.count) ? "图标：" + status.count + " 个" : "图标数量未知";
            summary.textContent = stateText + " · " + countText;
        }
    }
    if (key) key.textContent = "Key: " + (status.library_id || "-");

    const manageHiddenButton = document.getElementById("manage-hidden-icons");
    const hiddenCount = Number.isFinite(status.hidden_count) ? status.hidden_count : 0;
    manageHiddenButton.hidden = !status.library_id || hiddenCount === 0;
    document.getElementById("hidden-icons-count").textContent = String(hiddenCount);

    const deleteButton = document.getElementById("delete-upstream-icons");
    deleteButton.disabled = status.syncing || status.sync_enabled || !status.exists;
    deleteButton.classList.toggle("opacity-50", deleteButton.disabled);
    deleteButton.classList.toggle("cursor-not-allowed", deleteButton.disabled);
}

function lockUpstreamLibraryControls() {
    upstreamSyncInProgress = true;
    renderUpstreamSyncState();
    renderExtensionLibrarySummary({syncing: true});
    renderUpstreamSyncAction();
    const deleteButton = document.getElementById("delete-upstream-icons");
    deleteButton.disabled = true;
    deleteButton.classList.add("opacity-50", "cursor-not-allowed");
}

function stopUpstreamStatusPolling() {
    if (upstreamStatusPoller) {
        clearInterval(upstreamStatusPoller);
        upstreamStatusPoller = null;
    }
}

function startUpstreamStatusPolling() {
    if (!upstreamStatusPoller) {
        upstreamStatusPoller = setInterval(() => {
            refreshUpstreamLibraryStatus().catch(() => stopUpstreamStatusPolling());
        }, 3000);
    }
}

async function refreshUpstreamLibraryStatus() {
    const response = await fetch("/api/upstream-icons/status");
    const data = await response.json();
    if (!response.ok) throw new Error(data.message || "读取 HD-Icons 图标库状态失败");

    const wasSyncing = upstreamSyncInProgress;
    document.getElementById("upstream-library-status").textContent = data.library_id || data.syncing ? data.message : "";
    setUpstreamLibraryControls(data);
    if (data.syncing) {
        startUpstreamStatusPolling();
    } else {
        stopUpstreamStatusPolling();
        if (wasSyncing) {
            await loadLibraries();
            loadImages();
        }
    }
    return data;
}

function renderCustomCopyUrlSettings() {
    const input = document.getElementById("custom-copy-url");
    const status = document.getElementById("copy-url-status");
    if (!input || !status) return;
    input.value = getCustomCopyUrl();
    renderCopyUrlSummary();
    const details = getCopyUrlDetails();
    status.replaceChildren();
    const addressLabel = document.createElement("span");
    addressLabel.textContent = "当前复制地址：";
    const address = document.createElement("span");
    address.className = "break-all";
    address.textContent = details.url;
    const description = document.createElement("span");
    description.className = "block mt-1";
    description.textContent = details.description;
    status.append(addressLabel, address, description);
}

async function saveCustomCopyUrl() {
    const input = document.getElementById("custom-copy-url");
    const button = document.getElementById("save-custom-copy-url");
    const originalText = button.textContent;
    button.disabled = true;
    button.textContent = "保存中";
    try {
        const response = await fetch("/api/settings/custom-copy-url", {
            method: "PUT",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({url: input.value}),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.message || "保存复制地址失败");
        applyCopyUrlSettings(data);
        renderCustomCopyUrlSettings();
        loadImages();
    } catch (error) {
        alert(error.message || "保存复制地址失败");
    } finally {
        button.disabled = false;
        button.textContent = originalText;
    }
}

function showSettingsPopup() {
    settingsOverlay = document.createElement("div");
    settingsOverlay.classList.add("overlay", "active");
    settingsOverlay.addEventListener("click", closeSettingsPopup);
    document.body.appendChild(settingsOverlay);
    showSettingsPage("home");
    document.getElementById("settings-popup").classList.add("active");
    renderCustomCopyUrlSettings();
    refreshUpstreamLibraryStatus().catch(error => alert(error.message));
    loadCopyUrlSettings().then(renderCustomCopyUrlSettings).catch(error => alert(error.message));
}

function closeSettingsPopup() {
    stopUpstreamStatusPolling();
    document.getElementById("settings-popup").classList.remove("active");
    if (settingsOverlay) settingsOverlay.remove();
    settingsOverlay = null;
}

async function checkForUpdates() {
    lockUpstreamLibraryControls();
    try {
        await requestUpstreamSync();
        await refreshUpstreamLibraryStatus();
    } catch (error) {
        upstreamSyncInProgress = false;
        renderUpstreamSyncState();
        await refreshUpstreamLibraryStatus().catch(() => {});
        alert(error.message || "启动 HD-Icons 图标库同步失败");
    }
}

async function deleteUpstreamIcons() {
    if (!confirm("确认删除“HD-Icons”图标库？\n\n删除后，该图标库生成的所有图标链接将立即失效。\n图标库文件、缩略图和配置也会被永久删除，且无法恢复。\n请确认相关链接已经删除或不再使用。\n\n此图标库的 key 未来可能分配给其他图标库。")) return;
    const response = await fetch("/api/upstream-icons", {method: "DELETE"});
    const data = await response.json();
    if (!response.ok) return alert(data.message);
    await refreshUpstreamLibraryStatus();
    await loadLibraries();
    loadImages();
    alert(data.message);
}

function renderHiddenIcons(data) {
    const list = document.getElementById("hidden-icons-list");
    const empty = document.getElementById("hidden-icons-empty");
    const context = document.getElementById("hidden-icons-context");
    list.replaceChildren();
    context.textContent = (data.library_name || currentUpstreamLibraryName) + " · Key: " + data.library_id;
    empty.hidden = data.hidden_icons.length !== 0;

    data.hidden_icons.forEach(icon => {
        const row = document.createElement("div");
        row.className = "hidden-icon-row";

        const preview = document.createElement("img");
        preview.className = "hidden-icon-preview";
        preview.src = icon.preview_path;
        preview.alt = "";

        const details = document.createElement("div");
        const name = document.createElement("span");
        name.className = "hidden-icon-name";
        name.textContent = icon.name;
        const category = document.createElement("span");
        category.className = "hidden-icon-category";
        category.textContent = icon.category;
        details.append(name, category);

        const restore = document.createElement("button");
        restore.type = "button";
        restore.className = "hidden-icon-restore";
        restore.title = "恢复图标";
        restore.setAttribute("aria-label", "恢复 " + icon.name);
        restore.innerHTML = '<i class="fas fa-rotate-left" aria-hidden="true"></i>';
        restore.addEventListener("click", async () => {
            restore.disabled = true;
            try {
                const response = await fetch(libraryIconApiPath(data.library_id, icon.path), {
                    method: "DELETE",
                });
                const result = await response.json();
                if (!response.ok) throw new Error(result.message || "恢复图标失败");
                await refreshUpstreamLibraryStatus();
                await loadLibraries();
                await loadImages();
                await loadHiddenIcons(data.library_id);
            } catch (error) {
                restore.disabled = false;
                alert(error.message || "恢复图标失败");
            }
        });

        row.append(preview, details, restore);
        list.appendChild(row);
    });
}

async function loadHiddenIcons(libraryId) {
    const response = await fetch("/api/libraries/" + encodeURIComponent(libraryId) + "/hidden-icons");
    const data = await response.json();
    if (!response.ok) throw new Error(data.message || "读取隐藏记录失败");
    renderHiddenIcons(data);
    return data;
}

async function showHiddenIcons() {
    if (!currentUpstreamLibraryId) return;
    showSettingsPage("hidden-icons");
    try {
        await loadHiddenIcons(currentUpstreamLibraryId);
    } catch (error) {
        showSettingsPage("extensions");
        alert(error.message || "读取隐藏记录失败");
    }
}

document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("settings-button").addEventListener("click", showSettingsPopup);
    document.getElementById("delete-upstream-icons").addEventListener("click", deleteUpstreamIcons);
    document.getElementById("save-custom-copy-url").addEventListener("click", saveCustomCopyUrl);
    document.getElementById("save-upstream-library").addEventListener("click", saveUpstreamLibrary);
    document.getElementById("edit-upstream-library").addEventListener("click", () => showSettingsPage("library-editor"));
    document.getElementById("manage-hidden-icons").addEventListener("click", showHiddenIcons);
    document.getElementById("open-copy-url-settings").addEventListener("click", () => showSettingsPage("copy"));
    document.getElementById("open-extension-libraries").addEventListener("click", () => showSettingsPage("extensions"));
    document.querySelectorAll("[data-settings-page-back]").forEach(button => {
        button.addEventListener("click", () => showSettingsPage(button.dataset.settingsPageBack || "home"));
    });
});
function renderUpstreamLibraryIdentity(status) {
    const nameInput = document.getElementById("upstream-library-name");
    const directoryInput = document.getElementById("upstream-library-directory");
    const title = document.getElementById("hd-icons-library-title");
    if (!nameInput || !directoryInput || !status.library_id) return;
    nameInput.value = status.library_name || "";
    directoryInput.value = status.directory || "";
    title.textContent = status.library_name || "扩展图标库";
    const context = document.getElementById("library-editor-context");
    if (context) context.textContent = (status.library_name || "扩展图标库") + " · Key: " + (status.library_id || "-");
}


async function saveUpstreamLibrary() {
    const status = await refreshUpstreamLibraryStatus();
    if (!status.library_id) {
        alert("当前还没有可编辑的图标库");
        return;
    }
    const button = document.getElementById("save-upstream-library");
    const originalText = button.textContent;
    button.disabled = true;
    button.textContent = "保存中";
    try {
        const response = await fetch("/api/libraries/" + encodeURIComponent(status.library_id), {
            method: "PUT",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                name: document.getElementById("upstream-library-name").value,
                directory: document.getElementById("upstream-library-directory").value,
            }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.message || "保存图标库信息失败");
        await refreshUpstreamLibraryStatus();
        await loadLibraries();
        showSettingsPage("extensions");
    } catch (error) {
        alert(error.message || "保存图标库信息失败");
    } finally {
        button.disabled = false;
        button.textContent = originalText;
    }
}
