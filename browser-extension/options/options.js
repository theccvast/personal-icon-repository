const urlEl = document.getElementById("pir-url");
const passEl = document.getElementById("pir-password");
const statusEl = document.getElementById("status");

(async () => {
  const s = await PIR.getSettings();
  urlEl.value = s.pirUrl || "";
  passEl.value = s.password || "";
})();

document.getElementById("save").addEventListener("click", async () => {
  const url = urlEl.value.trim();
  if (!url) { statusEl.textContent = "请输入地址"; return; }
  const ok = await PIR.ensureHostPermission(url);
  if (!ok) { statusEl.textContent = "未授予该地址访问权限"; return; }
  await PIR.saveSettings(url, passEl.value);
  statusEl.textContent = "已保存";
});
