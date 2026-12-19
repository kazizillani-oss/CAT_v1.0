"""Build script generating the complete CATX v1.0.0 static knowledge hub
into `calc_terminal/web/static/`."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from calc_terminal.web.hub_src.articles_content import ARTICLES_DATA
from calc_terminal.web.hub_src.data import build_files_manifest
from calc_terminal.web.hub_src.docs_content import DOCS_PAGES
from calc_terminal.web.hub_src.templates import (
    build_search_index,
    render_404_page,
    render_about_page,
    render_article_page,
    render_articles_index,
    render_doc_page,
    render_docs_index,
    render_files_page,
    render_home_page,
    render_museum_page,
    render_releases_page,
)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    static_dir = HERE / "static"
    hub_dir = static_dir / "hub"
    hub_dir.mkdir(parents=True, exist_ok=True)

    mascot_file = HERE / "hub_src" / "mascot_vars.txt"
    mascot_css = mascot_file.read_text(encoding="utf-8") if mascot_file.is_file() else ""

    manifest_rows = build_files_manifest(REPO_ROOT, static_dir)
    _write(hub_dir / "files-manifest.json", json.dumps(manifest_rows, indent=2))

    search_items = build_search_index(manifest_rows)
    _write(hub_dir / "search-index.json", json.dumps(search_items, indent=2))

    # Home
    _write(static_dir / "index.html", render_home_page(mascot_css))

    # Docs
    _write(static_dir / "docs" / "index.html", render_docs_index())
    for i, d in enumerate(DOCS_PAGES):
        _write(static_dir / "docs" / d["slug"] / "index.html", render_doc_page(i))

    # Articles
    _write(static_dir / "articles" / "index.html", render_articles_index())
    for i, a in enumerate(ARTICLES_DATA):
        _write(static_dir / "articles" / a["slug"] / "index.html", render_article_page(i))

    # Core Hub Pages
    _write(static_dir / "files" / "index.html", render_files_page(manifest_rows))
    _write(static_dir / "releases" / "index.html", render_releases_page())
    _write(static_dir / "museum" / "index.html", render_museum_page())
    _write(static_dir / "about" / "index.html", render_about_page(REPO_ROOT))
    _write(static_dir / "404.html", render_404_page())

    # Remove legacy XML files so none are served or exposed on-site
    for xml_name in ("feed.xml", "atom.xml", "sitemap.xml"):
        xml_path = static_dir / xml_name
        if xml_path.exists():
            xml_path.unlink()

    urls = [
        "/",
        "/docs/",
        *[f'/docs/{d["slug"]}/' for d in DOCS_PAGES],
        "/articles/",
        *[f'/articles/{a["slug"]}/' for a in ARTICLES_DATA],
        "/files/",
        "/releases/",
        "/museum/",
        "/about/",
        "/arcade/",
    ]
    _write(static_dir / "robots.txt", "User-agent: *\nAllow: /\n")

    img_assets = sorted(
        "/" + p.relative_to(static_dir).as_posix()
        for p in (static_dir / "hub" / "img").rglob("*")
        if p.is_file()
    ) if (static_dir / "hub" / "img").is_dir() else []
    icon_assets = sorted(
        "/" + p.relative_to(static_dir).as_posix()
        for p in (static_dir / "icons").glob("*.png")
        if p.is_file()
    ) if (static_dir / "icons").is_dir() else []
    precache = [
        *urls,
        "/index.html",
        "/404.html",
        "/hub/catx.css?v=1.0.6",
        "/hub/catx-sprites.css?v=1.0.6",
        "/hub/catx-cursors.css?v=1.0.6",
        "/hub/catx.js?v=1.0.6",
        "/hub/catx-os.js?v=1.0.6",
        "/hub/catx.css",
        "/hub/catx-sprites.css",
        "/hub/catx-cursors.css",
        "/hub/catx.js",
        "/hub/catx-os.js",
        "/hub/search-index.json",
        "/hub/files-manifest.json",
        "/manifest.json",
        "/icons/icon.svg",
        *img_assets,
        *icon_assets[:6],
    ]
    # Deduplicate while preserving order
    precache = list(dict.fromkeys(precache))
    precache_json = json.dumps(precache, indent=2)

    sw_code = f"""const CACHE_NAME = 'catx-hub-v1.0.6';
