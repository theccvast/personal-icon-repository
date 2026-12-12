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
  let selectedCandidateId = null;
  let objectUrls = [];
  const thumbnailCache = new Map();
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
    thumbnailCache.clear();
  }

  async function thumbnailUrl(c) {
    if (thumbnailCache.has(c.candidate_id)) return thumbnailCache.get(c.candidate_id);
    if (!settings.pirUrl || !c.thumbnail) return "";
    try {
      const res = await fetch(settings.pirUrl + c.thumbnail, {
        headers: settings.password ? { "X-PIR-Password": settings.password } : {},
      });
      if (!res.ok) return "";
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      objectUrls.push(url);
      thumbnailCache.set(c.candidate_id, url);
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
    const cards = await Promise.all(candidates.map(async (candidate) => {
      const card = document.createElement("label");
      card.className = "candidate";

      const radio = document.createElement("input");
      radio.type = "radio";
      radio.name = "cand";
      radio.value = candidate.candidate_id || "";
      radio.checked = radio.value === selectedCandidateId;
      radio.setAttribute("aria-label", "选择 " + (candidate.display_name || "候选图标"));

      const image = document.createElement("img");
      image.alt = "";
      image.setAttribute("aria-hidden", "true");
      const thumb = await thumbnailUrl(candidate);
      if (thumb) image.src = thumb;
      else image.hidden = true;

      const details = document.createElement("span");
      details.className = "candidate-info";

      const displayName = document.createElement("span");
      displayName.className = "candidate-name";
      displayName.textContent = candidate.display_name || "";

      const sourceName = document.createElement("small");
      sourceName.className = "candidate-source";
      sourceName.textContent = candidate.source_name || "来源未知";

      details.append(displayName, sourceName);
      card.append(radio, image, details);

      radio.addEventListener("change", () => {
        selectedCandidateId = radio.value;
        const selectedCandidate = candidates.find(
          (item) => item.candidate_id === selectedCandidateId
        );
        defaultFilename = selectedCandidate ? selectedCandidate.display_name : "";
        filenameEl.value = defaultFilename;
        updatePreflight();
      });
      return card;
    }));
    candidateEl.replaceChildren(...cards);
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
      revokeThumbnails();
      groupId = data.candidate_data.group_id;
      position = data.candidate_data.position;
      candidates = data.candidate_data.items || [];
      selectedCandidateId = null;
      defaultFilename = "";
      filenameEl.value = "";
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
      moreBtn.hidden = position >= data.candidate_data.total;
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
      const nextItems = data.items || [];
      const knownIds = new Set(candidates.map((item) => item.candidate_id));
      candidates = candidates.concat(
        nextItems.filter((item) => !knownIds.has(item.candidate_id))
      );
      position = data.position;
      await renderCandidates();
      moreBtn.hidden = position >= data.total;
    } catch (error) { statusEl.textContent = error.message || "加载失败"; }
  });

  submitBtn.addEventListener("click", async () => {
    const selectedCandidate = candidates.find(
      (item) => item.candidate_id === selectedCandidateId
    );
    if (!selectedCandidate) { statusEl.textContent = "请先选择一个候选"; return; }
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
            name: nameEl.value || selectedCandidate.display_name,
            href: hrefEl.value || facts.url,
            icon: selectedCandidateId,
            ...(descEl.value ? { description: descEl.value } : {}),
          },
          overrides,
        }),
      });
      if (data.homepage && data.homepage.written) {
        statusEl.textContent = "已保存，Bookmark 已写入";
      } else if (data.homepage && data.homepage.code === "integration_not_ready") {
        statusEl.textContent = "图标已保存，Homepage 尚未就绪";
      } else {
        statusEl.textContent = "图标已保存，Bookmark 未写入";
      }
    } catch (error) { statusEl.textContent = error.message || "提交失败"; }
  });

  document.getElementById("options-link").addEventListener("click", () => chrome.runtime.openOptionsPage());
})();
