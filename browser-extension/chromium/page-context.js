/* 页面事实收集（S-003~S-005、S-007/Z-001）：只收集确定性页面事实；
   favicon hint 收集见 page-hints.js（原生 favicon 优先由 popup 决定）。 */
(() => {
  const meta = (selector) => {
    const el = document.querySelector(selector);
    return el && el.content ? el.content.trim() : "";
  };
  const keywords = (() => {
    const raw = meta('meta[name="keywords"]');
    if (!raw) return [];
    const seen = new Set();
    const result = [];
    for (const part of raw.split(/[,;]/)) {
      const item = part.trim();
      if (item && !seen.has(item.toLowerCase())) {
        seen.add(item.toLowerCase());
        result.push(item);
      }
    }
    return result;
  })();
  return {
    url: location.href,
    domain: location.hostname,
    title: document.title || "",
    description: meta('meta[property="og:description"]') || meta('meta[name="description"]'),
    name: meta('meta[property="og:site_name"]'),
    keywords,
  };
})();
