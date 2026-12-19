const CACHE_NAME = 'catx-hub-v1.0.3';
const PRECACHE_URLS = [
  "/",
  "/docs/",
  "/docs/getting-started/",
  "/docs/installation/",
  "/docs/first-launch/",
  "/docs/cli-commands/",
  "/docs/configuration/",
  "/docs/providers/",
  "/docs/agent-modes/",
  "/docs/kitties/",
  "/docs/mcp/",
  "/docs/extensions/",
  "/docs/architecture/",
  "/docs/security/",
  "/docs/troubleshooting/",
  "/docs/faq/",
  "/articles/",
  "/articles/how-i-built-cat-solo-developer/",
  "/articles/from-scientific-calculator-to-coding-agent/",
  "/articles/inside-cats-agent-architecture/",
  "/articles/understanding-cats-provider-integration/",
  "/articles/building-a-terminal-ui-with-python-and-textual/",
  "/articles/designing-a-multi-agent-coding-workflow/",
  "/articles/cats-development-journey-early-to-v1/",
  "/articles/lessons-learned-building-and-releasing-cat/",
  "/articles/understanding-cats-workspace-and-command-safety/",
  "/articles/why-cat-v1-became-the-final-release/",
  "/files/",
  "/releases/",
  "/museum/",
  "/about/",
  "/arcade/",
  "/index.html",
  "/404.html",
  "/hub/catx.css",
  "/hub/catx-sprites.css",
  "/hub/catx-cursors.css",
  "/hub/catx.js",
  "/hub/catx-os.js",
  "/hub/search-index.json",
  "/hub/files-manifest.json",
  "/manifest.json",
  "/icons/icon.svg",
  "/hub/img/assets/readme/screenshot.png",
  "/hub/img/assets/release/screens/commands.png",
  "/hub/img/assets/release/screens/home.png",
  "/hub/img/graphs/bonding_furan.png",
  "/hub/img/simulations/bloch_sphere.png",
  "/icons/badge-72.png",
  "/icons/browser-512.png",
  "/icons/cat_browser.png",
  "/icons/fatty-cat-wordmark.png",
  "/icons/icon-128.png",
  "/icons/icon-144.png"
];

const OFFLINE_BIOS_HTML = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CAT-BIOS v1.0.0 — Offline Mode</title>
<style>
body{margin:0;background:#000;color:#fff;font:14px/1.6 ui-monospace,Consolas,monospace;padding:20px}
.box{max-width:720px;margin:24px auto;border:3px double #fff;padding:18px}
a{color:#fff;text-decoration:underline;margin-right:14px}
</style></head><body><div class="box">
<h1>CAT-BIOS v1.0.0 // OFFLINE CACHE</h1>
<p>Network link is offline. Cached pages remain available below:</p>
<p><a href="/">Home</a><a href="/docs/">Docs</a><a href="/articles/">Articles</a><a href="/files/">Files</a><a href="/releases/">Releases</a><a href="/museum/">Museum</a><a href="/arcade/">Arcade</a></p>
</div></body></html>`;

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await Promise.allSettled(
      PRECACHE_URLS.map(async (url) => {
        try {
          const res = await fetch(url, { cache: 'reload' });
          if (res && res.ok) await cache.put(url, res.clone());
        } catch (_) {}
      })
    );
  })());
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) return;
  if (url.pathname.endsWith('.xml') || url.pathname.endsWith('.map')) return;

  if (req.mode === 'navigate') {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      try {
        const fresh = await fetch(req);
        if (fresh && fresh.ok) {
          cache.put(req, fresh.clone());
          return fresh;
        }
      } catch (_) {}
      const exact = await cache.match(req, { ignoreSearch: true });
      if (exact) return exact;
      const slashPath = url.pathname.endsWith('/') ? url.pathname : url.pathname + '/';
      const bySlash = await cache.match(slashPath, { ignoreSearch: true });
      if (bySlash) return bySlash;
      const byIdx = await cache.match(slashPath + 'index.html', { ignoreSearch: true });
      if (byIdx) return byIdx;
      const home = (await cache.match('/')) || (await cache.match('/index.html'));
      if (home) return home;
      return new Response(OFFLINE_BIOS_HTML, { headers: { 'Content-Type': 'text/html; charset=utf-8' } });
    })());
    return;
  }

  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(req, { ignoreSearch: true });
    const fetchPromise = fetch(req).then((res) => {
      if (res && res.ok) cache.put(req, res.clone());
      return res;
    }).catch(() => null);
    if (cached) {
      event.waitUntil(fetchPromise);
      return cached;
    }
    const fresh = await fetchPromise;
    if (fresh) return fresh;
    return new Response('', { status: 503, statusText: 'Offline' });
  })());
});
