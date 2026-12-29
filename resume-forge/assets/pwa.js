/* PWA 注册：只在 https 或本地测试环境启用；失败静默（微信 webview 不支持时不影响功能） */
const okProto = location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1';
if ('serviceWorker' in navigator && okProto) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => { /* 忽略：离线缓存是可选项，不是功能依赖 */ });
  });
}
