/* PIR API 客户端 + 配置（S-006）。 */
window.PIR = {
  async getSettings() {
    return await chrome.storage.sync.get({ pirUrl: "", password: "" });
  },
  async saveSettings(pirUrl, password) {
    await chrome.storage.sync.set({ pirUrl: pirUrl.trim().replace(/\/+$/, ""), password });
  },
  async ensureHostPermission(url) {
    const origin = new URL(url).origin;
    try { return await chrome.permissions.request({ origins: [origin] }); }
    catch (e) { return false; }
  },
  async api(pirUrl, password, path, options) {
    const res = await fetch(pirUrl + path, {
      headers: {
        "Content-Type": "application/json",
        ...(password ? { "X-PIR-Password": password } : {}),
      },
      ...options,
    });
    if (res.status === 204) return null;
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      const message = (body.error && body.error.message) || "请求失败";
      throw new Error(message);
    }
    return body;
  },
};
