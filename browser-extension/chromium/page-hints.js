/* DOM / manifest favicon hint 收集（S-004/S-005）：仅在原生 favicon 不可用时由 popup 注入。
   不猜 manifest 路径；manifest 只读取显式 <link rel="manifest"> 的 icons[]。 */
(async () => {
  const hints = [];
  const seen = new Set();
  function add(href, rel, type, sizes) {
    if (!href || seen.has(href)) return;
    try {
      href = new URL(href, location.href).href;
    } catch (e) {
      return;
    }
    if (!/^https?:/i.test(href)) return;
    seen.add(href);
    hints.push({ url: href, rel: rel || "", type: type || "", sizes: sizes || "" });
  }
  document.querySelectorAll('link[rel~="icon"]').forEach((l) => add(l.href, l.rel, l.type, l.getAttribute("sizes")));
  document.querySelectorAll('link[rel="apple-touch-icon"]').forEach((l) => add(l.href, l.rel, l.type, l.getAttribute("sizes")));
  const manifest = document.querySelector('link[rel="manifest"]');
  if (manifest && manifest.href) {
    try {
      const data = await fetch(manifest.href).then((r) => (r.ok ? r.json() : null));
      const icons = data && Array.isArray(data.icons) ? data.icons : [];
      for (const entry of icons) {
        if (entry && entry.src) add(entry.src, "manifest-icon", entry.type || "", entry.sizes || "");
      }
    } catch (e) {
      /* manifest 读取 / 解析失败静默忽略 */
    }
  }
  return hints;
})();
