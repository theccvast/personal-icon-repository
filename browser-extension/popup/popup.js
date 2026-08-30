(async () => {
  const statusEl = document.getElementById("status");
  const factsEl = document.getElementById("facts");
  const candidateEl = document.getElementById("candidates");
  const moreBtn = document.getElementById("more");
  const initBtn = document.getElementById("init");
  const submitBtn = document.getElementById("submit");
  const groupSelectEl = document.getElementById("group-select");
  const groupEl = document.getElementById("group");
  const nameEl = document.getElementById("name");
  const hrefEl = document.getElementById("href");
  const filenameEl = document.getElementById("filename");
  const preflightEl = document.getElementById("preflight");
  const descEl = document.getElementById("description");
  const { api, getSettings, ensureHostPermission } = window.PIR;

  let settings = { pirUrl: "", password: "" };
  let groupId = null;
  let position = 0;
  let candidates = [];
  let selected = null;
  let objectUrls = [];
  let preflightList = [];
  let defaultFilename = "";

  const tab = (await chrome.tabs.query({ active: true, currentWindow: true }))[0];
  // S-003：浏览器已解析 favicon 优先；chrome:// 等内部 scheme 不可被 PIR Fetch，不提交。
  const nativeFavicon =
    tab && tab.favIconUrl && /^https?:/i.test(tab.favIconUrl) ? tab.favIconUrl : null;
  const [{ result }] = await chrome.scripting.executeScript({
    target: { tabId: tab.id },
    files: ["chromium/page-context.js"],
  });
  const facts = result || { url: "", domain: "", title: "", description: "", name: "", keywords: [] };
  let hints = [];
  if (nativeFavicon) {
    hints = [{ url: nativeFavicon, rel: "icon", type: "", sizes: "" }];
  } else {
    // S-004：仅原生不可用时读取显式 DOM / manifest hints。
    const [{ result: domHints }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      files: ["chromium/page-hints.js"],
    });
    const seen = new Set();
    hints = (domHints || []).filter((h) => {
      if (seen.has(h.url)) return false;
      seen.add(h.url);
      return true;
    });
  }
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

  function updatePreflight() {
    const value = filenameEl.value.trim().toLowerCase();
    const hit =
      value &&
      preflightList.some((f) => {
        const lower = f.toLowerCase();
        return lower.includes(value) || value.includes(lower);
      });
    preflightEl.hidden = !hit;
    if (hit) {
      preflightEl.textContent = "该文件名当前可能已被占用（预检结果，最终以服务器校验为准）";
    }
  }

  filenameEl.addEventListener("input", updatePreflight);

  groupSelectEl.addEventListener("change", () => {
    if (groupSelectEl.value) groupEl.value = groupSelectEl.value;
  });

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
      el.addEventListener("change", () => {
        selected = candidates[Number(el.value)];
        defaultFilename = selected ? selected.display_name : "";
        filenameEl.value = defaultFilename;
        updatePreflight();
      });
    });
  }

  initBtn.addEventListener("click", async () => {
    settings = await getSettings();
    if (!settings.pirUrl) { statusEl.textContent = "请先在设置中配置地址"; return; }
    if (!(await ensureHostPermission(settings.pirUrl))) { statusEl.textContent = "未授权地址访问"; return; }
    statusEl.textContent = "搜索中…";
    try {
      const body = {
        url: facts.url,
        domain: facts.domain,
        title: facts.title,
        icon_hints: hints,
        ...(facts.description ? { description: facts.description } : {}),
        ...(facts.name ? { name: facts.name } : {}),
        ...(facts.keywords && facts.keywords.length ? { keywords: facts.keywords } : {}),
        ...(groupId ? { supersede_group_id: groupId } : {}),
      };
      const data = await api(settings.pirUrl, settings.password, "/api/browser/init", {
        method: "POST",
        body: JSON.stringify(body),
      });
      groupId = data.candidate_data.group_id;
      position = data.candidate_data.position;
      candidates = data.candidate_data.items || [];
      preflightList = data.filename_preflight || [];
      const groups = (data.homepage_data && data.homepage_data.groups) || [];
      groupSelectEl.innerHTML = "";
      groups.forEach((g) => {
        const opt = document.createElement("option");
        opt.value = g;
        opt.textContent = g;
        groupSelectEl.appendChild(opt);
      });
      groupSelectEl.disabled = groups.length === 0;
      groupSelectEl.value = "";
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
    const overrides = {};
    const filename = filenameEl.value.trim();
    if (filename && filename !== defaultFilename) overrides.filename = filename;
    try {
      const data = await api(settings.pirUrl, settings.password, "/api/browser/submit", {
        method: "POST",
        body: JSON.stringify({
          bookmark: {
            group: groupEl.value.trim() || groupSelectEl.value || "默认",
            name: nameEl.value || selected.display_name,
            href: hrefEl.value || facts.url,
            icon: selected.candidate_id,
            ...(descEl.value ? { description: descEl.value } : {}),
          },
          overrides,
        }),
      });
      statusEl.textContent = "已保存 " + data.icon_id;
    } catch (error) { statusEl.textContent = error.message || "提交失败"; }
  });

  document.getElementById("options-link").addEventListener("click", () => chrome.runtime.openOptionsPage());
})();
