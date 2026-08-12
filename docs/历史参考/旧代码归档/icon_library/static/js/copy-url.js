let copyUrlConfiguration = {customCopyUrl: "", dockerCopyUrl: ""};

function applyCopyUrlSettings(data) {
    const settings = data && data.settings ? data.settings : {};
    copyUrlConfiguration = {
        customCopyUrl: typeof settings.custom_copy_url === "string" ? settings.custom_copy_url : "",
        dockerCopyUrl: typeof data.docker_copy_url === "string" ? data.docker_copy_url : "",
    };
}

async function loadCopyUrlSettings() {
    const response = await fetch("/api/settings");
    const data = await response.json();
    if (!response.ok) throw new Error(data.message || "读取复制地址设置失败");
    applyCopyUrlSettings(data);
    return data;
}

function getCustomCopyUrl() {
    return copyUrlConfiguration.customCopyUrl;
}

function getCopyUrlSummary() {
    if (copyUrlConfiguration.customCopyUrl) return "自定义地址";
    if (copyUrlConfiguration.dockerCopyUrl) return "Docker 默认地址";
    return "当前访问地址";
}

function getCopyUrlDetails() {
    if (copyUrlConfiguration.customCopyUrl) {
        return {description: "使用网页设置的地址", url: copyUrlConfiguration.customCopyUrl};
    }
    if (copyUrlConfiguration.dockerCopyUrl) {
        return {description: "使用 Docker 的 CUSTOM_URL", url: copyUrlConfiguration.dockerCopyUrl};
    }
    return {description: "未设置自定义地址，使用打开本页的地址", url: window.location.origin};
}

function buildIconCopyUrl(image) {
    return getCopyUrlDetails().url + image.original_path;
}