const PRECACHE_URLS = {precache_json};

const OFFLINE_BIOS_HTML = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CAT-BIOS v1.0.0 — Offline Mode</title>
<style>
body{{margin:0;background:#000;color:#fff;font:14px/1.6 ui-monospace,Consolas,monospace;padding:20px}}
.box{{max-width:720px;margin:24px auto;border:3px double #fff;padding:18px}}
a{{color:#fff;text-decoration:underline;margin-right:14px}}
</style></head><body><div class="box">
<h1>CAT-BIOS v1.0.0 // OFFLINE CACHE</h1>
<p>Network link is offline. Cached pages remain available below:</p>
<p><a href="/">Home</a><a href="/docs/">Docs</a><a href="/articles/">Articles</a><a href="/files/">Files</a><a href="/releases/">Releases</a><a href="/museum/">Museum</a><a href="/arcade/">Arcade</a></p>
</div></body></html>`;

self.addEventListener('install', (event) => {{
  event.waitUntil((async () => {{
    const cache = await caches.open(CACHE_NAME);
    await Promise.allSettled(
      PRECACHE_URLS.map(async (url) => {{
        try {{
          const res = await fetch(url, {{ cache: 'reload' }});
          if (res && res.ok) await cache.put(url, res.clone());
        }} catch (_) {{}}
      }})
    );
  }})());
  self.skipWaiting();
}});

self.addEventListener('activate', (event) => {{
  event.waitUntil((async () => {{
    const keys = await caches.keys();
    await Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)));
    await self.clients.claim();
  }})());
}});

self.addEventListener('fetch', (event) => {{
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) return;
  if (url.pathname.endsWith('.xml') || url.pathname.endsWith('.map')) return;

  if (req.mode === 'navigate') {{
    event.respondWith((async () => {{
      const cache = await caches.open(CACHE_NAME);
      try {{
        const fresh = await fetch(req);
        if (fresh && fresh.status === 404) return fresh;
        if (fresh && fresh.ok) {{
          cache.put(req, fresh.clone());
          return fresh;
        }}
      }} catch (_) {{}}
      const exact = await cache.match(req, {{ ignoreSearch: true }});
      if (exact) return exact;
      const slashPath = url.pathname.endsWith('/') ? url.pathname : url.pathname + '/';
      const bySlash = await cache.match(slashPath, {{ ignoreSearch: true }});
      if (bySlash) return bySlash;
      const byIdx = await cache.match(slashPath + 'index.html', {{ ignoreSearch: true }});
      if (byIdx) return byIdx;
      const p404 = await cache.match('/404.html');
      if (p404 && url.pathname !== '/' && url.pathname !== '/index.html') return p404;
      const home = (await cache.match('/')) || (await cache.match('/index.html'));
      if (home) return home;
      return new Response(OFFLINE_BIOS_HTML, {{ headers: {{ 'Content-Type': 'text/html; charset=utf-8' }} }});
    }})());
    return;
  }}

  event.respondWith((async () => {{
    const cache = await caches.open(CACHE_NAME);
    try {{
      const fresh = await fetch(req);
      if (fresh && fresh.status === 404) return fresh;
      if (fresh && fresh.ok) {{
        cache.put(req, fresh.clone());
        return fresh;
      }}
    }} catch (_) {{}}
    const cached = (await cache.match(req)) || (await cache.match(req, {{ ignoreSearch: true }}));
    if (cached) return cached;
    return new Response('', {{ status: 503, statusText: 'Offline' }});
  }})());
}});
"""
    _write(static_dir / "sw.js", sw_code)

    # Guarantee zero production source maps ship in static output
    for leftover_map in static_dir.rglob("*.map"):
        leftover_map.unlink()

    print(
        f"Built CATX v1.0.0 static hub: {len(urls)} pages, "
        f"{len(manifest_rows)} verified files, {len(search_items)} search entries."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
