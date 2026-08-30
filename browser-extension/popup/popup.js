(async () => {
  const statusEl = document.getElementById("status");
  const factsEl = document.getElementById("facts");
  const candidateEl = document.getElementById("candidates");
  const moreBtn = document.getElementById("more");
  const initBtn = document.getElementById("init");
  const submitBtn = document.getElementById("submit");
  const groupEl = document.getElementById("group");
  const nameEl = document.getElementById("name");
  const hrefEl = document.getElementById("href");
  const descEl = document.getElementById("description");
  const { api, getSettings, ensureHostPermission } = window.PIR;

  let settings = { pirUrl: "", password: "" };
  let groupId = null;
  let position = 0;
  let candidates = [];
  let selected = null;
  let objectUrls = [];

  const tab = (await chrome.tabs.query({ active: true, currentWindow: true }))[0];
  const [{ result }] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["chromium/page-context.js"] });
  const facts = result || { url: "", domain: "", title: "", icon_hints: [] };
  const seen = new Set();
  const hints = (facts.icon_hints || []).filter((h) => {
    if (seen.has(h.url)) return false;
    seen.add(h.url);
    return true;
  });
  factsEl.textContent = facts.url ? (facts.domain + " · " + facts.title) : "无法获取页面信息";
  nameEl.value = facts.title || "";
  hrefEl.value = facts.url || "";

  function revokeThumbnails() {
    objectUrls.forEach((url) => URL.revokeObjectURL(url));
    objectUrls = [];
  }

  async function thumbnailUrl(c) {
    if (!settings.pirUrl || !c.thumbnail) return "";
    try {
      const res = await fetch(settings.pirUrl + c.thumbnail, {
        headers: settings.password ? { "X-PIR-Password": settings.password } : {},
      });
      if (!res.ok) return "";
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      objectUrls.push(url);
      return url;
    } catch (error) {
      return "";
    }
  }

  async function renderCandidates() {
    revokeThumbnails();
    const html = await Promise.all(candidates.map(async (c, i) => {
      const thumb = await thumbnailUrl(c);
      return `
      <label class="candidate">
        <input type="radio" name="cand" value="${i}">
        <img src="${thumb}" alt="">
        <span>${c.display_name} <small>(${c.origin})</small></span>
      </label>`;
    }));
    candidateEl.innerHTML = html.join("");
    candidateEl.querySelectorAll("input[name='cand']").forEach((el) => {
      el.addEventListener("change", () => { selected = candidates[Number(el.value)]; });
    });
  }

  initBtn.addEventListener("click", async () => {
    settings = await getSettings();
    if (!settings.pirUrl) { statusEl.textContent = "请先在设置中配置地址"; return; }
    if (!(await ensureHostPermission(settings.pirUrl))) { statusEl.textContent = "未授权地址访问"; return; }
    statusEl.textContent = "搜索中…";
    try {
      const data = await api(settings.pirUrl, settings.password, "/api/browser/init", {
        method: "POST",
        body: JSON.stringify({
          url: facts.url,
          domain: facts.domain,
          title: facts.title,
          description: "",
          icon_hints: hints,
          ...(groupId ? { supersede_group_id: groupId } : {}),
        }),
      });
      groupId = data.candidate_data.group_id;
      position = data.candidate_data.position;
      candidates = data.candidate_data.items || [];
      await renderCandidates();
      moreBtn.hidden = position < data.candidate_data.total;
      statusEl.textContent = "共 " + data.candidate_data.total + " 候选，已显示 " + candidates.length;
    } catch (error) { statusEl.textContent = error.message || "搜索失败"; }
  });

  moreBtn.addEventListener("click", async () => {
    settings = await getSettings();
    try {
      const data = await api(settings.pirUrl, settings.password, "/api/search/next", {
        method: "POST",
        body: JSON.stringify({ group_id: groupId, position }),
      });
      candidates = data.items || [];
      position = data.position;
      await renderCandidates();
      moreBtn.hidden = position >= data.total;
    } catch (error) { statusEl.textContent = error.message || "加载失败"; }
  });

  submitBtn.addEventListener("click", async () => {
    if (!selected) { statusEl.textContent = "请先选择一个候选"; return; }
    settings = await getSettings();
    try {
      const data = await api(settings.pirUrl, settings.password, "/api/browser/submit", {
        method: "POST",
        body: JSON.stringify({
          bookmark: {
            group: groupEl.value || "默认",
            name: nameEl.value || selected.display_name,
            href: hrefEl.value || facts.url,
            icon: selected.candidate_id,
            ...(descEl.value ? { description: descEl.value } : {}),
          },
          overrides: {},
        }),
      });
      statusEl.textContent = "已保存 " + data.icon_id;
    } catch (error) { statusEl.textContent = error.message || "提交失败"; }
  });

  document.getElementById("options-link").addEventListener("click", () => chrome.runtime.openOptionsPage());
})();
