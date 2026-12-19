const CACHE_NAME = 'catx-hub-v1.0.2';
const ASSETS = [
  '/', '/index.html', '/hub/catx.css', '/hub/catx-sprites.css', '/hub/catx-cursors.css',
  '/hub/catx.js', '/hub/catx-os.js', '/hub/search-index.json', '/hub/files-manifest.json',
  '/docs/', '/articles/', '/files/', '/releases/', '/museum/', '/about/', '/arcade/',
  '/manifest.json', '/icons/icon-192.png'
];
self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE_NAME).then((c) => c.addAll(ASSETS)).catch(() => null));
  self.skipWaiting();
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET' || !e.request.url.startsWith(self.location.origin)) return;
  if (e.request.url.includes('/api/')) return;
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
