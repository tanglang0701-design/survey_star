/**
 * 网页类型（整份 HTML）在沙箱 iframe 中展示时，普通 <a> 链接默认会在沙箱 iframe 内导航，
 * 导致 SPA 页面因缺少同源权限而空白。这里向 HTML 注入一段桥接脚本：
 * - 普通链接：阻止 iframe 内跳转，通过 postMessage 通知父页面在顶层窗口打开；
 * - target="_blank" 链接：在允许逃逸沙箱的新窗口中打开。
 * 对 HTML 原文（数据库内容）不做修改，仅在渲染时注入。
 */
const WEBPAGE_BRIDGE = `<script>(function () {
  function resolve(href) {
    try { return new URL(href, document.baseURI).href; } catch (e) { return ''; }
  }
  document.addEventListener('click', function (e) {
    var el = e.target;
    var a = el && el.closest ? el.closest('a[href]') : null;
    if (!a) return;
    var raw = a.getAttribute('href') || '';
    if (!raw || raw.charAt(0) === '#' || raw.toLowerCase().indexOf('javascript:') === 0) return;
    var href = resolve(raw);
    if (!href || !/^https?:/i.test(href)) return;
    var t = (a.getAttribute('target') || '').toLowerCase();
    e.preventDefault();
    if (t === '_blank') {
      window.open(href, '_blank');
    } else {
      try {
        window.parent.postMessage({ type: 'surveystar:webpage-navigate', href: href }, '*');
      } catch (err) {}
    }
  }, true);
})();</script>`

export function injectWebpageBridge(html: string): string {
  if (!html || !html.trim()) return html
  const lower = html.toLowerCase()
  const idx = lower.lastIndexOf('</body>')
  if (idx >= 0) return html.slice(0, idx) + WEBPAGE_BRIDGE + html.slice(idx)
  return html + WEBPAGE_BRIDGE
}
