/* ResumeForge 离线缓存：页面 network-first（改内容立刻生效），静态资源 cache-first */
const VERSION = 'rf-v2';
const STATIC = [
  './assets/base.css',
  './assets/templates.css',
  './assets/resume-schema.js',
  './assets/render.js',
  './assets/scoring.js',
  './assets/content.js',
  './assets/parser.js',
  './assets/letter.js',
  './assets/export.js',
  './assets/fit.js',
  './assets/home.js',
  './assets/app.js',
  './assets/pwa.js',
  './mp/mp.css',
  './mp/mp.js',
  './favicon.svg',
  './og-image.png',
];

self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(VERSION).then(c => c.addAll(STATIC)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys().then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== self.location.origin) return;

  // 页面：先网络，失败回落缓存（含 404 页）
  if (url.pathname.endsWith('.html') || url.pathname.endsWith('/')) {
    e.respondWith(
      fetch(e.request).then(resp => {
        const copy = resp.clone();
        caches.open(VERSION).then(c => c.put(e.request, copy));
        return resp;
      }).catch(() => caches.match(e.request).then(r => r || caches.match('./404.html')))
    );
    return;
  }

  // 静态资源：先缓存，否则网络并写入
  if (/\.(css|js|mjs|svg|png|woff2)$/.test(url.pathname)) {
    e.respondWith(
      caches.match(e.request).then(r => r || fetch(e.request).then(resp => {
        const copy = resp.clone();
        caches.open(VERSION).then(c => c.put(e.request, copy));
        return resp;
      }))
    );
  }
});
