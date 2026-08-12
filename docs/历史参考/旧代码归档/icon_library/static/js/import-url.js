let filenameSuggestionTimer;
let filenameSuggestionRequest = 0;

function setUploadMode(mode) {
    const isUrlMode = mode === "url";
    document.getElementById("local-upload-panel").classList.toggle("hidden", isUrlMode);
    document.getElementById("url-import-panel").classList.toggle("hidden", !isUrlMode);
}

function selectedNameSource() {
    return document.querySelector("input[name=icon-name-source]:checked").value;
}

async function refreshSuggestedFilename() {
    const urlInput = document.getElementById("icon-url");
    const filenameInput = document.getElementById("icon-filename");
    const status = document.getElementById("url-import-status");
    const url = urlInput.value.trim();
    const requestId = ++filenameSuggestionRequest;

    if (!url) {
        filenameInput.value = "";
        return;
    }

    try {
        const response = await fetch("/api/custom-icons/suggest-name", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({url, source: selectedNameSource()})
        });
        const data = await response.json();
        if (requestId !== filenameSuggestionRequest) return;
        if (!response.ok) {
            filenameInput.value = "";
            status.textContent = data.message || "无法生成保存名称";
            return;
        }
        filenameInput.value = data.filename;
        status.textContent = "";
    } catch (_) {
        if (requestId === filenameSuggestionRequest) {
            filenameInput.value = "";
            status.textContent = "无法生成保存名称";
        }
    }
}

function scheduleFilenameSuggestion() {
    clearTimeout(filenameSuggestionTimer);
    filenameSuggestionRequest += 1;
    document.getElementById("icon-filename").value = "";
    filenameSuggestionTimer = setTimeout(refreshSuggestedFilename, 250);
}

async function importIconFromUrl() {
    const status = document.getElementById("url-import-status");
    const url = document.getElementById("icon-url").value.trim();
    let filename = document.getElementById("icon-filename").value.trim();
    if (!filename && url) {
        await refreshSuggestedFilename();
        filename = document.getElementById("icon-filename").value.trim();
    }
    status.textContent = "正在下载图标...";
    try {
        const response = await fetch("/api/custom-icons/import-url", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({url, filename, overwrite: document.getElementById("icon-overwrite").checked})
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.message);
        status.textContent = `已保存：${data.filename}`;
        loadImages();
    } catch (error) {
        status.textContent = error.message || "图标导入失败";
    }
}

document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("icon-url").addEventListener("input", scheduleFilenameSuggestion);
    document.querySelectorAll("input[name=icon-name-source]").forEach(input => {
        input.addEventListener("change", refreshSuggestedFilename);
    });
});
