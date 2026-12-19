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
from calc_terminal.web.hub_src.data import SITE_BASE, build_files_manifest
from calc_terminal.web.hub_src.docs_content import DOCS_PAGES
from calc_terminal.web.hub_src.templates import (
    build_rss_and_atom,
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

    # Feeds & Sitemap & SW
    rss, atom = build_rss_and_atom()
    _write(static_dir / "feed.xml", rss)
    _write(static_dir / "atom.xml", atom)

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
    sm_nodes = "\n".join(
        f"  <url>\n    <loc>{SITE_BASE}{u}</loc>\n    <changefreq>monthly</changefreq>\n    <priority>{'1.0' if u == '/' else '0.85'}</priority>\n  </url>"
        for u in urls
    )
    _write(
        static_dir / "sitemap.xml",
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + sm_nodes
        + "\n</urlset>\n",
    )
    _write(static_dir / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_BASE}/sitemap.xml\n")

    sw_code = (
        "const CACHE_NAME = 'catx-hub-v1.0.2';\n"
        "const ASSETS = [\n"
        "  '/', '/index.html', '/hub/catx.css', '/hub/catx-sprites.css', '/hub/catx-cursors.css',\n"
        "  '/hub/catx.js', '/hub/catx-os.js', '/hub/search-index.json', '/hub/files-manifest.json',\n"
        "  '/docs/', '/articles/', '/files/', '/releases/', '/museum/', '/about/', '/arcade/',\n"
        "  '/manifest.json', '/icons/icon-192.png'\n"
        "];\n"
        "self.addEventListener('install', (e) => {\n"
        "  e.waitUntil(caches.open(CACHE_NAME).then((c) => c.addAll(ASSETS)).catch(() => null));\n"
        "  self.skipWaiting();\n"
        "});\n"
        "self.addEventListener('activate', (e) => {\n"
        "  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))));\n"
        "  self.clients.claim();\n"
        "});\n"
        "self.addEventListener('fetch', (e) => {\n"
        "  if (e.request.method !== 'GET' || !e.request.url.startsWith(self.location.origin)) return;\n"
        "  if (e.request.url.includes('/api/')) return;\n"
        "  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));\n"
        "});\n"
    )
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
