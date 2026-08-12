let upstreamSyncEnabled = false;
let upstreamSyncInProgress = false;

function renderUpstreamSyncState() {
    const updateButton = document.getElementById("check-update");
    const toggle = document.getElementById("upstream-sync-toggle");
    if (toggle) {
        toggle.checked = upstreamSyncEnabled;
        toggle.disabled = upstreamSyncInProgress;
    }
    if (updateButton) {
        updateButton.disabled = !upstreamSyncEnabled || upstreamSyncInProgress;
    }
    [toggle, updateButton].filter(Boolean).forEach(button => {
        button.classList.toggle("opacity-50", button.disabled);
        button.classList.toggle("cursor-not-allowed", button.disabled);
    });
}

async function loadUpstreamSyncSetting() {
    const response = await fetch("/api/settings");
    const data = await response.json();
    if (!response.ok) throw new Error(data.message || "读取同步设置失败");
    upstreamSyncEnabled = data.settings.upstream_sync_enabled === true;
    renderUpstreamSyncState();
}

async function updateUpstreamSyncSetting(enabled) {
    const response = await fetch("/api/settings/upstream-sync", {
        method: "PUT",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({enabled})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.message || "保存同步设置失败");
    upstreamSyncEnabled = enabled;
    upstreamSyncInProgress = data.syncing === true;
    renderUpstreamSyncState();
    return data;
}

async function requestUpstreamSync() {
    const response = await fetch("/check-update");
    const data = await response.json();
    if (!response.ok) {
        throw new Error(data.message || "启动 HD-Icons 图标库同步失败");
    }
    upstreamSyncInProgress = data.syncing === true;
    renderUpstreamSyncState();
    return data;
}

function autoCheckUpdates() {
    // 同步是否执行完全由后端持久化开关控制。
}
