/* 页面事实收集（S-003~S-005）：Native favicon 优先；DOM / manifest 兜底。 */
(() => {
  const url = location.href;
  const domain = location.hostname;
  const title = document.title || "";
  const hints = [];

  function add(href, rel, type, sizes) {
    if (!href) return;
    try { href = new URL(href, location.href).href; } catch (e) { return; }
    if (!/^https?:/i.test(href)) return;
    hints.push({ url: href, rel: rel || "", type: type || "", sizes: sizes || "" });
  }

  document.querySelectorAll('link[rel~="icon"]').forEach((l) => add(l.href, l.rel, l.type, l.getAttribute("sizes")));
  document.querySelectorAll('link[rel="apple-touch-icon"]').forEach((l) => add(l.href, l.rel, l.type, l.getAttribute("sizes")));
  const manifest = document.querySelector('link[rel="manifest"]');
  if (manifest && manifest.href) add(manifest.href, "manifest", "application/manifest+json", "");

  // 浏览器已解析 favicon 优先（chrome://favicon 作为兜底已有值）；交给 popup 做去重
  return { url, domain, title, icon_hints: hints };
})();
